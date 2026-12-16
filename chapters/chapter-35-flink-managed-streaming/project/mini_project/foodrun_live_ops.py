"""Mini project: FoodRun live operations on Flink.

  app ──► Kafka foodrun.order_events (4 partitions, out of order, duplicates, very late events,
             │                         and rider-app resends of old events)
             ▼  one Flink SQL job (statement set: one source read, three sinks)
     ┌───────┼──────────────────────────────┬───────────────────────────────────────┐
     ▼       ▼                              ▼                                       ▼
  dedup by event_id        5-minute revenue per city            latest status per order       SLA alerts (interval
  (ROW_NUMBER)             -> Kafka foodrun.city_revenue_5min   -> Paimon order_status        LEFT JOIN: no delivery
                              (exactly-once)                       (primary key,              within 45 min)
                                                                    sequence.field = ts)      -> Kafka foodrun.sla_alerts

Checks against plain Python: windows, statuses (out-of-order updates resolved by event time) and alerts.
Needs infra/up.sh (Kafka) and infra/jars.sh.
"""
from __future__ import annotations

import shutil
import sys
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import BOOTSTRAP, DATA, consume_all, make_events, parse_ts, produce, recreate_topics, rows  # noqa: E402

LAKE = DATA / "mini_paimon"
SLA = timedelta(minutes=45)
IN, REV, ALERTS = "foodrun.order_events", "foodrun.city_revenue_5min", "foodrun.sla_alerts"


def build_and_run():
    from pyflink.table import StreamTableEnvironment

    from common import JARS, stream_env

    env = stream_env(parallelism=2, jars=("kafka", "paimon", "hadoop"))
    env.enable_checkpointing(2000)
    t = StreamTableEnvironment.create(env)
    c = t.get_config()
    c.set("table.local-time-zone", "UTC")
    c.set("pipeline.jars", ";".join(f"file://{p}" for j in ("kafka", "paimon", "hadoop") for p in JARS.glob(f"*{j}*.jar")))

    t.execute_sql(f"""CREATE TABLE order_events (
        event_id STRING, order_id BIGINT, type STRING, city STRING, amount DOUBLE, customer_id INT, ts TIMESTAMP(3),
        pt AS PROCTIME(), WATERMARK FOR ts AS ts - INTERVAL '10' MINUTE
    ) WITH ('connector' = 'kafka', 'topic' = '{IN}', 'properties.bootstrap.servers' = '{BOOTSTRAP}',
            'properties.group.id' = 'live-ops', 'scan.startup.mode' = 'earliest-offset',
            'scan.bounded.mode' = 'latest-offset', 'format' = 'json')""")
    t.execute_sql("""CREATE TEMPORARY VIEW events AS
        SELECT * FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY pt) AS rn FROM order_events) WHERE rn = 1""")
    t.execute_sql(f"""CREATE TABLE city_revenue_5min (window_start TIMESTAMP(3), city STRING, orders BIGINT, revenue DOUBLE)
        WITH ('connector' = 'kafka', 'topic' = '{REV}', 'properties.bootstrap.servers' = '{BOOTSTRAP}', 'format' = 'json',
              'sink.delivery-guarantee' = 'exactly-once', 'sink.transactional-id-prefix' = 'live-ops-rev',
              'properties.transaction.timeout.ms' = '900000')""")
    t.execute_sql(f"""CREATE TABLE sla_alerts (order_id BIGINT, city STRING, reason STRING)
        WITH ('connector' = 'kafka', 'topic' = '{ALERTS}', 'properties.bootstrap.servers' = '{BOOTSTRAP}', 'format' = 'json',
              'sink.delivery-guarantee' = 'exactly-once', 'sink.transactional-id-prefix' = 'live-ops-alerts',
              'properties.transaction.timeout.ms' = '900000')""")
    t.execute_sql(f"CREATE CATALOG lake WITH ('type' = 'paimon', 'warehouse' = 'file://{LAKE}')")
    t.execute_sql("CREATE DATABASE IF NOT EXISTS lake.foodrun")
    t.execute_sql("""CREATE TABLE IF NOT EXISTS lake.foodrun.order_status (
        order_id BIGINT, city STRING, status STRING, amount DOUBLE, ts TIMESTAMP(3), PRIMARY KEY (order_id) NOT ENFORCED
    ) WITH ('bucket' = '2', 'sequence.field' = 'ts')""")

    # SLA alerts = detecting something that did NOT happen: an interval LEFT JOIN emits the placed row with
    # NULLs once the watermark passes placed + 45 min and no delivered/cancelled event matched.
    t.execute_sql("""CREATE TEMPORARY VIEW alerts AS
        SELECT p.order_id, p.city,
               CASE WHEN d.order_id IS NULL THEN 'not delivered within 45 min' END AS reason
        FROM (SELECT * FROM events WHERE type = 'placed') p
        LEFT JOIN (SELECT * FROM events WHERE type IN ('delivered', 'cancelled')) d
          ON p.order_id = d.order_id AND d.ts BETWEEN p.ts AND p.ts + INTERVAL '45' MINUTE
        WHERE d.order_id IS NULL""")

    ss = t.create_statement_set()
    ss.add_insert_sql("""INSERT INTO city_revenue_5min
        SELECT window_start, city, COUNT(*), SUM(amount)
        FROM TABLE(TUMBLE(TABLE events, DESCRIPTOR(ts), INTERVAL '5' MINUTES))
        WHERE type = 'placed' GROUP BY window_start, window_end, city""")
    ss.add_insert_sql("INSERT INTO lake.foodrun.order_status SELECT order_id, city, type, amount, ts FROM events")
    ss.add_insert_sql("INSERT INTO sla_alerts SELECT order_id, city, reason FROM alerts")
    ss.execute().wait()


def read_status():
    from common import table_env
    b = table_env(streaming=False, parallelism=1, jars=("paimon", "hadoop"))
    b.execute_sql(f"CREATE CATALOG lake WITH ('type' = 'paimon', 'warehouse' = 'file://{LAKE}')")
    return {r[0]: r[1] for r in rows(b.execute_sql("SELECT order_id, status FROM lake.foodrun.order_status"))}


def expected(events):
    first = {}
    for e in events:
        first.setdefault(e["event_id"], e)
    uniq = list(first.values())
    wins = defaultdict(lambda: [0, 0.0])
    for e in uniq:
        if e["type"] == "placed":
            t = parse_ts(e["ts"])
            ws = t - timedelta(minutes=t.minute % 5, seconds=t.second, microseconds=t.microsecond)
            wins[(ws.strftime("%Y-%m-%d %H:%M:%S"), e["city"])][0] += 1
            wins[(ws.strftime("%Y-%m-%d %H:%M:%S"), e["city"])][1] += e["amount"]
    status = {}
    for e in sorted(uniq, key=lambda e: e["ts"]):              # latest by event time, not by arrival
        status[e["order_id"]] = e["type"]
    by_type = {(e["order_id"], e["type"]): parse_ts(e["ts"]) for e in uniq}
    alerts = set()
    for (o, ty), t in by_type.items():
        if ty == "placed":
            done = [by_type[(o, k)] for k in ("delivered", "cancelled") if (o, k) in by_type]
            if not done or min(done) > t + SLA:
                alerts.add(o)
    arrival_status = {}
    for e in uniq:                                           # what a naive "last write wins" table would hold
        arrival_status[e["order_id"]] = e["type"]
    return wins, status, alerts, arrival_status


def with_resends(events, n=8):
    """A rider app reconnects and resends old 'picked_up' events (new event ids) after the order was delivered."""
    delivered = [e for e in events if e["type"] == "delivered"][:n]
    pick = {e["order_id"]: e for e in events if e["type"] == "picked_up"}
    extra = [{**pick[d["order_id"]], "event_id": f"r{i:03d}", "delay_s": 999.0} for i, d in enumerate(delivered)]
    return events + extra


def main(quiet: bool = False) -> dict:
    log = (lambda *a: None) if quiet else print
    shutil.rmtree(LAKE, ignore_errors=True)
    events = with_resends(make_events())
    recreate_topics(IN, REV, ALERTS)
    produce(IN, events)
    log(f"produced {len(events)} events (incl. 8 resent old 'picked_up' events at the end) for {len({e['order_id'] for e in events})} orders to {IN}")
    build_and_run()

    wins, status, alerts, arrival = expected(events)
    rev = consume_all(REV)
    fl = {(w["window_start"], w["city"]): [w["orders"], w["revenue"]] for w in rev}
    win_ok = len(rev) == len(fl) and set(fl) == set(wins) and all(
        fl[k][0] == wins[k][0] and abs(fl[k][1] - wins[k][1]) < 0.01 for k in wins)
    total = sum(v[1] for v in fl.values())
    log(f"1) {REV}: {len(rev)} window rows, {sum(v[0] for v in fl.values())} orders, ₹{total:,.2f}; "
        f"no duplicates and equal to Python: {win_ok}")
    st = read_status()
    st_ok = st == status
    differ = sum(1 for o in status if status[o] != arrival[o])
    counts = defaultdict(int)
    for s in st.values():
        counts[s] += 1
    log(f"2) Paimon order_status: {len(st)} orders {dict(sorted(counts.items()))}; equal to latest-by-event-time: {st_ok}")
    log(f"   {differ} orders would be wrong with 'last arrival wins' (an older event arrived after a newer one); "
        "'sequence.field' = 'ts' keeps the newest by event time")
    al = consume_all(ALERTS)
    al_ids = {a["order_id"] for a in al}
    al_ok = al_ids == alerts and len(al) == len(al_ids)
    stuck = sum(1 for a in al if status[a["order_id"]] == "picked_up")
    log(f"3) {ALERTS}: {len(al)} alerts ({stuck} still stuck at pickup, {len(al) - stuck} delivered after the deadline); "
        f"same orders as Python, each once: {al_ok}")
    ok = win_ok and st_ok and al_ok
    log(f"all checks pass: {ok}")
    return {"windows_ok": win_ok, "status_ok": st_ok, "alerts_ok": al_ok, "differ": differ, "alerts": len(al)}


if __name__ == "__main__":
    r = main()
    sys.exit(0 if r["windows_ok"] and r["status_ok"] and r["alerts_ok"] else 1)

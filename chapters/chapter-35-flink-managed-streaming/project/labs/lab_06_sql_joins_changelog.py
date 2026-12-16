"""Lab 06: Flink SQL on streams: changelogs, deduplication and the three streaming joins.

1. A plain GROUP BY on a stream is a *changelog*: every new event retracts the old count (-U) and
   inserts the new one (+U)
2. Deduplicate with ROW_NUMBER() ... = 1 (the duplicate sends disappear; output stays append-only)
3. Interval join: placed + delivered events of the same order within 45 minutes
4. Temporal join: each order gets the city commission rate valid *at its event time*, from a
   versioned table fed by Debezium-format change events in Kafka
Needs Kafka (infra/up.sh) for step 4.
"""
from __future__ import annotations

import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import BOOTSTRAP, DATA, START, iso, make_events, parse_ts, produce, recreate_topics, rows, table_env, write_events  # noqa: E402

FEES = [  # (city, fee %, valid from): the commission FoodRun charges restaurants
    *[(c, 18.0, START - timedelta(hours=1)) for c in ("Bengaluru", "Chennai", "Hyderabad", "Pune")],
    ("Pune", 22.0, START + timedelta(minutes=30)),
    ("Bengaluru", 15.0, START + timedelta(minutes=45)),
]


def debezium(fees):
    """Change events as Debezium would write them for a city_fees table: op c (create) then u (update)."""
    last, out = {}, []
    for city, pct, at in fees:
        after = {"city": city, "fee_pct": pct, "updated_at": iso(at)}
        out.append({"before": last.get(city), "after": after, "op": "u" if city in last else "c",
                    "ts_ms": int(at.timestamp() * 1000), "source": {"table": "city_fees"}})
        last[city] = after
    return out


def events_ddl(path: Path) -> str:
    return f"""CREATE TABLE events (
        event_id STRING, order_id BIGINT, type STRING, city STRING, amount DOUBLE, customer_id INT,
        ts TIMESTAMP(3), pt AS PROCTIME(), WATERMARK FOR ts AS ts - INTERVAL '5' SECOND
    ) WITH ('connector' = 'filesystem', 'path' = 'file://{path}', 'format' = 'json')"""


def main(quiet: bool = False) -> dict:
    log = (lambda *a: None) if quiet else print
    events = make_events()
    path = write_events(events, DATA / "lab06" / "events.jsonl").parent
    res = {}

    # 1. changelog of a running count
    t = table_env(parallelism=1, jars=())
    t.execute_sql(events_ddl(path))
    out = rows(t.execute_sql("SELECT city, COUNT(*) AS placed FROM events WHERE type = 'placed' GROUP BY city"))
    kinds = Counter(str(r.get_row_kind()) for r in out)
    final = {}
    for r in out:
        if str(r.get_row_kind()) in ("+I", "+U", "INSERT", "UPDATE_AFTER"):
            final[r[0]] = r[1]
    placed_py = Counter(e["city"] for e in events if e["type"] == "placed")
    res["changelog_ok"] = final == dict(placed_py)
    log(f"1) GROUP BY city on a stream emitted {len(out)} changelog rows: {dict(sorted(kinds.items()))}")
    log(f"   applying them gives the final counts {dict(sorted(final.items()))}; matches Python: {res['changelog_ok']}")
    log("   a sink for this must accept updates (upsert-kafka, JDBC with a primary key, Paimon); plain Kafka append can't")

    # 2. dedup
    dd = rows(t.execute_sql("""
        SELECT COUNT(*) FROM (
          SELECT event_id FROM (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY pt ASC) AS rn FROM events) WHERE rn = 1)"""))
    distinct = len({e["event_id"] for e in events})
    res["dedup_ok"] = dd[-1][0] == distinct
    log(f"2) ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY proctime) = 1: {dd[-1][0]} events kept of {len(events)} "
        f"(distinct event_ids: {distinct}) -> {res['dedup_ok']}")

    # 3. interval join
    ij = rows(t.execute_sql("""
        SELECT p.city, COUNT(DISTINCT p.order_id) AS on_time
        FROM events p JOIN events d
          ON p.order_id = d.order_id AND p.type = 'placed' AND d.type = 'delivered'
         AND d.ts BETWEEN p.ts AND p.ts + INTERVAL '45' MINUTE
        GROUP BY p.city"""))
    on_time = {}
    for r in ij:
        if str(r.get_row_kind()) in ("+I", "+U", "INSERT", "UPDATE_AFTER"):
            on_time[r[0]] = r[1]
    firsts = {}
    for e in events:
        firsts.setdefault((e["order_id"], e["type"]), e)
    py_on = Counter(p["city"] for (o, ty), p in firsts.items() if ty == "placed" and (o, "delivered") in firsts
                    and parse_ts(firsts[(o, "delivered")]["ts"]) <= parse_ts(p["ts"]) + timedelta(minutes=45))
    res["interval_ok"] = on_time == dict(py_on)
    log(f"3) interval join placed -> delivered within 45 min: {sum(on_time.values())} orders on time "
        f"{dict(sorted(on_time.items()))}; matches Python: {res['interval_ok']}")
    log("   state is kept only for the 45-minute interval (plus watermark delay), not forever like a regular join")

    # 4. temporal join against a versioned table from Debezium change events
    recreate_topics("city_fees", partitions=1)
    produce("city_fees", debezium(FEES), key=lambda r: r["after"]["city"])
    tk = table_env(parallelism=1, jars=("kafka",))
    tk.execute_sql(events_ddl(path))
    tk.execute_sql(f"""CREATE TABLE city_fees (
        city STRING, fee_pct DOUBLE, updated_at TIMESTAMP(3),
        PRIMARY KEY (city) NOT ENFORCED, WATERMARK FOR updated_at AS updated_at
    ) WITH ('connector' = 'kafka', 'topic' = 'city_fees', 'properties.bootstrap.servers' = '{BOOTSTRAP}',
            'scan.startup.mode' = 'earliest-offset', 'scan.bounded.mode' = 'latest-offset',
            'format' = 'debezium-json')""")
    tj = rows(tk.execute_sql("""
        SELECT o.order_id, o.city, o.amount, f.fee_pct, o.amount * f.fee_pct / 100 AS fee
        FROM (SELECT * FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY pt) AS rn FROM events) WHERE rn = 1) o
        JOIN city_fees FOR SYSTEM_TIME AS OF o.ts AS f ON o.city = f.city
        WHERE o.type = 'placed'"""))
    fl = {r[0]: (r[3], r[4]) for r in tj}

    def fee_at(city, at: datetime):
        valid = [(frm, pct) for c, pct, frm in FEES if c == city and frm <= at]
        return max(valid)[1]
    py = {o: fee_at(p["city"], parse_ts(p["ts"])) for (o, ty), p in firsts.items() if ty == "placed"}
    res["temporal_ok"] = set(fl) == set(py) and all(fl[o][0] == py[o] for o in py)
    by_rate = Counter((r[1], r[3]) for r in tj)
    total_fee = sum(v[1] for v in fl.values())
    log(f"4) temporal join FOR SYSTEM_TIME AS OF o.ts: {len(tj)} orders priced; commission ₹{total_fee:,.2f}")
    log("   orders per (city, rate): " + ", ".join(f"{c} {p:g}%: {n}" for (c, p), n in sorted(by_rate.items())))
    log(f"   every order got the rate valid at its own event time (Pune 22% from 14:00 UTC, Bengaluru 15% from 14:15): "
        f"{res['temporal_ok']}")
    return res


if __name__ == "__main__":
    r = main()
    sys.exit(0 if all(r.values()) else 1)

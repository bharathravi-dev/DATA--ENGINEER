"""Code-checked answers for Chapter 35 exercises 1-6, each compared with plain Python.
    python solutions/solutions.py        (exercise 6 needs Kafka: infra/up.sh)
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "labs"))
from common import BOOTSTRAP, DATA, consume_all, make_events, parse_ts, recreate_topics, rows, table_env, write_events  # noqa: E402
from lab_03_event_time_windows import simulate  # noqa: E402

RESULTS = []


def show(n, title, ok, body):
    RESULTS.append((n, ok))
    print(f"\n=== Exercise {n}: {title}  [{'OK' if ok else 'MISMATCH'}]")
    print(body)


def floor(dt, minutes):
    return dt - timedelta(minutes=dt.minute % minutes, seconds=dt.second, microseconds=dt.microsecond)


events = make_events()
path = write_events(events, DATA / "solutions" / "events.jsonl").parent
first = {}
for e in events:
    first.setdefault(e["event_id"], e)
uniq = list(first.values())


def env(wm="'10' MINUTE", parallelism=1, jars=()):
    t = table_env(parallelism=parallelism, jars=jars)
    t.execute_sql(f"""CREATE TABLE raw_events (
        event_id STRING, order_id BIGINT, type STRING, city STRING, amount DOUBLE, customer_id INT,
        ts TIMESTAMP(3), pt AS PROCTIME(), WATERMARK FOR ts AS ts - INTERVAL {wm}
    ) WITH ('connector' = 'filesystem', 'path' = 'file://{path}', 'format' = 'json')""")
    t.execute_sql("""CREATE TEMPORARY VIEW events AS SELECT * FROM (
        SELECT *, ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY pt) AS rn FROM raw_events) WHERE rn = 1""")
    return t


t = env()

# 1. delivered orders per city per 15 minutes
r = rows(t.execute_sql("""
    SELECT window_start, city, COUNT(*) FROM TABLE(TUMBLE(TABLE events, DESCRIPTOR(ts), INTERVAL '15' MINUTES))
    WHERE type = 'delivered' GROUP BY window_start, window_end, city"""))
fl = {(x[0].strftime("%H:%M"), x[1]): x[2] for x in r}
py = Counter((floor(parse_ts(e["ts"]), 15).strftime("%H:%M"), e["city"]) for e in uniq if e["type"] == "delivered")
busiest = sorted(fl.items(), key=lambda kv: -kv[1])[:3]
show(1, "delivered orders per city per 15-minute window", fl == dict(py),
     f"{len(fl)} windows; busiest: " + ", ".join(f"{k[0]} UTC {k[1]} {v}" for k, v in busiest))

# 2. session windows per order with a 25-minute gap
r = rows(t.execute_sql("""
    SELECT order_id, COUNT(*) AS sessions FROM (
      SELECT order_id, window_start FROM TABLE(SESSION(TABLE events PARTITION BY order_id, DESCRIPTOR(ts), INTERVAL '25' MINUTES))
      GROUP BY order_id, window_start, window_end)
    GROUP BY order_id"""))
last = {}
for x in r:
    if str(x.get_row_kind()) in ("+I", "+U"):
        last[x[0]] = x[1]
fl_multi = {o for o, n in last.items() if n > 1}
by_order = defaultdict(list)
for e in uniq:
    by_order[e["order_id"]].append(parse_ts(e["ts"]))
py_multi = {o for o, ts in by_order.items() if any(b - a > timedelta(minutes=25) for a, b in zip(sorted(ts), sorted(ts)[1:], strict=False))}
show(2, "SESSION windows per order, 25-minute gap", fl_multi == py_multi,
     f"{len(fl_multi)} of {len(by_order)} orders split into 2+ sessions (a gap of more than 25 min between two events)")

# 3. top 2 cities by placed revenue per 15-minute window (window Top-N)
r = rows(t.execute_sql("""
    SELECT window_start, city, revenue, rn FROM (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY window_start, window_end ORDER BY revenue DESC) AS rn FROM (
        SELECT window_start, window_end, city, SUM(amount) AS revenue
        FROM TABLE(TUMBLE(TABLE events, DESCRIPTOR(ts), INTERVAL '15' MINUTES))
        WHERE type = 'placed' GROUP BY window_start, window_end, city))
    WHERE rn <= 2"""))
fl = sorted((x[0].strftime("%H:%M"), x[3], x[1], x[2]) for x in r)
rev = defaultdict(float)
for e in uniq:
    if e["type"] == "placed":
        rev[(floor(parse_ts(e["ts"]), 15).strftime("%H:%M"), e["city"])] += e["amount"]
py = []
for w in sorted({k[0] for k in rev}):
    top = sorted(((c, v) for (ww, c), v in rev.items() if ww == w), key=lambda kv: -kv[1])[:2]
    py += [(w, i + 1, c, v) for i, (c, v) in enumerate(top)]
show(3, "window Top-N: top 2 cities by revenue per 15 minutes", fl == sorted(py),
     "\n".join(f"{w} UTC #{n} {c:10s} ₹{v:,.0f}" for w, n, c, v in fl[:6]))

# 4. 30-second watermark: how many placed events are dropped?
t30 = table_env(parallelism=1, jars=())
t30.execute_sql(f"""CREATE TABLE events (
    event_id STRING, order_id BIGINT, type STRING, city STRING, amount DOUBLE, customer_id INT,
    ts TIMESTAMP(3), WATERMARK FOR ts AS ts - INTERVAL '30' SECOND
) WITH ('connector' = 'filesystem', 'path' = 'file://{path}', 'format' = 'json')""")
r = rows(t30.execute_sql("""SELECT COUNT(*) AS n
    FROM TABLE(TUMBLE(TABLE events, DESCRIPTOR(ts), INTERVAL '5' MINUTES)) WHERE type = 'placed'
    GROUP BY window_start, window_end, city"""))
counted = sum(x[0] for x in r)
kept, dropped = simulate(events, timedelta(seconds=30))
placed = sum(1 for e in events if e["type"] == "placed")
show(4, "watermark 30 s: events dropped by 5-minute windows", counted == placed - len(dropped),
     f"counted {counted} of {placed} placed events; dropped {len(dropped)} (5 s watermark dropped 4, 10 min dropped 0)")

# 5. customers with 3+ placed orders within 60 minutes (OVER window with RANGE)
r = rows(t.execute_sql("""
    SELECT customer_id, MAX(n) FROM (
      SELECT customer_id, COUNT(*) OVER (PARTITION BY customer_id ORDER BY ts
                                         RANGE BETWEEN INTERVAL '60' MINUTE PRECEDING AND CURRENT ROW) AS n
      FROM events WHERE type = 'placed')
    GROUP BY customer_id HAVING MAX(n) >= 2"""))
last = {}
for x in r:
    if str(x.get_row_kind()) in ("+I", "+U"):
        last[x[0]] = x[1]
    else:
        last.pop(x[0], None)
by_c = defaultdict(list)
for e in uniq:
    if e["type"] == "placed":
        by_c[e["customer_id"]].append(parse_ts(e["ts"]))
py = {}
for c, ts in by_c.items():
    ts.sort()
    best = max(sum(1 for u in ts if timedelta(0) <= t0 - u <= timedelta(minutes=60)) for t0 in ts)
    if best >= 2:
        py[c] = best
show(5, "OVER window: customers ordering repeatedly within 60 minutes", last == py,
     f"{sum(1 for v in py.values() if v >= 2)} customers ordered 2+ times in an hour, "
     f"{sum(1 for v in py.values() if v >= 3)} ordered 3+ times")

# 6. upsert-kafka: running placed counts per city as a compacted changelog topic
recreate_topics("city_counts", partitions=1)
tk = env(jars=("kafka",))
tk.execute_sql(f"""CREATE TABLE city_counts (city STRING, placed BIGINT, PRIMARY KEY (city) NOT ENFORCED)
    WITH ('connector' = 'upsert-kafka', 'topic' = 'city_counts', 'properties.bootstrap.servers' = '{BOOTSTRAP}',
          'key.format' = 'json', 'value.format' = 'json')""")
tk.execute_sql("INSERT INTO city_counts SELECT city, COUNT(*) FROM events WHERE type = 'placed' GROUP BY city").wait()
msgs = consume_all("city_counts")
latest = {}
for m in msgs:
    latest[m["city"]] = m["placed"]
py = Counter(e["city"] for e in uniq if e["type"] == "placed")
show(6, "upsert-kafka sink: latest value per key = the answer", latest == dict(py),
     f"{len(msgs)} messages on the topic (one per update); last value per city: {dict(sorted(latest.items()))}")

print(f"\nSummary: {sum(ok for _, ok in RESULTS)} of {len(RESULTS)} exercises check out")
sys.exit(0 if all(ok for _, ok in RESULTS) else 1)

"""Lab 06 (lesson 06): how fresh can it be, and what does fresh cost?

A. A latency model of batch vs micro-batch vs record-at-a-time over a day of FoodRun events
   (a model, not a benchmark: the per-mode overheads are stated assumptions).
B. A real measurement of why per-record writes need a different engine design: one-row inserts vs one batch.
C. Real-time OLAP: dashboard query on raw events vs an ingestion-time rollup (what Druid/Pinot/ClickHouse
   materialised views do), plus approximate vs exact distinct counts.
"""
import random
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb
import numpy as np
import pandas as pd
from common import CITIES, title

title("A. End-to-end latency model (event happens -> visible on dashboard)")
rnd = random.Random(6)
arrivals = sorted(rnd.uniform(0, 86400) for _ in range(50_000))   # seconds since midnight
MODES = {   # name: (how a record waits, processing time once picked up, always-on?)  ASSUMPTIONS
    "batch hourly":            ("next_boundary", 3600, 300, False),
    "batch every 15 min":      ("next_boundary", 900, 120, False),
    "micro-batch 30 s":        ("next_boundary", 30, 8, True),
    "micro-batch 1 s":         ("next_boundary", 1, 0.6, True),
    "record-at-a-time":        ("immediate", 0, 0.05, True),
}
print(f"  {'mode':<20} {'p50 s':>8} {'p99 s':>8} {'runs/day':>9}  cluster")
for name, (how, interval, proc, always_on) in MODES.items():
    lat = []
    for a in arrivals:
        start = a if how == "immediate" else (a // interval + 1) * interval
        lat.append(start - a + proc)
    lat.sort()
    p50, p99 = statistics.median(lat), lat[int(len(lat) * 0.99)]
    runs = "per event" if how == "immediate" else f"{int(86400 / interval):,}"
    print(f"  {name:<20} {p50:>8.1f} {p99:>8.1f} {runs:>9}  {'24x7' if always_on else 'on demand'}")
print("  Latency is roughly half the trigger interval + processing time. Going from minutes to seconds")
print("  moves you from 'on demand' to '24x7 cluster', which is the real cost step (lesson 06 table).")

title("B. Per-record writes vs one batch write (measured)")
rows = [(i, rnd.choice(CITIES), rnd.uniform(100, 1500)) for i in range(5_000)]
con = duckdb.connect()
con.execute("CREATE TABLE t1 (id INT, city TEXT, amount DOUBLE)")
con.execute("CREATE TABLE t2 (id INT, city TEXT, amount DOUBLE)")
t = time.perf_counter()
for r in rows:
    con.execute("INSERT INTO t1 VALUES (?, ?, ?)", r)
one = time.perf_counter() - t
t = time.perf_counter()
df = pd.DataFrame(rows, columns=["id", "city", "amount"])
con.register("df", df)
con.execute("INSERT INTO t2 SELECT * FROM df")
batch = time.perf_counter() - t
print(f"  5,000 one-row inserts: {one:.3f}s ({5000 / one:,.0f} rows/s)")
print(f"  one 5,000-row insert:  {batch:.4f}s ({5000 / batch:,.0f} rows/s), {one / batch:,.0f}x faster")
print("  Analytic stores and lake tables want big batches. Record-at-a-time engines (Flink) keep state in")
print("  memory/RocksDB and write out in batches; per-event sinks need a store built for it (Kafka, KV stores).")

title("C. Real-time OLAP: raw scan vs ingestion-time rollup")
N = 5_000_000
nrnd = np.random.default_rng(1)
raw = pd.DataFrame({
    "ts": pd.Timestamp("2026-03-01") + pd.to_timedelta(nrnd.integers(0, 86400, N), unit="s"),
    "city": nrnd.choice(CITIES, N),
    "customer_id": nrnd.integers(1, 2_000_000, N),
    "amount": nrnd.uniform(100, 1500, N).round(2),
})
con.register("raw_df", raw)
con.execute("CREATE TABLE raw_orders AS SELECT * FROM raw_df")
t = time.perf_counter()
con.execute("""CREATE TABLE rollup_minute AS
    SELECT date_trunc('minute', ts) AS minute, city, COUNT(*) AS orders, SUM(amount) AS revenue
    FROM raw_orders GROUP BY ALL""")
build = time.perf_counter() - t
n_roll = con.execute("SELECT COUNT(*) FROM rollup_minute").fetchone()[0]
print(f"  raw rows {N:,}; rollup rows {n_roll:,} ({N / n_roll:,.0f}x fewer); rollup built in {build:.2f}s")

Q_RAW = """SELECT date_trunc('minute', ts) AS minute, city, COUNT(*), SUM(amount) FROM raw_orders
           WHERE ts >= TIMESTAMP '2026-03-01 19:00' AND ts < TIMESTAMP '2026-03-01 20:00' GROUP BY ALL"""
Q_ROLL = """SELECT minute, city, orders, revenue FROM rollup_minute
            WHERE minute >= TIMESTAMP '2026-03-01 19:00' AND minute < TIMESTAMP '2026-03-01 20:00'"""
Q_DAY_RAW = "SELECT city, SUM(amount) FROM raw_orders GROUP BY city"
Q_DAY_ROLL = "SELECT city, SUM(revenue) FROM rollup_minute GROUP BY city"


def best(q, n=5):
    ts = []
    for _ in range(n):
        t = time.perf_counter()
        con.execute(q).fetchall()
        ts.append(time.perf_counter() - t)
    return min(ts) * 1000


print(f"  last-hour per-minute chart: raw {best(Q_RAW):7.1f} ms   rollup {best(Q_ROLL):6.1f} ms")
print(f"  whole-day revenue by city:  raw {best(Q_DAY_RAW):7.1f} ms   rollup {best(Q_DAY_ROLL):6.1f} ms")
a = dict(con.execute(Q_DAY_RAW).fetchall())
b = dict(con.execute(Q_DAY_ROLL).fetchall())
assert all(abs(a[c] - b[c]) < 0.01 * 1 for c in a)
print("  same answers. What you lose: you can't filter by customer_id any more (it was rolled away).")

t = time.perf_counter()
exact = con.execute("SELECT COUNT(DISTINCT customer_id) FROM raw_orders").fetchone()[0]
t_exact = time.perf_counter() - t
t = time.perf_counter()
approx = con.execute("SELECT approx_count_distinct(customer_id) FROM raw_orders").fetchone()[0]
t_approx = time.perf_counter() - t
print(f"  distinct customers: exact {exact:,} ({t_exact * 1000:.0f} ms), HyperLogLog {approx:,} "
      f"({t_approx * 1000:.0f} ms), error {abs(approx - exact) / exact:.2%}")
print("  Sketches (HLL, theta) can be stored in the rollup and merged, so 'unique users per city per hour'")
print("  survives rollup. That is how Druid and Pinot serve distinct counts in milliseconds.")

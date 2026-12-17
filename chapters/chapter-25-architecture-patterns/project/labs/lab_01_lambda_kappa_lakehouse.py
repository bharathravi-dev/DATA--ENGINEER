"""Lab 01 (lesson 01): the same FoodRun revenue dashboard built three ways.

Lambda  = batch layer (correct, slow) + speed layer (fast, separate code) merged at query time.
Kappa   = one streaming code path over a replayable log; reprocessing = replay.
Lakehouse = one table that streaming appends to and batch reads; one SQL definition.

We compare each against the truth (common.true_net_revenue) at 20:00 on day 2.
"""
import sys
import shutil
import time
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb
import pandas as pd
from common import WORK, TEST_RESTAURANTS, order_events, title, true_net_revenue

NOW = datetime(2026, 3, 2, 20, 0)
MIDNIGHT = datetime(2026, 3, 2, 0, 0)
DAYS = [date(2026, 3, 1), date(2026, 3, 2)]

events = order_events(60_000, seed=11)
seen = [e for e in events if e["ingest_time"] <= NOW]          # what has arrived by 20:00
truth = {d: true_net_revenue(seen, d) for d in DAYS}
print(f"{len(events):,} events in the log; {len(seen):,} arrived by {NOW:%Y-%m-%d %H:%M}")


def total(d):
    return round(sum(d.values()), 2)


# ---------------------------------------------------------------- Lambda
title("Lambda: batch layer + speed layer")
batch_input = pd.DataFrame([e for e in seen if e["ingest_time"] < MIDNIGHT])
con = duckdb.connect()
con.register("batch_input", batch_input)
test_ids = ",".join(map(str, TEST_RESTAURANTS))
batch_rows = con.execute(f"""
    SELECT CAST(event_time AS DATE) AS day, city,
           ROUND(SUM(CASE type WHEN 'delivered' THEN amount WHEN 'refunded' THEN -amount ELSE 0 END), 2) AS rev
    FROM batch_input WHERE restaurant_id NOT IN ({test_ids}) GROUP BY ALL""").fetchall()
batch = {(d, c): rev for d, c, rev in batch_rows}

# The speed layer is a separate codebase (another team, another engine). It drifted:
# it counts delivered orders but never learned about refunds or QA test restaurants.
speed = {}
for e in seen:
    if e["ingest_time"] >= MIDNIGHT and e["type"] == "delivered":
        k = (e["event_time"].date(), e["city"])
        speed[k] = speed.get(k, 0.0) + e["amount"]


def lambda_view(d):
    cities = {c for (dd, c) in list(batch) + list(speed) if dd == d}
    return {c: round(batch.get((d, c), 0) + speed.get((d, c), 0), 2) for c in sorted(cities)}


for d in DAYS:
    lv = lambda_view(d)
    print(f"  {d}: dashboard {total(lv):>14,.2f}   truth {total(truth[d]):>14,.2f}   "
          f"gap {total(lv) - total(truth[d]):>+12,.2f}")
print("  Tonight's batch run recomputes day 2 with the correct logic, so the dashboard number for")
print(f"  {DAYS[1]} will jump by {total(truth[DAYS[1]]) - total(lambda_view(DAYS[1])):+,.2f} overnight. Users notice jumps.")
print("  Root cause: the same rule lives in two codebases, and they drift.")

# ---------------------------------------------------------------- Kappa
title("Kappa: one code path, reprocess by replaying the log")


def contribution(e, version):
    if version >= 2 and e["restaurant_id"] in TEST_RESTAURANTS:
        return 0.0
    return {"delivered": e["amount"], "refunded": -e["amount"]}.get(e["type"], 0.0)


def run_stream(log, version):
    state = {}
    for e in log:                                # in arrival order, exactly as a consumer reads it
        k = (e["event_time"].date(), e["city"])
        state[k] = state.get(k, 0.0) + contribution(e, version)
    return state


def view(state, d):
    return {c: round(v, 2) for (dd, c), v in sorted(state.items()) if dd == d}


v1 = run_stream(seen, version=1)
print(f"  v1 (forgot QA test restaurants), {DAYS[1]}: {total(view(v1, DAYS[1])):,.2f}  "
      f"vs truth {total(truth[DAYS[1]]):,.2f}")
t = time.perf_counter()
v2 = run_stream(seen, version=2)                 # new consumer group, read from offset 0
secs = time.perf_counter() - t
for d in DAYS:
    assert view(v2, d) == truth[d], d
print(f"  v2 replayed {len(seen):,} events in {secs:.2f}s ({len(seen) / secs:,.0f} events/s) and matches the truth "
      "for both days")
print("  Then swap the dashboard to read v2's output and retire v1. No second codebase to keep in sync.")
print("  The catch: you must KEEP the whole log (Kafka tiered storage or a lake copy) and replay must be fast.")

# ---------------------------------------------------------------- Lakehouse
title("Lakehouse: streaming appends to one Delta table, one SQL definition reads it")
from deltalake import DeltaTable, write_deltalake

path = WORK / "lab01_orders_delta"
shutil.rmtree(path, ignore_errors=True)
path.parent.mkdir(parents=True, exist_ok=True)
df = pd.DataFrame(seen)
df["hour"] = df["ingest_time"].dt.floor("h")
n_batches = 0
for _, mb in df.groupby("hour"):                  # one micro-batch per hour of arrivals
    write_deltalake(str(path), mb.drop(columns="hour"), mode="append")
    n_batches += 1
dt = DeltaTable(str(path))
print(f"  {n_batches} micro-batches appended; table version {dt.version()}; {len(dt.file_uris())} data files")

con = duckdb.connect()
con.register("orders", dt.to_pyarrow_dataset())
con.execute(f"""CREATE VIEW net_revenue AS
    SELECT CAST(event_time AS DATE) AS day, city,
           ROUND(SUM(CASE type WHEN 'delivered' THEN amount WHEN 'refunded' THEN -amount ELSE 0 END), 2) AS rev
    FROM orders WHERE restaurant_id NOT IN ({test_ids}) GROUP BY ALL""")
for d in DAYS:
    rows = con.execute("SELECT city, rev FROM net_revenue WHERE day = ? ORDER BY city", [d]).fetchall()
    got = {c: r for c, r in rows}
    assert got == truth[d], (d, got, truth[d])
    print(f"  {d}: {total(got):>14,.2f}  matches truth")
print("  The 'batch' report and the 'live' dashboard are the same view over the same table.")
print("  Freshness is limited by the micro-batch interval (here 1 hour; minutes in real life).")

title("Summary")
print(f"  {'pattern':<10} {'code paths':<11} {'reprocessing':<28} {'day-2 gap vs truth':>18}")
print(f"  {'lambda':<10} {'2':<11} {'rerun batch, speed drifts':<28} "
      f"{total(lambda_view(DAYS[1])) - total(truth[DAYS[1]]):>+18,.2f}")
print(f"  {'kappa':<10} {'1':<11} {'replay the log':<28} {0:>+18,.2f}")
print(f"  {'lakehouse':<10} {'1 (SQL)':<11} {'re-run SQL / time travel':<28} {0:>+18,.2f}")

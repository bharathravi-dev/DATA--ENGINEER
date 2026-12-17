"""Lab 04 (lesson 05): idempotency, end-to-end exactly-once, replay and backfill, on Delta tables (delta-rs).

A. A daily Gold job run twice: append doubles revenue; partition overwrite and MERGE don't.
B. Exactly-once from a stream: the batch id is committed in the SAME Delta commit as the data
   (Delta 'app transactions', what Spark's foreachBatch txnAppId/txnVersion uses). A crash-and-retry is skipped.
C. Backfill 30 days in shuffled order, twice: the table is identical every time.
"""
import random
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.compute  # noqa: F401  (pa.compute)
from deltalake import CommitProperties, DeltaTable, Transaction, write_deltalake
from common import WORK, order_events, title

base = WORK / "lab04"
shutil.rmtree(base, ignore_errors=True)
base.mkdir(parents=True)
events = pd.DataFrame(order_events(40_000, seed=4, days=30))
events["day"] = events["event_time"].dt.date.astype(str)
con = duckdb.connect()
con.register("silver", events)


def daily_gold(day):
    return con.sql(f"""SELECT day, city, ROUND(SUM(CASE type WHEN 'delivered' THEN amount
                          WHEN 'refunded' THEN -amount ELSE 0 END), 2) AS net_revenue
                          FROM silver WHERE day = '{day}' GROUP BY ALL ORDER BY city""").to_arrow_table()


def total(path, day=None):
    t = DeltaTable(str(path)).to_pyarrow_dataset().to_table().to_pandas()
    if day:
        t = t[t["day"] == day]
    return round(t["net_revenue"].sum(), 2)


DAY = "2026-03-05"
truth = round(pa.compute.sum(daily_gold(DAY)["net_revenue"]).as_py(), 2)

title("A. Rerun the same day twice")
p = base / "gold_append"
for run in (1, 2):
    write_deltalake(str(p), daily_gold(DAY), mode="append")
print(f"  append:              total {total(p, DAY):>14,.2f}  (truth {truth:,.2f})  <- doubled")

p = base / "gold_overwrite"
for run in (1, 2):
    write_deltalake(str(p), daily_gold(DAY), mode="overwrite" if p.exists() else "error",
                    predicate=f"day = '{DAY}'" if p.exists() else None, partition_by=["day"])
print(f"  overwrite partition: total {total(p, DAY):>14,.2f}  idempotent")
assert total(p, DAY) == truth

p = base / "gold_merge"
write_deltalake(str(p), daily_gold(DAY))
for run in (1, 2):
    (DeltaTable(str(p)).merge(daily_gold(DAY), "t.day = s.day AND t.city = s.city", source_alias="s", target_alias="t")
     .when_matched_update_all().when_not_matched_insert_all().execute())
print(f"  MERGE on (day, city): total {total(p, DAY):>13,.2f}  idempotent")
assert total(p, DAY) == truth
print("  Rule: a job's output must be a function of its input window, not of how many times it ran.")

title("B. Exactly-once from a stream: commit the batch id with the data")
p = base / "gold_stream"
APP = "city-revenue-stream"
micro_batches = [events.iloc[i:i + 5000] for i in range(0, len(events), 5000)]


def write_batch(batch_id, df):
    if p.exists() and (DeltaTable(str(p)).transaction_version(APP) or -1) >= batch_id:
        return "skipped (already committed)"
    agg = (df.assign(signed=df["amount"].where(df["type"] == "delivered", 0) - df["amount"].where(df["type"] == "refunded", 0))
           .groupby("city", as_index=False)["signed"].sum().rename(columns={"signed": "net_revenue"}))
    agg["batch_id"] = batch_id
    write_deltalake(str(p), agg, mode="append",
                    commit_properties=CommitProperties(app_transactions=[Transaction(APP, batch_id)]))
    return "committed"


log = []
for i, mb in enumerate(micro_batches):
    log.append((i, write_batch(i, mb)))
    if i == 3:   # the job crashes after committing batch 3 but before saving its own checkpoint...
        log.append((3, write_batch(3, mb) + "  <- retry after crash"))
for i, status in log[2:7]:
    print(f"  batch {i}: {status}")
got = round(DeltaTable(str(p)).to_pyarrow_dataset().to_table()["net_revenue"].to_pandas().sum(), 2)
expect = round(events["amount"].where(events["type"] == "delivered", 0).sum()
               - events["amount"].where(events["type"] == "refunded", 0).sum(), 2)
print(f"  sink total {got:,.2f} = source total {expect:,.2f}; last committed batch id "
      f"{DeltaTable(str(p)).transaction_version(APP)}")
assert abs(got - expect) < 0.01
print("  At-least-once delivery + an idempotent sink keyed by batch id = effectively exactly-once.")

title("C. Backfill 30 days, in any order, any number of times")
days = [str(date(2026, 3, 1) + timedelta(days=i)) for i in range(30)]


def backfill(path, order):
    for d in order:
        write_deltalake(str(path), daily_gold(d), mode="overwrite" if path.exists() else "error",
                        predicate=f"day = '{d}'" if path.exists() else None, partition_by=["day"])
    t = DeltaTable(str(path)).to_pyarrow_dataset().to_table().to_pandas()
    return t.sort_values(["day", "city"]).reset_index(drop=True)


p = base / "gold_backfill"
a = backfill(p, days)
shuffled = days[:]
random.Random(1).shuffle(shuffled)
b = backfill(p, shuffled)                 # second full backfill, different order, same table
pd.testing.assert_frame_equal(a, b)
print(f"  {len(days)} days backfilled twice (in order, then shuffled): {len(a)} rows, identical both times;")
print(f"  table version now {DeltaTable(str(p)).version()} (60 commits), old versions kept for time travel.")
print("  Because each day overwrites only its own partition, days can run in parallel on separate clusters")
print("  (on cloud storage with a proper commit coordinator; concurrent local writers are not shown here).")

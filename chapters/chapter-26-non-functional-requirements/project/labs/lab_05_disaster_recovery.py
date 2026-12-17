"""Lab 05 (lesson 06): disaster recovery, RPO and RTO.

A. Model three DR strategies against 1,000 random failure times: measured RPO (data lost) and RTO (time down).
B. Real Delta tables (delta-rs): a 'primary region' folder replicated commit-by-commit to a 'secondary' folder.
   1. A bad overwrite is replicated too: replication is not a backup. Time travel RESTORE fixes it.
   2. The primary is lost: fail over to the secondary; measure what was lost (commits not yet copied).
"""
import random
import shutil
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from deltalake import DeltaTable, write_deltalake
from common import WORK, order_events, title

title("A. Three strategies, 1,000 simulated failures (lake = 30 TB, ⚠️ illustrative throughputs)")
rnd = random.Random(5)
LAKE_TB = 30
STRATS = {   # name: (copy interval min, copy lag min, restore needed?, restore TB/hour, monthly cost multiplier)
    "daily backup, other region":       (1440, 60, True, 2.0, 1.05),
    "hourly incremental copy":          (60, 10, True, 2.0, 1.10),
    "continuous replication (async)":   (0, 5, False, None, 2.00),
}
DETECT, DECIDE, VALIDATE = 15, 30, 30          # minutes: notice, decide to fail over, check data
print(f"  {'strategy':<32} {'RPO p50':>8} {'RPO max':>8} {'RTO':>8}  storage cost")
for name, (interval, lag, restore, tb_h, cost) in STRATS.items():
    rpos = []
    for _ in range(1000):
        since_copy = rnd.uniform(0, interval) if interval else 0
        rpos.append(since_copy + lag)
    rto = DETECT + DECIDE + VALIDATE + ((LAKE_TB / tb_h) * 60 if restore else 5)
    print(f"  {name:<32} {statistics.median(rpos):>6.0f} m {max(rpos):>6.0f} m {rto / 60:>6.1f} h  {cost:.2f}x")
print("  Restoring 30 TB is the RTO killer. Replication cuts RTO from 16 h to about 1 h (now people and\n  decisions dominate) but doubles storage.")
print("  Pick per table: payouts and ledgers get replication; clickstream can take the daily backup.")

title("B. Real Delta tables: replicate, corrupt, restore, fail over")
base = WORK / "lab05"
shutil.rmtree(base, ignore_errors=True)
primary, secondary = base / "region_a" / "orders", base / "region_b" / "orders"
ev = pd.DataFrame(order_events(12_000, seed=55, days=3))[["event_id", "order_id", "type", "city", "amount", "event_time"]]
batches = [ev.iloc[i:i + 4000].reset_index(drop=True) for i in range(0, len(ev), 4000)]


def replicate():
    """Copy new data files first, then new log files (so a reader never sees a commit without its data)."""
    secondary.mkdir(parents=True, exist_ok=True)
    (secondary / "_delta_log").mkdir(exist_ok=True)
    copied = 0
    for f in primary.glob("*.parquet"):
        if not (secondary / f.name).exists():
            shutil.copy2(f, secondary / f.name)
            copied += 1
    for f in sorted((primary / "_delta_log").glob("*.json")):
        if not (secondary / "_delta_log" / f.name).exists():
            shutil.copy2(f, secondary / "_delta_log" / f.name)
    return copied


def rows(p, version=None):
    return DeltaTable(str(p), version=version).to_pyarrow_dataset().count_rows()


for b in batches:
    write_deltalake(str(primary), b, mode="append")
    replicate()
print(f"  primary v{DeltaTable(str(primary)).version()}: {rows(primary):,} rows; "
      f"secondary v{DeltaTable(str(secondary)).version()}: {rows(secondary):,} rows")

print("\n  1) A buggy job overwrites the table with one city's data:")
write_deltalake(str(primary), ev[ev["city"] == "Pune"].reset_index(drop=True), mode="overwrite")
replicate()
print(f"     primary {rows(primary):,} rows, secondary {rows(secondary):,} rows  <- the bad write was replicated")
t0 = time.perf_counter()
dt = DeltaTable(str(primary))
dt.restore(dt.version() - 1)
t_restore = time.perf_counter() - t0
replicate()
print(f"     RESTORE to the previous version: primary {rows(primary):,} rows in {t_restore * 1000:.0f} ms "
      f"(metadata only); secondary {rows(secondary):,}")
assert rows(primary) == len(ev) == rows(secondary)
print("     Replication protects against losing a region, NOT against bad writes. Versions/backups do that,")
print("     so retention of old versions (VACUUM settings) is part of the DR plan.")

print("\n  2) Region A is lost while the replicator is 1 commit behind:")
write_deltalake(str(primary), ev.head(500).assign(event_id=lambda d: d["event_id"] + 10**6), mode="append")
lost_commit_rows = 500
shutil.rmtree(base / "region_a")                                          # the disaster
t0 = time.perf_counter()
served = rows(secondary)
t_fail = time.perf_counter() - t0
print(f"     secondary serves {served:,} rows (v{DeltaTable(str(secondary)).version()}) after {t_fail * 1000:.0f} ms;"
      f" lost: the last commit ({lost_commit_rows} rows)")
print("     RPO = the replication lag at the moment of failure. Those 500 rows must be replayed from the")
print("     source (Kafka retention, Ch 13), which is why source retention must be longer than replication lag.")
print("     RTO in real life is dominated by people and DNS/config changes, not by this read: rehearse it.")

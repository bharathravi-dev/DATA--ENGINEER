"""Lab 02: the batch design for 1B events/day, scaled down 1,000x (1M events/day, 3 days) with DuckDB + Parquet.
Shows: date-partitioned layout, idempotent partition overwrite, dedup on event_id, late events landing in an older
partition, and the small-file problem with its fix (compaction)."""
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb  # noqa: E402
import pandas as pd  # noqa: E402

from common import WORK, click_frame, title  # noqa: E402

LAKE = WORK / "lab02"
shutil.rmtree(LAKE, ignore_errors=True)
(LAKE / "landing").mkdir(parents=True)
con = duckdb.connect()

title("1. landing: raw files as the app servers write them (scaled: 1M events/day instead of 1B)")
N = 1_000_000
frames = [click_frame(N, d, seed=d, late_fraction=0.02, dup_fraction=0.01) for d in (1, 2, 3)]
raw = pd.concat(frames, ignore_index=True)
raw["ingest_date"] = raw.ingest_time.dt.date.astype(str)
for d, g in raw.groupby("ingest_date"):
    for i, chunk in enumerate(range(0, len(g), 20_000)):                         # many small files, like real landing zones
        g.iloc[chunk:chunk + 20_000].to_parquet(LAKE / "landing" / f"{d}_{i:04d}.parquet", index=False)
files = list((LAKE / "landing").glob("*.parquet"))
print(f"  {len(raw):,} events (1% duplicates from client retries, 2% arrive 1-30 hours late) in {len(files)} small files")

title("2. the daily job: read one ingest day, dedupe, write by EVENT date, overwrite only those partitions")
con.execute(f"CREATE VIEW landing AS SELECT * FROM read_parquet('{LAKE}/landing/*.parquet')")


processed_through = "0000-00-00"                                             # high-water mark of ingest days done


def run_day(ingest_date):
    """Idempotent: recompute every event-date partition touched by this ingest day from ALL landed data up to the
    high-water mark. (Using only data up to ingest_date would make a rerun of an old day drop later arrivals.)"""
    global processed_through
    processed_through = max(processed_through, ingest_date)
    touched = sorted(r[0] for r in con.execute("SELECT DISTINCT CAST(event_time AS DATE)::VARCHAR FROM landing WHERE ingest_date = ?",
                                         [ingest_date]).fetchall())
    for ed in touched:
        out = LAKE / "silver" / f"event_date={ed}"
        tmp = LAKE / "silver" / f"_tmp_event_date={ed}"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        con.execute(f"""COPY (SELECT * EXCLUDE (rn) FROM (
                          SELECT *, row_number() OVER (PARTITION BY event_id ORDER BY ingest_time) AS rn
                          FROM landing WHERE CAST(event_time AS DATE) = DATE '{ed}' AND ingest_date <= '{processed_through}')
                        WHERE rn = 1 ORDER BY city, event_time)
                        TO '{tmp}/part-0.parquet' (FORMAT parquet, COMPRESSION zstd)""")
        shutil.rmtree(out, ignore_errors=True)                                  # swap: readers see old or new, not half
        tmp.rename(out)
    return touched


for d in sorted(raw.ingest_date.unique()):
    print(f"  ingest {d}: rewrote event-date partitions {run_day(d)}")
silver = f"read_parquet('{LAKE}/silver/*/*.parquet', hive_partitioning = true)"
c1 = con.execute(f"SELECT event_date, count(*) FROM {silver} GROUP BY 1 ORDER BY 1").fetchall()
print("  silver rows per event date:", [(str(a), b) for a, b in c1])

title("3. rerun a day (the job failed halfway, or someone clicked retry): nothing changes")
run_day("2026-03-02")
c2 = con.execute(f"SELECT event_date, count(*) FROM {silver} GROUP BY 1 ORDER BY 1").fetchall()
print(f"  same counts after rerun: {c1 == c2}")
dups = con.execute(f"SELECT count(*) - count(DISTINCT event_id) FROM {silver}").fetchone()[0]
print(f"  duplicate event_ids in silver: {dups}; distinct events in landing: {raw.event_id.nunique():,}")
assert c1 == c2 and dups == 0
print("  Trap avoided: a rerun of 03-02 that read only data ingested up to 03-02 would silently drop the late events")
print("  that arrived on 03-03 and 03-04. The job reads everything up to the high-water mark instead.")

title("4. late data: events from 03-01 that arrived on 03-02 are in the 03-01 partition")
late = con.execute(f"""SELECT count(*) FROM {silver} WHERE event_date = '2026-03-01'
                       AND CAST(ingest_time AS DATE) = DATE '2026-03-02'""").fetchone()[0]
print(f"  {late:,} events with event_date 2026-03-01 were ingested on 2026-03-02: the 03-02 run rewrote partition 03-01 too")
assert late > 0
print("  Partition by EVENT date for analytics, track INGEST date for processing; reprocess touched partitions.")

title("5. small files: query the landing zone vs the compacted silver table")
t = time.time()
for _ in range(3):
    con.execute("SELECT city, count(*) FROM landing GROUP BY city").fetchall()
t_small = (time.time() - t) / 3
t = time.time()
for _ in range(3):
    con.execute(f"SELECT city, count(*) FROM {silver} GROUP BY city").fetchall()
t_big = (time.time() - t) / 3
nsilver = len(list((LAKE / "silver").glob("*/*.parquet")))
print(f"  landing: {len(files)} files, {t_small * 1000:.0f} ms per query; silver: {nsilver} files, {t_big * 1000:.0f} ms per query")
print("  At 1B events/day the landing zone can be 100k+ files a day: each costs a list/open/footer read. Compact to")
print("  ~128 MB-1 GB files (Delta OPTIMIZE, auto-compaction, Iceberg rewrite_data_files) and cluster on query keys.")

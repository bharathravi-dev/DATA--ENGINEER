"""Lab 02 (lesson 03): a data layout that survives 10x growth.

A. Partition schemes at 1x, 10x and 100x: partitions per day and MB per partition (the small-file test).
B. Measured: row-group skipping for "one restaurant, last 30 days" with random vs sorted (clustered) files.
C. Why partitioning by a high-cardinality column explodes the file count.
"""
import random
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from common import WORK, title

BYTES_PER_ORDER_ROW = 28 * 2          # measured in lab 01: ~28 B/event in zstd Parquet, ~2 events per order
TARGET_MIN_MB = 128                    # below this per partition, you're making small files

title("A. Partition schemes vs scale (orders table only)")
schemes = {   # name: partitions created per day as a function of scale
    "date":                  lambda cities, rest: 1,
    "date + city":           lambda cities, rest: cities,
    "date + hour":           lambda cities, rest: 24,
    "date + restaurant_id":  lambda cities, rest: rest,
}
SCALES = {"1x (1M/day, 6 cities)": (1_000_000, 6, 5_000), "10x (10M/day, 40 cities)": (10_000_000, 40, 50_000),
          "100x (100M/day, 200 cities)": (100_000_000, 200, 300_000)}
print(f"  {'scheme':<22}" + "".join(f"{s:>30}" for s in SCALES))
for name, f in schemes.items():
    cells = []
    for orders, cities, rest in SCALES.values():
        parts = f(cities, rest)
        mb = orders * BYTES_PER_ORDER_ROW / parts / 1e6
        flag = "small!" if mb < TARGET_MIN_MB else "ok"
        cells.append(f"{parts:>7,} x {mb:>9,.1f} MB {flag:>6}")
    print(f"  {name:<22}" + "".join(f"{c:>30}" for c in cells))
print("  At 1x even daily partitions are small: don't partition yet (or use month) and rely on clustering.")
print("  'date' becomes right at 10x and stays fine at 100x. City and hour stay too small until ~100x;")
print("  restaurant_id never works. Partition coarse, and CLUSTER inside files for everything else.")

title("B. Measured: clustering inside files lets readers skip row groups")
rng = np.random.default_rng(4)
N = 2_000_000
tbl = pa.table({
    "order_id": np.arange(N),
    "day": rng.integers(0, 30, N).astype("int32"),
    "restaurant_id": rng.integers(1, 5_001, N).astype("int32"),
    "amount": rng.uniform(100, 1500, N).round(2),
})
d = WORK / "lab02"
shutil.rmtree(d, ignore_errors=True)
d.mkdir(parents=True)
layouts = {
    "random order": tbl,
    "sorted by restaurant_id": tbl.sort_by("restaurant_id"),
    "sorted by (day, restaurant_id)": tbl.sort_by([("day", "ascending"), ("restaurant_id", "ascending")]),
}
con = duckdb.connect()
print(f"  {'layout':<32} {'row groups':>10} {'scanned (rid=1234)':>19} {'scanned (day=7,rid=1234)':>25} {'query ms':>9}")
for name, t in layouts.items():
    p = d / (name.replace(" ", "_").replace("(", "").replace(")", "").replace(",", "") + ".parquet")
    pq.write_table(t, p, row_group_size=20_000, compression="zstd")
    md = pq.ParquetFile(p).metadata
    rid_col = t.schema.get_field_index("restaurant_id")
    day_col = t.schema.get_field_index("day")
    hit1 = hit2 = 0
    for i in range(md.num_row_groups):
        rg = md.row_group(i)
        r = rg.column(rid_col).statistics
        dy = rg.column(day_col).statistics
        if r.min <= 1234 <= r.max:
            hit1 += 1
            if dy.min <= 7 <= dy.max:
                hit2 += 1
    best = 1e9
    for _ in range(5):
        t0 = time.perf_counter()
        con.execute(f"SELECT SUM(amount) FROM '{p}' WHERE restaurant_id = 1234").fetchone()
        best = min(best, time.perf_counter() - t0)
    print(f"  {name:<32} {md.num_row_groups:>10} {hit1:>10} ({hit1 / md.num_row_groups:4.0%}) "
          f"{hit2:>16} ({hit2 / md.num_row_groups:4.0%}) {best * 1000:>9.1f}")
print("  Random order: every row group's min..max covers restaurant 1234, so nothing can be skipped.")
print("  Sorted: one or two row groups. This is what Z-ORDER / liquid clustering do for you (Ch 7 lessons 10-11),")
print("  and it keeps working at 10x because it doesn't create more partitions. Note the (day, restaurant_id)")
print("  sort only helps queries that filter on day first: a linear sort serves its leading column. Z-order")
print("  and liquid clustering interleave columns so both filters skip reasonably well.")

title("C. Partitioning by restaurant_id: the file explosion")
for rest, days in [(5_000, 365), (50_000, 365), (50_000, 365 * 3)]:
    files = rest * days
    print(f"  {rest:>7,} restaurants x {days:>5,} days = {files:>12,} directories (at least one file each)")
print("  Object-store listing, Delta log size and planning time all grow with file count. At tens of")
print("  millions of files, query planning alone takes minutes. (A real cluster limit; not reproduced here.)")

"""Lab 01: why cloud warehouses partition and cluster. Snowflake micro-partitions, BigQuery partitions/clusters and
Delta/Parquet files all keep min/max statistics per block; a filter skips blocks whose range can't match.
Here: 1.2M FoodRun orders in Parquet row groups (blocks of 50k rows), written in arrival order (dates mixed, as after
backfills and late events) and clustered (sorted by date, city),
and the bytes a query would scan (BigQuery bills on-demand queries by bytes scanned)."""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import HERE  # noqa: E402

OUT = HERE / "work" / "pruning"
OUT.mkdir(parents=True, exist_ok=True)
rng = random.Random(1)
cities = ["Pune", "Chennai", "Mumbai", "Delhi", "Bengaluru", "Hyderabad", "Kolkata", "Jaipur"]
n = 1_200_000
days = [date(2026, 3, 1) + timedelta(days=i) for i in range(30)]
tbl = pa.table({
    "order_id": pa.array(range(n), pa.int64()),
    "order_date": pa.array([rng.choice(days) for _ in range(n)]),              # late/backfilled data: dates mixed up
    "city": pa.array([rng.choice(cities) for _ in range(n)]),
    "amount": pa.array([rng.uniform(80, 1500) for _ in range(n)]),
    "notes": pa.array(["x" * rng.randint(20, 60) for _ in range(n)]),           # a wide column nobody queries
})
pq.write_table(tbl, OUT / "unsorted.parquet", row_group_size=50_000)
pq.write_table(tbl.sort_by([("order_date", "ascending"), ("city", "ascending")]), OUT / "clustered.parquet", row_group_size=50_000)


def scan_cost(path, columns, pred):
    """Row groups whose min/max could match, and the bytes of the needed columns in them (what an engine reads)."""
    md = pq.ParquetFile(path).metadata
    names = [md.schema.column(i).name for i in range(md.num_columns)]
    groups = bytes_ = 0
    for g in range(md.num_row_groups):
        rg = md.row_group(g)
        st = {names[c]: rg.column(c).statistics for c in range(md.num_columns)}
        if pred(st):
            groups += 1
            bytes_ += sum(rg.column(names.index(c)).total_compressed_size for c in columns)
    total = sum(md.row_group(g).total_byte_size for g in range(md.num_row_groups))
    return groups, md.num_row_groups, bytes_, total


def in_range(st, col, v):
    return st[col].min <= v <= st[col].max


queries = {
    "SELECT * (all columns, no filter)": (["order_id", "order_date", "city", "amount", "notes"], lambda st: True),
    "SELECT sum(amount) (one column)": (["amount"], lambda st: True),
    "... WHERE order_date = '2026-03-15'": (["amount", "order_date"], lambda st: in_range(st, "order_date", date(2026, 3, 15))),
    "... WHERE order_date = '2026-03-15' AND city = 'Pune'": (["amount", "order_date", "city"],
                                                            lambda st: in_range(st, "order_date", date(2026, 3, 15)) and in_range(st, "city", "Pune")),
}
TIB = 1024 ** 4
print(f"{'query':58s} {'layout':10s} {'row groups':>11s} {'MB scanned':>11s}")
for qname, (cols, pred) in queries.items():
    for layout in ["unsorted", "clustered"]:
        g, ng, b, total = scan_cost(OUT / f"{layout}.parquet", cols, pred)
        print(f"{qname:58s} {layout:10s} {g:>5d} / {ng:<4d} {b / 1e6:>10.1f}")
print(f"\nAt BigQuery on-demand pricing (USD 6.25 per TiB scanned, ⚠️ VERIFY current price), scanning 1 TiB vs the")
print("clustered date+city slice above is the difference between dollars and fractions of a cent per query.")
print("Columnar storage skips unneeded columns; partitioning/clustering skips blocks. Both cut cost and time.")

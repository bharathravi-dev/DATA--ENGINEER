"""Lab 05 (lesson 05): the same table in Delta Lake and Apache Iceberg, side by side.

Both are 'Parquet files + a metadata layer'. We do the same four things to each:
create, append, add a column (schema evolution), time travel; then look at the files on disk.
Delta via delta-rs (deltalake), Iceberg via pyiceberg with a local SQLite catalog. No Spark, no cloud.
Hudi is not run here (no lightweight Python writer): see the lesson.
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pyarrow as pa
import pyarrow.compute as pc
from common import WORK, order_events, title

base = WORK / "lab05"
shutil.rmtree(base, ignore_errors=True)
base.mkdir(parents=True)

ev = [e for e in order_events(3_000, seed=51, days=1) if e["type"] == "placed"]
cols = ["order_id", "restaurant_id", "city", "amount"]
batch1 = pa.table({c: [e[c] for e in ev[:2000]] for c in cols})
batch2 = pa.table({c: [e[c] for e in ev[2000:]] for c in cols})
batch3 = batch2.slice(0, 50).append_column("tip", pa.array([10.0] * 50))
print(f"batch1 {batch1.num_rows} rows, batch2 {batch2.num_rows} rows, batch3 {batch3.num_rows} rows with new column 'tip'")


def tree(root):
    for p in sorted(Path(root).rglob("*")):
        if p.is_file():
            print(f"    {p.relative_to(root)}  ({p.stat().st_size:,} B)")


# ------------------------------------------------------------------ Delta
title("Delta Lake (delta-rs)")
from deltalake import DeltaTable, write_deltalake

dpath = str(base / "delta_orders")
write_deltalake(dpath, batch1)
write_deltalake(dpath, batch2, mode="append")
write_deltalake(dpath, batch3, mode="append", schema_mode="merge")
dt = DeltaTable(dpath)
print(f"  version {dt.version()}, rows now {dt.to_pyarrow_dataset().to_table().num_rows}, columns {dt.schema().to_arrow().names}")
print(f"  time travel to version 0: {DeltaTable(dpath, version=0).to_pyarrow_dataset().to_table().num_rows} rows")
for h in reversed(list(dt.history())):
    print(f"   v{h['version']}: {h['operation']}")
print("  files on disk:")
tree(dpath)

# ------------------------------------------------------------------ Iceberg
title("Apache Iceberg (pyiceberg + SQLite catalog)")
from pyiceberg.catalog.sql import SqlCatalog
from pyiceberg.types import DoubleType

wh = base / "iceberg_warehouse"
wh.mkdir()
cat = SqlCatalog("local", uri=f"sqlite:///{base}/iceberg_catalog.db", warehouse=f"file://{wh}")
cat.create_namespace("foodrun")
t = cat.create_table("foodrun.orders", schema=batch1.schema)
t.append(batch1)
snap1 = t.current_snapshot().snapshot_id
t.append(batch2)
with t.update_schema() as u:                      # explicit schema evolution: Iceberg tracks columns by ID
    u.add_column("tip", DoubleType())
t = cat.load_table("foodrun.orders")
t.append(batch3)
t = cat.load_table("foodrun.orders")
print(f"  {len(t.snapshots())} snapshots, rows now {t.scan().to_arrow().num_rows}, "
      f"columns {[f.name for f in t.schema().fields]}")
print(f"  time travel to first snapshot: {t.scan(snapshot_id=snap1).to_arrow().num_rows} rows")
for s in t.snapshots():
    print(f"   snapshot {s.snapshot_id}: {s.summary.operation.value}, added rows "
          f"{s.summary.additional_properties.get('added-records')}")
old = t.scan(snapshot_id=snap1).to_arrow()
print(f"  old snapshot read with today's schema still works: columns {old.column_names}")
print("  catalog: a pointer table in SQLite says where the current metadata.json is:")
import sqlite3
for row in sqlite3.connect(base / "iceberg_catalog.db").execute(
        "SELECT table_namespace, table_name, metadata_location FROM iceberg_tables"):
    print(f"    {row[0]}.{row[1]} -> .../{row[2].split('iceberg_warehouse/')[1]}")
print("  files on disk:")
tree(wh)

title("Same data, same answers")
d_sum = round(pc.sum(dt.to_pyarrow_dataset().to_table()["amount"]).as_py(), 2)
i_sum = round(pc.sum(t.scan().to_arrow()["amount"]).as_py(), 2)
print(f"  total amount: Delta {d_sum:,.2f}  Iceberg {i_sum:,.2f}")
assert d_sum == i_sum
print("  Data files are plain Parquet in both. The difference is the metadata layer:")
print("  Delta = ordered JSON commit log in _delta_log/; Iceberg = metadata.json -> manifest list -> manifests,")
print("  with a catalog holding the pointer to the current metadata file.")

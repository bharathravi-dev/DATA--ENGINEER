"""Lab for lesson 14: Apache Iceberg basics with PyIceberg (no Spark, no Java).

Prints:
  1. a table with HIDDEN partitioning: day(order_ts). Queries filter on order_ts, never on a
     separate "date" column, and Iceberg still prunes.
  2. the metadata tree: metadata.json -> manifest list (snap-*.avro) -> manifests -> data files
  3. snapshots, and time travel to the first snapshot
  4. schema evolution: add a column; old files are not rewritten
The catalog is a small SQLite file. In real life it would be Glue, Unity Catalog,
Polaris, Nessie, a REST catalog, Hive Metastore...
"""
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pyarrow as pa
from pyiceberg.catalog.sql import SqlCatalog
from pyiceberg.expressions import EqualTo, GreaterThanOrEqual, LessThan, And
from pyiceberg.partitioning import PartitionField, PartitionSpec
from pyiceberg.schema import Schema
from pyiceberg.transforms import DayTransform
from pyiceberg.types import (IntegerType, LongType, NestedField, StringType, TimestampType)

from common import START, fresh_dir, human, make_orders

root = fresh_dir("lab14")
warehouse = os.path.join(root, "warehouse")
os.makedirs(warehouse)
catalog = SqlCatalog("foodrun", uri="sqlite:///%s/catalog.db" % root, warehouse="file://" + warehouse)
catalog.create_namespace("sales")

schema = Schema(
    NestedField(1, "order_id", LongType(), required=False),
    NestedField(2, "order_ts", TimestampType(), required=False),
    NestedField(3, "city", StringType(), required=False),
    NestedField(4, "status", StringType(), required=False),
    NestedField(5, "total_amount", IntegerType(), required=False),
)
# Partition by the DAY of order_ts. Nobody has to add or fill an order_date column.
spec = PartitionSpec(PartitionField(source_id=2, field_id=1000, transform=DayTransform(), name="order_day"))
table = catalog.create_table("sales.orders", schema=schema, partition_spec=spec)

ARROW = pa.schema([("order_id", pa.int64()), ("order_ts", pa.timestamp("us")), ("city", pa.string()),
                   ("status", pa.string()), ("total_amount", pa.int32())])


def batch(day, n, first_id, seed):
    rows = make_orders(n, day=day, first_id=first_id, seed=seed)
    return pa.Table.from_pylist([{k: r[k] for k in ARROW.names} for r in rows], schema=ARROW)


def tree(path):
    out = []
    for dirpath, _, files in os.walk(path):
        for f in sorted(files):
            full = os.path.join(dirpath, f)
            out.append((os.path.relpath(full, path), os.path.getsize(full)))
    return sorted(out)


# ------------------------------------------------------------------ 1
print("== 1. Hidden partitioning: day(order_ts) ==")
table.append(batch(START, 1000, 1, 7))                                   # snapshot 1: 1 March
table.append(batch(START + dt.timedelta(days=1), 1000, 1001, 8))         # snapshot 2: 2 March
print("    partition spec:", table.spec())
day1 = And(GreaterThanOrEqual("order_ts", "2026-03-01T00:00:00"), LessThan("order_ts", "2026-03-02T00:00:00"))
scan = table.scan(row_filter=day1)
tasks = list(scan.plan_files())
print("    filter on order_ts for 1 March -> data files to read: %d of %d" % (
    len(tasks), len(list(table.scan().plan_files()))))
print("    rows:", scan.to_arrow().num_rows)

# ------------------------------------------------------------------ 2
print()
print("== 2. The files on disk ==")
tdir = os.path.join(warehouse, "sales", "orders")
if not os.path.isdir(tdir):
    tdir = [os.path.join(warehouse, d) for d in os.listdir(warehouse)][0]
for rel, size in tree(tdir):
    print("    %-70s %s" % (rel[:70], human(size)))
meta = json.load(open(table.metadata_location.replace("file://", "")))
print("    metadata.json keys:", sorted(meta)[:12], "...")
print("    format-version:", meta["format-version"], "| current-snapshot-id:", meta["current-snapshot-id"])

# ------------------------------------------------------------------ 3
print()
print("== 3. Snapshots and time travel ==")
for s in table.snapshots():
    print("    snapshot %d  op=%s  added-records=%s  total-records=%s  manifest-list=%s" % (
        s.snapshot_id, s.summary.operation.value, s.summary.get("added-records"),
        s.summary.get("total-records"), os.path.basename(s.manifest_list)))
first = table.snapshots()[0].snapshot_id
print("    rows now:", table.scan().to_arrow().num_rows,
      "| rows at first snapshot:", table.scan(snapshot_id=first).to_arrow().num_rows)

# ------------------------------------------------------------------ 4
print()
print("== 4. Schema evolution: add a column ==")
with table.update_schema() as upd:
    upd.add_column("tip_amount", IntegerType())
print("    schema now:", [f.name for f in table.schema().fields])
files_before = {r for r, _ in tree(tdir) if r.endswith(".parquet")}
t = table.scan(row_filter=EqualTo("order_id", 1)).to_arrow().to_pylist()[0]
print("    old row reads tip_amount as:", t["tip_amount"])
print("    parquet files rewritten by ADD COLUMN: %d" % len(files_before - {r for r, _ in tree(tdir) if r.endswith(".parquet")}))
print("    snapshots after schema change: %d (schema changes make new metadata, not new data)" % len(table.snapshots()))

"""Lab for lessons 01 and 02: the same 200,000 orders in CSV, JSON, Avro, ORC and Parquet.

Prints:
  1. how 3 orders are laid out row-by-row vs column-by-column
  2. the file size of each format
  3. how much of each file must be read to answer "total revenue" (needs ONE column)
No Spark needed: pyarrow + fastavro only.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fastavro
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
import pyarrow.json as pajson
import pyarrow.orc as paorc
import pyarrow.parquet as pq

from common import fresh_dir, human, make_orders

N = 200_000
out = fresh_dir("lab01")
rows = make_orders(N)
table = pa.Table.from_pylist(rows)

# ---------------------------------------------------------------- 1. layout
print("== 1. Row layout vs column layout (first 3 orders, 4 columns) ==")
cols = ["order_id", "city", "status", "total_amount"]
small = rows[:3]
print("ROW-oriented (CSV, JSON, Avro): one order after another")
for r in small:
    print("   ", " | ".join(str(r[c]) for c in cols))
print("COLUMN-oriented (Parquet, ORC): one column after another")
for c in cols:
    print("    %-13s" % c, " | ".join(str(r[c]) for r in small))
print()

# ---------------------------------------------------------------- 2. write
paths = {}

paths["CSV"] = os.path.join(out, "orders.csv")
pacsv.write_csv(table, paths["CSV"])

paths["JSON (lines)"] = os.path.join(out, "orders.json")
with open(paths["JSON (lines)"], "w") as f:
    for r in rows:
        f.write(json.dumps(r, default=str) + "\n")

avro_schema = fastavro.parse_schema({
    "type": "record", "name": "Order", "fields": [
        {"name": "order_id", "type": "long"},
        {"name": "order_ts", "type": {"type": "long", "logicalType": "timestamp-millis"}},
        {"name": "order_date", "type": {"type": "int", "logicalType": "date"}},
        {"name": "city", "type": "string"},
        {"name": "restaurant_id", "type": "int"},
        {"name": "customer_id", "type": "int"},
        {"name": "status", "type": "string"},
        {"name": "payment_method", "type": "string"},
        {"name": "items", "type": "int"},
        {"name": "total_amount", "type": "int"},
    ]})
paths["Avro"] = os.path.join(out, "orders.avro")
with open(paths["Avro"], "wb") as f:
    fastavro.writer(f, avro_schema, rows, codec="null")
paths["Avro + deflate"] = os.path.join(out, "orders_deflate.avro")
with open(paths["Avro + deflate"], "wb") as f:
    fastavro.writer(f, avro_schema, rows, codec="deflate")

paths["ORC (zstd)"] = os.path.join(out, "orders.orc")
paorc.write_table(table, paths["ORC (zstd)"], compression="zstd")

paths["Parquet (snappy)"] = os.path.join(out, "orders.parquet")
pq.write_table(table, paths["Parquet (snappy)"])  # snappy is pyarrow's default

print("== 2. File size for %s orders ==" % format(N, ","))
csv_size = os.path.getsize(paths["CSV"])
print("%-18s %12s %10s" % ("format", "size", "vs CSV"))
for name, p in paths.items():
    s = os.path.getsize(p)
    print("%-18s %12s %9.0f%%" % (name, human(s), 100.0 * s / csv_size))
print()


# ---------------------------------------------------------------- 3. read one column
def from_csv():
    return pc.sum(pacsv.read_csv(paths["CSV"]).column("total_amount")).as_py()


def from_json():
    return pc.sum(pajson.read_json(paths["JSON (lines)"]).column("total_amount")).as_py()


def from_avro():
    with open(paths["Avro"], "rb") as f:
        return sum(rec["total_amount"] for rec in fastavro.reader(f))


def from_orc():
    t = paorc.read_table(paths["ORC (zstd)"], columns=["total_amount"])
    return pc.sum(t.column("total_amount")).as_py()


def from_parquet():
    t = pq.read_table(paths["Parquet (snappy)"], columns=["total_amount"])
    return pc.sum(t.column("total_amount")).as_py()


meta = pq.ParquetFile(paths["Parquet (snappy)"]).metadata
col_idx = meta.schema.names.index("total_amount")
pq_col_bytes = sum(meta.row_group(i).column(col_idx).total_compressed_size for i in range(meta.num_row_groups))

print("== 3. SELECT SUM(total_amount): needs 1 of 10 columns ==")
print("%-18s %16s %s" % ("format", "answer", "  bytes the reader must go through"))
for name, fn, need in [
    ("CSV", from_csv, "the whole file: " + human(os.path.getsize(paths["CSV"]))),
    ("JSON (lines)", from_json, "the whole file: " + human(os.path.getsize(paths["JSON (lines)"]))),
    ("Avro", from_avro, "the whole file: " + human(os.path.getsize(paths["Avro"]))),
    ("ORC (zstd)", from_orc, "only the total_amount streams"),
    ("Parquet (snappy)", from_parquet, "only the total_amount column: %s (%.0f%% of the file)"
     % (human(pq_col_bytes), 100.0 * pq_col_bytes / os.path.getsize(paths["Parquet (snappy)"]))),
]:
    print("%-18s %16s   %s" % (name, format(fn(), ","), need))

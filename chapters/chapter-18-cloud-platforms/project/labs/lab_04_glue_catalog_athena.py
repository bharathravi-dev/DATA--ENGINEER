"""Lab 04: the AWS Glue Data Catalog and Athena-style querying, on moto.
A crawler-like step discovers partitions under S3 and registers them in the catalog; a query engine (here pyarrow,
standing in for Athena/Spark/Redshift Spectrum) asks the catalog which partitions match and reads only those.
Athena bills on bytes scanned, like BigQuery on-demand (Chapter 17)."""
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import pyarrow.dataset as ds

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import aws, reset_aws, s3fs, seed_curated  # noqa: E402

reset_aws()
s3, glue = aws("s3"), aws("glue")
B = "foodrun-lake-dev"
s3.create_bucket(Bucket=B, CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
days = [date(2026, 3, 1) + timedelta(days=i) for i in range(14)]
rows = seed_curated(s3, B, days)
print(f"== {len(rows):,} orders written to s3://{B}/curated/orders/ (14 days x 5 cities) ==")

print("\n== 1. catalog: database + table definition (schema, format, location, partition keys) ==")
glue.create_database(DatabaseInput={"Name": "foodrun_curated", "Description": "Curated FoodRun tables"})
cols = [{"Name": n, "Type": t} for n, t in [("order_id", "bigint"), ("restaurant_id", "bigint"), ("amount", "double"),
                                             ("status", "string"), ("ordered_at", "string")]]
storage = {"Columns": cols, "Location": f"s3://{B}/curated/orders/",
           "InputFormat": "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat",
           "OutputFormat": "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat",
           "SerdeInfo": {"SerializationLibrary": "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"}}
glue.create_table(DatabaseName="foodrun_curated", TableInput={
    "Name": "orders", "TableType": "EXTERNAL_TABLE", "Parameters": {"classification": "parquet"},
    "StorageDescriptor": storage, "PartitionKeys": [{"Name": "order_date", "Type": "string"}, {"Name": "city", "Type": "string"}]})
t = glue.get_table(DatabaseName="foodrun_curated", Name="orders")["Table"]
print("    table:", t["Name"], "| columns:", [c["Name"] for c in t["StorageDescriptor"]["Columns"]],
      "| partition keys:", [p["Name"] for p in t["PartitionKeys"]])
print("    partitions registered so far:", len(glue.get_partitions(DatabaseName="foodrun_curated", TableName="orders")["Partitions"]))
print("    -> a query now would find NO data: files exist, but the catalog doesn't know the partitions")

print("\n== 2. 'crawl': list S3 prefixes and register missing partitions (what a Glue crawler or MSCK REPAIR does) ==")
pat = re.compile(r"curated/orders/order_date=([^/]+)/city=([^/]+)/")
found = set()
for page in s3.get_paginator("list_objects_v2").paginate(Bucket=B, Prefix="curated/orders/"):
    for o in page.get("Contents", []):
        m = pat.match(o["Key"])
        if m:
            found.add(m.groups())
inputs = [{"Values": [d, c], "StorageDescriptor": dict(storage, Location=f"s3://{B}/curated/orders/order_date={d}/city={c}/")}
          for d, c in sorted(found)]
for i in range(0, len(inputs), 100):                       # API limit: 100 partitions per call
    glue.batch_create_partition(DatabaseName="foodrun_curated", TableName="orders", PartitionInputList=inputs[i:i + 100])
parts = glue.get_partitions(DatabaseName="foodrun_curated", TableName="orders")["Partitions"]
print(f"    registered {len(parts)} partitions, e.g. {parts[0]['Values']} -> {parts[0]['StorageDescriptor']['Location']}")
print("    Alternatives: partition projection (Athena computes partitions from a pattern, no catalog entries),")
print("    or table formats (Iceberg/Delta) that track files in their own metadata, no partition registration at all.")

print("\n== 3. query: ask the catalog for matching partitions, read only those (Athena-style) ==")
TB = 1024 ** 4


def query(expr, pred):
    sel = [p for p in parts if pred(*p["Values"])]
    fs = s3fs()
    paths = [f"{B}/" + p["StorageDescriptor"]["Location"].split(f"s3://{B}/", 1)[1] + "part-0.parquet" for p in sel]
    dset = ds.dataset(paths, filesystem=fs, format="parquet")
    tbl = dset.to_table(columns=["amount", "status"])
    scanned = sum(fs.get_file_info(p).size for p in paths)
    rev = sum(a for a, s in zip(tbl["amount"].to_pylist(), tbl["status"].to_pylist()) if s == "delivered")
    print(f"    {expr:52s} partitions {len(sel):>3d}/{len(parts)}  scanned {scanned / 1e6:6.2f} MB  revenue {rev:>14,.2f}")
    return rev, scanned


query("SELECT sum(amount) ... (no filter)", lambda d, c: True)
r, b = query("... WHERE order_date = '2026-03-10'", lambda d, c: d == "2026-03-10")
r2, _ = query("... WHERE order_date = '2026-03-10' AND city = 'Pune'", lambda d, c: d == "2026-03-10" and c == "Pune")
truth = sum(x["amount"] for x in rows if x["status"] == "delivered" and x["ordered_at"].startswith("2026-03-10") and x["city"] == "Pune")
print(f"    check vs Python on the source rows (2026-03-10, Pune): {truth:,.2f} -> match: {abs(truth - r2) < 0.01}")
print("    Athena: about USD 5 per TB scanned, 10 MB minimum per query ⚠️ VERIFY. Parquet + partitions + selecting only")
print("    needed columns are what keep it cheap; CSV/JSON scans every byte of every file.")
print("""
Glue jobs (serverless Spark) and EMR (managed Spark/Hadoop clusters, EMR Serverless, EMR on EKS) read the same
catalog: spark.sql("SELECT ... FROM foodrun_curated.orders") works once the cluster uses Glue as its metastore.
See the NOT RUN job script in lesson 04.""")

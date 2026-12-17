"""Lab 02: S3 for data lakes, on moto (a local S3 emulator):
partitioned (Hive-style) layout, why small files hurt, storage classes, lifecycle rules, versioning, and
partition pruning when an engine reads the layout."""
import io
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.dataset as ds
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import aws, orders, reset_aws, s3fs  # noqa: E402

reset_aws()
s3 = aws("s3")
B = "foodrun-lake-dev"
s3.create_bucket(Bucket=B, CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
s3.put_public_access_block(Bucket=B, PublicAccessBlockConfiguration={k: True for k in
                           ["BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets"]})
s3.put_bucket_encryption(Bucket=B, ServerSideEncryptionConfiguration={"Rules": [
    {"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "aws:kms"}, "BucketKeyEnabled": True}]})
print(f"== bucket {B}: public access blocked, default SSE-KMS encryption ==")

print("\n== 1. layout: raw JSON as it lands, curated Parquet partitioned by date and city ==")
days = [date(2026, 3, 1) + timedelta(days=i) for i in range(10)]
for d in days:
    rows = orders(d, 2000)
    s3.put_object(Bucket=B, Key=f"raw/orders/ingest_date={d}/orders_{d}.json", Body="\n".join(json.dumps(r) for r in rows).encode())
    tbl = pa.Table.from_pylist(rows)
    for city in sorted(set(tbl["city"].to_pylist())):
        part = tbl.filter(pa.compute.equal(tbl["city"], city)).drop_columns(["city"])
        buf = io.BytesIO(); pq.write_table(part, buf)
        s3.put_object(Bucket=B, Key=f"curated/orders/order_date={d}/city={city}/part-0.parquet", Body=buf.getvalue(),
                      StorageClass="STANDARD")
keys = [o["Key"] for p in s3.get_paginator("list_objects_v2").paginate(Bucket=B) for o in p.get("Contents", [])]
print(f"    {len(keys)} objects, e.g.")
for k in [k for k in keys if k.startswith("raw")][:2] + [k for k in keys if k.startswith("curated")][:2]:
    print("     ", k)
print("    S3 has no folders: 'raw/orders/ingest_date=2026-03-01/' is just a key prefix. List by prefix + delimiter:")
r = s3.list_objects_v2(Bucket=B, Prefix="curated/orders/", Delimiter="/")
print("     ", [p["Prefix"] for p in r["CommonPrefixes"]][:3], "...")

print("\n== 2. an engine reads the layout and prunes partitions from the path ==")
dataset = ds.dataset(f"{B}/curated/orders", filesystem=s3fs(), format="parquet", partitioning="hive")
print("    schema from paths + files:", dataset.schema.names)
flt = (ds.field("order_date") == "2026-03-05") & (ds.field("city") == "Pune")
frags = list(dataset.get_fragments(filter=flt))
total = len(list(dataset.get_fragments()))
t = dataset.to_table(filter=flt, columns=["amount"])
print(f"    WHERE order_date='2026-03-05' AND city='Pune': {len(frags)} of {total} files opened, {t.num_rows} rows, "
      f"revenue {sum(t['amount'].to_pylist()):,.2f}")

print("\n== 3. small files: same data as 1 file per day vs 1 object per order ==")
small = orders(days[0], 300)
for r in small:
    s3.put_object(Bucket=B, Key=f"tmp/tiny/{r['order_id']}.json", Body=json.dumps(r).encode())
print(f"    300 orders as 300 objects = 300 PUT requests now and 300 GET requests per read; one file = 1 + 1.")
print("    At ~USD 0.005 per 1,000 PUTs (⚠️ VERIFY), 10 M tiny files/day is ~USD 50/day in requests alone, plus slow listing.")
print("    Fix: batch before writing (Firehose buffering, Spark coalesce, Delta OPTIMIZE, Ch 7 and 11).")

print("\n== 4. storage classes and a lifecycle rule ==")
s3.put_bucket_lifecycle_configuration(Bucket=B, LifecycleConfiguration={"Rules": [
    {"ID": "raw-to-cold", "Filter": {"Prefix": "raw/"}, "Status": "Enabled",
     "Transitions": [{"Days": 30, "StorageClass": "STANDARD_IA"}, {"Days": 90, "StorageClass": "GLACIER_IR"},
                     {"Days": 365, "StorageClass": "DEEP_ARCHIVE"}],
     "Expiration": {"Days": 2555}},
    {"ID": "tmp-cleanup", "Filter": {"Prefix": "tmp/"}, "Status": "Enabled", "Expiration": {"Days": 1}},
    {"ID": "abort-multipart", "Filter": {"Prefix": ""}, "Status": "Enabled", "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 7}},
]})
for rule in s3.get_bucket_lifecycle_configuration(Bucket=B)["Rules"]:
    print(f"    {rule['ID']:16s} {json.dumps({k: v for k, v in rule.items() if k not in ('ID', 'Status', 'Filter')})}")
print("    (moto stores the rules but does not age objects; on AWS the transitions happen automatically)")
s3.put_object(Bucket=B, Key="archive/orders_2024.parquet", Body=b"x" * 1000, StorageClass="GLACIER_IR")
print("    object written straight to GLACIER_IR:", s3.head_object(Bucket=B, Key="archive/orders_2024.parquet")["StorageClass"])

print("\n== 5. versioning: overwrite and delete are recoverable ==")
s3.put_bucket_versioning(Bucket=B, VersioningConfiguration={"Status": "Enabled"})
k = "reference/city_regions.csv"
s3.put_object(Bucket=B, Key=k, Body=b"city,region\nPune,West\n")
s3.put_object(Bucket=B, Key=k, Body=b"city,region\nPune,WRONG\n")
s3.delete_object(Bucket=B, Key=k)
vs = s3.list_object_versions(Bucket=B, Prefix=k)
print("    versions:", len(vs.get("Versions", [])), "| delete markers:", len(vs.get("DeleteMarkers", [])))
first = vs["Versions"][-1]["VersionId"]          # S3 lists versions newest first
print("    restore the first version:", s3.get_object(Bucket=B, Key=k, VersionId=first)["Body"].read().decode().splitlines()[1])
print("    Pair versioning with a lifecycle rule for NoncurrentVersionExpiration, or old versions are kept (and billed) forever.")

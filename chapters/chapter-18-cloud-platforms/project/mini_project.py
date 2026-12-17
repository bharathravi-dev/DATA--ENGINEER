"""Chapter 18 mini project: FoodRun's landing-to-curated pipeline on (emulated) AWS, with an Azure copy.

  1. infrastructure: lake bucket with guardrails, Glue database/table, least-privilege role for the handler
  2. three days of partner CSV drops per city (with some bad rows) -> S3 event -> Lambda handler
  3. replay every event (S3 delivers at least once): nothing duplicates
  4. query through the catalog (Athena-style) and verify revenue against Python on the source rows
  5. IAM: every action the handler needs is allowed by its policy, and nothing more
  6. copy curated data to Azure Blob (Azurite) and verify it byte for byte (multi-cloud DR / migration)
Run: ./emulators.sh start && python mini_project.py
"""
import csv
import hashlib
import io
import json
import os
import sys
from datetime import date, timedelta

import pyarrow.dataset as ds

from common import AWS_ENDPOINT, CITIES, HERE, aws, blob_service, orders, reset_aws, s3fs
from iam_eval import evaluate

os.environ["AWS_ENDPOINT"] = AWS_ENDPOINT
sys.path.insert(0, str(HERE / "functions"))
B, ACCOUNT = "foodrun-lake-dev", "123456789012"

print("== 1. infrastructure ==")
reset_aws()
s3, glue, iam = aws("s3"), aws("glue"), aws("iam")
s3.create_bucket(Bucket=B, CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
s3.put_public_access_block(Bucket=B, PublicAccessBlockConfiguration={k: True for k in
                           ["BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets"]})
s3.put_bucket_versioning(Bucket=B, VersioningConfiguration={"Status": "Enabled"})
s3.put_bucket_lifecycle_configuration(Bucket=B, LifecycleConfiguration={"Rules": [
    {"ID": "landing-expire", "Filter": {"Prefix": "landing/"}, "Status": "Enabled", "Expiration": {"Days": 30},
     "NoncurrentVersionExpiration": {"NoncurrentDays": 7}}]})
glue.create_database(DatabaseInput={"Name": "foodrun_curated"})
glue.create_table(DatabaseName="foodrun_curated", TableInput={
    "Name": "orders", "TableType": "EXTERNAL_TABLE", "PartitionKeys": [{"Name": "order_date", "Type": "string"}, {"Name": "city", "Type": "string"}],
    "StorageDescriptor": {"Location": f"s3://{B}/curated/orders/", "Columns": [{"Name": n, "Type": t} for n, t in
                          [("order_id", "bigint"), ("restaurant_id", "bigint"), ("amount", "double"), ("status", "string"), ("ordered_at", "string")]],
                          "InputFormat": "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat",
                          "SerdeInfo": {"SerializationLibrary": "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"}}})
handler_policy = json.loads((HERE / "functions" / "landing_handler_policy.json").read_text())
iam.create_role(RoleName="foodrun-landing-handler", AssumeRolePolicyDocument=json.dumps({"Version": "2012-10-17", "Statement": [
    {"Effect": "Allow", "Principal": {"Service": "lambda.amazonaws.com"}, "Action": "sts:AssumeRole"}]}))
iam.put_role_policy(RoleName="foodrun-landing-handler", PolicyName="landing", PolicyDocument=json.dumps(handler_policy))
print(f"    bucket {B} (public access blocked, versioning, lifecycle), Glue table foodrun_curated.orders, role foodrun-landing-handler")

print("\n== 2. three days of city drops -> S3 events -> handler ==")
from landing_handler import handler  # noqa: E402
truth, events, oid = {}, [], 1
for d in [date(2026, 3, 1) + timedelta(days=i) for i in range(3)]:
    day_rows = orders(d, 1500, first_id=oid)
    oid += len(day_rows)
    for i in (5, 77, 300):                                                     # bad rows the handler must quarantine
        day_rows[i]["amount"] = -10 if i == 5 else day_rows[i]["amount"]
        day_rows[i]["status"] = "lost" if i == 77 else day_rows[i]["status"]
        day_rows[i]["order_id"] = "abc" if i == 300 else day_rows[i]["order_id"]
    for city in CITIES:
        rows = [r for r in day_rows if r["city"] == city]
        buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=["order_id", "restaurant_id", "amount", "status", "ordered_at"], extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
        key = f"landing/orders/{city}/orders {d}.csv"                         # a space: event keys arrive URL-encoded
        s3.put_object(Bucket=B, Key=key, Body=buf.getvalue().encode())
        events.append({"Records": [{"eventName": "ObjectCreated:Put", "s3": {"bucket": {"name": B}, "object": {"key": key.replace(" ", "+")}}}]})
        for r in rows:
            if r["amount"] > 0 and r["status"] == "delivered" and str(r["order_id"]).isdigit():
                truth[(str(d), city)] = truth.get((str(d), city), 0) + r["amount"]
good = bad = newp = 0
for e in events:
    for r in handler(e)["results"]:
        good, bad, newp = good + r["good"], bad + r["bad"], newp + r["new_partitions"]
print(f"    {len(events)} files processed: {good} rows curated, {bad} quarantined, {newp} partitions registered")
q = s3.list_objects_v2(Bucket=B, Prefix="quarantine/")["Contents"]
sample = json.loads(s3.get_object(Bucket=B, Key=q[0]["Key"])["Body"].read().splitlines()[0])
print(f"    quarantine example: order_id={sample['order_id']} errors={sample['_errors']} from {sample['_source']}")


def curated_state():
    objs = [o for p in s3.get_paginator("list_objects_v2").paginate(Bucket=B, Prefix="curated/") for o in p.get("Contents", [])]
    return len(objs), len(glue.get_partitions(DatabaseName="foodrun_curated", TableName="orders")["Partitions"])


print("\n== 3. replay all events (duplicate delivery) ==")
before = curated_state()
for e in events:
    handler(e)
after = curated_state()
print(f"    curated objects / partitions before {before}, after replay {after} -> idempotent: {before == after}")
assert before == after

print("\n== 4. query through the catalog and verify ==")
parts = glue.get_partitions(DatabaseName="foodrun_curated", TableName="orders")["Partitions"]
fs = s3fs()
mism, total = 0, 0.0
for p in parts:
    d, city = p["Values"]
    prefix = p["StorageDescriptor"]["Location"].replace("s3://", "")
    t = ds.dataset(prefix, filesystem=fs, format="parquet").to_table(filter=ds.field("status") == "delivered", columns=["amount"])
    rev = round(sum(t["amount"].to_pylist()), 2)
    total += rev
    mism += abs(rev - round(truth.get((d, city), 0), 2)) > 0.01
print(f"    {len(parts)} partitions, delivered revenue {total:,.2f} vs Python {sum(truth.values()):,.2f}, mismatched cells: {mism}")
assert mism == 0 and len(parts) == len(truth)

print("\n== 5. IAM: the handler's policy allows exactly what it uses ==")
LAKE = f"arn:aws:s3:::{B}"
GLUE_ARN = f"arn:aws:glue:ap-south-1:{ACCOUNT}"
needed = [("s3:GetObject", f"{LAKE}/landing/orders/Pune/x.csv"), ("s3:PutObject", f"{LAKE}/curated/orders/order_date=2026-03-01/city=Pune/x.parquet"),
          ("s3:PutObject", f"{LAKE}/quarantine/orders/Pune/x.jsonl"), ("glue:GetTable", f"{GLUE_ARN}:table/foodrun_curated/orders"),
          ("glue:CreatePartition", f"{GLUE_ARN}:table/foodrun_curated/orders")]
forbidden = [("s3:PutObject", f"{LAKE}/landing/orders/Pune/x.csv"), ("s3:DeleteObject", f"{LAKE}/curated/orders/x"),
             ("s3:GetObject", f"{LAKE}/finance/payroll.csv"), ("glue:DeleteTable", f"{GLUE_ARN}:table/foodrun_curated/orders"),
             ("glue:CreatePartition", f"{GLUE_ARN}:table/finance/salaries")]
ok = all(evaluate([handler_policy], a, r)[0] == "Allow" for a, r in needed)
denied = all(evaluate([handler_policy], a, r)[0] != "Allow" for a, r in forbidden)
print(f"    {len(needed)} needed actions allowed: {ok}; {len(forbidden)} other actions denied: {denied}")
assert ok and denied

print("\n== 6. copy curated to Azure Blob and verify ==")
svc = blob_service()
try:
    svc.delete_container("dr-curated")
    import time; time.sleep(1)  # noqa: E401,E702
except Exception:
    pass
cont = svc.create_container("dr-curated")
src = [o["Key"] for p in s3.get_paginator("list_objects_v2").paginate(Bucket=B, Prefix="curated/") for o in p.get("Contents", [])]
digests = {}
for k in src:
    body = s3.get_object(Bucket=B, Key=k)["Body"].read()
    digests[k] = hashlib.sha256(body).hexdigest()
    cont.upload_blob(k, body, overwrite=True)
same = all(hashlib.sha256(cont.download_blob(k).readall()).hexdigest() == h for k, h in digests.items())
print(f"    {len(src)} objects copied S3 -> Azure Blob, sha256 identical: {same}")
print("    (on the real clouds: AzCopy can read from S3 directly, or Azure Data Factory / Storage Mover; S3 Replication for AWS-to-AWS)")
assert same
print("\nMINI PROJECT PASSED")

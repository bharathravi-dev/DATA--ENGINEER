"""AWS Lambda handler for S3 "ObjectCreated" events on the landing prefix (FoodRun city CSV drops).

For each new file: parse and validate rows, write valid rows as Parquet to
curated/orders/order_date=<d>/city=<city>/<source-file-name>.parquet, write invalid rows to quarantine/, and
register the partition in the Glue Data Catalog if it is new.

Idempotent under at-least-once delivery: S3 can deliver the same event twice; output keys are derived from the
source key, so a replay overwrites the same objects, and partition registration ignores "already exists"."""
import csv
import io
import json
import os
import urllib.parse

import boto3
import pyarrow as pa
import pyarrow.parquet as pq

ENDPOINT = os.environ.get("AWS_ENDPOINT")          # only set for the local emulator
S3 = boto3.client("s3", endpoint_url=ENDPOINT)
GLUE = boto3.client("glue", endpoint_url=ENDPOINT)
DB, TABLE = os.environ.get("GLUE_DB", "foodrun_curated"), os.environ.get("GLUE_TABLE", "orders")
STATUSES = {"delivered", "cancelled", "refunded"}
SCHEMA = pa.schema([("order_id", pa.int64()), ("restaurant_id", pa.int64()), ("amount", pa.float64()),
                    ("status", pa.string()), ("ordered_at", pa.string())])


def validate(r):
    errors = []
    try:
        if int(r["order_id"]) <= 0:
            errors.append("order_id")
        if not 0 < float(r["amount"]) < 100000:
            errors.append("amount")
    except (ValueError, KeyError):
        errors.append("parse")
    if r.get("status") not in STATUSES:
        errors.append("status")
    return errors


def register_partition(bucket, order_date, city):
    table = GLUE.get_table(DatabaseName=DB, Name=TABLE)["Table"]
    sd = dict(table["StorageDescriptor"], Location=f"s3://{bucket}/curated/orders/order_date={order_date}/city={city}/")
    try:
        GLUE.create_partition(DatabaseName=DB, TableName=TABLE, PartitionInput={"Values": [order_date, city], "StorageDescriptor": sd})
        return True
    except GLUE.exceptions.AlreadyExistsException:
        return False


def handler(event, context=None):
    results = []
    for rec in event["Records"]:
        bucket = rec["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(rec["s3"]["object"]["key"])     # keys in events are URL-encoded
        city, fname = key.split("/")[-2], key.split("/")[-1].rsplit(".", 1)[0]
        body = S3.get_object(Bucket=bucket, Key=key)["Body"].read().decode()
        good, bad = {}, []
        for r in csv.DictReader(io.StringIO(body)):
            errs = validate(r)
            if errs:
                bad.append(dict(r, _errors="|".join(errs), _source=key))
                continue
            d = r["ordered_at"][:10]
            good.setdefault(d, []).append({"order_id": int(r["order_id"]), "restaurant_id": int(r["restaurant_id"]),
                                           "amount": float(r["amount"]), "status": r["status"], "ordered_at": r["ordered_at"]})
        new_parts = 0
        for d, rows in good.items():
            buf = io.BytesIO()
            pq.write_table(pa.Table.from_pylist(rows, schema=SCHEMA), buf)
            S3.put_object(Bucket=bucket, Key=f"curated/orders/order_date={d}/city={city}/{fname}.parquet", Body=buf.getvalue())
            new_parts += register_partition(bucket, d, city)
        if bad:
            S3.put_object(Bucket=bucket, Key=f"quarantine/orders/{city}/{fname}.jsonl", Body="\n".join(json.dumps(b) for b in bad).encode())
        results.append({"key": key, "good": sum(len(v) for v in good.values()), "bad": len(bad), "new_partitions": new_parts})
    return {"results": results}

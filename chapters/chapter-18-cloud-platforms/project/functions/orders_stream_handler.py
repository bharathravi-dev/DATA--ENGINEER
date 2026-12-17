"""AWS Lambda handler for a Kinesis event source mapping: validates FoodRun order events and writes one
JSON-lines object per batch to S3. Returns batchItemFailures so only bad records are retried
(needs FunctionResponseTypes=["ReportBatchItemFailures"] on the event source mapping).

Deployed for real, boto3 picks up the function's execution role automatically; the S3 client endpoint is only
overridden for the local emulator (env AWS_ENDPOINT)."""
import base64
import json
import os

import boto3

S3 = boto3.client("s3", endpoint_url=os.environ.get("AWS_ENDPOINT"))
BUCKET = os.environ.get("LAKE_BUCKET", "foodrun-lake-dev")
REQUIRED = {"order_id", "city", "amount", "status", "ordered_at"}


def handler(event, context=None):
    good, failures = [], []
    for rec in event["Records"]:
        seq = rec["kinesis"]["sequenceNumber"]
        try:
            o = json.loads(base64.b64decode(rec["kinesis"]["data"]))
            if not REQUIRED <= o.keys() or o["amount"] <= 0:
                raise ValueError("invalid order")
            good.append(o)
        except Exception:
            failures.append({"itemIdentifier": seq})
    if good:
        # eventID = "<shardId>:<sequenceNumber>": unique per record across shards (sequence numbers alone are only
        # ordered within a shard). Naming the file after the first record makes a retried batch overwrite the same
        # object instead of duplicating it.
        first = event["Records"][0]["eventID"].replace(":", "-")
        key = f"bronze/orders_stream/dt={good[0]['ordered_at'][:10]}/batch-{first}.jsonl"
        S3.put_object(Bucket=BUCKET, Key=key, Body="\n".join(json.dumps(o) for o in good).encode())
    return {"batchItemFailures": failures}

"""Lab 05: streaming and serverless on AWS, on moto: a Kinesis Data Stream with 2 shards, how partition keys map
records to shards (ordering is per shard), and a Lambda handler fed batches the way an event source mapping does
it, including partial batch failures. Compare with Kafka (Chapter 13): shard = partition."""
import base64
import hashlib
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import AWS_ENDPOINT, aws, orders, reset_aws  # noqa: E402

os.environ["AWS_ENDPOINT"] = AWS_ENDPOINT
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "functions"))
reset_aws()
kin, s3 = aws("kinesis"), aws("s3")
s3.create_bucket(Bucket="foodrun-lake-dev", CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
kin.create_stream(StreamName="foodrun-orders", ShardCount=2)
while kin.describe_stream_summary(StreamName="foodrun-orders")["StreamDescriptionSummary"]["StreamStatus"] != "ACTIVE":
    time.sleep(0.2)
shards = kin.list_shards(StreamName="foodrun-orders")["Shards"]
print("== stream foodrun-orders: 2 shards, each owns a range of the 128-bit MD5 hash space ==")
for s in shards:
    r = s["HashKeyRange"]
    print(f"    {s['ShardId']}  {int(r['StartingHashKey']):>40d} .. {int(r['EndingHashKey'])}")

print("\n== put 500 orders, partition key = city ==")
evts = orders(date(2026, 3, 1), 500)
evts[10]["amount"] = -1                                      # one bad event
recs = [{"Data": json.dumps(o).encode(), "PartitionKey": o["city"]} for o in evts]
resp = kin.put_records(StreamName="foodrun-orders", Records=recs)
print("    failed puts:", resp["FailedRecordCount"], "(on AWS, retry the failed ones: throttling at 1 MB/s or 1,000 records/s per shard)")
by_shard = {}
for o, r in zip(evts, resp["Records"]):
    by_shard.setdefault(r["ShardId"], set()).add(o["city"])
for sid, cities in sorted(by_shard.items()):
    print(f"    {sid}: cities {sorted(cities)}")
h = int(hashlib.md5(b"Pune").hexdigest(), 16)
print(f"    md5('Pune') = {h} -> lands in the shard whose range contains it")
print("    All events of one city go to one shard, so per-city order is kept; a hot city = a hot shard.")

print("\n== consume: read each shard from TRIM_HORIZON and hand batches of 100 to the Lambda handler ==")
from orders_stream_handler import handler  # noqa: E402
total_ok = total_failed = 0
for s in shards:
    it = kin.get_shard_iterator(StreamName="foodrun-orders", ShardId=s["ShardId"], ShardIteratorType="TRIM_HORIZON")["ShardIterator"]
    got = kin.get_records(ShardIterator=it, Limit=10000)["Records"]
    for i in range(0, len(got), 100):
        batch = got[i:i + 100]
        event = {"Records": [{"eventSource": "aws:kinesis", "eventID": f"{s['ShardId']}:{r['SequenceNumber']}", "kinesis": {
            "data": base64.b64encode(r["Data"]).decode(), "sequenceNumber": r["SequenceNumber"], "partitionKey": r["PartitionKey"]}}
            for r in batch]}
        res = handler(event)
        total_failed += len(res["batchItemFailures"])
        total_ok += len(batch) - len(res["batchItemFailures"])
        if res["batchItemFailures"]:
            print(f"    {s['ShardId']} batch {i // 100}: batchItemFailures = {res['batchItemFailures']}")
print(f"    processed {total_ok} good records, {total_failed} reported as failed")
objs = s3.list_objects_v2(Bucket="foodrun-lake-dev", Prefix="bronze/orders_stream/")["Contents"]
n = sum(len(s3.get_object(Bucket="foodrun-lake-dev", Key=o["Key"])["Body"].read().splitlines()) for o in objs)
print(f"    S3: {len(objs)} batch files, {n} records -> matches: {n == total_ok}")
print("""
On AWS the event source mapping polls the shards, invokes the function with batches, retries failed records
(bisect / partial failures), and sends poison records to an on-failure destination (SQS/SNS/S3) after
MaximumRetryAttempts. Kinesis Data Firehose is the no-code alternative: buffer by size/time and write Parquet to S3.
MSK (managed Kafka) is the choice when you want the Kafka API and ecosystem (Chapter 13).""")

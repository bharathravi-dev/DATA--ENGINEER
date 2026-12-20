# 05: AWS Streaming and Serverless: Kinesis, MSK, Lambda, Bedrock

> Event-driven pipelines on AWS combine a stream (Kinesis or MSK), serverless functions (Lambda), and delivery services (Firehose). Know how shards work, how Lambda consumes streams safely, and where Bedrock fits.

## What you'll learn
- Kinesis Data Streams: shards, partition keys, ordering, capacity
- Firehose and MSK, and when to use which
- Lambda: triggers, event source mappings, partial batch failures, idempotency
- Bedrock in data pipelines

**Lab:** [project/labs/lab_05_kinesis_lambda.py](project/labs/lab_05_kinesis_lambda.py), handler [project/functions/orders_stream_handler.py](project/functions/orders_stream_handler.py) · output [results/labs/lab_05_kinesis_lambda.txt](project/results/labs/lab_05_kinesis_lambda.txt)

---

## 1. Kinesis Data Streams
- A stream has **shards**; each shard owns a range of the 128-bit MD5 hash space. A record's **partition key** is hashed to pick the shard. Lab:
  ```
  shardId-000000000000: cities ['Chennai', 'Pune']
  shardId-000000000001: cities ['Bengaluru', 'Delhi', 'Mumbai']
  ```
  Order is guaranteed only within a shard, so all events of one key stay in order (same as Kafka partitions, Chapter 13).
- Capacity per shard: 1 MB/s or 1,000 records/s in, 2 MB/s out (shared by consumers; **enhanced fan-out** gives each consumer its own 2 MB/s) ⚠️ VERIFY. On-demand mode scales shards automatically.
- Retention 24 h by default, up to 365 days. Consumers track position with checkpoints (KCL uses DynamoDB).
- A hot key (one huge city) makes a hot shard: add a suffix to the key (`Pune#3`) if per-key order allows.

| | Kinesis Data Streams | Amazon MSK (Kafka) | Data Firehose |
|---|---|---|---|
| API | AWS SDK / KCL | Kafka protocol, Kafka Connect, Streams | no consumers: delivery only |
| Ops | serverless-ish | brokers (or MSK Serverless) | fully managed |
| Use | AWS-native apps, Lambda consumers | Kafka ecosystem, Debezium CDC, portability | land streams into S3/Redshift/OpenSearch, buffering + Parquet conversion |

## 2. Lambda for data
- Triggers: S3 events, Kinesis/MSK/SQS/DynamoDB Streams (event source mappings that poll), EventBridge schedules and rules, API Gateway.
- Limits: 15-minute max duration, memory up to 10 GB, ephemeral `/tmp` up to 10 GB ⚠️ VERIFY. Good for small per-event work; not for big joins (use Glue/EMR).
- **Partial batch failures**: return `{"batchItemFailures": [{"itemIdentifier": <sequenceNumber>}]}` so only failed records are retried (lab: `batchItemFailures = [{'itemIdentifier': '7'}]` for the order with amount -1). Configure `BisectBatchOnFunctionError`, `MaximumRetryAttempts` and an **on-failure destination** so a poison record doesn't block the shard forever.
- **At-least-once**: retries mean a batch can be processed twice. Make writes idempotent: deterministic output keys or upserts.

### A real bug from the lab
The first version named output files `batch-<first sequence number>.jsonl`. Sequence numbers are only ordered *within* a shard, and in the emulator both shards started at the same numbers, so batches from shard 1 overwrote shard 0's files: `S3: 3 batch files, 279 records -> matches: False`. Using the Lambda `eventID` (`<shardId>:<sequenceNumber>`) fixed it: `6 batch files, 499 records -> matches: True`. Lesson: build keys from something unique across all partitions, and always reconcile counts.

## 3. Bedrock
Managed access to foundation models (Anthropic Claude, Amazon Nova, Llama, Mistral ...) via one API, plus Knowledge Bases (managed RAG over S3 data), Guardrails and Agents. In data pipelines: classify or extract fields from support tickets and reviews, generate embeddings for search, summarize. Call it from Lambda/Glue in batches with retries and cost limits; Chapter 21 covers AI for data engineers.
```python
import boto3, json                                    # ⚠️ NOT RUN: model id and payload format per Bedrock docs
br = boto3.client("bedrock-runtime", region_name="ap-south-1")
resp = br.converse(modelId="<model-id>", messages=[{"role": "user", "content": [{"text": "Classify this review: ..."}]}])
```

## 4. Interview answer
> "Kinesis shards are hash ranges; the partition key chooses the shard and order holds per shard, like Kafka partitions. I pick MSK for the Kafka ecosystem and CDC, Kinesis for AWS-native consumers, Firehose to land streams into S3 as Parquet. Lambda consumers use partial batch failure responses, bisecting, retries and an on-failure destination, and write idempotently because delivery is at least once."

---

**Next:** [06: Azure Storage (ADLS Gen2) and Azure Databricks](06-azure-storage-databricks.md)

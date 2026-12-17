# 11: Managed Alternatives: Amazon MSK, Kinesis, Azure Event Hubs, Google Pub/Sub, Confluent Cloud

> Few companies run Kafka on their own VMs anymore. They use **managed Kafka** (same API, someone else runs the brokers) or a **cloud-native stream** (different API, similar ideas). Interviewers want you to map the concepts and know the trade-offs.

## What you'll learn
- How each service maps to topics, partitions, offsets and consumer groups
- When to pick managed Kafka vs a cloud-native service
- The limits that bite

No lab (cloud accounts needed). ⚠️ Limits and features change; ⚠️ VERIFY current quotas in each provider's docs before quoting them.

---

## 1. Concept map
| Kafka | Amazon Kinesis Data Streams | Azure Event Hubs | Google Pub/Sub |
|---|---|---|---|
| Topic | Stream | Event hub | Topic |
| Partition | Shard | Partition | (no partitions you manage; ordering keys) |
| Offset | Sequence number | Offset / sequence number | Message id + ack |
| Consumer group | Consumer app with a lease table (KCL), or enhanced fan-out | Consumer group | Subscription |
| Retention | 24 h default, up to 365 days | 1–90 days by tier | 7 days default (up to 31) |
| Compaction | No | No (Kafka-compatible tiers ⚠️ VERIFY) | No |
| Replay | From a timestamp/sequence | From offset/time | Seek to a time or snapshot |
| Kafka API? | No | **Yes** (Kafka protocol endpoint) | No (Managed Kafka is separate) |

## 2. The services
- **Amazon MSK**: real Apache Kafka, AWS runs the brokers (provisioned or **MSK Serverless**). Same clients, Connect via MSK Connect. Choose it when you want Kafka semantics (compaction, transactions, Kafka Streams, ecosystem) on AWS.
- **Amazon Kinesis Data Streams**: AWS-native stream with shards (each shard ~1 MB/s or 1,000 records/s in, 2 MB/s out ⚠️ VERIFY). On-demand or provisioned capacity. Tight integration with Lambda, Firehose (delivery into S3/Redshift without code), Glue streaming.
- **Azure Event Hubs**: Azure-native, partitioned, with a **Kafka-compatible endpoint** so Kafka clients and Spark's Kafka source work with config changes. **Capture** writes events to ADLS automatically.
- **Google Pub/Sub**: serverless, scales without partitions; per-message acks, ordering keys, dead-letter topics, push or pull subscriptions. **Google Managed Service for Apache Kafka** exists for Kafka semantics ⚠️ VERIFY name.
- **Confluent Cloud**: managed Kafka on any cloud from Kafka's original authors, plus managed Schema Registry, connectors, ksqlDB/Flink.

## 3. Choosing
| If you need | Pick |
|---|---|
| Kafka semantics (compaction, transactions, Connect, Kafka Streams), multi-cloud portability | MSK / Confluent Cloud / self-managed |
| Simple AWS event pipeline into S3 with minimal ops | Kinesis + Firehose |
| Azure, and Kafka clients without running Kafka | Event Hubs (Kafka endpoint) |
| GCP, serverless fan-out, per-message ack, no partition planning | Pub/Sub |

Also weigh: throughput pricing model (per shard/partition-hour vs per GB), max message size (Kafka default 1 MB, Kinesis 1 MB, Pub/Sub 10 MB ⚠️ VERIFY), retention cost, private networking, and how Spark/Databricks reads it (Kafka source works with MSK, Confluent, Event Hubs; Kinesis and Pub/Sub have their own connectors).

## 4. Things that bite
- **Kinesis shard limits**: hot keys hit one shard's limit; resharding takes time. Same skew story as Kafka partitions (lesson 07).
- **Event Hubs partitions** can't be decreased (and on some tiers not increased) after creation ⚠️ VERIFY.
- **Pub/Sub delivers at least once** and, without ordering keys, out of order: design idempotent consumers (exactly-once delivery is available per subscription with limits ⚠️ VERIFY).
- **Managed ≠ no ops**: you still own partition counts, retention, consumer lag alerts, schema management and client configs.

## Try it
1. Translate the FoodRun mini project (lesson 12) to Kinesis terms: what replaces partitions, consumer groups and committed offsets?
2. Your company is on Azure and has Kafka clients already written. What's the cheapest path to production?

## Key takeaways
- The concepts carry over: partitions/shards, offsets/sequence numbers, groups/subscriptions, retention, replay.
- Managed Kafka (MSK, Confluent, Event Hubs' Kafka endpoint) keeps the Kafka API; Kinesis and Pub/Sub trade it for tighter cloud integration.
- Hot keys, partition planning, idempotent consumers and lag monitoring are your job everywhere.

Next: [12: Mini project](12-mini-project-order-events.md)

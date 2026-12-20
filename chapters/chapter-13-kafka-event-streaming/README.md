# Chapter 13: Kafka & Event Streaming

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-13-kafka--event-streaming) (Phase 3, covered in the course 🎓 plus deep-dive topics ➕).
> Previous: [Chapter 12: Spark on Cloud, APIs & Integrations](../chapter-12-spark-cloud-apis-integrations/README.md) · Next: [Chapter 14: Spark Structured Streaming & CDC](../chapter-14-structured-streaming-cdc/README.md)
>
> **Before you start:** Finish Ch 12. Needs Python and Java 17+; the script downloads a real 3-node Kafka cluster (about 130 MB, uses about 1.5 GB RAM).

## Why this chapter matters
- **Kafka is the backbone of event-driven companies.** Orders, payments, clicks and database changes flow through it into services and the lake.
- **It's a top interview topic.** Partitions and ordering, consumer groups, ISR and acks, and above all **exactly-once** come up in almost every streaming round.
- **Chapter 14 builds on it.** Spark Structured Streaming and CDC read from Kafka.

## How this chapter is organised
Everything runs on a **real 3-node Apache Kafka 4.1 cluster on your machine** (KRaft mode, started by one script), so you can stop brokers, kill controllers, crash consumers and see the actual behaviour. Labs ran on 2026-12-15; outputs in [project/results/](project/results/). Lab numbers match lessons.

| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [01-batch-vs-streaming-and-pubsub.md](01-batch-vs-streaming-and-pubsub.md) | Batch vs streaming, queue vs pub/sub vs log, starting the cluster | | 45 min |
| [02-brokers-topics-partitions-offsets.md](02-brokers-topics-partitions-offsets.md) ⭐ | Topics, partitions, offsets, watermarks, keys, seeking | lab 02 | 1 hr |
| [03-producers-consumers-groups.md](03-producers-consumers-groups.md) ⭐ | Producer batching, consumer poll loop, groups, rebalances, lag | lab 03 | 1 hr |
| [04-replication-leaders-isr.md](04-replication-leaders-isr.md) ⭐ | Leaders, ISR, `acks`, `min.insync.replicas`, broker failures | lab 04 | 1 hr |
| [05-retention-and-compaction.md](05-retention-and-compaction.md) | Segments, retention, compaction, tombstones | lab 05 | 45 min |
| [06-delivery-semantics-exactly-once.md](06-delivery-semantics-exactly-once.md) ⭐⭐ | At-most/at-least/exactly-once, idempotent producer, transactions | lab 06 | 1.5 hr |
| [07-partition-keys-and-ordering.md](07-partition-keys-and-ordering.md) ⭐ | Hashing (murmur2 vs CRC32), ordering, adding partitions, hot keys | lab 07 | 1 hr |
| [08-schema-registry-avro-protobuf.md](08-schema-registry-avro-protobuf.md) | Avro, registry, wire format, compatibility modes | lab 08 | 1 hr |
| [09-kafka-connect.md](09-kafka-connect.md) | Workers, connectors, converters, SMTs, REST API | lab 09 | 45 min |
| [10-kraft.md](10-kraft.md) | Metadata quorum, controller failover, ZooKeeper removal | lab 10 | 30 min |
| [11-managed-alternatives.md](11-managed-alternatives.md) | MSK, Kinesis, Event Hubs, Pub/Sub, Confluent Cloud | | 30 min |
| [12-mini-project-order-events.md](12-mini-project-order-events.md) ⭐⭐ | **Mini project:** order events, consumer group with a crashing worker, offsets stored with results, DLQ, exact totals | project | 2 hrs |
| [13-exercises.md](13-exercises.md) | 22 exercises | | |
| [14-solutions.md](14-solutions.md) | Solutions | | |
| [15-interview-questions.md](15-interview-questions.md) | 25 interview questions + rapid-fire | | |
| [16-practice-plan-and-checklist.md](16-practice-plan-and-checklist.md) | 5-day plan and roadmap checklist | | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
2. `./kafka/start_cluster.sh` (Java 17+; first run downloads Kafka 4.1.1, ~130 MB, into `work/`). Uses ~1.5 GB RAM.
3. `./run_labs.sh` (all labs, ~4 min; labs 04 and 10 stop and restart nodes) or `./run_labs.sh 06`; `./run_local.sh` for the mini project and tests.
4. Kafka's CLI tools are in `work/kafka_2.13-4.1.1/bin/`; lessons show commands to try.
5. `./kafka/stop_cluster.sh` when done (`--clean` deletes the data).

## Where this connects
| Earlier | Later |
|---|---|
| Ch 2: Python, JSON | Ch 14: Spark reads Kafka, watermarks, CDC with Debezium |
| Ch 7: Delta MERGE (idempotent sinks) | Ch 16: orchestration around streaming jobs |
| Ch 11: skew (hot partitions are the same problem) | Ch 20: lag and freshness monitoring; Ch 22: event-driven system design |
| Ch 12: incremental loads, idempotency | Ch 25: Kappa vs Lambda architecture |

## Key references
| Resource | Why |
|---|---|
| [Apache Kafka documentation](https://kafka.apache.org/documentation/) | Configs, design, operations |
| [Kafka design: delivery semantics](https://kafka.apache.org/documentation/#semantics) | Lesson 06 |
| [confluent-kafka Python client](https://docs.confluent.io/kafka-clients/python/current/overview.html) | Client used in the labs ⚠️ VERIFY URL |
| [librdkafka configuration](https://github.com/confluentinc/librdkafka/blob/master/CONFIGURATION.md) | Every producer/consumer setting, incl. `partitioner` |
| *Kafka: The Definitive Guide*, 2nd ed. (O'Reilly) | The standard book |

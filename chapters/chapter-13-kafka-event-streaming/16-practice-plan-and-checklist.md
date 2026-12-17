# 16: Practice Plan and Checklist

## 5-day plan (about 2 hours a day)
| Day | Do | Done when |
|---|---|---|
| 1 | Lesson 01, start the cluster, lessons 02–03, labs 02–03, exercises 1–5 | You can explain partitions, offsets, groups and lag with the console tools |
| 2 | Lessons 04–05, labs 04–05, exercises 6–10 | You can predict what acks=all does when brokers fail, and explain compaction |
| 3 | Lessons 06–07, labs 06–07, exercises 11–15 | You can give the exactly-once answer and choose keys |
| 4 | Lessons 08–11, labs 08–10, exercises 16–20 | You can explain schema compatibility, Connect and KRaft, and map Kafka to Kinesis/Event Hubs/Pub/Sub |
| 5 | Lesson 12: `./run_local.sh`, then "make it yours" 1 and 4; interview questions | You can tell the mini project story and defend each design decision |

## Roadmap checklist (Chapter 13)
### 13.1 Kafka fundamentals
- [ ] Batch vs streaming, pub/sub model → [01](01-batch-vs-streaming-and-pubsub.md)
- [ ] Brokers, topics, partitions, offsets → [02](02-brokers-topics-partitions-offsets.md)
- [ ] Producers and consumers, consumer groups → [03](03-producers-consumers-groups.md)
- [ ] Replication, leader/follower, ISR → [04](04-replication-leaders-isr.md)
- [ ] Retention, log compaction → [05](05-retention-and-compaction.md)

### 13.2 Kafka deep dive
- [ ] Delivery semantics: at-most-once, at-least-once, exactly-once → [06](06-delivery-semantics-exactly-once.md)
- [ ] Idempotent producer, `acks` → [04](04-replication-leaders-isr.md), [06](06-delivery-semantics-exactly-once.md)
- [ ] Partition key and ordering guarantees → [07](07-partition-keys-and-ordering.md)
- [ ] Schema Registry (Avro / Protobuf) → [08](08-schema-registry-avro-protobuf.md)
- [ ] Kafka Connect (source and sink connectors) → [09](09-kafka-connect.md)
- [ ] KRaft (ZooKeeper removal) → [10](10-kraft.md)
- [ ] Managed alternatives: AWS Kinesis / MSK, Azure Event Hubs, GCP Pub/Sub → [11](11-managed-alternatives.md)

## Self-check
- [ ] I can draw producer → partitions (leaders/followers) → consumer group and explain each arrow.
- [ ] I know the durability config by heart: RF 3, min.insync 2, acks all, idempotence on.
- [ ] I can explain why exactly-once into a database needs offsets stored with results or idempotent writes.

When finished: `./kafka/stop_cluster.sh` (add `--clean` to free the disk space).

Next chapter: [Chapter 14: Spark Structured Streaming & CDC](../chapter-14-structured-streaming-cdc/README.md)

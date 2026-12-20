# 07: Pub/Sub

> Pub/Sub is Google's serverless message bus: publishers write to a **topic**, every **subscription** on it gets its own copy, and consumers ack what they've processed. No partitions or brokers to size. Delivery is at-least-once unless you turn on exactly-once.

**Code:** [project/labs/lab_05_pubsub.py](project/labs/lab_05_pubsub.py) · **Output:** [results/lab_05_pubsub.txt](project/results/lab_05_pubsub.txt) (Pub/Sub emulator)

---

## 1. The lab
```
1) published 166 order messages (ordering key = city)
   warehouse subscription received 166, acked batch by batch
2) filtered subscription (platform = ios): 55 messages; expected 55
3) ordering key 'Pune': 41 messages, same order as published: True
4) fraud subscription never acks one suspicious order (simulates a crashing consumer):
   order 1001 delivery attempts seen: [1, 2, 3, 4, 5]
5) dead-letter topic now holds: [1001] (after max_delivery_attempts = 5)
6) fan-out: each subscription gets its own copy of every message
```

## 2. Concepts
| Concept | Meaning |
|---|---|
| Topic | Named stream publishers write to |
| Subscription | A cursor on a topic; each one gets every message (fan-out) |
| Pull / StreamingPull | Consumer asks for messages (most data pipelines) |
| Push | Pub/Sub POSTs to an HTTPS endpoint (Cloud Run) |
| BigQuery / Cloud Storage / Bigtable subscriptions | Pub/Sub writes into the sink itself, no consumer code |
| Ack deadline | Time to ack before redelivery (10 s to 600 s; clients extend it automatically while working) |
| Attributes | Key/value metadata; subscriptions can **filter** on them |
| Ordering key | Messages with the same key are delivered in publish order, one batch at a time |
| Dead-letter topic | After `max_delivery_attempts` (5–100), the message moves there |
| Retention and seek | Keep messages (subscription retention up to 7 days, topic retention up to 31 days) and **seek** a subscription to a time or snapshot to replay |
| Schemas | Avro or Protobuf schema on a topic; bad messages are rejected at publish |
| Single Message Transforms (SMTs) | Small JavaScript UDFs (and AI inference) applied to messages in flight |

## 3. Delivery guarantees
- **At-least-once** is the default: a crash before ack means redelivery (step 4). Consumers must be **idempotent**: dedupe on an event id, MERGE instead of INSERT.
- **Exactly-once delivery** (a subscription setting, pull only, within a region) guarantees an acked message isn't redelivered, and ack calls tell you if they succeeded. It doesn't stop the *publisher* from sending a duplicate on retry, so keep an event id anyway.
- **Ordering** costs throughput: one key's messages go one batch at a time (step 3 had to ack each batch before getting the next). Use ordering keys only where order matters (per order, per account), never one key for everything.

## 4. Pub/Sub or Kafka?
| | Pub/Sub | Managed Service for Apache Kafka / Confluent |
|---|---|---|
| Ops | Serverless, scales automatically | You choose cluster size (managed, but sized) |
| Ordering | Per ordering key | Per partition |
| Replay | Seek by time or snapshot, within the retention window (topic retention up to 31 days) | Offsets, retention as long as you pay for |
| Ecosystem | GCP-native sinks, Dataflow | Kafka Connect, Debezium, Flink, Kafka Streams, multi-cloud |
| Pick when | GCP-first, event fan-out, simple ops | Existing Kafka apps, Connect ecosystem, cross-cloud |

## 5. Patterns
- **Dead-letter + alert + replay:** poison messages go to the DLQ; an alert fires on DLQ backlog; after a fix, republish from the DLQ.
- **Claim check:** big payloads go to GCS; the message carries the object path.
- **Monitor** `subscription/oldest_unacked_message_age` and `num_undelivered_messages`: the first says how far behind you are in time.

## Check yourself
1. Why does a consumer have to be idempotent even with exactly-once delivery turned on?
2. What did ordering cost in step 3, and when would you use one ordering key per order?
3. A bug corrupted yesterday's processed data. How do you reprocess with Pub/Sub?

---

**Next:** [08: Dataflow and Apache Beam](08-dataflow-and-apache-beam.md)

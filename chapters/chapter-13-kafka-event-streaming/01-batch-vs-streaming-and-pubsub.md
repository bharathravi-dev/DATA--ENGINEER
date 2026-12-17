# 01: Batch vs Streaming, and the Publish/Subscribe Model

> Phase 3 starts with data that never stops arriving. Before Kafka's moving parts, get the mental model right: what streaming is for, what a **log** is, and why "publish once, many readers" changed how companies move data.

## What you'll learn
- Batch vs micro-batch vs streaming, and when each is the right call
- Queues vs pub/sub vs a distributed log
- Why Kafka sits in the middle of so many architectures
- How to start this chapter's local 3-broker Kafka cluster

---

## 1. Batch vs streaming
| | Batch | Micro-batch | Streaming (event-at-a-time) |
|---|---|---|---|
| Latency | Hours / daily | Seconds to minutes | Milliseconds to seconds |
| Unit of work | A day/partition of data | A small slice every N seconds | Each event |
| Examples | Nightly revenue report | Spark Structured Streaming (Ch 14) | Fraud check on a payment, Flink, Kafka Streams |
| Complexity | Lowest | Medium | Highest (state, late events, exactly-once) |
| Re-run | Easy (re-run the day) | Replay from offsets/checkpoints | Replay from offsets |

**When streaming is worth it:** the value of the data decays fast (fraud, delivery ETA, stock, alerts), or the volume is continuous and batch windows would be huge. **When it isn't:** the consumer looks at the data once a day. "Real-time" dashboards nobody watches in real time are a common, expensive mistake. A good design answer often says: "stream into the lake continuously, but compute the daily report in batch."

## 2. Three ways to pass messages
| Model | Behaviour | Example |
|---|---|---|
| **Queue** | Each message goes to one consumer and is deleted when acknowledged | RabbitMQ, SQS |
| **Pub/sub** | Each message goes to every subscriber | SNS, Google Pub/Sub topics |
| **Distributed log** | Messages are appended to a durable, ordered log and **kept** (for a retention period). Each reader tracks its own position (offset) | **Kafka**, Kinesis, Event Hubs, Pulsar |

The log gives you both: inside one **consumer group** it behaves like a queue (each message processed once by one member); across groups it's pub/sub (each group gets everything). And because data is kept, a new consumer can start from the beginning, and a buggy one can **rewind and replay**.

## 3. Why Kafka is everywhere
```
                ┌──────────► fraud service (group: fraud)
order service ──┤
 (producer)     ├──────────► Spark → Delta lake (group: lake-ingest)
                │
payment service ┴──────────► search index, notifications, analytics ... (each its own group)
         foodrun.order-events topic (partitioned, replicated, retained 7 days)
```
- **Decoupling:** the order service publishes once; it doesn't know or wait for consumers. New consumers appear without changing producers.
- **Buffering:** a slow or broken consumer doesn't slow producers; it just builds up **lag** and catches up later.
- **Replay:** reprocess last week's events after fixing a bug.
- **Scale:** partitions spread a topic across brokers and consumers (lessons 02–03).
- **Durability:** replicated across brokers (lesson 04).

For a data engineer Kafka is usually the **source** (events and CDC into the lake, Ch 14) and sometimes the **sink** (publishing curated events).

## 4. Start this chapter's cluster
```bash
cd project
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
./kafka/start_cluster.sh        # first run downloads Apache Kafka 4.1.1 (~130 MB); needs Java 17+
# ... labs ...
./kafka/stop_cluster.sh         # add --clean to delete all Kafka data
```
It runs **three Kafka nodes** on your machine (brokers on ports 9092–9094), each also a KRaft controller, so the labs can show real replication and failover. On a Mac you can also `brew install kafka` or use Docker, but the script needs nothing except Java.

## Try it
1. For each, choose batch, micro-batch or streaming and say why: daily GST report; "your order is out for delivery" push notification; restaurant rating recalculation; fraud check on card payments; hourly city demand forecast.
2. Explain to a friend why Kafka keeping messages after they're read is useful.

## Key takeaways
- Choose streaming when the value of data decays fast; otherwise batch is simpler and cheaper.
- Kafka is a distributed, replicated, retained log: queue semantics inside a group, pub/sub across groups, replay for free.
- It decouples producers from consumers and buffers between them.

Next: [02: Brokers, topics, partitions, offsets](02-brokers-topics-partitions-offsets.md)

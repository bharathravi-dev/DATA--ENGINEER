# 03: Event Hubs and Streaming Ingestion

> **Event Hubs** is Azure's managed log: partitions, offsets, consumer groups, retention. It speaks AMQP and the **Kafka protocol**, so Kafka clients (Ch 13) work by changing the connection settings. In Fabric, **Eventstream** sits on top as a no-code router.

**Code:** [project/labs/lab_03_eventhubs.py](project/labs/lab_03_eventhubs.py) · **Output:** [results/lab_03_eventhubs.txt](project/results/lab_03_eventhubs.txt) (Event Hubs emulator)

---

## 1. The lab
```
1) sent 163 orders for 2026-12-01 with partition_key = city
   Bengaluru  -> partition 0   40 events, in send order: True
   Chennai    -> partition 0   45 events, in send order: True
   Hyderabad  -> partition 3   48 events, in send order: True
   Pune       -> partition 3   30 events, in send order: True
2) consumer group 'lakehouse' read 163, 'realtime' read 163: independent cursors
3) consumer A processed 60 events, checkpointing each one, then crashed
   consumer B resumed from the checkpoints: 103 more events, overlap with A: 0; total 163 of 163
```
- The **partition key** is hashed: every Pune event lands on the same partition, so per-city order holds. With only 4 keys and 4 partitions, two partitions got everything and two got nothing. Low-cardinality keys skew partitions; use `order_id` or `restaurant_id` when you need spread more than order.
- Each **consumer group** keeps its own position, so the lakehouse and real-time readers don't affect each other.
- **Checkpoints** (stored in a blob container) record the last processed offset per partition. Consumer B started where A stopped, with no overlap here because A checkpointed every event. In real jobs you checkpoint every N events or seconds, so a crash replays up to N events: consumers must still be idempotent.

## 2. Concepts mapped to Kafka
| Event Hubs | Kafka |
|---|---|
| Namespace | Cluster |
| Event hub | Topic |
| Partition | Partition |
| Consumer group | Consumer group |
| Offset / sequence number | Offset |
| Checkpoint store (blob) | `__consumer_offsets` |
| Capture (to ADLS as Avro/Parquet) | Kafka Connect S3 sink |
| Schema Registry (in the namespace) | Confluent Schema Registry |

Kafka clients connect on port 9093 with SASL PLAIN, username `$ConnectionString`, password = the connection string. The emulator exposes 9092 for local Kafka clients.

## 3. Tiers and limits worth knowing (check current docs before quoting numbers)
| Tier | Fits | Notes |
|---|---|---|
| Basic | Tests | 1 consumer group, no Kafka |
| Standard | Most pipelines | Throughput units (1 MB/s in, 2 MB/s out each), auto-inflate, 7-day retention |
| Premium | Production with isolation | Processing units, up to 90-day retention, more partitions |
| Dedicated | Very large | Capacity units, single tenant |

- Partition count can only be increased on Premium/Dedicated; plan it up front from peak MB/s and consumer parallelism.
- **Capture** writes every event to ADLS on a time/size window: a free bronze layer for replay.

## 4. Eventstream in Fabric
Eventstream is a canvas: **sources** (Event Hubs, IoT Hub, Kafka, CDC from Azure SQL/PostgreSQL/MySQL/Cosmos DB, sample data) → **transformations** (filter, manage fields, aggregate, group by window, join) → **destinations** (Eventhouse, Lakehouse, Activator, custom endpoint). It has its own Kafka-compatible custom endpoint, so producers can write to it directly.

## 5. Choosing a streaming engine (a DP-700 skill)
| Need | Use |
|---|---|
| Land events with light filtering | Eventstream → Lakehouse or Eventhouse |
| Sub-second queries on recent events, dashboards, alerts | **Eventhouse (KQL)**, lesson 07 |
| Complex stateful logic, joins with lake tables, exactly-once to Delta | **Spark Structured Streaming** (Ch 14) in a Fabric notebook |
| React to a condition (send Teams message, start pipeline) | **Activator** |

## Check yourself
1. Why did two partitions stay empty, and what key would you pick for a fraud model that needs per-customer order?
2. Consumer A checkpoints every 100 events and crashes after 160. What does consumer B see?
3. What changes in a Kafka producer's config to point it at Event Hubs?

---

**Next:** [04: Fabric Lakehouse with Spark and Delta](04-fabric-lakehouse-spark-delta.md)

# 05: Retention and Log Compaction

> Kafka keeps data after it's read, but not forever. **Retention** deletes old segments by time or size; **compaction** keeps the latest value per key. Both are watched happening here with tiny settings.

## What you'll learn
- Segments, and why deletion happens a segment at a time
- `retention.ms`, `retention.bytes`, and what happens to slow consumers
- `cleanup.policy=compact`: latest value per key, tombstones, offset gaps
- Where compaction is used: `__consumer_offsets`, changelogs, CDC tables

**Lab:** [project/labs/lab_05_retention_compaction.py](project/labs/lab_05_retention_compaction.py) · output in [results/labs/lab_05_retention_compaction.txt](project/results/labs/lab_05_retention_compaction.txt)

---

## 1. Retention by time
Topic with `retention.ms=8000` and segments rolling every 2 s:
```
after producing 50: watermarks (0, 50)
+10s: low=0 high=51  (51 messages still readable)
+10s: low=51 high=51  (0 messages still readable)
```
- A partition's log is split into **segment files**. Only closed segments are deleted, and only when their **newest** message is older than `retention.ms`; that's why it took two checks.
- Offsets don't restart: the **low watermark** jumped from 0 to 51. A consumer whose committed offset was below 51 has lost that data; it resets according to `auto.offset.reset` and you'll see a gap.
- Defaults: `retention.ms` 7 days, `retention.bytes` unlimited (per partition), `segment.bytes` 1 GB. Size retention is per partition, so total ≈ retention.bytes × partitions × RF.
- **Tiered storage** (KIP-405, production-ready since Kafka 3.9) moves old segments to object storage so topics can keep months of data cheaply ⚠️ VERIFY your platform's support.

## 2. Log compaction
Topic with `cleanup.policy=compact`; the restaurant status updates:
```
produced 7 updates: [('r1', 'OPEN'), ('r2', 'OPEN'), ('r1', 'BUSY'), ('r3', 'OPEN'), ('r2', 'CLOSED'), ('r1', 'OPEN'), ('r3', None)]
after compaction, non-filler records: [(4, 'r2', 'CLOSED'), (5, 'r1', 'OPEN')]
a consumer rebuilding state from offset 0 gets: {'r2': 'CLOSED', 'r1': 'OPEN'}
```
- The **log cleaner** rewrites old segments keeping only the **latest record per key**. The active (newest) segment is never compacted.
- A record with a **null value** is a **tombstone**: it deletes the key. Tombstones are kept for `delete.retention.ms` (1 day default) so consumers can see the delete, then removed. `r3` is gone entirely.
- Surviving records keep their **original offsets** (4 and 5): compacted topics have gaps, and that's fine.
- Compaction isn't immediate: it runs when the "dirty" ratio exceeds `min.cleanable.dirty.ratio` (0.5 default). `min.compaction.lag.ms` guarantees a minimum time before a record can be compacted away.
- `cleanup.policy=compact,delete` does both: latest per key, and nothing older than retention.

## 3. Where compaction matters
| Use | Why compaction |
|---|---|
| `__consumer_offsets` | Only the latest committed offset per (group, partition) matters |
| Kafka Streams / Flink changelogs | Rebuild a state store by replaying the latest value per key |
| CDC topics (Debezium, Ch 14) | The current row per primary key; a new consumer gets a full snapshot by reading from the start |
| Reference data (restaurant status, prices, configs) | Consumers bootstrap the current state without a database |

## 4. Choosing retention
- Long enough to **recover**: if a consumer can be down over a weekend, 3 days isn't enough. Many teams use 7 days for event topics and rely on the lake (bronze) for long history.
- Short enough to **afford**: disk × RF, or tiered storage.
- **Compliance**: deleting a customer's data from a delete-retention topic means waiting for retention; compacted topics can delete by key with tombstones.

## Try it
1. Change the lab's `retention.ms` to 30000 and print watermarks every 5 s. When exactly does the low watermark move?
2. Produce a tombstone for `r1` in the compacted topic. After compaction, what does the rebuild show?
3. Look at `work/kafka-data/node1/foodrun.restaurant-status.lab05-0/`: list the `.log` segment files before and after compaction.

## Key takeaways
- Retention deletes whole segments by age or size; the low watermark moves forward; slow consumers lose data past it.
- Compaction keeps the latest value per key; null values are tombstones; offsets keep gaps.
- Compacted topics are tables in disguise: offsets, changelogs, CDC, reference data.

Next: [06: Delivery semantics and exactly-once](06-delivery-semantics-exactly-once.md)

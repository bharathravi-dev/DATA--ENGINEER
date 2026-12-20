# 15: Interview Questions

> Bracketed numbers are from this chapter's labs on a real 3-broker cluster.

## Fundamentals
1. **What is Kafka, in one breath?** A distributed, partitioned, replicated, retained commit log with pub/sub semantics: producers append, consumer groups read at their own pace and can replay.
2. **Topic, partition, offset?** Named stream; ordered append-only log that's the unit of parallelism and placement; position of a record within a partition.
3. **How is ordering guaranteed?** Only within a partition. Same key → same partition; idempotent producer to avoid reordering on retries; one consumer per partition. [40/40 orders in sequence]
4. **How does a consumer group work?** Partitions are assigned so each has one owner in the group; groups are independent; adding members scales up to the partition count. [6 partitions / 3 workers = 2 each]
5. **What triggers a rebalance and why do we care?** Join, leave, crash, missed `max.poll.interval.ms`. Partitions move and uncommitted work is redone; frequent rebalances kill throughput. Mitigate with cooperative/sticky assignment, static membership, committing on revoke. [0 re-processed with commit in on_revoke]
6. **What is consumer lag and how do you monitor it?** Log end offset − committed offset per partition; alert when it grows; Burrow/exporters/cloud metrics.
7. **How many partitions should a topic have?** From target throughput ÷ per-partition throughput, max consumer parallelism, headroom for growth; avoid adding later for keyed topics; too many cost memory and failover time.

## Durability and storage
8. **Explain replication and ISR.** Each partition has a leader and followers; ISR = replicas caught up within `replica.lag.time.max.ms`; only ISR members are eligible leaders.
9. **What do acks=0/1/all mean?** No wait / leader wrote it / all ISR wrote it. With `min.insync.replicas=2`, `acks=all` fails rather than accept under-replicated writes. [2 brokers down: acks=all 0/5, acks=1 5/5]
10. **Best-practice durability config?** RF 3, min.insync 2, acks all, idempotence on, unclean election off, rack awareness.
11. **Retention vs compaction?** Delete old segments by time/size vs keep latest value per key (tombstones delete keys). [retention: low watermark 0 → 51; compaction kept r2=CLOSED, r1=OPEN, r3 deleted]
12. **What is `__consumer_offsets`?** Compacted internal topic holding committed offsets per group/partition.

## Semantics
13. **At-most-once vs at-least-once vs exactly-once?** Commit before processing (may lose) vs after (may duplicate) vs atomic with results. [lost 1 vs duplicated 2]
14. **How does the idempotent producer work?** Producer id + per-partition sequence numbers; broker discards duplicates; keeps order with ≤5 in-flight.
15. **How do Kafka transactions give exactly-once?** Atomic writes across partitions + offsets via `send_offsets_to_transaction`; `read_committed` consumers skip aborted data; `transactional.id` fences zombies. [crash mid-batch: 23 in, 23 out, 0 duplicates]
16. **Exactly-once into a database?** Not via Kafka transactions; store offsets with results in one DB transaction, or idempotent upserts by key/event id. [mini project totals exact after a worker crash]

## Ecosystem
17. **Why a Schema Registry?** Enforced contracts, compatibility checks, compact binary with schema ids. [JSON 86 B vs Avro 28 B]
18. **Backward vs forward compatibility?** New readers read old data (add fields with defaults; upgrade consumers first) vs old readers read new data (upgrade producers first). FULL = both.
19. **What is Kafka Connect?** Config-driven integration framework: workers, connectors, tasks, converters, SMTs, DLQ; distributed mode with REST API. Debezium for CDC, S3/warehouse sinks.
20. **What is KRaft?** Raft-based metadata quorum inside Kafka replacing ZooKeeper (removed in 4.0); faster failover, more partitions, one system. [controller failover: epoch 7 → 8]
21. **Kafka vs Kinesis vs Pub/Sub vs Event Hubs?** Same concepts (partitions/shards, offsets/sequence numbers, groups/subscriptions); managed Kafka keeps the API and features like compaction and transactions; cloud-native services trade them for integration and less ops.

## Design and troubleshooting
22. **Design a pipeline from app events to the lakehouse.** Producers with keys + idempotence → Kafka (RF 3) with Schema Registry → Spark Structured Streaming or Connect S3 sink → bronze Delta → silver MERGE → gold; DLQ; lag and freshness alerts. (Ch 14 builds the Spark part.)
23. **Consumers are lagging. What do you check?** Input rate change, per-partition lag (hot partition?), rebalance frequency, processing time per batch, downstream slowness, consumer count vs partitions, GC.
24. **Messages for one customer arrive out of order. Why?** Different keys or partitioners across producers, partitions added, retries without idempotence, consumer-side parallel processing.
25. **How do you replay last Tuesday's data?** If retained: reset a (new) group's offsets to a datetime and reprocess into an idempotent sink. If not: replay from the lake's bronze copy.

## Rapid-fire
- *Duplicate rows after every deploy* → rebalance re-delivery + non-idempotent sink.
- *Producer timeouts when one broker is down* → `min.insync.replicas` = RF.
- *One consumer at 100% CPU, others idle* → hot key / hot partition.
- *Compacted topic still has old values* → active segment not compacted yet, dirty ratio not reached.
- *Python and Java services disagree on partition* → set murmur2 in librdkafka.

---

**Next:** [16: Practice Plan and Checklist](16-practice-plan-and-checklist.md)

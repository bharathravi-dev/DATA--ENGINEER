# 14: Solutions

> Lab numbers come from [project/results/](project/results/) (2026-12-15, Kafka 4.1.1, 3 local nodes). ⚠️ NOT RUN marks reasoning without a run.

## A. Fundamentals
**1.** 12 active, 3 idle (one partition has one owner per group). Two groups of 6: each group has all 6 active, each member owning 2 partitions; both groups read everything.

**2.** Log end offset: next offset the leader will write. High watermark: last offset replicated to all ISR members (+1); consumers can read only below it. Committed offset: per group and partition, where that group will resume (the next offset to read).

**3.**
```bash
B=work/kafka_2.13-4.1.1/bin
$B/kafka-topics.sh --bootstrap-server localhost:9092 --create --topic ex3 --partitions 3 --replication-factor 3
$B/kafka-console-producer.sh --bootstrap-server localhost:9092 --topic ex3 --property parse.key=true --property key.separator=:
#   r9:a  r9:b ... then without parse.key for the unkeyed ones
$B/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic ex3 --from-beginning \
   --property print.partition=true --property print.key=true --property print.offset=true
```
All `r9` messages share one partition with consecutive offsets; unkeyed ones spread (the Java console producer uses the sticky partitioner, so a quick burst may land in one partition). ⚠️ NOT RUN as a lab; run it yourself.

**4.** It exceeds `max.poll.interval.ms` (5 min default): the consumer is considered failed, its partitions are reassigned, and its later commit fails; the work is redone by another member, possibly forever (a rebalance loop). Fixes: raise `max.poll.interval.ms`, fetch fewer records per poll (`max.poll.records`), process faster or asynchronously while still committing in order, or hand off heavy work to another system.

**5.** Sawtooth to zero hourly: a batch-style consumer (or a scheduled job) that catches up each hour: fine if the SLA allows an hour. Steadily climbing: consumers can't keep up with the input rate: scale out (up to partition count), speed up processing, check for a hot partition or a stuck member.

## B. Replication and storage
**6.** (a) Writes stop when ISR < 2: after **2** brokers fail (lab 04 step 3: `acks=all: 0/5`). (b) Committed data (acks=all) is lost only if **all 3** replicas are lost; with 2 down the data is still on the last broker.

**7.** ⚠️ NOT RUN with 3. Expected: with one broker down ISR = 2 < 3, so every `acks=all` write fails: one broker restart or failure stops all writes. It's common because "3 replicas, require 3" sounds safest, but it removes all fault tolerance for writes. Use 2 with RF 3.

**8.** Unclean election makes an out-of-sync replica leader when no ISR member is available: the partition becomes available again but **acknowledged messages that only the dead leader had are lost**, and consumers may see offsets reused. Default off favours consistency. Some teams enable it for topics where availability beats completeness (metrics, logs).

**9.** Its committed offsets point below the low watermark (data deleted). With `earliest` it restarts at the oldest retained message: it silently misses the 2 days that were deleted. With `latest` it jumps to the end and misses everything up to now. Either way: alert on lag approaching retention, and keep longer history in the lake.

**10.**
```
cleanup.policy=compact          (latest status per restaurant_id)
key = restaurant_id             (required for compaction)
min.compaction.lag.ms=60000     (keep recent history briefly)
delete.retention.ms=86400000    (tombstones visible for a day so consumers see closures)
replication.factor=3, min.insync.replicas=2
partitions: modest (e.g. 6); it's small and read from the start
```
New services read from offset 0 to build the current state, then keep consuming for updates.

## C. Semantics and ordering
**11.** (a) At-least-once (3 s of messages since the commit are redone), though auto-commit can also be at-most-once if it commits before processing finished. (b) At-most-once. (c) At-least-once (a crash after the DB write but before the commit redoes those messages); exactly-once *results* only if the DB write is idempotent or the offset is in the same DB transaction.

**12.** ⚠️ NOT RUN. Expected 0 duplicates in this lab (the crash happens between messages, right after a commit), at the cost of one synchronous commit round trip per message (much lower throughput). In general per-message commits reduce the replay window to one message but can't remove it.

**13.** Kafka transactions can atomically include Kafka writes and Kafka offset commits, nothing else; Postgres isn't part of the transaction. Designs: (1) store the offset in Postgres in the same transaction as the data and seek to it on assignment (mini project); (2) idempotent upserts keyed by event id / natural key so replays overwrite (`INSERT ... ON CONFLICT DO UPDATE ... WHERE excluded.seq > t.seq`).

**14.** Different default partitioners: Java hashes keys with murmur2, librdkafka with CRC32, so `order-17` lands in two partitions and there's no ordering between them (lab 07 §1). Fix: `partitioner=murmur2_random` in the Python producer (or route all writes through one client type).

**15.** ⚠️ NOT RUN (design). Create `topic.v2` with 24 partitions. Run a bridge consumer that copies `topic` → `topic.v2` preserving keys (Kafka Streams or a simple consumer with an idempotent producer). Switch producers to `topic.v2` at a cut-over; let the bridge drain the old topic; then move consumers to `topic.v2` starting after the bridged offsets (or have consumers read both and dedupe by event id during the overlap). Per key, all old events reach v2 before new ones only if producers stop writing the old topic before writing the new one for that key: hence a coordinated cut-over (brief pause) is the simplest safe approach.

## D. Schemas and Connect
**16.** Allowed under BACKWARD: add optional field with default ✅, delete a field ✅, `int → long` ✅ (Avro promotion). Not allowed: add required field without default ❌, rename ❌ (it's delete + add-without-default; use an alias in Avro to make it work).

**17.**
```python
def forward_problems(old, new):
    """FORWARD = consumers on the OLD schema can read data written with the NEW one."""
    return backward_problems(new, old)      # same rules with the roles swapped
```
Deleting `coupon_code` (which has a default) is FORWARD-compatible: old readers fill it from their default. Deleting a field **without** a default (e.g. `city`) is rejected under FORWARD. ⚠️ NOT RUN as written; add it to the lab and test.

**18.** Kill the worker process (or stop the lab after step 2), append lines, restart `connect-standalone` with the same configs: the source resumes from `connect.offsets`, so the topic and sink file gain only the 2 new lines. Check with `wc -l` on the sink file and the topic's high watermark. ⚠️ NOT RUN step by step.

## E. KRaft and managed services
**19.** Raft needs a majority. 3 voters tolerate 1 failure, 5 tolerate 2; 2 voters tolerate 0 (no better than 1), 4 tolerate 1 (no better than 3, more to run and slower commits).

**20.** Partitions → **shards**; consumer group → a **KCL application** (its lease table in DynamoDB assigns shards to workers) or Lambda event source mapping; committed offsets → **checkpoints** (sequence numbers) in the lease table, or store sequence numbers with results as in the mini project; DLQ → a separate stream or SQS queue (Lambda supports on-failure destinations). Ordering per key via the partition key → shard hash, same as Kafka.

## F. Mini project
**21.** ⚠️ NOT RUN. Expected: with Kafka-committed offsets, a crash after the DB commit but before the Kafka commit makes the new owner re-read that batch. The `seq` check returns `duplicate` for every re-delivered event, so totals stay correct and `duplicates ignored` becomes > 0. Without the `seq` check, revenue would be double counted for that batch.

**22.** Sketch:
```python
def lag_snapshot(group=GROUP, topic=TOPIC, parts=6):
    c = consumer(group)                       # same group id, no subscribe: just ask
    tps = [TopicPartition(topic, p) for p in range(parts)]
    committed = c.committed(tps, timeout=10)
    out = {}
    for tp in committed:
        lo, hi = c.get_watermark_offsets(tp, timeout=10)
        out[tp.partition] = hi - (tp.offset if tp.offset >= 0 else lo)
    c.close()
    return out
```
Note: the mini project stores offsets in SQLite, not Kafka, so for it compute lag from `kafka_offsets` instead of `committed()`. Run it in a thread every 2 s while workers run.

---

**Next:** [15: Interview Questions](15-interview-questions.md)

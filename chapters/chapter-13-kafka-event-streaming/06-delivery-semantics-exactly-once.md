# 06: Delivery Semantics: At-most-once, At-least-once, Exactly-once ⭐⭐

> The most asked Kafka interview topic. "Exactly-once" sounds like magic; it's really a combination of an idempotent producer, transactions, and consumers that commit offsets atomically with their results. This lesson crashes consumers on purpose and counts what's lost or duplicated.

## What you'll learn
- How commit timing decides at-most-once vs at-least-once
- The idempotent producer (no duplicates from retries)
- Transactions and `read_committed`
- Exactly-once consume-transform-produce, and its limit (Kafka to Kafka)

**Lab:** [project/labs/lab_06_delivery_semantics.py](project/labs/lab_06_delivery_semantics.py) · output in [results/labs/lab_06_delivery_semantics.txt](project/results/labs/lab_06_delivery_semantics.txt)

---

## 1. Commit timing: crash after 12 of 20 messages, then restart
```
at-most-once (commit, then process)
  first run processed 12, after restart 7 -> total 19, unique 19, missing 1, duplicates 0
at-least-once (process, then commit every 5)
  first run processed 12, after restart 10 -> total 22, unique 20, missing 0, duplicates 2
```
| | Commit | On crash | Use when |
|---|---|---|---|
| **At-most-once** | Before processing | The committed-but-unprocessed message is **lost** | Losing data is acceptable (some metrics, logs) |
| **At-least-once** | After processing | Everything since the last commit is **redone** | The default for pipelines, with idempotent processing |
| **Exactly-once** | Atomically with the result | Neither lost nor duplicated | Money, counts, anything summed |

Auto-commit is effectively "commit on a timer": depending on timing you can get either failure mode. The practical industry pattern is **at-least-once + idempotent writes** (upsert by key, MERGE in Delta, dedupe by event id), which gives exactly-once *results* without Kafka transactions.

## 2. Idempotent producer
```
enable.idempotence=true implies acks=all, retries, max.in.flight<=5; the broker drops re-sent batches
using (producer id, sequence number). librdkafka's default is false; Java's is true since Kafka 3.0.
```
Without it, a retry after a lost acknowledgement writes the batch twice, and with several in-flight requests a retry can reorder messages. With it, the broker tracks a producer id + per-partition sequence numbers and discards duplicates. Turn it on for every producer; in Python clients you must do it yourself.

## 3. Transactions
```
read_committed   sees ['committed-0', 'committed-1', 'committed-2']
read_uncommitted sees ['committed-0', 'committed-1', 'committed-2', 'aborted-0', 'aborted-1', 'aborted-2']
```
- A transactional producer (`transactional.id`) writes to many partitions/topics atomically: `begin_transaction` … `commit_transaction` or `abort_transaction`.
- Aborted records are physically in the log but marked; consumers with `isolation.level=read_committed` skip them. `read_uncommitted` (the default for most clients) sees everything.
- The `transactional.id` is stable across restarts: a new instance with the same id **fences** the old one ("zombie"), so a half-dead old process can't commit.

## 4. Exactly-once consume-transform-produce
```
run 1 committed 10 then crashed, run 2 committed 13: output has 23 records, 23 unique
first/last: ORDER-0+GST ... IDEMPOTENT-2+GST
```
Each batch: begin transaction → produce outputs → `send_offsets_to_transaction(input offsets)` → commit. Output records and the consumer's progress commit **together**. The crash mid-batch aborted that batch's outputs *and* didn't advance the offsets, so the restart redid exactly that batch: 23 inputs, 23 outputs, no duplicates. Kafka Streams and Flink's Kafka sink use this under the hood (`processing.guarantee=exactly_once_v2`).

**The limit:** this covers Kafka → Kafka. As soon as the side effect is outside Kafka (a database, an API, a file), Kafka can't include it in the transaction. Then you need one of:
1. **Idempotent writes**: upsert by a natural key or event id, so replays overwrite instead of adding.
2. **Store offsets with the results**: write results and "next offset" in one database transaction, and on startup seek to the stored offset (the mini project does this; Spark Structured Streaming's checkpoint + idempotent sinks is the same idea, Ch 14).
3. **Dedupe downstream**: keep processed event ids for a window.

## 5. Interview answer template
> "Kafka gives at-least-once by default if you commit after processing. The idempotent producer removes duplicates from retries. Transactions plus read_committed give exactly-once for consume-transform-produce within Kafka. For external sinks I make the write idempotent (MERGE on a key) or commit offsets in the same transaction as the data, so a replay can't double count."

## Try it
1. Change the at-least-once run to commit after every message. How many duplicates now? What does it cost?
2. In section 4, read the output topic with `read_uncommitted`. How many records do you see, and why?
3. Start two instances of `eos_run` with the same `transactional.id` at once. What happens to the first? ⚠️ expect a fencing error.

## Key takeaways
- Commit before processing = may lose; commit after = may duplicate.
- Always enable the idempotent producer.
- Transactions + read_committed = exactly-once inside Kafka; outside, use idempotent writes or offsets stored with results.

Next: [07: Partition keys and ordering](07-partition-keys-and-ordering.md)

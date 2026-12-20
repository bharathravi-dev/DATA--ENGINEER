# 05 · Idempotency, End-to-End Exactly-Once, Replay and Backfill ⭐⭐

> Lab: [lab_04_idempotency_replay_backfill.py](project/labs/lab_04_idempotency_replay_backfill.py) · output: [results](project/results/labs/lab_04_idempotency_replay_backfill.txt)

Every pipeline will be rerun: after a failure, after a bug fix, for a backfill, by an engineer at 2 a.m. who isn't sure whether it finished. **Idempotent** means running it N times gives the same result as running it once. It is the property that makes every other reliability practice safe.

## 1. Three ways to write a daily Gold table, run twice

```
append:              total   1,766,858.12  (truth 883,429.06)  <- doubled
overwrite partition: total     883,429.06  idempotent
MERGE on (day, city): total    883,429.06  idempotent
```

| Pattern | Use when | Delta / Spark |
|---|---|---|
| Overwrite the partition or window | The job recomputes a whole window (a day) | `replaceWhere` / delta-rs `predicate=` |
| MERGE on a business key | Updates arrive for some keys (CDC, late events) | `MERGE INTO ... ON key` (Ch 7 lesson 08) |
| Append with dedup on read | Raw Bronze only, where history matters | Keep `event_id`; dedup in Silver |

**Rule:** a job's output must be a function of its **input window**, not of how many times it ran. Pass the window as a parameter (`--day 2026-03-05`). Never use "since the last run" stored inside the job, and never use `now()` inside the transformation.

## 2. End-to-end exactly-once

"Exactly-once" across systems is really **at-least-once delivery + an idempotent sink.** For a stream into Delta, commit the batch id **in the same transaction** as the data:

```
batch 3: committed
batch 3: skipped (already committed)  <- retry after crash
sink total 26,902,627.85 = source total 26,902,627.85; last committed batch id 15
```

Lab 04 uses Delta "app transactions" (`CommitProperties(app_transactions=[Transaction(app_id, batch_id)])`). Spark's `foreachBatch` uses the same mechanism through the `txnAppId` and `txnVersion` options (Ch 14 lesson 09). Kafka's own exactly-once (transactions, Ch 13 lesson 06) covers Kafka-to-Kafka. Once data leaves Kafka, the sink must be idempotent.

## 3. Replay

Replay means reprocessing old input with current code: after a bug fix, for a new column, or to rebuild a table.
- **Keep the input.** Bronze is append-only and kept long enough (months to years); Kafka retention covers recent data.
- **Make outputs replaceable.** Partition overwrite or MERGE, as above.
- **Version the output.** Delta time travel lets you compare old vs new before switching readers (Ch 25 lesson 01).

## 4. Backfill

A backfill is a planned replay over a long range, such as 1 year (Ch 23 lesson 05).

```
30 days backfilled twice (in order, then shuffled): 180 rows, identical both times
```

- Each day overwrites only its own partition, so days are **independent**. They can run in any order, in parallel, and be retried individually.
- Run backfills on separate compute with a lower priority, so they don't break the daily SLO (lesson 04).
- Reconcile before and after: totals per day, row counts, a sample of keys.
- Parallel writers to one Delta table need a commit coordinator on cloud storage (built into Databricks and Unity Catalog; DynamoDB locking for delta-rs on S3). ⚠️ VERIFY for your setup. The lab writes sequentially.

## Interview angle
"Your job ran twice. What happens?" Describe idempotency through window parameters plus overwrite or MERGE. "Exactly-once into the lake?" At-least-once plus a sink keyed by batch id in the same commit. "Backfill a year?" Use independent daily partitions, separate compute, reconciliation, and no impact on today's SLO.

---

**Next:** [06 · Disaster Recovery: RPO and RTO](06-disaster-recovery-rpo-rto.md)

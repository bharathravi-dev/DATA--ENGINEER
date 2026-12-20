# 15: Solutions

> Numbers come from runs on 2026-12-15 (Spark 4.0.5, Delta 4.0, Kafka 4.1.1). ⚠️ NOT RUN marks answers that are reasoning without a run.

## A. Model, sources, sinks
**1.**
```python
(spark.readStream.format("kafka").option("kafka.bootstrap.servers", BOOTSTRAP)
   .option("subscribe", "foodrun.orders.ch14").option("startingOffsets", "earliest").load()
   .groupBy("partition").count()
   .writeStream.format("console").outputMode("complete")      # or "update"
   .trigger(processingTime="5 seconds").start().awaitTermination())
```
An aggregation without a watermark allows only `complete` or `update`. ⚠️ NOT RUN

**2.** A streaming DataFrame never ends, so an action that needs all rows can't return. Use a streaming aggregation (`groupBy().count()`) written to a sink, or read `numInputRows` from `q.recentProgress`, or count the sink table in batch.

**3.** No. `startingOffsets` is used only when the checkpoint has no offsets. With a checkpoint the query resumes from the last committed batch.

**4.** About 4 (500 per batch, split across partitions in proportion to their backlog, so sizes are near 500 but not exact; lab 02 got [98, 99, 98, 6] for 301 with a cap of 100). ⚠️ NOT RUN with 2,000.

**5.** Exactly-once: Delta; foreachBatch + MERGE on a key (idempotent); foreachBatch append **only** with `txnAppId`/`txnVersion`. At-least-once: Kafka, plain foreachBatch append. Console: no guarantee (testing).

## B. Output modes and triggers
**6.** (a) append (update also works, same output); (b) complete or update; (c) append, update or complete; (d) append only.

**7.** Same code with `trigger(availableNow=True)` scheduled hourly (Airflow/Databricks Job). Keep the same checkpoint location (it holds offsets and state), the same query logic, and monitor that each run finishes well within the hour. Cost drops to the run time.

**8.** `once` processes everything in a single batch and ignores `maxOffsetsPerTrigger`/`maxFilesPerTrigger`, so a big backlog can blow up memory. `availableNow` honours the limits and runs several batches, then stops.

## C. Checkpoints
**9.** `offsets/7` (input range, watermark) → sink write (Delta commit tagged with batch 7) → state store files for version 8 (stateful queries) → `commits/7`.
- Dies before `offsets/7`: batch 7 is planned again from scratch.
- After `offsets/7`, before the sink write: batch 7 re-runs with the same range.
- After the sink write, before `commits/7`: batch 7 re-runs; the Delta sink sees batch 7 already committed and skips (lab 05 showed the same with txnVersion).
- After `commits/7`: next start is batch 8.

**10.** The stored state schema doesn't match the new grouping: the query fails at start with a state schema incompatibility error (the labs enable `stateSchemaCheck`) ⚠️ NOT RUN. Changing grouping keys is not supported with an existing checkpoint. Use a new checkpoint and a new (or truncated) sink, and backfill: run from `earliest` if Kafka still has the data, or rebuild from bronze.

**11.** (1) `df.write.format("delta").mode("append").option("txnAppId", "<stable id>").option("txnVersion", batch_id)`. (2) MERGE on a unique key (event id) with `whenNotMatchedInsertAll()` only, so re-running inserts nothing new.

**12.** The offsets in the checkpoint no longer exist. With `failOnDataLoss=true` (default) the query fails. Options: rebuild the missing range from another copy (bronze, source DB re-snapshot, Kafka tiered storage/backup), then either set `failOnDataLoss=false` knowingly (accepting the gap) or start a new checkpoint from the earliest available offset and reconcile. Prevent it: retention longer than your worst outage + alerting on lag.

## D. Watermarks, windows, joins
**13.** Verified with a small file-source run (script approach as in the [tests](project/tests/test_streaming_cdc.py)):
```
batch [10:02, 10:09]  -> watermark 10:04, emitted nothing
batch [10:14]         -> watermark 10:09, emitted nothing (10:00-10:10 ends 10:10 > 10:09)
batch [10:06, 10:21]  -> 10:06 COUNTED (its window 10:00-10:10 was still open during this batch)
                         watermark 10:16, emitted 10:00-10:10 with count 3
batch [10:04]         -> dropped (numRowsDroppedByWatermark = 1): its window is closed
```
The surprise is 10:06: older than the watermark (10:09) yet counted, because for window aggregations what matters is whether the **window** is closed. 10:10–10:20 (10:14) is still open at the end.

**14.** Windows of 30 min sliding by 10: an event is in 30/10 = 3 windows: [11:50–12:20), [12:00–12:30), [12:10–12:40).
```python
orders.withWatermark("event_time", "10 minutes") \
      .groupBy(F.window("event_time", "30 minutes", "10 minutes"), "city").agg(F.sum("amount"))
```

**15.** `F.session_window("event_time", "20 minutes")` with a watermark, append mode (update was rejected for session windows in Spark 4.0.5, lab 07). A session is emitted once the watermark passes its end = last event + 20 minutes.

**16.**
```python
o = orders.withWatermark("order_time", "20 minutes").alias("o")
p = payments.withWatermark("paid_time", "20 minutes").alias("p")
o.join(p, F.expr("o.order_id = p.order_id AND p.paid_time BETWEEN o.order_time AND o.order_time + INTERVAL 15 MINUTES"))
```
Without the time condition Spark can't know when an order can no longer match, so both sides stay in state forever (inner join runs but state grows without bound; outer joins are rejected). ⚠️ NOT RUN

**17.** The first orders join before the restaurant exists: inner join drops them; left join writes NULL names, and those rows are never updated (lab 08, order 3). Fixes: left join + a periodic batch MERGE that fills missing attributes; hold unmatched orders in a retry table and re-join; or a stream-stream join with the dimension's CDC stream and a time bound.

## E. foreachBatch and CDC
**18.** See [lesson 09](09-foreachbatch-merge.md) (`row_number` by `seq` desc, MERGE with `s.seq > t.seq`). Dedupe first because MERGE errors when several source rows match one target row, and because otherwise the result would depend on which duplicate wins.

**19.** Deletes; intermediate updates between polls; changes that don't update `updated_at` (e.g. a manual SQL fix). Also: before images and exact commit order.

**20.** Latest LSN is 15 (`c`): the row exists with the values from LSN 15. The late `u lsn 11` doesn't matter because only the highest LSN per key is applied. If the target has LSN 16, nothing changes (15 < 16, guard fails).

**21.** So that Kafka log compaction can remove the key completely (the tombstone is the "latest" record for the key, and it's eventually deleted itself). Spark must skip records with a null value (they can't be parsed as an envelope); the preceding `op=d` event carries the delete.

**22.** Sketch:
- Postgres (`wal_level=logical`, `REPLICA IDENTITY FULL` on orders if you need before images) → Debezium Postgres connector on Kafka Connect (or a managed CDC service) → topic `foodrun.public.orders`, key = `order_id`, 12–24 partitions (2,000 events/s is small for Kafka; partitions for consumer parallelism), compaction + retention ≥ 7 days.
- Initial load: Debezium snapshot (`op=r`), or a bulk JDBC export + start streaming from the recorded LSN.
- Spark job: `processingTime="1 minute"` (meets < 5 min), `maxOffsetsPerTrigger` cap. foreachBatch: parse, drop tombstones, latest change per key by LSN, then **two** MERGEs: SCD1 `orders_current` (as lesson 12), and SCD2 `orders_history` (close current version, insert new version with valid_from = commit ts).
- Delta layout: liquid clustering on `order_id` (MERGE locality), optionally by order date; auto-compaction for small files; CDF on for downstream.
- Ops: monitor replication slot lag, Kafka lag, batch duration vs trigger, MERGE time; reconcile counts against the source daily.

---

**Next:** [16: Interview Questions](16-interview-questions.md)

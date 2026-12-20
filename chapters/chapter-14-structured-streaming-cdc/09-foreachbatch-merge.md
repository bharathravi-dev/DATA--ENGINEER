# 09: `foreachBatch`: MERGE a Stream into Delta ⭐⭐

> The silver table must have one row per order with its latest status, but events arrive several per order and sometimes out of order. A plain append sink can't upsert. `foreachBatch` hands you each micro-batch as a normal DataFrame, so you can run a batch MERGE (Ch 7) on it.

## What you'll learn
- The `foreachBatch` function signature and when to use it
- Deduplicate within a batch, then MERGE with an ordering guard
- Keeping it idempotent on retries
- Writing one batch to several sinks

**Lab:** [project/labs/lab_09_foreachbatch_merge.py](project/labs/lab_09_foreachbatch_merge.py) · output in [results/labs/lab_09_foreachbatch_merge.txt](project/results/labs/lab_09_foreachbatch_merge.txt)

---

## 1. The pattern
```python
def upsert(batch_df, batch_id):
    latest = (batch_df.withColumn("rn", F.row_number().over(
                  Window.partitionBy("order_id").orderBy(F.desc("seq"))))
              .filter("rn = 1").drop("rn"))                      # 1. one row per key in this batch
    (DeltaTable.forPath(spark, silver).alias("t")
       .merge(latest.alias("s"), "t.order_id = s.order_id")
       .whenMatchedUpdateAll(condition="s.seq > t.seq")           # 2. never go back in time
       .whenNotMatchedInsertAll()
       .execute())

stream.writeStream.foreachBatch(upsert).option("checkpointLocation", ck).start()
```
Step 1 matters: MERGE fails if two source rows match the same target row ("multiple source rows matched").

## 2. Lab
```
(batch id, input events, rows inserted, rows updated)
(0, 4, 3, 0)
(1, 3, 0, 2)
order 1: DELIVERED  seq 3
order 2: CANCELLED  seq 2
order 3: CREATED    seq 1
```
Batch 1 contained a replayed old `ACCEPTED` event for order 1; the `s.seq > t.seq` guard kept `DELIVERED`. Use a sequence number, version or source LSN for this guard rather than a timestamp when possible (clocks on different machines disagree).

## 3. Idempotency and other uses
- A retried batch runs the same MERGE on the same data: no change. That's idempotent by design.
- For appends inside foreachBatch use `txnAppId` + `txnVersion=batch_id` (lesson 05).
- Several sinks from one batch: `batch_df.persist()`, write to each, `unpersist()`; each write needs its own idempotency.
- Also use foreachBatch for sinks without streaming support (JDBC, an API, a warehouse via its connector).
- Cost: MERGE rewrites the files that contain matched rows. Partition or cluster the target on the merge key (liquid clustering / Z-order, Ch 7) and add a time predicate to the merge condition when you can.

## 4. Interview answer
> "For upserts I use foreachBatch: dedupe each micro-batch to the latest row per key, then MERGE into Delta with a condition that only applies newer versions. That makes replays harmless, and the checkpoint guarantees each batch is applied at least once, so the result is exactly-once."

---

**Next:** [10: What CDC Is: Query-based vs Log-based](10-what-is-cdc.md)

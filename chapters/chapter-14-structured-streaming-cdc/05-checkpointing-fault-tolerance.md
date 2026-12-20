# 05: Checkpointing and Fault Tolerance ⭐⭐

> A streaming job will crash: a node dies, a deploy restarts it, a bad record throws. The checkpoint is how it comes back without losing or duplicating data. This lesson crashes a query mid-batch and looks inside the checkpoint folder.

## What you'll learn
- What's in a checkpoint: `offsets/`, `commits/`, `sources/`, `state/`, `metadata`
- The write-ahead protocol that makes recovery exact
- Idempotent writes in `foreachBatch` with `txnAppId` / `txnVersion`
- What you can and can't change in a query that has a checkpoint

**Lab:** [project/labs/lab_05_checkpointing.py](project/labs/lab_05_checkpointing.py) · output in [results/labs/lab_05_checkpointing.txt](project/results/labs/lab_05_checkpointing.txt)

---

## 1. The protocol
```
for each batch N:
  1. decide the input range (Kafka offsets / new files)   -> write offsets/N   (the plan, before running)
  2. run the job, write to the sink
  3. mark done                                           -> write commits/N
on restart:
  last offsets/ = N but no commits/N  ->  re-run batch N with exactly the same input range
```

## 2. Lab: crash after writing batch 2, before its commit
```
table rows: 447 | checkpoint offsets/ batches ['0', '1', '2'] | commits/ batches ['0', '1']
-- restart with the same checkpoint --
table rows: 600 | distinct payment_id: 600 | source records: 600
```
Batch 2 ran twice. The second write was skipped because the `foreachBatch` function writes with
```python
df.write.format("delta").mode("append") \
  .option("txnAppId", "lab05-payments").option("txnVersion", batch_id).save(out)
```
Delta records the highest `txnVersion` committed per `txnAppId` and ignores a write with a version it has already seen. The built-in Delta sink does the same automatically (it uses the query id and batch id); inside `foreachBatch` you must do it yourself, or make the write a MERGE that's naturally idempotent (lesson 09).

**Exactly-once = replayable source + checkpointed offsets (write-ahead log) + idempotent sink.**

## 3. Inside the checkpoint
```
offsets/4 batch metadata keys: ['batchTimestampMs', 'batchWatermarkMs', 'conf']
offsets/4 Kafka positions: {"foodrun.payments.lab14":{"0":229,"1":177,"2":194}}
folders: ['commits', 'metadata', 'offsets', 'sources']  (state/ appears for stateful queries)
```
- `metadata`: the query id (stable across restarts).
- `offsets/N`: source positions + the watermark + key confs (like shuffle partitions, which are then **fixed for the life of the checkpoint**).
- `commits/N`: batch finished.
- `state/`: state store files for aggregations, dedup, joins (HDFS-backed by default; **RocksDB** state store is recommended for large state: `spark.sql.streaming.stateStore.providerClass`).
- `sources/`: file source logs (which files were seen).

## 4. Lose it and you start over
```
table rows: 1200 for 600 payments -> duplicates.
```
Without the checkpoint, the query falls back to `startingOffsets=earliest` and rewrites everything. Rules:
- One checkpoint per query, never shared. Store it next to the table (same bucket, same lifecycle and backup).
- Keep it across code deploys. **Allowed** changes: filters, projections, sink options, most stateless logic. **Not allowed** (needs a new checkpoint + backfill plan): changing grouping keys or aggregations, changing stateful operators, changing the number of shuffle partitions, switching source topics in incompatible ways ⚠️ VERIFY the exact list in the [Structured Streaming guide: recovery semantics after changes](https://spark.apache.org/docs/latest/streaming/apis-on-dataframes-and-datasets.html).
- Retention: if Kafka deletes offsets the checkpoint still needs (job down longer than retention), `failOnDataLoss` fails the query. Size retention for your worst outage.

## 5. Interview answer
> "Before a batch runs, Spark writes its offset range to the checkpoint; after the sink write it writes a commit. On restart an uncommitted batch is replayed with the same offsets, and the Delta sink skips it if it was already written. In foreachBatch I get the same with txnAppId/txnVersion or a MERGE. The checkpoint must survive deploys and never be shared between queries."

---

**Next:** [06: Watermarking and Late Data](06-watermarks-late-data.md)

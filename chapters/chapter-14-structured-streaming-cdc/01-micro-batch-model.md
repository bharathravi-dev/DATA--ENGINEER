# 01: The Micro-batch Model, `readStream` / `writeStream` ⭐

> Structured Streaming's big idea: a stream is a table that keeps growing, and your query is an ordinary DataFrame query that Spark runs again and again over only the new rows. If you know Spark DataFrames (Ch 9), you already know 80% of streaming.

## What you'll learn
- The "unbounded table" model and what a micro-batch is
- `readStream` / `writeStream` and the pieces every streaming query has
- How Spark knows what it has already processed (the checkpoint, introduced here, deep dive in lesson 05)
- Reading streaming progress metrics

**Lab:** [project/labs/lab_01_micro_batch_model.py](project/labs/lab_01_micro_batch_model.py) · output in [results/labs/lab_01_micro_batch_model.txt](project/results/labs/lab_01_micro_batch_model.txt)

---

## 1. A stream is an unbounded table
```
 input table (grows)        query (same as batch)          result table          sink
 ┌──────────────┐        ┌────────────────────────┐     ┌──────────────┐    ┌──────────┐
 │ row 1        │        │ select / filter / join │     │ city | count │    │ Delta,   │
 │ row 2        │ ─────> │ groupBy / window       │ ──> │ ...          │ ─> │ Kafka,   │
 │ ... new rows │        │                        │     │              │    │ console  │
 └──────────────┘        └────────────────────────┘     └──────────────┘    └──────────┘
   every trigger, Spark processes only the rows that arrived since the last batch
```
A **micro-batch** is one small Spark job over the new data. Each batch: (1) ask the source what's new (offsets), (2) write that plan to the checkpoint, (3) run the job, (4) write to the sink, (5) mark the batch committed. Latency is typically 100 ms to a few seconds. (Spark also has an experimental *continuous* mode and, since Spark 4.0 on Databricks, *real-time mode* ⚠️ VERIFY availability in OSS; micro-batch is what almost everyone runs.)

## 2. Anatomy of a streaming query
```python
q = (spark.readStream.format("kafka")                    # 1. source
       .option("kafka.bootstrap.servers", BOOTSTRAP)
       .option("subscribe", "foodrun.orders")
       .load()
       .select(F.from_json(F.col("value").cast("string"), schema).alias("o")).select("o.*")   # 2. transformation
       .writeStream.format("delta")                      # 3. sink
       .outputMode("append")                             # 4. output mode (lesson 03)
       .option("checkpointLocation", "/chk/orders")      # 5. checkpoint (lesson 05)
       .trigger(processingTime="30 seconds")             # 6. trigger (lesson 04)
       .start("/lake/silver/orders"))
q.awaitTermination()
```
`start()` returns a `StreamingQuery` handle immediately; the work happens in a background thread. Useful methods: `q.status`, `q.lastProgress`, `q.recentProgress`, `q.stop()`, `q.exception()`, `spark.streams.active`.

Not every operation works on streams: no `count()`/`collect()`/`show()` on a streaming DataFrame (it never ends), no sorting except after a complete-mode aggregation, no `limit` in most modes, and `distinct` needs state (use `dropDuplicatesWithinWatermark`, lesson 06).

## 3. Lab: a rate source and a folder as a stream
```
batch 0: input rows   0 ... batch duration 1824 ms     <- first batch also plans and compiles
batch 1: input rows  10, input rate 5.4/s, processed 16.6/s, batch duration 603 ms
batch 4: input rows  20, input rate 10.0/s, processed 67.3/s, batch duration 297 ms
result table: [(False, 35), (True, 35)]
```
- `processedRowsPerSecond` > `inputRowsPerSecond` means the query keeps up. If processing is slower than input for long, the backlog (Kafka lag) grows: the #1 streaming health metric (Ch 20).

```
run 1 (2 files): processed 5 rows -> table has 5
run 2 (no new files): processed 0 rows
run 3 (1 new file): processed 1 rows -> table has 6
checkpoint folders: ['commits', 'offsets', 'sources']
```
The same query run three times only processed new files, because the **checkpoint** remembers which files (or Kafka offsets) are done. That's what turns "re-run the job" into "continue the job".

## 4. Batch vs streaming: the same code
| | Batch (`spark.read`) | Streaming (`spark.readStream`) |
|---|---|---|
| Input | Everything now | Only new data each trigger |
| Ends | When done | Never (or after `availableNow`) |
| Memory of progress | None: you track watermarks yourself (Ch 12) | Checkpoint |
| Aggregations | Over all data | Kept as **state** across batches |

## 5. Interview answer
> "Structured Streaming treats a stream as an unbounded table and runs the same DataFrame query incrementally as micro-batches. Each batch's offsets are logged to the checkpoint before it runs and committed after the sink write, so a restart resumes exactly where it stopped. Stateful operators keep their state in a state store that's also checkpointed."

---

**Next:** [02: Sources (Kafka, Files, Auto Loader) and Sinks (Delta, Kafka)](02-sources-and-sinks.md)

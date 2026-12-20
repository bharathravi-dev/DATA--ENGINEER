# 14: Solutions

> Numbers quoted come from [project/results/labs/](project/results/labs/) (PySpark 4.0.5, `local[4]`, 2026-12-15). Answers marked ⚠️ NOT RUN are reasoning, not measurements; check them on your own run or cluster.

## A. Spark UI and plans
**1.** Four stages ([lab_01](project/results/labs/lab_01_spark_ui_and_plans.txt)): stage 2 (4 tasks) reads restaurants for the broadcast; stage 3 (4 tasks, one per file split) scans orders, joins, partial-aggregates and writes 33.2 MB of shuffle; stages 4 and 5 (200 tasks each) are the two aggregation levels after shuffles. They have 200 tasks because `spark.sql.shuffle.partitions=200` and AQE was off.

**2.** Bottom to top: `FileScan parquet` with `PushedFilters: [IsNotNull(status), EqualTo(status,DELIVERED)]` → `Filter` → `Project` → `HashAggregate(partial_sum)` → `Exchange hashpartitioning(city, 200)` → `HashAggregate(sum)`. Everything below the `Exchange` runs in the map stage before the shuffle: scan, filter, project, partial aggregate.

**3.** Spark aggregates twice: a **partial** aggregate in each map task (one row per city per task), then a **final** aggregate after the shuffle. Without the partial step, every input row would be shuffled: 4M rows instead of (cities × tasks) rows. That is the same reason `reduceByKey` beat `groupByKey` in Ch 8 (281.6 KB vs 2.5 MB).

## B. Partitioning
**4.** 60 GB / 128 MB ≈ **480** partitions; with 256 MB ≈ **240**. (Approximate: row groups, file count and `openCostInBytes` change the exact number.)

**5.** `repartition(8)` adds a full shuffle (3 stages, 212 tasks, 9.1 MB shuffle) after the 200-partition aggregation; `coalesce(8)` merges existing partitions without a shuffle, and Spark even folded it into the aggregation stage (12 tasks). Choose `repartition` when you need to **increase** parallelism, **rebalance** skewed/uneven partitions, partition **by a column** before a `partitionBy` write, or keep a heavy upstream parallel before writing few files (`coalesce(1)` would pull the whole last stage onto one core).

**6.** 2,000 partitions for ~7 MB of shuffle means 2,000 tasks doing almost nothing; scheduling and per-task overhead dominate (4.67 s vs 0.38 s). `4` is bad in production because it doesn't scale: a 500 GB shuffle would put 125 GB in each task (spill, OOM, no parallelism on a 100-core cluster). Size by data (shuffle bytes / 100–200 MB) or leave AQE coalescing on with a generous starting number.

## C. Joins
**7.** (a) Broadcast hash join (2 MB < 10 MB threshold). (b) Sort-merge join (both large; SHJ only if `preferSortMergeJoin=false` or hinted). (c) Non-equi: broadcast nested loop join if one side is broadcastable, else cartesian product + filter (very slow). (d) Cartesian product (or BNLJ if one side is small).

**8.** Size `Long.MaxValue` (≈ 8 EB) is never below the threshold, so Spark never auto-broadcasts it and falls back to SMJ, even for 1,000 rows. Fixes: `F.broadcast(df)` (or a `BROADCAST` hint); write the data to Parquet/Delta and read it back so Spark gets real size stats; or turn on AQE so the runtime size after a shuffle can switch the join (lesson 07).

**9.**
```python
orders.join(F.broadcast(rest), "restaurant_id")          # or rest.hint("broadcast")
orders.join(rest.hint("shuffle_hash"), "restaurant_id")
orders.join(rest.hint("merge"), "restaurant_id")
```
```sql
SELECT /*+ BROADCAST(r) */ ...      SELECT /*+ SHUFFLE_HASH(r) */ ...      SELECT /*+ MERGE(r) */ ...
FROM orders o JOIN restaurants r ON o.restaurant_id = r.restaurant_id
```

## D. Skew
**10.** In the stage's **Summary metrics**: task **duration** max vs median, **shuffle read size / records** max vs median, and **spill** concentrated in a few tasks. Rule of thumb: act when max is **> 5–10× the median** and the stage is a big share of job time (AQE's own default is 5× and > 256 MB). In lab 05, the skewed SMJ had median 0.09 s vs max 1.64 s (18×).

**11.** [Lab 05](project/labs/lab_05_skew.py) does the same with 16 salts:
```python
SALT = 8
o_s = orders.withColumn("salt", (F.abs(F.xxhash64("order_id")) % SALT).cast("int"))
r_s = rest.crossJoin(spark.range(SALT).withColumnRenamed("id", "salt"))
joined = o_s.join(r_s, ["restaurant_id", "salt"]).drop("salt")
```
The small side grows **SALT ×** (1,000 → 8,000 rows). The hot key is spread over 8 tasks. Use a deterministic salt (hash of a column) rather than `rand()` so retried tasks produce the same assignment.

**12.** AQE decides skew by partition **bytes** (`skewedPartitionThresholdInBytes`, default 256 MB, *and* `skewedPartitionFactor` × median). The first query shuffled only the join key; one repeated integer compresses to almost nothing, so the hot partition was small in bytes even though it held 60% of the rows. Carrying real columns (`total_amount`, `order_id`) made it big in bytes, and lowering the thresholds for lab-sized data (1 MB, advisory 512 KB, coalescing off) let AQE split it into many tasks (1.30 s, slowest stage 0.44 s). Lesson: skew is about bytes per task, and AQE thresholds are tuned for production-size data.

## E. AQE
**13.**
| Optimization | Config |
|---|---|
| Coalesce small shuffle partitions | `spark.sql.adaptive.coalescePartitions.enabled`, target `spark.sql.adaptive.advisoryPartitionSizeInBytes` (64 MB) |
| Switch SMJ → BHJ (or SHJ) at runtime | `spark.sql.adaptive.autoBroadcastJoinThreshold` (defaults to the static threshold), `spark.sql.adaptive.maxShuffledHashJoinLocalMapThreshold` |
| Split skewed partitions in joins | `spark.sql.adaptive.skewJoin.enabled`, `skewedPartitionFactor` (5), `skewedPartitionThresholdInBytes` (256 MB) |
All need `spark.sql.adaptive.enabled=true` (default since 3.2).

**14.** AQE re-plans only at stage boundaries, using the real output size of finished shuffle map stages. The filtered side had to *actually* be small after filtering (hence `% 1000`) and below the threshold we set (300 KB). By then both sides' map stages have already run and written shuffle files, so the shuffle write cost is paid; AQE saves the sort and the reduce-side shuffle read by reading the shuffle files locally (`AQEShuffleRead local`) and doing a hash join. That is why it's a smaller win than a static broadcast (1.44 s → 0.47 s in lab 07, but the static `F.broadcast` avoids the big side's shuffle completely).

## F. Memory, cache, spill
**15.** Unified ≈ `(8 GB − 300 MB) × 0.6` ≈ **4.6 GB** (execution and storage share it; storage is protected up to 50% of that). `spark.executor.memoryOverhead` (default max(384 MB, 10%)) is **off-heap** container memory: JVM overhead, thread stacks, network buffers and, importantly, **Python worker** memory for UDFs, pandas UDFs and Arrow.

**16.** (a) Driver OOM from `collect()`: don't collect; write the result or `limit`/aggregate first; `spark.driver.maxResultSize` turns it into a clean error (lab 08: 14.8 MiB > 8 MiB). (b) Container killed for exceeding memory with pandas UDFs: memory is outside the heap, so raise `spark.executor.memoryOverhead` (or `spark.executor.pyspark.memory`), lower `spark.sql.execution.arrow.maxRecordsPerBatch`. (c) One task OOMs in a join: skew. Fix the skew (AQE skew join, salting, broadcast the other side, filter null/default keys), don't just add memory.

**17.** With 4 partitions each sort task held ~23 MB of rows while four tasks shared ~434 MB unified memory with the cache, so execution memory ran out and Spark spilled sorted runs to disk (65.9 MB). 64 partitions meant ~1.4 MB each, which fit in memory (0 spill, 3.92 s → 2.76 s). `cache()` is a bad idea when the data is used **once**, when it's larger than memory (evictions and recomputation, or spill with `MEMORY_AND_DISK`), when it's cheap to recompute from columnar files, or when it's never `unpersist()`ed and crowds out execution memory.

## G. Pushdown, pruning, other
**18.** Parquet is columnar, so column pruning reads only the needed column chunks (20.5 MB vs 40.7 MB). A filter is pushed down too, but Parquet can only skip a **row group** when its min/max stats exclude the value. On unsorted data every row group contains every status, so nothing is skipped (~41 MB); after sorting by the filter column, row groups have narrow ranges and the read fell to 815.7 KB.

**19.** Look in `explain()` for `dynamicpruningexpression(... IN dynamicpruning#...)` or `PartitionFilters: [..., dynamicpruningexpression(...)]` on the fact scan, and compare "number of files read" in the SQL tab with DPP on and off. Make the dimension filter a plain, selective predicate on a dimension column (`kind = 'weekend'`, `date >= ...`) and join on the fact's **partition column**. DPP needs: fact partitioned by the join key, a filter on the dimension side, and the dimension side small enough to broadcast or reuse (`spark.sql.optimizer.dynamicPartitionPruning.enabled`).

**20.**
1. `df.count()` just to print: a full scan for a log line (use metrics or skip it).
2. `gst_udf`: Python UDF; use `F.col("total_amount") * 1.05`. And it runs before the filter, so it computes GST for rows that are then dropped.
3. The loop: one full job per city (`distinct().collect()` then N filters over uncached data). Write once with `.write.partitionBy("city")`.
4. `coalesce(1)` per city: single-task writes. Use `repartition("city")` before a `partitionBy` write if you want one file per city.

## H. Project
**21.** ⚠️ NOT RUN step by step. Expected: the broadcast (B1) gives most of the gain because it removes the skewed sort-merge join (shuffle 47 MB, spill, the 5.6 s task); removing the recomputation (B5) is second. With `skew=False` the baseline should be much faster and the gap smaller, which shows how much of the gain was skew-specific. Record your numbers in a table.

**22.** Template: "A [daily/hourly] job on [size] took [time] and was missing its SLA. In the Spark UI, [stage] had one task running [N×] the median and spilling [X GB]; key counts showed [hot key]. The plan showed [SMJ / Python UDF / recompute]. I [broadcast / salted / enabled AQE skew join / removed coalesce(1)]. Runtime went from [A] to [B] and cost from [C] to [D]. I verified outputs matched with `exceptAll` on a full day before switching." Lesson 12 has a filled-in version using the measured 15.84 s → 3.37 s.

---

**Next:** [15: Interview Questions](15-interview-questions.md)

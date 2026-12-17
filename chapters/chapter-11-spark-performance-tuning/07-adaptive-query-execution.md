# 07: Adaptive Query Execution (AQE) ⭐

> Spark's optimizer plans a query before reading any data, using estimates that are often wrong. **AQE** (on by default since Spark 3.2) re-plans *between stages*, using the real sizes of shuffle outputs. It does three things: coalesces small shuffle partitions, switches join strategies, and splits skewed partitions. This lesson measures the first two (skew was lesson 06).

## What you'll learn
- How AQE works: query stages and runtime statistics
- Coalescing partitions: 200 tasks → 5, measured
- Switching sort-merge → broadcast at runtime, with plans before and after
- The settings worth knowing

**Lab:** [project/labs/lab_07_aqe.py](project/labs/lab_07_aqe.py) · output in [results/labs/lab_07_aqe.txt](project/results/labs/lab_07_aqe.txt)

---

## 1. How it works
```
Without AQE:  plan everything up front ──► run all stages
With AQE:     plan ──► run stage 1 (map side of a shuffle) ──► look at real output sizes
                   ──► re-optimise the rest (coalesce, change join, split skew) ──► run stage 2 ──► ...
```
Every shuffle or broadcast boundary is a chance to re-plan. That's why AQE plans start as `AdaptiveSparkPlan isFinalPlan=false`.

## 2. Coalescing shuffle partitions
```
AQE off, 200 partitions   3.07s | stages 2 | tasks 204 | shuffle 87.2 KB
AQE on                    0.41s | stages 2 | tasks   5 | shuffle 87.2 KB
```
87 KB of shuffle data had been split into 200 partitions. AQE merged adjacent small partitions up to `advisoryPartitionSizeInBytes` (64 MB by default), leaving 1 reduce task (5 = 4 map + 1 reduce). 7.5× faster here, purely from not scheduling 199 empty-ish tasks. This is why "set `shuffle.partitions` high and let AQE coalesce" is the standard advice (lesson 03).

## 3. Switching join strategy at runtime
Orders ⋈ customers filtered to `customer_id % 1000 = 0` (200 customers), with the broadcast threshold at 300 KB:
```
customers estimated at 787.3 KB > 300 KB threshold, and Spark (no column stats) assumes a filter keeps the same size
AQE false   1.44s | stages 3 | tasks 208
    plan before run: SortMergeJoin | after run: SortMergeJoin
AQE true    0.47s | stages 4 | tasks  10
    plan before run: SortMergeJoin | after run: BroadcastHashJoin (isFinalPlan=true)
```
Statically, Spark only knows customers ≈ 787 KB, so it plans a sort-merge join. With AQE, the customers side runs first as a query stage, AQE sees its output is tiny, and **rewrites the join to a broadcast hash join** for the rest of the query. (The orders side may already have been shuffled by then; AQE then uses a local shuffle reader so the shuffle isn't wasted across the network.)

Before I lowered the threshold, both plans were already broadcast: 787 KB is under the 10 MB default. Lab design lesson: you only see AQE switch when the static estimate is *wrong*, which in production is exactly when it matters (filtered dimensions, subqueries, UDF outputs).

## 4. Settings
```
spark.sql.adaptive.enabled                                  true    (default since 3.2)
spark.sql.adaptive.coalescePartitions.enabled               true
spark.sql.adaptive.advisoryPartitionSizeInBytes             64 MB   target size after coalescing / splitting
spark.sql.adaptive.coalescePartitions.minPartitionNum       (default: cluster parallelism)
spark.sql.adaptive.skewJoin.enabled                         true
spark.sql.adaptive.skewJoin.skewedPartitionFactor           5       > 5x the median ...
spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes 256 MB  ... and > 256 MB = skewed
spark.sql.adaptive.autoBroadcastJoinThreshold               unset -> uses spark.sql.autoBroadcastJoinThreshold
spark.sql.adaptive.localShuffleReader.enabled               true
```
Tips:
- Keep AQE on. Turn it off only to read static plans (as Ch 8 did) or to reproduce a bug.
- Set `spark.sql.shuffle.partitions` high enough for your biggest stage (e.g. 1,000–5,000 on big clusters); AQE only merges, it never splits non-skewed partitions.
- Use the **SQL tab / final plan** to see what AQE actually did (`AQEShuffleRead coalesced`, `skewed`, the final join type).
- AQE doesn't apply to streaming queries, and it can't fix a plan with no shuffle boundary (a single-stage scan).

## Try it
1. Run section 2 with `advisoryPartitionSizeInBytes=16k`. How many reduce tasks?
2. Run section 3 with the default 10 MB threshold and AQE off. What does the static plan choose and why?
3. In the SQL tab, find the `AQEShuffleRead` node for section 2. What does it say?

## Key takeaways
- AQE re-plans at shuffle boundaries using real sizes.
- Coalescing removed 199 unnecessary tasks (3.07 s → 0.41 s).
- It switched a sort-merge join to broadcast when a filter made a side small.
- Set shuffle partitions generously; read the final plan.

Next: [08: Executor memory and OOM errors](08-executor-memory-and-oom.md)

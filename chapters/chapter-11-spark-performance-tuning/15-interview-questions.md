# 15: Interview Questions

> Spark tuning is where experienced candidates separate themselves. Answer with **evidence** ("in the UI I saw…"), a **cause**, a **fix**, and a **trade-off**. Numbers in brackets come from this chapter's labs.

## Spark UI and plans
1. **A job got slow overnight. Walk me through how you'd investigate.** Jobs tab → longest job → its longest stage → Summary metrics (max vs median duration, shuffle read, spill) → SQL tab for the plan (join type, rows per operator, files read) → Environment for config changes → Executors for GC/failed tasks. Then compare input size with yesterday: most "it got slow" cases are data growth, skew from a new hot key, or a plan change.
2. **What creates a new stage?** A wide dependency, i.e. a shuffle (`Exchange` in the plan): `groupBy`, `join` without broadcast, `repartition`, `distinct`, window `partitionBy`, `orderBy`.
3. **What do `*(2)` and `Exchange` mean in a physical plan?** `*(n)` is whole-stage codegen: operators fused into one generated function. `Exchange` is a shuffle; `BroadcastExchange` is a broadcast.
4. **Why are there two `HashAggregate` nodes for one `groupBy`?** Partial aggregation before the shuffle and final after; it shrinks the shuffle (Ch 8: `reduceByKey` 281.6 KB vs `groupByKey` 2.5 MB).

## Partitioning
5. **repartition vs coalesce?** `repartition` = full shuffle, can increase or decrease, balances data, can partition by column. `coalesce` = merges partitions without shuffle, only decreases, can create uneven partitions and can reduce the parallelism of the whole upstream stage. [repartition(8) 3.52 s/212 tasks vs coalesce(8) 1.27 s/12 tasks]
6. **How do you choose `spark.sql.shuffle.partitions`?** Shuffle bytes / ~128 MB target, at least a multiple of total cores; or start high and let AQE coalesce. [2,000 partitions on 7 MB: 4.67 s; 4: 0.38 s]
7. **What decides the number of partitions when reading files?** `maxPartitionBytes` (128 MB), `openCostInBytes`, file count and row-group boundaries. [128m → 4, 8m → 8, 1m → 44 partitions]
8. **Small files: why are they bad, how do you fix them?** Per-file open cost, many tiny tasks, metadata pressure. Fix at write (`repartition` before write, Delta optimized writes), compact (`OPTIMIZE`), and fix the producer (streaming trigger interval).

## Joins
9. **Compare broadcast hash, sort-merge and shuffle hash joins.** BHJ: small side copied to every executor, no shuffle of the big side, needs the small side to fit in memory. SMJ: both sides shuffled and sorted, scales to any size, can spill. SHJ: both shuffled, hash table built per partition, no sort, needs a partition of one side in memory.
10. **When won't Spark broadcast a small table?** Its size estimate is unknown or over the threshold (DataFrame from Python list = `Long.MaxValue`; heavy filters don't lower estimates without column stats), it's the side that can't be broadcast for that join type (e.g. the left side of a left outer join), or broadcasting is disabled (`-1`).
11. **Risks of raising the broadcast threshold?** Driver OOM (collected to the driver first), executor memory × every executor, broadcast timeouts, and a table that's small today grows silently.
12. **How do you join two large tables efficiently?** Filter and project before joining, join on well-distributed keys, bucket or co-partition tables joined repeatedly, ensure stats, let AQE handle skew, consider pre-aggregating one side.

## Skew
13. **How do you detect skew?** Task max ≫ median in duration and shuffle read, one task spilling, stage stuck at 199/200; confirm with a key count (`groupBy(key).count().orderBy(desc)`). [one restaurant = 60% of orders; median 0.09 s vs max 1.64 s]
14. **Explain salting.** Add a random-ish salt 0..N-1 to the big side's hot keys, replicate the small side N times with each salt, join on (key, salt). Spreads the hot key over N tasks; cost is N× the small side and an extra column. Salt only hot keys if the small side is large.
15. **Salting vs AQE skew join vs broadcast?** Broadcast if the other side is small (no shuffle, no skew) [0.95 s]. AQE skew join is automatic for sort-merge joins with skewed partitions over the thresholds [1.30 s]. Salting is manual but works for aggregations and older versions [2.68 s].
16. **Skew in a `groupBy`, not a join?** Two-phase aggregation: aggregate by (key, salt), then by key. Partial aggregation already helps for sum/count; it does not for `collect_list` or distinct counts.
17. **Null keys causing skew?** Filter nulls before the join (they never match in an inner join) or replace them with distinct random values for outer joins.

## AQE
18. **What does AQE do?** Re-optimizes at stage boundaries using real shuffle statistics: coalesces small partitions, switches SMJ → BHJ/SHJ when one side turns out small, splits skewed partitions. [200 partitions off 3.07 s vs on 0.41 s]
19. **Why didn't AQE fix my skew?** Skew join only applies to sort-merge (and shuffled hash) joins, the partition must exceed both the factor (5× median) and bytes threshold (256 MB), and some join types/sides can't be split. In lab 05 it didn't trigger until the partition was big **in bytes**.
20. **Does AQE replace manual tuning?** No. It fixes partition counts and some joins, but not reading too much data, Python UDFs, recomputation, bad file layout or driver collects.

## Memory and caching
21. **Break down executor memory.** Heap: 300 MB reserved, user memory 40%, unified 60% (execution + storage, storage protected up to 50%). Plus `memoryOverhead` off-heap (max 384 MB, 10%) for JVM, Python workers, Arrow.
22. **Classic OOM causes and fixes?** Driver: `collect`, big broadcasts, too many partitions' metadata. Executor: skewed partition, huge `collect_list`, too few partitions, wide rows. Container killed: overhead too small for Python/Arrow. Fix the cause before adding memory.
23. **cache vs persist?** `cache()` = `persist(MEMORY_AND_DISK)` for DataFrames; `persist` lets you choose (`DISK_ONLY`, `MEMORY_ONLY`, `_2` replicated, serialized). Lazy: filled by the first action. [1st 2.25 s, 2nd 0.23 s]
24. **When not to cache?** Single use, cheap columnar re-reads, larger than memory, forgot `unpersist`. Prefer writing an intermediate table for reuse across jobs.
25. **What is spill and how do you reduce it?** Execution memory runs out during sort/aggregate/join so Spark writes sorted runs to disk. More partitions, fix skew, less data per row (select fewer columns), more memory per core. [4 partitions 65.9 MB spill, 64 partitions 0]

## Other optimizations
26. **Predicate pushdown vs column pruning vs partition pruning?** Pushdown = filter evaluated by the reader using row-group stats; pruning = read only needed columns; partition pruning = skip whole directories. [columns 40.7 → 20.5 MB; sorted pushdown 41 MB → 815.7 KB; partition pruning 6.2 MB → 228.8 KB]
27. **What is dynamic partition pruning?** At runtime, the filtered dimension's join keys are used to skip fact partitions. Needs the fact partitioned by the join key and a selective dimension filter. [1.8 MB vs 6.3 MB]
28. **Why avoid Python UDFs?** Serialization to Python workers, no codegen, optimizer can't see inside. Prefer built-ins, SQL expressions, HOFs; pandas UDFs if Python is unavoidable.
29. **What is Photon?** Databricks' vectorized C++ engine for SQL/DataFrame operators. Faster for scans, joins, aggregations, Delta writes; doesn't speed up Python UDFs or RDD code; costs more DBUs, so measure cost per run.
30. **Tell me about a performance problem you solved.** Use lesson 12's structure: symptom, evidence in UI, root cause, changes, before/after numbers, verification. [15.84 s → 3.37 s, shuffle 47.3 MB → 123.2 KB, spill 25 MB → 0, outputs identical]

## Scenario rapid-fire
- *Stage stuck at 199/200 tasks* → skew; check the last task's shuffle read.
- *Job fine in dev, OOM in prod* → data growth; partition counts and broadcast sizes didn't scale.
- *Write produces 10,000 files of 1 MB* → `repartition` by output partition columns before `partitionBy`, or compaction.
- *Driver OOM with no collect* → large broadcast or `toPandas()`; check SQL tab for BroadcastExchange size.
- *Same job slower after upgrading* → compare plans (`explain("formatted")`) before and after; check AQE/ANSI defaults.

---

**Next:** [16: Practice Plan and Checklist](16-practice-plan-and-checklist.md)

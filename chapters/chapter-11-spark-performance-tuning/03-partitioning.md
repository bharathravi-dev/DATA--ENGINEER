# 03: Partitioning: repartition, coalesce, shuffle partitions, partition size ⭐

> Partitions are Spark's unit of parallelism: one task per partition per stage. Too few and cores sit idle or tasks spill; too many and you pay scheduling overhead and write thousands of tiny files. This lesson measures the three knobs: input partition size, `repartition` vs `coalesce`, and `spark.sql.shuffle.partitions`.

## What you'll learn
- How Spark decides input partitions (`maxPartitionBytes`, ~128 MB)
- `repartition` vs `coalesce`: shuffle or not, and the `coalesce(1)` trap
- Choosing `spark.sql.shuffle.partitions`, measured from 4 to 2,000
- The target: partitions of ~100–200 MB, a multiple of total cores

**Lab:** [project/labs/lab_03_partitioning.py](project/labs/lab_03_partitioning.py) · output in [results/labs/lab_03_partitioning.txt](project/results/labs/lab_03_partitioning.txt)

---

## 1. Input partitions come from file sizes
```
orders parquet on disk: 40.4 MB in 4 files
maxPartitionBytes=128m  -> 4 input partitions
maxPartitionBytes=8m    -> 8 input partitions
maxPartitionBytes=1m    -> 44 input partitions
```
For files, Spark packs splits up to `spark.sql.files.maxPartitionBytes` (default **128 MB**), never splitting below a Parquet row group, and adds `spark.sql.files.openCostInBytes` (4 MB) per file so that many small files are packed together. With 4 files of ~10 MB, the default gives 4 partitions (one per file); smaller targets split row groups across more tasks.

Lowering it is a cheap way to get more parallelism on a scan-heavy stage (more tasks, less memory each); raising it reduces tasks for many-small-files tables.

## 2. repartition vs coalesce
From 200 shuffle partitions down to 8, then write:
```
repartition(8) then write            3.52s | stages  3 | tasks  212 | shuffle    9.1 MB
coalesce(8) then write               1.27s | stages  2 | tasks   12 | shuffle    7.0 MB
coalesce(1) (one task does it all)   1.01s | stages  2 | tasks    5 | shuffle    7.0 MB
repartition(1)                       1.17s | stages  3 | tasks  205 | shuffle    8.9 MB
```
| | `repartition(n)` / `repartition(n, col)` | `coalesce(n)` |
|---|---|---|
| Shuffle | **Yes**, full shuffle (extra stage) | No: merges existing partitions on the same executor |
| Can increase partitions | Yes | No (only decreases) |
| Output partition sizes | Even (round-robin or hash by column) | Can be uneven |
| Side effect | – | **Reduces the parallelism of the whole upstream stage** |

That last row is the trap. `coalesce(8)` didn't just reduce output files: Spark merged the 200 aggregation partitions into 8 tasks (`tasks 12` = 4 scan + 8). Here that was faster because 200 was too many anyway. But `coalesce(1)` on a heavy pipeline runs **the entire last stage on one core**: on real data that's the classic "job got slower after I added coalesce(1)" problem. On this small data both `1` versions were fast; on 100 GB, `repartition(1)` (keeps the upstream parallel, then shuffles to one writer) is usually the lesser evil, and writing many files is better still.

Use:
- `coalesce(n)` to reduce file count at the end when the upstream is light.
- `repartition(n)` to increase parallelism or rebalance skewed/uneven partitions.
- `repartition(col)` / `repartition(n, col)` before `partitionBy(col)` writes (Ch 9 exercise 19: 1,399 files → 7) or to co-partition before repeated joins.

## 3. spark.sql.shuffle.partitions
Group 4M orders by 200,000 customers, sort, take 10:
```
shuffle.partitions=2000              4.67s | tasks 2004 | shuffle    8.3 MB
shuffle.partitions=200               0.83s | tasks  204 | shuffle    7.0 MB
shuffle.partitions=16                0.49s | tasks   20 | shuffle    6.9 MB
shuffle.partitions=4                 0.38s | tasks    8 | shuffle    6.9 MB
200 + AQE coalescing                 0.51s | tasks    8 | shuffle    7.0 MB
```
The default, **200**, is a guess made for clusters a decade ago. For 7 MB of shuffle, 2,000 partitions was **12×** slower than 4: thousands of tasks each doing almost nothing. On the other side, if a 500 GB shuffle went into 200 partitions, each task would handle 2.5 GB and spill or OOM.

### Sizing rule
```
shuffle partitions ≈ shuffle data size / target partition size (100–200 MB)
                     rounded to a multiple of total executor cores
```
500 GB shuffle → ~3,000–5,000 partitions. 7 MB → a handful. Because the right number differs per stage and per day, the modern answer is **AQE** (lesson 07): set a generous number (or leave 200) and let `coalescePartitions` merge small ones at runtime. The last line shows it: 200 configured, **8 tasks** ran.

## 4. Why ~128 MB?
- Big enough that per-task overhead (scheduling, opening files, JVM work) is small relative to work.
- Small enough to fit in a task's share of execution memory (lesson 08) without spilling, and to retry cheaply.
- Matches common file/row-group sizes, so a task reads whole row groups.

## Try it
1. Repeat section 3 with AQE on and `spark.sql.adaptive.advisoryPartitionSizeInBytes=1m`. How many tasks?
2. Read the orders with `maxPartitionBytes=2m` and run lab 01's query. Did the scan stage get faster with more tasks on 4 cores?
3. Explain why `df.coalesce(1).write` can be slower than `df.repartition(1).write` on a heavy job.

## Key takeaways
- Input partitions ≈ file bytes / 128 MB (`maxPartitionBytes`), packing small files.
- `repartition` shuffles and balances; `coalesce` avoids a shuffle but shrinks upstream parallelism.
- `shuffle.partitions=200` is a default, not a recommendation: 2,000 vs 4 was 4.7 s vs 0.4 s on small data.
- Aim for 100–200 MB partitions; let AQE coalesce.

Next: [04: Join tuning](04-join-tuning.md)

# 09: cache vs persist, Storage Levels, and Spill

> Caching helps when you reuse a DataFrame, hurts when you don't, and is often misused as a "make it faster" switch. Spill is what happens when a task's working data doesn't fit in memory. Both show up in the Storage tab and task metrics; the lab measures them.

## What you'll learn
- `cache()` vs `persist(level)`; storage levels; `unpersist`
- When caching pays off (reuse) and when it doesn't
- What spill is, how to see it, and how partition count removes it

**Lab:** [project/labs/lab_08_memory_cache_spill.py](project/labs/lab_08_memory_cache_spill.py) (sections 1–2)

---

## 1. Measured
```
no cache, run 1                          2.00s | input  5.4 MB
no cache, run 2                          0.44s | input  5.4 MB
MEMORY_AND_DISK (cache()), 1st (fills)   2.25s | input 40.7 MB
MEMORY_AND_DISK (cache()), 2nd (reuses)  0.23s | input 37.3 MB
    storage tab: Disk Memory Serialized 1x Replicated | partitions cached 4/4 | memory 37.3 MB | disk 0 B
DISK_ONLY, 1st (fills)                   1.56s | input 40.7 MB
DISK_ONLY, 2nd (reuses)                  0.22s | input 37.3 MB
    storage tab: Disk Serialized 1x Replicated | partitions cached 4/4 | memory 0 B | disk 37.3 MB
```
What this shows, honestly:
- **Caching is lazy and costs a run.** The first run with `cache()` was *slower* (2.25 s) than not caching, because it read **all** columns (40.7 MB vs 5.4 MB with column pruning) to fill the cache.
- **Reuse is faster** (0.23 s), but the uncached second run was already 0.44 s: Parquet with pruning and the OS file cache is fast. Caching a cheap-to-read Parquet scan barely pays off.
- Caching pays off when the cached DataFrame is **expensive to recompute** (joins, aggregations, UDFs, JSON parsing) and **used more than once** (the mini project caches the joined data that feeds two reports).
- `cache()` on a DataFrame = `persist(MEMORY_AND_DISK)` (stored serialized in Spark 3+, as the Storage tab shows).

## 2. Storage levels
| Level | Where | Use |
|---|---|---|
| `MEMORY_AND_DISK` (default for DataFrame `cache()`) | Memory, overflow to disk | Most cases |
| `MEMORY_ONLY` | Memory; partitions that don't fit are **recomputed** | Small, hot data |
| `DISK_ONLY` | Local disk | Big intermediate reused a few times; frees memory for execution |
| `*_2` (e.g. `MEMORY_AND_DISK_2`) | Replicated on 2 executors | Rarely worth it |
| `OFF_HEAP` | Off-heap memory | Needs off-heap configured |

Rules:
- Cache **after** filters and selects, not the raw table.
- Trigger it deliberately (an action) and **`unpersist()`** when done; cached blocks compete with execution memory.
- Don't cache inside loops without unpersisting the previous iteration.
- On Databricks, the **disk cache** (formerly Delta cache) caches remote Parquet/Delta files on local SSDs automatically; it's often better than `cache()` for repeated reads ⚠️ VERIFY availability per node type.
- `checkpoint()` / `localCheckpoint()` cut a long lineage (iterative algorithms); `cache()` doesn't.

## 3. Spill
```
sort 4M wide rows, 4 partitions      3.92s | tasks 12 | shuffle 91.4 MB | spill 65.9 MB | median 2.29s
same sort, 64 partitions             2.76s | tasks 72 | shuffle 89.0 MB | spill    0 B | median 0.77s
```
A sort (and SMJ, aggregation, window) needs working memory. When a task's data exceeds its share of execution memory, Spark sorts what it has, **writes it to local disk (spill)**, and merges later. It's not a failure, but it's slow: serialize, write, read, deserialize.

The Spark UI shows two numbers: **Spill (Memory)** (the deserialized size of what was spilled) and **Spill (Disk)** (the bytes written). The lab reports disk bytes.

Here 4 partitions of ~23 MB each, with ~434 MB shared by 4 tasks, spilled 66 MB. 64 partitions (~1.4 MB each) fit in memory: **no spill, 30% faster.** The fix for spill is nearly always **smaller partitions** (more shuffle partitions, AQE, fixing skew), and only then more memory per task (more executor memory or fewer cores per executor).

## Try it
1. Cache the joined orders × restaurants from lab 01 and run two different aggregations. Compare with no cache.
2. Persist with `MEMORY_ONLY` a DataFrame bigger than memory. What does the Storage tab show for "fraction cached"?
3. Find the partition count at which the lab's sort stops spilling.

## Key takeaways
- `cache()` = `persist(MEMORY_AND_DISK)`; lazy; the first run pays to fill it.
- Cache expensive, reused DataFrames after filtering; unpersist after.
- Spill = task data didn't fit in execution memory; fix with smaller partitions first.

Next: [10: Pushdown, pruning and dynamic partition pruning](10-pushdown-and-pruning.md)

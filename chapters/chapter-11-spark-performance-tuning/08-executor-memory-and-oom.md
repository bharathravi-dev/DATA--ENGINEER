# 08: Executor Memory, Cores, Overhead, and OOM Errors ⭐

> "Container killed by YARN for exceeding memory limits", "java.lang.OutOfMemoryError: Java heap space", "Total size of serialized results is bigger than spark.driver.maxResultSize". This lesson explains Spark's memory layout so those errors make sense, gives sizing rules for executors, and lists the causes and fixes of OOMs.

## What you'll learn
- Executor sizing: cores, memory, overhead, and why 5 cores is the classic number
- Unified memory: execution vs storage, reserved, user memory
- Driver vs executor OOM, and a real `maxResultSize` failure
- A cause → fix table

**Lab:** [project/labs/lab_08_memory_cache_spill.py](project/labs/lab_08_memory_cache_spill.py) · output in [results/labs/lab_08_memory_cache_spill.txt](project/results/labs/lab_08_memory_cache_spill.txt)

---

## 1. What an executor gets
```
Container / pod memory  =  spark.executor.memory            (JVM heap)
                         + spark.executor.memoryOverhead     (off-heap: JVM internals, Python workers, network buffers)
                                                              default max(384 MB, 10% of executor memory)
                         + spark.executor.pyspark.memory     (optional cap for Python workers)
                         + spark.memory.offHeap.size         (if off-heap is enabled)
```
**Python matters:** pandas UDFs, Python UDFs and `applyInPandas` run in Python processes *outside* the JVM heap, so they eat overhead. "Container killed for exceeding memory limits" with PySpark UDFs usually means raise `memoryOverhead`, not `executor.memory`.

### Sizing an executor (YARN/EMR/Kubernetes rule of thumb)
- **~4–5 cores per executor**: enough parallelism per JVM, not so many that HDFS/S3 client throughput and GC suffer.
- Leave **1 core and ~1 GB per node** for the OS and daemons.
- **Memory per executor** = (node memory − OS) / executors per node, minus overhead.

Example, nodes with 16 cores / 64 GB: 15 usable cores → 3 executors × 5 cores; 63 GB / 3 = 21 GB → `executor.memory = 19g`, `memoryOverhead = 2g`.

On **Databricks** you choose node types and the platform sets executor memory (one executor per worker node); you tune by node type, number of workers, and Spark confs rather than YARN containers ⚠️ VERIFY current defaults.

## 2. Inside the heap: unified memory
```
JVM heap (spark.executor.memory)
├── Reserved memory            300 MB, fixed
├── User memory                (1 - spark.memory.fraction) = 40%: your objects, UDF data structures, metadata
└── Unified Spark memory       spark.memory.fraction = 60% of (heap - 300 MB)
    ├── Storage                cache()/persist(), broadcast variables
    └── Execution              shuffles, joins, sorts, aggregations
        (they borrow from each other; execution can evict cached blocks down to
         spark.memory.storageFraction = 50% of unified memory, storage can't evict execution)
```
The lab's local JVM: `spark.driver.memory=1g` → **434.4 MB** of unified memory reported by the Executors tab ((1024 − 300) × 0.6 ≈ 434). That memory is shared by 4 task slots: each running task gets roughly 1/N of execution memory. More cores per executor with the same memory = less memory per task = more spill.

## 3. A real driver-side failure
```
spark.driver.maxResultSize = 8m
o.select("order_id", "total_amount").limit(2_000_000).collect()
FAILED: Total size of serialized results of 2 tasks (14.8 MiB) is bigger than spark.driver.maxResultSize (8.0 MiB)
```
`collect()`, `toPandas()`, `take(big n)`, and broadcasting a large table all pull data into the **driver**. `maxResultSize` (default 1 GB) is a guard that fails the job instead of letting the driver die with an OOM. Raising it only moves the crash. The fix is to not bring big data to the driver: write it, aggregate first, or use `toLocalIterator()` for streaming through results.

## 4. OOM causes and fixes
| Symptom | Likely cause | Fix |
|---|---|---|
| Driver OOM / maxResultSize | `collect`/`toPandas` on big data; huge broadcast; too many tasks' metadata (100k+ partitions) | Don't collect; smaller broadcast; fewer files/partitions |
| Executor `Java heap space` in a join/aggregate | Partition too big for its task's memory; skewed key | More shuffle partitions; fix skew (lesson 06); fewer cores per executor |
| Executor OOM in `collect_list`, `groupByKey`, windows | All values of a key in one task | Filter/rank before collecting; salt; avoid `groupByKey` |
| "Container killed … exceeding memory limits" | Off-heap use: Python workers, Arrow batches, netty buffers | Raise `memoryOverhead`; smaller `spark.sql.execution.arrow.maxRecordsPerBatch` |
| Executor OOM while caching | Caching too much at `MEMORY_ONLY` | `MEMORY_AND_DISK`, cache less, unpersist |
| Broadcast timeout / OOM | "Small" side isn't small | Remove the hint, raise threshold carefully, or SMJ |
| Long GC pauses, then OOM | Too much per task, too many small objects (UDFs) | More partitions, built-ins instead of UDFs, G1GC defaults |

## 5. Dynamic allocation
`spark.dynamicAllocation.enabled=true` (with shuffle tracking or an external shuffle service) adds and removes executors with load. Good for shared clusters and bursty jobs; set `minExecutors`/`maxExecutors` to bound cost. Databricks autoscaling is the platform equivalent.

## Try it
1. Compute the unified memory for `executor.memory=8g`, and each task's execution share with 4 cores.
2. Size executors for 32-core / 128 GB nodes.
3. Rerun lab 08 section 3 with `toLocalIterator()` and count rows. Does it fail?

## Key takeaways
- Container = heap + overhead (Python lives in overhead).
- Unified memory = 60% of (heap − 300 MB), shared by storage and execution; each task gets a share.
- `maxResultSize` failures mean "stop collecting big results"; raising it moves the OOM.
- Most executor OOMs are partition size, skew or collect-style operations, fixed by data layout before memory settings.

Next: [09: cache, persist and spill](09-cache-persist-spill.md)

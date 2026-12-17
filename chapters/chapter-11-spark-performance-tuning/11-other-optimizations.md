# 11: Other Optimizations: collect/count Misuse, UDFs, Photon, Small Files, Config Checklist

> The remaining wins that show up in code reviews and interviews: actions you didn't need, Python on the hot path, file layout, engine choice (Photon), and a checklist to run on any slow job.

## What you'll learn
- `count()`, `collect()`, `show()` misuse
- UDF cost recap (Ch 9 lesson 13, Ch 10 lesson 08)
- Small files and file sizing
- Photon (Databricks): what it is, when it helps
- A slow-job checklist

---

## 1. Actions you didn't mean to run
Every action is a job. Common waste:
```python
if df.count() > 0:                 # scans everything to answer "is it empty?"
    ...
# better
if not df.isEmpty():               # Spark 3.3+: stops at the first row (or df.limit(1).count())

print("rows:", df.count())         # "logging" a full job, then the real write recomputes everything
df.write...
# better: get counts from the write's metrics (Delta history numOutputRows), or cache only if reused anyway

for city in cities:                # N jobs, N scans
    df.filter(F.col("city") == city).write...
# better: one write with partitionBy("city"), or one groupBy
```
The mini project's baseline has a "logging" `count()` that costs an extra full join: one of the reasons it ran 13 stages vs 7.

`collect()` / `toPandas()` bring everything to the driver (lesson 08). `show()` is cheap only because it uses `limit`; an `orderBy` before `show()` still sorts the full data.

## 2. Python on the hot path
Measured earlier: Python UDF **3.6×** a built-in (Ch 9), **3.3×** a higher-order function on arrays (Ch 10). Plans show `BatchEvalPython` (Python UDF) or `ArrowEvalPython` (pandas UDF). Replace with built-ins or SQL expressions; use pandas UDFs for real library calls. With Photon, a UDF also forces the plan back to the non-Photon engine for that part ⚠️ VERIFY.

## 3. Small files and file sizes
Thousands of KB-sized files hurt: listing time, per-file open cost (`openCostInBytes`), metadata on the driver, and poor compression. Causes: streaming micro-batches, `partitionBy` with many tasks (Ch 9 exercise 19: 1,399 files), over-partitioned tables. Fixes:
- `repartition(col)` / `repartition(n)` before writes; `maxRecordsPerFile` to cap.
- Delta: `OPTIMIZE` (compaction), auto-optimize / optimized writes, liquid clustering (Ch 7 lesson 10–12).
- Target files of ~128 MB–1 GB for analytical tables.

## 4. Photon
Photon is Databricks' native vectorized query engine written in C++, replacing parts of Spark's JVM execution for SQL/DataFrame operations. It's API-compatible: same code, different engine underneath.
- **Helps most:** scans of Parquet/Delta, joins, aggregations, writes to Delta, wide/complex expressions; often 2–3× on SQL-heavy workloads (vendor numbers ⚠️ VERIFY for your workload).
- **Helps less / not at all:** Python UDFs, RDD code, small jobs dominated by overhead, operators Photon doesn't support (falls back to Spark for those parts; the plan shows which operators ran in Photon).
- **Costs more DBUs per hour**; it pays off when runtime falls more than the price rises. Measure on your job.
⚠️ NOT RUN: Photon is Databricks-only; nothing in this chapter's labs uses it.

## 5. Other configs worth knowing
| Setting | Why |
|---|---|
| `spark.serializer=org.apache.spark.serializer.KryoSerializer` | Faster RDD/shuffle serialization of objects (DataFrames already use Tungsten's binary format) |
| `spark.sql.files.maxPartitionBytes` | Input split size (lesson 03) |
| `spark.sql.autoBroadcastJoinThreshold` | Broadcast size (lesson 04) |
| `spark.sql.shuffle.partitions` + AQE | Shuffle parallelism (lessons 03, 07) |
| `spark.sql.parquet.filterPushdown` (default true) | Pushdown on |
| `spark.sql.execution.arrow.pyspark.enabled` | Faster `toPandas()` / `createDataFrame(pandas)` |
| `spark.speculation` | Re-launch straggler tasks elsewhere (slow nodes, not skew) |

## 6. Slow-job checklist
1. **Jobs tab**: extra jobs (counts, inference, collects)?
2. **Stages tab**: which stage dominates? Input vs shuffle vs spill?
3. **Task summary**: max ≫ median → skew (lessons 05–06). Thousands of tiny tasks → partitions (03, 07).
4. **SQL tab / plan**: pushdown & pruning (10), join types (04), Python operators (this lesson), number of exchanges.
5. **Storage tab**: caching things used once? Cached data evicted?
6. **Executors tab**: GC time, failed tasks, memory (08).
7. **Files**: too many small files? Partitioned on the right column?
8. Fix one thing at a time and **measure before and after** with the same input (lesson 12).

## Key takeaways
- Remove unnecessary actions (`count` for logging, loops of filters).
- Built-ins over UDFs; check plans for Python operators.
- Fix small files at write time; compact Delta tables.
- Photon speeds up SQL/DataFrame work on Databricks; measure cost vs speed.
- Diagnose with the UI in order, change one thing, measure.

Next: [12: Mini project: slow job to fast job](12-mini-project-slow-to-fast.md)

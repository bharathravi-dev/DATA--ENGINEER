# 09: Handling the Small-File Problem

> Every file costs a list call, an open, and a footer read, and every task has overhead. Thousands of kilobyte-sized files make tables slow to read and expensive to maintain. Know where they come from, how to measure them, and the fixes.

**Lab:** [project/labs/lab_08_small_files.py](project/labs/lab_08_small_files.py) · output [results/labs/lab_08_small_files.txt](project/results/labs/lab_08_small_files.txt) · see also Ch 7 (OPTIMIZE, Z-order) and Ch 11

---

## 1. The reproduction
Three writers that create small files from 2M orders:
```
repartition(1000) before write     1,000 live files, avg 0.03 MB
30 micro-batch appends                60 live files, avg 0.36 MB
partitionBy(high-cardinality col)    500 live files, avg 0.01 MB
repartition(4) before write            4 files,     avg 6.0 MB    (the fix at the writer)
```
`OPTIMIZE ... ZORDER BY (restaurant_id)` bin-packs the 1,000-file table into one file and the filtered scan gets faster; the old files stay on disk (time travel needs them) until `VACUUM` removes them after the retention period.

## 2. The answer
- **Diagnose:** `DESCRIBE DETAIL` (numFiles, sizeInBytes → average file size); Spark UI scan stage with thousands of tiny tasks; listing time in the driver.
- **Causes:** too many output partitions, high-cardinality `partitionBy`, frequent streaming micro-batches, many small appends (one file per API call), over-parallel writes after a wide shuffle.
- **Fix existing tables:** `OPTIMIZE` (bin-packing), Z-order or liquid clustering for common filters; `VACUUM` after the retention period (default 7 days; never 0 in production).
- **Fix the writers:** repartition to a sensible count before writing (rows × bytes per row / ~256 MB, exercise 13), optimized writes / auto compaction (`delta.autoOptimize.*` on Databricks), longer streaming triggers, partition by date not by ids.
- **Prevent:** monitor numFiles and average file size per table; schedule compaction for append-heavy tables; review `partitionBy` choices in code review.

## 3. Follow-ups
- *"Too many partitions instead of files?"* Partition only by low-cardinality columns used in filters (date); use clustering for the rest. Thousands of partition folders slow planning too.
- *"Hive/Parquet tables without Delta?"* Rewrite partitions with a compaction job (read, coalesce, overwrite) during a quiet window.
- *"Can files be too big?"* Yes: multi-GB files reduce parallelism and make updates rewrite more data; aim for 128 MB–1 GB.

## Check yourself
1. Name three writers that create small files.
2. Why do files remain on disk after `OPTIMIZE`?
3. How do you choose the repartition count for a write?

---

**Next:** [10: Reducing Cloud Cost by 30%](10-reduce-cloud-cost.md)

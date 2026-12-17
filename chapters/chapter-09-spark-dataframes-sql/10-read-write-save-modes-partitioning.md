# 10: Reading and Writing: Options, Save Modes, partitionBy ⭐

> Pipelines are read → transform → write. The write side is where data gets lost: a wrong save mode deletes a table, a bad `partitionBy` creates a million tiny files. This lesson covers the reader/writer API, the four save modes (with real results), and `partitionBy`.

## What you'll learn
- The `DataFrameReader` / `DataFrameWriter` pattern and the options that matter
- `errorifexists`, `ignore`, `append`, `overwrite`, measured
- `partitionBy`: folders, files per folder, partition pruning
- Choosing partition columns (and when not to partition)

**Lab:** [project/labs/lab_10_read_write.py](project/labs/lab_10_read_write.py) · output in [results/labs/lab_10_read_write.txt](project/results/labs/lab_10_read_write.txt)

---

## 1. The pattern

```python
df = (spark.read
      .format("csv")                       # or .csv(path) / .parquet(path) / .json(path)
      .option("header", True)
      .schema(ORDER_DDL)                   # lesson 01: declare it
      .load("landing/orders/*.csv"))

(df.write
   .format("parquet")                      # or "delta" (Ch 7), "json", "csv", "orc"
   .mode("append")
   .partitionBy("order_date")
   .option("compression", "zstd")
   .save("s3://foodrun/silver/orders"))     # .saveAsTable("foodrun.silver.orders") for a catalog table
```

### Reader options you'll actually use
| Format | Option | Why |
|---|---|---|
| CSV | `header`, `sep`, `quote`, `escape`, `multiLine`, `nullValue`, `dateFormat`, `timestampFormat` | CSV has no standard; spell everything out |
| CSV/JSON | `mode`, `columnNameOfCorruptRecord` | Bad-record handling (lesson 12) |
| JSON | `multiLine` | One JSON document spread over many lines (default expects one object per line, "JSON Lines") |
| Any file | `recursiveFileLookup`, `pathGlobFilter`, `modifiedAfter` | Pick files in nested landing folders |
| Parquet | `mergeSchema` | Union of schemas across files (slow; off by default) |

**Reading a folder reads every file in it**, including the `_SUCCESS` marker (skipped) and any junk someone copied there. Land raw files in dated folders and read the folder you mean.

## 2. Save modes

```
errorifexists (first write) : rows 100
errorifexists (again)       : [PATH_ALREADY_EXISTS] Path file:/.../orders_parquet already exists ...
ignore                      : rows 100 (silently did nothing)
append                      : rows 150
overwrite                   : rows 10
```

| Mode | If the target exists | Use for | Danger |
|---|---|---|---|
| `errorifexists` (default) | Fail | One-off exports | Breaks on re-run |
| `ignore` | Do nothing, no error | "Create once" seeds | **Silent**: your new data was dropped and nobody knows |
| `append` | Add files | Event logs, bronze | Re-running a batch **duplicates** it |
| `overwrite` | Delete everything, write new | Small full-refresh tables | Deletes partitions you didn't mean to (lesson 11) |

None of these is idempotent *and* incremental. That's why lakehouse tables use **Delta `MERGE`** or `replaceWhere` (Ch 7 lessons 08 and 13) and why plain Parquet + `overwrite` is risky: on S3, a failed overwrite can leave the folder half-deleted. Delta's transaction log makes the overwrite atomic.

## 3. partitionBy

```python
o.write.mode("overwrite").partitionBy("order_date").parquet(pp)
```
```
folders: ['order_date=2026-03-01', ..., 'order_date=2026-03-07']
files per folder: 4 (one per writing task that had rows for that date)
PartitionFilters: [isnotnull(order_date#124), (order_date#124 = 2026-03-03)]
```

- One folder per value (`col=value`, the "Hive-style" layout). The column is **removed from the files** and rebuilt from the folder name on read.
- **Files per folder = number of write tasks that had rows for that value.** The DataFrame had 4 partitions and each had rows for every date, so every folder got 4 files: 28 in total. With 200 partitions (after a shuffle) and 365 dates you'd write **73,000 files**. The fix is to `repartition("order_date")` before the write (one task per date → one file per folder) or `repartition(n, "order_date")`.
- A filter on the partition column becomes a **PartitionFilter**: Spark lists only the matching folder and never opens the others. That's partition pruning.

### Choosing a partition column
| Good | Bad |
|---|---|
| Low cardinality (dates, region): tens to a few thousand values | High cardinality (`customer_id`, `order_id`): millions of folders |
| Used in most filters | Rarely filtered on |
| Each partition ≥ ~1 GB of data (the rule of thumb for big tables) | Thousands of partitions of a few KB each: the small-file problem (Ch 7 lesson 12) |

Under ~1 TB, many teams skip partitioning on Delta and let file statistics, Z-ORDER or liquid clustering do the skipping (Ch 7 lessons 10–11). Partitioning is hard to change later; clustering isn't.

## 4. Writer options worth knowing
```
csv files: ['part-00000-...-c000.csv.gz']
maxRecordsPerFile=4000 on 10,000 rows -> 3 files
```
- `compression`: `snappy` (Parquet default), `zstd` (smaller, a bit slower to write), `gzip` for CSV/JSON.
- `maxRecordsPerFile`: caps file size without a shuffle.
- `coalesce(1)` before a write gives one file but runs the **whole last stage on one core**. OK for a 3-row export, not for a big table.
- Output names are `part-<task>-<uuid>-c000.<ext>`: you don't choose them. If a downstream system needs `report.csv`, write to a temp folder and rename with the filesystem API.

## Try it
1. Write orders with `partitionBy("order_date")` after `repartition(200)`. Count the files. Now `repartition("order_date")` first and count again.
2. Partition by `restaurant_id` and `order_date`. How many folders? Read back with a filter on only `restaurant_id`. Does pruning still happen?
3. Run the append cell twice. How would you make a re-run safe?

## Key takeaways
- Read with explicit schema and options; write with an explicit mode.
- `ignore` is silent, `append` duplicates on re-run, `overwrite` deletes: Delta MERGE/replaceWhere exist for a reason.
- `partitionBy` creates `col=value` folders; files per folder = tasks with that value. Repartition by the column first.
- Partition only on low-cardinality, commonly filtered columns.

Next: [11: Dynamic partition overwrite and bucketing](11-dynamic-overwrite-and-bucketing.md)

# 10: OPTIMIZE, ZORDER and VACUUM ⭐

> Every append, `MERGE` and streaming micro-batch adds files, and every rewrite leaves old files behind. Left alone, a table drifts into **thousands of tiny files** and **piles of dead ones**. `OPTIMIZE` packs small files into big ones, `ZORDER` arranges data so filters can skip files, and `VACUUM` deletes files no version needs any more. This lab does all three and shows the one way `VACUUM` can bite you.

## What you'll learn
- The small-file problem, measured: 40 appends → 40 files of 53 KB
- `OPTIMIZE` (bin-packing) and its metrics
- **Data skipping** with the log's min/max stats, and how `ZORDER BY` makes it work
- `VACUUM`: retention, `DRY RUN`, the safety check, and time travel breaking afterwards
- Auto compaction, optimized writes and predictive optimization

**Lab:** [project/labs/lab_10_optimize_vacuum.py](project/labs/lab_10_optimize_vacuum.py) · output in [results/labs/lab_10_optimize_vacuum.txt](project/results/labs/lab_10_optimize_vacuum.txt)

---

## 1. Small files, then OPTIMIZE

```
== 1. Small files, then OPTIMIZE ==
    after 40 appends : 40 files, average 53.1 KB
    OPTIMIZE metrics : numFilesRemoved=40 numFilesAdded=1
    after OPTIMIZE   : 1 file(s), average 1.3 MB
    files still on disk (old ones wait for VACUUM): 41
```

Why tiny files hurt:
- Every file means a footer to read, an object-store request (each with ~10–100 ms latency) and an entry in the log.
- Spark plans **at least one task per file** for small files, so 100,000 files is 100,000 tiny tasks of overhead.
- Statistics per file are less useful when files are tiny and overlapping.

`OPTIMIZE` rewrites small files into files of about **1 GB** (open-source default target, `spark.databricks.delta.optimize.maxFileSize`; Databricks may tune it automatically by table size, ⚠️ VERIFY). It's a normal commit (`remove` 40, `add` 1), so readers never see a half-done compaction, and the data doesn't change (`dataChange=false`), so streaming readers of the table ignore it.

```sql
OPTIMIZE orders;                                   -- whole table
OPTIMIZE orders WHERE order_date >= '2026-03-01';  -- only some partitions (partition columns only)
```

The old files stay on disk (41 = 40 old + 1 new) until `VACUUM`.

---

## 2. Data skipping and ZORDER

Delta keeps **min/max per column per file** in the log (lesson 06). Before reading anything, a query with `WHERE customer_id = 4321` drops every file whose range can't contain 4321. Like Parquet row groups (lesson 03), that only works if each file covers a **narrow range**.

```
== 2. Data skipping with min/max stats ==
    random order     files=8    WHERE customer_id = 4321 -> must read 8, skip 0
    after ZORDER     files=4    WHERE customer_id = 4321 -> must read 1, skip 3
      file part-00000-098  customer_id    1 .. 1251
      file part-00001-7dc  customer_id 1247 .. 2544
      file part-00002-e9a  customer_id 2540 .. 3698
      file part-00003-220  customer_id 3694 .. 5000
```

```sql
OPTIMIZE orders ZORDER BY (customer_id);
OPTIMIZE orders ZORDER BY (customer_id, restaurant_id);  -- several columns
```

**What Z-order is:** sorting by one column is easy. Sorting by two at once is impossible in the normal sense: sort by A and B is scattered. A **Z-order curve** interleaves the bits of several columns so rows close in *all* of them land in the same file. Each column gets some skipping, less than if it were sorted alone. Effectiveness drops quickly beyond 3–4 columns.

| Pick Z-order columns that are... | Avoid... |
|---|---|
| Used in `WHERE` and join keys often | Columns nobody filters on |
| High cardinality (ids, timestamps) | Low cardinality (status with 3 values): stats already skip well, or partition instead |
| Correlated with how data is queried | Partition columns (already separated by folder) |

Limits of ZORDER: it's **not incremental** (re-running rewrites the data again), and the columns are fixed per `OPTIMIZE` call, not stored with the table. **Liquid clustering** (lesson 11) fixes both and is the recommended choice for new tables on Databricks.

---

## 3. VACUUM: deleting dead files

`VACUUM` deletes files that (a) **no current version uses** and (b) were removed **longer ago than the retention period** (default **7 days**, `delta.deletedFileRetentionDuration`). It also deletes files that were never committed (leftovers of failed jobs, lesson 05).

```
== 3. VACUUM ==
    parquet files on disk: 53 | used by the current version: 4
    VACUUM RETAIN 0 HOURS -> requirement failed: Are you sure you would like to vacuum files with such a low retention period? ...
    VACUUM DRY RUN (default 7 days) would delete: 0 files
    VACUUM RETAIN 0 HOURS DRY RUN would delete: 49 files
Deleted 49 files and directories in a total of 1 directories.
    after VACUUM: parquet files on disk: 4
    current version still reads: 100000 rows
    versionAsOf 0, count(*) : 2500 rows  <- answered from log stats, no data file opened!
    versionAsOf 0, SUM(total_amount) -> [FAILED_READ_FILE.FILE_NOT_EXIST] Encountered error while reading file ...
```

Line by line:
1. **53 files on disk, 4 in use.** 49 are dead: replaced by `OPTIMIZE` and earlier writes.
2. **`RETAIN 0 HOURS` is refused** by a safety check. A long-running query or stream might still be reading an older version, and deleting its files would break it.
3. **Default `DRY RUN` would delete 0**: every dead file is minutes old, younger than 7 days.
4. The lab then turns the check off (`spark.databricks.delta.retentionDurationCheck.enabled = false`), lists 49 files with `DRY RUN`, and deletes them. **Never do this in production.**
5. The current version still works.
6. `count(*)` on version 0 still works. Delta answered it from `numRecords` in the log without opening a file.
7. `SUM(total_amount)` on version 0 **fails**: its data files are gone. **VACUUM ends time travel** to anything older than the retention window.

```sql
VACUUM orders DRY RUN;           -- always look first
VACUUM orders;                   -- default retention (7 days)
VACUUM orders RETAIN 336 HOURS;  -- keep 14 days
```

Rules:
- Run `VACUUM` regularly (weekly is common). Without it you pay for dead files forever. A table updated hourly can have 10× more dead data than live data.
- Keep retention **longer than your longest-running query or stream**, and as long as you need time travel.
- `VACUUM` only deletes **data files**. Log files are cleaned separately by log retention (30 days).

---

## 4. Letting the platform do it

| Feature | What it does | Where |
|---|---|---|
| **Optimized writes** (`delta.autoOptimize.optimizeWrite`) | Shuffles data before writing so each task writes fewer, bigger files | Delta 3.1+ and Databricks |
| **Auto compaction** (`delta.autoOptimize.autoCompact`) | After a write, compacts small files in the touched area synchronously | Delta 3.1+ and Databricks |
| **Predictive optimization** | Databricks decides when to run `OPTIMIZE`, `VACUUM` and `ANALYZE` on Unity Catalog managed tables, and runs them on serverless compute | Databricks only; on by default for many new accounts (⚠️ VERIFY yours) |

With predictive optimization on, you mostly stop scheduling maintenance jobs yourself. You still need to understand what they do, because you'll be asked about it, and because external tables and other platforms don't get it.

---

## Try it
1. Run the lab. How many files would a `VACUUM` with the default retention delete if you ran it 8 days later? Why?
2. A streaming job appends every minute. After a month the table has 43,000 files and queries are slow. Give a short-term fix and a long-term fix.
3. Analysts filter `silver.orders` by `customer_id` and by `restaurant_id`, and almost always add an `order_date` range. The table is partitioned by `order_date`. What would you Z-order by?
4. A colleague wants to set `VACUUM ... RETAIN 0 HOURS` nightly "to save money". Give two concrete things that could break.

Solutions: [17-solutions.md](17-solutions.md#10-optimize-zorder-vacuum).

---

**Next:** [11: Liquid Clustering, Change Data Feed and Deletion Vectors](11-liquid-clustering-cdf-deletion-vectors.md)

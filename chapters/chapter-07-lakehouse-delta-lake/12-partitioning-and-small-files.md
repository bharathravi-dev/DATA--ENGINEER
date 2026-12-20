# 12: Partitioning and the Small-File Problem ⭐ 🎓

> Partitioning splits a table into **one folder per value** of a column, so a query that filters on that column can skip whole folders. Used well, it's free speed. Used badly (on a column with thousands of values), it creates the **small-file problem**: the lab's over-partitioned table is 28× bigger on disk, 86× slower to write and 33× slower to query than the same data in one file.

## What you'll learn
- How `PARTITIONED BY` lays out folders, and what **partition pruning** looks like in a query plan
- What happens when you partition on a column with 5,000 values (real numbers)
- Why `OPTIMIZE` can't fix over-partitioning
- Rules for choosing partition columns, and when to use clustering instead
- Where small files come from and how to prevent them

**Lab:** [project/labs/lab_12_partitioning.py](project/labs/lab_12_partitioning.py) · output in [results/labs/lab_12_partitioning.txt](project/results/labs/lab_12_partitioning.txt)

---

## 1. Partitioning by date and pruning

```python
df.write.format("delta").partitionBy("order_date").save(path)
```
```sql
CREATE TABLE orders (...) PARTITIONED BY (order_date);
```

The lab writes 30 days of orders (60,000 rows):

```
== 1. PARTITIONED BY (order_date) ==
    folders=30 files=31 average file=41.9 KB
    first folders: ['order_date=2026-03-01', 'order_date=2026-03-02', 'order_date=2026-03-03']
    PartitionFilters: [isnotnull(order_date), (order_date = 2026-03-15)]
    rows=2000, files read rows from: 2 of 31
    WHERE city = 'Mumbai' -> PartitionFilters: [] (not a partition column)
```

- Each date gets a folder named `order_date=2026-03-01`, the same Hive-style layout as Chapter 5.
- In `explain()`, a filter on the partition column shows up as **`PartitionFilters`**. Spark reads only the matching folder(s). Here: 2 of 31 files.
- A filter on `city` gets no `PartitionFilters`. It can still use file min/max stats (`DataFilters`) but not folder pruning.
- Partition values are stored in the **folder name** (and in Delta's log), not inside the Parquet files.

---

## 2. Over-partitioning: a disaster in numbers

The same 60,000 rows, partitioned by `customer_id` (5,000 distinct values):

```
== 2. PARTITIONED BY (customer_id): too many partitions ==
    write took 85.8 s
    folders=5000 files=9978 average file=2.9 KB
    same data, not partitioned: write took 1.0 s, files=1, size=1.0 MB
    total bytes: by_customer=28.1 MB vs flat=1.0 MB
```

```
== 3. Revenue by city (best of 3 runs) ==
    flat (1 file)  0.17 s
    by_date        0.17 s
    by_customer    5.61 s
```

| | Flat | By customer | Ratio |
|---|---|---|---|
| Write time | 1.0 s | 85.8 s | **86×** slower |
| Files | 1 | 9,978 | |
| Size on disk | 1.0 MB | 28.1 MB | **28×** bigger (every tiny file repeats a header, footer, dictionaries) |
| City query | 0.17 s | 5.61 s | **33×** slower |

Why ~2 files per customer instead of 1? The DataFrame had 2 in-memory partitions, and each Spark task writes its own file into every folder it has rows for. With 200 tasks it would have been up to 200 files per folder. **Files written = tasks × partition values they touch.**

On cloud storage it's worse than on a laptop: every file is a network request.

---

## 3. OPTIMIZE can't save it

```
== 4. OPTIMIZE the over-partitioned table ==
    numFilesRemoved=9956 numFilesAdded=4978
    files in the current version now: 5000 (still about one per customer)
```

`OPTIMIZE` only compacts files **inside** a partition. It never merges across folders. 5,000 folders means at least 5,000 files forever. The only real fix is rewriting the table without that partition column (or with liquid clustering on `customer_id` instead).

---

## 4. Choosing partition columns

| Rule | Why |
|---|---|
| **Low cardinality**: tens to a few thousand values over the table's life | Each value is a folder with at least one file |
| **Each partition ≥ ~1 GB** of data (Databricks' long-standing guidance) | Smaller partitions mean small files. A 50 GB table probably shouldn't be partitioned at all |
| **Used in almost every query's `WHERE`** | Otherwise pruning never happens and you only pay the cost |
| **Values don't change** for a row | Changing a row's partition = delete in one folder, insert in another |
| Typical good choice: a **date** for large event tables | Queries filter by date; old dates can be dropped or overwritten whole |
| Typical bad choices: `customer_id`, `order_id`, timestamps to the second | Thousands to millions of values |

**Liquid clustering first.** For new Delta tables on Databricks, the recommendation is: don't partition tables under ~1 TB; use liquid clustering (lesson 11) instead. Partition by date only for very large tables where you need folder-level operations.

Useful partition operations:

```sql
-- replace one day atomically (e.g. a re-run)
INSERT INTO orders REPLACE WHERE order_date = '2026-03-15' SELECT * FROM staged;
-- or in Python: .mode("overwrite").option("replaceWhere", "order_date = '2026-03-15'")

-- drop old data cheaply: only metadata changes for whole partitions
DELETE FROM orders WHERE order_date < '2025-01-01';
```

---

## 5. Where small files come from, and fixes

| Cause | Fix |
|---|---|
| Streaming micro-batches every few seconds | Longer trigger interval; auto compaction; regular `OPTIMIZE` |
| Over-partitioning (section 2) | Fewer / coarser partition columns; liquid clustering |
| `df.write` after a wide shuffle with 200 partitions on small data | `coalesce()` / `repartition()` before writing; AQE coalescing (Ch 11); optimized writes |
| Frequent small `MERGE`s and `UPDATE`s | Deletion vectors; auto compaction; batch changes |
| Sources dropping thousands of tiny files | Ingest with Auto Loader into bronze, compact there; ask the source to batch |

Healthy file sizes for analytics tables: roughly **128 MB to 1 GB**. Check yours with `DESCRIBE DETAIL table` (`numFiles`, `sizeInBytes`): average file size = `sizeInBytes / numFiles`.

---

## Try it
1. Run the lab. Look at `explain()` for `WHERE order_date BETWEEN '2026-03-10' AND '2026-03-12'`. How many folders are read?
2. FoodRun's `events` table gets 200 GB a day and is kept for 2 years. Every query filters by event date, and many also by `city` (40 values). Propose a layout. Would you partition by `city` too?
3. `DESCRIBE DETAIL` on `silver.rider_pings` says `numFiles = 412,000`, `sizeInBytes = 820 GB`. What's the average file size, and what would you do?
4. A job overwrites the whole of `gold.daily_city_revenue` every hour, although only today's rows change. Rewrite it to replace just today.

Solutions: [17-solutions.md](17-solutions.md#12-partitioning).

---

**Next:** [13: Medallion Architecture: Bronze → Silver → Gold](13-medallion-architecture.md)

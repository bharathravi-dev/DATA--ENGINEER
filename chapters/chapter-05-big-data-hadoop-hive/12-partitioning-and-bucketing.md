# 12: Partitioning and bucketing ⭐⭐

> Hive has no indexes like PostgreSQL's B-trees. Its main speed trick is simpler: **don't read files you don't need.** Partitioning splits a table into folders so a query can skip whole folders. Bucketing splits each folder into a fixed number of files so joins and sampling get cheaper. This lesson teaches both, starting with partitions. They are the one idea in this chapter you will use in every tool after Hive.

## What you'll learn
- What a partition is (a folder) and why it makes queries faster
- **Partition pruning**, and how to check that it happened
- Static vs dynamic partition loading
- How to register folders that already exist (`MSCK REPAIR`, `ADD PARTITION`)
- How to pick a partition column, and the over-partitioning trap
- What a bucket is (a file chosen by hash), and what buckets are good for

---

## 1. The problem: every query reads everything

Picture the 100,000 generated orders sitting in one big table folder. You ask:

```sql
SELECT COUNT(*) FROM orders WHERE order_date = '2026-03-03';
```

Without partitions, Hive must open **every** file and check every row's date, just to keep one day out of seven. With 7 days that's wasteful. With 3 years of data it's 1,095 days read to answer a question about one.

The fix is to store each day in its own folder and let Hive skip the other folders entirely.

---

## 2. A partition is just a folder

Look at how the generated data is laid out ([project/generate_orders.py](project/generate_orders.py) wrote it):

```
/tmp/foodrun/raw/
├── order_date=2026-03-01/orders.csv     14,285 rows
├── order_date=2026-03-02/orders.csv     14,285 rows
├── order_date=2026-03-03/orders.csv     14,285 rows
├── order_date=2026-03-04/orders.csv     14,285 rows
├── order_date=2026-03-05/orders.csv     14,285 rows
├── order_date=2026-03-06/orders.csv     14,285 rows
└── order_date=2026-03-07/orders.csv     14,290 rows
```

Each folder name has the form `column=value`. That is Hive's partition naming convention, and every tool after Hive (Spark, Delta Lake, Iceberg's hidden partitions aside) understands it.

Now the table definition from lesson 11:

```sql
CREATE EXTERNAL TABLE orders_raw (
  order_id INT, order_time STRING, city STRING, restaurant_id INT,
  restaurant_name STRING, cuisine STRING, customer_id INT,
  status STRING, payment_method STRING, total_amount INT
)
PARTITIONED BY (order_date STRING)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/tmp/foodrun/raw';
```

Two things to notice:

1. **`order_date` is not in the column list.** It's in `PARTITIONED BY` instead. Writing it in both places is an error.
2. **`order_date` is not inside the CSV files either.** Open one:

   ```
   1001,07:27:19,Mumbai,4,Slice Street,Pizza,3359,DELIVERED,UPI,250
   ```

   Ten values, no date. Hive takes the date from the **folder name** and shows it as if it were the last column. That's why it's sometimes called a *virtual* column.

```sql
SELECT order_id, city, order_date FROM orders_raw LIMIT 1;
-- 1001   Mumbai   2026-03-01      ← order_date came from the folder name
```

---

## 3. Partition pruning: skipping folders

When your `WHERE` filters on the partition column, Hive looks up the matching partitions in the Metastore **before** reading any data, and reads only those folders. This is called **partition pruning**.

```sql
SELECT COUNT(*) FROM orders WHERE order_date = '2026-03-03';
-- Expected: 14285   (computed with Python, matched in Hive 4.0.0)
```

Hive reads 1 folder of 7, about one-seventh of the data. On a real table with years of history, this is the difference between seconds and hours.

### How to check pruning happened

```sql
EXPLAIN DEPENDENCY
SELECT COUNT(*) FROM orders WHERE order_date = '2026-03-03';
```

The output is a small JSON document listing the input tables and **input partitions**. You want to see exactly one partition, `order_date=2026-03-03`. If you see all seven, pruning didn't happen. In Hive 4.0.0 it prints one line like this (wrapped here):

```
{"input_tables":[{"tablename":"foodrun@orders","tabletype":"EXTERNAL_TABLE"}],
 "input_partitions":[{"partitionName":"foodrun@orders@order_date=2026-03-03"}]}
```

Count the entries in `input_partitions`. (Checked on apache/hive:4.0.0, 2026-12-13. Other versions may lay it out differently; the idea is the same.)

### Things that stop pruning

| Query | Prunes? | Why |
|---|---|---|
| `WHERE order_date = '2026-03-03'` | ✅ | Plain comparison on the partition column |
| `WHERE order_date BETWEEN '2026-03-01' AND '2026-03-03'` | ✅ | Range on the partition column. 3 folders read |
| `WHERE order_date IN ('2026-03-01', '2026-03-05')` | ✅ | 2 folders read |
| `WHERE city = 'Mumbai'` | ❌ | `city` is a normal column. All 7 folders read |
| `WHERE order_time LIKE '2026-03-03%'` | ❌ | Wrong column. Also no match: order_time holds only the time |
| `WHERE substr(order_date, 9, 2) = '05'` | ✅ in Hive 4.0.0 | A function of the partition column. Hive works it out for each folder name. 1 folder read |

> **Tested: Hive 4 can prune through a function on the partition column.** On apache/hive:4.0.0 (2026-12-13), `EXPLAIN DEPENDENCY` showed:
>
> | `WHERE` | Partitions listed |
> |---|---|
> | `substr(order_date, 1, 10) = '2026-03-05'` | 1 (2026-03-05) |
> | `substr(order_date, 9, 2) = '05'` | 1 (2026-03-05) |
> | `substr(order_date, 1, 7) = '2026-04'` | 0 |
> | `substr(order_date, 1, 7) = '2026-03'` | all 7 (correct: every day in the data is in March) |
>
> Hive checks the function against each partition's folder name before it reads any files. Older Hive versions and other engines may not do this, so the safe habit is still a plain comparison on the column itself, such as `WHERE order_date BETWEEN '2026-03-01' AND '2026-03-31'`.

There's a safety setting for this: with `SET hive.mapred.mode=strict;` (older Hive) or the newer `hive.strict.checks.no.partition.filter=true` setting, Hive **refuses** to run a query on a partitioned table that has no partition filter. Some companies turn it on so nobody accidentally scans 5 years of logs. In the apache/hive:4.0.0 image, `hive.strict.checks.no.partition.filter` is `false` (off) and `hive.mapred.mode` is not set (checked 2026-12-13).

---

## 4. Getting data into partitions

### 4a. Static partitions: you name the partition

You say which partition the data goes into:

```sql
INSERT OVERWRITE TABLE orders PARTITION (order_date = '2026-03-03')
SELECT order_id, order_time, city, restaurant_id, restaurant_name, cuisine,
       customer_id, status, payment_method, total_amount
FROM orders_raw
WHERE order_date = '2026-03-03';
```

Notice the `SELECT` has **10** columns, not 11. The 11th, the date, is fixed in the `PARTITION (…)` clause.

This is what a daily pipeline does: "load today's data into today's partition". Because it's `OVERWRITE`, re-running it for the same day replaces that day and doesn't duplicate it. That's the idempotence idea from lesson 10, per partition.

`LOAD DATA` works the same way: `LOAD DATA INPATH '…' INTO TABLE t PARTITION (order_date='2026-03-03');`

### 4b. Dynamic partitions: Hive works out the partition from the data

Loading 7 days one statement at a time is tedious. With **dynamic partitioning**, Hive reads the partition value from each row and creates the folders itself. This is exactly what [01_create_tables.hql](project/hive/01_create_tables.hql) does:

```sql
SET hive.exec.dynamic.partition=true;
SET hive.exec.dynamic.partition.mode=nonstrict;

INSERT OVERWRITE TABLE orders PARTITION (order_date)      -- no value given
SELECT order_id, order_time, city, restaurant_id, restaurant_name, cuisine,
       customer_id, status, payment_method, total_amount,
       order_date                                         -- must be LAST
FROM orders_raw;

SHOW PARTITIONS orders;
-- order_date=2026-03-01
-- ...
-- order_date=2026-03-07
```

The rules:

1. **The partition column must be the last column of the `SELECT`.** Hive matches it by position, not by name. Put a different column last and you get partitions named after order totals.
2. **`mode=nonstrict`** is needed when *every* partition column is dynamic. In the default `strict` mode, Hive insists at least one partition column is static, to protect you from accidentally creating thousands of folders.
3. **Limits.** By default Hive stops if one statement would create more than **1,000** partitions in total (`hive.exec.max.dynamic.partitions`) or more than **100** on one node (`hive.exec.max.dynamic.partitions.pernode`). If you hit them, the query fails. That's usually a sign you partitioned by the wrong column.

| | Static | Dynamic |
|---|---|---|
| Who chooses the partition | You, in `PARTITION (order_date='…')` | Hive, from the last `SELECT` column |
| Typical use | Daily job loading one known day | Backfilling many days at once, first load |
| Settings needed | None | `dynamic.partition=true`, usually `mode=nonstrict` |
| Risk | Typo puts data in the wrong partition | Bad data creates junk partitions (e.g. `order_date=__HIVE_DEFAULT_PARTITION__` for NULL dates) |

---

## 5. Folders that already exist: `MSCK REPAIR` and `ADD PARTITION`

Here's a surprise that catches everyone once. You create `orders_raw` over a folder that already contains the 7 day-folders, and then:

```sql
SELECT COUNT(*) FROM orders_raw;
-- 0
```

Zero, not 100,000. The Metastore keeps a **list of partitions**, and creating the table doesn't scan the folder. As far as Hive knows, the table has no partitions yet.

Two ways to fix it:

```sql
-- Option 1: let Hive scan the folder and register every col=value sub-folder
MSCK REPAIR TABLE orders_raw;

-- Option 2: register one partition yourself (the folder can have any name)
ALTER TABLE orders_raw ADD IF NOT EXISTS
  PARTITION (order_date = '2026-03-08')
  LOCATION '/tmp/foodrun/raw/order_date=2026-03-08';
```

```sql
SHOW PARTITIONS orders_raw;    -- now lists the 7 days
SELECT COUNT(*) FROM orders_raw;
-- Expected: 100000   (computed with Python, matched in Hive 4.0.0)
```

| | `MSCK REPAIR TABLE` | `ALTER TABLE … ADD PARTITION` |
|---|---|---|
| What it does | Scans the whole table folder, adds every partition it finds | Adds the one partition you name |
| Folder names | Must follow `col=value` | Can be anything (you give `LOCATION`) |
| Speed on a big table | Slow: lists every folder | Fast |
| Typical use | One-off fix, first setup | A daily pipeline adding today's folder |

The rule to remember: **if data arrives in a new folder by some route other than a Hive `INSERT`, the Metastore doesn't know about it until you tell it.** A Hive `INSERT … PARTITION` registers the partition for you.

---

## 6. Choosing a partition column

Partition by the column people **filter on most**, as long as it has a **modest number of distinct values**.

| Candidate for FoodRun orders | Distinct values | Good partition? |
|---|---|---|
| `order_date` | 1 per day, about 365 a year | ✅ The classic choice. Nearly every query asks for a date range |
| `city` | 4 | 🤷 Few values, so few folders, but only useful if most queries filter one city |
| `customer_id` | 19,865 in one week | ❌ Thousands of tiny folders |
| `order_id` | 100,000 | ❌❌ One folder per row |

### The over-partitioning trap

Each partition is at least one folder and one file. Partition by `customer_id` and you get about 20,000 folders, each holding a file of roughly 5 rows. That brings back lesson 5's **small-files problem**: the NameNode tracks every file, and every task that opens a tiny file wastes most of its time on startup. The query gets *slower*, not faster, and the dynamic-partition limits from section 4 will usually stop you anyway.

A common rule of thumb is to aim for partitions with at least hundreds of megabytes each (⚠️ VERIFY: the exact guidance varies by team and tool). Our 7 partitions are tiny (about 1 MB each), which is fine for learning but would be over-partitioned in real life. A real FoodRun table with millions of orders a day would be a good fit for daily partitions.

### More than one partition column

```sql
PARTITIONED BY (order_date STRING, city STRING)
```

This gives nested folders: `order_date=2026-03-03/city=Mumbai/`. It prunes on either column. The number of folders multiplies, though: 365 days × 4 cities = 1,460 folders a year. Put the column with fewer values or the most common filter first, and keep the total count sane.

---

## 7. Bucketing: a fixed number of files

Partitioning works for columns with few values. But what about `customer_id`, with ~20,000 values? You can't partition by it, yet joins and lookups on it are common. **Bucketing** handles this.

```sql
CREATE TABLE orders_by_customer (
  order_id INT, customer_id INT, city STRING, status STRING, total_amount INT
)
CLUSTERED BY (customer_id) INTO 4 BUCKETS
STORED AS ORC;

INSERT OVERWRITE TABLE orders_by_customer
SELECT order_id, customer_id, city, status, total_amount FROM orders_raw;
```

Hive computes, for each row:

```
bucket number = hash(customer_id)  mod  4
```

and writes the row into that bucket's file. The table folder ends up with exactly **4 files**, one per bucket (file names such as `000000_0` … `000003_0`).

Two guarantees follow:

1. **All rows for one customer are in the same file.** The same `customer_id` always gives the same hash.
2. **The number of files is fixed**, however many customers there are. No small-files explosion.

### What the 4 buckets would hold

For a simple picture, suppose the hash of a whole number is the number itself (Hive's original behaviour for INT columns). Then the bucket is just `customer_id mod 4`:

| Bucket | Rule | Rows | Distinct customers |
|---|---|---|---|
| 0 | customer_id mod 4 = 0 | 25,002 | 4,974 |
| 1 | customer_id mod 4 = 1 | 25,053 | 4,966 |
| 2 | customer_id mod 4 = 2 | 25,063 | 4,962 |
| 3 | customer_id mod 4 = 3 | 24,882 | 4,963 |

(Computed from the generated CSVs with Python. The 4 customer counts add up to 19,865, the number of distinct customers.)

> **Newer Hive hashes differently.** Hive 3+ tables use `bucketing_version=2`, which hashes with **Murmur3** instead of `mod`, so in your container the rows per bucket will differ from this table. They should still be roughly equal, and rule 1 above still holds. On apache/hive:4.0.0 (2026-12-13), `DESCRIBE FORMATTED orders_by_customer` showed `bucketing_version 2`, `Num Buckets: 4`, `Bucket Columns: [customer_id]`, and four files `000000_0` … `000003_0`.

### Partitions vs buckets

| | Partition | Bucket |
|---|---|---|
| Physical form | A **folder** per value | A **file** per hash slot |
| How many | One per distinct value (can explode) | Fixed number you choose |
| Good column | Few values, used in filters (date) | Many values, used in joins (customer_id) |
| Speeds up | Filters (`WHERE`): skip folders | Joins, sampling, some lookups |
| Declared with | `PARTITIONED BY` | `CLUSTERED BY … INTO n BUCKETS` |
| Can combine? | Yes: each partition folder holds n bucket files | |

---

## 8. What buckets are good for

### Sampling

To try a query on a quarter of the customers:

```sql
SELECT COUNT(*) FROM orders_by_customer
TABLESAMPLE (BUCKET 1 OUT OF 4 ON customer_id);
```

Because the table is already bucketed on `customer_id` into 4, Hive can read just bucket 1's file instead of scanning everything (⚠️ VERIFY whether bucket 1 here means file `000000_0`; the numbering in `TABLESAMPLE` starts at 1). You get about 25,000 rows (Hive 4.0.0 returned **25,117**: not one of the `mod` numbers above, because of Murmur3), and all the orders for each customer you got, which a random sample wouldn't promise.

### Joins

If two tables are both bucketed on the join key into the same number of buckets (or one count a multiple of the other), then bucket 0 of table A can only ever match bucket 0 of table B. Hive can join them bucket by bucket instead of shuffling everything:

- **Bucket map join:** load one small bucket at a time into memory, rather than the whole small table.
- **Sort-merge-bucket (SMB) join:** if both tables are also `SORTED BY` the key inside each bucket, Hive merges the two sorted files like a zipper. No shuffle, little memory.

<details>
<summary><b>Go deeper: settings and history</b></summary>

- In Hive 1.x you had to `SET hive.enforce.bucketing=true;` before inserting, or Hive would happily write a "bucketed" table with the wrong number of files. Hive 2+ always enforces bucketing (⚠️ VERIFY). In Hive 4.0.0 the setting no longer exists: `SET hive.enforce.bucketing;` prints "is undefined".
- Bucket map join and SMB join are switched on by settings such as `hive.optimize.bucketmapjoin` and `hive.optimize.bucketmapjoin.sortedmerge`. Defaults vary by version. In the apache/hive:4.0.0 image both are `false` (checked 2026-12-13).
- **Spark has its own bucketing** (`bucketBy`), using a different hash function, so a Hive-bucketed table and a Spark-bucketed table can't use each other's buckets. Delta Lake drops bucketing entirely in favour of **Z-ordering** and **liquid clustering**. You'll meet both in the Databricks chapters. The idea of keeping related rows in the same files survives; the mechanism changes.
</details>

---

## 9. Partitioning in the tools after Hive

What you learned here carries straight over:

- **Spark** writes partitioned data with `df.write.partitionBy("order_date")`, producing the same `order_date=…/` folders, and prunes the same way.
- **Delta Lake** tables are partitioned the same way (and add file-level statistics that skip files *inside* a partition). Iceberg goes further with *hidden partitioning*, so queries don't need to know the partition column. That's in Chapter 7.
- **Cloud warehouses** (BigQuery partitioned tables, Snowflake micro-partitions) apply the same "skip what you don't need" idea, with less manual work.

---

## Common mistakes
1. **Putting the partition column in both the column list and `PARTITIONED BY`.** Hive rejects it. It goes in `PARTITIONED BY` only.
2. **Forgetting `MSCK REPAIR` / `ADD PARTITION` after files land.** The table returns 0 rows, or misses the newest day.
3. **Partition column not last in a dynamic `INSERT … SELECT`.** Hive matches by position, so you get garbage partitions.
4. **Partitioning by a column with thousands of values.** Too many folders and tiny files, slower queries, and it often hits the 1,000/100 limits.
5. **Filtering on a non-partition column and expecting pruning.** `WHERE city='Mumbai'` on a date-partitioned table still reads every folder.
6. **Using buckets when you need partitions, or the other way round.** Filters on a few values → partitions; joins on a key with many values → buckets.

## Interview questions
1. What is a partition in Hive, physically?
2. What is partition pruning, and how can you check it happened?
3. Static vs dynamic partitioning: what's the difference, and which settings does dynamic need?
4. You copied new folders into an external table's location, and the queries don't see them. Why, and how do you fix it?
5. How do you choose a partition column? What goes wrong if you choose badly?
6. What is bucketing, and how is it different from partitioning?
7. What is an SMB join, and what does it need?

## Try it yourself (answers in [16-solutions.md](16-solutions.md#12-partitioning-and-bucketing))
1. `orders` is partitioned by `order_date`. For each query, how many of the 7 folders are read? (a) `WHERE order_date >= '2026-03-05'` (b) `WHERE city = 'Chennai'` (c) `WHERE order_date = '2026-03-02' AND city = 'Chennai'` (d) no `WHERE` at all
2. A new day arrives: an ingestion job copies `order_date=2026-03-08/orders.csv` into `/tmp/foodrun/raw`. Write the statement that makes `orders_raw` see it (the fast way, not `MSCK`).
3. Write a static-partition `INSERT OVERWRITE` that loads only 2026-03-08 from `orders_raw` into `orders`. Why is running it twice safe?
4. Someone proposes `PARTITIONED BY (order_date STRING, customer_id INT)`. Using the numbers in this lesson, about how many folders would one week create, and what would you suggest instead?
5. With the simple `customer_id mod 4` rule from section 7, which bucket holds customers 1, 2, 3, 4, 6 and 7 from the sample data?

**Next:** [13-hive-file-formats.md](13-hive-file-formats.md)

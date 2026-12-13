# 10: HiveQL basics ⭐

> HiveQL is the SQL dialect of Hive. If you finished Chapter 1, about 90% of it will feel familiar: SELECT, WHERE, GROUP BY, JOIN and window functions all work the way you expect. This lesson teaches the familiar parts on the 12-row FoodRun sample, then spends most of its time on the parts that are **different** in Hive, because those are the parts that trip people up and come up in interviews.

## What you'll learn
- How to create a table over a CSV file and load it
- SELECT, WHERE, GROUP BY, HAVING, CASE and JOIN in HiveQL
- Two surprises: `/` always returns a decimal number, and bad values become NULL
- Window functions: `ROW_NUMBER()` and a running total
- Hive's four sorting keywords: `ORDER BY`, `SORT BY`, `DISTRIBUTE BY`, `CLUSTER BY`
- How to write data: `INSERT INTO`, `INSERT OVERWRITE`, CTAS, and why UPDATE and DELETE need special tables
- Hive's complex types: `ARRAY`, `MAP`, `STRUCT`, and `explode`

> **About the results in this lesson.** Every "Expected result" table was first computed from `project/data/orders_sample.csv` with a short Python script, then checked by running [project/run_hive_docker.sh](project/run_hive_docker.sh) on `apache/hive:4.0.0` (2026-12-13). Every number matched. Beeline prints the same column headers as the tables here, inside `+----+` borders, and shows decimals the way the tables do (for example `260.0` and `797.33`). All the queries are collected in [project/hive/00_hiveql_basics.hql](project/hive/00_hiveql_basics.hql).

---

## 1. Create a table and load a CSV file

The file `project/data/orders_sample.csv` has a header line and 12 orders. In Hive, you first describe the file (create a table), then put the file into the table's folder.

```sql
CREATE DATABASE IF NOT EXISTS foodrun;
USE foodrun;

CREATE TABLE orders_sample (
  order_id        INT,
  order_date      STRING,
  order_time      STRING,
  city            STRING,
  restaurant_id   INT,
  restaurant_name STRING,
  cuisine         STRING,
  customer_id     INT,
  status          STRING,
  payment_method  STRING,
  total_amount    INT
)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
TBLPROPERTIES ('skip.header.line.count' = '1');

LOAD DATA LOCAL INPATH '/tmp/foodrun/orders_sample.csv'
INTO TABLE orders_sample;
```

Line by line:

| Part | What it means |
|---|---|
| `ROW FORMAT DELIMITED FIELDS TERMINATED BY ','` | "Each line is one row; columns are separated by commas." |
| `STORED AS TEXTFILE` | The data is plain text. (Lesson 13 covers faster formats.) |
| `'skip.header.line.count' = '1'` | Ignore the first line of each file, because it holds column names. |
| `LOAD DATA LOCAL INPATH` | **Copy** a file from the HiveServer2 machine's own disk into the table's folder. |
| `LOAD DATA INPATH` (no `LOCAL`) | **Move** a file that is already in HDFS into the table's folder. The original disappears from where it was. |

`LOAD DATA` does **no checking and no conversion**. It only moves a file. If the file has the wrong columns, you find out later, when queries return NULLs (schema-on-read, lesson 9).

> **Dates as STRING.** We store `order_date` as `STRING` to keep the first lesson simple. Hive also has `DATE` and `TIMESTAMP` types; `'2026-03-01'` converts to a DATE cleanly. Many real Hive tables keep partition dates as strings, as you will see in lesson 12.

### Hive's data types in one table

| Kind | Types | FoodRun example |
|---|---|---|
| Whole numbers | `TINYINT`, `SMALLINT`, `INT`, `BIGINT` | `order_id INT` |
| Decimals | `FLOAT`, `DOUBLE`, `DECIMAL(p,s)` | a rating like `4.6` as `DECIMAL(2,1)` |
| Text | `STRING`, `VARCHAR(n)`, `CHAR(n)` | `city STRING` |
| Yes/no | `BOOLEAN` | `is_pure_veg` |
| Time | `DATE`, `TIMESTAMP` | `order_date` could be a `DATE` |
| Complex | `ARRAY`, `MAP`, `STRUCT` | see section 8 |

> **Money.** Our amounts are whole rupees, so `INT` is fine. For real money with paise, use `DECIMAL(10,2)`, never `DOUBLE`, because `DOUBLE` cannot store most decimal fractions exactly.

---

## 2. SELECT, WHERE, ORDER BY, LIMIT

This part is exactly like Chapter 1.

```sql
SELECT order_id, city, status, total_amount
FROM orders_sample
LIMIT 3;
```

**Expected result** (computed with Python, matched in Hive 4.0.0)

| order_id | city | status | total_amount |
|---|---|---|---|
| 101 | Bangalore | DELIVERED | 260 |
| 102 | Bangalore | DELIVERED | 778 |
| 103 | Mumbai | DELIVERED | 448 |

> Without `ORDER BY`, Hive does not promise *which* 3 rows you get. On one small file it is usually the first three lines, but on a big table split across many files, any 3 rows can come back.

Delivered Bangalore orders, biggest first:

```sql
SELECT order_id, restaurant_name, total_amount
FROM orders_sample
WHERE city = 'Bangalore' AND status = 'DELIVERED'
ORDER BY total_amount DESC;
```

**Expected result**

| order_id | restaurant_name | total_amount |
|---|---|---|
| 102 | Punjab Dhaba | 778 |
| 109 | Punjab Dhaba | 339 |
| 101 | Udupi Upahar | 260 |

String comparisons are **case-sensitive**: `WHERE city = 'bangalore'` returns nothing. Use `lower(city) = 'bangalore'` if your data is messy.

---

## 3. GROUP BY, HAVING and CASE

### Totals per city

```sql
SELECT city,
       COUNT(*)                    AS orders,
       SUM(total_amount)           AS total,
       ROUND(AVG(total_amount), 2) AS avg_amount,
       MAX(total_amount)           AS biggest
FROM orders_sample
GROUP BY city
ORDER BY city;
```

**Expected result**

| city | orders | total | avg_amount | biggest |
|---|---|---|---|---|
| Bangalore | 5 | 1667 | 333.4 | 778 |
| Chennai | 2 | 520 | 260.0 | 320 |
| Hyderabad | 2 | 1144 | 572.0 | 796 |
| Mumbai | 3 | 2392 | 797.33 | 1046 |

Remember lesson 6? This one query does what the mapper, the shuffle and the reducer did there. Hive writes that MapReduce (or Tez) job for you.

### HAVING filters groups

`WHERE` filters rows *before* grouping. `HAVING` filters groups *after* grouping.

```sql
SELECT city, COUNT(*) AS orders
FROM orders_sample
GROUP BY city
HAVING COUNT(*) >= 3;
```

**Expected result:** Bangalore 5, Mumbai 3.

### CASE puts rows into buckets

```sql
SELECT CASE
         WHEN total_amount < 300 THEN 'small'
         WHEN total_amount < 800 THEN 'medium'
         ELSE 'large'
       END AS order_size,
       COUNT(*) AS orders
FROM orders_sample
GROUP BY CASE
           WHEN total_amount < 300 THEN 'small'
           WHEN total_amount < 800 THEN 'medium'
           ELSE 'large'
         END
ORDER BY order_size;
```

**Expected result**

| order_size | orders |
|---|---|
| large | 2 |
| medium | 6 |
| small | 4 |

> **Why repeat the CASE?** Standard Hive does not let you write `GROUP BY order_size` using a name defined in the same SELECT. Repeating the expression always works. Tested on `apache/hive:4.0.0`: `GROUP BY order_size` fails with `Invalid table alias or column reference 'order_size'`, and `GROUP BY 1` fails too, because `hive.groupby.position.alias` is `false` by default. After `SET hive.groupby.position.alias=true;`, `GROUP BY 1` works. The repeated form works without any setting, so this lesson uses it.

### Pulling the hour out of a time

`order_time` is a string like `20:40:00`. `substr` takes characters 1–2, and `CAST` turns them into a number:

```sql
SELECT CAST(substr(order_time, 1, 2) AS INT) AS hour, COUNT(*) AS orders
FROM orders_sample
GROUP BY CAST(substr(order_time, 1, 2) AS INT)
ORDER BY hour;
```

**Expected result:** 8 → 2, 9 → 1, 12 → 1, 13 → 2, 19 → 2, 20 → 2, 21 → 1, 22 → 1. Six of the 12 orders arrived at 19:00 or later: FoodRun is a dinner business.

---

## 4. Two surprises: division and NULLs

### Surprise 1: `/` always gives a decimal number

```sql
SELECT SUM(total_amount)              AS revenue,      -- 5085
       COUNT(*)                       AS orders,       -- 9
       SUM(total_amount) / COUNT(*)   AS avg_slash,    -- 565.0  (a DOUBLE)
       SUM(total_amount) DIV COUNT(*) AS avg_div       -- 565    (a whole number)
FROM orders_sample
WHERE status = 'DELIVERED';
```

In Hive, `/` returns a `DOUBLE` even when both sides are whole numbers. `7 / 2` is `3.5`, not `3`. If you want whole-number division, use `DIV`: `7 DIV 2` is `3`.

This is the **opposite** of PostgreSQL, where `7 / 2` is `3`. When you move a query between databases, check every division.

### Surprise 2: values that don't fit become NULL

If a line in the file says `abc` where the table expects an `INT`, Hive does not fail. It returns NULL for that value (lesson 9). So a query like `SUM(total_amount)` silently skips bad rows. A simple check after every load:

```sql
SELECT COUNT(*) AS bad_amounts
FROM orders_sample
WHERE total_amount IS NULL;
```

For our clean sample, the expected answer is `0`.

---

## 5. JOINs

Our sample has restaurant names inside every order. A real warehouse keeps restaurants in their own table. Here is the same `restaurants` table you used in the Chapter 1 SQL playground (same six made-up FoodRun restaurants, same ratings):

```sql
CREATE TABLE restaurants (
  restaurant_id   INT,
  restaurant_name STRING,
  cuisine         STRING,
  city            STRING,
  rating          DECIMAL(2,1)
);

INSERT INTO restaurants VALUES
  (1, 'Biryani Junction', 'Biryani',      'Hyderabad', 4.4),
  (2, 'Udupi Upahar',     'South Indian', 'Bangalore', 4.6),
  (3, 'Punjab Dhaba',     'North Indian', 'Bangalore', 4.1),
  (4, 'Slice Street',     'Pizza',        'Mumbai',    3.9),
  (5, 'Chennai Tiffins',  'South Indian', 'Chennai',   4.5),
  (6, 'Green Bowl',       'Salads',       'Mumbai',    4.2);
```

> `INSERT ... VALUES` works in Hive, but every INSERT writes a **new small file**. Fine for six rows in a lesson; terrible for loading millions of rows one at a time (lesson 5: the small-files problem). Real loads use `LOAD DATA` or `INSERT ... SELECT`.

### Orders per restaurant, including restaurants with no orders

```sql
SELECT r.restaurant_name,
       r.rating,
       COUNT(o.order_id) AS orders
FROM restaurants r
LEFT JOIN orders_sample o
  ON r.restaurant_id = o.restaurant_id
GROUP BY r.restaurant_name, r.rating
ORDER BY orders DESC, r.restaurant_name;
```

**Expected result**

| restaurant_name | rating | orders |
|---|---|---|
| Slice Street | 3.9 | 3 |
| Udupi Upahar | 4.6 | 3 |
| Biryani Junction | 4.4 | 2 |
| Chennai Tiffins | 4.5 | 2 |
| Punjab Dhaba | 4.1 | 2 |
| Green Bowl | 4.2 | 0 |

Green Bowl appears with 0 because of the `LEFT JOIN`. With an inner `JOIN`, it would disappear.

> **Common trap:** `COUNT(*)` would give Green Bowl **1**, because the LEFT JOIN produces one row for it (with NULL order columns). `COUNT(o.order_id)` counts only non-NULL values, so it correctly gives 0.

Hive supports `JOIN` (inner), `LEFT JOIN`, `RIGHT JOIN`, `FULL OUTER JOIN`, `CROSS JOIN`, and one Hive special: **`LEFT SEMI JOIN`**, which keeps left rows that have a match, like `WHERE EXISTS`.

<details>
<summary><b>Go deeper: how Hive runs a join</b></summary>

- **Common (shuffle) join:** both tables are shuffled by the join key so matching rows meet on the same reducer, exactly like lesson 6's shuffle. Works for any size, but moves a lot of data.
- **Map join (broadcast join):** if one table is small (like `restaurants`), Hive sends a full copy of it to every map task, and the join happens in the map phase with no shuffle. Hive picks this automatically when the small table is below a size limit. In the `apache/hive:4.0.0` image, `hive.auto.convert.join=true`, `hive.auto.convert.join.noconditionaltask.size=10000000` (about 10 MB), and `hive.mapjoin.smalltable.filesize=25000000` (about 25 MB). Run `SET <name>;` to see the values on your own cluster, because companies often change them.
- **Bucket map join / sort-merge-bucket join:** if both tables are bucketed on the join key, Hive can join bucket-to-bucket. Lesson 12 explains buckets.

Spark has the same ideas with the same names (broadcast join, sort-merge join). Learn them once here.
</details>

---

## 6. Window functions

A window function computes something over a group of rows **without collapsing them** into one row. Hive supports the same window functions as Chapter 1.

### Rank orders by amount within each city

```sql
SELECT city, order_id, total_amount,
       ROW_NUMBER() OVER (PARTITION BY city ORDER BY total_amount DESC) AS rank_in_city
FROM orders_sample
ORDER BY city, rank_in_city;
```

**Expected result**

| city | order_id | total_amount | rank_in_city |
|---|---|---|---|
| Bangalore | 102 | 778 | 1 |
| Bangalore | 109 | 339 | 2 |
| Bangalore | 101 | 260 | 3 |
| Bangalore | 111 | 200 | 4 |
| Bangalore | 105 | 90 | 5 |
| Chennai | 110 | 320 | 1 |
| Chennai | 104 | 200 | 2 |
| Hyderabad | 106 | 796 | 1 |
| Hyderabad | 112 | 348 | 2 |
| Mumbai | 108 | 1046 | 1 |
| Mumbai | 107 | 898 | 2 |
| Mumbai | 103 | 448 | 3 |

### Running total for Bangalore

```sql
SELECT order_id, order_date, order_time, total_amount,
       SUM(total_amount) OVER (ORDER BY order_date, order_time
                               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_total
FROM orders_sample
WHERE city = 'Bangalore'
ORDER BY order_date, order_time;
```

**Expected result**

| order_id | order_date | order_time | total_amount | running_total |
|---|---|---|---|---|
| 101 | 2026-03-01 | 08:15:00 | 260 | 260 |
| 102 | 2026-03-01 | 20:40:00 | 778 | 1038 |
| 105 | 2026-03-03 | 19:30:00 | 90 | 1128 |
| 109 | 2026-03-07 | 13:45:00 | 339 | 1467 |
| 111 | 2026-03-09 | 19:55:00 | 200 | 1667 |

Other window functions you can use: `RANK()`, `DENSE_RANK()`, `LAG()`, `LEAD()`, `FIRST_VALUE()`, `NTILE()`, and any aggregate with `OVER`.

> **How it runs:** rows are shuffled by the `PARTITION BY` columns, so all of one city's rows land on the same reducer, then sorted by the `ORDER BY` columns. A window with no `PARTITION BY` sends **every row to one reducer**. On 100 rows that's fine; on a billion rows it is very slow.

---

## 7. Hive's four sorting keywords

This is the most "Hive-only" part of the lesson, and a favourite interview question. It only makes sense if you remember lesson 6: a job can have **many reducers**, each writing its own output file.

| Keyword | What it does | Reducers | Output |
|---|---|---|---|
| `ORDER BY x` | Sorts **all** rows | Forced to **1** reducer | One fully sorted result. Slow on big data. |
| `SORT BY x` | Sorts rows **inside each reducer** | Many | Each reducer's file is sorted; the files together are not. |
| `DISTRIBUTE BY x` | Decides **which reducer** gets each row (by hash of `x`) | Many | All rows with the same `x` end up together, in no particular order. |
| `CLUSTER BY x` | Shorthand for `DISTRIBUTE BY x SORT BY x` | Many | Same `x` together, and sorted inside each reducer. |

A picture with 2 reducers and `DISTRIBUTE BY city SORT BY total_amount DESC`:

```
reducer 0 gets Chennai + Hyderabad       reducer 1 gets Bangalore + Mumbai
  796 Hyderabad                            1046 Mumbai
  348 Hyderabad                             898 Mumbai
  320 Chennai                               778 Bangalore
  200 Chennai                               448 Mumbai
                                            ...
```

Each file is sorted by amount, and each city lives in only one file, but nothing is sorted across files. (Which city goes to which reducer depends on the hash; this split is only an illustration.)

```sql
-- Typical use: get each city's rows together and sorted, without forcing one reducer.
SELECT city, order_id, total_amount
FROM orders_sample
DISTRIBUTE BY city
SORT BY city, total_amount DESC;
```

**Rule of thumb:** use `ORDER BY` for the final, small result a person will read (often with `LIMIT`). Use `DISTRIBUTE BY` / `SORT BY` when you write a big table and only need rows grouped and sorted within each output file.

> Spark SQL kept these keywords. In Spark, `DISTRIBUTE BY` is the SQL version of `repartition(col)`, and `SORT BY` is `sortWithinPartitions`.

---

## 8. Writing data

### INSERT INTO vs INSERT OVERWRITE

```sql
-- A table for delivered orders only
CREATE TABLE delivered_orders (
  order_id INT, city STRING, total_amount INT
);

-- Adds rows. Run it twice and you get every row twice.
INSERT INTO TABLE delivered_orders
SELECT order_id, city, total_amount
FROM orders_sample
WHERE status = 'DELIVERED';

-- Replaces everything in the table (or partition) with the new result.
INSERT OVERWRITE TABLE delivered_orders
SELECT order_id, city, total_amount
FROM orders_sample
WHERE status = 'DELIVERED';
```

After the INSERT INTO, the table has 9 rows. Run it again and it has 18. The INSERT OVERWRITE brings it back to 9, however many times you run it.

**This is why data engineers love `INSERT OVERWRITE`:** running it again gives the same result. That property is called **idempotence**. If a nightly job fails halfway and you rerun it, you don't get duplicates. Lesson 12 combines it with partitions: "overwrite only yesterday's partition".

### CTAS: create a table from a query

```sql
CREATE TABLE city_totals AS
SELECT city, COUNT(*) AS orders, SUM(total_amount) AS total
FROM orders_sample
GROUP BY city;
```

CTAS (Create Table As Select) creates the table and fills it in one step. The columns and types come from the query.

### UPDATE and DELETE need an ACID table

In PostgreSQL, `UPDATE orders SET status = 'DELIVERED' WHERE order_id = 111` just works. In Hive, on a normal text table, **it fails**. Files in HDFS cannot be edited in place (lesson 5: write once, read many).

Hive supports UPDATE, DELETE and MERGE only on **transactional (ACID) tables**, which must be stored as **ORC**:

```sql
CREATE TABLE orders_acid (
  order_id INT, status STRING, total_amount INT
)
STORED AS ORC
TBLPROPERTIES ('transactional' = 'true');

INSERT INTO orders_acid
SELECT order_id, status, total_amount FROM orders_sample;

UPDATE orders_acid SET status = 'DELIVERED' WHERE order_id = 111;
DELETE FROM orders_acid WHERE status = 'CANCELLED';
```

How can Hive "update" files that can't be edited? It writes the change to a small **delta file** next to the original. When you read, Hive merges the base file and the deltas. A background job called **compaction** later merges the deltas into a new base file.

> **Checked on `apache/hive:4.0.0` (2026-12-13).** ACID also needs the transaction manager switched on. In this image both are off by default: `hive.support.concurrency=false`, and `hive.txn.manager` is the `DummyTxnManager`. Running the two `SET` lines (`hive.support.concurrency=true` and `hive.txn.manager=org.apache.hadoop.hive.ql.lockmgr.DbTxnManager`) was enough. After that, `orders_acid` showed `Table Type: MANAGED_TABLE` with `transactional=true`, and the INSERT, UPDATE and DELETE steps ended with 11 rows (10 DELIVERED, 1 OUT_FOR_DELIVERY; order 111 DELIVERED with total 200). A plain `CREATE TABLE` without `TBLPROPERTIES ('transactional'='true')` is **not** transactional here, because `hive.create.as.acid=false`.

This base-plus-delta idea is exactly what Delta Lake and Iceberg do (Chapter 7), but with better tooling.

---

## 9. Complex types: ARRAY, MAP, STRUCT

Hive can store a list, a dictionary, or a small record **inside one column**. This is common with JSON-like data such as app events.

| Type | Looks like | Read one value |
|---|---|---|
| `ARRAY<STRING>` | `['Idli', 'Vada', 'Coffee']` | `items[0]` → `'Idli'` (counting starts at 0) |
| `MAP<STRING,INT>` | `{'Idli': 2, 'Coffee': 1}` | `qty['Idli']` → `2` |
| `STRUCT<lat:DOUBLE, lon:DOUBLE>` | `{lat: 12.97, lon: 77.59}` | `drop_location.lat` → `12.97` |

The values above are made up for illustration; the FoodRun sample file has no item lists.

You can try arrays without making a table, using `split` to turn a string into an array:

```sql
SELECT split('Idli,Vada,Coffee', ',')[0] AS first_item;      -- Idli
SELECT size(split('Idli,Vada,Coffee', ','))  AS how_many;    -- 3
```

### explode: one row per array item

`explode` turns one array into many rows:

```sql
SELECT explode(split('Idli,Vada,Coffee', ',')) AS item;
```

**Expected result:** three rows: `Idli`, `Vada`, `Coffee`.

To keep the other columns of the row next to each exploded value, use **`LATERAL VIEW`**:

```sql
-- Imagine an order_items table: (order_id INT, items ARRAY<STRING>)
SELECT order_id, item
FROM order_items
LATERAL VIEW explode(items) t AS item;
```

One order with 3 items becomes 3 rows, each with the same `order_id`. Spark has the same `explode` function, and you will use it constantly on JSON data.

---

## 10. Looking around: SHOW, DESCRIBE, SET

| Command | What it shows |
|---|---|
| `SHOW DATABASES;` | All databases |
| `SHOW TABLES;` | Tables in the current database |
| `DESCRIBE orders_sample;` | Column names and types |
| `DESCRIBE FORMATTED orders_sample;` | Everything: folder location, owner, MANAGED or EXTERNAL, file format, table properties. In Hive 4 a plain table often shows `EXTERNAL_TABLE` with `external.table.purge=TRUE`; lesson 11 explains why |
| `SHOW CREATE TABLE orders_sample;` | The full CREATE statement, handy for copying a table's definition |
| `SHOW PARTITIONS orders;` | Partitions of a partitioned table (lesson 12) |
| `SET;` | Every setting and its value |
| `SET hive.exec.dynamic.partition.mode;` | One setting's current value |
| `SET hive.exec.dynamic.partition.mode=nonstrict;` | Change a setting for this session only |
| `EXPLAIN SELECT ...;` | The plan Hive will run (lesson 9) |

---

## Common mistakes
1. **Expecting `7 / 2` to be `3`.** In Hive it is `3.5`. Use `DIV` for whole-number division.
2. **Running `INSERT INTO` twice by accident.** You get duplicate rows. Use `INSERT OVERWRITE` in jobs that may be rerun.
3. **Using `ORDER BY` on a billion rows.** It sends everything to one reducer. Sort only the small final result, or use `SORT BY`.
4. **Using `COUNT(*)` after a LEFT JOIN** to count matches. Count a column from the right-hand table instead.
5. **Trying `UPDATE` on a text table.** It needs a transactional ORC table.
6. **Forgetting `skip.header.line.count`.** The header line becomes a data row, with NULL in every INT column.
7. **Loading data row by row with `INSERT ... VALUES`.** Each statement makes a new small file.

## Interview questions
1. What is the difference between `ORDER BY`, `SORT BY`, `DISTRIBUTE BY` and `CLUSTER BY` in Hive?
2. What does `SELECT 7 / 2` return in Hive, and how does it differ from PostgreSQL?
3. What is the difference between `INSERT INTO` and `INSERT OVERWRITE`? Why does it matter for rerunning pipelines?
4. Can you run `UPDATE` in Hive? What does Hive need, and how does it work under the hood?
5. What is a map join, and when does Hive use it?
6. What do `explode` and `LATERAL VIEW` do?

## Try it yourself (answers in [16-solutions.md](16-solutions.md#10-hiveql-basics))
1. Write a query on `orders_sample` that shows each customer's number of orders and total spend, keeps only customers with 2 or more orders, and lists the biggest spender first. What rows do you expect?
2. Count orders per `payment_method`. What do you expect?
3. Using `ROW_NUMBER()`, return only the single most expensive order in each city.
4. `SELECT 5085 / 9` returns `565.0`. Write two ways to get the whole number `565`.
5. A table is written with `DISTRIBUTE BY city SORT BY total_amount DESC` using 2 reducers. Is the largest order in the whole table guaranteed to be the first line of `000000_0`? Why or why not?

**Next:** [11-managed-vs-external-tables.md](11-managed-vs-external-tables.md)

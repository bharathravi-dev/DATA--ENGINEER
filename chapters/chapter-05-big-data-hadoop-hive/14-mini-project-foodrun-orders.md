# 14: Mini project: a week of FoodRun orders, from CSV files to Hive tables ⭐⭐

> Time to use everything from this chapter on one dataset. You will generate 100,000 made-up FoodRun orders split into one folder per day, answer questions about them with MapReduce on your laptop, and then load the same files into Hive as an external table, a partitioned ORC table, a bucketed table and a Parquet table. You'll see the same answer come out of a 30-line Python job and a 4-line SQL query, and that comparison is the reason Hive was built.

## What you'll build
- A week of order files laid out like a real data lake: `order_date=2026-03-01/orders.csv`, …
- Two MapReduce jobs (orders per city, delivered revenue per city), run the way Hadoop Streaming runs them
- A Hive database with four tables over the same data, and eight business questions answered in HiveQL
- A file-size comparison of CSV vs ORC vs Parquet that you measure yourself

**You need:** Python 3 for Parts 1–2 (no extra packages). For Parts 3–5 you also need Docker. If you can't run Docker, read Parts 3–5 anyway: every query has its expected result printed.

---

## 1. The project folder

Everything lives in [project/](project/):

```
project/
├── data/
│   ├── orders_sample.csv        12 orders with a header (lessons 6 and 10)
│   └── generated/               created by Part 1 (git ignores it)
├── generate_orders.py           makes the big dataset
├── mapreduce/
│   ├── mapper_city_count.py     line -> "city<TAB>1"
│   ├── mapper_city_revenue.py   line -> "city<TAB>amount" for DELIVERED orders
│   ├── reducer_sum.py           adds up the values for each key
│   └── mapreduce_sim.py         shows the split / map / combine / shuffle / reduce phases
├── hive/
│   ├── 00_hiveql_basics.hql     lesson 10's queries on the 12-order sample
│   ├── 01_create_tables.hql     external, managed ORC, bucketed and Parquet tables
│   ├── 02_queries.hql           questions Q1–Q8
│   └── 03_acid_optional.hql     UPDATE and DELETE (lesson 10 §8), may fail
├── results/                     outputs land here (git ignores it)
├── run_local.sh                 Parts 1 and 2 in one go
└── run_hive_docker.sh           Parts 3 to 5 in one go
```

The plan, as a picture:

```
generate_orders.py
        │
        ▼
data/generated/order_date=2026-03-0N/orders.csv   (7 folders, 100,000 rows, ~7.5 MB)
        │                                   │
        ▼                                   ▼
 Part 2: MapReduce (Python)          Parts 3-5: Hive in Docker
 cat | map | sort | reduce           orders_raw (EXTERNAL, CSV)
        │                                   │ INSERT OVERWRITE ... PARTITION
        ▼                                   ▼
 results/city_count.tsv              orders (MANAGED, ORC, by day)
 results/city_revenue.tsv            orders_by_customer (4 buckets)
                                     orders_parquet (CTAS)
                                            │
                                            ▼
                                     Q1-Q8, results/hive_output.txt
```

---

## 2. Part 1: generate a week of orders

```bash
cd chapters/chapter-05-big-data-hadoop-hive/project
python3 generate_orders.py --orders 100000 --out data/generated
du -sh data/generated
ls data/generated
```

Real output:

```
7.2M	data/generated
order_date=2026-03-01
order_date=2026-03-02
order_date=2026-03-03
order_date=2026-03-04
order_date=2026-03-05
order_date=2026-03-06
order_date=2026-03-07
```

(`du -sh` counts in mebibytes: the seven files add up to 7,494,592 bytes, about 7.5 MB.)

Look at one file:

```bash
head -3 data/generated/order_date=2026-03-01/orders.csv
wc -l data/generated/*/orders.csv
```

The first line is:

```
1001,07:27:19,Mumbai,4,Slice Street,Pizza,3359,DELIVERED,UPI,250
```

Three things to notice:

1. **There is no header row.** Hive's `TEXTFILE` tables read every line as data, so a header would turn into a junk row.
2. **There is no `order_date` column inside the file.** The date lives in the **folder name** (`order_date=2026-03-01`). That is Hive's partition layout from lesson 12: Hive will read the date from the path.
3. **The ten columns are:** order_id, order_time, city, restaurant_id, restaurant_name, cuisine, customer_id, status, payment_method, total_amount.

`wc -l` shows 14,285 lines in each of the first six files and 14,290 on 2026-03-07 (the leftover 5 orders go to the last day). The generator uses a fixed random seed, so you get exactly the same files every time, which is why the numbers in this lesson match yours.

> **Real-world note:** at a real company these files would be written by an ingestion job (Kafka → S3, for example; Chapter 13) into `s3://foodrun-lake/raw/orders/order_date=.../`. The layout is the same; only the storage changes.

---

## 3. Part 2: MapReduce on your laptop

Run the whole of Parts 1 and 2 with one script:

```bash
./run_local.sh
```

It does five steps. Here is what each one does and the real output it gave.

### Step 1: test on the sample first

```bash
cat data/orders_sample.csv | python3 mapreduce/mapper_city_count.py | sort | python3 mapreduce/reducer_sum.py
```

Expected: Bangalore 5, Chennai 2, Hyderabad 2, Mumbai 3. **Always test a job on a tiny input you can check by hand before running it on the big one.** On a real cluster a mistake costs an hour of cluster time; here it costs a second.

### Steps 3–4: the two jobs on 100,000 orders

```bash
cat data/generated/*/orders.csv | python3 mapreduce/mapper_city_count.py \
  | LC_ALL=C sort | python3 mapreduce/reducer_sum.py > results/city_count.tsv
```

| Map step | Shuffle step | Reduce step |
|---|---|---|
| `cat` + mapper: each line becomes `city<TAB>1` | `sort` puts every key's lines next to each other | reducer: add up each run of equal keys |

Real results:

| city | orders (`city_count.tsv`) | delivered revenue (`city_revenue.tsv`) |
|---|---:|---:|
| Bangalore | 40,013 | 23,768,320 |
| Chennai | 11,959 | 7,004,130 |
| Hyderabad | 19,982 | 11,910,370 |
| Mumbai | 28,046 | 16,643,630 |
| **Total** | **100,000** | **59,326,450** |

Quick checks you should always do: the counts add up to 100,000 (they do), and the revenue job saw only DELIVERED orders.

> **Why `LC_ALL=C sort`?** It sorts by plain byte values, the same way on every computer. Without it, your language settings can change the sort order. The reducer only needs equal keys next to each other, so any consistent order works, but a fixed one makes results repeatable.

### Step 5: watch the combiner work

```bash
python3 mapreduce/mapreduce_sim.py data/generated --job revenue --splits 7
python3 mapreduce/mapreduce_sim.py data/generated --job revenue --splits 7 --combiner
```

Real output, without and then with the combiner:

```
1. SPLIT    100,000 lines from 7 file(s) -> 7 splits (map tasks)
2. MAP      emitted 92,986 (key, value) pairs to send over the network
4. SHUFFLE  pairs grouped by key and sent to 2 reducer(s)
5. REDUCE   final result:
   Bangalore    23,768,320   (from reducer 1)
   Chennai       7,004,130   (from reducer 0)
   Hyderabad    11,910,370   (from reducer 0)
   Mumbai       16,643,630   (from reducer 1)
```

```
1. SPLIT    100,000 lines from 7 file(s) -> 7 splits (map tasks)
2+3. MAP+COMBINE emitted 28 (key, value) pairs to send over the network
...same final result...
```

- **92,986** is the number of DELIVERED orders: one pair per delivered order goes through the shuffle.
- **28** is 7 map tasks × 4 cities: each map task adds up its own orders first and sends one subtotal per city.
- The answers are identical. The combiner cut the network traffic by a factor of over 3,000.

That is lesson 6's main lesson in one screen: **the shuffle is the expensive part, so shrink what goes into it.**

---

## 4. Part 3: start Hive in Docker and load the data

```bash
./run_hive_docker.sh          # add --keep to leave the container running afterwards
```

[run_hive_docker.sh](project/run_hive_docker.sh) does this:

| Step | Command (simplified) | Why |
|---|---|---|
| 1 | `docker run -d --name hive4 --env SERVICE_NAME=hiveserver2 apache/hive:4.0.0` | Starts HiveServer2 with a built-in metastore (lesson 9) |
| 2 | loop: `beeline -u jdbc:hive2://localhost:10000/ -e 'show databases;'` | HiveServer2 takes a while to start; wait until Beeline can connect |
| 3 | `docker cp data/generated hive4:/tmp/foodrun/raw` | "Uploads" the folders. In this single-container setup Hive reads the container's own disk, so this plays the role of `hdfs dfs -put` |
| 4 | `beeline -f 00_… 01_… 02_… 03_…` | Runs each `.hql` file and saves everything to `results/hive_output.txt` |
| 5 | `docker rm -f hive4` | Cleans up (skipped with `--keep`) |

The script was run end to end on `apache/hive:4.0.0` on 2026-12-13: all four `.hql` files finished without errors, and `/tmp/foodrun/raw` is read from the container's local disk (its location shows as `file:/tmp/foodrun/raw`). If step 2 times out on your machine (a slow laptop can take longer to start Hive), run `docker logs hive4` to see why.

To explore by hand, run the script with `--keep`, then:

```bash
docker exec -it hive4 beeline -u 'jdbc:hive2://localhost:10000/'
```

---

## 5. Part 4: create the tables (`01_create_tables.hql`)

Open [project/hive/01_create_tables.hql](project/hive/01_create_tables.hql) next to this section. It builds four tables, each one from a lesson:

| Table | Type | Format | Layout | Lesson |
|---|---|---|---|---|
| `orders_raw` | EXTERNAL | TEXTFILE (CSV) | partitioned by `order_date` | 11, 12 |
| `orders` | MANAGED | ORC | partitioned by `order_date` | 11, 12, 13 |
| `orders_by_customer` | MANAGED | ORC | 4 buckets by `customer_id` | 12 |
| `orders_parquet` | MANAGED (CTAS) | Parquet | not partitioned | 13 |

"MANAGED" here means "Hive owns the folder, and `DROP` deletes the files". In Hive 4.0.0, `DESCRIBE FORMATTED` prints these three as `EXTERNAL_TABLE` with `external.table.purge=TRUE`; Q8 explains why.

### 5.1 The external table over the raw files

```sql
CREATE EXTERNAL TABLE orders_raw ( order_id INT, order_time STRING, ... total_amount INT )
PARTITIONED BY (order_date STRING)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/tmp/foodrun/raw';

SHOW PARTITIONS orders_raw;      -- empty! the metastore doesn't know the folders yet
MSCK REPAIR TABLE orders_raw;    -- scan the location, register each order_date=... folder
SHOW PARTITIONS orders_raw;      -- now 7 partitions
```

Expected after `MSCK REPAIR` (from the folder names, so this is certain; the exact Beeline formatting may differ):

```
order_date=2026-03-01
order_date=2026-03-02
...
order_date=2026-03-07
```

**Why external?** The raw files belong to the ingestion job, not to Hive. If someone runs `DROP TABLE orders_raw`, the files must survive (lesson 11).

### 5.2 The managed ORC table, filled with a dynamic-partition insert

```sql
SET hive.exec.dynamic.partition=true;
SET hive.exec.dynamic.partition.mode=nonstrict;
INSERT OVERWRITE TABLE orders PARTITION (order_date)
SELECT order_id, order_time, city, restaurant_id, restaurant_name, cuisine,
       customer_id, status, payment_method, total_amount, order_date   -- partition column LAST
FROM orders_raw;
```

One statement reads all 7 CSV folders and writes 7 ORC partitions. Because it is `INSERT OVERWRITE`, you can re-run it safely: it replaces the partitions instead of adding duplicates (**idempotent**, lesson 12).

### 5.3 The bucketed table and the Parquet copy

`orders_by_customer` spreads rows into 4 files by a hash of `customer_id`, so all of one customer's orders sit in one bucket file. `orders_parquet` is a one-line `CREATE TABLE … STORED AS PARQUET AS SELECT * FROM orders_raw`, used in Part 5 to compare sizes.

> **Go further:** run `SELECT COUNT(*) FROM orders_by_customer;` and `SELECT COUNT(*) FROM orders_parquet;`. Both should give 100,000. If a count is off, the CSV parsing is the usual cause (a stray header, a comma inside a value).

---

## 6. Part 5: answer the business questions (`02_queries.hql`)

**About the expected results below.** They were first computed from the same CSV files with Python, then checked by running the queries in `apache/hive:4.0.0` on 2026-12-13. Every number matched Hive's output exactly. Q1 and Q2 must also match your MapReduce output, so those two are a strong check. When you run the queries, compare your `results/hive_output.txt` with these tables.

### Q1. Orders per city

```sql
SELECT city, COUNT(*) AS orders FROM orders GROUP BY city ORDER BY city;
```

Expected result (computed with Python, matched in Hive 4.0.0): Bangalore 40,013 · Chennai 11,959 · Hyderabad 19,982 · Mumbai 28,046. The same numbers as `city_count.tsv`.

**Compare the effort:** the MapReduce version needed a mapper, a reducer, a sort and a shell pipeline. This is one line. Hive compiles it into the same map → shuffle → reduce plan for you (lesson 9).

### Q2. Delivered revenue per city

```sql
SELECT city, SUM(total_amount) AS revenue
FROM orders WHERE status = 'DELIVERED'
GROUP BY city ORDER BY city;
```

Expected result (computed with Python, matched in Hive 4.0.0): the same four numbers as `city_revenue.tsv` (Bangalore 23,768,320 … Mumbai 16,643,630).

### Q3. One day only: partition pruning

```sql
SELECT COUNT(*) AS orders_on_mar_3 FROM orders WHERE order_date = '2026-03-03';
```

Expected result (computed with Python, matched in Hive 4.0.0): **14,285**. Because `order_date` is the partition column, Hive opens one folder out of seven (Q7 proves it).

### Q4. Top 3 restaurants by delivered revenue

```sql
SELECT restaurant_name, SUM(total_amount) AS revenue
FROM orders WHERE status = 'DELIVERED'
GROUP BY restaurant_name ORDER BY revenue DESC LIMIT 3;
```

Expected result (computed with Python, matched in Hive 4.0.0):

| restaurant_name | revenue |
|---|---:|
| Udupi Upahar | 14,855,840 |
| Biryani Junction | 11,910,370 |
| Slice Street | 10,630,620 |

Sanity check: Biryani Junction is the only Hyderabad restaurant, so its revenue equals Hyderabad's revenue in Q2. Cross-checks like this catch bugs early.

### Q5. Daily cancellation rate

```sql
SELECT order_date,
       ROUND(100.0 * SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancel_pct
FROM orders GROUP BY order_date ORDER BY order_date;
```

Expected result (computed with Python, matched in Hive 4.0.0):

| order_date | 03-01 | 03-02 | 03-03 | 03-04 | 03-05 | 03-06 | 03-07 |
|---|---|---|---|---|---|---|---|
| cancel_pct | 6.87 | 6.85 | 7.63 | 7.27 | 6.64 | 6.72 | 7.10 |

Over the week: 7,014 cancelled and 92,986 delivered out of 100,000. The `100.0 *` makes the division decimal; lesson 10 shows why that matters.

### Q6. Payment mix per city (a window function)

```sql
SELECT city, payment_method, cnt,
       ROUND(100.0 * cnt / SUM(cnt) OVER (PARTITION BY city), 1) AS pct_of_city
FROM (SELECT city, payment_method, COUNT(*) AS cnt FROM orders GROUP BY city, payment_method) t
ORDER BY city, payment_method;
```

Expected result (computed with Python, matched in Hive 4.0.0), as count (percent of the city):

| city | CARD | CASH | UPI |
|---|---|---|---|
| Bangalore | 9,983 (24.9) | 5,952 (14.9) | 24,078 (60.2) |
| Chennai | 2,947 (24.6) | 1,791 (15.0) | 7,221 (60.4) |
| Hyderabad | 5,107 (25.6) | 3,085 (15.4) | 11,790 (59.0) |
| Mumbai | 7,125 (25.4) | 4,216 (15.0) | 16,705 (59.6) |

The query output has one row per (city, payment method), 12 rows in all; the table above just lays them out side by side.

### Q7. Prove the pruning

```sql
EXPLAIN DEPENDENCY
SELECT COUNT(*) FROM orders WHERE order_date = '2026-03-03';
```

`EXPLAIN DEPENDENCY` prints the tables and partitions the query will read, as JSON. Look for the list of input partitions: it should contain **only** `order_date=2026-03-03`. Remove the `WHERE` and run it again: now all seven appear. In Hive 4.0.0 the output looks like this (one line, wrapped here):

```
{"input_tables":[{"tablename":"foodrun@orders","tabletype":"EXTERNAL_TABLE"}],
 "input_partitions":[{"partitionName":"foodrun@orders@order_date=2026-03-03"}]}
```

`input_partitions` is the list to read. (The `tabletype` says `EXTERNAL_TABLE` because of the Hive 4 translation explained in Q8.)

### Q8. Managed or external?

```sql
DESCRIBE FORMATTED orders_raw;
DESCRIBE FORMATTED orders;
```

Find the `Location:` and `Table Type:` lines. What `apache/hive:4.0.0` printed (2026-12-13):

| Table | `Location:` | `Table Type:` | Extra table parameters |
|---|---|---|---|
| `orders_raw` | `file:/tmp/foodrun/raw` | `EXTERNAL_TABLE` | `EXTERNAL=TRUE` |
| `orders` | `file:/opt/hive/data/warehouse/foodrun.db/orders` | `EXTERNAL_TABLE` (!) | `TRANSLATED_TO_EXTERNAL=TRUE`, `external.table.purge=TRUE` |

You might expect `orders` to say `MANAGED_TABLE`, since it was made with a plain `CREATE TABLE`. Hive 4 keeps `MANAGED_TABLE` for transactional (ACID) tables only. It translated `orders` into an external table with `external.table.purge=TRUE`, which means `DROP TABLE orders` still deletes its files. So `orders` still *behaves* as managed: Hive picked its folder inside the warehouse, and dropping it deletes the data. Lesson 11 §4 shows the test. The difference that matters is still there: dropping `orders_raw` keeps the CSV files; dropping `orders` deletes the ORC files.

---

## 7. Part 6: measure the file formats yourself

Lesson 13 promised that ORC and Parquet are much smaller than CSV. Measure it. With the container still running (`--keep`), find each table's `Location:` from `DESCRIBE FORMATTED`, then:

```bash
docker exec hive4 du -sb /path/from/orders/Location
docker exec hive4 du -sb /path/from/orders_parquet/Location
```

Fill in the table:

| Table | Format | Bytes | vs CSV |
|---|---|---:|---:|
| raw files | CSV (TEXTFILE) | 7,494,592 (measured) | 1.0× |
| `orders` | ORC | your number | ? |
| `orders_parquet` | Parquet | your number | ? |

For comparison, our run on `apache/hive:4.0.0` (2026-12-13) gave these. `totalSize` comes from `DESCRIBE FORMATTED`; `du -sb` is a little bigger because it also counts folders and small hidden files.

| Table | `totalSize` | `du -sb` | Smaller than CSV by |
|---|---:|---:|---:|
| raw CSV (`/tmp/foodrun/raw`) | 7,494,592 | 7,498,856 | 1.0× |
| `orders` (ORC) | 869,719 | 880,976 | about 8.6× |
| `orders_parquet` (Parquet) | 2,271,351 | 2,289,150 | about 3.3× |

ORC came out much smaller than Parquet here, and the reason is mostly compression, not the format. The ORC files used ZLIB (checked with `orcfiledump`). The Parquet file was **not compressed at all**: reading its footer showed `UNCOMPRESSED` for every column, which is the default in `apache/hive:4.0.0`. A test copy made with `TBLPROPERTIES ('parquet.compression'='SNAPPY')` came to 1,612,860 bytes, about 4.6× smaller than the CSV. So do not read this as "ORC always beats Parquet". The compression setting often matters more than the format, and lesson 13 explains how to check it.

Then time a query that touches one column on each:

```sql
SELECT SUM(total_amount) FROM orders_raw;      -- CSV: reads every byte of every row
SELECT SUM(total_amount) FROM orders;          -- ORC: reads one column
SELECT SUM(total_amount) FROM orders_parquet;  -- Parquet: reads one column
```

All three must return the same number (the sum of all orders, delivered and cancelled). On 7.5 MB the time difference will be small, because startup time dominates. The size difference is what grows with the data. In the Docker image the warehouse is on the container's local disk, so `du -sb` works. On a real cluster the warehouse is in HDFS: use `hdfs dfs -du -s` instead (lesson 13 §7).

---

## 8. What you just did, in one table

| Step | Hadoop-era idea | Lesson | Where you'll see it again |
|---|---|---|---|
| Folders named `order_date=…` | Partitioned layout | 12 | Delta Lake and Spark (Chapter 7, Chapters 8–9) |
| Test on 12 rows first | Small input before big | 6 | Every pipeline you'll ever build |
| `cat \| map \| sort \| reduce` | Map, shuffle, reduce | 6 | Spark stages and shuffles (Chapter 8) |
| Combiner: 92,986 → 28 pairs | Shrink data before the shuffle | 6 | Spark's partial aggregation (Chapter 11) |
| EXTERNAL raw, MANAGED clean | Who owns the files | 11 | Unity Catalog external vs managed tables (Chapter 6) |
| `INSERT OVERWRITE … PARTITION` | Idempotent reloads | 12 | Delta `MERGE` / `replaceWhere` (Chapter 7) |
| CSV → ORC / Parquet | Columnar storage | 13 | Parquet under every lakehouse table (Chapter 7) |
| One SQL line instead of a Python job | Declarative SQL on big data | 9 | Spark SQL (Chapter 9) |

> **Interview tip:** this project is a good answer to "Tell me about a Hadoop/Hive project". Describe it in four sentences: raw CSV landed in date folders; an external table over it; a dynamic-partition insert into a managed ORC table; then queries that use partition pruning, with the CSV-vs-ORC size difference you measured.

---

<details>
<summary><b>Go deeper: stretch goals</b></summary>

1. **10× the data.** Run `./run_local.sh 1000000` (`du -sh` shows about 72M). Do the city counts grow about 10×? Does the combiner's pair count change? (Think first: it depends on splits and cities, not rows.)
2. **Add day 8.** Generate one more day into a separate folder, copy it to `/tmp/foodrun/raw/order_date=2026-03-08/`, register it with `ALTER TABLE orders_raw ADD PARTITION …`, and load just that partition into `orders` with `INSERT OVERWRITE … PARTITION (order_date='2026-03-08')`. Watch out: the generator always starts order ids at 1001, so the new day's ids repeat earlier ones. How would a real pipeline avoid that?
3. **A bucket join.** Create a small `customers` table bucketed by `customer_id` into 4 buckets and join it to `orders_by_customer`. Look at `EXPLAIN` to see whether Hive chooses a bucket map join. ⚠️ VERIFY: the settings needed in Hive 4.
4. **Skew.** Bangalore has 40% of all orders. If you partitioned by `city` and a reducer handled one city each, which reducer would finish last? This is data skew, and Chapter 11 is all about it.
5. **Preview Spark.** Once you reach Chapter 8, run Q1 and Q2 with PySpark on the same `data/generated` folder and compare the code with both versions here.

</details>

---

## Common mistakes

1. **Leaving a header row in a TEXTFILE table's files.** Hive reads it as data: `order_id` becomes NULL and the counts go up by one per file. Either strip the header or set `TBLPROPERTIES ('skip.header.line.count'='1')`.
2. **Forgetting `MSCK REPAIR TABLE` (or `ADD PARTITION`) after new folders arrive.** The files are there, but the table returns zero rows for them, with no error.
3. **Putting the partition column in the wrong place in a dynamic insert.** It must be the **last** column of the `SELECT`. Otherwise Hive uses whatever column is last as the partition value, and creates nonsense partitions.
4. **Using `INSERT INTO` for a daily reload.** Re-running the job duplicates the day's rows. Use `INSERT OVERWRITE … PARTITION (…)`.
5. **Trusting a big run without a small check.** Run every job on the 12-row sample first, and cross-check totals (counts sum to 100,000; Hyderabad revenue = Biryani Junction revenue).
6. **Expecting big speed-ups on 7.5 MB.** Hive and MapReduce have seconds of startup cost per query. Their advantages show at gigabytes and terabytes, not megabytes.

## Interview questions

1. **Walk me through how you would load daily CSV drops into Hive.**
   Land the files in date folders (`order_date=YYYY-MM-DD`); create an external, partitioned TEXTFILE table over the root; register new folders with `ALTER TABLE … ADD PARTITION` (or `MSCK REPAIR`); then `INSERT OVERWRITE` each day's partition into a managed ORC/Parquet table that analysts query.
2. **Why keep both a raw external table and a clean managed table?**
   The raw table keeps the source files untouched, so you can always rebuild. The clean table is in a fast columnar format, typed and partitioned for queries. Dropping the managed table loses nothing that can't be rebuilt from raw.
3. **How do you prove a query used partition pruning?**
   `EXPLAIN DEPENDENCY` (or `EXPLAIN EXTENDED`) lists the partitions that will be read. You can also compare the bytes read in the job counters with and without the partition filter.
4. **In your MapReduce job, what did the combiner change?**
   Pairs sent to the shuffle went from 92,986 (one per delivered order) to 28 (one per city per map task). The result was identical because addition can be done in any grouping.
5. **Your Hive count is higher than your MapReduce count by exactly 7. What happened?**
   Probably each of the 7 daily files has a header row that Hive read as data. Check for rows with NULL `order_id`.

## Try it yourself (answers in [16-solutions.md](16-solutions.md#14-mini-project-foodrun-orders))

1. Run `./run_local.sh 1000000`. Before looking at the output: will the "with combiner" pair count still be 28? About how many pairs will the run without a combiner send? (This replaces `data/generated`; run `./run_local.sh` again afterwards to get the 100,000-order files back, because every expected result in this lesson is for those.)
2. Write `mapper_payment_count.py` for the generated files (no header, 10 columns), so that `cat | mapper | sort | reducer_sum.py` gives orders per payment method. Which column index do you use, and what totals should you get? (Hint: add up the columns of the Q6 table.)
3. Change Q3 to count the orders on 2026-03-07. What is the answer, and why is it different from the other days?
4. A teammate says, "Let's skip `orders_raw` and `LOAD DATA` the CSV files straight into the ORC table." Why won't that work?
5. Write one HiveQL query that returns, for each day, the number of DELIVERED orders and the delivered revenue, reading only the ORC table. How many rows will it return?

**Next:** [15-exercises.md](15-exercises.md)

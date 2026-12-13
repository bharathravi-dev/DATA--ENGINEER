# 16: Solutions

> ⚠️ Try first, then compare. Design questions have several good answers. What matters is that your numbers add up and you can explain your choice.
> The numbers here were computed with Python from `project/data/orders_sample.csv` and from the 100,000 orders that `./run_local.sh` generates. The MapReduce numbers come from real runs of `mapreduce_sim.py`. The HiveQL was then run on a real Hive (the `apache/hive:4.0.0` Docker image, on 2026-12-13) with [project/run_hive_docker.sh](project/run_hive_docker.sh), and the Hive results matched the Python ones. One answer changed after that run (try-it 1, the `'  300'` case). Run the script yourself and compare.

**Contents:** [Setup](#setup) · [Try-it-yourself solutions (files 01–14)](#try-it-yourself-solutions) · [Exercise solutions](#exercise-solutions)

---

## Setup

Run these from the `project/` folder:

```bash
./run_local.sh            # makes data/generated/ (100,000 orders) and runs the MapReduce jobs
./run_hive_docker.sh --keep   # tested on apache/hive:4.0.0 (2026-12-13). Starts Hive 4 in Docker and runs hive/00-03
docker exec -it hive4 beeline -u 'jdbc:hive2://localhost:10000/'
```

Inside Beeline:

- `USE foodrun;` gives you `orders_sample` and `restaurants` (from `hive/00_hiveql_basics.hql`, lesson 10).
- It also gives you `orders_raw`, `orders`, `orders_by_customer` and `orders_parquet` (from `hive/01_create_tables.hql`, lesson 14).

If you used `./run_local.sh 1000000`, run `./run_local.sh` again before you compare: every answer below is for the 100,000-order files.

---

# Try-it-yourself solutions

## 01 What Is Big Data

**1. The 5 Vs for a ride-hailing app:**

| V | Example |
|---|---|
| Volume | Years of trips, GPS points and payments: many terabytes |
| Velocity | Every driver's phone sends its location every few seconds |
| Variety | Trip tables, JSON app events, map tiles, photos of driver documents |
| Veracity | GPS jumps in tunnels, duplicate events after a phone reconnects |
| Value | Better surge pricing, shorter pickup times, fraud detection |

**2.** (a) structured, (b) semi-structured, (c) unstructured, (d) semi-structured. A log line has a pattern you can parse, but no fixed schema.

**3.** 3 TB = 3,000,000 MB.
- One disk: 3,000,000 ÷ 150 = **20,000 s ≈ 5.6 hours**.
- 100 disks: 20,000 ÷ 100 = **200 s ≈ 3.3 minutes**.

---

## 02 Scaling Up vs Out

**1.** Each machine fails about once per 1,000 days, so 1,000 machines give about 1,000 ÷ 1,000 = **1 failure a day**. At this size failure is normal, and the software must handle it.

**2.** 10 TB = 10,000 GB.
- One server: 10,000 ÷ 1.5 ≈ **6,667 s ≈ 1.9 hours**.
- 50 servers: 50 × 1.5 = 75 GB/s, and 10,000 ÷ 75 ≈ **133 s ≈ 2.2 minutes**.

**3.**
- (a) **Scale up.** 30 GB fits easily on one machine, and one Postgres server is simpler to run.
- (b) **Scale out.** 5 PB is far beyond one machine.
- (c) **Scale up first** (a strong primary plus replicas). Balances need strict consistency and transactions, which one database does best. Scale out only with a database built for distributed transactions (lesson 03).

---

## 03 Distributed Computing and CAP

**1.** 40 TB × 3 = **120 TB raw**. 120 ÷ 12 = **10 nodes minimum**, with no free space left. A real cluster needs more.

**2.**
- (a) **CP.** Selling the same seat twice is worse than showing "try again".
- (b) **AP.** A count that is a little behind is fine.
- (c) **AP.** A location a few seconds old is better than no location.

**3.** The **map** step (read each order, emit `city, 1`) needs no shuffle: each machine works on its own block. The **reduce** step needs a shuffle, because all the pairs for one city must reach the same machine to be added up.

---

## 04 History: RDBMS to Lakehouse

**1.**
- **HDFS:** stores files too big for one machine, safely, on many cheap machines.
- **MapReduce:** runs one computation on all those machines and survives machine failures.
- **Hive:** lets people query files in HDFS with SQL instead of writing Java MapReduce.
- **Spark:** made distributed processing much faster by keeping data in memory between steps.
- **Snowflake:** a cloud warehouse where storage and compute are separate and scale on their own.
- **Delta Lake:** adds transactions, updates and time travel to files in cheap cloud storage.

**2.** Possible problems:
- Two copies of the data, which cost money and drift apart.
- The warehouse is up to a day old.
- Data scientists work on the raw files, analysts on the warehouse, so their numbers can disagree.

A lakehouse keeps one copy in open table formats (such as Delta) on S3. It adds transactions and good SQL performance, so BI and ML read the same, fresh tables.

**3.** Any three:
- A Metastore / catalog of tables.
- `PARTITIONED BY`.
- Managed vs external tables.
- SQL over files.
- Columnar file formats (ORC → Parquet).
- `CREATE TABLE ... AS SELECT`.

---

## 05 HDFS

**1.**
- **1 GB (1,024 MB):** 1,024 ÷ 128 = **8 blocks**, 8 × 3 = **24 copies**, **3 GB raw** (3,072 MB).
- **200 MB:** **2 blocks** (128 MB + 72 MB), **6 copies**, **600 MB raw**. The last block uses only 72 MB of disk, not 128.

**2.**
- Copy 1: **DataNode A** itself, because the writer is on a DataNode.
- Copy 2: a node on the **other rack** (rack 2).
- Copy 3: a **different node on rack 2**.

The data survives a whole rack failing, and only one copy crosses between racks.

**3.**

| Part | Meaning |
|---|---|
| `-rw-r--r--` | A file. Owner can read and write; group and others can read |
| `2` | Replication factor: 2 copies |
| `de` / `supergroup` | Owner / group |
| `52428800` | Size in bytes = 50 MB (exactly 50 MiB) |
| `2026-03-08 10:15` | Last modified |
| `/foodrun/archive/feb.csv` | Path |

Raw disk: 50 MB × 2 = **100 MB**.

**4.**
- Per day: 86,400 s ÷ 10 = **8,640 files**.
- Per year: 8,640 × 365 = **3,153,600 files**.

That is only about 432 MB a day, but millions of entries in the NameNode's memory. Fixes:
- Write bigger files less often (buffer for a few minutes).
- Run a compaction job that merges each hour or day into a few large files.
- Use a table format that compacts for you (Delta, chapter 7).

**5.**
- 0–10.5 min: heartbeats stop. Reads of its blocks go to the other copies.
- After about **10 minutes 30 seconds** (the default), the NameNode marks it **dead**.
- Its 4,000 blocks now have only 2 copies. The NameNode tells other DataNodes to copy them until each block has 3 copies again. This runs in the background, and no data is lost.
- If the node comes back later, the extra copies are removed.

---

## 06 MapReduce

**1.**
- Map: for each order line, emit `payment_method<TAB>1` (skip the header).
- Reduce: add up the values for each key. This is `reducer_sum.py`.
- **Yes**, the reducer can be the combiner, because addition can be done in parts in any order.

**2.** An average of averages is wrong. Split 1 has averages 100 and 200, split 2 has 900, which gives (150 + 900) ÷ 2 = 525. The true answer is (100 + 200 + 900) ÷ 3 = 400. Instead:
- **Map:** emit `city<TAB>amount,1`.
- **Combine:** add the sums and the counts separately: `city<TAB>sum,count`.
- **Reduce:** add the sums and counts again, then output `sum ÷ count` only at the very end.

**3.**
- Each 300 MB file is 3 blocks (128 + 128 + 44), so 20 × 3 = **60 map tasks**.
- **5 output files**: `part-00000` … `part-00004` (or `part-r-00000` … with the Java API), plus an empty `_SUCCESS` file.

**4.**
- **92,986**: with no combiner the mapper sends one pair per **delivered** order, and 92,986 of the 100,000 orders are DELIVERED (7,014 are CANCELLED).
- **28**: with a combiner each of the **7** map tasks (one per day file) sends one pair per city, and there are **4** cities: 7 × 4 = 28.

**5.** Real simulator output:
- Reducer 0 receives Hyderabad and Mumbai.
- Reducer 1 receives Bangalore and Chennai.
- Reducer 2 receives **nothing**: with only 4 keys, a hash can leave a reducer idle.

The final answer is the same: Bangalore 5, Chennai 2, Hyderabad 2, Mumbai 3.

---

## 07 YARN

**1.** Memory allows 64 ÷ 8 = 8, vcores allow 16 ÷ 4 = 4. So **4 containers**, and **vcores** run out first, leaving 32 GB of memory unused.

**2.** The **Capacity Scheduler** (or Fair Scheduler) with two queues:
- `etl`: a guaranteed share, for example 70%, that may grow to use idle capacity at night.
- `analytics`: the rest, with a cap so one analyst cannot take everything.

Optionally turn on preemption, so ETL gets its share back quickly when it starts.

**3.**

| Hadoop 1 | YARN |
|---|---|
| JobTracker (resources) | **ResourceManager** |
| JobTracker (tracking jobs) | **ApplicationMaster**, one per job |
| TaskTracker | **NodeManager** |
| map/reduce slot | **container** |

---

## 08 Why Spark Replaced MapReduce

**1.**
- MapReduce reads about 20 × 500 GB = **10 TB** from disk, and also writes results between loops.
- Spark reads the 500 GB **once**, caches it in memory (or local disk if it doesn't fit), and loops over the cached copy.

**2.** `SELECT city, COUNT(*) AS orders FROM orders GROUP BY city;`

**3.**
- **3 times**: between jobs 1→2, 2→3 and 3→4.
- Each write goes to HDFS with **replication 3**, so the disk and network work is about 3×.
- The next job must read it all back, and each job pays its own start-up cost.

---

## 09 Hive Architecture and Metastore

**1.**
- `250` → 250.
- `abc` → **NULL**. Hive reads files as they are (schema-on-read), so a bad value becomes NULL instead of an error.
- The empty field → **NULL**.
- `'  300'` → **300**. Hive trims the leading spaces before it parses the number. (Tested on apache/hive:4.0.0, 2026-12-13: `SELECT CAST('  300' AS INT)` returned 300.) Don't count on every engine doing this; other tools may return NULL or raise an error.

**2.** A **shared, remote Metastore** (a standalone Metastore service backed by a real database such as PostgreSQL or MySQL). All three engines connect to it, so they all see the same table definitions. An embedded Metastore allows only one client at a time.

**3.** Beeline sends SQL → compiler parses SQL → Metastore lookup → optimizer prunes partitions → YARN runs tasks → results returned.

---

## 10 HiveQL Basics

**1.**
```sql
SELECT customer_id, COUNT(*) AS orders, SUM(total_amount) AS spend
FROM orders_sample
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY spend DESC;
```

| customer_id | orders | spend |
|---|---|---|
| 2 | 2 | 1346 |
| 1 | 3 | 1238 |
| 7 | 2 | 1144 |
| 3 | 2 | 520 |
| 4 | 2 | 429 |

Customer 6 has only one order, so it is left out.

**2.**
```sql
SELECT payment_method, COUNT(*) AS orders
FROM orders_sample
GROUP BY payment_method
ORDER BY orders DESC;
```
UPI 7, CARD 3, CASH 2.

**3.**
```sql
SELECT city, order_id, total_amount
FROM (
  SELECT city, order_id, total_amount,
         ROW_NUMBER() OVER (PARTITION BY city ORDER BY total_amount DESC) AS rn
  FROM orders_sample
) t
WHERE rn = 1
ORDER BY city;
```
Bangalore 102 (778), Chennai 110 (320), Hyderabad 106 (796), Mumbai 108 (1046).

**4.**
- `SELECT 5085 DIV 9;` returns 565.
- `SELECT CAST(5085 / 9 AS INT);` returns 565. `FLOOR(5085 / 9)` also works.

**5. No.**
- `DISTRIBUTE BY city` sends each city to one of the 2 reducers.
- `SORT BY` sorts only **within** each reducer's file.

The largest order (108, Mumbai, 1046) is first in whichever file got Mumbai, which may be `000001_0`. For one total order, use `ORDER BY`.

---

## 11 Managed vs External Tables

**1.**
- `orders_raw` is **external**: its CSV files in `/tmp/foodrun/raw` stay, and only the table definition is gone.
- `orders` is **managed**: its ORC files in the warehouse folder are **deleted** with it.

**2.**
- (a) **External.** Another system writes the files and Spark reads them too, so Hive must not own them.
- (b) **Managed.** Only Hive creates and uses it, so dropping it should clean up.
- (c) **Either works; external is safer.** The CSV is kept in a backup folder anyway. An external table over a copy means a DROP never touches it.

**3.** **0**, with **no error**. A `LOCATION` that does not exist is accepted, and an empty folder just means no rows. Check `DESCRIBE FORMATTED` when counts look wrong.

**4.** Hive does not allow `TRUNCATE` on external tables, because it does not own their files. To empty it, delete the files yourself (`hdfs dfs -rm -r /tmp/foodrun/raw/*`), or drop the table's partitions and remove their folders.

**5.**
```sql
ALTER TABLE t SET TBLPROPERTIES ('EXTERNAL' = 'TRUE');
DESCRIBE FORMATTED t;   -- check: Table Type: EXTERNAL_TABLE
DROP TABLE t;           -- now the files stay
```

---

## 12 Partitioning and Bucketing

**1.**
- (a) **3** (03-05, 03-06, 03-07).
- (b) **7**: `city` is not a partition column.
- (c) **1**.
- (d) **7**.

**2.**
```sql
ALTER TABLE orders_raw ADD IF NOT EXISTS
  PARTITION (order_date = '2026-03-08')
  LOCATION '/tmp/foodrun/raw/order_date=2026-03-08';
```

**3.**
```sql
INSERT OVERWRITE TABLE orders PARTITION (order_date = '2026-03-08')
SELECT order_id, order_time, city, restaurant_id, restaurant_name, cuisine,
       customer_id, status, payment_method, total_amount
FROM orders_raw
WHERE order_date = '2026-03-08';
```
It is safe to run twice because `OVERWRITE` replaces that one partition. A second run gives the same result, with no duplicates: it is **idempotent**. Leave `order_date` out of the `SELECT`, because the `PARTITION` clause sets it.

**4.**
- One folder per (day, customer) pair: the 100,000 orders have **71,445** such pairs.
- That is about 1.4 rows per folder, with tiny files everywhere.

Instead, partition by `order_date` only. If you need fast lookups by customer, **bucket** by `customer_id` (for example `CLUSTERED BY (customer_id) INTO 4 BUCKETS`).

**5.** With `mod 4`: customer 1 → bucket 1, 2 → 2, 3 → 3, 4 → **0**, 6 → 2, 7 → 3.

Real Hive 3+ tables hash with Murmur3 (`bucketing_version=2`), so real buckets are different. On apache/hive:4.0.0 (2026-12-13), `foodrun.orders_by_customer` put customer 1 → file `000001_0`, 2 → `000000_0`, 3 → `000002_0`, 4 → `000001_0`, 6 → `000000_0` and 7 → `000000_0`. (You can see this with `INPUT__FILE__NAME`.) The idea is the same: one customer always lands in one bucket. Only the hash function is different.

---

## 13 Hive File Formats

**1.**
- (a) **Row**: you write whole orders one at a time.
- (b) **Column**: you read 2–3 columns of many rows.
- (c) **Row**: each message is one whole record (Avro or JSON).

**2.**
- `> 1000`: **no**. The max is 640, so no row can match, and the stripe is skipped.
- `= 500`: **yes**. 500 lies between 90 and 640, so it might be there. A bloom filter on `total_amount` could still skip the stripe if it proves 500 is absent.

**3.** **1 map task.** Gzip is not splittable, so one task reads all 12 GB while the rest of the cluster waits. Do one of these:
- Convert it once to ORC or Parquet (`INSERT ... SELECT` into a columnar table).
- Ask for the data split into many smaller files.
- Use a splittable codec such as bzip2.

**4.**
- Only the **metadata** changes. The files are still CSV, but Hive now tries to read them as ORC, so queries **fail** with errors.
- Undo it with `SET FILEFORMAT TEXTFILE`.
- What they should have done: create a new ORC table and `INSERT ... SELECT` into it (as `orders` does in lesson 14).

**5.**
```sql
CREATE TABLE orders_delivered_parquet STORED AS PARQUET AS
SELECT order_id, city, customer_id, total_amount
FROM orders
WHERE status = 'DELIVERED';
```

---

## 14 Mini Project: FoodRun Orders

**1.** Real run of `./run_local.sh 1000000`:
- With the combiner it is **still 28**. There are still 7 map tasks (one per day file) × 4 cities, so the pair count does not grow with the data.
- Without the combiner it is about 930,000: **929,685** delivered orders.
- `du -sh` shows 72M. City counts: Bangalore 399,488, Chennai 120,073, Hyderabad 200,452, Mumbai 279,987.

Run `./run_local.sh` again afterwards.

**2.** The generated files have 10 columns, and `payment_method` is index **8** (or `row[-2]`).
```python
#!/usr/bin/env python3
import sys

for line in sys.stdin:
    row = line.rstrip("\n").split(",")
    if len(row) < 10 or row[0] == "order_id":
        continue
    print(f"{row[-2]}\t1")
```
`cat data/generated/*/orders.csv | python3 mapper_payment_count.py | sort | python3 mapreduce/reducer_sum.py` gives **CARD 25,162, CASH 15,044, UPI 59,794**. These match the Q6 table's columns added up.

**3.** **14,290**. 100,000 ÷ 7 = 14,285 with 5 left over, and the generator puts the leftover orders on the last day.

**4.**
- `LOAD DATA` only **moves files**. It does not convert CSV to ORC, so the ORC table would hold CSV files and fail to read them.
- For a partitioned table it also needs a `PARTITION (...)` clause.

The right way is what the project does: an external text table over the CSV, then `INSERT ... SELECT` into the ORC table, which rewrites the data as ORC.

**5.**
```sql
SELECT order_date, COUNT(*) AS delivered_orders, SUM(total_amount) AS delivered_revenue
FROM foodrun.orders
WHERE status = 'DELIVERED'
GROUP BY order_date
ORDER BY order_date;
```
It returns **7 rows** (checked on apache/hive:4.0.0, 2026-12-13: same numbers):

| order_date | delivered_orders | delivered_revenue |
|---|---:|---:|
| 2026-03-01 | 13,303 | 8,477,990 |
| 2026-03-02 | 13,306 | 8,533,530 |
| 2026-03-03 | 13,195 | 8,400,020 |
| 2026-03-04 | 13,246 | 8,470,620 |
| 2026-03-05 | 13,336 | 8,417,040 |
| 2026-03-06 | 13,325 | 8,512,030 |
| 2026-03-07 | 13,275 | 8,515,220 |

The totals are 92,986 orders and 59,326,450, the same as the MapReduce revenue job.

---

# Exercise solutions

## A. Concepts & quick sums

**A1.** 500 ÷ 128 = 3.9, so **4 blocks**: 128 + 128 + 128 + 116 MB. That is 4 × 3 = **12 copies** and 500 × 3 = **1,500 MB raw**.

**A2.**
- Raw data: 100 TB × 3 = **300 TB**.
- Usable per node: 20 TB × 75% = **15 TB**.
- Nodes: 300 ÷ 15 = **20 nodes minimum**. Add a few more so the cluster stays within limits when a node dies and its blocks are re-copied.

**A3.** (a) structured, (b) semi-structured, (c) unstructured, (d) semi-structured. (d) mostly stresses **Velocity**: many small events every few seconds. Volume follows, because they add up fast.

**A4.**
- (a) **CP.** A wrong balance or a double spend is unacceptable. Better to refuse the payment for a moment.
- (b) **AP.** A rating a few minutes old does no harm. Always show the card.

**A5.** 6 TB = 6,000,000 MB.
- One disk: 6,000,000 ÷ 200 = **30,000 s ≈ 8.3 hours**.
- 60 disks: 30,000 ÷ 60 = **500 s ≈ 8.3 minutes**.

**A6.** Memory allows 64 ÷ 4 = 16, vcores allow 16 ÷ 2 = 8. So **8 containers**, and **vcores** run out first.

**A7.**
- One file: 1,000 ÷ 128 = 7.8, so **8 blocks**.
- Small files: **10,000 files and 10,000 blocks**, because each file needs at least one block.

The **NameNode** suffers. It keeps every file and block in memory, so this layout uses over 1,000 times more of it for the same data. Jobs also start 10,000 tiny map tasks.

**A8.**
- CSV: 10,000 MB ÷ 128 ≈ **79 map tasks**, one per block (about 80 if you count in binary units).
- Gzip: **1 map task**, because gzip cannot be split.

---

## B. MapReduce, HDFS & YARN

**B1.**
```
Bangalore	1
Bangalore	1
Mumbai	1
Chennai	1
```
For the header it prints **nothing**: `row[0] == "order_id"`, so the line is skipped.

**B2.** In the 11-column sample, `cuisine` is index 6. In the 10-column generated files it is index 5. Counting from the end, it is `row[-5]` in both.
```python
#!/usr/bin/env python3
"""MAP step: write "cuisine<TAB>total_amount" for DELIVERED orders only."""
import sys

for line in sys.stdin:
    row = line.rstrip("\n").split(",")
    if len(row) < 10 or row[0] == "order_id":
        continue
    cuisine, status, amount = row[-5], row[-3], row[-1]
    if status == "DELIVERED":
        print(f"{cuisine}\t{amount}")
```
Result on the sample (after `sort | reducer_sum.py`, which sorts by name):

| cuisine | revenue | orders |
|---|---:|---:|
| Biryani | 796 | 1 |
| North Indian | 1,117 | 2 |
| Pizza | 2,392 | 3 |
| South Indian | 780 | 3 |

**B3.** Real simulator output:
- `13 lines from 1 file(s) -> 3 splits`.
- After the combiner, map task 0 sends Bangalore 2, Chennai 1, Mumbai 1. Task 1 sends Bangalore 2, Hyderabad 1, Mumbai 2. Task 2 sends Bangalore 1, Chennai 1, Hyderabad 1.
- That is **9 pairs** across the network, instead of 12 without the combiner.

Partitioner (sum of the key's bytes mod 2):
- Chennai and Hyderabad → **reducer 0**: Chennai [1, 1], Hyderabad [1, 1].
- Bangalore and Mumbai → **reducer 1**: Bangalore [2, 2, 1], Mumbai [1, 2].

Final: Bangalore 5, Chennai 2, Hyderabad 2, Mumbai 3.

**B4.**
- Key = `city`, value = `total_amount`. Skip the header and short lines, but **not** cancelled orders.
- Reducer: keep the maximum.
- **Yes**, it can be the combiner. The max of maxes is the max, so max can be done in parts in any order, like sum.

Result: Bangalore **778**, Chennai **320**, Hyderabad **796**, Mumbai **1046**.

**B5.** A count of customers is not a sum. Customer 1 might appear in two splits, and adding the two splits' counts counts them twice. So:
- **Map:** emit `city<TAB>customer_id`.
- **Reduce:** for each city, put the customer ids in a set and output its size.
- **Combine (optional):** remove duplicate (city, customer) pairs within one split and pass on the distinct pairs, **not** a count.

Result: Bangalore **2** (customers 1 and 4), Chennai **1** (3), Hyderabad **1** (7), Mumbai **2** (2 and 6).

**B6.** Real output: `100,000 lines from 7 file(s) -> 14 splits`.
- With `--combiner`: 14 splits × 4 cities = **56 pairs**.
- Without it: one pair per delivered order = **92,986 pairs**. The splits don't change this number.

The final revenue is the same both times.

**B7.**
```bash
hdfs dfs -mkdir -p /foodrun/raw/order_date=2026-03-08
hdfs dfs -put orders.csv /foodrun/raw/order_date=2026-03-08/
hdfs dfs -ls /foodrun/raw/order_date=2026-03-08
hdfs dfs -du -h /foodrun/raw/order_date=2026-03-08          # 2nd column: size including all replicas
hdfs fsck /foodrun/raw/order_date=2026-03-08 -files -blocks -locations
hdfs dfs -setrep -w 2 /foodrun/archive
```

**B8.**
```bash
yarn application -status application_1741420000000_0042     # final state, e.g. FAILED, and diagnostics
yarn logs -applicationId application_1741420000000_0042      # container logs (needs log aggregation on)
yarn node -list -all                                         # includes UNHEALTHY and LOST nodes
yarn queue -status etl                                       # capacity and current use
```
Plain `yarn node -list` shows only RUNNING nodes, which is why `-all` is there. ⚠️ VERIFY the flag on your version with `yarn node -help`.

---

## C. HiveQL

**C1.**
```sql
SELECT cuisine, COUNT(*) AS orders, SUM(total_amount) AS revenue
FROM orders_sample
WHERE status = 'DELIVERED'
GROUP BY cuisine
ORDER BY revenue DESC;
```
Pizza 3 / 2392, North Indian 2 / 1117, Biryani 1 / 796, South Indian 3 / 780.

**C2.**
```sql
SELECT city, COUNT(*) AS dinner_orders
FROM orders_sample
WHERE order_time >= '19:00:00' AND order_time < '23:00:00'
GROUP BY city
ORDER BY city;
```
- Results: Bangalore **3** (102, 105, 111), Hyderabad **2** (106, 112), Mumbai **1** (107).
- Chennai does not appear: its orders are at 09:00 and 08:20.
- Comparing `HH:MM:SS` strings works because they are zero-padded.

**C3.**
```sql
SELECT r.restaurant_name,
       COALESCE(SUM(o.total_amount), 0) AS delivered_revenue
FROM restaurants r
LEFT JOIN orders_sample o
  ON  r.restaurant_id = o.restaurant_id
  AND o.status = 'DELIVERED'
GROUP BY r.restaurant_name
ORDER BY delivered_revenue DESC;
```

| restaurant_name | delivered_revenue |
|---|---:|
| Slice Street | 2392 |
| Punjab Dhaba | 1117 |
| Biryani Junction | 796 |
| Chennai Tiffins | 520 |
| Udupi Upahar | 260 |
| Green Bowl | 0 |

Put the status filter in the `ON` clause. In `WHERE`, `o.status = 'DELIVERED'` is false for Green Bowl's NULL row, so Green Bowl would disappear and the LEFT JOIN would act like an inner join.

**C4.**
```sql
SELECT size_label, COUNT(*) AS orders
FROM (
  SELECT CASE WHEN total_amount < 300 THEN 'small'
              WHEN total_amount < 700 THEN 'medium'
              ELSE 'large' END AS size_label
  FROM orders_sample
) t
GROUP BY size_label;
```
small **4** (260, 200, 90, 200), medium **4** (448, 339, 320, 348), large **4** (778, 796, 898, 1046).

**C5.**
```sql
SELECT customer_id, order_id, order_date,
       DATEDIFF(order_date,
                LAG(order_date) OVER (PARTITION BY customer_id
                                      ORDER BY order_date, order_time)) AS days_since_prev
FROM orders_sample
ORDER BY customer_id, order_date, order_time;
```
Customer 1:

| order_id | order_date | days_since_prev |
|---|---|---|
| 101 | 2026-03-01 | NULL |
| 102 | 2026-03-01 | 0 |
| 111 | 2026-03-09 | 8 |

The others:
- Customer 2: 103 NULL, 107 3.
- Customer 3: 104 NULL, 110 6.
- Customer 4: 105 NULL, 109 4.
- Customer 6: 108 NULL.
- Customer 7: 106 NULL, 112 5.

**C6.**
```sql
SELECT customer_id, order_id, order_date, total_amount
FROM (
  SELECT customer_id, order_id, order_date, total_amount,
         ROW_NUMBER() OVER (PARTITION BY customer_id
                            ORDER BY order_date, order_time) AS rn
  FROM orders_sample
) t
WHERE rn = 1
ORDER BY customer_id;
```

| customer_id | order_id | order_date | total_amount |
|---|---|---|---:|
| 1 | 101 | 2026-03-01 | 260 |
| 2 | 103 | 2026-03-02 | 448 |
| 3 | 104 | 2026-03-02 | 200 |
| 4 | 105 | 2026-03-03 | 90 |
| 6 | 108 | 2026-03-06 | 1046 |
| 7 | 106 | 2026-03-04 | 796 |

**C7.** **External**, because other jobs read the same files, and dropping the table must not delete them.
```sql
CREATE EXTERNAL TABLE foodrun.riders (
  rider_id    INT,
  rider_name  STRING,
  city        STRING,
  joined_date DATE,      -- STRING also fine; DATE needs yyyy-MM-dd values
  vehicle     STRING
)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/tmp/foodrun/riders'
TBLPROPERTIES ('skip.header.line.count' = '1');   -- only if the files have a header line
```

**C8.**
- (a) **Yes**.
- (b) **Yes**.
- (c) **No**: `city` is an ordinary column.
- (d) **Usually yes** in modern Hive, which can evaluate a function of the partition column against the partition list. Tested on apache/hive:4.0.0 (2026-12-13) with `EXPLAIN DEPENDENCY`: `substr(order_date, 1, 10) = '2026-03-05'` and `substr(order_date, 9, 2) = '05'` each listed **only 1** of the 7 partitions. (With `'2026-03'` all 7 are listed, but only because every day in the data is in March.) The safe habit is still a direct comparison, `order_date >= '2026-03-01' AND order_date < '2026-04-01'`, because older versions and other engines may not prune through a function.
- (e) **Yes**.

**C9.** (Results checked on apache/hive:4.0.0, 2026-12-13: same numbers.)
```sql
SELECT city, restaurant_name, revenue
FROM (
  SELECT city, restaurant_name, revenue,
         ROW_NUMBER() OVER (PARTITION BY city ORDER BY revenue DESC) AS rn
  FROM (
    SELECT city, restaurant_name, SUM(total_amount) AS revenue
    FROM foodrun.orders
    WHERE status = 'DELIVERED'
    GROUP BY city, restaurant_name
  ) g
) t
WHERE rn = 1
ORDER BY city;
```

| city | restaurant_name | revenue | runner-up |
|---|---|---:|---|
| Bangalore | Udupi Upahar | 14,855,840 | Punjab Dhaba 8,912,480 |
| Chennai | Chennai Tiffins | 7,004,130 | (only one) |
| Hyderabad | Biryani Junction | 11,910,370 | (only one) |
| Mumbai | Slice Street | 10,630,620 | Green Bowl 6,013,010 |

**C10.** (Results checked on apache/hive:4.0.0, 2026-12-13: same numbers.)
```sql
SELECT payment_method,
       COUNT(*)                    AS orders,
       ROUND(AVG(total_amount), 2) AS avg_value
FROM foodrun.orders
WHERE status = 'DELIVERED'
GROUP BY payment_method
ORDER BY avg_value DESC;
```

| payment_method | orders | revenue | avg_value |
|---|---:|---:|---:|
| CASH | 14,015 | 8,965,930 | 639.74 |
| UPI | 55,616 | 35,528,690 | 638.82 |
| CARD | 23,355 | 14,831,830 | 635.06 |

**No, the difference is not meaningful.** The gap is under 1%, and the generator picks amounts at random regardless of payment method, so it is noise. Before reporting a difference like this as real, check how big and how steady it is.

---

## D. Design & troubleshooting

**D1.** One reasonable design:

| | Raw landing table | Query table |
|---|---|---|
| Type | **External** (an ingestion job writes the files) | Managed, or external if other engines read it |
| Format | JSON text as it arrives | **ORC or Parquet**, compressed |
| Partition | `event_date` | `event_date` |
| Keeps | A few weeks (to replay) | 2 years |

- About **730 partitions** (2 × 365) in the query table.
- A daily job runs `INSERT OVERWRITE ... PARTITION (event_date = ...)` from raw into the query table. It writes a few large files and drops partitions older than 2 years.
- "Last 7 days" reads 7 folders and "one day" reads 1.
- Columnar storage reads only the columns asked for. 50 GB of JSON usually shrinks to a fraction of that size.

**D2.** Partition pruning only works on **partition columns**. `orders` is partitioned by `order_date`, not `city`, so Hive must open every day's files. Fixes, any two:
- **ORC predicate pushdown**: write the data sorted by city (`INSERT ... SORT BY city`) so each stripe's min/max on `city` lets Hive skip most stripes.
- **Partition by city too** (`PARTITIONED BY (order_date, city)`): only 4 cities, so 7 × 4 = 28 folders, which is fine.
- **A summary table**: per day and city, built once, which makes this query almost free.

**D3.** One partition per second means up to **86,400 folders a day**, or 31.5 million a year, each with a tiny file. Problems:
- The **NameNode** fills up with small files.
- The **Metastore** has millions of partition rows, so query planning and `SHOW PARTITIONS` crawl.
- Every query opens thousands of tiny files.

Instead, partition by `event_date`, and by `event_hour` only if the data is huge. Keep `event_ts` as an ordinary column for filtering.

**D4.** **Data skew.** All rows for one key go to one reducer, so the reducer that gets Bangalore (40% of rows) does about 3.3× Chennai's work and finishes last. Fixes, any three:
- **Combiner / map-side aggregation** (`hive.map.aggr=true`, on by default; checked on apache/hive:4.0.0): each mapper sends one partial sum per city, so the shuffle is tiny.
- **Salting:** group by `(city, random 0–9)` first, then sum those 10 partial results per city in a second step.
- Hive's skew settings: `hive.groupby.skewindata=true` runs this two-stage plan for you. `hive.optimize.skewjoin` does the same for joins.
- More reducers or a custom partitioner help only when several big keys share one reducer. They can't split a single key.

**D5.**
- `orders_raw_backup` was **managed**: Hive owned its folder, so `DROP TABLE` deleted the files.
- `orders_raw` is **external**: `DROP TABLE` removed only the metadata.

Habits, any two:
- Run `DESCRIBE FORMATTED` and check `Table Type` before every DROP.
- Create shared and raw tables as `EXTERNAL`.
- Keep the HDFS trash on (`fs.trash.interval`), so deleted files can be restored for a while.
- Limit DROP rights on shared databases, and keep real backups.

**D6.** The files are in place, but the **Metastore doesn't know about the new partition**. Hive only reads partitions it has registered, so the count is 0 with no error. Fixes:
- `ALTER TABLE foodrun.orders_raw ADD IF NOT EXISTS PARTITION (order_date='2026-03-08') LOCATION '/tmp/foodrun/raw/order_date=2026-03-08';`
- `MSCK REPAIR TABLE foodrun.orders_raw;`

For a **daily job, use `ADD PARTITION`**. It registers exactly one known folder and is cheap. `MSCK` scans the whole table location, which gets slower as partitions pile up. Keep it for one-off repairs.

---

**Next:** [17-interview-questions.md](17-interview-questions.md)

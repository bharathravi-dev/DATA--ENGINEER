# 15: Practice Exercises

> **32 exercises** in four groups: concepts and quick sums, MapReduce and HDFS/YARN hands-on, HiveQL, and design and troubleshooting. Solutions: [16-solutions.md](16-solutions.md#exercise-solutions).
> **Data used:** group B uses the 12-row file `project/data/orders_sample.csv` and the 100,000 generated orders in `project/data/generated/` (run `./run_local.sh` first). C1–C6 use the `orders_sample` and `restaurants` tables from [file 10](10-hiveql-basics.md) (`project/hive/00_hiveql_basics.hql`). C7–C10 use the `foodrun.orders_raw` and `foodrun.orders` tables from [file 14](14-mini-project-foodrun-orders.md). Numbers in the solutions were computed from the CSV files with Python, then checked on a real apache/hive:4.0.0 run (2026-12-13), where they matched.

> Unless stated otherwise, use decimal units (1 GB = 1,000 MB, 1 TB = 1,000 GB) and the defaults from this chapter: **128 MB blocks** and **replication factor 3**. HDFS really counts block sizes in binary units (128 MiB), but decimal is close enough for these sums.

---

## A. Concepts & quick sums (A1–A8)

| # | Question |
|---|---|
| A1 | You upload a 500 MB file to HDFS. How many blocks does it become, how big is each one, how many block copies does the cluster store, and how much raw disk does it use? |
| A2 | FoodRun expects 100 TB of data. Each worker node has 20 TB of disk, and the ops team keeps 25% free for temporary files and growth. With replication factor 3, how many worker nodes do you need, at minimum? |
| A3 | Classify each FoodRun data source as **structured**, **semi-structured** or **unstructured**: (a) the orders table, (b) app click events sent as JSON, (c) photos of restaurant menus, (d) rider GPS pings sent as JSON every few seconds. Which of the 5 Vs does (d) mostly stress? |
| A4 | A network partition splits FoodRun's database cluster. For each feature, say whether it should prefer **consistency** (CP) or **availability** (AP), and why: (a) the customer's wallet balance, (b) the star rating shown on a restaurant card. |
| A5 | You must scan 6 TB. One disk reads at 200 MB/s. How long does it take on one disk, and on 60 disks reading in parallel? |
| A6 | A NodeManager offers 64 GB of memory and 16 vcores to YARN. Each container asks for 4 GB and 2 vcores. How many containers fit at the same time, and which resource runs out first? |
| A7 | Store 1 GB as **one file**, then as **10,000 files of 100 KB each**. How many blocks does each layout need? Which HDFS daemon suffers from the second layout, and why? |
| A8 | A Hive query reads a 10 GB uncompressed CSV folder stored in 128 MB blocks. Roughly how many map tasks run? How many run if the same data is one 10 GB **gzip** file instead? |

---

## B. MapReduce, HDFS & YARN hands-on (B1–B8)

| # | Question |
|---|---|
| B1 | Run `mapper_city_count.py` in your head on the first four data rows of `orders_sample.csv` (orders 101–104). Write the exact lines it prints. What does it print for the header line? |
| B2 | Write a Hadoop Streaming mapper `mapper_cuisine_revenue.py` that emits `cuisine<TAB>total_amount` for **delivered** orders only. Then give the final result for `orders_sample.csv` when its output goes through `reducer_sum.py`. |
| B3 | Run `python3 mapreduce/mapreduce_sim.py data/orders_sample.csv --splits 3 --reducers 2 --combiner --show` (from `project/`). How many pairs cross the network? Which reducer receives which cities? Check your guess for the reducers using the simulator's partitioner: the sum of the key's bytes mod the number of reducers. |
| B4 | You want the **largest order amount per city** (any status). Write the map output key and value, and say whether the reducer can also be used as the combiner. Give the result for `orders_sample.csv`. |
| B5 | You want the **number of distinct customers per city**. Why can't you just reuse `reducer_sum.py` as a combiner here? Describe a mapper and reducer that work, and give the result for `orders_sample.csv`. |
| B6 | On the 100,000 generated orders, run the `revenue` job with `--splits 14`, once with and once without `--combiner`. Predict both "pairs sent" numbers **before** running, then check. |
| B7 | Write the `hdfs dfs` commands to: (1) create `/foodrun/raw/order_date=2026-03-08`, (2) upload a local `orders.csv` into it, (3) list it, (4) show its size including replicas, (5) see which DataNodes hold its blocks, and (6) lower old 2026-02 data in `/foodrun/archive` to 2 copies. |
| B8 | A nightly Hive job failed and you only have its application id, `application_1741420000000_0042`. Write the YARN commands to: (1) check its final status, (2) read its container logs, (3) see whether any worker node is unhealthy, (4) check how full the `etl` queue is. |

---

## C. HiveQL (C1–C10)

| # | Question |
|---|---|
| C1 | On `orders_sample`: for **delivered** orders only, show each cuisine with its order count and revenue, biggest revenue first. |
| C2 | On `orders_sample`: count dinner orders (`order_time` from `19:00:00` up to, but not including, `23:00:00`) per city. Which cities appear, and with what counts? |
| C3 | Join `restaurants` to `orders_sample` and show **every** restaurant with its delivered revenue, including restaurants with no delivered orders (show 0, not NULL). Order by revenue, biggest first. |
| C4 | On `orders_sample`: label each order `small` (under 300), `medium` (300–699) or `large` (700 and up) with `CASE`, and count orders per label. |
| C5 | On `orders_sample`: for each order, show the customer, the order date, and how many days have passed since that customer's **previous** order (use `LAG` and `DATEDIFF`). What do you get for customer 1? |
| C6 | On `orders_sample`: show each customer's **first** order (order id, date, amount) using `ROW_NUMBER()`. Order by customer. |
| C7 | A partner sends rider data as CSV files in `/tmp/foodrun/riders/` with columns `rider_id, rider_name, city, joined_date, vehicle`. Other jobs also read these files. Write the `CREATE` statement. Should the table be managed or external? |
| C8 | `foodrun.orders` is partitioned by `order_date` (a STRING like `2026-03-03`). For each `WHERE` clause, say whether Hive can prune partitions: (a) `order_date = '2026-03-03'`, (b) `order_date BETWEEN '2026-03-02' AND '2026-03-04'`, (c) `city = 'Mumbai'`, (d) `substr(order_date, 1, 7) = '2026-03'`, (e) `order_date IN ('2026-03-01', '2026-03-07')`. |
| C9 | On `foodrun.orders`: find the restaurant with the highest **delivered** revenue in each city (one row per city), with its revenue. |
| C10 | On `foodrun.orders`: average delivered order value per payment method, rounded to 2 decimals, highest first. Is the difference between methods big enough to matter? |

---

## D. Design & troubleshooting (D1–D6)

| # | Question |
|---|---|
| D1 | FoodRun wants to keep 2 years of app click events, about 50 GB of JSON a day, and analysts mostly query "last 7 days" or "one day". Design the storage: a raw landing table and a query table. Give the partition column, file format, managed or external, and how many partitions you end up with. |
| D2 | `SELECT city, COUNT(*) FROM foodrun.orders WHERE city = 'Mumbai' GROUP BY city` reads every file even though the table is partitioned. Explain why, and give two different fixes. |
| D3 | Critique this table: `CREATE TABLE clicks (...) PARTITIONED BY (event_ts STRING)`, where `event_ts` is a timestamp to the second, like `2026-03-01 08:15:03`. What goes wrong, and what would you do instead? |
| D4 | In the 100,000-order data, Bangalore has 40,013 orders and Chennai 11,959. A job groups by city with 4 reducers, and at FoodRun's real scale one reducer runs for an hour after the others finish. What is happening? Give three ways to fix it. |
| D5 | An analyst ran `DROP TABLE foodrun.orders_raw_backup` to tidy up and the files under the table's folder disappeared. Another analyst dropped `foodrun.orders_raw` and its files stayed. Explain the difference, and give two habits that prevent the first accident. |
| D6 | An engineer copied a new folder `/tmp/foodrun/raw/order_date=2026-03-08/` into place with `hdfs dfs -put`, but `SELECT COUNT(*) FROM foodrun.orders_raw WHERE order_date = '2026-03-08'` returns 0 and no error. Why? Give two fixes, and say which one is better for a daily job. |

---

**Next:** [16-solutions.md](16-solutions.md)

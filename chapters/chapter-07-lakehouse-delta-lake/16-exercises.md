# 16: Practice Exercises

> **30 exercises** in four groups: file formats, Delta internals, layout and maintenance, and design and troubleshooting. Solutions: [17-solutions.md](17-solutions.md#exercise-solutions).
> **Data used:** the lab outputs in [project/results/labs/](project/results/labs/) and the mini project output in [project/results/run_output.txt](project/results/run_output.txt). Run `./run_labs.sh` and `./run_local.sh` first if you want to check answers on your own machine. Questions marked 💻 need you to run code; the rest are on paper.

---

## A. File formats (A1–A7)

| # | Question |
|---|---|
| A1 | From lab 01: what is the size of each format as a percentage of **Parquet (snappy)**? Which is the only format smaller than Parquet, and why? |
| A2 | A table has 40 columns of similar size. A query reads 3 of them. Roughly what fraction of a Parquet file does it read? Of a CSV file? Why is the Parquet answer only "roughly"? |
| A3 | Match each to the best format: (a) Kafka messages for order events with a Schema Registry, (b) the silver orders table, (c) a monthly report finance opens in Excel, (d) an API that returns nested JSON you land as-is, (e) Hive tables on an old Hadoop cluster that Trino reads. |
| A4 | From lab 03: the `city` column is 2.3 MB plain and 49.7 KB with a dictionary. What's the ratio? Why does dictionary encoding barely help `order_id`? |
| A5 | From lab 03, section 4: if the file had been sorted by `total_amount` with **8** row groups instead of 4, how many would you expect a `WHERE total_amount > 1000` filter to read? Explain your estimate. |
| A6 | From lab 04: compute the write time of ZSTD level 19 as a multiple of level 3, and the size saving in percent. Would you use level 19 for a gold table refreshed every 10 minutes? |
| A7 | 💻 Write 100,000 orders to Parquet with pyarrow using `row_group_size=10_000`, sorted by `customer_id`. Count how many row groups `WHERE customer_id BETWEEN 100 AND 200` can skip using footer stats. |

---

## B. Delta internals (B1–B9)

| # | Question |
|---|---|
| B1 | List the five action types you saw in lab 06 and say which commit (v0, v1, v2) contained each. |
| B2 | After lab 06's three commits, 5 Parquet files are on disk but the log uses 2. Which 3 aren't used, and which commit removed them? |
| B3 | A table is at version 27 with default settings. Which checkpoint file exists, and which JSON files does a reader replay after loading it? |
| B4 | Two jobs both **append** to the same table at the same moment. Can either fail with a conflict? What if one appends and the other runs `DELETE WHERE order_date = '2026-03-01'`? |
| B5 | From lab 07: why does `VERSION AS OF 3` have 99 refunded orders when v2 had 113? |
| B6 | From lab 08: the `DELETE WHERE status = 'CANCELLED'` copied 931 rows to delete 69. With **deletion vectors** on, roughly what would `numCopiedRows` and `numDeletionVectorsAdded` be? |
| B7 | Write a `MERGE` that upserts `staged_restaurants(restaurant_id, name, city, updated_at)` into `dim_restaurant` as **SCD Type 1**, only updating when a value actually changed (NULL-safe). |
| B8 | From lab 09: a `MERGE ... UPDATE SET * INSERT *` with a new `rating` column "succeeded" with auto-merge off. What happened to the ratings? How would you spot this in production? |
| B9 | From lab 11: list the `_change_type` rows (with counts) that the mini project's silver v3 `MERGE` produced, and explain why `update_preimage` and `update_postimage` counts are always equal. |

---

## C. Layout & maintenance (C1–C7)

| # | Question |
|---|---|
| C1 | From lab 12: calculate the average file size for the `by_customer` table (28.1 MB, 9,978 files). How many times smaller is it than a 128 MB target? |
| C2 | A table is 6 TB, gets 20 GB/day, and queries filter on `event_date` and often `restaurant_id` (60,000 values). Propose partitioning and/or clustering. Justify each choice with a number. |
| C3 | After `OPTIMIZE`, lab 10 had 41 files on disk and 1 in use. When can `VACUUM` with default settings delete the 40? What if a 2-hour query started just before `OPTIMIZE`? |
| C4 | Explain why lab 10's `count(*)` on version 0 still worked after `VACUUM` but `SUM(total_amount)` didn't. |
| C5 | Give three reasons Z-order became less recommended than liquid clustering for new Databricks tables. |
| C6 | 💻 Re-run lab 12 section 1 and add `WHERE order_date >= '2026-03-25'`. How many files are read? Paste the `PartitionFilters` line. |
| C7 | A streaming job writes a micro-batch every 10 seconds into a Delta table, each producing 4 files. How many files after 7 days without compaction? What two settings or jobs fix it? |

---

## D. Design & troubleshooting (D1–D7)

| # | Question |
|---|---|
| D1 | The mini project gold for 2026-03-01 changed from 874 delivered to 894 on day 2. A product manager says "yesterday's numbers shouldn't change." Write a three-sentence reply. |
| D2 | Silver `MERGE` fails every few nights with `ConcurrentAppendException`. Two jobs merge into it: the order pipeline and a refunds backfill. Suggest two fixes. |
| D3 | 💻 Mini project extension 1: make re-running silver with no new bronze rows create **no** new silver version. Describe your change and show the step 2 output. |
| D4 | Someone ran `UPDATE silver.orders SET city = 'Mumbai'` with no `WHERE` at 10:05. It's now 10:40, and gold has refreshed twice. List your recovery steps in order. |
| D5 | Legal asks you to delete all data for customer 4321 within 30 days, from bronze, silver and gold, including old versions. Silver has deletion vectors and CDF on. Write the plan (commands and settings). |
| D6 | Your company runs Databricks for engineering and Snowflake for analytics, and wants one copy of gold. Compare two options: Delta with UniForm, and Iceberg tables managed by an Iceberg REST catalog. |
| D7 | Write a one-paragraph ADR (context, decision, consequences) for "FoodRun standardises on Delta Lake with liquid clustering for all new tables". |

---

**Next:** [17: Solutions](17-solutions.md)

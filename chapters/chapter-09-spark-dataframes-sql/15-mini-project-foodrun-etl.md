# 15: Mini Project: FoodRun Daily ETL with Tests ⭐⭐

> Put the chapter together: read a week of messy FoodRun CSV files with an explicit schema, quarantine bad rows, keep the latest version of each order, enrich with restaurants, write partitioned Parquet and two report tables, and prove the logic with unit tests. Everything here was run; the numbers are real.

## What you'll build

```
landing/orders/orders_2026-03-0X.csv   (7 files, 10,076 lines: 40 re-uploads, 30 late updates, 6 broken rows)
landing/restaurants.csv
        │
        ▼  read_raw: explicit schema, PERMISSIVE, _corrupt_record, source_file        (lessons 01, 10, 12)
        ▼  split_bad: unparseable / missing key / bad status / negative amount          (lessons 06, 12)
        │      └──────────────► output/quarantine/   (JSON, with reason + raw line + file)
        ▼  latest_per_order: row_number over order_id by updated_at DESC                 (lessons 07, 08)
        ▼  clean: payment NULL → UNKNOWN, order_date, order_hour                         (lessons 02, 06)
        ├──────────────────────► output/orders/order_date=.../   (Parquet, partitioned)  (lesson 10)
        ▼  enrich: broadcast LEFT join to restaurants                                    (lesson 04)
        ├─► city_daily: orders, delivered, revenue, cancel %, customers per day × city   (lesson 03)
        └─► top_restaurants: rank() per city by delivered revenue                        (lesson 07)
tests/: 7 unit tests with assertDataFrameEqual                                          (lesson 14)
```

**Code:** [project/pipeline/](project/pipeline/) · [project/tests/](project/tests/) · output in [project/results/mini_project.txt](project/results/mini_project.txt)

---

## 1. Run it

```bash
cd chapters/chapter-09-spark-dataframes-sql/project
source .venv/bin/activate            # pip install -r requirements.txt first
./run_local.sh
```
That runs `pipeline/make_landing.py`, `pipeline/foodrun_etl.py` and `pytest`, and saves everything to `results/mini_project.txt`.

## 2. What happened (real output)

```
wrote 10070 order rows (+6 malformed) into 7 daily files

{
  "raw_rows": 10076,
  "quarantined": 6,
  "good_rows": 10070,
  "clean_orders": 10000,
  "unmatched_restaurants": 0
}
```

Read it as a reconciliation, the way you would report a pipeline run:

| Step | Rows | Explanation |
|---|---|---|
| Lines read | 10,076 | 10,000 orders + 40 re-uploads + 30 late updates + 6 broken |
| Quarantined | 6 | All 6 planted rows: `two` in `items`, `abc` in amount, a short row, a bad timestamp, an extra column, a line of garbage |
| Good | 10,070 | |
| After dedup | 10,000 | 70 removed = 40 exact copies + 30 superseded versions |
| Unmatched restaurants | 0 | The left join kept every order and found every restaurant |

```
quarantine reasons:
|problem    |count|
|unparseable|6    |
```
```json
{"problem":"unparseable","_corrupt_record":"90002,2026-03-03 13:00:00,4,18,DELIVERED,CARD,3,abc,,2026-03-03 13:40:00",
 "order_id":90002,"source_file":"file:///.../landing/orders/orders_2026-03-03.csv"}
```
Each quarantined row keeps the raw line and the file it came from, so someone can fix it at the source.

```
city_daily (first 8 rows):
|order_date|     city|orders|delivered| revenue|cancel_pct|customers|
|2026-03-01|Bangalore|   586|      508|176954.0|       8.9|      350|
|2026-03-01|  Chennai|   178|      168| 35663.0|       4.5|      156|
...
top restaurant per city:
|Bangalore|    Punjab Dhaba| 682956.0|   1|
|  Chennai| Chennai Tiffins| 233096.0|   1|
|Hyderabad|Biryani Junction|1036873.0|   1|
|   Mumbai|    Slice Street|1113449.0|   1|
```

Compare with lesson 09, which used the original orders: Slice Street earned 1,117,211 there and 1,113,449 here. The difference (3,762) is the late "CANCELLED" updates for Slice Street orders: the dedup rule turned those deliveries into cancellations, so they left delivered revenue. If dedup kept an arbitrary copy (`dropDuplicates`), this number would change from run to run.

```
### 4. unit tests
7 passed in 10.76s
```

## 3. Design decisions to be able to explain

1. **Explicit schema + `_corrupt_record`**: no inference pass; bad rows are visible instead of NULL.
2. **`cache()` on the raw read**: needed to filter on `_corrupt_record` (lesson 12), and it stops the CSV being parsed once per count.
3. **Rules in one `F.when` chain** (`split_bad`): each row gets exactly one reason; adding a rule is one line.
4. **Dedup by `updated_at DESC, status`**: newest wins; `status` breaks exact-time ties deterministically.
5. **Broadcast left join**: restaurants are tiny but read from CSV, and we don't want to depend on Spark's estimate (lesson 04). Left, so an order for an unknown restaurant stays visible (`unmatched_restaurants` counts them).
6. **`rank()` ordered only by revenue**: ties share first place (the test that caught this is in lesson 14).
7. **Run stats JSON**: the numbers a scheduler (Ch 16) or an alert (Ch 20) would check, e.g. fail if `quarantined / raw_rows > 1%`.

## 4. What would change in production
| Here | Production |
|---|---|
| `mode("overwrite")` on Parquet | Delta table + `MERGE` on `order_id` (Ch 7 lesson 08), so late updates in *tomorrow's* file also win |
| Dedup inside one run | Dedup in the batch **and** MERGE against the target across batches |
| Local folders | `s3://` / `abfss://` paths, Auto Loader for new files (Ch 12) |
| `print(stats)` | Stats to a metrics table; alert on thresholds (Ch 20) |
| `./run_local.sh` | `spark-submit` / Databricks job, scheduled by Airflow (Ch 16) |

## Extend it
1. Add a rule: orders with `items` > 20 go to quarantine as `suspicious items`. Add a test first.
2. Switch the orders output to Delta and replace the overwrite with a MERGE. Re-run with a new day file containing late updates for earlier days.
3. Add an `order_date_ist` column and a second `city_daily_ist` table. Which daily numbers change?
4. Make `run()` fail (raise) when more than 1% of rows are quarantined. Write a test with 5 bad rows out of 100.

Next: [16: Exercises](16-exercises.md)

# 17: Mini project: the FoodRun lakehouse, from JSON files to gold tables ⭐⭐

> Time to use everything from this chapter on one dataset. FoodRun's order service drops JSON files into a landing folder every day. Some lines are broken, some orders are sent twice, some amounts are negative, and on day 3 the app starts sending a new field nobody told you about. You will build the classic **bronze → silver → gold** pipeline twice: once on your laptop with plain PySpark, where you can see every step really run, and once as Databricks code (Unity Catalog, Auto Loader, a Lakeflow pipeline, a job and a bundle). The local run is real and its numbers are printed below. The Databricks files are written from the docs and are **not run yet** (⚠️), so part of the project is running them yourself and checking the numbers match.

## What you'll build
- Three days of made-up FoodRun order files with **planted problems**, so you know the right answer before you start
- A **bronze** step that loads only new files and survives a surprise new column
- A **silver** step that sends every bad row to a quarantine table with a reason, removes duplicates and adds restaurant details
- Three **gold** tables a business person would ask for: revenue by day and city, a restaurant leaderboard, and payment mix
- The same pipeline as Databricks code: catalog, schemas and volumes, Auto Loader, COPY INTO, a Lakeflow pipeline with expectations, and a daily job deployed with a bundle

**You need:** Python 3.9+, PySpark 4 (`pip install pyspark`) and Java 17 or 21 for Parts 1–4. For Parts 5–6 you need a Databricks Free Edition account (lesson 01). If you can't run Spark locally, read Parts 1–4 anyway: every result is printed.

---

## 1. The project folder

Everything lives in [project/](project/):

```
project/
├── generate_orders.py            makes one day of FoodRun order files, problems included
├── run_local.sh                  runs Parts 1–4 in one go, saves results/run_output.txt
├── data/
│   ├── reference/restaurants.csv the 6 restaurants
│   └── landing/orders/           (generated) the "incoming" JSON files
├── local/
│   ├── common.py                 paths + a small local SparkSession
│   ├── 01_bronze_ingest.py       new files → bronze   (stands in for Auto Loader)
│   ├── 02_silver_clean.py        reject, dedupe, join → silver + quarantine
│   └── 03_gold_aggregates.py     delivered orders → 3 business tables
├── lake/                         (generated) bronze/, silver/, gold/, _checkpoints/
├── results/run_output.txt        the real output of ./run_local.sh
└── databricks/                   ⚠️ not run yet
    ├── 00_unity_catalog_setup.sql   catalog, schemas, volumes, grants       (lessons 10–12)
    ├── 01_autoloader_bronze.py      Auto Loader → bronze Delta table         (lesson 08)
    ├── 02_copy_into.sql             the SQL-only way to load new files       (lesson 07)
    ├── 03_lakeflow_pipeline.py      bronze → silver → gold with expectations (lesson 15)
    ├── databricks.yml               the bundle                               (lesson 16)
    └── resources/foodrun.yml        the pipeline + a 2-task daily job        (lessons 14, 16)
```

The plan, as a picture:

```
 landing/orders/*.json          bronze                 silver                    gold
┌───────────────────┐    ┌──────────────────┐   ┌──────────────────┐   ┌────────────────────────┐
│ 2 files per day   │───►│ every line, as   │──►│ one clean row per│──►│ daily_city_revenue     │
│ broken lines,     │    │ it arrived       │   │ order_id, with   │   │ restaurant_leaderboard │
│ dupes, new field  │    │ + _rescued_data  │   │ restaurant info  │   │ payment_mix            │
└───────────────────┘    │ + _source_file   │   └──────────────────┘   └────────────────────────┘
                         └──────────────────┘            │
                                                         ▼
                                                ┌──────────────────┐
                                                │ quarantine       │
                                                │ bad rows + reason│
                                                └──────────────────┘
```

To run all of Parts 1–4:

```bash
cd chapters/chapter-06-databricks-platform/project
./run_local.sh            # about 30 seconds
```

`run_local.sh` sets `JAVA_HOME` to Homebrew's `openjdk@17` if you haven't set it yourself. On Linux or Windows, set `JAVA_HOME` to your Java 17 or 21 first. Spark 4 doesn't run on Java 11.

---

## 2. Part 1: Make the incoming files

`python3 generate_orders.py --batch N` writes **one day** of orders. Batch 1 is 2026-03-01, batch 2 is 03-02, batch 3 is 03-03. Each run uses a fixed random seed, so your files are the same as the ones used for this lesson.

One line of a day-3 file looks like this:

```json
{"order_id": 120557, "order_ts": "2026-03-03T08:23:43", "restaurant_id": 2, "customer_id": 318, "status": "DELIVERED", "payment_method": "CASH", "total_amount": 143, "tip_amount": 0}
```

Each batch has 1,000 good orders plus these planted problems. The lines are shuffled and split into two files, `_part1.json` (506 lines) and `_part2.json` (507 lines):

| Problem | How many per day | Where it should end up |
|---|---|---|
| Same order sent twice | 5 | Removed in silver |
| Bad amount (`0`, `-50` or `-120`) | 3 | Quarantine: `bad_amount` |
| Missing `order_id` | 2 | Quarantine: `missing_order_id` |
| Unknown restaurant (`restaurant_id = 99`) | 2 | Quarantine: `unknown_restaurant` |
| Broken line (JSON cut off after 40 characters) | 1 | Quarantine: `malformed_json` |
| New field `tip_amount` (batch 3 only) | every line | Bronze `_rescued_data`, then a real column in silver |

Work out the expected answer **before** you run anything. You'll check every number against it later:

```
per day:   1,000 good + 5 dupes + 3 + 2 + 2 + 1 bad  = 1,013 lines
bronze:    3 days × 1,013                            = 3,039 rows
quarantine: 3 days × (3 + 2 + 2 + 1)                 = 24 rows
good rows: 3,039 − 24                                = 3,015
silver:    3,015 − (3 days × 5 dupes)                = 3,000 orders
```

This is the most useful habit in the project. If you can't say in advance what the right count is, you can't tell whether your pipeline is working.

### Try it
Run `python3 generate_orders.py --batch 1` and open the two files. Use `grep -c '"restaurant_id": 99'` to find the 2 unknown-restaurant lines, and find the broken line, which is the short one.

---

## 3. Part 2: Bronze, loading only new files

Bronze keeps **every line, as it arrived**. You don't clean anything yet. You only add two columns that tell you where a row came from: `_source_file` and `_ingested_at`.

On Databricks this is **Auto Loader** (lesson 08). On a laptop there's no Auto Loader, so [local/01_bronze_ingest.py](project/local/01_bronze_ingest.py) builds a small copy of it with Spark Structured Streaming:

| Auto Loader does this | The local script does it like this |
|---|---|
| Remembers which files it already loaded | A streaming **checkpoint** folder (`lake/_checkpoints/bronze_orders`) |
| Infers the schema and stores it | A fixed schema of the 7 known columns |
| Puts unknown fields in `_rescued_data` | `from_json` + `map_filter` put any extra key in `_rescued_data`; a line that isn't valid JSON goes there whole |
| `trigger(availableNow=True)` | The same: read everything new, then stop |
| Writes a Delta table | Writes Parquet files (Delta comes in Chapter 7) |

`run_local.sh` runs bronze three times. Here's what really happened (from [results/run_output.txt](project/results/run_output.txt)):

**Step 1: batch 1 lands, bronze runs**

```
micro-batches with data this run: 1
  batch 0: 1013 rows
bronze rows: before=0  added=1013  now=1013
  orders_2026-03-01_part1.json: rows=506  rescued=1
  orders_2026-03-01_part2.json: rows=507  rescued=0
```

The one `rescued` row is the broken line. It couldn't be parsed, so the whole line went into `_rescued_data` instead of failing the load.

**Step 2: run bronze again, with no new files**

```
micro-batches with data this run: 0
bronze rows: before=1013  added=0  now=1013
```

`added=0`. The checkpoint remembers that both files are done, so nothing is loaded twice. This is the property that makes a daily job safe to re-run (lesson 14's retries and repair runs rely on it).

**Step 3: batches 2 and 3 land, bronze runs**

```
micro-batches with data this run: 2
  batch 1: 1013 rows
  batch 2: 1013 rows
bronze rows: before=1013  added=2026  now=3039
  orders_2026-03-02_part2.json: rows=507  rescued=1
  orders_2026-03-03_part1.json: rows=506  rescued=506
  orders_2026-03-03_part2.json: rows=507  rescued=507
  example: order_id=120000  _rescued_data={"tip_amount":"20"}
```

Only the 4 new files were read. Day 3 has the new `tip_amount` field, which isn't in the schema, so **every** day-3 row has it in `_rescued_data`. The load didn't fail and no data was lost. Bronze has the 3,039 rows you predicted.

### The Databricks version

[databricks/01_autoloader_bronze.py](project/databricks/01_autoloader_bronze.py) does the same job in a few lines ⚠️ not run:

```python
(spark.readStream.format("cloudFiles")
    .option("cloudFiles.format", "json")
    .option("cloudFiles.schemaLocation", checkpoint)
    .option("cloudFiles.inferColumnTypes", "true")
    .option("cloudFiles.schemaEvolutionMode", "rescue")
    .load(landing)
    .select("*", F.col("_metadata.file_name").alias("_source_file"),
                 F.current_timestamp().alias("_ingested_at"))
    .writeStream
    .option("checkpointLocation", checkpoint)
    .trigger(availableNow=True)
    .toTable(f"{catalog}.bronze.orders"))
```

`schemaEvolutionMode = rescue` means "never change the schema, put anything new in `_rescued_data`", which is what the local script copies. Expect 3,039 rows, with all the day-3 rows rescued, **if** Auto Loader first sees only day 1's files. If you upload all three days before the first run, Auto Loader infers `tip_amount` as a real column from the start. Common mistake 1 explains why that matters.

[databricks/02_copy_into.sql](project/databricks/02_copy_into.sql) is the SQL-only way (lesson 07). Run its `COPY INTO` twice: the second run should load 0 files, for the same reason step 2 added 0 rows. With `mergeSchema`, COPY INTO adds `tip_amount` as a new column instead of rescuing it, so days 1–2 get `NULL` there.

### Try it
Delete only `lake/_checkpoints/` (keep `lake/bronze/`) and run `python3 local/01_bronze_ingest.py`. Predict the new bronze count first, then run it.

When I ran it, the result was a surprise:

```
micro-batches with data this run: 0
bronze rows: before=3039  added=0  now=3039
```

You would expect the files to load again, because the checkpoint is gone. They didn't, and here is why. The Parquet output folder keeps **its own** small log, `lake/bronze/orders/_spark_metadata/`, with one entry per batch it has written (`0`, `1`, `2`). The new stream started counting from batch 0 again. The output saw that batches 0, 1 and 2 were already in its log and skipped them.

This only worked because the batch numbers happened to line up. Don't rely on it. On Databricks, Auto Loader writes to a **Delta** table, and a new checkpoint there means a new stream that loads every file again ⚠️ VERIFY. Common mistake 3 is about that case.

---

## 4. Part 3: Silver, rejecting, deduplicating and enriching

[local/02_silver_clean.py](project/local/02_silver_clean.py) turns bronze into one clean row per order. It does four things, in this order.

**1. Tag each bad row with the first problem found.**

```python
is_malformed = F.col("order_ts").isNull() & F.col("_rescued_data").isNotNull()
tagged = (
    bronze.join(known_ids.withColumn("_known", F.lit(True)), "restaurant_id", "left")
    .withColumn("_reject_reason",
        F.when(is_malformed, "malformed_json")
         .when(F.col("order_id").isNull(), "missing_order_id")
         .when(F.col("total_amount") <= 0, "bad_amount")
         .when(F.col("_known").isNull(), "unknown_restaurant"))
)
```

The **left** join to the restaurant IDs is on purpose. An inner join would quietly drop the `restaurant_id = 99` rows, and you'd never know they existed. With a left join they stay, `_known` is null, and they're tagged.

**2. Split them.** Rows with a reason go to `lake/silver/orders_quarantine`. The rest carry on. A bad row is **never thrown away silently**: someone can look at the quarantine table and fix the source.

**3. Keep one row per `order_id`.**

```python
latest_first = Window.partitionBy("order_id").orderBy(F.col("_ingested_at").desc(), F.col("_source_file").desc())
deduped = good.withColumn("_rn", F.row_number().over(latest_first)).where("_rn = 1").drop("_rn")
```

`row_number()` over a window numbers the copies of each order. Keeping `_rn = 1` keeps the latest copy.

**4. Join the restaurants and promote the tip.** An inner join adds `restaurant_name`, `cuisine` and `city`. It drops nothing here, because the unknown restaurants are already in quarantine. Then `tip_amount` comes out of `_rescued_data`:

```python
F.coalesce(F.get_json_object("_rescued_data", "$.tip_amount").cast("int"), F.lit(0)).alias("tip_amount")
```

Silver is written partitioned by `order_date`. The real result:

```
bronze rows:      3039
good before dedup: 3015
silver rows:      3000  (one per order_id: 3000)
quarantined rows: 24
  bad_amount: 9
  malformed_json: 3
  missing_order_id: 6
  unknown_restaurant: 6
tips by day (tip_amount came from _rescued_data):
  2026-03-01: 0
  2026-03-02: 0
  2026-03-03: 17990
```

Every number matches the prediction in Part 1: 24 quarantined, which is 3 per problem type per day; 3,015 good; 3,000 in silver; and `one per order_id: 3000` proves the dedup worked. Tips are only on day 3, the day the field appeared.

> **Why "first problem found"?** A row could have two problems: say a missing `order_id` *and* a bad amount. Each row gets exactly one reason, so the counts add up to 24 and not more. The order of the `when` clauses decides which reason wins, so put the most basic check (could we even parse it?) first.

This script rebuilds silver from all of bronze every time (a **full refresh**, `mode("overwrite")`). That's fine for 3,039 rows. With Delta tables (Chapter 7) you'd `MERGE` only the new rows instead.

### The Databricks version

In the Lakeflow pipeline ([databricks/03_lakeflow_pipeline.py](project/databricks/03_lakeflow_pipeline.py), lesson 15), the reject rules become **expectations** ⚠️ not run:

```python
@dp.table(comment="Clean, de-duplicated orders with restaurant details.")
@dp.expect_or_drop("valid_order_id", "order_id IS NOT NULL")
@dp.expect_or_drop("positive_amount", "total_amount > 0")
@dp.expect_or_drop("parsed_ok", "order_ts IS NOT NULL")
@dp.expect("known_status", "status IN ('DELIVERED', 'CANCELLED', 'OUT_FOR_DELIVERY')")
def silver_orders():
    ...
```

| Local script | Lakeflow pipeline |
|---|---|
| `_reject_reason` + a quarantine table | `@dp.expect_or_drop` drops the row and **counts** it in the pipeline's metrics and event log |
| You write the counting code | The pipeline UI shows pass/fail counts for each rule |
| Bad rows are kept, so you can inspect them | Dropped rows are gone; only the count is kept. To keep them, add your own quarantine table with the opposite condition |
| `row_number()` over all of bronze | `dropDuplicatesWithinWatermark(["order_id"])` on the stream, keeping the **first** copy (the dupes here are exact copies, so the result is the same) |
| Left join, so unknown restaurants are tagged | Inner join, so they're dropped **without** a count (Exercise C3 fixes this) |

The silver table should still have **3,000** rows. ⚠️ VERIFY the per-rule drop counts when you run it, because they may not be 6 / 9 / 3 like the local quarantine. The expectations are checked on the rows the function *returns*, which is after deduplication. All the rows with a null `order_id` have the same dedup key, so most of them may be removed as "duplicates" before `valid_order_id` ever sees them. The final table is right either way; only the counts move. Spotting that difference is exactly the kind of thing you run a pipeline to learn.

### Try it
In `02_silver_clean.py`, swap the order of the `missing_order_id` and `malformed_json` checks. Predict how the four quarantine counts change, then run `python3 local/02_silver_clean.py`. (Hint: what is `order_id` on a line that couldn't be parsed?)

---

## 5. Part 4: Gold, answering business questions

[local/03_gold_aggregates.py](project/local/03_gold_aggregates.py) reads silver and keeps only `status = 'DELIVERED'`. A cancelled order isn't revenue. Then it builds three tables.

**`daily_city_revenue`**: orders, revenue (₹) and average order value per day and city.

| order_date | Bangalore | Chennai | Hyderabad | Mumbai | Day total |
|---|---|---|---|---|---|
| 2026-03-01 | 362 / 117,813 / 325.5 | 113 / 24,193 / 214.1 | 188 / 111,681 / 594.0 | 218 / 134,402 / 616.5 | 881 |
| 2026-03-02 | 341 / 120,711 / 354.0 | 126 / 26,234 / 208.2 | 181 / 104,713 / 578.5 | 223 / 138,154 / 619.5 | 871 |
| 2026-03-03 | 339 / 116,020 / 342.2 | 112 / 24,144 / 215.6 | 197 / 111,967 / 568.4 | 233 / 145,694 / 625.3 | 881 |

(Each cell is orders / revenue / average. The real output prints one row per day and city.)

**`restaurant_leaderboard`**: delivered revenue per restaurant, ranked with `dense_rank()`.

| rank | restaurant_name | city | orders | revenue |
|---|---|---|---|---|
| 1 | Biryani Junction | Hyderabad | 566 | 328,361 |
| 2 | Slice Street | Mumbai | 448 | 323,968 |
| 3 | Punjab Dhaba | Bangalore | 390 | 195,488 |
| 4 | Udupi Upahar | Bangalore | 652 | 159,056 |
| 5 | Green Bowl | Mumbai | 226 | 94,282 |
| 6 | Chennai Tiffins | Chennai | 351 | 74,571 |

**`payment_mix`**: share of delivered orders by payment method.

| payment_method | count | pct |
|---|---|---|
| UPI | 1,557 | 59.1 |
| CARD | 667 | 25.3 |
| CASH | 409 | 15.5 |

**Check the gold tables against each other.** They're built separately, so they must agree:

- Day totals: 881 + 871 + 881 = **2,633** delivered orders.
- Leaderboard orders: 566 + 448 + 390 + 652 + 226 + 351 = **2,633**. ✓
- Payment mix: 1,557 + 667 + 409 = **2,633**. ✓
- Revenue: the 12 city-day cells and the 6 restaurants both add up to **₹1,175,726**. ✓
- 2,633 of 3,000 silver orders is 87.8% delivered. The generator gives `DELIVERED` a weight of 88%, so that's believable.
- The percentages add to 99.9, not 100. Each one is rounded to 1 decimal place, so that's expected and not a bug.

Two things the data tells you. Udupi Upahar has the **most orders** (652) but is 4th on revenue, because its average basket is small. And Chennai is the smallest city on both orders and revenue. A leaderboard ranked by orders would tell a very different story from one ranked by revenue, so always ask which one the business means.

### The Databricks version

The pipeline's `gold_daily_city_revenue` is a **materialized view** with the same `WHERE status = 'DELIVERED'` and `GROUP BY order_date, city`. When you run the pipeline, its 12 rows should match the first table above exactly. Lesson 16 shows how to put it on an **AI/BI dashboard** and query it from a **SQL warehouse**.

### Try it
Add a fourth gold table, `tips_by_city`, for day 3 only: total tips and average tip per delivered order in each city. Check that its total is **less than** 17,990, because that figure includes tips on cancelled orders.

---

## 6. Part 5: Set up Unity Catalog on Databricks

From here on you're on Databricks Free Edition. Everything is ⚠️ **not run yet**: the files were written from the docs (checked 2026-12-13). Run them, and fix what breaks.

[databricks/00_unity_catalog_setup.sql](project/databricks/00_unity_catalog_setup.sql) creates the three-level namespace from lesson 10:

```
foodrun_dev                    catalog: one per environment (dev / prod)
├── raw                        schema for files
│   ├── landing    (volume)    where the order files are uploaded
│   ├── checkpoints (volume)   Auto Loader's checkpoint and schema
│   └── reference  (volume)    restaurants.csv
├── bronze                     schema: bronze.orders, bronze.orders_copy
├── silver
└── gold
```

It ends by granting `USE CATALOG`, `USE SCHEMA` and `SELECT` on `gold` only to an `analysts` group (lesson 12). Analysts can read the business tables but not raw orders, which carry customer IDs. The group must already exist in your account.

Steps:

1. Run `00_unity_catalog_setup.sql` in the SQL editor or a notebook.
2. On your laptop, run `python3 generate_orders.py --batch 1`.
3. Upload day 1's two files to `/Volumes/foodrun_dev/raw/landing/orders/` and `data/reference/restaurants.csv` to `/Volumes/foodrun_dev/raw/reference/`.
4. Run `01_autoloader_bronze.py`. Check that bronze has 1,013 rows.
5. Generate and upload batches 2 and 3, then run the notebook again. Check that it has 3,039 rows and that day 3's rows are rescued.
6. Run `02_copy_into.sql` twice.

⚠️ VERIFY on your first run: Free Edition may not let you create a new catalog, or a group. If it doesn't, use the catalog it gives you (often `workspace`), set the notebook's `catalog` widget to it, and skip the `GRANT` lines.

---

## 7. Part 6: The pipeline, the job and the bundle

**The pipeline.** In **Jobs & Pipelines → Create → ETL pipeline**, add `03_lakeflow_pipeline.py` as the source. Set the configuration keys `landing_path` and `restaurants_path`, then press **Start**. (If you deploy with the bundle instead, `resources/foodrun.yml` sets both keys for you under `configuration:`.) You get a graph of four datasets:

```
bronze_orders ──► silver_orders ──► gold_daily_city_revenue
                       ▲
restaurants ───────────┘
```

Open `silver_orders` to see the pass and fail counts for each expectation (lesson 15). The pipeline manages bronze's checkpoint and schema location itself, so there are no paths for them in the code.

**The job.** [databricks/resources/foodrun.yml](project/databricks/resources/foodrun.yml) defines a daily job with two tasks (lesson 14):

```yaml
schedule:
  quartz_cron_expression: "0 0 6 * * ?"     # 06:00 every day
  timezone_id: Asia/Kolkata
tasks:
  - task_key: bronze_autoloader              # the notebook from Part 5
    max_retries: 2
    min_retry_interval_millis: 60000
  - task_key: refresh_pipeline
    depends_on: [{task_key: bronze_autoloader}]
    pipeline_task:
      pipeline_id: ${resources.pipelines.foodrun_pipeline.id}
```

Retries are safe because the bronze step is idempotent: step 2 of Part 2 showed that re-running it adds 0 rows. `${resources.pipelines.foodrun_pipeline.id}` lets the job point at a pipeline that the same bundle creates, so you never paste an ID by hand.

(This is a simplified view of the file. Open the file for the full version.)

**The bundle.** [databricks/databricks.yml](project/databricks/databricks.yml) ties it together with two targets (lesson 16):

| Target | `mode` | `catalog` variable |
|---|---|---|
| `dev` (default) | `development`: names get a `[dev yourname]` prefix and schedules are paused | `foodrun_dev` |
| `prod` | `production` | `foodrun_prod` |

```bash
databricks bundle validate              # check the YAML
databricks bundle deploy -t dev         # create or update the job + pipeline
databricks bundle run -t dev foodrun_daily
databricks bundle destroy -t dev        # delete what deploy created (asks first)
```

Change `YOUR-WORKSPACE` in `databricks.yml` to your workspace URL first. The same files deploy to `prod` with `-t prod`. That's the whole point of a bundle: the job, the pipeline and the code are in Git and go to each environment the same way.

When you have run Parts 5–6, write down what really happened next to each ⚠️ note in [project/README.md](project/README.md), the same way the local results are recorded.

---

## 8. What you just did, in one table

| Step | Idea | Lesson | Where you'll see it again |
|---|---|---|---|
| Predict the counts first | Planted problems give you a known right answer | 06 | Data quality tests (Ch 20) |
| Load only new files | Checkpoints make ingestion idempotent and safe to retry | 07, 08 | Streaming (Ch 14), Kafka offsets (Ch 13) |
| `_rescued_data` | Never fail or lose data because of a new field | 08 | Schema evolution in Delta (Ch 7) |
| `_source_file`, `_ingested_at` | Every row can be traced back to its file | 06 | Lineage and debugging (Ch 20, 23) |
| Quarantine with a reason | Bad rows are counted and kept, never silently dropped | 15 | Data contracts and DQ (Ch 20) |
| Dedup with `row_number()` | One row per business key | 15 | Window functions (Ch 9), CDC (Ch 14) |
| Gold = delivered only | Business rules live in gold, not bronze | 15, 16 | dbt marts (Ch 17) |
| Cross-check the gold tables | Independent totals must agree | 16 | Reconciliation in production (Ch 23) |
| Catalog / schema / volume + grants | One place for data and who can read it | 10–12 | Governance (Ch 20) |
| Expectations | Data-quality rules that the platform counts for you | 15 | Great Expectations, dbt tests (Ch 17, 20) |
| Job with retries + dependencies | A DAG that runs every morning | 14 | Airflow (Ch 16) |
| Bundle with dev / prod targets | Pipelines as code, deployed the same way everywhere | 16 | CI/CD (Ch 19) |

> **Interview tip:** "Walk me through a pipeline you built" is one of the most common data engineering questions. This project gives you a complete answer: files land → Auto Loader to bronze with a rescued-data column → silver with expectations, dedup and a quarantine → gold aggregates → a scheduled job deployed with a bundle. Have the numbers ready too: 3,039 in, 24 quarantined, 15 duplicates removed, 3,000 clean, 2,633 delivered. Say *how you knew* the output was right, and you'll stand out from most candidates.

---

<details>
<summary><b>Go deeper: stretch goals</b></summary>

1. **Make silver incremental.** Instead of rebuilding silver from all of bronze, process only rows with `_ingested_at` later than the last run. What goes wrong with the dedup if a duplicate arrives on a *later* day? (Delta's `MERGE` in Chapter 7 solves this properly.)
2. **A day-4 file with a renamed column.** Change the generator so batch 4 sends `amount` instead of `total_amount`. What do bronze and silver do? Which reject rule catches it? Is that the rule you'd *want* to catch it?
3. **Promote `tip_amount` in bronze.** Switch the Databricks notebook to `schemaEvolutionMode = addNewColumns`. Run it on day 3. Read lesson 08 first to predict what happens on the first run, and why a retry fixes it.
4. **Quarantine in the pipeline.** Add a `silver_orders_quarantine` table to the Lakeflow pipeline that keeps the rows `silver_orders` drops, with a `reason` column. Compare its counts with the local quarantine.
5. **A dashboard.** Build an AI/BI dashboard on `gold_daily_city_revenue` with a revenue-by-city bar chart and a date filter (lesson 16). Then ask Genie "Which city had the highest average order on 3 March?" and check its SQL.
6. **Row-level security.** Add a row filter to silver so a user in a `bangalore_ops` group sees only Bangalore orders (lesson 12).
7. **Alert on quarantine.** Add a third job task that fails, and sends the failure email, if more than 1% of a day's rows were quarantined. Use `run_if: ALL_DONE` so it runs even when the pipeline fails (lesson 14).

</details>

---

## Common mistakes

1. **Overwriting a real column with a rescued one.** If Auto Loader sees day 3's files when it first infers the schema, `tip_amount` becomes a real column and `_rescued_data` holds nothing for it. Code that always does `withColumn("tip_amount", get_json_object("_rescued_data", ...))` then **replaces every real tip with 0**, with no error. The pipeline file avoids this by checking `"tip_amount" in orders.columns` and using `coalesce(real column, rescued value, 0)`. Whenever you read from `_rescued_data`, ask: "what if this field was already a column?"
2. **Using an inner join to look things up.** An inner join silently drops rows with no match. Locally, the unknown restaurants were tagged because the lookup was a **left** join. In the pipeline, the inner join drops them with no count anywhere (Exercise C3).
3. **Deleting the checkpoint but not the table.** For Auto Loader writing to a Delta table, the checkpoint is the record of which files were loaded. Delete it, keep the table, and the next run treats every file as new, so bronze gets each row twice ⚠️ VERIFY. Delete both, or neither. `run_local.sh` step 0 deletes both. (Locally, the Parquet folder's own `_spark_metadata` log happened to stop this; section 3's Try it shows why that was luck.)
4. **Counting all orders in revenue.** Gold must filter `status = 'DELIVERED'`. Without it, day 1's Bangalore revenue includes cancelled orders and won't match finance's numbers.
5. **Not predicting the answer.** "It ran without errors" isn't the same as "it's right". The pipeline would still run if the dedup were broken; only the `one per order_id: 3000` check would catch it.
6. **Mixing up the two dedup rules.** The local script keeps the **latest** copy and the pipeline keeps the **first**. Here the copies are identical, so it doesn't matter. In real data, a resent order may have a *changed* status, and then it matters a lot. Decide which copy wins and write it down.
7. **Hard-coding the catalog name.** `foodrun_dev` is in the SQL file, a widget default and the bundle variable. On Free Edition you may have to use `workspace`. Pass the catalog as a parameter everywhere, so dev and prod are one setting apart.
8. **Trusting expectation counts as row counts.** Expectations run on the rows a dataset *returns*. Anything removed earlier in the function, by a dedup or a join, never reaches them and isn't counted.

---

## Interview questions

1. **Why keep a bronze layer at all? Why not clean the data as you load it?**
   Bronze is your copy of exactly what arrived. If the silver logic has a bug, or the business changes a rule, you rebuild silver from bronze without asking the source to resend months of data. Cleaning on load throws away the evidence.

2. **How does your ingestion avoid loading the same file twice?**
   A checkpoint records which files have been processed. Auto Loader and COPY INTO both keep this state, so re-running the job, or a retry after a failure, loads only new files. In the local run, the second bronze run added 0 rows.

3. **The source added a new field without telling you. What happens in your pipeline?**
   Auto Loader in `rescue` mode doesn't fail and doesn't change the table schema. The new field goes into `_rescued_data`. Silver then promotes it to a real column, with a default for older rows. In this project, `tip_amount` appeared on day 3, and day-1 and day-2 orders got 0.

4. **What do you do with bad rows?**
   Never drop them silently. Either keep them in a quarantine table with a reason, or drop them with an expectation so the count is recorded. Then alert when the bad-row rate goes above a threshold. Here, 24 of 3,039 rows (0.8%) were quarantined, each with exactly one reason.

5. **How do you remove duplicates in a batch pipeline, and in a streaming one?**
   Batch: `row_number()` over a window partitioned by the business key, keeping row 1, ordered by whichever copy should win. Streaming: `dropDuplicatesWithinWatermark`, which keeps state for a bounded time, set by a watermark, so state doesn't grow forever. The trade-off is that a duplicate arriving after the watermark is no longer caught.

6. **How do you know your pipeline's output is correct?**
   Plant known problems, or know the source's counts, and predict the output. Then check that the counts reconcile at every layer (3,039 → 3,015 → 3,000 → 2,633) and that independently built gold tables agree on the totals.

7. **Expectations vs a quarantine table: when would you use each?**
   Expectations are quick to write and the platform counts and displays them, but `expect_or_drop` doesn't keep the dropped rows. A quarantine table keeps the rows so someone can fix the source. Many teams use both: expectations for the metrics, and a quarantine table for rows worth investigating.

8. **How would you take this from dev to prod?**
   Put the code, the job and the pipeline in a bundle with `dev` and `prod` targets. Pass the catalog as a variable. Have CI run `bundle validate` and deploy to `prod` only from the main branch. Grant analysts `SELECT` on `gold` only.

---

## Try it yourself (answers in [19-solutions.md](19-solutions.md#17-mini-project-foodrun-lakehouse))

1. Without running anything, how many rows would bronze, quarantine and silver have after **5** batches? How many of the quarantined rows would be `missing_order_id`?
2. Change `generate_orders.py` so each batch has 10 duplicates instead of 5. Which of these numbers change: bronze, good before dedup, silver, quarantine?
3. Run `run_local.sh`, then run `python3 local/01_bronze_ingest.py` once more without generating anything. What does it print for `added`, and why?
4. Write the SQL for `restaurant_leaderboard` against a silver table `foodrun_dev.silver.orders`, using `DENSE_RANK()`. Then explain how `RANK()` would differ if two restaurants had the same revenue.
5. The pipeline's `silver_orders` has 3,000 rows, but the `valid_order_id` expectation shows only 1 failed row, not 6. Give a likely reason. (Hint: section 4, "The Databricks version".)

---

**Next:** [18-exercises.md](18-exercises.md)

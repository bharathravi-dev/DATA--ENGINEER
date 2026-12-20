# Project: FoodRun mini lakehouse (bronze → silver → gold)

> The hands-on project for [Chapter 6: Databricks Platform](../README.md). The walkthrough is lesson [17-mini-project-foodrun-lakehouse.md](../17-mini-project-foodrun-lakehouse.md).

FoodRun is a **made-up** food-delivery app. Every day its order service drops JSON files into a landing folder. Some lines are broken, some orders appear twice, and on day 3 the app starts sending a **new field** (`tip_amount`) that nobody told the data team about.

You build the standard three-layer pipeline twice:

| | Local version (`local/`) | Databricks version (`databricks/`) |
|---|---|---|
| Runs on | Your laptop: PySpark 4 + Java 17 | Databricks Free Edition (serverless) |
| Picks up new files | Spark Structured Streaming + checkpoint | **Auto Loader** (`cloudFiles`) or **COPY INTO** |
| Unknown fields | `_rescued_data`, built by hand | `_rescued_data`, built in |
| Table format | Parquet folders | Delta tables in **Unity Catalog** |
| Data-quality rules | `CASE WHEN` tags and a quarantine table | Lakeflow **expectations** (`@dp.expect_or_drop`) |
| Scheduling | `run_local.sh` | A **job** deployed with a **bundle** (`databricks.yml`) |
| Status | ✅ **Run** on 2026-12-13; output in [results/run_output.txt](results/run_output.txt) | ⚠️ **Not run yet.** Written from the docs (checked 2026-12-13). Run it on Free Edition and fix what breaks |

The local version exists so you can see every step really happen, for free and offline. The Databricks version shows how much of that code the platform writes for you.

---

## Folder layout

```
project/
├── generate_orders.py            # makes one day of FoodRun order files (with planted problems)
├── run_local.sh                  # runs the whole local pipeline, saves results/run_output.txt
├── data/
│   ├── reference/restaurants.csv # the 6 restaurants
│   └── landing/orders/           # (generated, git-ignored) the "incoming" JSON files
├── local/
│   ├── common.py                 # paths + a small local SparkSession
│   ├── 01_bronze_ingest.py       # new files → bronze (stand-in for Auto Loader)
│   ├── 02_silver_clean.py        # reject bad rows, dedupe, join restaurants → silver + quarantine
│   └── 03_gold_aggregates.py     # delivered orders → 3 business tables
├── lake/                         # (generated, git-ignored) bronze/, silver/, gold/, _checkpoints/
├── results/run_output.txt        # the real output of ./run_local.sh
├── labs/lab_23_lakebase_local.py # lesson 23: Lakebase ideas on a local Postgres (needs psql, no Spark)
├── results/labs/                 # the real output of each lab
└── databricks/                   # ⚠️ not run yet
    ├── 00_unity_catalog_setup.sql   # catalog, schemas, volumes, grants      (lessons 10–12)
    ├── 01_autoloader_bronze.py      # Auto Loader → bronze Delta table        (lesson 08)
    ├── 02_copy_into.sql             # the SQL-only way to load new files      (lesson 07)
    ├── 03_lakeflow_pipeline.py      # bronze → silver → gold with expectations (lesson 15)
    ├── databricks.yml               # the bundle                              (lesson 16)
    └── resources/foodrun.yml        # the pipeline + a 2-task daily job       (lessons 14, 16)
```

---

## Quick start (local)

You need **Python 3.9+**, **PySpark 4** (`pip install pyspark`) and **Java 17** (Spark 4 does not run on Java 11).

```bash
cd chapters/chapter-06-databricks-platform/project
./run_local.sh            # about 30 seconds
```

`run_local.sh` sets `JAVA_HOME` to Homebrew's `openjdk@17` if you have not set it. On Linux or Windows, set `JAVA_HOME` to your Java 17 first.

What the script does:

| Step | What happens | What it proves |
|---|---|---|
| 0 | Delete `data/landing/` and `lake/` | Start clean |
| 1 | Generate batch 1 (2026-03-01), run bronze | 1,013 rows land in bronze |
| 2 | Run bronze **again**, no new files | `added=0`: the checkpoint remembers which files are done |
| 3 | Generate batches 2 and 3, run bronze | Only the 4 new files are read (+2,026 rows); batch 3's new `tip_amount` field goes to `_rescued_data` instead of breaking the load |
| 4 | Silver | 24 bad rows go to quarantine, 15 duplicates are removed, 3,000 clean orders remain |
| 5 | Gold | Revenue by day and city, a restaurant leaderboard, payment mix |

### The planted problems (per daily batch)

`generate_orders.py --batch N` writes 1,000 good orders plus these, split over two files (`_part1.json` 506 lines, `_part2.json` 507 lines):

| Problem | How many | Where it ends up |
|---|---|---|
| Duplicate order (same `order_id` sent twice) | 5 | Removed in silver |
| Bad amount (`0`, `-50` or `-120`) | 3 | Quarantine: `bad_amount` |
| Missing `order_id` | 2 | Quarantine: `missing_order_id` |
| Unknown restaurant (`restaurant_id = 99`) | 2 | Quarantine: `unknown_restaurant` |
| Broken line (JSON cut off after 40 characters) | 1 | Quarantine: `malformed_json` |
| New field `tip_amount` (batch 3 and later) | every row | Bronze `_rescued_data`, then a real column in silver |

Over 3 batches that is 3 × 1,013 = **3,039** bronze rows.

### Expected output (from the real run)

```
bronze rows: before=1013  added=2026  now=3039
  orders_2026-03-03_part1.json: rows=506  rescued=506
  example: order_id=120000  _rescued_data={"tip_amount":"20"}

silver rows:      3000  (one per order_id: 3000)
quarantined rows: 24
  bad_amount: 9
  malformed_json: 3
  missing_order_id: 6
  unknown_restaurant: 6
```

Check the arithmetic: 3 batches × (3 bad amounts + 2 missing ids + 2 unknown restaurants + 1 broken line) = 3 × 8 = **24** quarantined. 3,039 − 24 = **3,015** good rows, and 3 × 5 = 15 duplicates removed leaves **3,000**. Each row gets only the **first** problem found, checked in this order: `malformed_json`, `missing_order_id`, `bad_amount`, `unknown_restaurant`. Lesson 17 walks through it.

The full output, including all three gold tables, is in [results/run_output.txt](results/run_output.txt).

---

## Quick start (Databricks Free Edition) ⚠️ not run yet

1. Sign up for **Databricks Free Edition** (lesson 01). It is serverless only, Python and SQL only, with a daily usage limit.
2. On your laptop, make the files: `python3 generate_orders.py --batch 1` (then `--batch 2`, `--batch 3` later).
3. **Workspace → Import** the four files in `databricks/` (or connect this repo as a **Git folder**, lesson 05).
4. Run `00_unity_catalog_setup.sql`. Upload batch 1's two files to the volume `/Volumes/foodrun_dev/raw/landing/orders/` and `restaurants.csv` to `/Volumes/foodrun_dev/raw/reference/`.
5. Run `01_autoloader_bronze.py`. Upload batches 2 and 3, run it again, and compare the counts with the local run above.
6. Try `02_copy_into.sql`: run the COPY INTO twice and see that the second run loads nothing.
7. Create a pipeline from `03_lakeflow_pipeline.py` (lesson 15) and look at the expectation counts in the pipeline UI.
8. Optional: install the Databricks CLI and deploy everything with `databricks bundle deploy -t dev` (lesson 16).

⚠️ VERIFY on your first run: Free Edition may not let you create a new catalog. If so, use the catalog it gives you (often `workspace`) and change `foodrun_dev` in the files, or pass it as the `catalog` widget or bundle variable.

When you have run it, replace the ⚠️ notes in this README and in the lessons with what really happened.

---

## Local ↔ Databricks: the same idea, two ways

| Idea | Local code | Databricks code |
|---|---|---|
| Only read new files | `readStream.format("text")` + `checkpointLocation` | `readStream.format("cloudFiles")` + `checkpointLocation` |
| Read everything new, then stop | `trigger(availableNow=True)` | `trigger(availableNow=True)` |
| Keep unknown fields | `map_filter(from_json(value,'map<string,string>'), ...)` | `cloudFiles.schemaEvolutionMode = rescue` |
| Where the file came from | `_metadata.file_name` | `_metadata.file_name` |
| Write the table | `.format("parquet").start(path)` | `.toTable("foodrun_dev.bronze.orders")` |
| Drop bad rows | `CASE WHEN ... reject_reason` + filter | `@dp.expect_or_drop("positive_amount", "total_amount > 0")` |
| Remove duplicates | `row_number() OVER (PARTITION BY order_id ...)` | the same, or `dropDuplicatesWithinWatermark` in a pipeline |
| File paths | `data/landing/orders/` | `/Volumes/foodrun_dev/raw/landing/orders/` |
| Run daily | `./run_local.sh` | A job in `resources/foodrun.yml` with a cron schedule |

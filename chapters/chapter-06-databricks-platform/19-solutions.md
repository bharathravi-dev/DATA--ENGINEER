# 19: Solutions

> ⚠️ Try first, then compare. Design questions have several good answers. What matters is that your numbers add up and you can explain your choice.
> The numbers here were computed with local PySpark 4.0.5 on the FoodRun project files and checked again with plain Python (2026-12-13). Answers that need a real workspace (grants, jobs, pipelines, warehouses, Genie) were worked out on paper from the docs. Anything the docs did not confirm is marked ⚠️ VERIFY: check it on your own workspace.

**Contents:** [Setup](#setup) · [Try-it-yourself solutions (files 01–17, 23)](#try-it-yourself-solutions) · [Exercise solutions](#exercise-solutions)

---

## Setup

```bash
cd project                                   # this chapter's project folder
export JAVA_HOME=/opt/homebrew/opt/openjdk@17 PYSPARK_PYTHON=python3   # Spark needs Java 17
./run_local.sh                               # makes the 6 landing files, runs bronze → silver → gold
cat results/run_output.txt                   # the numbers used below
```

The key numbers from `run_output.txt`, used again and again below:

| Layer | Rows | Notes |
|---|---|---|
| Landing files | 6 files, 3,039 lines | 506 or 507 lines each, ~84 KB (days 1–2) and ~92 KB (day 3) |
| Bronze | 3,039 | everything, including the bad lines |
| Quarantine | 24 | bad_amount 9, malformed_json 3, missing_order_id 6, unknown_restaurant 6 |
| Good before dedup | 3,015 | 3,039 − 24 |
| Silver | 3,000 | 15 duplicates removed |
| Gold `daily_city_revenue` | 12 | 3 days × 4 cities, delivered orders only |

---

# Try-it-yourself solutions

## 01 What is Databricks?

All three steps are hands-on. There's nothing to check except that you can find **Workspace**, **Catalog**, **Jobs & Pipelines** and **SQL Editor** in the sidebar. If a name is different on your screen, write the new name in your notes. Menus get renamed more often than the ideas behind them change.

---

## 02 The workspace and notebooks

**3. `show()` vs `display()`:** `spark.range(5).show()` prints a plain-text table, the same as on your laptop. `display(...)` gives an interactive table that you can sort, download, or turn into a chart. `display` only exists in Databricks notebooks, so scripts that also run locally should use `show()`.

**4. `current_catalog()`:** On Free Edition you'll probably see `workspace` ⚠️ VERIFY. Write it down: if you can't create `foodrun_dev` in lesson 10, you'll use this name instead.

**5. Exported source file:** The first line is `# Databricks notebook source`. Each cell boundary is a line `# COMMAND ----------`. A `%sql` cell turns into lines that start with `# MAGIC %sql`. This is why a notebook in Git is just a normal `.py` file that's easy to diff.

---

## 03 Clusters and compute

**1–2.** Hands-on. On Free Edition you can't choose a node type, a worker count, or a runtime version. Serverless picks them for you.

**3. `spark.sql.shuffle.partitions`:** Spark's default is `200`, and that's what you'll see on a classic cluster. Serverless may show a different value or manage it for you ⚠️ VERIFY. The project sets `4` locally because 200 partitions for 3,000 rows would make 200 tiny tasks.

**4.** See [B1](#b-compute--ingestion).

---

## 04 DBFS, dbutils and volumes

**1–4.** Hands-on. For batch 1, `dbutils.fs.ls` should show two files of about **83,581** and **83,879** bytes (~84 KB each). The first line of part1 is order `100655`: restaurant 4, UPI, ₹745, delivered.

**5. `dbutils.fs.ls("dbfs:/FileStore")`:** On Free Edition this most likely fails with a permission or "disabled" error, because the public DBFS root is turned off there ⚠️ VERIFY the exact message. That's the point of the lesson: use `/Volumes/<catalog>/<schema>/<volume>/...` paths, which Unity Catalog governs.

---

## 05 Git folders

All hands-on. In step 4 the file on GitHub starts with `# Databricks notebook source`, the same marker you saw in lesson 02. If Git folders aren't offered on Free Edition ⚠️ VERIFY, export the notebook as a source file and commit it from your laptop. You'll learn the same lesson.

---

## 06 Reading files: CSV, JSON and Parquet

All three run locally on batch 1 (two files, 1,013 lines).

**1. Read modes:**

| Mode | Result on batch 1 |
|---|---|
| `PERMISSIVE` (default) | 1,013 rows; 1 has a non-null `_corrupt_record` |
| `DROPMALFORMED` | 1,012 rows (the broken line is gone, with no count) |
| `FAILFAST` | the job fails with `[MALFORMED_RECORD_IN_PARSING.WITHOUT_SUGGESTION]` |

`DROPMALFORMED` is the dangerous one: rows disappear and nothing tells you how many.

**2. CSV without `header`:** The columns are named `_c0`, `_c1`, `_c2`, `_c3`. There are **7 rows**, because the header line `restaurant_id,restaurant_name,cuisine,city` is now read as data. Every column is a string, because "restaurant_id" isn't a number, so `restaurant_id` can't be inferred as an int.

**3. Parquet round trip:** The schema is the same: `order_id`, `restaurant_id`, `customer_id` and `total_amount` stay `bigint`, and `order_ts` stays `string`. Parquet stores the types in the file, so nothing is guessed on the way back. Note that `order_ts` was **already** a string, because JSON has no timestamp type. Parquet keeps the types you give it but won't fix them for you.

---

## 07 COPY INTO

⚠️ Not run on a workspace yet. These are the expected results; write down what you actually see.

**1.** Batch 1 is two files with 1,013 lines. Expect about **1,013 rows**. Whether the one broken line loads as a mostly-null row or is skipped depends on how `COPY INTO` parses JSON ⚠️ VERIFY (this is the chapter's open point).

**2.** **0 rows** inserted. `COPY INTO` remembers which files it has already loaded, so running it again is safe. That's what "idempotent" means.

**3.** With `'mergeSchema' = 'true'` in `COPY_OPTIONS`, `tip_amount` is added to the table when the day 3 files arrive. Rows from days 1 and 2 have `NULL` in it.

**4.** Each batch has 2 lines with no `order_id`, so after 3 batches expect **6**, plus 3 more if the broken lines load as null rows ⚠️ VERIFY. If you see 9, the broken lines are in the table. Silver has to reject them either way.

**5.** One version per `COPY INTO` that wrote data. Whether a run that inserts 0 rows still writes a version ⚠️ VERIFY. Chapter 7 explains versions and time travel.

---

## 08 Auto Loader

**1. Run bronze again:** `added=0`. The checkpoint lists all six files as done, so there's nothing new to read.

**2. Delete only `lake/_checkpoints`:** Most people predict 6,078 (every file loaded twice). The real local result is **`before=3039 added=0 now=3039`**. The Parquet output folder has its own log, `_spark_metadata/`, and it skipped batch numbers 0, 1 and 2 because it had already written them. [Lesson 17, section 3](17-mini-project-foodrun-lakehouse.md#3-part-2-bronze-loading-only-new-files) explains this. On Databricks, bronze is a **Delta** table, and a new checkpoint means a new stream that reloads every file, so you'd get duplicates ⚠️ VERIFY. Never delete the checkpoint without the table, or the table without the checkpoint.

**3. `maxFilesPerTrigger = 1`:** Each micro-batch reads one file. In a fresh `./run_local.sh`, the first bronze run (batch 1 only) makes **2** micro-batches (507 and 506 rows). Step 3 then makes **4** micro-batches, one per new file (506, 507, 507, 506 rows): `added=2026`, `now=3039`. Run locally, verified.

---

## 09 JDBC sources

**1.** Look for an integer key that grows steadily with few gaps, such as a `SERIAL` or `IDENTITY` id (`order_id` in the Chapter 3 FoodRun tables). Don't use a column like `city_id` with 4 values or `status`: most rows would land in one partition. Check how even it is with `SELECT min(id), max(id), count(*)` and a histogram, for example `GROUP BY id / 1000`.

**2.** `SELECT * FROM orders WHERE updated_at > :last_watermark`, then save the new `max(updated_at)` for the next run. A row **deleted** yesterday is never returned, because it no longer exists, so your copy keeps it forever. Fixes: the source uses soft deletes (an `is_deleted` flag that updates `updated_at`), or you use change data capture (Chapter 14), or you run a full reload now and then to compare.

**3.** `numPartitions = 100` opens up to 100 connections to the source database at once. A production OLTP database might allow 100–200 connections in total, so you could block the real app. Start with 4–8 and agree on a number with the database owner.

---

## 10 Unity Catalog: the namespace and volumes

**1.** On Free Edition `CREATE CATALOG` may be refused ⚠️ VERIFY. If it is, use the catalog you were given (probably `workspace`) and replace `foodrun_dev` in the project files, or better, pass it as a parameter (lesson 17, common mistake 7).

**2.** `SHOW SCHEMAS IN foodrun_dev` lists `raw`, `bronze`, `silver` and `gold` (plus `default` and `information_schema`). `SHOW VOLUMES IN foodrun_dev.raw` lists `landing`.

**3.** Yes. Expect the eight order columns, plus `_rescued_data` (from Auto Loader), `_source_file` and `_ingested_at` (added by the notebook's `select`):

```sql
SELECT column_name, data_type
FROM foodrun_dev.information_schema.columns
WHERE table_schema = 'bronze' AND table_name = 'orders'
ORDER BY ordinal_position;
```

**4.** One good answer uses environment catalogs with team schemas:

```
foodrun_dev                         foodrun_prod
├── orders_bronze / _silver / _gold ├── (same schemas)
├── payments_raw / _silver          │
└── marketing_gold                  └── ...
```

Or use **environment × domain** catalogs: `orders_dev`, `orders_prod`, `payments_dev`, `payments_prod`, `marketing_dev`, `marketing_prod`, each with `bronze/silver/gold`. Trade-off: env × domain gives each team its own catalog to own and grant on, but you have 6 catalogs and cross-team queries need longer names. Env catalogs with team schemas are simpler, but one catalog owner ends up managing every team. Whatever you choose, keep **dev and prod in different catalogs**, so a single grant can never mix them.

---

## 11 Managed vs external tables and locations

**1.** `DESCRIBE TABLE EXTENDED` shows `Type: MANAGED` and a `Location` under the metastore's (or catalog's) managed storage, a path you didn't choose.

**2.** For a managed table, `UNDROP TABLE` should bring it back within the retention window, about 7 days ⚠️ VERIFY on Free Edition. Write down what happened.

**3.** See [C4](#c-governance-pipelines--orchestration).

---

## 12 Permissions, row filters, masks and lineage

**1.** Three grants, and the last one covers future tables too:

```sql
GRANT USE CATALOG ON CATALOG foodrun_dev TO `finance`;
GRANT USE SCHEMA  ON SCHEMA  foodrun_dev.gold TO `finance`;
GRANT SELECT      ON SCHEMA  foodrun_dev.gold TO `finance`;   -- every table in gold, now and later
```

**2.** `SELECT` on a table isn't enough by itself. Check (1) `USE CATALOG` on `foodrun_dev` and (2) `USE SCHEMA` on `foodrun_dev.gold`. Without both, the table is unreachable even with `SELECT`.

**3.** Add a Chennai line to lesson 12's function:

```sql
CREATE OR REPLACE FUNCTION foodrun_dev.silver.city_filter(city STRING)
RETURN is_account_group_member('data_engineers')
    OR (city = 'Mumbai'    AND is_account_group_member('city_managers_mumbai'))
    OR (city = 'Bangalore' AND is_account_group_member('city_managers_bangalore'))
    OR (city = 'Chennai'   AND is_account_group_member('city_managers_chennai'));
```

From lesson 17's gold table, Chennai on 2026-03-01 had **113** delivered orders, so that's what the Chennai manager counts.

**4.** If system tables are on ⚠️ VERIFY on Free Edition, `system.access.table_lineage` should show `bronze.orders → silver.orders → gold.*` (source and target table names in each row). If it's empty, look at the **Lineage** tab of a table in Catalog Explorer instead.

---

## 13 Cloud integration and secrets

**1.** Treat the password as leaked. It's in Git history, so anyone who cloned the repo has it, and editing the notebook doesn't remove old commits.
1. **Rotate** the password in the database first. This is the step that actually fixes the leak.
2. Store the new one in a secret scope: `databricks secrets put-secret foodrun pg_password`.
3. Change the notebook to `dbutils.secrets.get("foodrun", "pg_password")` and commit.
4. Optionally clean the history (`git filter-repo`) and check the database logs for logins you don't recognise.

**2.**
```bash
databricks secrets create-scope foodrun_api
databricks secrets put-secret foodrun_api api_token        # prompts for the value: not in shell history
databricks secrets put-acl foodrun_api data_engineers READ
```

**3.** No. `[REDACTED]` only hides the exact value in notebook output. Anyone who can run code with that scope can still leak it: print it one character at a time, reverse it, or send it to their own server. Control **who can read the scope** (ACLs). Redaction only stops accidents.

**4.** Managed identity → **Azure**. IAM role → **AWS**. Service account → **GCP**.

---

## 14 Jobs and workflows

**1.** `run_if: ALL_DONE`. It runs once the tasks it depends on have finished, whether they succeeded or failed.

**2.** `quartz_cron_expression: "0 30 5 ? * MON-FRI"` with `timezone_id: "Asia/Kolkata"`. The fields are seconds, minutes, hours, day-of-month, month, day-of-week. Quartz needs `?` in day-of-month when you set day-of-week.

**3.**
```
┌────────────────────┐    ┌──────────────────────────────────────────────┐
│ bronze_autoloader  │───►│ has_new_rows (Condition task)                │
│ sets new_rows      │    │ {{tasks.bronze_autoloader.values.new_rows}}  │
└────────────────────┘    │   > 0                                        │
                          └──────────────┬──────────────────┬────────────┘
                                   true  │                  │ false
                                         ▼                  ▼
                              ┌──────────────────┐    (nothing runs;
                              │ refresh_pipeline │     job still succeeds)
                              └──────────────────┘
```
`refresh_pipeline` depends on `has_new_rows` with `outcome: "true"`. A Condition task needs no cluster, so the check costs nothing.

**4.** **Repair run.** It re-runs only the failed task (`refresh_pipeline`) and any tasks after it. `bronze_autoloader` succeeded, so it does **not** run again.

**5.** Auto Loader is idempotent: the checkpoint records which files are done, so a retry carries on from where it stopped and doesn't load the same files twice. `INSERT INTO gold SELECT ...` isn't idempotent. If it fails *after* writing, the retry inserts the same rows again and gold doubles. Make it idempotent first (`MERGE`, `INSERT OVERWRITE`, or a materialized view), then add retries.

---

## 15 Lakeflow Declarative Pipelines

**1.** (a) Kafka click events → **streaming table** (append-only, read incrementally). (b) "Revenue per restaurant, all time" → **materialized view** (an aggregate that can be recomputed). (c) A shared cleaning step that isn't stored → **temporary view**.

**2.** Start with **`@dp.expect`** (warn). It keeps every row and records how many break the rule, so you learn the size of the problem first. Once you know, switch to drop or fail on purpose.

**3.** With `expect_or_fail`, the first batch that contains the bad-amount rows fails the update for that flow. Nothing is written for it, and the pipeline stops with an error. You'll have to fix the data or the rule and run it again.

**4.**
```sql
SELECT timestamp, details:flow_progress.data_quality.expectations
FROM event_log('<your-pipeline-id>')
WHERE event_type = 'flow_progress'
  AND origin.flow_name = 'silver_orders'            -- ⚠️ VERIFY field name
  AND details:flow_progress.data_quality IS NOT NULL
ORDER BY timestamp DESC;
```

**5.** With **SCD Type 1**: **1 row**, holding the latest name. With **SCD Type 2**: **3 rows** for restaurant 3. Two are closed (their `__END_AT` is set) and one is current (`__END_AT` is null). Both changes get a row as long as each has a different `sequence_by` value, even on the same day.

---

## 16 Bundles, SQL warehouses and dashboards

**1.** A new entry under `targets` that sets the catalog variable. You'll usually also give it a mode and a workspace:

```yaml
targets:
  staging:
    mode: production                       # no name prefix, schedules active
    workspace:
      host: https://<your-workspace-url>
      root_path: /Workspace/Shared/.bundle/${bundle.name}/${bundle.target}
    variables:
      catalog: foodrun_staging
```
The only key you really need is `variables.catalog`. Run `databricks bundle validate -t staging` and read its warnings ⚠️ VERIFY which keys production mode insists on.

**2.** `mode: development` puts `[dev <your user name>]` in front of every resource name and deploys under your own user folder. Your job and your teammate's job are separate objects, so neither of you overwrites the other.

**3.** On deploy, the bundle makes the prod job match the YAML, so the `refresh_pipeline` task is **removed** from the prod job. The bundle owns what it deploys. Changes made by hand in the UI are overwritten on the next deploy as well.

**4.** Raise **max clusters**. The queries are small but there are many at once, which is a concurrency problem, and more clusters run more queries in parallel. A bigger size only helps when *single* queries are slow.

**5.** 389,812 is the sum of the four delivered-revenue rows for 2026-03-02 in gold (120,711 + 26,234 + 104,713 + 138,154). Genie most likely queried **silver** and summed **all statuses** (cancelled and out-for-delivery as well), or it picked a different date column. Open "Show code" and read its SQL to confirm. To fix Genie without changing data:
- Give the space the gold table, or a trusted asset or metric, instead of raw silver.
- Add an instruction: "revenue means `SUM(total_amount)` WHERE `status = 'DELIVERED'`".
- Add a sample SQL query for "revenue on a date".

---

## 17 Mini Project: FoodRun Lakehouse

### Section 2 Try it (the incoming files)

```bash
grep -c '"restaurant_id": 99' data/landing/orders/orders_2026-03-01_part1.json   # 2
grep -c '"restaurant_id": 99' data/landing/orders/orders_2026-03-01_part2.json   # 0
awk '{print length, NR}' data/landing/orders/orders_2026-03-01_part1.json | sort -n | head -1
# 40 264   → line 264 of part1, only 40 characters: the line that was cut off
```

### Section 3 Try it (delete only the checkpoint)

Locally: `added=0`. The lesson explains why (the Parquet `_spark_metadata` log). On Databricks, with a Delta table, expect every file to load again ⚠️ VERIFY.

### Section 4 Try it (swap two quarantine checks)

| Reason | Original order | `missing_order_id` checked first |
|---|---|---|
| bad_amount | 9 | 9 |
| malformed_json | 3 | **0** |
| missing_order_id | 6 | **9** |
| unknown_restaurant | 6 | 6 |
| **Total** | 24 | 24 |

Silver stays at 3,000. A line that couldn't be parsed has `order_id = NULL` (every field is null except `_corrupt_record`), so the first rule that looks at `order_id` claims it. Same rows, wrong label. Check the most basic failure (could it be parsed at all?) first.

### Section 5 Try it (`tips_by_city`)

```sql
SELECT city,
       SUM(tip_amount)                          AS total_tips,
       COUNT(*)                                 AS delivered_orders,
       ROUND(SUM(tip_amount) / COUNT(*), 2)     AS avg_tip
FROM foodrun_dev.silver.orders
WHERE status = 'DELIVERED' AND to_date(order_ts) = DATE'2026-03-03'
GROUP BY city
ORDER BY city;
```

| City | Total tips | Delivered orders | Avg tip |
|---|---|---|---|
| Bangalore | 6,070 | 339 | 17.91 |
| Chennai | 1,860 | 112 | 16.61 |
| Hyderabad | 3,880 | 197 | 19.70 |
| Mumbai | 4,080 | 233 | 17.51 |
| **Total** | **15,890** | 881 | |

15,890 < 17,990 ✓. The other 2,100 are tips on cancelled and out-for-delivery orders. The order counts match the 03-03 rows of `daily_city_revenue`.

### Final Try it yourself

**1. After 5 batches:** each batch is 1,013 lines: 1,000 orders + 5 duplicates + 2 null ids + 3 bad amounts + 2 unknown restaurants + 1 broken line. So:
- bronze = 5 × 1,013 = **5,065**
- quarantine = 5 × 8 = **40**, of which `missing_order_id` = 5 × 2 = **10**
- silver = 5 × 1,000 = **5,000** (5,065 − 40 = 5,025 good, minus 25 duplicates)

**2. 10 duplicates per batch:**

| Number | Before | After | Changes? |
|---|---|---|---|
| bronze | 3,039 | 3,054 | yes, +5 per batch |
| good before dedup | 3,015 | 3,030 | yes |
| silver | 3,000 | 3,000 | no: dedup removes them all |
| quarantine | 24 | 24 | no: duplicates aren't bad rows |

**3.** `added=0` (`micro-batches with data this run: 0`). The checkpoint already lists all six files, and no new file arrived.

**4.**
```sql
SELECT restaurant_name,
       city,
       COUNT(*)            AS delivered_orders,
       SUM(total_amount)   AS revenue,
       DENSE_RANK() OVER (ORDER BY SUM(total_amount) DESC) AS revenue_rank
FROM foodrun_dev.silver.orders
WHERE status = 'DELIVERED'
GROUP BY restaurant_name, city
ORDER BY revenue_rank;
```
Result: Biryani Junction (328,361), Slice Street (323,968), Punjab Dhaba (195,488), Udupi Upahar (159,056), Green Bowl (94,282), Chennai Tiffins (74,571). If two restaurants tied for first, `RANK()` gives **1, 1, 3** (it skips 2) and `DENSE_RANK()` gives **1, 1, 2** (no gap).

**5.** In the pipeline, `silver_orders` runs `dropDuplicatesWithinWatermark(["order_id"])` **inside** the function, and the expectations check the rows the function *returns*. Dedup treats all `NULL` order_ids as the same key, so the 6 null-id rows probably collapse to **1** before `valid_order_id` sees them ⚠️ VERIFY. This is common mistake 8: expectation counts aren't row counts. To see all 6, put the expectation on an earlier dataset, or quarantine before dedup.

---

## 23 Lakebase

**1.** With no primary key there is no index, so `EXPLAIN` shows a **Seq Scan on customer_features** with `Filter: (customer_id = 123456)`. Postgres reads all 200,000 rows to return one, and the 1,000 lookups get many times slower. (Postgres may pick a **parallel** Seq Scan. It's still a full read.) A synced table needs a primary key for two reasons: the triggered and continuous modes use it to find the row to update (the `ON CONFLICT (restaurant_id)` in step 3), and the app needs it to look rows up quickly.

```
Seq Scan on customer_features  (cost=0.00..4051.00 rows=1 width=29)
  Filter: (customer_id = 123456)
```
Without `CASCADE`, Postgres refuses: `constraint app_orders_customer_id_fkey on table app_orders depends on index customer_features_pkey`. A foreign key needs a unique index on the column it points at. When you're done: `dropdb foodrun_app_lab23_pr42 && dropdb foodrun_app_lab23`.

**2.** Without the `WHERE ... IS DISTINCT FROM`, every conflicting row is updated, so `RETURNING` lists **all 6** restaurants, even the 4 whose numbers didn't change. Each update writes a new row version in Postgres, which then has to be cleaned up by `VACUUM`. On 50 million rows where 1% changed, that's 50 million writes instead of 500,000. Triggered and continuous modes avoid this by reading only changed rows from the Change Data Feed.

**3.**
- (a) Opening hours: **Triggered**, run after the job that updates them (or hourly). Few rows change, and a few minutes' delay is fine.
- (b) Rider ETAs: **Continuous**. The app needs them seconds old, and they change all the time. (Many teams would write ETAs straight into Postgres from the service that computes them, and skip the lakehouse round trip.)
- (c) The city list: **Snapshot**. It's small and rebuilt in full anyway, so there's no Change Data Feed to read, and replacing 10,000 rows takes moments.

**4.** One possible CI job:
1. PR opened → CI creates branch `pr-<number>` from main (seconds, copy-on-write).
2. Mask or drop sensitive columns on the branch (phone numbers, addresses).
3. Run the PR's migration (for example `ALTER TABLE restaurant_features ADD COLUMN is_featured boolean`). A migration that fails here never reaches production.
4. Run the app's tests against the branch, using its connection string.
5. Check the migration can be undone (run the down-migration, then the up-migration again).
6. Post the results on the PR. Each new push repeats steps 3–5, on a fresh branch if the last run left a mess.
7. PR merged → run the same migration on main, in the deploy pipeline. Delete the branch.
8. PR closed without merging → delete the branch.

---

# Exercise solutions

## A. Concepts & quick sums

**A1.**
- (a) Notebook editor → **control plane** (the web app runs in Databricks' account).
- (b) Executors of a classic cluster → **compute plane, in your cloud account** (the VMs show up in your AWS, Azure or GCP bill).
- (c) Job scheduler → **control plane**.
- (d) Unity Catalog metastore → **control plane**. The metadata is managed by Databricks; the table *data* sits in cloud storage.
- (e) Serverless SQL warehouse → **compute plane, in Databricks' account** (serverless compute is run for you).

**A2.**
- Size: 10,000 IDs × 6 digits = 60,000 bytes + 9,999 commas + 2 brackets = **70,001 bytes**.
- Limit: 48 KiB = 48 × 1,024 = **49,152 bytes**. 70,001 > 49,152, so it **doesn't fit**.
- Pass something small instead: the **count** (`new_rows`), a **table name or path** where the IDs are written, or the batch's `_ingested_at` timestamp so the next task can filter on it.

**A3.**
- 1 first try + 2 retries = 3 attempts × 4 min = 12 min.
- Plus 2 waits × 1 min (60,000 ms) = 2 min.
- Shortest total = **14 minutes**. The retry interval is a *minimum*, so it can be longer.

**A4.**
- (a) `foodrun_dev.silver.orders`
- (b) `foodrun_dev.gold.daily_city_revenue`: a two-part name is read as `schema.table` in the current catalog.
- (c) `foodrun_prod.gold.daily_city_revenue`: a three-part name ignores `USE`.

**A5.**
- (a) **Managed:** the entry is removed from Unity Catalog **and** the data files are deleted (after a short window when `UNDROP` can still recover it, about 7 days ⚠️ VERIFY).
- (b) **External:** only the entry is removed. The files at the `LOCATION` stay exactly where they were, and you can create the table on them again.

**A6.**
- Serverless: about **2–6 seconds**. Pro or classic: about **4 minutes**.
- Pick **serverless**. The 09:00 rush gets answers right away, and the warehouse can stop by itself overnight without anyone waiting 4 minutes in the morning.

**A7.**
- Delivered orders = 1,557 + 667 + 409 = **2,633**.
- UPI 1,557 ÷ 2,633 = **59.1%**; card 667 ÷ 2,633 = **25.3%**; cash 409 ÷ 2,633 = **15.5%**.
- Total 99.9%: the 0.1% gap is just rounding.

**A8.**
- Share reaching silver: 3,000 ÷ 3,039 = **98.7%**.
- Dedup removed 3,015 − 3,000 = **15** (5 per batch × 3).
- Check: 3,039 − 24 = 3,015 ✓, and 3,015 − 15 = 3,000 ✓. Also 3,000 + 24 + 15 = 3,039 ✓: every bronze row is accounted for.

---

## B. Compute & ingestion

**B1.**
- Data size: 3 × ~500 KB ≈ **1.5 MB a day**. That's tiny: a laptop handles it in seconds.
- Type: **serverless job compute** if available (nothing to size, no idle cost, fast start). Otherwise, **job compute** (not all-purpose), so it shuts down when the job ends and costs less per hour.
- Workers: **single node** (0 workers) is enough. Spark's overhead is bigger than the work.
- Autoscaling: **no**. There's nothing to scale to, and scaling decisions only add start-up time.
- Spot or on-demand: **spot** is fine. It's a nightly batch with retries and an idempotent Auto Loader step, so losing a node just means a retry. Use on-demand for the driver if your cloud lets you mix the two.

**B2.**
- Result: **3,039 rows**, **3** with a non-null `_corrupt_record` (one broken line per batch). Run locally, verified.
- The trap: if your first query uses *only* the corrupt column, for example `df.where("_corrupt_record IS NOT NULL").count()` right after reading, Spark refuses with `[UNSUPPORTED_FEATURE.QUERY_ONLY_CORRUPT_RECORD_COLUMN]`. Without other columns to parse, Spark has no reason to fill `_corrupt_record`.
- Fix: `df.cache()` first, then count (gives 3). Or select another column with it, for example `df.select("order_id", "_corrupt_record").where(...)`.

**B3.**
```python
schema = """order_id BIGINT, order_ts TIMESTAMP, restaurant_id INT, customer_id INT,
            status STRING, payment_method STRING, total_amount DOUBLE, tip_amount DOUBLE,
            _corrupt_record STRING"""
df = spark.read.schema(schema).json(landing)
```
- **`order_ts`:** `TIMESTAMP` is a good choice here, because the values are ISO strings (`2026-03-01T21:38:12`) that Spark parses directly, and you get date functions and filters for free. Choose `STRING` instead if you want bronze to keep exactly what arrived and parse in silver. The project does that, with `to_timestamp` in silver. Either way, decide on purpose.
- **`tip_amount`:** **NULL** for every day 1 and day 2 row. A field that isn't in the file becomes null, not 0. Silver turns it into 0 with `coalesce`.
- Checked locally with the explicit schema: 3,039 rows. The day 3 raw tip sum is 18,280. That's before silver drops duplicates and bad rows, which brings it to 17,990. There are 6 null `order_id`s.
- Keep `_corrupt_record STRING` in the schema. Without it, the 3 broken lines quietly become rows of nulls and nothing tells you why. With it (plus `cache()`), you see exactly 3 (order_ids 109200, 119200, 129200 in the raw text).

**B4.** For FoodRun, **the Lakeflow pipeline** (`bronze_orders` inside it): it's small, all SQL/Python, and the team wants data-quality numbers.

| | Notebook + Auto Loader + job | Lakeflow pipeline |
|---|---|---|
| Advantage 1 | Full control: any code, any write logic (`foreachBatch`, `MERGE`) | Dependencies, checkpoints and retries handled for you |
| Advantage 2 | Easy to run and debug step by step in a notebook | Expectations and the event log give data-quality metrics for free |

Either is fine. Pick one so bronze is loaded once, not twice.

**B5.**
- The second run inserts **0 rows**. `COPY INTO` keeps track of loaded files, so the same files are skipped.
- Without `'mergeSchema' = 'true'`, the table has no `tip_amount` column, so the new field is **ignored** and its values are not loaded. The other columns load normally. You'd have to add the column and load day 3 again to get the tips.

**B6.**

| Mode | What happens on day 3 |
|---|---|
| `addNewColumns` (default) | The stream **fails once** with an "unknown field" error, after adding `tip_amount` to the stored schema. The next run, or a job retry, carries on with the new column. |
| `rescue` | The schema never changes. `tip_amount` values go into the `_rescued_data` JSON column. No failure. |
| `failOnNewColumns` | The stream fails, and keeps failing until someone changes the schema by hand or updates the schema location. |
| `none` | The schema never changes and `tip_amount` is **ignored**. Rescue isn't on, so the data is lost. |

For FoodRun bronze: **`rescue`**, which is what the project uses. Bronze never breaks and no value is lost, and silver pulls `tip_amount` out of `_rescued_data`. `addNewColumns` with `max_retries ≥ 1` on the job is also a good answer, because then the retry handles the one expected failure.

**B7.**
- (a) **4** connections (one per partition) at the same time, if the cluster has at least 4 task slots.
- (b) About 60,000 ÷ 4 = **15,000 rows** each (ids 1–15,000, 15,001–30,000, and so on).
- (c) **No.** The bounds only decide how the ranges are split. The first partition has `id < 15001` (or null) and the last has `id >= 45001`, so `id = 70000` is read, all inside the last partition, which makes it bigger.
- (d) From a secret scope, never from code:
```python
user     = dbutils.secrets.get("foodrun", "pg_user")
password = dbutils.secrets.get("foodrun", "pg_password")
```

**B8.**
```python
landing = "/Volumes/foodrun_dev/raw/landing/orders/"
display(dbutils.fs.ls(landing))                                            # (a)
print(dbutils.fs.head(landing + "orders_2026-03-01_part1.json", 500))       # (b)
dbutils.fs.cp("/Volumes/foodrun_dev/raw/landing/restaurants.csv",          # (c) your upload path
              "/Volumes/foodrun_dev/raw/reference/restaurants.csv")
```
Why `/Volumes/...`: a volume is a Unity Catalog object, so the same grants, auditing and lineage apply as for tables. The DBFS root (`dbfs:/FileStore`) is a legacy area open to the whole workspace, with no fine-grained permissions, and it's turned off on Free Edition ⚠️ VERIFY.

---

## C. Governance, pipelines & orchestration

**C1.**
```sql
GRANT USE CATALOG ON CATALOG foodrun_dev                    TO `marketing`;
GRANT USE SCHEMA  ON SCHEMA  foodrun_dev.gold               TO `marketing`;
GRANT SELECT      ON TABLE   foodrun_dev.gold.daily_city_revenue TO `marketing`;
```
The user with only `SELECT` gets an error because they also need `USE CATALOG` and `USE SCHEMA` to *reach* the table. These grants let them into the catalog and schema without giving read access to the other tables there. `SELECT` on the table (not the schema) keeps the rest of `gold` hidden.

**C2.**
```sql
CREATE OR REPLACE FUNCTION foodrun_dev.silver.city_filter(city STRING)
RETURN is_account_group_member('data_engineers')
    OR (city = 'Mumbai'    AND is_account_group_member('city_managers_mumbai'))
    OR (city = 'Bangalore' AND is_account_group_member('city_managers_bangalore'))
    OR (city = 'Hyderabad' AND is_account_group_member('city_managers_hyderabad'));
```
Query: `SELECT count(*) FROM foodrun_dev.silver.orders WHERE status = 'DELIVERED' AND to_date(order_ts) = '2026-03-02'`.
- (a) Hyderabad manager: **181**.
- (b) In both Mumbai and Hyderabad groups: the `OR`s add up, so 181 + 223 = **404**.
- (c) In neither group (and not in `data_engineers`): **0**. The rows are filtered out without an error, so the table just looks empty to them.

**C3.**
- `silver_orders` still has **3,000 rows**. The 6 unknown-restaurant rows are dropped either way.
- The difference: they're now dropped by an expectation, so the count shows up. In the pipeline UI, the `silver_orders` data-quality tab shows `known_restaurant` with **6** failed records. They're also in the event log (`flow_progress` → `data_quality.expectations`). Before, the inner join dropped them with no count anywhere.
- (Mind the dedup: unknown-restaurant rows have real `order_id`s, so none collapse. The count is 6, unlike the null-id case in lesson 17's Try-it 5.)

**C4.** In order:
1. **Storage credential**: wraps the cloud identity (an AWS IAM role that can read `s3://foodrun-payments/`). An admin usually creates it in Catalog Explorer or with the CLI/API ⚠️ VERIFY whether SQL works for this on your cloud.
2. **External location**: `CREATE EXTERNAL LOCATION payments_loc URL 's3://foodrun-payments/' WITH (STORAGE CREDENTIAL payments_cred);`
3. **Grants:**
```sql
GRANT READ FILES, CREATE EXTERNAL TABLE ON EXTERNAL LOCATION payments_loc TO `data_engineers`;
GRANT USE CATALOG ON CATALOG foodrun_dev TO `data_engineers`;
GRANT USE SCHEMA, CREATE TABLE ON SCHEMA foodrun_dev.raw TO `data_engineers`;
```
4. **External table** (an engineer can now do this):
```sql
CREATE TABLE foodrun_dev.raw.payments
USING PARQUET
LOCATION 's3://foodrun-payments/payments/';
```
No files are copied. `DROP TABLE` later removes only the entry, and the payments app's files stay.

**C5.**
```sql
CREATE FUNCTION foodrun_dev.silver.mask_amount(total_amount DOUBLE)
RETURN CASE WHEN is_account_group_member('finance') THEN total_amount ELSE NULL END;

ALTER TABLE foodrun_dev.silver.orders
  ALTER COLUMN total_amount SET MASK foodrun_dev.silver.mask_amount;
```
A non-finance analyst running `SUM(total_amount)` gets **NULL**: every value they see is null, and `SUM` of only nulls is null. The mask is applied **before** the aggregate, so they can't get round it by summing. The parameter type must match the column's type, so use `BIGINT` if your silver column is an integer.

**C6.**
```yaml
- task_key: alert_on_failure
  depends_on:
    - task_key: bronze_autoloader
    - task_key: refresh_pipeline
  run_if: AT_LEAST_ONE_FAILED
  notebook_task: { notebook_path: ../notebooks/alert }
```
If `bronze_autoloader` fails, `refresh_pipeline` doesn't run, but one failure is enough to trigger the alert. On a day when everything succeeds, the condition is false, so the task is **skipped** (not run). A skipped task doesn't make the job fail, so the run still counts as succeeded ⚠️ VERIFY how the run page labels it.

**C7.**
- Task type: **For each**, with `inputs: ["Bangalore","Chennai","Hyderabad","Mumbai"]` and **concurrency 2**. The inner notebook task reads the current city from `{{input}}`.
- Time: 4 runs, 2 at a time → 2 rounds × ~3 min ≈ **6 minutes**, plus start-up.
- Nested loop: **no**. A For each task can't contain another For each. Options: make the inner task a **Run Job** task that runs a separate job with its own loop over dates, or loop over the dates inside the notebook.
- YAML shape (⚠️ VERIFY field names against the bundle reference):
```yaml
- task_key: per_city
  for_each_task:
    inputs: '["Bangalore","Chennai","Hyderabad","Mumbai"]'
    concurrency: 2
    task:
      task_key: per_city_iteration
      notebook_task:
        notebook_path: ../notebooks/city_report
        base_parameters: { city: "{{input}}" }
```

**C8.**
- (a) `order_id IS NOT NULL` → **drop**. A row without its key can't be deduplicated or joined, so it's useless downstream but shouldn't stop the load. (Locally these rows went to quarantine.)
- (b) `status IN (...)` → **warn**. A new status (say `REFUNDED`) is real business data, so keep the row and let the warning tell you to update the rule.
- (c) `currency = 'INR'` → **fail**. Finance numbers would be silently wrong, and stopping is better than publishing wrong money.
- (d) `total_amount > 0` → **drop**. It's a bad row, and the rest of the batch is fine. Watch the count, as locally (9 rows).

**C9.**
```sql
-- (a) delivered revenue per city
SELECT city, SUM(total_amount) AS revenue
FROM foodrun_dev.silver.orders
WHERE status = 'DELIVERED'
GROUP BY city
ORDER BY revenue DESC;

-- (b) cancellation rate per city
SELECT city,
       SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END)                    AS cancelled,
       COUNT(*)                                                                AS all_orders,
       ROUND(100.0 * SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END) / COUNT(*), 1) AS cancel_pct
FROM foodrun_dev.silver.orders
GROUP BY city
ORDER BY cancel_pct DESC;
```

| City | Delivered revenue | Cancelled / all | Cancel rate |
|---|---|---|---|
| Mumbai | **418,250** | 58 / 769 | 7.5% |
| Bangalore | 354,544 | 92 / 1,174 | 7.8% |
| Hyderabad | 328,361 | 42 / 641 | 6.6% |
| Chennai | 74,571 | 51 / 416 | **12.3%** |
| **Total** | 1,175,726 | 243 / 3,000 | 8.1% |

**Mumbai** earns the most. **Chennai** cancels the most: nearly twice the rate of the others, which is worth a question to the ops team.

**C10.**
```bash
databricks bundle validate                 # check the YAML and references
databricks bundle deploy -t dev            # deploy to dev (the default target)
databricks bundle run -t dev foodrun_daily # run the job once
databricks bundle deploy -t prod           # deploy to prod
databricks bundle destroy -t dev           # later: remove the dev copy (asks first unless --auto-approve)
```

| | dev (`mode: development`) | prod (`mode: production`) |
|---|---|---|
| Names | prefixed `[dev <your name>]` | no prefix |
| Catalog | `foodrun_dev` (the default variable) | `foodrun_prod` (target override) |
| Schedules | paused ⚠️ VERIFY | active: runs at 06:00 |
| Runs as | you | ideally a service principal, not a person |

---

## D. Design & troubleshooting

**D1.**
- **Bronze:** the new stream has no record of loaded files, so Auto Loader reads all six files again and appends them. `bronze.orders` goes from 3,039 to **6,078** rows, and every row appears twice ⚠️ VERIFY on a workspace (the local Parquet run behaved differently, by luck: see lesson 17, section 3).
- **Silver:** in the pipeline, `silver_orders` reads bronze as a stream with its *own* checkpoint, so it sees 3,039 "new" rows. Most are caught: copies of days 2–3 match the dedup state, and day-1 copies are older than the 2-day watermark and get dropped as late data ⚠️ VERIFY. Silver probably stays at 3,000, but you wasted a run and bronze is now wrong. Don't rely on this protection.
- **A real reload:** reset the **table and the checkpoint together**. In a Lakeflow pipeline, use **Full refresh** (it truncates the streaming table and resets its checkpoint). For a notebook job, drop or truncate `bronze.orders` **and** delete the checkpoint in the same change, then run. Restrict who can delete in `/Volumes/.../checkpoints/`.

**D2.**
- Cause: ₹88,473 is Chennai's revenue across **all statuses**. ₹74,571 is **delivered only**. The dashboard query is missing `WHERE status = 'DELIVERED'`.
- Fixed query:
```sql
SELECT SUM(total_amount) FROM foodrun_dev.silver.orders
WHERE city = 'Chennai' AND status = 'DELIVERED';          -- 74,571
```
- All-status totals, for comparison: Mumbai 476,328; Bangalore 397,870; Hyderabad 369,015; Chennai 88,473 (1,331,686 overall, against 1,175,726 delivered).
- Stop it happening again: point dashboards at **gold** (`daily_city_revenue`), where the rule is written once, not at silver. Or define revenue once as a metric view or trusted asset, give Genie a written definition, and certify the gold table so people know which one to use.

**D3.**
- Raise **max clusters**. Forty small queries at once is a concurrency problem: one cluster runs only so many queries in parallel, and the rest queue. Extra clusters take the overflow and stop by themselves later.
- Raise **size** instead when a *single* query is slow even with nobody else running, for example a big join or scan that spills. Bigger clusters make each query faster but don't add parallel slots in the same way.

**D4.** One answer, using the **environment × domain** pattern from lesson 10:

```
orders_dev      orders_prod       ← owned by the orders engineers
├── raw         ├── raw
├── bronze      ├── bronze
├── silver      ├── silver
└── gold        └── gold
payments_dev    payments_prod     ← owned by the payments engineers
├── raw         ├── raw
├── silver      ├── silver
└── gold        └── gold
```
- Each team owns its two catalogs and grants on them. The other team gets `SELECT` on the `gold` schema only.
- Prod catalogs are written only by service principals. People get read access.
- Trade-off: four catalogs to manage, and a query joining orders with payments needs both catalogs' grants and longer names. The other option is env catalogs (`foodrun_dev`, `foodrun_prod`) with schemas per domain (`orders_silver`, `payments_silver`): fewer catalogs, but ownership is less clean. Either way, the **dev/prod split stays at the catalog level**.

**D5.**
- The limit: without **file events** enabled on the external location, a file arrival trigger can watch at most about **10,000 files** in the path (and a workspace can have about **50** such triggered jobs). 50,000 files a day passes 10,000 on the first day.
- Ways out:
  1. **Turn on file events** for the external location, so the trigger uses cloud notifications instead of listing the folder.
  2. **Drop the file trigger.** Run on a short schedule (say every 15 minutes) and let **Auto Loader** find new files. It's built for millions of files, especially with file notification mode.
  3. **Ask the partner to batch:** fewer, bigger files (hourly), or move processed files out of the watched path.
- Small files hurt Spark anyway: compact them in bronze (Chapter 7, `OPTIMIZE`).

**D6.**
- **Job:** change the schedule to hourly from 08:00 to 23:00: `quartz_cron_expression: "0 0 8-23 * * ?"`, `timezone_id: "Asia/Kolkata"`. Set `max_concurrent_runs: 1` so a slow run never overlaps the next one.
- **Pipeline:** keep it **triggered** (Auto Loader uses `availableNow` and processes only the new files each hour). Continuous mode would be the next step if the business wants minutes, not hours.
- **Compute:** **serverless** for the job and pipeline, so 16 short runs a day don't each pay a 4–5 minute cluster start. The dashboard's warehouse should also be serverless with auto-stop.
- **New risks:**
  - Cost: 16 runs instead of 1.
  - Many **small files** and small commits in every table (compaction needed).
  - Runs overlapping or falling behind.
  - Late data: a file arriving at 10:05 misses the 10:00 run.
- **How to watch:**
  - Alert when a run lasts longer than about 45 minutes (job duration threshold).
  - A **freshness check**: alert if `max(_ingested_at)` in silver is more than 2 hours old.
  - Track rows per run and quarantine % from the pipeline **event log**.
  - Check the billing or usage dashboard every week.

---

**Next:** [20-interview-questions.md](20-interview-questions.md)

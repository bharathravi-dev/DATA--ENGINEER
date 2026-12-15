# 18: Practice Exercises

> **32 exercises** in four groups: concepts and quick sums, compute and ingestion, governance, pipelines and orchestration, and design and troubleshooting. Solutions: [19-solutions.md](19-solutions.md#exercise-solutions).
> **Data used:** the FoodRun project from [file 17](17-mini-project-foodrun-lakehouse.md). Run `./run_local.sh` in `project/` first. It creates the six JSON files in `project/data/landing/orders/` and writes `project/results/run_output.txt`. Numbers in the solutions were computed with local PySpark 4.0.5 and checked again with plain Python on the same files (2026-12-13). Questions that need a real workspace (grants, jobs, pipelines, warehouses) are answered on paper. Where the docs pages checked did not confirm a detail, the solution says ⚠️ VERIFY.

> Unless stated otherwise, use the names from the project: catalog `foodrun_dev`, schemas `raw`, `bronze`, `silver` and `gold`, and the landing folder `/Volumes/foodrun_dev/raw/landing/orders/`. **1 KB = 1,000 bytes**, but **1 KiB = 1,024 bytes** (Databricks states some limits in KiB).

---

## A. Concepts & quick sums (A1–A8)

| # | Question |
|---|---|
| A1 | Say whether each one lives in the **control plane** or the **compute plane**. For the compute plane, also say whose cloud account it runs in. (a) The notebook editor in your browser. (b) The Spark executors of a classic cluster. (c) The job scheduler that starts `foodrun_daily` at 06:00. (d) The Unity Catalog metastore. (e) A serverless SQL warehouse running a dashboard query. |
| A2 | The bronze task wants to pass the list of today's new order IDs to the next task as a **task value**. There are 10,000 IDs, each 6 digits, written as a JSON list (`[100000,100001,...]`). Task values are limited to **48 KiB**. Does the list fit? If not, what should the task pass instead? |
| A3 | `bronze_autoloader` has `max_retries: 2` and `min_retry_interval_millis: 60000`. Every attempt fails after 4 minutes. What is the shortest time from the first start until the task is finally marked failed? |
| A4 | You run `USE CATALOG foodrun_dev; USE SCHEMA silver;`. Write the full three-level name each query reads: (a) `SELECT * FROM orders`, (b) `SELECT * FROM gold.daily_city_revenue`, (c) `SELECT * FROM foodrun_prod.gold.daily_city_revenue`. |
| A5 | You run `DROP TABLE` on (a) a **managed** table and (b) an **external** table. For each one, what happens to the table's entry in Unity Catalog and to its data files? |
| A6 | Analysts open the FoodRun dashboard at 09:00. The SQL warehouse stopped by itself overnight. Roughly how long does the first query wait for the warehouse to start on a **serverless** warehouse, and on a **pro** or **classic** one? Which type would you pick for this dashboard? |
| A7 | In silver, the delivered orders were paid by UPI 1,557 times, by card 667 times and in cash 409 times. How many delivered orders are there, and what share (%) did each payment method have? |
| A8 | From `run_output.txt`: bronze 3,039 rows, 24 rows quarantined, 3,015 good rows before dedup, silver 3,000 rows. What share (%) of bronze rows reached silver? How many rows did dedup remove? Check that the numbers add up. |

---

## B. Compute & ingestion hands-on (B1–B8)

| # | Question |
|---|---|
| B1 | *(From lesson 03, Try it #4.)* Design compute for the FoodRun nightly job: **three files of ~500 KB a day**. Which compute type? How many workers? Autoscaling or not? Spot or on-demand? Give one reason for each choice. |
| B2 | Read **all six** landing files at once with `spark.read.json(...)` in the default mode (PERMISSIVE). How many rows do you get, and how many have a non-null `_corrupt_record`? Then try it locally. What trap do you hit if your first query looks only at `_corrupt_record`? |
| B3 | Inferring the schema reads the files twice and can guess wrong. Write an explicit schema as a DDL string for the orders JSON (fields: `order_id`, `order_ts`, `restaurant_id`, `customer_id`, `status`, `payment_method`, `total_amount`, `tip_amount`). Which type do you give `order_ts`, and why? What value does `tip_amount` get for the day 1 and day 2 files, which don't have that field? |
| B4 | *(Asked in lesson 14.)* The project loads bronze twice: a notebook with Auto Loader run by a job, and `bronze_orders` inside the Lakeflow pipeline. Pick **one** for FoodRun and defend it. Give two advantages of each style. |
| B5 | You run `02_copy_into.sql` once (day 1 and day 2 files in the folder), then run the same `COPY INTO` again. How many rows does the second run insert? Then the day 3 files arrive with the new `tip_amount` field. What happens to that field if you leave out `'mergeSchema' = 'true'`? |
| B6 | On day 3 the files gain `tip_amount`. For each `cloudFiles.schemaEvolutionMode`, say what the Auto Loader stream does: `addNewColumns` (the default), `rescue`, `failOnNewColumns` and `none`. Which one would you choose for FoodRun bronze, and why? |
| B7 | A partner database has a `restaurants` table with `id` from 1 to 60,000, spread evenly. You read it with `partitionColumn = "id"`, `lowerBound = 1`, `upperBound = 60000`, `numPartitions = 4`. (a) How many connections open at once? (b) Roughly how many rows does each task read? (c) Do `lowerBound`/`upperBound` filter out rows with `id = 70000`? (d) Where do the user name and password come from? |
| B8 | Write the `dbutils.fs` commands to: (a) list the files in the landing folder, (b) print the first 500 bytes of `orders_2026-03-01_part1.json`, (c) copy `restaurants.csv` from your landing volume to `/Volumes/foodrun_dev/raw/reference/restaurants.csv`. Why use a `/Volumes/...` path rather than a DBFS root path such as `dbfs:/FileStore/...`? |

---

## C. Governance, pipelines & orchestration (C1–C10)

| # | Question |
|---|---|
| C1 | The `marketing` group may read **only** `foodrun_dev.gold.daily_city_revenue`, not the rest of `gold`. Write the minimum `GRANT` statements. A marketing user who got only the `SELECT` grant sees a permission error. Why? |
| C2 | Lesson 12's `city_filter` covers Mumbai and Bangalore. Add a line for `city_managers_hyderabad`. Then, using the silver data: (a) a Hyderabad manager counts delivered orders on 2026-03-02. What number do they see? (b) Someone in **both** the Mumbai and Hyderabad manager groups runs the same query. What do they see? (c) Someone in neither group runs it. What do they see? |
| C3 | *(Asked in lessons 15 and 17.)* In `03_lakeflow_pipeline.py`, `silver_orders` uses an **inner** join to `restaurants`, so restaurant `99` disappears with no count. Change it to a **left** join plus `@dp.expect_or_drop("known_restaurant", "restaurant_name IS NOT NULL")`. How many rows does `silver_orders` have afterwards, and where can you now see the dropped rows? |
| C4 | *(From lesson 11, Try it #3.)* The payments team writes Parquet files to `s3://foodrun-payments/`. You want a Unity Catalog table on top of them **without copying the files**. List the objects an admin creates, in order, and the grants that let the data engineers use them. |
| C5 | Finance wants `total_amount` in `foodrun_dev.silver.orders` visible to the `finance` group only. Everyone else should see `NULL`. Write the mask function and the `ALTER TABLE` that attaches it. What does a non-finance analyst see when they run `SUM(total_amount)`? |
| C6 | Add a task `alert_on_failure` to `foodrun_daily` that runs **only if** `bronze_autoloader` or `refresh_pipeline` failed. Which `depends_on` and `run_if` do you give it? What happens to this task on a day when everything succeeds? |
| C7 | You want to run one notebook once per city (`Bangalore`, `Chennai`, `Hyderabad`, `Mumbai`) with at most 2 running at the same time. Which task type do you use? Each run takes about 3 minutes. Roughly how long does the whole task take? Can the inner task itself be another loop over dates? |
| C8 | For each data rule, choose the expectation action (**warn**, **drop** or **fail**) and say why: (a) `order_id IS NOT NULL`, (b) `status IN ('DELIVERED','CANCELLED','OUT_FOR_DELIVERY')`, (c) every row's `currency = 'INR'`, because finance reports become wrong otherwise, (d) `total_amount > 0`. |
| C9 | On a SQL warehouse, write queries on `foodrun_dev.silver.orders` for: (a) delivered revenue per city over all 3 days, highest first, and (b) the **cancellation rate** per city (cancelled orders ÷ all orders). Which city earns the most, and which cancels the most? |
| C10 | You have the bundle from lesson 17 (`databricks.yml` plus `resources/foodrun.yml`). Write the commands, in order, to: check the files, deploy to dev, run the job once, deploy to prod, and later remove the dev copy. What changes between the dev and the prod deployment? |

---

## D. Design & troubleshooting (D1–D6)

| # | Question |
|---|---|
| D1 | Someone deleted the folder `/Volumes/foodrun_dev/raw/checkpoints/bronze_orders/` "to clean up", then the job ran again. Bronze is a Delta table written with `.toTable(...)`. What happens to `bronze.orders`, and to silver? How should a real reload be done? |
| D2 | A dashboard tile says Chennai earned **₹88,473** over the 3 days. Finance says **₹74,571**. Both teams query silver. What is the most likely cause? Fix the query, then suggest one way to stop it happening again. |
| D3 | At 09:00 forty analysts open the dashboard together. Each query is small, but users see "queued" for a minute. Do you raise the warehouse **size** or the **max clusters** (scaling)? What would make you choose the other one? |
| D4 | FoodRun gets a payments team with its own data and its own engineers. Design the catalogs and schemas for dev and prod across the two teams (orders and payments). Name them, say which pattern from lesson 10 you used, and give one trade-off. |
| D5 | A partner starts dropping **50,000 small JSON files a day** into the landing folder, and you planned to start the job with a **file arrival trigger**. What limit do you hit, and what are two ways out? |
| D6 | The business wants gold refreshed **every hour** instead of once a day, from 08:00 to 23:00. What do you change in the job, the pipeline and the compute? What new risk appears, and how would you watch for it? |

---

**Next:** [19-solutions.md](19-solutions.md)

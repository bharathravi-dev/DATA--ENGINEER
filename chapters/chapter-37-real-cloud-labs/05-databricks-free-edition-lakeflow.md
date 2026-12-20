# 05: Databricks Free Edition: Unity Catalog, Auto Loader and Lakeflow

> Free Edition is a real Databricks workspace with serverless compute, Unity Catalog and Lakeflow, for $0. It is the best place to practise the Databricks parts of Chapters 6, 9–12 and 14 on the real product.

## What Free Edition gives you, and what it does not (checked 2026-12-16)

| You get | Limit |
|---|---|
| Serverless notebooks and jobs | Serverless only, limited size; 5 concurrent job tasks per account |
| SQL warehouse | One, 2X-Small |
| Lakeflow Spark Declarative Pipelines | One active pipeline per pipeline type |
| Unity Catalog | One workspace, one metastore |
| Outbound internet | Only a list of trusted domains |
| Quota | Going over the daily fair-use quota stops compute for the day (sometimes the month). Data is kept. |
| Use | Not for commercial work |

Source: [Free Edition limitations](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations). The one-pipeline limit is why this lab is a single pipeline with bronze, silver and gold inside it.

## The pipeline

```text
data/raw ──upload──> /Volumes/foodrun/raw/landing/order_events/dt=.../part-000.jsonl
                                │
   Lakeflow pipeline foodrun_pipeline (serverless, triggered)
      bronze_order_events   STREAMING TABLE   read_files(...) via Auto Loader, exactly once per file
      bronze_restaurants    MATERIALIZED VIEW read_files(csv)
      silver_orders         MATERIALIZED VIEW expectations: valid_status (drop row), positive_amount (warn)
      gold_daily_city       MATERIALIZED VIEW
      gold_top_restaurants  MATERIALIZED VIEW
                                │
   Job foodrun_daily (PAUSED schedule): refresh_pipeline ──> check_gold (SQL task fails on 0 rows)
```

Files: [databricks.yml](project/databricks/databricks.yml), [resources/foodrun.pipeline.yml](project/databricks/resources/foodrun.pipeline.yml), [resources/foodrun.job.yml](project/databricks/resources/foodrun.job.yml), [src/foodrun_pipeline.sql](project/databricks/src/foodrun_pipeline.sql), [src/check_gold.sql](project/databricks/src/check_gold.sql), [src/setup.sql](project/databricks/src/setup.sql).

## Bronze: Auto Loader in one SQL statement

```sql
CREATE OR REFRESH STREAMING TABLE bronze_order_events
AS SELECT *, _metadata.file_path AS source_file
FROM STREAM read_files(
  '${foodrun.landing}/order_events/',
  format => 'json',
  schemaHints => 'restaurant_id INT, rider_id INT, amount DECIMAL(10,2), event_ts TIMESTAMP, ...'
);
```

- `STREAM read_files` is Auto Loader. It remembers which files it has read (in the pipeline's checkpoint), so a re-run reads only new files. That is the same exactly-once file ingestion you built by hand in Chapter 14.
- `schemaHints` pins the types of the columns you care about and lets Auto Loader infer the rest.
- `${foodrun.landing}` comes from the pipeline's `configuration` in the bundle, so the same SQL works for any catalog.
- `_metadata.file_path` keeps lineage back to the file, which you will want during an incident.

## Silver: expectations are data quality inside the pipeline

```sql
CREATE OR REFRESH MATERIALIZED VIEW silver_orders (
  CONSTRAINT valid_status EXPECT (status IN ('placed','picked_up','delivered','cancelled')) ON VIOLATION DROP ROW,
  CONSTRAINT positive_amount EXPECT (amount > 0)
)
AS SELECT ... FROM bronze_order_events
QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY event_ts DESC, event_id DESC) = 1;
```

`ON VIOLATION DROP ROW` drops and counts bad rows. With no action, the expectation only records violations (warn). `ON VIOLATION FAIL UPDATE` stops the pipeline. The counts show in the pipeline's event log and UI: Chapter 20's data-quality ideas, built in.

## The bundle

Bundles are now called **Declarative Automation Bundles** (formerly Databricks Asset Bundles). Same `databricks.yml`, same `databricks bundle` commands.

```yaml
resources:
  pipelines:
    foodrun_pipeline:
      serverless: true          # Free Edition has no classic clusters
      catalog: ${var.catalog}
      schema: ${var.schema}
      continuous: false         # triggered: runs once and stops
      libraries:
        - file:
            path: ../src/foodrun_pipeline.sql
```

The job runs the pipeline, then a SQL task that calls `raise_error` if gold is empty. Its schedule is `PAUSED`, and `mode: development` in the `dev` target prefixes names with your user and pauses schedules anyway.

## Deploy and run (NOT RUN here)

```bash
# 1. sign up at databricks.com (Free Edition), then in the SQL editor run src/setup.sql
# 2. upload data (Catalog Explorer > foodrun > raw > landing > Upload, or the CLI):
databricks fs cp -r data/raw/order_events dbfs:/Volumes/foodrun/raw/landing/order_events
databricks fs cp -r data/raw/restaurants  dbfs:/Volumes/foodrun/raw/landing/restaurants
# 3. deploy and run
cd databricks
databricks auth login --host https://<your-workspace>.cloud.databricks.com
databricks bundle validate
databricks bundle deploy -t dev
databricks bundle run -t dev foodrun_daily
# 4. check: SELECT * FROM foodrun.lab.gold_daily_city ORDER BY order_date, city
#    compare with results/reference_gold_daily_city.csv
# 5. teardown
databricks bundle destroy -t dev
```

If `CREATE CATALOG` is not allowed in your workspace, use the `workspace` catalog: set `catalog: workspace` in `databricks.yml` and change the volume path in `setup.sql`.

**What did run:** the three @check blocks (silver and both gold views) transpiled from Databricks SQL to DuckDB and matched the reference; the YAML parses and the job's `pipeline_task` points at the pipeline resource (test `test_databricks_bundle_wiring`). **NOT RUN:** the workspace. `databricks bundle validate` needs a login, so it could not run here either: run it first.

## Things that surprise people
- **A second pipeline will not start** on Free Edition while the first is active. Stop or delete old tutorial pipelines first.
- **Materialized views refresh incrementally when they can, and fully when they cannot.** A window function (our `ROW_NUMBER`) can force a full recompute. At this size it does not matter; at a billion rows it decides the bill. The pipeline's event log shows which refresh technique was used.
- **The fair-use quota.** A runaway notebook loop can stop compute for the rest of the day. That is the Free Edition version of a budget, and it is a good one.

## Interview angle
- "Auto Loader or COPY INTO?" Auto Loader for continuous or large-volume incremental file ingestion with schema evolution; COPY INTO for simple, occasional, idempotent loads of a known folder.
- "What are Lakeflow declarative pipelines for?" Declaring tables and their dependencies; the engine works out order, incremental refresh, retries, data-quality expectations and lineage.
- "Why bundles?" Pipelines and jobs as code in Git, deployed per environment (dev/prod targets) by CI, instead of clicking in the UI.

## Practice
1. Add `gold_rider_on_time` (share of deliveries under 45 minutes per rider) to the pipeline. Check it against exercise 1's reference first.
2. Change `positive_amount` to `ON VIOLATION FAIL UPDATE`, upload a file with a negative amount, run, and read the error in the event log.
3. Add a `prod` target with `mode: production` and a different schema. What changes in names and schedules?

---

**Next:** [06: Snowflake Trial: Resource Monitors, COPY INTO and Dynamic Tables](06-snowflake-trial-dynamic-tables.md)

# 06: Snowflake Trial: Resource Monitors, COPY INTO and Dynamic Tables

> Chapter 32 taught Snowflake with fakesnow. This lesson runs the FoodRun pipeline on a real 30-day trial, with the one guard rail that no other platform here has: a resource monitor that **suspends** compute.

## The pipeline

```text
data/raw ──snow stage copy──> @FOODRUN.RAW.landing/order_events/dt=.../part-000.jsonl
                                       │
         COPY INTO RAW.ORDER_EVENTS  (casts from $1:field, dt from METADATA$FILENAME, load history)
                                       │
         SILVER.ORDERS          DYNAMIC TABLE  TARGET_LAG = '1 day'
         GOLD.DAILY_CITY        DYNAMIC TABLE  TARGET_LAG = DOWNSTREAM
         GOLD.TOP_RESTAURANTS   DYNAMIC TABLE  TARGET_LAG = DOWNSTREAM
                                       │
         warehouse FOODRUN_XS (XSMALL, AUTO_SUSPEND 60) ── RESOURCE MONITOR FOODRUN_MONITOR (10 credits, suspend at 100%)
```

Files: [01_setup_and_load.sql](project/snowflake/01_setup_and_load.sql), [02_silver_gold.sql](project/snowflake/02_silver_gold.sql), [03_check_and_cost.sql](project/snowflake/03_check_and_cost.sql), [04_teardown.sql](project/snowflake/04_teardown.sql).

## Step 1: the cap, then the warehouse

```sql
CREATE OR REPLACE RESOURCE MONITOR FOODRUN_MONITOR
  WITH CREDIT_QUOTA = 10 FREQUENCY = MONTHLY START_TIMESTAMP = IMMEDIATELY
  TRIGGERS ON 50 PERCENT DO NOTIFY
           ON 80 PERCENT DO NOTIFY
           ON 100 PERCENT DO SUSPEND
           ON 110 PERCENT DO SUSPEND_IMMEDIATE;

CREATE OR REPLACE WAREHOUSE FOODRUN_XS
  WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 60 AUTO_RESUME = TRUE INITIALLY_SUSPENDED = TRUE
  RESOURCE_MONITOR = FOODRUN_MONITOR
  STATEMENT_TIMEOUT_IN_SECONDS = 900;
```

- `SUSPEND` lets running queries finish; `SUSPEND_IMMEDIATE` cancels them.
- An XSMALL warehouse uses 1 credit per hour while running, billed per second with a **60-second minimum** each time it resumes.
- `AUTO_SUSPEND = 60` means it idles for 60 seconds after the last query before suspending, and that idle minute is billed too.
- The trial's free balance pays for this. Note what the trial does not include: external network access, hybrid tables and Openflow, among others ([trial docs](https://docs.snowflake.com/en/user-guide/admin-trial-account)).

## Step 2: a role, not ACCOUNTADMIN

`01_setup_and_load.sql` creates `FOODRUN_ENGINEER`, gives it the warehouse and ownership of the `FOODRUN` database, and switches to it for everything except the account-level objects. Doing a whole lab as `ACCOUNTADMIN` is a habit that shows in interviews.

## Step 3: COPY INTO with load history

```sql
COPY INTO order_events (event_id, ..., dt, source_file)
FROM (
  SELECT $1:event_id::STRING, ..., $1:delivered_ts::TIMESTAMP_NTZ,
         REGEXP_SUBSTR(METADATA$FILENAME, 'dt=([0-9-]+)', 1, 1, 'e'), METADATA$FILENAME
  FROM @landing/order_events/
)
FILE_FORMAT = (FORMAT_NAME = ff_jsonl) ON_ERROR = ABORT_STATEMENT;
```

- Snowflake remembers which files a table has loaded (for 64 days), so running the same COPY twice does not duplicate rows. That is idempotent loading for free.
- `METADATA$FILENAME` gives you the file path; the `dt` partition comes out of it with a regex.
- Expected after loading with the default generator: **61,679 events, 21,000 orders, 50 restaurants**.

## Step 4: dynamic tables instead of a scheduler

```sql
CREATE OR REPLACE DYNAMIC TABLE silver.orders
  TARGET_LAG = '1 day' WAREHOUSE = FOODRUN_XS
AS SELECT ... FROM raw.order_events
QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY event_ts DESC, event_id DESC) = 1;

CREATE OR REPLACE DYNAMIC TABLE gold.daily_city
  TARGET_LAG = DOWNSTREAM WAREHOUSE = FOODRUN_XS
AS SELECT ... FROM silver.orders s JOIN raw.restaurants r ...;
```

`TARGET_LAG` says how stale the table may be. Snowflake schedules refreshes to meet it. `DOWNSTREAM` means "refresh when something that depends on me needs it". Here gold has `DOWNSTREAM` and silver has `1 day`, so silver drives the schedule: one refresh a day.

### The TARGET_LAG trap

Every refresh resumes the warehouse: a 60-second minimum plus 60 seconds of auto-suspend idle, even if the refresh does 10 seconds of work. Exercise 5 works it out from five refresh durations (8–15 seconds):

```text
Exercise 5: TARGET_LAG daily $3.00, hourly $72.00, 1 minute $2,160.00 a month
(the minimum billing and auto-suspend dominate, not the 10 s of work)
```

(Assumes $3 per credit, which varies by edition and region; the shape of the result does not.) With a 1-minute lag the warehouse never suspends: 24 credits a day. A trial balance is gone in days. **That is why the lab file uses `TARGET_LAG = '1 day'`, and why teardown starts with `ALTER DYNAMIC TABLE ... SUSPEND`.** The guard-rail checker fails any non-comment `TARGET_LAG` in seconds or minutes.

Also: a window function like our `ROW_NUMBER` can make a dynamic table use **full** refresh instead of incremental. `03_check_and_cost.sql` shows `refresh_mode` for each table. Check it.

## Step 5: check, see the cost, tear down (NOT RUN here)

```sql
-- 03_check_and_cost.sql
SELECT name, target_lag, refresh_mode, scheduling_state, data_timestamp
FROM TABLE(INFORMATION_SCHEMA.DYNAMIC_TABLES());
SELECT DATE_TRUNC('day', start_time) AS day, ROUND(SUM(credits_used), 3) AS credits
FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY WHERE warehouse_name = 'FOODRUN_XS' GROUP BY 1;
-- 04_teardown.sql: suspend dynamic tables, drop database, warehouse, monitor, role; SHOW ... returns nothing
```

`ACCOUNT_USAGE` views lag by up to a few hours, so check credits the next day too.

**What did run:** the three dynamic-table queries transpiled from Snowflake SQL to DuckDB and matched the reference; the guard-rail checker passed on the SQL files. Chapter 32 ran COPY, streams, tasks and Time Travel logic with fakesnow. **NOT RUN:** the trial account.

## Interview angle
- "Dynamic tables, streams + tasks, or dbt?" Dynamic tables for declarative SQL pipelines where a freshness target is enough. Streams + tasks when you need procedural control or exactly what changed. dbt when the team wants tests, docs and lineage in Git across warehouses (dbt can also create dynamic tables).
- "How do you cap Snowflake spend?" Resource monitors with suspend actions per warehouse and for the account, small warehouses with short auto-suspend, statement timeouts, and watching `WAREHOUSE_METERING_HISTORY`.
- "What does the 60-second minimum mean for design?" Batch small queries together; avoid many tiny resumes (short lags, chatty dashboards); consider serverless features for small, frequent work.

## Practice
1. Change silver's lag to `'1 hour'` for one afternoon and watch `DYNAMIC_TABLE_REFRESH_HISTORY`. How many refreshes, and how many credits, by evening? Set it back.
2. Re-run the `COPY INTO` and check the row count did not change. Then run it with `FORCE = TRUE` on a copy of the table. What happened?
3. Write a task that calls `ALTER DYNAMIC TABLE silver.orders SUSPEND` every night at 23:00 IST, as a safety net for a forgotten lab.

---

**Next:** [07: Cost: Estimating Before You Build and Reading the Bill After](07-cost-estimation-and-reading-the-bill.md)

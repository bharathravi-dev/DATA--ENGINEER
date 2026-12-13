# 15: Lakeflow Declarative Pipelines ⭐

> In lessons 08 and 14 you wrote the *how*: start a stream, keep a checkpoint, run task A before task B. **Lakeflow Spark Declarative Pipelines** (SDP, formerly **Delta Live Tables / DLT**) let you write only the *what*: "this table is these rows". Databricks works out the order, the checkpoints, the retries and the data-quality counts. This lesson walks through FoodRun's whole bronze → silver → gold pipeline in about 60 lines of Python.

## What you'll learn
- Imperative vs declarative, and why the pipeline style exists
- The three dataset types: **streaming table**, **materialized view**, **view**
- FoodRun's pipeline file, line by line
- **Expectations**: warn, drop or fail on bad rows, and where the counts appear
- Triggered vs continuous mode, the **event log**, and editions
- **AUTO CDC** (formerly APPLY CHANGES) for SCD Type 1 and Type 2

> Read-along with ⚠️ VERIFY marks: `project/databricks/03_lakeflow_pipeline.py` has not been run on a workspace. The API names are checked against the Databricks docs (2026-12-13). The *local* version of the same logic (`project/local/`) did run, and its real numbers are in lesson 17.

---

## 1. Imperative vs declarative

**Analogy:** *imperative* is giving a taxi driver every turn ("left at the signal, right after the temple…"). *Declarative* is giving the address. The driver (the pipeline engine) picks the route.

| | Notebook + job (lessons 08, 14) | Declarative pipeline |
|---|---|---|
| You write | Read, transform, `writeStream`, checkpoint path, task order | A function per table that **returns** a DataFrame |
| Order of steps | You set `depends_on` | Worked out from which table reads which |
| Checkpoints and schema location | You choose paths | Managed for you |
| Data-quality rules | Your own `filter` + quarantine code | **Expectations**, with counts recorded automatically |
| Retries | `max_retries` on the task | Built in |

The name history matters, because you will see all three in blogs and job ads:

| Name | When |
|---|---|
| **Delta Live Tables (DLT)** | The original name; `import dlt` |
| **Lakeflow Declarative Pipelines** | Renamed in 2025 |
| **Lakeflow Spark Declarative Pipelines (SDP)** | Current name; `from pyspark import pipelines as dp`. The core is open source in Apache Spark 4.1 |

Old `import dlt` / `@dlt.table` code **still works**. New code uses `dp`.

---

## 2. Three kinds of dataset

| Type | Python | Stored? | How it updates | Use for |
|---|---|---|---|---|
| **Streaming table** | `@dp.table` returning a **streaming** DataFrame | Yes | Processes each **new** input record once (source must be append-only) | Bronze ingestion, silver cleaning of new rows |
| **Materialized view (MV)** | `@dp.materialized_view` | Yes | Result is **recomputed** as needed (incrementally when the engine can) | Gold aggregates, small lookup tables |
| **Temporary view** | `@dp.temporary_view` | No | Recomputed every time it's read, inside the pipeline only | A shared intermediate step |

**Rule of thumb:**
- Input grows by appending (files, Kafka) → **streaming table**.
- Output must reflect *all* data, including updates and deletes (totals, joins to a changing table) → **materialized view**.

Why not make gold a streaming table? Because a streaming table only sees **new** rows. If a past order changed, a streaming "sum of revenue" would never correct itself. A materialized view is recomputed, so it stays right.

---

## 3. FoodRun's pipeline, line by line

The file is `project/databricks/03_lakeflow_pipeline.py`. It is a **pipeline source file**: you don't run it cell by cell. You attach it to a pipeline and press **Start**.

```
landing JSON files ─► bronze_orders ─► silver_orders ─► gold_daily_city_revenue
                     (streaming tbl)   (streaming tbl)    (materialized view)
restaurants.csv ───► restaurants ───────────┘
                     (materialized view)
```

### Setup

```python
from pyspark import pipelines as dp
from pyspark.sql import functions as F

LANDING = spark.conf.get("landing_path")
RESTAURANTS = spark.conf.get("restaurants_path", "/Volumes/foodrun_dev/raw/reference/restaurants.csv")
```

`landing_path` comes from the pipeline's **configuration**, which the bundle sets (lesson 16):

```yaml
      configuration:
        landing_path: /Volumes/${var.catalog}/raw/landing/orders/
        restaurants_path: /Volumes/${var.catalog}/raw/reference/restaurants.csv
```

So the same file reads `foodrun_dev` paths in dev and `foodrun_prod` paths in prod.

### Bronze: a streaming table fed by Auto Loader

```python
@dp.table(comment="Raw FoodRun orders, loaded incrementally by Auto Loader.")
def bronze_orders():
    # No schemaLocation or checkpoint here: the pipeline manages both for you.
    return (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "json")
        .option("cloudFiles.inferColumnTypes", "true")
        .option("cloudFiles.schemaEvolutionMode", "rescue")
        .load(LANDING)
        .select("*", F.col("_metadata.file_name").alias("_source_file"),
                F.current_timestamp().alias("_ingested_at"))
    )
```

- The **function name** becomes the **table name**: `bronze_orders`.
- `spark.readStream` makes it a **streaming** table, so each file is processed once.
- These are the same Auto Loader options as lesson 08, but with **no** `schemaLocation` and **no** `writeStream`/checkpoint. The pipeline handles both.
- `rescue` mode: the `tip_amount` field that appears on 2026-03-03 lands in `_rescued_data` and doesn't break the stream.

### A lookup table: materialized view

```python
@dp.materialized_view(comment="The six FoodRun restaurants.")
def restaurants():
    return spark.read.option("header", True).option("inferSchema", True).csv(RESTAURANTS)
```

`spark.read` (not `readStream`) gives a **batch** read, so this is recomputed. If someone edits the CSV, the next update picks it up.

### Silver: expectations, dedup, rescued column, join

```python
@dp.table(comment="Clean, de-duplicated orders with restaurant details.")
@dp.expect_or_drop("valid_order_id", "order_id IS NOT NULL")
@dp.expect_or_drop("positive_amount", "total_amount > 0")
@dp.expect_or_drop("parsed_ok", "order_ts IS NOT NULL")
@dp.expect("known_status", "status IN ('DELIVERED', 'CANCELLED', 'OUT_FOR_DELIVERY')")
def silver_orders():
    orders = (
        spark.readStream.table("bronze_orders")
        .withColumn("order_ts", F.to_timestamp("order_ts"))
        .withWatermark("order_ts", "2 days")
        .dropDuplicatesWithinWatermark(["order_id"])
    )
    # tip_amount is a real column if Auto Loader saw it when it inferred the schema,
    # otherwise it sits in _rescued_data. Take whichever is there, else 0.
    from_rescued = F.get_json_object("_rescued_data", "$.tip_amount").cast("int")
    real_col = F.col("tip_amount").cast("int") if "tip_amount" in orders.columns else F.lit(None)
    orders = orders.withColumn("tip_amount", F.coalesce(real_col, from_rescued, F.lit(0)))
    # Inner join drops restaurant_id 99 (unknown restaurant).
    return orders.join(spark.read.table("restaurants"), "restaurant_id", "inner")
```

| Line | What it does |
|---|---|
| `spark.readStream.table("bronze_orders")` | Reads **new** bronze rows. Reading another pipeline dataset by name is how the engine learns the order |
| `@dp.expect_or_drop(...)` ×3 | Rows that fail are **dropped** and **counted** (section 4) |
| `@dp.expect("known_status", ...)` | Rows that fail are **kept** but counted, a warning only |
| `withWatermark("order_ts", "2 days")` + `dropDuplicatesWithinWatermark` | The partner resends some orders. Keep the first copy of each `order_id`, remembering IDs for 2 days of event time (⚠️ VERIFY that `dropDuplicatesWithinWatermark` is supported in your pipeline runtime; the local run used plain `dropDuplicates`) |
| `get_json_object("_rescued_data", "$.tip_amount")` | Pulls the new field out of the rescued JSON |
| `if "tip_amount" in orders.columns` | If all three batches were already there when Auto Loader inferred the schema, `tip_amount` is a **real column**, not rescued. Overwriting it with the rescued value would set every tip to 0. `coalesce` takes the real column, then the rescued value, then `0` |
| Inner `join` to `restaurants` | A stream joined to a batch table (a **stream-static join**). Unknown restaurant `99` has no match, so it is dropped |

The `order_ts IS NOT NULL` rule is checked on the *output*, after `to_timestamp` has run. So it catches timestamps that failed to parse.

A trap: the inner join drops unknown restaurants **silently**. No expectation counts them. In the local run that was 6 rows. To make them visible, give the join a left join plus `@dp.expect_or_drop("known_restaurant", "restaurant_name IS NOT NULL")`. Then the drop shows in the metrics. (Exercise C3.)

### Gold: a materialized view

```python
@dp.materialized_view(comment="Delivered orders and revenue per day and city.")
def gold_daily_city_revenue():
    return (
        spark.read.table("silver_orders")
        .where("status = 'DELIVERED'")
        .groupBy(F.to_date("order_ts").alias("order_date"), "city")
        .agg(F.count("*").alias("orders"),
             F.sum("total_amount").alias("revenue"),
             F.round(F.avg("total_amount"), 1).alias("avg_order"))
    )
```

It is a batch read of silver, so the result is a full, correct total every update.

### Where the tables land

The bundle sets `catalog: ${var.catalog}` and `schema: lakehouse`, so in dev you get:

```
foodrun_dev.lakehouse.bronze_orders
foodrun_dev.lakehouse.restaurants
foodrun_dev.lakehouse.silver_orders
foodrun_dev.lakehouse.gold_daily_city_revenue
```

Those are ordinary Unity Catalog objects, so lesson 12's grants and lineage apply. Notice they live in one `lakehouse` schema, not the `bronze`/`silver`/`gold` schemas that the notebook path uses (lesson 10). Both layouts are common. Publishing one pipeline's tables to several schemas by writing fully qualified names is possible on current pipelines (⚠️ VERIFY on your workspace).

### The same thing in SQL

Pipelines can be written in SQL too. Bronze and part of silver look like this:

```sql
CREATE OR REFRESH STREAMING TABLE bronze_orders AS
SELECT *, _metadata.file_name AS _source_file, current_timestamp() AS _ingested_at
FROM STREAM read_files('/Volumes/foodrun_dev/raw/landing/orders/', format => 'json');

CREATE OR REFRESH STREAMING TABLE silver_orders_basic (
  CONSTRAINT valid_order_id  EXPECT (order_id IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT positive_amount EXPECT (total_amount > 0)      ON VIOLATION DROP ROW,
  CONSTRAINT known_status    EXPECT (status IN ('DELIVERED','CANCELLED','OUT_FOR_DELIVERY'))
) AS
SELECT * FROM STREAM(bronze_orders);
```

---

## 4. Expectations: three ways to handle a bad row

| Action | Python | SQL | Bad row is… | Pipeline… |
|---|---|---|---|---|
| **warn** *(default)* | `@dp.expect` | `EXPECT (...)` | **kept** in the table | continues |
| **drop** | `@dp.expect_or_drop` | `... ON VIOLATION DROP ROW` | **removed** | continues |
| **fail** | `@dp.expect_or_fail` | `... ON VIOLATION FAIL UPDATE` | — | **stops**; the update is rolled back |

For several rules at once there are `@dp.expect_all`, `@dp.expect_all_or_drop` and `@dp.expect_all_or_fail`, which take a dict of `{name: condition}`.

**Which to choose?**
- **fail:** the data is useless if this is wrong. Example: the whole file has no `order_id` column.
- **drop:** a single bad row is fine to lose, but you want it counted. Example: negative amount.
- **warn:** you want to watch a rule before you enforce it. Example: a new status value.

**Drop is not quarantine.** Dropped rows are counted, but they are **gone**. The local project kept them in a `quarantine` table with a reason (24 rows). To do the same in a pipeline, add a second table with the **opposite** condition:

```python
@dp.table(comment="Rows silver dropped, kept for inspection.")
def silver_orders_quarantine():
    return (spark.readStream.table("bronze_orders")
            .withColumn("order_ts", F.to_timestamp("order_ts"))
            .where("order_id IS NULL OR total_amount <= 0 OR order_ts IS NULL"))
```

### Where the counts appear

- **UI:** select the table in the pipeline graph and open its data-quality view, which shows passed and failed records per rule.
- **Event log:** each update writes `flow_progress` events. The expectations are in `details:flow_progress.data_quality.expectations`, with `passed_records` and `failed_records`, plus `dropped_records` for the flow.

```sql
SELECT timestamp,
       details:flow_progress.data_quality.expectations AS expectations
FROM   event_log('<your-pipeline-id>')
WHERE  event_type = 'flow_progress'
  AND  details:flow_progress.data_quality IS NOT NULL
ORDER  BY timestamp DESC;
```

The local run tells you roughly what to expect for the drop rules: 9 bad amounts and 6 missing order IDs. (The 3 malformed JSON lines depend on how Auto Loader handles a broken line, ⚠️ VERIFY. The 6 unknown restaurants don't show, because the join drops them, as in section 3.)

---

## 5. Running a pipeline

### Triggered vs continuous

| Mode | Behaviour | FoodRun |
|---|---|---|
| **Triggered** *(default)* | Processes everything available, then **stops** and releases compute | ✅ Started by the 06:00 job (lesson 14) |
| **Continuous** | Keeps running and picks up new data within seconds to minutes; `pipelines.trigger.interval` controls how often | Only if the business needs fresh data all day |

Triggered mode is like the Auto Loader `availableNow` trigger from lesson 08: catch up, then stop. For three files a day, continuous mode would mean paying for idle compute 24 hours a day.

### Development vs production, and full refresh (⚠️ VERIFY)

- Pipelines have a **development** setting meant for iterating: it reuses compute between updates and doesn't retry, so errors show quickly. **Production** retries and releases compute. (⚠️ VERIFY the current behaviour and where the toggle is. In a bundle, `mode: development` on the target affects this, lesson 16.)
- A normal update processes **only new data**. A **full refresh** clears a streaming table's state and **reprocesses all source data** from the start. That is useful after a logic change, but dangerous if the source files have since been deleted, because the old data is gone for good. (⚠️ VERIFY the exact options, such as refreshing only selected tables.)

### The event log

Every pipeline records an **event log**: updates, errors, row counts, expectation results and lineage. Databricks keeps about **60 days** of update history. Ways to read it:
- `SELECT * FROM event_log('<pipeline-id>')`, as above
- Publish the event log to a Unity Catalog table in the pipeline settings, so you can keep it longer and build dashboards on it
- The `pipeline_events` **system table** (Beta at time of writing; ⚠️ VERIFY its full three-part name), which the docs recommend for monitoring across pipelines

### Editions

Classic (non-serverless) pipelines come in three editions:

| Edition | Adds |
|---|---|
| **Core** | Streaming tables, materialized views |
| **Pro** | + **AUTO CDC** (section 6) |
| **Advanced** | + **expectations** |

FoodRun's pipeline uses expectations, so it needs **Advanced** on classic compute. The bundle sets `serverless: true`. The docs tie serverless pipelines to the Advanced feature set, so expectations and AUTO CDC are both available.

---

## 6. AUTO CDC: keeping a table in sync with a change feed

FoodRun's restaurant team edits restaurant details in their app. Their database sends a **change feed** (CDC, Chapter 14): one row per insert, update or delete, with an `operation` and an `updated_at` time.

```
restaurant_id | restaurant_name | city      | operation | updated_at
5             | Chennai Tiffins | Chennai   | INSERT    | 2026-01-10 09:00
5             | Chennai Tiffins | Bangalore | UPDATE    | 2026-03-02 14:00   ← opened in a new city
6             | Green Bowl      | Mumbai    | DELETE    | 2026-03-03 08:00
```

You could write the MERGE logic yourself: handle out-of-order rows, deletes and history. **AUTO CDC** (the new name for `APPLY CHANGES`, same options) does it in a few lines.

### SQL

```sql
CREATE OR REFRESH STREAMING TABLE restaurants_history;

CREATE FLOW restaurants_cdc AS AUTO CDC INTO restaurants_history
FROM STREAM(restaurant_updates)
KEYS (restaurant_id)
APPLY AS DELETE WHEN operation = 'DELETE'
SEQUENCE BY updated_at
COLUMNS * EXCEPT (operation)
STORED AS SCD TYPE 2;
```

### Python

```python
dp.create_streaming_table("restaurants_history")

dp.create_auto_cdc_flow(
    target="restaurants_history",
    source="restaurant_updates",
    keys=["restaurant_id"],
    sequence_by=F.col("updated_at"),
    apply_as_deletes=F.expr("operation = 'DELETE'"),
    except_column_list=["operation"],
    stored_as_scd_type=2,
)
```

| Option | Meaning |
|---|---|
| `KEYS` | What identifies "the same restaurant" |
| `SEQUENCE BY` | Which change is newer. Late or out-of-order rows are put in the right place |
| `APPLY AS DELETE WHEN` | Which rows mean "delete" |
| `SCD TYPE 1` | Keep only the **latest** version (overwrite) |
| `SCD TYPE 2` | Keep **history**: AUTO CDC adds `__START_AT` and `__END_AT` columns |

Result with SCD Type 2 (simplified):

```
restaurant_id | city      | __START_AT       | __END_AT
5             | Chennai   | 2026-01-10 09:00 | 2026-03-02 14:00
5             | Bangalore | 2026-03-02 14:00 | null              ← current version
6             | Mumbai    | …                | 2026-03-03 08:00  ← closed by the delete
```

With SCD Type 2 you can answer "which city was restaurant 5 in when order X was placed?". With Type 1 you only know where it is **now**. Chapter 17 covers SCD types in depth.

There is also `create_auto_cdc_from_snapshot_flow()` for sources that give you **full snapshots** (yesterday's whole table, today's whole table) instead of a change feed.

AUTO CDC is a Databricks feature: it needs serverless or the Pro/Advanced edition, and it is **not** in open-source Spark SDP.

### Try it
1. Which dataset type would you use for: (a) loading Kafka click events, (b) "revenue per restaurant, all time", (c) a cleaning step used by two silver tables and stored nowhere?
2. A new rule says `total_amount` must be under 10,000. You aren't sure how many real orders break it. Which expectation action do you start with, and why?
3. Change `positive_amount` to `expect_or_fail`. What happens to the whole update when the 9 bad-amount rows arrive?
4. Write the event-log query that shows only the `silver_orders` flow's expectation results. (Hint: the event log has an `origin.flow_name` field, ⚠️ VERIFY.)
5. Restaurant 3 changes its name twice on the same day. With `SCD TYPE 1`, how many rows does `restaurants_history` hold for restaurant 3 afterwards? With `SCD TYPE 2`?

---

## Summary

- **Declarative pipelines** (SDP, formerly DLT): you return a DataFrame per table, and the engine handles order, checkpoints, retries and quality metrics. `import dlt` still works; new code uses `from pyspark import pipelines as dp`.
- **Streaming table** = process each new record once (bronze, silver). **Materialized view** = recomputed, always correct (gold, lookups). **Temporary view** = not stored.
- **Expectations**: warn (keep), drop (remove and count), fail (stop and roll back). Drop is not quarantine; add a second table if you need the bad rows.
- **Triggered** mode (the default) processes then stops, which is right for a daily job. The **event log** has every metric.
- **AUTO CDC** turns a change feed into an SCD Type 1 or Type 2 table, with `KEYS`, `SEQUENCE BY` and `APPLY AS DELETE WHEN`.

**Next:** [16: Bundles, SQL warehouses and dashboards](16-bundles-sql-warehouses-dashboards.md)

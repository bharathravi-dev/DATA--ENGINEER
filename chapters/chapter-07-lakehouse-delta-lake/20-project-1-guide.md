# 20: Project 1 Guide: From Course Project to Portfolio Piece ⭐

> The course ends Phase 1 with **Project 1**. The roadmap asks you to make it stand out with five upgrades: medallion with Auto Loader, an SCD Type 2 dimension, Unity Catalog governance, a scheduled workflow and a README with an architecture diagram. This guide turns those into concrete steps on FoodRun data, reusing what Chapters 4–7 already built. Follow the course's own brief first; use this to go further.

## What you'll have at the end
A GitHub repo (or a folder in this one) with:
- Databricks code that runs bronze → silver → gold on Free Edition, deployed as a job
- A `dim_customer` SCD2 table and a `fct_orders` fact table (a small star schema)
- Unity Catalog grants, a row filter and a column mask
- Tests for the transformation logic, run locally with PySpark
- A README a hiring manager can read in two minutes

---

## 1. Scope (keep it small and finished)

| In scope | Out of scope (for Project 2+) |
|---|---|
| Orders (events), customers, restaurants | Riders, payments, streaming |
| 3–7 days of generated data | Real APIs |
| One environment (`foodrun_dev`) + a bundle that could deploy to prod | Full CI/CD (Ch 19) |

Reuse generators: Chapter 6's [generate_orders.py](../chapter-06-databricks-platform/project/generate_orders.py) (order JSON with problems) and this chapter's [generate_events.py](project/pipeline/generate_events.py) (events with late data). Add a `customers` CSV generator where ~5% of customers change city or phone each day, so SCD2 has something to track.

---

## 2. Architecture

```
 volumes (landing)                 bronze                    silver                              gold
┌──────────────────────┐   ┌───────────────────┐   ┌─────────────────────────────┐   ┌─────────────────────────────┐
│ /orders/*.json       │──►│ order_events      │──►│ orders (MERGE, latest event)│──►│ fct_orders                  │
│ /customers/*.csv     │──►│ customers_raw     │──►│ orders_quarantine           │   │ dim_customer (SCD2)         │
│ /reference/rest.csv  │──►│ restaurants_raw   │──►│ dim_customer (SCD2)         │──►│ dim_restaurant              │
└──────────────────────┘   │ Auto Loader       │   │ dim_restaurant (SCD1)       │   │ daily_city_revenue          │
                           └───────────────────┘   └─────────────────────────────┘   └─────────────────────────────┘
          Job "foodrun_daily": bronze_ingest ─► silver_build ─► gold_build ─► quality_checks   (06:00 IST)
```

---

## 3. Build steps

| Step | What to do | Where it's taught |
|---|---|---|
| 1 | Create `foodrun_dev` catalog, `raw/bronze/silver/gold` schemas, a `landing` volume | Ch 6 lessons 10–11, [00_unity_catalog_setup.sql](../chapter-06-databricks-platform/project/databricks/00_unity_catalog_setup.sql) |
| 2 | Auto Loader into bronze for orders and customers (`availableNow`, schema location, `_rescued_data`) | Ch 6 lesson 08 |
| 3 | Silver orders: dedupe events, latest event, guarded `MERGE`, quarantine bad rows with a reason | Lesson 08, lesson 15, Ch 6 lesson 17 |
| 4 | `dim_customer` as **SCD2** with the `MERGE` + `NULL` key pattern; NULL-safe compares | Lesson 08 §6, Ch 4 lesson 07 |
| 5 | `fct_orders` joined to the **current** customer row as of the order time (`order_ts BETWEEN valid_from AND coalesce(valid_to, '9999-12-31')`) | Ch 4 lessons 04–07 |
| 6 | Gold aggregates; turn on CDF on silver and rebuild changed dates only | Lessons 11, 15 |
| 7 | Liquid clustering on big tables (`CLUSTER BY (order_date)` on `fct_orders`) | Lesson 11 |
| 8 | Governance: grant `gold` to an `analysts` group, mask customer phone, row filter by city for a `chennai_ops` group | Ch 6 lesson 12 |
| 9 | Job with 4 tasks, retries, schedule; deploy with a bundle | Ch 6 lessons 14, 16 |
| 10 | Quality task: row counts reconcile (bronze ≥ silver + quarantine), no duplicate keys in silver, exactly one current row per customer in `dim_customer` | Ch 20 preview |

---

## 4. Tests you should have

Put transformation logic in plain functions (`def latest_events(df)`, `def scd2_merge(...)`) in a `src/` module, not only in notebooks, so you can test them locally:

```python
# tests/test_latest_events.py
def test_keeps_latest_event_per_order(spark):
    df = spark.createDataFrame(
        [(1, "PLACED", "2026-03-01 10:00:00"), (1, "DELIVERED", "2026-03-01 10:40:00")],
        "order_id INT, status STRING, event_ts STRING")
    out = latest_events(df).collect()
    assert [(r.order_id, r.status) for r in out] == [(1, "DELIVERED")]
```

Minimum set: latest-event dedup, quarantine rules, SCD2 (new customer, changed customer, unchanged customer, re-run gives same result), gold totals on a tiny fixture. Ch 2 lesson 16 covers pytest; Ch 9 covers Spark testing.

---

## 5. README template

```markdown
# FoodRun Lakehouse (Databricks, Delta Lake)
One paragraph: the business problem and what the pipeline produces.

## Architecture
(diagram) · tech: Databricks, Auto Loader, Delta Lake, Unity Catalog, Workflows, bundles

## Data model
fct_orders, dim_customer (SCD2), dim_restaurant; grain of each table

## How it handles real-world mess
| Problem | Handling |   (duplicates, late events, schema drift, bad rows, re-runs)

## Results
Rows per layer per day; runtime; one before/after number (e.g. files before/after OPTIMIZE)

## How to run
Free Edition steps + local test command

## What I'd do next
Streaming, CI/CD, data quality framework
```

---

## 6. Interview story (practise saying it in 2 minutes)

"I built a lakehouse for a food-delivery dataset on Databricks. Order events land as JSON in a Unity Catalog volume; Auto Loader loads them into bronze exactly once. Silver keeps one row per order using a deduplicated, timestamp-guarded MERGE, so late events and re-runs are safe; bad records go to a quarantine table with a reason. Customers are an SCD Type 2 dimension, so every order joins to the customer's details as they were at order time. Gold tables are rebuilt only for dates whose orders changed, using Change Data Feed. A four-task job runs it daily, deployed with a bundle, with grants, a phone-number mask and a city row filter. I tested the transformation functions with pytest and documented row counts per layer."

---

## Done when
- [ ] Runs end to end on Free Edition from an empty catalog
- [ ] Re-running the job changes nothing
- [ ] SCD2 test cases pass
- [ ] Grants, mask and row filter verified with a second user or group
- [ ] README with diagram and real numbers pushed to GitHub

---

**Next chapter:** [Chapter 8: Spark Architecture & Core](../chapter-08-spark-architecture-core/README.md)

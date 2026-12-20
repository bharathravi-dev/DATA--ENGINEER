# 04: dbt Models, Sources and ref()

> dbt is the T in ELT: you write SELECT statements, dbt turns them into tables and views in the warehouse in the right order, and adds tests, docs and lineage. It doesn't move data between systems; the ingestion tool (lesson 10) lands raw tables and dbt transforms them where they are.

## What you'll learn
- A dbt project's layout and the layers (staging, intermediate, marts)
- `source()` and `ref()`: how dbt builds the dependency graph
- Selectors (`+model`, `model+`, `source:x+`, `tag:`) and the main commands
- Compiled SQL: what dbt actually sends to the warehouse

**Project:** [project/foodrun_dbt/](project/foodrun_dbt/) · **Lab:** [project/labs/lab_04_models_sources_ref.py](project/labs/lab_04_models_sources_ref.py) · output [results/labs/lab_04_models_sources_ref.txt](project/results/labs/lab_04_models_sources_ref.txt)

---

## 1. Setup used in this chapter
- **dbt-core** (open source, a Python CLI) with the **dbt-duckdb** adapter. The "warehouse" is one DuckDB file, `project/work/foodrun.duckdb`. Everything in lessons 04–09 runs exactly the same on Snowflake, BigQuery or Databricks once `profiles.yml` points there (lesson 09).
- [project/ingest.py](project/ingest.py) plays the ingestion tool: it lands FoodRun's app tables in schema `raw` (day 1: 500 customers, 30 restaurants, 3,000 orders; day 2: 2,000 more orders, 25 refunds, a restaurant moving city).
- dbt Cloud is the hosted product (IDE, scheduler, CI, docs hosting, semantic layer); the new Rust-based **dbt Fusion** engine is rolling out ⚠️ VERIFY status. The project files are the same.

```
foodrun_dbt/
  dbt_project.yml          project name, folders, default materializations per folder, vars
  profiles.yml             connection (normally in ~/.dbt/, here in the project; path from env var)
  models/staging/          one model per source table: rename, cast, convert units
  models/intermediate/     reusable joins and logic (ephemeral here)
  models/marts/            facts and dimensions people query (tables)
  seeds/                   small CSVs versioned in git (city_regions.csv)
  snapshots/               SCD2 history (lesson 07)
  macros/                  Jinja functions (lesson 08)
  tests/                   singular tests and custom generic tests (lesson 06)
  analyses/                SQL that is compiled but never run
```

## 2. Sources and models
```yaml
# models/staging/_sources.yml
sources:
  - name: foodrun_app
    schema: raw
    loaded_at_field: _loaded_at          # for freshness checks (lesson 06)
    tables:
      - name: orders
      - name: customers
      - name: restaurants
```
```sql
-- models/staging/stg_orders.sql
with source as (
    select * from {{ source('foodrun_app', 'orders') }}
)
select
    id                                   as order_id,
    customer_id,
    restaurant_id,
    ordered_at,
    cast(ordered_at as date)             as order_date,
    {{ cents_to_rupees('amount_cents') }} as amount_rupees,
    lower(status)                        as status,
    payment_method,
    updated_at
from source
```
```sql
-- models/marts/dim_customers.sql (excerpt)
with orders as (
    select customer_id, count(*) as lifetime_orders, ... from {{ ref('stg_orders') }} group by 1
)
select c.customer_id, c.full_name, ... from {{ ref('stg_customers') }} c left join orders o using (customer_id)
```
- A model is one `.sql` file with one SELECT. The file name is the table/view name.
- `source('foodrun_app', 'orders')` compiles to `"foodrun"."raw"."orders"`; `ref('stg_orders')` compiles to the schema-qualified name of that model **in the current environment** (dev schema in dev, prod schema in prod). Never hard-code table names: dbt would not know the dependency and environments would mix.
- Every `ref()`/`source()` is an edge in a DAG; dbt builds parents before children and runs independent models in parallel (`threads: 4`).

### Layers (the dbt convention)
| Layer | Rules | FoodRun |
|---|---|---|
| staging `stg_` | 1:1 with a source table; rename, cast, units; **no joins**; usually views | stg_orders, stg_customers, stg_restaurants |
| intermediate `int_` | joins and logic reused by several marts; not exposed | int_orders_enriched (point-in-time join to the restaurant history) |
| marts `fct_` / `dim_` | business entities and metrics people query; tables or incremental | fct_orders, dim_customers, dim_restaurants, mart_city_daily_revenue |

Same idea as bronze/silver/gold in Chapter 7: raw ≈ bronze, staging + intermediate ≈ silver, marts ≈ gold.

## 3. Commands and selectors
| Command | Does |
|---|---|
| `dbt debug` | check the connection |
| `dbt parse` / `dbt compile` | build the DAG / render SQL into `target/compiled/` without running |
| `dbt seed` / `dbt snapshot` / `dbt run` / `dbt test` | load CSVs / take SCD2 snapshots / build models / run tests |
| **`dbt build`** | all of the above in DAG order, testing each model right after building it, and **skipping children of anything that fails** |
| `dbt ls --select ...` | show what a selector picks |
| `dbt docs generate && dbt docs serve` | documentation site with lineage graph |

Lab 04 output:
```
--select +mart_city_daily_revenue           -> ['fct_orders', 'int_orders_enriched', 'mart_city_daily_revenue', 'stg_orders', 'restaurants_snapshot']
--select stg_orders+                        -> ['dim_customers', 'fct_orders', 'int_orders_enriched', 'mart_city_daily_revenue', 'stg_orders']
--select source:foodrun_app.restaurants+    -> ['dim_restaurants', 'fct_orders', 'int_orders_enriched', 'mart_city_daily_revenue', 'stg_restaurants', ...]
```
`+x` = x and its ancestors, `x+` = x and its descendants, `2+x` = up to 2 levels; also `tag:daily`, `path:models/marts`, `state:modified+` (lesson 09), `--exclude`, and YAML selectors for named selections.

## 4. Compiled SQL
dbt is a compiler: Jinja + SQL in, plain SQL out. When a model fails, read `target/compiled/.../model.sql` (the SELECT) and `target/run/.../model.sql` (wrapped in CREATE / MERGE). Lab 04 prints both: the macro `cents_to_rupees` expanded to `round(cast(amount_cents as decimal(18, 2)) / 100, 2)`, and the ephemeral `int_orders_enriched` inlined as `with __dbt__cte__int_orders_enriched as (...)`.

## 5. Interview answer
> "dbt compiles SELECT-only models into DDL/DML in the warehouse. source() declares raw tables, ref() references other models, and those calls give dbt the DAG, the build order and environment-aware names. I organise models as staging (one per source, renames and casts), intermediate (shared joins) and marts (facts and dimensions), and use dbt build so each model is tested before its children run."

---

**Next:** [05: Materializations: view, table, incremental, ephemeral](05-materializations.md)

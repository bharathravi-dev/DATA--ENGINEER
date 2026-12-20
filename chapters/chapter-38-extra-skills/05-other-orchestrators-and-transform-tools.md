# 05: Other orchestrators and transform tools: Dagster, Prefect, Kestra, SQLMesh, dbt Fusion

> **Goal:** run the same FoodRun pipeline in Dagster and Prefect, run an incremental SQLMesh project, and compare them with Airflow (Ch 16) and dbt (Ch 17) well enough to choose. Lab: [project/orchestrators/](project/orchestrators/).

## 1. Why this matters
Airflow is still the most common orchestrator, but job ads in 2026 often name Dagster, Prefect or Kestra, and SQLMesh appears next to dbt. You do not need to master each one. You need to know the **model** each tool is built on, because the model decides what is easy and what is painful.

## 2. Four models of orchestration
| Tool | Core idea | You write | Strong at | Weak at |
|---|---|---|---|---|
| **Airflow 3** (Ch 16) | DAGs of **tasks**, scheduled by time; assets added in 3.x | Python DAG files | Huge ecosystem of operators, every cloud has a managed version (MWAA, Composer, Astronomer) | Data awareness came late; local testing is clunky |
| **Dagster** | Graph of **assets** (tables, files, models) you want to exist | Python functions that return data | Lineage, freshness, asset checks, dbt integration, partitions and backfills | Smaller managed-service choice; new concepts to learn |
| **Prefect 3** | Plain Python **flows** and **tasks** with decorators | Ordinary Python | Fastest to start; dynamic workflows; retries/caching per task | Less about data, more about code; lineage is lighter |
| **Kestra** | **Declarative YAML** flows, many plugins, event triggers | YAML (scripts in any language inside) | Teams that prefer config over code; event-driven; language-agnostic | Complex logic in YAML gets awkward |

## 3. Dagster: assets, not tasks
[dagster_assets.py](project/orchestrators/dagster_assets.py):
```python
@dg.asset(group_name="foodrun", retry_policy=dg.RetryPolicy(max_retries=2, delay=5))
def daily_city(context: dg.AssetExecutionContext, orders: str):
    df = L.daily_city(orders)                    # the parameter name 'orders' IS the dependency
    context.add_output_metadata({"rows": len(df), "revenue_total": float(df.revenue.sum())})
    return df

@dg.asset_check(asset=daily_city, blocking=True)   # blocking: downstream assets wait for it
def daily_city_is_valid(daily_city) -> dg.AssetCheckResult: ...
```
Real output: `dagster: success=True materialized=['orders', 'daily_city', 'top_restaurants'] daily_city rows=150 check passed=True`.

Notes:
- Dependencies come from **parameter names**: `daily_city(orders)` depends on the `orders` asset. No `>>` arrows.
- The schedule is created **stopped** (`default_status=STOPPED`), the same guard rail as Chapter 37.
- Gotcha: do not put `from __future__ import annotations` in a Dagster file. Dagster reads type hints at definition time and the string annotations broke the `context` parameter.
- `dagster dev -f orchestrators/dagster_assets.py` opens the UI with the asset graph (**NOT RUN here**).

## 4. Prefect: just Python
[prefect_flow.py](project/orchestrators/prefect_flow.py):
```python
@task(retries=2, retry_delay_seconds=1)
def daily_city(path: str): ...

@flow(name="foodrun-daily")
def foodrun_daily():
    p = orders()
    d = daily_city.submit(p)          # runs concurrently with top_restaurants
    t = top_restaurants.submit(p)
    check(d.result())
```
The lab makes `daily_city` fail on its first try. Real output: `prefect: {'daily_rows': 150, 'top_rows': 15, 'daily_attempts': 2}`: the retry recovered it. Running the file starts a temporary local Prefect server automatically. For production, you deploy flows to work pools (your own workers or Prefect Cloud).

## 5. Kestra (described, NOT RUN here)
A Kestra flow is YAML:
```yaml
id: foodrun_daily
namespace: foodrun
tasks:
  - id: daily_city
    type: io.kestra.plugin.jdbc.duckdb.Query
    sql: |
      SELECT CAST(placed_ts AS DATE) day, city, COUNT(*) orders
      FROM read_parquet('{{ inputs.path }}') WHERE status = 'delivered' GROUP BY ALL
    retry: { type: constant, interval: PT1M, maxAttempt: 3 }
triggers:
  - id: daily
    type: io.kestra.plugin.core.trigger.Schedule
    cron: "0 7 * * *"
```
Kestra runs as a server (Docker image). Choose it when the team prefers declarative config, mixes languages, or is event-driven (file arrives → flow runs). Check plugin type names against the current docs; they have been renamed between versions.

## 6. SQLMesh: transforms with plans and virtual environments
SQLMesh does what dbt does (SQL models with dependencies) plus three things dbt Core does not do by itself:
1. **It understands SQL** (via sqlglot), so it can tell whether a change is **breaking** (downstream must rebuild) or **non-breaking** (only this model changes).
2. **Plans:** `sqlmesh plan dev` shows what will change and what must be backfilled before anything runs, like `terraform plan`.
3. **Virtual environments:** a dev environment points at the same physical tables as prod where nothing changed, so creating one is almost free; promoting to prod is a pointer swap.

[sqlmesh_project/models/daily_city.sql](project/orchestrators/sqlmesh_project/models/daily_city.sql) is an incremental model:
```sql
MODEL (
  name foodrun.daily_city,
  kind INCREMENTAL_BY_TIME_RANGE (time_column day),
  grain (day, city),
  audits (not_null(columns := (day, city, revenue)), unique_combination_of_columns(columns := (day, city)))
);
SELECT CAST(placed_ts AS DATE) AS day, city, COUNT(*) AS orders, ROUND(SUM(amount), 2) AS revenue
FROM foodrun.orders
WHERE status = 'delivered' AND CAST(placed_ts AS DATE) BETWEEN @start_ds AND @end_ds
GROUP BY ALL
```
SQLMesh tracks which date intervals are done, so a missed day is backfilled automatically and a rerun does not double count. Real output from [sqlmesh_demo.py](project/orchestrators/sqlmesh_demo.py):
```
sqlmesh prod plan: new models ['daily_city', 'orders', 'top_restaurants']; daily_city rows=75 days 2026-12-01..2026-12-15
sqlmesh dev plan: change categories {'top_restaurants': 'BREAKING', 'daily_city': 'NON_BREAKING'}
```
The demo changes `top_restaurants`' logic (breaking) and adds a column to `daily_city` (non-breaking), and SQLMesh classifies both correctly.

Gotchas we hit: naming the DuckDB file `sqlmesh.duckdb` clashes with SQLMesh's own `sqlmesh` state schema (renamed to `foodrun_mesh.duckdb`); a prod plan does not accept an end date; set `disable_anonymized_analytics: true` in `config.yaml` if you do not want usage data sent.

## 7. dbt Core, dbt Fusion and SQLMesh
| | dbt Core (Ch 17) | dbt Fusion engine | SQLMesh |
|---|---|---|---|
| What | The open-source Python dbt | dbt Labs' new engine rewritten in Rust | Open-source alternative from Tobiko Data (bought by Fivetran in 2025; Fivetran and dbt Labs also announced a merger in 2025) |
| SQL understanding | Jinja templates, SQL is text | Parses and type-checks SQL; errors before the warehouse sees it; faster parsing | Parses SQL (sqlglot); column-level lineage; breaking-change detection |
| Status (Dec 2026) | Stable (1.x) | Public beta since May 2025, on the path to GA for a growing list of adapters: check the release page before using it | Stable, 0.x versions |
| Incremental | You write `is_incremental()` logic | Same project format as dbt | Interval tracking built in |
| Use when | Default choice, biggest community and jobs market | You are on dbt Cloud or a supported adapter and want speed and earlier errors | You want plans, virtual dev environments and safer incrementals |

dbt Fusion is **NOT RUN here**. SQLMesh can also read a dbt project, which makes trying it on an existing project cheap.

## 8. How to choose (one minute)
"For a new data platform I'd look at how the team thinks. If they think in tables and want lineage and freshness, Dagster. If they write Python services and want something light, Prefect. If they want declarative config and event triggers, Kestra. If the company already runs Airflow or the cloud's managed Airflow, I'd stay on Airflow 3 and use its asset features. For SQL transforms, dbt is the safe default; I'd consider SQLMesh when incremental correctness and cheap dev environments matter more than ecosystem size."

## 9. Check yourself
- What is the difference between a task and an asset? Why does it matter for backfills?
- How does Dagster know `daily_city` depends on `orders`?
- What does SQLMesh do differently from dbt when you change a model that ten others depend on?

---

**Next:** [06: Enterprise ingestion: Excel, legacy files, SFTP, SAP and Salesforce](06-enterprise-ingestion-excel-legacy-sftp.md)

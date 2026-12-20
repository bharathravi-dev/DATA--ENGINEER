# 09: dbt with Databricks and Snowflake, Environments and Slim CI

> The same dbt project runs on any adapter; only `profiles.yml` and a few configs change. Production dbt also needs separate environments, a CI job per pull request, and a deploy job. This lesson covers both.

## What you'll learn
- Profiles and targets for Snowflake, Databricks and BigQuery
- Adapter-specific configs (Delta/liquid clustering on Databricks, clustering/transient/warehouse on Snowflake)
- dev / ci / prod environments and how schemas are separated
- Slim CI with `state:modified+`, `--defer` and zero-copy clones
- How dbt is scheduled (dbt Cloud, Airflow, Databricks Workflows)

**Lab:** [project/labs/lab_09_environments_slim_ci.py](project/labs/lab_09_environments_slim_ci.py) · output [results/labs/lab_09_environments_slim_ci.txt](project/results/labs/lab_09_environments_slim_ci.txt)

---

## 1. Profiles for real warehouses (⚠️ NOT RUN: examples from adapter docs)
```yaml
# ~/.dbt/profiles.yml
foodrun:
  target: dev
  outputs:
    dev:                                       # Snowflake, each developer builds in their own schema
      type: snowflake
      account: "{{ env_var('SNOWFLAKE_ACCOUNT') }}"
      user: "{{ env_var('SNOWFLAKE_USER') }}"
      authenticator: snowflake_jwt            # key-pair auth for automation; externalbrowser for humans
      private_key_path: "{{ env_var('SNOWFLAKE_PRIVATE_KEY_PATH') }}"
      role: transformer
      warehouse: elt_wh
      database: foodrun_dev
      schema: "dbt_{{ env_var('USER') }}"
      threads: 8
    prod_databricks:                           # Databricks SQL warehouse with Unity Catalog
      type: databricks
      host: "{{ env_var('DATABRICKS_HOST') }}"
      http_path: "{{ env_var('DATABRICKS_HTTP_PATH') }}"   # /sql/1.0/warehouses/<id>
      token: "{{ env_var('DBT_ENV_SECRET_DATABRICKS_TOKEN') }}"   # or OAuth / service principal
      catalog: foodrun
      schema: marts
      threads: 8
    prod_bigquery:
      type: bigquery
      method: service-account
      keyfile: "{{ env_var('BQ_KEYFILE') }}"
      project: foodrun-prod
      dataset: marts
      location: asia-south1
      maximum_bytes_billed: 1000000000000      # cost guard (lesson 02)
```
Install the adapter you need: `pip install dbt-snowflake`, `dbt-databricks`, `dbt-bigquery`, `dbt-redshift`, `dbt-fabric`.

## 2. Adapter-specific model configs
```sql
-- Databricks: Delta table, liquid clustering, merge on a unique key
{{ config(materialized='incremental', incremental_strategy='merge', unique_key='order_id',
          file_format='delta', liquid_clustered_by=['order_date', 'restaurant_city']) }}

-- Snowflake: clustering key, transient table, a bigger warehouse just for this model
{{ config(materialized='table', cluster_by=['order_date', 'restaurant_city'], transient=true,
          snowflake_warehouse='elt_wh_large') }}

-- BigQuery: partitioning and clustering, partition-replacement incremental
{{ config(materialized='incremental', incremental_strategy='insert_overwrite',
          partition_by={'field': 'order_date', 'data_type': 'date'}, cluster_by=['restaurant_city']) }}
```
⚠️ VERIFY config names against the current adapter docs (they change between versions, e.g. Databricks `liquid_clustered_by`).

On Databricks, dbt models are Delta tables in Unity Catalog, so everything from Chapter 7 (time travel, OPTIMIZE, Z-order/liquid clustering) applies; `dbt-databricks` can also run Python models on clusters. On Snowflake, dbt Python models run in Snowpark.

## 3. Environments
| Environment | Who | Where it builds | Data |
|---|---|---|---|
| dev | each developer | `foodrun_dev.dbt_alice_*` | prod clone or a sample (`target.name == 'dev'` limits) |
| ci | a pull request | `foodrun_ci.pr_123_*`, dropped after | prod clone; only changed models are built |
| prod | the deploy job | `foodrun.marts` | real |

- Separation comes from the target's database/schema plus `generate_schema_name` (lesson 08). Same code, different target.
- Credentials: environment variables or a secret manager, never in git (`env_var` names starting `DBT_ENV_SECRET_` are masked in logs).
- Production runs as a **service account / role** with write access only to its schemas.

## 4. Slim CI (what lab 09 runs)
In a project with 500 models, building everything on every pull request takes hours and costs money. Slim CI builds only what changed:
1. Keep the `manifest.json` from the last production run (the "state").
2. `dbt ls --select state:modified+ --state prod_state` compares the PR's project with it. Lab 09 (the PR adds `avg_order_value` to the mart):
   ```
   foodrun.marts.mart_city_daily_revenue
   foodrun.assert_mart_revenue_matches_orders
   foodrun.marts.dbt_utils_style_unique_combination_mart_city_daily_revenue_order_date__city
   exposure:foodrun.city_ops_dashboard
   ```
3. Give CI a copy of prod to build in. Lab: copy the DuckDB file. Snowflake: `CREATE DATABASE foodrun_ci CLONE foodrun` (zero-copy, seconds). BigQuery: table clones. Databricks: shallow clones.
4. `dbt build --select state:modified+ --defer --state prod_state --target ci`: `--defer` makes `ref()` to unchanged, unbuilt models point at production, so CI doesn't rebuild parents:
   ```
   1 of 4 OK created sql table model marts.mart_city_daily_revenue ................ [OK 15 in 0.11s]
   4 of 4 PASS dbt_utils_style_unique_combination_mart_city_daily_revenue_order_date__city  [PASS in 0.06s]
   3 of 4 PASS assert_mart_revenue_matches_orders ................................. [PASS in 0.07s]
   prod mart has avg_order_value? False
   ci   mart has avg_order_value? True
   ```
A typical GitHub Actions CI job (⚠️ NOT RUN, Chapter 19 builds real CI):
```yaml
on: pull_request
jobs:
  dbt-ci:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pip install dbt-snowflake
      - run: aws s3 cp s3://foodrun-dbt-artifacts/prod/manifest.json prod_state/manifest.json
      - run: dbt deps && dbt build --select state:modified+ --defer --state prod_state --target ci
        env: {SNOWFLAKE_ACCOUNT: ..., DBT_ENV_SECRET_KEY: "${{ secrets.SNOWFLAKE_KEY }}"}
```
Add SQL linting (SQLFluff), `dbt parse` and unit tests to the same job. dbt Cloud has this built in ("CI jobs" with deferral).

## 5. Scheduling dbt in production
| Option | Notes |
|---|---|
| dbt Cloud jobs | Simplest: scheduler, CI, docs, logs, alerts; paid per seat/run ⚠️ VERIFY |
| Airflow | `BashOperator("dbt build")`, the dbt Cloud provider, or **Astronomer Cosmos** (renders each dbt model as an Airflow task) (Chapter 16 lesson 12) |
| Databricks Workflows | a "dbt task" type runs dbt on a SQL warehouse |
| Dagster | software-defined assets map 1:1 to dbt models |

Production pattern: `dbt source freshness` → `dbt build` (fail = stop and alert) → upload `manifest.json`/`run_results.json` (state for slim CI, observability) → notify downstream (asset/dataset events).

## 6. Bigger projects
- **Model access and groups** (`access: private | protected | public`), **contracts** and **model versions** let teams publish stable interfaces.
- **dbt Mesh**: several projects reference each other's public models (cross-project `ref`).
- **Semantic layer (MetricFlow)**: define metrics once in YAML; BI tools query metrics, not raw SQL.

## 7. Interview answer
> "The project is warehouse-agnostic; profiles.yml targets point to Snowflake, Databricks or BigQuery, and adapter configs set things like clustering or Delta options. I separate dev, CI and prod by database and schema, with service credentials from a secret store. CI is slim: compare against prod's manifest, build state:modified+ with --defer into a zero-copy clone, run tests and linting. Production runs freshness checks, then dbt build from an orchestrator, and stores the artifacts for the next CI run and for observability."

---

**Next:** [10: Ingestion Tools: Fivetran, Airbyte, AWS Glue, Azure Data Factory](10-ingestion-tools.md)

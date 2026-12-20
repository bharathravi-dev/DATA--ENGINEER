# Chapter 17: Modern Data Stack, dbt & Cloud Warehouses ➕

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-17-modern-data-stack-dbt--cloud-warehouses) (Phase 3, not in the course but very common in job descriptions ➕).
> Previous: [Chapter 16: Orchestration with Airflow](../chapter-16-airflow-orchestration/README.md) · Next: [Chapter 18: Cloud Platform](../chapter-18-cloud-platforms/README.md)
>
> **Before you start:** Finish Ch 16 and Ch 4 (star schemas and SCDs). Needs Python, dbt and DuckDB; no cloud account.

## Why this chapter matters
- **"dbt + Snowflake/BigQuery" appears in a large share of data engineering job posts.** Many teams do most transformation as SQL in the warehouse.
- **Warehouse cost is a top concern for architects.** A missing partition filter or an idle warehouse can cost more than the team's salaries.
- **dbt is where analytics engineering meets software engineering**: version control, tests, code review, CI, environments.

## How this chapter is organised
The dbt labs run on a **real dbt-core project with DuckDB as the warehouse**, so everything is local and free; the same project runs on Snowflake, BigQuery or Databricks by changing `profiles.yml` (lesson 09). Cloud-warehouse lessons use local stand-ins (Parquet pruning, a cost calculator, SQL translation) and mark cloud-only SQL ⚠️ NOT RUN. Labs ran on 2026-12-15; outputs in [project/results/](project/results/).

| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [01-snowflake.md](01-snowflake.md) ⭐ | Architecture, micro-partitions, clustering, Time Travel, cloning, Streams/Tasks, Snowpipe, cost | lab 01 | 1 hr |
| [02-bigquery.md](02-bigquery.md) ⭐ | Slots, on-demand vs editions, partitioning and clustering, cost guards | lab 02 | 45 min |
| [03-redshift-synapse-fabric.md](03-redshift-synapse-fabric.md) | Redshift dist/sort keys, Synapse pools, Fabric and OneLake, porting SQL | lab 03 | 45 min |
| [04-dbt-models-sources-ref.md](04-dbt-models-sources-ref.md) ⭐ | Project layout, sources, ref(), layers, selectors, compiled SQL | lab 04 | 1 hr |
| [05-materializations.md](05-materializations.md) ⭐⭐ | View, table, incremental, ephemeral; strategies; incremental bugs | lab 05 | 1 hr |
| [06-tests-docs.md](06-tests-docs.md) ⭐ | Generic, custom, singular and unit tests; store_failures; freshness; docs and exposures | lab 06 | 1 hr |
| [07-snapshots.md](07-snapshots.md) ⭐ | SCD2 snapshots, strategies, point-in-time joins | lab 07 | 45 min |
| [08-jinja-macros.md](08-jinja-macros.md) | Jinja, macros, run-operation, vars, packages | lab 08 | 45 min |
| [09-dbt-databricks-snowflake-ci.md](09-dbt-databricks-snowflake-ci.md) ⭐⭐ | Profiles for cloud warehouses, adapter configs, environments, slim CI | lab 09 | 1 hr |
| [10-ingestion-tools.md](10-ingestion-tools.md) | Fivetran, Airbyte, Glue, DMS, ADF; sync modes and their blind spots | lab 10 | 45 min |
| [11-mini-project-foodrun-warehouse.md](11-mini-project-foodrun-warehouse.md) ⭐⭐ | **Mini project:** two syncs, verified marts, bad data stopped, idempotent reruns | project | 2 hrs |
| [16-whats-new-2026.md](16-whats-new-2026.md) | 2026 updates: Snowflake Iceberg v3, Openflow, Datastream, Semantic View Autopilot, CoCo; dbt Fusion status | | 20 min |
| [12-exercises.md](12-exercises.md) | 24 exercises | | |
| [13-solutions.md](13-solutions.md) | Solutions (10 checked by a script) | | |
| [14-interview-questions.md](14-interview-questions.md) | 26 interview questions + rapid-fire | | |
| [15-practice-plan-and-checklist.md](15-practice-plan-and-checklist.md) | 6-day plan and roadmap checklist | | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate` (a separate venv: dbt pins its own dependencies)
2. `pip install -r requirements.txt`
3. `./run_labs.sh` (all 10 labs, ~1 min) or `./run_labs.sh 05` for one.
4. `./run_local.sh` runs the mini project and the 6 tests.
5. Work with dbt directly: `cd foodrun_dbt && export DBT_PROFILES_DIR=. FOODRUN_DUCKDB=../work/foodrun.duckdb && dbt build`, then `dbt docs generate && dbt docs serve`.
6. Look inside the warehouse: `duckdb work/foodrun.duckdb` (DuckDB CLI) or `python -c "import duckdb; print(duckdb.connect('work/foodrun.duckdb').sql('from marts.mart_city_daily_revenue limit 5'))"`.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 1: window functions, MERGE (L10, L12) | Ch 18: Snowflake/BigQuery/Databricks on a chosen cloud |
| Ch 4: star schema, SCD types (L07) | Ch 19: CI/CD for dbt, infrastructure as code for warehouses |
| Ch 7: Delta Lake, medallion layers, time travel | Ch 20: data quality, contracts, lineage, observability |
| Ch 14: CDC and late data | Ch 22, 25: warehouse vs lakehouse architecture choices |
| Ch 16: running dbt from Airflow | Ch 26: cost and performance as non-functional requirements |

## Key references
| Resource | Why |
|---|---|
| [dbt docs](https://docs.getdbt.com/docs/introduction) | Everything dbt: models, tests, snapshots, Jinja, CI |
| [dbt best practices guide](https://docs.getdbt.com/best-practices/how-we-structure/1-guide-overview) ⚠️ VERIFY URL | The staging / intermediate / marts convention |
| [dbt-duckdb adapter](https://github.com/duckdb/dbt-duckdb) | The local adapter used here |
| [Snowflake docs: key concepts](https://docs.snowflake.com/en/user-guide/intro-key-concepts) | Architecture, micro-partitions, warehouses |
| [BigQuery docs: partitioned and clustered tables](https://cloud.google.com/bigquery/docs/partitioned-tables) | Table design and cost |
| [Amazon Redshift best practices](https://docs.aws.amazon.com/redshift/latest/dg/best-practices.html) | Distribution, sort keys |
| [Microsoft Fabric docs](https://learn.microsoft.com/en-us/fabric/) | OneLake, Lakehouse, Warehouse |
| *The Data Warehouse Toolkit* (Kimball) and *Fundamentals of Data Engineering* (Reis & Housley) | Modelling and the modern data stack |

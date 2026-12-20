# Chapter 32: Snowflake for Data Engineers

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md) (cloud warehouses). Added after the [course gap report](../../COURSE_GAP_REPORT.md).
> Previous: [Chapter 31: End-to-end Capstone](../chapter-31-end-to-end-capstone/README.md) · Next: [Chapter 33: GCP Deep Dive](../chapter-33-gcp-deep-dive/README.md)
>
> **Before you start:** Do this alongside Ch 17. Needs Python; fakesnow and Snowpark local testing stand in for Snowflake, so no account is needed.

## Why this chapter matters
- Snowflake is one of the three platforms most data engineering job posts name (with Databricks and BigQuery). Ch 17 used it only as a dbt target; this chapter is the platform itself.
- Interviews go past SQL: "how is it billed?", "why is this query slow?", "design roles for 40 people", "stream + task or dynamic table?", "Snowflake or Databricks?".
- Architects get asked about cost and governance more than features. Lessons 07 and 08 are about exactly that.

## How this chapter is organised
Lessons 01–05 build a pipeline the Snowflake way: architecture, loading, JSON, MERGE/SCD2, then streams, tasks and dynamic tables. 06–09 are what makes it production grade: performance, cost, security and time travel/cloning/sharing. 10–12 cover Snowpark, the 2025–2026 features (Cortex AI, Iceberg, Openflow) and how Snowflake compares with Databricks and BigQuery. The mini project ties it together.

| File | What you'll learn | Time |
|---|---|---|
| [01-snowflake-architecture.md](01-snowflake-architecture.md) ⭐ | Storage, compute, cloud services; micro-partitions; editions | 45 min |
| [02-loading-data.md](02-loading-data.md) ⭐⭐ | Stages, COPY INTO, rerun safety, Snowpipe, streaming | 1 hr |
| [03-semi-structured-data.md](03-semi-structured-data.md) ⭐⭐ | VARIANT paths, FLATTEN, landing raw JSON | 45 min |
| [04-transformations-merge-qualify-scd2.md](04-transformations-merge-qualify-scd2.md) ⭐⭐⭐ | QUALIFY, rerun-safe MERGE, SCD2 | 1 hr |
| [05-streams-tasks-dynamic-tables.md](05-streams-tasks-dynamic-tables.md) ⭐⭐⭐ | Change processing inside Snowflake | 1 hr |
| [06-performance-and-pruning.md](06-performance-and-pruning.md) ⭐⭐⭐ | Pruning (4 vs 200 partitions), clustering, caches, sizing | 1 hr |
| [07-cost-and-finops.md](07-cost-and-finops.md) ⭐⭐⭐ | Credits, auto-suspend, sizes, resource monitors | 1 hr |
| [08-security-rbac-governance.md](08-security-rbac-governance.md) ⭐⭐⭐ | Role hierarchy, row access and masking policies | 1 hr |
| [09-time-travel-cloning-sharing.md](09-time-travel-cloning-sharing.md) ⭐⭐ | Time travel, fail-safe, zero-copy clones, data sharing | 45 min |
| [10-snowpark.md](10-snowpark.md) ⭐⭐ | DataFrames that run as SQL inside Snowflake | 45 min |
| [11-ai-iceberg-and-2026-features.md](11-ai-iceberg-and-2026-features.md) ⭐ | Cortex AI functions, Iceberg tables, Openflow | 30 min |
| [12-snowflake-vs-databricks-vs-bigquery.md](12-snowflake-vs-databricks-vs-bigquery.md) ⭐⭐ | Choosing a platform with trade-offs | 30 min |
| [13-mini-project-foodrun-on-snowflake.md](13-mini-project-foodrun-on-snowflake.md) ⭐⭐⭐ | **Mini project:** FoodRun orders on Snowflake, end to end | 3–4 hrs |
| [14-exercises.md](14-exercises.md) | 12 exercises | |
| [15-solutions.md](15-solutions.md) | Solutions (6 checked by code) | |
| [16-interview-questions.md](16-interview-questions.md) | 35 questions + rapid fire | |
| [17-practice-plan-and-checklist.md](17-practice-plan-and-checklist.md) | 2-week plan and checklist | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` (fakesnow, Snowflake connector, Snowpark, DuckDB, pandas, pytest).
2. `./run_local.sh` runs every lab, the mini project, the solutions and 9 tests in about a minute, with no Snowflake account. Outputs go to `results/`.
3. Optional: with a 30-day trial account, run `project/snowflake_sql/00`–`11` in a Snowsight worksheet (see its README), then drop everything.

**How the labs run without Snowflake:** [fakesnow](https://github.com/tekumara/fakesnow) runs Snowflake SQL (stages, COPY, VARIANT, FLATTEN, QUALIFY, MERGE, CLONE) on DuckDB through the real Python connector, and Snowpark has a local testing mode. Features with no local equivalent (streams, tasks, time travel, policies, credits, micro-partitions) are simulated in Python to show the rules, and the real SQL is in `snowflake_sql/`, marked **not run here**.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 1: SQL, window functions, MERGE | Ch 33–34: BigQuery and Fabric, the other two big warehouses |
| Ch 4: SCD2 and dimensional modeling | Ch 36: AI functions inside the warehouse |
| Ch 17: dbt on a cloud warehouse | Ch 37: real-cloud labs |
| Ch 25: lakehouse and Iceberg | |
| Ch 26: cost and security as requirements | |
| Ch 31: write-audit-publish (here with CLONE + SWAP) | |

## Key references
| Resource | Why |
|---|---|
| [Snowflake key concepts and architecture](https://docs.snowflake.com/en/user-guide/intro-key-concepts) | Lesson 01 |
| [Loading data overview](https://docs.snowflake.com/en/user-guide/data-load-overview) | Lesson 02 |
| [Streams](https://docs.snowflake.com/en/user-guide/streams-intro), [tasks](https://docs.snowflake.com/en/user-guide/tasks-intro), [dynamic tables](https://docs.snowflake.com/en/user-guide/dynamic-tables-about) | Lesson 05 |
| [Micro-partitions and clustering](https://docs.snowflake.com/en/user-guide/tables-clustering-micropartitions) | Lesson 06 |
| [Understanding compute cost](https://docs.snowflake.com/en/user-guide/cost-understanding-compute) | Lesson 07 |
| [Access control overview](https://docs.snowflake.com/en/user-guide/security-access-control-overview) | Lesson 08 |
| [Time travel](https://docs.snowflake.com/en/user-guide/data-time-travel) | Lesson 09 |
| [Snowpark Python](https://docs.snowflake.com/en/developer-guide/snowpark/python/index) | Lesson 10 |
| [Release notes 2026](https://docs.snowflake.com/en/release-notes/new-features-2026) | Lesson 11 |
| [fakesnow](https://github.com/tekumara/fakesnow) | How the labs run locally |

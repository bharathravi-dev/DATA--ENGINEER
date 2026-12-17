# Chapter 17 project: dbt and cloud warehouses

Labs and the mini project for [Chapter 17](../README.md).

```
project/
  ingest.py                 stand-in for an ingestion tool: day1 / day2 / bad syncs into raw.* of work/foodrun.duckdb
  common.py                 helpers: run dbt, ingest, query DuckDB, reset the warehouse
  foodrun_dbt/              the dbt project (sources, staging, intermediate, marts, snapshot, seeds, macros, tests)
    profiles.yml            dev (work/foodrun.duckdb) and ci (work/ci.duckdb) targets, DuckDB adapter
  labs/lab_01..10_*.py      one lab per lesson
  mini_project.py           two syncs, verification against Python, bad data, idempotent rerun
  tests/                    6 pytest tests (separate DuckDB under work/test/)
  solutions/solutions.py    runnable checks for 10 exercise solutions (works on a copy of the project)
  results/                  outputs from 2026-12-15
  work/                     DuckDB files, Parquet files, copies (git-ignored)
```
Tested with dbt-core 1.12.8, dbt-duckdb 1.12.0, DuckDB, pyarrow, sqlglot 30.40, Python 3.13 (check yours with `dbt --version`).

The dbt project reads `FOODRUN_DUCKDB` (database path) and `DBT_PROFILES_DIR` (where profiles.yml is); `common.py` sets both. Anonymous usage tracking is turned off in `dbt_project.yml`.

Debugging: compiled SQL is in `foodrun_dbt/target/compiled/`, the statements dbt ran in `foodrun_dbt/target/run/`, logs in `foodrun_dbt/logs/dbt.log`. Failing test rows are in schema `test_failures`.

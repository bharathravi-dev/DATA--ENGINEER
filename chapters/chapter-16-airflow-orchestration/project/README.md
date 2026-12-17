# Chapter 16 project: Airflow

Labs and the mini project for [Chapter 16](../README.md).

```
project/
  airflow_env.sh            AIRFLOW_HOME=work/airflow, DAGs folder, lab Variables/Connections as env vars (source it)
  start_airflow.sh          airflow standalone in the background (scheduler, dag-processor, triggerer, api-server)
  stop_airflow.sh [--clean]
  dags/                     l02..l11 lesson DAGs, foodrun_daily_orders.py (mini project), foodrun_lib.py (helpers)
  dags_examples/            cloud/dbt operator reference (NOT RUN, not parsed)
  labs/lab_01..11_*.py      drive the DAGs through the REST API and print results
  common.py                 REST helpers (trigger, wait, backfill, task states)
  mini_project.py           operate the mini project pipeline end to end
  tests/                    8 tests: DAG integrity + helper unit tests
  results/                  outputs from 2026-12-15
  work/                     Airflow DB/logs, landing files, DuckDB warehouse (git-ignored)
```
Tested with Airflow 3.4.1 (Python 3.13), duckdb, LocalExecutor on SQLite (fine for learning; production uses Postgres).

Debugging: `source airflow_env.sh` then `airflow dags list-import-errors`, `airflow dags test <dag_id> 2026-03-02`, `airflow tasks test <dag_id> <task_id> 2026-03-02`. Logs: `work/airflow/logs/` and `work/airflow/standalone.log`.

SQLite allows one writer at a time, so the REST helpers retry when the API answers 503 "could not acquire a database lock".

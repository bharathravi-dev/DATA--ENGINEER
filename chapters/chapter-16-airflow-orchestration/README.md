# Chapter 16: Orchestration with Airflow ⭐

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-16-orchestration-with-airflow-) (Phase 3, covered in the course 🎓 plus deep-dive topics ➕).
> Previous: [Chapter 15: NoSQL](../chapter-15-nosql-cassandra/README.md) · Next: [Chapter 17: Modern Data Stack, dbt & Cloud Warehouses](../chapter-17-dbt-cloud-warehouses/README.md)
>
> **Before you start:** Finish Ch 14 and Ch 7 (and Ch 3 for shell and cron). Needs Airflow in its own venv on Python 3.11 or newer.

## Why this chapter matters
- **Airflow is the most requested orchestrator in data engineering jobs.** It runs the schedules, dependencies, retries and backfills of most batch platforms.
- **Orchestration mistakes cause the worst incidents.** Duplicate loads, silent gaps, and pipelines that "ran" for the wrong day all come from it.
- **Interviews test the tricky parts.** Logical dates, catchup, idempotent backfills, sensors vs deferrable operators, and executors.

## How this chapter is organised
Every lab runs on a **real Airflow 3.4 on your machine**: scheduler, dag-processor, triggerer and api-server, started by one script. Lab scripts drive it through the REST API and print what happened. DAGs are in [project/dags/](project/dags/), one per lesson. Labs ran on 2026-12-15; outputs in [project/results/](project/results/).

| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [01-airflow-architecture.md](01-airflow-architecture.md) ⭐ | Components, Airflow 2 vs 3, local setup | lab 01 | 45 min |
| [02-dags-tasks-operators.md](02-dags-tasks-operators.md) ⭐ | DAGs, operators, dependencies, trigger rules, branching | lab 02 | 1 hr |
| [03-scheduling-catchup.md](03-scheduling-catchup.md) ⭐⭐ | Cron, timetables, logical date vs data interval, catchup, timezones | lab 03 | 1 hr |
| [04-xcom-variables-connections.md](04-xcom-variables-connections.md) | XComs, Variables, Connections, secrets, Jinja | lab 04 | 45 min |
| [05-sensors-deferrable.md](05-sensors-deferrable.md) | Poke, reschedule, deferrable, timeouts | lab 05 | 45 min |
| [06-taskflow-api.md](06-taskflow-api.md) | `@dag`, `@task`, multiple_outputs, task groups | lab 06 | 30 min |
| [07-dynamic-task-mapping.md](07-dynamic-task-mapping.md) | `expand`, `partial`, `expand_kwargs` | lab 07 | 30 min |
| [08-retries-slas-alerting.md](08-retries-slas-alerting.md) | Retries, callbacks, timeouts, Deadline Alerts | lab 08 | 45 min |
| [09-backfills-idempotency.md](09-backfills-idempotency.md) ⭐⭐ | Idempotent tasks, Airflow 3 backfills, clearing | lab 09 | 1 hr |
| [10-executors.md](10-executors.md) | Local/Celery/Kubernetes/Edge, pools and concurrency | lab 10 | 45 min |
| [11-assets-data-aware-scheduling.md](11-assets-data-aware-scheduling.md) | Assets, outlets, AND/OR schedules | lab 11 | 30 min |
| [12-triggering-external-jobs.md](12-triggering-external-jobs.md) | Databricks, EMR, Glue, dbt, Kubernetes operators | reference DAG | 30 min |
| [13-managed-airflow.md](13-managed-airflow.md) | MWAA, Composer, Astronomer, alternatives | | 30 min |
| [14-mini-project-foodrun-daily.md](14-mini-project-foodrun-daily.md) ⭐⭐ | **Mini project:** production-shaped DAG, backfill, bad file, deferred wait, idempotent rerun, verified | project | 2 hrs |
| [15-exercises.md](15-exercises.md) | 22 exercises | | |
| [16-solutions.md](16-solutions.md) | Solutions | | |
| [17-interview-questions.md](17-interview-questions.md) | 25 interview questions + rapid-fire | | |
| [18-practice-plan-and-checklist.md](18-practice-plan-and-checklist.md) | 6-day plan and roadmap checklist | | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate`
2. `pip install "apache-airflow==3.4.1" --constraint https://raw.githubusercontent.com/apache/airflow/constraints-3.4.1/constraints-3.13.txt` (use your Python version in the URL: 3.11–3.14 ⚠️ VERIFY), then `pip install -r requirements.txt`.
3. `./run_labs.sh` (starts Airflow in the background, runs all 11 labs, ~6 min) or `./run_labs.sh 09`. UI at http://localhost:8080, no login (local only).
4. `./run_local.sh` runs the DAG tests and the mini project.
5. `./stop_airflow.sh` when done (`--clean` to reset everything).

## Where this connects
| Earlier | Later |
|---|---|
| Ch 3: cron, shell | Ch 17: dbt runs orchestrated by Airflow |
| Ch 7: Delta MERGE / replaceWhere (idempotent writes) | Ch 18: Databricks Workflows, ADF, Step Functions |
| Ch 12: spark-submit, job configs, incremental loads | Ch 19: CI for DAGs, deployments |
| Ch 14: streaming jobs scheduled with availableNow | Ch 20: data quality gates, lineage (OpenLineage), freshness |

## Key references
| Resource | Why |
|---|---|
| [Apache Airflow docs](https://airflow.apache.org/docs/apache-airflow/stable/) | Concepts, configuration, CLI |
| [Upgrading to Airflow 3](https://airflow.apache.org/docs/apache-airflow/stable/installation/upgrading_to_airflow3.html) ⚠️ VERIFY URL | Airflow 2 → 3 changes |
| [Airflow REST API](https://airflow.apache.org/docs/apache-airflow/stable/stable-rest-api-ref.html) | What the labs call |
| [Providers index](https://airflow.apache.org/docs/#providers-packages-docs-apache-airflow-providers-index-html) | Databricks, Amazon, Google, Azure operators |
| [Astronomer Learn](https://www.astronomer.io/docs/learn/) | Practical guides (Cosmos for dbt) |
| *Data Pipelines with Apache Airflow*, 2nd ed. (Manning) | The standard book ⚠️ VERIFY edition covers Airflow 3 |

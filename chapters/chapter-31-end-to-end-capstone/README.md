# Chapter 31: End-to-end Capstone: the FoodRun Orders Platform

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md) (capstone). Added after the [course gap report](../../COURSE_GAP_REPORT.md).
> Previous: [Chapter 30: BI, Reporting & Dashboards](../chapter-30-bi-reporting-dashboards/README.md) · Next: [Chapter 32: Snowflake](../chapter-32-snowflake/README.md)
>
> **Before you start:** Start after Ch 20; the capstone joins up Ch 13, 19, 26 and 28. Needs Python, Java 17+ and Docker (Postgres, Kafka, Kafka Connect with Debezium); the 7-day demo takes about 10 minutes.

## Why this chapter matters
- Every earlier chapter taught one piece. Jobs, and interviews, want to know you can **connect them**: get data out of a live database without losing changes, land it safely, model it, check it, schedule it, show it, and recover when something breaks.
- This capstone does all of that on your laptop with real tools: **Postgres, Debezium, Kafka, Spark Structured Streaming, Delta Lake, dbt, Airflow**, a quality gate, a dashboard, CI and failure drills.
- It's built to be your **main interview story**: real numbers, real trade-offs (four ADRs), and three outages you caused and fixed.

## What you build
```
Postgres ─WAL─► Debezium ─► Kafka ─► Spark (availableNow) ─► Delta bronze ─► silver (MERGE, SCD2, quarantine)
apps ──────────────────────► Kafka ┘                                         │
Ratings API ─ paged pull, watermark ───────────────────────────────────────►┘
                         silver ─► dbt marts (DuckDB) ─► quality gate ─► ops dashboard   (Airflow, 06:00 IST)
```
Results from a full 7-day run: every business day reconciles with Postgres to the paisa (e.g. Dec 7: 177 orders, ₹107,240.47), 26 dbt nodes pass, 10 unit + 3 end-to-end tests pass, the Airflow DAG runs 7/7 tasks, and all three failure drills recover with no data loss.

## How this chapter is organised
| File | What you'll learn | Time |
|---|---|---|
| [01-capstone-brief-and-architecture.md](01-capstone-brief-and-architecture.md) ⭐⭐ | Requirements → architecture; why each tool | 30 min |
| [02-local-stack-docker-compose.md](02-local-stack-docker-compose.md) ⭐⭐ | Postgres, Kafka KRaft, Kafka Connect + Debezium in Compose | 45 min |
| [03-sources-and-cdc.md](03-sources-and-cdc.md) ⭐⭐⭐ | The simulated app, Debezium events, CDC risks, messy clickstream | 1 hr |
| [04-bronze-streaming-ingestion.md](04-bronze-streaming-ingestion.md) ⭐⭐ | Kafka → Delta with `availableNow`, exactly-once | 45 min |
| [05-api-ingestion.md](05-api-ingestion.md) ⭐⭐ | Paging, 429 retries, watermark with overlap | 30 min |
| [06-silver-cdc-merge-scd2.md](06-silver-cdc-merge-scd2.md) ⭐⭐⭐ | LSN-guarded MERGE, SCD2 staged MERGE, dedupe, quarantine | 1.5 hrs |
| [07-warehouse-with-dbt.md](07-warehouse-with-dbt.md) ⭐⭐⭐ | Star schema, point-in-time join, incremental model, tests | 1 hr |
| [08-data-quality-gates.md](08-data-quality-gates.md) ⭐⭐⭐ | Reconciliation, freshness, volume, blocking vs warning, WAP | 45 min |
| [09-orchestration-airflow.md](09-orchestration-airflow.md) ⭐⭐ | The Airflow 3 DAG, retries, backfill, idempotency | 45 min |
| [10-serving-ops-dashboard.md](10-serving-ops-dashboard.md) ⭐ | KPIs plus data-check and run panels | 20 min |
| [11-testing-and-ci-cd.md](11-testing-and-ci-cd.md) ⭐⭐ | Test pyramid, CI script, GitHub Actions, CD | 45 min |
| [12-observability-and-failure-drills.md](12-observability-and-failure-drills.md) ⭐⭐⭐ | Run log, alerts, replay / CDC-outage / API-outage drills | 1 hr |
| [13-taking-it-to-the-cloud.md](13-taking-it-to-the-cloud.md) ⭐⭐ | AWS / Azure / GCP / Databricks / Snowflake mapping, prod changes, cost | 45 min |
| [14-presenting-the-capstone.md](14-presenting-the-capstone.md) ⭐⭐⭐ | Resume bullets, 2-minute story, deep-dive answers, demo script | 45 min |
| [15-exercises.md](15-exercises.md) | 10 extensions | |
| [16-solutions.md](16-solutions.md) | Solutions (5 checked by code + a working write-audit-publish) | |
| [17-interview-questions.md](17-interview-questions.md) | 35 questions | |
| [18-practice-plan-and-checklist.md](18-practice-plan-and-checklist.md) | 3-week plan and checklist | |

Design docs: [architecture.md](project/docs/architecture.md) · [ADRs](project/docs/adr/) · [runbook.md](project/docs/runbook.md).

## How to use this chapter
1. You need Docker, Java 17+ and Python 3.11+. Then see [project/README.md](project/README.md): `pip install -r requirements.txt`, `./infra/up.sh`, `./run_demo.sh 7`.
2. Read the lessons in order while the demo runs; every output quoted in the lessons comes from `project/results/`.
3. Break it on purpose with `ops/drills.py`, then do the exercises.

## Where this connects
| Earlier chapters used here | |
|---|---|
| Ch 1 SQL, Ch 4 modeling (SCD2), Ch 6 lakehouse | Ch 8–11 Spark, Ch 13 Kafka, Ch 14 streaming + CDC |
| Ch 16 Airflow, Ch 17 dbt, Ch 19 CI/CD | Ch 20 data quality, Ch 26 NFRs, Ch 28 design docs and ADRs |
| Ch 29 interview playbook (tell this story) | Ch 30 dashboards |

## Key references
| Resource | Why |
|---|---|
| [Debezium PostgreSQL connector](https://debezium.io/documentation/reference/stable/connectors/postgresql.html) | Lessons 02–03 |
| [Structured Streaming + Kafka](https://spark.apache.org/docs/latest/streaming/structured-streaming-kafka-integration.html) | Lesson 04 |
| [Delta Lake MERGE and SCD2 example](https://docs.delta.io/latest/delta-update.html) | Lesson 06 |
| [dbt incremental models](https://docs.getdbt.com/docs/build/incremental-models) | Lesson 07 |
| [Airflow 3 docs](https://airflow.apache.org/docs/apache-airflow/stable/) | Lesson 09 |
| [Postgres logical replication](https://www.postgresql.org/docs/current/logical-replication.html) | Slots and publications |

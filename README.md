# DATA--ENGINEER

My study notes for becoming a data engineer, and later a **data engineering architect**. They start from zero and go all the way up. The notes follow my course's 3 phases and add everything the course doesn't cover.

## Start here

1. **Read the plan:** [DATA_ENGINEERING_ROADMAP.md](DATA_ENGINEERING_ROADMAP.md). Read its *Start Here*, *Level Ladder* and *Course Syllabus Coverage Map* sections first.
2. **Set up your laptop:** [Chapter 0 checklist](DATA_ENGINEERING_ROADMAP.md#chapter-0-prerequisites--software-setup-), in week 1.
3. **Study the foundations** alongside course Phase 1:

| # | Chapter | Open this | What's inside |
|---|---|---|---|
| 1 | SQL | [chapters/chapter-01-sql/](chapters/chapter-01-sql/README.md) | 19 lessons, in-browser SQL playground, [database handbook](chapters/chapter-01-sql/database-commands/) (SQL, NoSQL, vector, graph, time-series) |
| 2 | Python | [chapters/chapter-02-python/](chapters/chapter-02-python/README.md) | 22 lessons, mini ETL project |
| 3 | Linux, Shell & Git | [chapters/chapter-03-linux-shell/](chapters/chapter-03-linux-shell/README.md) | 21 lessons, shell pipeline project |
| 4 | Data Modeling | [chapters/chapter-04-data-modeling/](chapters/chapter-04-data-modeling/README.md) | 20 lessons, case studies |
| 5 | Big Data, Hadoop & Hive | [chapters/chapter-05-big-data-hadoop-hive/](chapters/chapter-05-big-data-hadoop-hive/README.md) | 13 lessons, MapReduce + Hive mini project, 50 interview questions |
| 6 | Databricks Platform | [chapters/chapter-06-databricks-platform/](chapters/chapter-06-databricks-platform/README.md) | 16 lessons, FoodRun lakehouse mini project (local PySpark + Databricks files), 32 exercises, 50 interview questions |

4. **Then follow the course** with the matching chapter. Every chapter from 7 on has the same shape: a README with a lesson table, numbered lessons, a mini project, exercises, solutions (some checked by code), interview questions and a practice plan with the roadmap checklist. The `project/` folder has runnable labs, and `./run_local.sh` runs its tests. Real outputs from a test run are in `project/results/`, so you can compare.

| # | Chapter | Open this | Mini project | Runs on your laptop with |
|---|---|---|---|---|
| 7 | Lakehouse, Delta Lake & File Formats | [chapter-07](chapters/chapter-07-lakehouse-delta-lake/README.md) | FoodRun Delta lakehouse from messy events; Project 1 guide | PySpark + Delta |
| 8 | Spark Architecture & Core | [chapter-08](chapters/chapter-08-spark-architecture-core/README.md) | A daily report launched with `spark-submit` four ways | PySpark |
| 9 | Spark DataFrames & SQL | [chapter-09](chapters/chapter-09-spark-dataframes-sql/README.md) | Messy CSV → quarantine → partitioned Parquet, 7 tests | PySpark |
| 10 | Semi-structured & Complex Data | [chapter-10](chapters/chapter-10-semi-structured-complex-data/README.md) | Nested events → Silver with a schema-drift report | PySpark |
| 11 | Spark Performance Tuning | [chapter-11](chapters/chapter-11-spark-performance-tuning/README.md) | A slow report with six mistakes, made 4× faster | PySpark |
| 12 | Spark on Cloud, APIs & Integrations | [chapter-12](chapters/chapter-12-spark-cloud-apis-integrations/README.md) | API + database → Delta, incremental; Project 2 guide and resume | PySpark, a mock API, SQLite |
| 13 | Kafka & Event Streaming | [chapter-13](chapters/chapter-13-kafka-event-streaming/README.md) | Order events with a crashing consumer, DLQ, exact totals | A real 3-node Kafka (script included) |
| 14 | Structured Streaming & CDC | [chapter-14](chapters/chapter-14-structured-streaming-cdc/README.md) | Kafka → Bronze/Silver/Gold with CDC, watermarks, restarts | PySpark + the Ch 13 Kafka |
| 15 | NoSQL (Cassandra, MongoDB, Redis) | [chapter-15](chapters/chapter-15-nosql-cassandra/README.md) | Order tracking, 125k writes, a node failure | A real 3-node Cassandra (script included) |
| 16 | Airflow | [chapter-16](chapters/chapter-16-airflow-orchestration/README.md) | A production-shaped DAG with backfill and reruns | Airflow standalone (own venv) |
| 17 | dbt & Cloud Warehouses | [chapter-17](chapters/chapter-17-dbt-cloud-warehouses/README.md) | Verified marts, bad data stopped by tests | dbt + DuckDB |
| 18 | Cloud Platforms | [chapter-18](chapters/chapter-18-cloud-platforms/README.md) | Event-driven S3 landing → curated Parquet + Glue | Local AWS and Azure emulators |
| 19 | DevOps for Data | [chapter-19](chapters/chapter-19-devops-for-data/README.md) | A release pipeline with security gates and approvals | Docker, Terraform |
| 20 | Data Quality, Governance & Observability | [chapter-20](chapters/chapter-20-data-quality-governance-observability/README.md) | Checks, quarantine, PII-safe Gold, lineage, erasure | Great Expectations, Soda, delta-rs |
| 21 | AI for Data Engineers (LLM, RAG) | [chapter-21](chapters/chapter-21-ai-for-data-engineers/README.md) | Eval-gated RAG ingestion on pgvector | Offline models, Docker for pgvector |
| 22 | System Design | [chapter-22](chapters/chapter-22-system-design/README.md) | A 45-minute mock design, checked by a script | Python, DuckDB |
| 23 | Production Scenarios | [chapter-23](chapters/chapter-23-production-scenarios/README.md) | 12 incidents broken on purpose and fixed | PySpark + Delta |
| 24 | DSA & Behavioral | [chapter-24](chapters/chapter-24-dsa-behavioral/README.md) | 43 problems tested against brute force; STAR stories | Python |
| 25 | Architecture Patterns | [chapter-25](chapters/chapter-25-architecture-patterns/README.md) | A decision pack with ADRs for an architecture review | Python, DuckDB, delta-rs, Iceberg |
| 26 | Non-functional Requirements | [chapter-26](chapters/chapter-26-non-functional-requirements/README.md) | FoodRun's NFR scorecard (some checks fail on purpose) | Python, DuckDB, delta-rs |
| 27 | Platform Engineering | [chapter-27](chapters/chapter-27-platform-engineering/README.md) | A golden-path CLI, Terraform + OPA policy gate, onboarding report | Python, delta-rs (Terraform and OPA optional) |
| 28 | Architect Skills | [chapter-28](chapters/chapter-28-architect-skills/README.md) | FoodRun design doc, 1k to 10M orders/day, with cost | Python + PyYAML |

Each chapter's `project/README.md` lists exactly what to install. Anything that needs a real cloud account is marked ⚠️ VERIFY or NOT RUN.

All practice data uses **FoodRun**, a made-up food-delivery app.

## The whole path

| Level | Roadmap chapters | Matches the course |
|---|---|---|
| 🟢 Beginner | 0–5: setup, SQL, Python, Linux, modeling, big data basics | Pre-requisites, start of Phase 1 |
| 🔵 Intermediate (job-ready) | 6–12: Databricks, Delta, Spark, tuning, cloud deployment; Projects 1 & 2; resume | Phase 1, Phase 2, Resume |
| 🟣 Advanced | 13–24: Kafka, streaming, Airflow, cloud tracks, DevOps, data quality, AI/RAG, interviews | Phase 3, plus extras |
| 🟠 Architect | 25–28: architecture patterns, non-functional requirements, platform engineering, leadership | Beyond the course |

## Status

| What | State |
|---|---|
| Roadmap Ch 0–28 (topic checklists) | ✅ Complete |
| Detailed notes, Ch 1–6 | ✅ Written |
| Detailed notes, Ch 7–28 | ✅ Written, with labs run locally on 2026-12-15 (cloud-only steps marked ⚠️ VERIFY or NOT RUN) |

[ADDITIONAL_SYLLABUS.md](ADDITIONAL_SYLLABUS.md) is a shorter list of only the topics the course doesn't cover. It uses its own chapter numbers; the roadmap's numbers are the master.

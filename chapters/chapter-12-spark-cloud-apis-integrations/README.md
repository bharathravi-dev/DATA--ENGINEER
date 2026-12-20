# Chapter 12: Spark on Cloud, APIs & Integrations

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-12-spark-on-cloud-apis--integrations) (Phase 2, covered in the course 🎓). Also covers **Project 2** and the **Part D resume checkpoint**.
> Previous: [Chapter 11: Spark Performance Tuning](../chapter-11-spark-performance-tuning/README.md) · Next: [Chapter 13: Kafka & Event Streaming](../chapter-13-kafka-event-streaming/README.md)
>
> **Before you start:** Finish Ch 11 (and Ch 7 for Delta). Needs Python, PySpark and Java 17 or 21; the mock API and SQLite come with the project.

## Why this chapter matters
- **Real pipelines start at someone else's system.** Partner APIs, operational databases, warehouses and message queues: getting data out of them reliably is most of a data engineer's week.
- **Interviewers test ingestion design.** "How would you load this API incrementally?", "how do you read a big table over JDBC?", "what happens if the job fails halfway?" are standard.
- **Cloud is where Spark runs in a job.** You need to talk about clusters, cost, spark-submit and orchestration on at least one cloud.

## How this chapter is organised
Everything that can run locally does: a mock partner API (pagination, auth, rate limits, failures), SQLite over real JDBC in place of Postgres/SQL Server, DuckDB in place of a warehouse, and real `spark-submit`. Cloud-only pieces (Databricks Workflows, ADF, Step Functions, Composer, connectors) are written out and syntax-checked but marked ⚠️ NOT RUN. Labs ran with PySpark 4.0.5 + Delta 4.0 on 2026-12-15; outputs in [project/results/](project/results/).

| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [01-spark-on-cloud-platforms.md](01-spark-on-cloud-platforms.md) | Databricks, EMR, Glue, Dataproc, Synapse, HDInsight, Fabric; cluster types | | 45 min |
| [02-cluster-sizing-and-cost.md](02-cluster-sizing-and-cost.md) ⭐ | Executors per node, cores from data size, cost per run, spot | lab 02 | 1 hr |
| [03-spark-submit.md](03-spark-submit.md) | Every flag, deploy modes, exit codes, packaging | lab 03 | 45 min |
| [04-cloud-orchestration.md](04-cloud-orchestration.md) | Databricks Workflows, ADF → Databricks, Step Functions + Glue/EMR, Composer | lab 04 | 1 hr |
| [05-reading-rest-apis.md](05-reading-rest-apis.md) ⭐ | Auth, pagination, rate limits, retries with backoff and jitter | lab 05 | 1 hr |
| [06-api-json-to-dataframes.md](06-api-json-to-dataframes.md) | Explicit schemas, raw bronze, parallel fetch with `mapPartitions` | lab 05 | 45 min |
| [07-incremental-api-loads.md](07-incremental-api-loads.md) ⭐⭐ | Watermark vs watermark + overlap; idempotent MERGE; when to save state | lab 07 | 1 hr |
| [08-jdbc-parallel-reads.md](08-jdbc-parallel-reads.md) ⭐⭐ | `partitionColumn`, bounds, predicates, pushdown, fetchsize, writes, type traps | lab 08 | 1 hr |
| [09-connectors-snowflake-kafka-cassandra-mongo.md](09-connectors-snowflake-kafka-cassandra-mongo.md) | Connector shapes, pushdown, warehouses | | 45 min |
| [10-writing-to-cloud-storage-and-warehouses.md](10-writing-to-cloud-storage-and-warehouses.md) | Cloud paths and identities, file layout, commits, stage + COPY | lab 10 | 45 min |
| [11-mini-project-api-and-jdbc-to-lakehouse.md](11-mini-project-api-and-jdbc-to-lakehouse.md) ⭐⭐ | **Mini project:** API + DB → bronze/silver/gold Delta, incremental, re-run safe, reconciled; 7 tests | project | 2 hrs |
| [12-project-2-production-grade.md](12-project-2-production-grade.md) | Project 2 checklist, repo layout, README that gets interviews | | 30 min |
| [13-resume-checkpoint.md](13-resume-checkpoint.md) | Part D: resume bullets, GitHub, LinkedIn, certification | | 30 min |
| [14-exercises.md](14-exercises.md) | 26 exercises | | |
| [15-solutions.md](15-solutions.md) | Solutions | | |
| [16-interview-questions.md](16-interview-questions.md) | 28 interview questions + scenarios | | |
| [17-practice-plan-and-checklist.md](17-practice-plan-and-checklist.md) | 5-day plan and roadmap checklist | | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` (Java 17 or 21). The first Spark start downloads the Delta and SQLite JDBC jars from Maven Central.
2. `./run_labs.sh` (or `./run_labs.sh 07`), then `./run_local.sh` for the mini project + tests (~1.5 min).
3. Play with the mock API directly: `python api/mock_partner_api.py`, then `curl -H "Authorization: Bearer test-token-123" "localhost:8765/v1/ratings?limit=2"`.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 2: Python requests, retries, config | Ch 13–14: Kafka sources, streaming ingestion, CDC (log-based instead of watermarks) |
| Ch 7: Delta MERGE, small files, OPTIMIZE | Ch 16: the same pipeline as an Airflow DAG |
| Ch 10: JSON schemas, drift | Ch 18: one cloud in depth (IAM, networking, storage) |
| Ch 11: broadcast, skew, sizing | Ch 19: CI/CD for jobs and orchestration definitions |

## Key references
| Resource | Why |
|---|---|
| [Spark: submitting applications](https://spark.apache.org/docs/latest/submitting-applications.html) | Lesson 03 |
| [Spark JDBC data source](https://spark.apache.org/docs/latest/sql-data-sources-jdbc.html) | Lesson 08 options |
| [Databricks Jobs API](https://docs.databricks.com/api/workspace/jobs) | Lesson 04 job JSON ⚠️ VERIFY URL |
| [Amazon States Language](https://states-language.net/spec.html) | Lesson 04 Step Functions |
| [Spark Kafka integration](https://spark.apache.org/docs/latest/structured-streaming-kafka-integration.html) | Lesson 09 |

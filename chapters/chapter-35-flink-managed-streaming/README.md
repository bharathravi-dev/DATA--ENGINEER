# Chapter 35: Apache Flink & Managed Streaming

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md) (streaming). Added after the [course gap report](../../COURSE_GAP_REPORT.md).
> Previous: [Chapter 34: Azure & Fabric Deep Dive](../chapter-34-azure-fabric-deep-dive/README.md) · Next: [Chapter 36: AI-Era Data Engineering](../chapter-36-ai-era-data-engineering/README.md)
>
> **Before you start:** Start after Ch 14 (and Ch 13 for Kafka). Needs Python 3.9 to 3.12 (PyFlink does not support 3.13), Docker and Java 17 or 21.

## Why this chapter matters
- Ch 13–14 covered Kafka and Spark Structured Streaming. Real-time platforms at product companies, delivery apps, fintechs and banks increasingly standardise on **Apache Flink** for stateful, event-time stream processing, and senior interviews go deep on watermarks, state, checkpoints and exactly-once.
- Flink SQL plus Flink CDC is now a common way to build **streaming lakehouses** (Paimon, Iceberg) without Kafka Connect.
- Architects get asked "Flink or Spark?", "how do you guarantee exactly-once?", "how do you upgrade a stateful job?" and "managed Flink or our own?".

## How this chapter is organised
Lessons 01–02 cover the runtime and the DataStream API. 03–05 are the core theory: time and windows, state and timers, checkpoints and exactly-once (on a real cluster with a crash). 06–07 are Flink SQL and CDC into a lakehouse. 08–10 cover operations, managed services and choosing an engine. The mini project builds FoodRun's live operations pipeline.

| File | What you'll learn | Time |
|---|---|---|
| [01-why-flink-and-architecture.md](01-why-flink-and-architecture.md) ⭐ | Where Flink fits, JobManager/TaskManager, slots, chaining, Flink 2.x | 45 min |
| [02-datastream-api.md](02-datastream-api.md) ⭐⭐ | Sources, key_by, reduce, execution plans, PyFlink vs Java | 1 hr |
| [03-time-watermarks-windows.md](03-time-watermarks-windows.md) ⭐⭐⭐ | Event time, watermarks, window TVFs, late data (measured) | 1.5 hrs |
| [04-state-and-timers.md](04-state-and-timers.md) ⭐⭐⭐ | KeyedProcessFunction, dedup, SLA timers, TTL, state backends | 1.5 hrs |
| [05-checkpoints-savepoints-exactly-once.md](05-checkpoints-savepoints-exactly-once.md) ⭐⭐⭐ | Barriers, a TaskManager crash, savepoints, two-phase commit | 1.5 hrs |
| [06-flink-sql-changelogs-joins.md](06-flink-sql-changelogs-joins.md) ⭐⭐⭐ | Changelogs, dedup, interval/temporal/lookup/delta joins | 1.5 hrs |
| [07-cdc-and-streaming-lakehouse.md](07-cdc-and-streaming-lakehouse.md) ⭐⭐⭐ | Flink CDC from Postgres into Apache Paimon; Iceberg, Fluss | 1 hr |
| [08-operations-and-tuning.md](08-operations-and-tuning.md) ⭐⭐⭐ | Monitoring, backpressure, skew, scaling, upgrades, testing | 1 hr |
| [09-managed-streaming-services.md](09-managed-streaming-services.md) ⭐⭐ | AWS MSF, Confluent Cloud Flink, managed Kafka, costs | 45 min |
| [10-choosing-a-stream-processor.md](10-choosing-a-stream-processor.md) ⭐⭐ | Flink vs Spark vs Kafka Streams vs Beam vs streaming DBs; Flink and AI | 45 min |
| [11-mini-project-foodrun-live-ops.md](11-mini-project-foodrun-live-ops.md) ⭐⭐⭐ | **Mini project:** dedup, windows, Paimon status table, SLA alerts | 3 hrs |
| [12-exercises.md](12-exercises.md) | 12 exercises | |
| [13-solutions.md](13-solutions.md) | Solutions (6 checked by code) | |
| [14-interview-questions.md](14-interview-questions.md) | 35 questions + rapid fire | |
| [15-practice-plan-and-checklist.md](15-practice-plan-and-checklist.md) | 2-week plan and checklist | |

## How to use this chapter
1. `cd project && python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` (PyFlink 2.2 needs Python 3.9–3.12, plus Java 17 or 21). Docker must be running.
2. `./run_local.sh` downloads the connector jars (`infra/jars.sh`), starts Kafka, a Flink 2.2 session cluster (1 JobManager, 2 TaskManagers) and Postgres, then runs 6 labs, the mini project, the solutions and 8 tests in about 8 minutes. Outputs go to `results/`. Stop with `infra/down.sh`.
3. Optional: `project/real_cloud/` has the same pipeline for Amazon Managed Service for Apache Flink, Confluent Cloud and the Flink Kubernetes Operator (**not run here**).

**What runs locally:** everything in the labs runs on real Apache Flink 2.2.2 (PyFlink mini-cluster and the official Docker image), real Kafka 4.1, Postgres 17 with Flink CDC 3.7, and Apache Paimon 2.1. Only the managed-cloud deployments are not run.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 13: Kafka; Ch 14: Spark streaming and CDC | Ch 36: AI-era data engineering (fresh features and embeddings) |
| Ch 25: lambda/kappa, lakehouse formats | Ch 37: real-cloud labs |
| Ch 26: idempotency, exactly-once, SLOs | |
| Ch 31: capstone streaming path; Ch 33: Beam/Dataflow; Ch 34: Event Hubs/KQL | |

## Key references
| Resource | Why |
|---|---|
| [Apache Flink documentation](https://nightlies.apache.org/flink/flink-docs-stable/) | All lessons |
| [Flink 2.2.0 release announcement](https://flink.apache.org/2025/12/04/apache-flink-2.2.0-advancing-real-time-data--ai-and-empowering-stream-processing-for-the-ai-era/) | Lessons 01, 10 |
| [Flink CDC documentation](https://nightlies.apache.org/flink/flink-cdc-docs-stable/) | Lesson 07 |
| [Apache Paimon documentation](https://paimon.apache.org/docs/master/) | Lesson 07 |
| [Amazon Managed Service for Apache Flink 2.2](https://docs.aws.amazon.com/managed-flink/latest/java/flink-2-2.html) | Lesson 09 |
| [Confluent Cloud for Apache Flink billing](https://docs.confluent.io/cloud/current/flink/concepts/flink-billing.html) | Lesson 09 |
| [Spark real-time mode](https://apache.github.io/spark/streaming/real-time-mode.html) | Lesson 10 |

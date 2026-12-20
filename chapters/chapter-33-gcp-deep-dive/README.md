# Chapter 33: Google Cloud (GCP) Deep Dive

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md) (cloud platforms). Added after the [course gap report](../../COURSE_GAP_REPORT.md).
> Previous: [Chapter 32: Snowflake](../chapter-32-snowflake/README.md) · Next: [Chapter 34: Azure & Fabric Deep Dive](../chapter-34-azure-fabric-deep-dive/README.md)
>
> **Before you start:** Do this if you pick GCP in Ch 18 (Ch 25 and 31 help). Needs Python 3.11 to 3.13 and Docker (Pub/Sub and Bigtable emulators); no GCP account.

## Why this chapter matters
- Ch 18 compared the three clouds. Many product companies and analytics-heavy teams in India run on GCP, and their interviews go deep on **BigQuery** (nested data, partitioning, cost), **Pub/Sub** and **Dataflow/Beam** (windows, late data).
- The Google Cloud **Professional Data Engineer** certification covers exactly these services; this chapter maps to it.
- Architects get asked "on-demand or reservations?", "how do we stop a $50k query?", "exactly-once from Pub/Sub to BigQuery?" and "Bigtable or Spanner?".

## How this chapter is organised
Lessons 01–02 cover the platform and Cloud Storage. 03–06 are BigQuery: architecture, nested SQL, performance and cost, and ingestion. 07–10 move data: Pub/Sub, Dataflow/Beam, Spark and CDC, and orchestration. 11–13 are governance, operational stores and the 2026 AI features. The mini project builds a Pub/Sub → Cloud Storage → BigQuery pipeline and breaks it on purpose.

| File | What you'll learn | Time |
|---|---|---|
| [01-gcp-for-data-engineers.md](01-gcp-for-data-engineers.md) ⭐ | Projects, IAM, service map vs AWS/Azure, regions | 45 min |
| [02-cloud-storage.md](02-cloud-storage.md) ⭐ | Landing layout, safe reruns, storage classes, lifecycle | 45 min |
| [03-bigquery-architecture.md](03-bigquery-architecture.md) ⭐⭐ | Slots, storage, partitioning, clustering, pricing models | 1 hr |
| [04-bigquery-sql-nested-data.md](04-bigquery-sql-nested-data.md) ⭐⭐⭐ | UNNEST, ARRAY_AGG(STRUCT), QUALIFY, MERGE | 1.5 hrs |
| [05-bigquery-performance-and-cost.md](05-bigquery-performance-and-cost.md) ⭐⭐⭐ | Bytes billed, measured; on-demand vs editions; cost controls | 1 hr |
| [06-loading-and-streaming-into-bigquery.md](06-loading-and-streaming-into-bigquery.md) ⭐⭐ | Load jobs, Storage Write API, subscriptions, Datastream, BigLake | 45 min |
| [07-pubsub.md](07-pubsub.md) ⭐⭐⭐ | Delivery, ordering, filters, DLQs, replay; Pub/Sub vs Kafka | 1 hr |
| [08-dataflow-and-apache-beam.md](08-dataflow-and-apache-beam.md) ⭐⭐⭐ | Beam batch with dead letters; windows, watermarks, late data | 1.5 hrs |
| [09-dataproc-spark-and-cdc.md](09-dataproc-spark-and-cdc.md) ⭐⭐ | Dataproc, Serverless Spark, Datastream, Managed Kafka | 45 min |
| [10-orchestration-composer-workflows-dataform.md](10-orchestration-composer-workflows-dataform.md) ⭐⭐ | Composer, Workflows, Scheduler, Dataform vs dbt | 45 min |
| [11-governance-and-security.md](11-governance-and-security.md) ⭐⭐⭐ | IAM, row/column security, VPC-SC, CMEK, Dataplex | 1 hr |
| [12-operational-stores-bigtable-spanner.md](12-operational-stores-bigtable-spanner.md) ⭐⭐ | Bigtable key design, Spanner, AlloyDB, Firestore | 1 hr |
| [13-ai-and-2026-features.md](13-ai-and-2026-features.md) ⭐ | BigQuery ML, AI functions, agents, Iceberg, continuous queries | 30 min |
| [14-mini-project-foodrun-on-gcp.md](14-mini-project-foodrun-on-gcp.md) ⭐⭐⭐ | **Mini project:** Pub/Sub → GCS → BigQuery with failures | 3–4 hrs |
| [15-exercises.md](15-exercises.md) | 12 exercises | |
| [16-solutions.md](16-solutions.md) | Solutions (6 checked by code) | |
| [17-interview-questions.md](17-interview-questions.md) | 35 questions + rapid fire | |
| [18-practice-plan-and-checklist.md](18-practice-plan-and-checklist.md) | 2-week plan and checklist | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` (Apache Beam, Google Cloud client libraries, storage emulator, sqlglot, DuckDB, pandas, pytest). Docker must be running.
2. `./run_local.sh` starts the emulators (Pub/Sub and Bigtable from Google's official emulator image, a Cloud Storage emulator), then runs 7 labs, the mini project, the solutions and 9 tests in under two minutes. Outputs go to `results/`. Stop with `./emulators.sh down`.
3. Optional: with a Google Cloud account (free trial), run `project/gcp_real/` (see its README), then clean up.

**What runs locally and what doesn't:** Pub/Sub, Bigtable and Cloud Storage run on emulators with the real client libraries; Beam runs on the DirectRunner (the same code runs on Dataflow). BigQuery has no official emulator: labs write real BigQuery SQL and run it on DuckDB through sqlglot, and lab 04 computes cost with BigQuery's billing rules. Real-BigQuery scripts are in `gcp_real/`, marked **not run here**.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 8–12: Spark | Ch 34: Azure & Fabric, the same ideas on Microsoft |
| Ch 13–14: Kafka, streaming, CDC | Ch 35: Flink and managed streaming |
| Ch 16–17: Airflow, dbt | Ch 36: AI-era data engineering |
| Ch 18: cloud platforms overview | Ch 37: real-cloud labs |
| Ch 25–26: lakehouse, NFRs, cost | |
| Ch 31: capstone (same pipeline shape); Ch 32: Snowflake (compare with BigQuery) | |

## Key references
| Resource | Why |
|---|---|
| [BigQuery documentation](https://cloud.google.com/bigquery/docs) and [pricing](https://cloud.google.com/bigquery/pricing) | Lessons 03–06 |
| [BigQuery best practices: control costs](https://cloud.google.com/bigquery/docs/best-practices-costs) | Lesson 05 |
| [Pub/Sub documentation](https://cloud.google.com/pubsub/docs/overview) | Lesson 07 |
| [Apache Beam programming guide](https://beam.apache.org/documentation/programming-guide/) | Lesson 08 |
| [Dataflow documentation](https://cloud.google.com/dataflow/docs) | Lesson 08 |
| [Bigtable schema design](https://cloud.google.com/bigtable/docs/schema-design) | Lesson 12 |
| [Professional Data Engineer exam guide](https://cloud.google.com/learn/certification/data-engineer) | Certification map |
| [What's new with Google Data Cloud](https://cloud.google.com/blog/products/data-analytics/whats-new-with-google-data-cloud) | Lesson 13 |

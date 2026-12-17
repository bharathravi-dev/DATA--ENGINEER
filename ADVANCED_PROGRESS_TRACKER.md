# 🟣 Advanced Level Progress Tracker (Ch 13–24)

This is your daily checklist for the 🟣 Advanced level of the [roadmap](DATA_ENGINEERING_ROADMAP.md#the-level-ladder-beginner--architect).
Every lesson, extra lesson, lab run and test run in Chapters 13–24 has one row.
Mark what you finished, save, and push. Git then keeps a dated record of every day you studied.

It follows [INTERMEDIATE_PROGRESS_TRACKER.md](INTERMEDIATE_PROGRESS_TRACKER.md) (Ch 6–12).
From Ch 25, carry on in [ARCHITECT_PROGRESS_TRACKER.md](ARCHITECT_PROGRESS_TRACKER.md).

## How to use it every day

1. **Mark your work.** Find the row for each thing you worked on today. In its **Status** cell, type
   `done` if you finished it, or `doing` if you started it. You do not need to type the emoji or the date.
2. **Save the file.**
3. **Run one command** from the repo root:

   ```bash
   python3 tools/progress.py --log "Ch 13 lessons 1-2, ran lab_02" --hours 1.5 --push
   ```

   This command:
   - turns `done` and `doing` into ✅ and 🟡;
   - fills today's date on every row you just marked done;
   - updates the summary and streak below;
   - adds today's line to the Daily log;
   - commits only this file as `progress (advanced): YYYY-MM-DD (...)` and pushes it to GitHub.

   Leave out `--push` to check the result before you commit. Use `--date 2026-12-16` to log a day you missed.

**Without the script:** type `✅ done` and the date (`YYYY-MM-DD`) yourself, add a Daily log row, then run
`git add ADVANCED_PROGRESS_TRACKER.md && git commit -m "progress (advanced): YYYY-MM-DD" && git push`.

**To see your history:** run `git log --oneline -- ADVANCED_PROGRESS_TRACKER.md`.
There is one commit for each day you studied.

**Status values:** ⬜ todo · 🟡 doing · ✅ done

## Progress summary

<!-- summary:start -->
| Chapter | Done | Doing | Total | Progress |
|---|---|---|---|---|
| [Ch 13: Kafka & Event Streaming](#ch-13-kafka--event-streaming) | 0 | 0 | 18 | ░░░░░░░░░░ 0% |
| [Ch 14: Spark Structured Streaming & CDC](#ch-14-spark-structured-streaming--cdc) | 0 | 0 | 19 | ░░░░░░░░░░ 0% |
| [Ch 15: NoSQL (Cassandra, MongoDB, Redis)](#ch-15-nosql-cassandra-mongodb-redis) | 0 | 0 | 12 | ░░░░░░░░░░ 0% |
| [Ch 16: Orchestration with Airflow ⭐](#ch-16-orchestration-with-airflow-) | 0 | 0 | 20 | ░░░░░░░░░░ 0% |
| [Ch 17: Modern Data Stack, dbt & Cloud Warehouses ➕](#ch-17-modern-data-stack-dbt--cloud-warehouses-) | 0 | 0 | 18 | ░░░░░░░░░░ 0% |
| [Ch 18: Cloud Platform, Pick ONE and Go Deep 🎓](#ch-18-cloud-platform-pick-one-and-go-deep-) | 0 | 0 | 19 | ░░░░░░░░░░ 0% |
| [Ch 19: DevOps for Data (CI/CD, Docker, Terraform) ➕](#ch-19-devops-for-data-cicd-docker-terraform-) | 0 | 0 | 15 | ░░░░░░░░░░ 0% |
| [Ch 20: Data Quality, Governance & Observability ➕](#ch-20-data-quality-governance--observability-) | 0 | 0 | 17 | ░░░░░░░░░░ 0% |
| [Ch 21: AI for Data Engineers (LLM, RAG)](#ch-21-ai-for-data-engineers-llm-rag) | 0 | 0 | 15 | ░░░░░░░░░░ 0% |
| [Ch 22: Data Engineering System Design ⭐](#ch-22-data-engineering-system-design-) | 0 | 0 | 24 | ░░░░░░░░░░ 0% |
| [Ch 23: Production Scenario Questions ⭐](#ch-23-production-scenario-questions-) | 0 | 0 | 38 | ░░░░░░░░░░ 0% |
| [Ch 24: DSA Basics & Behavioral Rounds](#ch-24-dsa-basics--behavioral-rounds) | 0 | 0 | 16 | ░░░░░░░░░░ 0% |
| **All Advanced** | **0** | **0** | **231** | **░░░░░░░░░░ 0%** |

Last updated: **2026-12-17** · Days logged: **0** · Current streak: **0 day(s)** · Finished today: **0**
<!-- summary:end -->

## Level proof

The roadmap says you have reached 🟣 Advanced when you can show both of these. Tick each box (`[x]`) when it is true.

- [ ] **A streaming or CDC portfolio project.** It is pushed to GitHub with a README.
  Good starting points are the [Ch 13 mini project](chapters/chapter-13-kafka-event-streaming/12-mini-project-order-events.md)
  and the [Ch 14 mini project](chapters/chapter-14-structured-streaming-cdc/13-mini-project-realtime-revenue.md).
  Link: _add your repo link here_
- [ ] **A tuning story with numbers.** You can explain one slow job you made faster: what it was before,
  what you changed, and what it was after (for example, "38 min → 6 min by fixing skew").
  Write it here: _…_

## Daily log

The newest day is at the top. `tools/progress.py --log` fills this in for you.

<!-- log:start -->
| Date | Hours | What I did | Items finished |
|---|---|---|---|
<!-- log:end -->

---

# Chapter checklists

## Ch 13: Kafka & Event Streaming

> Open: [chapters/chapter-13-kafka-event-streaming/](chapters/chapter-13-kafka-event-streaming/README.md) · Labs need: Docker (3-node Kafka script included)

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 13.01 | [Batch vs Streaming, and the Publish/Subscribe Model](chapters/chapter-13-kafka-event-streaming/01-batch-vs-streaming-and-pubsub.md) | ⬜ todo |  |  |
| 13.02 | [Brokers, Topics, Partitions, Offsets](chapters/chapter-13-kafka-event-streaming/02-brokers-topics-partitions-offsets.md) | ⬜ todo |  |  |
| 13.03 | [Producers, Consumers and Consumer Groups](chapters/chapter-13-kafka-event-streaming/03-producers-consumers-groups.md) | ⬜ todo |  |  |
| 13.04 | [Replication, Leaders and Followers, ISR, acks](chapters/chapter-13-kafka-event-streaming/04-replication-leaders-isr.md) | ⬜ todo |  |  |
| 13.05 | [Retention and Log Compaction](chapters/chapter-13-kafka-event-streaming/05-retention-and-compaction.md) | ⬜ todo |  |  |
| 13.06 | [Delivery Semantics: At-most-once, At-least-once, Exactly-once ⭐⭐](chapters/chapter-13-kafka-event-streaming/06-delivery-semantics-exactly-once.md) | ⬜ todo |  |  |
| 13.07 | [Partition Keys and Ordering Guarantees](chapters/chapter-13-kafka-event-streaming/07-partition-keys-and-ordering.md) | ⬜ todo |  |  |
| 13.08 | [Schema Registry, Avro and Protobuf](chapters/chapter-13-kafka-event-streaming/08-schema-registry-avro-protobuf.md) | ⬜ todo |  |  |
| 13.09 | [Kafka Connect: Source and Sink Connectors](chapters/chapter-13-kafka-event-streaming/09-kafka-connect.md) | ⬜ todo |  |  |
| 13.10 | [KRaft: Kafka Without ZooKeeper](chapters/chapter-13-kafka-event-streaming/10-kraft.md) | ⬜ todo |  |  |
| 13.11 | [Managed Alternatives: Amazon MSK, Kinesis, Azure Event Hubs, Google Pub/Sub, Confluent Cloud](chapters/chapter-13-kafka-event-streaming/11-managed-alternatives.md) | ⬜ todo |  |  |
| 13.12 | [Mini Project: FoodRun Order Events, Exactly-once in Effect ⭐⭐](chapters/chapter-13-kafka-event-streaming/12-mini-project-order-events.md) | ⬜ todo |  |  |
| 13.13 | [Exercises](chapters/chapter-13-kafka-event-streaming/13-exercises.md) | ⬜ todo |  |  |
| 13.14 | [Solutions](chapters/chapter-13-kafka-event-streaming/14-solutions.md) | ⬜ todo |  |  |
| 13.15 | [Interview Questions](chapters/chapter-13-kafka-event-streaming/15-interview-questions.md) | ⬜ todo |  |  |
| 13.16 | [Practice Plan and Checklist](chapters/chapter-13-kafka-event-streaming/16-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 13.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-13-kafka-event-streaming/project/run_labs.sh) | ⬜ todo |  |  |
| 13.TEST | Project tests pass: [project/run_local.sh](chapters/chapter-13-kafka-event-streaming/project/run_local.sh) | ⬜ todo |  |  |

## Ch 14: Spark Structured Streaming & CDC

> Open: [chapters/chapter-14-structured-streaming-cdc/](chapters/chapter-14-structured-streaming-cdc/README.md) · Labs need: PySpark + Java 17, and the Ch 13 Kafka

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 14.01 | [The Micro-batch Model, `readStream` / `writeStream` ⭐](chapters/chapter-14-structured-streaming-cdc/01-micro-batch-model.md) | ⬜ todo |  |  |
| 14.02 | [Sources (Kafka, Files, Auto Loader) and Sinks (Delta, Kafka) ⭐](chapters/chapter-14-structured-streaming-cdc/02-sources-and-sinks.md) | ⬜ todo |  |  |
| 14.03 | [Output Modes: Append, Update, Complete](chapters/chapter-14-structured-streaming-cdc/03-output-modes.md) | ⬜ todo |  |  |
| 14.04 | [Triggers: Default, processingTime, availableNow, once](chapters/chapter-14-structured-streaming-cdc/04-triggers.md) | ⬜ todo |  |  |
| 14.05 | [Checkpointing and Fault Tolerance ⭐⭐](chapters/chapter-14-structured-streaming-cdc/05-checkpointing-fault-tolerance.md) | ⬜ todo |  |  |
| 14.06 | [Watermarking and Late Data ⭐⭐](chapters/chapter-14-structured-streaming-cdc/06-watermarks-late-data.md) | ⬜ todo |  |  |
| 14.07 | [Windowed Aggregations: Tumbling, Sliding, Session](chapters/chapter-14-structured-streaming-cdc/07-windowed-aggregations.md) | ⬜ todo |  |  |
| 14.08 | [Stream-static and Stream-stream Joins](chapters/chapter-14-structured-streaming-cdc/08-stream-joins.md) | ⬜ todo |  |  |
| 14.09 | [`foreachBatch`: MERGE a Stream into Delta ⭐⭐](chapters/chapter-14-structured-streaming-cdc/09-foreachbatch-merge.md) | ⬜ todo |  |  |
| 14.10 | [What CDC Is: Query-based vs Log-based ⭐](chapters/chapter-14-structured-streaming-cdc/10-what-is-cdc.md) | ⬜ todo |  |  |
| 14.11 | [Debezium + Kafka](chapters/chapter-14-structured-streaming-cdc/11-debezium-kafka.md) | ⬜ todo |  |  |
| 14.12 | [Applying CDC to Delta (`MERGE`, `APPLY CHANGES` / `AUTO CDC`) ⭐⭐](chapters/chapter-14-structured-streaming-cdc/12-applying-cdc-to-delta.md) | ⬜ todo |  |  |
| 14.13 | [Mini Project: FoodRun Real-time Revenue with CDC ⭐⭐](chapters/chapter-14-structured-streaming-cdc/13-mini-project-realtime-revenue.md) | ⬜ todo |  |  |
| 14.14 | [Exercises](chapters/chapter-14-structured-streaming-cdc/14-exercises.md) | ⬜ todo |  |  |
| 14.15 | [Solutions](chapters/chapter-14-structured-streaming-cdc/15-solutions.md) | ⬜ todo |  |  |
| 14.16 | [Interview Questions](chapters/chapter-14-structured-streaming-cdc/16-interview-questions.md) | ⬜ todo |  |  |
| 14.17 | [Practice Plan and Checklist](chapters/chapter-14-structured-streaming-cdc/17-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 14.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-14-structured-streaming-cdc/project/run_labs.sh) | ⬜ todo |  |  |
| 14.TEST | Project tests pass: [project/run_local.sh](chapters/chapter-14-structured-streaming-cdc/project/run_local.sh) | ⬜ todo |  |  |

## Ch 15: NoSQL (Cassandra, MongoDB, Redis)

> Open: [chapters/chapter-15-nosql-cassandra/](chapters/chapter-15-nosql-cassandra/README.md) · Labs need: Docker (3-node Cassandra script included), `cassandra-driver`

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 15.01 | [SQL vs NoSQL, and the Four NoSQL Families](chapters/chapter-15-nosql-cassandra/01-sql-vs-nosql.md) | ⬜ todo |  |  |
| 15.02 | [Cassandra Architecture: Ring, Partition Key, Clustering Key ⭐](chapters/chapter-15-nosql-cassandra/02-cassandra-architecture.md) | ⬜ todo |  |  |
| 15.03 | [Query-first Data Modeling ⭐⭐](chapters/chapter-15-nosql-cassandra/03-query-first-data-modeling.md) | ⬜ todo |  |  |
| 15.04 | [Consistency Levels ⭐⭐](chapters/chapter-15-nosql-cassandra/04-consistency-levels.md) | ⬜ todo |  |  |
| 15.05 | [MongoDB and Redis Basics](chapters/chapter-15-nosql-cassandra/05-mongodb-redis-basics.md) | ⬜ todo |  |  |
| 15.06 | [Mini Project: FoodRun Order Tracking on Cassandra ⭐⭐](chapters/chapter-15-nosql-cassandra/06-mini-project-order-tracking.md) | ⬜ todo |  |  |
| 15.07 | [Exercises](chapters/chapter-15-nosql-cassandra/07-exercises.md) | ⬜ todo |  |  |
| 15.08 | [Solutions](chapters/chapter-15-nosql-cassandra/08-solutions.md) | ⬜ todo |  |  |
| 15.09 | [Interview Questions](chapters/chapter-15-nosql-cassandra/09-interview-questions.md) | ⬜ todo |  |  |
| 15.10 | [Practice Plan and Checklist](chapters/chapter-15-nosql-cassandra/10-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 15.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-15-nosql-cassandra/project/run_labs.sh) | ⬜ todo |  |  |
| 15.TEST | Project tests pass: [project/run_local.sh](chapters/chapter-15-nosql-cassandra/project/run_local.sh) | ⬜ todo |  |  |

## Ch 16: Orchestration with Airflow ⭐

> Open: [chapters/chapter-16-airflow-orchestration/](chapters/chapter-16-airflow-orchestration/README.md) · Labs need: Airflow in its own venv (`start_airflow.sh`)

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 16.01 | [Airflow Architecture ⭐](chapters/chapter-16-airflow-orchestration/01-airflow-architecture.md) | ⬜ todo |  |  |
| 16.02 | [DAGs, Tasks, Operators, Dependencies and Trigger Rules ⭐](chapters/chapter-16-airflow-orchestration/02-dags-tasks-operators.md) | ⬜ todo |  |  |
| 16.03 | [Scheduling, `start_date`, `catchup`, Cron and Timetables ⭐⭐](chapters/chapter-16-airflow-orchestration/03-scheduling-catchup.md) | ⬜ todo |  |  |
| 16.04 | [XComs, Variables and Connections](chapters/chapter-16-airflow-orchestration/04-xcom-variables-connections.md) | ⬜ todo |  |  |
| 16.05 | [Sensors and Deferrable Operators](chapters/chapter-16-airflow-orchestration/05-sensors-deferrable.md) | ⬜ todo |  |  |
| 16.06 | [The TaskFlow API (`@dag`, `@task`)](chapters/chapter-16-airflow-orchestration/06-taskflow-api.md) | ⬜ todo |  |  |
| 16.07 | [Dynamic Task Mapping](chapters/chapter-16-airflow-orchestration/07-dynamic-task-mapping.md) | ⬜ todo |  |  |
| 16.08 | [Retries, SLAs and Alerting](chapters/chapter-16-airflow-orchestration/08-retries-slas-alerting.md) | ⬜ todo |  |  |
| 16.09 | [Backfills and Idempotent Tasks ⭐⭐](chapters/chapter-16-airflow-orchestration/09-backfills-idempotency.md) | ⬜ todo |  |  |
| 16.10 | [Executors: Local, Celery, Kubernetes (and Concurrency Controls)](chapters/chapter-16-airflow-orchestration/10-executors.md) | ⬜ todo |  |  |
| 16.11 | [Assets (Datasets): Data-aware Scheduling](chapters/chapter-16-airflow-orchestration/11-assets-data-aware-scheduling.md) | ⬜ todo |  |  |
| 16.12 | [Triggering Databricks, EMR, Glue and dbt from Airflow](chapters/chapter-16-airflow-orchestration/12-triggering-external-jobs.md) | ⬜ todo |  |  |
| 16.13 | [Managed Airflow: MWAA, Cloud Composer, Astronomer](chapters/chapter-16-airflow-orchestration/13-managed-airflow.md) | ⬜ todo |  |  |
| 16.14 | [Mini Project: Operating the FoodRun Daily Pipeline ⭐⭐](chapters/chapter-16-airflow-orchestration/14-mini-project-foodrun-daily.md) | ⬜ todo |  |  |
| 16.15 | [Exercises](chapters/chapter-16-airflow-orchestration/15-exercises.md) | ⬜ todo |  |  |
| 16.16 | [Solutions](chapters/chapter-16-airflow-orchestration/16-solutions.md) | ⬜ todo |  |  |
| 16.17 | [Interview Questions](chapters/chapter-16-airflow-orchestration/17-interview-questions.md) | ⬜ todo |  |  |
| 16.18 | [Practice Plan and Checklist](chapters/chapter-16-airflow-orchestration/18-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 16.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-16-airflow-orchestration/project/run_labs.sh) | ⬜ todo |  |  |
| 16.TEST | Project tests pass: [project/run_local.sh](chapters/chapter-16-airflow-orchestration/project/run_local.sh) | ⬜ todo |  |  |

## Ch 17: Modern Data Stack, dbt & Cloud Warehouses ➕

> Open: [chapters/chapter-17-dbt-cloud-warehouses/](chapters/chapter-17-dbt-cloud-warehouses/README.md) · Labs need: dbt + DuckDB

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 17.01 | [Snowflake](chapters/chapter-17-dbt-cloud-warehouses/01-snowflake.md) | ⬜ todo |  |  |
| 17.02 | [BigQuery](chapters/chapter-17-dbt-cloud-warehouses/02-bigquery.md) | ⬜ todo |  |  |
| 17.03 | [Redshift, Synapse and Microsoft Fabric (overview)](chapters/chapter-17-dbt-cloud-warehouses/03-redshift-synapse-fabric.md) | ⬜ todo |  |  |
| 17.04 | [dbt Models, Sources and ref()](chapters/chapter-17-dbt-cloud-warehouses/04-dbt-models-sources-ref.md) | ⬜ todo |  |  |
| 17.05 | [Materializations: view, table, incremental, ephemeral](chapters/chapter-17-dbt-cloud-warehouses/05-materializations.md) | ⬜ todo |  |  |
| 17.06 | [Tests and Documentation](chapters/chapter-17-dbt-cloud-warehouses/06-tests-docs.md) | ⬜ todo |  |  |
| 17.07 | [Snapshots (SCD Type 2)](chapters/chapter-17-dbt-cloud-warehouses/07-snapshots.md) | ⬜ todo |  |  |
| 17.08 | [Jinja and Macros](chapters/chapter-17-dbt-cloud-warehouses/08-jinja-macros.md) | ⬜ todo |  |  |
| 17.09 | [dbt with Databricks and Snowflake, Environments and Slim CI](chapters/chapter-17-dbt-cloud-warehouses/09-dbt-databricks-snowflake-ci.md) | ⬜ todo |  |  |
| 17.10 | [Ingestion Tools: Fivetran, Airbyte, AWS Glue, Azure Data Factory](chapters/chapter-17-dbt-cloud-warehouses/10-ingestion-tools.md) | ⬜ todo |  |  |
| 17.11 | [Mini Project: FoodRun's dbt Warehouse, Verified](chapters/chapter-17-dbt-cloud-warehouses/11-mini-project-foodrun-warehouse.md) | ⬜ todo |  |  |
| 17.12 | [Exercises](chapters/chapter-17-dbt-cloud-warehouses/12-exercises.md) | ⬜ todo |  |  |
| 17.13 | [Solutions](chapters/chapter-17-dbt-cloud-warehouses/13-solutions.md) | ⬜ todo |  |  |
| 17.14 | [Interview Questions](chapters/chapter-17-dbt-cloud-warehouses/14-interview-questions.md) | ⬜ todo |  |  |
| 17.15 | [Practice Plan and Checklist](chapters/chapter-17-dbt-cloud-warehouses/15-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 17.16 | [What's New in 2026 (Snowflake and dbt)](chapters/chapter-17-dbt-cloud-warehouses/16-whats-new-2026.md) | ⬜ todo |  |  |
| 17.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-17-dbt-cloud-warehouses/project/run_labs.sh) | ⬜ todo |  |  |
| 17.TEST | Project tests pass: [project/run_local.sh](chapters/chapter-17-dbt-cloud-warehouses/project/run_local.sh) | ⬜ todo |  |  |

## Ch 18: Cloud Platform, Pick ONE and Go Deep 🎓

> Open: [chapters/chapter-18-cloud-platforms/](chapters/chapter-18-cloud-platforms/README.md) · Labs need: Local AWS and Azure emulators (`emulators.sh`)

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 18.01 | [Service Mapping and Choosing Your Cloud](chapters/chapter-18-cloud-platforms/01-service-mapping-and-choosing.md) | ⬜ todo |  |  |
| 18.02 | [AWS S3 for Data Lakes](chapters/chapter-18-cloud-platforms/02-aws-s3.md) | ⬜ todo |  |  |
| 18.03 | [AWS IAM and EC2 Basics](chapters/chapter-18-cloud-platforms/03-aws-iam-ec2.md) | ⬜ todo |  |  |
| 18.04 | [AWS Processing: Glue, EMR, Athena, Redshift](chapters/chapter-18-cloud-platforms/04-aws-emr-glue-athena-redshift.md) | ⬜ todo |  |  |
| 18.05 | [AWS Streaming and Serverless: Kinesis, MSK, Lambda, Bedrock](chapters/chapter-18-cloud-platforms/05-aws-kinesis-lambda-bedrock.md) | ⬜ todo |  |  |
| 18.06 | [Azure Storage (ADLS Gen2) and Azure Databricks](chapters/chapter-18-cloud-platforms/06-azure-storage-databricks.md) | ⬜ todo |  |  |
| 18.07 | [Azure Data Factory](chapters/chapter-18-cloud-platforms/07-azure-data-factory.md) | ⬜ todo |  |  |
| 18.08 | [Azure Key Vault, Managed Identities, Event Hubs, Synapse/Fabric, AI Foundry](chapters/chapter-18-cloud-platforms/08-azure-security-streaming-fabric-ai.md) | ⬜ todo |  |  |
| 18.09 | [The GCP Track: GCS, Dataproc, Composer, Cloud SQL, BigQuery, Pub/Sub, Dataflow, Vertex AI](chapters/chapter-18-cloud-platforms/09-gcp-track.md) | ⬜ todo |  |  |
| 18.10 | [Cloud Concepts Common to All: Networking, IAM, Least Privilege](chapters/chapter-18-cloud-platforms/10-networking-and-security-common.md) | ⬜ todo |  |  |
| 18.11 | [Cost Optimization](chapters/chapter-18-cloud-platforms/11-cost-optimization.md) | ⬜ todo |  |  |
| 18.12 | [Mini Project: FoodRun Landing-to-Curated on AWS, with an Azure Copy](chapters/chapter-18-cloud-platforms/12-mini-project-foodrun-landing.md) | ⬜ todo |  |  |
| 18.13 | [Exercises](chapters/chapter-18-cloud-platforms/13-exercises.md) | ⬜ todo |  |  |
| 18.14 | [Solutions](chapters/chapter-18-cloud-platforms/14-solutions.md) | ⬜ todo |  |  |
| 18.15 | [Interview Questions](chapters/chapter-18-cloud-platforms/15-interview-questions.md) | ⬜ todo |  |  |
| 18.16 | [Practice Plan and Checklist](chapters/chapter-18-cloud-platforms/16-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 18.17 | [What's New in 2026 (Microsoft Fabric)](chapters/chapter-18-cloud-platforms/17-whats-new-2026.md) | ⬜ todo |  |  |
| 18.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-18-cloud-platforms/project/run_labs.sh) | ⬜ todo |  |  |
| 18.TEST | Project tests pass: [project/run_local.sh](chapters/chapter-18-cloud-platforms/project/run_local.sh) | ⬜ todo |  |  |

## Ch 19: DevOps for Data (CI/CD, Docker, Terraform) ➕

> Open: [chapters/chapter-19-devops-for-data/](chapters/chapter-19-devops-for-data/README.md) · Labs need: Docker, Terraform, and `pip install -e ./app`

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 19.01 | [Docker, Images and Containers](chapters/chapter-19-devops-for-data/01-docker-images-containers.md) | ⬜ todo |  |  |
| 19.02 | [Docker Compose, Running a Local Stack](chapters/chapter-19-devops-for-data/02-docker-compose.md) | ⬜ todo |  |  |
| 19.03 | [Kubernetes for Data Engineers (Awareness Level)](chapters/chapter-19-devops-for-data/03-kubernetes-awareness.md) | ⬜ todo |  |  |
| 19.04 | [CI/CD with GitHub Actions and Azure DevOps](chapters/chapter-19-devops-for-data/04-ci-cd-github-actions-azure-devops.md) | ⬜ todo |  |  |
| 19.05 | [Databricks Asset Bundles](chapters/chapter-19-devops-for-data/05-databricks-asset-bundles.md) | ⬜ todo |  |  |
| 19.06 | [Terraform Basics: Providers, Resources, State](chapters/chapter-19-devops-for-data/06-terraform-basics.md) | ⬜ todo |  |  |
| 19.07 | [Terraform Modules and Environments](chapters/chapter-19-devops-for-data/07-terraform-modules-environments.md) | ⬜ todo |  |  |
| 19.08 | [Environment Strategy: dev → test → prod](chapters/chapter-19-devops-for-data/08-environment-strategy.md) | ⬜ todo |  |  |
| 19.09 | [Mini Project: FoodRun Release Pipeline](chapters/chapter-19-devops-for-data/09-mini-project-release-pipeline.md) | ⬜ todo |  |  |
| 19.10 | [Exercises](chapters/chapter-19-devops-for-data/10-exercises.md) | ⬜ todo |  |  |
| 19.11 | [Solutions](chapters/chapter-19-devops-for-data/11-solutions.md) | ⬜ todo |  |  |
| 19.12 | [Interview Questions](chapters/chapter-19-devops-for-data/12-interview-questions.md) | ⬜ todo |  |  |
| 19.13 | [Practice Plan and Checklist](chapters/chapter-19-devops-for-data/13-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 19.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-19-devops-for-data/project/run_labs.sh) | ⬜ todo |  |  |
| 19.TEST | Project tests pass: [project/run_local.sh](chapters/chapter-19-devops-for-data/project/run_local.sh) | ⬜ todo |  |  |

## Ch 20: Data Quality, Governance & Observability ➕

> Open: [chapters/chapter-20-data-quality-governance-observability/](chapters/chapter-20-data-quality-governance-observability/README.md) · Labs need: Great Expectations, Soda, delta-rs

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 20.01 | [Data Quality Dimensions](chapters/chapter-20-data-quality-governance-observability/01-data-quality-dimensions.md) | ⬜ todo |  |  |
| 20.02 | [Great Expectations](chapters/chapter-20-data-quality-governance-observability/02-great-expectations.md) | ⬜ todo |  |  |
| 20.03 | [Soda Checks (SodaCL)](chapters/chapter-20-data-quality-governance-observability/03-soda-checks.md) | ⬜ todo |  |  |
| 20.04 | [dbt Tests, DLT Expectations and the Quarantine Pattern](chapters/chapter-20-data-quality-governance-observability/04-dbt-tests-dlt-expectations-quarantine.md) | ⬜ todo |  |  |
| 20.05 | [Data Catalogs and Lineage](chapters/chapter-20-data-quality-governance-observability/05-catalogs-and-lineage.md) | ⬜ todo |  |  |
| 20.06 | [PII Handling: Masking, Hashing, Tokenisation, Encryption](chapters/chapter-20-data-quality-governance-observability/06-pii-handling.md) | ⬜ todo |  |  |
| 20.07 | [GDPR, DPDP and the Right to Be Forgotten in a Lakehouse](chapters/chapter-20-data-quality-governance-observability/07-gdpr-dpdp-right-to-be-forgotten.md) | ⬜ todo |  |  |
| 20.08 | [Encryption at Rest and in Transit](chapters/chapter-20-data-quality-governance-observability/08-encryption-at-rest-in-transit.md) | ⬜ todo |  |  |
| 20.09 | [Pipeline Monitoring, Logging and Alerting](chapters/chapter-20-data-quality-governance-observability/09-pipeline-monitoring-logging-alerting.md) | ⬜ todo |  |  |
| 20.10 | [Freshness, Volume Anomalies, SLAs and SLOs for Data](chapters/chapter-20-data-quality-governance-observability/10-freshness-volume-anomalies-slas-slos.md) | ⬜ todo |  |  |
| 20.11 | [Mini Project: FoodRun Data Reliability](chapters/chapter-20-data-quality-governance-observability/11-mini-project-foodrun-data-reliability.md) | ⬜ todo |  |  |
| 20.12 | [Exercises](chapters/chapter-20-data-quality-governance-observability/12-exercises.md) | ⬜ todo |  |  |
| 20.13 | [Solutions](chapters/chapter-20-data-quality-governance-observability/13-solutions.md) | ⬜ todo |  |  |
| 20.14 | [Interview Questions](chapters/chapter-20-data-quality-governance-observability/14-interview-questions.md) | ⬜ todo |  |  |
| 20.15 | [Practice Plan and Checklist](chapters/chapter-20-data-quality-governance-observability/15-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 20.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-20-data-quality-governance-observability/project/run_labs.sh) | ⬜ todo |  |  |
| 20.TEST | Project tests pass: [project/run_local.sh](chapters/chapter-20-data-quality-governance-observability/project/run_local.sh) | ⬜ todo |  |  |

## Ch 21: AI for Data Engineers (LLM, RAG)

> Open: [chapters/chapter-21-ai-for-data-engineers/](chapters/chapter-21-ai-for-data-engineers/README.md) · Labs need: Offline models, `pypdf`, Docker for pgvector

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 21.01 | [LLM Basics: Tokens, Prompts, Embeddings](chapters/chapter-21-ai-for-data-engineers/01-llm-basics-tokens-prompts-embeddings.md) | ⬜ todo |  |  |
| 21.02 | [RAG Architecture](chapters/chapter-21-ai-for-data-engineers/02-rag-architecture.md) | ⬜ todo |  |  |
| 21.03 | [Data Engineering for AI: Preparing Unstructured Data](chapters/chapter-21-ai-for-data-engineers/03-unstructured-data-prep.md) | ⬜ todo |  |  |
| 21.04 | [Chunking and Retrieval Evaluation](chapters/chapter-21-ai-for-data-engineers/04-chunking-and-retrieval-evaluation.md) | ⬜ todo |  |  |
| 21.05 | [Vector Databases: FAISS, pgvector, Pinecone, Databricks Vector Search](chapters/chapter-21-ai-for-data-engineers/05-vector-databases.md) | ⬜ todo |  |  |
| 21.06 | [Cloud AI Services: Bedrock, Azure AI Foundry, Vertex AI](chapters/chapter-21-ai-for-data-engineers/06-cloud-ai-services.md) | ⬜ todo |  |  |
| 21.07 | [Using AI Assistants for SQL and PySpark](chapters/chapter-21-ai-for-data-engineers/07-ai-assistants-for-sql-and-pyspark.md) | ⬜ todo |  |  |
| 21.08 | [Feature Stores and MLOps Awareness (MLflow) ➕](chapters/chapter-21-ai-for-data-engineers/08-feature-stores-and-mlops.md) | ⬜ todo |  |  |
| 21.09 | [Mini Project: FoodRun Support Assistant Knowledge Pipeline](chapters/chapter-21-ai-for-data-engineers/09-mini-project-support-assistant-pipeline.md) | ⬜ todo |  |  |
| 21.10 | [Exercises](chapters/chapter-21-ai-for-data-engineers/10-exercises.md) | ⬜ todo |  |  |
| 21.11 | [Solutions](chapters/chapter-21-ai-for-data-engineers/11-solutions.md) | ⬜ todo |  |  |
| 21.12 | [Interview Questions](chapters/chapter-21-ai-for-data-engineers/12-interview-questions.md) | ⬜ todo |  |  |
| 21.13 | [Practice Plan and Checklist](chapters/chapter-21-ai-for-data-engineers/13-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 21.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-21-ai-for-data-engineers/project/run_labs.sh) | ⬜ todo |  |  |
| 21.TEST | Project tests pass: [project/run_local.sh](chapters/chapter-21-ai-for-data-engineers/project/run_local.sh) | ⬜ todo |  |  |

## Ch 22: Data Engineering System Design ⭐

> Open: [chapters/chapter-22-system-design/](chapters/chapter-22-system-design/README.md) · Labs need: Python + DuckDB

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 22.01 | [A Framework for Data System Design Interviews](chapters/chapter-22-system-design/01-system-design-framework.md) | ⬜ todo |  |  |
| 22.02 | [Back-of-the-Envelope Capacity Estimation](chapters/chapter-22-system-design/02-capacity-estimation.md) | ⬜ todo |  |  |
| 22.03 | [Design: A Batch Pipeline for 1 Billion Events per Day](chapters/chapter-22-system-design/03-batch-pipeline-1-billion-events.md) | ⬜ todo |  |  |
| 22.04 | [Design: Real-Time Clickstream Analytics](chapters/chapter-22-system-design/04-realtime-clickstream-analytics.md) | ⬜ todo |  |  |
| 22.05 | [Design: CDC from an OLTP Database into a Lakehouse](chapters/chapter-22-system-design/05-cdc-into-lakehouse.md) | ⬜ todo |  |  |
| 22.06 | [Design: A Data Warehouse for an E-commerce Company](chapters/chapter-22-system-design/06-ecommerce-data-warehouse.md) | ⬜ todo |  |  |
| 22.07 | [Design: A Real-Time Fraud Detection Pipeline](chapters/chapter-22-system-design/07-realtime-fraud-detection.md) | ⬜ todo |  |  |
| 22.08 | [Design: Migrating from On-Prem Hadoop to the Cloud](chapters/chapter-22-system-design/08-hadoop-to-cloud-migration.md) | ⬜ todo |  |  |
| 22.09 | [Mini Project: Design FoodRun's Data Platform (a Full Mock Interview)](chapters/chapter-22-system-design/09-mini-project-foodrun-platform-design.md) | ⬜ todo |  |  |
| 22.10 | [Exercises](chapters/chapter-22-system-design/10-exercises.md) | ⬜ todo |  |  |
| 22.11 | [Solutions](chapters/chapter-22-system-design/11-solutions.md) | ⬜ todo |  |  |
| 22.12 | [Interview Questions](chapters/chapter-22-system-design/12-interview-questions.md) | ⬜ todo |  |  |
| 22.13 | [Practice Plan and Checklist](chapters/chapter-22-system-design/13-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 22.D01 | Extra: [Ad-Click Attribution](chapters/chapter-22-system-design/more-designs/01-ad-click-attribution.md) | ⬜ todo |  |  |
| 22.D02 | Extra: [IoT / Time-Series Platform](chapters/chapter-22-system-design/more-designs/02-iot-time-series-platform.md) | ⬜ todo |  |  |
| 22.D03 | Extra: [Multi-Tenant SaaS Analytics](chapters/chapter-22-system-design/more-designs/03-multi-tenant-saas-analytics.md) | ⬜ todo |  |  |
| 22.D04 | Extra: [ML Feature Platform](chapters/chapter-22-system-design/more-designs/04-ml-feature-platform.md) | ⬜ todo |  |  |
| 22.D05 | Extra: [Logging and Observability Platform](chapters/chapter-22-system-design/more-designs/05-logging-observability-platform.md) | ⬜ todo |  |  |
| 22.D06 | Extra: [GDPR / DPDP Deletion at Scale](chapters/chapter-22-system-design/more-designs/06-gdpr-deletion-at-scale.md) | ⬜ todo |  |  |
| 22.D07 | Extra: [Multi-Region Data Platform](chapters/chapter-22-system-design/more-designs/07-multi-region-data-platform.md) | ⬜ todo |  |  |
| 22.D08 | Extra: [Handling Pivots During a Design Round](chapters/chapter-22-system-design/more-designs/08-pivots-during-a-design-round.md) | ⬜ todo |  |  |
| 22.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-22-system-design/project/run_labs.sh) | ⬜ todo |  |  |
| 22.MORE | Run the extra labs: [project/run_more_labs.sh](chapters/chapter-22-system-design/project/run_more_labs.sh) | ⬜ todo |  |  |
| 22.TEST | Project tests pass: [project/run_local.sh](chapters/chapter-22-system-design/project/run_local.sh) | ⬜ todo |  |  |

## Ch 23: Production Scenario Questions ⭐

> Open: [chapters/chapter-23-production-scenarios/](chapters/chapter-23-production-scenarios/README.md) · Labs need: PySpark + Delta (Java 17)

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 23.01 | [How to Answer Production Scenario Questions](chapters/chapter-23-production-scenarios/01-how-to-answer-scenario-questions.md) | ⬜ todo |  |  |
| 23.02 | [A Pipeline Failed Halfway: Rerun Without Duplicates](chapters/chapter-23-production-scenarios/02-rerun-without-duplicates.md) | ⬜ todo |  |  |
| 23.03 | [The Source Added, Removed or Renamed a Column](chapters/chapter-23-production-scenarios/03-schema-evolution.md) | ⬜ todo |  |  |
| 23.04 | [Data Arrived 2 Days Late](chapters/chapter-23-production-scenarios/04-late-data.md) | ⬜ todo |  |  |
| 23.05 | [Backfilling One Year of Historical Data](chapters/chapter-23-production-scenarios/05-backfill-one-year.md) | ⬜ todo |  |  |
| 23.06 | [A 20-Minute Job Now Takes 2 Hours](chapters/chapter-23-production-scenarios/06-slow-job.md) | ⬜ todo |  |  |
| 23.07 | [Executor OOM Errors](chapters/chapter-23-production-scenarios/07-executor-oom.md) | ⬜ todo |  |  |
| 23.08 | [Duplicate Records in the Target Table](chapters/chapter-23-production-scenarios/08-duplicates-in-target.md) | ⬜ todo |  |  |
| 23.09 | [Handling the Small-File Problem](chapters/chapter-23-production-scenarios/09-small-files.md) | ⬜ todo |  |  |
| 23.10 | [Reducing Cloud Cost by 30%](chapters/chapter-23-production-scenarios/10-reduce-cloud-cost.md) | ⬜ todo |  |  |
| 23.11 | [Full Load vs Incremental Load: When to Use Each](chapters/chapter-23-production-scenarios/11-full-vs-incremental.md) | ⬜ todo |  |  |
| 23.12 | [The Dev → Prod Deployment Process](chapters/chapter-23-production-scenarios/12-dev-to-prod-deployment.md) | ⬜ todo |  |  |
| 23.13 | [Mini Project: "The Dashboard Numbers Are Wrong"](chapters/chapter-23-production-scenarios/13-mini-project-wrong-dashboard-numbers.md) | ⬜ todo |  |  |
| 23.14 | [Exercises](chapters/chapter-23-production-scenarios/14-exercises.md) | ⬜ todo |  |  |
| 23.15 | [Solutions](chapters/chapter-23-production-scenarios/15-solutions.md) | ⬜ todo |  |  |
| 23.16 | [Interview Questions: the 12 Scenarios as 60-Second Answers](chapters/chapter-23-production-scenarios/16-interview-questions.md) | ⬜ todo |  |  |
| 23.17 | [Practice Plan and Checklist](chapters/chapter-23-production-scenarios/17-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 23.S01 | Extra: [Kafka Consumer Lag Keeps Growing](chapters/chapter-23-production-scenarios/more-scenarios/01-kafka-consumer-lag.md) | ⬜ todo |  |  |
| 23.S02 | Extra: [The Airflow Scheduler Looks Stuck](chapters/chapter-23-production-scenarios/more-scenarios/02-airflow-scheduler-stuck.md) | ⬜ todo |  |  |
| 23.S03 | Extra: [The Warehouse Bill Doubled](chapters/chapter-23-production-scenarios/more-scenarios/03-warehouse-cost-spike.md) | ⬜ todo |  |  |
| 23.S04 | Extra: [Source and Target Don't Match](chapters/chapter-23-production-scenarios/more-scenarios/04-source-target-reconciliation.md) | ⬜ todo |  |  |
| 23.S05 | Extra: [The Daylight-Saving / Time-Zone Bug](chapters/chapter-23-production-scenarios/more-scenarios/05-dst-timezone-bug.md) | ⬜ todo |  |  |
| 23.S06 | Extra: [PII Leaked Into the Wrong Place](chapters/chapter-23-production-scenarios/more-scenarios/06-pii-leak.md) | ⬜ todo |  |  |
| 23.S07 | Extra: [A Backfill Collided With the Daily Run](chapters/chapter-23-production-scenarios/more-scenarios/07-backfill-collides-with-daily-run.md) | ⬜ todo |  |  |
| 23.S08 | Extra: [The Source API Rate-Limits Us](chapters/chapter-23-production-scenarios/more-scenarios/08-api-rate-limits.md) | ⬜ todo |  |  |
| 23.S09 | Extra: [Permission and Credential Failures](chapters/chapter-23-production-scenarios/more-scenarios/09-permission-and-credential-failures.md) | ⬜ todo |  |  |
| 23.S10 | Extra: [Communicating an SLA Breach](chapters/chapter-23-production-scenarios/more-scenarios/10-communicating-an-sla-breach.md) | ⬜ todo |  |  |
| 23.S11 | Extra: [Revenue Dropped, but Every Job Is Green](chapters/chapter-23-production-scenarios/more-scenarios/11-silent-upstream-schema-change.md) | ⬜ todo |  |  |
| 23.S12 | Extra: [The Job Succeeded but Wrote Zero Rows](chapters/chapter-23-production-scenarios/more-scenarios/12-job-succeeded-but-wrote-zero-rows.md) | ⬜ todo |  |  |
| 23.S13 | Extra: [Out-of-Order CDC Updates Overwrote Newer Data](chapters/chapter-23-production-scenarios/more-scenarios/13-out-of-order-cdc-updates.md) | ⬜ todo |  |  |
| 23.S14 | Extra: [A Bad Deploy Wrote Wrong Data](chapters/chapter-23-production-scenarios/more-scenarios/14-roll-back-a-bad-deploy.md) | ⬜ todo |  |  |
| 23.S15 | Extra: [The Dashboard Shows Yesterday's Data](chapters/chapter-23-production-scenarios/more-scenarios/15-stale-dashboard-freshness.md) | ⬜ todo |  |  |
| 23.S16 | Extra: [Facts Disappeared Because a Dimension Was Late](chapters/chapter-23-production-scenarios/more-scenarios/16-late-arriving-dimension.md) | ⬜ todo |  |  |
| 23.S17 | Extra: ["Just Make the Number Match"](chapters/chapter-23-production-scenarios/more-scenarios/17-pressure-to-change-a-number.md) | ⬜ todo |  |  |
| 23.S18 | Extra: [Postmortems and On-Call Handover](chapters/chapter-23-production-scenarios/more-scenarios/18-postmortems-and-on-call.md) | ⬜ todo |  |  |
| 23.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-23-production-scenarios/project/run_labs.sh) | ⬜ todo |  |  |
| 23.MORE | Run the extra labs: [project/run_more_labs.sh](chapters/chapter-23-production-scenarios/project/run_more_labs.sh) | ⬜ todo |  |  |
| 23.TEST | Project tests pass: [project/run_local.sh](chapters/chapter-23-production-scenarios/project/run_local.sh) | ⬜ todo |  |  |

## Ch 24: DSA Basics & Behavioral Rounds

> Open: [chapters/chapter-24-dsa-behavioral/](chapters/chapter-24-dsa-behavioral/README.md) · Labs need: Python only

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 24.01 | [DSA Rounds for Data Engineers, and the Python Toolkit](chapters/chapter-24-dsa-behavioral/01-dsa-rounds-for-data-engineers.md) | ⬜ todo |  |  |
| 24.02 | [Arrays, Strings, Hashmaps and Sets](chapters/chapter-24-dsa-behavioral/02-arrays-strings-hashmaps.md) | ⬜ todo |  |  |
| 24.03 | [Two Pointers and Sliding Window](chapters/chapter-24-dsa-behavioral/03-two-pointers-sliding-window.md) | ⬜ todo |  |  |
| 24.04 | [Sorting and Binary Search](chapters/chapter-24-dsa-behavioral/04-sorting-binary-search.md) | ⬜ todo |  |  |
| 24.05 | [Stacks, Queues and Heaps](chapters/chapter-24-dsa-behavioral/05-stacks-queues-heaps.md) | ⬜ todo |  |  |
| 24.06 | [Data Engineering Coding Problems](chapters/chapter-24-dsa-behavioral/06-data-engineering-coding-problems.md) | ⬜ todo |  |  |
| 24.07 | [The 75–100 Problem Plan](chapters/chapter-24-dsa-behavioral/07-practice-plan-100-problems.md) | ⬜ todo |  |  |
| 24.08 | [Behavioral Rounds and the STAR Format](chapters/chapter-24-dsa-behavioral/08-behavioral-star.md) | ⬜ todo |  |  |
| 24.09 | [Your Story Bank: Challenge, Failure, Conflict, Ownership, Tight Deadline](chapters/chapter-24-dsa-behavioral/09-story-bank.md) | ⬜ todo |  |  |
| 24.10 | ["Explain Your Project End to End" (2-Minute and 10-Minute Versions)](chapters/chapter-24-dsa-behavioral/10-explain-your-project.md) | ⬜ todo |  |  |
| 24.11 | [Mini Project: A Mock Interview Loop](chapters/chapter-24-dsa-behavioral/11-mini-project-mock-interview-loop.md) | ⬜ todo |  |  |
| 24.12 | [Exercises](chapters/chapter-24-dsa-behavioral/12-exercises.md) | ⬜ todo |  |  |
| 24.13 | [Solutions](chapters/chapter-24-dsa-behavioral/13-solutions.md) | ⬜ todo |  |  |
| 24.14 | [Interview Questions](chapters/chapter-24-dsa-behavioral/14-interview-questions.md) | ⬜ todo |  |  |
| 24.15 | [Practice Plan and Checklist](chapters/chapter-24-dsa-behavioral/15-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 24.TEST | Project tests pass: [project/run_local.sh](chapters/chapter-24-dsa-behavioral/project/run_local.sh) | ⬜ todo |  |  |

# 17: Practice Plan and Checklist

## 5-day plan (about 2 hours a day)
| Day | Do | Done when |
|---|---|---|
| 1 | Lessons 01–03, labs 02–03, exercises 1–8 | You can size a cluster on paper and explain every spark-submit flag |
| 2 | Lesson 04, lab 04, exercises 9–10 | You can describe the same pipeline in Workflows, ADF and Step Functions |
| 3 | Lessons 05–07, labs 05 and 07, exercises 11–16 | You can explain why watermark-only loses data and how overlap + MERGE fixes it |
| 4 | Lessons 08–10, labs 08 and 10, exercises 17–23 | You can write a parallel JDBC read with correct bounds and a safe write |
| 5 | Lesson 11 (run `./run_local.sh`, then "make it yours" 1–3), lessons 12–13, interview questions | Mini project extended; Project 2 plan and resume bullets drafted |

## Roadmap checklist (Chapter 12)
### 12.1 Cloud deployment
- [ ] Spark on Databricks, AWS EMR, GCP Dataproc, Azure Synapse / HDInsight → [01](01-spark-on-cloud-platforms.md)
- [ ] Cluster sizing and cost → [02](02-cluster-sizing-and-cost.md)
- [ ] spark-submit and its parameters → [03](03-spark-submit.md)

### 12.2 Cloud orchestration
- [ ] Databricks Workflows → [04](04-cloud-orchestration.md)
- [ ] Azure Data Factory triggering Databricks → [04](04-cloud-orchestration.md)
- [ ] AWS Step Functions / Glue → [04](04-cloud-orchestration.md)
- [ ] GCP Composer (Airflow) → [04](04-cloud-orchestration.md) (Airflow itself: Ch 16)

### 12.3 API reading
- [ ] Reading REST APIs in Spark: pagination, auth (tokens), rate limits → [05](05-reading-rest-apis.md)
- [ ] Converting API JSON into DataFrames → [06](06-api-json-to-dataframes.md)
- [ ] Incremental API loads (watermark / last-updated column) → [07](07-incremental-api-loads.md)

### 12.4 Integrations
- [ ] JDBC (Postgres, MySQL, SQL Server), parallel reads with `partitionColumn` → [08](08-jdbc-parallel-reads.md)
- [ ] Spark with Snowflake, Kafka, Cassandra, MongoDB → [09](09-connectors-snowflake-kafka-cassandra-mongo.md) ⚠️ snippets not run
- [ ] Writing to cloud storage and warehouses → [10](10-writing-to-cloud-storage-and-warehouses.md)

### Project 2
- [ ] Incremental loads (not full refresh) → [11](11-mini-project-api-and-jdbc-to-lakehouse.md), [12](12-project-2-production-grade.md)
- [ ] Handling of late and bad data → [07](07-incremental-api-loads.md), [12](12-project-2-production-grade.md)
- [ ] Performance tuning, with before/after numbers documented → [Ch 11 L12](../chapter-11-spark-performance-tuning/12-mini-project-slow-to-fast.md)
- [ ] Unit tests (pytest + chispa) → [12](12-project-2-production-grade.md)
- [ ] CI/CD pipeline → Ch 19

### Part D: Resume & job readiness
- [ ] Bullets in action + technology + result format → [13](13-resume-checkpoint.md)
- [ ] Honest framing of prior experience → [13](13-resume-checkpoint.md)
- [ ] GitHub profile, LinkedIn → [13](13-resume-checkpoint.md)
- [ ] One certification before applying → [13](13-resume-checkpoint.md)
- [ ] One-page resume matched to job descriptions → [13](13-resume-checkpoint.md)

## Self-check before Phase 3
- [ ] I can explain a full ingestion design (API + DB → lakehouse) including state, retries, late data and re-runs.
- [ ] I know which parts of my answers depend on a specific cloud and which are portable.
- [ ] My Project 2 repo has a README, tests and real numbers.

Next chapter: [Chapter 13: Kafka & Event Streaming](../chapter-13-kafka-event-streaming/README.md)

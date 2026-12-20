# 10: Orchestration and Transformations: Composer, Workflows, Dataform

> Airflow (as Cloud Composer) runs most data pipelines on GCP. Lighter jobs use Workflows and Cloud Scheduler. SQL transformations inside BigQuery are Dataform's job (or dbt's).

The Airflow concepts are Ch 16 and the capstone DAG is in Ch 31; this lesson is about the GCP-managed versions.

---

## 1. Picking the orchestrator
| Tool | Is | Good for | Watch out |
|---|---|---|---|
| **Cloud Composer 3** | Managed Apache Airflow | Many dependent tasks across systems, backfills, retries, SLAs | An environment costs money even when idle; size it |
| **Workflows** | Serverless YAML/JSON state machine calling HTTP APIs | A few steps: call an API, start a load job, wait, notify | Not built for hundreds of tasks or backfills |
| **Cloud Scheduler** | Managed cron | Trigger one thing on a schedule (a Workflow, a Cloud Run job, a Pub/Sub message) | No dependencies |
| **BigQuery scheduled queries** | Cron for one SQL statement | A single rollup | No DAG, no tests |
| **Dataform** workflows | Runs a SQL DAG in BigQuery on a schedule | SQL transformations with tests | BigQuery only |
| Eventarc | Event routing (a file lands → run something) | Event-driven loads | |

A typical FoodRun setup: Datastream and a Pub/Sub BigQuery subscription bring data in continuously; Composer runs the daily DAG (wait for data → Dataform build → quality checks → publish → notify); Workflows handles a couple of small API jobs.

## 2. Airflow on Composer: the GCP operators
```python
from airflow.providers.google.cloud.operators.bigquery import BigQueryInsertJobOperator
from airflow.providers.google.cloud.operators.dataflow import DataflowStartFlexTemplateOperator
from airflow.providers.google.cloud.operators.dataproc import DataprocCreateBatchOperator
from airflow.providers.google.cloud.transfers.gcs_to_bigquery import GCSToBigQueryOperator
from airflow.providers.google.cloud.sensors.gcs import GCSObjectExistenceSensor
```
- Run each task as its own service account where possible; keep secrets in **Secret Manager** (Composer can use it as the Airflow secrets backend).
- Don't process data on Airflow workers; start BigQuery, Dataflow or Spark jobs and wait for them (deferrable operators save worker slots).
- The DAGs folder is a GCS bucket; deploy with CI (`gcloud storage rsync`), never by hand.

## 3. Dataform vs dbt
| | Dataform | dbt |
|---|---|---|
| Language | SQLX (SQL + config block + JavaScript) | SQL + Jinja |
| Runs | Inside BigQuery, managed, free (you pay for queries) | dbt Core anywhere, or dbt Cloud / dbt platform |
| Warehouses | BigQuery only | Many |
| Tests | Assertions (uniqueness, non-null, row conditions) | Generic and singular tests, packages |
| Incremental | `type: "incremental"` with `updatePartitionFilter` | `materialized='incremental'`, merge strategies |
Pick Dataform for a BigQuery-only shop that wants zero infrastructure; pick dbt for multi-warehouse teams or when you want its ecosystem (Ch 17).

```sqlx
config {
  type: "incremental",
  uniqueKey: ["order_id"],
  bigquery: { partitionBy: "order_date", clusterBy: ["city"] },
  assertions: { uniqueKey: ["order_id"], nonNull: ["order_id", "order_date"] }
}
SELECT order_id, city, status, total, DATE(placed_at, 'Asia/Kolkata') AS order_date
FROM ${ref("stg_orders")}
${when(incremental(), `WHERE placed_at > (SELECT MAX(placed_at) FROM ${self()})`)}
```

## Check yourself
1. When is Workflows enough, and when do you need Composer?
2. Why shouldn't an Airflow task load a 5 GB file into pandas on the worker?
3. Dataform or dbt for a team using BigQuery and Snowflake?

---

**Next:** [11: Governance and Security on GCP](11-governance-and-security.md)

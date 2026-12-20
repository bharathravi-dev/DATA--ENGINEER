# 01: Google Cloud for Data Engineers

> Google Cloud's data platform is built around **BigQuery**: a serverless warehouse that most other services feed or read. Learn the resource model and IAM first, then the half-dozen services that move and shape data.

**Code:** [project/common.py](project/common.py), [project/emulators.sh](project/emulators.sh), [project/gcp_real/00_setup.sh](project/gcp_real/00_setup.sh)

---

## 1. Resource hierarchy
```
Organization (example.com)
└── Folders (prod / non-prod, or per business unit)
    └── Projects (foodrun-data-prod, foodrun-data-dev)   ← billing, APIs, quotas, most IAM live here
        └── Resources (buckets, datasets, topics, jobs)
```
- A **project** is the unit of billing and isolation. Use separate projects per environment, and often per team or domain.
- IAM policies are inherited downward: a role granted on a folder applies to every project below it.
- **Labels** (`team=growth`, `env=prod`) on resources flow into the billing export, so you can split cost by team.

## 2. IAM in one table
| Concept | Example | Rule |
|---|---|---|
| Principal | `user:`, `group:`, `serviceAccount:` | Grant to groups, not people |
| Role | `roles/bigquery.dataViewer` | Use predefined or custom roles; avoid basic Owner/Editor |
| Where | Organization, folder, project, dataset, table, bucket, topic | Grant at the lowest level that works |
| Service account | `sa-transform@project.iam.gserviceaccount.com` | One per job; no downloaded keys (use attached SAs or Workload Identity Federation) |

BigQuery needs two kinds of permission: **data access** on the dataset (`dataViewer`, `dataEditor`) and the right to **run jobs** in a project (`bigquery.jobUser`). The project that runs the job pays for it, even if the data lives elsewhere.

## 3. The services you'll use
| Need | Service | AWS / Azure equivalent |
|---|---|---|
| Object storage / data lake | **Cloud Storage** (GCS) | S3 / ADLS Gen2 |
| Warehouse + lakehouse | **BigQuery** (with Iceberg/BigLake tables over GCS) | Redshift, Athena / Synapse, Fabric |
| Messaging | **Pub/Sub**; Managed Service for Apache Kafka | SNS+SQS, Kinesis, MSK / Event Hubs |
| Stream + batch processing | **Dataflow** (Apache Beam) | Kinesis Data Analytics (Flink), Glue / Stream Analytics |
| Spark | **Dataproc**, Serverless for Apache Spark | EMR, Glue / HDInsight, Databricks |
| CDC from databases | **Datastream** | DMS / Data Factory CDC |
| Orchestration | **Cloud Composer** (managed Airflow), Workflows, Cloud Scheduler | MWAA, Step Functions / Data Factory |
| SQL transformations | **Dataform** (or dbt) | dbt on any |
| Catalog, quality, lineage | **Dataplex** (now presented as Knowledge Catalog) | Glue Catalog, DataZone / Purview |
| Operational stores | Bigtable, Spanner, Firestore, AlloyDB, Cloud SQL | DynamoDB, Aurora / Cosmos DB, Azure SQL |
| BI | Looker, Looker Studio | QuickSight / Power BI |
| AI | Vertex AI (Gemini models), BigQuery ML and AI functions | SageMaker, Bedrock / Azure AI |

## 4. Regions
- BigQuery datasets live in a **region** (`asia-south1`, Mumbai) or **multi-region** (`US`, `EU`). A query can't join tables in different locations; copy or replicate first.
- Keep the bucket, the dataset and the Dataflow job in the same region: cross-region traffic costs money and adds latency.
- For data that must stay in India (RBI rules for payment data, Ch 26), pick an India region and enforce it with an organization policy (`gcp.resourceLocations`).

## 5. How the labs run here
| Service | Locally | Real version |
|---|---|---|
| Pub/Sub, Bigtable | Google's official emulators in Docker (`emulators.sh`) | Same client code, no emulator env var |
| Cloud Storage | `gcp-storage-emulator` (Python) | Same client code |
| Dataflow | Apache Beam on the DirectRunner | `--runner=DataflowRunner` ([dataflow_run.sh](project/gcp_real/dataflow_run.sh)) |
| BigQuery | No official emulator. Labs write **real BigQuery SQL**; `common.bq()` translates it with sqlglot and runs it on DuckDB | [bigquery.sql](project/gcp_real/bigquery.sql) |
| Cost | Computed with BigQuery's billing rules (lab 04) | `INFORMATION_SCHEMA.JOBS` |

The client libraries switch to an emulator when `PUBSUB_EMULATOR_HOST`, `BIGTABLE_EMULATOR_HOST` or `STORAGE_EMULATOR_HOST` is set (`common.py` sets them). Remove those and the same code talks to Google Cloud.

## Check yourself
1. Why use separate projects for prod and dev rather than separate datasets in one project?
2. A user can read a dataset but gets "Access Denied: bigquery.jobs.create". What's missing?
3. Why can't you join a table in `US` with one in `asia-south1`?

---

**Next:** [02: Cloud Storage: the Landing Zone](02-cloud-storage.md)

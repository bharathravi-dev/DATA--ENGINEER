# Chapter 18: Cloud Platform, Pick ONE and Go Deep 🎓

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-18-cloud-platform-pick-one-and-go-deep) (Phase 3, covered in the course 🎓).
> Previous: [Chapter 17: Modern Data Stack, dbt & Cloud Warehouses](../chapter-17-dbt-cloud-warehouses/README.md) · Next: [Chapter 19: DevOps for Data](../chapter-19-devops-for-data/README.md)
>
> **Before you start:** Finish Ch 17 (and Ch 13 for streaming). Needs Python and Node.js for the local AWS (moto) and Azure (Azurite) emulators; no cloud account.

## Why this chapter matters
- **Every data engineering job is on a cloud.** Interviews expect you to know one cloud deeply and map the others.
- **Security and cost reviews happen at the cloud layer**: IAM, networking, storage policies and the bill.
- **The managed services change the design**: event-driven ingestion, serverless SQL, catalogs and managed identities replace a lot of custom code.

## How this chapter is organised
AWS and Azure run **locally on emulators**: moto (S3, IAM/STS, Glue Data Catalog, Kinesis) and Azurite (Azure Blob). Policy decisions come from a small evaluator because moto doesn't enforce IAM, and an ADF pipeline JSON runs through a small interpreter. Anything that needs a real account (networking, Databricks, Event Hubs, Bedrock, GCP) is explained with ⚠️ NOT RUN examples. Labs ran on 2026-12-15; outputs in [project/results/](project/results/).

| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [01-service-mapping-and-choosing.md](01-service-mapping-and-choosing.md) ⭐ | AWS / Azure / GCP mapping, how the chapter emulates the cloud, choosing your cloud | | 30 min |
| [02-aws-s3.md](02-aws-s3.md) ⭐ | Keys and prefixes, partitioned layout, small files, storage classes, lifecycle, versioning | lab 02 | 1 hr |
| [03-aws-iam-ec2.md](03-aws-iam-ec2.md) ⭐⭐ | Policy evaluation, least privilege, roles and temporary credentials, EC2 basics | lab 03 | 1 hr |
| [04-aws-emr-glue-athena-redshift.md](04-aws-emr-glue-athena-redshift.md) ⭐ | Glue Data Catalog, crawlers vs registration, Glue vs EMR, Athena, Lake Formation | lab 04 | 1 hr |
| [05-aws-kinesis-lambda-bedrock.md](05-aws-kinesis-lambda-bedrock.md) | Shards and partition keys, Firehose/MSK, Lambda consumers, Bedrock | lab 05 | 45 min |
| [06-azure-storage-databricks.md](06-azure-storage-databricks.md) ⭐⭐ | ADLS Gen2 and HNS, Entra/RBAC/SAS, tiers, Azure Databricks with Unity Catalog | lab 06 | 1 hr |
| [07-azure-data-factory.md](07-azure-data-factory.md) ⭐ | Linked services, datasets, activities, parameters, metadata-driven pipelines, triggers | lab 07 | 1 hr |
| [08-azure-security-streaming-fabric-ai.md](08-azure-security-streaming-fabric-ai.md) | Managed identities, Key Vault, Event Hubs (Kafka), Fabric, AI Foundry | | 45 min |
| [09-gcp-track.md](09-gcp-track.md) | GCS, Dataproc, Composer, Cloud SQL, BigQuery, Pub/Sub + Dataflow, Vertex AI | | 45 min |
| [10-networking-and-security-common.md](10-networking-and-security-common.md) ⭐ | VPC/VNet, private endpoints, least privilege, encryption, audit | | 45 min |
| [11-cost-optimization.md](11-cost-optimization.md) ⭐ | Spot, autoscaling, auto-termination, storage tiers, network costs, FinOps | lab 11 | 30 min |
| [12-mini-project-foodrun-landing.md](12-mini-project-foodrun-landing.md) ⭐⭐ | **Mini project:** event-driven S3 landing → curated Parquet + Glue, quarantine, idempotent replay, verified, least privilege, Azure DR copy | project | 2 hrs |
| [17-whats-new-2026.md](17-whats-new-2026.md) | 2026 updates: Fabric Runtime 2.0 (Spark 4.1), materialized lake views, mirroring, migration assistants, OneLake | | 20 min |
| [13-exercises.md](13-exercises.md) | 22 exercises | | |
| [14-solutions.md](14-solutions.md) | Solutions (4 checked by a script) | | |
| [15-interview-questions.md](15-interview-questions.md) | 26 interview questions + rapid-fire | | |
| [16-practice-plan-and-checklist.md](16-practice-plan-and-checklist.md) | 6-day plan and roadmap checklist | | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
2. Install Node.js (for Azurite; `npx` downloads it on first start).
3. `./emulators.sh start` (moto on :5000, Azurite on :10000), then `./run_labs.sh` (7 labs, ~1 min) or `./run_labs.sh 04`.
4. `./run_local.sh` runs the mini project and the 7 tests.
5. `./emulators.sh stop` when done. The emulators keep state in memory (moto) and `work/azurite/`.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 7: Delta Lake, medallion layout | Ch 19: Terraform for buckets, roles, workspaces; CI with OIDC |
| Ch 11–12: Spark tuning, spark-submit, cloud APIs | Ch 20: governance (Lake Formation, Unity Catalog, Purview) |
| Ch 13–14: Kafka, streaming, CDC | Ch 21: Bedrock, AI Foundry, Vertex AI |
| Ch 16: Airflow (MWAA, Composer) | Ch 22, 25: system design and architecture on a cloud |
| Ch 17: warehouses (Redshift, Fabric, BigQuery) | Ch 26: security, cost, reliability as NFRs |

## Key references
| Resource | Why |
|---|---|
| [AWS Analytics Lens (Well-Architected)](https://docs.aws.amazon.com/wellarchitected/latest/analytics-lens/analytics-lens.html) ⚠️ VERIFY URL | AWS data platform best practices |
| [Amazon S3 User Guide](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html) | Layout, lifecycle, security |
| [IAM policy evaluation logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html) | How AWS decides |
| [Azure Databricks documentation](https://learn.microsoft.com/en-us/azure/databricks/) | Unity Catalog, compute, jobs |
| [Azure Data Factory documentation](https://learn.microsoft.com/en-us/azure/data-factory/) | Pipelines, expressions, triggers |
| [Azure Well-Architected: data platform guides](https://learn.microsoft.com/en-us/azure/architecture/) | Reference architectures |
| [Google Cloud data analytics docs](https://cloud.google.com/docs/data) ⚠️ VERIFY URL | GCP services |
| [moto](https://docs.getmoto.org/) and [Azurite](https://learn.microsoft.com/en-us/azure/storage/common/storage-use-azurite) | The emulators used here |

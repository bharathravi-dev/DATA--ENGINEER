# 01: Service Mapping and Choosing Your Cloud

> The three clouds offer the same building blocks under different names. Learn the mapping once, go deep on one cloud (Azure + Databricks has the most openings in India, AWS is second), and you can read any architecture diagram.

## What you'll learn
- The service mapping table (memorize it)
- How the building blocks fit into one data platform
- How this chapter runs AWS and Azure locally (emulators)
- How to pick your deep-dive cloud

---

## 1. The mapping
| Purpose | AWS | Azure | GCP |
|---|---|---|---|
| Object storage | S3 | Blob Storage / ADLS Gen2 | Cloud Storage (GCS) |
| Managed Spark | EMR, Glue | Azure Databricks, Synapse Spark, Fabric Spark | Dataproc |
| Orchestration | MWAA (Airflow), Step Functions | Data Factory | Cloud Composer (Airflow), Workflows |
| Streaming | Kinesis, MSK (Kafka) | Event Hubs (Kafka API) | Pub/Sub, Managed Kafka |
| Stream processing | Managed Flink, Glue streaming | Stream Analytics, Databricks | Dataflow (Apache Beam) |
| Warehouse | Redshift | Synapse / Fabric Warehouse | BigQuery |
| Catalog | Glue Data Catalog, Lake Formation | Unity Catalog (Databricks), Purview | Dataplex, BigLake |
| Relational DB | RDS, Aurora | Azure SQL, Azure Database for PostgreSQL | Cloud SQL, AlloyDB |
| NoSQL | DynamoDB | Cosmos DB | Bigtable, Firestore |
| Compute | EC2 | Virtual Machines | Compute Engine |
| Containers | EKS, ECS | AKS | GKE |
| Serverless functions | Lambda | Functions | Cloud Run functions |
| Secrets | Secrets Manager | Key Vault | Secret Manager |
| Identity | IAM (+ Identity Center) | Entra ID + Azure RBAC | Cloud IAM |
| Monitoring | CloudWatch | Azure Monitor / Log Analytics | Cloud Monitoring / Logging |
| AI / LLM | Bedrock, SageMaker | AI Foundry (Azure OpenAI) | Vertex AI |

## 2. One platform, three dialects
```
sources ──► ingestion ──────────► object storage (bronze/silver/gold, Delta/Iceberg) ──► warehouse / SQL ──► BI, ML
           (Kinesis | Event Hubs |      S3 | ADLS Gen2 | GCS                           Redshift | Fabric |
            Pub/Sub, DMS | ADF)         processed by EMR/Glue | Databricks | Dataproc   BigQuery, Databricks SQL
orchestration: MWAA/Step Functions | ADF/Databricks Workflows | Composer
security: IAM roles | managed identities + RBAC | service accounts       catalog: Glue/LF | Unity Catalog | Dataplex
```
Everything you built in Chapters 7–17 (Delta, Spark, Kafka, Airflow, dbt) runs on all three; the cloud adds storage, identity, networking, managed services and a bill.

## 3. How this chapter runs the cloud locally
| Emulator | Emulates | Used in |
|---|---|---|
| **moto** (server mode on :5000) | S3, IAM/STS, Glue Data Catalog, Kinesis | labs 02–05, mini project |
| **Azurite** (:10000) | Azure Blob Storage (not the ADLS dfs endpoint) | labs 06–07, mini project |
| `iam_eval.py` | IAM policy decisions (moto stores policies but doesn't enforce them) | lab 03, mini project |
| `adf_runner.py` | A small subset of Azure Data Factory pipeline JSON | lab 07 |

What emulators can't show: real performance, real enforcement of every permission, networking, quotas and pricing. Lessons mark such parts ⚠️ NOT RUN. When you get a free-tier or trial account, repeat the mini project for real (lesson 12, "make it yours").

## 4. Choosing the deep-dive cloud
- Look at job posts in your target city and companies: count AWS vs Azure vs GCP.
- In India: Azure + Databricks is very common in services companies and enterprises; AWS in product companies and startups; GCP in fewer but often data-heavy companies.
- Certifications that map to this roadmap: AWS Certified Data Engineer – Associate, Microsoft DP-203 successor (DP-700, Fabric Data Engineer), Databricks Certified Data Engineer Associate/Professional, Google Professional Data Engineer ⚠️ VERIFY current names.
- This chapter goes deep on **AWS (lessons 02–05)** and **Azure (06–08)** because the roadmap's two top choices are those; GCP gets the mapping and key services (09).

## 5. Interview answer
> "The clouds map closely: S3 / ADLS / GCS for storage, EMR-Glue / Databricks / Dataproc for Spark, Kinesis-MSK / Event Hubs / Pub/Sub for streaming, Redshift / Fabric / BigQuery for warehousing, IAM / Entra ID / Cloud IAM for identity. I've gone deep on <your cloud>; on the others I know the equivalent service and its main difference."

---

**Next:** [02: AWS S3 for Data Lakes](02-aws-s3.md)

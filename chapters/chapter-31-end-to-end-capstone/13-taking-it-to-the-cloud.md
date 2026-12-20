# 13: Taking It to the Cloud

> The local platform maps one-to-one onto every major cloud. Interviewers often ask "how would you run this in production on AWS / Azure / GCP?" Answer box by box, then talk about the things that only matter in production: security, cost and operations.

---

## 1. The mapping
| Local box | AWS | Azure | GCP | Databricks | Snowflake-centred |
|---|---|---|---|---|---|
| Postgres | RDS / Aurora PostgreSQL | Azure Database for PostgreSQL | Cloud SQL / AlloyDB | (source stays in the cloud DB) | (same) |
| Debezium + Connect | MSK Connect + Debezium, or DMS | Debezium on Event Hubs (Kafka API), or ADF CDC | Datastream | Lakeflow Connect / partner CDC | Openflow, Snowpipe Streaming, or Fivetran |
| Kafka | MSK / MSK Serverless | Event Hubs (Kafka API) | Managed Service for Kafka, or Pub/Sub | (any of these) | Kafka connector → Snowpipe Streaming |
| Ratings API pull | Lambda / Glue Python shell | Functions / ADF | Cloud Run jobs / Functions | Notebook job | External access + stored procedure |
| Spark + Delta | EMR / Glue on S3 | Databricks or Fabric on ADLS | Dataproc / Serverless Spark on GCS (Iceberg or Delta) | Jobs + Unity Catalog on DBFS/S3/ADLS | Snowpark; Iceberg tables |
| Bronze/silver storage | S3 | ADLS Gen2 / OneLake | GCS | Cloud storage + Unity Catalog | Internal or Iceberg external volumes |
| Warehouse + dbt | Redshift or Athena + dbt | Synapse / Fabric Warehouse + dbt | BigQuery + dbt | Databricks SQL + dbt | Snowflake + dbt |
| Airflow | MWAA | Airflow in Fabric Data Factory, or ADF | Cloud Composer | Lakeflow Jobs | Tasks / dbt Cloud jobs, or external Airflow |
| Quality gate | Glue Data Quality, dbt tests | Purview DQ, dbt tests | Dataplex data quality | Lakeflow expectations, Lakehouse Monitoring | Data metric functions, dbt tests |
| Dashboard | QuickSight | Power BI | Looker / Looker Studio | AI/BI Dashboards | Streamlit in Snowflake |
| Alerts | SNS → Slack/PagerDuty | Monitor action groups | Cloud Monitoring | Job notifications | Alerts + notification integrations |
| Secrets | Secrets Manager | Key Vault | Secret Manager | Secret scopes | Secrets objects |
| IaC | Terraform / CDK | Terraform / Bicep | Terraform | Terraform (Databricks provider) | Terraform (Snowflake provider) |

## 2. A reference AWS design
```
RDS Postgres ─► MSK Connect (Debezium) ─► MSK ─► EMR Serverless / Glue streaming ─► S3 (Delta or Iceberg, bronze/silver)
Partner API ─► Lambda (scheduled) ─► S3 bronze
S3 silver ─► Redshift Spectrum / Athena ─► dbt (staging, marts) ─► QuickSight
MWAA schedules everything · Secrets Manager · CloudWatch + SNS alerts · Lake Formation for access
```
Swap the boxes for Azure (Event Hubs, Databricks or Fabric, ADLS, Power BI, Key Vault) or GCP (Datastream, Pub/Sub or Kafka, Dataproc, GCS, BigQuery, Composer, Looker).

## 3. What changes in production
| Area | Local | Production |
|---|---|---|
| Secrets | Defaults in code (`foodrun/foodrun`) | Secret store; rotate; least-privilege DB user with only `REPLICATION` + `SELECT` on captured tables |
| Network | Everything on localhost | Private subnets, private endpoints, no public DB; TLS everywhere |
| Kafka | 1 broker, RF 1 | 3+ brokers across AZs, RF 3, `min.insync.replicas=2` |
| Spark | Local, once a day | Cluster or serverless; maybe a continuous stream for near-real-time |
| Storage | Local folders | Object storage with lifecycle rules, versioning, encryption |
| Access | Anyone on the laptop | Catalog permissions (Unity Catalog, Lake Formation), row/column security for PII |
| Ops | Drills by hand | Dashboards for lag, slot size, run time; on-call rotation; SLOs |

## 4. What it costs (rough, per month, at this tiny scale vs 1M orders/day)
| Item | Tiny | ~1M orders/day |
|---|---|---|
| Managed Kafka + Connect | ~$150–300 (smallest MSK/Event Hubs tiers) | ~$1.5–4k |
| Spark | <$50 (serverless minutes) | ~$2–6k |
| Warehouse + BI | ~$50–300 | ~$3–10k |
| Orchestration | ~$350 (MWAA/Composer minimum) | ~$500–1k |
These are order-of-magnitude figures for interview discussion; price it in the provider's calculator before committing. The fixed minimums (managed Kafka, managed Airflow) dominate at small scale, which is why small teams often choose a managed ELT tool plus scheduled jobs instead (Ch 26 FinOps).

## Check yourself
1. Which local component has the largest fixed monthly cost when moved to a cloud, and what would you replace it with at small scale?
2. What permissions does the CDC database user need, and no more?
3. Pick a cloud and describe the whole pipeline in four sentences.

---

**Next:** [14: Presenting the Capstone (Resume, Story, Demo)](14-presenting-the-capstone.md)

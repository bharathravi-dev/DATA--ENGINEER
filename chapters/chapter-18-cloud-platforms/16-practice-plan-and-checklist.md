# 16: Practice Plan and Checklist

## 6-day plan (about 2 hours a day)
| Day | Do | Done when |
|---|---|---|
| 1 | Install (README), `./emulators.sh start`; lessons 01–02, lab 02, exercises 1–4 | You can draw the mapping table and design an S3 layout from memory |
| 2 | Lessons 03–04, labs 03–04, exercises 5–8 | You can write a least-privilege policy and explain missing partitions |
| 3 | Lesson 05, lab 05, exercises 9–10 | You can explain shards, partial batch failures and idempotent consumers |
| 4 | Lessons 06–08, labs 06–07, exercises 11–16 | You can explain ADLS HNS, Unity Catalog access, ADF parameterization, managed identities |
| 5 | Lessons 09–11, lab 11, exercises 17–20 | You can map to GCP, describe private networking and cut a bill |
| 6 | Lesson 12: `./run_local.sh`, a "make it yours" item, exercises 21–22, interview questions | You can tell the mini project story and design a platform on your cloud |
After this chapter: get a free-tier/trial account on your chosen cloud and repeat the mini project for real; delete everything afterwards (and set a budget alert first).

## Roadmap checklist (Chapter 18)
### 18.1 Service mapping
- [ ] Memorize the mapping table → [01](01-service-mapping-and-choosing.md)

### 18.2 AWS track
- [ ] S3 (storage classes, lifecycle, partitioned layout) → [02](02-aws-s3.md)
- [ ] IAM roles and policies → [03](03-aws-iam-ec2.md)
- [ ] EC2 basics → [03](03-aws-iam-ec2.md)
- [ ] EMR (cluster, serverless) → [04](04-aws-emr-glue-athena-redshift.md)
- [ ] Glue (Data Catalog, crawlers, Glue jobs) → [04](04-aws-emr-glue-athena-redshift.md)
- [ ] Athena → [04](04-aws-emr-glue-athena-redshift.md)
- [ ] Kinesis → [05](05-aws-kinesis-lambda-bedrock.md)
- [ ] Lambda (event-driven triggers) → [05](05-aws-kinesis-lambda-bedrock.md), [12](12-mini-project-foodrun-landing.md)
- [ ] Redshift → [04](04-aws-emr-glue-athena-redshift.md), Ch 17 lesson 03
- [ ] Bedrock AI → [05](05-aws-kinesis-lambda-bedrock.md)

### 18.3 Azure track
- [ ] Blob Storage / ADLS Gen2 (hierarchical namespace) → [06](06-azure-storage-databricks.md)
- [ ] Azure Databricks → [06](06-azure-storage-databricks.md)
- [ ] Azure Data Factory (pipelines, linked services, datasets, triggers, parameterization, integration runtime) → [07](07-azure-data-factory.md)
- [ ] Key Vault, managed identities → [08](08-azure-security-streaming-fabric-ai.md)
- [ ] Synapse / Microsoft Fabric → [08](08-azure-security-streaming-fabric-ai.md), Ch 17 lesson 03
- [ ] Event Hubs → [08](08-azure-security-streaming-fabric-ai.md)
- [ ] AI Foundry → [08](08-azure-security-streaming-fabric-ai.md)

### 18.4 GCP track
- [ ] GCS, Dataproc, Composer, Cloud SQL, BigQuery, Pub/Sub, Dataflow, Vertex AI → [09](09-gcp-track.md)

### 18.5 Cloud concepts common to all
- [ ] Networking basics: VPC / VNet, private endpoints → [10](10-networking-and-security-common.md)
- [ ] IAM / RBAC, principle of least privilege → [10](10-networking-and-security-common.md)
- [ ] Cost optimization: spot instances, autoscaling, storage tiers, auto-termination → [11](11-cost-optimization.md)

---

**Next:** [17: What's New in 2026 (Microsoft Fabric)](17-whats-new-2026.md)

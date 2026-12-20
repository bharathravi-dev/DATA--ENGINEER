# 15: Interview Questions

> Answer out loud in 1–2 minutes, then check the lesson. ⭐ = very common.

## Cloud basics
1. ⭐ Map S3, EMR, Glue, Kinesis, Redshift and IAM to Azure and GCP. → [01](01-service-mapping-and-choosing.md)
2. Why did you choose your main cloud, and what do you know about the others? → [01](01-service-mapping-and-choosing.md)

## AWS
3. ⭐ How do you lay out a data lake on S3? What about small files? → [02](02-aws-s3.md)
4. Explain S3 storage classes and lifecycle rules. When does tiering cost more than it saves? → [02](02-aws-s3.md), [11](11-cost-optimization.md)
5. ⭐ How does IAM evaluate a request? Identity vs resource policies? → [03](03-aws-iam-ec2.md)
6. ⭐ How should a Glue/EMR job or a GitHub Action get AWS credentials? → [03](03-aws-iam-ec2.md)
7. Glue vs EMR vs EMR Serverless vs Athena. → [04](04-aws-emr-glue-athena-redshift.md)
8. ⭐ What is the Glue Data Catalog and why might Athena return no rows for new data? → [04](04-aws-emr-glue-athena-redshift.md)
9. What does Lake Formation add on top of S3 permissions? → [04](04-aws-emr-glue-athena-redshift.md)
10. Kinesis vs MSK vs Firehose. How do shards and partition keys work? → [05](05-aws-kinesis-lambda-bedrock.md)
11. ⭐ How do you make a Lambda stream consumer robust? → [05](05-aws-kinesis-lambda-bedrock.md)

## Azure
12. ⭐ What is ADLS Gen2 and why does the hierarchical namespace matter? → [06](06-azure-storage-databricks.md)
13. ⭐ How does Azure Databricks access ADLS securely with Unity Catalog? → [06](06-azure-storage-databricks.md)
14. Job clusters vs all-purpose clusters vs SQL warehouses vs serverless. → [06](06-azure-storage-databricks.md)
15. ⭐ Explain ADF linked services, datasets, activities, triggers and integration runtimes. → [07](07-azure-data-factory.md)
16. ⭐ How do you build a metadata-driven ADF pipeline? → [07](07-azure-data-factory.md)
17. Schedule vs tumbling window trigger. → [07](07-azure-data-factory.md)
18. ⭐ What is a managed identity? System vs user-assigned? → [08](08-azure-security-streaming-fabric-ai.md)
19. Control-plane vs data-plane RBAC roles. → [08](08-azure-security-streaming-fabric-ai.md)
20. How do Kafka clients talk to Event Hubs? → [08](08-azure-security-streaming-fabric-ai.md)

## GCP and common
21. Pub/Sub + Dataflow vs Kafka + Spark. → [09](09-gcp-track.md)
22. ⭐ How do you keep data traffic private between compute and storage? → [10](10-networking-and-security-common.md)
23. ⭐ Walk me through least privilege for a data platform. → [10](10-networking-and-security-common.md)
24. ⭐ The cloud bill doubled. What do you check first? → [11](11-cost-optimization.md)
25. When is Spot a bad idea? → [11](11-cost-optimization.md)
26. ⭐ Design an event-driven file ingestion pipeline. How do you handle duplicates and bad rows? → [12](12-mini-project-foodrun-landing.md)

## Rapid fire
- S3 consistency today? *Strong read-after-write for PUTs, overwrites, deletes and LIST.*
- `s3:ListBucket` resource? *The bucket ARN, not `bucket/*`.*
- Kinesis shard write limit? *1 MB/s or 1,000 records/s ⚠️ VERIFY.*
- Lambda max duration? *15 minutes.*
- Spot interruption notice on AWS? *2 minutes.*
- Path scheme for ADLS Gen2 in Spark? *`abfss://<container>@<account>.dfs.core.windows.net/`.*
- Azure role to read blobs with Entra ID? *Storage Blob Data Reader.*
- ADF component to reach an on-prem database? *Self-hosted integration runtime.*
- Event key in an S3 notification with a space? *URL-encoded (`+`); decode with `unquote_plus`.*
- Free private path from a VPC to S3? *Gateway endpoint.*
- Unity Catalog object pointing at a storage path? *External location (with a storage credential).*

---

**Next:** [16: Practice Plan and Checklist](16-practice-plan-and-checklist.md)

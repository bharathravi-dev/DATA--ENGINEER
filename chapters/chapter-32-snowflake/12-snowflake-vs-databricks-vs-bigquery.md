# 12: Snowflake vs Databricks vs BigQuery (and Redshift, Fabric)

> A favourite interview question. Answer with trade-offs, not loyalty: all of them can run a modern data platform; they differ in compute model, openness, pricing and where they're strongest.

---

| | Snowflake | Databricks | BigQuery | Redshift | Microsoft Fabric |
|---|---|---|---|---|---|
| Heritage | Cloud data warehouse → data/AI platform | Spark / lakehouse → data intelligence platform | Serverless warehouse on Google infra | AWS MPP warehouse | Unified SaaS on OneLake (Delta), Power BI |
| Storage | Native micro-partitions; Iceberg tables | Delta Lake (UniForm → Iceberg reads) in your cloud storage | Native Capacitor; BigLake/Iceberg | Native RMS; Spectrum on S3 | OneLake (Delta/Parquet) |
| Compute | Virtual warehouses (per-second credits) | Clusters, SQL warehouses, serverless (DBUs + cloud VMs) | Slots: on-demand per TB scanned or editions (autoscaling slots) | Provisioned nodes or Serverless (RPUs) | Capacity units (F SKUs) shared by all workloads |
| Strongest at | SQL analytics, ease of use, sharing, governance, zero-ops | Spark/ML/streaming, open formats, notebooks, large-scale engineering | Serverless SQL at huge scale, GCP integration, BI Engine | AWS-native warehousing | Microsoft shops, Power BI, one capacity bill |
| Streaming | Snowpipe Streaming, dynamic tables | Structured Streaming, Lakeflow declarative pipelines | Storage Write API, continuous queries | Streaming ingestion (Kinesis/MSK) | Eventstreams, Real-Time Intelligence |
| Governance | Horizon, RBAC, policies | Unity Catalog | IAM, Dataplex, policy tags | IAM, Lake Formation | Purview, OneLake security |
| Python | Snowpark | Native PySpark | BigQuery DataFrames, Spark procedures | Limited (via Spark/Glue) | Spark notebooks |

## How to choose (say this in an interview)
1. **Team skills:** SQL-first analysts and analytics engineers → Snowflake/BigQuery; Spark/ML engineers → Databricks.
2. **Workloads:** heavy ML/streaming/unstructured → Databricks; BI and SQL transformation → Snowflake/BigQuery; Power BI-centred → Fabric.
3. **Cloud:** BigQuery is GCP-only; Redshift AWS-only; Snowflake and Databricks run on all three.
4. **Openness:** need Spark/Trino/Flink on the same tables → open table formats (Delta/Iceberg) with an open catalog; all four now support Iceberg in some form.
5. **Cost model:** spiky ad-hoc → serverless/per-query; steady heavy → reserved capacity; always model your workload (lesson 07).
6. **Often both:** Databricks for engineering and ML, Snowflake or BigQuery for BI, shared through Iceberg/Delta and a catalog.

## Check yourself
1. Give one workload where you'd pick each of the three.
2. How do the compute pricing units differ (credits, DBUs, slots)?
3. What makes a multi-engine lakehouse possible in 2026?

---

**Next:** [13: Mini Project: FoodRun Orders on Snowflake](13-mini-project-foodrun-on-snowflake.md)

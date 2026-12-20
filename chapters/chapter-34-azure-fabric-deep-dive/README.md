# Chapter 34: Azure & Microsoft Fabric Deep Dive

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md) (cloud platforms). Added after the [course gap report](../../COURSE_GAP_REPORT.md).
> Previous: [Chapter 33: GCP Deep Dive](../chapter-33-gcp-deep-dive/README.md) · Next: [Chapter 35: Flink & Managed Streaming](../chapter-35-flink-managed-streaming/README.md)
>
> **Before you start:** Do this if you pick Azure in Ch 18 (Ch 14 and 30 help). Needs Python 3.11 to 3.13, Docker (Azurite, Event Hubs, Kusto, SQL Server) and Java 17+.

## Why this chapter matters
- Large Indian enterprises, banks and global capability centres run heavily on Microsoft: ADLS, Data Factory, Databricks, Synapse, Power BI, and since 2024 **Microsoft Fabric**. Ch 18 compared clouds; this chapter goes deep.
- **DP-700 (Fabric Data Engineer Associate)** is now *the* Microsoft data engineering certification (DP-203 retired in 2025). Lesson 12 maps every skill to this chapter.
- Architects get asked "Fabric or Databricks?", "how do we stop one team throttling the capacity?", "Mirroring or pipelines?" and "how do we migrate off Synapse?".

## How this chapter is organised
Lessons 01–03 cover the platform, storage and Event Hubs. 04–07 are the four engines: lakehouse Spark, pipelines and incremental loads, the T-SQL warehouse, and KQL real-time analytics. 08–11 cover Power BI Direct Lake, security and governance, CI/CD and monitoring, and the wider Azure estate (Databricks, Synapse, ADF). 12 is the DP-700 map. The mini project builds FoodRun's Fabric-style platform end to end. 18 covers the 2026 move to Runtime 2.0 and materialized lake views.

| File | What you'll learn | Time |
|---|---|---|
| [01-azure-and-fabric-for-data-engineers.md](01-azure-and-fabric-for-data-engineers.md) ⭐ | Entra ID, subscriptions, service map, capacities and CUs, OneLake | 45 min |
| [02-adls-onelake-storage.md](02-adls-onelake-storage.md) ⭐ | ADLS Gen2, OneLake, shortcuts, SAS vs managed identity, lifecycle | 45 min |
| [03-event-hubs-and-streaming-ingestion.md](03-event-hubs-and-streaming-ingestion.md) ⭐⭐ | Partitions, consumer groups, checkpoints, Kafka endpoint, Eventstream | 1 hr |
| [04-fabric-lakehouse-spark-delta.md](04-fabric-lakehouse-spark-delta.md) ⭐⭐⭐ | Medallion with Spark + Delta, MERGE, OPTIMIZE, V-Order, Fabric Spark | 1.5 hrs |
| [05-pipelines-dataflows-incremental-loads.md](05-pipelines-dataflows-incremental-loads.md) ⭐⭐⭐ | Watermark vs change tracking, Mirroring, Copy job, metadata-driven pipelines | 1.5 hrs |
| [06-fabric-warehouse-tsql.md](06-fabric-warehouse-tsql.md) ⭐⭐⭐ | Star schema, window functions, MERGE, RLS, masking, T-SQL limits | 1.5 hrs |
| [07-real-time-intelligence-kql.md](07-real-time-intelligence-kql.md) ⭐⭐⭐ | Eventhouse, update policies, KQL funnels, arg_max, anomalies | 1.5 hrs |
| [08-power-bi-direct-lake-semantic-models.md](08-power-bi-direct-lake-semantic-models.md) ⭐⭐ | Import vs DirectQuery vs Direct Lake, framing, what makes it fast | 45 min |
| [09-security-governance-purview.md](09-security-governance-purview.md) ⭐⭐⭐ | Workspace roles, item permissions, OneLake security, labels, Purview | 1 hr |
| [10-lifecycle-cicd-monitoring.md](10-lifecycle-cicd-monitoring.md) ⭐⭐ | Git integration, deployment pipelines, fabric-cicd, monitoring, errors | 1 hr |
| [11-azure-databricks-synapse-adf.md](11-azure-databricks-synapse-adf.md) ⭐⭐ | Databricks, Synapse, ADF; Fabric vs Databricks | 45 min |
| [12-dp-700-exam-map.md](12-dp-700-exam-map.md) ⭐ | Every DP-700 skill mapped to a lesson or lab | 20 min |
| [13-mini-project-foodrun-on-fabric.md](13-mini-project-foodrun-on-fabric.md) ⭐⭐⭐ | **Mini project:** CT → medallion → secured warehouse + Event Hubs → KQL | 3–4 hrs |
| [14-exercises.md](14-exercises.md) | 12 exercises | |
| [15-solutions.md](15-solutions.md) | Solutions (6 checked by code) | |
| [16-interview-questions.md](16-interview-questions.md) | 35 questions + rapid fire | |
| [17-practice-plan-and-checklist.md](17-practice-plan-and-checklist.md) | 2-week plan and checklist | |

**2026 updates**

| File | What you'll learn | Time |
|---|---|---|
| [18-fabric-runtime-2-and-materialized-lake-views.md](18-fabric-runtime-2-and-materialized-lake-views.md) ⭐⭐ | Runtime 2.0 (Spark 4.1, Delta 4.2): ANSI mode errors and fixes, a pre-upgrade scan, VARIANT, materialized lake views, upgrade checklist | 1 hr |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` (Azure SDKs, Kusto SDK, pymssql, PySpark 4 + Delta, delta-rs, DuckDB, pytest). Docker and Java 17+ are needed.
2. `./run_local.sh` starts the stack (Azurite, Event Hubs emulator, Kusto emulator, SQL Server 2022: all official Microsoft images), runs 7 labs, the mini project, the solutions and 7 tests in about 4–5 minutes. Outputs go to `results/`. Stop with `infra/down.sh`.
3. Optional: with an Azure account and a Fabric trial, follow `project/azure_real/README.md`, then clean up.

**What runs locally and what doesn't:** storage, Event Hubs, KQL and T-SQL run on Microsoft's own emulators and images with the real SDKs. Lakehouse code runs on local Spark 4 + Delta 4 (the same PySpark you'd run in a Fabric notebook). There is no Fabric emulator: capacities, workspaces, Direct Lake, OneLake security and deployment pipelines are explained in lessons, and real-cloud scripts are in `azure_real/`, marked **not run here**.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 1: SQL (window functions, MERGE) | Ch 35: Flink and managed streaming |
| Ch 8–12: Spark and Delta | Ch 36: AI-era data engineering |
| Ch 13–14: Kafka, streaming, CDC | Ch 37: real-cloud labs |
| Ch 18: cloud platforms overview; Ch 19: CI/CD | |
| Ch 20: data quality and governance | |
| Ch 30: BI and Power BI; Ch 31: capstone; Ch 32–33: Snowflake, GCP (compare) | |

## Key references
| Resource | Why |
|---|---|
| [Microsoft Fabric documentation](https://learn.microsoft.com/en-us/fabric/) | All lessons |
| [DP-700 study guide](https://learn.microsoft.com/en-us/credentials/certifications/resources/study-guides/dp-700) | Lesson 12 |
| [Fabric Warehouse T-SQL surface area](https://learn.microsoft.com/en-us/fabric/data-warehouse/tsql-surface-area) | Lesson 06 |
| [KQL overview](https://learn.microsoft.com/en-us/kusto/query/) | Lesson 07 |
| [Event Hubs documentation](https://learn.microsoft.com/en-us/azure/event-hubs/) | Lesson 03 |
| [Fabric Runtime 2.0](https://learn.microsoft.com/en-us/fabric/data-engineering/runtime-2-0) | Lesson 18 |
| [FabCon and SQLCon 2026 announcements](https://azure.microsoft.com/en-us/blog/fabcon-and-sqlcon-2026-unifying-databases-and-fabric-on-a-single-data-platform/) | What changed in 2026 |

# 01: Azure and Fabric for Data Engineers

> Azure is the cloud: subscriptions, storage accounts, Event Hubs, SQL, Databricks. **Microsoft Fabric** is a SaaS analytics platform on top of it: one bill (a capacity), one lake (**OneLake**), and many "items" (lakehouse, warehouse, pipeline, notebook, eventhouse, semantic model). Most Indian enterprise and GCC (global capability centre) data roles in 2026 touch both.

---

## 1. How Azure is organised
| Level | What it is | Data engineering example |
|---|---|---|
| **Microsoft Entra ID tenant** | The identity directory (users, groups, service principals, managed identities) | `foodrun.onmicrosoft.com` |
| Management group | Folder of subscriptions for policy | `prod`, `non-prod` |
| **Subscription** | Billing and quota boundary | `foodrun-data-prod` |
| **Resource group** | Lifecycle folder: things created and deleted together | `rg-foodrun-lake-ci` |
| Resource | One service instance | ADLS account `stfoodrunlake`, Event Hubs namespace `evh-foodrun` |

- **RBAC** roles are assigned at any level and inherited downward. Data roles are separate from management roles: *Owner* on a storage account does **not** let you read blobs; *Storage Blob Data Reader* does.
- **Managed identity**: an Entra identity attached to a resource (a Data Factory, a Function, a Fabric workspace identity). No secret to leak. Prefer it to keys, connection strings and SAS.
- Secrets that must exist live in **Key Vault**; pipelines reference them, never copy them.

## 2. The service map
| Need | Azure PaaS | Fabric item | AWS / GCP equivalent |
|---|---|---|---|
| Data lake | ADLS Gen2 (storage account with hierarchical namespace) | **OneLake** (one per tenant) | S3 / GCS |
| Event streaming | **Event Hubs** (Kafka-compatible) | **Eventstream** | Kinesis, MSK / Pub/Sub |
| Batch ingestion and orchestration | **Azure Data Factory (ADF)** | **Data pipeline**, Copy job, Dataflow Gen2 | Glue, MWAA / Composer |
| Spark | **Azure Databricks**, Synapse Spark (legacy) | **Lakehouse + notebooks** (Fabric Spark) | EMR, Glue / Dataproc |
| Warehouse | Synapse dedicated pool (legacy), Azure SQL | **Warehouse** (T-SQL on Delta) | Redshift / BigQuery |
| Real-time analytics | Azure Data Explorer (ADX, Kusto) | **Eventhouse / KQL database** | OpenSearch, Timestream / BigQuery |
| CDC from databases | ADF, Debezium on Event Hubs | **Mirroring**, Copy job (incremental) | DMS / Datastream |
| BI | Power BI | Power BI (built in), **Direct Lake** | QuickSight / Looker |
| Governance | **Microsoft Purview** | Purview hub, OneLake catalog, sensitivity labels | Lake Formation / Dataplex |
| ML | Azure ML, AI Foundry | Data Science items, data agents | SageMaker / Vertex AI |

## 3. Fabric in one picture
```
Tenant ── Capacity (F64, billed in CU) ── Workspaces (dev / test / prod, per domain)
                                              └── Items: Lakehouse · Warehouse · Notebook · Pipeline · Dataflow Gen2
                                                         Eventstream · Eventhouse · Semantic model · Report · Data agent
All tabular data → OneLake, stored as Delta Parquet → every engine (Spark, T-SQL, KQL, Power BI) reads the same files
```
- **Capacity** = a pool of compute bought as an F SKU (F2 … F2048). Size is in **Capacity Units (CU)**: an F64 has 64 CU. Every item's work draws CU-seconds from the same pool. Pay-as-you-go can be **paused**; reservations are cheaper but always on.
- **Smoothing and throttling:** interactive jobs are smoothed over 5 minutes and background jobs over 24 hours, so short spikes are fine. Sustained overuse is **throttled** (interactive delays, then rejections). Watch it in the *Capacity Metrics app*.
- **Bursting:** a job can use more than the SKU for a while and pay it back later through smoothing. This is why an F2 can run a surprising notebook, and also why one bad job can throttle everyone on the capacity.
- **Workspaces** hold items and carry roles (Admin, Member, Contributor, Viewer). One workspace per environment per domain is the usual pattern (lesson 10).
- **OneLake** is ADLS Gen2 underneath: the same APIs (`abfss://<workspace>@onelake.dfs.fabric.microsoft.com/<item>/Tables/...`). So the Azure SDK code in lab 02 works against OneLake too.

## 4. Fabric or "classic" Azure?
| Pick Fabric when | Pick Azure PaaS (Databricks, ADF, ADX) when |
|---|---|
| Microsoft/Power BI shop, small platform team | You need fine control: networking, cluster types, versions |
| One bill and one lake for BI, engineering and real time | Heavy ML / data science on Databricks, Unity Catalog across clouds |
| Analysts and engineers share the data | Very large, steady workloads where reserved clusters are cheaper |
| | A capability Fabric lacks or has in preview |

Many companies run **both**: Databricks for engineering on ADLS, with **OneLake shortcuts** and Direct Lake for BI. Databricks Unity Catalog can now read OneLake too (preview in 2026).

## 5. What runs in this chapter
Microsoft has no Fabric emulator, so the labs use the pieces under it, all official images in `project/infra/docker-compose.yml`:

| Real service | Local stand-in | Same code? |
|---|---|---|
| ADLS Gen2 / OneLake | **Azurite** | Same Azure SDK (blob API) |
| Event Hubs / Eventstream source | **Event Hubs emulator** | Same SDK and Kafka endpoint |
| Fabric Spark lakehouse | **PySpark 4 + Delta 4** locally | Same notebook code, local paths instead of `abfss://` |
| Fabric Warehouse / Azure SQL | **SQL Server 2022** container | Same T-SQL for most of it (lesson 06 lists the gaps) |
| Eventhouse / ADX | **Kusto emulator** | Same KQL and the same Kusto SDK |

Things that only exist in Fabric (capacities, workspaces, Direct Lake, deployment pipelines) are explained in lessons and scripted in `project/azure_real/`, marked **NOT RUN here**.

## Check yourself
1. Someone is *Owner* on the storage account but gets 403 reading a blob. Why?
2. What is a CU, and what happens when a capacity is overloaded for an hour?
3. Why can Spark, the warehouse and Power BI all read the same table in Fabric without copies?

---

**Next:** [02: ADLS Gen2 and OneLake Storage](02-adls-onelake-storage.md)

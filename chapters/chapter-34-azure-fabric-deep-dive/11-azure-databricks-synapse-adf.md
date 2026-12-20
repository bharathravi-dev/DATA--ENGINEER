# 11: Azure Databricks, Synapse and ADF in the Fabric Era

> Many Azure estates you'll join are not on Fabric yet, or never will be fully. You need to know **Azure Databricks**, recognise **Synapse** and **ADF**, and be able to argue a migration or a hybrid. Spark and Delta skills (Ch 8–12) transfer directly.

---

## 1. Azure Databricks
| Concept | What to know |
|---|---|
| Workspace + **Unity Catalog** | Metastore per region; `catalog.schema.table`; grants, lineage, row filters and column masks; external locations on ADLS through **access connectors** (managed identity) |
| Compute | Job clusters (cheapest for pipelines), all-purpose (interactive), **serverless** jobs/notebooks/SQL warehouses, Photon |
| Pipelines | **Lakeflow Declarative Pipelines** (formerly Delta Live Tables) with expectations; Lakeflow Jobs for orchestration; Lakeflow Connect for ingestion |
| Deployment | **Databricks Asset Bundles** (YAML + code, `databricks bundle deploy -t prod`) |
| Sharing | Delta Sharing; Unity Catalog can read OneLake (preview) and Fabric can shortcut to Databricks tables or mirror a Unity Catalog |

## 2. Synapse Analytics
Synapse combined dedicated SQL pools (MPP warehouse), serverless SQL, Spark pools and pipelines. Microsoft's direction is Fabric: new work goes there and there's a migration assistant for dedicated pools. You still meet Synapse in interviews ("we're migrating from Synapse"):
- **Dedicated SQL pool:** distributions (HASH, ROUND_ROBIN, REPLICATE), 60 distributions, columnstore indexes, workload management. Data skew on a HASH key is the classic problem.
- **Serverless SQL:** `OPENROWSET` over files, pay per TB scanned.
- Migration to Fabric Warehouse: no distributions or indexes to choose; check unsupported T-SQL (lesson 06); move pipelines (mostly compatible), rewrite mapping data flows.

## 3. Azure Data Factory
Linked services (connections), datasets, pipelines and activities, integration runtimes (Azure, self-hosted for on-prem, SSIS IR to lift SSIS packages). Mapping data flows run on managed Spark. Fabric pipelines are the successor; ADF remains common where Fabric isn't adopted.

## 4. Fabric vs Databricks: an honest comparison
| | Fabric | Azure Databricks |
|---|---|---|
| Model | SaaS, capacity (CU) billing, everything in one bill | PaaS, DBU + VM billing, serverless options |
| Strength | BI integration (Direct Lake), low-ops, T-SQL + KQL + Spark in one place, Microsoft 365 integration | Engineering depth, ML/MLOps, Unity Catalog across clouds, mature Spark tuning, Photon |
| Weakness | Capacity throttling affects all workloads on it; features still maturing; less control | More to operate and govern; BI needs another tool (often Power BI anyway) |
| Common pattern | **Databricks for engineering + ML, Fabric/Power BI for consumption**, sharing Delta in ADLS/OneLake | |

## 5. Other Azure data services you'll hear about
| Service | Use |
|---|---|
| Azure SQL Database / Managed Instance | OLTP; source for mirroring and CDC |
| Azure Database for PostgreSQL / MySQL (flexible server) | OLTP; mirroring source |
| **Cosmos DB** | Global NoSQL (document, key-value); change feed for CDC; mirroring into Fabric |
| Azure Data Explorer | KQL outside Fabric (same engine as Eventhouse) |
| Stream Analytics | SQL-like stream processing (older; Eventstream and Spark replace it in new designs) |
| Azure Functions / Logic Apps | Small event-driven code / low-code workflows |
| Azure Monitor / Log Analytics | Platform logs and alerts (KQL again) |
| Azure AI Foundry | LLMs and agents (Ch 36) |

## Check yourself
1. A Synapse dedicated pool table is HASH-distributed on `city` with 4 cities. What goes wrong, and does it exist in Fabric Warehouse?
2. Make the case for Databricks + Power BI over all-in Fabric for a company with a 20-person ML team.
3. What replaces ADF mapping data flows in Fabric?

---

**Next:** [12: DP-700 Exam Map](12-dp-700-exam-map.md)

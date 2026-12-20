# 17: What's New in 2026 (Microsoft Fabric)

> Added 2026-12-16. Read this after lesson 08. Statuses are from FabCon and SQLCon 2026 (18 March 2026) unless a later date is given; check Microsoft Learn before relying on them. [Chapter 34](../chapter-34-azure-fabric-deep-dive/README.md) covers Azure and Fabric in depth.

## 1. Fabric
| Feature | What it is | Status | Why a data engineer cares |
|---|---|---|---|
| **Fabric Runtime 2.0** | Spark 4.1, Delta Lake 4.2, Java 21, Python 3.13, Scala 2.13 | **GA and the default runtime** for new workspaces (Microsoft Learn, updated October 2026) | Same Spark 4 features as the rest of this course (VARIANT, Spark Connect, ANSI mode on). Test old notebooks: Spark 4 turns on ANSI SQL mode, so bad casts now fail instead of returning NULL |
| **Materialized lake views** | Declarative SQL tables in a lakehouse that Fabric keeps up to date, with data-quality rules | GA | Medallion layers without hand-written refresh notebooks (like Lakeflow pipelines or Snowflake dynamic tables) |
| **Mirroring** | Near real-time replication of an outside database into OneLake as Delta | Oracle and SAP Datasphere GA; SharePoint lists and Dremio preview | CDC into the lake without building pipelines; check what the source must enable and what it costs |
| **Migration assistants** | Move ADF and Synapse pipelines, and Azure SQL, into Fabric | Public preview | Most Azure data estates will meet this question: "migrate Synapse to Fabric or Databricks?" |
| **OneLake** | Shortcut transformations GA; Direct Lake on OneLake GA; Snowflake interoperability GA; reading Databricks Unity Catalog public preview; OneLake security GA "in the coming weeks" (March) | Mixed | One copy of data read by Fabric, Databricks and Snowflake |
| **Fabric data agents** | Natural-language Q&A agents over Fabric data | GA | AI on governed data; same evaluation and guard-rail ideas as Chapter 36 |
| **Fabric IQ / ontology** | A business-meaning layer; an ontology MCP server | Preview | Semantic layer for agents |

## 2. Interview angle
- "Spark 4 is now the default in Fabric and in current Databricks runtimes. What breaks when you upgrade?" Answer: ANSI mode (bad casts and overflows now raise errors), removed Python 3.8 support, some deprecated APIs, and library versions. Test with a copy of production data first.
- "When would you use mirroring instead of a pipeline?" When you need a near-real-time copy of a supported database with little transformation, and the source team accepts the CDC load on their system.

## 3. Try it
1. Open the Chapter 34 Spark lab and run one notebook with `spark.sql.ansi.enabled=true`. Find a cast that now fails.
2. Write a short ADR: "Move FoodRun's Synapse dedicated pool to Fabric Warehouse or to Databricks SQL?" Use Chapter 25's ADR template.

## Sources
- [FabCon and SQLCon 2026 (Microsoft Azure blog)](https://azure.microsoft.com/blog/fabcon-and-sqlcon-2026-unifying-databases-and-fabric-on-a-single-data-platform/)
- [Fabric Runtime 2.0 (Microsoft Learn)](https://learn.microsoft.com/en-us/fabric/data-engineering/runtime-2-0)

---

**Next chapter:** [Chapter 19: DevOps for Data (CI/CD, Docker, Terraform) ➕](../chapter-19-devops-for-data/README.md)

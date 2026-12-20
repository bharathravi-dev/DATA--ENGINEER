# 22: What's New in 2026 (Databricks)

> Added 2026-12-16. Read this after lessons 1–16. Interviewers like recent features, but they care more that you know **what problem each one solves**. Statuses are as Databricks announced them at Data + AI Summit 2026 (15–18 June 2026); check the release notes before you rely on any of them.

## 1. Names that changed
| You may read | Current name | Note |
|---|---|---|
| Delta Live Tables (DLT) | **Lakeflow Spark Declarative Pipelines** | Lesson 15 calls it Lakeflow Declarative Pipelines. The engine was contributed to open-source Apache Spark as *Spark Declarative Pipelines*, so the product name now says "Spark". Same `CREATE STREAMING TABLE` / `CREATE MATERIALIZED VIEW` / expectations ideas. |
| Workflows | **Lakeflow Jobs** | Lesson 14. Same tasks, retries, For each and Repair run. |
| Databricks Community Edition | **Free Edition** | Lesson 1; Chapter 37 lesson 05 uses it for a real lab. |
| Repos | Git folders | Lesson 5. |

## 2. The 2026 announcements worth knowing
| Feature | What it is | Status (June 2026) | Why a data engineer cares |
|---|---|---|---|
| **Lakebase** | Serverless Postgres that stores its data on object storage, with branching (copy a database in seconds for dev/test) | GA, expanded | Operational apps and feature serving next to the lakehouse without a separate RDS/Cloud SQL; branch per pull request |
| **Lakehouse RT** | Real-time analytics on governed Delta and Iceberg tables (new "Reyden" engine) | Announced | Sub-second dashboards and APIs on lake tables, without copying to a separate real-time store |
| **Unity Catalog Metrics** | Business KPIs defined once in Unity Catalog, queryable from SQL, BI tools, APIs and agents | Available | A governed semantic layer (Chapter 30) inside the catalog: "revenue" means the same thing everywhere |
| **Genie Code** | Agentic workspace for data and ML work; can import Tableau and Power BI workbooks | GA, expanded | AI help for writing pipelines and notebooks; review its output like a junior's PR (Chapter 36) |
| **Unity AI Gateway** | Governance for models, agents, tools and MCP servers: spend caps, guard rails, logging | Announced | The same AI gateway pattern as Chapter 36 lab 06, as a managed service |
| **Catalog Federation** | Govern data across accounts, regions and clouds without copying | Announced | Multi-region and multi-cloud estates under one catalog |
| **Domains** | Group data and AI assets by business area in Unity Catalog | Public preview | Data mesh ownership (Chapter 25) inside the catalog |
| **Automatic identity management** | Sync users and groups from the identity provider | GA for Entra ID, preview for Okta | Fewer hand-made groups; grants follow HR changes |
| **Lakeflow Designer** | No-code/low-code pipeline builder | Available, including Free Edition | Analysts can build simple pipelines that still land in governed tables |

## 3. How to talk about them in an interview
- Tie each to a problem: "Lakebase lets the app's Postgres and the lakehouse share governance and storage, and branching gives every PR its own database."
- Say what you would check before adopting: region availability, pricing unit, preview vs GA support terms, and whether Terraform/bundles support it yet.
- Do not claim hands-on use you have not done. "I read about it and here is how I'd evaluate it" is a good answer.

## 4. Try it
1. In Free Edition, open the Lakeflow Designer and build the bronze → silver step of the mini project. Compare it with the SQL version in lesson 15.
2. Write a one-paragraph ADR (Chapter 25): "Should FoodRun's rider app move its Postgres to Lakebase?" List three questions you would need answered first.

## Sources
- [Databricks Data + AI Summit 2026 announcements (Atlan summary)](https://atlan.com/know/ai-agent/databricks/databricks-data-ai-summit-2026-announcements/)
- [Lakeflow Spark Declarative Pipelines release notes 2026](https://docs.databricks.com/gcp/pt/release-notes/dlt/2026)
- [Databricks product release notes, May 2026](https://docs.databricks.com/aws/en/release-notes/product/2026/may.md)

---

**Next chapter:** [Chapter 7: Lakehouse, Delta Lake & File Formats](../chapter-07-lakehouse-delta-lake/README.md)

# 16: What's New in 2026 (Snowflake and dbt)

> Added 2026-12-16. Read this after lessons 1 and 4–9. Statuses are as announced (Snowflake Summit, 1–4 June 2026; dbt Labs' Fusion updates); check the release notes before relying on them. [Chapter 32](../chapter-32-snowflake/README.md) covers Snowflake in depth.

## 1. Snowflake
| Feature | What it is | Status (June 2026) | Why a data engineer cares |
|---|---|---|---|
| **Apache Iceberg v3** | Iceberg tables with the v3 spec: deletion vectors, row lineage, the `VARIANT` type, default values | GA (May 2026) | Faster deletes and updates on open tables, semi-structured data in Iceberg, and the same tables readable by Spark, Trino and others |
| **Openflow** | Managed data integration built on Apache NiFi, batch and streaming | GA | Ingestion inside Snowflake instead of a separate tool (compare with Fivetran/Airbyte in lesson 10) |
| **Snowflake Datastream** | A managed, Kafka-compatible streaming service inside Snowflake | Preview | Kafka producers can write to Snowflake directly; fewer moving parts than Kafka + Snowpipe Streaming |
| **Semantic View Autopilot** | Creates and refines semantic views automatically from query history | Public preview | Faster start on a semantic layer for BI and AI (Chapter 30); still review every metric |
| **CoCo** (formerly Cortex Code) | Snowflake's coding agent | GA | AI help writing SQL and pipelines; treat its output like any code review (Chapter 36) |
| **Adaptive Compute** | Snowflake picks the compute mix for a workload automatically | Announced as GA "soon" | Fewer warehouse-sizing decisions; watch the bill closely while it is new |
| **Horizon Context** | Metadata connectors that bring outside context into Horizon governance | Private preview | Catalog and governance across tools |

Interview angle: Iceberg v3 is the big one. Be able to explain why open table formats matter (one copy of data, many engines) and what deletion vectors do (mark rows deleted without rewriting files, like Delta's deletion vectors in Chapter 7).

## 2. dbt
| Item | What changed | Status (December 2026) |
|---|---|---|
| **dbt Fusion engine** | dbt rewritten in Rust: much faster parsing, SQL understanding (errors before the warehouse runs anything), column-level awareness | Public beta since 28 May 2025, moving to GA adapter by adapter; check the [Fusion releases page](https://docs.getdbt.com/docs/fusion/fusion-releases) |
| **Fivetran and dbt Labs** | Fivetran bought Tobiko Data (SQLMesh) and the two companies announced a merger in 2025 | Watch how dbt Core, Fusion and SQLMesh licences and roadmaps develop |
| **dbt Core 1.x** | Still the open-source engine used in this chapter (`dbt-core 1.12`) | Stable |

[Chapter 38 lesson 05](../chapter-38-extra-skills/05-other-orchestrators-and-transform-tools.md) compares dbt Core, Fusion and SQLMesh, with a working SQLMesh project.

## 3. Try it
1. In the Chapter 32 fakesnow labs, rewrite one table as an Iceberg table definition (`CREATE ICEBERG TABLE ... CATALOG = 'SNOWFLAKE' EXTERNAL_VOLUME = ...`). It will not run on fakesnow; mark it **NOT RUN** and check the syntax against the docs.
2. Write three sentences for an interviewer: "Would you use Openflow or Fivetran for FoodRun's Postgres CDC?" Name one reason for each.

## Sources
- [Snowflake Summit 2026 announcements (Atlan summary)](https://atlan.com/know/snowflake/summit-2026-announcements/)
- [One year of Fusion (dbt Labs)](https://www.getdbt.com/fusion-in-bloom) · [Fusion releases](https://docs.getdbt.com/docs/fusion/fusion-releases)
- [Fivetran acquires Tobiko Data](https://www.fivetran.com/blog/fivetran-acquires-tobiko-data-to-power-enterprise-grade-transformations) · [Fivetran and dbt Labs merge (TechTarget)](https://www.techtarget.com/searchdatamanagement/news/366632699/Fivetran-DBT-Labs-merge-to-add-complementary-capabilities)

---

**Next chapter:** [Chapter 18: Cloud Platform, Pick ONE and Go Deep 🎓](../chapter-18-cloud-platforms/README.md)

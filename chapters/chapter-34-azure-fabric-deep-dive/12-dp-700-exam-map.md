# 12: DP-700 Exam Map

> **DP-700: Implementing Data Engineering Solutions Using Microsoft Fabric** earns the *Fabric Data Engineer Associate* certification. Three domains, each 30–35%; passing score 700. Skills outline last updated 19 October 2026 ([study guide](https://learn.microsoft.com/en-us/credentials/certifications/resources/study-guides/dp-700)). This map points every skill at a lesson or lab.

---

## Domain 1: Implement and manage an analytics solution (30–35%)
| Skill | Where |
|---|---|
| Workspace settings: Spark, domain, OneLake, Apache Airflow job settings | 01, 04 §5, 09 §4; Airflow itself in Ch 16 |
| Version control, database projects, deployment pipelines | 10 §1–2 |
| Workspace and item access; RLS, CLS, OLS, folder/file access; DDM | 09; lab 06 |
| Sensitivity labels, endorsement, audit logs, OneLake security | 09 |
| Choose Dataflow Gen2 vs pipeline vs notebook | 05 §4 |
| Schedules and event-based triggers | 05 §5 |
| Orchestration with notebooks and pipelines, parameters, dynamic expressions | 05 §5, 04 §5 (`notebookutils.notebook.runMultiple`) |

## Domain 2: Ingest and transform data (30–35%)
| Skill | Where |
|---|---|
| Full and incremental loads | 05; lab 05; mini project |
| Prepare data for a dimensional model | 06; Ch 4 (SCD), Ch 30 lesson 03 |
| Loading pattern for streaming data | 03, 07; Ch 14 |
| Choose a data store (lakehouse, warehouse, eventhouse, SQL database) | 01 §2, 04 §3, 07 §6 |
| Choose Dataflow Gen2, notebooks, KQL, T-SQL for transformation | 05 §4, 07 §6 |
| Shortcuts, mirroring, ingest with pipelines | 02 §3, 05 §4 |
| Transform with PySpark, SQL, KQL; denormalise; group and aggregate | labs 04, 06, 07 |
| Duplicates, missing and late-arriving data | 04 §2 (dedupe before MERGE), 07 (`arg_max`), Ch 14 (watermarks) |
| Choose a streaming engine; native tables vs shortcuts in RTI; query acceleration | 03 §5, 07 §4 |
| Eventstream, Spark Structured Streaming, KQL; windowing functions | 03 §4, Ch 14, 07 (`bin`, `make-series`) |

## Domain 3: Monitor and optimise (30–35%)
| Skill | Where |
|---|---|
| Monitor ingestion, transformation, semantic model refresh; alerts | 10 §3, 08 §5 |
| Resolve pipeline, Dataflow Gen2, notebook, Eventhouse, Eventstream, T-SQL, shortcut errors | 10 §4 |
| Optimise a lakehouse table | 04 §4; lab 04 step 4 |
| Optimise a pipeline | 05 §5 (parallel ForEach, staging, partitioned copy) |
| Optimise a warehouse | 06 §5 |
| Optimise Eventstream and Eventhouse | 07 §4 (caching/retention policies, update policies, materialized views) |
| Optimise Spark and queries | 04 §5 (Native Execution Engine, pools); Ch 11 |

## How to prepare
1. Do this chapter's labs and mini project (they cover the engine behaviour the questions test).
2. Get a **Fabric trial** (60 days of an F64-equivalent trial capacity at the time of writing) and click through: deployment pipeline, OneLake security role, Eventstream → Eventhouse, Activator rule, Direct Lake model.
3. Microsoft Learn's free **practice assessment** for DP-700, and the learning paths in the DP-700T00 course.
4. Read the exam's case studies carefully: most wrong answers are "valid tool, wrong fit" (e.g. Dataflow Gen2 for 2 TB/day).

Related: **DP-600** (Fabric Analytics Engineer) leans to semantic models and DAX; **DP-203** (Azure Data Engineer) was retired in 2025, so DP-700 is the Azure data engineering certification now.

---

**Next:** [13: Mini Project: FoodRun on Fabric](13-mini-project-foodrun-on-fabric.md)

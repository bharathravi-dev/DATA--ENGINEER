# Chapter 6: Databricks Platform

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-6-databricks-platform) (Phase 1, covered in the course 🎓).
> Previous: [Chapter 5: Big Data Evolution, Hadoop & Hive](../chapter-05-big-data-hadoop-hive/README.md) · Next: [Chapter 7: Lakehouse, Delta Lake & File Formats](../chapter-07-lakehouse-delta-lake/README.md)
>
> **Before you start:** Finish Ch 5 (Hive tables and partitions). The local run needs Python 3.9+, PySpark 4 and Java 17; a Databricks Free Edition account is optional.

## Why this chapter matters

- **It's where the course's hands-on work happens.** The Spark, Delta Lake and pipeline chapters that follow all run on Databricks. Knowing your way around the workspace, compute and Unity Catalog first means later chapters can focus on the ideas, not the buttons.
- **It's the modern version of Chapter 5.** HDFS becomes cloud storage plus volumes, the Hive metastore becomes **Unity Catalog**, MapReduce becomes Spark on managed compute, and cron scripts become **jobs** and **Lakeflow pipelines**.
- **Interviewers ask about it a lot.** "All-purpose vs job compute?", "COPY INTO vs Auto Loader?", "Managed vs external tables in Unity Catalog?", "How do you keep a password out of a notebook?" and "How would you deploy a pipeline to prod?" are common questions.
- **Cost and security are architect decisions.** Which compute you pick, who can see which rows, and how code reaches production are where a platform's money and risk go. This chapter gives you the vocabulary for those decisions.

## How this chapter is organised

### Part 1: The platform
| File | What you'll learn | Time |
|---|---|---|
| [01-what-is-databricks.md](01-what-is-databricks.md) | What Databricks adds on top of Spark; the lakehouse idea; control plane vs compute plane; getting a **Free Edition** account | 1 hr |
| [02-workspace-and-notebooks.md](02-workspace-and-notebooks.md) | A tour of the workspace; notebooks, cells, `%sql` / `%python`, widgets, `display()` | 1.5 hrs |
| [03-clusters-and-compute.md](03-clusters-and-compute.md) ⭐ | All-purpose, job and **serverless** compute; access modes; autoscaling and auto-termination; spot, Photon, DBUs and cost | 2 hrs |
| [04-dbfs-dbutils-and-volumes.md](04-dbfs-dbutils-and-volumes.md) | Where files live: old DBFS and mounts vs Unity Catalog **volumes**; `dbutils` | 1.5 hrs |
| [05-git-folders.md](05-git-folders.md) | Git inside the workspace (once called Repos): clone, branch, commit, and where it stops | 1 hr |

### Part 2: Getting data in
| File | What you'll learn | Time |
|---|---|---|
| [06-reading-files.md](06-reading-files.md) | Reading CSV, JSON and Parquet with Spark and SQL; schemas, bad records and why inference is risky | 2 hrs |
| [07-copy-into.md](07-copy-into.md) | **COPY INTO**: SQL loading that skips files it has already loaded | 1.5 hrs |
| [08-auto-loader.md](08-auto-loader.md) ⭐ | **Auto Loader** (`cloudFiles`): checkpoints, schema location, schema evolution modes, `_rescued_data`, triggers | 2.5 hrs |
| [09-jdbc-sources.md](09-jdbc-sources.md) | Reading from databases over JDBC; parallel reads; Lakeflow Connect and Lakehouse Federation | 1.5 hrs |

### Part 3: Unity Catalog ⭐
| File | What you'll learn | Time |
|---|---|---|
| [10-unity-catalog-namespace-and-volumes.md](10-unity-catalog-namespace-and-volumes.md) ⭐ | Metastore → catalog → schema → table/volume; three-level names; setting up FoodRun's catalog | 2 hrs |
| [11-managed-vs-external-tables-and-locations.md](11-managed-vs-external-tables-and-locations.md) | Managed vs external tables; storage credentials and external locations; what `DROP` deletes | 1.5 hrs |
| [12-permissions-row-filters-masks-lineage.md](12-permissions-row-filters-masks-lineage.md) | `GRANT` to groups; row filters and column masks; lineage and system tables | 2 hrs |

### Part 4: Running it in production
| File | What you'll learn | Time |
|---|---|---|
| [13-cloud-integration-and-secrets.md](13-cloud-integration-and-secrets.md) | How Databricks reaches your cloud account; **secret scopes** and `dbutils.secrets` | 1.5 hrs |
| [14-jobs-and-workflows.md](14-jobs-and-workflows.md) ⭐ | **Jobs**: tasks, dependencies, retries, schedules and triggers; `run_if`, task values, For each and Repair run | 2.5 hrs |
| [15-lakeflow-declarative-pipelines.md](15-lakeflow-declarative-pipelines.md) ⭐ | **Lakeflow Declarative Pipelines** (formerly DLT): streaming tables, materialized views, **expectations**, AUTO CDC, the event log | 3 hrs |
| [16-bundles-sql-warehouses-dashboards.md](16-bundles-sql-warehouses-dashboards.md) | **Bundles** for dev → prod deploys; SQL warehouse types; AI/BI dashboards and Genie; Databricks Connect | 2 hrs |

### Part 5: Build it & practise
| File | What it is |
|---|---|
| [17-mini-project-foodrun-lakehouse.md](17-mini-project-foodrun-lakehouse.md) ⭐⭐ | **Mini project:** three days of messy FoodRun order files → bronze → silver (with a quarantine table) → three gold tables. Built once locally with PySpark (real run, real numbers) and once as Databricks code: Unity Catalog setup, Auto Loader, COPY INTO, a Lakeflow pipeline, a job and a bundle ([project/README.md](project/README.md)) |
| [18-exercises.md](18-exercises.md) | 32 exercises: concepts, compute and ingestion, governance and orchestration, design and troubleshooting |
| [19-solutions.md](19-solutions.md) | Solutions to every exercise and "Try it" question |
| [20-interview-questions.md](20-interview-questions.md) | 50 interview questions on the Databricks platform, with answers and a rapid-fire round |
| [21-practice-plan-and-checklist.md](21-practice-plan-and-checklist.md) | 2-week plan and the roadmap checklist |

### Part 6: 2026 updates
| File | What you'll learn | Time |
|---|---|---|
| [22-whats-new-2026.md](22-whats-new-2026.md) | 2026 updates: Lakeflow Spark Declarative Pipelines rename, Lakebase, Lakehouse RT, Unity Catalog Metrics, Genie Code, AI Gateway, Catalog Federation | 45 min |
| [23-lakebase-serverless-postgres.md](23-lakebase-serverless-postgres.md) | **Lakebase**, Databricks' managed Postgres: synced tables and their 3 modes, point lookups, the app's own writes, copy-on-write branches. Lab runs on a local Postgres ([lab](project/labs/lab_23_lakebase_local.py)) | 1.5 hrs |

## How to use this chapter
1. **Make a Free Edition account first** (lesson 01). It's free, serverless only, and supports Python and SQL. Community Edition was retired on 1 January 2026, so older tutorials that mention it are out of date.
2. **Type the code into a notebook.** Most lessons end with a "Try it" section built for Free Edition.
3. **Run the mini project locally even without Databricks.** [project/run_local.sh](project/run_local.sh) runs the whole bronze → silver → gold pipeline with PySpark on your laptop (Python 3.9+, PySpark 4 and Java 17 or 21). The local numbers in lesson 17 are real output. The Databricks files in [project/databricks/](project/databricks/) were written from the official docs but **not yet run on a workspace** (⚠️). Running them and checking the numbers match is part of the project. Lesson 23's lab, [project/labs/lab_23_lakebase_local.py](project/labs/lab_23_lakebase_local.py), needs only a local Postgres and `psql`.
4. **Expect product names to change.** Databricks renames things often: DLT is now Lakeflow Declarative Pipelines, Repos are now Git folders, and Databricks Asset Bundles are now Declarative Automation Bundles. The lessons use the names on docs.databricks.com as of 2026-12-13 and mention the old names too, because you'll still see them at work.
5. Anything not yet checked against the official docs, or that may differ on Free Edition, is marked **⚠️ VERIFY**.

## Learning path
```
01 What is Databricks ─► 02 Workspace ─► 03 COMPUTE ⭐ ─► 04 Files & volumes ─► 05 Git folders
                                                                                    │
      ┌─────────────────────────────────────────────────────────────────────────────┘
      ▼
06 Reading files ─► 07 COPY INTO ─► 08 AUTO LOADER ⭐ ─► 09 JDBC
                                                          │
      ┌───────────────────────────────────────────────────┘
      ▼
10 UNITY CATALOG ⭐ ─► 11 Managed vs external ─► 12 Permissions & lineage
                                                      │
      ┌───────────────────────────────────────────────┘
      ▼
13 Secrets ─► 14 JOBS ⭐ ─► 15 LAKEFLOW PIPELINES ⭐ ─► 16 Bundles, warehouses, dashboards
                                                            │
      ┌─────────────────────────────────────────────────────┘
      ▼
17 MINI PROJECT ⭐⭐ ─► 18–21 Practice & interview ─► 22 What's new 2026 ─► 23 Lakebase
```

## Where this connects
| Earlier | Later |
|---|---|
| Ch 1 SQL: every query here is Databricks SQL, and the window functions and `MERGE` you learned work the same way | Ch 7 Delta Lake: every table you create here is a Delta table. Chapter 7 explains the transaction log, time travel and `OPTIMIZE` |
| Ch 3 Linux & Git: Git folders and bundles assume you know branches, commits and the command line | Ch 8–9 Spark: what actually happens inside the compute you started here (jobs, stages, tasks, the shuffle) |
| Ch 4 Modeling: bronze → silver → gold is the medallion layering from the lakehouse lesson | Ch 11 Performance: compute sizing, Photon and file layout come back with numbers |
| Ch 5 Hadoop & Hive: blocks, the metastore, managed vs external tables and partitions all reappear with new names | Ch 17 dbt & Snowflake, Ch 19 DevOps: other ways to model and deploy the same pipelines, and CI/CD for bundles |

## Key references
| Resource | Why |
|---|---|
| [Databricks documentation](https://docs.databricks.com/aws/en/) | The source of truth for every feature and name in this chapter. Check it when a menu doesn't match a lesson |
| [Databricks Free Edition](https://docs.databricks.com/aws/en/getting-started/free-edition) | What the free account includes and what it doesn't |
| [Unity Catalog docs](https://docs.databricks.com/aws/en/data-governance/unity-catalog/) | The full governance model: securables, privileges, lineage |
| [Lakeflow Declarative Pipelines docs](https://docs.databricks.com/aws/en/ldp/) | Pipeline concepts, the Python and SQL reference, expectations and CDC |
| [Bundles docs](https://docs.databricks.com/aws/en/dev-tools/bundles/) | `databricks.yml` settings and the deploy commands |
| Databricks Academy | Free self-paced courses, and the path to the Data Engineer Associate certification |
| *Designing Data-Intensive Applications* (Kleppmann), Ch 10–11 | Batch and stream processing explained without a vendor. Why idempotent loads and checkpoints matter |

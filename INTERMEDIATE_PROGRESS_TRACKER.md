# 🔵 Intermediate Level Progress Tracker (Ch 6–12)

This is your daily checklist for the 🔵 Intermediate (job-ready junior) level of the [roadmap](DATA_ENGINEERING_ROADMAP.md#the-level-ladder-beginner--architect).
It has one row for each lesson, lab run and test run in Chapters 6–12, plus the steps of Project 1, Project 2 and the resume checkpoint.
Mark what you finished, save, and push. Git then keeps a dated record of every day you studied.

It follows [BEGINNER_PROGRESS_TRACKER.md](BEGINNER_PROGRESS_TRACKER.md) (Ch 0–5).
From Ch 13, carry on in [ADVANCED_PROGRESS_TRACKER.md](ADVANCED_PROGRESS_TRACKER.md).

## How to use it every day

1. **Mark your work.** Find the row for each thing you worked on today. In its **Status** cell, type
   `done` if you finished it, or `doing` if you started it. You do not need to type the emoji or the date.
2. **Save the file.**
3. **Run one command** from the repo root:

   ```bash
   python3 tools/progress.py --level intermediate --log "Ch 6 lessons 1-2" --hours 1 --push
   ```

   This command:
   - turns `done` and `doing` into ✅ and 🟡;
   - fills today's date on every row you just marked done;
   - updates the summary and streak below;
   - adds today's line to the Daily log;
   - commits only this file as `progress (intermediate): YYYY-MM-DD (...)` and pushes it to GitHub.

   Leave out `--push` to check the result before you commit. Use `--date 2026-12-16` to log a day you missed.

**Without the script:** type `✅ done` and the date (`YYYY-MM-DD`) yourself, add a Daily log row, then run
`git add INTERMEDIATE_PROGRESS_TRACKER.md && git commit -m "progress (intermediate): YYYY-MM-DD" && git push`.

**To see your history:** run `git log --oneline -- INTERMEDIATE_PROGRESS_TRACKER.md`.
There is one commit for each day you studied.

**Status values:** ⬜ todo · 🟡 doing · ✅ done

**Row IDs:** `7.05` is Ch 7 lesson 5. `LAB` and `RUN` rows run the chapter's project scripts, and `TEST` rows run its tests.
`PJ` rows are the course project steps (Project 1 in Ch 7, Project 2 in Ch 12). `CV` rows are the resume checkpoint in Ch 12.

## Progress summary

<!-- summary:start -->
| Chapter | Done | Doing | Total | Progress |
|---|---|---|---|---|
| [Ch 6: Databricks Platform](#ch-6-databricks-platform) | 0 | 0 | 24 | ░░░░░░░░░░ 0% |
| [Ch 7: Lakehouse, Delta Lake & File Formats ⭐](#ch-7-lakehouse-delta-lake--file-formats-) | 0 | 0 | 27 | ░░░░░░░░░░ 0% |
| [Ch 8: Spark Architecture & Core](#ch-8-spark-architecture--core) | 0 | 0 | 18 | ░░░░░░░░░░ 0% |
| [Ch 9: Spark DataFrames & Spark SQL](#ch-9-spark-dataframes--spark-sql) | 0 | 0 | 22 | ░░░░░░░░░░ 0% |
| [Ch 10: Semi-Structured & Complex Data](#ch-10-semi-structured--complex-data) | 0 | 0 | 17 | ░░░░░░░░░░ 0% |
| [Ch 11: Spark Performance Tuning ⭐⭐](#ch-11-spark-performance-tuning-) | 0 | 0 | 18 | ░░░░░░░░░░ 0% |
| [Ch 12: Spark on Cloud, APIs & Integrations](#ch-12-spark-on-cloud-apis--integrations) | 0 | 0 | 31 | ░░░░░░░░░░ 0% |
| **All Intermediate** | **0** | **0** | **157** | **░░░░░░░░░░ 0%** |

Last updated: **2026-12-17** · Days logged: **0** · Current streak: **0 day(s)** · Finished today: **0**
<!-- summary:end -->

## Level proof

The roadmap says you have reached 🔵 Intermediate when both course projects are on GitHub with READMEs
and you have passed the Databricks Associate exam. Tick each box (`[x]`) when it is true.

- [ ] **Project 1 on GitHub with a README** ([guide](chapters/chapter-07-lakehouse-delta-lake/20-project-1-guide.md), [roadmap checklist](DATA_ENGINEERING_ROADMAP.md#project-1)). Link: _add your repo link here_
- [ ] **Project 2 on GitHub with a README** ([guide](chapters/chapter-12-spark-cloud-apis-integrations/12-project-2-production-grade.md), [roadmap checklist](DATA_ENGINEERING_ROADMAP.md#project-2)). Link: _add your repo link here_
- [ ] **Databricks Certified Data Engineer Associate passed** ([roadmap: Certifications](DATA_ENGINEERING_ROADMAP.md#certifications)). Date: _add it here_

Also worth doing: each chapter's exercises **without looking at the solutions**.

- [ ] [Ch 6 Databricks exercises](chapters/chapter-06-databricks-platform/18-exercises.md)
- [ ] [Ch 7 Lakehouse & Delta exercises](chapters/chapter-07-lakehouse-delta-lake/16-exercises.md)
- [ ] [Ch 8 Spark architecture exercises](chapters/chapter-08-spark-architecture-core/13-exercises.md)
- [ ] [Ch 9 DataFrames & Spark SQL exercises](chapters/chapter-09-spark-dataframes-sql/16-exercises.md)
- [ ] [Ch 10 Semi-structured data exercises](chapters/chapter-10-semi-structured-complex-data/11-exercises.md)
- [ ] [Ch 11 Performance tuning exercises](chapters/chapter-11-spark-performance-tuning/13-exercises.md)
- [ ] [Ch 12 Cloud, APIs & integrations exercises](chapters/chapter-12-spark-cloud-apis-integrations/14-exercises.md)

## Daily log

The newest day is at the top. `tools/progress.py --log` fills this in for you.

<!-- log:start -->
| Date | Hours | What I did | Items finished |
|---|---|---|---|
<!-- log:end -->

---

# Chapter checklists

## Ch 6: Databricks Platform

> Open: [chapters/chapter-06-databricks-platform/](chapters/chapter-06-databricks-platform/README.md) · Labs need: PySpark 4 + Java 17 for `run_local.sh`; a free Databricks Free Edition account for the `databricks/` part

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 6.01 | [What is Databricks?](chapters/chapter-06-databricks-platform/01-what-is-databricks.md) | ⬜ todo |  |  |
| 6.02 | [The workspace and notebooks](chapters/chapter-06-databricks-platform/02-workspace-and-notebooks.md) | ⬜ todo |  |  |
| 6.03 | [Clusters and compute ⭐](chapters/chapter-06-databricks-platform/03-clusters-and-compute.md) | ⬜ todo |  |  |
| 6.04 | [DBFS, dbutils and volumes](chapters/chapter-06-databricks-platform/04-dbfs-dbutils-and-volumes.md) | ⬜ todo |  |  |
| 6.05 | [Git folders](chapters/chapter-06-databricks-platform/05-git-folders.md) | ⬜ todo |  |  |
| 6.06 | [Reading files: CSV, JSON and Parquet](chapters/chapter-06-databricks-platform/06-reading-files.md) | ⬜ todo |  |  |
| 6.07 | [COPY INTO](chapters/chapter-06-databricks-platform/07-copy-into.md) | ⬜ todo |  |  |
| 6.08 | [Auto Loader ⭐](chapters/chapter-06-databricks-platform/08-auto-loader.md) | ⬜ todo |  |  |
| 6.09 | [JDBC sources](chapters/chapter-06-databricks-platform/09-jdbc-sources.md) | ⬜ todo |  |  |
| 6.10 | [Unity Catalog: the namespace and volumes ⭐](chapters/chapter-06-databricks-platform/10-unity-catalog-namespace-and-volumes.md) | ⬜ todo |  |  |
| 6.11 | [Managed vs external tables and locations](chapters/chapter-06-databricks-platform/11-managed-vs-external-tables-and-locations.md) | ⬜ todo |  |  |
| 6.12 | [Permissions, row filters, masks and lineage](chapters/chapter-06-databricks-platform/12-permissions-row-filters-masks-lineage.md) | ⬜ todo |  |  |
| 6.13 | [Cloud integration and secrets](chapters/chapter-06-databricks-platform/13-cloud-integration-and-secrets.md) | ⬜ todo |  |  |
| 6.14 | [Jobs and workflows ⭐](chapters/chapter-06-databricks-platform/14-jobs-and-workflows.md) | ⬜ todo |  |  |
| 6.15 | [Lakeflow Declarative Pipelines ⭐](chapters/chapter-06-databricks-platform/15-lakeflow-declarative-pipelines.md) | ⬜ todo |  |  |
| 6.16 | [Bundles, SQL warehouses and dashboards](chapters/chapter-06-databricks-platform/16-bundles-sql-warehouses-dashboards.md) | ⬜ todo |  |  |
| 6.17 | [Mini project: the FoodRun lakehouse, from JSON files to gold tables ⭐⭐](chapters/chapter-06-databricks-platform/17-mini-project-foodrun-lakehouse.md) | ⬜ todo |  |  |
| 6.18 | [Practice Exercises](chapters/chapter-06-databricks-platform/18-exercises.md) | ⬜ todo |  |  |
| 6.19 | [Solutions](chapters/chapter-06-databricks-platform/19-solutions.md) | ⬜ todo |  |  |
| 6.20 | [Interview Questions: Databricks Platform](chapters/chapter-06-databricks-platform/20-interview-questions.md) | ⬜ todo |  |  |
| 6.21 | [2-Week Practice Plan & Completion Checklist](chapters/chapter-06-databricks-platform/21-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 6.22 | [What's New in 2026 (Databricks)](chapters/chapter-06-databricks-platform/22-whats-new-2026.md) | ⬜ todo |  |  |
| 6.23 | [Lakebase: Serverless Postgres Next to the Lakehouse](chapters/chapter-06-databricks-platform/23-lakebase-serverless-postgres.md) | ⬜ todo |  |  |
| 6.RUN | Run the local version: [project/run_local.sh](chapters/chapter-06-databricks-platform/project/run_local.sh) | ⬜ todo |  |  |
| 6.DBX | Optional, needs Databricks Free Edition (not tested by the course yet): deploy the bundle in [project/databricks/](chapters/chapter-06-databricks-platform/project/databricks/databricks.yml) | ⬜ todo |  |  |

## Ch 7: Lakehouse, Delta Lake & File Formats ⭐

> Open: [chapters/chapter-07-lakehouse-delta-lake/](chapters/chapter-07-lakehouse-delta-lake/README.md) · Labs need: PySpark 4.0 + delta-spark 4.0 (`pip install -r requirements.txt`) + Java 17/21; the Iceberg lab needs no Java

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 7.01 | [Row vs Columnar Storage ⭐](chapters/chapter-07-lakehouse-delta-lake/01-row-vs-columnar-storage.md) | ⬜ todo |  |  |
| 7.02 | [CSV, JSON, Avro, ORC, Parquet: When to Use Each](chapters/chapter-07-lakehouse-delta-lake/02-csv-json-avro-orc-parquet.md) | ⬜ todo |  |  |
| 7.03 | [Inside a Parquet File ⭐](chapters/chapter-07-lakehouse-delta-lake/03-parquet-internals.md) | ⬜ todo |  |  |
| 7.04 | [Compression: Snappy, LZ4, GZIP, ZSTD](chapters/chapter-07-lakehouse-delta-lake/04-compression.md) | ⬜ todo |  |  |
| 7.05 | [Why Table Formats Exist](chapters/chapter-07-lakehouse-delta-lake/05-why-table-formats.md) | ⬜ todo |  |  |
| 7.06 | [The Transaction Log and ACID ⭐⭐](chapters/chapter-07-lakehouse-delta-lake/06-transaction-log-and-acid.md) | ⬜ todo |  |  |
| 7.07 | [Time Travel and RESTORE ⭐](chapters/chapter-07-lakehouse-delta-lake/07-time-travel-and-restore.md) | ⬜ todo |  |  |
| 7.08 | [UPDATE, DELETE and MERGE ⭐⭐](chapters/chapter-07-lakehouse-delta-lake/08-update-delete-merge.md) | ⬜ todo |  |  |
| 7.09 | [Schema Enforcement and Schema Evolution ⭐](chapters/chapter-07-lakehouse-delta-lake/09-schema-enforcement-and-evolution.md) | ⬜ todo |  |  |
| 7.10 | [OPTIMIZE, ZORDER and VACUUM ⭐](chapters/chapter-07-lakehouse-delta-lake/10-optimize-zorder-vacuum.md) | ⬜ todo |  |  |
| 7.11 | [Liquid Clustering, Change Data Feed and Deletion Vectors ⭐](chapters/chapter-07-lakehouse-delta-lake/11-liquid-clustering-cdf-deletion-vectors.md) | ⬜ todo |  |  |
| 7.12 | [Partitioning and the Small-File Problem ⭐ 🎓](chapters/chapter-07-lakehouse-delta-lake/12-partitioning-and-small-files.md) | ⬜ todo |  |  |
| 7.13 | [Medallion Architecture: Bronze → Silver → Gold ⭐](chapters/chapter-07-lakehouse-delta-lake/13-medallion-architecture.md) | ⬜ todo |  |  |
| 7.14 | [Apache Iceberg, Apache Hudi, and Choosing a Table Format](chapters/chapter-07-lakehouse-delta-lake/14-iceberg-hudi-and-choosing-a-format.md) | ⬜ todo |  |  |
| 7.15 | [Mini Project: An Incremental FoodRun Delta Lakehouse ⭐⭐](chapters/chapter-07-lakehouse-delta-lake/15-mini-project-foodrun-delta-lakehouse.md) | ⬜ todo |  |  |
| 7.16 | [Practice Exercises](chapters/chapter-07-lakehouse-delta-lake/16-exercises.md) | ⬜ todo |  |  |
| 7.17 | [Solutions](chapters/chapter-07-lakehouse-delta-lake/17-solutions.md) | ⬜ todo |  |  |
| 7.18 | [Interview Questions: Lakehouse, Delta Lake & File Formats](chapters/chapter-07-lakehouse-delta-lake/18-interview-questions.md) | ⬜ todo |  |  |
| 7.19 | [2-Week Practice Plan & Completion Checklist](chapters/chapter-07-lakehouse-delta-lake/19-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 7.20 | [Project 1 Guide: From Course Project to Portfolio Piece ⭐](chapters/chapter-07-lakehouse-delta-lake/20-project-1-guide.md) | ⬜ todo |  |  |
| 7.21 | [Iceberg v3 Deep Dive: Deletion Vectors, Row Lineage, VARIANT](chapters/chapter-07-lakehouse-delta-lake/21-iceberg-v3-deep-dive.md) | ⬜ todo |  |  |
| 7.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-07-lakehouse-delta-lake/project/run_labs.sh) | ⬜ todo |  |  |
| 7.RUN | Run the mini-project: [project/run_local.sh](chapters/chapter-07-lakehouse-delta-lake/project/run_local.sh) | ⬜ todo |  |  |
| 7.PJ1 | Project 1 ([guide](chapters/chapter-07-lakehouse-delta-lake/20-project-1-guide.md)): Medallion architecture with Auto Loader ingestion | ⬜ todo |  |  |
| 7.PJ2 | Project 1 ([guide](chapters/chapter-07-lakehouse-delta-lake/20-project-1-guide.md)): SCD Type 2 dimension | ⬜ todo |  |  |
| 7.PJ3 | Project 1 ([guide](chapters/chapter-07-lakehouse-delta-lake/20-project-1-guide.md)): Unity Catalog governance | ⬜ todo |  |  |
| 7.PJ4 | Project 1 ([guide](chapters/chapter-07-lakehouse-delta-lake/20-project-1-guide.md)): Scheduled Databricks Workflow | ⬜ todo |  |  |
| 7.PJ5 | Project 1 ([guide](chapters/chapter-07-lakehouse-delta-lake/20-project-1-guide.md)): README with an architecture diagram, pushed to GitHub | ⬜ todo |  |  |

## Ch 8: Spark Architecture & Core

> Open: [chapters/chapter-08-spark-architecture-core/](chapters/chapter-08-spark-architecture-core/README.md) · Labs need: PySpark 4.0 (`pip install -r requirements.txt`) + Java 17/21

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 8.01 | [Why Spark?](chapters/chapter-08-spark-architecture-core/01-why-spark.md) | ⬜ todo |  |  |
| 8.02 | [Spark Architecture: Driver, Executors, Cluster Manager ⭐](chapters/chapter-08-spark-architecture-core/02-architecture-driver-executors-cluster-manager.md) | ⬜ todo |  |  |
| 8.03 | [SparkSession vs SparkContext](chapters/chapter-08-spark-architecture-core/03-sparksession-vs-sparkcontext.md) | ⬜ todo |  |  |
| 8.04 | [Lazy Evaluation, Transformations, Actions and the DAG ⭐](chapters/chapter-08-spark-architecture-core/04-lazy-evaluation-and-the-dag.md) | ⬜ todo |  |  |
| 8.05 | [Jobs, Stages, Tasks, and Narrow vs Wide Transformations ⭐⭐](chapters/chapter-08-spark-architecture-core/05-jobs-stages-tasks-narrow-vs-wide.md) | ⬜ todo |  |  |
| 8.06 | [The Catalyst Optimizer and the Tungsten Engine ⭐](chapters/chapter-08-spark-architecture-core/06-catalyst-and-tungsten.md) | ⬜ todo |  |  |
| 8.07 | [Deployment Modes and spark-submit](chapters/chapter-08-spark-architecture-core/07-deployment-modes-and-spark-submit.md) | ⬜ todo |  |  |
| 8.08 | [RDDs, Partitions and Lineage](chapters/chapter-08-spark-architecture-core/08-rdds-and-partitions.md) | ⬜ todo |  |  |
| 8.09 | [RDD Transformations, and reduceByKey vs groupByKey ⭐](chapters/chapter-08-spark-architecture-core/09-rdd-transformations-reducebykey-vs-groupbykey.md) | ⬜ todo |  |  |
| 8.10 | [Broadcast Variables and Accumulators](chapters/chapter-08-spark-architecture-core/10-broadcast-variables-and-accumulators.md) | ⬜ todo |  |  |
| 8.11 | [Why DataFrames Are Preferred Over RDDs ⭐](chapters/chapter-08-spark-architecture-core/11-why-dataframes-over-rdds.md) | ⬜ todo |  |  |
| 8.12 | [Mini Project: The FoodRun Daily Report, Launched with spark-submit ⭐⭐](chapters/chapter-08-spark-architecture-core/12-mini-project-foodrun-spark-submit.md) | ⬜ todo |  |  |
| 8.13 | [Practice Exercises](chapters/chapter-08-spark-architecture-core/13-exercises.md) | ⬜ todo |  |  |
| 8.14 | [Solutions](chapters/chapter-08-spark-architecture-core/14-solutions.md) | ⬜ todo |  |  |
| 8.15 | [Interview Questions: Spark Architecture & Core](chapters/chapter-08-spark-architecture-core/15-interview-questions.md) | ⬜ todo |  |  |
| 8.16 | [1-Week Practice Plan & Completion Checklist](chapters/chapter-08-spark-architecture-core/16-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 8.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-08-spark-architecture-core/project/run_labs.sh) | ⬜ todo |  |  |
| 8.RUN | Run the mini-project: [project/run_local.sh](chapters/chapter-08-spark-architecture-core/project/run_local.sh) | ⬜ todo |  |  |

## Ch 9: Spark DataFrames & Spark SQL

> Open: [chapters/chapter-09-spark-dataframes-sql/](chapters/chapter-09-spark-dataframes-sql/README.md) · Labs need: PySpark 4.0, pyarrow, pandas<3 and pytest (`pip install -r requirements.txt`) + Java 17/21

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 9.01 | [Creating DataFrames and Defining Schemas](chapters/chapter-09-spark-dataframes-sql/01-creating-dataframes-and-schemas.md) | ⬜ todo |  |  |
| 9.02 | [select, withColumn, filter, drop, alias](chapters/chapter-09-spark-dataframes-sql/02-select-withcolumn-filter.md) | ⬜ todo |  |  |
| 9.03 | [groupBy, agg, orderBy and pivot](chapters/chapter-09-spark-dataframes-sql/03-groupby-agg-pivot.md) | ⬜ todo |  |  |
| 9.04 | [Joins and Join Strategies ⭐⭐](chapters/chapter-09-spark-dataframes-sql/04-joins-and-join-strategies.md) | ⬜ todo |  |  |
| 9.05 | [union and unionByName](chapters/chapter-09-spark-dataframes-sql/05-union-and-unionbyname.md) | ⬜ todo |  |  |
| 9.06 | [NULLs, Dates and Times](chapters/chapter-09-spark-dataframes-sql/06-nulls-dates-and-times.md) | ⬜ todo |  |  |
| 9.07 | [Window Functions in PySpark ⭐⭐](chapters/chapter-09-spark-dataframes-sql/07-window-functions.md) | ⬜ todo |  |  |
| 9.08 | [De-duplication ⭐](chapters/chapter-09-spark-dataframes-sql/08-deduplication.md) | ⬜ todo |  |  |
| 9.09 | [Spark SQL, Temp Views, and Mixing SQL with DataFrames](chapters/chapter-09-spark-dataframes-sql/09-spark-sql-temp-views.md) | ⬜ todo |  |  |
| 9.10 | [Reading and Writing: Options, Save Modes, partitionBy ⭐](chapters/chapter-09-spark-dataframes-sql/10-read-write-save-modes-partitioning.md) | ⬜ todo |  |  |
| 9.11 | [Dynamic Partition Overwrite and bucketBy](chapters/chapter-09-spark-dataframes-sql/11-dynamic-overwrite-and-bucketing.md) | ⬜ todo |  |  |
| 9.12 | [Reading Bad Records: PERMISSIVE, DROPMALFORMED, FAILFAST ⭐](chapters/chapter-09-spark-dataframes-sql/12-bad-records.md) | ⬜ todo |  |  |
| 9.13 | [UDFs vs pandas UDFs vs Built-in Functions ⭐](chapters/chapter-09-spark-dataframes-sql/13-udfs-vs-pandas-udfs-vs-builtins.md) | ⬜ todo |  |  |
| 9.14 | [Testing PySpark Code](chapters/chapter-09-spark-dataframes-sql/14-testing-pyspark-code.md) | ⬜ todo |  |  |
| 9.15 | [Mini Project: FoodRun Daily ETL with Tests ⭐⭐](chapters/chapter-09-spark-dataframes-sql/15-mini-project-foodrun-etl.md) | ⬜ todo |  |  |
| 9.16 | [Exercises](chapters/chapter-09-spark-dataframes-sql/16-exercises.md) | ⬜ todo |  |  |
| 9.17 | [Solutions](chapters/chapter-09-spark-dataframes-sql/17-solutions.md) | ⬜ todo |  |  |
| 9.18 | [Interview Questions](chapters/chapter-09-spark-dataframes-sql/18-interview-questions.md) | ⬜ todo |  |  |
| 9.19 | [Practice Plan and Checklist](chapters/chapter-09-spark-dataframes-sql/19-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 9.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-09-spark-dataframes-sql/project/run_labs.sh) | ⬜ todo |  |  |
| 9.RUN | Run the mini-project: [project/run_local.sh](chapters/chapter-09-spark-dataframes-sql/project/run_local.sh) | ⬜ todo |  |  |
| 9.TEST | Project tests pass: `python -m pytest -q tests` in [project/tests/](chapters/chapter-09-spark-dataframes-sql/project/tests/test_foodrun_etl.py) | ⬜ todo |  |  |

## Ch 10: Semi-Structured & Complex Data

> Open: [chapters/chapter-10-semi-structured-complex-data/](chapters/chapter-10-semi-structured-complex-data/README.md) · Labs need: PySpark 4.0, pyarrow, pandas<3 and pytest (`pip install -r requirements.txt`) + Java 17/21

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 10.01 | [Reading Nested and Multi-line JSON](chapters/chapter-10-semi-structured-complex-data/01-reading-nested-and-multiline-json.md) | ⬜ todo |  |  |
| 10.02 | [Schema Inference vs Explicit Schema (and Schema Drift)](chapters/chapter-10-semi-structured-complex-data/02-schema-inference-vs-explicit.md) | ⬜ todo |  |  |
| 10.03 | [Reading XML](chapters/chapter-10-semi-structured-complex-data/03-reading-xml.md) | ⬜ todo |  |  |
| 10.04 | [StructType, ArrayType, MapType](chapters/chapter-10-semi-structured-complex-data/04-struct-array-map.md) | ⬜ todo |  |  |
| 10.05 | [explode, explode_outer, posexplode, inline](chapters/chapter-10-semi-structured-complex-data/05-explode-family.md) | ⬜ todo |  |  |
| 10.06 | [Flattening Deeply Nested JSON (a Generic flatten Function)](chapters/chapter-10-semi-structured-complex-data/06-flattening-nested-json.md) | ⬜ todo |  |  |
| 10.07 | [from_json, to_json, get_json_object, and the VARIANT Type](chapters/chapter-10-semi-structured-complex-data/07-json-functions-and-variant.md) | ⬜ todo |  |  |
| 10.08 | [Higher-Order Functions: transform, filter, exists, aggregate](chapters/chapter-10-semi-structured-complex-data/08-higher-order-functions.md) | ⬜ todo |  |  |
| 10.09 | [collect_list and collect_set](chapters/chapter-10-semi-structured-complex-data/09-collect-list-and-set.md) | ⬜ todo |  |  |
| 10.10 | [Mini Project: FoodRun Order Events → Silver Tables ⭐⭐](chapters/chapter-10-semi-structured-complex-data/10-mini-project-foodrun-events.md) | ⬜ todo |  |  |
| 10.11 | [Exercises](chapters/chapter-10-semi-structured-complex-data/11-exercises.md) | ⬜ todo |  |  |
| 10.12 | [Solutions](chapters/chapter-10-semi-structured-complex-data/12-solutions.md) | ⬜ todo |  |  |
| 10.13 | [Interview Questions](chapters/chapter-10-semi-structured-complex-data/13-interview-questions.md) | ⬜ todo |  |  |
| 10.14 | [Practice Plan and Checklist](chapters/chapter-10-semi-structured-complex-data/14-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 10.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-10-semi-structured-complex-data/project/run_labs.sh) | ⬜ todo |  |  |
| 10.RUN | Run the mini-project: [project/run_local.sh](chapters/chapter-10-semi-structured-complex-data/project/run_local.sh) | ⬜ todo |  |  |
| 10.TEST | Project tests pass: `python -m pytest -q tests` in [project/tests/](chapters/chapter-10-semi-structured-complex-data/project/tests/test_events_etl.py) | ⬜ todo |  |  |

## Ch 11: Spark Performance Tuning ⭐⭐

> Open: [chapters/chapter-11-spark-performance-tuning/](chapters/chapter-11-spark-performance-tuning/README.md) · Labs need: PySpark 4.0, pyarrow, pandas<3 and pytest (`pip install -r requirements.txt`) + Java 17/21

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 11.01 | [Reading the Spark UI ⭐](chapters/chapter-11-spark-performance-tuning/01-spark-ui-tour.md) | ⬜ todo |  |  |
| 11.02 | [Reading Physical Plans (`explain()`)](chapters/chapter-11-spark-performance-tuning/02-reading-physical-plans.md) | ⬜ todo |  |  |
| 11.03 | [Partitioning: repartition, coalesce, shuffle partitions, partition size ⭐](chapters/chapter-11-spark-performance-tuning/03-partitioning.md) | ⬜ todo |  |  |
| 11.04 | [Join Tuning: BHJ vs SMJ vs SHJ, Threshold, Hints](chapters/chapter-11-spark-performance-tuning/04-join-tuning.md) | ⬜ todo |  |  |
| 11.05 | [Detecting Data Skew ⭐⭐](chapters/chapter-11-spark-performance-tuning/05-detecting-skew.md) | ⬜ todo |  |  |
| 11.06 | [Fixing Skew: Salting, AQE Skew Join, Broadcast ⭐⭐](chapters/chapter-11-spark-performance-tuning/06-fixing-skew-salting-aqe.md) | ⬜ todo |  |  |
| 11.07 | [Adaptive Query Execution (AQE) ⭐](chapters/chapter-11-spark-performance-tuning/07-adaptive-query-execution.md) | ⬜ todo |  |  |
| 11.08 | [Executor Memory, Cores, Overhead, and OOM Errors ⭐](chapters/chapter-11-spark-performance-tuning/08-executor-memory-and-oom.md) | ⬜ todo |  |  |
| 11.09 | [cache vs persist, Storage Levels, and Spill](chapters/chapter-11-spark-performance-tuning/09-cache-persist-spill.md) | ⬜ todo |  |  |
| 11.10 | [Predicate Pushdown, Column Pruning, Partition Pruning, Dynamic Partition Pruning](chapters/chapter-11-spark-performance-tuning/10-pushdown-and-pruning.md) | ⬜ todo |  |  |
| 11.11 | [Other Optimizations: collect/count Misuse, UDFs, Photon, Small Files, Config Checklist](chapters/chapter-11-spark-performance-tuning/11-other-optimizations.md) | ⬜ todo |  |  |
| 11.12 | [Mini Project: Tune a Slow FoodRun Report (Before/After Numbers) ⭐⭐](chapters/chapter-11-spark-performance-tuning/12-mini-project-slow-to-fast.md) | ⬜ todo |  |  |
| 11.13 | [Exercises](chapters/chapter-11-spark-performance-tuning/13-exercises.md) | ⬜ todo |  |  |
| 11.14 | [Solutions](chapters/chapter-11-spark-performance-tuning/14-solutions.md) | ⬜ todo |  |  |
| 11.15 | [Interview Questions](chapters/chapter-11-spark-performance-tuning/15-interview-questions.md) | ⬜ todo |  |  |
| 11.16 | [Practice Plan and Checklist](chapters/chapter-11-spark-performance-tuning/16-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 11.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-11-spark-performance-tuning/project/run_labs.sh) | ⬜ todo |  |  |
| 11.RUN | Run the mini-project: [project/run_local.sh](chapters/chapter-11-spark-performance-tuning/project/run_local.sh) | ⬜ todo |  |  |

## Ch 12: Spark on Cloud, APIs & Integrations

> Open: [chapters/chapter-12-spark-cloud-apis-integrations/](chapters/chapter-12-spark-cloud-apis-integrations/README.md) · Labs need: PySpark 4.0, pyarrow, pandas<3 and pytest (`pip install -r requirements.txt`) + Java 17/21, plus delta-spark and duckdb; the SQLite JDBC driver downloads on the first run

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 12.01 | [Spark on Cloud Platforms: Databricks, EMR, Dataproc, Synapse, HDInsight, Fabric](chapters/chapter-12-spark-cloud-apis-integrations/01-spark-on-cloud-platforms.md) | ⬜ todo |  |  |
| 12.02 | [Cluster Sizing and Cost](chapters/chapter-12-spark-cloud-apis-integrations/02-cluster-sizing-and-cost.md) | ⬜ todo |  |  |
| 12.03 | [spark-submit and Its Parameters](chapters/chapter-12-spark-cloud-apis-integrations/03-spark-submit.md) | ⬜ todo |  |  |
| 12.04 | [Cloud Orchestration: Databricks Workflows, ADF, Step Functions & Glue, Composer](chapters/chapter-12-spark-cloud-apis-integrations/04-cloud-orchestration.md) | ⬜ todo |  |  |
| 12.05 | [Reading REST APIs: Pagination, Auth, Rate Limits, Retries](chapters/chapter-12-spark-cloud-apis-integrations/05-reading-rest-apis.md) | ⬜ todo |  |  |
| 12.06 | [Converting API JSON into DataFrames (and Fetching in Parallel)](chapters/chapter-12-spark-cloud-apis-integrations/06-api-json-to-dataframes.md) | ⬜ todo |  |  |
| 12.07 | [Incremental API Loads: Watermark, Overlap Window, Idempotent MERGE](chapters/chapter-12-spark-cloud-apis-integrations/07-incremental-api-loads.md) | ⬜ todo |  |  |
| 12.08 | [JDBC: Parallel Reads with partitionColumn, Pushdown, Writes, Type Traps](chapters/chapter-12-spark-cloud-apis-integrations/08-jdbc-parallel-reads.md) | ⬜ todo |  |  |
| 12.09 | [Spark Connectors: Snowflake, Kafka, Cassandra, MongoDB (and Friends)](chapters/chapter-12-spark-cloud-apis-integrations/09-connectors-snowflake-kafka-cassandra-mongo.md) | ⬜ todo |  |  |
| 12.10 | [Writing to Cloud Storage and Warehouses](chapters/chapter-12-spark-cloud-apis-integrations/10-writing-to-cloud-storage-and-warehouses.md) | ⬜ todo |  |  |
| 12.11 | [Mini Project: Partner API + Orders Database → Delta Lakehouse, Incrementally ⭐⭐](chapters/chapter-12-spark-cloud-apis-integrations/11-mini-project-api-and-jdbc-to-lakehouse.md) | ⬜ todo |  |  |
| 12.12 | [Project 2: Make the Course Project Production-Grade](chapters/chapter-12-spark-cloud-apis-integrations/12-project-2-production-grade.md) | ⬜ todo |  |  |
| 12.13 | [Resume and Job-Readiness Checkpoint (Roadmap Part D)](chapters/chapter-12-spark-cloud-apis-integrations/13-resume-checkpoint.md) | ⬜ todo |  |  |
| 12.14 | [Exercises](chapters/chapter-12-spark-cloud-apis-integrations/14-exercises.md) | ⬜ todo |  |  |
| 12.15 | [Solutions](chapters/chapter-12-spark-cloud-apis-integrations/15-solutions.md) | ⬜ todo |  |  |
| 12.16 | [Interview Questions](chapters/chapter-12-spark-cloud-apis-integrations/16-interview-questions.md) | ⬜ todo |  |  |
| 12.17 | [Practice Plan and Checklist](chapters/chapter-12-spark-cloud-apis-integrations/17-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 12.LAB | Run the labs: [project/run_labs.sh](chapters/chapter-12-spark-cloud-apis-integrations/project/run_labs.sh) | ⬜ todo |  |  |
| 12.RUN | Run the mini-project: [project/run_local.sh](chapters/chapter-12-spark-cloud-apis-integrations/project/run_local.sh) | ⬜ todo |  |  |
| 12.TEST | Project tests pass: `python -m pytest -q tests` in [project/tests/](chapters/chapter-12-spark-cloud-apis-integrations/project/tests/test_integrations.py) | ⬜ todo |  |  |
| 12.ORCH | Optional, not run by the course: read the job definitions in [project/orchestration/](chapters/chapter-12-spark-cloud-apis-integrations/project/orchestration/databricks_job.json) | ⬜ todo |  |  |
| 12.PJ1 | Project 2 ([guide](chapters/chapter-12-spark-cloud-apis-integrations/12-project-2-production-grade.md)): incremental loads, not a full refresh | ⬜ todo |  |  |
| 12.PJ2 | Project 2 ([guide](chapters/chapter-12-spark-cloud-apis-integrations/12-project-2-production-grade.md)): late and bad data handled | ⬜ todo |  |  |
| 12.PJ3 | Project 2 ([guide](chapters/chapter-12-spark-cloud-apis-integrations/12-project-2-production-grade.md)): performance tuned, with before/after numbers written down | ⬜ todo |  |  |
| 12.PJ4 | Project 2 ([guide](chapters/chapter-12-spark-cloud-apis-integrations/12-project-2-production-grade.md)): unit tests (pytest + chispa) | ⬜ todo |  |  |
| 12.PJ5 | Project 2 ([guide](chapters/chapter-12-spark-cloud-apis-integrations/12-project-2-production-grade.md)): CI/CD pipeline | ⬜ todo |  |  |
| 12.CV1 | Resume ([roadmap Part D](DATA_ENGINEERING_ROADMAP.md#part-d-resume--job-readiness-checkpoint)): each point is action + technology + measurable result | ⬜ todo |  |  |
| 12.CV2 | Resume ([roadmap Part D](DATA_ENGINEERING_ROADMAP.md#part-d-resume--job-readiness-checkpoint)): prior experience presented honestly, framed around data work | ⬜ todo |  |  |
| 12.CV3 | Resume ([roadmap Part D](DATA_ENGINEERING_ROADMAP.md#part-d-resume--job-readiness-checkpoint)): GitHub profile: pinned projects, READMEs, architecture diagrams | ⬜ todo |  |  |
| 12.CV4 | Resume ([roadmap Part D](DATA_ENGINEERING_ROADMAP.md#part-d-resume--job-readiness-checkpoint)): LinkedIn headline, skills and project posts | ⬜ todo |  |  |
| 12.CV5 | Resume ([roadmap Part D](DATA_ENGINEERING_ROADMAP.md#part-d-resume--job-readiness-checkpoint)): one page, skills section matches the job description's keywords | ⬜ todo |  |  |

# 🟢 Beginner Level Progress Tracker (Ch 0–5)

This is your daily checklist for the 🟢 Beginner level of the [roadmap](DATA_ENGINEERING_ROADMAP.md#the-level-ladder-beginner--architect).
It has one row for each setup step, lesson and project run in Chapters 0–5.
Mark what you finished, save, and push. Git then keeps a dated record of every day you studied.

When this level is done, carry on in [INTERMEDIATE_PROGRESS_TRACKER.md](INTERMEDIATE_PROGRESS_TRACKER.md) for Ch 6–12.

## How to use it every day

1. **Mark your work.** Find the row for each thing you worked on today. In its **Status** cell, type
   `done` if you finished it, or `doing` if you started it. You do not need to type the emoji or the date.
2. **Save the file.**
3. **Run one command** from the repo root:

   ```bash
   python3 tools/progress.py --level beginner --log "Ch 1 lessons 1-2" --hours 1 --push
   ```

   This command:
   - turns `done` and `doing` into ✅ and 🟡;
   - fills today's date on every row you just marked done;
   - updates the summary and streak below;
   - adds today's line to the Daily log;
   - commits only this file as `progress (beginner): YYYY-MM-DD (...)` and pushes it to GitHub.

   Leave out `--push` to check the result before you commit. Use `--date 2026-12-16` to log a day you missed.

**Without the script:** type `✅ done` and the date (`YYYY-MM-DD`) yourself, add a Daily log row, then run
`git add BEGINNER_PROGRESS_TRACKER.md && git commit -m "progress (beginner): YYYY-MM-DD" && git push`.

**To see your history:** run `git log --oneline -- BEGINNER_PROGRESS_TRACKER.md`.
There is one commit for each day you studied.

**Status values:** ⬜ todo · 🟡 doing · ✅ done

## Progress summary

<!-- summary:start -->
| Chapter | Done | Doing | Total | Progress |
|---|---|---|---|---|
| [Ch 0: Prerequisites & Software Setup](#ch-0-prerequisites--software-setup) | 0 | 0 | 8 | ░░░░░░░░░░ 0% |
| [Ch 1: SQL & Databases](#ch-1-sql--databases) | 0 | 0 | 20 | ░░░░░░░░░░ 0% |
| [Ch 2: Python for Data Engineering](#ch-2-python-for-data-engineering) | 0 | 0 | 25 | ░░░░░░░░░░ 0% |
| [Ch 3: Linux & Shell Scripting (+ Advanced Git)](#ch-3-linux--shell-scripting--advanced-git) | 0 | 0 | 23 | ░░░░░░░░░░ 0% |
| [Ch 4: Data Modeling & Warehousing](#ch-4-data-modeling--warehousing) | 0 | 0 | 21 | ░░░░░░░░░░ 0% |
| [Ch 5: Big Data Evolution, Hadoop & Hive](#ch-5-big-data-evolution-hadoop--hive) | 0 | 0 | 20 | ░░░░░░░░░░ 0% |
| **All Beginner** | **0** | **0** | **117** | **░░░░░░░░░░ 0%** |

Last updated: **2026-12-17** · Days logged: **0** · Current streak: **0 day(s)** · Finished today: **0**
<!-- summary:end -->

## Level proof

The roadmap says you have reached 🟢 Beginner when you can do each chapter's exercises **without looking at the solutions**.
Tick each box (`[x]`) when it is true.

- [ ] [Ch 1 SQL exercises](chapters/chapter-01-sql/16-exercises.md)
- [ ] [Ch 2 Python exercises](chapters/chapter-02-python/19-exercises.md)
- [ ] [Ch 3 Linux & shell exercises](chapters/chapter-03-linux-shell/18-exercises.md)
- [ ] [Ch 4 Data modeling exercises](chapters/chapter-04-data-modeling/17-exercises.md)
- [ ] [Ch 5 Big data & Hive exercises](chapters/chapter-05-big-data-hadoop-hive/15-exercises.md)

## Daily log

The newest day is at the top. `tools/progress.py --log` fills this in for you.

<!-- log:start -->
| Date | Hours | What I did | Items finished |
|---|---|---|---|
<!-- log:end -->

---

# Chapter checklists

## Ch 0: Prerequisites & Software Setup

> Open: [roadmap Chapter 0](DATA_ENGINEERING_ROADMAP.md#chapter-0-prerequisites--software-setup-) · Do it once, in week 1

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 0.01 | Read [The Big Picture](chapters/chapter-01-sql/00-big-picture.md): client, server, cloud, roles, data lifecycle, batch vs streaming | ⬜ todo |  |  |
| 0.02 | Terminal works: `echo hello` ([Ch 3 lesson 1](chapters/chapter-03-linux-shell/01-why-linux-and-setup.md)) | ⬜ todo |  |  |
| 0.03 | Python 3 and `venv` work: `python3 --version` ([Ch 2 lesson 1](chapters/chapter-02-python/01-why-python-and-setup.md)) | ⬜ todo |  |  |
| 0.04 | VS Code installed with the Python and Jupyter extensions; this folder opens in it | ⬜ todo |  |  |
| 0.05 | Git works and you have a GitHub account: `git --version` | ⬜ todo |  |  |
| 0.06 | SQLite works: `sqlite3 --version` ([Ch 1 lesson 2](chapters/chapter-01-sql/02-setup-and-sample-data.md)) | ⬜ todo |  |  |
| 0.07 | PostgreSQL installed: `psql --version` (needed for the Ch 4 project) | ⬜ todo |  |  |
| 0.08 | Optional: Docker Desktop works: `docker run hello-world` (only for the Ch 5 Hive run; needed properly from Ch 13) | ⬜ todo |  |  |

## Ch 1: SQL & Databases

> Open: [chapters/chapter-01-sql/](chapters/chapter-01-sql/README.md) · Labs need: SQLite (built in). PostgreSQL is optional here

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 1.01 | [Introduction to Databases](chapters/chapter-01-sql/01-introduction-to-databases.md) | ⬜ todo |  |  |
| 1.02 | [Setup & Sample Data](chapters/chapter-01-sql/02-setup-and-sample-data.md) | ⬜ todo |  |  |
| 1.03 | [How a Query Executes (Logical Order)](chapters/chapter-01-sql/03-query-execution-order.md) | ⬜ todo |  |  |
| 1.04 | [SELECT, Filtering & Sorting](chapters/chapter-01-sql/04-select-filter-sort.md) | ⬜ todo |  |  |
| 1.05 | [NULL Handling](chapters/chapter-01-sql/05-null-handling.md) | ⬜ todo |  |  |
| 1.06 | [Aggregations, GROUP BY & HAVING](chapters/chapter-01-sql/06-aggregations-group-by.md) | ⬜ todo |  |  |
| 1.07 | [String, Date, Number & Conversion Functions](chapters/chapter-01-sql/07-string-date-functions.md) | ⬜ todo |  |  |
| 1.08 | [Joins](chapters/chapter-01-sql/08-joins.md) | ⬜ todo |  |  |
| 1.09 | [Subqueries & CTEs](chapters/chapter-01-sql/09-subqueries-and-ctes.md) | ⬜ todo |  |  |
| 1.10 | [Window Functions ⭐](chapters/chapter-01-sql/10-window-functions.md) | ⬜ todo |  |  |
| 1.11 | [Set Operations & Pivot / Unpivot](chapters/chapter-01-sql/11-set-operations-and-pivot.md) | ⬜ todo |  |  |
| 1.12 | [DDL, DML, MERGE & Permissions](chapters/chapter-01-sql/12-ddl-dml-merge.md) | ⬜ todo |  |  |
| 1.13 | [Views, Temp Tables, Transactions & ACID](chapters/chapter-01-sql/13-views-transactions-acid.md) | ⬜ todo |  |  |
| 1.14 | [Indexes & Query Performance](chapters/chapter-01-sql/14-indexes-and-performance.md) | ⬜ todo |  |  |
| 1.15 | [SQL Interview Patterns ⭐](chapters/chapter-01-sql/15-interview-patterns.md) | ⬜ todo |  |  |
| 1.16 | [Practice Exercises](chapters/chapter-01-sql/16-exercises.md) | ⬜ todo |  |  |
| 1.17 | [Solutions](chapters/chapter-01-sql/17-solutions.md) | ⬜ todo |  |  |
| 1.18 | [SQL & Database Interview Questions (with answers)](chapters/chapter-01-sql/18-interview-questions.md) | ⬜ todo |  |  |
| 1.19 | [6-Week Practice Plan & Completion Checklist](chapters/chapter-01-sql/19-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 1.PLAY | Try the in-browser lessons: [interactive/index.html](chapters/chapter-01-sql/interactive/index.html) | ⬜ todo |  |  |

## Ch 2: Python for Data Engineering

> Open: [chapters/chapter-02-python/](chapters/chapter-02-python/README.md) · Labs need: Python 3.11+ and `pip install pytest`

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 2.01 | [Why Python & Setting Up](chapters/chapter-02-python/01-why-python-and-setup.md) | ⬜ todo |  |  |
| 2.02 | [Basics: Variables, Types & Operators](chapters/chapter-02-python/02-basics-variables-types-operators.md) | ⬜ todo |  |  |
| 2.03 | [Control Flow & Comprehensions](chapters/chapter-02-python/03-control-flow-and-comprehensions.md) | ⬜ todo |  |  |
| 2.04 | [Data Structures ⭐](chapters/chapter-02-python/04-data-structures.md) | ⬜ todo |  |  |
| 2.05 | [Functions ⭐](chapters/chapter-02-python/05-functions.md) | ⬜ todo |  |  |
| 2.06 | [Strings & Regular Expressions](chapters/chapter-02-python/06-strings-and-regex.md) | ⬜ todo |  |  |
| 2.07 | [Files & Data Formats ⭐](chapters/chapter-02-python/07-files-and-data-formats.md) | ⬜ todo |  |  |
| 2.08 | [Errors, Exceptions & Logging ⭐](chapters/chapter-02-python/08-errors-and-logging.md) | ⬜ todo |  |  |
| 2.09 | [Object-Oriented Programming & Dataclasses](chapters/chapter-02-python/09-oop-and-dataclasses.md) | ⬜ todo |  |  |
| 2.10 | [Iterators, Generators, Decorators & Context Managers](chapters/chapter-02-python/10-generators-decorators-context-managers.md) | ⬜ todo |  |  |
| 2.11 | [Modules, Packages, Configuration & CLIs](chapters/chapter-02-python/11-modules-packages-config-cli.md) | ⬜ todo |  |  |
| 2.12 | [Dates, Times & Time Zones](chapters/chapter-02-python/12-datetime-and-timezones.md) | ⬜ todo |  |  |
| 2.13 | [Working with APIs (requests) ⭐](chapters/chapter-02-python/13-apis-with-requests.md) | ⬜ todo |  |  |
| 2.14 | [Databases from Python](chapters/chapter-02-python/14-databases-from-python.md) | ⬜ todo |  |  |
| 2.15 | [pandas Essentials (and the pandas → PySpark Mapping)](chapters/chapter-02-python/15-pandas-essentials.md) | ⬜ todo |  |  |
| 2.16 | [Testing & Code Quality ⭐](chapters/chapter-02-python/16-testing-and-code-quality.md) | ⬜ todo |  |  |
| 2.17 | [Performance & Concurrency](chapters/chapter-02-python/17-performance-and-concurrency.md) | ⬜ todo |  |  |
| 2.18 | [Mini Project: A Production-Style ETL Pipeline ⭐](chapters/chapter-02-python/18-mini-project-etl.md) | ⬜ todo |  |  |
| 2.19 | [Practice Exercises](chapters/chapter-02-python/19-exercises.md) | ⬜ todo |  |  |
| 2.20 | [Solutions](chapters/chapter-02-python/20-solutions.md) | ⬜ todo |  |  |
| 2.21 | [Python Interview Questions (with answers)](chapters/chapter-02-python/21-interview-questions.md) | ⬜ todo |  |  |
| 2.22 | [5-Week Practice Plan & Completion Checklist](chapters/chapter-02-python/22-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 2.PLAY | Try the in-browser lessons: [interactive/index.html](chapters/chapter-02-python/interactive/index.html) | ⬜ todo |  |  |
| 2.RUN | Run the ETL project: `python3 -m etl.pipeline --config config.json` ([project/README.md](chapters/chapter-02-python/project/README.md)) | ⬜ todo |  |  |
| 2.TEST | Project tests pass: `python3 -m pytest -v` in [project/](chapters/chapter-02-python/project/README.md) | ⬜ todo |  |  |

## Ch 3: Linux & Shell Scripting (+ Advanced Git)

> Open: [chapters/chapter-03-linux-shell/](chapters/chapter-03-linux-shell/README.md) · Labs need: A terminal with bash (macOS, Linux or WSL)

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 3.01 | [Why Linux & Setting Up Your Terminal](chapters/chapter-03-linux-shell/01-why-linux-and-setup.md) | ⬜ todo |  |  |
| 3.02 | [The Filesystem & Navigation](chapters/chapter-03-linux-shell/02-filesystem-and-navigation.md) | ⬜ todo |  |  |
| 3.03 | [File Operations](chapters/chapter-03-linux-shell/03-file-operations.md) | ⬜ todo |  |  |
| 3.04 | [Viewing & Inspecting Files](chapters/chapter-03-linux-shell/04-viewing-files.md) | ⬜ todo |  |  |
| 3.05 | [Text Processing ⭐](chapters/chapter-03-linux-shell/05-text-processing.md) | ⬜ todo |  |  |
| 3.06 | [Pipes, Redirection & Exit Codes ⭐](chapters/chapter-03-linux-shell/06-pipes-and-redirection.md) | ⬜ todo |  |  |
| 3.07 | [Permissions & Users](chapters/chapter-03-linux-shell/07-permissions-and-users.md) | ⬜ todo |  |  |
| 3.08 | [Processes, Jobs & Services](chapters/chapter-03-linux-shell/08-processes-and-jobs.md) | ⬜ todo |  |  |
| 3.09 | [Environment Variables & Shell Configuration](chapters/chapter-03-linux-shell/09-environment-and-shell-config.md) | ⬜ todo |  |  |
| 3.10 | [Bash Scripting Basics ⭐](chapters/chapter-03-linux-shell/10-bash-scripting-basics.md) | ⬜ todo |  |  |
| 3.11 | [Production-Grade Bash Scripts ⭐](chapters/chapter-03-linux-shell/11-bash-scripting-production.md) | ⬜ todo |  |  |
| 3.12 | [Scheduling with cron](chapters/chapter-03-linux-shell/12-scheduling-with-cron.md) | ⬜ todo |  |  |
| 3.13 | [Networking & Remote Access](chapters/chapter-03-linux-shell/13-networking-and-remote.md) | ⬜ todo |  |  |
| 3.14 | [Archives, Compression & Disk Management](chapters/chapter-03-linux-shell/14-archives-compression-disk.md) | ⬜ todo |  |  |
| 3.15 | [Cloud & Data Engineering CLIs](chapters/chapter-03-linux-shell/15-cloud-and-data-cli.md) | ⬜ todo |  |  |
| 3.16 | [Git: From Basics to Advanced ⭐](chapters/chapter-03-linux-shell/16-git-advanced.md) | ⬜ todo |  |  |
| 3.17 | [Mini Project: A Production-Style File Ingestion Script ⭐](chapters/chapter-03-linux-shell/17-mini-project-shell-pipeline.md) | ⬜ todo |  |  |
| 3.18 | [Practice Exercises](chapters/chapter-03-linux-shell/18-exercises.md) | ⬜ todo |  |  |
| 3.19 | [Solutions](chapters/chapter-03-linux-shell/19-solutions.md) | ⬜ todo |  |  |
| 3.20 | [Linux, Shell & Git Interview Questions (with answers)](chapters/chapter-03-linux-shell/20-interview-questions.md) | ⬜ todo |  |  |
| 3.21 | [3-Week Practice Plan & Completion Checklist](chapters/chapter-03-linux-shell/21-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 3.RUN | Run the ingest script: [project/ingest.sh](chapters/chapter-03-linux-shell/project/ingest.sh) | ⬜ todo |  |  |
| 3.TEST | Project tests pass: `bash tests/test_ingest.sh` ([project/tests/test_ingest.sh](chapters/chapter-03-linux-shell/project/tests/test_ingest.sh)) | ⬜ todo |  |  |

## Ch 4: Data Modeling & Warehousing

> Open: [chapters/chapter-04-data-modeling/](chapters/chapter-04-data-modeling/README.md) · Labs need: PostgreSQL (`createdb` and `psql`)

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 4.01 | [Why Data Modeling?](chapters/chapter-04-data-modeling/01-why-data-modeling.md) | ⬜ todo |  |  |
| 4.02 | [ER Modeling & Normalization](chapters/chapter-04-data-modeling/02-er-modeling-and-normalization.md) | ⬜ todo |  |  |
| 4.03 | [Data Warehouse, Data Lake, Lakehouse & Architectures](chapters/chapter-04-data-modeling/03-warehouse-lake-lakehouse.md) | ⬜ todo |  |  |
| 4.04 | [Dimensional Modeling Basics ⭐](chapters/chapter-04-data-modeling/04-dimensional-modeling-basics.md) | ⬜ todo |  |  |
| 4.05 | [Fact Tables](chapters/chapter-04-data-modeling/05-fact-tables.md) | ⬜ todo |  |  |
| 4.06 | [Dimension Tables](chapters/chapter-04-data-modeling/06-dimension-tables.md) | ⬜ todo |  |  |
| 4.07 | [Slowly Changing Dimensions (SCD) ⭐](chapters/chapter-04-data-modeling/07-slowly-changing-dimensions.md) | ⬜ todo |  |  |
| 4.08 | [Advanced Dimensional Patterns](chapters/chapter-04-data-modeling/08-advanced-dimensional-patterns.md) | ⬜ todo |  |  |
| 4.09 | [Data Vault 2.0](chapters/chapter-04-data-modeling/09-data-vault.md) | ⬜ todo |  |  |
| 4.10 | [One Big Table (OBT) & the Modern Modeling Stack](chapters/chapter-04-data-modeling/10-obt-and-modern-modeling.md) | ⬜ todo |  |  |
| 4.11 | [Modeling on the Lakehouse (Delta Lake / Databricks) ⭐](chapters/chapter-04-data-modeling/11-lakehouse-modeling.md) | ⬜ todo |  |  |
| 4.12 | [NoSQL, Time-Series & Graph Modeling](chapters/chapter-04-data-modeling/12-nosql-and-other-models.md) | ⬜ todo |  |  |
| 4.13 | [Modeling for Performance & Cost](chapters/chapter-04-data-modeling/13-modeling-for-performance.md) | ⬜ todo |  |  |
| 4.14 | [Naming, Documentation, Model Tests & Data Contracts](chapters/chapter-04-data-modeling/14-naming-documentation-contracts.md) | ⬜ todo |  |  |
| 4.15 | [Case Study: Building an E-commerce Warehouse ⭐](chapters/chapter-04-data-modeling/15-case-study-ecommerce-warehouse.md) | ⬜ todo |  |  |
| 4.16 | [Design Case Studies (Interview Walkthroughs)](chapters/chapter-04-data-modeling/16-design-case-studies.md) | ⬜ todo |  |  |
| 4.17 | [Practice Exercises](chapters/chapter-04-data-modeling/17-exercises.md) | ⬜ todo |  |  |
| 4.18 | [Solutions](chapters/chapter-04-data-modeling/18-solutions.md) | ⬜ todo |  |  |
| 4.19 | [Interview Questions: Data Modeling & Warehousing](chapters/chapter-04-data-modeling/19-interview-questions.md) | ⬜ todo |  |  |
| 4.20 | [3-Week Practice Plan & Completion Checklist](chapters/chapter-04-data-modeling/20-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 4.LAB | Build the warehouse: [project/run_all.sh](chapters/chapter-04-data-modeling/project/run_all.sh) | ⬜ todo |  |  |

## Ch 5: Big Data Evolution, Hadoop & Hive

> Open: [chapters/chapter-05-big-data-hadoop-hive/](chapters/chapter-05-big-data-hadoop-hive/README.md) · Labs need: Python and bash for `run_local.sh`; Docker only for the real Hive run

| # | Item | Status | Date done | Notes |
|---|---|---|---|---|
| 5.01 | [What Is Big Data?](chapters/chapter-05-big-data-hadoop-hive/01-what-is-big-data.md) | ⬜ todo |  |  |
| 5.02 | [Scaling Up vs Scaling Out](chapters/chapter-05-big-data-hadoop-hive/02-scaling-up-vs-out.md) | ⬜ todo |  |  |
| 5.03 | [Distributed Computing and the CAP Theorem ⭐](chapters/chapter-05-big-data-hadoop-hive/03-distributed-computing-and-cap.md) | ⬜ todo |  |  |
| 5.04 | [From RDBMS to Lakehouse: A Short History](chapters/chapter-05-big-data-hadoop-hive/04-history-rdbms-to-lakehouse.md) | ⬜ todo |  |  |
| 5.05 | [HDFS, the Hadoop Distributed File System ⭐](chapters/chapter-05-big-data-hadoop-hive/05-hdfs.md) | ⬜ todo |  |  |
| 5.06 | [MapReduce ⭐](chapters/chapter-05-big-data-hadoop-hive/06-mapreduce.md) | ⬜ todo |  |  |
| 5.07 | [YARN, the cluster's resource manager ⭐](chapters/chapter-05-big-data-hadoop-hive/07-yarn.md) | ⬜ todo |  |  |
| 5.08 | [Why Spark replaced MapReduce ⭐](chapters/chapter-05-big-data-hadoop-hive/08-why-spark-replaced-mapreduce.md) | ⬜ todo |  |  |
| 5.09 | [Hive architecture and the Metastore ⭐](chapters/chapter-05-big-data-hadoop-hive/09-hive-architecture-and-metastore.md) | ⬜ todo |  |  |
| 5.10 | [HiveQL basics ⭐](chapters/chapter-05-big-data-hadoop-hive/10-hiveql-basics.md) | ⬜ todo |  |  |
| 5.11 | [Managed vs external tables ⭐](chapters/chapter-05-big-data-hadoop-hive/11-managed-vs-external-tables.md) | ⬜ todo |  |  |
| 5.12 | [Partitioning and bucketing ⭐⭐](chapters/chapter-05-big-data-hadoop-hive/12-partitioning-and-bucketing.md) | ⬜ todo |  |  |
| 5.13 | [Hive file formats ⭐⭐](chapters/chapter-05-big-data-hadoop-hive/13-hive-file-formats.md) | ⬜ todo |  |  |
| 5.14 | [Mini project: a week of FoodRun orders, from CSV files to Hive tables ⭐⭐](chapters/chapter-05-big-data-hadoop-hive/14-mini-project-foodrun-orders.md) | ⬜ todo |  |  |
| 5.15 | [Practice Exercises](chapters/chapter-05-big-data-hadoop-hive/15-exercises.md) | ⬜ todo |  |  |
| 5.16 | [Solutions](chapters/chapter-05-big-data-hadoop-hive/16-solutions.md) | ⬜ todo |  |  |
| 5.17 | [Interview Questions: Big Data, Hadoop & Hive](chapters/chapter-05-big-data-hadoop-hive/17-interview-questions.md) | ⬜ todo |  |  |
| 5.18 | [2-Week Practice Plan & Completion Checklist](chapters/chapter-05-big-data-hadoop-hive/18-practice-plan-and-checklist.md) | ⬜ todo |  |  |
| 5.TEST | Run the MapReduce project: [project/run_local.sh](chapters/chapter-05-big-data-hadoop-hive/project/run_local.sh) | ⬜ todo |  |  |
| 5.HIVE | Optional, needs Docker: run the HiveQL on real Hive: [project/run_hive_docker.sh](chapters/chapter-05-big-data-hadoop-hive/project/run_hive_docker.sh) | ⬜ todo |  |  |

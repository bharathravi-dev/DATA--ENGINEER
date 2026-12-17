# Data Engineering Roadmap: Chapter-wise Learning Plan

> Goal: Get job-ready as a Data Engineer and compete with candidates who have years of experience.
> The plan combines the instructor's 3 phases with the extra topics that interviews test.
>
> **Legend:** 🎓 = covered in the course · ➕ = extra, study on your own · ⭐ = high interview priority · 📝 = detailed notes already written in [`chapters/`](chapters/)
>
> **Levels:** 🟢 Beginner · 🔵 Intermediate (job-ready) · 🟣 Advanced (mid / senior) · 🟠 Architect

---

## Table of Contents

- [Start Here: Can I Start?](#start-here-can-i-start)
- [The Level Ladder: Beginner → Architect](#the-level-ladder-beginner--architect)
- [Course Syllabus Coverage Map](#course-syllabus-coverage-map)
- [Part A: Foundations (start now, alongside Phase 1)](#part-a-foundations-start-now-alongside-phase-1)
  - [Chapter 0: Prerequisites & Software Setup](#chapter-0-prerequisites--software-setup-)
  - [Chapter 1: SQL ⭐](#chapter-1-sql-)
  - [Chapter 2: Python for Data Engineering ⭐](#chapter-2-python-for-data-engineering-)
  - [Chapter 3: Linux, Shell & Git](#chapter-3-linux-shell--git)
  - [Chapter 4: Data Modeling & Warehousing Concepts ⭐](#chapter-4-data-modeling--warehousing-concepts-)
- [Part B: Phase 1, Big Data & Databricks](#part-b-phase-1-big-data--databricks)
  - [Chapter 5: Big Data Evolution, Hadoop & Hive](#chapter-5-big-data-evolution-hadoop--hive)
  - [Chapter 6: Databricks Platform](#chapter-6-databricks-platform)
  - [Chapter 7: Lakehouse, Delta Lake & File Formats ⭐](#chapter-7-lakehouse-delta-lake--file-formats-)
  - [Project 1](#project-1)
- [Part C: Phase 2, Apache Spark (PySpark)](#part-c-phase-2-apache-spark-pyspark)
  - [Chapter 8: Spark Architecture & Core](#chapter-8-spark-architecture--core)
  - [Chapter 9: Spark DataFrames & Spark SQL](#chapter-9-spark-dataframes--spark-sql)
  - [Chapter 10: Semi-structured & Complex Data](#chapter-10-semi-structured--complex-data)
  - [Chapter 11: Spark Performance Tuning ⭐⭐](#chapter-11-spark-performance-tuning-)
  - [Chapter 12: Spark on Cloud, APIs & Integrations](#chapter-12-spark-on-cloud-apis--integrations)
  - [Project 2](#project-2)
- [Part D: Resume & Job Readiness Checkpoint](#part-d-resume--job-readiness-checkpoint)
- [Part E: Phase 3, Advanced](#part-e-phase-3-advanced)
  - [Chapter 13: Kafka & Event Streaming](#chapter-13-kafka--event-streaming)
  - [Chapter 14: Spark Structured Streaming & CDC](#chapter-14-spark-structured-streaming--cdc)
  - [Chapter 15: NoSQL (Cassandra, optional)](#chapter-15-nosql-cassandra-optional)
  - [Chapter 16: Orchestration with Airflow ⭐](#chapter-16-orchestration-with-airflow-)
  - [Chapter 17: Modern Data Stack, dbt & Cloud Warehouses](#chapter-17-modern-data-stack-dbt--cloud-warehouses)
  - [Chapter 18: Cloud Platform, Pick ONE and Go Deep](#chapter-18-cloud-platform-pick-one-and-go-deep)
  - [Chapter 19: DevOps for Data (CI/CD, Docker, Terraform)](#chapter-19-devops-for-data-cicd-docker-terraform)
  - [Chapter 20: Data Quality, Governance & Observability](#chapter-20-data-quality-governance--observability)
  - [Chapter 21: AI for Data Engineers (LLM, RAG)](#chapter-21-ai-for-data-engineers-llm-rag)
- [Part F: Interview Preparation](#part-f-interview-preparation)
  - [Chapter 22: Data Engineering System Design ⭐](#chapter-22-data-engineering-system-design-)
  - [Chapter 23: Production Scenario Questions ⭐](#chapter-23-production-scenario-questions-)
  - [Chapter 24: DSA Basics & Behavioral Rounds](#chapter-24-dsa-basics--behavioral-rounds)
- [Part G: Path to Data Engineering Architect](#part-g-path-to-data-engineering-architect)
  - [Chapter 25: Architecture Patterns & Trade-offs](#chapter-25-architecture-patterns--trade-offs)
  - [Chapter 26: Non-functional Requirements](#chapter-26-non-functional-requirements)
  - [Chapter 27: Platform Engineering & Operating Model](#chapter-27-platform-engineering--operating-model)
  - [Chapter 28: Architect Skills Beyond Technology](#chapter-28-architect-skills-beyond-technology)
- [Part H: Gap-Fill Chapters (added after the 2026 course audit)](#part-h-gap-fill-chapters-added-after-the-2026-course-audit)
  - [Chapter 29: Interview Playbook](#chapter-29-interview-playbook)
  - [Chapter 30: BI, Reporting & Dashboards](#chapter-30-bi-reporting--dashboards)
  - [Chapter 31: End-to-end Capstone](#chapter-31-end-to-end-capstone)
  - [Chapter 32: Snowflake](#chapter-32-snowflake)
  - [Chapter 33: GCP Deep Dive](#chapter-33-gcp-deep-dive)
  - [Chapter 34: Azure & Fabric Deep Dive](#chapter-34-azure--fabric-deep-dive)
  - [Chapter 35: Flink & Managed Streaming](#chapter-35-flink--managed-streaming)
  - [Chapter 36: AI-Era Data Engineering](#chapter-36-ai-era-data-engineering)
  - [Chapter 37: Real-Cloud Labs](#chapter-37-real-cloud-labs)
  - [Chapter 38: Extra Skills](#chapter-38-extra-skills)
- [Certifications](#certifications)
- [Portfolio Project Ideas](#portfolio-project-ideas)
- [Parallel Study Timeline](#parallel-study-timeline)
- [Daily / Weekly Habits](#daily--weekly-habits)

---

# Start Here: Can I Start?

**Yes.** Start today with Chapter 0, then Chapters 1–4. They don't depend on any course class. Every chapter, 1 to 38, now has detailed notes with lessons, a mini project, exercises, solutions and interview questions. From Chapter 7 on, each chapter also has a `project/` folder of labs that were run locally on 2026-12-15, with their outputs saved in `project/results/`. Study Chapters 5 onward alongside the matching course classes.

| Chapter | What exists today (2026-12-15) | Start when |
|---|---|---|
| 0 Setup | Checklist in this file; big-picture lesson (Ch 1 lesson 00); setup lessons inside Ch 1, 2 and 3 | Week 1 |
| 1 SQL 📝 | 20 lessons (00–19), playground, exercises, solutions, database handbook | Now |
| 2 Python 📝 | 22 lessons, mini ETL project, exercises, solutions | Now |
| 3 Linux, Shell & Git 📝 | 21 lessons (Git in lesson 16), mini project | Now |
| 4 Data Modeling 📝 | 20 lessons, case studies, exercises, solutions | Now |
| 5 Hadoop & Hive 📝 | 13 lessons, MapReduce + Hive mini project, exercises, solutions, 50 interview questions | After Ch 4, before course Phase 1 |
| 6 Databricks 📝 | 16 lessons, FoodRun lakehouse mini project, exercises, solutions, 50 interview questions | Course Phase 1 |
| 7–12 Delta, Spark, cloud 📝 | Lessons, labs (local PySpark + Delta), mini projects, Project 1 guide (Ch 7), Project 2 guide and resume (Ch 12) | Course Phase 1–2 |
| 13–21 Streaming, orchestration, cloud, DevOps, quality, AI 📝 | Lessons and labs on real local Kafka, Cassandra, Airflow, dbt, cloud emulators, Docker, Terraform, pgvector | Course Phase 3 |
| 22–24 Interviews 📝 | System design mock with a checker, 12 production scenarios, 43 DSA problems, behavioral stories | Before interviews |
| 25–28 Architect 📝 | Labs for patterns, NFRs, platform engineering and architect skills; FoodRun design doc capstone | After you're working as a data engineer |
| 29 Interview Playbook 📝 | Interview loops at top companies, product-analytics SQL, take-homes, AI-assisted screens, offers; master index of every interview question in the course | Before interviews |
| 30 BI, Reporting & Dashboards 📝 | Gold marts, a semantic layer, dashboards, scheduled Excel/PDF/email/Slack reports, row-level security | After Ch 17 |
| 31 End-to-end Capstone 📝 | Postgres → Debezium → Kafka → Spark/Delta → dbt → Airflow → dashboard, with failure drills and write-audit-publish | After Ch 20 |
| 32 Snowflake 📝 | Warehouses and credits, loading, streams/tasks, dynamic tables, governance, cost, SnowPro map | With Ch 17 |
| 33 GCP Deep Dive 📝 | GCS, BigQuery in depth, Pub/Sub, Dataflow/Beam, Bigtable, Composer, Dataproc, Professional Data Engineer map | If you pick GCP in Ch 18 |
| 34 Azure & Fabric Deep Dive 📝 | ADLS, ADF, Event Hubs, Fabric lakehouse/warehouse/Real-Time Intelligence, Synapse migration, DP-700 map | If you pick Azure in Ch 18 |
| 35 Flink & Managed Streaming 📝 | Flink SQL and DataStream, state and checkpoints, CDC, Paimon, managed Flink and Kafka services | After Ch 14 |
| 36 AI-Era Data Engineering 📝 | LLM pipelines with caching/retries/DLQ, evals as a gate, AI SQL, text-to-SQL guard rails, MCP servers, AI gateway, AI code review | After Ch 21 |
| 37 Real-Cloud Labs 📝 | One pipeline on AWS, Azure + Fabric, GCP, Databricks Free Edition and Snowflake trial, with budgets, teardown and cost estimates | After Ch 18, with a budget set |
| 38 Extra Skills 📝 | Scala/Java Spark, Polars/DuckDB/Arrow, choosing the engine, PCI/HIPAA/SOX/RBI/DPDP, Dagster/Prefect/SQLMesh, Excel/fixed-width/SFTP ingestion | Any time after Ch 12 |

**Order of study:** Ch 0 → Ch 1 SQL (daily) + Ch 2 Python → Ch 3 → Ch 4 → Ch 5 (already written, so it can be read before the course gets to it). Then follow the course: Phase 1 (Ch 5–7, where Ch 5 is now a review) → Phase 2 (Ch 8–12) → Resume (Part D) → Phase 3 (Ch 13–21) → Interviews (Part F) → Architect (Part G). Fit the gap-fill chapters (Part H, Ch 29–38) in where their "Start when" says.

---

# The Level Ladder: Beginner → Architect

You climb one level at a time. Don't skip ahead: every level uses what the one before it taught.

| Level | You can… | Chapters | Proof you've reached it |
|---|---|---|---|
| 🟢 **Beginner** | Write SQL queries, write small Python scripts, use the terminal, explain tables, keys and star schemas | 0–4, 5 | Ch 1–5 exercises done without the solutions. Daily tracker: [BEGINNER_PROGRESS_TRACKER.md](BEGINNER_PROGRESS_TRACKER.md) |
| 🔵 **Intermediate** (job-ready junior) | Build a batch pipeline end to end on Databricks and Spark: ingest → Bronze / Silver / Gold → scheduled job | 6–12, Project 1 & 2, Part D | Both course projects on GitHub with READMEs; Databricks Associate cert. Daily tracker: [INTERMEDIATE_PROGRESS_TRACKER.md](INTERMEDIATE_PROGRESS_TRACKER.md) |
| 🟣 **Advanced** (mid / senior) | Add streaming, orchestration, one cloud in depth, CI/CD, data quality and tuning; answer design and scenario interviews | 13–24 | A streaming or CDC portfolio project; you can explain a tuning story with numbers. Daily tracker: [ADVANCED_PROGRESS_TRACKER.md](ADVANCED_PROGRESS_TRACKER.md) |
| 🟠 **Architect** | Design a whole data platform across teams: choose technologies, justify trade-offs, plan for cost, security, reliability and governance | 25–28 | Written design docs and ADRs; designs reviewed by others. Daily tracker: [ARCHITECT_PROGRESS_TRACKER.md](ARCHITECT_PROGRESS_TRACKER.md) |

> **Being honest about the architect step:** the knowledge is all listed here, but architects are trusted because they've **run pipelines in production and fixed them at 2 a.m.** Treat Part G as a map you read lightly now and study properly once you're on the job.

---

# Course Syllabus Coverage Map

Every topic from your course's 3 phases, and where it lives in this roadmap. **Nothing from the course is missing.** The right-hand column is what this roadmap adds beyond the course.

### Phase 1: Important

| Course topic | Roadmap section | Added beyond the course ➕ |
|---|---|---|
| Pre-requisite sessions | [Ch 0](#chapter-0-prerequisites--software-setup-), Ch 1–4 | SQL, Python, Linux and modeling in full depth |
| Software overview | [0.2](#02-software-overview-install-and-test-each) | Safety habits (0.3) |
| Big Data Evolution (deep) | [5.1](#51-big-data-evolution-) | CAP theorem, scaling |
| Databricks: Intro | [6.1](#61-databricks-intro-) | Serverless, Git folders |
| Databricks: Ingestions | [6.2](#62-data-ingestion-) | `COPY INTO`, JDBC |
| Databricks: Volumes, Catalogs | [6.3](#63-unity-catalog-volumes--catalogs-) | Row filters, column masks, lineage |
| Cloud Integration (AWS, Azure, GCP) | [6.4](#64-cloud-integration-) | Secret scopes, managed identities |
| Auto Loader | [6.2](#62-data-ingestion-) | Schema evolution, rescued data |
| Delta | [7.2](#72-delta-lake-) | Liquid clustering, CDF, deletion vectors |
| Partitions | [7.3](#73-partitioning-) | Small-file problem |
| Hadoop | [5.2](#52-hadoop-) | Why Spark replaced MapReduce |
| Hive | [5.3](#53-hive-) | — |
| 1 Project | [Project 1](#project-1) | Medallion, SCD2, governance upgrades |
| — | — | Ch 7.1 file formats, 7.4 Iceberg / Hudi, 6.5 Workflows / DLT |

### Phase 2: Game Changer (PySpark + AI)

| Course topic | Roadmap section | Added beyond the course ➕ |
|---|---|---|
| Spark Theory | [8.1](#81-spark-theory-) | Catalyst, Tungsten |
| Spark Core RDD | [8.2](#82-spark-core--rdd-) | — |
| Spark DataFrame | [Ch 9](#chapter-9-spark-dataframes--spark-sql) | Spark SQL, bad records, UDF trade-offs |
| Spark semi-structured | [10.1](#101-semi-structured-data-) | — |
| Spark Complex Data | [10.2](#102-complex-data-types-) | Higher-order functions |
| Spark Databricks full execution | [6.1](#61-databricks-intro-), [6.5](#65-workflows--pipelines-), [12.1](#121-cloud-deployment-) | Asset Bundles |
| Spark Cloud Deployment | [12.1](#121-cloud-deployment-) | Cluster sizing and cost |
| Spark Cloud orchestration | [12.2](#122-cloud-orchestration-) | — |
| Spark API read | [12.3](#123-api-reading-) | Incremental API loads |
| Spark Integrations | [12.4](#124-integrations-) | Parallel JDBC reads |
| 1 Project | [Project 2](#project-2) | Tests, CI/CD, tuning numbers |
| — | — | **Ch 11 Spark Performance Tuning** (biggest gap in the course) |

### Resume

| Course topic | Roadmap section |
|---|---|
| Resume | [Part D](#part-d-resume--job-readiness-checkpoint) |

### Phase 3: Advanced

| Course topic | Roadmap section | Added beyond the course ➕ |
|---|---|---|
| Kafka | [Ch 13](#chapter-13-kafka--event-streaming) | Exactly-once, Schema Registry, Connect |
| Spark Streaming | [14.1](#141-structured-streaming-) | CDC with Debezium (14.2) |
| Cassandra (optional) | [Ch 15](#chapter-15-nosql-cassandra-optional) | MongoDB, Redis (also in the Ch 1 database handbook) |
| Airflow | [Ch 16](#chapter-16-orchestration-with-airflow-) | TaskFlow, backfills, dynamic mapping |
| GIT | [3.2](#32-git--phase-3-but-start-early) and Ch 3 lesson 16 📝 | Branching strategies |
| AI / LLM / RAG | [Ch 21](#chapter-21-ai-for-data-engineers-llm-rag) | Vector DBs (Ch 1 handbook has pgvector, Qdrant) |
| AWS: S3, EMR, EC2, Kinesis, Bedrock | [18.2](#182-aws-track-) | IAM, Glue, Athena, Lambda, Redshift |
| Azure: Blob / ADLS, Databricks, Data Factory, AI Foundry | [18.3](#183-azure-track-) | Key Vault, Synapse / Fabric, Event Hubs |
| GCP: GCS, Dataproc, Composer, Cloud SQL, Vertex AI | [18.4](#184-gcp-track-) | BigQuery, Pub/Sub, Dataflow |
| — | — | Ch 17 dbt / Snowflake, Ch 19 DevOps, Ch 20 Quality & Governance |

### Beyond the course entirely

Part F interview prep (Ch 22–24) and Part G architect track (Ch 25–28).

---

# Part A: Foundations (start now, alongside Phase 1)

These are **not in the course roadmap**, but almost every interview tests them.

## Chapter 0: Prerequisites & Software Setup 🎓

🟢 **Level:** Beginner. This matches the course's *Pre-requisite sessions* and *Software overview*. Do it once, in week 1.

### 0.1 The big picture (pre-requisite)
> 📝 Lesson: [chapters/chapter-01-sql/00-big-picture.md](chapters/chapter-01-sql/00-big-picture.md) covers all five items below.

- [ ] What a client, server, database, file and network are
- [ ] What "the cloud" means: renting someone else's computers by the hour
- [ ] Data engineer vs data analyst vs data scientist vs ML engineer: who does what
- [ ] The data lifecycle: source → ingest → store → transform → serve → monitor
- [ ] Batch (every hour / day) vs streaming (every second), in one sentence each

### 0.2 Software overview: install and test each
| Tool | Why you need it | Check it works | Lesson |
|---|---|---|---|
| Terminal (macOS Terminal, or WSL on Windows) | Run every other tool | `echo hello` | [Ch 3 lesson 1](chapters/chapter-03-linux-shell/01-why-linux-and-setup.md) |
| Python 3 + `venv` | Ch 2, PySpark | `python3 --version` | [Ch 2 lesson 1](chapters/chapter-02-python/01-why-python-and-setup.md) |
| VS Code (Python and Jupyter extensions) | Writing code and notes | Open this folder | — |
| Git + a GitHub account | Saving and sharing your work | `git --version` | [Ch 3 lesson 16](chapters/chapter-03-linux-shell/16-git-advanced.md) |
| SQLite (built in) and PostgreSQL | Ch 1 practice | `sqlite3 --version` | [Ch 1 lesson 2](chapters/chapter-01-sql/02-setup-and-sample-data.md) |
| Docker Desktop | Run Postgres, Kafka and Airflow locally later | `docker run hello-world` | Ch 19 |
| Java runtime (JDK) | Only needed to run PySpark on your own laptop | `java -version` | Ch 8 |
| Databricks account | Phase 1 and 2 practice | Create a notebook, run `print(1)` | Ch 6. ⚠️ VERIFY: check databricks.com for the current free or trial option before signing up |
| AWS, Azure and GCP accounts | Phase 3 | Log in to each console | Ch 18. Check each provider's current free-tier page |

### 0.3 Safety habits from day 1
- [ ] Set a **billing alert / budget** on every cloud account before creating anything
- [ ] **Terminate** clusters and stop VMs when you finish practising
- [ ] Never put passwords or keys in code or Git: use `.env` files + `.gitignore`
- [ ] Keep one folder per chapter and commit your notes weekly

---

## Chapter 1: SQL ⭐

> 📝 Detailed notes: [chapters/chapter-01-sql/README.md](chapters/chapter-01-sql/README.md)

**Why:** It's the most important filter in data engineering interviews.

### 1.1 Basics
- [ ] SELECT, WHERE, ORDER BY, LIMIT, DISTINCT
- [ ] Aggregates: COUNT, SUM, AVG, MIN, MAX
- [ ] GROUP BY vs HAVING
- [ ] NULL handling: `IS NULL`, `COALESCE`, `NULLIF`
- [ ] CASE WHEN expressions
- [ ] String and date functions

### 1.2 Joins
- [ ] INNER, LEFT, RIGHT, FULL OUTER, CROSS, SELF join
- [ ] Anti-join and semi-join (`NOT EXISTS`, `LEFT JOIN ... IS NULL`)
- [ ] Join on multiple keys, and the duplicate-row trap

### 1.3 Advanced SQL ⭐
- [ ] Subqueries (scalar, correlated)
- [ ] CTEs (`WITH`), including recursive CTEs
- [ ] **Window functions:** `ROW_NUMBER`, `RANK`, `DENSE_RANK`, `NTILE`
- [ ] `LAG`, `LEAD`, `FIRST_VALUE`, `LAST_VALUE`
- [ ] Running totals and moving averages (`ROWS BETWEEN ...`)
- [ ] `PARTITION BY` vs `GROUP BY`
- [ ] UNION vs UNION ALL, INTERSECT, EXCEPT
- [ ] PIVOT / UNPIVOT
- [ ] `MERGE` (upsert)

### 1.4 Classic interview problems
- [ ] Nth highest salary
- [ ] Remove duplicates, keeping the latest record
- [ ] Consecutive days / gaps and islands
- [ ] Top N per group
- [ ] Month-over-month growth
- [ ] Customers who bought X but not Y
- [ ] Sessionization

### 1.5 Performance
- [ ] Indexes (clustered vs non-clustered)
- [ ] Reading an `EXPLAIN` plan
- [ ] Why `SELECT *` is bad, and sargable queries
- [ ] Partition pruning

**Practice:** LeetCode SQL 50 → DataLemur → StrataScratch (target: 100+ problems)

---

## Chapter 2: Python for Data Engineering ⭐

> 📝 Detailed notes: [chapters/chapter-02-python/README.md](chapters/chapter-02-python/README.md)

### 2.1 Core Python
- [ ] Data types, lists, tuples, sets, dicts
- [ ] List, dict and set comprehensions
- [ ] Functions, `*args`, `**kwargs`, lambda
- [ ] `map`, `filter`, `zip`, `enumerate`, `sorted` with key
- [ ] String manipulation and f-strings
- [ ] Exception handling (`try/except/finally`, custom exceptions)

### 2.2 Intermediate
- [ ] OOP: classes, inheritance, `__init__`, dunder methods
- [ ] Modules and packages, `if __name__ == "__main__"`
- [ ] Iterators, generators, `yield` (for memory-efficient processing)
- [ ] Decorators and context managers (`with`)
- [ ] Type hints

### 2.3 Data engineering usage
- [ ] File handling: CSV, JSON, Parquet
- [ ] `requests`: calling REST APIs, pagination, retries
- [ ] `logging` module (not `print`)
- [ ] Config files and environment variables (`.env`, YAML)
- [ ] `datetime` and timezones
- [ ] Pandas basics (read, filter, groupby, merge)
- [ ] Database connections (`sqlalchemy`, `psycopg2`)
- [ ] Virtual environments (`venv`), `pip`, `requirements.txt`

### 2.4 Code quality
- [ ] Unit testing with **pytest**
- [ ] Linting and formatting (`ruff`, `black`)
- [ ] Writing reusable, modular pipeline code

---

## Chapter 3: Linux, Shell & Git

> 📝 Detailed notes: [chapters/chapter-03-linux-shell/README.md](chapters/chapter-03-linux-shell/README.md)

### 3.1 Linux
- [ ] File system navigation: `ls`, `cd`, `pwd`, `find`
- [ ] File operations: `cp`, `mv`, `rm`, `mkdir`, `chmod`, `chown`
- [ ] Viewing files: `cat`, `head`, `tail -f`, `less`, `wc`
- [ ] Text processing: `grep`, `awk`, `sed`, `cut`, `sort`, `uniq`
- [ ] Processes: `ps`, `top`, `kill`, `nohup`
- [ ] `ssh`, `scp`, environment variables
- [ ] `cron` scheduling
- [ ] Writing basic bash scripts

### 3.2 Git 🎓 (Phase 3, but start early)
- [ ] `init`, `clone`, `add`, `commit`, `push`, `pull`
- [ ] Branching, merging, resolving merge conflicts
- [ ] `rebase` vs `merge`
- [ ] Pull requests and code review workflow
- [ ] `.gitignore` (never commit secrets)
- [ ] Branching strategies (GitFlow, trunk-based)

---

## Chapter 4: Data Modeling & Warehousing Concepts ⭐

> 📝 Detailed notes: [chapters/chapter-04-data-modeling/README.md](chapters/chapter-04-data-modeling/README.md)

**Why:** This is what separates senior engineers from juniors in interviews.

### 4.1 Fundamentals
- [ ] OLTP vs OLAP
- [ ] Normalization (1NF, 2NF, 3NF) vs denormalization
- [ ] Data warehouse vs data lake vs data lakehouse vs data mart
- [ ] ETL vs ELT

### 4.2 Dimensional modeling (Kimball)
- [ ] Fact tables vs dimension tables
- [ ] Star schema vs snowflake schema
- [ ] Grain of a fact table
- [ ] Fact types: transactional, periodic snapshot, accumulating snapshot
- [ ] Surrogate keys vs natural keys
- [ ] Conformed dimensions, junk dimensions, degenerate dimensions
- [ ] Factless fact tables

### 4.3 Slowly Changing Dimensions ⭐
- [ ] SCD Type 0, 1, 2, 3, 4, 6
- [ ] Implementing SCD Type 2 with `MERGE` (start_date, end_date, is_current)

### 4.4 Other approaches
- [ ] Inmon vs Kimball
- [ ] Data Vault 2.0 (hubs, links, satellites), overview only
- [ ] One Big Table (OBT)

**Practice:** Design a schema for e-commerce, ride-sharing and banking use cases.

---

# Part B: Phase 1, Big Data & Databricks

## Chapter 5: Big Data Evolution, Hadoop & Hive

> 📝 Detailed notes: [chapters/chapter-05-big-data-hadoop-hive/README.md](chapters/chapter-05-big-data-hadoop-hive/README.md)

### 5.1 Big data evolution 🎓
- [ ] The 5 Vs of big data
- [ ] Vertical vs horizontal scaling
- [ ] History: RDBMS → Hadoop → Spark → Cloud → Lakehouse
- [ ] Distributed computing basics, CAP theorem

### 5.2 Hadoop 🎓
- [ ] HDFS architecture: NameNode, DataNode, blocks, replication
- [ ] MapReduce: map, shuffle, reduce
- [ ] YARN: ResourceManager, NodeManager
- [ ] Why Spark replaced MapReduce

### 5.3 Hive 🎓
- [ ] Hive architecture and metastore
- [ ] Managed vs external tables
- [ ] Partitioning vs bucketing
- [ ] File formats in Hive
- [ ] HiveQL

---

## Chapter 6: Databricks Platform

> 📝 Detailed notes: [chapters/chapter-06-databricks-platform/README.md](chapters/chapter-06-databricks-platform/README.md)

### 6.1 Databricks intro 🎓
- [ ] Workspace, notebooks, clusters (all-purpose vs job clusters)
- [ ] Cluster configuration: driver, workers, autoscaling, spot instances
- [ ] Serverless compute
- [ ] DBFS and `dbutils`
- [ ] Repos / Git folders

### 6.2 Data ingestion 🎓
- [ ] Reading CSV, JSON, Parquet from storage
- [ ] `COPY INTO`
- [ ] **Auto Loader** 🎓 (`cloudFiles`, schema inference, schema evolution, rescued data)
- [ ] Ingesting from JDBC sources

### 6.3 Unity Catalog, volumes & catalogs 🎓
- [ ] Metastore → Catalog → Schema → Table / View / Volume
- [ ] Managed vs external tables and volumes
- [ ] Storage credentials and external locations
- [ ] Permissions (GRANT / REVOKE), row filters, column masks ➕
- [ ] Data lineage ➕

### 6.4 Cloud integration 🎓
- [ ] Connecting Databricks to AWS S3, Azure ADLS Gen2 and GCP GCS
- [ ] Service principals, IAM roles, managed identities
- [ ] Secret scopes (Key Vault / Secrets Manager)

### 6.5 Workflows & pipelines ➕
- [ ] Databricks Jobs / Workflows (multi-task, dependencies, retries)
- [ ] **Delta Live Tables / Lakeflow Declarative Pipelines** (expectations)
- [ ] Databricks Asset Bundles (CI/CD)
- [ ] Databricks SQL warehouses and dashboards

---

## Chapter 7: Lakehouse, Delta Lake & File Formats ⭐

> 📝 Detailed notes: [chapters/chapter-07-lakehouse-delta-lake/README.md](chapters/chapter-07-lakehouse-delta-lake/README.md)

### 7.1 File formats ➕
- [ ] Row vs columnar storage
- [ ] CSV, JSON, **Parquet**, Avro, ORC: when to use each
- [ ] Compression: Snappy, GZIP, ZSTD

### 7.2 Delta Lake 🎓
- [ ] Transaction log (`_delta_log`), ACID guarantees
- [ ] Time travel (`VERSION AS OF`, `TIMESTAMP AS OF`)
- [ ] `MERGE`, `UPDATE`, `DELETE`
- [ ] Schema enforcement vs schema evolution
- [ ] `OPTIMIZE`, `ZORDER`, `VACUUM`
- [ ] **Liquid clustering** ➕
- [ ] Change Data Feed (CDF) ➕
- [ ] Deletion vectors ➕

### 7.3 Partitioning 🎓
- [ ] When to partition, and over-partitioning problems
- [ ] Partition pruning
- [ ] Small-file problem and compaction

### 7.4 Lakehouse architecture ➕
- [ ] **Medallion architecture:** Bronze → Silver → Gold
- [ ] Open table formats compared: **Delta vs Iceberg vs Hudi**
- [ ] Apache Iceberg basics (growing fast in the industry)

## Project 1
🎓 Course project. Make it stand out by adding:
- [ ] Medallion architecture with Auto Loader ingestion
- [ ] SCD Type 2 dimension
- [ ] Unity Catalog governance
- [ ] Scheduled Databricks Workflow
- [ ] README with an architecture diagram on GitHub

---

# Part C: Phase 2, Apache Spark (PySpark)

## Chapter 8: Spark Architecture & Core

> 📝 Detailed notes: [chapters/chapter-08-spark-architecture-core/README.md](chapters/chapter-08-spark-architecture-core/README.md)

### 8.1 Spark theory 🎓
- [ ] Spark architecture: driver, executors, cluster manager
- [ ] SparkSession vs SparkContext
- [ ] Jobs → stages → tasks
- [ ] DAG and lazy evaluation
- [ ] Transformations vs actions
- [ ] **Narrow vs wide transformations** (shuffle) ⭐
- [ ] Catalyst optimizer and Tungsten engine
- [ ] Deployment modes: client vs cluster

### 8.2 Spark Core / RDD 🎓
- [ ] Creating RDDs, partitions
- [ ] `map`, `flatMap`, `filter`, `reduceByKey`, `groupByKey`
- [ ] `reduceByKey` vs `groupByKey` (classic interview question)
- [ ] Broadcast variables and accumulators
- [ ] Why DataFrames are preferred over RDDs

---

## Chapter 9: Spark DataFrames & Spark SQL

> 📝 Detailed notes: [chapters/chapter-09-spark-dataframes-sql/README.md](chapters/chapter-09-spark-dataframes-sql/README.md)

### 9.1 DataFrame basics 🎓
- [ ] Creating DataFrames, defining schemas (`StructType`)
- [ ] `select`, `withColumn`, `filter`, `drop`, `alias`
- [ ] `groupBy`, `agg`, `orderBy`
- [ ] Joins (all types) and join strategies
- [ ] `union`, `unionByName`
- [ ] Handling nulls: `fillna`, `dropna`, `coalesce`
- [ ] Date and time functions
- [ ] **Window functions** in PySpark ⭐
- [ ] Deduplication (`dropDuplicates`, window + `row_number`)

### 9.2 Spark SQL
- [ ] Temp views vs global temp views
- [ ] Mixing SQL and the DataFrame API

### 9.3 Read / write
- [ ] Reader / writer options, save modes (append, overwrite, errorIfExists, ignore)
- [ ] `partitionBy`, `bucketBy`
- [ ] Dynamic partition overwrite
- [ ] Reading bad records (`PERMISSIVE`, `DROPMALFORMED`, `FAILFAST`, `badRecordsPath`)

### 9.4 UDFs
- [ ] Python UDFs vs Pandas UDFs vs built-in functions
- [ ] Why to avoid UDFs (performance)

---

## Chapter 10: Semi-structured & Complex Data

> 📝 Detailed notes: [chapters/chapter-10-semi-structured-complex-data/README.md](chapters/chapter-10-semi-structured-complex-data/README.md)

### 10.1 Semi-structured data 🎓
- [ ] Reading nested JSON, multiline JSON
- [ ] XML parsing
- [ ] Schema inference vs explicit schema

### 10.2 Complex data types 🎓
- [ ] `StructType`, `ArrayType`, `MapType`
- [ ] `explode`, `explode_outer`, `posexplode`
- [ ] Flattening deeply nested JSON (write a generic flatten function)
- [ ] `from_json`, `to_json`, `get_json_object`
- [ ] Higher-order functions: `transform`, `filter`, `aggregate`
- [ ] `collect_list`, `collect_set`

---

## Chapter 11: Spark Performance Tuning ⭐⭐

> 📝 Detailed notes: [chapters/chapter-11-spark-performance-tuning/README.md](chapters/chapter-11-spark-performance-tuning/README.md)

**Why:** This is where experienced candidates win. It's mostly not in the course roadmap, so study it on your own.

### 11.1 Reading the Spark UI ➕
- [ ] Jobs, Stages, Tasks, Storage, Executors and SQL tabs
- [ ] Spotting skew, spill and shuffle size
- [ ] Reading physical plans (`explain()`)

### 11.2 Partitioning
- [ ] `repartition` vs `coalesce`
- [ ] `spark.sql.shuffle.partitions`
- [ ] Choosing partition sizes (~128 MB)

### 11.3 Joins
- [ ] Broadcast hash join vs sort-merge join vs shuffle hash join
- [ ] Broadcast threshold
- [ ] Join hints

### 11.4 Data skew
- [ ] Detecting skew
- [ ] **Salting** technique
- [ ] AQE skew join handling

### 11.5 Adaptive Query Execution (AQE)
- [ ] Coalescing shuffle partitions
- [ ] Switching join strategies at runtime
- [ ] Skew join optimization

### 11.6 Memory & resources
- [ ] Executor memory, cores and overhead configuration
- [ ] Memory management (storage vs execution)
- [ ] `cache` vs `persist`, storage levels
- [ ] OOM errors: causes and fixes
- [ ] Spill to disk

### 11.7 Other optimizations
- [ ] Predicate pushdown and column pruning
- [ ] Avoiding `collect()`, `count()` misuse and Python UDFs
- [ ] Photon engine (Databricks)
- [ ] Dynamic partition pruning

**Interview prep:** Prepare a story like "A job took 2 hours. I found skew in the Spark UI, applied salting and a broadcast join, and the job dropped to 15 minutes."

---

## Chapter 12: Spark on Cloud, APIs & Integrations

> 📝 Detailed notes: [chapters/chapter-12-spark-cloud-apis-integrations/README.md](chapters/chapter-12-spark-cloud-apis-integrations/README.md)

### 12.1 Cloud deployment 🎓
- [ ] Spark on Databricks, AWS EMR, GCP Dataproc, Azure Synapse / HDInsight
- [ ] Cluster sizing and cost
- [ ] spark-submit and its parameters

### 12.2 Cloud orchestration 🎓
- [ ] Databricks Workflows
- [ ] Azure Data Factory triggering Databricks
- [ ] AWS Step Functions / Glue
- [ ] GCP Composer (Airflow)

### 12.3 API reading 🎓
- [ ] Reading REST APIs in Spark: pagination, auth (tokens), rate limits
- [ ] Converting API JSON into DataFrames
- [ ] Incremental API loads (watermark / last-updated column)

### 12.4 Integrations 🎓
- [ ] JDBC (Postgres, MySQL, SQL Server), parallel reads with `partitionColumn`
- [ ] Spark with Snowflake, Kafka, Cassandra, MongoDB
- [ ] Writing to cloud storage and warehouses

## Project 2
🎓 Course project. Make it production-grade by adding:
- [ ] Incremental loads (not full refresh)
- [ ] Handling of late and bad data
- [ ] Performance tuning, with before/after numbers documented
- [ ] Unit tests (pytest + chispa)
- [ ] CI/CD pipeline

---

# Part D: Resume & Job Readiness Checkpoint

🎓 The instructor covers the resume between Phase 2 and Phase 3.

- [ ] Use this format for each point: **action + technology + measurable result**
  - e.g. *"Built incremental Auto Loader pipeline ingesting 20M records/day into Delta Lake; reduced runtime 65% using broadcast joins and liquid clustering"*
- [ ] Present prior IT experience honestly, framed around data work. Background verification is standard.
- [ ] GitHub profile: pinned projects, READMEs, architecture diagrams
- [ ] LinkedIn: headline, skills, project posts
- [ ] At least one certification before applying (see [Certifications](#certifications))
- [ ] A one-page resume with a skills section that matches the job description's keywords

---

# Part E: Phase 3, Advanced

## Chapter 13: Kafka & Event Streaming

> 📝 Detailed notes: [chapters/chapter-13-kafka-event-streaming/README.md](chapters/chapter-13-kafka-event-streaming/README.md)

### 13.1 Kafka fundamentals 🎓
- [ ] Batch vs streaming, pub/sub model
- [ ] Brokers, topics, partitions, offsets
- [ ] Producers and consumers, consumer groups
- [ ] Replication, leader/follower, ISR
- [ ] Retention, log compaction

### 13.2 Kafka deep dive ➕
- [ ] Delivery semantics: at-most-once, at-least-once, **exactly-once**
- [ ] Idempotent producer, `acks`
- [ ] Partition key and ordering guarantees
- [ ] Schema Registry (Avro / Protobuf)
- [ ] Kafka Connect (source and sink connectors)
- [ ] KRaft (ZooKeeper removal)
- [ ] Managed alternatives: AWS Kinesis / MSK, Azure Event Hubs, GCP Pub/Sub

---

## Chapter 14: Spark Structured Streaming & CDC

> 📝 Detailed notes: [chapters/chapter-14-structured-streaming-cdc/README.md](chapters/chapter-14-structured-streaming-cdc/README.md)

### 14.1 Structured Streaming 🎓
- [ ] Micro-batch model, `readStream` / `writeStream`
- [ ] Sources (Kafka, files, Auto Loader) and sinks (Delta, Kafka)
- [ ] Output modes: append, update, complete
- [ ] Triggers: processingTime, availableNow, once
- [ ] **Checkpointing** and fault tolerance
- [ ] **Watermarking** and late data ⭐
- [ ] Windowed aggregations (tumbling, sliding, session)
- [ ] Stream-static and stream-stream joins
- [ ] `foreachBatch` (MERGE into Delta)

### 14.2 Change Data Capture ➕
- [ ] What CDC is: log-based vs query-based
- [ ] Debezium + Kafka
- [ ] Applying CDC to Delta (`MERGE`, `APPLY CHANGES` in DLT)

---

## Chapter 15: NoSQL (Cassandra, optional)

> 📝 Detailed notes: [chapters/chapter-15-nosql-cassandra/README.md](chapters/chapter-15-nosql-cassandra/README.md)

🎓 (optional)
- [ ] SQL vs NoSQL; types: key-value, document, column-family, graph
- [ ] Cassandra architecture: ring, partition key, clustering key
- [ ] Query-first data modeling
- [ ] Consistency levels
- [ ] ➕ MongoDB and Redis basics (common in job descriptions)

---

## Chapter 16: Orchestration with Airflow ⭐

> 📝 Detailed notes: [chapters/chapter-16-airflow-orchestration/README.md](chapters/chapter-16-airflow-orchestration/README.md)

### 16.1 Airflow basics 🎓
- [ ] Architecture: scheduler, webserver, executor, metadata DB, workers
- [ ] DAGs, tasks, operators
- [ ] Task dependencies (`>>`, `<<`)
- [ ] Scheduling, `start_date`, `catchup`, cron expressions

### 16.2 Airflow advanced ➕
- [ ] XComs, Variables, Connections
- [ ] Sensors (and deferrable operators)
- [ ] TaskFlow API (`@task`, `@dag`)
- [ ] Dynamic task mapping
- [ ] Retries, SLAs, alerting (email / Slack)
- [ ] **Backfills** and idempotent tasks ⭐
- [ ] Executors: Local, Celery, Kubernetes
- [ ] Datasets / asset-based scheduling
- [ ] Triggering Databricks, EMR, Glue and dbt from Airflow
- [ ] Managed Airflow: AWS MWAA, GCP Composer, Astronomer

---

## Chapter 17: Modern Data Stack, dbt & Cloud Warehouses

> 📝 Detailed notes: [chapters/chapter-17-dbt-cloud-warehouses/README.md](chapters/chapter-17-dbt-cloud-warehouses/README.md)

➕ Not in the course, but very common in job descriptions.

### 17.1 Cloud data warehouses
- [ ] **Snowflake:** architecture (storage / compute / services), virtual warehouses, micro-partitions, clustering, Time Travel, zero-copy cloning, Streams & Tasks, Snowpipe
- [ ] **BigQuery:** slots, partitioning and clustering, cost model
- [ ] **Redshift / Synapse / Microsoft Fabric:** overview

### 17.2 dbt (data build tool)
- [ ] Models, sources, `ref()`
- [ ] Materializations: view, table, incremental, ephemeral
- [ ] Tests (generic + custom), documentation
- [ ] Snapshots (SCD2)
- [ ] Jinja and macros
- [ ] dbt with Databricks / Snowflake

### 17.3 Ingestion tools (awareness)
- [ ] Fivetran, Airbyte
- [ ] AWS Glue, Azure Data Factory

---

## Chapter 18: Cloud Platform, Pick ONE and Go Deep

> 📝 Detailed notes: [chapters/chapter-18-cloud-platforms/README.md](chapters/chapter-18-cloud-platforms/README.md)

🎓 The course covers all 3. **Go deep on one** (Azure + Databricks has the most openings in India, with AWS second). Learn just the service mapping for the others.

### 18.1 Service mapping (memorize)

| Purpose | AWS | Azure | GCP |
|---|---|---|---|
| Object storage | S3 | Blob / ADLS Gen2 | GCS |
| Managed Spark | EMR / Glue | Databricks / Synapse | Dataproc |
| Orchestration | MWAA / Step Functions | Data Factory | Composer |
| Streaming | Kinesis / MSK | Event Hubs | Pub/Sub |
| Warehouse | Redshift | Synapse / Fabric | BigQuery |
| Relational DB | RDS | Azure SQL | Cloud SQL |
| Compute | EC2 | Virtual Machines | Compute Engine |
| Serverless functions | Lambda | Functions | Cloud Functions |
| Secrets | Secrets Manager | Key Vault | Secret Manager |
| IAM | IAM | Entra ID / RBAC | IAM |
| Monitoring | CloudWatch | Monitor | Cloud Monitoring |
| AI / LLM | Bedrock | AI Foundry | Vertex AI |

### 18.2 AWS track 🎓
- [ ] S3 (storage classes, lifecycle, partitioned layout)
- [ ] IAM roles and policies
- [ ] EC2 basics
- [ ] EMR (cluster, serverless)
- [ ] Glue (Data Catalog, crawlers, Glue jobs)
- [ ] Athena
- [ ] Kinesis
- [ ] Lambda (event-driven triggers)
- [ ] Redshift
- [ ] Bedrock AI

### 18.3 Azure track 🎓
- [ ] Blob Storage / ADLS Gen2 (hierarchical namespace)
- [ ] Azure Databricks
- [ ] Azure Data Factory (pipelines, linked services, datasets, triggers, parameterization, integration runtime)
- [ ] Key Vault, managed identities
- [ ] Synapse / Microsoft Fabric
- [ ] Event Hubs
- [ ] AI Foundry

### 18.4 GCP track 🎓
- [ ] GCS
- [ ] Dataproc
- [ ] Composer
- [ ] Cloud SQL
- [ ] BigQuery ➕
- [ ] Pub/Sub, Dataflow ➕
- [ ] Vertex AI

### 18.5 Cloud concepts common to all
- [ ] Networking basics: VPC / VNet, private endpoints
- [ ] IAM / RBAC, principle of least privilege
- [ ] **Cost optimization:** spot instances, autoscaling, storage tiers, auto-termination

---

## Chapter 19: DevOps for Data (CI/CD, Docker, Terraform)

> 📝 Detailed notes: [chapters/chapter-19-devops-for-data/README.md](chapters/chapter-19-devops-for-data/README.md)

➕ Not in the course.

- [ ] **Docker:** images, containers, Dockerfile, docker-compose (run Kafka and Airflow locally)
- [ ] **Kubernetes:** pods, deployments, services (awareness level)
- [ ] **CI/CD:** GitHub Actions / Azure DevOps (lint → test → deploy)
- [ ] Databricks Asset Bundles for deploying jobs
- [ ] **Terraform:** providers, resources, state, modules (create a storage account / S3 bucket and a Databricks workspace)
- [ ] Environment strategy: dev → test → prod

---

## Chapter 20: Data Quality, Governance & Observability

> 📝 Detailed notes: [chapters/chapter-20-data-quality-governance-observability/README.md](chapters/chapter-20-data-quality-governance-observability/README.md)

➕ Not in the course; it comes up in senior-level conversations.

### 20.1 Data quality
- [ ] Dimensions: completeness, accuracy, consistency, timeliness, uniqueness
- [ ] Great Expectations / Soda
- [ ] dbt tests, DLT expectations
- [ ] Quarantine pattern for bad records

### 20.2 Governance & security
- [ ] Unity Catalog / Purview / Glue Data Catalog
- [ ] Data lineage
- [ ] PII handling: masking, hashing, encryption
- [ ] GDPR / DPDP basics (right to be forgotten in a lakehouse)
- [ ] Encryption at rest and in transit

### 20.3 Observability
- [ ] Pipeline monitoring and alerting
- [ ] Logging best practices
- [ ] Data freshness and volume anomaly detection
- [ ] SLAs / SLOs for data

---

## Chapter 21: AI for Data Engineers (LLM, RAG)

> 📝 Detailed notes: [chapters/chapter-21-ai-for-data-engineers/README.md](chapters/chapter-21-ai-for-data-engineers/README.md)

🎓 Covered in Phase 3.

- [ ] LLM basics: tokens, prompts, embeddings
- [ ] **RAG architecture:** chunking → embeddings → vector DB → retrieval → generation
- [ ] Vector databases: Databricks Vector Search, Pinecone, pgvector, FAISS
- [ ] Data engineering for AI: preparing and cleaning unstructured data (PDFs, docs)
- [ ] Cloud AI services: Bedrock / AI Foundry / Vertex AI
- [ ] Using AI assistants for SQL and PySpark productivity
- [ ] ➕ Feature stores and MLOps awareness (MLflow)

---

# Part F: Interview Preparation

## Chapter 22: Data Engineering System Design ⭐

> 📝 Detailed notes: [chapters/chapter-22-system-design/README.md](chapters/chapter-22-system-design/README.md)

Practice designing these end to end (ingestion → storage → processing → serving → monitoring):
- [ ] Batch pipeline for 1 billion events per day
- [ ] Real-time clickstream analytics
- [ ] CDC from an OLTP database into a lakehouse
- [ ] Data warehouse for an e-commerce company
- [ ] Real-time fraud detection pipeline
- [ ] Migration from on-prem Hadoop to the cloud

**Points to cover every time:** volume, latency, schema evolution, failure handling, idempotency, cost, security, monitoring.

---

## Chapter 23: Production Scenario Questions ⭐

> 📝 Detailed notes: [chapters/chapter-23-production-scenarios/README.md](chapters/chapter-23-production-scenarios/README.md)

Prepare clear answers for:
- [ ] A pipeline failed halfway. How do you rerun it without duplicates? (idempotency)
- [ ] The source added, removed or renamed a column (schema evolution)
- [ ] Data arrived 2 days late (late data, watermarks, reprocessing)
- [ ] Backfilling 1 year of historical data
- [ ] A job that used to take 20 minutes now takes 2 hours (Spark UI, skew, small files)
- [ ] Executor OOM errors
- [ ] Duplicate records in the target table
- [ ] Handling the small-file problem
- [ ] Reducing cloud cost by 30%
- [ ] Full load vs incremental load: when to use each
- [ ] Dev → prod deployment process
- [ ] A stakeholder reports wrong numbers on a dashboard. How do you debug it?

---

## Chapter 24: DSA Basics & Behavioral Rounds

> 📝 Detailed notes: [chapters/chapter-24-dsa-behavioral/README.md](chapters/chapter-24-dsa-behavioral/README.md)

### 24.1 DSA (for product companies)
- [ ] Arrays, strings, hashmaps, sets
- [ ] Two pointers, sliding window
- [ ] Sorting, binary search
- [ ] Stacks and queues
- [ ] Easy to medium LeetCode problems in Python (target: 75–100)

### 24.2 Behavioral
- [ ] STAR format (Situation, Task, Action, Result)
- [ ] Stories ready for: challenge, failure, conflict, ownership, tight deadline
- [ ] "Explain your project end to end" (practice a 2-minute and a 10-minute version)

---

# Part G: Path to Data Engineering Architect

🟠 **Level:** Architect. ➕ Not in the course. Read it lightly now so the words feel familiar. Study it properly once you've shipped pipelines at work. Each chapter builds on everything before it.

## Chapter 25: Architecture Patterns & Trade-offs

> 📝 Detailed notes: [chapters/chapter-25-architecture-patterns/README.md](chapters/chapter-25-architecture-patterns/README.md)

### 25.1 Reference architectures
- [ ] Lambda vs Kappa vs lakehouse (batch and streaming on one platform)
- [ ] Medallion at company scale: who owns each layer, and the SLA for each layer
- [ ] Data mesh: domain ownership, data as a product, self-serve platform, federated governance
- [ ] Data fabric (concept), and how it differs from data mesh
- [ ] Event-driven architecture; event sourcing and CQRS (awareness)
- [ ] Central vs hub-and-spoke vs federated data teams

### 25.2 Choosing technology (trade-off thinking)
- [ ] Warehouse vs lakehouse vs both
- [ ] Delta vs Iceberg vs Hudi; open formats and avoiding vendor lock-in
- [ ] Batch vs micro-batch vs record-at-a-time streaming (Spark Structured Streaming vs Apache Flink, awareness)
- [ ] Real-time analytics stores for sub-second dashboards: ClickHouse, Apache Druid, Apache Pinot (awareness)
- [ ] Build vs buy (custom ingestion vs Fivetran / Airbyte); managed vs self-hosted
- [ ] The right database for each job (polyglot persistence). Use the [Ch 1 database handbook](chapters/chapter-01-sql/database-commands/)
- [ ] **Architecture Decision Records (ADRs):** context → options → decision → consequences

### 25.3 Serving and sharing data
- [ ] Semantic layer / metrics layer: one agreed definition of "revenue"
- [ ] Data contracts between producer and consumer teams
- [ ] Sharing data with other companies (Delta Sharing, Snowflake data sharing)
- [ ] Reverse ETL, APIs over data, feature serving for ML

---

## Chapter 26: Non-functional Requirements

> 📝 Detailed notes: [chapters/chapter-26-non-functional-requirements/README.md](chapters/chapter-26-non-functional-requirements/README.md)

### 26.1 Scale and capacity estimation
- [ ] Back-of-the-envelope sizing: events/day × bytes/event → storage per day and per year
- [ ] Throughput, latency and freshness targets
- [ ] Data layout that survives 10× growth (partitioning, clustering)

### 26.2 Reliability
- [ ] SLA vs SLO vs SLI for data products
- [ ] Idempotency, end-to-end exactly-once, replay and backfill design
- [ ] Disaster recovery: **RPO** (how much data you can lose) and **RTO** (how long you can be down), backups, cross-region copies
- [ ] Failure handling: poison messages, dead-letter queues, retries with backoff

### 26.3 Security architecture
- [ ] Identity: SSO, service principals, least privilege, role design
- [ ] Network: private endpoints, VPC / VNet design, no public storage buckets
- [ ] Encryption: customer-managed keys at rest, TLS in transit
- [ ] Secrets management, and audit logs of who read what
- [ ] Data classification (public / internal / confidential / PII) driving access rules

### 26.4 Cost architecture (FinOps)
- [ ] Unit economics: cost per pipeline, per TB, per query, per team
- [ ] Tagging, showback and chargeback
- [ ] Storage tiers and lifecycle rules; right-sizing; spot vs on-demand; serverless vs provisioned
- [ ] Guardrails: budgets, cluster policies, query limits

---

## Chapter 27: Platform Engineering & Operating Model

> 📝 Detailed notes: [chapters/chapter-27-platform-engineering/README.md](chapters/chapter-27-platform-engineering/README.md)
- [ ] Building an internal data platform: templates, "golden paths", self-serve ingestion
- [ ] Environment layout: dev / test / prod, multiple workspaces and cloud accounts
- [ ] Infrastructure as code at scale: Terraform modules, policy as code
- [ ] Testing pyramid for pipelines: unit → integration → data tests, all in CI/CD
- [ ] Metadata, catalog and lineage strategy (Unity Catalog, Purview, OpenLineage)
- [ ] Multi-cloud and hybrid: when it's worth it and when it isn't
- [ ] Migrations: on-prem Hadoop → cloud, warehouse → lakehouse; strangler pattern, parallel run, reconciliation checks
- [ ] Governance operating model: data owners, data stewards, review boards
- [ ] AI data platform: RAG pipelines at scale, refreshing vector indexes, evaluation, guardrails, LLM cost control

---

## Chapter 28: Architect Skills Beyond Technology

> 📝 Detailed notes: [chapters/chapter-28-architect-skills/README.md](chapters/chapter-28-architect-skills/README.md)
- [ ] Turning a business problem into requirements: who uses it, how fresh, how correct, how big, what budget
- [ ] Clear diagrams: C4 model (context → container → component) and data-flow diagrams
- [ ] Writing design docs and explaining trade-offs to non-technical people
- [ ] Estimating effort and planning a phased delivery roadmap
- [ ] Reviewing other engineers' designs and code; mentoring juniors
- [ ] Working with stakeholders, including saying "no" with reasons

### Architect practice ladder
1. Re-draw each portfolio project and write one ADR for every key decision
2. Write a one-page design doc for **FoodRun's** data platform (orders, riders, restaurants, payments), from 1,000 to 10 million orders a day, with a cost estimate
3. Critique a public reference architecture from the Databricks, AWS, Azure or GCP architecture centres
4. Optional, later: a cloud architect certification (for example AWS Solutions Architect, Azure Solutions Architect Expert, GCP Professional Cloud Architect). ⚠️ VERIFY current names and exam codes before booking

---

# Part H: Gap-Fill Chapters (added after the 2026 course audit)

➕ Not in the course. These chapters fill the gaps found by the [course gap report](COURSE_GAP_REPORT.md) (2026-12-15): interviews, BI, a capstone, Snowflake, GCP, Azure/Fabric, Flink, AI-era data engineering, real-cloud labs and extra enterprise skills. Each has lessons, labs run locally, a mini project, exercises, solutions and interview questions. The "Start when" column in [Start Here](#start-here-can-i-start) says where each one fits. Track them daily in [GAP_FILL_PROGRESS_TRACKER.md](GAP_FILL_PROGRESS_TRACKER.md).

## Chapter 29: Interview Playbook

> 📝 Detailed notes: [chapters/chapter-29-interview-playbook/README.md](chapters/chapter-29-interview-playbook/README.md)
- [ ] Product-analytics SQL: funnels, retention cohorts, DAU/MAU, sessionisation, A/B test metrics
- [ ] The interview loop: recruiter screen, SQL/Python, system design, data modeling, behavioral, AI-assisted rounds
- [ ] Take-home assignments: scope, tests, README, time box
- [ ] Offer negotiation and levelling

## Chapter 30: BI, Reporting & Dashboards

> 📝 Detailed notes: [chapters/chapter-30-bi-reporting-dashboards/README.md](chapters/chapter-30-bi-reporting-dashboards/README.md)
- [ ] Gold marts and a semantic layer (metrics defined once)
- [ ] Dashboard design for the audience; scheduled reports (Excel, PDF, email, Slack)
- [ ] Row-level security and report testing

## Chapter 31: End-to-end Capstone

> 📝 Detailed notes: [chapters/chapter-31-end-to-end-capstone/README.md](chapters/chapter-31-end-to-end-capstone/README.md)
- [ ] Build and run one platform end to end: CDC → streaming → lakehouse → dbt → orchestration → BI
- [ ] Failure drills: late data, schema change, replay, bad deploy
- [ ] Write-audit-publish and a runbook

## Chapter 32: Snowflake

> 📝 Detailed notes: [chapters/chapter-32-snowflake/README.md](chapters/chapter-32-snowflake/README.md)
- [ ] Snowflake architecture, warehouses and credits, resource monitors
- [ ] Loading (COPY, Snowpipe), streams and tasks, dynamic tables
- [ ] RBAC, masking and row access policies, cost queries

## Chapter 33: GCP Deep Dive

> 📝 Detailed notes: [chapters/chapter-33-gcp-deep-dive/README.md](chapters/chapter-33-gcp-deep-dive/README.md)
- [ ] BigQuery storage/compute, partitioning and clustering, slots and editions
- [ ] Pub/Sub, Dataflow (Beam), Bigtable, Composer, Dataproc
- [ ] IAM and cost controls on GCP

## Chapter 34: Azure & Fabric Deep Dive

> 📝 Detailed notes: [chapters/chapter-34-azure-fabric-deep-dive/README.md](chapters/chapter-34-azure-fabric-deep-dive/README.md)
- [ ] ADLS Gen2, ADF, Event Hubs, Azure Databricks
- [ ] Fabric lakehouse, warehouse, OneLake shortcuts and mirroring, Real-Time Intelligence
- [ ] DP-700 skills map

## Chapter 35: Flink & Managed Streaming

> 📝 Detailed notes: [chapters/chapter-35-flink-managed-streaming/README.md](chapters/chapter-35-flink-managed-streaming/README.md)
- [ ] Flink SQL and DataStream API, watermarks, state, checkpoints and savepoints
- [ ] Flink CDC and Paimon; exactly-once sinks
- [ ] Managed Flink and Kafka services and when to choose them

## Chapter 36: AI-Era Data Engineering

> 📝 Detailed notes: [chapters/chapter-36-ai-era-data-engineering/README.md](chapters/chapter-36-ai-era-data-engineering/README.md)
- [ ] LLM calls in pipelines: caching, retries, dead-letter queues, cost
- [ ] Evaluations as a release gate; text-to-SQL guard rails vs a semantic layer
- [ ] MCP servers, AI gateways, AI-assisted code review

## Chapter 37: Real-Cloud Labs

> 📝 Detailed notes: [chapters/chapter-37-real-cloud-labs/README.md](chapters/chapter-37-real-cloud-labs/README.md)
- [ ] Safe accounts: MFA, budgets, tags, teardown
- [ ] The same pipeline on five platforms; SQL dialect differences
- [ ] Estimating cost and reading the bill; portfolio evidence

## Chapter 38: Extra Skills

> 📝 Detailed notes: [chapters/chapter-38-extra-skills/README.md](chapters/chapter-38-extra-skills/README.md)
- [ ] Read and write Scala/Java Spark
- [ ] Polars, DuckDB and Arrow; when not to use Spark
- [ ] Regulated data: PCI DSS, HIPAA, SOX, RBI, DPDP Act, GDPR
- [ ] Dagster, Prefect, Kestra, SQLMesh, dbt Fusion
- [ ] Enterprise files: Excel, legacy CSV, fixed-width, SFTP, SAP, Salesforce

---

# Certifications

| Order | Certification | When |
|---|---|---|
| 1 | **Databricks Certified Data Engineer Associate** | After Phase 2 |
| 2 | Cloud cert (one): **Azure DP-700** (Fabric) / **AWS Data Engineer Associate** / **GCP Professional Data Engineer** | During Phase 3 |
| 3 | Databricks Certified Data Engineer Professional | After getting comfortable |
| Optional | Snowflake SnowPro Core, dbt Analytics Engineering, Confluent Kafka | If job descriptions demand them |

> Note: Azure DP-203 is retired; use DP-700 or the Databricks certifications instead.

---

# Portfolio Project Ideas

Build **2–3 production-grade projects** on GitHub, beyond the course projects:

1. **Batch lakehouse:** API / JDBC → Auto Loader → Bronze / Silver / Gold Delta → SCD2 → Databricks SQL dashboard, orchestrated with Workflows, deployed via Asset Bundles + GitHub Actions
2. **Real-time streaming:** e-commerce order events → Kafka → Spark Structured Streaming (watermarks, windowed aggregations) → Delta → live dashboard
3. **CDC pipeline:** Postgres → Debezium → Kafka → Delta `MERGE` (SCD2), with Airflow orchestration and Docker Compose for local setup
4. **Modern data stack:** Airbyte → Snowflake → dbt (tests, snapshots) → Airflow
5. **AI / RAG:** ingest PDFs → chunk + embed → vector search → Q&A app

**Every project should have:**
- [ ] Architecture diagram
- [ ] README (problem, architecture, tech stack, how to run, results)
- [ ] Incremental loads + idempotency
- [ ] Data quality checks
- [ ] Unit tests + CI/CD
- [ ] Infrastructure as code (Terraform) where possible
- [ ] Metrics (records processed, runtime, cost improvement)

---

# Parallel Study Timeline

| Course phase | Side track (self-study) |
|---|---|
| **Phase 1:** Databricks, Hadoop, Hive | Ch 1 SQL (daily) · Ch 2 Python · Ch 3 Linux & Git · Ch 4 Data Modeling |
| **Phase 2:** Spark | Ch 11 Spark Tuning · Spark UI · Databricks Associate cert · Project 2 upgrades |
| **Resume** | Part D checklist · GitHub & LinkedIn cleanup |
| **Phase 3:** Kafka, Airflow, Cloud, AI | Ch 17 dbt / Snowflake · Ch 19 DevOps · Ch 20 Quality & Governance · Cloud cert |
| **Throughout** | Ch 22–24 interview prep · portfolio projects |
| **After you're working as a data engineer** | Part G Ch 25–28, one chapter per quarter alongside real projects |

---

# Daily / Weekly Habits

- [ ] **Daily:** 1 hour of SQL / DSA practice (2–3 problems)
- [ ] **Daily:** revise notes from the course class
- [ ] **Weekly:** build or improve one portfolio feature and push to GitHub
- [ ] **Weekly:** one LinkedIn post or blog post about something you learned
- [ ] **Weekly:** one mock interview (with a friend or peer group)
- [ ] **Monthly:** review this checklist and update progress

> **Beginner level (Ch 0–5):** use [BEGINNER_PROGRESS_TRACKER.md](BEGINNER_PROGRESS_TRACKER.md) and add `--level beginner` to the command below.
>
> **Intermediate level (Ch 6–12):** use [INTERMEDIATE_PROGRESS_TRACKER.md](INTERMEDIATE_PROGRESS_TRACKER.md) and add `--level intermediate` to the command below.
>
> **Advanced level (Ch 13–24):** mark what you finished each day in [ADVANCED_PROGRESS_TRACKER.md](ADVANCED_PROGRESS_TRACKER.md), then run `python3 tools/progress.py --log "..." --hours N --push` to save and push it.
>
> **Architect level (Ch 25–28):** use [ARCHITECT_PROGRESS_TRACKER.md](ARCHITECT_PROGRESS_TRACKER.md) and add `--level architect` to the command above.
>
> **Gap-fill chapters (Ch 29–38):** use [GAP_FILL_PROGRESS_TRACKER.md](GAP_FILL_PROGRESS_TRACKER.md) and add `--level gapfill` to the command above.

---

> **Top 3 priorities if time is short:** SQL · Data Modeling · Spark Performance Tuning

# Additional Syllabus: What the Course Doesn't Cover

> This document lists **only the topics missing from the instructor's roadmap** (Phase 1, 2 and 3).
> Study these alongside the course to compete with experienced candidates.
>
> ⭐ = high interview priority · Each chapter gets its own folder under [`chapters/`](chapters/)
>
> **Numbering:** this file numbers its own chapters 1–17. The **master numbering** is in [DATA_ENGINEERING_ROADMAP.md](DATA_ENGINEERING_ROADMAP.md) (Ch 0–38), and the folders under `chapters/` follow it. The *Notes* column below links to the written roadmap chapter(s) that cover each item.
>
> **Beyond this list:** the roadmap's [Part G](DATA_ENGINEERING_ROADMAP.md#part-g-path-to-data-engineering-architect) (Ch 25–28) covers the path from data engineer to **data engineering architect**.

| # | Chapter | Study alongside | Priority | Notes |
|---|---|---|---|---|
| 1 | [SQL & Databases](#chapter-1-sql-) | Phase 1 | ⭐⭐⭐ | [chapter-01-sql/](chapters/chapter-01-sql/README.md) |
| 2 | [Python for Data Engineering](#chapter-2-python-for-data-engineering-) | Phase 1 | ⭐⭐ | [chapter-02-python/](chapters/chapter-02-python/README.md) |
| 3 | [Linux & Shell Scripting (+ Git)](#chapter-3-linux--shell-scripting) | Phase 1 | ⭐ | [chapter-03-linux-shell/](chapters/chapter-03-linux-shell/README.md) |
| 4 | [Data Modeling & Warehousing](#chapter-4-data-modeling--warehousing-) | Phase 1 | ⭐⭐⭐ | [chapter-04-data-modeling/](chapters/chapter-04-data-modeling/README.md) |
| 5 | [File Formats & Open Table Formats](#chapter-5-file-formats--open-table-formats) | Phase 1 | ⭐⭐ | Roadmap [Ch 7](chapters/chapter-07-lakehouse-delta-lake/README.md) |
| 6 | [Databricks Advanced](#chapter-6-databricks-advanced) | Phase 1–2 | ⭐⭐ | Roadmap [Ch 6](chapters/chapter-06-databricks-platform/README.md) |
| 7 | [Spark Performance Tuning & Testing](#chapter-7-spark-performance-tuning--testing-) | Phase 2 | ⭐⭐⭐ | Roadmap [Ch 11](chapters/chapter-11-spark-performance-tuning/README.md) |
| 8 | [Kafka Deep Dive & CDC](#chapter-8-kafka-deep-dive--cdc) | Phase 3 | ⭐⭐ | Roadmap [Ch 13](chapters/chapter-13-kafka-event-streaming/README.md) · [Ch 14](chapters/chapter-14-structured-streaming-cdc/README.md) · [Ch 35](chapters/chapter-35-flink-managed-streaming/README.md) |
| 9 | [Airflow Advanced](#chapter-9-airflow-advanced-) | Phase 3 | ⭐⭐ | Roadmap [Ch 16](chapters/chapter-16-airflow-orchestration/README.md) |
| 10 | [Modern Data Stack: Snowflake, BigQuery, dbt](#chapter-10-modern-data-stack-snowflake-bigquery-dbt) | Phase 3 | ⭐⭐ | Roadmap [Ch 17](chapters/chapter-17-dbt-cloud-warehouses/README.md) · [Ch 32](chapters/chapter-32-snowflake/README.md) |
| 11 | [Additional Cloud Services & Concepts](#chapter-11-additional-cloud-services--concepts) | Phase 3 | ⭐⭐ | Roadmap [Ch 18](chapters/chapter-18-cloud-platforms/README.md) · [Ch 33](chapters/chapter-33-gcp-deep-dive/README.md) · [Ch 34](chapters/chapter-34-azure-fabric-deep-dive/README.md) |
| 12 | [DevOps for Data](#chapter-12-devops-for-data) | Phase 3 | ⭐⭐ | Roadmap [Ch 19](chapters/chapter-19-devops-for-data/README.md) |
| 13 | [Data Quality, Governance & Observability](#chapter-13-data-quality-governance--observability) | Phase 3 | ⭐⭐ | Roadmap [Ch 20](chapters/chapter-20-data-quality-governance-observability/README.md) |
| 14 | [Other Awareness Topics](#chapter-14-other-awareness-topics) | Phase 3 | ⭐ | Roadmap [Ch 15](chapters/chapter-15-nosql-cassandra/README.md) · [Ch 21](chapters/chapter-21-ai-for-data-engineers/README.md) · [Ch 25](chapters/chapter-25-architecture-patterns/README.md) |
| 15 | [Data Engineering System Design](#chapter-15-data-engineering-system-design-) | Phase 3 onwards | ⭐⭐⭐ | Roadmap [Ch 22](chapters/chapter-22-system-design/README.md) |
| 16 | [Production Scenario Questions](#chapter-16-production-scenario-questions-) | Phase 2 onwards | ⭐⭐⭐ | Roadmap [Ch 23](chapters/chapter-23-production-scenarios/README.md) |
| 17 | [DSA & Behavioral Rounds](#chapter-17-dsa--behavioral-rounds) | Throughout | ⭐⭐ | Roadmap [Ch 24](chapters/chapter-24-dsa-behavioral/README.md) |
| — | [Certifications](#certifications) · [Portfolio Projects](#portfolio-projects) | — | — | — |

---

## Chapter 1: SQL ⭐

- [ ] 1.1 How a query executes: logical order of execution
- [ ] 1.2 Basics: SELECT, WHERE, ORDER BY, LIMIT, DISTINCT, CASE WHEN
- [ ] 1.3 NULL handling: `IS NULL`, `COALESCE`, `NULLIF`, the NULL traps
- [ ] 1.4 Aggregations: COUNT variants, GROUP BY, HAVING
- [ ] 1.5 String and date functions
- [ ] 1.6 Joins: all types, anti-join and semi-join, fan-out (duplicate row) trap
- [ ] 1.7 Subqueries: scalar, correlated, `IN` vs `EXISTS`
- [ ] 1.8 CTEs and recursive CTEs
- [ ] 1.9 **Window functions:** ranking, `LAG`/`LEAD`, running totals, frames, `QUALIFY`
- [ ] 1.10 Set operations: UNION / UNION ALL / INTERSECT / EXCEPT
- [ ] 1.11 Pivot and unpivot
- [ ] 1.12 DML and DDL: INSERT, UPDATE, DELETE, **MERGE**, TRUNCATE vs DROP
- [ ] 1.13 Classic interview patterns (Nth highest, dedup, top N per group, gaps and islands, MoM growth, sessionization)
- [ ] 1.14 Performance: indexes, `EXPLAIN`, sargable queries, partition pruning
- [ ] 1.15 Views, materialized views, temp tables, transactions and ACID
- [ ] Practice: 100+ problems (LeetCode SQL 50 → DataLemur → StrataScratch)

## Chapter 2: Python for Data Engineering ⭐

- [ ] 2.1 Core: data types, collections, comprehensions, functions, `*args`/`**kwargs`, lambda
- [ ] 2.2 Built-ins: `map`, `filter`, `zip`, `enumerate`, `sorted` with key
- [ ] 2.3 Exception handling and custom exceptions
- [ ] 2.4 OOP: classes, inheritance, dunder methods
- [ ] 2.5 Generators, iterators, decorators, context managers
- [ ] 2.6 Modules, packages, type hints
- [ ] 2.7 Files: CSV, JSON, Parquet (`pyarrow`)
- [ ] 2.8 REST APIs with `requests`: auth, pagination, retries, rate limits
- [ ] 2.9 `logging`, config with `.env` and YAML
- [ ] 2.10 `datetime` and timezones
- [ ] 2.11 Pandas essentials
- [ ] 2.12 Database access: `sqlalchemy`, `psycopg2`
- [ ] 2.13 `venv`, `pip`, `requirements.txt` / `pyproject.toml`
- [ ] 2.14 Testing with **pytest** (fixtures, parametrize, mocking)
- [ ] 2.15 Code quality: `ruff`, `black`, modular pipeline code

## Chapter 3: Linux & Shell Scripting

- [ ] 3.1 Navigation and file operations: `ls`, `cd`, `find`, `cp`, `mv`, `rm`, `chmod`, `chown`
- [ ] 3.2 Viewing files: `cat`, `head`, `tail -f`, `less`, `wc`
- [ ] 3.3 Text processing: `grep`, `awk`, `sed`, `cut`, `sort`, `uniq`, pipes and redirection
- [ ] 3.4 Processes: `ps`, `top`, `kill`, `nohup`, `&`
- [ ] 3.5 `ssh`, `scp`, environment variables, `.bashrc` / `.zshrc`
- [ ] 3.6 `cron` scheduling
- [ ] 3.7 Bash scripting: variables, loops, conditions, exit codes, arguments
- [ ] 3.8 Advanced Git (beyond the course): rebase, cherry-pick, branching strategies, PR workflow

## Chapter 4: Data Modeling & Warehousing ⭐

- [ ] 4.1 OLTP vs OLAP
- [ ] 4.2 Normalization (1NF, 2NF, 3NF) vs denormalization
- [ ] 4.3 Warehouse vs lake vs lakehouse vs data mart; ETL vs ELT
- [ ] 4.4 Kimball dimensional modeling: facts, dimensions, grain
- [ ] 4.5 Star vs snowflake schema
- [ ] 4.6 Fact types: transactional, periodic snapshot, accumulating snapshot, factless
- [ ] 4.7 Surrogate vs natural keys; conformed, junk, degenerate and role-playing dimensions
- [ ] 4.8 **Slowly Changing Dimensions:** Types 0, 1, 2, 3, 4, 6 (implement SCD2 with MERGE)
- [ ] 4.9 Inmon vs Kimball; Data Vault 2.0 (hubs, links, satellites); One Big Table
- [ ] 4.10 Practice: model e-commerce, ride-sharing and banking systems

## Chapter 5: File Formats & Open Table Formats

- [ ] 5.1 Row vs columnar storage
- [ ] 5.2 CSV, JSON, **Parquet**, Avro, ORC: internals and when to use each
- [ ] 5.3 Parquet internals: row groups, column chunks, min/max statistics
- [ ] 5.4 Compression codecs: Snappy, GZIP, ZSTD (splittable vs non-splittable)
- [ ] 5.5 Open table formats: **Delta vs Apache Iceberg vs Hudi**
- [ ] 5.6 Iceberg basics: metadata layers, hidden partitioning, catalogs
- [ ] 5.7 Delta UniForm / interoperability

## Chapter 6: Databricks Advanced

- [ ] 6.1 Medallion architecture design (Bronze / Silver / Gold responsibilities)
- [ ] 6.2 Delta advanced: **liquid clustering**, Change Data Feed, deletion vectors
- [ ] 6.3 Unity Catalog governance: row filters, column masks, lineage, system tables
- [ ] 6.4 Databricks Workflows / Jobs: multi-task, retries, parameters, alerts
- [ ] 6.5 **Lakeflow Declarative Pipelines (DLT):** expectations, `APPLY CHANGES`
- [ ] 6.6 **Databricks Asset Bundles** for CI/CD
- [ ] 6.7 Databricks SQL warehouses and dashboards
- [ ] 6.8 Cluster policies, serverless, cost monitoring
- [ ] 6.9 Photon engine

## Chapter 7: Spark Performance Tuning & Testing ⭐

- [ ] 7.1 Reading the **Spark UI**: Jobs, Stages, Tasks, SQL and Executors tabs
- [ ] 7.2 Physical plans with `explain()`
- [ ] 7.3 Partitioning: `repartition` vs `coalesce`, `spark.sql.shuffle.partitions`, partition sizing
- [ ] 7.4 Join strategies: broadcast hash, sort-merge, shuffle hash; join hints
- [ ] 7.5 **Data skew:** detection, salting, AQE skew join
- [ ] 7.6 **Adaptive Query Execution (AQE)**
- [ ] 7.7 Memory: executor memory, cores, overhead; storage vs execution memory
- [ ] 7.8 `cache` vs `persist`, storage levels
- [ ] 7.9 OOM errors and spill: causes and fixes
- [ ] 7.10 Predicate pushdown, column pruning, dynamic partition pruning
- [ ] 7.11 Small-file problem and compaction
- [ ] 7.12 Avoiding Python UDFs; using Pandas UDFs
- [ ] 7.13 Unit testing PySpark: pytest + `chispa`, local SparkSession fixtures
- [ ] 7.14 Prepare 2–3 "before vs after" tuning stories with numbers

## Chapter 8: Kafka Deep Dive & CDC

- [ ] 8.1 Delivery semantics: at-most-once, at-least-once, **exactly-once**
- [ ] 8.2 Idempotent producer, `acks`, retries
- [ ] 8.3 Partition key and ordering guarantees
- [ ] 8.4 Consumer offset management, rebalancing
- [ ] 8.5 Schema Registry (Avro / Protobuf), schema compatibility
- [ ] 8.6 Kafka Connect (source and sink connectors)
- [ ] 8.7 KRaft mode (no ZooKeeper)
- [ ] 8.8 Managed alternatives: AWS MSK, Azure Event Hubs, GCP Pub/Sub, Confluent Cloud
- [ ] 8.9 **CDC:** log-based vs query-based; Debezium
- [ ] 8.10 Applying CDC to Delta with `MERGE` / `APPLY CHANGES`

## Chapter 9: Airflow Advanced ⭐

- [ ] 9.1 XComs, Variables, Connections
- [ ] 9.2 Sensors and deferrable operators
- [ ] 9.3 TaskFlow API (`@dag`, `@task`)
- [ ] 9.4 Dynamic task mapping
- [ ] 9.5 Retries, SLAs, failure callbacks, Slack / email alerts
- [ ] 9.6 **Backfills, catchup and idempotent tasks**
- [ ] 9.7 Executors: Local, Celery, Kubernetes
- [ ] 9.8 Dataset / asset-based scheduling
- [ ] 9.9 Triggering Databricks, EMR, Glue and dbt from Airflow
- [ ] 9.10 Managed Airflow: MWAA, Composer, Astronomer
- [ ] 9.11 Running Airflow locally with Docker Compose

## Chapter 10: Modern Data Stack: Snowflake, BigQuery, dbt

- [ ] 10.1 **Snowflake:** architecture, virtual warehouses, micro-partitions, clustering keys
- [ ] 10.2 Snowflake features: Time Travel, zero-copy cloning, Streams & Tasks, Snowpipe
- [ ] 10.3 **BigQuery:** slots, partitioning and clustering, cost model
- [ ] 10.4 Redshift and Microsoft Fabric overview
- [ ] 10.5 **dbt:** models, sources, `ref()`, materializations (incremental)
- [ ] 10.6 dbt tests, docs, snapshots (SCD2), Jinja macros, packages
- [ ] 10.7 dbt with Databricks / Snowflake
- [ ] 10.8 Ingestion tools: Fivetran, Airbyte (awareness)

## Chapter 11: Additional Cloud Services & Concepts

> Pick ONE cloud to go deep on. These are the services the course roadmap doesn't list.

- [ ] 11.1 AWS extras: **Glue** (Catalog, crawlers, jobs), **Athena**, **Lambda**, **Redshift**, IAM policies, Step Functions
- [ ] 11.2 Azure extras: Synapse / **Fabric**, **Event Hubs**, Key Vault, managed identities, Purview
- [ ] 11.3 GCP extras: **BigQuery**, **Pub/Sub**, **Dataflow**, Cloud Functions
- [ ] 11.4 Networking basics: VPC / VNet, subnets, private endpoints
- [ ] 11.5 IAM / RBAC, principle of least privilege
- [ ] 11.6 **Cost optimization:** spot instances, autoscaling, storage tiers and lifecycle, auto-termination
- [ ] 11.7 Monitoring: CloudWatch / Azure Monitor / Cloud Monitoring
- [ ] 11.8 Service mapping across AWS ↔ Azure ↔ GCP (memorize)

## Chapter 12: DevOps for Data

- [ ] 12.1 **Docker:** images, containers, Dockerfile, docker-compose
- [ ] 12.2 Kubernetes basics: pods, deployments, services (awareness)
- [ ] 12.3 **CI/CD:** GitHub Actions / Azure DevOps (lint → test → deploy)
- [ ] 12.4 **Terraform:** providers, resources, state, modules, variables
- [ ] 12.5 Environment strategy: dev → test → prod
- [ ] 12.6 Secrets management in pipelines

## Chapter 13: Data Quality, Governance & Observability

- [ ] 13.1 Quality dimensions: completeness, accuracy, consistency, timeliness, uniqueness, validity
- [ ] 13.2 Tools: Great Expectations, Soda, dbt tests, DLT expectations
- [ ] 13.3 Quarantine / dead-letter pattern for bad records
- [ ] 13.4 Data catalogs and lineage: Unity Catalog, Purview, Glue Catalog, OpenLineage
- [ ] 13.5 PII handling: masking, hashing, tokenization, encryption
- [ ] 13.6 Compliance basics: GDPR, India's DPDP Act, right to be forgotten in a lakehouse
- [ ] 13.7 Observability: freshness, volume and schema-change monitoring; SLAs / SLOs
- [ ] 13.8 Logging and alerting best practices

## Chapter 14: Other Awareness Topics

- [ ] 14.1 MongoDB (document model) and Redis (caching) basics
- [ ] 14.2 MLOps awareness: MLflow, feature stores, model serving
- [ ] 14.3 Vector databases beyond the course: pgvector, Pinecone, FAISS
- [ ] 14.4 Data mesh and data contracts (concepts)
- [ ] 14.5 Reverse ETL (concept)

## Chapter 15: Data Engineering System Design ⭐

- [ ] 15.1 Framework: requirements → volume / velocity → ingestion → storage → processing → serving → monitoring
- [ ] 15.2 Batch vs streaming vs Lambda vs Kappa architecture
- [ ] 15.3 Design: batch pipeline for 1B events/day
- [ ] 15.4 Design: real-time clickstream analytics
- [ ] 15.5 Design: CDC from OLTP to lakehouse
- [ ] 15.6 Design: e-commerce data warehouse
- [ ] 15.7 Design: real-time fraud detection
- [ ] 15.8 Design: on-prem Hadoop → cloud migration
- [ ] 15.9 Always cover: schema evolution, failure handling, idempotency, cost, security, monitoring

## Chapter 16: Production Scenario Questions ⭐

- [ ] 16.1 Pipeline failed halfway: rerun without duplicates (idempotency)
- [ ] 16.2 Source schema changed (added / removed / renamed column)
- [ ] 16.3 Late-arriving data (2 days late)
- [ ] 16.4 Backfilling 1 year of history
- [ ] 16.5 Job slowed from 20 min to 2 hours: how to debug
- [ ] 16.6 Executor OOM errors
- [ ] 16.7 Duplicates in the target table
- [ ] 16.8 Small-file problem
- [ ] 16.9 Reduce cloud cost by 30%
- [ ] 16.10 Full vs incremental load decisions
- [ ] 16.11 Dev → prod deployment process
- [ ] 16.12 "Dashboard numbers are wrong": how to debug

## Chapter 17: DSA & Behavioral Rounds

- [ ] 17.1 Arrays, strings, hashmaps, sets
- [ ] 17.2 Two pointers, sliding window
- [ ] 17.3 Sorting, binary search
- [ ] 17.4 Stacks, queues
- [ ] 17.5 Target: 75–100 easy to medium LeetCode problems in Python
- [ ] 17.6 STAR stories: challenge, failure, conflict, ownership, deadline
- [ ] 17.7 Project walkthrough: 2-minute and 10-minute versions

---

## Certifications

| Order | Certification | When |
|---|---|---|
| 1 | **Databricks Certified Data Engineer Associate** | After Phase 2 |
| 2 | One cloud cert: **Azure DP-700** / **AWS Data Engineer Associate** / **GCP Professional Data Engineer** | During Phase 3 |
| 3 | Databricks Certified Data Engineer Professional | Later |
| Optional | Snowflake SnowPro Core, dbt, Confluent Kafka | If job descriptions demand them |

## Portfolio Projects

Build these beyond the 2 course projects:

1. **Real-time streaming:** Kafka → Spark Structured Streaming (watermarks) → Delta → dashboard
2. **CDC pipeline:** Postgres → Debezium → Kafka → Delta MERGE (SCD2), with Airflow and Docker Compose
3. **Modern data stack:** Airbyte → Snowflake → dbt (tests, snapshots) → Airflow

Every project needs: architecture diagram, README, incremental loads, data quality checks, unit tests, CI/CD, Terraform (where possible), and metrics.

---

> **If time is short, focus on:** Ch 1 SQL · Ch 4 Data Modeling · Ch 7 Spark Tuning · Ch 15–16 Interview Scenarios

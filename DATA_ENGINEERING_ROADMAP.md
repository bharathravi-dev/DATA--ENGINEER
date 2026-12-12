# Data Engineering Roadmap: Chapter-wise Learning Plan

> Goal: Get job-ready as a Data Engineer and compete with candidates who have years of experience.
> The plan combines the instructor's 3 phases with the extra topics that interviews test.
>
> **Legend:** 🎓 = covered in the course · ➕ = extra, study on your own · ⭐ = high interview priority

---

## Table of Contents

- [Part A: Foundations (start now, alongside Phase 1)](#part-a-foundations-start-now-alongside-phase-1)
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
- [Certifications](#certifications)
- [Portfolio Project Ideas](#portfolio-project-ideas)
- [Parallel Study Timeline](#parallel-study-timeline)
- [Daily / Weekly Habits](#daily--weekly-habits)

---

# Part A: Foundations (start now, alongside Phase 1)

These are **not in the course roadmap**, but almost every interview tests them.

## Chapter 1: SQL ⭐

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

🎓 (optional)
- [ ] SQL vs NoSQL; types: key-value, document, column-family, graph
- [ ] Cassandra architecture: ring, partition key, clustering key
- [ ] Query-first data modeling
- [ ] Consistency levels
- [ ] ➕ MongoDB and Redis basics (common in job descriptions)

---

## Chapter 16: Orchestration with Airflow ⭐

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

➕ Not in the course.

- [ ] **Docker:** images, containers, Dockerfile, docker-compose (run Kafka and Airflow locally)
- [ ] **Kubernetes:** pods, deployments, services (awareness level)
- [ ] **CI/CD:** GitHub Actions / Azure DevOps (lint → test → deploy)
- [ ] Databricks Asset Bundles for deploying jobs
- [ ] **Terraform:** providers, resources, state, modules (create a storage account / S3 bucket and a Databricks workspace)
- [ ] Environment strategy: dev → test → prod

---

## Chapter 20: Data Quality, Governance & Observability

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

---

# Daily / Weekly Habits

- [ ] **Daily:** 1 hour of SQL / DSA practice (2–3 problems)
- [ ] **Daily:** revise notes from the course class
- [ ] **Weekly:** build or improve one portfolio feature and push to GitHub
- [ ] **Weekly:** one LinkedIn post or blog post about something you learned
- [ ] **Weekly:** one mock interview (with a friend or peer group)
- [ ] **Monthly:** review this checklist and update progress

---

> **Top 3 priorities if time is short:** SQL · Data Modeling · Spark Performance Tuning

# Glossary

Plain-English meanings of the data engineering terms used in this course, from A to Z. Each term links to the lesson that teaches it first, so you can go back and read it properly.

> Back to the [README](README.md) · Course order: [Data Engineering Roadmap](DATA_ENGINEERING_ROADMAP.md)

**Jump to:** [A](#a) · [B](#b) · [C](#c) · [D](#d) · [E](#e) · [F](#f) · [G](#g) · [H](#h) · [I](#i) · [J](#j) · [K](#k) · [L](#l) · [M](#m) · [N](#n) · [O](#o) · [P](#p) · [R](#r) · [S](#s) · [T](#t) · [U](#u) · [V](#v) · [W](#w) · [X](#x)

## A

| Term | What it means | First taught in |
|---|---|---|
| **Accumulator** | A Spark counter that tasks can only add to and the driver reads at the end, e.g. counting bad rows. | [Ch 8 · Broadcast Variables and Accumulators](chapters/chapter-08-spark-architecture-core/10-broadcast-variables-and-accumulators.md) |
| **ACID** | Four promises a database makes about a change: it happens fully or not at all (Atomic), leaves the data valid (Consistent), is not disturbed by other changes running at the same time (Isolated), and survives a crash (Durable). | [Ch 1 · Views, Temp Tables, Transactions & ACID](chapters/chapter-01-sql/13-views-transactions-acid.md) |
| **ADR (Architecture Decision Record)** | A short note that records one design decision, the options considered and why one was chosen. | [Ch 25 · Architecture Decision Records (ADRs)](chapters/chapter-25-architecture-patterns/08-architecture-decision-records.md) |
| **Airflow** | A tool that runs pipeline steps in the right order on a schedule and retries them when they fail. | [Ch 16 · Airflow Architecture](chapters/chapter-16-airflow-orchestration/01-airflow-architecture.md) |
| **AQE (Adaptive Query Execution)** | Spark re-plans a query while it runs, using real data sizes, e.g. merging tiny partitions or splitting skewed ones. | [Ch 11 · Adaptive Query Execution (AQE)](chapters/chapter-11-spark-performance-tuning/07-adaptive-query-execution.md) |
| **Asset (Airflow)** | A named piece of data. A DAG can be set to run when an asset is updated instead of at a fixed time. | [Ch 16 · Assets (Datasets): Data-aware Scheduling](chapters/chapter-16-airflow-orchestration/11-assets-data-aware-scheduling.md) |
| **Auto Loader** | A Databricks feature that picks up only the new files in a folder and loads them, remembering what it has already read. | [Ch 6 · Auto Loader](chapters/chapter-06-databricks-platform/08-auto-loader.md) |
| **Avro** | A row-based file and message format that carries its schema with it; common with Kafka. | [Ch 7 · CSV, JSON, Avro, ORC, Parquet: When to Use Each](chapters/chapter-07-lakehouse-delta-lake/02-csv-json-avro-orc-parquet.md) |

## B

| Term | What it means | First taught in |
|---|---|---|
| **Backfill** | Re-running a pipeline for past dates, e.g. to fill a gap or apply a bug fix to old data. | [Ch 16 · Backfills and Idempotent Tasks](chapters/chapter-16-airflow-orchestration/09-backfills-idempotency.md) |
| **Batch vs streaming** | Batch processes data in chunks on a schedule (e.g. nightly); streaming processes each event soon after it arrives. | [Ch 13 · Batch vs Streaming, and the Publish/Subscribe Model](chapters/chapter-13-kafka-event-streaming/01-batch-vs-streaming-and-pubsub.md) |
| **Broadcast join** | A join where Spark copies the small table to every executor so the big table does not have to move (no shuffle). | [Ch 9 · Joins and Join Strategies](chapters/chapter-09-spark-dataframes-sql/04-joins-and-join-strategies.md) |
| **Broadcast variable** | A read-only value Spark sends once to every executor instead of with every task. | [Ch 8 · Broadcast Variables and Accumulators](chapters/chapter-08-spark-architecture-core/10-broadcast-variables-and-accumulators.md) |
| **Broker** | One Kafka server. A Kafka cluster is several brokers that share the topics' partitions. | [Ch 13 · Brokers, Topics, Partitions, Offsets](chapters/chapter-13-kafka-event-streaming/02-brokers-topics-partitions-offsets.md) |
| **Bucketing** | Splitting a table into a fixed number of files by hashing a column, so joins on that column need less shuffling. | [Ch 5 · Partitioning and bucketing](chapters/chapter-05-big-data-hadoop-hive/12-partitioning-and-bucketing.md) |

## C

| Term | What it means | First taught in |
|---|---|---|
| **Cache / persist** | Keeping a Spark DataFrame in memory (or on disk) so it is not recomputed each time it is used. | [Ch 11 · cache vs persist, Storage Levels, and Spill](chapters/chapter-11-spark-performance-tuning/09-cache-persist-spill.md) |
| **CAP theorem** | When the network splits, a distributed system must choose between staying consistent and staying available. | [Ch 5 · Distributed Computing and the CAP Theorem](chapters/chapter-05-big-data-hadoop-hive/03-distributed-computing-and-cap.md) |
| **Catalyst** | Spark's query optimizer: it rewrites your DataFrame or SQL code into a faster plan before running it. | [Ch 8 · The Catalyst Optimizer and the Tungsten Engine](chapters/chapter-08-spark-architecture-core/06-catalyst-and-tungsten.md) |
| **Catchup** | When an Airflow DAG is switched on, Airflow runs every missed schedule since its start date, unless catchup is turned off. | [Ch 16 · Scheduling, `start_date`, `catchup`, Cron and Timetables](chapters/chapter-16-airflow-orchestration/03-scheduling-catchup.md) |
| **CDC (Change Data Capture)** | Reading every insert, update and delete from a database's log and sending those changes downstream. | [Ch 14 · What CDC Is: Query-based vs Log-based](chapters/chapter-14-structured-streaming-cdc/10-what-is-cdc.md) |
| **CDF (Change Data Feed)** | A Delta Lake feature that records which rows changed in each version, so later steps can read only the changes. | [Ch 7 · Liquid Clustering, Change Data Feed and Deletion Vectors](chapters/chapter-07-lakehouse-delta-lake/11-liquid-clustering-cdf-deletion-vectors.md) |
| **Checkpoint (streaming)** | A folder where a stream saves how far it has read and its state, so it can restart where it stopped. | [Ch 14 · Checkpointing and Fault Tolerance](chapters/chapter-14-structured-streaming-cdc/05-checkpointing-fault-tolerance.md) |
| **Chunking** | Cutting long documents into smaller pieces before turning them into embeddings for search. | [Ch 21 · Chunking and Retrieval Evaluation](chapters/chapter-21-ai-for-data-engineers/04-chunking-and-retrieval-evaluation.md) |
| **Columnar storage** | Storing each column's values together on disk, so a query reads only the columns it needs. | [Ch 7 · Row vs Columnar Storage](chapters/chapter-07-lakehouse-delta-lake/01-row-vs-columnar-storage.md) |
| **Compaction (Kafka)** | Kafka keeps only the latest message for each key in a topic, instead of deleting by age. | [Ch 13 · Retention and Log Compaction](chapters/chapter-13-kafka-event-streaming/05-retention-and-compaction.md) |
| **Consistency level** | In Cassandra, how many copies must answer a read or write before it counts as done. | [Ch 15 · Consistency Levels](chapters/chapter-15-nosql-cassandra/04-consistency-levels.md) |
| **Consumer group** | A set of Kafka consumers that share a topic's partitions, so each message is handled by one member. | [Ch 13 · Producers, Consumers and Consumer Groups](chapters/chapter-13-kafka-event-streaming/03-producers-consumers-groups.md) |
| **CTE (Common Table Expression)** | A named sub-query written with WITH at the top of a SQL query, to make it readable. | [Ch 1 · Subqueries & CTEs](chapters/chapter-01-sql/09-subqueries-and-ctes.md) |

## D

| Term | What it means | First taught in |
|---|---|---|
| **DAG** | Directed acyclic graph: steps joined by arrows that never loop back. Airflow pipelines and Spark plans are both DAGs. | [Ch 8 · Lazy Evaluation, Transformations, Actions and the DAG](chapters/chapter-08-spark-architecture-core/04-lazy-evaluation-and-the-dag.md) |
| **Data contract** | An agreement between a data producer and its users about a dataset's schema, meaning and quality. | [Ch 25 · Data Contracts](chapters/chapter-25-architecture-patterns/10-data-contracts.md) |
| **Data lake** | Cheap storage (like S3) holding raw files in any format. | [Ch 4 · Data Warehouse, Data Lake, Lakehouse & Architectures](chapters/chapter-04-data-modeling/03-warehouse-lake-lakehouse.md) |
| **Data mesh** | An approach where each business domain owns and publishes its own data as a product. | [Ch 25 · Data Mesh, Data Fabric and Team Models](chapters/chapter-25-architecture-patterns/03-data-mesh-fabric-team-models.md) |
| **Data vault** | A modeling style that splits data into hubs (keys), links (relationships) and satellites (history). | [Ch 4 · Data Vault 2.0](chapters/chapter-04-data-modeling/09-data-vault.md) |
| **Data warehouse** | A database built for analytics: clean, modeled tables that are fast to query. | [Ch 4 · Data Warehouse, Data Lake, Lakehouse & Architectures](chapters/chapter-04-data-modeling/03-warehouse-lake-lakehouse.md) |
| **dbt** | A tool where you write SELECT statements and it builds them into tables and views in the right order, with tests and docs. | [Ch 17 · dbt Models, Sources and ref()](chapters/chapter-17-dbt-cloud-warehouses/04-dbt-models-sources-ref.md) |
| **Debezium** | An open-source tool that reads a database's change log and publishes each change to Kafka. | [Ch 14 · Debezium + Kafka](chapters/chapter-14-structured-streaming-cdc/11-debezium-kafka.md) |
| **Deletion vectors** | A Delta Lake feature that marks deleted rows in a small side file instead of rewriting the whole data file. | [Ch 7 · Liquid Clustering, Change Data Feed and Deletion Vectors](chapters/chapter-07-lakehouse-delta-lake/11-liquid-clustering-cdf-deletion-vectors.md) |
| **Delivery semantics** | How often a message can be processed: at most once (may be lost), at least once (may repeat) or exactly once. | [Ch 13 · Delivery Semantics: At-most-once, At-least-once, Exactly-once](chapters/chapter-13-kafka-event-streaming/06-delivery-semantics-exactly-once.md) |
| **Delta Lake** | A table format that adds a transaction log to Parquet files, giving ACID changes, time travel and MERGE on a data lake. | [Ch 7 · Why Table Formats Exist](chapters/chapter-07-lakehouse-delta-lake/05-why-table-formats.md) |
| **Dimension table** | A table that describes things (customers, products, dates); you filter and group by its columns. | [Ch 4 · Dimension Tables](chapters/chapter-04-data-modeling/06-dimension-tables.md) |
| **DLQ (Dead-letter queue)** | A place where messages or rows that keep failing are parked so the rest of the pipeline can keep going. | [Ch 26 · Failure Handling: Retries, Poison Messages and Dead-Letter Queues](chapters/chapter-26-non-functional-requirements/07-failure-handling-dlq-retries.md) |
| **Driver and executors** | In Spark, the driver plans the work and the executors are the worker processes that run it. | [Ch 8 · Spark Architecture: Driver, Executors, Cluster Manager](chapters/chapter-08-spark-architecture-core/02-architecture-driver-executors-cluster-manager.md) |

## E

| Term | What it means | First taught in |
|---|---|---|
| **Embedding** | A list of numbers that stands for the meaning of a piece of text, so similar texts get similar numbers. | [Ch 21 · LLM Basics: Tokens, Prompts, Embeddings](chapters/chapter-21-ai-for-data-engineers/01-llm-basics-tokens-prompts-embeddings.md) |
| **Error budget** | How much failure an SLO allows in a period, e.g. 43 minutes of downtime a month at 99.9%. | [Ch 26 · SLA vs SLO vs SLI, and Error Budgets](chapters/chapter-26-non-functional-requirements/04-sla-slo-sli-error-budgets.md) |
| **ETL / ELT** | Extract, transform, load: clean data before loading it. ELT loads raw data first and transforms it inside the warehouse. | [Ch 4 · Data Warehouse, Data Lake, Lakehouse & Architectures](chapters/chapter-04-data-modeling/03-warehouse-lake-lakehouse.md) |
| **Exactly-once** | Each record affects the result one time only, even after retries or crashes. | [Ch 13 · Delivery Semantics: At-most-once, At-least-once, Exactly-once](chapters/chapter-13-kafka-event-streaming/06-delivery-semantics-exactly-once.md) |
| **explode** | A Spark function that turns each element of an array into its own row. | [Ch 10 · explode, explode_outer, posexplode, inline](chapters/chapter-10-semi-structured-complex-data/05-explode-family.md) |

## F

| Term | What it means | First taught in |
|---|---|---|
| **Fact table** | A table of events or measurements (orders, clicks) with numbers to add up and keys to dimensions. | [Ch 4 · Fact Tables](chapters/chapter-04-data-modeling/05-fact-tables.md) |
| **Feature store** | A shared store of ready-made model inputs (features), served the same way for training and for live predictions. | [Ch 21 · Feature Stores and MLOps Awareness (MLflow) ➕](chapters/chapter-21-ai-for-data-engineers/08-feature-stores-and-mlops.md) |
| **foreachBatch** | A Structured Streaming hook that hands you each micro-batch as a normal DataFrame, e.g. to MERGE it into a table. | [Ch 14 · `foreachBatch`: MERGE a Stream into Delta](chapters/chapter-14-structured-streaming-cdc/09-foreachbatch-merge.md) |

## G

| Term | What it means | First taught in |
|---|---|---|
| **Grain** | What one row of a fact table means, e.g. one order line. | [Ch 4 · Fact Tables](chapters/chapter-04-data-modeling/05-fact-tables.md) |

## H

| Term | What it means | First taught in |
|---|---|---|
| **HDFS** | Hadoop's file system: it splits big files into blocks and stores copies on many machines. | [Ch 5 · HDFS, the Hadoop Distributed File System](chapters/chapter-05-big-data-hadoop-hive/05-hdfs.md) |
| **Higher-order functions** | Spark SQL functions such as transform and filter that take a small function and apply it to every array element. | [Ch 10 · Higher-Order Functions: transform, filter, exists, aggregate](chapters/chapter-10-semi-structured-complex-data/08-higher-order-functions.md) |
| **Hive metastore** | A database of table names, columns and file locations that lets SQL engines treat files as tables. | [Ch 5 · Hive architecture and the Metastore](chapters/chapter-05-big-data-hadoop-hive/09-hive-architecture-and-metastore.md) |

## I

| Term | What it means | First taught in |
|---|---|---|
| **Iceberg** | An open table format like Delta Lake, widely supported across engines. | [Ch 7 · Apache Iceberg, Apache Hudi, and Choosing a Table Format](chapters/chapter-07-lakehouse-delta-lake/14-iceberg-hudi-and-choosing-a-format.md) |
| **Idempotency** | Running the same job twice gives the same result as running it once, so reruns are safe. | [Ch 16 · Backfills and Idempotent Tasks](chapters/chapter-16-airflow-orchestration/09-backfills-idempotency.md) |
| **Index** | A lookup structure that lets a database find rows without reading the whole table. | [Ch 1 · Indexes & Query Performance](chapters/chapter-01-sql/14-indexes-and-performance.md) |
| **ISR (in-sync replicas)** | The copies of a Kafka partition that are fully caught up with the leader. | [Ch 13 · Replication, Leaders and Followers, ISR, acks](chapters/chapter-13-kafka-event-streaming/04-replication-leaders-isr.md) |

## J

| Term | What it means | First taught in |
|---|---|---|
| **Join** | Combining rows from two tables where a key matches. | [Ch 1 · Joins](chapters/chapter-01-sql/08-joins.md) |

## K

| Term | What it means | First taught in |
|---|---|---|
| **Kafka** | A distributed log: producers append events to topics and consumers read them in order, at their own pace. | [Ch 13 · Brokers, Topics, Partitions, Offsets](chapters/chapter-13-kafka-event-streaming/02-brokers-topics-partitions-offsets.md) |
| **Kafka Connect** | A Kafka framework for moving data in and out of Kafka with ready-made connectors instead of custom code. | [Ch 13 · Kafka Connect: Source and Sink Connectors](chapters/chapter-13-kafka-event-streaming/09-kafka-connect.md) |
| **KRaft** | Kafka's built-in way of managing cluster metadata, which replaced ZooKeeper. | [Ch 13 · KRaft: Kafka Without ZooKeeper](chapters/chapter-13-kafka-event-streaming/10-kraft.md) |

## L

| Term | What it means | First taught in |
|---|---|---|
| **Lakehouse** | A data lake with table formats (Delta, Iceberg) on top, so one copy of data serves both BI and data science. | [Ch 4 · Data Warehouse, Data Lake, Lakehouse & Architectures](chapters/chapter-04-data-modeling/03-warehouse-lake-lakehouse.md) |
| **Lambda and Kappa** | Lambda runs a batch path and a streaming path side by side; Kappa uses a single streaming path for both. | [Ch 25 · Lambda vs Kappa vs Lakehouse](chapters/chapter-25-architecture-patterns/01-lambda-kappa-lakehouse.md) |
| **Late data** | Events that arrive after the time window they belong to has already been processed. | [Ch 14 · Watermarking and Late Data](chapters/chapter-14-structured-streaming-cdc/06-watermarks-late-data.md) |
| **Lazy evaluation** | Spark only records transformations; nothing runs until an action (like count or write) asks for a result. | [Ch 8 · Lazy Evaluation, Transformations, Actions and the DAG](chapters/chapter-08-spark-architecture-core/04-lazy-evaluation-and-the-dag.md) |
| **Lineage** | A map of where each dataset comes from and what is built from it. | [Ch 20 · Data Catalogs and Lineage](chapters/chapter-20-data-quality-governance-observability/05-catalogs-and-lineage.md) |
| **Liquid clustering** | A Delta Lake layout that keeps rows with similar key values in the same files, and can be changed later, replacing fixed partitions. | [Ch 7 · Liquid Clustering, Change Data Feed and Deletion Vectors](chapters/chapter-07-lakehouse-delta-lake/11-liquid-clustering-cdf-deletion-vectors.md) |
| **LLM** | Large language model: an AI model that reads and writes text. | [Ch 21 · LLM Basics: Tokens, Prompts, Embeddings](chapters/chapter-21-ai-for-data-engineers/01-llm-basics-tokens-prompts-embeddings.md) |

## M

| Term | What it means | First taught in |
|---|---|---|
| **Managed vs external table** | Dropping a managed table deletes its files; dropping an external table deletes only the table definition. | [Ch 5 · Managed vs external tables](chapters/chapter-05-big-data-hadoop-hive/11-managed-vs-external-tables.md) |
| **MapReduce** | Hadoop's original processing model: map each record to key-value pairs, shuffle by key, then reduce each group. | [Ch 5 · MapReduce](chapters/chapter-05-big-data-hadoop-hive/06-mapreduce.md) |
| **Materialization (dbt)** | How dbt builds a model: as a view, a table, an incremental table or an ephemeral CTE. | [Ch 17 · Materializations: view, table, incremental, ephemeral](chapters/chapter-17-dbt-cloud-warehouses/05-materializations.md) |
| **MCP (Model Context Protocol)** | A standard way for AI assistants to call tools and read data through a server you control. | [Ch 36 · MCP Servers Over Your Data](chapters/chapter-36-ai-era-data-engineering/06-mcp-servers-over-data.md) |
| **Medallion architecture** | Organising a lakehouse into bronze (raw), silver (cleaned) and gold (business-ready) layers. | [Ch 7 · Medallion Architecture: Bronze → Silver → Gold](chapters/chapter-07-lakehouse-delta-lake/13-medallion-architecture.md) |
| **MERGE (upsert)** | One SQL statement that updates matching rows and inserts new ones. | [Ch 1 · DDL, DML, MERGE & Permissions](chapters/chapter-01-sql/12-ddl-dml-merge.md) |
| **Micro-batch** | Structured Streaming's model: it treats a stream as a series of small batch jobs, run every few seconds. | [Ch 14 · The Micro-batch Model, `readStream` / `writeStream`](chapters/chapter-14-structured-streaming-cdc/01-micro-batch-model.md) |

## N

| Term | What it means | First taught in |
|---|---|---|
| **Narrow vs wide transformation** | Narrow steps (filter, select) work within one partition; wide steps (groupBy, join) need data from other partitions, which means a shuffle. | [Ch 8 · Jobs, Stages, Tasks, and Narrow vs Wide Transformations](chapters/chapter-08-spark-architecture-core/05-jobs-stages-tasks-narrow-vs-wide.md) |
| **Normalization** | Splitting data into related tables so each fact is stored once, which avoids update mistakes. | [Ch 4 · ER Modeling & Normalization](chapters/chapter-04-data-modeling/02-er-modeling-and-normalization.md) |
| **NULL** | SQL's marker for a missing or unknown value; it is not zero and not an empty string. | [Ch 1 · NULL Handling](chapters/chapter-01-sql/05-null-handling.md) |

## O

| Term | What it means | First taught in |
|---|---|---|
| **OBT (One Big Table)** | A single wide table that is pre-joined for easy, fast querying. | [Ch 4 · One Big Table (OBT) & the Modern Modeling Stack](chapters/chapter-04-data-modeling/10-obt-and-modern-modeling.md) |
| **Offset** | A message's position number in a Kafka partition; a consumer stores its offset to know where to continue. | [Ch 13 · Brokers, Topics, Partitions, Offsets](chapters/chapter-13-kafka-event-streaming/02-brokers-topics-partitions-offsets.md) |
| **OOM (out of memory)** | A process needed more memory than it was given and crashed; common for Spark executors. | [Ch 11 · Executor Memory, Cores, Overhead, and OOM Errors](chapters/chapter-11-spark-performance-tuning/08-executor-memory-and-oom.md) |
| **OPTIMIZE / Z-ORDER** | Delta commands that combine small files into bigger ones and sort data so queries can skip files. | [Ch 7 · OPTIMIZE, ZORDER and VACUUM](chapters/chapter-07-lakehouse-delta-lake/10-optimize-zorder-vacuum.md) |
| **Output mode** | What a streaming query writes on each trigger: only new rows (append), all rows (complete) or changed rows (update). | [Ch 14 · Output Modes: Append, Update, Complete](chapters/chapter-14-structured-streaming-cdc/03-output-modes.md) |

## P

| Term | What it means | First taught in |
|---|---|---|
| **Pandas UDF** | A Python function Spark runs on whole batches of rows with Apache Arrow, much faster than a row-by-row UDF. | [Ch 9 · UDFs vs pandas UDFs vs Built-in Functions](chapters/chapter-09-spark-dataframes-sql/13-udfs-vs-pandas-udfs-vs-builtins.md) |
| **Parquet** | A compressed, columnar file format; the default for analytics data. | [Ch 7 · Inside a Parquet File](chapters/chapter-07-lakehouse-delta-lake/03-parquet-internals.md) |
| **Partition (Kafka)** | An ordered slice of a topic. Partitions let several consumers read a topic in parallel. | [Ch 13 · Brokers, Topics, Partitions, Offsets](chapters/chapter-13-kafka-event-streaming/02-brokers-topics-partitions-offsets.md) |
| **Partition (Spark)** | A chunk of a DataFrame's rows; each task works on one partition. | [Ch 8 · RDDs, Partitions and Lineage](chapters/chapter-08-spark-architecture-core/08-rdds-and-partitions.md) |
| **Partition (table)** | Storing a table in folders by a column's value (e.g. by date) so queries can skip whole folders. | [Ch 5 · Partitioning and bucketing](chapters/chapter-05-big-data-hadoop-hive/12-partitioning-and-bucketing.md) |
| **Partition key** | The value that decides which partition a record goes to, which also decides its ordering. | [Ch 13 · Partition Keys and Ordering Guarantees](chapters/chapter-13-kafka-event-streaming/07-partition-keys-and-ordering.md) |
| **Physical plan** | The exact steps Spark will run for a query, shown by explain(). | [Ch 11 · Reading Physical Plans (`explain()`)](chapters/chapter-11-spark-performance-tuning/02-reading-physical-plans.md) |
| **PII** | Personally identifiable information, such as names, emails and phone numbers, which must be protected. | [Ch 20 · PII Handling: Masking, Hashing, Tokenisation, Encryption](chapters/chapter-20-data-quality-governance-observability/06-pii-handling.md) |
| **Predicate pushdown** | Sending a filter down to the file or database so less data is read in the first place. | [Ch 11 · Predicate Pushdown, Column Pruning, Partition Pruning, Dynamic Partition Pruning](chapters/chapter-11-spark-performance-tuning/10-pushdown-and-pruning.md) |

## R

| Term | What it means | First taught in |
|---|---|---|
| **RAG (Retrieval-Augmented Generation)** | Finding the relevant documents first and giving them to an LLM, so its answer is based on your data. | [Ch 21 · RAG Architecture](chapters/chapter-21-ai-for-data-engineers/02-rag-architecture.md) |
| **RDD** | Spark's original low-level dataset API; DataFrames are built on top of it. | [Ch 8 · RDDs, Partitions and Lineage](chapters/chapter-08-spark-architecture-core/08-rdds-and-partitions.md) |
| **Replication factor** | How many copies of each piece of data a system keeps on different machines. | [Ch 13 · Replication, Leaders and Followers, ISR, acks](chapters/chapter-13-kafka-event-streaming/04-replication-leaders-isr.md) |
| **Reverse ETL** | Copying modeled data from the warehouse back into business tools such as a CRM. | [Ch 25 · Sharing Data, Reverse ETL, APIs and Feature Serving](chapters/chapter-25-architecture-patterns/11-sharing-reverse-etl-feature-serving.md) |
| **RLS (row-level security)** | Rules that show each user only the rows they are allowed to see. | [Ch 6 · Permissions, row filters, masks and lineage](chapters/chapter-06-databricks-platform/12-permissions-row-filters-masks-lineage.md) |
| **RPO / RTO** | RPO: how much data you can afford to lose after a disaster. RTO: how long you can afford to be down. | [Ch 26 · Disaster Recovery: RPO and RTO](chapters/chapter-26-non-functional-requirements/06-disaster-recovery-rpo-rto.md) |

## S

| Term | What it means | First taught in |
|---|---|---|
| **Salting** | Adding a random number to a hot key so its rows spread over many partitions, to fix skew. | [Ch 11 · Fixing Skew: Salting, AQE Skew Join, Broadcast](chapters/chapter-11-spark-performance-tuning/06-fixing-skew-salting-aqe.md) |
| **SCD (Slowly Changing Dimension)** | Ways to handle changes in dimension data. Type 1 overwrites the old value; Type 2 adds a new row and keeps the history. | [Ch 4 · Slowly Changing Dimensions (SCD)](chapters/chapter-04-data-modeling/07-slowly-changing-dimensions.md) |
| **Schema** | The list of columns and their data types. | [Ch 9 · Creating DataFrames and Defining Schemas](chapters/chapter-09-spark-dataframes-sql/01-creating-dataframes-and-schemas.md) |
| **Schema evolution** | Letting a table's schema change over time, e.g. adding a column, without breaking it. | [Ch 7 · Schema Enforcement and Schema Evolution](chapters/chapter-07-lakehouse-delta-lake/09-schema-enforcement-and-evolution.md) |
| **Schema registry** | A service that stores message schemas and checks that producers and consumers stay compatible. | [Ch 13 · Schema Registry, Avro and Protobuf](chapters/chapter-13-kafka-event-streaming/08-schema-registry-avro-protobuf.md) |
| **Semantic layer** | One shared place that defines business metrics (e.g. revenue) so every tool calculates them the same way. | [Ch 25 · Semantic Layer / Metrics Layer](chapters/chapter-25-architecture-patterns/09-semantic-layer.md) |
| **Sensor** | An Airflow task that waits for something to happen, such as a file landing. | [Ch 16 · Sensors and Deferrable Operators](chapters/chapter-16-airflow-orchestration/05-sensors-deferrable.md) |
| **Shuffle** | Moving data between executors so rows with the same key end up together. It is slow, so plans try to avoid it. | [Ch 8 · Jobs, Stages, Tasks, and Narrow vs Wide Transformations](chapters/chapter-08-spark-architecture-core/05-jobs-stages-tasks-narrow-vs-wide.md) |
| **Skew** | One key has far more rows than the others, so one task runs much longer than the rest. | [Ch 11 · Detecting Data Skew](chapters/chapter-11-spark-performance-tuning/05-detecting-skew.md) |
| **SLA / SLO / SLI** | SLI: what you measure (e.g. freshness). SLO: the target for it. SLA: the promise made to users, often with penalties. | [Ch 26 · SLA vs SLO vs SLI, and Error Budgets](chapters/chapter-26-non-functional-requirements/04-sla-slo-sli-error-budgets.md) |
| **Small files problem** | Thousands of tiny files make reads slow because opening each file costs time. | [Ch 7 · Partitioning and the Small-File Problem ⭐ 🎓](chapters/chapter-07-lakehouse-delta-lake/12-partitioning-and-small-files.md) |
| **Snapshot (dbt)** | A dbt feature that records how rows change over time, giving you SCD Type 2 history. | [Ch 17 · Snapshots (SCD Type 2)](chapters/chapter-17-dbt-cloud-warehouses/07-snapshots.md) |
| **Spark** | An engine that processes large datasets in parallel across many machines. | [Ch 8 · Why Spark?](chapters/chapter-08-spark-architecture-core/01-why-spark.md) |
| **Spill** | When Spark runs short of memory it writes data to disk temporarily, which slows the job down. | [Ch 11 · cache vs persist, Storage Levels, and Spill](chapters/chapter-11-spark-performance-tuning/09-cache-persist-spill.md) |
| **Stage / task** | Spark splits a job into stages at each shuffle; each stage runs one task per partition. | [Ch 8 · Jobs, Stages, Tasks, and Narrow vs Wide Transformations](chapters/chapter-08-spark-architecture-core/05-jobs-stages-tasks-narrow-vs-wide.md) |
| **Star schema** | A fact table in the middle joined to dimension tables around it. | [Ch 4 · Dimensional Modeling Basics](chapters/chapter-04-data-modeling/04-dimensional-modeling-basics.md) |
| **Surrogate key** | A made-up ID (e.g. 1, 2, 3) used as a dimension's key instead of the business ID. | [Ch 4 · Dimension Tables](chapters/chapter-04-data-modeling/06-dimension-tables.md) |

## T

| Term | What it means | First taught in |
|---|---|---|
| **Table format** | A layer of metadata over data files that turns a folder of files into a real table (Delta, Iceberg, Hudi). | [Ch 7 · Why Table Formats Exist](chapters/chapter-07-lakehouse-delta-lake/05-why-table-formats.md) |
| **Terraform** | A tool to create cloud resources from code files, so setups are repeatable and reviewed. | [Ch 19 · Terraform Basics: Providers, Resources, State](chapters/chapter-19-devops-for-data/06-terraform-basics.md) |
| **Time travel** | Querying a table as it was at an earlier version or time. | [Ch 7 · Time Travel and RESTORE](chapters/chapter-07-lakehouse-delta-lake/07-time-travel-and-restore.md) |
| **Topic** | A named stream of messages in Kafka. | [Ch 13 · Brokers, Topics, Partitions, Offsets](chapters/chapter-13-kafka-event-streaming/02-brokers-topics-partitions-offsets.md) |
| **Transaction log** | Delta Lake's ordered list of commits (_delta_log) that records every change to a table. | [Ch 7 · The Transaction Log and ACID](chapters/chapter-07-lakehouse-delta-lake/06-transaction-log-and-acid.md) |
| **Trigger (streaming)** | How often a streaming query runs a micro-batch. | [Ch 14 · Triggers: Default, processingTime, availableNow, once](chapters/chapter-14-structured-streaming-cdc/04-triggers.md) |

## U

| Term | What it means | First taught in |
|---|---|---|
| **UDF (user-defined function)** | Your own function used inside Spark or SQL. Built-in functions are usually faster. | [Ch 9 · UDFs vs pandas UDFs vs Built-in Functions](chapters/chapter-09-spark-dataframes-sql/13-udfs-vs-pandas-udfs-vs-builtins.md) |
| **Unity Catalog** | Databricks' governance layer: one place for tables, permissions and lineage, with three-part names catalog.schema.table. | [Ch 6 · Unity Catalog: the namespace and volumes](chapters/chapter-06-databricks-platform/10-unity-catalog-namespace-and-volumes.md) |

## V

| Term | What it means | First taught in |
|---|---|---|
| **VACUUM** | A Delta command that deletes old data files that no version still needs; time travel past that point stops working. | [Ch 7 · OPTIMIZE, ZORDER and VACUUM](chapters/chapter-07-lakehouse-delta-lake/10-optimize-zorder-vacuum.md) |
| **VARIANT** | A column type that stores semi-structured data such as JSON efficiently and lets you query inside it. | [Ch 10 · from_json, to_json, get_json_object, and the VARIANT Type](chapters/chapter-10-semi-structured-complex-data/07-json-functions-and-variant.md) |
| **Vector database** | A database that stores embeddings and finds the ones most similar to a query. | [Ch 21 · Vector Databases: FAISS, pgvector, Pinecone, Databricks Vector Search](chapters/chapter-21-ai-for-data-engineers/05-vector-databases.md) |

## W

| Term | What it means | First taught in |
|---|---|---|
| **Watermark** | How long a stream waits for late events before it treats a time window as final. | [Ch 14 · Watermarking and Late Data](chapters/chapter-14-structured-streaming-cdc/06-watermarks-late-data.md) |
| **Window function** | A SQL function that calculates over a group of related rows (e.g. a running total) without collapsing them into one row. | [Ch 1 · Window Functions](chapters/chapter-01-sql/10-window-functions.md) |

## X

| Term | What it means | First taught in |
|---|---|---|
| **XCom** | Airflow's way of passing small values from one task to another. | [Ch 16 · XComs, Variables and Connections](chapters/chapter-16-airflow-orchestration/04-xcom-variables-connections.md) |

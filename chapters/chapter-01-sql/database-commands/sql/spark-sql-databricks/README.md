# Spark SQL / Databricks — Architecture, Configuration & Efficiency Guide

> Commands reference: [../spark-sql-databricks.md](../spark-sql-databricks.md)
> Versions covered: Apache Spark 3.5 (LTS line) and 4.0–4.2 in depth; Spark 4.3 (released 2026-10-30) noted where it matters · Databricks Runtime 15.4 LTS, 16.4 LTS, 17.3 LTS, 18 LTS (Spark 4.1) and 19 (Spark 4.3) · Delta Lake 3.x (Spark 3.5) and 4.x (Spark 4.x)
> Editions / services: open-source Apache Spark (Apache License 2.0) on YARN, Kubernetes or standalone · Databricks on AWS, Azure and Google Cloud: classic compute (all-purpose and jobs), serverless compute for notebooks / jobs / pipelines, Databricks SQL warehouses (serverless, pro, classic), Unity Catalog
> Last verified: 2026-12-15

**How to read this guide.** The command file ([../spark-sql-databricks.md](../spark-sql-databricks.md)) shows *how to write* Spark SQL and Delta commands. This guide shows *how to run the engine well*: how it is built, which settings matter, and how to get the most work from the fewest DBUs and VM hours. This is a **multi-product guide**. Wherever open-source Spark and Databricks behave differently, they get separate rows or sub-sections, marked **[OSS]** and **[DBX]**. Never copy a Databricks-only setting (anything named `spark.databricks.*`) into an open-source cluster: it is silently ignored there.

The live session is always the final source of truth for a setting:

```sql
-- Any Spark SQL session (OSS or Databricks cluster / notebook)
SET spark.sql.shuffle.partitions;          -- current value of one setting
SET -v;                                    -- every SQL setting with its doc string
SET spark.sql.shuffle.partitions = auto;   -- session-level change ([DBX] 'auto'; [OSS] use a number)
RESET spark.sql.shuffle.partitions;        -- back to the cluster value
```

```python
spark.conf.get("spark.sql.adaptive.enabled")
spark.sparkContext.getConf().getAll()     # [OSS / classic DBX] cluster-level (static) settings
```

**Change scope in this guide.** Spark has two kinds of settings, and the difference decides how a change takes effect:

| Scope label | Meaning | How to change |
|---|---|---|
| `session-level` | Runtime SQL config. Can be changed per session / per query | `SET key = value` / `spark.conf.set()` |
| `restart` | Static or core config, read when the SparkContext (driver) starts | `spark-defaults.conf`, `spark-submit --conf`, cluster "Spark config" box, then restart the application or cluster |
| `table-level` | Delta table property, stored in the table's transaction log | `ALTER TABLE … SET TBLPROPERTIES` |
| `managed-service only` | Set through the Databricks UI / API / Terraform, not a Spark config | Workspace UI, REST API, Terraform, bundles |
| `not configurable (managed)` | Fixed by Databricks on serverless compute and SQL warehouses | — |

**Version note.** Spark 4.0 (May 2025) made ANSI SQL mode the default, dropped Scala 2.12 and requires Java 17 or 21. Spark 4.0 reached end of support on 2026-11-23, so for open-source clusters the conservative choices today are **Spark 3.5** (the long-term line, supported to 2027-11-30) for existing estates and **Spark 4.1 or 4.2** for new ones. On Databricks, pick an **LTS runtime**: 17.3 LTS (Spark 4.0) or 18 LTS (Spark 4.1, supported to 2029-06-10). Databricks LTS runtimes get three years of support. Serverless compute and SQL warehouses are versionless: Databricks upgrades them for you.

---

## ⚡ Efficiency at a Glance

| Lever | What it saves | Type | Where configured | Section |
|---|---|---|---|---|
| **Auto-termination** on all-purpose clusters (e.g. 15–30 min for dev) | VM + DBU cost of clusters left running overnight; the single largest waste on most Databricks bills | Managed-service only | Cluster UI / `autotermination_minutes` / compute policy | [H](#h-resource-utilization--cost-optimization) |
| **Jobs compute (or serverless jobs) instead of all-purpose** for scheduled work | Jobs compute has a much lower DBU rate than all-purpose and terminates when the job ends | Managed-service only | Job definition (`job_clusters`, `environments`) | [H](#h-resource-utilization--cost-optimization) |
| **SQL warehouse auto stop** (serverless: 5 min in UI, 1 min via API) | Idle warehouse DBUs between BI queries | Managed-service only | Warehouse settings / SQL Warehouses API | [D](#d-connection-management--pooling), [H](#h-resource-utilization--cost-optimization) |
| **Serverless SQL warehouse** with min 1 / max N clusters | Pays only while queries run; starts in seconds so short auto stop is practical; IWM scales for concurrency | Managed-service only | Warehouse settings | [D](#d-connection-management--pooling), [G](#g-scalability--high-availability) |
| **Compute policies** (max workers, allowed node types, forced auto-termination, tags) | Over-sized and never-terminating clusters created by users | Managed-service only | Admin → Compute policies (JSON) | [H](#h-resource-utilization--cost-optimization) |
| **Adaptive Query Execution (AQE)** + `spark.sql.shuffle.partitions=auto` [DBX] | Tiny-task overhead from 200 fixed shuffle partitions; skew stragglers; wrong join strategies | Native (on by default since Spark 3.2) | Spark config / `SET` | [C](#c-configuration-reference), [F](#f-performance-tuning) |
| **Dynamic allocation** [OSS] / **cluster autoscaling** [DBX] | Executors / workers that sit idle between stages or jobs | Native / Managed-service only | `spark.dynamicAllocation.*` / cluster `autoscale` | [C](#c-configuration-reference), [H](#h-resource-utilization--cost-optimization) |
| **Spot / preemptible workers** with on-demand driver | 60–90 % off worker VM cost for fault-tolerant batch (driver stays on-demand) | Managed-service only (cloud) | `aws_attributes` / `azure_attributes` / `gcp_attributes` | [H](#h-resource-utilization--cost-optimization) |
| **Photon** | CPU time per query on scan-, join- and aggregation-heavy SQL; often fewer VM-hours even at a higher DBU rate | Native (paid edition / license), Databricks only | Cluster `runtime_engine: PHOTON`; on by default in SQL warehouses and serverless | [E](#e-caching--resource-optimization), [F](#f-performance-tuning) |
| **Liquid clustering** (`CLUSTER BY` / `CLUSTER BY AUTO`) | Bytes scanned (data skipping) without the small-file and skew problems of over-partitioning | Native (Delta Lake; AUTO is Databricks-managed) | Table DDL | [F](#f-performance-tuning) |
| **Predictive optimization** (auto OPTIMIZE / VACUUM / ANALYZE) | Engineer time and wasted maintenance runs on tables that do not need them; storage from unvacuumed files | Managed-service only (UC managed tables) | `ALTER CATALOG/SCHEMA/TABLE … ENABLE PREDICTIVE OPTIMIZATION` | [K](#k-maintenance--administration) |
| **VACUUM** + sane `delta.deletedFileRetentionDuration` | Cloud storage for files no table version references | Native (Delta Lake) | `VACUUM`, table property | [H](#h-resource-utilization--cost-optimization), [K](#k-maintenance--administration) |
| **OPTIMIZE / optimized writes / auto compaction** | Small files: per-file open cost, listing cost, task overhead on every read | Native (Delta Lake) | `OPTIMIZE`, `delta.autoOptimize.*` | [F](#f-performance-tuning) |
| **Disk cache** (Databricks I/O cache) on cache-accelerated workers | Repeated remote-storage reads of the same Parquet data | Native (Databricks) | `spark.databricks.io.cache.enabled` | [E](#e-caching--resource-optimization) |
| **Broadcast joins** (`autoBroadcastJoinThreshold`, `BROADCAST` hint) | Full shuffles of the large side when one side is small | Native | Spark config / hint | [F](#f-performance-tuning) |
| **Statement timeouts** (`STATEMENT_TIMEOUT` on warehouses) / **Query Watchdog** on clusters | Runaway queries that burn compute for hours | Native (Databricks) | Workspace SQL config / `spark.databricks.queryWatchdog.*` | [H](#h-resource-utilization--cost-optimization) |
| **System tables** (`system.billing.usage`, `system.compute.*`, `system.query.history`) + tags | Unattributed spend; lets you find the top 10 cost drivers | Managed-service only | SQL on `system.*` | [H](#h-resource-utilization--cost-optimization), [J](#j-monitoring--observability) |
| **Serverless jobs: standard performance mode** for nightly batch | Fewer DBUs than performance-optimized mode when start-up latency does not matter | Managed-service only | Job setting `performance_target` | [H](#h-resource-utilization--cost-optimization) |
| **Instance pools** (with min idle 0 for most pools) | Classic cluster start time without paying for idle VMs all day | Managed-service only | Pools UI / `instance_pool_id` | [H](#h-resource-utilization--cost-optimization) |
| **Kyuubi / Spark Thrift Server** [OSS] | One shared, long-lived Spark application serving many SQL users instead of one app (driver + executors) per user | External tool (OSS) / Native | `kyuubi-defaults.conf` / `start-thriftserver.sh` | [D](#d-connection-management--pooling) |

---

## Table of Contents

- [⚡ Efficiency at a Glance](#-efficiency-at-a-glance)
- [A. Architecture](#a-architecture)
- [B. Installation & Environment Configuration](#b-installation--environment-configuration)
- [C. Configuration Reference](#c-configuration-reference)
- [D. Connection Management & Pooling](#d-connection-management--pooling)
- [E. Caching & Resource Optimization](#e-caching--resource-optimization)
- [F. Performance Tuning](#f-performance-tuning)
- [G. Scalability & High Availability](#g-scalability--high-availability)
- [H. Resource Utilization & Cost Optimization](#h-resource-utilization--cost-optimization)
- [I. Security & Access Management](#i-security--access-management)
- [J. Monitoring & Observability](#j-monitoring--observability)
- [K. Maintenance & Administration](#k-maintenance--administration)
- [L. Extensions, Plugins & Ecosystem](#l-extensions-plugins--ecosystem)
- [M. Workload Profiles (Production-Ready Configurations)](#m-workload-profiles-production-ready-configurations)
- [N. Troubleshooting & Anti-Patterns](#n-troubleshooting--anti-patterns)
- [O. Quick Reference & Checklists](#o-quick-reference--checklists)
- [Sources](#sources)

---

## A. Architecture

### A.1 The big picture: an engine, not a database server

Spark SQL is not a database in the PostgreSQL sense. There is no always-on server process that owns the data files. Instead:

- **Storage** is separate: Parquet files in object storage (S3, ADLS Gen2, GCS) or HDFS, organised as tables by a **table format** (Delta Lake on Databricks; Delta, Iceberg or Hudi on OSS).
- **Metadata** lives in a **catalog**: the Hive Metastore (OSS, legacy Databricks) or **Unity Catalog** (Databricks; also an open-source project).
- **Compute** is a Spark *application*: one driver plus N executors that exist only while the application runs. You can start ten applications against the same tables, and stop all of them, without touching the data.

That separation is the root of almost every efficiency lever in this guide: compute can be sized per workload, scaled to zero, and run on cheap spot VMs, because nothing is lost when it goes away.

```mermaid
flowchart TB
    subgraph Clients
        NB[Notebook / spark-submit / PySpark]
        BI[BI tool / dbt / JDBC-ODBC]
        SC[Spark Connect client]
    end

    subgraph App["Spark application (one per cluster / session)"]
        DRV["Driver<br/>SparkSession · Catalyst optimizer<br/>DAG scheduler · task scheduler"]
        subgraph Workers
            E1["Executor 1<br/>task slots · unified memory<br/>local disk (shuffle, spill, disk cache)"]
            E2["Executor 2"]
            E3["Executor N"]
        end
        DRV -->|tasks| E1 & E2 & E3
        E1 <-->|shuffle| E2
        E2 <-->|shuffle| E3
    end

    CM["Cluster manager<br/>[OSS] YARN · Kubernetes · Standalone<br/>[DBX] Databricks control plane"]
    CAT["Catalog<br/>Hive Metastore / Unity Catalog"]
    OBJ[("Object storage<br/>Parquet data files + _delta_log/")]

    NB --> DRV
    SC -->|gRPC| DRV
    BI -->|"JDBC/ODBC<br/>(Thrift Server · Kyuubi · SQL warehouse)"| DRV
    DRV <--> CM
    DRV <-->|table metadata, grants| CAT
    E1 & E2 & E3 <-->|read / write files| OBJ
```

### A.2 Process model: driver, executors, tasks

| Component | What it is | Count | Failure impact |
|---|---|---|---|
| **Driver** | JVM that runs your `main` / notebook REPL, holds the `SparkSession`, builds the plan and schedules tasks | 1 per application | Application fails (single point of failure for that app) |
| **Executor** | JVM on a worker node that runs tasks and stores cached / shuffle data | 0–N (fixed, dynamic allocation, or autoscaling) | Its tasks are re-run elsewhere; lost shuffle files are recomputed |
| **Task** | Unit of work on one data partition, running on one core ("slot") | One per partition per stage | Retried up to `spark.task.maxFailures` (default 4) times |
| **Stage** | Set of tasks that can run without a shuffle | Split at every shuffle (`Exchange`) | Re-run from the last complete shuffle |
| **Job** | Triggered by an action (`count`, `write`, `collect`, a SQL statement) | Many per application | — |

Parallelism = number of executor cores in total. A cluster with 8 workers × 16 cores runs at most 128 tasks at once. A stage with 2,000 partitions runs in about 16 "waves".

**[DBX]** On classic Databricks compute, each worker VM runs **one executor** that uses the whole VM. You size by choosing the VM type and worker count, not `spark.executor.cores`/`memory`. On serverless compute and SQL warehouses you do not see executors at all.

### A.3 Storage: Parquet + a table format

- **Data files**: columnar Parquet (compressed with Snappy by default in OSS Spark; Databricks defaults vary by runtime ⚠️ VERIFY current Databricks default codec for new Delta tables). Each file holds row groups; each column chunk stores min/max stats used for skipping.
- **Delta Lake transaction log**: the `_delta_log/` folder holds one JSON commit file per table version (`00000000000000000042.json`), plus periodic Parquet **checkpoints**. A reader lists the log, finds the latest checkpoint, replays later commits, and gets the exact set of live files. This is what gives ACID, time travel and `MERGE` on plain object storage.
- **Deletion vectors**: instead of rewriting a whole Parquet file for a `DELETE`/`UPDATE`/`MERGE` that touches a few rows, Delta writes a small bitmap that marks rows as deleted. Files are physically rewritten later by `OPTIMIZE` or `REORG TABLE … APPLY (PURGE)`.
- **Statistics**: Delta collects min/max/null counts for the first 32 columns by default (`delta.dataSkippingNumIndexedCols = 32`) and stores them in the log, so file skipping does not need to open the files.

### A.4 Write path (Delta)

1. Driver plans the write; executors write new Parquet files to the table path (the files are invisible to readers).
2. Driver tries to commit by writing the next log file `N+1.json` with an atomic put-if-absent.
3. If another writer already wrote `N+1`, the driver checks for a **logical conflict** (optimistic concurrency). Blind appends rarely conflict; two `MERGE`s touching the same files do, and one fails with `ConcurrentAppendException` / `ConcurrentUpdateException`.
4. Every 10 commits (OSS default checkpoint interval ⚠️ VERIFY Databricks value) a checkpoint is written so readers do not replay thousands of JSON files.
5. Old files stay on storage until `VACUUM` removes the ones no version within the retention window needs.

### A.5 Read path and query lifecycle

```
SQL text / DataFrame
  → Parser             → unresolved logical plan
  → Analyzer           → resolved logical plan (catalog lookup: tables, columns, functions, grants)
  → Catalyst optimizer → optimized logical plan (predicate pushdown, column pruning,
                          constant folding, join reordering when CBO is on)
  → Physical planning  → physical plan (join strategy: broadcast / sort-merge / shuffle-hash)
  → Code generation    → whole-stage Java codegen  ([DBX] or Photon native C++ vectorized operators)
  → Execution          → stages split at Exchanges; AQE re-optimizes after each shuffle
                          (coalesce partitions, switch to broadcast, split skewed partitions)
```

File-level pruning happens in several layers: partition pruning (directory level) → Delta data skipping (min/max per file from the log) → Parquet row-group skipping → [DBX] dynamic file pruning at runtime from join keys.

### A.6 Memory areas (executor JVM)

```
Container / VM memory
├── Heap (spark.executor.memory)
│   ├── Reserved: 300 MiB (fixed)
│   ├── Unified memory = (heap − 300 MiB) × spark.memory.fraction (0.6)
│   │   ├── Execution (shuffles, joins, sorts, aggregations) — can borrow from storage
│   │   └── Storage (cache, broadcast) — spark.memory.storageFraction (0.5) is protected from eviction
│   └── User memory (≈ 40 %): your objects, UDF data structures, Spark internal metadata
├── Overhead (spark.executor.memoryOverhead): JVM native memory, thread stacks, Python workers
│   (default max(384 MiB, 0.10 × executor memory))
├── Off-heap (spark.memory.offHeap.size, only if enabled) — [DBX] Photon uses native memory here
└── PySpark worker memory (spark.executor.pyspark.memory, unset = unlimited, counts against container)
```

When execution memory runs out, Spark **spills** to local disk (slower, but it survives). When the container limit is exceeded (usually overhead, from Python UDFs or Arrow batches), YARN / Kubernetes kills the executor ("Container killed … exceeding memory limits", exit code 137).

### A.7 I/O model

- Reads and writes go to **object storage over HTTPS**. There are no local data files to "fsync"; durability comes from the object store and the Delta commit protocol.
- **Local disk** on each worker is used for shuffle files, spills and (Databricks) the disk cache. NVMe instance storage makes all three faster.
- Object stores have per-request cost and latency: many small files means many `GET`/`LIST` calls, which costs money and time. Target data files are roughly 100 MB–1 GB.

### A.8 Index structures

Spark has **no B-tree indexes**. Its equivalents are layout techniques that let it skip files:

| Technique | Granularity | Type | Notes |
|---|---|---|---|
| Partitioning (`PARTITIONED BY`) | Directory | Native | Good only for low-cardinality columns with ≥ ~1 GB per partition |
| Delta data skipping (min/max stats) | File | Native (Delta) | Automatic for first 32 columns; order columns so filter columns are inside that set |
| Z-ORDER (`OPTIMIZE … ZORDER BY`) | File | Native (Delta) | Multi-column locality; rewrites the table on each run; superseded by liquid clustering |
| Liquid clustering (`CLUSTER BY`) | File | Native (Delta) | Incremental, keys can change without rewrite; not combinable with partitioning or Z-ORDER |
| Bloom filter indexes | File | Native (Databricks) | Legacy; Databricks recommends predictive I/O / liquid clustering instead ⚠️ VERIFY current status |
| Parquet row-group stats | Row group | Native | Automatic |
| Bucketing (`CLUSTERED BY … INTO n BUCKETS`) | File (hash) | Native (OSS, Hive tables) | Avoids shuffle on joins of tables bucketed the same way; **not supported on Delta tables** |

### A.9 Transactions, isolation and consistency

- **Delta Lake**: ACID per table. Default isolation is **WriteSerializable** (writes are serializable; reads see a snapshot). `Serializable` is available per table (`delta.isolationLevel`). There are no multi-table transactions in OSS Delta; Databricks has added multi-statement / multi-table transactions for Unity Catalog managed tables ⚠️ VERIFY GA status and runtime requirement before relying on them.
- **Plain Parquet / CSV tables** (no table format): no atomicity. A failed job can leave partial output.
- **Readers never block writers** and writers never block readers. Concurrency control is optimistic, at commit time.

### A.10 Replication and distribution model

- **Data distribution** is by file. Every executor can read any file; there is no data-to-node ownership as in Cassandra or Redshift.
- **Shuffle** redistributes rows between executors by key for joins and aggregations. It is the most expensive operation in Spark: it writes to local disk and moves data over the network.
- **Replication** is the object store's job (multi-AZ durability). Cross-region copies are done with Delta `DEEP CLONE`, Delta Sharing, or storage-level replication (see [G](#g-scalability--high-availability)).

### A.11 Deployment models

| Model | Product | Who manages compute | Notes |
|---|---|---|---|
| Local (`local[*]`) | OSS | You | Dev and tests; one JVM, driver = executor |
| Standalone cluster | OSS | You | Spark's own simple cluster manager |
| YARN | OSS (Hadoop, Amazon EMR, Cloudera, Dataproc) | You / cloud | Classic on-prem and EMR model |
| Kubernetes | OSS (native `k8s://` master; Kubeflow Spark Operator; Amazon EMR on EKS) | You | Pods per executor; needs shuffle strategy for dynamic allocation |
| Classic compute | Databricks | You choose VM types; Databricks provisions in **your** cloud account | All-purpose (interactive) and jobs compute |
| Serverless compute | Databricks | Databricks, in its account | Notebooks, jobs, Lakeflow Declarative Pipelines; versionless |
| SQL warehouses | Databricks | Databricks (serverless) or your account (pro/classic) | SQL-only endpoints for BI, dbt, SQL editor |

**Official docs:** [Spark cluster overview](https://spark.apache.org/docs/latest/cluster-overview.html) · [Spark SQL guide](https://spark.apache.org/docs/latest/sql-programming-guide.html) · [Spark memory management](https://spark.apache.org/docs/latest/tuning.html#memory-management-overview) · [Delta Lake transaction log protocol](https://github.com/delta-io/delta/blob/master/PROTOCOL.md) · [Databricks compute](https://docs.databricks.com/aws/en/compute/) · [Databricks Runtime release notes](https://docs.databricks.com/aws/en/release-notes/runtime) · [Delta isolation levels](https://docs.databricks.com/aws/en/optimizations/isolation-level)

---

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Product | Command / steps | Notes |
|---|---|---|---|
| pip (local dev) | OSS | `pip install "pyspark==4.1.*" "delta-spark==4.*"` | Needs Java 17 or 21 for Spark 4.x (Java 8/11/17 for 3.5) |
| Binary tarball | OSS | `curl -O https://dlcdn.apache.org/spark/spark-<version>/spark-<version>-bin-hadoop3.tgz && tar xzf spark-*.tgz` | Gives `spark-submit`, `spark-sql`, `pyspark`, `start-thriftserver.sh` |
| Docker | OSS | `docker run -it --rm apache/spark:<version> /opt/spark/bin/spark-sql` | Official `apache/spark` images; also `spark:<version>` Docker Official Image |
| Kubernetes (operator) | OSS | `helm repo add spark-operator https://kubeflow.github.io/spark-operator && helm install spark-operator spark-operator/spark-operator -n spark-operator --create-namespace` | Kubeflow Spark Operator (`SparkApplication` CRD); the Apache Spark Kubernetes Operator is a newer alternative ⚠️ VERIFY its maturity |
| Managed Hadoop | OSS (managed) | Amazon EMR / EMR Serverless, Google Dataproc / Dataproc Serverless, Azure HDInsight | EMR supports Spark 4.0.2 since 2026-05 |
| Databricks workspace | DBX | Account console → create workspace (or Terraform `databricks_mws_workspaces`) | Then create compute, warehouses, Unity Catalog metastore |
| Databricks CLI | DBX | `curl -fsSL https://raw.githubusercontent.com/databricks/setup-cli/main/install.sh \| sh` then `databricks auth login --host https://<workspace-host>` | Needed for bundles, scripts |
| Databricks Connect | DBX | `pip install "databricks-connect==<runtime-major.minor>.*"` | Run local IDE code on remote Databricks compute (Spark Connect under the hood) |

### B.2 Version management

- **[OSS]** Pin the exact Spark, Scala (2.13 for Spark 4.x) and Delta versions together. Delta Lake releases are built for one Spark minor line; mixing them fails at start-up with `NoSuchMethodError`/`ClassNotFoundException`.
- **[DBX]** Pin an **LTS** Databricks Runtime per job (`spark_version: "17.3.x-scala2.13"`). Use `-photon-` / ML variants as needed. Test the next LTS on a copy of the job before switching. Serverless and SQL warehouses are versionless; SQL warehouses offer a **Current** and a **Preview** channel (never use Preview for production).

| Databricks Runtime | Spark | Released | End of support |
|---|---|---|---|
| 19 | 4.3.0 | 2026-07-23 | Set when an LTS follows |
| 18 LTS | 4.1.0 | 2026-06-10 | 2029-06-10 |
| 17.3 LTS | 4.0.0 | 2025-10-22 | 2028-10-22 |
| 16.4 LTS | 3.5.2 | 2025-05-09 | 2028-05-09 |
| 15.4 LTS | 3.5.0 | 2024-08-19 | 2027-08-19 |
| 14.3 LTS | 3.5.0 | 2024-02-01 | 2027-02-01 |

### B.3 Config file locations

| What | [OSS] location | [DBX] location |
|---|---|---|
| Spark defaults | `$SPARK_HOME/conf/spark-defaults.conf` (or `$SPARK_CONF_DIR`) | Cluster → Advanced → **Spark config** (classic only); `spark_conf` in API/Terraform/bundles |
| Environment | `$SPARK_HOME/conf/spark-env.sh` | Cluster → Advanced → **Environment variables** (`spark_env_vars`) |
| Logging | `$SPARK_HOME/conf/log4j2.properties` (Log4j 2 since Spark 3.3) | Cluster log delivery to a volume / DBFS / cloud path |
| Metrics | `$SPARK_HOME/conf/metrics.properties` | Compute metrics UI; system tables |
| Hive metastore | `$SPARK_HOME/conf/hive-site.xml` | Unity Catalog (no file); legacy HMS via Spark config |
| Init scripts | — | Cluster-scoped init scripts stored in **Unity Catalog volumes** or workspace files (DBFS init scripts are deprecated) |
| SQL warehouse settings | — | Warehouse UI / `databricks warehouses` CLI; workspace-wide **SQL configuration parameters** in admin settings |

Precedence ([OSS]): values set in code (`SparkSession.builder.config`) > `spark-submit --conf` > `spark-defaults.conf`.

### B.4 Environment variables

| Variable | Product | Purpose |
|---|---|---|
| `SPARK_HOME`, `SPARK_CONF_DIR` | OSS | Install and config directory |
| `JAVA_HOME` | OSS | JDK 17/21 for Spark 4.x |
| `PYSPARK_PYTHON`, `PYSPARK_DRIVER_PYTHON` | OSS | Python interpreter for executors / driver |
| `SPARK_LOCAL_DIRS` | OSS | Shuffle and spill directories (overrides `spark.local.dir`; on YARN, YARN's local dirs win) |
| `HADOOP_CONF_DIR`, `YARN_CONF_DIR` | OSS | Point Spark at a Hadoop/YARN cluster |
| `DATABRICKS_HOST`, `DATABRICKS_TOKEN`, `DATABRICKS_CLIENT_ID`, `DATABRICKS_CLIENT_SECRET` | DBX | CLI / SDK / Databricks Connect auth (prefer OAuth client ID/secret for service principals over tokens) |
| `DATABRICKS_CONFIG_PROFILE` | DBX | Which `~/.databrickscfg` profile to use |

### B.5 Docker Compose example (local OSS Spark + Delta, dev / CI)

```yaml
# docker-compose.yml — a one-node Spark 4.1 with Delta, for practising the FoodRun examples
services:
  spark:
    image: apache/spark:<spark-4.1-tag>          # pick an official 4.1.x tag
    command: >
      /opt/spark/bin/spark-sql
        --packages io.delta:delta-spark_2.13:<delta-4.x-version>
        --conf spark.sql.extensions=io.delta.sql.DeltaSparkSessionExtension
        --conf spark.sql.catalog.spark_catalog=org.apache.spark.sql.delta.catalog.DeltaCatalog
        --conf spark.driver.memory=4g
        --conf spark.sql.shuffle.partitions=8
        --conf spark.sql.warehouse.dir=/data/warehouse
    stdin_open: true
    tty: true
    volumes:
      - ./data:/data
    ports:
      - "4040:4040"            # Spark UI
```

### B.6 Kubernetes notes (OSS)

- Use the **Kubeflow Spark Operator** (most used) or plain `spark-submit --master k8s://https://<api-server>`.
- Dynamic allocation on Kubernetes has no external shuffle service by default: enable `spark.dynamicAllocation.shuffleTracking.enabled=true` (keeps executors holding shuffle data alive) or use **decommissioning** with shuffle migration (`spark.decommission.enabled`, `spark.storage.decommission.shuffleBlocks.enabled`).
- Set requests and limits: `spark.kubernetes.executor.request.cores`, `spark.kubernetes.executor.limit.cores`. Memory limit = executor memory + overhead.
- Mount fast local volumes for `spark-local-dir-*` (emptyDir on NVMe, or `spark.kubernetes.executor.volumes.*`) or spills and shuffles hit the container's root filesystem.
- Spot nodes for executors, on-demand node pool for the driver (`spark.kubernetes.driver.podTemplateFile` with a node selector).

### B.7 Dev / staging / prod differences

| Aspect | Dev | Staging | Prod |
|---|---|---|---|
| [DBX] compute | Personal all-purpose or serverless notebook, auto-terminate 15–30 min | Jobs compute / serverless, same config as prod at smaller scale | Jobs compute or serverless jobs, LTS runtime pinned |
| Data | Sample / cloned (`SHALLOW CLONE`) | Recent copy or shallow clone of prod | Real |
| Catalog | `dev` catalog | `staging` catalog | `prod` catalog, write access only for service principals |
| Deploy | Notebook / bundle `dev` target | Bundle `staging` target via CI | Bundle `prod` target via CI, run as service principal |
| Spot | 100 % spot workers OK | Spot with fallback | Spot with fallback for batch; on-demand for tight SLAs and streaming |

### B.8 Config validation commands

```bash
# [OSS] show the effective config of a fresh session
spark-sql --conf spark.sql.shuffle.partitions=64 -e "SET -v" | grep -E 'shuffle.partitions|adaptive.enabled'
spark-submit --version                                     # Spark, Scala, Java versions
pyspark --conf spark.ui.showConsoleProgress=false -c 'print(spark.version)' 2>/dev/null || \
  python -c "import pyspark; print(pyspark.__version__)"

# [OSS] check what a running app actually got: Spark UI → Environment tab, or the REST API
curl -s http://<driver-host>:4040/api/v1/applications/<app-id>/environment | jq '.sparkProperties'

# [DBX] validate a bundle (resources, cluster specs, permissions) before deploying
databricks bundle validate -t prod
databricks clusters get <cluster-id> | jq '{spark_version, node_type_id, autoscale, autotermination_minutes, spark_conf}'
databricks warehouses get <warehouse-id> | jq '{cluster_size, min_num_clusters, max_num_clusters, auto_stop_mins, enable_serverless_compute, warehouse_type}'
databricks cluster-policies get <policy-id>
```

```sql
-- [DBX] runtime and engine of the current session
SELECT current_version();          -- DBR / DBSQL version details
SET spark.databricks.clusterUsageTags.sparkVersion;   -- classic compute only
```

**Official docs:** [Spark downloads](https://spark.apache.org/downloads.html) · [Spark configuration](https://spark.apache.org/docs/latest/configuration.html) · [Running on Kubernetes](https://spark.apache.org/docs/latest/running-on-kubernetes.html) · [Kubeflow Spark Operator](https://github.com/kubeflow/spark-operator) · [Delta Lake quick start](https://docs.delta.io/latest/quick-start.html) · [Databricks CLI](https://docs.databricks.com/aws/en/dev-tools/cli/) · [Databricks Connect](https://docs.databricks.com/aws/en/dev-tools/databricks-connect/) · [Compute configuration reference](https://docs.databricks.com/aws/en/compute/configure)

---
## C. Configuration Reference

Defaults below are from the Apache Spark configuration docs (3.5 / 4.x) and the Databricks docs. Where Databricks overrides an OSS default, both are shown. On **serverless compute and SQL warehouses** almost none of these can be set: Databricks allows only a short list of session-level SQL settings there (for example `spark.sql.shuffle.partitions`, `spark.sql.session.timeZone`, `spark.sql.ansi.enabled`) ⚠️ VERIFY the current allow-list in "Supported Spark configuration parameters" for serverless before relying on one.

> Byte units: Spark accepts `k`, `m`, `g`, `t` suffixes (binary, KiB/MiB…) and, since Spark 4.2, `KiB`…`PiB`. Durations accept `ms`, `s`, `min`, `h`.

### C.1 Memory

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `spark.driver.memory` | Driver JVM heap | bytes | `1g` (all) | 4–16 g; more only if you `collect()`, broadcast big tables or have many files/partitions to plan | restart | Planning of huge tables, broadcast build, results returned to driver | Driver OOM, "Total size of serialized results … is bigger than spark.driver.maxResultSize" | [DBX] set by driver VM type instead |
| `spark.driver.maxResultSize` | Cap on results returned to the driver per action | bytes | `1g` | Keep; raise only for known-bounded collects | restart | Protects driver from OOM | Legit large `toPandas()` | `0` = unlimited (risky) |
| `spark.executor.memory` | Executor JVM heap | bytes | `1g` | Aim for ~4–8 GB per executor core; 5 cores × 6 GB ≈ 30 GB per executor is a common YARN shape | restart | Spill vs OOM; GC pause length (very large heaps > ~64 GB get long GC) | Heavy spill in Spark UI, OOM | [DBX] derived from worker VM type |
| `spark.executor.memoryOverhead` | Off-heap container headroom (native, Python, Netty) | bytes (MiB if no unit) | `max(384 MiB, executor memory × spark.executor.memoryOverheadFactor)` | Raise for PySpark/pandas UDF or Arrow-heavy jobs | restart | Container kills (exit 137) | YARN/K8s "exceeding memory limits" | Less heap per container |
| `spark.executor.memoryOverheadFactor` | Fraction used for overhead | ratio | `0.10` (3.3+); `0.40` for non-JVM jobs on Kubernetes | 0.15–0.25 for Python-heavy jobs | restart | As above | As above | — |
| `spark.memory.fraction` | Share of (heap − 300 MiB) for execution + storage | ratio | `0.6` | Leave | restart | Spill frequency vs user-memory OOM | Rarely; only with evidence from GC/OOM analysis | Higher = less room for user objects |
| `spark.memory.storageFraction` | Share of unified memory protected for cached data | ratio | `0.5` | Lower (0.2–0.3) if you never `CACHE` | restart | Cache eviction vs execution spill | Jobs that do not cache | Cached data evicted sooner |
| `spark.memory.offHeap.enabled` / `.size` | Off-heap memory for Tungsten | bool / bytes | `false` / `0` | Leave off unless testing GC relief | restart | GC pressure | Very large heaps with GC problems | Must add to container size yourself |
| `spark.executor.pyspark.memory` | Cap on Python worker memory per executor | bytes | unset (no cap) | Set for pandas UDF jobs on YARN/K8s | restart | Python OOM becomes a clear error instead of a container kill | Mixed Python/JVM jobs | Counted inside the container |

```properties
# spark-defaults.conf — [OSS] memory for a YARN worker with 16 vCPU / 128 GB
spark.executor.cores                 5
spark.executor.memory                30g
spark.executor.memoryOverheadFactor  0.12
spark.driver.memory                  8g
spark.driver.maxResultSize           2g
```

### C.2 CPU and parallelism

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `spark.executor.cores` | Task slots per executor | count | `1` on YARN and Kubernetes; all worker cores in standalone | 4–5 on YARN/K8s | restart | Throughput per executor; HDFS/S3 client concurrency | Always set explicitly on YARN/K8s | Too many cores per executor → GC and I/O contention |
| `spark.task.cpus` | Cores per task | count | `1` | Leave | restart | Slots = cores / task.cpus | Multi-threaded native libs per task | Fewer slots |
| `spark.default.parallelism` | Default partitions for RDD ops (not SQL) | count | Total executor cores (cluster), cores (local) | 2–3 × total cores | restart | RDD shuffles only | RDD code | — |
| `spark.sql.shuffle.partitions` | Partitions after a SQL shuffle (before AQE coalescing) | count | `200` (OSS, DBX); `auto` allowed on [DBX] | [OSS] set so each partition is ~100–200 MB before AQE, or leave 200 and rely on AQE coalescing; [DBX] `auto` | session-level | Task count, spill, small output files | Huge or tiny shuffles | Too low → spill/OOM; too high → task overhead and tiny files |
| `spark.sql.files.maxPartitionBytes` | Max bytes per input split when reading files | bytes | `128m` | 128–256 MB | session-level | Number of read tasks | Very large scans (raise), heavy per-row work (lower) | — |
| `spark.sql.files.openCostInBytes` | Estimated cost of opening a file, used to pack small files into one split | bytes | `4m` | Leave; raise if many tiny files | session-level | Tasks per small file | Small-file tables | — |
| `spark.sql.adaptive.coalescePartitions.parallelismFirst` | [OSS] When true, AQE ignores the advisory size and keeps parallelism high | bool | `true` (3.2+) | `false` on busy, shared clusters | session-level | Number of post-shuffle tasks | Many tiny post-shuffle tasks | Fewer tasks may run slower on an idle cluster |

### C.3 Adaptive Query Execution and joins

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `spark.sql.adaptive.enabled` | Turns AQE on | bool | `true` (3.2+); [DBX] also `spark.databricks.optimizer.adaptive.enabled = true` | Keep on | session-level | Everything below | Never turn off except to debug | — |
| `spark.sql.adaptive.coalescePartitions.enabled` | Merge small post-shuffle partitions | bool | `true` | Keep | session-level | Task count, file count | — | — |
| `spark.sql.adaptive.advisoryPartitionSizeInBytes` | Target post-shuffle partition size | bytes | `64m` | 64–256 MB; larger for big writes to get fewer files | session-level | Output file size, task count | Too many small output files / too few tasks | — |
| `spark.sql.adaptive.coalescePartitions.minPartitionSize` | Floor for coalesced partitions | bytes | `1m` | Leave | session-level | — | — | — |
| `spark.sql.adaptive.skewJoin.enabled` | Split skewed partitions in sort-merge joins | bool | `true` | Keep | session-level | Straggler tasks | — | — |
| `spark.sql.adaptive.skewJoin.skewedPartitionFactor` | Partition is skewed if > factor × median … | ratio | `5` (4.x accepts a double) | Lower to 3 for stubborn skew | session-level | Skew detection | One task takes 10× the others | More splitting overhead |
| `spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes` | … and larger than this | bytes | `256m` | Lower (e.g. 128 MB) for smaller data | session-level | As above | As above | — |
| `spark.sql.autoBroadcastJoinThreshold` | Max size of a table to broadcast at planning time | bytes | `10m` (OSS) | 10–100 MB; never above what the driver and every executor can hold | session-level | Shuffle avoided for small dimension joins | Small dims still shuffled | Big broadcasts → driver OOM, broadcast timeouts; `-1` disables |
| `spark.databricks.adaptive.autoBroadcastJoinThreshold` | [DBX] Threshold AQE uses at runtime | bytes | `30MB` | Leave | session-level | Runtime switch to broadcast | — | — |
| `spark.sql.adaptive.autoBroadcastJoinThreshold` | [OSS] Same for AQE at runtime | bytes | same as `autoBroadcastJoinThreshold` (3.2+) | Leave | session-level | — | — | — |
| `spark.sql.broadcastTimeout` | Timeout for broadcast build | seconds | `300` | Raise only temporarily; fix the plan instead | session-level | Broadcast failures | `TimeoutException` on broadcast | Hides slow upstream |
| `spark.sql.optimizer.dynamicPartitionPruning.enabled` | Prune fact-table partitions from dim filters at runtime | bool | `true` (3.0+) | Keep | session-level | Star-schema scans | — | — |
| `spark.sql.cbo.enabled` / `spark.sql.cbo.joinReorder.enabled` | Cost-based optimizer using table/column stats | bool | `false` / `false` (OSS) | Turn on for many-way joins once `ANALYZE` runs regularly | session-level | Join order | Bad join order on 4+ table joins | Stale stats → worse plans |

### C.4 Executors, dynamic allocation and autoscaling

**[OSS] Dynamic allocation**

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `spark.dynamicAllocation.enabled` | Add/remove executors with load | bool | `false` | `true` for shared clusters and notebooks | restart | Idle executor cost | Any multi-stage or interactive workload | Ramp-up latency |
| `spark.dynamicAllocation.minExecutors` | Floor | count | `0` | 0 for batch; small number for interactive | restart | Idle cost vs warm capacity | — | — |
| `spark.dynamicAllocation.maxExecutors` | Ceiling | count | infinity | Always set (budget / queue size) | restart | Runaway cost | Always | — |
| `spark.dynamicAllocation.executorIdleTimeout` | Remove an executor idle this long | duration | `60s` | 60–120 s | restart | Idle cost | — | Shorter = more churn |
| `spark.dynamicAllocation.cachedExecutorIdleTimeout` | Same, for executors holding cached data | duration | infinity | Set (e.g. `30min`), or cached executors never go away | restart | Idle cost | Notebooks that `CACHE` | Cache lost when removed |
| `spark.dynamicAllocation.schedulerBacklogTimeout` | Request executors after tasks wait this long | duration | `1s` | Leave | restart | Scale-up speed | — | — |
| `spark.dynamicAllocation.shuffleTracking.enabled` | Keep executors that hold shuffle data (no external shuffle service needed) | bool | `true` in recent releases ⚠️ VERIFY first version with default `true` | `true` on Kubernetes | restart | Correct scale-down without shuffle service | K8s | Executors linger longer |
| `spark.shuffle.service.enabled` | External shuffle service (YARN NodeManager aux service) | bool | `false` | `true` on YARN with dynamic allocation | restart | Executors can be removed without losing shuffle files | YARN | Needs NodeManager setup |
| `spark.decommission.enabled` | Graceful executor decommission (spot loss, scale-down) | bool | `false` | `true` on spot/K8s, with `spark.storage.decommission.*` | restart | Recomputation after node loss | Spot-heavy clusters | Migration traffic |

**[DBX] Cluster autoscaling and compute settings** (`managed-service only`; set in the cluster JSON, UI or compute policy, not as Spark config)

| Setting | Purpose | Unit | Default | Starting point | Notes |
|---|---|---|---|---|---|
| `autoscale.min_workers` / `max_workers` | Worker count range | count | none (fixed `num_workers` if no autoscale) | Batch: fixed size or narrow range; interactive: 1 → N | Autoscaling is less useful for short jobs (scale-up takes minutes on classic) |
| `autotermination_minutes` | Terminate all-purpose compute after this much idle time | minutes | UI pre-fills 120 for new all-purpose compute ⚠️ VERIFY; allowed 10–10,000; `0` = never | 15–30 for personal dev, 60 for shared | Jobs compute terminates when the job ends; this setting does not apply |
| `runtime_engine` | `STANDARD` or `PHOTON` | enum | `STANDARD` on classic unless chosen | Test Photon per workload | Photon has a higher DBU rate on classic |
| `data_security_mode` | Access mode: Standard (shared) / Dedicated (single user) | enum | — | Standard for shared UC compute; Dedicated for ML / RDD / special libs | "No isolation shared" is legacy |
| `instance_pool_id` / `driver_instance_pool_id` | Start from warm pool VMs | — | none | Use pools for jobs that start often | Pool idle VMs cost cloud VM money (no DBUs) |
| `aws_attributes.availability` / `azure_attributes.availability` / `gcp_attributes.availability` | Spot vs on-demand | enum | `ON_DEMAND` ⚠️ VERIFY per cloud | `SPOT_WITH_FALLBACK` (AWS), `SPOT_WITH_FALLBACK_AZURE`, `PREEMPTIBLE_WITH_FALLBACK_GCP` with `first_on_demand: 1` (driver) | Never put streaming with tight SLAs on 100 % spot |
| `enable_elastic_disk` / autoscaling local storage | Grow local disk when shuffles/spills need it | bool | on for most VM types ⚠️ VERIFY | Keep on | Avoids "No space left on device" |

```json
{
  "spark_version": "17.3.x-scala2.13",
  "node_type_id": "<node-type>",
  "autoscale": { "min_workers": 1, "max_workers": 8 },
  "autotermination_minutes": 30,
  "runtime_engine": "PHOTON",
  "data_security_mode": "USER_ISOLATION",
  "aws_attributes": { "availability": "SPOT_WITH_FALLBACK", "first_on_demand": 1 },
  "custom_tags": { "team": "data-eng", "cost_center": "foodrun" },
  "spark_conf": { "spark.sql.shuffle.partitions": "auto" }
}
```

### C.5 Disk, shuffle and storage

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `spark.local.dir` | Shuffle / spill directories | path list | `/tmp` | Fast local NVMe, comma-separated | restart | Spill and shuffle speed | Always on self-managed clusters | Overridden by YARN / `SPARK_LOCAL_DIRS` |
| `spark.shuffle.compress` / `spark.shuffle.spill.compress` | Compress shuffle and spill data | bool | `true` / `true` | Keep | restart | Disk + network bytes | — | CPU |
| `spark.io.compression.codec` | Codec for shuffle/broadcast/spill | enum | `lz4` | `lz4` or `zstd` | restart | Shuffle bytes vs CPU | Network-bound shuffles → `zstd` | More CPU |
| `spark.shuffle.file.buffer` | In-memory buffer per shuffle output stream | bytes | `32k` | 64k–1m for large shuffles | restart | Fewer disk syscalls | Shuffle-write heavy | Memory per task |
| `spark.reducer.maxSizeInFlight` | Fetch buffer per reducer | bytes | `48m` | Leave | restart | Shuffle read speed | — | Memory |
| `spark.sql.parquet.compression.codec` | Codec for Parquet writes | enum | `snappy` (OSS) | `zstd` for colder / storage-heavy tables | session-level | Storage and scan bytes | Storage costs matter | Write CPU |
| `spark.sql.sources.partitionOverwriteMode` | `INSERT OVERWRITE` on partitioned tables: replace all vs only written partitions | enum | `static` | `dynamic` for partition-wise reloads of non-Delta tables; on Delta prefer `REPLACE WHERE` | session-level | Accidental data loss | Idempotent partition reloads | — |

> ⚠️ Danger: `INSERT OVERWRITE` on a partitioned table with `partitionOverwriteMode=static` (the default) and no `PARTITION` clause **replaces the whole table**, not just the partitions you wrote. On Delta, use `INSERT INTO … REPLACE WHERE <predicate>` to replace a slice safely.

### C.6 Delta Lake table properties

All are `table-level` (stored in the log, apply to every writer). Session-level defaults for new tables can be set with `spark.databricks.delta.properties.defaults.<property-without-delta.>`.

| Property | Purpose | Unit | Default | Starting point | Impacts | Trade-offs |
|---|---|---|---|---|---|---|
| `delta.deletedFileRetentionDuration` | How long removed files are kept before `VACUUM` may delete them | interval | `interval 1 week` | 7 days; longer only for longer time travel | Storage vs time-travel window | Longer = more storage |
| `delta.logRetentionDuration` | How long log history is kept (time travel metadata) | interval | `interval 30 days` | Leave | Log size | Shorter limits `DESCRIBE HISTORY`/time travel |
| `delta.targetFileSize` | Target data file size for OPTIMIZE / writes | bytes | none (Databricks auto-tunes by table size) | Leave unset on Databricks | Files per scan | — |
| `delta.tuneFileSizesForRewrites` | Smaller files for MERGE-heavy tables | bool | none (auto-detected) | Leave | MERGE speed | — |
| `delta.autoOptimize.optimizeWrite` | Shuffle before write to produce fewer, larger files | bool | none (Databricks enables for many operations / UC managed tables by default ⚠️ VERIFY) | `true` for streaming and many-small-batch writers | Small files | Extra shuffle on write |
| `delta.autoOptimize.autoCompact` | Run a small compaction after writes | bool | none | `true` / `auto` for frequently appended tables | Small files | Write latency |
| `delta.enableDeletionVectors` | Soft-delete rows instead of rewriting files | bool | Depends on workspace setting and runtime | `true` for MERGE/UPDATE/DELETE-heavy tables | Write cost of DML | Readers must support the feature (protocol upgrade) |
| `delta.dataSkippingNumIndexedCols` | Columns with collected stats | count | `32` | Lower for very wide tables; or use `delta.dataSkippingStatsColumns` | Write cost vs skipping | Columns beyond the limit cannot be skipped on |
| `delta.dataSkippingStatsColumns` | Explicit stats column list | list | none | Name the filter columns | Same | Overrides NumIndexedCols |
| `delta.enableChangeDataFeed` | Record row-level changes | bool | `false` | `true` only where downstream needs CDC | Extra `_change_data` files | Storage + write cost |
| `delta.columnMapping.mode` | Allow rename/drop column | enum | `none` | `name` when needed | Schema evolution | Protocol upgrade (older readers break) |
| `delta.enableRowTracking` | Stable row IDs (needed by some incremental features) | bool | `false` | Enable when a feature needs it | — | Protocol upgrade |
| `delta.isolationLevel` | `WriteSerializable` / `Serializable` | enum | `WriteSerializable` | Leave | Conflict rate | `Serializable` raises more conflicts |

> ⚠️ Danger: enabling a **table feature** (deletion vectors, column mapping, row tracking, V2 checkpoints, type widening…) upgrades the table protocol. Older Spark/Delta versions and some external readers (older Trino, Athena, Snowflake connectors) then **cannot read the table**. Check every reader before enabling, and know that downgrading needs `ALTER TABLE … DROP FEATURE` (which may truncate history).

### C.7 Query execution and SQL behaviour

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `spark.sql.ansi.enabled` | ANSI SQL semantics (errors on overflow, bad casts, divide by zero) | bool | `true` (Spark 4.0+, recent DBR, DBSQL); `false` (Spark 3.5) | Keep `true`; use `try_cast`/`try_divide` | session-level | Correctness | Migrating legacy 3.x code | Legacy code may fail |
| `spark.sql.session.timeZone` | Session time zone | tz id | JVM time zone | `UTC` on every cluster | session-level | Timestamp parsing and display | Always set | — |
| `spark.sql.inMemoryColumnarStorage.compressed` | Compress `CACHE TABLE` data | bool | `true` | Keep | session-level | Cache memory | — | CPU |
| `spark.sql.inMemoryColumnarStorage.batchSize` | Rows per cache batch | count | `10000` | Leave | session-level | — | — | — |
| `spark.sql.execution.arrow.pyspark.enabled` | Arrow for `toPandas` / `createDataFrame(pandas)` | bool | `false` in OSS 3.5; enabled by default in recent releases and DBR ⚠️ VERIFY OSS 4.x default | `true` | session-level | Python ↔ JVM transfer speed | PySpark | Memory spikes on large collects |
| `spark.sql.execution.arrow.maxRecordsPerBatch` | Arrow batch size | rows | `10000` | Lower for wide rows in pandas UDFs | session-level | Python worker memory | OOM in pandas UDFs | — |
| `spark.serializer` | RDD / shuffle object serializer | class | `JavaSerializer` | `org.apache.spark.serializer.KryoSerializer` for RDD-heavy code | restart | Shuffle size (RDDs only; DataFrames use Tungsten) | RDD code | Register classes |
| `spark.speculation` | Re-launch slow tasks | bool | `false` | `true` for straggler-prone batch on noisy hardware | restart | Tail latency | Stragglers not caused by skew | Duplicate work; unsafe with non-idempotent sinks |
| `spark.task.maxFailures` | Retries per task before failing the job | count | `4` | Leave | restart | Resilience | — | — |

### C.8 Network and timeouts

| Parameter | Purpose | Unit | Default | Starting point | Change scope | When to change |
|---|---|---|---|---|---|---|
| `spark.network.timeout` | Default for most network timeouts | duration | `120s` | Raise to 300–600 s only while fixing long GC pauses | restart | "Executor heartbeat timed out" during GC |
| `spark.executor.heartbeatInterval` | Executor → driver heartbeat | duration | `10s` | Leave (must be ≪ `network.timeout`) | restart | — |
| `spark.rpc.message.maxSize` | Max RPC message (task results, plans) | MiB | `128` | Raise for very large plans | restart | "Serialized task … exceeds max allowed" |
| `spark.files.fetchTimeout` | Timeout for fetching added files/jars | duration | `60s` | Leave | restart | — |

### C.9 Logging, UI and event logs

| Parameter | Purpose | Unit | Default | Starting point | Change scope |
|---|---|---|---|---|---|
| `spark.eventLog.enabled` / `.dir` | Write event logs for the History Server | bool / path | `false` / — | `true`, to object storage, with rolling (`spark.eventLog.rolling.enabled=true`) | restart |
| `spark.eventLog.compress` | Compress event logs | bool | `true` (4.0+), `false` (3.5) ⚠️ VERIFY version of the default change | `true` | restart |
| `spark.ui.retainedJobs` / `retainedStages` / `spark.sql.ui.retainedExecutions` | UI history kept in driver memory | count | `1000` / `1000` / `1000` | Lower (100–200) on long-running drivers (Thrift Server, notebooks) | restart |
| `spark.ui.enabled` | Run the UI | bool | `true` | Keep | restart |
| `spark.history.fs.cleaner.enabled` / `.maxAge` | History Server log cleanup | bool / duration | `false` / `7d` | `true`, 7–30 d | restart (History Server) |

### C.10 Security parameters (OSS)

| Parameter | Purpose | Default | Starting point | Change scope |
|---|---|---|---|---|
| `spark.authenticate` | Shared-secret auth between Spark processes | `false` | `true` on any multi-tenant cluster | restart |
| `spark.network.crypto.enabled` | AES encryption of RPC traffic | `false` | `true` | restart |
| `spark.io.encryption.enabled` | Encrypt shuffle/spill files on local disk | `false` | `true` where local disks are shared | restart |
| `spark.ssl.enabled` (+ `spark.ssl.ui.*`) | TLS for the web UI / History Server | `false` | `true` | restart |
| `spark.acls.enable`, `spark.ui.view.acls`, `spark.modify.acls` | UI and kill ACLs | `false` | Enable on shared clusters | restart |
| `spark.kerberos.principal` / `.keytab` | Kerberos for HDFS / Hive Metastore | — | Required on secured Hadoop | restart |

**[DBX]** none of these are set by you: Databricks handles intra-cluster encryption (optionally enforced), authentication and UI access through workspace permissions.

### C.11 Resource limits and guardrails

| Parameter | Product | Purpose | Unit | Default | Starting point | Change scope |
|---|---|---|---|---|---|---|
| `spark.databricks.queryWatchdog.enabled` | DBX classic | Kill queries that produce far more output rows than input rows (exploding joins) | bool | `false` on all-purpose ⚠️ VERIFY | `true` on shared all-purpose clusters | session-level |
| `spark.databricks.queryWatchdog.outputRatioThreshold` | DBX classic | Output/input row ratio that triggers a kill | ratio | `1000` | Leave | session-level |
| `spark.databricks.queryWatchdog.maxQueryTasks` | DBX classic | Max tasks per query | count | — | e.g. 20,000 on shared clusters | session-level |
| `STATEMENT_TIMEOUT` | DBX SQL warehouses / serverless | Cancel statements running longer than this | seconds | `172800` (48 h) ⚠️ VERIFY | Workspace: 2–4 h; per session lower for ad-hoc | workspace SQL config, or `SET STATEMENT_TIMEOUT = 3600` per session |
| `spark.scheduler.mode` + fair pools | OSS / DBX classic | Share one app between concurrent jobs | enum | `FIFO` ([DBX] uses fair scheduling on all-purpose ⚠️ VERIFY) | `FAIR` on shared apps / Thrift Server | restart (pools via `spark.scheduler.pool` per thread) |

### C.12 Deprecated and removed settings / features

| Item | Status | Replacement |
|---|---|---|
| Scala 2.12 builds | Removed in Spark 4.0 | Scala 2.13 |
| Java 8 / 11 | Unsupported from Spark 4.0 (Java 17/21; 4.2 adds Java 25) | JDK 17 or 21 |
| `spark.sql.ansi.enabled=false` as default | Changed in Spark 4.0 (now `true`) | Use `try_*` functions; set `false` only for legacy jobs |
| `spark.kubernetes.memoryOverheadFactor` | Deprecated in 3.3 | `spark.executor.memoryOverheadFactor` / `spark.driver.memoryOverheadFactor` |
| Mesos cluster manager | Removed in Spark 4.0 | Kubernetes / YARN |
| R 3.x support | Removed in 4.2; SparkR deprecated since 4.0 | `sparklyr` or PySpark |
| GraphX | Deprecated (4.x) | GraphFrames (External tool (OSS)) |
| DStreams (Spark Streaming) | Legacy; not reported as activity for Databricks auto-termination | Structured Streaming |
| [DBX] DBFS root / mounts for data | Deprecated pattern | Unity Catalog volumes and external locations |
| [DBX] DBFS-stored and global legacy init scripts | Deprecated / removed | Init scripts in UC volumes or workspace files |
| [DBX] Hive metastore tables (`hive_metastore` catalog) | Legacy | Unity Catalog (`SYNC`, `UCX` migration tool) |
| [DBX] Ganglia metrics UI | Replaced by compute metrics UI (DBR 13+) | Compute metrics, system tables |
| [DBX] Delta Live Tables (DLT) name | Renamed | Lakeflow Declarative Pipelines (same engine) |

**Official docs:** [Spark configuration](https://spark.apache.org/docs/latest/configuration.html) · [Spark SQL performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html) · [Job scheduling / dynamic allocation](https://spark.apache.org/docs/latest/job-scheduling.html) · [Spark security](https://spark.apache.org/docs/latest/security.html) · [Spark 4.0 migration guide](https://spark.apache.org/docs/latest/sql-migration-guide.html) · [Databricks AQE](https://docs.databricks.com/aws/en/optimizations/aqe) · [Delta table properties](https://docs.databricks.com/aws/en/tables/table-properties) · [Compute configuration reference](https://docs.databricks.com/aws/en/compute/configure) · [Query Watchdog](https://docs.databricks.com/aws/en/compute/troubleshooting/query-watchdog) · [SQL configuration parameters](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-parameters)

---

## D. Connection Management & Pooling

Spark is not a connection-oriented server, so "connections" mean three different things here: (1) **SQL clients** (BI, dbt, apps) connecting over JDBC/ODBC/HTTP; (2) **Spark applications** connecting to a cluster manager; and (3) Spark **reading from other databases** over JDBC. The expensive resource is not a connection but a **Spark application** (a driver plus executors). The goal is to let many users share as few warm applications or warehouses as possible, and to let those shut down when nobody is using them.

### D.1 Native connection pooling

| | Supported? | How | Config | Command |
|---|---|---|---|---|
| [OSS] Spark Thrift Server | Yes (multiplexing) | One long-running Spark application serves many JDBC/ODBC (HiveServer2 protocol) sessions; each session gets its own `SparkSession` sharing one SparkContext and executors | `spark.sql.hive.thriftServer.singleSession` (default `false`: isolated sessions), `hive.server2.thrift.port` (10000) | `$SPARK_HOME/sbin/start-thriftserver.sh --master yarn --conf spark.dynamicAllocation.enabled=true` |
| [OSS] Spark Connect | Yes | gRPC server inside a Spark application; many thin clients share it | `spark.connect.grpc.binding.port` (15002) | `$SPARK_HOME/sbin/start-connect-server.sh` |
| [DBX] SQL warehouse | Yes, built in | Warehouse accepts connections and queues/routes queries across 1..N clusters; you never manage executors | `min_num_clusters`, `max_num_clusters`, `cluster_size` | Warehouse UI / `databricks warehouses edit` |
| [DBX] All-purpose cluster | Yes | Many notebooks attach to one cluster (shared driver) | Access mode Standard for multi-user | — |

### D.2 External poolers / gateways

| Tool | Type | What it does | Notes |
|---|---|---|---|
| **Apache Kyuubi** | External tool (OSS) | Multi-tenant JDBC/ODBC + REST gateway for Spark SQL. Shares Spark engines per **user / group / server / connection** (`kyuubi.engine.share.level`), starts engines on demand and stops them after idle timeouts | The closest thing to "PgBouncer for Spark" |
| Apache Livy | External tool (OSS) | REST server for submitting Spark sessions/batches | ⚠️ VERIFY project status (it was an Apache incubator project with little activity); prefer Kyuubi or Spark Connect for new builds |
| Databricks SQL warehouse | Managed-service only | Endpoint for all SQL clients | See D.1 |

Example **Kyuubi** config that gives each user group one shared engine which scales executors with load and stops after 30 minutes idle:

```properties
# $KYUUBI_HOME/conf/kyuubi-defaults.conf
kyuubi.frontend.protocols                        THRIFT_BINARY,REST
kyuubi.frontend.thrift.binary.bind.port          10009
kyuubi.authentication                            KERBEROS          # or LDAP
kyuubi.engine.share.level                        GROUP             # CONNECTION | USER | GROUP | SERVER
kyuubi.session.idle.timeout                      PT1H              # close idle client sessions
kyuubi.session.engine.idle.timeout               PT30M             # stop an engine nobody uses
kyuubi.engine.pool.size                          -1                # >0 = a pool of engines per share key
spark.master                                     yarn
spark.dynamicAllocation.enabled                  true
spark.dynamicAllocation.minExecutors             0
spark.dynamicAllocation.maxExecutors             40
spark.dynamicAllocation.shuffleTracking.enabled  true
spark.scheduler.mode                             FAIR
```

### D.3 Database proxies

| Proxy | Product | Notes |
|---|---|---|
| Databricks SQL warehouse endpoint | DBX | Acts as the proxy: one hostname + HTTP path per warehouse; routes, queues and load-balances queries |
| Private Link / Private Service Connect | DBX (cloud) | Private network path from clients to the workspace and warehouses (see [I](#i-security--access-management)) |
| Kyuubi (HA mode with ZooKeeper/etcd) | OSS | Multiple Kyuubi servers behind service discovery |
| Load balancer in front of Thrift Server | OSS | Thrift Server holds session state: use sticky sessions, or Kyuubi HA instead |

### D.4 Connection multiplexing

- **[DBX] SQL warehouse**: queries from many connections are scheduled on shared clusters. Databricks recommends roughly **one cluster per 10 concurrent queries**; beyond the running limit, queries queue. **Intelligent Workload Management** (serverless only) adds clusters quickly when the queue grows and removes them when it drains.
- **[OSS] Thrift Server / Kyuubi `SERVER` or `GROUP` share level**: many sessions share one SparkContext. Turn on the fair scheduler (`spark.scheduler.mode=FAIR`) so one large query does not starve short ones.
- **Statement Execution API** ([DBX]): stateless HTTP calls, no long-lived connection at all. Good for apps, Lambdas and services.

### D.5 Idle connection management and timeouts

| Layer | Setting | Default | Starting point |
|---|---|---|---|
| [DBX] SQL warehouse (serverless) | Auto stop | 10 min (UI default); min 5 min in UI, 1 min via API | 5 min for BI; 1–2 min for bursty dbt runs via API |
| [DBX] SQL warehouse (pro / classic) | Auto stop | 45 min default; min 10 min | 10–20 min |
| [DBX] All-purpose compute | `autotermination_minutes` | see C.4; 10–10,000 allowed | 15–30 (personal), 60 (shared) |
| [DBX] JDBC/ODBC driver | Session idle | Driver-side; sessions are cheap — the warehouse stopping is what saves money | Close connections in the app; do not keep warehouses awake with keep-alive queries |
| [OSS] Thrift Server | `hive.server2.idle.session.timeout` | 7 d (Hive default) ⚠️ VERIFY in Spark's bundled Hive config | 1–4 h |
| [OSS] Kyuubi | `kyuubi.session.idle.timeout` / `kyuubi.session.engine.idle.timeout` | `PT6H` / `PT30M` ⚠️ VERIFY | 1 h / 15–30 min |
| [OSS] Dynamic allocation | `executorIdleTimeout` | 60 s | 60–120 s |

> A BI dashboard that refreshes every 5 minutes keeps a warehouse with a 10-minute auto stop running **24 hours a day**. Either lower the refresh rate, schedule refreshes, or move it to a serverless warehouse with a short auto stop.

### D.6 Connection reuse in drivers

| Client | Library | Reuse advice |
|---|---|---|
| Java / JVM | Databricks JDBC driver (OSS JDBC driver, `com.databricks:databricks-jdbc`) with HikariCP | Pool size small (e.g. 5–10): each connection is just a session on the warehouse; `maxLifetime` below any proxy idle timeout; set `connectionTestQuery` to `SELECT 1` only if the driver lacks `isValid` |
| Python | `databricks-sql-connector` | Reuse one `Connection` per process/thread; use `cursor.fetchall_arrow()` for large results (Cloud Fetch) |
| Python (SQLAlchemy) | `databricks-sqlalchemy` dialect | `create_engine(..., pool_size=5, pool_pre_ping=True, pool_recycle=1800)` |
| Node.js | `@databricks/sql` | One `DBSQLClient`, open sessions per request, close them |
| Go | `github.com/databricks/databricks-sql-go` | `database/sql` pool: `SetMaxOpenConns`, `SetConnMaxIdleTime` |
| .NET / BI tools | Databricks ODBC driver (Simba-based) | Tool-managed pools; set the tool's own connection timeout |
| Spark itself reading other databases | Spark JDBC data source | **Not pooled**: each task opens its own connection. Limit with `numPartitions` (also caps concurrent connections) and `fetchsize`; never let 2,000 tasks hit a PostgreSQL primary |

```python
# Python: one connection reused for many queries against a SQL warehouse
from databricks import sql
import os

with sql.connect(server_hostname=os.environ["DATABRICKS_HOST"],
                 http_path="/sql/1.0/warehouses/<warehouse-id>",
                 credentials_provider=None,                    # or OAuth M2M provider for a service principal
                 access_token=os.environ.get("DATABRICKS_TOKEN")) as conn:
    with conn.cursor() as cur:
        for city in ["Pune", "Bengaluru", "Chennai"]:
            cur.execute("SELECT count(*) FROM main.foodrun.orders WHERE city = :city", {"city": city})
            print(city, cur.fetchone()[0])
```

```python
# Spark reading a source database: bound the number of concurrent JDBC connections
df = (spark.read.format("jdbc")
      .option("url", "jdbc:postgresql://<host>:5432/<db>")
      .option("dbtable", "public.orders")
      .option("user", dbutils.secrets.get("foodrun", "pg_user"))
      .option("password", dbutils.secrets.get("foodrun", "pg_password"))
      .option("partitionColumn", "order_id").option("lowerBound", 1).option("upperBound", 50_000_000)
      .option("numPartitions", 8)          # = at most 8 connections to PostgreSQL
      .option("fetchsize", 10_000)
      .load())
```

### D.7 Connection limits

| Limit | Product | Value / how to see it |
|---|---|---|
| Concurrent queries per warehouse cluster | DBX | Roughly 10 running per cluster before queueing (Databricks sizing guidance); queued queries wait ⚠️ VERIFY current hard queue limit |
| Max clusters per warehouse | DBX | `max_num_clusters` (UI upper bound ⚠️ VERIFY, currently up to 40 on many workspaces) |
| Workspace API rate limits | DBX | Per-endpoint limits; HTTP 429 on excess |
| Thrift Server sessions | OSS | Bounded by driver memory and `hive.server2.thrift.max.worker.threads` (500 default ⚠️ VERIFY) |
| JDBC source connections | Both | `numPartitions` on the Spark side; the source DB's own `max_connections` |
| Executors per app | OSS | `spark.dynamicAllocation.maxExecutors`, YARN queue limits, K8s namespace `ResourceQuota` |

### D.8 Connection monitoring

```sql
-- [DBX] who is running what on SQL warehouses right now / recently
SELECT executed_by, compute.warehouse_id, statement_type, execution_status,
       start_time, total_duration_ms, waiting_at_capacity_duration_ms, read_bytes
FROM system.query.history
WHERE start_time > current_timestamp() - INTERVAL 1 HOUR
ORDER BY start_time DESC
LIMIT 100;

-- [DBX] queueing: time spent waiting for a warehouse cluster (sign you need more max clusters)
SELECT compute.warehouse_id,
       percentile(waiting_at_capacity_duration_ms, 0.95) AS p95_queue_ms,
       count(*) AS queries
FROM system.query.history
WHERE start_time > current_date() - INTERVAL 7 DAYS
GROUP BY ALL ORDER BY p95_queue_ms DESC;

-- [DBX] warehouse start/stop/scale events
SELECT warehouse_id, event_type, cluster_count, event_time
FROM system.compute.warehouse_events
WHERE event_time > current_date() - INTERVAL 1 DAY
ORDER BY event_time;
```

```bash
# [DBX] live view of a warehouse and running clusters
databricks warehouses get <warehouse-id> | jq '{state, num_clusters, num_active_sessions}'
databricks clusters list --output json | jq '.[] | select(.state=="RUNNING") | {cluster_name, creator_user_name, autotermination_minutes}'

# [OSS] sessions on the Thrift Server: Spark UI → "JDBC/ODBC Server" tab, or
curl -s http://<driver>:4040/api/v1/applications | jq '.[].name'
```

### D.9 Sizing rule of thumb (and why)

- **SQL warehouse:** size (`2X-Small`…`4X-Large`) controls **how fast one query runs**; `max_num_clusters` controls **how many queries run at once**. Start with the smallest size where your typical dashboard query finishes in a few seconds, then set max clusters to *peak concurrent queries ÷ 10*. Doubling size roughly doubles DBUs per hour, so only go up if the Query Profile shows spill or long scan time on a single query.
- **Thrift Server / Kyuubi engine:** one engine per group, dynamic allocation 0 → N executors, `FAIR` scheduler. N comes from the queue budget, not from the number of users.
- **JDBC from Spark to an OLTP database:** keep `numPartitions` ≤ what that database can serve without hurting production (often 4–16), and read from a replica.

**Official docs:** [Spark Thrift JDBC/ODBC server](https://spark.apache.org/docs/latest/sql-distributed-sql-engine.html) · [Spark Connect](https://spark.apache.org/docs/latest/spark-connect-overview.html) · [Apache Kyuubi](https://kyuubi.readthedocs.io/en/master/) · [SQL warehouse sizing, scaling and queuing](https://docs.databricks.com/aws/en/compute/sql-warehouse/warehouse-behavior) · [Create a SQL warehouse](https://docs.databricks.com/aws/en/compute/sql-warehouse/create) · [Databricks SQL Connector for Python](https://docs.databricks.com/aws/en/dev-tools/python-sql-connector) · [Databricks JDBC driver](https://docs.databricks.com/aws/en/integrations/jdbc-oss/) · [Statement Execution API](https://docs.databricks.com/aws/en/dev-tools/sql-execution-tutorial) · [JDBC data source](https://spark.apache.org/docs/latest/sql-data-sources-jdbc.html)

---
## E. Caching & Resource Optimization

### E.1 Mechanisms at a glance

| Mechanism | Product | Type | How it works | Config / enable | Invalidation | Memory / disk cost | Monitor | Use when / avoid when |
|---|---|---|---|---|---|---|---|---|
| **Spark cache** (`CACHE TABLE`, `df.cache()`) | Both | Native | Stores a DataFrame's rows in executor storage memory (columnar, compressed), spilling to disk with `MEMORY_AND_DISK` | `CACHE [LAZY] TABLE t`, `UNCACHE TABLE t`, `CLEAR CACHE` | Manual only; **does not see new data** written to the source table | Executor storage memory (counts against unified memory) | Spark UI → Storage tab | Use for a DataFrame reused 3+ times in one job. Avoid on serverless (not supported for `cache()`/`persist()` ⚠️ VERIFY current serverless limits) and for "warming" BI tables |
| **Disk cache** (formerly Delta cache / DBIO cache) | DBX | Native | Copies remote Parquet data to local NVMe in a fast format on first read; later reads of the same files are local | `spark.databricks.io.cache.enabled` (on by default for cache-accelerated VM types and SQL warehouses) | Automatic: files are immutable, new files are read fresh | Local SSD (`spark.databricks.io.cache.maxDiskUsage` per node) | Spark UI → Storage / query profile "cache hits"; SQL warehouse query profile | Use for repeated scans of the same tables (BI, iterative notebooks). Not useful for one-pass ETL |
| **Query result cache** | DBX SQL warehouses | Native | Returns the stored result of an identical query if the underlying tables have not changed | On by default; `SET use_cached_result = false` per session to bypass | Automatic on table change | Warehouse-managed (local and, on serverless/pro, a remote result cache ⚠️ VERIFY remote cache availability per type) | Query history: "result from cache" | Dashboards with many identical queries |
| **Broadcast variables / broadcast joins** | Both | Native | Ships a small table to every executor once instead of shuffling the big side | `autoBroadcastJoinThreshold`, `/*+ BROADCAST(t) */` | Per query | Driver memory (build) + every executor (copy) | SQL plan: `BroadcastHashJoin`, broadcast size | Small dimension tables. Avoid for anything near the driver's memory |
| **Delta log / snapshot cache** | Both | Native | Driver caches the latest table snapshot (log replay) | Automatic | New commit → incremental update | Driver memory | Driver memory, "Delta snapshot" time in plans | Many queries on same table in one app |
| **Materialized views** | DBX | Native (Databricks SQL / Lakeflow) | Precomputed results refreshed on schedule or incrementally (serverless pipelines) | `CREATE MATERIALIZED VIEW … [SCHEDULE …]`; `REFRESH MATERIALIZED VIEW` | Refresh (incremental where the engine can) | Storage + refresh compute | `DESCRIBE EXTENDED`, pipeline event log | Expensive aggregates read often. Avoid for rarely read results |
| **Streaming tables** | DBX | Native | Incremental ingestion tables maintained by a pipeline | `CREATE STREAMING TABLE … AS SELECT * FROM STREAM read_files(...)` | Each refresh processes only new data | Storage + refresh compute | Pipeline event log | Append-heavy ingestion in SQL |
| **Photon** | DBX | Native (paid edition / license) | Native vectorized C++ engine replaces JVM operators for supported plans | `runtime_engine: PHOTON`; default on SQL warehouses and serverless | — | Uses off-heap native memory | Query profile shows Photon vs non-Photon operators | Scan/join/aggregation heavy SQL; less benefit for Python UDF-heavy code |
| **Predictive I/O** | DBX (serverless & pro warehouses, Photon) | Native | ML-based prefetch/skipping for selective reads and faster DML via deletion vectors | Automatic | — | — | Query profile | Point lookups and selective filters |
| OS page cache | OSS | Native (OS) | Linux caches recently read local files (HDFS blocks, shuffle files) | Leave RAM free outside JVM heaps | Automatic | Free RAM | `free -g`, `vmstat` | On-prem HDFS; irrelevant for object storage reads |
| External caches (Redis, etc.) | — | External tool | Serving layer for app lookups | — | App-managed | — | — | Spark is not a low-latency serving store; push results to a serving DB (e.g. Lakebase / PostgreSQL) for millisecond reads |

### E.2 Spark cache: rules that save memory

```sql
-- Cache only what a single job reuses, and only the columns you need
CACHE TABLE recent_orders AS
  SELECT order_id, customer_id, restaurant_id, amount, order_ts
  FROM main.foodrun.orders
  WHERE order_ts >= current_date() - INTERVAL 30 DAYS;

-- … several queries on recent_orders …

UNCACHE TABLE recent_orders;     -- give the memory back as soon as you are done
```

```python
from pyspark import StorageLevel
df = spark.table("main.foodrun.orders").where("order_date >= '2026-12-01'")
df.persist(StorageLevel.MEMORY_AND_DISK)   # spill instead of recompute when memory runs out
df.count()                                 # materialize once
# … reuse df …
df.unpersist()
```

- A cached DataFrame **does not refresh** when the Delta table changes. Re-cache after writes.
- `cache()` is lazy: nothing is stored until an action runs.
- On Databricks the **disk cache** usually beats `CACHE TABLE` for repeated reads, because it does not take executor memory and stays correct as the table changes.

### E.3 Disk cache settings (Databricks classic)

| Parameter | Purpose | Unit | Default | Starting point | Change scope |
|---|---|---|---|---|---|
| `spark.databricks.io.cache.enabled` | Turn the disk cache on/off | bool | `true` on cache-accelerated instance types; `false` on others ⚠️ VERIFY per cloud | `true` on VMs with local NVMe | session-level |
| `spark.databricks.io.cache.maxDiskUsage` | Disk reserved for cached data per node | bytes | Sized by VM type | Leave | restart |
| `spark.databricks.io.cache.maxMetaDataCache` | Disk for cache metadata per node | bytes | Sized by VM type | Leave | restart |
| `spark.databricks.io.cache.compression.enabled` | Compress cached data | bool | `false` | Leave (CPU vs disk) | restart |

```sql
-- Warm the disk cache before a demo or benchmark (reads files into local SSD, returns nothing)
CACHE SELECT * FROM main.foodrun.orders WHERE order_date >= '2026-12-01';
```

### E.4 Prepared statements and plan caching

Spark plans every SQL statement fresh (no shared plan cache like Oracle's library cache). Planning is usually milliseconds, but on tables with **hundreds of thousands of files or partitions** the Delta snapshot and file listing dominate. Keep file counts low (OPTIMIZE, liquid clustering) and use parameter markers (`:name`) in the Databricks SQL connectors so the result cache can match queries.

### E.5 Memory budget check (OSS YARN example)

```
Worker: 16 vCPU, 128 GB RAM
Reserve for OS + NodeManager + page cache:  ~8–12 GB
Executors: 3 × (5 cores, 30 GB heap + 3.6 GB overhead) = 15 cores, ~101 GB
Per core:  30 GB / 5 = 6 GB heap per task slot
Unified memory per executor = (30 GB − 300 MB) × 0.6 ≈ 17.8 GB (execution + storage)
```

If the Spark UI shows spill on most stages, either raise memory per core (fewer cores per executor) or increase shuffle partitions so each task handles less data. Spill costs time; OOM costs the whole stage.

**Official docs:** [Caching data (Spark)](https://spark.apache.org/docs/latest/sql-performance-tuning.html#caching-data) · [RDD persistence](https://spark.apache.org/docs/latest/rdd-programming-guide.html#rdd-persistence) · [Databricks disk cache](https://docs.databricks.com/aws/en/optimizations/disk-cache) · [Query caching in Databricks SQL](https://docs.databricks.com/aws/en/sql/user/queries/query-caching) · [Photon](https://docs.databricks.com/aws/en/compute/photon) · [Predictive I/O](https://docs.databricks.com/aws/en/optimizations/predictive-io) · [Materialized views](https://docs.databricks.com/aws/en/views/materialized)

---

## F. Performance Tuning

### F.1 The tuning loop

1. **Find the expensive work** first: `system.query.history` / `system.billing.usage` on Databricks, the History Server on OSS. Fix the top 10 queries/jobs by cost, not the ones people complain about loudest.
2. **Read the plan and the profile**: Query Profile (SQL warehouses / serverless) or Spark UI → SQL / Stages tab. Look for: bytes read vs bytes needed, shuffle size, spill, skew (max task time ≫ median), number of files.
3. **Fix data layout before tuning settings**: file sizes, clustering, partitioning, stats. Most slow Spark SQL is "too many files" or "scanning far more than needed".
4. **Then fix the query**: join strategy, filters before joins, avoid Python UDFs, avoid `SELECT *` on wide tables.
5. **Only then touch config**: shuffle partitions, broadcast threshold, memory.
6. Re-measure on the same data and cluster size.

### F.2 Data layout techniques (Spark's "index types")

| Technique | Type | When it fits | When it does not | Command |
|---|---|---|---|---|
| **Liquid clustering** | Native (Delta) | Default choice for new Delta tables > ~1 TB… and smaller ones with selective filters; filter columns change over time; high-cardinality keys | Tables read only by full scans | `CREATE TABLE … CLUSTER BY (customer_id, order_date)`; `ALTER TABLE t CLUSTER BY (…)`; `OPTIMIZE t` (incremental) |
| **Automatic liquid clustering** | Managed-service only (UC managed tables + predictive optimization) | You do not know the best keys; Databricks picks them from query history | External tables; OSS | `CREATE TABLE … CLUSTER BY AUTO` / `ALTER TABLE t CLUSTER BY AUTO` |
| **Partitioning** | Native | Very large tables with a low-cardinality column always in filters (e.g. `event_date`), each partition ≥ ~1 GB; also for retention by `DROP`/`DELETE` of whole partitions | Small tables; high-cardinality columns (creates millions of tiny files); combining with liquid clustering (not allowed) | `PARTITIONED BY (event_date)` |
| **Z-ORDER** | Native (Delta) | Existing partitioned tables where liquid clustering is not possible | New tables (use liquid clustering); more than 3–4 columns | `OPTIMIZE t ZORDER BY (customer_id)` |
| **Data skipping stats** | Native (Delta) | Always; make sure filter columns are in the first 32 or listed in `delta.dataSkippingStatsColumns` | — | `ALTER TABLE t SET TBLPROPERTIES ('delta.dataSkippingStatsColumns' = 'order_date,customer_id,city')` |
| **Bloom filter index** | Native (Databricks) | Legacy needle-in-haystack lookups on non-clustered columns | New designs (predictive I/O and clustering cover most cases) | `CREATE BLOOMFILTER INDEX ON TABLE t FOR COLUMNS (email OPTIONS (fpp=0.1))` |
| **Bucketing** | Native (OSS Hive/Parquet tables) | Repeated large joins on the same key between two tables bucketed identically | Delta tables (not supported) | `CLUSTERED BY (customer_id) INTO 64 BUCKETS` |

> Rule of thumb for partitioning: if a partition holds less than ~1 GB, you probably should not partition by that column. Over-partitioning is the most common Spark layout mistake: it creates small files, slow planning and slow `OPTIMIZE`.

### F.3 Reading an execution plan (annotated)

```sql
EXPLAIN FORMATTED
SELECT r.city, count(*) AS orders, sum(o.amount) AS revenue
FROM main.foodrun.orders o
JOIN main.foodrun.restaurants r ON o.restaurant_id = r.restaurant_id
WHERE o.order_date >= DATE'2026-12-01'
GROUP BY r.city;
```

Illustrative output (trimmed; real IDs and numbers differ):

```
== Physical Plan ==
AdaptiveSparkPlan (14)                                  ← AQE is on: the final plan may change at runtime
+- HashAggregate (13)  keys=[city]  functions=[count(1), sum(amount)]   ← final aggregate
   +- Exchange (12)  hashpartitioning(city, 200)        ← SHUFFLE #2 (200 = shuffle.partitions before AQE coalescing)
      +- HashAggregate (11)  keys=[city]  partial        ← partial aggregate before the shuffle (map-side combine)
         +- Project (10)
            +- BroadcastHashJoin (9)  [restaurant_id], Inner, BuildRight   ← good: small side broadcast, no shuffle of orders
               :- Project (4)
               :  +- Filter (3)  isnotnull(restaurant_id) AND (order_date >= 2026-12-01)
               :     +- Scan parquet main.foodrun.orders (1)
               :          PushedFilters: [IsNotNull(order_date), GreaterThanOrEqual(order_date,2026-12-01)]
               :          ReadSchema: struct<restaurant_id:int,order_date:date,amount:decimal(12,2)>   ← column pruning worked
               :          (Delta) files pruned: 812 of 1,040                 ← data skipping worked
               +- BroadcastExchange (8)                 ← restaurants is small enough to broadcast
                  +- Filter (7) isnotnull(restaurant_id)
                     +- Scan parquet main.foodrun.restaurants (6)
```

What to look for:

| In the plan | Meaning | Action if bad |
|---|---|---|
| `SortMergeJoin` with a small table on one side | Small side not broadcast | Run `ANALYZE TABLE … COMPUTE STATISTICS`, raise threshold a little, or add `/*+ BROADCAST(r) */` |
| `Exchange` count | Each one is a shuffle | Pre-aggregate, filter earlier, reuse partitioning |
| `PushedFilters: []` | Filter not pushed into the scan | Filter on raw columns, not on expressions like `CAST(order_ts AS DATE)`; use generated columns |
| `ReadSchema` with every column | `SELECT *` or a UDF reading the whole row | Select only needed columns |
| `BatchEvalPython` / `ArrowEvalPython` | Python UDF: rows cross JVM ↔ Python | Replace with built-in functions or SQL; at least use pandas (vectorized) UDFs |
| `CartesianProduct` / `BroadcastNestedLoopJoin` | Missing or non-equi join condition | Fix the join |
| Photon: operators listed as not supported | Falls back to JVM for that part | Rewrite the unsupported expression / UDF |

In the **Spark UI**, open the SQL tab for the query and check per-stage: *Shuffle Read/Write*, *Spill (Memory/Disk)*, and the task-duration summary (min / median / max). Max ≫ median means skew.

### F.4 Slow-query analysis

```sql
-- [DBX] Top 20 most expensive statements in the last 7 days
SELECT statement_id, executed_by, compute.warehouse_id,
       total_duration_ms / 1000 AS seconds,
       read_bytes / 1e9 AS gb_read,
       produced_rows,
       spilled_local_bytes / 1e9 AS gb_spilled,
       left(statement_text, 120) AS sql_head
FROM system.query.history
WHERE start_time > current_date() - INTERVAL 7 DAYS
  AND execution_status = 'FINISHED'
ORDER BY total_duration_ms DESC
LIMIT 20;

-- [DBX] Queries that read far more than they return (full scans → layout problem)
SELECT left(statement_text, 120) AS sql_head, count(*) AS runs,
       sum(read_bytes) / 1e12 AS tb_read, avg(read_files) AS avg_files, avg(pruned_files) AS avg_pruned_files
FROM system.query.history
WHERE start_time > current_date() - INTERVAL 7 DAYS
GROUP BY 1
ORDER BY tb_read DESC
LIMIT 20;
```

On OSS, the History Server (`$SPARK_HOME/sbin/start-history-server.sh`, port 18080) gives the same per-query view from event logs; `sparkMeasure` (External tool (OSS)) collects stage metrics programmatically.

### F.5 Statistics

```sql
ANALYZE TABLE main.foodrun.orders COMPUTE STATISTICS;                       -- row count, size
ANALYZE TABLE main.foodrun.orders COMPUTE STATISTICS FOR ALL COLUMNS;       -- column stats (CBO, broadcast decisions)
ANALYZE TABLE main.foodrun.orders COMPUTE STATISTICS FOR COLUMNS customer_id, order_date;
DESCRIBE EXTENDED main.foodrun.orders customer_id;                          -- see column stats
```

- Delta file-level min/max stats are collected **at write time** automatically (used for skipping).
- Table/column stats from `ANALYZE` are used by the optimizer for join strategy and order. On Databricks, **predictive optimization runs `ANALYZE`** on UC managed tables for you.

### F.6 Partitioning in practice

```sql
-- Good: big event table, filtered by day, retained by day
CREATE TABLE main.foodrun.app_events (
  event_ts TIMESTAMP, user_id BIGINT, event_type STRING, payload VARIANT,
  event_date DATE GENERATED ALWAYS AS (CAST(event_ts AS DATE))
) PARTITIONED BY (event_date);

-- A filter on event_ts is translated into a partition filter on event_date thanks to the generated column
SELECT count(*) FROM main.foodrun.app_events WHERE event_ts >= '2026-12-14';

-- Better for most new tables: liquid clustering (no partition directories, keys can change)
CREATE TABLE main.foodrun.orders_lc CLUSTER BY (order_date, restaurant_id)
AS SELECT * FROM main.foodrun.orders;
```

### F.7 Sharding

Not applicable in the database sense: Spark has no shards. Data is split into files, and any executor can read any file. "Scaling out" means adding executors (see [G](#g-scalability--high-availability)). The design questions that replace sharding are file sizes, clustering keys and the number of shuffle partitions.

### F.8 Parallelism

- Input parallelism: number of file splits (`maxPartitionBytes`, file sizes).
- Shuffle parallelism: `spark.sql.shuffle.partitions` before AQE; AQE coalesces to ~`advisoryPartitionSizeInBytes`.
- Output parallelism: number of tasks in the last stage = number of files written per partition. Use `optimizeWrite`, `REPARTITION`/`REBALANCE` hints, or AQE to avoid thousands of tiny files.

```sql
-- REBALANCE lets AQE produce evenly sized output files (Spark 3.2+)
INSERT INTO main.foodrun.orders_daily
SELECT /*+ REBALANCE(order_date) */ * FROM staging_orders;
```

### F.9 Batching and bulk load (fastest paths)

| Path | Product | Notes |
|---|---|---|
| `COPY INTO` | DBX | Idempotent bulk file load; skips already-loaded files; best for thousands (not millions) of files |
| Auto Loader (`cloudFiles`) | DBX | Incremental file discovery (directory listing or file notifications); scales to millions of files; use `trigger(availableNow=True)` for batch-style runs that stop when done |
| `read_files()` in streaming tables | DBX | SQL equivalent of Auto Loader in Lakeflow Declarative Pipelines |
| `CREATE TABLE AS SELECT` / `INSERT INTO … SELECT` | Both | Fastest one-shot rewrite |
| `MERGE INTO` | Both (Delta) | Upserts; make the `ON` clause selective (include the clustering / partition key) so fewer files are rewritten; deletion vectors cut rewrite cost |
| `INSERT INTO … REPLACE WHERE` | Delta | Idempotent reload of a slice (day, month) |
| JDBC sources | Both | Parallel reads with `partitionColumn`/`numPartitions`; for big tables prefer CDC (Debezium → Kafka) or Lakeflow Connect over full JDBC pulls |

```python
# Auto Loader as a cheap scheduled batch: processes new files, then the job (and its cluster) stops
(spark.readStream.format("cloudFiles")
   .option("cloudFiles.format", "json")
   .option("cloudFiles.schemaLocation", "/Volumes/main/foodrun/_schemas/orders")
   .load("/Volumes/main/foodrun/landing/orders/")
 .writeStream
   .option("checkpointLocation", "/Volumes/main/foodrun/_checkpoints/orders_bronze")
   .trigger(availableNow=True)
   .toTable("main.foodrun.orders_bronze"))
```

### F.10 Compaction, cleanup and small files (Delta)

```sql
-- How bad is it? numFiles / sizeInBytes → average file size
DESCRIBE DETAIL main.foodrun.orders;            -- look at numFiles and sizeInBytes

OPTIMIZE main.foodrun.orders;                    -- bin-packing (and incremental clustering for CLUSTER BY tables)
OPTIMIZE main.foodrun.orders WHERE order_date >= current_date() - INTERVAL 7 DAYS;   -- partitioned tables: recent slice only
OPTIMIZE main.foodrun.orders FULL;               -- liquid clustering: recluster everything (after changing keys)

REORG TABLE main.foodrun.orders APPLY (PURGE);   -- physically remove rows soft-deleted by deletion vectors

VACUUM main.foodrun.orders DRY RUN;              -- list files that would be deleted
VACUUM main.foodrun.orders;                      -- default retention = delta.deletedFileRetentionDuration (7 days)
```

> ⚠️ Danger: `VACUUM … RETAIN 0 HOURS` (which requires `spark.databricks.delta.retentionDurationCheck.enabled = false`) deletes files that **running queries and streams may still need** and destroys time travel. Long-running readers fail with `FileNotFoundException`, and you cannot `RESTORE` to older versions. Keep at least 7 days unless you fully understand every reader.

### F.11 Locking, concurrency and conflict prevention

Delta uses optimistic concurrency, so "lock contention" shows up as **commit conflicts**, not waits.

| Exception | Typical cause | Prevention |
|---|---|---|
| `ConcurrentAppendException` | Two writers added files to the same partition/region a `MERGE`/`UPDATE` read | Make predicates disjoint (include partition/cluster key in `MERGE … ON` and in `WHERE`); serialize writers to the same table; row-level concurrency on liquid-clustered / DV tables ([DBX], recent runtimes) reduces these |
| `ConcurrentDeleteReadException` / `ConcurrentDeleteDeleteException` | Concurrent `DELETE`/`OPTIMIZE` removed files another transaction read | Schedule `OPTIMIZE` away from heavy DML; partition by date and only optimize closed partitions |
| `ConcurrentTransactionException` | Same streaming checkpoint used by two queries | One checkpoint per stream |
| `MetadataChangedException` | Schema change during a write | Do schema changes in maintenance windows |

Retry the losing transaction with backoff (idempotent jobs make this safe). Use `delta.isolationLevel = WriteSerializable` (default) rather than `Serializable` unless you need strict reads.

### F.12 Read/write path tuning summary

| Path | Main levers |
|---|---|
| Reads | Fewer, larger files (OPTIMIZE / auto compaction) → clustering on filter columns → column pruning → Photon → disk cache |
| Joins | Broadcast small sides → AQE skew handling → pre-aggregate before join → filter before join |
| Aggregations | Partial aggregation is automatic; avoid `collect_list` on huge groups; use approximate functions (`approx_count_distinct`, `approx_percentile`) where exact is not required |
| Writes | Optimized writes, `REBALANCE`, `REPLACE WHERE` instead of delete+insert, deletion vectors for DML-heavy tables |
| Python | Built-in functions > SQL > pandas UDFs (Arrow) > row-at-a-time Python UDFs |

### F.13 Storage layout and compression

- Parquet with Snappy (fast) or ZSTD (≈10–30 % smaller, more CPU on write; reads are similar). Set `spark.sql.parquet.compression.codec` per session/job, or the Delta table's codec property ⚠️ VERIFY property name on your runtime.
- Use proper types: `DATE`/`TIMESTAMP` instead of strings, `DECIMAL(12,2)` or `BIGINT` cents for money, `VARIANT` (Spark 4.0+, DBR 15.3+) instead of JSON strings for semi-structured data you filter on.
- Target file size 128 MB–1 GB; Databricks auto-tunes target size by table size when `delta.targetFileSize` is unset.

**Official docs:** [Spark SQL performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html) · [EXPLAIN](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-explain.html) · [ANALYZE TABLE](https://spark.apache.org/docs/latest/sql-ref-syntax-aux-analyze-table.html) · [Liquid clustering](https://docs.databricks.com/aws/en/delta/clustering) · [OPTIMIZE](https://docs.databricks.com/aws/en/delta/optimize) · [VACUUM](https://docs.databricks.com/aws/en/delta/vacuum) · [Deletion vectors](https://docs.databricks.com/aws/en/delta/deletion-vectors) · [Concurrency control](https://docs.databricks.com/aws/en/optimizations/isolation-level) · [Query profile](https://docs.databricks.com/aws/en/sql/user/queries/query-profile) · [Auto Loader](https://docs.databricks.com/aws/en/ingestion/cloud-object-storage/auto-loader/)

---

## G. Scalability & High Availability

### G.1 Scaling options

| Option | Product | Label | What it scales | Notes |
|---|---|---|---|---|
| Bigger worker VMs | Both | built-in | Per-task memory, local disk | Fixes spill; fewer, larger workers also shuffle less over the network |
| More workers / executors | Both | built-in | Parallel tasks | Linear only while there are enough partitions |
| Dynamic allocation | OSS | built-in | Executors per app with load | Needs shuffle tracking or external shuffle service |
| Cluster autoscaling | DBX classic | Managed-service only | Workers between min and max | Optimized autoscaling on Premium plans ⚠️ VERIFY current plan naming |
| Serverless compute | DBX | Managed-service only | Fully automatic | Performance-optimized vs standard mode for jobs/pipelines |
| SQL warehouse size | DBX | Managed-service only | Speed of a single query | 2X-Small … 4X-Large |
| SQL warehouse min/max clusters | DBX | Managed-service only | Concurrency | IWM on serverless scales in seconds |
| Pipelines enhanced autoscaling | DBX (Lakeflow Declarative Pipelines) | Managed-service only | Streaming + batch pipeline workers | Scales on backlog, also down |
| Write scaling | Both | built-in | Concurrent writers to one table | Limited by commit conflicts, not compute; split by partition/cluster key |

### G.2 Failure model and what provides recovery

| Failure | What happens | Who recovers it | Label |
|---|---|---|---|
| Task failure | Retried (up to 4 times) | Spark scheduler | built-in |
| Executor / worker loss (incl. spot reclaim) | Its tasks rerun; lost shuffle outputs recomputed from lineage | Spark + cluster manager / Databricks replaces the node | built-in |
| Driver failure | **Application fails.** Notebook state lost | Job retries (`max_retries` per task), streaming restarts from checkpoint | built-in (jobs) / requires external infra (OSS: YARN `spark.yarn.maxAppAttempts`, K8s operator restart policy) |
| Availability-zone loss | Classic clusters in that AZ fail | Databricks can launch in another AZ (`zone_id: auto` on AWS) ⚠️ VERIFY per cloud; serverless handled by Databricks | Managed-service only |
| Region loss | Workspace and compute unavailable | You: DR workspace in a second region | requires external infra |
| Bad write / accidental delete | Data wrong, not lost | Delta time travel, `RESTORE`, `UNDROP` | built-in (Delta) |

### G.3 Streaming HA

- Structured Streaming is **exactly-once to Delta** with a checkpoint location. Restarting a failed stream continues from the last committed micro-batch.
- On Databricks jobs, set task retries to unlimited for continuous streams, and use **jobs compute** (not all-purpose) so a crashed stream gets a fresh cluster.
- One checkpoint per stream; never share or copy checkpoints between streams.

### G.4 Load balancing and routing

- SQL warehouses balance queries across their clusters automatically.
- Separate workloads by warehouse/cluster rather than by query routing: e.g. a small serverless warehouse for dashboards, a larger one for dbt, jobs compute for ETL.
- OSS: Kyuubi HA (several servers + ZooKeeper/etcd discovery) for the SQL gateway; YARN queues / K8s namespaces for isolation.

### G.5 Backup, restore and PITR

There is no `pg_dump` for a lakehouse. Protection is layered:

| Need | Mechanism | Label | Command / note |
|---|---|---|---|
| Undo a bad write | Time travel / `RESTORE` within `logRetentionDuration` and `deletedFileRetentionDuration` | built-in (Delta) | `RESTORE TABLE t TO TIMESTAMP AS OF '2026-12-14 09:00'` |
| Recover a dropped UC managed table | `UNDROP` within the retention window (7 days ⚠️ VERIFY) | Managed-service only | `UNDROP TABLE main.foodrun.orders` |
| Point-in-time copy | `DEEP CLONE` (full copy of files + metadata); incremental re-clone copies only new files | built-in (Delta) | `CREATE OR REPLACE TABLE backup.foodrun.orders DEEP CLONE main.foodrun.orders` |
| Cheap dev copy | `SHALLOW CLONE` (metadata only, points to source files) | built-in (Delta) | Not a backup: source `VACUUM` can break it |
| Cross-region copy | Deep clone into a DR region on a schedule; storage replication (S3 CRR, GRS/RA-GRS, GCS dual-region) plus metadata re-registration; Delta Sharing | requires external infra | Storage replication alone does not copy Unity Catalog metadata |
| Object-level protection | S3 versioning / Object Lock, ADLS soft delete, GCS object versioning | Managed-service only (cloud) | Guards against `rm -r` mistakes outside Spark |
| Code and config | Git + Databricks Asset Bundles / Terraform | External tool (OSS) | Rebuild workspace objects in a new region from code |

### G.6 DR patterns and typical RPO/RTO

Ranges below are what these patterns typically achieve in practice; they are not guarantees, and depend on data volume and how well the runbook is rehearsed.

| Pattern | Typical RPO | Typical RTO | Cost | Notes |
|---|---|---|---|---|
| Time travel / RESTORE only (same region) | Minutes (last good version) | Minutes | Storage of retained files | Covers bad writes, not region loss |
| Scheduled deep clone to another region (hourly/daily) | 1–24 h | Hours (re-point jobs, re-create compute) | 2× storage + clone compute + egress | Most common lakehouse DR |
| Storage geo-replication + IaC-built standby workspace | Minutes–hours (replication lag) | 1–8 h (metadata re-registration, job redeploy) | 2× storage + egress | Needs a tested script to register tables in the DR metastore |
| Active-passive with streaming replication of sources (e.g. Kafka MirrorMaker → both regions) | Minutes | < 1 h | Near 2× compute for ingest | For tight SLAs |
| Active-active (both regions ingest and serve) | ~0 | Minutes | ≥ 2× everything | Rarely worth it for analytics |

**Official docs:** [Spark job scheduling and fault tolerance](https://spark.apache.org/docs/latest/job-scheduling.html) · [Structured Streaming fault tolerance](https://spark.apache.org/docs/latest/streaming/index.html) · [Databricks autoscaling](https://docs.databricks.com/aws/en/compute/configure#autoscaling) · [SQL warehouse behavior](https://docs.databricks.com/aws/en/compute/sql-warehouse/warehouse-behavior) · [Delta clone](https://docs.databricks.com/aws/en/delta/clone) · [Time travel and RESTORE](https://docs.databricks.com/aws/en/delta/history) · [Databricks disaster recovery](https://docs.databricks.com/aws/en/admin/disaster-recovery)

---
## H. Resource Utilization & Cost Optimization

This is where Spark and Databricks differ most from a database server. You pay for **compute only while it runs** (VM hours + DBUs on Databricks; VM hours on OSS) and for **storage forever**. Waste comes from compute that runs while nobody uses it, compute that is bigger than the work, and data nobody reads.

Cost formula to keep in mind (Databricks classic): **cost ≈ (DBU rate × DBUs per hour + VM price per hour) × hours × nodes**. Serverless and SQL warehouses fold the VM price into the DBU rate. DBU rates differ by compute type (jobs < all-purpose; serverless and Photon have their own rates) and by cloud, region and plan; read them from `system.billing.list_prices` rather than from blog posts.

### H.1 Detecting over-provisioned resources

| Signal | Where | Investigation trigger |
|---|---|---|
| Low average CPU on workers | `system.compute.node_timeline` (cpu_user_percent) / Ganglia-style metrics on OSS | Average < 30 % over the job's runtime |
| Low memory use, no spill | `node_timeline.mem_used_percent`, Spark UI spill columns = 0 | Memory < 50 % and zero spill on all stages |
| Autoscaling cluster pinned at minimum | `system.compute.node_timeline` node count | Never scales above min → min is too high or max unnecessary |
| Warehouse rarely runs > 1 cluster but max is high | `system.compute.warehouse_events` | Harmless for cost (you only pay for running clusters), but check size |
| Warehouse size larger than needed | Query profile: queries finish in < 1–2 s with no spill | Try one size smaller and compare p95 duration |
| Long idle time before termination | Cluster events: last command vs terminate time | Idle tail > 20 % of cluster uptime |
| All-purpose clusters running scheduled jobs | `system.billing.usage` where `sku_name` like '%ALL_PURPOSE%' and `usage_metadata.job_id` is not null | Any — move to jobs compute |

```sql
-- [DBX] Average CPU and memory per cluster over the last 7 days (low = over-provisioned)
SELECT cluster_id,
       round(avg(cpu_user_percent + cpu_system_percent), 1) AS avg_cpu_pct,
       round(avg(mem_used_percent), 1)                      AS avg_mem_pct,
       count(DISTINCT instance_id)                          AS nodes_seen
FROM system.compute.node_timeline
WHERE start_time > current_date() - INTERVAL 7 DAYS
GROUP BY cluster_id
HAVING avg_cpu_pct < 30
ORDER BY avg_cpu_pct;
```

### H.2 Detecting under-provisioned resources

| Signal | Where | Investigation trigger |
|---|---|---|
| Spill to disk on large stages | Spark UI / query profile "spilled" | Spill > input size on a stage |
| Executor OOM / container kills | Driver log, cluster event log | Any repeated occurrence |
| Queueing on warehouses | `system.query.history.waiting_at_capacity_duration_ms` | p95 queue > a few seconds at peak → raise `max_num_clusters` |
| Tasks waiting for slots | Spark UI: many pending tasks, all cores busy for the whole job | Job duration violates SLA |
| `cpu_wait_percent` high | `node_timeline` | I/O wait > 20 % → local disk too slow / too small |
| Driver at 100 % CPU while executors idle | Compute metrics for the driver node | Driver bottleneck (too many small files, `collect()`, Python on driver) |

### H.3 Right-sizing procedure

1. Pick one job or warehouse and record a baseline from system tables: duration, DBUs, $ per run.
2. Fix layout and query problems first ([F](#f-performance-tuning)); they often halve cost with no sizing change.
3. Turn on Photon for SQL-heavy jobs and compare **total cost per run** (Photon's higher DBU rate vs fewer hours).
4. For batch jobs: try one step smaller VM type or fewer workers. Keep it if the SLA still holds.
5. For warehouses: go one size down; check p95 query duration and spill. Set max clusters from peak concurrency.
6. Move scheduled work from all-purpose to jobs compute or serverless jobs; nightly jobs to serverless **standard** mode.
7. Add spot workers (with on-demand driver) for fault-tolerant batch.
8. Re-measure for a full week (weekly peaks matter), then encode the result in a compute policy or bundle.

### H.4 Idle detection, auto-suspend and scale-to-zero

| Compute | Idle control | Default | Recommended | Label |
|---|---|---|---|---|
| All-purpose cluster | `autotermination_minutes` | UI pre-fill (see C.4); 0 = never | 15–30 min personal, 60 shared; enforce via policy | Managed-service only |
| Jobs compute | Ends with the job | — | Use job clusters per job; share one job cluster across tasks of the same job | Managed-service only |
| Serverless notebooks / jobs | Automatic | — | Nothing to configure; detach idle notebooks | Managed-service only |
| SQL warehouse serverless | Auto stop | 10 min | 5 min (UI) or 1–2 min (API) for spiky use | Managed-service only |
| SQL warehouse pro / classic | Auto stop | 45 min | 10–20 min; consider moving to serverless | Managed-service only |
| Instance pool | `min_idle_instances`, `idle_instance_autotermination_minutes` | 0 / 60 ⚠️ VERIFY | Min idle 0 except for latency-critical pools | Managed-service only |
| [OSS] Spark app | Dynamic allocation to `minExecutors=0`; Kyuubi engine idle timeout | Off | On | Native / External tool (OSS) |
| [OSS] EMR cluster | EMR auto-termination (idle timeout) | Off unless set ⚠️ VERIFY | 1 h for ad-hoc clusters; EMR Serverless for spiky jobs | Managed-service only |

```bash
# [DBX] set a short auto stop through the API (UI minimum is 5 for serverless)
databricks warehouses edit <warehouse-id> --json '{"auto_stop_mins": 1}'

# [DBX] list running all-purpose clusters that never auto-terminate
databricks clusters list --output json | jq -r \
  '.[] | select(.state=="RUNNING" and (.autotermination_minutes // 0)==0) | "\(.cluster_id)\t\(.cluster_name)\t\(.creator_user_name)"'
```

### H.5 Autoscaling options and limits

| Option | Scales | Limits / gotchas |
|---|---|---|
| Classic cluster autoscaling | Workers between min/max | Scale-up takes minutes (VM boot) unless a pool is used; scale-down removes idle workers; does not help single-task bottlenecks |
| Dynamic allocation (OSS) | Executors | Needs shuffle tracking / shuffle service; cached executors never scale down unless `cachedExecutorIdleTimeout` set |
| Serverless jobs / notebooks | Automatic | Mode choice: performance-optimized (starts < 1 min, default) vs standard (4–6 min start, fewer DBUs) |
| SQL warehouse (serverless) | Clusters with IWM, seconds | Size is fixed per warehouse; concurrency scales, single-query speed does not |
| SQL warehouse (pro/classic) | Clusters, minutes | Slower scale-up; no IWM |
| Lakeflow Declarative Pipelines enhanced autoscaling | Pipeline workers by backlog | Classic pipelines only; serverless pipelines are automatic |

### H.6 Workload isolation and query cost controls

| Control | Product | What it does | How |
|---|---|---|---|
| Separate warehouses per workload | DBX | Dashboards cannot be slowed by dbt runs | One serverless warehouse each, with its own size and max clusters |
| Compute policies | DBX | Limit node types, max workers, force auto-termination, force tags, force spot | Admin → Compute → Policies |
| Budget policies (serverless) | DBX | Tag serverless usage to a team/budget | Account console; assign to users/groups ⚠️ VERIFY feature name/status |
| Budgets and alerts | DBX | Email when spend crosses a threshold | Account console → Usage → Budgets |
| `STATEMENT_TIMEOUT` | DBX SQL | Caps query run time | Admin SQL configuration, or per session |
| Query Watchdog | DBX classic | Kills exploding queries on all-purpose clusters | `spark.databricks.queryWatchdog.*` |
| Warehouse permissions (`CAN USE`) | DBX | Only listed groups can burn a given warehouse | Warehouse permissions |
| YARN queues / capacity scheduler | OSS | Guaranteed and max share per team | `capacity-scheduler.xml` |
| K8s `ResourceQuota` / priority classes | OSS | Caps per namespace | Kubernetes |
| Fair scheduler pools | Both (classic) | Share one app fairly between concurrent queries | `spark.scheduler.mode=FAIR`, `spark.scheduler.pool` |

Example compute policy that removes the most common waste:

```json
{
  "autotermination_minutes": { "type": "range", "minValue": 10, "maxValue": 60, "defaultValue": 20 },
  "autoscale.max_workers":   { "type": "range", "maxValue": 8, "defaultValue": 4 },
  "node_type_id":            { "type": "allowlist", "values": ["<small-node-type>", "<medium-node-type>"], "defaultValue": "<small-node-type>" },
  "spark_version":           { "type": "regex", "pattern": "1[78]\\.[0-9]+\\.x-.*" },
  "aws_attributes.availability": { "type": "fixed", "value": "SPOT_WITH_FALLBACK" },
  "aws_attributes.first_on_demand": { "type": "fixed", "value": 1 },
  "custom_tags.team":        { "type": "unlimited", "isOptional": false }
}
```

### H.7 Storage lifecycle

| Lever | Saves | How |
|---|---|---|
| `VACUUM` (or predictive optimization) | Files no longer referenced by any retained version | Weekly at least; keep 7-day retention |
| Shorter `deletedFileRetentionDuration` on high-churn staging tables | Storage of MERGE/OVERWRITE leftovers | e.g. `interval 2 days` on scratch/staging tables only |
| Drop unused tables / clones | Storage + metadata | Find tables with no reads in `system.access.table_lineage` / audit logs |
| `DELETE` old rows + VACUUM, or drop old partitions | Data past retention | Retention jobs; partitions make this cheap |
| Cloud lifecycle rules on raw landing zones | Raw files already ingested | S3 lifecycle / ADLS lifecycle to cool/archive tiers after N days (never on Delta table paths that are still referenced) |
| ZSTD for cold tables | 10–30 % storage | Rewrite with zstd codec |
| Avoid Change Data Feed where nobody reads it | `_change_data` files | `delta.enableChangeDataFeed=false` |

> ⚠️ Danger: never put an object-storage lifecycle rule that deletes or archives files under a **Delta table path**. Delta still references those files; queries fail and the table becomes unreadable. Use `VACUUM` and Delta retention instead.

### H.8 Network and egress cost notes

- Keep the workspace, its storage and the data in the **same region**. Cross-region reads are billed per GB and slower.
- Classic compute in a customer VPC/VNet pulls data through NAT gateways if storage endpoints are not set up: use **S3 gateway endpoints**, **Azure service endpoints / private endpoints**, or **Private Google Access** so data does not go through billed NAT ⚠️ VERIFY current pricing per cloud.
- Serverless compute reaching your storage across regions or via private connectivity may carry networking charges ⚠️ VERIFY Databricks serverless networking pricing.
- Delta Sharing to recipients in other regions/clouds causes egress on the provider side; consider sharing from a replica in the recipient's region.

### H.9 Waste Hunt checklist

Run these monthly (or schedule them as a dashboard).

```sql
-- 1. Spend by product and SKU, last 30 days (list price)
SELECT u.billing_origin_product, u.sku_name,
       round(sum(u.usage_quantity * p.pricing.default), 2) AS list_cost
FROM system.billing.usage u
JOIN system.billing.list_prices p
  ON u.sku_name = p.sku_name AND u.cloud = p.cloud
 AND u.usage_start_time >= p.price_start_time
 AND (p.price_end_time IS NULL OR u.usage_start_time < p.price_end_time)
WHERE u.usage_date >= current_date() - INTERVAL 30 DAYS
GROUP BY ALL ORDER BY list_cost DESC;

-- 2. Scheduled jobs running on all-purpose compute (should be jobs compute)
SELECT usage_metadata.job_id, usage_metadata.cluster_id, sum(usage_quantity) AS dbus
FROM system.billing.usage
WHERE sku_name LIKE '%ALL_PURPOSE%' AND usage_metadata.job_id IS NOT NULL
  AND usage_date >= current_date() - INTERVAL 30 DAYS
GROUP BY ALL ORDER BY dbus DESC;

-- 3. Clusters with no auto-termination or a very long one (latest config per cluster)
SELECT cluster_id, cluster_name, owned_by, auto_termination_minutes
FROM system.compute.clusters
WHERE delete_time IS NULL
QUALIFY row_number() OVER (PARTITION BY cluster_id ORDER BY change_time DESC) = 1
  AND (auto_termination_minutes IS NULL OR auto_termination_minutes = 0 OR auto_termination_minutes > 120);

-- 4. Untagged spend (cannot be attributed to a team)
SELECT sku_name, sum(usage_quantity) AS dbus
FROM system.billing.usage
WHERE usage_date >= current_date() - INTERVAL 30 DAYS
  AND (custom_tags IS NULL OR NOT map_contains_key(custom_tags, 'team'))
GROUP BY ALL ORDER BY dbus DESC;

-- 5. Warehouses: hours running vs hours with queries (idle tail)
SELECT warehouse_id, event_type, count(*) AS events
FROM system.compute.warehouse_events
WHERE event_time >= current_date() - INTERVAL 7 DAYS
GROUP BY ALL ORDER BY warehouse_id;
```

| # | Check | How |
|---|---|---|
| 1 | Top cost drivers by product/SKU | Query 1 |
| 2 | Jobs on all-purpose compute | Query 2 |
| 3 | Clusters without (or with very long) auto-termination | Query 3; `databricks clusters list` |
| 4 | Untagged spend | Query 4; then enforce tags in policies |
| 5 | Warehouses kept awake by dashboard refreshes | Query 5 + dashboard schedules |
| 6 | Pro/classic warehouses that could be serverless | Warehouse list; compare auto stop 45 min vs 5 min |
| 7 | Low-CPU clusters | H.1 query |
| 8 | Jobs that could use spot workers | Job cluster JSON: `availability` = ON_DEMAND for batch |
| 9 | Nightly serverless jobs in performance-optimized mode | Job settings `performance_target` |
| 10 | Tables never vacuumed | `DESCRIBE HISTORY t` (no `VACUUM END` in 30 days) or predictive optimization disabled |
| 11 | Small-file tables | `DESCRIBE DETAIL` → `sizeInBytes / numFiles` < 32 MB |
| 12 | Tables nobody reads | `system.access.table_lineage` (no read events in 90 days) |
| 13 | Instance pools with idle instances > 0 | Pools UI / `databricks instance-pools list` |
| 14 | Old runtimes (missing performance improvements, near end of support) | `system.compute.clusters.dbr_version` |
| 15 | [OSS] Apps with dynamic allocation off or `maxExecutors` unset | `spark-defaults.conf`, History Server environment tab |

**Official docs:** [Billable usage system table](https://docs.databricks.com/aws/en/admin/system-tables/billing) · [Pricing system table](https://docs.databricks.com/aws/en/admin/system-tables/pricing) · [Compute system tables](https://docs.databricks.com/aws/en/admin/system-tables/compute) · [Query history system table](https://docs.databricks.com/aws/en/admin/system-tables/query-history) · [Compute policies](https://docs.databricks.com/aws/en/admin/clusters/policies) · [Cost optimization best practices](https://docs.databricks.com/aws/en/lakehouse-architecture/cost-optimization/best-practices) · [Serverless performance modes](https://docs.databricks.com/aws/en/compute/serverless/performance-modes) · [Manage compute (auto termination)](https://docs.databricks.com/aws/en/compute/clusters-manage) · [Spark dynamic allocation](https://spark.apache.org/docs/latest/job-scheduling.html#dynamic-resource-allocation)

---

## I. Security & Access Management

### I.1 Authentication

| Method | Product | Label | Notes |
|---|---|---|---|
| Workspace SSO (SAML / OIDC) + SCIM provisioning | DBX | Managed-service only | Users and groups synced from the IdP (Entra ID, Okta, …) |
| OAuth user-to-machine (U2M) | DBX | Managed-service only | `databricks auth login`; short-lived tokens |
| OAuth machine-to-machine (M2M) for service principals | DBX | Managed-service only | Preferred for jobs, CI and apps |
| Personal access tokens (PATs) | DBX | Managed-service only | Avoid for automation; set max lifetime; admins can disable |
| Kerberos | OSS | Native | For HDFS, YARN, Hive Metastore on secured Hadoop |
| `spark.authenticate` shared secret | OSS | Native | Between driver and executors |
| LDAP / Kerberos on Thrift Server or Kyuubi | OSS | Native / External tool (OSS) | `hive.server2.authentication`, `kyuubi.authentication` |

### I.2 Authorization and least privilege (Unity Catalog)

Privileges are hierarchical: `USE CATALOG` → `USE SCHEMA` → object privilege (`SELECT`, `MODIFY`, `CREATE TABLE`, `READ VOLUME`, `WRITE VOLUME`, `EXECUTE`…). Grant to **groups**, never to individual users; run production jobs as **service principals**.

```sql
-- Analysts: read-only on the curated gold schema
GRANT USE CATALOG ON CATALOG prod TO `foodrun-analysts`;
GRANT USE SCHEMA, SELECT ON SCHEMA prod.gold TO `foodrun-analysts`;

-- ETL service principal: write to silver/gold only
GRANT USE CATALOG ON CATALOG prod TO `sp-foodrun-etl`;
GRANT USE SCHEMA, SELECT, MODIFY, CREATE TABLE ON SCHEMA prod.silver TO `sp-foodrun-etl`;
GRANT USE SCHEMA, SELECT, MODIFY, CREATE TABLE ON SCHEMA prod.gold   TO `sp-foodrun-etl`;
GRANT READ VOLUME ON VOLUME prod.bronze.landing TO `sp-foodrun-etl`;

-- Who can use which compute (workspace-level ACLs, not SQL grants):
--   warehouse "CAN USE" to foodrun-analysts; cluster policy "CAN USE" to data engineers only
SHOW GRANTS ON SCHEMA prod.gold;
```

**[OSS]** Spark has no built-in table authorization. Options: Hive Metastore with Apache Ranger (External tool (OSS)) via Kyuubi's Ranger authz plugin, storage-level ACLs (HDFS/S3 IAM), or the open-source Unity Catalog server.

### I.3 Row-level and column-level security

| Feature | Product | Label |
|---|---|---|
| Row filters (`ALTER TABLE … SET ROW FILTER fn ON (col)`) | DBX (UC) | Native (Databricks) |
| Column masks (`ALTER TABLE … ALTER COLUMN c SET MASK fn`) | DBX (UC) | Native (Databricks) |
| Attribute-based access control with governed tags (ABAC policies) | DBX (UC) | Managed-service only ⚠️ VERIFY GA status in your region |
| Dynamic views (`is_account_group_member()` in a view) | DBX | Native |
| Ranger row filter / masking policies | OSS (Hive/Kyuubi) | External tool (OSS) |

```sql
-- Each city manager sees only their city's orders
CREATE OR REPLACE FUNCTION prod.security.city_filter(city STRING)
RETURN is_account_group_member('foodrun-admins')
    OR is_account_group_member(concat('city-', lower(city)));

ALTER TABLE prod.gold.orders SET ROW FILTER prod.security.city_filter ON (city);
```

Row filters and masks need compute that enforces them: SQL warehouses, serverless, or classic clusters in **Standard** access mode (and Dedicated on recent runtimes ⚠️ VERIFY runtime minimum).

### I.4 Encryption

| Layer | [OSS] | [DBX] |
|---|---|---|
| At rest (data files) | Object store encryption (SSE-S3 / SSE-KMS, ADLS SSE, GCS CMEK) | Same, plus **customer-managed keys** for managed storage and workspace storage (Enterprise plan ⚠️ VERIFY plan names) |
| At rest (local disks: shuffle, spill, cache) | `spark.io.encryption.enabled=true` | Local disk encryption option on clusters (`enable_local_disk_encryption`) |
| In transit (client ↔ endpoint) | TLS on Thrift Server / Kyuubi (`hive.server2.use.SSL`) | TLS 1.2+ always |
| In transit (intra-cluster) | `spark.network.crypto.enabled=true`, `spark.ssl.*` | Optional inter-node encryption via init script / setting ⚠️ VERIFY current mechanism |

```properties
# spark-defaults.conf — [OSS] encrypt everything between and inside Spark processes
spark.authenticate                 true
spark.network.crypto.enabled       true
spark.io.encryption.enabled        true
spark.ssl.ui.enabled               true
spark.ssl.ui.keyStore              /etc/spark/tls/keystore.jks
spark.ssl.ui.keyStorePassword      <from-secret-store>
```

### I.5 Secret management

- **[DBX]** Secret scopes (Databricks-backed or Azure Key Vault-backed): `dbutils.secrets.get("scope", "key")` in code, `{{secrets/scope/key}}` in Spark config and environment variables. Values are redacted in notebook output.
- **[DBX]** For cloud storage, use **storage credentials + external locations** in Unity Catalog (IAM role / managed identity / service account) instead of keys in Spark config.
- **[OSS]** Hadoop credential providers (`hadoop.security.credential.provider.path`), Kubernetes secrets mounted into pods, or the cloud's instance profile / workload identity. Never put keys in `spark-defaults.conf` committed to Git.

```bash
databricks secrets create-scope foodrun
databricks secrets put-secret foodrun pg_password       # prompts for the value
databricks secrets put-acl foodrun sp-foodrun-etl READ
```

### I.6 Network restrictions

| Control | Product | Notes |
|---|---|---|
| IP access lists | DBX | Allow-list corporate IP ranges for workspace UI/API |
| Private Link (AWS / Azure) / Private Service Connect (GCP) | DBX | Front-end (users → workspace) and back-end (compute → control plane) private paths |
| Secure cluster connectivity (no public IPs) | DBX | Default for new workspaces ⚠️ VERIFY |
| Serverless egress control (network policies) | DBX | Restrict which destinations serverless compute can reach ⚠️ VERIFY GA status |
| VPC/VNet injection + firewall | DBX classic | Your own network for classic compute |
| Security groups / K8s NetworkPolicy | OSS | Restrict driver UI (4040), Thrift (10000), Spark Connect (15002) to trusted ranges |

### I.7 Audit logging

```sql
-- [DBX] who read a sensitive table in the last 7 days
SELECT event_time, user_identity.email, action_name, request_params
FROM system.access.audit
WHERE event_date >= current_date() - INTERVAL 7 DAYS
  AND action_name IN ('getTable', 'commandSubmit')
  AND request_params['full_name_arg'] = 'prod.gold.customers'
ORDER BY event_time DESC;
```

- **[DBX]** `system.access.audit` (account + workspace events), verbose audit logs (notebook commands) as an option, and table lineage in `system.access.table_lineage` / `column_lineage`.
- **[OSS]** Spark itself has no audit log beyond event logs. Use Ranger audit (via Kyuubi/Hive), storage access logs (S3 server access logs / CloudTrail data events, ADLS diagnostic logs).

### I.8 Data masking and backup encryption

- Masking: column masks (I.3), or hashed / tokenised columns created in the silver layer.
- Backups (deep clones) inherit the encryption of their target storage location; put DR copies in a bucket/container with its own KMS key and restricted access.

### I.9 Hardening checklist (short)

- [ ] Unity Catalog enabled; no data in DBFS root or legacy mounts
- [ ] All production jobs run as service principals with OAuth M2M
- [ ] PAT lifetime limited (or PATs disabled for users)
- [ ] Clusters in Standard or Dedicated access mode (no "No isolation shared")
- [ ] Compute policies restrict who can create unrestricted clusters
- [ ] IP access lists and/or Private Link enabled
- [ ] Secrets only in secret scopes / UC credentials
- [ ] Row filters / masks on PII tables; grants to groups only
- [ ] Audit system tables retained and reviewed
- [ ] [OSS] `spark.authenticate`, network and I/O encryption on; UI ports not exposed publicly

**Official docs:** [Spark security](https://spark.apache.org/docs/latest/security.html) · [Unity Catalog privileges](https://docs.databricks.com/aws/en/data-governance/unity-catalog/manage-privileges/privileges) · [Row filters and column masks](https://docs.databricks.com/aws/en/tables/row-and-column-filters) · [Secret management](https://docs.databricks.com/aws/en/security/secrets/) · [OAuth M2M](https://docs.databricks.com/aws/en/dev-tools/auth/oauth-m2m) · [IP access lists](https://docs.databricks.com/aws/en/security/network/front-end/ip-access-list) · [Audit log system table](https://docs.databricks.com/aws/en/admin/system-tables/audit-logs) · [Customer-managed keys](https://docs.databricks.com/aws/en/security/keys/) · [Apache Kyuubi authz](https://kyuubi.readthedocs.io/en/master/security/authorization/spark/index.html)

---

## J. Monitoring & Observability

### J.1 System views, UIs and commands

| Tool | Product | What it shows |
|---|---|---|
| Spark UI (driver, port 4040) | Both (classic) | Jobs, stages, tasks, SQL plans with runtime metrics, storage (cache), executors, environment |
| Spark History Server (port 18080) | OSS | Same UI for finished apps, from event logs |
| Query Profile | DBX (SQL warehouses, serverless) | Operator-level time, rows, bytes, spill, Photon coverage, cache hits |
| Compute metrics UI | DBX classic | CPU, memory, network, disk per node (replaced Ganglia) |
| `system.query.history` | DBX | Every warehouse/serverless statement with timing and I/O |
| `system.billing.usage` / `system.billing.list_prices` | DBX | DBU usage with tags and job/warehouse/cluster IDs |
| `system.compute.clusters`, `node_types`, `node_timeline`, `warehouse_events`, `warehouses` | DBX | Compute config history, per-node minute metrics, warehouse scaling |
| `system.lakeflow.jobs`, `job_tasks`, `job_run_timeline`, `job_task_run_timeline` | DBX | Job runs, durations, results |
| `system.storage.predictive_optimization_operations_history` | DBX | What predictive optimization did and what it cost |
| `system.access.audit`, `table_lineage`, `column_lineage` | DBX | Security and lineage |
| `DESCRIBE HISTORY` / `DESCRIBE DETAIL` | Both (Delta) | Per-table write history, file counts, sizes |
| Streaming query progress (`query.lastProgress`, `StreamingQueryListener`) | Both | Input rate, processing rate, batch duration, state size |
| Lakeflow pipeline event log | DBX | Pipeline flow progress, data quality expectations |
| Lakehouse (data quality) monitoring | DBX | Profile and drift metrics on tables |

### J.2 Key metrics and what "bad" looks like

| Metric | Source | Bad looks like |
|---|---|---|
| Task duration skew (max / median) | Spark UI stage summary | > 5–10× |
| Spill (disk) | Spark UI / query profile | Any large spill on hot jobs |
| GC time / task time | Spark UI executors tab | > 10 % |
| Shuffle read/write per stage | Spark UI | Shuffle ≫ input (exploding join) |
| Files read vs pruned | Query profile / `system.query.history` (`read_files`, `pruned_files`) | Few files pruned on selective queries |
| Warehouse queue time | `system.query.history.waiting_at_capacity_duration_ms` | p95 > a few seconds |
| Streaming: processing rate < input rate | `lastProgress` | Backlog grows each batch |
| Streaming: batch duration vs trigger | `lastProgress.durationMs` | Batch longer than trigger interval |
| Streaming: state store size | `stateOperators[].memoryUsedBytes` | Grows without bound (missing watermark) |
| Job duration trend | `system.lakeflow.job_run_timeline` | Creeps up week over week (small files, data growth) |
| Driver CPU / memory | Compute metrics | Driver saturated while executors idle |
| DBUs per day per team | `system.billing.usage` | Unexplained jumps |

### J.3 Integrations

| Integration | Product | Notes |
|---|---|---|
| Prometheus | OSS | Native `PrometheusServlet` sink (`*.sink.prometheusServlet.class=org.apache.spark.metrics.sink.PrometheusServlet`) and executor metrics endpoint (`spark.ui.prometheus.enabled`, default `true` in Spark 4.x ⚠️ VERIFY version); on K8s scrape the driver service |
| JMX → Prometheus | OSS | `JmxSink` + Prometheus JMX exporter java agent (External tool (OSS)) |
| Grafana | OSS | Community dashboards exist; no official Apache Spark dashboard ID ⚠️ VERIFY before citing one |
| OpenTelemetry | Both | No native OTel exporter in Spark; use JMX/Prometheus bridges; Databricks system tables can be exported |
| Datadog | Both | Datadog Spark integration and Databricks integration (init script agent on classic; system-table-based cost monitoring) |
| Cloud native | DBX | Azure: diagnostic settings for Databricks logs to Log Analytics; AWS: audit log delivery to S3; GCP: Cloud Logging |
| Databricks SQL alerts / dashboards | DBX | Build alerts directly on system tables (e.g. daily DBU threshold) |
| sparkMeasure | Both | External tool (OSS) to collect stage/task metrics from code |

```properties
# $SPARK_HOME/conf/metrics.properties — [OSS] expose Prometheus metrics on the driver UI port
*.sink.prometheusServlet.class=org.apache.spark.metrics.sink.PrometheusServlet
*.sink.prometheusServlet.path=/metrics/prometheus
master.sink.prometheusServlet.path=/metrics/master/prometheus
applications.sink.prometheusServlet.path=/metrics/applications/prometheus
```

### J.4 Slow query logging

Spark has no slow-query log file. Use:

- **[DBX]** `system.query.history` (warehouses and serverless) and job run timelines; set SQL alerts on queries over N minutes.
- **[OSS]** Event logs + History Server, or a JVM `QueryExecutionListener` / `SparkListener` (written in Scala or Java and shipped in a JAR; PySpark has no Python API for SQL execution listeners) that logs queries over a threshold:

```properties
# Register a JVM listener class you ship in a JAR
spark.sql.queryExecutionListeners   com.foodrun.monitoring.SlowQueryListener
spark.extraListeners                com.foodrun.monitoring.StageMetricsListener
```

### J.5 Top 15 monitoring queries / commands

```sql
-- 1. [DBX] Running and queued statements now
SELECT statement_id, executed_by, execution_status, start_time, left(statement_text, 80) AS sql_head
FROM system.query.history
WHERE execution_status IN ('RUNNING', 'QUEUED') ORDER BY start_time;

-- 2. [DBX] Slowest statements, last 24 h
SELECT left(statement_text, 100) AS sql_head, total_duration_ms, read_bytes, spilled_local_bytes
FROM system.query.history WHERE start_time > current_timestamp() - INTERVAL 24 HOURS
ORDER BY total_duration_ms DESC LIMIT 20;

-- 3. [DBX] Warehouse queueing p95 per warehouse, last 7 days
SELECT compute.warehouse_id, percentile(waiting_at_capacity_duration_ms, 0.95) AS p95_queue_ms
FROM system.query.history WHERE start_time > current_date() - INTERVAL 7 DAYS GROUP BY 1;

-- 4. [DBX] DBUs per day per SKU
SELECT usage_date, sku_name, sum(usage_quantity) AS dbus
FROM system.billing.usage WHERE usage_date > current_date() - INTERVAL 14 DAYS
GROUP BY ALL ORDER BY usage_date, dbus DESC;

-- 5. [DBX] Most expensive jobs, last 30 days
SELECT usage_metadata.job_id, sum(usage_quantity) AS dbus
FROM system.billing.usage WHERE usage_metadata.job_id IS NOT NULL AND usage_date > current_date() - INTERVAL 30 DAYS
GROUP BY 1 ORDER BY dbus DESC LIMIT 20;

-- 6. [DBX] Failed job runs, last 24 h
SELECT job_id, run_id, result_state, period_start_time, period_end_time
FROM system.lakeflow.job_run_timeline
WHERE period_start_time > current_timestamp() - INTERVAL 24 HOURS AND result_state NOT IN ('SUCCEEDED')
ORDER BY period_start_time DESC;

-- 7. [DBX] Job duration trend (spot regressions)
SELECT job_id, date(period_start_time) AS day,
       avg(unix_timestamp(period_end_time) - unix_timestamp(period_start_time)) / 60 AS avg_minutes
FROM system.lakeflow.job_run_timeline
WHERE period_start_time > current_date() - INTERVAL 30 DAYS
GROUP BY ALL ORDER BY job_id, day;

-- 8. [DBX] Cluster CPU/memory in the last hour
SELECT cluster_id, avg(cpu_user_percent) AS cpu, avg(mem_used_percent) AS mem
FROM system.compute.node_timeline WHERE start_time > current_timestamp() - INTERVAL 1 HOUR GROUP BY 1;

-- 9. [Both] Table health: file count and average file size
DESCRIBE DETAIL main.foodrun.orders;

-- 10. [Both] Recent writes and maintenance on a table
SELECT version, timestamp, operation, operationMetrics
FROM (DESCRIBE HISTORY main.foodrun.orders) LIMIT 20;

-- 11. [DBX] Predictive optimization activity
SELECT table_name, operation_type, operation_status, start_time, usage_quantity
FROM system.storage.predictive_optimization_operations_history
WHERE start_time > current_date() - INTERVAL 7 DAYS ORDER BY start_time DESC;

-- 12. [DBX] Who granted/revoked what recently
SELECT event_time, user_identity.email, action_name, request_params
FROM system.access.audit WHERE action_name IN ('updatePermissions', 'updateSharePermissions')
  AND event_date > current_date() - INTERVAL 7 DAYS;
```

```bash
# 13. [OSS] Running applications and their executors (driver REST API)
curl -s http://<driver>:4040/api/v1/applications/<app-id>/executors | jq '.[] | {id, totalCores, memoryUsed, totalGCTime}'

# 14. [OSS] Stages with spill
curl -s "http://<driver>:4040/api/v1/applications/<app-id>/stages?status=complete" | \
  jq '.[] | select(.diskBytesSpilled > 0) | {stageId, name, diskBytesSpilled}'
```

```python
# 15. [Both] Streaming query health
for q in spark.streams.active:
    p = q.lastProgress or {}
    print(q.name, p.get("inputRowsPerSecond"), p.get("processedRowsPerSecond"), p.get("durationMs", {}).get("triggerExecution"))
```

**Official docs:** [Spark monitoring and instrumentation](https://spark.apache.org/docs/latest/monitoring.html) · [Spark Web UI](https://spark.apache.org/docs/latest/web-ui.html) · [Databricks system tables](https://docs.databricks.com/aws/en/admin/system-tables/) · [Query profile](https://docs.databricks.com/aws/en/sql/user/queries/query-profile) · [Compute metrics](https://docs.databricks.com/aws/en/compute/cluster-metrics) · [Jobs system tables](https://docs.databricks.com/aws/en/admin/system-tables/jobs) · [Structured Streaming monitoring](https://docs.databricks.com/aws/en/structured-streaming/stream-monitoring)

---
## K. Maintenance & Administration

### K.1 Backup and restore commands

```sql
-- Point-in-time copy (backup) and incremental refresh of that copy
CREATE OR REPLACE TABLE backup.foodrun.orders DEEP CLONE prod.gold.orders;
CREATE OR REPLACE TABLE backup.foodrun.orders DEEP CLONE prod.gold.orders;   -- re-run copies only new files

-- Copy as of a specific time (e.g. before a bad deploy)
CREATE OR REPLACE TABLE backup.foodrun.orders_20261214
  DEEP CLONE prod.gold.orders TIMESTAMP AS OF '2026-12-14T06:00:00';

-- Restore in place
RESTORE TABLE prod.gold.orders TO VERSION AS OF 412;

-- Recover a dropped Unity Catalog managed table
SHOW TABLES DROPPED IN prod.gold;
UNDROP TABLE prod.gold.orders;
```

### K.2 Upgrades

| Upgrade | Product | Path | Watch out for |
|---|---|---|---|
| Spark 3.5 → 4.x | OSS | New cluster/image, run test suite, switch jobs one by one | ANSI mode on by default (casts, overflow, divide by zero now error); Scala 2.13 only; Java 17/21; Mesos removed; read the SQL migration guide |
| Spark 4.x minor (4.1 → 4.2) | OSS | Rolling switch per job | Delta/Iceberg connector versions must match |
| DBR LTS → next LTS (e.g. 15.4 → 17.3 / 18) | DBX | Clone the job, change `spark_version`, compare output and duration, switch | Spark 4 behaviour changes (as above), library compatibility, Python version change |
| Serverless / SQL warehouses | DBX | Automatic (versionless) | Test on the **Preview** channel warehouse before Databricks SQL releases reach Current |
| Delta protocol (table features) | Both | `ALTER TABLE … SET TBLPROPERTIES` per feature | Irreversible without `DROP FEATURE`; check every reader first (see C.6) |
| Hive metastore → Unity Catalog | DBX | `SYNC` for external tables, `CREATE TABLE … DEEP CLONE` / CTAS for managed; Databricks Labs **UCX** for assessment and migration | Code paths (`dbfs:/mnt/…`) and cluster access modes must change too |

### K.3 Migration and schema-migration tools

| Tool | Use |
|---|---|
| Databricks Asset Bundles (`databricks bundle deploy`) | Deploy jobs, pipelines, warehouses, dashboards as code |
| Terraform `databricks` provider | Workspaces, UC objects, grants, policies, warehouses |
| dbt (`dbt-databricks`, `dbt-spark`) | SQL transformations, tests, docs; versioned models |
| Liquibase / Flyway (Databricks support) | DDL migrations for teams that want migration scripts ⚠️ VERIFY current Databricks extension status |
| UCX (Databricks Labs) | Hive metastore → Unity Catalog assessment and migration |
| Lakebridge (Databricks Labs) | Migration from other warehouses (code conversion, reconciliation) ⚠️ VERIFY project name/status |

### K.4 Index and statistics maintenance

There are no indexes to rebuild. The equivalents:

| Task | Command | Frequency (manual) | With predictive optimization |
|---|---|---|---|
| Compact small files / incremental clustering | `OPTIMIZE t` | Daily for hot tables; after big loads | Automatic (UC managed tables) |
| Z-ORDER (legacy tables) | `OPTIMIZE t ZORDER BY (c)` | Weekly | **Not** run by predictive optimization |
| Remove soft-deleted rows (deletion vectors) | `REORG TABLE t APPLY (PURGE)` | Monthly / before compliance deletes complete | Partly (OPTIMIZE rewrites files with many DVs) |
| Delete unreferenced files | `VACUUM t` | Weekly | Automatic |
| Table / column statistics | `ANALYZE TABLE t COMPUTE STATISTICS FOR ALL COLUMNS` | After big changes | Automatic |
| Checkpoint/log cleanup | Automatic (on checkpoint, by `logRetentionDuration`) | — | — |

```sql
-- Turn predictive optimization on for a whole catalog (UC managed tables), then check
ALTER CATALOG prod ENABLE PREDICTIVE OPTIMIZATION;
DESCRIBE CATALOG EXTENDED prod;
```

> GDPR / right-to-be-forgotten: a `DELETE` only removes rows from the **current** version. The old files still exist until `VACUUM` runs after the retention period (and, with deletion vectors, until `REORG … APPLY (PURGE)` + `VACUUM`). Plan deletion SLAs as: delete → purge → vacuum after retention.

### K.5 Cleanup and archival

- Retention jobs: `DELETE FROM t WHERE event_date < current_date() - INTERVAL 400 DAYS` then let VACUUM reclaim storage.
- Archive to a cheaper table: `INSERT INTO archive.events SELECT … WHERE event_date < …` with ZSTD, then delete from the hot table.
- Clean up streaming checkpoints and schema locations of retired streams.
- Remove dev catalogs/schemas and shallow clones older than N days (scheduled job reading `information_schema.tables.created`).

### K.6 Health-check script

```sql
-- health_check.sql — run as a scheduled Databricks SQL query / job task (adjust catalog names)
-- 1. Tables with poor average file size (< 32 MB) among the largest tables
--    (DESCRIBE DETAIL per table is needed for exact numbers; information_schema gives candidates)
SELECT table_catalog, table_schema, table_name, data_source_format, last_altered
FROM prod.information_schema.tables
WHERE table_type = 'MANAGED' ORDER BY last_altered DESC LIMIT 50;

-- 2. Failed jobs in the last 24 h
SELECT job_id, run_id, result_state FROM system.lakeflow.job_run_timeline
WHERE period_start_time > current_timestamp() - INTERVAL 24 HOURS AND result_state <> 'SUCCEEDED';

-- 3. Clusters without auto-termination
SELECT cluster_id, cluster_name, owned_by FROM system.compute.clusters
WHERE delete_time IS NULL
QUALIFY row_number() OVER (PARTITION BY cluster_id ORDER BY change_time DESC) = 1
  AND coalesce(auto_termination_minutes, 0) = 0;

-- 4. Yesterday's spend vs the 7-day average
WITH d AS (SELECT usage_date, sum(usage_quantity) AS dbus FROM system.billing.usage
           WHERE usage_date >= current_date() - INTERVAL 8 DAYS GROUP BY 1)
SELECT max_by(dbus, usage_date) AS yesterday,
       avg(dbus) FILTER (WHERE usage_date < current_date() - INTERVAL 1 DAY) AS avg_prev_7
FROM d WHERE usage_date < current_date();
```

```bash
#!/usr/bin/env bash
# [DBX] quick CLI health check: running compute and warehouse states
set -euo pipefail
echo "== Running clusters =="
databricks clusters list --output json | jq -r '.[] | select(.state=="RUNNING") | "\(.cluster_name)\tautoterm=\(.autotermination_minutes // 0)\t\(.creator_user_name)"'
echo "== Warehouses =="
databricks warehouses list --output json | jq -r '.[] | "\(.name)\t\(.state)\tsize=\(.cluster_size)\tauto_stop=\(.auto_stop_mins)\tserverless=\(.enable_serverless_compute)"'
```

### K.7 Replication / streaming health checks

- Streams: processing rate ≥ input rate; checkpoint location reachable; no growth in state size without watermarks.
- Deep-clone DR jobs: last successful run time; row counts and `DESCRIBE HISTORY` version compared between source and copy.
- Delta Sharing: recipient access errors in audit logs.

### K.8 Maintenance schedule (sample)

| Frequency | Task |
|---|---|
| Daily | Review failed jobs; OPTIMIZE hot tables (if no predictive optimization); spend vs baseline alert |
| Weekly | VACUUM (if manual); Waste Hunt queries 1–5; check warehouse queueing; review new clusters without tags |
| Monthly | Full Waste Hunt (H.9); REORG PURGE where deletion vectors build up; review grants on PII tables; check runtime versions vs end-of-support dates |
| Quarterly | DR restore test from deep clones; LTS upgrade planning; review compute policies and budgets |

**Official docs:** [Delta clone](https://docs.databricks.com/aws/en/delta/clone) · [RESTORE](https://docs.databricks.com/aws/en/sql/language-manual/delta-restore) · [UNDROP](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-ddl-undrop-table) · [Predictive optimization](https://docs.databricks.com/aws/en/optimizations/predictive-optimization) · [REORG TABLE](https://docs.databricks.com/aws/en/sql/language-manual/delta-reorg-table) · [Spark SQL migration guide](https://spark.apache.org/docs/latest/sql-migration-guide.html) · [Databricks Asset Bundles](https://docs.databricks.com/aws/en/dev-tools/bundles/) · [UCX](https://github.com/databrickslabs/ucx)

---

## L. Extensions, Plugins & Ecosystem

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| Delta Lake | Table format | ACID tables on object storage | `delta-spark` (pip / Maven) | Apache 2.0 | Delta 3.x ↔ Spark 3.5; 4.x ↔ Spark 4.x | Linux Foundation (Delta Lake project) |
| Apache Iceberg | Table format | Alternative open table format | `iceberg-spark-runtime-<spark>_2.13` | Apache 2.0 | Per Spark minor | Apache |
| Apache Hudi | Table format | Upsert-oriented table format | `hudi-spark<ver>-bundle` | Apache 2.0 | Per Spark minor | Apache |
| Unity Catalog (OSS) | Catalog | Open-source catalog server with Spark connector | Docker / tarball | Apache 2.0 | Spark 3.5+ | LF AI & Data |
| Spark Connect | Client protocol | Thin clients over gRPC | Built in (`pyspark[connect]`, `pyspark-client`) | Apache 2.0 | Spark 3.4+ | Apache |
| Databricks Connect | Client | Local IDE → Databricks compute | `pip install databricks-connect` | Databricks license | Match DBR version | Databricks |
| Databricks JDBC driver (OSS) / ODBC driver | Driver | BI and app connectivity | Maven `com.databricks:databricks-jdbc` / ODBC installer | Apache 2.0 (JDBC OSS) / proprietary (ODBC) | All warehouses | Databricks |
| databricks-sql-connector | Driver | Python DB-API client | `pip install databricks-sql-connector` | Apache 2.0 | — | Databricks |
| Databricks CLI / SDKs | Tool | Automation | See B.1; `databricks-sdk` (Python/Java/Go) | Databricks license / Apache 2.0 | — | Databricks |
| Terraform provider `databricks/databricks` | Tool | Infrastructure as code | Terraform registry | MPL 2.0 ⚠️ VERIFY | — | Databricks |
| dbt-databricks / dbt-spark | Tool | SQL transformations | `pip install dbt-databricks` | Apache 2.0 | — | Databricks / dbt Labs |
| Apache Kyuubi | Proxy / gateway | Multi-tenant JDBC/REST for Spark SQL, engine sharing, Ranger authz | Tarball / Helm | Apache 2.0 | Spark 3.x–4.x ⚠️ VERIFY 4.x support matrix | Apache |
| Kubeflow Spark Operator | Tool | Run Spark apps on Kubernetes declaratively | Helm | Apache 2.0 | Spark 3.x–4.x | Kubeflow community |
| Apache Gluten (incubating) + Velox | Plugin | Native vectorized execution for OSS Spark | Gluten bundle JAR | Apache 2.0 | Specific Spark versions | Apache (incubating) |
| Apache DataFusion Comet | Plugin | Native (Rust) execution accelerator for Spark | Comet JAR | Apache 2.0 | Specific Spark versions | Apache |
| NVIDIA RAPIDS Accelerator for Apache Spark | Plugin | GPU acceleration of SQL/DataFrame | `rapids-4-spark` JAR | Apache 2.0 | Specific Spark versions + GPUs | NVIDIA |
| sparkMeasure | Tool | Stage/task metrics from code | `pip install sparkmeasure` + JAR | Apache 2.0 | Spark 3.x–4.x | Community (Luca Canali) |
| DataFlint | Plugin | Extra performance tab in Spark UI | JAR / `spark.plugins` | Apache 2.0 ⚠️ VERIFY | Spark 3.x+ | Community |
| GraphFrames | Library | Graph algorithms on DataFrames | Package | Apache 2.0 | Spark 3.x–4.x | Community |
| spark-redshift / spark-snowflake / BigQuery / Cosmos / MongoDB connectors | Connector | Read/write other systems | Maven packages | Mixed | Per connector | Vendors / community |
| Overwatch (Databricks Labs) | Tool | Cost and usage analytics | — | Databricks license | — | **Superseded by system tables** ⚠️ VERIFY whether archived |
| Apache Livy | Tool | REST job submission | — | Apache 2.0 | — | ⚠️ VERIFY status (low activity); prefer Kyuubi / Spark Connect |

**Official docs:** [Delta Lake](https://docs.delta.io/latest/) · [Apache Iceberg Spark](https://iceberg.apache.org/docs/latest/spark-getting-started/) · [Unity Catalog OSS](https://www.unitycatalog.io/) · [Spark Connect](https://spark.apache.org/docs/latest/spark-connect-overview.html) · [Apache Kyuubi](https://kyuubi.apache.org/) · [Apache Gluten](https://gluten.apache.org/) · [DataFusion Comet](https://datafusion.apache.org/comet/) · [RAPIDS Accelerator](https://docs.nvidia.com/spark-rapids/) · [Databricks developer tools](https://docs.databricks.com/aws/en/dev-tools/)

---

## M. Workload Profiles (Production-Ready Configurations)

> These are **starting points to be validated with load testing** on your own data, not optimal values. Node types are placeholders because names and prices differ per cloud; pick the family (general purpose, memory-optimized, storage-optimized with NVMe) named in each profile.

### M.1 Local development

- **Assumptions:** laptop, 8 cores, 16 GB RAM, data < 10 GB, one user.
- **Goal:** fast feedback, no cloud cost.

```bash
pip install "pyspark==4.1.*" "delta-spark==4.*"
pyspark \
  --master "local[*]" \
  --driver-memory 6g \
  --conf spark.sql.shuffle.partitions=8 \
  --conf spark.sql.session.timeZone=UTC \
  --conf spark.sql.extensions=io.delta.sql.DeltaSparkSessionExtension \
  --conf spark.sql.catalog.spark_catalog=org.apache.spark.sql.delta.catalog.DeltaCatalog
```

- **Why:** 200 shuffle partitions on 8 cores means 200 tiny tasks per shuffle; 8 matches the cores. On Databricks, use a **serverless notebook** or a single-node personal cluster with 15-minute auto-termination.
- **Trade-off:** behaviour of file sizes, skew and spills will not match production.

### M.2 Small production (scheduled batch, < 100 GB per run)

- **Assumptions:** 5–20 nightly jobs, each reads < 100 GB, SLA "done by 6 AM".
- **[DBX]** Serverless jobs in **standard** performance mode, or a small jobs cluster:

```yaml
# resources/foodrun_nightly.yml (bundle) — classic jobs compute variant
resources:
  jobs:
    foodrun_nightly:
      name: foodrun-nightly
      job_clusters:
        - job_cluster_key: small
          new_cluster:
            spark_version: 17.3.x-scala2.13
            node_type_id: <general-purpose-4-vcpu-node>
            autoscale: { min_workers: 1, max_workers: 4 }
            runtime_engine: PHOTON
            aws_attributes: { availability: SPOT_WITH_FALLBACK, first_on_demand: 1 }
            spark_conf:
              spark.sql.shuffle.partitions: auto
            custom_tags: { team: data-eng, env: prod }
      tasks:
        - task_key: silver
          job_cluster_key: small
          notebook_task: { notebook_path: ../src/02_silver_clean.py }
        - task_key: gold
          depends_on: [{ task_key: silver }]
          job_cluster_key: small          # reuse the same cluster: no second start-up
          notebook_task: { notebook_path: ../src/03_gold_aggregates.py }
```

- **[OSS]** YARN/K8s with dynamic allocation 0 → 8 executors, 4 cores / 16 GB each.
- **What changed vs M.1:** real cluster, spot workers, autoscaling, Photon, tags.
- **Trade-off:** spot interruptions can lengthen runs; fallback keeps them finishing.

### M.3 Medium production (ETL + BI, 1–10 TB tables)

- **Assumptions:** hourly ETL, 30–100 dashboard users, tables 1–10 TB, liquid clustering on main facts.
- **[DBX]**
  - ETL: jobs compute, memory-optimized or storage-optimized workers (NVMe for disk cache + shuffle), autoscale 2 → 16, Photon.
  - BI: **serverless SQL warehouse**, size Small or Medium, `min_num_clusters: 1`, `max_num_clusters: 4`, auto stop 5 min.
  - Tables: UC managed, predictive optimization on, `CLUSTER BY` on filter columns.

```bash
databricks warehouses create --json '{
  "name": "foodrun-bi",
  "cluster_size": "Small",
  "min_num_clusters": 1,
  "max_num_clusters": 4,
  "auto_stop_mins": 5,
  "enable_serverless_compute": true,
  "warehouse_type": "PRO",
  "tags": { "custom_tags": [ { "key": "team", "value": "analytics" } ] }
}'
```

- **[OSS]** Spark 4.x on K8s for ETL; BI through Kyuubi (`GROUP` share level) or a separate engine such as Trino on the same Iceberg/Delta tables.
- **What changed vs M.2:** separate compute for BI and ETL (isolation), serverless warehouse for idle savings, clustering + automatic maintenance.

### M.4 High-throughput (streaming ingestion, seconds-to-minutes latency)

- **Assumptions:** 20–200k events/s from Kafka/Kinesis/Event Hubs into Delta, 24×7.
- **[DBX]** Lakeflow Declarative Pipelines (streaming tables) or a Structured Streaming job on **jobs compute**, on-demand (or mostly on-demand) workers, unlimited retries.

```python
(spark.readStream.format("kafka")
   .option("kafka.bootstrap.servers", "<brokers>")
   .option("subscribe", "foodrun.orders")
   .option("maxOffsetsPerTrigger", 2_000_000)          # bound each micro-batch
   .load()
 .selectExpr("CAST(value AS STRING) AS json", "timestamp")
 .writeStream
   .option("checkpointLocation", "/Volumes/prod/bronze/_checkpoints/orders_kafka")
   .trigger(processingTime="30 seconds")
   .toTable("prod.bronze.orders_events"))
```

```properties
# cluster / pipeline Spark config
spark.sql.shuffle.partitions                         <2-3 × total cores>   # streaming state partitions are fixed at first start
spark.databricks.delta.optimizeWrite.enabled         true
spark.databricks.delta.autoCompact.enabled           true
spark.sql.streaming.stateStore.providerClass         org.apache.spark.sql.execution.streaming.state.RocksDBStateStoreProvider
```

- **Why:** RocksDB state store keeps large state off the JVM heap; optimized writes + auto compaction stop tiny files from 30-second batches. `shuffle.partitions` cannot change for a stateful stream after its first run without a new checkpoint, so choose it up front.
- **Trade-off:** always-on compute; consider `trigger(availableNow=True)` every 15 minutes instead if minute-level latency is acceptable — that turns a 24×7 cluster into short scheduled runs.

### M.5 Read-heavy (BI / dashboards / ad-hoc SQL)

- **[DBX]** Serverless SQL warehouse(s), result cache and disk cache do the work; size for the typical query, scale clusters for concurrency. Materialized views for heavy aggregates read by many dashboards. Separate warehouse for data-science ad-hoc to protect dashboards.
- **[OSS]** Spark is not ideal for high-concurrency, sub-second BI; use Kyuubi with a shared engine + `FAIR` scheduler, or put Trino / a serving database in front of curated tables.
- **What changed vs M.3:** focus on concurrency (max clusters), caching and pre-aggregation rather than throughput.

### M.6 Write-heavy (MERGE / CDC upserts)

- **Assumptions:** CDC feed applying millions of updates per hour to large dimension/fact tables.
- **Config:** deletion vectors on; liquid clustering on the merge key; `MERGE … ON` includes the clustering/partition key; deduplicate the source first; optimized writes; OPTIMIZE (or predictive optimization) to clean up deletion vectors.

```sql
ALTER TABLE prod.silver.customers SET TBLPROPERTIES (
  'delta.enableDeletionVectors' = 'true',
  'delta.autoOptimize.optimizeWrite' = 'true'
);
ALTER TABLE prod.silver.customers CLUSTER BY (customer_id);

MERGE INTO prod.silver.customers t
USING (SELECT * FROM prod.bronze.customer_cdc
       WHERE _ingested_at > :last_watermark
       QUALIFY row_number() OVER (PARTITION BY customer_id ORDER BY _commit_ts DESC) = 1) s
ON t.customer_id = s.customer_id
WHEN MATCHED AND s.op = 'D' THEN DELETE
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED AND s.op <> 'D' THEN INSERT *;
```

- On Databricks, Lakeflow Declarative Pipelines `AUTO CDC` (formerly `APPLY CHANGES`) handles ordering and SCD Type 1/2 for you; Spark 4.2 adds Auto CDC (SCD Type 1) to OSS Declarative Pipelines.
- **Trade-off:** deletion vectors make writes cheap and reads slightly more expensive until compaction.

### M.7 Analytics (large batch / backfills / heavy joins)

- **Assumptions:** monthly or ad-hoc jobs scanning 10–100 TB, big joins and aggregations.
- **[DBX]** Large jobs cluster (memory-optimized with NVMe), Photon, spot with fallback, autoscale, `spark.sql.shuffle.partitions=auto`; or serverless jobs in standard mode.
- **[OSS]** Executors with 4–5 cores and 6–8 GB per core, `advisoryPartitionSizeInBytes=256m`, `parallelismFirst=false`, zstd shuffle codec for network-bound shuffles, decommissioning on for spot nodes.

```properties
spark.sql.adaptive.enabled                                   true
spark.sql.adaptive.advisoryPartitionSizeInBytes              256m
spark.sql.adaptive.coalescePartitions.parallelismFirst       false
spark.sql.shuffle.partitions                                 4000
spark.sql.files.maxPartitionBytes                            256m
spark.io.compression.codec                                   zstd
spark.decommission.enabled                                   true
spark.storage.decommission.enabled                           true
spark.storage.decommission.shuffleBlocks.enabled             true
spark.dynamicAllocation.enabled                              true
spark.dynamicAllocation.maxExecutors                         200
```

- **What changed vs M.6:** throughput over latency; larger partitions and files; spot-friendly settings.
- **Not a fit:** single-row lookups or OLTP. Spark is the wrong tool for high-rate point reads/writes; serve those from PostgreSQL/Lakebase, Redis or DynamoDB, fed from Delta.

**Official docs:** [Compute configuration best practices](https://docs.databricks.com/aws/en/compute/cluster-config-best-practices) · [SQL warehouse sizing](https://docs.databricks.com/aws/en/compute/sql-warehouse/warehouse-behavior) · [Structured Streaming production](https://docs.databricks.com/aws/en/structured-streaming/production) · [RocksDB state store](https://spark.apache.org/docs/latest/streaming/apis-on-dataframes-and-datasets.html) · [MERGE INTO](https://docs.databricks.com/aws/en/delta/merge) · [Lakeflow Declarative Pipelines AUTO CDC](https://docs.databricks.com/aws/en/dlt/cdc)

---

## N. Troubleshooting & Anti-Patterns

Format: **Symptom → Diagnose → Root causes → Fix → Prevent.**

### N.1 Connection exhaustion / queueing

- **Symptom:** BI queries wait, "query queued" in SQL editor; Thrift Server refuses sessions.
- **Diagnose:** `system.query.history.waiting_at_capacity_duration_ms`; `system.compute.warehouse_events` (stuck at max clusters); Thrift Server JDBC tab.
- **Root causes:** `max_num_clusters` too low; one huge query hogging a warehouse; dashboards refreshing in sync.
- **Fix:** raise max clusters; move heavy users to their own warehouse; stagger refreshes.
- **Prevent:** separate warehouses per workload; statement timeouts.

### N.2 High CPU

- **Symptom:** workers at 100 %, long stages.
- **Diagnose:** Spark UI task metrics (CPU time vs duration); plan for `BatchEvalPython`, regex-heavy expressions, `explode` blow-ups.
- **Root causes:** row-at-a-time Python UDFs; JSON parsing of strings in every query; exploding joins.
- **Fix:** built-in functions, pandas UDFs, parse once into typed columns/`VARIANT`, Photon.
- **Prevent:** code review rules: no Python UDF where a SQL function exists.

### N.3 High memory / OOM

- **Symptom:** `java.lang.OutOfMemoryError`, executors lost, exit code 137, "Container killed by YARN for exceeding memory limits".
- **Diagnose:** which process: driver (log) or executor (Executors tab, event log); heap vs overhead.
- **Root causes:** `collect()`/`toPandas()` of big data; broadcast too large; skewed key; too few shuffle partitions; Python worker memory not covered by overhead.
- **Fix:** write results to a table instead of collecting; lower broadcast threshold; more partitions / AQE skew join; raise `memoryOverheadFactor` for PySpark; bigger memory-per-core VMs.
- **Prevent:** keep `driver.maxResultSize`; avoid windows without `PARTITION BY`.

### N.4 Disk saturation / "No space left on device"

- **Symptom:** tasks fail writing shuffle/spill; slow stages with high I/O wait.
- **Diagnose:** `cpu_wait_percent` in `node_timeline`; Spark UI spill sizes.
- **Root causes:** huge shuffles on small local disks; spill from too-few partitions; disk cache sharing the same disk.
- **Fix:** storage-optimized (NVMe) workers; more shuffle partitions; enable elastic disk / autoscaling local storage; filter earlier.
- **Prevent:** right-size per workload; watch spill trends.

### N.5 Slow queries (scans)

- **Symptom:** simple filters take minutes.
- **Diagnose:** query profile: files read vs pruned; `DESCRIBE DETAIL` file counts.
- **Root causes:** no clustering on filter columns; filter on an expression; stats missing for the column (beyond first 32); millions of small files.
- **Fix:** `CLUSTER BY` + `OPTIMIZE`; filter on raw columns / generated columns; `delta.dataSkippingStatsColumns`.
- **Prevent:** predictive optimization; design tables for their main filters.

### N.6 Lock contention → commit conflicts

- **Symptom:** `ConcurrentAppendException`, `ConcurrentDeleteReadException`.
- **Diagnose:** `DESCRIBE HISTORY` shows which operations overlapped.
- **Root causes:** concurrent MERGE/UPDATE/OPTIMIZE on overlapping files.
- **Fix:** add partition/cluster key predicates; serialize writers; retry with backoff.
- **Prevent:** one writer job per table (or per disjoint slice); schedule OPTIMIZE away from DML.

### N.7 Replication lag → streaming lag

- **Symptom:** dashboards stale; consumer lag grows on Kafka.
- **Diagnose:** `lastProgress` input vs processed rate; batch duration vs trigger.
- **Root causes:** too few cores; skew in stateful operators; tiny files slowing the sink; state growth without watermark.
- **Fix:** scale cluster; `maxOffsetsPerTrigger`; watermarks; RocksDB state store; optimized writes.
- **Prevent:** alert on lag; load-test peak rates.

### N.8 Cache misses

- **Symptom:** repeated dashboard queries still slow.
- **Diagnose:** query profile: disk cache hit %, "result from cache" flag.
- **Root causes:** warehouse auto-stopped (cold caches); queries differ only in literal values; tables rewritten often (cache invalidated).
- **Fix:** parameterized queries; materialized views for shared aggregates; balance auto stop vs cache warmth.
- **Prevent:** dashboards with consistent queries; avoid rewriting whole tables (`INSERT OVERWRITE`) when appends would do.

### N.9 Connection leaks

- **Symptom:** warehouse never auto-stops; many sessions in query history from one service.
- **Diagnose:** `system.query.history` grouped by `executed_by` and client application; periodic `SELECT 1` keep-alives.
- **Root causes:** apps opening connections without closing; health checks running real queries.
- **Fix:** close sessions; pool with small max size; remove keep-alive queries.
- **Prevent:** code review of connection handling; per-service warehouse with alerts on 24×7 uptime.

### N.10 Excessive "indexing" (over-clustering / over-Z-ordering)

- **Symptom:** OPTIMIZE jobs cost more than the queries they speed up.
- **Diagnose:** `system.billing.usage` for maintenance jobs; `predictive_optimization_operations_history`.
- **Root causes:** Z-ORDER on 5+ columns; daily full `OPTIMIZE … ZORDER` on huge tables; clustering keys nobody filters on.
- **Fix:** liquid clustering (incremental) on 1–4 keys that queries actually use; or `CLUSTER BY AUTO`.
- **Prevent:** review clustering keys against `system.query.history` filters.

### N.11 Poor partitioning

- **Symptom:** hundreds of thousands of partitions / tiny files; slow planning; `OPTIMIZE` takes hours.
- **Diagnose:** `SHOW PARTITIONS t` count; `DESCRIBE DETAIL` numFiles.
- **Root causes:** partitioning by high-cardinality columns (`customer_id`, timestamp to the minute).
- **Fix:** rewrite with liquid clustering (`CREATE OR REPLACE TABLE … CLUSTER BY … AS SELECT * FROM old`).
- **Prevent:** partition only by low-cardinality columns with ≥ ~1 GB per partition.

### N.12 Unnecessary background jobs

- **Symptom:** maintenance spend with no performance change.
- **Diagnose:** jobs running `OPTIMIZE`/`VACUUM` on tables that predictive optimization already handles; CDF enabled with no consumers.
- **Fix:** remove duplicate maintenance jobs; disable CDF where unused; let predictive optimization decide.
- **Prevent:** single owner for table maintenance.

### N.13 Spark-specific: data skew

- **Symptom:** stage at 199/200 tasks for most of its runtime.
- **Diagnose:** Spark UI task summary (max ≫ median); `SELECT key, count(*) … GROUP BY key ORDER BY 2 DESC LIMIT 20`.
- **Root causes:** hot keys (NULLs, a giant customer, "unknown" city).
- **Fix:** AQE skew join (on by default); filter/handle NULL keys separately; salting for aggregations; broadcast the other side.
- **Prevent:** profile key distributions in silver.

### N.14 Spark-specific: small-files problem

- **Symptom:** a few GB table with 100k files; slow reads and listing.
- **Diagnose:** `DESCRIBE DETAIL` (sizeInBytes / numFiles).
- **Root causes:** frequent small appends (streaming, per-minute jobs), over-partitioning, high `shuffle.partitions` on writes.
- **Fix:** `OPTIMIZE`; optimized writes; auto compaction; fewer, larger batches.
- **Prevent:** `availableNow` batches instead of tiny continuous writes where latency allows.

### N.15 Spark-specific: ANSI-mode failures after upgrade

- **Symptom:** jobs that ran on Spark 3.5 / older DBR fail with `CAST_INVALID_INPUT`, `DIVIDE_BY_ZERO`, `ARITHMETIC_OVERFLOW`.
- **Root cause:** ANSI mode is the default in Spark 4.0+ and recent runtimes.
- **Fix:** `try_cast`, `try_divide`, `try_add`; clean data in silver; as a temporary bridge only, `SET spark.sql.ansi.enabled = false` for that job.
- **Prevent:** run test suites on the new runtime before switching.

### N.16 Spark-specific: VACUUM broke readers / time travel

- **Symptom:** `FileNotFoundException` in long-running queries or streams; `RESTORE` fails.
- **Root cause:** VACUUM with retention shorter than the longest reader or required time-travel window.
- **Fix:** restore from a deep-clone backup; re-run the stream from a new checkpoint if needed.
- **Prevent:** keep 7-day minimum; leave `retentionDurationCheck` on.

### N.17 Spark-specific: driver bottleneck

- **Symptom:** executors idle, driver CPU at 100 %; long "planning" or "listing" time before stages start.
- **Root causes:** millions of files/partitions; `collect()` loops; Python code running on the driver in a `for` loop over rows; many tiny jobs from a notebook loop.
- **Fix:** compact files; vectorize logic into one Spark job; bigger driver only as a stop-gap.
- **Prevent:** keep row-level work on executors.

### N.18 Anti-patterns (quick list)

| Anti-pattern | Why it hurts | Instead |
|---|---|---|
| All-purpose clusters for scheduled jobs | Higher DBU rate, idle tails | Jobs compute / serverless jobs |
| Auto-termination off "to save start-up time" | Pays all night and weekend | 15–30 min + pools or serverless |
| `collect()` / `toPandas()` on big data | Driver OOM, slow | Write to a table; aggregate first |
| Python row UDFs | JVM ↔ Python per row | Built-ins, SQL, pandas UDFs |
| Partitioning by high-cardinality columns | Small files, slow planning | Liquid clustering |
| `VACUUM RETAIN 0 HOURS` | Breaks readers and time travel | Default 7 days |
| `CACHE TABLE` on everything | Wastes executor memory, stale data | Disk cache; cache only reused DataFrames |
| Lifecycle rules on Delta paths | Corrupts tables | VACUUM |
| Dashboards refreshing every minute | Warehouses never stop | Schedule refreshes; materialized views |
| One giant shared cluster for everyone | Noisy neighbours, never terminates | Policies + per-workload compute |
| Ignoring `system.billing.usage` | Spend nobody can explain | Tags + monthly Waste Hunt |

**Official docs:** [Spark tuning guide](https://spark.apache.org/docs/latest/tuning.html) · [Databricks troubleshooting compute](https://docs.databricks.com/aws/en/compute/troubleshooting/) · [Spark UI debugging guide (Databricks)](https://docs.databricks.com/aws/en/optimizations/spark-ui-guide/) · [Delta concurrency conflicts](https://docs.databricks.com/aws/en/optimizations/isolation-level) · [ANSI compliance](https://spark.apache.org/docs/latest/sql-ref-ansi-compliance.html)

---

## O. Quick Reference & Checklists

### O.1 Essential admin commands

```sql
SET -v;                                                -- all session settings
SET spark.sql.shuffle.partitions = auto;               -- [DBX] (number on OSS)
SELECT current_version(), current_user(), current_catalog();
DESCRIBE DETAIL t;  DESCRIBE HISTORY t;  SHOW TBLPROPERTIES t;
OPTIMIZE t;  OPTIMIZE t FULL;  VACUUM t DRY RUN;  VACUUM t;
REORG TABLE t APPLY (PURGE);
ANALYZE TABLE t COMPUTE STATISTICS FOR ALL COLUMNS;
ALTER TABLE t CLUSTER BY (c1, c2);   ALTER TABLE t CLUSTER BY AUTO;
ALTER CATALOG c ENABLE PREDICTIVE OPTIMIZATION;
RESTORE TABLE t TO VERSION AS OF n;  UNDROP TABLE t;
CREATE OR REPLACE TABLE b DEEP CLONE t;
SHOW GRANTS ON TABLE t;
EXPLAIN FORMATTED <query>;
```

```bash
databricks clusters list
databricks warehouses list
databricks warehouses edit <id> --json '{"auto_stop_mins": 5}'
databricks jobs list
databricks bundle validate -t prod && databricks bundle deploy -t prod
spark-submit --version
$SPARK_HOME/sbin/start-history-server.sh
$SPARK_HOME/sbin/start-thriftserver.sh
$SPARK_HOME/sbin/start-connect-server.sh
```

### O.2 Top 20 parameters

| # | Parameter / setting | Product | Default |
|---|---|---|---|
| 1 | `autotermination_minutes` | DBX | UI pre-fill; 0 = never |
| 2 | Warehouse `auto_stop_mins` | DBX | 10 (serverless) / 45 (pro, classic) |
| 3 | Warehouse `cluster_size`, `min/max_num_clusters` | DBX | — / 1 / 1 |
| 4 | `autoscale.min_workers` / `max_workers` | DBX | — |
| 5 | `runtime_engine` (Photon) | DBX | STANDARD on classic |
| 6 | Spot `availability` + `first_on_demand` | DBX | on-demand |
| 7 | `spark.sql.adaptive.enabled` | Both | true |
| 8 | `spark.sql.shuffle.partitions` | Both | 200 |
| 9 | `spark.sql.adaptive.advisoryPartitionSizeInBytes` | Both | 64m |
| 10 | `spark.sql.autoBroadcastJoinThreshold` | Both | 10m (OSS), 30MB adaptive (DBX) |
| 11 | `spark.sql.adaptive.skewJoin.*` | Both | factor 5, threshold 256m |
| 12 | `spark.sql.files.maxPartitionBytes` | Both | 128m |
| 13 | `spark.executor.memory` / `.cores` | OSS | 1g / 1 (YARN, K8s) |
| 14 | `spark.executor.memoryOverheadFactor` | OSS | 0.10 |
| 15 | `spark.driver.memory` / `maxResultSize` | OSS | 1g / 1g |
| 16 | `spark.dynamicAllocation.enabled` / `maxExecutors` | OSS | false / infinity |
| 17 | `spark.sql.ansi.enabled` | Both | true (4.0+) |
| 18 | `delta.deletedFileRetentionDuration` | Delta | 1 week |
| 19 | `delta.enableDeletionVectors` | Delta | workspace / runtime dependent |
| 20 | `STATEMENT_TIMEOUT` | DBX SQL | 48 h ⚠️ VERIFY |

### O.3 Performance tuning checklist

- [ ] Top 10 queries/jobs by cost identified from system tables / History Server
- [ ] AQE on; `shuffle.partitions` = `auto` (DBX) or sized for the data (OSS)
- [ ] Average file size 128 MB–1 GB on hot tables
- [ ] Liquid clustering (or partitioning, where justified) on main filter columns
- [ ] No Python row UDFs on hot paths
- [ ] Small dimensions broadcast
- [ ] Skew checked on large joins
- [ ] Photon tested for SQL-heavy jobs
- [ ] Statistics current (`ANALYZE` or predictive optimization)

### O.4 Production readiness checklist

- [ ] LTS runtime pinned (or serverless) per job
- [ ] Jobs run on jobs compute / serverless as service principals
- [ ] Retries and alerts configured on every job
- [ ] Streaming jobs have unique checkpoints and lag alerts
- [ ] Unity Catalog managed tables; no DBFS-root data
- [ ] Deep-clone or storage-replication DR tested
- [ ] Bundles/Terraform for jobs, warehouses, permissions
- [ ] Runbook for commit conflicts, OOM and stream restarts

### O.5 Security checklist

- [ ] SSO + SCIM; groups own all grants
- [ ] OAuth M2M for automation; PATs limited
- [ ] Row filters / column masks on PII
- [ ] Secrets in scopes / UC credentials only
- [ ] IP access lists or Private Link
- [ ] Audit system tables reviewed monthly
- [ ] [OSS] `spark.authenticate`, network + I/O encryption; UIs not public

### O.6 Monitoring checklist

- [ ] Daily spend alert vs 7-day baseline
- [ ] Failed job alerts
- [ ] Warehouse queue time p95 tracked
- [ ] Streaming lag tracked
- [ ] Job duration trend dashboard
- [ ] [OSS] Event logs → History Server; Prometheus metrics scraped

### O.7 Cost / efficiency checklist

- [ ] Auto-termination ≤ 60 min on every all-purpose cluster (enforced by policy)
- [ ] No scheduled jobs on all-purpose compute
- [ ] Serverless SQL warehouses with 5-minute (or shorter via API) auto stop
- [ ] Spot workers with on-demand driver for batch
- [ ] Serverless nightly jobs in standard performance mode
- [ ] Tags on all compute; untagged spend near zero
- [ ] Predictive optimization on UC managed tables
- [ ] VACUUM running; no lifecycle rules on Delta paths
- [ ] Monthly Waste Hunt (H.9) done

### O.8 Commonly used tools

Spark UI · History Server · Databricks Query Profile · system tables · Databricks CLI / Asset Bundles · Terraform provider · dbt-databricks · Databricks SQL Connector / JDBC / ODBC · Spark Connect / Databricks Connect · Kyuubi · Kubeflow Spark Operator · sparkMeasure · UCX.

---

## Sources

All accessed or re-checked on 2026-12-15 unless stated.

**Apache Spark**
- Configuration: https://spark.apache.org/docs/latest/configuration.html
- SQL performance tuning (AQE): https://spark.apache.org/docs/latest/sql-performance-tuning.html
- Tuning guide (memory): https://spark.apache.org/docs/latest/tuning.html
- Job scheduling / dynamic allocation: https://spark.apache.org/docs/latest/job-scheduling.html
- Running on Kubernetes: https://spark.apache.org/docs/latest/running-on-kubernetes.html
- Security: https://spark.apache.org/docs/latest/security.html
- Monitoring: https://spark.apache.org/docs/latest/monitoring.html
- Thrift JDBC/ODBC server: https://spark.apache.org/docs/latest/sql-distributed-sql-engine.html
- Spark Connect: https://spark.apache.org/docs/latest/spark-connect-overview.html
- SQL migration guide: https://spark.apache.org/docs/latest/sql-migration-guide.html
- ANSI compliance: https://spark.apache.org/docs/latest/sql-ref-ansi-compliance.html
- Spark 4.2.0 release notes: https://spark.apache.org/releases/spark-release-4-2-0.html
- Release and end-of-life dates (summary): https://endoflife.date/apache-spark

**Delta Lake**
- Documentation: https://docs.delta.io/latest/
- Protocol: https://github.com/delta-io/delta/blob/master/PROTOCOL.md

**Databricks**
- Runtime versions and support: https://docs.databricks.com/aws/en/release-notes/runtime
- SQL warehouse types: https://docs.databricks.com/aws/en/compute/sql-warehouse/warehouse-types
- Create a SQL warehouse (auto stop defaults): https://learn.microsoft.com/azure/databricks/compute/sql-warehouse/create
- SQL warehouse sizing, scaling and queuing: https://docs.databricks.com/aws/en/compute/sql-warehouse/warehouse-behavior
- Manage compute (auto termination): https://docs.databricks.com/aws/en/compute/clusters-manage
- Compute configuration reference: https://docs.databricks.com/aws/en/compute/configure
- Compute policies: https://docs.databricks.com/aws/en/admin/clusters/policies
- Serverless performance modes: https://docs.databricks.com/aws/en/compute/serverless/performance-modes
- Adaptive query execution: https://learn.microsoft.com/en-us/azure/databricks/optimizations/aqe
- Delta table properties: https://docs.databricks.com/aws/en/tables/table-properties
- Predictive optimization: https://docs.databricks.com/aws/en/optimizations/predictive-optimization
- Liquid clustering: https://docs.databricks.com/aws/en/delta/clustering
- Disk cache: https://docs.databricks.com/aws/en/optimizations/disk-cache
- Photon: https://docs.databricks.com/aws/en/compute/photon
- System tables: https://docs.databricks.com/aws/en/admin/system-tables/
- Unity Catalog privileges: https://docs.databricks.com/aws/en/data-governance/unity-catalog/manage-privileges/privileges
- Row filters and column masks: https://docs.databricks.com/aws/en/tables/row-and-column-filters
- Secrets: https://docs.databricks.com/aws/en/security/secrets/
- Disaster recovery: https://docs.databricks.com/aws/en/admin/disaster-recovery
- Cost optimization best practices: https://docs.databricks.com/aws/en/lakehouse-architecture/cost-optimization/best-practices

**Ecosystem**
- Apache Kyuubi: https://kyuubi.readthedocs.io/en/master/
- Kubeflow Spark Operator: https://github.com/kubeflow/spark-operator
- Amazon EMR Spark 4.0.2 GA (2026-05): https://aws.amazon.com/about-aws/whats-new/2026/05/amazon-emr-apache-spark

# Spark SQL / Databricks — Architecture, Configuration & Efficiency Guide

> Commands reference: [../spark-sql-databricks.md](../spark-sql-databricks.md)
> Versions covered: Apache Spark 3.5.x (latest 3.5.10) and 4.0–4.3 (4.3.0 released 2026-10-30) · Databricks Runtime (DBR) 14.3 LTS, 15.4 LTS, 16.4 LTS, 17.3 LTS, 18 LTS and DBR 19 · Editions / services: open-source Apache Spark (Apache License 2.0) on standalone, YARN or Kubernetes; open-source Delta Lake; Databricks on AWS, Azure and Google Cloud (classic compute, serverless compute, Databricks SQL warehouses: classic, pro and serverless)
> Last verified: 2026-12-17

**How to read this guide.** The command file ([../spark-sql-databricks.md](../spark-sql-databricks.md)) shows *how to use* Spark SQL and Databricks: namespaces, table creation, Delta DML, `OPTIMIZE`, `VACUUM`, grants and basic `EXPLAIN`. This guide shows *how to run it well*: how the engine is built, which settings matter, and how to get the most work from the least compute. It does not repeat the command file.

This guide covers **two products**. They share one SQL engine but are run very differently:

- **Open-source Apache Spark ("OSS Spark").** You run it yourself, on your own servers, on YARN, or on Kubernetes. You set everything in `spark-defaults.conf`, on `spark-submit`, or with `SET`. You pay for the machines whether they are busy or not.
- **Databricks.** A managed platform built on Spark. It adds Photon (a faster engine), Delta Lake features that arrive in Databricks first, Unity Catalog, SQL warehouses, serverless compute and cost tools. You pay in **DBUs** (Databricks Units, a normalized unit of processing used for pricing). On classic compute you also pay your cloud provider for the virtual machines.

Wherever the two behave differently, the guide gives each its own sub-section, marked **OSS Spark** or **Databricks**. Never copy a Databricks setting (any key that starts with `spark.databricks.`) into OSS Spark: it is silently ignored there.

The live session is always the final source of truth for a setting:

```sql
-- Works in OSS Spark SQL and on Databricks
SET <config_key>;              -- show the current value of one key
SET -v;                        -- list SQL configs with their meaning (OSS Spark)
RESET <config_key>;            -- go back to the default for this session
```

```python
# PySpark (OSS and Databricks)
spark.conf.get("<config_key>")
spark.sparkContext.getConf().getAll()   # launch-time (core) settings (classic compute only)
```

**Change scope words used in every table.** Spark has no "reload" step like a database server. A setting takes effect in one of four ways:

- **session** — change it any time with `SET key=value` or `spark.conf.set(...)`. Affects the next query in that session. Most `spark.sql.*` keys are like this.
- **app launch** — read once when the Spark application starts (`spark-submit --conf`, `spark-defaults.conf`, `SparkSession.builder.config`). You must restart the application. Most `spark.executor.*`, `spark.driver.*` and `spark.dynamicAllocation.*` keys are like this.
- **cluster restart** — on Databricks classic compute, set in the cluster's *Spark config* box, the cluster JSON or Terraform. Saving the change restarts the cluster.
- **managed only** — not a Spark key at all. Set in the Databricks UI, API, CLI or Terraform (for example warehouse auto-stop or cluster auto-termination). Some are fixed by the platform and **not configurable** (marked so).

**Version note.** Spark 4.0 changed several defaults that affect cost and correctness. The biggest: ANSI SQL mode is on (`spark.sql.ansi.enabled=true`), so bad casts and integer overflows now raise errors instead of returning `NULL`. From Spark 4.3.0 onward, Spark ships feature releases every quarter. On Databricks, pick an **LTS** runtime (Long Term Support: three years of support) for production jobs. Non-LTS runtimes are supported for about six months.

---

## ⚡ Efficiency at a Glance

| Lever | What it saves | Type | Where configured | Section |
|---|---|---|---|---|
| **Auto-termination** on all-purpose clusters (for example 30–60 min) | DBUs **and** VM cost of clusters left running overnight or over the weekend; the single most common Databricks waste | Managed-service only | Cluster UI / `autotermination_minutes` / cluster policy | [H](#h-resource-utilization--cost-optimization) |
| Run scheduled work on **jobs compute**, not all-purpose clusters | Jobs compute has a lower DBU rate than all-purpose compute, and it shuts down when the run ends | Managed-service only | Job definition (`job_clusters` / `new_cluster`) | [H](#h-resource-utilization--cost-optimization) |
| SQL warehouse **auto-stop** (serverless: down to 5 min in the UI) | Warehouse DBUs while nobody runs queries | Managed-service only | Warehouse settings / `auto_stop_mins` | [D](#d-connection-management--pooling), [H](#h-resource-utilization--cost-optimization) |
| **Cluster policies** (cap `dbus_per_hour`, force auto-termination, allow-list node types, require tags) | Stops people from creating oversized or never-ending clusters | Managed-service only (Premium plan) | Policy JSON / `databricks_cluster_policy` | [H](#h-resource-utilization--cost-optimization), [I](#i-security--access-management) |
| **Adaptive Query Execution (AQE)** left on (default since Spark 3.2.0) | Shuffle tasks, skewed-task stragglers, wrong join choices; re-plans at runtime using real sizes | Native | `spark.sql.adaptive.*` (session) | [F](#f-performance-tuning) |
| Right-size `spark.sql.shuffle.partitions` (or a high value + AQE coalescing) | Thousands of tiny tasks (scheduler overhead) or a few huge tasks that spill to disk | Native | `SET` / `spark-defaults.conf` | [C](#c-configuration-reference), [F](#f-performance-tuning) |
| Broadcast joins for small tables (`spark.sql.autoBroadcastJoinThreshold`, `BROADCAST` hint) | Removes a full shuffle of the large table (network + disk) | Native | `SET` / query hint | [F](#f-performance-tuning) |
| **Dynamic allocation** + shuffle tracking (OSS) / **optimized autoscaling** (Databricks) | Idle executors and idle worker VMs between stages and between jobs | Native / Managed-service only | `spark.dynamicAllocation.*` / cluster `autoscale` | [G](#g-scalability--high-availability), [H](#h-resource-utilization--cost-optimization) |
| Size executor memory **and** overhead together | Out-of-memory retries and killed containers (wasted re-computation); RAM reserved but never used | Native | `spark.executor.memory`, `spark.executor.memoryOverhead` (app launch) | [C](#c-configuration-reference) |
| **Spot / preemptible workers** with an on-demand driver | The VM part of the bill for fault-tolerant batch work (cloud providers quote discounts of up to about 90%; real savings vary by region and time) | Managed-service only (Databricks) / cloud feature (OSS) | `aws_attributes.availability`, `azure_attributes`, `gcp_attributes` | [H](#h-resource-utilization--cost-optimization) |
| **Photon** for SQL-heavy and Delta-write-heavy work | CPU time per query; turn it **off** for UDF-heavy or tiny jobs where the higher DBU rate is not repaid | Managed-service only | `runtime_engine = "PHOTON"` | [F](#f-performance-tuning), [H](#h-resource-utilization--cost-optimization) |
| **Liquid clustering** (or `ZORDER` on older tables) + `OPTIMIZE` | Bytes scanned (data skipping) and small-file overhead | Native (Delta Lake; Databricks first) | `CLUSTER BY` DDL / `OPTIMIZE` | [F](#f-performance-tuning), [K](#k-maintenance--administration) |
| **Predictive optimization** for Unity Catalog managed tables | Removes hand-scheduled `OPTIMIZE` / `VACUUM` / `ANALYZE` jobs and their idle clusters | Managed-service only (Premium) | `ALTER CATALOG ... ENABLE PREDICTIVE OPTIMIZATION` | [K](#k-maintenance--administration) |
| `VACUUM` + table retention properties | Cloud storage for old, unreferenced data files | Native (Delta Lake) | `VACUUM`, `delta.deletedFileRetentionDuration` | [H](#h-resource-utilization--cost-optimization), [K](#k-maintenance--administration) |
| **Deletion vectors** | Rewriting whole Parquet files for a few deleted or updated rows (write amplification) | Native (Delta Lake; Databricks default for new tables) | `delta.enableDeletionVectors` | [F](#f-performance-tuning) |
| Optimized writes + auto compaction | The small-file problem at write time, without a separate compaction job | Native (Delta Lake) | `delta.autoOptimize.*` table properties | [F](#f-performance-tuning) |
| **Disk cache** on SSD worker types | Repeated reads of the same Parquet/Delta files from cloud storage | Managed-service only | `spark.databricks.io.cache.enabled` | [E](#e-caching--resource-optimization) |
| SQL warehouse **sizing by concurrency** (about one cluster per 10 concurrent queries) + `statement_timeout` | Over-sized warehouses; runaway queries that keep a warehouse busy | Managed-service only | Warehouse `min/max_num_clusters`, `SET STATEMENT_TIMEOUT` | [D](#d-connection-management--pooling), [H](#h-resource-utilization--cost-optimization) |
| `system.billing.usage` + tags + budgets | Unknown spend; lets you find the top 10 clusters, jobs and warehouses by cost | Managed-service only | System tables (Unity Catalog) | [H](#h-resource-utilization--cost-optimization), [J](#j-monitoring--observability) |
| Instance pools for frequently started job clusters | Cluster start time (idle pool VMs cost cloud fees but no DBUs) | Managed-service only | `instance_pool_id` / `databricks_instance_pool` | [H](#h-resource-utilization--cost-optimization) |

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

### A.1 The big picture

Spark is a **distributed compute engine**, not a database server. It does not own its data files. Tables live in files (Parquet, Delta, ORC, CSV) on HDFS or cloud object storage (S3, ADLS, GCS). A **catalog** (also called a *metastore*) records which tables exist, their schema and where their files are. Spark reads the files, computes, and writes files back.

This changes how you think about efficiency:

- **Compute and storage are separate.** You can stop all compute and lose nothing. Idle compute is pure waste, so the main cost lever is *turning compute off*.
- **There is no long-running server process per table.** Each *Spark application* starts, borrows machines, runs work and ends.
- **Most of the cost is in reading files and moving data between machines (the shuffle).** Good file layout and fewer shuffles save more than any memory setting.

Key words, defined once:

| Term | Meaning |
|---|---|
| **Application** | One running Spark program. It has one driver and zero or more executors. A notebook attached to a cluster is one application. |
| **Driver** | The JVM process that holds the `SparkSession`, parses and plans SQL, splits work into tasks and tracks them. Single point of coordination. |
| **Executor** | A JVM process on a worker machine that runs tasks and holds cached data and shuffle files. |
| **Cluster manager** | Gives machines to applications: Spark standalone, Hadoop YARN or Kubernetes (Mesos was removed in Spark 4.0). On Databricks the platform is the cluster manager. |
| **Job / stage / task** | An *action* (for example writing a table) starts a **job**. A job is split into **stages** at every shuffle. A stage runs one **task** per data partition. |
| **Partition** | A slice of data processed by one task. Not the same as a *table partition* (a folder on storage). |
| **Shuffle** | Moving rows between executors so that rows with the same key end up together (needed for joins, `GROUP BY`, `ORDER BY`, window functions). It writes to local disk and sends data over the network. |
| **Catalyst** | Spark's query optimizer: turns SQL into an optimized plan. |
| **Tungsten** | Spark's execution layer: compact binary row format, off-heap memory and generated Java code (*whole-stage code generation*). |
| **Photon** | Databricks' native (C++) vectorized engine. It replaces parts of the Tungsten execution for supported operators. Databricks only. |
| **DBU** | Databricks Unit. The unit Databricks bills in. Each compute type has a DBU rate per hour. |

### A.2 Architecture diagram

```mermaid
flowchart LR
    subgraph Clients
        NB[Notebook / spark-sql CLI]
        BI[BI tool via JDBC/ODBC]
        PY[Python app via Spark Connect or SQL Connector]
    end
    subgraph Spark Application
        D[Driver: SparkSession, Catalyst optimizer, DAG + task scheduler]
        E1[Executor 1: tasks, block manager, shuffle files]
        E2[Executor 2]
        E3[Executor N]
    end
    CM[Cluster manager: standalone / YARN / Kubernetes / Databricks control plane]
    CAT[(Catalog: Hive Metastore / Unity Catalog)]
    OS[(Object storage / HDFS: Parquet + Delta log)]
    NB --> D
    BI --> TS[Thrift Server or SQL warehouse endpoint] --> D
    PY --> D
    D <--> CM
    D <--> CAT
    D --> E1 & E2 & E3
    E1 <--> E2
    E2 <--> E3
    E1 & E2 & E3 <--> OS
```

### A.3 Process and thread model

- **One driver JVM per application.** It runs the scheduler threads and, for SQL, the parser, analyzer and optimizer. A driver that is too small becomes the bottleneck for many small queries (planning time, `collect()` results, broadcast building).
- **Executors are JVMs.** Each executor runs up to `spark.executor.cores / spark.task.cpus` tasks at the same time, one thread per task. These are the **task slots**. Total slots = executors × slots per executor.
- **Python.** With PySpark, Python UDFs run in separate Python worker processes beside each executor. Data crosses the JVM–Python boundary, using Apache Arrow when enabled. This is why Python UDFs cost more memory and CPU than built-in SQL functions.
- **Spark Connect (3.4+).** A thin client talks gRPC to a Spark Connect server inside the driver. The client no longer needs a JVM. Databricks uses Spark Connect for serverless compute and for Standard access mode clusters.

**Databricks additions:**

- **Control plane vs compute plane.** The control plane (run by Databricks) hosts the web UI, jobs scheduler, cluster manager and Unity Catalog. The compute plane runs your clusters. For *classic* compute, the compute plane is in your own cloud account; for *serverless* compute, it is in Databricks' account.
- **Photon** runs inside the executors and driver process as native code. It handles supported operators (scans, filters, joins, aggregations, Delta writes) and falls back to normal Spark for the rest.

### A.4 Storage formats and on-disk layout

| Format | What it is | Notes |
|---|---|---|
| **Parquet** | Columnar files with per-column compression and min/max statistics per row group | The base format for almost everything. Default compression codec `snappy`. |
| **Delta Lake** | Parquet data files + a **transaction log** (`_delta_log/`, JSON commit files and Parquet checkpoints) | Adds ACID transactions, time travel, `MERGE`, schema enforcement. Open source (Linux Foundation). Default table format on Databricks. |
| **Apache Iceberg** | Parquet/ORC/Avro data files + metadata tree (metadata JSON, manifest lists, manifests) | Supported in OSS Spark via the Iceberg runtime JAR; Unity Catalog can manage Iceberg tables. |
| **ORC** | Columnar format from the Hive world | Default ORC codec changed from `snappy` to `zstd` in Spark 4.0. |
| CSV / JSON | Row text formats | Fine for landing raw data. Never use them for tables you query often: no column pruning, no statistics. |

A Delta table directory looks like this:

```text
s3://<bucket>/<path>/orders/
├── _delta_log/
│   ├── 00000000000000000000.json       # commit 0
│   ├── 00000000000000000010.checkpoint.parquet
│   └── _last_checkpoint
├── part-00000-<uuid>.snappy.parquet
├── part-00001-<uuid>.snappy.parquet
└── deletion_vector_<uuid>.bin           # only if deletion vectors are enabled
```

### A.5 Write path

1. The driver plans the write (for example `INSERT INTO`, `MERGE`, `CREATE TABLE AS SELECT`).
2. Executors write new Parquet files to storage. Nothing is visible yet.
3. **Delta only:** the driver tries to commit by writing the next numbered JSON file in `_delta_log/`. If another writer committed first, Delta checks whether the two changes conflict (**optimistic concurrency control**). If not, it retries the commit; if they do conflict, the write fails with a `Concurrent...Exception`.
4. **Plain Parquet / Hive-style tables:** files are moved into place by an output *committer*. There is no atomic commit across many files, and readers may see partial results.

Write cost drivers: number of output files, file size, and for `UPDATE`/`DELETE`/`MERGE` how many existing files must be rewritten. Deletion vectors (Section F) reduce the rewrites.

### A.6 Read path and query lifecycle

```text
SQL text
  → Parser            (syntax → unresolved logical plan)
  → Analyzer          (resolves tables/columns using the catalog)
  → Optimizer         (Catalyst rules: predicate pushdown, column pruning,
                       constant folding, join reordering if CBO is on)
  → Physical planner  (chooses join strategy: broadcast hash, shuffle hash,
                       sort-merge; chooses scans)
  → AQE (runtime)     (after each shuffle stage: coalesce partitions,
                       split skewed partitions, switch join type)
  → Execution         (whole-stage codegen in Tungsten, or Photon on Databricks)
```

At scan time, Spark skips data at three levels:

1. **Partition pruning** — skip whole folders when the filter is on a partition column.
2. **File skipping** — Delta stores min/max statistics per file (for the first 32 columns by default) and skips files whose range cannot match.
3. **Row-group skipping** — Parquet min/max statistics inside each file.

Liquid clustering and `ZORDER` exist to make level 2 work well.

### A.7 Memory areas

**OSS Spark (and classic Databricks compute), per executor:**

```text
Container / pod memory request
├── spark.executor.memory  (JVM heap)
│   ├── Reserved memory: 300 MB (fixed)
│   ├── Unified memory = (heap − 300 MB) × spark.memory.fraction (0.6)
│   │   ├── Storage memory (cache, broadcast)  — starts at spark.memory.storageFraction (0.5)
│   │   └── Execution memory (joins, sorts, aggregations, shuffles)
│   │       (storage and execution borrow from each other; execution can evict cached blocks)
│   └── User memory (the remaining 40%: UDF objects, internal metadata)
├── spark.executor.memoryOverhead  (off-heap: JVM overhead, thread stacks, NIO buffers,
│                                    Python workers unless spark.executor.pyspark.memory is set)
└── spark.memory.offHeap.size      (only if spark.memory.offHeap.enabled=true)
```

When execution memory is full, Spark **spills** to local disk. Spills are slow but safe. When the *overhead* area is too small, the cluster manager kills the container (YARN: "Container killed by YARN for exceeding memory limits"; Kubernetes: `OOMKilled`).

**Databricks:** the platform sets executor heap and overhead from the node type. You normally pick a node type rather than set `spark.executor.memory`. Photon uses its own native memory, managed by the platform. Serverless compute and SQL warehouses expose no memory settings at all.

### A.8 I/O model

- **Reads:** executors read files from object storage over HTTPS (S3A, ABFS, GCS connectors) or HDFS. Object stores have high latency per request, so many small files are slow.
- **Shuffle:** map tasks write shuffle files to the executor's **local disk** (`spark.local.dir`, or the node's local SSD on Databricks). Reduce tasks fetch them over the network. Local disk speed and size matter for shuffle-heavy work.
- **Cache:** `CACHE TABLE` stores data in executor memory/disk. The Databricks **disk cache** stores copies of remote Parquet files on the worker's local SSD.

### A.9 "Index" structures

Spark has **no B-tree indexes**. It relies on data layout and statistics instead:

| Structure | Product | Purpose |
|---|---|---|
| Table partitioning (`PARTITIONED BY`) | OSS + Databricks | Folder-level pruning. Use only for low-cardinality columns on large tables. |
| Bucketing (`CLUSTERED BY ... INTO n BUCKETS`) | OSS Spark (Hive-style tables) | Avoids shuffle on joins between tables bucketed the same way. Not supported for Delta tables. |
| Per-file min/max statistics | Delta (OSS + Databricks) | File skipping. |
| `ZORDER BY` | Delta (OSS + Databricks) | Rewrites files so that related values sit together, which makes file statistics selective. |
| Liquid clustering (`CLUSTER BY`) | Delta (Databricks GA on DBR 15.4 LTS+; OSS Delta supports it too — ⚠️ VERIFY minimum OSS Delta version) | Replaces partitioning and Z-order with incremental clustering. |
| Bloom filter index | Databricks (legacy) | Databricks now recommends predictive I/O / liquid clustering instead; avoid for new tables. ⚠️ VERIFY current status |
| Storage-partitioned join (SPJ) | OSS Spark 3.3+ with DataSource V2 tables (for example Iceberg) | Skips the shuffle when both join sides are partitioned the same way. |

### A.10 Transactions, consistency and isolation

- **Plain Parquet/ORC tables:** no transactions. A failed job can leave partial output.
- **Delta tables:** ACID per table. Readers see a consistent snapshot (one table version). Writers use optimistic concurrency. The default isolation level is `WriteSerializable` (table property `delta.isolationLevel`); `Serializable` is stricter. There are **no multi-table transactions** in OSS Spark. ⚠️ VERIFY: Databricks has announced multi-statement / multi-table transactions for Unity Catalog managed tables; check the current status before relying on it.
- There are **no row locks** and no `SELECT ... FOR UPDATE`. "Lock contention" in Spark means *commit conflicts* between concurrent writers (Section N).

### A.11 Deployment models

| Model | Product | Notes |
|---|---|---|
| Local mode (`--master local[*]`) | OSS | One JVM, driver and executor together. For dev and tests. |
| Spark standalone cluster | OSS | Built-in simple cluster manager. |
| Hadoop YARN | OSS | Common on-prem; external shuffle service available. |
| Kubernetes (`--master k8s://...`) | OSS | Driver and executors run as pods. Operators: Kubeflow Spark Operator, Apache Spark Kubernetes Operator. |
| Cloud-managed Spark | Managed-service only | Amazon EMR, Google Dataproc, Azure HDInsight / Synapse Spark / Fabric Spark. Not covered in depth here. |
| Databricks classic compute | Managed-service only | All-purpose clusters (interactive), jobs compute (one job run), SQL warehouses (classic/pro). VMs live in your cloud account. |
| Databricks serverless compute | Managed-service only | Serverless notebooks, serverless jobs, serverless SQL warehouses, serverless Lakeflow Declarative Pipelines. No VMs in your account; no Spark memory settings. |

**Official docs:** [Spark cluster overview](https://spark.apache.org/docs/latest/cluster-overview.html) · [Spark tuning (memory)](https://spark.apache.org/docs/latest/tuning.html) · [Spark SQL performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html) · [Delta Lake transaction log](https://docs.delta.io/latest/delta-intro.html) · [Databricks architecture](https://docs.databricks.com/aws/en/getting-started/overview) · [Photon](https://docs.databricks.com/aws/en/compute/photon)

---

## B. Installation & Environment Configuration

### B.1 OSS Spark — supported platforms

| Item | Spark 3.5.x | Spark 4.0–4.3 |
|---|---|---|
| Java | 8, 11, 17 | 17, 21 |
| Scala | 2.12 and 2.13 builds | 2.13 only |
| Python (PySpark) | 3.8+ | 3.9+ for 4.0 (⚠️ VERIFY the minimum for 4.1+; it has moved up with newer releases) |
| Operating systems | Linux (production), macOS and Windows (development) | Same |
| Cluster managers | Standalone, YARN, Kubernetes (Mesos deprecated) | Standalone, YARN, Kubernetes (Mesos removed in 4.0) |
| Built-in Hive metastore client | 2.3.x | 2.3.x (⚠️ VERIFY exact patch, for example 2.3.10); metastore versions below 2.0.0 are no longer supported in 4.0 |

### B.2 OSS Spark — install methods

**1. Download a binary build (any OS):**

```bash
# Pick a release and package from https://spark.apache.org/downloads.html
curl -LO https://dlcdn.apache.org/spark/spark-<version>/spark-<version>-bin-hadoop3.tgz
tar -xzf spark-<version>-bin-hadoop3.tgz
export SPARK_HOME=$PWD/spark-<version>-bin-hadoop3
export PATH=$SPARK_HOME/bin:$SPARK_HOME/sbin:$PATH
spark-sql --version
```

**2. PySpark from PyPI (local development):**

```bash
python -m venv .venv && source .venv/bin/activate
pip install "pyspark==<version>"           # for example 4.3.0 or 3.5.10
pip install "delta-spark==<delta_version>" # only if you need Delta Lake; match the Spark version
```

**3. Docker (official Apache image):**

```bash
docker run -it --rm apache/spark:<version> /opt/spark/bin/spark-sql
# PySpark shell
docker run -it --rm apache/spark:<version>-python3 /opt/spark/bin/pyspark
```

**4. Kubernetes.** Submit straight to the Kubernetes API, or use an operator:

```bash
spark-submit \
  --master k8s://https://<k8s-api-server>:6443 \
  --deploy-mode cluster \
  --name <app_name> \
  --conf spark.kubernetes.container.image=apache/spark:<version> \
  --conf spark.kubernetes.namespace=<namespace> \
  --conf spark.kubernetes.authenticate.driver.serviceAccountName=<service_account> \
  --conf spark.executor.instances=<n> \
  local:///opt/spark/examples/jars/spark-examples_2.13-<version>.jar
```

Operators manage the application lifecycle as a Kubernetes custom resource:

- **Kubeflow Spark Operator** — External tool (OSS). Widely used; `SparkApplication` CRD.
- **Apache Spark Kubernetes Operator** — External tool (OSS, Apache subproject). ⚠️ VERIFY maturity and version compatibility before production use.

**5. Managed Spark services** (Managed-service only): Amazon EMR, Google Dataproc, Azure Synapse / Fabric Spark. Their setup is out of scope; the Spark settings in Section C still apply.

### B.3 OSS Spark — directory layout and config files

| Path | Purpose |
|---|---|
| `$SPARK_HOME/conf/spark-defaults.conf` | Default Spark properties for every application started from this install. Copy from `spark-defaults.conf.template`. |
| `$SPARK_HOME/conf/spark-env.sh` | Environment variables: `JAVA_HOME`, `SPARK_LOCAL_DIRS`, `SPARK_WORKER_CORES`, `SPARK_WORKER_MEMORY`, daemon memory. |
| `$SPARK_HOME/conf/log4j2.properties` | Logging (Log4j 2 since Spark 3.3). |
| `$SPARK_HOME/conf/metrics.properties` | Metrics sinks (JMX, Prometheus servlet, Graphite, CSV). |
| `$SPARK_HOME/conf/hive-site.xml` | Connection to an external Hive metastore (needed for a shared catalog). |
| `$SPARK_HOME/conf/core-site.xml`, `hdfs-site.xml` | Hadoop / object-store connector settings (S3A, ABFS). |
| `spark-warehouse/` | Default `spark.sql.warehouse.dir` for managed tables when no metastore is set. |
| `metastore_db/` | Embedded Derby metastore. Created in the current directory if no `hive-site.xml`. Single user only — never use in production. |
| `spark.local.dir` (default `/tmp`) | Shuffle and spill files. Point it at fast local disks. |

**Precedence (highest first):** values set in code (`SparkSession.builder.config`, `SET`) → `spark-submit --conf` flags → `spark-defaults.conf`. Some settings (executor memory, cores, dynamic allocation) are read only when the application starts; `SET` on them later has no effect.

### B.4 OSS Spark — first-run checklist

1. Install a supported Java and set `JAVA_HOME`.
2. Set `spark.local.dir` (or `SPARK_LOCAL_DIRS`) to fast local disks with enough space for shuffle.
3. Configure a **real metastore** (Hive Metastore on PostgreSQL/MySQL, or a REST catalog such as Unity Catalog OSS, Polaris or Nessie for Iceberg). Never use embedded Derby for shared use.
4. Turn on the **event log** so the History Server can show finished applications:
   `spark.eventLog.enabled=true`, `spark.eventLog.dir=<shared_path>`.
5. Set object-store credentials through the connector (IAM roles / workload identity), not through keys in config files.
6. For dynamic allocation, enable shuffle tracking (default since 3.4) or the external shuffle service.
7. Decide on the table format (Delta or Iceberg) and add its extensions to the session.

### B.5 OSS Spark — validate the install

```bash
# 1. Version and a trivial query
spark-sql -e "SELECT version(), current_catalog(), current_database();"

# 2. Effective config of a session
spark-sql -e "SET -v;" | head -50

# 3. Local job with the UI on http://localhost:4040
pyspark --master "local[4]" --conf spark.sql.shuffle.partitions=8

# 4. History server (reads spark.history.fs.logDirectory), UI on http://localhost:18080
$SPARK_HOME/sbin/start-history-server.sh
```

Enable Delta Lake in an OSS session:

```bash
spark-sql \
  --packages io.delta:delta-spark_2.13:<delta_version> \
  --conf spark.sql.extensions=io.delta.sql.DeltaSparkSessionExtension \
  --conf spark.sql.catalog.spark_catalog=org.apache.spark.sql.delta.catalog.DeltaCatalog
```

### B.6 Databricks — setup

Databricks is not installed; you create a **workspace** in your cloud account through the account console or Terraform. What you do set up:

1. **Unity Catalog metastore** attached to the workspace (new workspaces get one automatically). One metastore per region.
2. **Storage credentials and external locations** for your cloud storage (Section I).
3. **Compute**, chosen by workload:

| Compute type | Use for | Billing | Notes |
|---|---|---|---|
| **All-purpose compute** (classic) | Interactive notebooks, shared development | Highest DBU rate of the classic types | Keep auto-termination on. |
| **Jobs compute** (classic) | Scheduled production jobs | Lower DBU rate than all-purpose | Created per job run and terminated at the end. |
| **Serverless compute for notebooks / jobs** | Interactive and job work without managing VMs | Serverless DBU rate, includes VM cost | Starts in seconds; no Spark memory configs. |
| **SQL warehouse — classic** | Databricks SQL, BI | SQL classic rate | No Photon-only features such as predictive I/O. |
| **SQL warehouse — pro** | Databricks SQL, BI, with advanced features | SQL pro rate | VMs in your account. |
| **SQL warehouse — serverless** | Databricks SQL, BI, bursty dashboards | SQL serverless rate (includes VMs) | Fast start; Intelligent Workload Management (IWM). |
| **Lakeflow Declarative Pipelines** (formerly DLT) | Managed ETL pipelines | Pipeline SKUs (Core / Pro / Advanced) | Classic or serverless. |

4. **Cluster policies** so users cannot create oversized or always-on clusters (Section H).
5. **System tables** (`system.billing`, `system.compute`, `system.query`, `system.access`) enabled for the account (Section J).

Install the Databricks CLI and authenticate:

```bash
# macOS / Linux (Homebrew)
brew tap databricks/tap && brew install databricks
databricks -v
databricks auth login --host https://<workspace-host>   # OAuth user-to-machine login
databricks current-user me
databricks clusters list
databricks warehouses list
```

### B.7 Databricks — runtime choice

| Runtime | Spark | Released | End of support |
|---|---|---|---|
| DBR 19 | 4.3.0 | 2026-07-23 | Set when it moves to LTS |
| DBR 18 LTS | 4.1.0 | 2026-06-10 | 2029-06-10 |
| DBR 17.3 LTS | 4.0.0 | 2025-10-22 | 2028-10-22 |
| DBR 16.4 LTS | 3.5.2 | 2025-05-09 | 2028-05-09 |
| DBR 15.4 LTS | 3.5.0 | 2024-08-19 | 2027-08-19 |
| DBR 14.3 LTS | 3.5.0 | 2024-02-01 | 2027-02-01 |

- **LTS** (long-term support) versions get 3 years of support; non-LTS versions roughly 6 months.
- Use the newest LTS for production. In cluster policies use `auto:latest-lts` so new clusters follow it.
- DBR 14.3 LTS reaches end of support on 2027-02-01: plan upgrades now.
- Newer runtimes are also faster: Photon, AQE and Delta improvements land in each release. Upgrading is a cost lever.

### B.8 Databricks — validate a workspace

```sql
-- On any cluster or SQL warehouse
SELECT current_version();             -- DBR / DBSQL version info
SELECT current_metastore(), current_catalog(), current_schema();
SET spark.databricks.photon.enabled;  -- ⚠️ VERIFY: reading this key may not be allowed on serverless
SELECT * FROM system.billing.usage LIMIT 5;   -- needs SELECT on system.billing
```

**Official docs:** [Spark downloads](https://spark.apache.org/downloads.html) · [Running on Kubernetes](https://spark.apache.org/docs/latest/running-on-kubernetes.html) · [Spark configuration](https://spark.apache.org/docs/latest/configuration.html) · [Delta Lake quick start](https://docs.delta.io/latest/quick-start.html) · [Databricks compute](https://docs.databricks.com/aws/en/compute/) · [DBR release notes and support](https://docs.databricks.com/aws/en/release-notes/runtime/) · [Databricks CLI](https://docs.databricks.com/aws/en/dev-tools/cli/)

---

## C. Configuration Reference

**How to read the tables.**

- **Default (version)** is the value shipped by Apache Spark, with the version where that default appeared or last changed.
- **Starting point** is a sensible first value for a production cluster. Always confirm it with your own workload.
- **Change scope** says when a new value takes effect:
  - **session** — `SET` or `spark.conf.set` works at runtime.
  - **app launch** — must be set before the application starts (`spark-submit --conf`, `spark-defaults.conf`, or the Databricks cluster's Spark config).
  - **cluster restart** — a Databricks cluster setting; changing it restarts the cluster.
  - **managed only** — set in the Databricks UI, API or Terraform, not as a Spark property.

Databricks note: on **serverless compute and SQL warehouses** you can set only a small allow-list of Spark properties (for example `spark.sql.shuffle.partitions`, `spark.sql.session.timeZone`, `spark.sql.ansi.enabled`). ⚠️ VERIFY the current allow-list in the serverless limitations page before relying on any other key.

### C.1 Executor and driver resources (OSS Spark; Databricks classic sets most of these from the node type)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `spark.executor.memory` | JVM heap per executor | bytes (`4g`) | `1g` | `8g`–`16g` for 4–5 cores (about 2–4 GB per core) | app launch | Spill, OOM, GC time | Frequent spill or executor OOM | Bigger heaps mean longer GC pauses; above ~32–64 GB prefer more executors |
| `spark.executor.cores` | Task slots per executor | count | `1` on YARN; all worker cores in standalone | `4`–`5` | app launch | Parallelism per JVM, HDFS/S3 client throughput | Too many tiny executors, or too few slots | More cores share one heap and more GC pressure; 1 core wastes per-JVM overhead |
| `spark.executor.instances` | Fixed executor count (when dynamic allocation is off) | count | `2` (YARN/K8s) | Off — use dynamic allocation instead | app launch | Throughput, cost | Fixed-size batch jobs | Static count wastes resources when idle |
| `spark.executor.memoryOverhead` | Off-heap memory per executor (JVM overhead, native buffers, Python workers) | bytes | `executorMemory × spark.executor.memoryOverheadFactor`, minimum `spark.executor.minMemoryOverhead` | Default; raise to 15–25% for PySpark or heavy native libs | app launch | Container kills (YARN "exceeding memory limits", K8s `OOMKilled`) | Containers killed while the heap looks fine | Reserved memory that the heap cannot use |
| `spark.executor.memoryOverheadFactor` | Overhead as a fraction of executor memory | fraction | `0.10` (`0.40` for non-JVM jobs on Kubernetes) | `0.10`–`0.20` | app launch | Same as above | PySpark-heavy or Arrow-heavy workloads | Same as above |
| `spark.executor.minMemoryOverhead` | Floor for overhead | bytes | `384m` | Default | app launch | Small executors | Rarely | — |
| `spark.executor.pyspark.memory` | Cap on Python worker memory per executor | bytes | not set (unlimited, counted inside overhead) | Set (for example `2g`) for heavy Python UDF work | app launch | Python worker OOM vs container kill | Python UDFs crash executors | Extra memory request per container |
| `spark.driver.memory` | Driver JVM heap | bytes | `1g` | `4g`–`16g` | app launch | Planning many queries, `collect()`, broadcast building | Driver OOM, slow planning for wide schemas or many files | Driver is a single machine; cannot scale out |
| `spark.driver.cores` | Driver cores (cluster mode) | count | `1` | `2`–`4` | app launch | Planning concurrency, Thrift Server concurrency | Many concurrent queries per application | — |
| `spark.driver.maxResultSize` | Maximum total size of results returned to the driver per action | bytes | `1g` | `1g`–`4g`; `0` = unlimited | app launch | Protects the driver from OOM on `collect()` | Legit large results (rare) | Raising it moves the risk to driver OOM |
| `spark.task.cpus` | Cores reserved per task | count (fractional allowed from 4.3.0) | `1` | `1` | app launch | Slots per executor | Native libraries that use several threads | Fewer concurrent tasks |

> ⚠️ Danger: `spark.driver.maxResultSize=0` removes the safety net. One careless `collect()` or `toPandas()` on a large table will crash the driver and every query on it (for example a shared Thrift Server or all-purpose cluster).

### C.2 Memory management (OSS Spark and Databricks classic)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `spark.memory.fraction` | Share of (heap − 300 MB) used for execution + storage | fraction | `0.6` (1.6+) | Default | app launch | Spill vs user-memory OOM | Heavy caching and few UDF objects (raise to 0.7–0.8) | Less room for user objects and UDF data |
| `spark.memory.storageFraction` | Part of unified memory protected from eviction for cached data | fraction | `0.5` | Default; lower to 0.3 if you rarely cache | app launch | Cache evictions vs spill | Lots of `CACHE TABLE` use, or none | More protection for cache means less execution room |
| `spark.memory.offHeap.enabled` | Use off-heap memory for execution and storage | boolean | `false` | `false` unless GC is a proven problem | app launch | GC pauses | Long GC pauses with large heaps | Must also set `spark.memory.offHeap.size`; adds to container size |
| `spark.memory.offHeap.size` | Off-heap size | bytes | `0` | `2g`–`8g` when enabled | app launch | Same | Same | Not counted in heap; add to node sizing |

### C.3 Shuffle, partitions and Adaptive Query Execution (AQE)

AQE re-optimizes a query at runtime, after each shuffle stage, using real data sizes. It is on by default since Spark 3.2.0 and on Databricks.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `spark.sql.shuffle.partitions` | Number of partitions after a shuffle (joins, aggregations) | count | `200` | Leave at 200 with AQE on and let it coalesce; for very large jobs set to ~2–3 × total cores or data size ÷ 128 MB | session | Task count, file count on write, spill | Spill on big shuffles (raise); many tiny tasks without AQE (lower) | Too high: scheduling overhead and small files. Too low: spill and skew |
| `spark.sql.adaptive.enabled` | Turn AQE on | boolean | `true` (3.2.0) | `true` | session | Partition coalescing, skew handling, join switching | Never turn off in production | Plans change at runtime; `EXPLAIN` shows the initial plan only |
| `spark.sql.adaptive.coalescePartitions.enabled` | Merge small shuffle partitions | boolean | `true` | `true` | session | Fewer tiny tasks and files | — | — |
| `spark.sql.adaptive.advisoryPartitionSizeInBytes` | Target size of a shuffle partition after coalescing | bytes | `64MB` | `64MB`–`256MB` | session | Task size | Many small output files (raise) | Bigger partitions use more memory per task |
| `spark.sql.adaptive.coalescePartitions.parallelismFirst` | Ignore the advisory size and keep parallelism high | boolean | `true` | `false` on busy shared clusters (Spark docs recommend this) | session | Number of tasks | Shared clusters where many small tasks waste slots | `false` may reduce parallelism for small queries |
| `spark.sql.adaptive.coalescePartitions.minPartitionSize` | Floor for coalesced partition size | bytes | `1MB` | Default | session | — | Rarely | — |
| `spark.sql.adaptive.localShuffleReader.enabled` | Read shuffle locally after converting to broadcast join | boolean | `true` | `true` | session | Network traffic | — | — |
| `spark.sql.adaptive.skewJoin.enabled` | Split skewed partitions in sort-merge joins | boolean | `true` | `true` | session | Long-tail tasks | — | Extra tasks for duplicated other side |
| `spark.sql.adaptive.skewJoin.skewedPartitionFactor` | A partition is skewed if larger than factor × median … | ratio | `5.0` | `5.0`; lower to 3 for strong skew | session | Skew detection | Skew not detected | Too low splits normal partitions |
| `spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes` | … and larger than this size | bytes | `256MB` | `256MB`; lower to 128 MB | session | Skew detection | Skewed tasks under 256 MB still dominate | Same |
| `spark.sql.files.maxPartitionBytes` | Maximum bytes packed into one read partition | bytes | `128MB` | `128MB`–`256MB` | session | Number of scan tasks | Too many scan tasks (raise) or too few (lower) | Larger means fewer, bigger tasks |
| `spark.sql.files.openCostInBytes` | Estimated cost of opening a file, used to pack small files | bytes | `4MB` | Default; raise for many tiny files | session | Small-file reads | Thousands of tiny files | — |
| `spark.sql.maxSinglePartitionBytes` | Maximum size of a single partition before Spark avoids planning it as one | bytes | `128m` (4.0; was unlimited) | Default | session | Avoids giant single-partition stages | — | — |
| `spark.default.parallelism` | Default partitions for RDD operations (not SQL shuffles) | count | Total executor cores (cluster) | Default | app launch | RDD jobs only | Legacy RDD code | — |

**Databricks:** `spark.sql.shuffle.partitions` can be set to `auto` to let Databricks pick the number (auto-optimized shuffle). ⚠️ VERIFY on your DBR version; AQE coalescing already covers most cases.

### C.4 Joins, statistics and optimizer

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `spark.sql.autoBroadcastJoinThreshold` | Maximum size of a table to broadcast to all executors | bytes | `10485760` (10 MB); `-1` disables | `10MB`–`100MB` | session | Avoids shuffles for small-to-large joins | Dimension tables just above 10 MB | Too high: driver and executor OOM, slow broadcast |
| `spark.sql.broadcastTimeout` | Timeout for building a broadcast | seconds | `300` | Default | session | Broadcast failures | Slow sources feeding a broadcast | Long waits hide problems |
| `spark.sql.adaptive.autoBroadcastJoinThreshold` | Broadcast threshold used by AQE at runtime | bytes | Same as `autoBroadcastJoinThreshold` | Default | session | Runtime switch to broadcast join | Keep static threshold low but allow runtime broadcasts | — |
| `spark.sql.adaptive.convertSortMergeJoinToShuffledHashJoin.enabled` | Let AQE switch sort-merge joins to shuffled hash joins | boolean | `true` (new in 4.3.0) | Default | session | Avoids sorts | Memory pressure in hash builds | Hash join can use more memory |
| `spark.sql.cbo.enabled` | Cost-based optimizer using table and column statistics | boolean | `false` | `true` if you keep statistics fresh with `ANALYZE TABLE` | session | Join order, join strategy | Multi-join star queries | Stale statistics give bad plans |
| `spark.sql.cbo.joinReorder.enabled` | Reorder joins by cost | boolean | `false` | `true` with CBO | session | Join order | Many-table joins | Planning time |
| `spark.sql.optimizer.dynamicPartitionPruning.enabled` | Prune fact-table partitions using a filtered dimension | boolean | `true` (3.0) | `true` | session | Scan size in star joins | — | — |
| `spark.sql.optimizer.runtime.bloomFilter.enabled` | Inject runtime bloom filters to cut the larger join side | boolean | `true` (3.3.0) | `true` | session | Shuffle size | — | Small build cost |
| `spark.sql.sources.v2.bucketing.enabled` | Storage-partitioned joins on V2 sources | boolean | `true` (3.3.0) | `true` | session | Removes shuffle on co-partitioned tables (for example Iceberg) | — | — |
| `spark.sql.ansi.enabled` | ANSI SQL behaviour: errors on overflow and invalid casts | boolean | `true` (4.0; `false` in 3.5) | `true` | session | Correctness; some old queries fail | Migrating 3.5 jobs to 4.x | Strict errors instead of silent `NULL` |
| `spark.sql.execution.arrow.pyspark.enabled` | Use Apache Arrow for `toPandas()` / `createDataFrame(pandas)` | boolean | `true` (⚠️ VERIFY the version where it became on by default) | `true` | session | Python ↔ JVM transfer speed | — | — |

### C.5 Dynamic allocation (OSS Spark)

Dynamic allocation adds executors when tasks queue and removes idle ones. It is the main OSS cost lever.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `spark.dynamicAllocation.enabled` | Scale executors up and down | boolean | `false` | `true` for shared and variable workloads | app launch | Cost, wait time | Any cluster with idle periods | Scale-up delay; lost cached data when executors leave |
| `spark.dynamicAllocation.minExecutors` | Floor | count | `0` | `0`–`2` | app launch | Cold start latency | Interactive work needs instant response | Higher floor costs money while idle |
| `spark.dynamicAllocation.maxExecutors` | Ceiling | count | infinity | Always set (for example `50`) | app launch | Runaway cost, cluster fairness | Always | Too low limits big jobs |
| `spark.dynamicAllocation.initialExecutors` | Executors at start | count | `minExecutors` | Default | app launch | Start latency | — | — |
| `spark.dynamicAllocation.executorIdleTimeout` | Remove an executor idle for this long | seconds | `60s` | `60s`–`120s` | app launch | Cost | Shorter for bursty jobs | Too short causes churn |
| `spark.dynamicAllocation.cachedExecutorIdleTimeout` | Same, for executors holding cached data | seconds | infinity | `30min` | app launch | Cost: cached executors otherwise never leave | Any use of `CACHE` with dynamic allocation | Lose cached data after timeout |
| `spark.dynamicAllocation.schedulerBacklogTimeout` | Ask for executors after tasks wait this long | seconds | `1s` | Default | app launch | Scale-up speed | — | — |
| `spark.dynamicAllocation.shuffleTracking.enabled` | Keep executors that hold live shuffle data, without an external shuffle service | boolean | `true` (3.4.0) | `true` on Kubernetes | app launch | Safe scale-down | — | Executors with shuffle data stay longer |
| `spark.shuffle.service.enabled` | External shuffle service (shuffle files survive executor loss) | boolean | `false` | `true` on YARN | app launch | Safe scale-down, fewer recomputes | YARN clusters | Must run the service on every node |
| `spark.decommission.enabled` | Graceful executor decommissioning (move shuffle/cache blocks) | boolean | `false` (3.1.0) | `true` on spot / preemptible nodes | app launch | Recompute after node loss | Spot or autoscaled nodes | Extra network traffic at shutdown |

**Databricks:** do not set `spark.dynamicAllocation.*` on Databricks. Use **cluster autoscaling** (`autoscale.min_workers` / `max_workers`, C.8).

### C.6 Files, formats and writes

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `spark.sql.sources.default` | Default format for `CREATE TABLE` without `USING` | name | `parquet` (Databricks: `delta`) | `delta` or `iceberg` if you use one | session | Table format | — | — |
| `spark.sql.parquet.compression.codec` | Parquet codec | name | `snappy` | `snappy` or `zstd` | session | File size vs CPU | Storage-heavy, read-heavy tables (`zstd`) | `zstd` uses more CPU on write |
| `spark.sql.orc.compression.codec` | ORC codec | name | `zstd` (4.0; was `snappy`) | Default | session | Same | — | — |
| `spark.sql.sources.partitionOverwriteMode` | `INSERT OVERWRITE` on a partitioned table: replace all partitions or only those written | enum | `STATIC` | `DYNAMIC` for Hive/Parquet tables | session | Accidental data loss | Partition-at-a-time loads | Use Delta `REPLACE WHERE` instead on Delta |
| `spark.sql.files.maxRecordsPerFile` | Cap rows per output file | count | `0` (no cap) | Default | session | File size | Huge files | Small files if set too low |
| `spark.io.compression.codec` | Codec for shuffle, broadcast and spill | name | `lz4` | Default; `zstd` for network-bound shuffles | app launch | Shuffle size vs CPU | Network-bound shuffle | More CPU |
| `spark.serializer` | Serializer for RDD data and shuffles of objects | class | `JavaSerializer` | `org.apache.spark.serializer.KryoSerializer` for RDD-heavy jobs | app launch | Shuffle size for RDD code | RDD-based code | DataFrames/SQL use Tungsten format anyway |
| `spark.local.dir` | Scratch dirs for shuffle and spill | paths | `/tmp` | Comma-separated fast local disks | app launch (overridden by `SPARK_LOCAL_DIRS` / cluster manager) | Shuffle speed, disk-full errors | Always in production | — |

### C.7 Scheduling, fault tolerance, network and UI

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `spark.scheduler.mode` | Job scheduling inside one application | enum | `FIFO` | `FAIR` for Thrift Server / shared interactive apps | app launch | Small queries waiting behind big ones | Many concurrent users per app | Needs pools for fine control |
| `spark.speculation` | Re-launch slow tasks | boolean | `false` | `false`; `true` on noisy hardware | app launch | Straggler tasks | Random slow nodes | Duplicate work; unsafe with non-idempotent sinks |
| `spark.speculation.multiplier` / `.quantile` | When a task counts as slow | ratio / fraction | `3` / `0.9` (4.0; were `1.5` / `0.75`) | Default | app launch | Same | — | — |
| `spark.locality.wait` | Wait for a data-local slot before running elsewhere | seconds | `3s` | `0s`–`3s` on cloud object storage | app launch | Task start delay | Data is on object storage (no locality) | — |
| `spark.network.timeout` | Default for network interactions | seconds | `120s` | `300s` for long GC or busy clusters | app launch | False executor loss | "Executor heartbeat timed out" | Real failures detected later |
| `spark.task.maxFailures` | Task retries before the job fails | count | `4` | Default | app launch | Resilience | — | — |
| `spark.eventLog.enabled` | Write event logs for the History Server | boolean | `false` | `true` | app launch | Post-mortem debugging | Always in production | Storage for logs |
| `spark.eventLog.rolling.enabled` / `spark.eventLog.compress` | Roll and compress event logs | boolean | `true` / `true` (4.0) | Default | app launch | Log size | — | — |
| `spark.ui.retainedJobs` | Jobs kept in the live UI | count | `1000` | `200`–`500` on long-running apps | app launch | Driver memory | Driver memory grows on Thrift Server | Less history in the UI |
| `spark.sql.ui.retainedExecutions` | SQL executions kept in the UI | count | `1000` | `200`–`500` on long-running apps | app launch | Driver memory | Same | Same |

### C.8 Databricks compute settings (Managed-service only)

These are cluster fields in the UI, API, CLI JSON or Terraform, not Spark properties.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `autotermination_minutes` | Terminate an all-purpose cluster after inactivity | minutes (10–10,000; `0` disables) | `120` | `20`–`60` | managed only (no restart) | Idle cost | Always lower than the default | Users wait for restarts (~minutes) |
| `autoscale.min_workers` / `max_workers` | Autoscaling range | count | Not set (fixed size if `num_workers` used) | min `1`–`2`, max sized to the biggest job | cluster restart | Cost, throughput | Variable workloads | Scale-up is not instant |
| `num_workers` | Fixed cluster size | count | — | Use for steady, predictable jobs | cluster restart | Cost | Constant load | Idle capacity |
| `node_type_id` / `driver_node_type_id` | VM type | cloud instance type | — | General purpose for ETL; memory-optimized for big joins; storage-optimized for disk cache | cluster restart | Cost per hour, memory per core | Spill or OOM (memory-optimized) | Larger VMs cost more DBUs/hour |
| `runtime_engine` | `PHOTON` or `STANDARD` | enum | Photon on by default for many compute types (⚠️ VERIFY per compute type and cloud) | `PHOTON` for SQL/DataFrame ETL; `STANDARD` for RDD/UDF-heavy jobs | cluster restart | Speed, DBU rate | Measure both on your job | Photon has a higher DBU rate |
| `data_security_mode` (access mode) | Standard (formerly *shared*) or Dedicated (formerly *single user*) | enum | Chosen in UI | Standard for shared; Dedicated for ML/RDD workloads | cluster restart | Unity Catalog support, isolation | — | Standard mode limits some APIs |
| `aws_attributes.availability` (or Azure/GCP equivalent) | Spot, on-demand or spot with fallback | enum | `SPOT_WITH_FALLBACK` (AWS) ⚠️ VERIFY default per cloud | Spot with fallback for workers | cluster restart | Cost | Fault-tolerant batch | Spot nodes can be reclaimed |
| `aws_attributes.first_on_demand` | Number of nodes (driver first) kept on-demand | count | ⚠️ VERIFY (commonly `1`) | `1` (driver on-demand) | cluster restart | Stability | — | — |
| `instance_pool_id` | Draw VMs from a pool of idle, ready VMs | id | — | Use for many short jobs | cluster restart | Start time | Job start time dominates runtime | Idle pool VMs cost cloud fees (no DBUs) |
| `spark.databricks.aggressiveWindowDownS` | How often optimized autoscaling decides to scale down | seconds (max 600) | 150s all-purpose / 40s jobs | Default; raise to reduce churn | cluster restart | Cost vs churn | Workers removed and re-added | Slower scale-down costs more |
| `spark.databricks.io.cache.enabled` | Disk cache of remote Parquet/Delta files on local SSD | boolean | `true` on SSD-backed worker types | `true` | session | Repeat-read speed | Off for non-SSD VMs | Uses up to half the local SSD |
| `spark.databricks.io.cache.maxDiskUsage` | Disk cache space per node | bytes (`50g`) | Set automatically | Default | cluster restart | Cache hit ratio | Larger working sets | Less disk for shuffle |
| `spark.databricks.io.cache.maxMetaDataCache` | Metadata cache space per node | bytes (`1g`) | Set automatically | Default | cluster restart | — | — | — |
| `spark.databricks.io.cache.compression.enabled` | Compress cached data | boolean | Set automatically | Default | cluster restart | Space vs CPU | — | — |

### C.9 Databricks SQL warehouse settings (Managed-service only)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `cluster_size` | Size of each warehouse cluster (T-shirt sizes, 2X-Small … 4X-Large ⚠️ VERIFY list) | size name | `X-Large` (UI default) | `Small` or `Medium`; size up only for single heavy queries | managed only (restart) | Query speed, DBU/hour | Spill or long single-query runtimes | Each size step roughly doubles DBUs/hour |
| `min_num_clusters` / `max_num_clusters` | Scaling range (concurrency) | count | `1` / `1` | min `1`, max = peak concurrent queries ÷ 10 | managed only | Queueing | Queries wait in the queue | More clusters at peak = more DBUs |
| `auto_stop_mins` | Stop after idle time | minutes | Pro/classic `45` (min 10); serverless `10` (min 5 in UI, 1 via API) | Serverless `5`–`10`; pro/classic `10`–`20` | managed only | Idle cost | Always lower than 45 on pro/classic | Cold starts for the next user |
| `warehouse_type` / `enable_serverless_compute` | Classic, pro or serverless | enum | Serverless where available | Serverless for BI and bursty use | managed only | Start time, cost model | — | Serverless DBU rate includes VM cost |
| `spot_instance_policy` | Use spot VMs for classic/pro warehouses | enum | `COST_OPTIMIZED` ⚠️ VERIFY | Default | managed only | Cost | — | — |
| `channel` | `CURRENT` or `PREVIEW` | enum | `CURRENT` | `CURRENT` in production | managed only | Version stability | Testing new features | Preview may change behaviour |
| `STATEMENT_TIMEOUT` | Cancel queries running longer than this | seconds (0–172,800; `0` = no limit) | `172800` (48 h) ⚠️ VERIFY | `3600`–`7200` for BI warehouses | session (`SET`), warehouse, or workspace (warehouse change via API restarts it) | Runaway query cost | Always set for BI warehouses | Legit long queries get cancelled |
| `USE_CACHED_RESULT` | Use the query result cache | boolean | `true` | `true` (set `false` only for benchmarks) ⚠️ VERIFY name | session | Repeat-query cost | Benchmarking | Stale reads are not possible (cache is invalidated on table change) |

### C.10 Delta table properties (OSS Delta and Databricks)

Set with `ALTER TABLE <table> SET TBLPROPERTIES ('<key>' = '<value>')`. To set a default for *new* tables in a session use `spark.databricks.delta.properties.defaults.<key-without-delta.>` (for example `spark.databricks.delta.properties.defaults.enableDeletionVectors=true`).

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `delta.autoOptimize.optimizeWrite` | Shuffle data before writing so files come out near the target size | boolean | Databricks: on for many write paths on recent DBR (⚠️ VERIFY per operation) | `true` on tables with many small writes | table property | Small files | Streaming or frequent small batches | Extra shuffle at write time |
| `delta.autoOptimize.autoCompact` | Compact small files after a write | `auto` / `true` / `legacy` / `false` | Databricks: enabled by default for UC managed tables ⚠️ VERIFY | `auto` | table property | Small files | Same | Write latency grows a little |
| `delta.targetFileSize` | Target size for OPTIMIZE and writes | bytes (`128mb`) | Auto-tuned by table size on Databricks | Leave unset; set `32mb`–`64mb` for MERGE-heavy tables | table property | Files rewritten per MERGE | MERGE rewrites too much data | Smaller files mean more files |
| `delta.tuneFileSizesForRewrites` | Smaller files for tables with frequent MERGE/UPDATE | boolean | Auto (Databricks) | `true` for MERGE-heavy tables | table property | Rewrite cost | Frequent MERGE | More files |
| `delta.enableDeletionVectors` | Mark rows deleted instead of rewriting files | boolean | Enabled by workspace default on DBR 14.3+ / SQL warehouses | `true` | table property (protocol upgrade) | DELETE/UPDATE/MERGE cost | Write-heavy tables | Older readers (OSS Delta < 2.3) cannot read; needs `REORG ... APPLY (PURGE)` to physically remove |
| `delta.deletedFileRetentionDuration` | How long VACUUM keeps unreferenced files | interval | `interval 1 week` | Default; `interval 2 days` for cost-sensitive tables without long time travel | table property | Storage cost, time travel window, safe concurrent reads | Storage dominated by old versions | Shorter window can break long-running readers |
| `delta.logRetentionDuration` | How long commit history is kept | interval | `interval 30 days` | Default | table property | Time travel window | Compliance needs longer | Bigger log |
| `delta.dataSkippingNumIndexedCols` | Collect min/max stats for the first N columns | count | `32` | Lower for very wide tables | table property | Write cost vs skipping | Wide tables (hundreds of columns) | Columns beyond N cannot be skipped |
| `delta.dataSkippingStatsColumns` | Explicit list of columns with stats | column list | Not set | Set to filter/cluster columns on wide tables | table property | Same | Same | Must be kept up to date |
| `delta.enableRowTracking` | Stable row IDs (needed by some incremental features) | boolean | `true` for new UC managed tables on DBR 17.2+ | Default | table property | Incremental MV refresh | — | Small write overhead |
| `delta.checkpointPolicy` | `classic` or `v2` checkpoints | enum | `classic` | Default (liquid clustering and some features upgrade it) | table property | Log replay speed | — | v2 needs newer readers |
| `delta.isolationLevel` | `WriteSerializable` or `Serializable` | enum | `WriteSerializable` | Default | table property | Commit conflicts | Strict serial history needed | `Serializable` causes more conflicts |

> ⚠️ Danger: `spark.databricks.delta.retentionDurationCheck.enabled=false` lets `VACUUM ... RETAIN 0 HOURS` run. It can delete files that a running query or stream still needs and makes time travel impossible. Only use it on tables with no concurrent readers, then set it back.

### C.11 Snippets

**`spark-defaults.conf` (OSS Spark, medium shared cluster on Kubernetes):**

```properties
spark.executor.memory                       16g
spark.executor.cores                        4
spark.executor.memoryOverheadFactor         0.15
spark.driver.memory                         8g
spark.driver.maxResultSize                  2g

spark.dynamicAllocation.enabled             true
spark.dynamicAllocation.minExecutors        1
spark.dynamicAllocation.maxExecutors        40
spark.dynamicAllocation.executorIdleTimeout 120s
spark.dynamicAllocation.cachedExecutorIdleTimeout 30min
spark.dynamicAllocation.shuffleTracking.enabled   true
spark.decommission.enabled                  true

spark.sql.adaptive.enabled                  true
spark.sql.adaptive.coalescePartitions.parallelismFirst false
spark.sql.adaptive.advisoryPartitionSizeInBytes 128MB
spark.sql.autoBroadcastJoinThreshold        50MB
spark.sql.files.maxPartitionBytes           128MB

spark.eventLog.enabled                      true
spark.eventLog.dir                          s3a://<bucket>/spark-events/
spark.sql.extensions                        io.delta.sql.DeltaSparkSessionExtension
spark.sql.catalog.spark_catalog             org.apache.spark.sql.delta.catalog.DeltaCatalog
```

**Session-level `SET` (OSS and Databricks):**

```sql
SET spark.sql.shuffle.partitions = 400;
SET spark.sql.autoBroadcastJoinThreshold = 52428800;   -- 50 MB
SET spark.sql.adaptive.skewJoin.skewedPartitionFactor = 3;
SET spark.sql.shuffle.partitions;                        -- show current value
RESET spark.sql.shuffle.partitions;                      -- back to the default
-- Databricks SQL warehouse only
SET STATEMENT_TIMEOUT = 3600;
```

**Databricks cluster JSON (jobs or all-purpose) used with the CLI:**

```json
{
  "cluster_name": "<cluster_name>",
  "spark_version": "<dbr_version_key>",
  "node_type_id": "<node_type>",
  "autoscale": { "min_workers": 1, "max_workers": 8 },
  "autotermination_minutes": 30,
  "runtime_engine": "PHOTON",
  "data_security_mode": "USER_ISOLATION",
  "aws_attributes": { "availability": "SPOT_WITH_FALLBACK", "first_on_demand": 1 },
  "spark_conf": {
    "spark.sql.adaptive.coalescePartitions.parallelismFirst": "false"
  },
  "custom_tags": { "team": "<team>", "cost_center": "<cost_center>" }
}
```

`USER_ISOLATION` is the API value for **Standard** access mode and `SINGLE_USER` for **Dedicated**. ⚠️ VERIFY: newer API versions also accept `DATA_SECURITY_MODE_STANDARD` / `DATA_SECURITY_MODE_DEDICATED`.

```bash
databricks clusters create --json @cluster.json
databricks clusters list
databricks clusters delete <cluster_id>        # terminates; does not remove the config
databricks warehouses list
databricks warehouses stop <warehouse_id>
databricks cluster-policies create --json @policy.json
```

**Terraform (Databricks provider):**

```hcl
resource "databricks_cluster" "etl" {
  cluster_name            = "<cluster_name>"
  spark_version           = data.databricks_spark_version.lts.id
  node_type_id            = data.databricks_node_type.general.id
  autotermination_minutes = 30
  runtime_engine          = "PHOTON"
  data_security_mode      = "USER_ISOLATION"
  policy_id               = databricks_cluster_policy.etl.id

  autoscale {
    min_workers = 1
    max_workers = 8
  }

  aws_attributes {
    availability     = "SPOT_WITH_FALLBACK"
    first_on_demand  = 1
  }

  spark_conf = {
    "spark.sql.adaptive.coalescePartitions.parallelismFirst" = "false"
  }

  custom_tags = {
    team        = "<team>"
    cost_center = "<cost_center>"
  }
}

data "databricks_spark_version" "lts" {
  long_term_support = true
}

data "databricks_node_type" "general" {
  local_disk = true
  min_cores  = 8
}

resource "databricks_sql_endpoint" "bi" {
  name                      = "<warehouse_name>"
  cluster_size              = "Small"
  min_num_clusters          = 1
  max_num_clusters          = 3
  auto_stop_mins            = 10
  enable_serverless_compute = true
  warehouse_type            = "PRO"      # serverless requires PRO
  enable_photon             = true

  channel {
    name = "CHANNEL_NAME_CURRENT"
  }
}
```

The cluster policy resource is shown in Section H.4.

**Official docs:** [Spark configuration](https://spark.apache.org/docs/latest/configuration.html) · [Spark SQL performance tuning (AQE)](https://spark.apache.org/docs/latest/sql-performance-tuning.html) · [Delta table properties](https://docs.databricks.com/aws/en/delta/table-properties) · [Databricks compute configuration](https://docs.databricks.com/aws/en/compute/configure) · [SQL warehouse settings](https://docs.databricks.com/aws/en/compute/sql-warehouse/create) · [Terraform databricks_cluster](https://registry.terraform.io/providers/databricks/databricks/latest/docs/resources/cluster) · [Terraform databricks_sql_endpoint](https://registry.terraform.io/providers/databricks/databricks/latest/docs/resources/sql_endpoint)

---

## D. Connection Management & Pooling

**Why this section is different for Spark.** A classic database keeps one server process and many client connections. Spark has no always-on server by default. A Spark *application* (one driver plus its executors) is the unit that runs queries. A "connection" to Spark SQL means one of these:

| Entry point | Product | What a client connects to | Label |
|---|---|---|---|
| `spark-submit` / notebook / `pyspark` shell | OSS Spark and Databricks | Nothing: the client *is* the driver (in-process) | Native |
| **Spark Thrift Server (STS)** | OSS Spark | A long-running Spark application that speaks the HiveServer2 protocol on JDBC/ODBC (port `10000` by default) | Native |
| **Spark Connect** | OSS Spark 3.4+ and Databricks | A gRPC server inside a driver (port `15002` by default); thin clients in Python, Scala, Go and others | Native |
| **Databricks SQL warehouse** | Databricks | An HTTPS endpoint (port `443`, `httpPath=/sql/1.0/warehouses/<warehouse_id>`) used by JDBC, ODBC, the Python/Node/Go connectors and the Statement Execution REST API | Managed-service only |
| **All-purpose cluster JDBC/ODBC endpoint** | Databricks | The same protocol on a cluster's `httpPath` (`sql/protocolv1/o/<workspace_id>/<cluster_id>`) | Managed-service only |
| Apache Kyuubi | OSS Spark | A multi-tenant JDBC/REST gateway that starts and shares Spark engines | External tool (OSS) |

The expensive, limited resource is **not** the TCP connection. It is the **cores and memory of the cluster that runs the queries**. So in Spark, "pooling" is mostly about three things:

1. **Reusing one Spark application** (or warehouse) for many short queries instead of starting a new application per query. Starting an application takes seconds to minutes.
2. **Sharing cores fairly** between concurrent queries inside one application (scheduler pools).
3. **Queueing and scaling** when concurrency is higher than the cores available (SQL warehouse queue and multi-cluster scaling).

### D.1 The eight connection questions

#### 1. Native connection pooling

- **Supported?** Partly. There is no server-side pool of TCP connections, but every server-style entry point keeps **one Spark application alive and multiplexes many client sessions onto it**.
- **How.**
  - **OSS Spark — Thrift Server.** One STS process is one Spark application. Each JDBC connection gets its own `SparkSession` (own temp views and `SET` values) that shares one `SparkContext` and one set of executors. Requests are served by a Thrift worker thread pool inherited from HiveServer2.
  - **OSS Spark — Spark Connect.** One Connect server is one Spark application. Each client `session_id` maps to a server-side `SparkSession`. Sessions are cheap; the executors are shared.
  - **Databricks — SQL warehouse.** The warehouse is a pool of one or more clusters behind one endpoint. The service routes each query to a cluster with free capacity and queues the rest.
- **Config.**
  - STS: `hive.server2.thrift.port` (default `10000`), `hive.server2.thrift.bind.host`, `hive.server2.transport.mode` (`binary` or `http`; HTTP port `10001`), `hive.server2.thrift.min.worker.threads` / `hive.server2.thrift.max.worker.threads` (Hive defaults `5` / `500`; ⚠️ VERIFY that STS honours both), `spark.sql.hive.thriftServer.singleSession` (`false` = each connection gets its own session state; ⚠️ VERIFY default), `spark.sql.thriftServer.incrementalCollect` (`false`; `true` streams results partition by partition so the driver does not hold the full result; ⚠️ VERIFY default).
  - Spark Connect: `spark.connect.grpc.binding.port` (default `15002`), `spark.connect.grpc.maxInboundMessageSize`.
  - Warehouse: `cluster_size`, `min_num_clusters`, `max_num_clusters` (Section C.9).
- **Command.**

```bash
# OSS Spark: start the Thrift Server with 4 executors of 4 cores and the FAIR scheduler
$SPARK_HOME/sbin/start-thriftserver.sh \
  --master <master_url> \
  --conf spark.executor.instances=4 \
  --conf spark.executor.cores=4 \
  --conf spark.executor.memory=8g \
  --conf spark.scheduler.mode=FAIR \
  --hiveconf hive.server2.thrift.port=10000 \
  --hiveconf hive.server2.thrift.bind.host=<bind_host>

# Connect with Beeline (bundled with Spark)
$SPARK_HOME/bin/beeline -u "jdbc:hive2://<sts_host>:10000/default" -n <user>

# OSS Spark: start a Spark Connect server (Spark 3.4+)
$SPARK_HOME/sbin/start-connect-server.sh --master <master_url>
# (Spark 3.5 needs: --packages org.apache.spark:spark-connect_2.12:<spark_version>)
```

```python
# Spark Connect thin client (pip install "pyspark[connect]" or pyspark-client on Spark 4.x)
from pyspark.sql import SparkSession
spark = SparkSession.builder.remote("sc://<connect_host>:15002").getOrCreate()
spark.sql("SELECT 1").show()
```

#### 2. External poolers

- **Supported?** Yes, as an external gateway. **Apache Kyuubi** is the most widely used one for OSS Spark. It is a JDBC/ODBC (HiveServer2-protocol) and REST gateway that starts Spark engines on demand and shares them between connections. Label: External tool (OSS), Apache License 2.0.
- **How.** Clients connect to Kyuubi. Kyuubi finds or starts a Spark application for the connection's *share level* and forwards queries. Idle engines are stopped after a timeout, which gives "scale to zero" on self-managed Spark.
- **Config** (`$KYUUBI_HOME/conf/kyuubi-defaults.conf`; key names from the Kyuubi docs, defaults ⚠️ VERIFY against your Kyuubi version):

```properties
# Apache Kyuubi: one Spark engine per user, stopped after 30 idle minutes
kyuubi.frontend.bind.host               <bind_host>
kyuubi.frontend.thrift.binary.bind.port 10009
kyuubi.engine.share.level               USER        # CONNECTION | USER | GROUP | SERVER
kyuubi.session.engine.idle.timeout      PT30M       # stop an idle engine (saves executors)
kyuubi.session.idle.timeout             PT6H        # close idle client sessions
kyuubi.engine.type                      SPARK_SQL

# Passed through to each Spark engine
spark.master                            <master_url>
spark.dynamicAllocation.enabled         true
spark.dynamicAllocation.shuffleTracking.enabled true
spark.dynamicAllocation.minExecutors    0
spark.dynamicAllocation.maxExecutors    20
```

- **Command.** `$KYUUBI_HOME/bin/kyuubi start`, then `beeline -u "jdbc:hive2://<kyuubi_host>:10009/" -n <user>`.
- **Databricks.** Not needed. The SQL warehouse already does queueing, routing and auto-stop.

#### 3. Database proxies (self-hosted and cloud)

- **Supported?** No Spark-specific proxy exists in the RDS Proxy sense.
- **How.**
  - **OSS Spark.** Put a TCP or HTTP load balancer (HAProxy, a cloud load balancer, a Kubernetes `Service`) in front of **several** STS or Kyuubi instances for availability. Each STS is a separate Spark application, so sessions are not shared between them: use sticky sessions. Kyuubi has built-in high availability through ZooKeeper or etcd service discovery (`kyuubi.ha.addresses`).
  - **Databricks.** The workspace front end is the proxy. For private access use AWS PrivateLink, Azure Private Link or Google Private Service Connect for the front-end connection (Section I). Label: Managed-service only.
- **Config / Command.** HAProxy or LB config is outside Spark. For Databricks private connectivity see the workspace networking docs.

#### 4. Connection multiplexing

- **Supported?** Yes, and it is the normal mode.
- **How.** Many client sessions share one set of executors.
  - **OSS Spark.** In STS and Spark Connect, queries from different sessions run as separate Spark *jobs* in one application. By default jobs run first-in-first-out (`spark.scheduler.mode=FIFO`): one big query can block small ones. Set `spark.scheduler.mode=FAIR` and define pools so that short BI queries get cores while a large query runs.
  - **Databricks SQL warehouse.** Each cluster runs several queries at once (the docs use about **10 concurrent queries per cluster** as the rule of thumb). Extra queries wait in a queue of up to **1,000** queries. The warehouse adds clusters (up to `max_num_clusters`) when the queue grows.
- **Config** (`$SPARK_HOME/conf/fairscheduler.xml`, OSS Spark):

```xml
<?xml version="1.0"?>
<allocations>
  <pool name="bi">
    <schedulingMode>FAIR</schedulingMode>
    <weight>2</weight>
    <minShare>8</minShare>   <!-- cores reserved first for this pool -->
  </pool>
  <pool name="etl">
    <schedulingMode>FIFO</schedulingMode>
    <weight>1</weight>
    <minShare>0</minShare>
  </pool>
</allocations>
```

- **Command.** `spark.scheduler.mode=FAIR` and `spark.scheduler.allocation.file=<path>/fairscheduler.xml` at app launch, then per session in STS: `SET spark.sql.thriftserver.scheduler.pool=bi;` In PySpark: `spark.sparkContext.setLocalProperty("spark.scheduler.pool", "bi")` (classic Spark, not Spark Connect).

#### 5. Idle connection management and timeouts

- **Supported?** Yes, at three levels: client session, server process, and compute.
- **How.**
  - **OSS Spark — STS.** HiveServer2 session settings such as `hive.server2.idle.session.timeout` and `hive.server2.session.check.interval` close idle sessions (⚠️ VERIFY that STS honours them in your version). The executors stay up while the STS process runs; use dynamic allocation with `minExecutors=0` so idle STS holds no executors.
  - **OSS Spark — Spark Connect.** The server expires sessions that are idle for a configured time (`spark.connect.session.manager.defaultSessionTimeout`, ⚠️ VERIFY key and default).
  - **Databricks — warehouse.** An idle warehouse stops after `auto_stop_mins` (Section C.9). Open client connections do **not** count as activity, but **queries do**. A connection pool that sends a test query (for example `SELECT 1`) every few minutes can keep a warehouse running forever. Whether a driver's `Connection.isValid()` sends a query depends on the driver (⚠️ VERIFY for your driver version).
  - **Databricks — cluster.** An all-purpose cluster terminates after `autotermination_minutes`. Inactivity means no Spark jobs, no Structured Streaming and no JDBC calls.
- **Config.** `auto_stop_mins`, `autotermination_minutes`, statement timeout `STATEMENT_TIMEOUT` (seconds), pool `idleTimeout` and `keepaliveTime` on the client.
- **Command.**

```sql
-- Databricks SQL: stop a single runaway session's queries after 1 hour
SET STATEMENT_TIMEOUT = 3600;
```

```bash
# Databricks CLI: set warehouse auto-stop to 10 minutes
databricks warehouses edit <warehouse_id> --auto-stop-mins 10
```

> ⚠️ Danger: A BI tool or connection pool with a keep-alive query every few minutes defeats auto-stop. A Medium warehouse that never stops runs 720 hours a month instead of the 100–200 hours of real use. Turn off keep-alive queries, or set the pool's `minimumIdle` to `0` with an `idleTimeout` shorter than `auto_stop_mins`.

#### 6. Connection reuse (driver-level pool settings)

- **Supported?** Yes, in the client drivers. Reusing a connection saves a TLS handshake, an authentication round trip (an OAuth token exchange can take hundreds of milliseconds) and session setup.
- **How and config per driver** (all target a Databricks SQL warehouse; the same JDBC settings work against STS with the Hive JDBC driver and URL `jdbc:hive2://...`):

| Client | Driver / package | Pool | Suggested settings | Notes |
|---|---|---|---|---|
| Java (HikariCP) | Databricks JDBC driver (`com.databricks:databricks-jdbc`, open source) or the older Simba-based driver | HikariCP | `maximumPoolSize` = expected concurrent queries from this app (often `5`–`10`), `minimumIdle=0`, `idleTimeout=300000` ms, `maxLifetime=1800000` ms, no `connectionTestQuery` | URL form `jdbc:databricks://<server_hostname>:443/default;transportMode=http;ssl=1;httpPath=<http_path>;AuthMech=11;Auth_Flow=1` (OAuth M2M) or `AuthMech=3;UID=token;PWD=<token>` (personal access token). Older drivers use the `jdbc:spark://` prefix. |
| Python | `databricks-sql-connector` | None built in | Create one connection per worker thread or process and reuse it; close it when done | DB-API 2.0. For pooling use SQLAlchemy with the `databricks-sqlalchemy` dialect (⚠️ VERIFY pool behaviour and package split in your version). |
| Node.js | `@databricks/sql` | None built in | One `DBSQLClient`, open sessions as needed, close them | — |
| Go | `github.com/databricks/databricks-sql-go` | Go `database/sql` pool | `db.SetMaxOpenConns(10)`, `db.SetMaxIdleConns(0)`, `db.SetConnMaxIdleTime(5*time.Minute)` | — |
| .NET / BI tools | Databricks ODBC driver (formerly Simba Spark ODBC) | ODBC driver manager | Let the tool pool; disable "keep alive" queries | Power BI, Tableau and others ship native Databricks connectors |

- **Command** (Python, reuse one connection for many statements):

```python
# pip install databricks-sql-connector
import os
from databricks import sql

with sql.connect(
    server_hostname=os.environ["DATABRICKS_SERVER_HOSTNAME"],   # <workspace>.cloud.databricks.com
    http_path=os.environ["DATABRICKS_HTTP_PATH"],               # /sql/1.0/warehouses/<warehouse_id>
    access_token=os.environ["DATABRICKS_TOKEN"],                # or use OAuth: auth_type="databricks-oauth"
) as conn:
    with conn.cursor() as cur:
        for day in ["2026-12-01", "2026-12-02"]:
            cur.execute(
                "SELECT count(*) FROM <catalog>.<schema>.<table> WHERE event_date = :d",
                {"d": day},              # named parameter markers, not string formatting
            )
            print(day, cur.fetchone()[0])
```

#### 7. Connection limits

- **Supported?** Yes, but the limits are on concurrency and compute, not on sockets.
- **How.**
  - **OSS Spark — STS.** Limited by Thrift worker threads (`hive.server2.thrift.max.worker.threads`) and, in practice, by driver memory: every session and every result set lives in the one driver JVM. Real query concurrency is limited by executor cores.
  - **OSS Spark — Kyuubi.** Per-user limits such as `kyuubi.server.limit.connections.per.user` (⚠️ VERIFY key in your Kyuubi version).
  - **Databricks — warehouse.** About 10 concurrent queries per cluster (rule of thumb, not a hard limit), `max_num_clusters` clusters, and a queue of up to 1,000 queries. Beyond that, new queries are rejected.
  - **Databricks — workspace.** REST API rate limits apply to the Statement Execution API and other APIs. Cluster and warehouse counts are limited by account quotas and cloud VM quotas.
  - **Per user or group.** There is no per-user connection limit on a warehouse. Isolate groups by giving them **separate warehouses** with `CAN_USE` permission, and cap cluster creation with **cluster policies** (Section H.4).
- **Config.** `max_num_clusters`, cluster policies, warehouse permissions.
- **Command.**

```bash
# Give a group permission to use one warehouse only
databricks permissions update warehouses <warehouse_id> --json '{
  "access_control_list": [{"group_name": "<bi_group>", "permission_level": "CAN_USE"}]
}'
```

#### 8. Connection monitoring

- **Supported?** Yes.
- **How and command.**

**OSS Spark**

- Spark UI of the STS application → **JDBC/ODBC Server** tab: open sessions, start time, user, and each statement with its state and duration.
- Spark UI **Jobs** and **SQL / DataFrame** tabs: what each session is running now.
- REST API of the running application (driver port `4040` by default):

```bash
curl -s http://<driver_host>:4040/api/v1/applications
curl -s "http://<driver_host>:4040/api/v1/applications/<app_id>/sql?details=false" | head
```

**Databricks**

- Warehouse **Monitoring** tab: running and queued queries, cluster count over time.
- `system.query.history` (Unity Catalog system table) for who ran what, where, and how long each query waited:

```sql
-- Queries in the last hour that waited for capacity (queueing) on any warehouse
SELECT compute.warehouse_id,
       executed_by,
       count(*)                                         AS queries,
       round(avg(waiting_at_capacity_duration_ms)/1000, 1) AS avg_queue_s,
       round(max(waiting_at_capacity_duration_ms)/1000, 1) AS max_queue_s,
       round(avg(waiting_for_compute_duration_ms)/1000, 1) AS avg_startup_wait_s
FROM system.query.history
WHERE start_time >= current_timestamp() - INTERVAL 1 HOUR
GROUP BY ALL
ORDER BY max_queue_s DESC;

-- Which client applications connect, and how much they run
SELECT client_application, count(*) AS queries,
       round(sum(total_duration_ms)/3600000, 2) AS total_hours
FROM system.query.history
WHERE start_time >= current_date() - INTERVAL 7 DAYS
GROUP BY ALL
ORDER BY total_hours DESC;
```

```bash
# Databricks CLI: list warehouses with their state and number of running clusters
databricks warehouses list --output json | jq '.[] | {id, name, state, num_clusters, auto_stop_mins}'
```

### D.2 The metastore database connection pool

Spark needs a **metastore** to map table names to files.

**OSS Spark.** With `enableHiveSupport()`, Spark talks to a **Hive Metastore** (HMS). HMS stores its data in a relational database (MySQL, PostgreSQL, Oracle, SQL Server or embedded Derby). There are two layouts:

- **Remote HMS** (recommended for more than one user). Spark connects to a Thrift metastore service (`spark.hadoop.hive.metastore.uris=thrift://<hms_host>:9083`). The connection pool to the backing database lives inside the HMS service. Tune it there: `datanucleus.connectionPoolingType` (HikariCP in Hive 3+) and `datanucleus.connectionPool.maxPoolSize` (⚠️ VERIFY keys and defaults for your Hive version). See the [Hive guide](../hive/README.md).
- **Local (embedded) HMS client.** Every Spark driver opens its own pool of JDBC connections straight to the metastore database (`spark.hadoop.javax.jdo.option.ConnectionURL`). With many drivers this exhausts the database's `max_connections`. Avoid it beyond a handful of applications.

Spark 4.0 dropped support for Hive metastore versions below 2.0.0. The built-in client is Hive 2.3.x (⚠️ VERIFY exact patch per Spark release); use `spark.sql.hive.metastore.version` and `spark.sql.hive.metastore.jars` for other versions.

**Databricks.** With **Unity Catalog** there is no metastore database for you to size: the metastore is a managed service. The legacy per-workspace Hive metastore is also managed. An **external** Hive metastore is still possible (set `spark.hadoop.javax.jdo.option.ConnectionURL` and friends in the cluster's Spark config). Then every cluster opens its own pool to your database. Databricks documents `spark.databricks.hive.metastore.client.pool.size` to size the client pool (⚠️ VERIFY). Migrate to Unity Catalog to remove this bottleneck.

### D.3 Sizing rule of thumb (with reasoning)

**Databricks SQL warehouse**

- `max_num_clusters` ≈ **peak concurrent queries ÷ 10**, rounded up. Reason: one cluster runs about 10 queries at once before queueing starts. More clusters do not make a single query faster.
- `cluster_size`: start at **Small** and size up only when single queries spill to disk or are too slow alone. Reason: size buys speed per query; cluster count buys concurrency. Each size step roughly doubles the DBU rate.
- `min_num_clusters` = `1`. Raise it only if the queue at the start of the business day is a real problem.
- Watch `waiting_at_capacity_duration_ms` in `system.query.history`. If the 95th percentile is often above a few seconds, add clusters. If the warehouse never scales above 1 cluster, lower `max_num_clusters` (it costs nothing idle, but a lower cap limits a burst of runaway queries).

**Client pools (any driver)**

- Pool size per application ≈ **the number of queries that application really runs at the same time**, usually `5`–`10`. Reason: extra connections do not add capacity; they only add more queries to the warehouse queue and hide the real bottleneck.
- `minimumIdle = 0` and no keep-alive query, so the pool does not keep a warehouse awake.

**OSS Spark Thrift Server / Spark Connect**

- **Total executor cores ≥ (concurrent queries) × (cores one query uses well)**. A medium BI query with 50–200 tasks uses 8–16 cores well. So 10 concurrent BI queries need roughly 80–160 cores.
- Use `spark.scheduler.mode=FAIR` with a `bi` pool, dynamic allocation with `minExecutors=0`, and one STS per tenant group (or Kyuubi with `share.level=USER`). Reason: one STS driver is a single point of failure and a single JVM heap for all result sets.
- Driver memory for STS: start at `8g`–`16g` and keep `spark.driver.maxResultSize` set (default `1g`). Reason: all sessions' result sets pass through this one driver.

**Official docs:** [Spark Thrift JDBC/ODBC server](https://spark.apache.org/docs/latest/sql-distributed-sql-engine.html) · [Spark Connect overview](https://spark.apache.org/docs/latest/spark-connect-overview.html) · [Spark job scheduling (FAIR pools)](https://spark.apache.org/docs/latest/job-scheduling.html) · [Databricks SQL warehouse sizing, scaling and queuing](https://docs.databricks.com/aws/en/compute/sql-warehouse/warehouse-behavior) · [Databricks JDBC driver](https://docs.databricks.com/aws/en/integrations/jdbc-oss/) · [Databricks SQL Connector for Python](https://docs.databricks.com/aws/en/dev-tools/python-sql-connector) · [Query history system table](https://docs.databricks.com/aws/en/admin/system-tables/query-history) · [Apache Kyuubi configuration](https://kyuubi.readthedocs.io/en/master/configuration/settings.html)

---

## E. Caching & Resource Optimization

Spark SQL has several caches. They live in different places and are invalidated in different ways. The command file shows the basic `CACHE TABLE` syntax; this section compares the mechanisms and says when each one pays off.

### E.1 Cache mechanisms at a glance

| Mechanism | Product | Where data lives | Label | Invalidation | Best for |
|---|---|---|---|---|---|
| Spark cache (`CACHE TABLE`, `df.cache()`, `persist()`) | OSS Spark and Databricks classic compute | Executor memory and/or local disk, as decoded columnar batches | Native | Manual (`UNCACHE`, `CLEAR CACHE`), or executor loss | Reusing one DataFrame many times in **one** application |
| Databricks **disk cache** (formerly "Delta cache" / "IO cache") | Databricks | Local NVMe SSD of each worker, as copies of remote Parquet/Delta files | Managed-service only | Automatic: a changed file has a new name, so stale copies are never read | Repeated reads of the same Delta/Parquet files on a cluster or warehouse |
| Databricks SQL **query result cache** | Databricks SQL warehouses | Warehouse (local) and a remote result store (serverless / pro) | Managed-service only | Automatic when an underlying Delta table changes; entries expire (⚠️ VERIFY retention, documented as about 24 hours) | Dashboards that run the same query again and again |
| **Materialized views** | Databricks SQL (Unity Catalog); OSS Spark 4.1+ Declarative Pipelines (⚠️ VERIFY) | Delta table storage | Managed-service only on Databricks | Refresh on schedule or on demand (`REFRESH MATERIALIZED VIEW`) | Expensive aggregates read by many users |
| Broadcast variables / broadcast joins | OSS Spark and Databricks | Every executor's memory, for one query | Native | Ends with the query | Small dimension tables in joins (Section F) |
| OS page cache | Any | Node RAM, managed by the Linux kernel | Native (OS) | Kernel | Shuffle files and local reads; nothing to configure |
| Alluxio | OSS Spark | A separate distributed cache tier in front of object storage | External tool (OSS; commercial edition exists) | Alluxio metadata sync settings | Self-managed clusters that re-read the same remote data across many applications |

**Plan cache.** Spark has no shared, tunable query plan cache like a relational database. Each query is parsed, analysed and optimised by the driver each time. On Databricks SQL warehouses, **parameterized queries** (named markers `:name` or positional `?`) let the service and drivers reuse statements safely and avoid SQL injection. Do not try to tune a plan cache.

### E.2 Spark cache (CACHE TABLE / persist)

- **How it works.** The first action that reads the cached data stores the result as compressed in-memory columnar batches on the executors (`MEMORY_AND_DISK` by default for `CACHE TABLE` and `Dataset.cache()`). Later reads in the **same application** read from the cache. `CACHE TABLE` is eager by default; `CACHE LAZY TABLE` waits for the first read.
- **Native / external.** Native.
- **Config.**

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `spark.sql.inMemoryColumnarStorage.compressed` | Compress cached columns | boolean | `true` (all 3.x/4.x) | `true` | session | Memory vs CPU | Almost never | `false` uses more memory, saves a little CPU |
| `spark.sql.inMemoryColumnarStorage.batchSize` | Rows per columnar batch | rows | `10000` | `10000` | session | Memory, compression ratio | Very wide rows causing OOM while caching | Larger batches compress better but need more memory |
| `spark.memory.fraction` | Share of heap (minus 300 MB) for execution + storage | fraction | `0.6` | `0.6` | app launch | Cache size vs user memory | Rarely | Higher = more cache, less room for UDF objects |
| `spark.memory.storageFraction` | Part of the above protected from eviction for cached blocks | fraction | `0.5` | `0.5` | app launch | Cache vs shuffle/join memory | Heavy caching with little shuffle | Higher protects cache but can cause spill in joins |

- **Enable / disable.**

```sql
CACHE TABLE <schema>.<table>;                       -- eager
CACHE LAZY TABLE hot_orders AS
  SELECT * FROM <schema>.orders WHERE order_date >= current_date() - INTERVAL 7 DAYS;
UNCACHE TABLE IF EXISTS hot_orders;
CLEAR CACHE;                                        -- drop everything cached in this app
```

```python
from pyspark import StorageLevel
df = spark.table("<schema>.<table>").persist(StorageLevel.MEMORY_AND_DISK)
df.count()        # materialise
df.unpersist()
```

- **Invalidation.** Spark does **not** see changes made by other applications. After an external write, run `REFRESH TABLE <table>` or `UNCACHE` and cache again. Writes made through the same session to the cached table invalidate it.
- **TTL.** None. Cached data stays until unpersisted, evicted (LRU), or the application ends.
- **Memory cost.** Roughly the compressed in-memory size shown in the Spark UI **Storage** tab. It is often 2–5x the Parquet size on disk, because Parquet compresses better.
- **Hit ratio.** There is no hit-ratio metric. Use the **Storage** tab ("Fraction Cached", "Size in Memory", "Size on Disk") and check the plan for `InMemoryTableScan`. REST: `GET /api/v1/applications/<app_id>/storage/rdd`.
- **Use when.** An iterative job (ML feature loop, several aggregations of one filtered DataFrame) reads the same data three or more times in one application.
- **Do not use when.** Data is read once; the table is large compared with cluster memory; on Databricks **SQL warehouses** (not supported there; the disk cache and result cache do this job); or on serverless compute where `CACHE TABLE` is not supported (⚠️ VERIFY current status).

### E.3 Databricks disk cache

- **How it works.** When a worker reads a remote Parquet or Delta file, it saves a copy in a fast internal format on its local SSD. The next read of the same file from that worker reads the SSD copy. Files in Delta are immutable, so a cached copy is never stale.
- **Native / external.** Managed-service only. On by default on SQL warehouses and on worker types with local NVMe SSD (for example AWS `i3`, `i4i`, `r6id`, `m6gd`; Azure `Lsv2`/`Lsv3`, `Eadsv5`). Some other types need it enabled.
- **Config** (Spark config on the cluster; exact keys are listed in Section C.8):
  - `spark.databricks.io.cache.enabled` (`true` / `false`, session scope).
  - `spark.databricks.io.cache.maxDiskUsage`, `spark.databricks.io.cache.maxMetaDataCache`, `spark.databricks.io.cache.compression.enabled` (cluster restart).
  - Default size: up to half of the local SSD.
- **Enable / disable / pre-warm.**

```sql
SET spark.databricks.io.cache.enabled = true;
-- Pre-warm the cache with the columns and rows a dashboard needs (Databricks only)
CACHE SELECT customer_id, order_total, order_date
FROM <catalog>.<schema>.orders
WHERE order_date >= current_date() - INTERVAL 30 DAYS;
```

- **Invalidation.** Automatic (new files have new names). Least-recently-used entries are evicted when the cache is full.
- **TTL.** None. The cache is lost when the cluster or warehouse stops.
- **Memory cost.** SSD space, not RAM, plus a small metadata cache in RAM.
- **Hit ratio.** Spark UI → **Storage** tab shows "Disk cache" totals per worker. The SQL warehouse **query profile** shows "Bytes read from cache" as a percentage. In `system.query.history`, compare `read_io_cache_percent` with `read_remote_bytes` (⚠️ VERIFY column names in your workspace).
- **Use when.** Dashboards, ad-hoc SQL and repeated reads of the same tables on a long-lived cluster or warehouse.
- **Do not use when.** Jobs read each file once (ETL from raw), or worker types have no local SSD (the cache would compete with shuffle space).

### E.4 Databricks SQL query result cache

- **How it works.** A SQL warehouse stores the result of a query. An identical query (same text, same user context, no changed underlying data, no non-deterministic functions such as `now()` or `rand()`) returns the stored result without running.
- **Native / external.** Managed-service only. On by default.
- **Config / disable for testing.** `SET use_cached_result = false;` in a session (Section C.9; ⚠️ VERIFY exact parameter name). Use it when benchmarking, or every second test run will look instant.
- **Invalidation.** Automatic when the Delta table version changes.
- **TTL.** ⚠️ VERIFY (documented as about 24 hours, and the local cache is cleared when the warehouse restarts).
- **Memory cost.** Managed by Databricks; no setting.
- **Hit ratio.** `system.query.history` has a `from_result_cache` flag (⚠️ VERIFY column name). Count it per warehouse:

```sql
SELECT compute.warehouse_id,
       count_if(from_result_cache) / count(*) AS result_cache_hit_ratio
FROM system.query.history
WHERE start_time >= current_date() - INTERVAL 7 DAYS
  AND statement_type = 'SELECT'
GROUP BY ALL;
```

- **Use when.** Always (it is free). Make dashboards use deterministic SQL and stable date filters (`current_date()`, not `now()`) so results can be reused.

### E.5 Resource optimization beyond caches

- **Right file sizes** (Section F.6) mean fewer tasks and fewer remote requests; this is often worth more than any cache.
- **Column pruning.** Select only needed columns. Parquet and Delta read only those columns.
- **Photon** (Databricks) runs SQL and DataFrame operators in a native vectorised engine. It does not replace caching, but it makes scans and joins cheaper per row (Section H.7 covers its cost).
- **Off-heap memory** (`spark.memory.offHeap.enabled`, `spark.memory.offHeap.size`, app launch). Useful when GC pauses are a problem with large caches. It must be counted in the container size, together with `spark.executor.memoryOverhead`.

**Official docs:** [Spark SQL performance tuning (caching)](https://spark.apache.org/docs/latest/sql-performance-tuning.html#caching-data) · [Spark RDD persistence](https://spark.apache.org/docs/latest/rdd-programming-guide.html#rdd-persistence) · [Databricks disk cache](https://docs.databricks.com/aws/en/optimizations/disk-cache) · [Databricks SQL query caching](https://docs.databricks.com/aws/en/sql/user/queries/query-caching) · [Materialized views](https://docs.databricks.com/aws/en/views/materialized)

---

## F. Performance Tuning

The command file's §7 already shows `EXPLAIN`, `CACHE TABLE`, `SET spark.sql.shuffle.partitions`, broadcast hints and join hints. This section explains **how to decide** what to change.

### F.1 How a Spark SQL query runs (just enough to tune it)

1. The **driver** parses the SQL, resolves names in the catalog, and builds a logical plan.
2. The **Catalyst optimizer** rewrites it: pushes filters and column selections down to the scan, removes unused columns, reorders some joins (with CBO), and picks join strategies.
3. The **physical plan** is split into **stages** at every **exchange** (shuffle). A stage has one **task** per partition.
4. **Adaptive Query Execution (AQE)** re-plans between stages using real sizes. It can merge small shuffle partitions, split skewed ones, and switch a sort-merge join to a broadcast join.
5. On Databricks with Photon, supported operators run in Photon; the rest run in the JVM engine.

Most slow queries come from one of five things: **reading too much data, shuffling too much data, skew, spill to disk, or too many small files.**

### F.2 "Indexes" in Spark SQL and Delta

Spark has no B-tree indexes. These are the equivalents and when each fits:

| Technique | Product | Label | How it helps | Use when | Avoid when |
|---|---|---|---|---|---|
| **Partitioning** (`PARTITIONED BY`) | OSS and Databricks | Native | Skips whole directories (partition pruning) | Low-cardinality column always in filters (date), and each partition ≥ 1 GB | High-cardinality columns; tables < 1 TB on Databricks (use liquid clustering) |
| **File statistics / data skipping** | Delta (OSS and Databricks), Parquet row groups | Native | Min/max per file (Delta: first 32 columns by default) let Spark skip files | Always on; put filter columns among the first 32, or list them in `delta.dataSkippingStatsColumns` | Long string columns as stats columns (expensive stats) |
| **Z-ORDER** (`OPTIMIZE ... ZORDER BY`) | Delta OSS and Databricks | Native | Co-locates similar values so min/max ranges are tight | Existing partitioned tables, 1–4 filter columns | New tables on Databricks (use liquid clustering); it is not incremental |
| **Liquid clustering** (`CLUSTER BY`) | Delta 3.1+ OSS, Databricks (GA on DBR 15.4 LTS+) | Native | Incremental clustering on up to 4 keys; keys can change later | New tables, changing query patterns, skewed partitions | Readers on old Delta versions that do not support it |
| **Automatic liquid clustering** (`CLUSTER BY AUTO`) | Databricks, UC managed tables | Managed-service only | Databricks picks keys from query history | Teams that do not want to choose keys (⚠️ VERIFY GA status and DBR minimum) | Tables you need predictable layout for |
| **Bloom filter index** | Databricks | Managed-service only | Per-file bloom filter for equality on high-cardinality columns | Rarely now | ⚠️ VERIFY: Databricks docs recommend predictive I/O and liquid clustering instead |
| **Bucketing** (`CLUSTERED BY ... INTO n BUCKETS`) | OSS Spark (Hive/datasource tables) | Native | Avoids shuffle for joins on the bucket key | Stable, very large join keys in OSS Spark | Delta tables (not supported); changing bucket counts |
| **Predictive I/O** | Databricks, Photon | Managed-service only | Faster selective reads without user indexes | Automatic on SQL warehouses and Photon compute | — |

### F.3 Reading an execution plan (annotated)

Example query on a fact table `sales` (Delta, liquid clustered by `sale_date`) and a small dimension `store`:

```sql
EXPLAIN FORMATTED
SELECT s.region, sum(f.amount) AS revenue
FROM sales f JOIN store s ON f.store_id = s.store_id
WHERE f.sale_date >= DATE'2026-12-01'
GROUP BY s.region;
```

Shortened output (Spark 4.x, AQE on), with notes:

```text
== Physical Plan ==
AdaptiveSparkPlan (16)                              <- AQE may still change this plan at run time
+- == Final Plan ==                                 <- shown after execution (EXPLAIN only shows "Initial Plan")
   * HashAggregate (12)                             <- final aggregate (after shuffle)
   +- AQEShuffleRead (11)                           <- AQE coalesced 200 shuffle partitions to fewer
      +- ShuffleQueryStage (10)
         +- Exchange hashpartitioning(region, 200)  <- SHUFFLE: cost grows with rows x row size
            +- * HashAggregate (8)                  <- partial aggregate BEFORE the shuffle (good)
               +- * Project (7)
                  +- * BroadcastHashJoin (6)        <- small side broadcast: no shuffle of 'sales' (good)
                     :- * Filter (2)
                     :  +- * ColumnarToRow (1)
                     :     +- Scan parquet sales    <- check PushedFilters and file counts below
                     +- BroadcastQueryStage (5)
                        +- BroadcastExchange (4)
                           +- Scan parquet store

(1) Scan parquet sales
Output: [store_id, amount, sale_date]               <- only 3 columns read (column pruning works)
PushedFilters: [IsNotNull(sale_date),
  GreaterThanOrEqual(sale_date,2026-12-01)]         <- filter pushed to the file reader (good)
```

What to look for:

- `Exchange` = a shuffle. Count them. Each one writes and reads data across the network.
- `SortMergeJoin` where one side is small → the broadcast did not happen. Check statistics and `spark.sql.autoBroadcastJoinThreshold`.
- `PushedFilters: []` while the query has a `WHERE` → the filter is on an expression (for example `to_date(ts)`) that cannot be pushed. Filter on the raw column instead.
- `* ` before an operator = whole-stage code generation (good). In Databricks, `Photon...` operator names mean Photon runs it; a `ColumnarToRow` in the middle shows a fallback to the JVM engine.
- After running, the Spark UI **SQL / DataFrame** tab shows the same plan with real metrics: "number of files read", "size of files read", "spill size", and "number of output rows" per operator. On Databricks SQL, the **query profile** shows the same.

### F.4 Slow-query analysis workflow

1. **Find it.**
   - OSS Spark: Spark UI or History Server → **SQL / DataFrame** tab → sort by duration.
   - Databricks: `system.query.history` (query below) or the warehouse **Query history** page.
2. **Open the plan with metrics** (SQL tab or query profile). Find the stage or operator with the most time.
3. **Classify the problem** with this table:

| Signal in UI / profile | Problem | First fix |
|---|---|---|
| "files read" ≫ files expected; "size of files read" near table size | No data skipping | Filter on the clustering/partition columns; run `OPTIMIZE`; cluster by the filter column |
| One task in a stage takes 10x the median | Skew | Check AQE skew join is on; salt the key; filter null keys |
| "spill (disk)" > 0 in many tasks | Not enough memory per task | More shuffle partitions, larger workers, or fewer cores per executor |
| Thousands of tasks of a few MB | Small files or too many shuffle partitions | Compaction; let AQE coalesce |
| Long time before the first task | Driver planning, listing files, or waiting for compute | Fewer files; Delta instead of plain Parquet listing; check `waiting_for_compute_duration_ms` |
| GC time > 10% of task time | Heap pressure | Smaller executors, fewer cores per executor, avoid Python UDFs on huge rows |

```sql
-- Databricks: slowest successful statements in the last 24 hours, with bytes read and spill
SELECT statement_id, executed_by, compute.warehouse_id,
       round(total_duration_ms/1000, 1)   AS total_s,
       round(read_bytes/1e9, 2)           AS read_gb,
       round(spilled_local_bytes/1e9, 2)  AS spill_gb,       -- ⚠️ VERIFY column name
       read_files, pruned_files,                              -- ⚠️ VERIFY column names
       left(statement_text, 120)          AS sql_start
FROM system.query.history
WHERE start_time >= current_timestamp() - INTERVAL 24 HOURS
  AND execution_status = 'FINISHED'
ORDER BY total_duration_ms DESC
LIMIT 20;
```

### F.5 Parallelism, partitions and joins

- **Shuffle partitions.** With AQE on (default since 3.2.0), set `spark.sql.shuffle.partitions` high enough for the biggest stage and let AQE merge small partitions down to `spark.sql.adaptive.advisoryPartitionSizeInBytes` (64 MB). A rule of thumb: largest shuffle size ÷ 128–200 MB. On Databricks you can set `spark.sql.shuffle.partitions=auto` (auto-optimized shuffle; ⚠️ VERIFY availability per DBR).
- **Input partitions.** `spark.sql.files.maxPartitionBytes` (default 128 MB) sets the split size when reading files. Lower it for CPU-heavy work on few large files; raise it to reduce task overhead.
- **Cores per task.** One task per core. Total parallel tasks = executors × `spark.executor.cores` ÷ `spark.task.cpus`.
- **Join strategy.**
  - Broadcast hash join when one side is below the threshold (10 MB by default; AQE uses `spark.sql.adaptive.autoBroadcastJoinThreshold` at run time).
  - Shuffled hash join or sort-merge join otherwise. Spark 4.3 turns on converting sort-merge to shuffled hash join when AQE allows (see Section C.4).
  - Skew: AQE splits partitions larger than 5x the median **and** above 256 MB.
- **Statistics.** CBO (`spark.sql.cbo.enabled`) is `false` by default in OSS Spark. Join reordering needs it plus `spark.sql.cbo.joinReorder.enabled`. Run `ANALYZE TABLE ... COMPUTE STATISTICS FOR ALL COLUMNS` after large loads. On Databricks with predictive optimization, `ANALYZE` runs automatically on UC managed tables.

```sql
ANALYZE TABLE <schema>.<table> COMPUTE STATISTICS;                    -- size and row count
ANALYZE TABLE <schema>.<table> COMPUTE STATISTICS FOR ALL COLUMNS;    -- column stats for CBO
DESCRIBE EXTENDED <schema>.<table> <column>;                          -- check column stats
```

### F.6 Storage layout, compression and compaction

- **File size target.** 128 MB–1 GB per file for analytics tables. On Databricks, Delta auto-tunes file size by table size when `delta.targetFileSize` is not set (Section C.10).
- **Compression.** Parquet default codec is `snappy` (`spark.sql.parquet.compression.codec`). `zstd` usually gives 10–30% smaller files for a little more CPU on write; it is a good choice for cold or large tables. Test on your data.
- **Compaction.**
  - **OSS Delta:** run `OPTIMIZE` on a schedule (syntax in the command file). Enable optimized writes and auto compaction table properties if your Delta version supports them.
  - **Databricks:** predictive optimization runs `OPTIMIZE`, `VACUUM` and `ANALYZE` for UC managed tables (Premium). For other tables, schedule `OPTIMIZE` in a job cluster, not on a SQL warehouse used by BI.
- **VACUUM.** Deletes files no longer referenced by the Delta log and older than the retention period (default 7 days). It keeps storage cost down and is not a performance operation. See Section K for the schedule and the Danger callout in Section C.10.
- **Deletion vectors.** Make `DELETE`, `UPDATE` and `MERGE` mark rows as deleted instead of rewriting whole files. Writes get much faster; reads pay a small cost until `OPTIMIZE` or `REORG TABLE ... APPLY (PURGE)` rewrites the files.

### F.7 Batching and bulk load

| Method | Product | Use for | Notes |
|---|---|---|---|
| `COPY INTO` | Databricks (and Delta OSS has no equivalent) | Idempotent incremental loads from files | Syntax in the command file. Skips files already loaded. |
| **Auto Loader** (`cloudFiles`) | Databricks | Continuous or scheduled ingestion of many new files | Scales to millions of files with file notification mode |
| `INSERT INTO ... SELECT` / DataFrame `write.mode("append")` | OSS and Databricks | Batch loads from another table or source | Write fewer, larger batches; avoid one write per row |
| `MERGE INTO` | Delta OSS and Databricks | Upserts, CDC | Add a partition/clustering predicate in the `ON` clause to cut files scanned |
| JDBC writes to Spark | Any | **Avoid** for bulk | Many single-row `INSERT` calls through JDBC/ODBC are very slow; land files in cloud storage, then `COPY INTO` |

### F.8 Concurrency, locking and conflicts

Spark and Delta have **no row locks and no deadlocks** in the relational sense. Delta uses **optimistic concurrency control**: each writer reads a snapshot, writes new files, then tries to commit a new log version. If another writer committed a conflicting change first, the commit fails with an exception such as `ConcurrentAppendException`, `ConcurrentDeleteReadException` or `ConcurrentDeleteDeleteException`.

How to prevent conflicts:

- Make concurrent writers touch **different partitions or clusters**, and put that filter explicitly in the `MERGE`/`UPDATE`/`DELETE` condition.
- On Databricks, **row-level concurrency** (with deletion vectors, liquid clustering or no partitioning; DBR 14.2+) lets most concurrent row-level changes to the same files succeed (⚠️ VERIFY DBR minimum and conditions).
- Use the `WriteSerializable` isolation level (default) unless you need strict `Serializable`.
- Retry failed commits in the job (Databricks job task retries, or an application retry loop with back-off).
- Do not run `OPTIMIZE` on the same partitions that a streaming `MERGE` is writing, at the same time.

**Official docs:** [Spark SQL performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html) · [Spark tuning guide](https://spark.apache.org/docs/latest/tuning.html) · [Databricks query profile](https://docs.databricks.com/aws/en/sql/user/queries/query-profile) · [Liquid clustering](https://docs.databricks.com/aws/en/delta/clustering) · [Data skipping](https://docs.databricks.com/aws/en/delta/data-skipping) · [Delta isolation levels and write conflicts](https://docs.databricks.com/aws/en/optimizations/isolation-level) · [Delta Lake optimizations (OSS)](https://docs.delta.io/latest/optimizations-oss.html)

---

## G. Scalability & High Availability

Spark separates **storage** (object storage or HDFS, which is already replicated) from **compute** (clusters that can be thrown away). So "high availability" in Spark is mostly about: surviving node loss during a job, keeping long-running endpoints (Thrift Server, Connect, warehouses) up, and protecting the **data and metadata**.

Labels used below: **built-in**, **requires external infra**, **paid / managed only**.

### G.1 Scaling options

| Topic | OSS Apache Spark | Databricks | Label |
|---|---|---|---|
| **Vertical scaling** | Larger executors (`spark.executor.memory`, `spark.executor.cores`) or bigger nodes | Larger node types or a larger warehouse `cluster_size` | built-in |
| **Horizontal scaling** | More executors; dynamic allocation (Section C.5) on YARN, Kubernetes or standalone | Autoscaling clusters (`autoscale.min_workers` / `max_workers`); multi-cluster SQL warehouses | built-in (OSS); paid / managed only (Databricks) |
| **Read replicas** | Not a Spark concept. Run more applications or STS instances over the same storage | More warehouse clusters (`max_num_clusters`), or separate warehouses per team | requires external infra (OSS); paid / managed only |
| **Write scaling** | More tasks and executors write in parallel; Delta commits are serialised per table | Same, plus row-level concurrency | built-in |
| **Sharding** | Not needed for compute. Split very large tables by partition or clustering; split workloads across separate tables or catalogs | Same | built-in |
| **Replication of data** | Delegated to storage (S3, ADLS, GCS replicate within a region; HDFS keeps 3 copies) | Same; add Delta `DEEP CLONE` or Delta Sharing for cross-region copies | requires external infra |
| **Load balancing** | LB in front of several STS/Kyuubi instances (Section D) | Built into SQL warehouses | requires external infra (OSS); paid / managed only |

### G.2 Failure handling inside a job

| Mechanism | Setting | Default (version) | What it does | Label |
|---|---|---|---|---|
| Task retry | `spark.task.maxFailures` | `4` | A failed task is retried on another executor | built-in |
| Lost executor | Lineage recompute | always | Lost partitions are recomputed from their inputs | built-in |
| Shuffle file loss | External shuffle service (`spark.shuffle.service.enabled`) or shuffle tracking | `false` / shuffle tracking `true` since 3.4.0 | Keeps shuffle files available when an executor goes away | built-in |
| Slow tasks | `spark.speculation` | `false` (multiplier `3`, quantile `0.9` since 4.0) | Launches a copy of a straggler task | built-in |
| Graceful decommission | `spark.decommission.enabled` (+ `spark.storage.decommission.*`) | `false` | Migrates shuffle and cache blocks off a node before it leaves (spot reclaim, scale-down) | built-in |
| Spot loss on Databricks | Automatic | on | Replaces lost spot workers; decommission handling on supported clouds | paid / managed only |
| Job-level retry | Databricks job task `max_retries`; Airflow/your scheduler | 0 | Re-runs the whole task | paid / managed only (Databricks Jobs); requires external infra (others) |

### G.3 High availability of long-running services

**OSS Spark**

- **Driver is a single point of failure.** If the driver dies, the application ends. For batch jobs, rely on the scheduler to retry. For STS, run two or more instances behind a load balancer, or use Kyuubi HA.
- **Standalone master HA:** `spark.deploy.recoveryMode=ZOOKEEPER` with `spark.deploy.zookeeper.url=<zk1>:2181,<zk2>:2181`. Label: requires external infra (ZooKeeper).
- **YARN:** ResourceManager HA is configured in YARN, not Spark. `spark.yarn.maxAppAttempts` restarts the application master/driver in cluster mode.
- **Kubernetes:** the driver is a pod; restart policies come from the operator you use (Section L).
- **Streaming:** use checkpoints (`checkpointLocation`) on durable storage so a restarted query resumes.

**Databricks**

- Control plane HA is the vendor's responsibility.
- SQL warehouses replace failed clusters automatically; multi-cluster warehouses keep serving if one cluster fails.
- Job clusters are recreated per run; use task retries.
- Unity Catalog metastore is regional and managed.

### G.4 Backup, restore and point-in-time recovery

| Need | OSS Spark + Delta | Databricks | Label |
|---|---|---|---|
| Undo a bad write | `RESTORE TABLE ... TO VERSION AS OF <n>` (command file) | Same | built-in |
| Point-in-time read | Time travel `VERSION AS OF` / `TIMESTAMP AS OF`, limited by `delta.deletedFileRetentionDuration` (7 days) and `delta.logRetentionDuration` (30 days) | Same | built-in |
| Full independent copy | `CREATE TABLE <bkp> DEEP CLONE <src>` (re-run to copy incrementally) | Same; schedule as a job | built-in |
| Zero-copy snapshot for testing | `SHALLOW CLONE` (shares files; breaks if the source is vacuumed) | Same | built-in |
| Dropped managed table | Gone once files are deleted | `UNDROP TABLE` within the retention window for UC managed tables (⚠️ VERIFY window, documented as 7 days) | paid / managed only |
| Storage-level protection | S3 versioning, ADLS soft delete, GCS object versioning; cross-region replication | Same | requires external infra |
| Metadata (catalog) | Back up the Hive metastore database (see [Hive guide](../hive/README.md)) | UC is managed; export definitions with Terraform or the API for DR | requires external infra |

> ⚠️ Danger: Object-storage lifecycle rules that delete or move "old" files will corrupt Delta tables. Delta decides which files are still needed. Never point an expiry rule at a Delta table path. Use `VACUUM` instead.

### G.5 Disaster recovery and multi-region

- **OSS Spark.** Replicate the storage (bucket replication or `DEEP CLONE` jobs to a second region), back up the metastore database, keep infrastructure as code for the clusters. Compute is recreated on demand.
- **Databricks.** A workspace and its UC metastore are regional. A DR design uses a second workspace in another region, with:
  - data copied by `DEEP CLONE` jobs or storage replication (Delta logs must stay consistent: replicate whole table directories, and test that the copy opens);
  - code and jobs deployed from Git with Asset Bundles or Terraform to both workspaces;
  - permissions and catalog objects defined in Terraform;
  - Delta Sharing for read access across regions without copying (managed only).

### G.6 RPO / RTO: achievable ranges

These are typical achievable ranges for well-run setups, not guarantees. Test them.

| Scenario | Method | Typical RPO | Typical RTO |
|---|---|---|---|
| Bad `UPDATE`/`DELETE` by a user | Delta `RESTORE` / time travel | 0 (any committed version in retention) | Minutes |
| Executor or worker node loss | Task retry, lineage | 0 | Seconds to minutes (job slows down) |
| Driver / job cluster loss | Job retry from checkpoint | 0 for checkpointed streams; last completed batch for jobs | Minutes |
| SQL warehouse cluster failure | Automatic replacement | 0 | Minutes (queries retried by client) |
| Table dropped or files deleted | `UNDROP` (Databricks UC) or restore from `DEEP CLONE` / storage versioning | Since last clone or 0 with versioning | Minutes to hours |
| Region outage | Second region with clone or replication | Replication interval (minutes to hours) | Hours (redeploy jobs, repoint clients) |

**Official docs:** [Spark configuration (scheduling and execution)](https://spark.apache.org/docs/latest/configuration.html#scheduling) · [Spark standalone HA](https://spark.apache.org/docs/latest/spark-standalone.html#high-availability) · [Delta clone](https://docs.databricks.com/aws/en/delta/clone) · [Delta history and time travel](https://docs.databricks.com/aws/en/delta/history) · [Databricks disaster recovery](https://docs.databricks.com/aws/en/admin/disaster-recovery)

---

## H. Resource Utilization & Cost Optimization

This is the most important section for Databricks users. On Databricks you pay **two bills**: the **cloud provider** for VMs, disks, storage and network, and **Databricks** in **DBUs** (Databricks Units: a normalised unit of processing per hour, priced per SKU). On serverless products the VM cost is included in the DBU price. OSS Spark has only the cloud or hardware bill.

This guide does not quote DBU prices: they change and depend on cloud, region, tier and contract. Read them from `system.billing.list_prices` (H.9).

### H.1 Compute types and what they cost

| Compute | Product | Billed as | Use for | Notes |
|---|---|---|---|---|
| **All-purpose (interactive) cluster** | Databricks | All-purpose compute SKU (highest DBU rate for classic compute) + VMs | Notebooks, exploration | Easy to leave running. Always set auto-termination. |
| **Job cluster** | Databricks | Jobs compute SKU (much lower DBU rate than all-purpose) + VMs | Scheduled production jobs | Created per run, terminated at the end. Default choice for ETL. |
| **Serverless jobs / notebooks** | Databricks | Serverless SKU (VMs included) | Jobs and notebooks with fast start and no cluster tuning | No idle VM cost; less control over sizing. |
| **SQL warehouse: classic** | Databricks | SQL classic SKU + VMs | Basic BI | Fewer features than pro. |
| **SQL warehouse: pro** | Databricks | SQL pro SKU + VMs | BI with predictive I/O and more features | Slow start (minutes). |
| **SQL warehouse: serverless** | Databricks | SQL serverless SKU (VMs included) | BI, dashboards, ad-hoc SQL | Seconds to start; short auto-stop makes it cheap for bursty use. |
| **Lakeflow Declarative Pipelines** (formerly DLT) | Databricks | Pipelines SKUs by edition | Managed pipelines | — |
| **Instance pools** | Databricks | Idle VMs cost cloud fees, **no DBUs** | Faster cluster start | `min_idle_instances` keeps VMs paid for while idle. |
| **OSS Spark on YARN/Kubernetes** | OSS | Your VMs / nodes | Everything | Use dynamic allocation and cluster autoscaling. |

Rule: **production schedules belong on job compute or serverless, never on all-purpose clusters.** Running a nightly job on an all-purpose cluster pays the interactive DBU rate for batch work.

### H.2 Detecting over-provisioning

Treat these thresholds as **triggers to investigate**, not automatic actions.

| Signal | Where to see it | Investigate when |
|---|---|---|
| Low average CPU on workers | `system.compute.node_timeline` (Databricks), Spark UI Executors tab, cloud monitoring | Average CPU < 30% over a week of runs |
| Low memory use | Same | Peak memory < 50% and no spill |
| Autoscaling never reaches max | `system.compute.node_timeline` node counts; cluster event log | Max workers not reached in 30 days → lower max |
| Warehouse never uses more than one cluster | Warehouse Monitoring tab; `system.compute.warehouse_events` | `max_num_clusters` > 1 and never used |
| Warehouse running with no queries | `system.compute.warehouse_events` vs `system.query.history` | Running hours ≫ hours with queries |
| Task time ≪ executor time | Spark UI → Executors → "Task Time" vs uptime | Executors idle > 50% of their life |

```sql
-- Databricks: average and peak CPU / memory per cluster over 7 days
-- (column names ⚠️ VERIFY in your workspace: cpu_user_percent, cpu_system_percent, mem_used_percent)
SELECT cluster_id,
       count(DISTINCT instance_id)                                   AS nodes_seen,
       round(avg(cpu_user_percent + cpu_system_percent), 1)          AS avg_cpu_pct,
       round(percentile(cpu_user_percent + cpu_system_percent, 0.95), 1) AS p95_cpu_pct,
       round(avg(mem_used_percent), 1)                               AS avg_mem_pct,
       round(max(mem_used_percent), 1)                               AS max_mem_pct
FROM system.compute.node_timeline
WHERE start_time >= current_date() - INTERVAL 7 DAYS
GROUP BY cluster_id
HAVING avg_cpu_pct < 30
ORDER BY avg_cpu_pct;
```

### H.3 Detecting under-provisioning

| Signal | Where | Meaning |
|---|---|---|
| Spill to disk in many tasks | Spark UI stage metrics; query profile | Not enough memory per core |
| Executor lost / container killed for exceeding memory limits | Driver log, YARN/K8s events | Overhead too small (`spark.executor.memoryOverhead`) or skew |
| GC time > 10% of task time | Spark UI Executors tab | Heap too small or too many cores per executor |
| Queue time on warehouses | `waiting_at_capacity_duration_ms` in `system.query.history` | Too few clusters |
| Autoscaling stuck at max for long periods | Cluster event log | Max too low, or a skewed or badly written job |
| Pending tasks with idle cluster quota | Spark UI; cloud quota errors in event log | Cloud capacity or quota limits |

### H.4 Right-sizing steps and cluster policies

**Steps**

1. Pick the compute type first (H.1). This is usually the largest saving.
2. Measure a representative run: CPU, memory, spill, duration.
3. Change one thing at a time: node type family (memory- vs compute-optimised), then worker count or autoscale range, then executor layout.
4. Turn on Photon only where it reduces **total** cost (H.7).
5. Re-measure cost per run from `system.billing.usage` (H.9), not just duration.
6. Lock in the result with a **cluster policy** so new clusters follow it.

**Cluster policies** (Databricks, Premium tier or above) limit what users can create. A policy is a JSON document of rules per attribute: `fixed`, `range`, `allowlist`, `blocklist`, `regex`, `unlimited`, `forbidden`. The virtual attribute `dbus_per_hour` caps the DBU rate of a cluster. The special value `auto:latest-lts` selects the latest LTS runtime.

```json
{
  "spark_version":            { "type": "fixed",     "value": "auto:latest-lts" },
  "node_type_id":             { "type": "allowlist", "values": ["<node_type_small>", "<node_type_medium>"], "defaultValue": "<node_type_small>" },
  "autoscale.min_workers":    { "type": "fixed",     "value": 1, "hidden": true },
  "autoscale.max_workers":    { "type": "range",     "maxValue": 8, "defaultValue": 4 },
  "autotermination_minutes":  { "type": "range",     "minValue": 10, "maxValue": 60, "defaultValue": 30 },
  "dbus_per_hour":            { "type": "range",     "maxValue": 20 },
  "data_security_mode":       { "type": "allowlist", "values": ["USER_ISOLATION", "SINGLE_USER"] },
  "custom_tags.cost_center":  { "type": "regex",     "pattern": "^cc-[0-9]{4}$" },
  "custom_tags.team":         { "type": "unlimited", "isOptional": false },
  "aws_attributes.availability": { "type": "fixed",  "value": "SPOT_WITH_FALLBACK" },
  "aws_attributes.first_on_demand": { "type": "fixed", "value": 1 }
}
```

Notes: `aws_attributes.*` applies to AWS only (use `azure_attributes.*` or `gcp_attributes.*` elsewhere; ⚠️ VERIFY field names for your cloud). `data_security_mode` values may appear under newer names (Standard / Dedicated) in the UI; ⚠️ VERIFY the enum values accepted by your workspace.

Terraform (`databricks_cluster_policy`, Databricks Terraform provider):

```hcl
resource "databricks_cluster_policy" "team_etl" {
  name = "team-etl-small"
  definition = jsonencode({
    "spark_version"           = { type = "fixed", value = "auto:latest-lts" }
    "node_type_id"            = { type = "allowlist", values = ["<node_type_small>", "<node_type_medium>"], defaultValue = "<node_type_small>" }
    "autoscale.max_workers"   = { type = "range", maxValue = 8, defaultValue = 4 }
    "autotermination_minutes" = { type = "range", minValue = 10, maxValue = 60, defaultValue = 30 }
    "dbus_per_hour"           = { type = "range", maxValue = 20 }
    "custom_tags.cost_center" = { type = "regex", pattern = "^cc-[0-9]{4}$" }
  })
  max_clusters_per_user = 2
}

resource "databricks_permissions" "team_etl_policy_use" {
  cluster_policy_id = databricks_cluster_policy.team_etl.id
  access_control {
    group_name       = "<team_group>"
    permission_level = "CAN_USE"
  }
}
```

```bash
# Databricks CLI: create a policy from a file, then list policies
databricks cluster-policies create --json @team-etl-policy.json
databricks cluster-policies list
```

Also remove the **unrestricted cluster creation** entitlement from most users so that they must use a policy.

### H.5 Idle detection, auto-termination and auto-stop

| Product | Setting | Default | Recommended starting point |
|---|---|---|---|
| All-purpose cluster | `autotermination_minutes` (0 disables; 10–10000) | `120` in the UI | `30`–`60`; enforce with a policy |
| Job cluster | Ends with the run | — | — |
| SQL warehouse (pro/classic) | `auto_stop_mins` (min 10) | `45` | `15`–`30` |
| SQL warehouse (serverless) | `auto_stop_mins` (min 5 in UI; 1 via API) | `10` | `5`–`10` |
| Instance pool | `idle_instance_autotermination_minutes`, `min_idle_instances` | — | `min_idle_instances = 0` outside working hours |
| OSS Spark | `spark.dynamicAllocation.executorIdleTimeout` | `60s` | `60s`; also scale the node group down (cluster autoscaler) |

```sql
-- Databricks: all-purpose clusters with auto-termination off or above 60 minutes
SELECT cluster_id, cluster_name, owned_by, auto_termination_minutes, dbr_version
FROM system.compute.clusters
WHERE delete_time IS NULL
  AND cluster_source IN ('UI', 'API')
  AND (auto_termination_minutes IS NULL OR auto_termination_minutes = 0 OR auto_termination_minutes > 60)
QUALIFY row_number() OVER (PARTITION BY cluster_id ORDER BY change_time DESC) = 1;
```

### H.6 Autoscaling limits and spot capacity

- Set **both** min and max. A min of 1–2 workers keeps start-up cheap; the max is your cost ceiling.
- Optimized autoscaling (Premium) scales down faster: about 150 s of under-use on all-purpose clusters, 40 s on job clusters.
- Streaming jobs autoscale poorly with classic autoscaling; use Lakeflow Declarative Pipelines enhanced autoscaling or fixed sizes.
- **Spot / preemptible workers** cut VM cost substantially. Keep the **driver on-demand** (`first_on_demand = 1` on AWS) and use spot-with-fallback for workers. Avoid spot for long single-stage jobs that cannot tolerate losing work.

### H.7 Photon trade-offs

Photon (Databricks, **Native (paid edition / license)** in the sense that it is billed at a higher DBU multiplier on classic compute; included on SQL warehouses and serverless).

- **Cheaper overall when** the job is SQL/DataFrame heavy (scans, joins, aggregations, Delta writes, `MERGE`) and runs at least about 2x faster.
- **More expensive when** the job is dominated by Python UDFs, RDD code, ML training, or external calls that Photon cannot run. Then you pay the higher rate for no speed-up.
- **Test:** run the job with and without Photon (`runtime_engine = "PHOTON"` or `"STANDARD"`) and compare cost per run from `system.billing.usage` (filter `product_features.is_photon`).

### H.8 Workload isolation and query cost controls

- **Separate compute per workload:** one warehouse for BI dashboards, another for ad-hoc analysts, job compute for ETL. Each gets its own size, scaling limits and auto-stop, and its cost is visible separately.
- **Tags:** `custom_tags` on clusters, pools and warehouses flow into `system.billing.usage.custom_tags`. Enforce them with policies.
- **Query limits:**
  - `STATEMENT_TIMEOUT` on warehouses (workspace or session; range 0–172800 s).
  - Query watchdog on clusters (`spark.databricks.queryWatchdog.enabled`; ⚠️ VERIFY keys and defaults) stops queries that produce far more rows than they read.
  - OSS Spark: `spark.sql.broadcastTimeout`, `spark.driver.maxResultSize`, and scheduler pools; Kyuubi engine limits.
- **Budgets:** account-level budgets send alerts when spend passes a threshold. They do **not** stop compute (⚠️ VERIFY whether enforcement features exist in your account). **Budget policies** attach tags to serverless usage so it can be attributed.

### H.9 Cost reporting with system tables

`system.billing.usage` has one row per usage record: `sku_name`, `usage_quantity` (DBUs), `usage_date`, `usage_metadata` (cluster_id, job_id, warehouse_id, …), `identity_metadata.run_as`, `custom_tags`, `billing_origin_product` and `product_features`. `system.billing.list_prices` has list prices per SKU over time.

```sql
-- DBUs and list cost by product for the last 30 days
SELECT u.billing_origin_product,
       u.sku_name,
       round(sum(u.usage_quantity), 1)                             AS dbus,
       round(sum(u.usage_quantity * p.pricing.default), 2)         AS list_cost   -- currency of the price list
FROM system.billing.usage u
JOIN system.billing.list_prices p
  ON  u.sku_name = p.sku_name
  AND u.cloud    = p.cloud
  AND u.usage_start_time >= p.price_start_time
  AND (p.price_end_time IS NULL OR u.usage_start_time < p.price_end_time)
WHERE u.usage_date >= current_date() - INTERVAL 30 DAYS
GROUP BY ALL
ORDER BY list_cost DESC;
```

```sql
-- Top 20 jobs by DBUs in the last 30 days
SELECT usage_metadata.job_id,
       identity_metadata.run_as,
       round(sum(usage_quantity), 1) AS dbus,
       count(DISTINCT usage_metadata.job_run_id) AS runs
FROM system.billing.usage
WHERE usage_date >= current_date() - INTERVAL 30 DAYS
  AND usage_metadata.job_id IS NOT NULL
GROUP BY ALL
ORDER BY dbus DESC
LIMIT 20;
```

List prices are not your negotiated prices. For contracted rates, use your account's cost reports (`pricing.effective_list.default` exists in some accounts; ⚠️ VERIFY).

### H.10 Storage lifecycle and network egress

- **Retention.** `VACUUM` removes unreferenced files after 7 days (default). Tables with heavy `MERGE` or `UPDATE` can hold several times their live size in old files until vacuumed. Lower `delta.deletedFileRetentionDuration` only if you accept a shorter time-travel window.
- **Compression.** `zstd` for cold or large tables (F.6).
- **Storage tiers.** Move whole **archived tables** (not live Delta paths) to colder storage classes, or use Databricks archival support where available (⚠️ VERIFY).
- **Egress.**
  - Keep compute in the **same region** as the data.
  - On AWS, use an **S3 gateway endpoint** so S3 traffic does not pass through a NAT gateway (NAT data processing charges can be large for Spark).
  - Use Delta Sharing or replicas instead of repeated cross-region reads.
  - Avoid `collect()` of large results to clients outside the cloud.

### H.11 Waste Hunt (run monthly)

| # | Check | Command / query |
|---|---|---|
| 1 | All-purpose clusters without auto-termination | Query in H.5 |
| 2 | Scheduled jobs running on all-purpose clusters | `SELECT usage_metadata.job_id, sku_name, sum(usage_quantity) FROM system.billing.usage WHERE usage_metadata.job_id IS NOT NULL AND sku_name LIKE '%ALL_PURPOSE%' AND usage_date >= current_date() - 30 GROUP BY ALL ORDER BY 3 DESC;` |
| 3 | Warehouses with long auto-stop | `databricks warehouses list --output json \| jq '.[] \| select(.auto_stop_mins == 0 or .auto_stop_mins > 30) \| {name, auto_stop_mins}'` |
| 4 | Warehouses running with no queries (keep-alive pings) | Compare running hours from `system.compute.warehouse_events` with `SELECT compute.warehouse_id, count(*), count_if(statement_text ILIKE 'SELECT 1%') FROM system.query.history WHERE start_time >= current_date() - 7 GROUP BY ALL;` |
| 5 | Under-used clusters (CPU < 30%) | Query in H.2 |
| 6 | Instance pools holding idle VMs | `databricks instance-pools list --output json \| jq '.[] \| {instance_pool_name, min_idle_instances}'` |
| 7 | Clusters without cost tags | `SELECT usage_metadata.cluster_id, sum(usage_quantity) FROM system.billing.usage WHERE usage_date >= current_date() - 30 AND usage_metadata.cluster_id IS NOT NULL AND (custom_tags['cost_center'] IS NULL) GROUP BY ALL ORDER BY 2 DESC;` |
| 8 | Photon on jobs that do not benefit | `SELECT usage_metadata.job_id, sum(usage_quantity) FROM system.billing.usage WHERE product_features.is_photon AND usage_date >= current_date() - 30 GROUP BY ALL;` then A/B test the top ones (H.7) |
| 9 | Tables never vacuumed / large old-file overhead | `DESCRIBE HISTORY <table>` (look for `VACUUM END`); compare `DESCRIBE DETAIL <table>` size with bucket usage |
| 10 | Tables with many small files | `DESCRIBE DETAIL <table>` → `sizeInBytes / numFiles` < 32 MB |
| 11 | Unused tables still being refreshed | `system.access.table_lineage` reads per table in 90 days vs jobs that write them (⚠️ VERIFY table name) |
| 12 | Old DBR versions (miss performance fixes) | `SELECT dbr_version, count(DISTINCT cluster_id) FROM system.compute.clusters WHERE delete_time IS NULL GROUP BY ALL;` |
| 13 | Oversized warehouses | Warehouses with `cluster_size` Large or above whose 95th percentile query runtime is under 10 s (query history) |
| 14 | Long-running interactive clusters started by service principals | `system.compute.clusters` where `owned_by` is a service principal and `cluster_source = 'UI'` |
| 15 | NAT gateway data processing charges | Cloud cost explorer → NAT gateway bytes; add an S3 gateway endpoint (AWS) |

**OSS Spark equivalents.** Check the History Server for applications with low task time vs executor time; confirm dynamic allocation is on for shared clusters; check that STS and notebooks release executors (`minExecutors=0`); review the Kubernetes or YARN node autoscaler.

**Official docs:** [Databricks pricing concepts and DBUs](https://www.databricks.com/product/pricing) · [Billable usage system table](https://docs.databricks.com/aws/en/admin/system-tables/billing) · [Pricing system table](https://docs.databricks.com/aws/en/admin/system-tables/pricing) · [Compute policies](https://docs.databricks.com/aws/en/admin/clusters/policies) · [Policy definition reference](https://docs.databricks.com/aws/en/admin/clusters/policy-definition) · [Compute configuration best practices](https://docs.databricks.com/aws/en/compute/cluster-config-best-practices) · [Budgets](https://docs.databricks.com/aws/en/admin/account-settings/budgets) · [Terraform `databricks_cluster_policy`](https://registry.terraform.io/providers/databricks/databricks/latest/docs/resources/cluster_policy) · [Spark dynamic allocation](https://spark.apache.org/docs/latest/job-scheduling.html#dynamic-resource-allocation)

---

## I. Security & Access Management

Security works very differently in the two products. OSS Spark has only a few low-level switches. Everything else comes from the platform around it: Kerberos, YARN, Kubernetes, the metastore, Ranger and storage IAM. Databricks gives you identity, governance (Unity Catalog), secrets and audit as built-in services. The command file shows basic `GRANT`, `SHOW GRANTS` and a column mask. This section covers how to design and harden them.

### I.1 Authentication

**OSS Spark**

| Layer | Mechanism | Label | How |
|---|---|---|---|
| Between Spark processes (driver, executors, shuffle service) | Shared-secret authentication | Native | `spark.authenticate=true` (default `false`). On YARN the secret is generated for you. On Kubernetes and standalone, set `spark.authenticate.secret` or use a secret file. |
| Cluster / Hadoop services | Kerberos | Native (needs a KDC) | `spark-submit --principal <principal> --keytab <path>` (`spark.kerberos.principal`, `spark.kerberos.keytab`) |
| Spark Thrift Server (JDBC/ODBC) | Kerberos, LDAP, or custom (HiveServer2 settings) | Native | `hive.server2.authentication=KERBEROS` or `LDAP` in `hive-site.xml` |
| Spark Connect server | Limited built-in authentication | Native | Run it behind an authenticating proxy or on a private network. ⚠️ VERIFY the token options in your Spark version. |
| Gateway in front of Spark | Kerberos, LDAP, JDBC or custom (Kyuubi) | External tool (OSS) | `kyuubi.authentication=LDAP` (and related keys) |
| Spark UI / History Server | Servlet filters | Native | `spark.ui.filters=<filter_class>`. Spark has no built-in login page, so you write the filter or use a proxy. |

**Databricks**

| Mechanism | Use for | Label |
|---|---|---|
| SSO (SAML 2.0 / OIDC) with your identity provider | Human users | Managed-service only |
| SCIM provisioning (users and groups synced from Entra ID, Okta and others) | Keeping groups in one place | Managed-service only |
| OAuth U2M (user-to-machine) | CLI, IDEs, BI tools acting as a person | Managed-service only |
| OAuth M2M (machine-to-machine) with **service principals** | Jobs, CI/CD, applications | Managed-service only |
| Personal access tokens (PATs) | Legacy tools only | Managed-service only. Admins can turn PATs off or limit their lifetime. |

Rule: production jobs **run as a service principal**, not as a person. If a person leaves, their jobs keep working, and audit logs show a stable identity.

### I.2 Authorization and a least-privilege role design

**OSS Spark.** Spark SQL itself does **not** enforce table permissions. Without extra tools, anyone who can reach the files can read them. The options are:

- **Storage IAM.** S3 bucket policies, ADLS ACLs, HDFS permissions. This is coarse (file and folder level).
- **Apache Ranger + the Kyuubi Spark AuthZ plugin.** External tool (OSS). It adds table, column and row-level checks plus masking inside Spark SQL: `spark.sql.extensions=org.apache.kyuubi.plugin.spark.authz.ranger.RangerSparkExtension`.
- **Unity Catalog OSS** as the catalog, with credential vending. External tool (OSS). ⚠️ VERIFY the maturity of fine-grained access control in the current release.
- **Application ACLs** for the UI and job control: `spark.acls.enable=true`, `spark.ui.view.acls`, `spark.modify.acls`, `spark.admin.acls`. These control *who can view or kill the application*, not data access.

**Databricks (Unity Catalog).** Privileges are inherited downward: metastore → catalog → schema → table/view/volume/function. A user needs `USE CATALOG` **and** `USE SCHEMA` on the parents before `SELECT` works. The owner of an object has all privileges on it.

Least-privilege example for one domain. Grant to **groups and service principals**, never to individual users.

```sql
-- 1) Ownership: a group owns the catalog, not a person
ALTER CATALOG <catalog> OWNER TO `<platform_admins_group>`;

-- 2) Engineers who build the tables (write to one schema only)
GRANT USE CATALOG ON CATALOG <catalog> TO `<data_engineers_group>`;
GRANT USE SCHEMA, CREATE TABLE, MODIFY, SELECT ON SCHEMA <catalog>.<schema> TO `<data_engineers_group>`;

-- 3) The production job identity (service principal), same rights, nothing more
GRANT USE CATALOG ON CATALOG <catalog> TO `<etl_service_principal_app_id>`;
GRANT USE SCHEMA, MODIFY, SELECT ON SCHEMA <catalog>.<schema> TO `<etl_service_principal_app_id>`;

-- 4) Analysts read curated views only, not the raw tables
GRANT USE CATALOG ON CATALOG <catalog> TO `<analysts_group>`;
GRANT USE SCHEMA ON SCHEMA <catalog>.<curated_schema> TO `<analysts_group>`;
GRANT SELECT ON SCHEMA <catalog>.<curated_schema> TO `<analysts_group>`;   -- covers current and future tables in the schema

-- 5) Let people discover tables without reading data (BROWSE privilege)
GRANT BROWSE ON CATALOG <catalog> TO `account users`;

-- 6) Check the result
SHOW GRANTS `<analysts_group>` ON SCHEMA <catalog>.<curated_schema>;
```

Notes:

- `ALL PRIVILEGES` and `MANAGE` are almost never right for a role. Use them only for a platform admin group.
- Bind each catalog to the workspaces that may use it (workspace-catalog binding). This stops a dev workspace from reading production data.
- Limit compute as well as data. Grant `CAN_ATTACH_TO` / `CAN_RESTART` on clusters, `CAN_USE` on warehouses, and `CAN_USE` on cluster policies (Section H.4).
- Clusters in **standard** access mode (formerly "shared") and **dedicated** access mode (formerly "single user") enforce Unity Catalog. **No isolation shared** (legacy) clusters bypass it. Block them with a cluster policy.

### I.3 Row-level and column-level security

| Feature | OSS Spark | Databricks |
|---|---|---|
| Column masks | External tool (OSS): Ranger + Kyuubi AuthZ | Native (Unity Catalog). `ALTER TABLE ... ALTER COLUMN ... SET MASK <function>` (see the command file). |
| Row filters | External tool (OSS): Ranger + Kyuubi AuthZ | Native (Unity Catalog). `ALTER TABLE <table> SET ROW FILTER <function> ON (<column>)` |
| Dynamic views | Plain views (no identity functions) | `is_account_group_member('<group>')`, `current_user()` inside a view |
| Tag- or attribute-based policies (ABAC) | — | Managed-service only. ⚠️ VERIFY GA status and edition. |

Row-filter example (Databricks):

```sql
CREATE OR REPLACE FUNCTION <catalog>.<schema>.region_filter(region STRING)
RETURN is_account_group_member('<admins_group>') OR region = 'EU';

ALTER TABLE <catalog>.<schema>.<table> SET ROW FILTER <catalog>.<schema>.region_filter ON (region);
```

> ⚠️ Danger: row filters and masks are functions that run on **every row** read. Heavy logic inside them (for example lookups against large mapping tables) slows every query on the table. Keep them simple, and test the cost with `EXPLAIN` and `system.query.history`.

### I.4 Encryption at rest and in transit

**OSS Spark**

| Data | Setting | Default | Notes |
|---|---|---|---|
| RPC traffic (driver ↔ executors, block transfer) | `spark.network.crypto.enabled=true` (needs `spark.authenticate=true`) | `false` | AES-based. Preferred over the older SASL encryption. |
| Local spill and shuffle files on executor disks | `spark.io.encryption.enabled=true` | `false` | Costs CPU on every spill and shuffle write. Measure it. |
| Web UI, History Server | `spark.ssl.ui.enabled`, `spark.ssl.historyServer.enabled` (or `spark.ssl.enabled` for all) | `false` | Keystores per namespace (see the snippet below). |
| Table files at rest | Storage feature (S3 SSE-KMS, ADLS, GCS CMEK, HDFS transparent encryption) | Storage-dependent | Spark does not encrypt Parquet itself unless you use Parquet modular encryption (`parquet.encryption.*`). ⚠️ VERIFY the key-management setup before relying on it. |

TLS snippet (`spark-defaults.conf`, app launch):

```properties
spark.authenticate                       true
spark.network.crypto.enabled             true
spark.io.encryption.enabled              true
spark.ssl.enabled                        true
spark.ssl.protocol                       TLSv1.3
spark.ssl.keyStore                       /etc/spark/tls/<keystore>.jks
spark.ssl.keyStorePassword               <keystore_password>
spark.ssl.keyPassword                    <key_password>
spark.ssl.trustStore                     /etc/spark/tls/<truststore>.jks
spark.ssl.trustStorePassword             <truststore_password>
```

Keep passwords out of this file where you can. Use a Hadoop credential provider (`hadoop.security.credential.provider.path`) or environment injection from your secret manager. Spark hides values whose keys match `spark.redaction.regex` (default matches `secret`, `password`, `token` and `access.key`) in the UI and logs.

**Databricks**

| Data | How it is protected | Label |
|---|---|---|
| Data in your cloud storage (Delta files, volumes) | Cloud provider server-side encryption. Add customer-managed keys in the storage account or bucket. | Cloud feature |
| Workspace-managed data (notebooks, query results, secrets) | Encrypted by Databricks. **Customer-managed keys (CMK)** for managed services and workspace storage. | Native (paid edition: Enterprise on AWS, Premium on Azure ⚠️ VERIFY per cloud) |
| Client ↔ control plane, client ↔ SQL warehouse | TLS 1.2+ (always on) | Managed-service only |
| Traffic between cluster nodes | Encrypted on many modern instance types by the cloud. An init script can enable inter-node encryption on classic compute. Compliance security profile turns more of this on. | Managed-service only (⚠️ VERIFY per cloud and instance type) |
| Local disks of classic nodes | Local disk encryption option on the cluster (`enable_local_disk_encryption`). Costs some I/O performance. | Managed-service only |

**Backup encryption.** Delta backups (deep clones, replicated buckets) are just files in cloud storage, so they use the target bucket's encryption. Use a **separate key** for the DR bucket, so that one leaked key or one deleted key does not affect both copies.

### I.5 Secrets

| Product | Mechanism | Example |
|---|---|---|
| OSS Spark | No built-in secret store. Use Kubernetes Secrets, Vault, AWS Secrets Manager or Azure Key Vault, and pass values as environment variables or credential-provider files. | `--conf spark.kubernetes.driver.secretKeyRef.<ENV_NAME>=<k8s_secret>:<key>` |
| Databricks | Secret scopes (Databricks-backed or Azure Key Vault-backed). Values are redacted as `[REDACTED]` in notebook output. | See below. |

```bash
databricks secrets create-scope <scope>
databricks secrets put-secret <scope> <key>                    # prompts for the value
databricks secrets put-acl <scope> <group_or_principal> READ
databricks secrets list-secrets <scope>
```

Use a secret in a cluster's Spark config or environment variables as `{{secrets/<scope>/<key>}}`. In code, use `dbutils.secrets.get(scope="<scope>", key="<key>")`. Redaction only hides the literal value in notebook output. A user who can run code can still leak the secret on purpose, so give `READ` on a scope only to the people and service principals who need it.

For cloud storage, prefer **Unity Catalog storage credentials and external locations** (an IAM role or managed identity) over access keys kept in secrets. No long-lived key ever reaches a notebook.

### I.6 Network restrictions

| Control | Product | Label |
|---|---|---|
| Private cluster network, firewall, Kubernetes NetworkPolicy, no public IPs | OSS Spark | Your infrastructure |
| Bind the Spark UI / STS only to internal interfaces (`spark.driver.bindAddress`, `hive.server2.thrift.bind.host`) | OSS Spark | Native |
| Customer-managed VPC / VNet injection | Databricks | Managed-service only |
| Secure cluster connectivity (no public IPs on cluster nodes) | Databricks | Managed-service only (default on new workspaces ⚠️ VERIFY per cloud) |
| IP access lists for the workspace UI and API | Databricks | Native (paid edition) ⚠️ VERIFY tier |
| Private Link / Private Service Connect (front-end and back-end) | Databricks | Native (paid edition: Enterprise on AWS, Premium on Azure ⚠️ VERIFY) |
| Serverless egress control (network policies) and private connectivity for serverless | Databricks | Managed-service only ⚠️ VERIFY GA status per cloud |

### I.7 Audit logging

**OSS Spark.** There is no data-access audit log. Combine:

- Spark event logs (`spark.eventLog.enabled=true`): which application ran which jobs and SQL.
- Ranger audit (if you use Ranger + Kyuubi AuthZ).
- Storage access logs (S3 server access logs or CloudTrail data events, Azure Storage diagnostic logs).

**Databricks.** `system.access.audit` holds account and workspace events (logins, permission changes, table access, secret reads, cluster changes). It needs Unity Catalog and system tables enabled.

```sql
-- Permission changes in the last 7 days
SELECT event_time, user_identity.email, service_name, action_name, request_params
FROM system.access.audit
WHERE event_date >= current_date() - INTERVAL 7 DAYS
  AND action_name IN ('updatePermissions', 'updateSharePermissions')
ORDER BY event_time DESC;

-- Failed requests by user (possible misuse or broken jobs)
SELECT user_identity.email, service_name, action_name, count(*) AS failures
FROM system.access.audit
WHERE event_date >= current_date() - INTERVAL 1 DAY
  AND response.status_code >= 400
GROUP BY ALL
ORDER BY failures DESC
LIMIT 20;
```

⚠️ VERIFY the exact `action_name` values for your cloud in the audit log reference before you build alerts on them.

`system.access.table_lineage` and `system.access.column_lineage` show who read or wrote which table. They are useful for impact analysis and access reviews.

### I.8 Edition-gated features (Databricks)

| Feature | Minimum tier |
|---|---|
| Unity Catalog, cluster policies, table ACLs, audit logs, IP access lists | Premium (all three clouds) ⚠️ VERIFY for IP access lists on AWS |
| Customer-managed keys, Private Link (AWS) | Enterprise on AWS; Premium on Azure ⚠️ VERIFY |
| Compliance security profile (HIPAA, PCI-DSS and other standards) | Enhanced security and compliance add-on ⚠️ VERIFY |

The Standard tier is being retired on AWS and GCP. ⚠️ VERIFY the current tier names for your cloud and contract.

**Official docs:** [Spark security](https://spark.apache.org/docs/latest/security.html) · [Unity Catalog privileges](https://docs.databricks.com/aws/en/data-governance/unity-catalog/manage-privileges/privileges) · [Row filters and column masks](https://docs.databricks.com/aws/en/tables/row-and-column-filters) · [Authentication for Databricks](https://docs.databricks.com/aws/en/dev-tools/auth/) · [Secret management](https://docs.databricks.com/aws/en/security/secrets/) · [Security and compliance](https://docs.databricks.com/aws/en/security/) · [Audit log system table](https://docs.databricks.com/aws/en/admin/system-tables/audit-logs) · [Kyuubi Spark AuthZ plugin](https://kyuubi.readthedocs.io/en/master/security/authz/spark/index.html)

---

## J. Monitoring & Observability

### J.1 Where the data lives

| Source | Product | What it shows |
|---|---|---|
| Spark UI (driver, port 4040) | Both | Jobs, stages, tasks, SQL plans, storage, executors, while the app runs |
| History Server (port 18080) | OSS Spark | The same UI for finished apps. Needs `spark.eventLog.enabled=true` and `spark.eventLog.dir` / `spark.history.fs.logDirectory` on shared storage. |
| Monitoring REST API | Both | `http://<driver>:4040/api/v1/applications` (live) or `http://<history_server>:18080/api/v1/applications` (finished) |
| Metrics system (`metrics.properties`) | OSS Spark | JVM, executor, shuffle and streaming metrics sent to sinks (JMX, Prometheus servlet, Graphite, CSV, Slf4j) |
| Compute metrics UI | Databricks | CPU, memory, network and disk per node. Replaced Ganglia from DBR 13. |
| Query profile + `system.query.history` | Databricks | Per-statement duration, rows, bytes, spill and cache use for SQL warehouses and serverless |
| `system.compute.*`, `system.billing.*`, `system.lakeflow.*` | Databricks | Cluster config history, node utilisation, warehouse events, cost, job runs |

### J.2 Key metrics and what "bad" looks like

| Metric | Where | Bad sign | Usual cause |
|---|---|---|---|
| Task time skew (max vs median task duration in a stage) | Spark UI stage page | Max > 5–10× median | Data skew (Section N) |
| Spill (memory / disk) | Spark UI, query profile | Any disk spill on a recurring job | Too few partitions or too little memory |
| GC time / task time | Executors tab | > 10% | Heap too small or too many cached objects |
| Executor CPU | Compute metrics, `node_timeline` | Under 20% average for a whole run | Over-provisioned cluster |
| Executor memory | Compute metrics | Near 100% and OOM-killed containers | Overhead too small; huge partitions |
| Local disk | Compute metrics | Above 85% | Shuffle or spill too big; disk cache plus shuffle on small disks |
| Shuffle read fetch wait | Stage page | Large share of task time | Network bound or a slow shuffle service |
| Disk cache hit ratio | Query profile, Storage tab | Low on dashboards that re-read the same tables | Non-SSD nodes or cache disabled |
| Warehouse queue time | Query history (`waiting_at_capacity_duration_ms`) | Queries waiting seconds or more at peak | `max_num_clusters` too low |
| Query result cache hits | `system.query.history` (`from_result_cache`) | Near 0 for repeated dashboards | Non-deterministic SQL (`now()`), data changes |
| Streaming lag | Streaming UI, `StreamingQueryListener` | Batch duration > trigger interval; input rate > processing rate | Under-sized cluster, skew, state growth |
| Failed / retried tasks | Stage page, `job_run_timeline` | Repeated retries on the same stage | Spot loss, OOM, bad data |

Spark has no persistent server, so database metrics such as "connections" or "replication lag" map to **open sessions on STS / Kyuubi / warehouses** and **streaming lag**. See Sections D and G.

### J.3 Integrations

| Tool | Product | Label | How |
|---|---|---|---|
| **PrometheusServlet** sink | OSS Spark | Native | `*.sink.prometheusServlet.class=org.apache.spark.metrics.sink.PrometheusServlet` and `*.sink.prometheusServlet.path=/metrics/prometheus` in `metrics.properties`. Executor metrics endpoint: `spark.ui.prometheus.enabled=true` (⚠️ VERIFY default per version), path `/metrics/executors/prometheus`. |
| **JMX sink** + Prometheus `jmx_exporter` | OSS Spark | Native + External tool (OSS) | `*.sink.jmx.class=org.apache.spark.metrics.sink.JmxSink`, then attach `jmx_prometheus_javaagent` |
| Grafana | Both | External tool (OSS) | Community Spark dashboards exist. There is no official Apache Spark Grafana dashboard ID, so none is given here. |
| OpenTelemetry | Both | External tool (OSS) | Spark has no built-in OTel exporter. Use the OTel Java agent / JMX metrics or collector scraping of the Prometheus endpoints. ⚠️ VERIFY current Databricks OTel support. |
| Datadog | Both | External tool (commercial) | Datadog Spark integration. On Databricks, install the agent with a cluster-scoped init script. |
| New Relic | Both | External tool (commercial) | New Relic Spark / Databricks integration ⚠️ VERIFY current package name |
| sparkMeasure | OSS Spark | External tool (OSS) | Stage and task metric collection from notebooks or jobs |
| Cloud-native | Both | Cloud feature | AWS CloudWatch (EMR, Databricks on AWS logs via init scripts), Azure Monitor / Log Analytics (diagnostic settings for Azure Databricks), Google Cloud Monitoring and Logging |
| Databricks SQL alerts and Lakehouse Monitoring | Databricks | Managed-service only | SQL alerts on system-table queries; data-quality monitors on tables |

Example `metrics.properties` (OSS Spark):

```properties
*.sink.prometheusServlet.class=org.apache.spark.metrics.sink.PrometheusServlet
*.sink.prometheusServlet.path=/metrics/prometheus
master.sink.prometheusServlet.path=/metrics/master/prometheus
applications.sink.prometheusServlet.path=/metrics/applications/prometheus
*.source.jvm.class=org.apache.spark.metrics.source.JvmSource
```

### J.4 Logs

- **OSS Spark:** `conf/log4j2.properties` (Log4j 2 since Spark 3.3). Ship driver and executor logs with your log agent. On YARN, `yarn logs -applicationId <app_id>`. On Kubernetes, `kubectl logs <driver_pod>`.
- **Databricks:** set **cluster log delivery** (`cluster_log_conf`) to a volume or cloud path, so logs survive cluster termination. Without it, logs of terminated clusters are kept only for a limited time.
- **Slow-query log equivalent:** Spark has no slow-query log. Use the SQL tab / History Server sorted by duration, or `system.query.history` on Databricks.

### J.5 Top 15 monitoring queries and commands

```bash
# 1. OSS: list applications (live driver or History Server)
curl -s http://<host>:18080/api/v1/applications?status=completed\&limit=20
# 2. OSS: stages of one application, sorted by your tool of choice
curl -s http://<host>:18080/api/v1/applications/<app_id>/stages
# 3. OSS: executor summary (memory, GC, shuffle, failed tasks)
curl -s http://<host>:18080/api/v1/applications/<app_id>/executors
# 4. Databricks: running clusters and their state
databricks clusters list
# 5. Databricks: warehouses and their state / size
databricks warehouses list
```

```sql
-- 6. Slowest statements in the last 24 hours (Databricks)
SELECT statement_id, executed_by, total_duration_ms, read_bytes, spilled_local_bytes, statement_text
FROM system.query.history
WHERE start_time >= current_timestamp() - INTERVAL 1 DAY
ORDER BY total_duration_ms DESC LIMIT 20;

-- 7. Queries that queued because the warehouse was full
SELECT compute.warehouse_id, count(*) AS queued, avg(waiting_at_capacity_duration_ms) AS avg_wait_ms
FROM system.query.history
WHERE start_time >= current_timestamp() - INTERVAL 1 DAY AND waiting_at_capacity_duration_ms > 0
GROUP BY ALL ORDER BY queued DESC;

-- 8. Queries that spilled to disk
SELECT statement_id, spilled_local_bytes, total_duration_ms
FROM system.query.history
WHERE start_time >= current_timestamp() - INTERVAL 7 DAYS AND spilled_local_bytes > 0
ORDER BY spilled_local_bytes DESC LIMIT 20;

-- 9. Result-cache hit ratio per warehouse
SELECT compute.warehouse_id, avg(CASE WHEN from_result_cache THEN 1 ELSE 0 END) AS hit_ratio
FROM system.query.history
WHERE start_time >= current_timestamp() - INTERVAL 7 DAYS
GROUP BY ALL;

-- 10. Average CPU and memory per cluster (idle clusters stand out)
SELECT cluster_id, avg(cpu_user_percent + cpu_system_percent) AS avg_cpu, avg(mem_used_percent) AS avg_mem
FROM system.compute.node_timeline
WHERE start_time >= current_timestamp() - INTERVAL 1 DAY
GROUP BY ALL ORDER BY avg_cpu ASC;

-- 11. Failed job runs in the last day
SELECT job_id, run_id, result_state, period_start_time
FROM system.lakeflow.job_run_timeline
WHERE period_start_time >= current_timestamp() - INTERVAL 1 DAY
  AND result_state IN ('FAILED', 'TIMED_OUT', 'ERROR')
ORDER BY period_start_time DESC;

-- 12. DBUs per day for the last 30 days
SELECT usage_date, sum(usage_quantity) AS dbus
FROM system.billing.usage
WHERE usage_date >= current_date() - INTERVAL 30 DAYS
GROUP BY ALL ORDER BY usage_date;

-- 13. Warehouse scale-up / scale-down events
SELECT warehouse_id, event_type, cluster_count, event_time
FROM system.compute.warehouse_events
WHERE event_time >= current_timestamp() - INTERVAL 1 DAY
ORDER BY event_time DESC;

-- 14. Table health: file count and size (small-file check)
DESCRIBE DETAIL <catalog>.<schema>.<table>;      -- numFiles, sizeInBytes

-- 15. Predictive optimization activity
SELECT table_name, operation_type, operation_status, start_time
FROM system.storage.predictive_optimization_operations_history
WHERE start_time >= current_timestamp() - INTERVAL 7 DAYS
ORDER BY start_time DESC;
```

⚠️ VERIFY column names (`waiting_at_capacity_duration_ms`, `from_result_cache`, `spilled_local_bytes`, `cpu_user_percent`) against the system-table reference for your release. System-table schemas still gain and rename columns.

**Official docs:** [Spark monitoring and instrumentation](https://spark.apache.org/docs/latest/monitoring.html) · [Spark web UI](https://spark.apache.org/docs/latest/web-ui.html) · [Databricks system tables](https://docs.databricks.com/aws/en/admin/system-tables/) · [Query history system table](https://docs.databricks.com/aws/en/admin/system-tables/query-history) · [Compute system tables](https://docs.databricks.com/aws/en/admin/system-tables/compute) · [Compute metrics](https://docs.databricks.com/aws/en/compute/cluster-metrics) · [Jobs system tables](https://docs.databricks.com/aws/en/admin/system-tables/jobs)

---

## K. Maintenance & Administration

Spark has no server to maintain. Maintenance is about **tables** (files, statistics, history), **metadata** (the catalog) and **runtimes** (upgrades).

### K.1 Backup, restore and migration

| Task | Tool | Label |
|---|---|---|
| Undo a bad write | `RESTORE TABLE` / time travel (see the command file) | Native (Delta Lake) |
| Point-in-time copy | `DEEP CLONE` to another schema, bucket or region; re-run for incremental refresh | Native (Delta Lake; OSS Delta supports clone ⚠️ VERIFY for your Delta version) |
| Bucket-level protection | Object versioning, cross-region replication, immutable (WORM) buckets | Cloud feature |
| Hive metastore backup (OSS) | Dump of the metastore database (`pg_dump`, `mysqldump`) | Native to the metastore DB |
| Move Hive metastore tables into Unity Catalog | `SYNC`, UCX (Unity Catalog migration assistant), `CREATE TABLE ... DEEP CLONE` | Native / External tool (OSS, Databricks Labs) |
| Move workspace objects (jobs, notebooks) | Databricks Asset Bundles, Terraform, `databricks workspace export-dir` | Managed-service only |
| Schema migrations | Liquibase (Databricks extension), Flyway ⚠️ VERIFY Databricks support, dbt models, or versioned SQL files run by a job | External tool |

### K.2 Statistics, compaction and cleanup

| Task | OSS Spark + OSS Delta | Databricks |
|---|---|---|
| Compaction | `OPTIMIZE` (Delta 2.0+), optimized writes / auto compaction properties | Same, plus **predictive optimization** on UC managed tables |
| Clustering | `ZORDER BY`, liquid clustering (Delta 3.1+ ⚠️ VERIFY) | Liquid clustering (GA DBR 15.4+), `CLUSTER BY AUTO` ⚠️ VERIFY GA |
| Remove old files | `VACUUM` (default retention 7 days) | Same; predictive optimization can run it |
| Log cleanup | Automatic at checkpoints (`delta.logRetentionDuration`, default 30 days) | Same |
| Statistics | `ANALYZE TABLE ... COMPUTE STATISTICS [FOR ALL COLUMNS]` | Same; predictive optimization runs `ANALYZE` on UC managed tables |
| Purge deletion vectors | `REORG TABLE <table> APPLY (PURGE)` | Same |
| Metastore cleanup | Drop orphaned partitions: `MSCK REPAIR TABLE ... SYNC PARTITIONS` (Hive-style tables) | Not needed for UC managed tables |

> ⚠️ Danger: `VACUUM ... RETAIN 0 HOURS` with `spark.databricks.delta.retentionDurationCheck.enabled=false` deletes files still used by running readers and streaming queries, and removes all time travel. Never do this on production tables.

### K.3 Health-check script

Run from a Databricks notebook, a job or any PySpark session. It prints a short report on a list of Delta tables.

```python
# health_check.py — Delta table health report (OSS Delta and Databricks)
from pyspark.sql import SparkSession

spark = SparkSession.builder.getOrCreate()
TABLES = ["<catalog>.<schema>.<table1>", "<catalog>.<schema>.<table2>"]
SMALL_FILE_MB = 32

for t in TABLES:
    d = spark.sql(f"DESCRIBE DETAIL {t}").first()
    files, size = d["numFiles"], d["sizeInBytes"]
    avg_mb = (size / files / 1024 / 1024) if files else 0
    h = spark.sql(f"DESCRIBE HISTORY {t} LIMIT 200")
    last_opt = h.filter("operation = 'OPTIMIZE'").agg({"timestamp": "max"}).first()[0]
    # VACUUM appears in history only when vacuum logging is on (spark.databricks.delta.vacuum.logging.enabled) ⚠️ VERIFY default
    last_vac = h.filter("operation = 'VACUUM END'").agg({"timestamp": "max"}).first()[0]
    props = d["properties"] or {}
    flags = []
    if files and avg_mb < SMALL_FILE_MB:
        flags.append(f"small files (avg {avg_mb:.1f} MB)")
    if last_opt is None:
        flags.append("never optimized (or outside last 200 commits)")
    if last_vac is None:
        flags.append("no recent VACUUM")
    if not d["clusteringColumns"] and size > 1 << 40:
        flags.append("over 1 TB with no clustering")
    print(f"{t}: files={files} size_gb={size/1e9:.1f} avg_mb={avg_mb:.1f} "
          f"last_optimize={last_opt} last_vacuum={last_vac} "
          f"dv={props.get('delta.enableDeletionVectors')} -> {'; '.join(flags) or 'OK'}")
```

Platform checks to add on Databricks: clusters without auto-termination (H.5), warehouses with auto-stop above 30 minutes, jobs on all-purpose compute (H.9), and failed runs (J.5 query 11).

### K.4 Upgrades and patching

**OSS Spark**

- **Minor / maintenance (for example 3.5.9 → 3.5.10, 4.2.0 → 4.2.1):** bug and security fixes. Replace the binaries or image. Applications only need a restart.
- **Feature releases (for example 4.1 → 4.2 → 4.3):** read the SQL migration guide for each step. Rebuild applications against the new version. From 4.3 there is a new feature release about every quarter.
- **Major (3.5 → 4.x):** Scala 2.13 only, Java 17+, ANSI mode on by default, Mesos removed, Hive metastore clients below 2.0 removed. Test every job with `spark.sql.ansi.enabled=true` on 3.5 **before** you upgrade. The 3.5 line is still maintained for users who cannot move yet ⚠️ VERIFY its end-of-life date.
- Upgrade Delta Lake, connectors and the shuffle service in step with Spark. Delta releases target specific Spark versions.

**Databricks**

- The platform (control plane) is patched for you. **Runtimes are your choice**: each cluster or job pins a DBR version.
- LTS runtimes get about three years of support. Move LTS → LTS (for example 15.4 LTS → 17.3 LTS → 18 LTS). Run the job on the new runtime in a test job first.
- Serverless compute and serverless warehouses upgrade automatically. Pin serverless environment versions for notebooks and jobs where you can ⚠️ VERIFY the current environment-version mechanism.
- Turning on new Delta table features (for example deletion vectors, liquid clustering, `v2Checkpoint`) upgrades the table protocol. Older readers and some external engines then **cannot read** the table. Check every reader before you upgrade the protocol.

### K.5 Maintenance schedule

| When | Task |
|---|---|
| Daily | Check failed and slow jobs (J.5 queries 6, 11). Check DBUs against budget (query 12). Check streaming lag. Check clusters running longer than expected. |
| Weekly | `OPTIMIZE` hot tables not covered by predictive optimization or auto compaction. Run the health-check script. Review spill and queue time. Review new clusters for policy compliance. |
| Monthly | `VACUUM` (or confirm predictive optimization ran it). `ANALYZE` changed tables. Run the Waste Hunt (H.11). Review grants, service principals and PAT use. Apply OSS Spark maintenance releases. |
| Quarterly | Review runtime versions against the LTS calendar. Test a DR restore (G.5). Review cluster policies and warehouse sizing. Review the Spark feature release for migration notes. |

**Official docs:** [Delta Lake utility commands](https://docs.delta.io/latest/delta-utility.html) · [Databricks OPTIMIZE](https://docs.databricks.com/aws/en/delta/optimize) · [Predictive optimization](https://docs.databricks.com/aws/en/optimizations/predictive-optimization) · [Databricks Runtime release notes and support lifecycle](https://docs.databricks.com/aws/en/release-notes/runtime/) · [Spark SQL migration guide](https://spark.apache.org/docs/latest/sql-migration-guide.html) · [Delta Lake table features and compatibility](https://docs.delta.io/latest/versioning.html)

---

## L. Extensions, Plugins & Ecosystem

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| Delta Lake | Table format | ACID tables, time travel, `OPTIMIZE`, liquid clustering | `--packages io.delta:delta-spark_2.13:<version>` + Delta SQL extension and catalog | Apache 2.0 | Each Delta release targets one Spark line (check the matrix) | Linux Foundation (Delta Lake project) |
| Apache Iceberg | Table format | Open table format; hidden partitioning | `--packages org.apache.iceberg:iceberg-spark-runtime-<spark>_<scala>:<version>` | Apache 2.0 | Per Spark minor version | Apache Software Foundation |
| Apache Hudi | Table format | Upserts and incremental pulls | `--packages org.apache.hudi:hudi-spark<spark>-bundle_<scala>:<version>` | Apache 2.0 | Per Spark minor version | Apache Software Foundation |
| Unity Catalog OSS | Catalog | Open-source catalog server with a Spark connector | Docker image or tarball, plus `unitycatalog-spark` | Apache 2.0 | Spark 3.5+ ⚠️ VERIFY | Linux Foundation AI & Data |
| Delta Sharing | Data sharing | Open protocol to share tables across organisations | `delta-sharing-spark` package / Databricks UI | Apache 2.0 | Spark 3.x/4.x ⚠️ VERIFY | Linux Foundation (Delta Lake project) |
| Apache Kyuubi | SQL gateway | Multi-tenant JDBC/ODBC gateway, engine sharing, AuthZ plugin | Tarball / Helm chart | Apache 2.0 | Spark 3.x and 4.x ⚠️ VERIFY per release | Apache Software Foundation |
| Apache Livy | REST gateway | Submit Spark jobs over REST | Tarball | Apache 2.0 | ⚠️ VERIFY: low activity, still incubating | Apache Software Foundation (Incubator) |
| Apache Spark Kubernetes Operator | Operator | Run Spark apps on Kubernetes with CRDs | Helm chart | Apache 2.0 | Spark 4.x ⚠️ VERIFY | Apache Software Foundation |
| Kubeflow Spark Operator | Operator | `SparkApplication` CRD on Kubernetes | Helm chart | Apache 2.0 | Spark 3.x/4.x | Kubeflow community |
| Databricks CLI | Admin tool | Workspace, clusters, jobs, bundles from the shell | `brew install databricks` / install script | Databricks license | All workspaces | Databricks |
| Databricks Terraform provider | IaC | Workspaces, clusters, policies, grants, jobs | `databricks/databricks` provider | Apache 2.0 ⚠️ VERIFY | All clouds | Databricks |
| Databricks Asset Bundles | Deployment | Jobs and pipelines as code, per environment | Part of the Databricks CLI | Databricks license | All workspaces | Databricks |
| Databricks SDK for Python / Java / Go | SDK | REST API clients | `pip install databricks-sdk` | Apache 2.0 | All workspaces | Databricks |
| databricks-sql-connector | Driver | Python DB-API client for warehouses and clusters | `pip install databricks-sql-connector` | Apache 2.0 | All workspaces | Databricks |
| Databricks JDBC (OSS) / ODBC drivers | Driver | BI and app connectivity | Maven / download | Apache 2.0 (JDBC OSS); proprietary (ODBC) ⚠️ VERIFY | All workspaces | Databricks |
| dbt-databricks / dbt-spark | Transformation | SQL models, tests, docs | `pip install dbt-databricks` / `dbt-spark` | Apache 2.0 | dbt Core 1.x | Databricks / dbt Labs community |
| Great Expectations | Data quality | Expectations and validation on Spark DataFrames | `pip install great_expectations` | Apache 2.0 | Spark 3.x ⚠️ VERIFY 4.x | GX (Great Expectations) |
| sparkMeasure | Performance | Collect stage and task metrics | `--packages ch.cern.sparkmeasure:spark-measure_2.13:<version>` | Apache 2.0 | Spark 3.x/4.x | CERN / community |
| RAPIDS Accelerator for Apache Spark | Performance | GPU execution of SQL and DataFrames | Plugin jar + `spark.plugins=com.nvidia.spark.SQLPlugin` | Apache 2.0 | Specific Spark versions | NVIDIA |
| Alluxio | Caching | Distributed cache in front of object storage | Separate cluster | Apache 2.0 (community) / commercial | Hadoop-compatible FS | Alluxio Inc. |
| Apache Ranger + Kyuubi AuthZ | Security | Fine-grained access control for OSS Spark SQL | Ranger admin + plugin jar | Apache 2.0 | Spark 3.x ⚠️ VERIFY 4.x | Apache Software Foundation |
| UCX | Migration | Hive metastore → Unity Catalog migration assistant | `databricks labs install ucx` | Databricks License ⚠️ VERIFY | Databricks workspaces | Databricks Labs |
| Liquibase Databricks extension | Schema migration | Versioned DDL changes for Databricks | Liquibase extension jar | Apache 2.0 ⚠️ VERIFY | Databricks SQL | Liquibase community |
| Koalas | DataFrame API | pandas API on Spark | — | Apache 2.0 | **Archived.** Merged into Spark 3.2 as `pyspark.pandas`. | (archived) |
| Dr. Elephant | Performance | Job tuning advice for Hadoop/Spark | — | Apache 2.0 | **Archived.** | LinkedIn (archived) |
| Overwatch | Cost monitoring | Databricks usage analytics | — | Databricks License | **Deprecated** in favour of system tables ⚠️ VERIFY | Databricks Labs |

**Official docs:** [Spark third-party projects](https://spark.apache.org/third-party-projects.html) · [Delta Lake releases and compatibility](https://docs.delta.io/latest/releases.html) · [Apache Kyuubi](https://kyuubi.apache.org/) · [Databricks developer tools](https://docs.databricks.com/aws/en/dev-tools/) · [Databricks Terraform provider](https://registry.terraform.io/providers/databricks/databricks/latest/docs)

---

## M. Workload Profiles (Production-Ready Configurations)

These are **starting points, not final answers.** Validate every profile with load tests on your own data, then adjust using the metrics in Section J.

**Fit note.** Spark is a batch, streaming and analytics engine. It is **not** an OLTP database. It does not fit a "small production app backend" with many tiny reads and writes per second. For that, use PostgreSQL, MySQL or similar, and feed Spark from it. The profiles below translate the handbook's standard profile names into Spark terms. Get Databricks runtime keys and node types from `databricks clusters spark-versions` and `databricks clusters list-node-types`.

### M.1 Local dev

**Assumptions:** laptop with 8 vCPU, 16 GB RAM, SSD; data under 10 GB; one user.

```bash
pyspark --master "local[*]" \
  --driver-memory 6g \
  --conf spark.sql.shuffle.partitions=8 \
  --conf spark.sql.adaptive.enabled=true \
  --packages io.delta:delta-spark_2.13:<delta_version> \
  --conf spark.sql.extensions=io.delta.sql.DeltaSparkSessionExtension \
  --conf spark.sql.catalog.spark_catalog=org.apache.spark.sql.delta.catalog.DeltaCatalog
```

Databricks equivalent: a **single-node** cluster (`num_workers: 0`, `spark.master local[*]`) with `autotermination_minutes: 20`, or a serverless notebook.

**Why:** `local[*]` uses every core in one JVM. In local mode executors run inside the driver, so driver memory is the only memory setting. 8 shuffle partitions fit 8 cores. **Trade-offs:** nothing here tests network shuffle or executor failures.

### M.2 Small prod (scheduled batch ETL)

**Assumptions:** 100 GB–1 TB of data; a few nightly jobs; 2–4 workers of 8 vCPU / 32–64 GB each; low concurrency.

```json
{
  "spark_version": "<dbr_lts_version_key>",
  "node_type_id": "<general_purpose_node_type>",
  "autoscale": { "min_workers": 2, "max_workers": 4 },
  "aws_attributes": { "availability": "SPOT_WITH_FALLBACK", "first_on_demand": 1 },
  "runtime_engine": "STANDARD",
  "data_security_mode": "SINGLE_USER",
  "spark_conf": { "spark.sql.shuffle.partitions": "auto" },
  "custom_tags": { "team": "<team>", "cost_center": "<cost_center>" }
}
```

OSS Spark equivalent: `spark.dynamicAllocation.enabled=true`, `minExecutors=0`, `maxExecutors=8`, `shuffleTracking.enabled=true`, `spark.executor.cores=4`, `spark.executor.memory=12g`, `spark.executor.memoryOverhead=2g`.

**What changed vs M.1 and why:** a **job cluster** (lower DBU rate, ends with the run), autoscaling, spot workers with an on-demand driver (`first_on_demand: 1`), and cost tags. `spark.sql.shuffle.partitions=auto` (Databricks only) lets AQE choose the number. **Trade-offs:** spot loss can lengthen runs, and Photon is off. Test Photon if the jobs are SQL-heavy.

### M.3 Medium prod (platform with many teams)

**Assumptions:** 1–20 TB; 20–100 jobs a day; 8–32 workers; one shared BI warehouse.

- All jobs on job compute or serverless jobs, created through **cluster policies** (H.4) with `dbus_per_hour` caps, forced tags and auto-termination.
- **Instance pools** for jobs that start often (`instance_pool_id`, `min_idle_instances: 0`).
- `runtime_engine: "PHOTON"` for SQL- and Delta-heavy jobs.
- Unity Catalog managed tables with **predictive optimization** on and liquid clustering on large tables.
- One **serverless SQL warehouse** for BI, `Medium`, `min_num_clusters: 1`, `max_num_clusters: 3`, `auto_stop_mins: 10`.

**What changed vs M.2 and why:** at this size, governance and repeatable sizing save more than per-job tuning. Policies stop drift. Pools cut start time. Predictive optimization removes maintenance jobs. **Trade-offs:** Photon raises the DBU rate (only worth it if runtime drops enough), and pools keep VMs paid for while idle if `min_idle_instances` is above 0.

### M.4 High-throughput (streaming ingestion)

**Assumptions:** Kafka or Auto Loader input of tens of thousands of events per second; stateful aggregations; latency target in seconds to minutes; fixed 4–16 workers.

```properties
# OSS Spark (Databricks has its own RocksDB provider: see the docs)
spark.sql.streaming.stateStore.providerClass  org.apache.spark.sql.execution.streaming.state.RocksDBStateStoreProvider
spark.sql.streaming.stateStore.rocksdb.changelogCheckpointing.enabled  true
spark.sql.shuffle.partitions                  <2-3x total executor cores>
spark.dynamicAllocation.enabled               false
spark.speculation                             false
```

Also set `maxOffsetsPerTrigger` (Kafka) or `cloudFiles.maxBytesPerTrigger` / `maxFilesPerTrigger` (Auto Loader / files) to cap each micro-batch, and a `trigger(processingTime="<interval>")` that the cluster can keep up with.

**What changed vs M.3 and why:** streams run all the time, so a **fixed-size** cluster (or Lakeflow pipelines with enhanced autoscaling) is more stable than classic autoscaling. RocksDB keeps large state off the JVM heap. The shuffle partition count is **saved in the checkpoint** and cannot change later without a new checkpoint, so choose it with growth in mind. ⚠️ VERIFY the RocksDB provider class name on Spark 4.1+ and on Databricks. **Trade-offs:** an always-on cluster costs money 24×7. If minutes of latency are fine, `trigger(availableNow=True)` on a schedule is much cheaper.

### M.5 Read-heavy (BI dashboards and ad-hoc SQL)

**Assumptions:** 50–500 concurrent dashboard users; small, repeated queries over 1–10 TB of curated tables.

```bash
databricks warehouses create --json '{
  "name": "<bi_warehouse>",
  "cluster_size": "Medium",
  "min_num_clusters": 1,
  "max_num_clusters": 4,
  "auto_stop_mins": 10,
  "enable_serverless_compute": true,
  "warehouse_type": "PRO",
  "tags": { "custom_tags": [ { "key": "team", "value": "<team>" } ] }
}'
```

Tables: liquid clustering on the main filter columns, materialized views for heavy aggregates, deterministic SQL so the result cache works. OSS Spark: Kyuubi or STS with `spark.scheduler.mode=FAIR`, `CACHE TABLE` for hot small tables, and dynamic allocation for bursts.

**What changed vs M.4 and why:** read-heavy work scales by **number of clusters** (concurrency), not cluster size. Serverless starts in seconds, so a short auto-stop is safe. **Trade-offs:** `max_num_clusters` caps both cost and peak concurrency. Too low means queueing (J.5 query 7).

### M.6 Write-heavy (MERGE / upsert / CDC)

**Assumptions:** frequent `MERGE` of change data into large Delta tables; several writers.

```sql
ALTER TABLE <catalog>.<schema>.<table> CLUSTER BY (<merge_key>);
ALTER TABLE <catalog>.<schema>.<table> SET TBLPROPERTIES (
  'delta.enableDeletionVectors'        = 'true',
  'delta.autoOptimize.optimizeWrite'   = 'true',
  'delta.autoOptimize.autoCompact'     = 'true'
);
```

Session: keep AQE on. On Databricks use Photon (it speeds up `MERGE` and deletion-vector writes) and row-level concurrency (on by default for tables with deletion vectors on recent runtimes ⚠️ VERIFY version).

**What changed vs M.5 and why:** deletion vectors avoid rewriting whole files for small updates. Clustering on the merge key lets `MERGE` skip files. Auto compaction cleans up the small files that frequent writes create. **Trade-offs:** deletion vectors make some reads a little slower until purge or compaction. Enabling them upgrades the table protocol (K.4). Concurrent writers to the same files still conflict (F.8).

### M.7 Analytics (large scans and joins)

**Assumptions:** 10–100+ TB; wide joins and aggregations; data science and reporting; memory-optimized workers.

```properties
spark.sql.adaptive.enabled                             true
spark.sql.adaptive.skewJoin.enabled                    true
spark.sql.adaptive.coalescePartitions.initialPartitionNum  <4x total cores>
spark.sql.adaptive.advisoryPartitionSizeInBytes        128m
spark.sql.autoBroadcastJoinThreshold                   100m
spark.sql.cbo.enabled                                  true
spark.sql.cbo.joinReorder.enabled                      true
spark.executor.memory                                  <24-48g>
spark.executor.memoryOverhead                          <4-6g>
```

Plus `ANALYZE TABLE ... FOR ALL COLUMNS` on join tables, and Photon on Databricks.

**What changed vs M.6 and why:** bigger advisory partitions and a high initial partition count let AQE size the shuffle for very large data. A higher broadcast threshold turns more joins into broadcast joins. The cost-based optimizer needs fresh statistics to reorder joins. **Trade-offs:** a 100 MB broadcast is copied to **every** executor and held in driver memory. Watch for driver OOM (N.14). Memory-optimized nodes cost more per hour.

**Official docs:** [Compute configuration best practices](https://docs.databricks.com/aws/en/compute/cluster-config-best-practices) · [SQL warehouse sizing and scaling](https://docs.databricks.com/aws/en/compute/sql-warehouse/warehouse-behavior) · [Structured Streaming production tips](https://docs.databricks.com/aws/en/structured-streaming/production) · [Spark tuning guide](https://spark.apache.org/docs/latest/tuning.html) · [Spark SQL performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html)

---

## N. Troubleshooting & Anti-Patterns

Every item follows the same shape: **Symptom → Diagnose → Root causes → Fix → Prevent.** Some of the handbook's standard items are written for OLTP databases. They are mapped here to the nearest Spark problem, and the mapping is stated.

### N.1 Connection exhaustion

- **Symptom:** BI tools cannot connect to the Thrift server or Kyuubi, or a JDBC **source** database (PostgreSQL, MySQL) reports "too many connections" while a Spark job runs.
- **Diagnose:** `netstat -an | grep 10000 | wc -l` on the STS host. On the source DB: `SELECT count(*) FROM pg_stat_activity WHERE application_name LIKE '%<app>%';`. On Databricks: J.5 query 7 (queued queries).
- **Root causes:** `spark.read.jdbc` / `write.jdbc` opens one connection **per partition**. Too many partitions means too many connections. STS worker threads used up by idle sessions.
- **Fix:** set `numPartitions` on JDBC reads and writes (it also caps write connections). `coalesce(<n>)` before a JDBC write. Put Kyuubi in front of shared SQL access (D.1).
- **Prevent:** a rule in code review: every JDBC read/write sets `numPartitions`. Size it to the source DB's free connections, not to the cluster.

### N.2 High CPU

- **Symptom:** executors at 100% CPU but the job is slow.
- **Diagnose:** Spark UI → Executors → **GC Time** versus Task Time. Executors → Thread Dump. SQL tab → look for `BatchEvalPython` or `ArrowEvalPython` (Python UDFs).
- **Root causes:** GC pressure (high CPU spent cleaning memory). Row-by-row Python UDFs. Heavy regex or JSON parsing. Java serialization.
- **Fix:** replace Python UDFs with built-in functions. If a UDF is needed, use a pandas (Arrow) UDF. Set `spark.serializer=org.apache.spark.serializer.KryoSerializer` for RDD code. On Databricks, test Photon.
- **Prevent:** alert when GC time is above about 10% of task time (J.2).

High CPU on its own is **good** in Spark: you are paying for the cores.

### N.3 High memory (executor OOM)

- **Symptom:** `ExecutorLostFailure`, "Container killed by YARN for exceeding memory limits", Kubernetes `OOMKilled` (exit code 137).
- **Diagnose:** Spark UI → Executors (Peak memory metrics), Stages (spill, max task input). On Databricks: `system.compute.node_timeline` memory columns (J.5).
- **Root causes:** off-heap use (Python workers, Arrow, native libraries) larger than `memoryOverhead`. Too much data per task. Skew (N.13). Large cached tables.
- **Fix:** raise `spark.executor.memoryOverhead` first for "killed by YARN/Kubernetes" errors. Raise partition count or lower `spark.sql.files.maxPartitionBytes` for large tasks. `UNCACHE TABLE` what is not reused.
- **Prevent:** fewer cores per executor (4–5) so each task gets more memory. Memory-optimized nodes for wide joins (M.7).

### N.4 Disk saturation

- **Symptom:** `No space left on device`, `FetchFailedException`, very slow shuffle stages.
- **Diagnose:** `df -h <spark.local.dir>` on workers. Spark UI → Stages → Shuffle Write and Spill (Disk) sizes.
- **Root causes:** shuffle and spill files larger than local disk. Small local disks on the node type. Many apps sharing `spark.local.dir`.
- **Fix:** OSS: point `spark.local.dir` (or `SPARK_LOCAL_DIRS`) at several large local SSDs. Databricks: pick nodes with local SSD, or set `"enable_elastic_disk": true` on the cluster. Cut the shuffle (filter early, broadcast small tables).
- **Prevent:** monitor disk use per node. Fix spill (N.16), because spill is what fills the disk.

### N.5 Slow queries

- **Symptom:** a query or job is slower than before, or slower than expected.
- **Diagnose:** follow the workflow in F.4. `EXPLAIN FORMATTED <query>;` Spark UI SQL tab or the Databricks query profile. J.5 query 6 for the slowest statements.
- **Root causes:** no file skipping (missing clustering or stale stats), sort-merge join where broadcast would do, skew, small files, cold cache, a too-small warehouse.
- **Fix:** see the specific items here: N.11, N.13, N.15, N.16, and F.5–F.6.
- **Prevent:** track p95 runtime per job (`system.lakeflow.job_run_timeline`) and alert on regressions.

### N.6 Lock contention (Delta write conflicts)

Spark has no row locks. The nearest thing is **optimistic concurrency conflicts** between Delta writers (F.8).

- **Symptom:** `ConcurrentAppendException`, `ConcurrentDeleteReadException`, `ConcurrentDeleteDeleteException`, `MetadataChangedException`, `ProtocolChangedException`.
- **Diagnose:** `DESCRIBE HISTORY <table>` around the failure time: which operations ran at once?
- **Root causes:** two jobs `MERGE`, `UPDATE` or `DELETE` the same files. `OPTIMIZE` running at the same time as a writer. A schema change during writes.
- **Fix:** add explicit partition or cluster-key predicates to the `MERGE ... ON` condition so writers touch disjoint files. Retry with back-off. On Databricks, enable deletion vectors to get row-level concurrency.
- **Prevent:** one writer per table where possible. Schedule maintenance away from write windows.

### N.7 Replication lag (streaming lag)

Spark has no database replication. The nearest problem is a **stream falling behind its source**, or a DR copy (DEEP CLONE) falling behind.

- **Symptom:** dashboards show stale data. Kafka consumer lag grows.
- **Diagnose:** `query.lastProgress` (Python) – compare `inputRowsPerSecond` with `processedRowsPerSecond`, and check `durationMs.triggerExecution` against the trigger interval. Spark UI → Structured Streaming tab.
- **Root causes:** each micro-batch takes longer than the trigger interval. State store too large. Too few shuffle partitions in the checkpoint.
- **Fix:** add workers or cores. Cap the batch (`maxOffsetsPerTrigger`). Use RocksDB state (M.4). Set a watermark so old state is dropped.
- **Prevent:** alert on lag with a `StreamingQueryListener`. For DR clones, alert when the last clone is older than the RPO (G.6).

### N.8 Cache misses

- **Symptom:** repeated BI queries do not get faster. Query profile shows little data read from cache.
- **Diagnose:** Databricks query profile (disk cache and result cache details). `system.query.history` cache columns (⚠️ VERIFY column names such as `from_result_cache` and `read_io_cache_percent`). OSS: Spark UI → Storage tab.
- **Root causes:** non-deterministic functions (`current_timestamp()`, `rand()`) block the result cache. The table changed. Queries go to different warehouses or clusters. Disk cache not on (node type without local SSD). Warehouse auto-stopped, which clears the cache.
- **Fix:** take timestamps as parameters instead of `now()`. Route a dashboard to one warehouse. Use nodes with local SSD for the disk cache (E.3).
- **Prevent:** dashboard SQL review for non-deterministic functions.

### N.9 Connection leaks

- **Symptom:** the session count on STS, Kyuubi or a SQL warehouse keeps rising. Driver memory grows over days.
- **Diagnose:** STS / Kyuubi web UI session lists. Kyuubi REST: `curl http://<kyuubi_host>:10099/api/v1/sessions`.
- **Root causes:** client code opens a connection per request and never closes it. Long idle timeouts.
- **Fix:** close cursors and connections in `finally` / `with` blocks. Use a client-side pool (D.1 #6). Set server idle timeouts (D.1 #5).
- **Prevent:** load test the client and watch session count return to a baseline.

### N.10 Excessive "indexing"

Delta has no B-tree indexes, but you can still over-invest in layout and stats.

- **Symptom:** writes and `OPTIMIZE` are slow and costly, but reads do not improve.
- **Diagnose:** `SHOW TBLPROPERTIES <table>;` (look at `delta.dataSkippingNumIndexedCols`, `delta.dataSkippingStatsColumns`). `DESCRIBE DETAIL <table>;` (`clusteringColumns`). `system.storage.predictive_optimization_operations_history`.
- **Root causes:** Z-ORDER on many columns (each extra column weakens the others). Clustering keys no query filters on. Statistics collected on many wide string columns (default is the first 32 columns). Bloom filter indexes that nothing uses.
- **Fix:** 1–4 clustering keys chosen from real filter columns. Limit stats with `delta.dataSkippingStatsColumns = '<col1>,<col2>'`. Drop unused bloom filter indexes.
- **Prevent:** re-check keys against `system.query.history` filters each quarter (K.5).

### N.11 Poor partitioning

- **Symptom:** millions of tiny files. Slow planning. Or full-table scans despite filters.
- **Diagnose:** `DESCRIBE DETAIL <table>;` – compare `numFiles` and `sizeInBytes`. `SHOW PARTITIONS <table>;` for the count. Check `PartitionFilters` in `EXPLAIN FORMATTED`.
- **Root causes:** `PARTITIONED BY` a high-cardinality column (user ID, timestamp). Partitioning small tables. Filters that wrap the partition column in a function.
- **Fix:** Databricks guidance: do not partition tables under about 1 TB, and keep each partition at about 1 GB or more. Prefer liquid clustering (rewrite with `CREATE OR REPLACE TABLE ... CLUSTER BY ... AS SELECT`). Filter on the raw partition column.
- **Prevent:** table-design review before a table goes to production.

### N.12 Unnecessary background jobs

- **Symptom:** costs rise with no new workloads. Warehouses never auto-stop.
- **Diagnose:** H.11 Waste Hunt. `system.billing.usage` grouped by `usage_metadata.job_id` and `usage_metadata.warehouse_id`. `system.query.history` grouped by client application for warehouses that never go idle.
- **Root causes:** scheduled `OPTIMIZE` / `VACUUM` jobs **and** predictive optimization doing the same work. Streams left running for finished projects. Continuous pipelines that could be triggered. BI tools sending keep-alive or refresh queries that keep a warehouse awake. Dashboard schedules nobody reads.
- **Fix:** remove manual maintenance on tables with predictive optimization. Pause or delete orphaned jobs. Switch to `availableNow` triggers. Lower BI refresh rates.
- **Prevent:** an owner tag on every job and warehouse (cluster policy). Monthly review.

### N.13 Data skew (Spark-specific)

- **Symptom:** one or a few tasks run far longer than the rest. A stage sticks at "199/200".
- **Diagnose:** Spark UI → Stage → Summary Metrics: max task duration and input much larger than the median. `SELECT <key>, count(*) FROM <table> GROUP BY 1 ORDER BY 2 DESC LIMIT 20;`
- **Root causes:** a hot join or group key (NULLs, a default value, one huge customer).
- **Fix:** keep AQE skew join on (C.3). Filter or handle NULL keys separately. Broadcast the small side. For aggregations, salt the key (add a random suffix, aggregate twice).
- **Prevent:** profile key distribution when a new source is onboarded.

### N.14 Driver OOM from `collect()` (Spark-specific)

- **Symptom:** "Total size of serialized results of <n> tasks (<size>) is bigger than spark.driver.maxResultSize", or the driver dies with `OutOfMemoryError`. On Databricks: "The spark driver has stopped unexpectedly and is restarting".
- **Diagnose:** find `collect()`, `toPandas()`, `take(<large n>)` in the code. Check broadcast sizes in the plan (`BroadcastExchange`).
- **Root causes:** pulling a large result to the driver. A broadcast table bigger than expected. Many small jobs holding state on a shared driver.
- **Fix:** write results to a table instead of collecting them. Use `limit()` before `toPandas()`. Lower `spark.sql.autoBroadcastJoinThreshold`. Raise `spark.driver.memory` and `spark.driver.maxResultSize` only after that.
- **Prevent:** lint rule against bare `collect()` in production code.

> ⚠️ Danger: `spark.driver.maxResultSize=0` removes the limit. A single bad `collect()` can then crash the driver and every notebook attached to that cluster.

### N.15 Small files (Spark-specific)

- **Symptom:** slow reads and slow `MERGE`. Many files under 10 MB.
- **Diagnose:** `DESCRIBE DETAIL <table>;` average file size = `sizeInBytes / numFiles`.
- **Root causes:** streaming with short triggers. Writes with many output partitions. Over-partitioning (N.11).
- **Fix:** `OPTIMIZE <table>;`. Turn on `delta.autoOptimize.optimizeWrite` and `delta.autoOptimize.autoCompact`. Use predictive optimization on UC managed tables.
- **Prevent:** longer triggers or `availableNow`. Watch average file size per table weekly.

### N.16 Spill (Spark-specific)

- **Symptom:** "Spill (Memory)" and "Spill (Disk)" values in the stage page. Stages much slower than expected.
- **Diagnose:** Spark UI → Stages → Spill columns. Databricks query profile → spill metrics.
- **Root causes:** partitions too large for execution memory. Skew. Too many cores per executor.
- **Fix:** more shuffle partitions or a smaller AQE advisory size. Fewer cores per executor. More memory per node. Fix skew first.
- **Prevent:** alert on spill per job (J.2). Some spill is normal. Spill that is many times the input size is not.

### N.17 ANSI errors after upgrading to Spark 4.0 (Spark-specific)

- **Symptom:** jobs that ran on Spark 3.x fail with `[CAST_INVALID_INPUT]`, `[DIVIDE_BY_ZERO]`, `[ARITHMETIC_OVERFLOW]` or `[INVALID_ARRAY_INDEX]`.
- **Diagnose:** the error class names the function and the bad value. Check `SET spark.sql.ansi.enabled;`.
- **Root causes:** `spark.sql.ansi.enabled` is `true` by default since Spark 4.0. Bad values that used to become `NULL` now raise errors. On Databricks this arrives with the DBR version based on Spark 4.0 (⚠️ VERIFY which DBR first defaulted ANSI on for clusters).
- **Fix:** best: clean the data, or use the safe functions on purpose: `try_cast(<col> AS INT)`, `try_divide(<a>, <b>)`, `try_add`, `try_element_at`. Short-term: `SET spark.sql.ansi.enabled = false;` per job.
- **Prevent:** run the test suite with ANSI on **before** upgrading (it can be turned on in Spark 3.x too).

> ⚠️ Danger: setting `spark.sql.ansi.enabled=false` cluster-wide hides bad data again. Use it only as a short bridge with a removal date.

### N.18 Anti-patterns at a glance

| Anti-pattern | Why it hurts | Do this instead |
|---|---|---|
| Scheduled jobs on all-purpose clusters | Higher DBU rate, idle time billed | Job compute or serverless jobs (H.1) |
| `spark.sql.shuffle.partitions` left at 200 for every size of data | Too many tiny tasks or too few huge ones | AQE coalescing, or `auto` on Databricks |
| `PARTITIONED BY` a high-cardinality column | Small files, slow planning | Liquid clustering |
| `collect()` / `toPandas()` on big results | Driver OOM | Write to a table |
| Python UDFs for simple logic | Row-by-row, no Photon | Built-in functions |
| `VACUUM ... RETAIN 0 HOURS` | Breaks time travel and running readers | Keep the 7-day default |
| One huge shared cluster for everyone | Noisy neighbours, no cost owner | Policies, per-team compute, tags |
| Caching everything | Evicts useful data, memory pressure | Cache only data reused within the job |

**Official docs:** [Spark Web UI](https://spark.apache.org/docs/latest/web-ui.html) · [Spark ANSI compliance](https://spark.apache.org/docs/latest/sql-ref-ansi-compliance.html) · [Spark 3.5 to 4.0 SQL migration guide](https://spark.apache.org/docs/latest/sql-migration-guide.html) · [Delta concurrency control](https://docs.delta.io/latest/concurrency-control.html) · [Databricks: diagnose cost and performance issues](https://docs.databricks.com/aws/en/optimizations/spark-ui-guide/) · [Databricks: when to partition tables](https://docs.databricks.com/aws/en/tables/partitions)

---

## O. Quick Reference & Checklists

### O.1 Essential admin commands

Table-level SQL (`DESCRIBE HISTORY`, `OPTIMIZE`, `VACUUM`, `GRANT`) is in the [command file](../spark-sql-databricks.md). This list covers operating the engine and the platform.

| Task | OSS Spark | Databricks |
|---|---|---|
| Show all effective settings | `SET -v;` | `SET -v;` |
| Show / change one setting | `SET <key>;` / `SET <key>=<value>;` | same |
| Reset session settings | `RESET;` | same |
| Run SQL from the shell | `spark-sql -e "<sql>"` | `databricks api post /api/2.0/sql/statements --json '{"warehouse_id":"<id>","statement":"<sql>"}'` |
| Start / stop the SQL server | `sbin/start-thriftserver.sh` / `sbin/stop-thriftserver.sh` | `databricks warehouses start <id>` / `stop <id>` |
| Connect with JDBC | `beeline -u "jdbc:hive2://<host>:10000/<db>"` | JDBC URL from the warehouse's Connection details |
| List running apps / clusters | `yarn application -list` or `kubectl get pods -n <ns>` | `databricks clusters list` |
| Stop an app / cluster | `yarn application -kill <app_id>` | `databricks clusters delete <cluster_id>` (terminates; does not remove) |
| Read logs | `yarn logs -applicationId <app_id>` | cluster log delivery path or the cluster UI |
| Who am I | — | `databricks current-user me` |
| Run a job now | `spark-submit ...` | `databricks jobs run-now <job_id>` |
| Table health | `DESCRIBE DETAIL <table>;` | same |

### O.2 Top 20 parameters

Full details are in Section C. "Scope" values: **app** = set at submit or cluster start; **session** = `SET` at runtime; **table** = `TBLPROPERTIES`; **resource** = cluster or warehouse setting.

| # | Parameter | Default (version) | Starting point | Scope |
|---|---|---|---|---|
| 1 | `spark.executor.memory` | 1g (all) | 8–32g per executor | app |
| 2 | `spark.executor.cores` | 1 on YARN; all free cores in standalone | 4–5 | app |
| 3 | `spark.executor.memoryOverhead` | 10% of executor memory, min 384m | 10–20%; more with Python | app |
| 4 | `spark.driver.memory` | 1g | 4–16g | app |
| 5 | `spark.driver.maxResultSize` | 1g | keep; fix the `collect()` instead | app |
| 6 | `spark.sql.shuffle.partitions` | 200 | AQE on; Databricks `auto` | session |
| 7 | `spark.sql.adaptive.enabled` | true (3.2.0+) | true | session |
| 8 | `spark.sql.adaptive.advisoryPartitionSizeInBytes` | 64MB | 64–128MB | session |
| 9 | `spark.sql.adaptive.skewJoin.enabled` | true | true | session |
| 10 | `spark.sql.autoBroadcastJoinThreshold` | 10MB | 10–100MB | session |
| 11 | `spark.sql.files.maxPartitionBytes` | 128MB | 128MB; lower for wide rows | session |
| 12 | `spark.sql.ansi.enabled` | true (4.0+); false (3.x) | true | session |
| 13 | `spark.sql.cbo.enabled` | false | true for analytics with `ANALYZE` | session |
| 14 | `spark.dynamicAllocation.enabled` | false | true for batch (OSS) | app |
| 15 | `spark.dynamicAllocation.maxExecutors` | infinity | set a cap | app |
| 16 | `spark.memory.fraction` | 0.6 | keep | app |
| 17 | `spark.serializer` | `JavaSerializer` | `KryoSerializer` for RDD code | app |
| 18 | `autotermination_minutes` (Databricks cluster) | 120 (UI default) | 15–30 | resource |
| 19 | `auto_stop_mins` (Databricks SQL warehouse) | 45 pro/classic; 10 serverless | 10 serverless; 15–20 pro | resource |
| 20 | `delta.deletedFileRetentionDuration` | `interval 7 days` | keep 7 days or more | table |

### O.3 Performance checklist

- [ ] AQE is on and `spark.sql.shuffle.partitions` is not hand-set without a reason.
- [ ] Large tables use liquid clustering (or Z-ORDER) on real filter columns.
- [ ] No table is partitioned on a high-cardinality column.
- [ ] Average file size is in the 100 MB–1 GB range (`DESCRIBE DETAIL`).
- [ ] Join tables have fresh statistics (`ANALYZE TABLE`) or predictive optimization.
- [ ] Python UDFs have been replaced with built-in functions where possible.
- [ ] No production code calls `collect()` / `toPandas()` on unbounded data.
- [ ] Skew and spill checked in the Spark UI for the top 10 jobs.
- [ ] Photon tested (Databricks) and kept only where it lowers cost per run.

### O.4 Production readiness checklist

- [ ] Runtime is a supported LTS version (Databricks) or a maintained Spark line (OSS).
- [ ] Jobs run on job compute or serverless, not all-purpose clusters.
- [ ] Retries and timeouts set on every job task.
- [ ] Streaming checkpoints live on durable storage and are backed up.
- [ ] Event logs and cluster logs are delivered to storage.
- [ ] Workload profile (Section M) load tested with production-size data.
- [ ] Upgrade path tested in a staging workspace (K.4), including ANSI mode.
- [ ] DR plan written with tested RPO and RTO (G.5, G.6).

### O.5 Security checklist

- [ ] Unity Catalog in use. Grants go to groups, not to users.
- [ ] Jobs run as service principals, not personal accounts.
- [ ] No secrets in notebooks, code or `spark_conf`. Secrets come from secret scopes or a vault.
- [ ] Personal access tokens have a short lifetime, or OAuth is used instead.
- [ ] Row filters and column masks on sensitive tables.
- [ ] Private networking (Private Link / VPC) and IP access lists where required.
- [ ] Audit logs (`system.access.audit`) reviewed or exported to a SIEM.
- [ ] OSS: TLS and authentication on, and Kyuubi AuthZ or Ranger for shared SQL access.

### O.6 Monitoring checklist

- [ ] Spark History Server (OSS) or system tables (Databricks) enabled and retained.
- [ ] Alerts on job failure, duration regression and streaming lag.
- [ ] Alerts on warehouse queueing and on spill and GC time.
- [ ] Metrics exported to Prometheus, Datadog or a cloud monitor (J.3).
- [ ] Dashboard of the top 15 queries in J.5, reviewed weekly.

### O.7 Cost checklist

- [ ] Cluster policies enforce auto-termination, size caps and cost tags.
- [ ] Every all-purpose cluster has auto-termination of 30 minutes or less.
- [ ] Every SQL warehouse has a short auto-stop and a sensible `max_num_clusters`.
- [ ] Spot workers used for fault-tolerant batch jobs.
- [ ] Budget alerts and a monthly `system.billing.usage` report per team.
- [ ] Monthly Waste Hunt (H.11) done, with owners for each finding.
- [ ] Storage lifecycle rules and `VACUUM` / predictive optimization in place.

### O.8 Commonly used tools

| Tool | Use | Label |
|---|---|---|
| Spark Web UI and History Server | Job, stage, task and SQL plan analysis | Native |
| `spark-sql`, `spark-submit`, `beeline` | CLI access and job submission | Native |
| Databricks CLI / REST API / Terraform provider | Automate workspaces, compute, jobs and grants | Managed-service only |
| Databricks query profile and system tables | Query tuning, cost and audit | Managed-service only |
| Apache Kyuubi | Multi-tenant JDBC/ODBC gateway for Spark | External tool (OSS) |
| sparkMeasure | Task and stage metrics in code | External tool (OSS) |
| Prometheus + Grafana | Metrics and dashboards | External tool (OSS) |
| Datadog / New Relic | Hosted monitoring with Spark and Databricks integrations | External tool (commercial) |
| Delta Lake (`delta-spark`) | ACID tables on OSS Spark | External tool (OSS) |
| Unity Catalog OSS | Open catalog for non-Databricks engines | External tool (OSS) |

**Official docs:** [Spark configuration](https://spark.apache.org/docs/latest/configuration.html) · [Databricks CLI commands](https://docs.databricks.com/aws/en/dev-tools/cli/commands) · [Databricks best practices](https://docs.databricks.com/aws/en/getting-started/best-practices)

---

## Sources

Apache Spark (OSS):
- Configuration: https://spark.apache.org/docs/latest/configuration.html
- SQL performance tuning (AQE, joins, partitions): https://spark.apache.org/docs/latest/sql-performance-tuning.html
- Tuning guide (memory, serialization): https://spark.apache.org/docs/latest/tuning.html
- Monitoring and metrics: https://spark.apache.org/docs/latest/monitoring.html
- Security: https://spark.apache.org/docs/latest/security.html
- ANSI compliance: https://spark.apache.org/docs/latest/sql-ref-ansi-compliance.html
- SQL migration guide: https://spark.apache.org/docs/latest/sql-migration-guide.html
- Structured Streaming guide: https://spark.apache.org/docs/latest/streaming/index.html
- Release news and versions: https://spark.apache.org/news/ and https://spark.apache.org/versioning-policy.html

Databricks:
- Compute configuration and best practices: https://docs.databricks.com/aws/en/compute/
- SQL warehouses: https://docs.databricks.com/aws/en/compute/sql-warehouse/
- Runtime release notes and support lifecycle: https://docs.databricks.com/aws/en/release-notes/runtime/
- Cluster policies: https://docs.databricks.com/aws/en/admin/clusters/policies
- System tables: https://docs.databricks.com/aws/en/admin/system-tables/
- Unity Catalog: https://docs.databricks.com/aws/en/data-governance/unity-catalog/
- Predictive optimization: https://docs.databricks.com/aws/en/optimizations/predictive-optimization
- Liquid clustering: https://docs.databricks.com/aws/en/delta/clustering
- Disk cache: https://docs.databricks.com/aws/en/optimizations/disk-cache
- Secrets: https://docs.databricks.com/aws/en/security/secrets/

Delta Lake and ecosystem:
- Delta Lake documentation: https://docs.delta.io/latest/
- Apache Kyuubi: https://kyuubi.readthedocs.io/
- sparkMeasure: https://github.com/LucaCanali/sparkMeasure

**Related guides in this handbook:** [PostgreSQL](../postgresql/README.md) · [Hive](../hive/README.md) · [Command reference: Spark SQL / Databricks](../spark-sql-databricks.md)

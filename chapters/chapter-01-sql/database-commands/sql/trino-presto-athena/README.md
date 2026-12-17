# Trino / Presto / Athena — Architecture, Configuration & Efficiency Guide

> Commands reference: [../trino-presto-athena.md](../trino-presto-athena.md)
> Versions covered: Trino 480–484 (484 released 2026-10-15; needs Java 25) · PrestoDB 0.297–0.300 (0.300 released 2026-11-04) · Amazon Athena engine version 3 · Editions / services: Trino (open source, Apache 2.0), Starburst Enterprise and Starburst Galaxy (commercial Trino), PrestoDB (open source, Java workers and Presto C++ / Velox native workers), Amazon Athena (pay per TB scanned, or Capacity Reservations billed per DPU-hour), Amazon EMR (Trino or PrestoDB on managed clusters)
> Last verified: 2026-12-17

**How to read this guide.** The command file ([../trino-presto-athena.md](../trino-presto-athena.md)) shows *how to use* these engines: the CLI, catalogs, SQL, partition repair, CTAS, UNLOAD and table maintenance commands. This guide shows *how to run them well*: how they are built, what to configure, and how to get the most queries from the least hardware and the fewest scanned bytes.

Three products share one family tree, but they are **not interchangeable**:

- **Trino** is the open-source engine that forked from Presto in 2019 (first called PrestoSQL). It releases often, with a plain number (480, 481 … 484).
- **PrestoDB** is the original Presto, governed by the Presto Foundation (Linux Foundation). It uses 0.xxx versions (0.297 … 0.300). It also has a C++ worker called **Presto C++** (built on the Velox library).
- **Amazon Athena** is a serverless (no servers for you to manage) AWS service. Its SQL engine (engine version 3) is built from Trino and Presto code, but you cannot set `config.properties`. You control it through **workgroups**, quotas and table design.

Wherever the three behave differently, this guide gives each one its own sub-section or table row. **Never copy a Trino property into PrestoDB (or the other way round) without checking**: many names match but defaults differ, and some names exist only in one of them (for example, PrestoDB spill settings start with `experimental.`).

Defaults below were checked against the Trino 484 documentation (trino.io), the PrestoDB documentation (prestodb.github.io), and the AWS Athena User Guide. The running cluster is always the final source of truth:

```sql
-- Trino / PrestoDB: see session properties, their current values and defaults
SHOW SESSION;
SHOW SESSION LIKE 'query_max%';     -- Trino 400+ supports LIKE here; ⚠️ VERIFY on PrestoDB
```

```bash
# Trino: see each node's version and state
curl -s http://<coordinator>:8080/v1/info | jq .
```

**Change scopes used in this guide:**

- **restart**: set in `etc/config.properties`, `etc/node.properties` or `etc/jvm.config`. The node must restart.
- **session-level**: can also be set for one session with `SET SESSION <name> = <value>`. Many server properties have a session-property twin with underscores (e.g. `query.max-execution-time` → `query_max_execution_time`).
- **catalog reload**: set in `etc/catalog/<name>.properties`. Trino reads catalog files at startup (static catalogs), so in practice this is also a restart unless you use dynamic catalogs (`catalog.management=dynamic`).
- **managed-service only**: set in the Athena console, CLI, API or Terraform. There is no file to edit.

**Feature labels:** Native · Native (paid edition / license) · Managed-service only · External tool (OSS) · External tool (commercial).

---

## ⚡ Efficiency at a Glance

| Lever | What it saves | Type | Where configured | Section |
|---|---|---|---|---|
| Columnar formats (Parquet / ORC) with ZSTD or Snappy compression | 70–95% of bytes scanned versus CSV/JSON; Athena bills per byte scanned | Native | `CREATE TABLE ... WITH (format = 'PARQUET')`, `hive.storage-format`, `iceberg.file-format` | [F](#f-performance-tuning), [H](#h-resource-utilization--cost-optimization) |
| Partitioning + partition pruning (filter on partition columns) | Bytes scanned, splits scheduled, metastore calls | Native | Table DDL | [F](#f-performance-tuning) |
| Athena partition projection (and the Trino Hive equivalent) | Glue partition lookups and `MSCK REPAIR` runs on tables with many partitions | Native / Managed-service only | Table properties `projection.*` (Athena) / `partition_projection_*` (Trino Hive) | [F](#f-performance-tuning), [N](#n-troubleshooting--anti-patterns) |
| Dynamic filtering | Probe-side rows read in joins against small dimension tables | Native (on by default) | `enable-dynamic-filtering`, session `enable_dynamic_filtering` | [F](#f-performance-tuning) |
| Compact small files (`EXECUTE optimize`, Athena `OPTIMIZE`) | File-open overhead, S3 GET requests, planning time | Native | SQL on Iceberg / Delta tables | [K](#k-maintenance--administration) |
| Athena per-query data scanned limit | Stops one bad query from scanning (and billing) terabytes | Managed-service only | Workgroup `BytesScannedCutoffPerQuery` | [H](#h-resource-utilization--cost-optimization) |
| Athena workgroup data usage alerts | Catches runaway hourly/daily spend per team | Managed-service only | CloudWatch alarm + SNS | [H](#h-resource-utilization--cost-optimization) |
| Athena query result reuse | Re-running identical dashboard queries for free within a max age | Managed-service only | Per query (console, API, JDBC/ODBC) | [E](#e-caching--resource-optimization) |
| Athena Capacity Reservations (DPUs) | Predictable cost for steady heavy use; no per-TB charges; no DML quota queuing | Managed-service only | `aws athena create-capacity-reservation` | [H](#h-resource-utilization--cost-optimization) |
| Resource groups (Trino / PrestoDB) | Stops one team or one dashboard from starving the cluster; caps concurrency and memory | Native | `etc/resource-groups.json` or a database | [D](#d-connection-management--pooling), [H](#h-resource-utilization--cost-optimization) |
| `query.max-memory` / `query.max-memory-per-node` sized from the heap | Out-of-memory kills, failed queries that waste the work already done | Native | `config.properties` (restart) | [C](#c-configuration-reference) |
| Spill to disk on fast local SSD | Lets big joins and aggregations finish on smaller (cheaper) workers | Native | `spill-enabled` (Trino) / `experimental.spill-enabled` (PrestoDB) | [C](#c-configuration-reference) |
| Fault-tolerant execution (`retry-policy=TASK`) on a batch cluster | Re-running whole multi-hour ETL queries after one worker dies; allows spot instances | Native (Trino only) | `config.properties` + `exchange-manager.properties` | [C](#c-configuration-reference), [G](#g-scalability--high-availability) |
| Trino filesystem cache (Alluxio-based) on worker SSD | Repeated object-storage reads (latency and GET request cost) | Native (Trino 439+ ⚠️ VERIFY exact version) | Catalog `fs.cache.enabled=true` | [E](#e-caching--resource-optimization) |
| Metastore and Iceberg metadata caching | Glue / Hive Metastore round trips during planning | Native | `hive.metastore-cache-ttl`, `iceberg.metadata-cache.enabled` | [E](#e-caching--resource-optimization) |
| `query.max-scan-physical-bytes` / `hardPhysicalDataScanLimit` | Caps bytes a query (or a group) may read on self-managed Trino | Native (Trino) | `config.properties` / `resource-groups.json` | [H](#h-resource-utilization--cost-optimization) |
| Autoscale workers with graceful shutdown (and spot for FTE clusters) | Idle worker hours at night and weekends | Native + platform (Kubernetes HPA/KEDA, EMR managed scaling) | `shutdown.grace-period`, cluster autoscaler | [H](#h-resource-utilization--cost-optimization) |
| Table statistics (`ANALYZE`) for the cost-based optimizer | Bad join orders and broadcast choices that waste CPU and memory | Native | SQL `ANALYZE <table>` | [F](#f-performance-tuning) |
| S3 lifecycle rules on Athena result and spill buckets | Storage for old query results and partial multipart uploads | Native (S3) | S3 bucket lifecycle | [H](#h-resource-utilization--cost-optimization) |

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

Trino, PrestoDB and Athena are **distributed SQL query engines**. A query engine reads data and computes answers, but it does **not own the data**. The data stays where it already lives: files in object storage (Amazon S3, Google Cloud Storage, Azure Blob, HDFS), or tables inside other databases (PostgreSQL, MySQL, Kafka, and many more).

This is the single most important idea in this guide. Because the engine stores nothing:

- There is no buffer pool of table pages to tune, no write-ahead log, no vacuum and no replication of data.
- Most performance and cost comes from **how much data a query must read** (file format, compression, partitioning, file sizes) and **how well work is spread** across machines.
- High availability means "can I re-run the query somewhere else", not "is my data safe". Data safety is the job of the storage layer.

Key words, defined once:

- **Catalog**: a named connection to one data source. `hive`, `iceberg` and `pg` could all be catalogs. In Trino and PrestoDB, each catalog is one file in `etc/catalog/`.
- **Connector**: the plugin that knows how to talk to one kind of source (Hive, Iceberg, Delta Lake, PostgreSQL …). A catalog uses exactly one connector.
- **Schema** and **table**: as in any database. A full table name is `catalog.schema.table`.
- **Metastore**: the service that stores table definitions for files in a lake: the Hive Metastore (HMS), the AWS Glue Data Catalog, or an Iceberg REST catalog.
- **Split**: a small piece of a table that one worker thread can read on its own (for example, part of one Parquet file).

```mermaid
flowchart LR
  C[Client: CLI / JDBC / BI tool] -->|HTTP| CO[Coordinator]
  CO -->|metadata| MS[(Metastore: HMS / Glue / Iceberg REST)]
  CO -->|tasks + splits| W1[Worker 1]
  CO -->|tasks + splits| W2[Worker 2]
  CO -->|tasks + splits| W3[Worker N]
  W1 <-->|exchange: shuffled pages| W2
  W2 <-->|exchange| W3
  W1 --> S3[(Object storage: S3 / GCS / ADLS / HDFS)]
  W2 --> S3
  W3 --> DB[(Other databases via connectors)]
```

### A.2 Coordinator and worker model

**Trino and PrestoDB (self-managed):**

- **Coordinator**: one Java process that accepts client queries over HTTP, parses and plans them, asks the metastore for metadata, splits the plan into **stages**, and schedules **tasks** on workers. It also tracks the state of every query and returns results to the client.
- **Workers**: Java processes (or C++ processes for Presto C++) that run tasks. Each worker reads splits from storage, processes rows in memory, and sends intermediate data to other workers. This hand-off is called the **exchange**.
- **Discovery**: workers announce themselves to the coordinator's discovery service at `discovery.uri`. The coordinator only schedules work on nodes it has seen announce.
- A **single-node** setup (coordinator that also does work) is fine for development. In production, set `node-scheduler.include-coordinator=false` so the coordinator only plans and schedules.
- There is normally **one active coordinator** per cluster. It is a single point of failure for running queries (see [G](#g-scalability--high-availability)). PrestoDB also has a disaggregated mode with several coordinators and a resource manager ⚠️ VERIFY current status.

**Amazon Athena:** AWS runs the coordinators and workers for you. You never see them. You submit a query to a **workgroup** (see A.11), Athena assigns compute, and results are written to S3 (or to managed query results). With **Capacity Reservations**, AWS sets aside a fixed number of **DPUs** (Data Processing Units; 1 DPU is about 4 vCPU and 16 GB of memory) for your workgroups.

### A.3 Storage model

There is no engine storage. Two kinds of storage matter:

1. **Table data** in object storage or in another database, reached through connectors.
2. **Engine scratch space** on the workers' local disks:
   - spill files (when memory runs out and spill is on),
   - the filesystem cache (Trino),
   - logs and heap dumps.

   With fault-tolerant execution, a third kind appears: the **exchange storage** (an S3, GCS, Azure Blob or HDFS location where tasks write intermediate data so it survives a worker failure).

Table formats matter a lot:

| Format | What it is | Why it matters here |
|---|---|---|
| Plain Hive tables (Parquet/ORC/CSV/JSON files in folders) | Folders as partitions, files as data | Simple, but small files and partition listing slow things down |
| **Apache Iceberg** | Open table format with snapshots, manifests and hidden partitioning | Fast planning from metadata, time travel, `optimize`, row-level deletes. The preferred format for new lakes on all three engines |
| **Delta Lake** | Open table format from Databricks | Readable and writable by Trino; readable by Athena ⚠️ VERIFY Athena write support |
| **Apache Hudi** | Open table format focused on upserts | Read support in Trino and Athena |

### A.4 The read path and query lifecycle

1. The client sends SQL over HTTP (`POST /v1/statement`) to the coordinator.
2. The coordinator **parses** and **analyzes** the query. It calls the metastore for table and column metadata.
3. The **planner and optimizer** build a logical plan, then a distributed plan. They push filters and projections into the connector (**predicate pushdown**), prune partitions, choose join order and join type (broadcast or partitioned).
4. The plan is cut into **stages**. Each stage runs as many **tasks**; each task runs **drivers** (single-threaded pipelines of **operators**).
5. The coordinator asks the connector for **splits** and hands them to workers.
6. Workers read data in **pages** (columnar batches in memory), process them, and exchange pages between stages.
7. The final stage streams results back. The client pulls them page by page over HTTP (`nextUri`). If the client stops pulling, the query waits and may hit `query.client.timeout`.

> Practical consequence: a slow BI tool that pulls results slowly keeps a query, its memory and its queue slot alive. Use `LIMIT`, or write large outputs with CTAS / `UNLOAD` instead of streaming millions of rows to a client.

### A.5 Write path

Writes go through connectors: `INSERT`, `CREATE TABLE AS SELECT` (CTAS), `MERGE`, `UPDATE`, `DELETE` (row-level changes need a table format that supports them, such as Iceberg or Delta Lake).

- Each writer task writes files. Many writers → many small files. Trino's **writer scaling** (`scale-writers`, `task.scale-writers.enabled`) adds writers only when data volume justifies it.
- The Hive and Iceberg connectors limit how many partitions one writer may open at once (`hive.max-partitions-per-writers`, `iceberg.max-partitions-per-writer`, both default 100).
- **Athena** has a hard limit: a CTAS or `INSERT INTO` can write to at most **100 partitions** per query. The command file shows the workaround.

### A.6 Memory model

Memory is the resource that most often limits these engines.

**Trino:**

- Each worker has one JVM heap (`-Xmx` in `jvm.config`).
- A query's memory on one worker is capped by `query.max-memory-per-node` (user memory). Across the cluster it is capped by `query.max-memory` (user memory) and `query.max-total-memory` (user + system memory).
- `memory.heap-headroom-per-node` is set aside for allocations Trino does not track.
- **Rule:** `query.max-memory-per-node` + `memory.heap-headroom-per-node` must be **less than** the heap. Otherwise the server refuses to start.
- When the cluster runs out of memory, the **low-memory killer** (`query.low-memory-killer.policy`) chooses a query to kill so the others can finish.
- Memory limits per query are **not** enforced the same way under `retry-policy=TASK`. There, the scheduler sizes tasks with `fault-tolerant-execution-task-memory` instead.

**PrestoDB:** the same idea, with different names and defaults. PrestoDB separates `query.max-memory-per-node` (user, default 10% of heap) from `query.max-total-memory-per-node` (user + system, default 2× the user value). The low-memory killer is **off** by default (`none`). See [C.2](#c2-memory).

**Athena:** you cannot set memory. A query that needs too much memory fails with errors such as `Query exhausted resources at this scale factor`. The fix is to change the query or the data layout (see [N](#n-troubleshooting--anti-patterns)).

### A.7 CPU and threading model

- Each worker runs a pool of worker threads (`task.max-worker-threads`). Drivers take turns on these threads in short time slices, so one large query cannot hold a thread forever.
- `task.concurrency` sets how many parallel drivers a task uses for operators such as joins and aggregations.
- Splits are queued per node (`node-scheduler.max-splits-per-node`) so threads always have work ready.
- **Presto C++ (PrestoDB)** replaces the Java worker with a native C++ worker built on Velox. It uses vectorized execution and its own memory manager. It needs separate configuration ⚠️ VERIFY property set before use.

### A.8 Indexes

These engines have **no indexes of their own**. They rely on the data layout and on the file format:

- **Partition pruning**: skip whole folders (or Iceberg partitions) that cannot match the filter.
- **File-level and row-group statistics**: Parquet and ORC store min/max per column per row group (and Iceberg stores them per file). The reader skips row groups whose range cannot match.
- **Bloom filters**: Parquet and ORC can store Bloom filters for chosen columns; Trino can use them.
- **Sorting and bucketing**: sort data by a common filter column so min/max ranges do not overlap, and stats-based skipping works much better.
- **Connector pushdown**: for a database connector (for example PostgreSQL), the filter is sent to that database, which then uses its own indexes.

### A.9 Transactions and consistency

- Each query is its own transaction. Multi-statement transactions are limited and connector-dependent.
- **Iceberg and Delta Lake** give snapshot isolation per table: a query reads one consistent snapshot, and a write commits a new snapshot atomically.
- **Plain Hive tables** have no isolation: a query may see a half-written folder. Write to a new location, then swap.
- **Athena**: the same rules apply. Use Iceberg tables when you need `UPDATE`, `DELETE` or `MERGE`.

### A.10 Distribution model

There is no data sharding to configure. Distribution happens **per query**:

- **Source stages** read splits in parallel across all workers.
- **Hash-partitioned exchanges** shuffle rows by a key so joins and group-bys can run in parallel.
- **Broadcast joins** copy a small table to every worker.
- The number of hash partitions per stage is controlled by `query.max-hash-partition-count` (Trino; session `max_hash_partition_count`, default 100).

### A.11 Deployment models

| Model | Product | Who runs it | Billing | Notes |
|---|---|---|---|---|
| Self-managed on VMs or bare metal | Trino, PrestoDB | You | Your hardware | Full control of every property |
| Kubernetes (Helm chart) | Trino (official `trinodb/charts`), PrestoDB ⚠️ VERIFY official chart | You | Your cluster | Easy worker autoscaling; use graceful shutdown |
| Amazon EMR | Trino or PrestoDB | AWS runs the VMs; you set properties through EMR configuration classifications | EC2 + EMR fee | Managed scaling and spot instances; see [H](#h-resource-utilization--cost-optimization) |
| Starburst Enterprise | Trino (commercial distribution) | You | License | Adds enterprise connectors, security and management. External tool (commercial) |
| Starburst Galaxy | Trino (SaaS) | Starburst | Usage based | Clusters with auto-suspend. External tool (commercial) |
| **Amazon Athena** | Athena engine v3 | AWS (serverless) | Per TB scanned **or** per DPU-hour (Capacity Reservations) | No servers, no properties, controls through workgroups |

**Athena workgroups** are the unit of control in Athena. A workgroup sets:

- the result location and encryption,
- the engine version,
- per-query data limits,
- whether settings are enforced over client-side settings,
- and its CloudWatch metrics.

Think of a workgroup as "one team, one budget, one set of rules".

---

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Product | Label | Good for | Notes |
|---|---|---|---|---|
| Tarball (`trino-server-<version>.tar.gz`) | Trino | Native | VMs, bare metal | Unpack, add `etc/`, run `bin/launcher` |
| Docker image `trinodb/trino:<version>` | Trino | Native | Dev, CI, Kubernetes | The command file shows the `docker run` |
| Helm chart `trinodb/trino` | Trino | External tool (OSS) | Kubernetes | Separate coordinator and worker Deployments |
| Tarball `presto-server-<version>.tar.gz` | PrestoDB | Native | VMs | Same `etc/` layout as Trino |
| Docker image `prestodb/presto:<version>` | PrestoDB | Native | Dev, CI | ⚠️ VERIFY image name and tags for 0.300 |
| Amazon EMR release with Trino or PrestoDB | Trino, PrestoDB | Managed-service only | AWS clusters | Choose the application at cluster creation; versions depend on the EMR release |
| Starburst Enterprise / Galaxy | Trino | External tool (commercial) | Enterprise support, SaaS | — |
| Amazon Athena | Athena | Managed-service only | Serverless SQL on S3 | Nothing to install; create a workgroup |

### B.2 Version management

- **Trino** ships a new numbered release every few weeks. There are no long-term support branches in the open-source project. Plan to upgrade every few months, and read every release note between your version and the target (properties are renamed and removed regularly).
- **Java:** Trino 484 needs **Java 25** (25.0.1 or newer). Eclipse Temurin is the recommended JDK. The Docker image already bundles the right JDK.
- **PrestoDB** releases 0.xxx versions roughly every few months (0.297 April 2026 → 0.300 November 2026). Check its Java requirement in the release notes ⚠️ VERIFY Java version for 0.300.
- **Athena:** AWS manages the engine version per workgroup. Engine version 3 is current. AWS adds Trino and Presto features to it continuously, so behaviour can change without a version number change. Pin the engine version on important workgroups and read the Athena release notes.
- **Rule for all three:** every node in a Trino or PrestoDB cluster must run the **same version**. Upgrade the whole cluster at once (or run a second cluster and move traffic).

### B.3 Config file locations (Trino and PrestoDB)

```text
<install-dir>/
├── bin/launcher                 # start | stop | restart | run | status | kill
├── etc/
│   ├── node.properties          # node identity and data directory
│   ├── jvm.config               # JVM flags, one per line
│   ├── config.properties        # server properties (coordinator or worker)
│   ├── log.properties           # log levels, e.g. io.trino=INFO
│   ├── resource-groups.properties   # selects the resource-group manager (optional)
│   ├── resource-groups.json     # resource groups (optional)
│   ├── exchange-manager.properties  # fault-tolerant execution storage (optional, Trino)
│   ├── access-control.properties    # file-based or other access control (optional)
│   └── catalog/
│       ├── hive.properties      # one file per catalog
│       ├── iceberg.properties
│       └── pg.properties
└── var/ (or node.data-dir)      # logs, PID file
```

**Environment variables in config files.** Trino replaces `${ENV:<VARIABLE>}` in property files with the value of an environment variable. Use it for secrets, as the command file does for the PostgreSQL password. Do not commit passwords into `etc/`.

### B.4 Minimal production files (Trino)

`etc/node.properties` (every node, with a unique `node.id`):

```properties
node.environment=<production>
node.id=<unique-id-for-this-node>
node.data-dir=/var/trino/data
```

`etc/jvm.config` (Trino 484, from the deployment docs; change only `-Xmx`):

```text
-server
-Xmx54G
-XX:InitialRAMPercentage=80
-XX:MaxRAMPercentage=80
-XX:G1HeapRegionSize=32M
-XX:+ExplicitGCInvokesConcurrent
-XX:+ExitOnOutOfMemoryError
-XX:+HeapDumpOnOutOfMemoryError
-XX:-OmitStackTraceInFastThrow
-XX:ReservedCodeCacheSize=512M
-XX:PerMethodRecompilationCutoff=10000
-XX:PerBytecodeRecompilationCutoff=10000
-Djdk.attach.allowAttachSelf=true
-Djdk.nio.maxCachedBufferSize=2000000
--add-modules=jdk.incubator.vector
```

> Heap sizing rule: give the JVM **70–85% of the machine's memory** (for example `-Xmx54G` on a 64 GB node). Leave the rest for the operating system, the JVM's own off-heap memory and the page cache. Turn **swap off**. Heaps larger than 32 GB are fine for Trino. If you use `-Xmx`, it takes priority over the `RAMPercentage` flags.

`etc/config.properties` on the **coordinator**:

```properties
coordinator=true
node-scheduler.include-coordinator=false
http-server.http.port=8080
discovery.uri=http://<coordinator-host>:8080
```

`etc/config.properties` on each **worker**:

```properties
coordinator=false
http-server.http.port=8080
discovery.uri=http://<coordinator-host>:8080
```

### B.5 Docker Compose example (dev / CI)

A one-coordinator, one-worker Trino cluster with a mounted catalog folder. It is for learning and CI only.

```yaml
services:
  trino-coordinator:
    image: trinodb/trino:484
    ports: ["8080:8080"]
    volumes:
      - ./coordinator/config.properties:/etc/trino/config.properties:ro
      - ./catalog:/etc/trino/catalog:ro
  trino-worker:
    image: trinodb/trino:484
    depends_on: [trino-coordinator]
    volumes:
      - ./worker/config.properties:/etc/trino/config.properties:ro
      - ./catalog:/etc/trino/catalog:ro
```

In the image, the config folder is `/etc/trino`. The coordinator file sets `discovery.uri=http://trino-coordinator:8080`.

### B.6 Kubernetes notes

- Use the official Helm chart. Run the coordinator as a single replica and workers as a Deployment you can scale.
- Set memory **requests = limits** for workers, and size `-Xmx` from the container limit (about 80%), not from the host.
- Give workers a `terminationGracePeriodSeconds` longer than `shutdown.grace-period` plus your longest query, and use graceful shutdown in a `preStop` hook (see [H.5](#h5-autoscaling-options-and-limits)).
- Put spill and cache directories on local NVMe volumes (`emptyDir` on fast disks, or local persistent volumes), never on network disks if you can avoid it.
- Store secrets in Kubernetes Secrets and expose them as environment variables for `${ENV:...}`.

### B.7 Operating system settings (Linux)

From the Trino deployment requirements, for the user that runs Trino (`/etc/security/limits.conf`):

```text
trino soft nofile 131072
trino hard nofile 131072
```

Also:

- **Swap off** (`vm.swappiness` set low or swap removed). A swapping JVM looks like a dead node.
- Fast local disks (NVMe) for spill and cache.
- Network: workers exchange a lot of data. Use 10 Gbit/s or faster, and keep all nodes in one availability zone to avoid cross-zone transfer fees (see [H.8](#h8-network-and-egress-cost-notes-cloud)).

### B.8 Dev / staging / prod differences

| Setting | Dev | Staging | Production |
|---|---|---|---|
| Topology | Single node (`node-scheduler.include-coordinator=true`) | Small cluster | Dedicated coordinator + N workers |
| `-Xmx` | 2–4 GB | Same node type as prod, fewer nodes | 70–85% of RAM |
| Resource groups | Off | Same file as prod | On, with per-team groups |
| Spill | Off | On if prod has it | On for batch clusters |
| Authentication | None (HTTP) | Same as prod | HTTPS + LDAP/OAuth2/Kerberos |
| Athena | Shared dev workgroup with a small per-query limit | Per-team workgroup | Per-team workgroup, enforced settings, alerts |

### B.9 Config validation commands

Trino and PrestoDB have no separate "check config" command. A bad property name or value stops the server at startup with a clear error. Run in the foreground first:

```bash
bin/launcher run          # foreground; stop with Ctrl+C. Errors print to the console
bin/launcher start        # background
bin/launcher status
tail -f <node.data-dir>/var/log/server.log
```

After startup, check from SQL:

```sql
SELECT node_id, http_uri, node_version, coordinator, state FROM system.runtime.nodes;
SHOW CATALOGS;
SHOW SESSION;
```

For Athena, validate a workgroup with the CLI:

```bash
aws athena get-work-group --work-group <workgroup> --query 'WorkGroup.Configuration'
```

---

## C. Configuration Reference

**How to read the tables.** *Default* is what the product ships with, checked against the Trino 484 docs and the PrestoDB docs. *Starting point* is a rule to begin load testing from, not a guaranteed best value. *Change scope* is one of: **restart** (`config.properties`, `node.properties`, `jvm.config`), **session-level** (the property also has a `SET SESSION` twin, shown in brackets), **catalog reload** (`etc/catalog/*.properties`), or **managed-service only** (Athena workgroup or service quota). Sizes use units such as `20GB`, `512MB`; durations use units such as `5m`, `1h`, `7d`.

Trino and PrestoDB rows are kept in **separate tables**. A property with the same name may have a different default, or may not exist in the other product.

```sql
-- Session-level change (Trino and PrestoDB): lasts until the session ends
SET SESSION query_max_execution_time = '30m';
SET SESSION join_distribution_type = 'PARTITIONED';
-- Catalog session property: prefix with the catalog name
SET SESSION hive.<catalog_session_property> = <value>;
RESET SESSION query_max_execution_time;
```

```bash
# CLI: set session properties at connect time
trino --server https://<coordinator>:8443 --session query_max_execution_time=30m --source <app-name>
```

### C.1 Node and JVM

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `node.environment` | Cluster name. All nodes in a cluster must match | string | none (required) | `production`, `staging` | restart | Discovery | Always | Mismatch = node is not joined |
| `node.id` | Unique, stable ID of this node | string | none | Hostname or UUID; keep it across restarts | restart | Node tracking, cache affinity | Always | Changing it looks like a new node |
| `node.data-dir` | Where logs and runtime data go | path | none | `/var/trino/data` on local disk | restart | Disk usage | Always | — |
| `-Xmx` (`jvm.config`) | JVM heap size | bytes | none | 70–85% of RAM | restart | All memory limits below | Always | Too high → OS out of memory; too low → queries fail |
| `-XX:+ExitOnOutOfMemoryError` (`jvm.config`) | Kill the JVM on an OOM instead of limping on | flag | in recommended file | Keep | restart | Stability | Never remove | Node restarts; running queries on it fail |
| `-XX:+HeapDumpOnOutOfMemoryError` | Write a heap dump on OOM | flag | in recommended file | Keep, but point it to a disk with room | restart | Disk space | Debugging | Dumps are as big as the heap |

**Official docs:** https://trino.io/docs/current/installation/deployment.html

### C.2 Memory

**Trino 484:**

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `query.max-memory` | Max user memory one query may use across the cluster | size | `20GB` (484) | Workers × `query.max-memory-per-node` × 0.5–0.8 for big-query clusters; lower for many-small-query clusters | restart (session `query_max_memory` can only lower it ⚠️ VERIFY) | Which queries can run; failures with `EXCEEDED_GLOBAL_MEMORY_LIMIT` | Big joins fail, or one query starves others | Higher = fewer concurrent big queries |
| `query.max-memory-per-node` | Max user memory one query may use on one worker | size | 30% of heap (484) | 30–40% of heap for mixed workloads; up to ~50% for a few big queries | restart | Largest join/aggregation per node | Failures with `EXCEEDED_LOCAL_MEMORY_LIMIT` | Must keep `max-memory-per-node + heap-headroom-per-node < heap` |
| `query.max-total-memory` | Max user + system memory per query across the cluster | size | 2 × `query.max-memory` | Keep the default ratio | restart | Same as above | Rarely | — |
| `memory.heap-headroom-per-node` | Heap kept back for untracked allocations | size | 30% of heap (484) | Default; lower to 20% only after watching GC and heap use | restart | Stability under load | You need more per-node query memory | Too low → JVM OOM crashes the node |
| `query.low-memory-killer.policy` | Which query to kill when the cluster is out of memory | enum `none`, `total-reservation`, `total-reservation-on-blocked-nodes` | `total-reservation-on-blocked-nodes` | Default | restart | Which query fails | Rarely | `none` lets the cluster stall |
| `task.low-memory-killer.policy` | Which task to kill under FTE (`retry-policy=TASK`) | enum | `total-reservation-on-blocked-nodes` | Default | restart | Task retries | Rarely | — |
| `query.max-cpu-time` | Max CPU time per query across the cluster | duration | `1_000_000_000d` (effectively unlimited) | Set per cluster, e.g. `24h` on interactive clusters ⚠️ VERIFY session twin | restart | Runaway CPU | Shared clusters | Kills long legitimate ETL |

```properties
# etc/config.properties: memory on 10 workers with -Xmx54G (starting point)
query.max-memory-per-node=16GB        # ~30% of 54 GB
memory.heap-headroom-per-node=12GB    # 16 + 12 = 28 GB < 54 GB heap
query.max-memory=100GB                # 10 workers × 16 GB × ~0.6
query.max-total-memory=200GB
```

**PrestoDB (0.29x–0.300) — different defaults:**

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `query.max-memory-per-node` | Max **user** memory per query per node | size | JVM max × 0.1 | 20–30% of heap | restart | Per-node query size | `EXCEEDED_LOCAL_MEMORY_LIMIT` | — |
| `query.max-total-memory-per-node` | Max user + system memory per query per node (exists in PrestoDB, removed in Trino) | size | `query.max-memory-per-node` × 2 | Keep ratio; total + headroom < heap | restart | Per-node query size | With the above | — |
| `query.max-memory` | Max user memory per query, cluster-wide | size | `20GB` | As for Trino | restart | — | — | — |
| `query.max-total-memory` | Max total memory per query, cluster-wide | size | `query.max-memory` × 2 | Default ratio | restart | — | — | — |
| `memory.heap-headroom-per-node` | Reserved heap | size | JVM max × 0.3 | Default | restart | Stability | — | — |
| `query.low-memory-killer.policy` | Which query to kill when out of memory | enum | `none` | `total-reservation-on-blocked-nodes` | restart | Cluster recovers from memory deadlock | Always on shared clusters | A query is killed instead of the cluster stalling |

```properties
# PrestoDB etc/config.properties: memory (starting point, -Xmx54G)
query.max-memory-per-node=12GB
query.max-total-memory-per-node=16GB
memory.heap-headroom-per-node=12GB    # 16 + 12 < 54
query.max-memory=80GB
query.max-total-memory=120GB
query.low-memory-killer.policy=total-reservation-on-blocked-nodes
```

**Athena:** no memory settings. **Managed-service only**: with Capacity Reservations, Athena assigns between 4 and 124 DPUs to each DML query (DDL uses 4 DPUs) ⚠️ VERIFY whether you can set a per-query DPU value.

**Official docs:** https://trino.io/docs/current/admin/properties-resource-management.html · https://prestodb.github.io/docs/current/admin/properties.html

> ⚠️ Danger: if `query.max-memory-per-node` + `memory.heap-headroom-per-node` is greater than or equal to the heap, the Trino server will not start. On PrestoDB, use `query.max-total-memory-per-node` in this check.

### C.3 Query management and timeouts (Trino 484)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `query.max-execution-time` [`query_max_execution_time`] | Max time a query may **run** (not counting queue time) | duration | `100d` | `30m`–`2h` on interactive clusters | session-level | Runaway queries | Shared/BI clusters | Long ETL needs its own cluster or group |
| `query.max-run-time` [`query_max_run_time`] | Max wall time including queued and planning time | duration | `100d` | A bit above max-execution-time | session-level | Hung clients | — | — |
| `query.max-planning-time` | Max planning time | duration | `10m` | Default | restart | Coordinator CPU | Huge `IN` lists or many-partition tables | — |
| `query.client.timeout` | Cancel a query if the client stops polling for this long | duration | `5m` | `5m`; lower for BI | restart | Abandoned queries | Clients that disappear | Too low cancels slow clients |
| `query.max-scan-physical-bytes` [`query_max_scan_physical_bytes`] | Max bytes a query may read from storage | size | none (unlimited) | e.g. `1TB` on interactive clusters | session-level | Scan cost | Cost control | Kills legitimate large scans |
| `query.max-write-physical-size` | Max bytes a query may write | size | none | Set on shared clusters ⚠️ VERIFY session twin | restart | Storage growth | — | — |
| `query.max-output-data-size` | Max result size returned to the client | size | none | e.g. `1GB` for BI clusters ⚠️ VERIFY session twin | restart | Coordinator load | Users pulling huge results | Forces CTAS/UNLOAD for exports |
| `query.max-stage-count` | Max stages per query | count | `150` | Default | restart | Coordinator memory | Generated SQL fails | — |
| `query.max-length` | Max SQL text length | characters | `1,000,000` | Default | restart | Coordinator memory | Generated SQL | — |
| `query.max-history` | Finished queries kept in memory | count | `100` | 100–1000 | restart | Coordinator heap | Debugging needs more history | More heap |
| `query.min-expire-age` | How long finished query info is kept | duration | `15m` | Default | restart | Coordinator heap | — | — |
| `query.remote-task.max-error-duration` | How long to retry an unreachable worker before failing the query | duration | `1m` | Default | restart | Failure detection | Flaky networks | Longer hangs |
| `query.execution-policy` [`execution_policy`] | Schedule stages all at once or in phases | enum `phased`, `all-at-once` | `phased` | Default | session-level | Memory peaks | — | `all-at-once` uses more memory |
| `query.max-hash-partition-count` [`max_hash_partition_count`] | Hash partitions per shuffle stage | count | `100` | Default; raise for clusters > 100 workers | session-level | Parallelism of joins/aggregations | Very large clusters | More small tasks |
| `query.min-hash-partition-count` | Lower bound of the above | count | `4` | Default | session-level ⚠️ VERIFY | — | — | — |
| `query.max-writer-task-count` | Max writer tasks per query | count | `100` | Default | session-level ⚠️ VERIFY | File count | Too many small files | Fewer writers = slower writes |
| `query.determine-partition-count-for-write-enabled` | Pick write partition count from data size | boolean | `false` | Test `true` on write-heavy clusters | session-level ⚠️ VERIFY | File sizes | — | — |

**PrestoDB:** the timeouts `query.max-execution-time` and `query.max-run-time` were not found on the PrestoDB properties page during verification ⚠️ VERIFY before use. `query.client.timeout` and `query.max-memory` exist in both.

**Official docs:** https://trino.io/docs/current/admin/properties-query-management.html

### C.4 Spill to disk

**Spill** means: when an operator (join, aggregation, sort, window) runs out of memory, it writes part of its state to local disk and continues, instead of failing. It trades speed for success.

**Trino 484:**

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `spill-enabled` [`spill_enabled`] | Turn spill on | boolean | `false` | `true` on batch clusters | session-level | Memory failures | Big joins/aggregations fail | Much slower when it happens |
| `spiller-spill-path` | Directories for spill files | paths (comma list) | none (required if spill is on) | One directory per local NVMe disk; **not** the OS disk | restart | Disk I/O | Always with spill | Slow disks make spill painful |
| `spiller-max-used-space-threshold` | Stop spilling to a disk that is this full | ratio | `0.9` | Default | restart | Disk full safety | — | — |
| `spiller-threads` | Spill threads | count | number of spill directories × 2, minimum 4 | Default | restart | Spill speed | — | — |
| `max-spill-per-node` | Total spill per node, all queries | size | `100GB` | 50–70% of spill disk size | restart | Disk use | — | — |
| `query-max-spill-per-node` | Spill per query per node | size | `100GB` | Lower than above | restart | One query filling disk | — | — |
| `aggregation-operator-unspill-memory-limit` | Memory used when reading spilled aggregation data back | size | `4MB` | Default | restart | — | — | — |
| `spill-compression-codec` | Compress spill files | enum `NONE`, `LZ4`, `ZSTD` | `NONE` | `LZ4` | restart | Disk bytes vs CPU | Spill is disk-bound | CPU cost |
| `spill-encryption-enabled` | Encrypt spill files with a random key | boolean | `false` | `true` if disks are shared or compliance needs it | restart | Security | Regulated data | CPU cost |

```properties
# Trino etc/config.properties: spill on a batch worker with two NVMe disks
spill-enabled=true
spiller-spill-path=/mnt/nvme0/trino-spill,/mnt/nvme1/trino-spill
max-spill-per-node=600GB
query-max-spill-per-node=300GB
spill-compression-codec=LZ4
```

**PrestoDB — the prefix is `experimental.`:**

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `experimental.spill-enabled` | Turn spill on | boolean | `false` | `true` on batch clusters | restart (session `spill_enabled` ⚠️ VERIFY) | Memory failures | — | Slower |
| `experimental.spiller-spill-path` | Spill directories | paths | none (required) | Local NVMe | restart | — | — | — |
| `experimental.max-spill-per-node` | Spill per node | size | `100GB` | 50–70% of disk | restart | — | — | — |
| `experimental.query-max-spill-per-node` | Spill per query per node | size | `100GB` | Lower than above | restart | — | — | — |
| `experimental.spiller-max-used-space-threshold` | Disk fullness cut-off | ratio | `0.9` | Default | restart | — | — | — |

**Athena:** no spill settings. Managed-service only.

> ⚠️ Danger: never point the spill path at the root or OS disk. A full root disk can take down the whole node, not just the query.

**Official docs:** https://trino.io/docs/current/admin/spill.html · https://trino.io/docs/current/admin/properties-spilling.html

### C.5 Fault-tolerant execution (Trino only)

**Fault-tolerant execution (FTE)** lets Trino retry failed work instead of failing the whole query. It is a Trino feature. PrestoDB has a different recoverable-execution approach ⚠️ VERIFY current PrestoDB equivalent. **Athena does not support Trino FTE.**

- `retry-policy=QUERY`: retry the whole query. Good for many short queries. Without an exchange manager, only queries with small results (up to 32 MB, the `exchange.deduplication-buffer-size` default) can be retried.
- `retry-policy=TASK`: retry individual tasks. Needs an **exchange manager**, which writes intermediate data to external storage. Good for long batch queries and spot instances. It adds latency, so use a **separate batch cluster**.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `retry-policy` | Retry mode | enum `NONE`, `QUERY`, `TASK` | `NONE` | `TASK` on batch/ETL clusters; `NONE` on interactive | restart (session `retry_policy` limited by `retry-policy.allowed` ⚠️ VERIFY) | Reliability, latency | Long queries fail on node loss | Extra I/O to exchange storage |
| `retry-policy.allowed` | Which policies sessions may choose | list | all ⚠️ VERIFY | Limit to what the cluster is built for | restart | Governance | — | — |
| `query-retry-attempts` | Retries per query (`QUERY` mode) | count | `4` | Default | restart | — | — | — |
| `task-retry-attempts-per-task` | Retries per task (`TASK` mode) | count | `4` | Default | restart | — | — | — |
| `retry-initial-delay` / `retry-max-delay` / `retry-delay-scale-factor` | Back-off between retries | duration / ratio | `10s` / `1m` / `2.0` | Default | restart | — | — | — |
| `fault-tolerant-execution-task-memory` | Memory the scheduler assumes per task at first | size | `5GB` | Default; adaptive | restart | Task packing | — | — |
| `fault-tolerant-execution-standard-split-size` | Data per task for source stages | size | `64MB` | Default | restart | Task count | — | — |
| `fault-tolerant-execution-max-partition-count` | Max partitions for shuffles in FTE | count | `50` | Default; raise for huge clusters | restart | Parallelism | — | — |
| `fault-tolerant-execution-min-partition-count` | Min partitions | count | `4` | Default | restart | — | — | — |
| `fault-tolerant-execution-max-task-split-count` | Max splits per task | count | `2048` | Default | restart | — | — | — |
| `fault-tolerant-execution.exchange-encryption-enabled` | Encrypt exchange data | boolean | `true` | Keep `true` | restart | Security | — | Small CPU cost |
| `exchange.deduplication-buffer-size` | Result buffer for `QUERY` retries | size | `32MB` | Default | restart | Retry coverage | — | Coordinator memory |

```properties
# Trino etc/config.properties on a batch cluster
retry-policy=TASK
```

```properties
# etc/exchange-manager.properties on EVERY node (coordinator and workers)
exchange-manager.name=filesystem
exchange.base-directories=s3://<exchange-bucket-1>,s3://<exchange-bucket-2>
exchange.s3.region=<region>
```

Supported exchange storage: Amazon S3 (and S3-compatible MinIO), Azure Blob Storage (not ADLS Gen2 hierarchical), Google Cloud Storage through its S3-compatible endpoint (`exchange.s3.endpoint=https://storage.googleapis.com`), and HDFS (`exchange-manager.name=hdfs`). A local directory works for testing only.

Connectors that support FTE (Trino 484): BigQuery, Delta Lake, Hive, Iceberg, MariaDB, MongoDB, MySQL, Oracle, PostgreSQL, Redshift, SQL Server.

> ⚠️ Danger: under `retry-policy=TASK`, `query.max-memory` and `query.max-memory-per-node` are **not** applied the usual way. Do not rely on them as a guard on an FTE cluster; use resource groups and `query.max-scan-physical-bytes` instead.

> ⚠️ Danger: add an S3 lifecycle rule to the exchange bucket that deletes objects after a day or two. Failed or killed queries can leave data behind.

**Official docs:** https://trino.io/docs/current/admin/fault-tolerant-execution.html

### C.6 Tasks, scheduling and exchange (CPU and parallelism)

**Trino 484:**

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `task.concurrency` [`task_concurrency`] | Parallel drivers per task for joins/aggregations | count (power of 2) | number of CPUs, min 2, max 32 | Default | session-level | CPU use per query | Few big queries on big nodes | More threads, more memory |
| `task.max-worker-threads` | Worker thread pool size | count | CPUs × 2 | Default | restart | CPU saturation | Rarely | — |
| `task.min-drivers` | Target running drivers per task | count | `task.max-worker-threads` × 2 | Default | restart | Fairness vs throughput | — | — |
| `task.max-partial-aggregation-memory` | Memory for partial aggregation before flushing | size | `16MB` | Default | restart | Shuffle volume | — | — |
| `task.max-writer-count` | Max writer threads per task | count | CPUs, max 64 | Default | session-level ⚠️ VERIFY | Write speed, file count | — | More files |
| `task.min-writer-count` | Min writers per task | count | `1` | Default | session-level ⚠️ VERIFY | File count | — | — |
| `task.interrupt-stuck-split-tasks-enabled` | Interrupt splits stuck in known bad states | boolean | `true` | Keep | restart | Stuck queries | — | — |
| `node-scheduler.include-coordinator` | Run work on the coordinator | boolean | `true` | `false` in production | restart | Coordinator stability | Always for >1 node | Lose one node of compute |
| `node-scheduler.max-splits-per-node` | Max queued+running splits per node | count | `256` | Default | restart | Skew handling | Many tiny splits | — |
| `node-scheduler.min-pending-splits-per-task` | Min pending splits kept per task | count | `16` | Default | restart | — | — | — |
| `node-scheduler.policy` | Split placement | enum `uniform`, `topology` | `uniform` | Default | restart | Locality | HDFS co-location | — |
| `exchange.client-threads` | Threads that fetch exchange data | count | `25` | Default | restart | Shuffle speed | — | — |
| `exchange.concurrent-request-multiplier` | Parallel fetch requests factor | count | `3` | Default | restart | — | — | — |
| `exchange.compression-codec` | Compress exchange data | enum `NONE`, `LZ4`, `ZSTD` | `NONE` | `LZ4` when network-bound or cross-zone | restart | Network bytes | Network-bound clusters | CPU |
| `exchange.data-integrity-verification` | What to do on corrupt exchange data | enum `NONE`, `ABORT`, `RETRY` | `ABORT` | Default | restart | — | — | — |
| `exchange.max-buffer-size` | Exchange client buffer | size | `32MB` | Default | restart | — | — | — |
| `exchange.max-response-size` | Max response per fetch | size | `16MB` | Default | restart | — | — | — |
| `sink.max-buffer-size` | Output buffer per task | size | `32MB` | Default | restart | — | — | — |
| `sink.max-broadcast-buffer-size` | Output buffer for broadcast | size | `200MB` | Default | restart | — | — | — |
| `scale-writers` / `task.scale-writers.enabled` | Add writers as data grows | boolean | `true` / `true` | Keep | session-level ⚠️ VERIFY | File count and size | — | — |
| `task.scale-writers.max-writer-memory-percentage` | Max memory share for writers | percent | `70` | Default | restart | — | — | — |
| `writer-scaling-min-data-processed` | Data per writer before adding another | size | `120MB` | Default | session-level ⚠️ VERIFY | File size | Small files | — |
| `redistribute-writes` | Shuffle before writing to balance writers | boolean | `true` | Keep | session-level ⚠️ VERIFY | Skew | — | Extra shuffle |

**PrestoDB (0.29x–0.300) — different defaults:**

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `task.concurrency` | Parallel drivers per task | count (power of 2) | `16` | Default; lower on small nodes | restart (session `task_concurrency`) | CPU | — | — |
| `task.max-worker-threads` | Worker threads | count | CPUs × 2 | Default | restart | — | — | — |
| `task.min-drivers` | Target running drivers | count | max-worker-threads × 2 | Default | restart | — | — | — |
| `task.writer-count` | Writers per task | count (power of 2) | `1` | 2–8 for write-heavy jobs | restart (session `task_writer_count`) | Write speed | Slow inserts | More files |
| `task.info-update-interval` | How often task info refreshes | duration | `3s` | Default | restart | Coordinator CPU | Large clusters | Staler UI |
| `node-scheduler.max-splits-per-node` | Splits per node | count | `100` | Default | restart | — | — | — |
| `node-scheduler.max-pending-splits-per-task` | Pending splits per task | count | `10` | Default | restart | — | — | — |
| `node-scheduler.min-candidates` | Nodes considered per split | count | `10` | Default | restart | — | — | — |
| `node-scheduler.network-topology` | Topology model | enum `legacy`, `flat` | `legacy` | Default | restart | — | — | — |
| `exchange.client-threads` / `exchange.max-buffer-size` / `exchange.max-response-size` / `sink.max-buffer-size` | Exchange tuning | — | `25` / `32MB` / `16MB` / `32MB` | Default | restart | — | — | — |

**Official docs:** https://trino.io/docs/current/admin/properties-task.html · https://trino.io/docs/current/admin/properties-node-scheduler.html · https://trino.io/docs/current/admin/properties-exchange.html · https://trino.io/docs/current/admin/properties-writer-scaling.html

### C.7 Optimizer and dynamic filtering

**Trino 484:**

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `join-distribution-type` [`join_distribution_type`] | Broadcast vs partitioned joins | enum `AUTOMATIC`, `BROADCAST`, `PARTITIONED` | `AUTOMATIC` | Keep `AUTOMATIC` and collect statistics | session-level | Memory, network | Bad plans without stats | Forcing BROADCAST on a big table → OOM |
| `join-max-broadcast-table-size` [`join_max_broadcast_table_size`] | Largest build side to broadcast under AUTOMATIC | size | `100MB` | Default | session-level | Memory per node | — | — |
| `optimizer.join-reordering-strategy` [`join_reordering_strategy`] | Cost-based join reordering | enum `AUTOMATIC`, `ELIMINATE_CROSS_JOINS`, `NONE` | `AUTOMATIC` | Default | session-level | Plan quality | — | — |
| `optimizer.max-reordered-joins` | Max joins reordered together | count | `8` | Default | session-level ⚠️ VERIFY | Planning time | — | — |
| `optimizer.colocated-joins-enabled` [`colocated_join`] | Use bucketed tables to skip shuffles | boolean | `true` | Keep | session-level | Shuffle volume | — | — |
| `optimizer.dictionary-aggregation` | Use dictionaries for aggregation | boolean | `false` | Default | session-level ⚠️ VERIFY | — | — | — |
| `optimizer.optimize-metadata-queries` | Answer some queries (e.g. `max(partition_col)`) from metadata | boolean | `false` | `true` only if no partitions are empty | session-level ⚠️ VERIFY | Scan cost | — | Wrong answers when partitions exist but hold no rows |
| `enable-dynamic-filtering` [`enable_dynamic_filtering`] | Build runtime filters from join build side | boolean | `true` | Keep | session-level | Probe-side scan bytes | — | Small wait before scan starts |
| `dynamic-filtering.max-distinct-values-per-driver`, `dynamic-filtering.max-size-per-driver`, `dynamic-filtering.range-row-limit-per-driver` (and `dynamic-filtering.partitioned.*`) | Limits on how big a dynamic filter may get before it becomes a range or is dropped | count / size | see docs (vary by version) | Default | restart | Filter effectiveness | Huge build sides | Memory |
| `iceberg.dynamic-filtering.wait-timeout` (catalog) | How long a scan waits for a dynamic filter | duration | `1s` | `1s`–`5s` for star-schema BI | catalog reload | Scan bytes vs latency | Filters arrive too late | Delay for every query |

**PrestoDB:** `join-distribution-type` (`AUTOMATIC`), `optimizer.join-reordering-strategy` (`AUTOMATIC`) and `optimizer.max-reordered-joins` (**`9`**, not 8) exist. `join-max-broadcast-table-size` was not found on the PrestoDB properties page ⚠️ VERIFY. Dynamic filtering in PrestoDB is a session/connector feature with different names ⚠️ VERIFY.

**Athena:** dynamic filtering is built in (engine v3 extended it to `RIGHT JOIN`). No settings are exposed.

**Official docs:** https://trino.io/docs/current/admin/properties-optimizer.html · https://trino.io/docs/current/admin/dynamic-filtering.html

### C.8 Resource groups

A **resource group** is a named queue with limits. Every query lands in one group (chosen by **selectors**). If a group is at its concurrency limit, new queries wait in its queue. This is how you share one cluster fairly.

**Enable (Trino and PrestoDB):** `etc/resource-groups.properties`:

```properties
resource-groups.configuration-manager=file
resource-groups.config-file=etc/resource-groups.json
```

Or store groups in a database (Trino supports MySQL, PostgreSQL and Oracle) so you can change them without a restart:

```properties
resource-groups.configuration-manager=db
resource-groups.config-db-url=jdbc:postgresql://<host>:5432/<db>
resource-groups.config-db-user=<user>
resource-groups.config-db-password=${ENV:RG_DB_PASSWORD}
```

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hardConcurrencyLimit` (group) | Max running queries in the group | count | required | ~1–2 × workers for interactive groups | restart (file) / refresh (db) | Concurrency | Always | Lower = more queueing |
| `maxQueued` (group) | Max queued queries; beyond this queries are rejected | count | required | 100–1000 | same | Rejections | — | Too high hides overload |
| `softConcurrencyLimit` (group) | Running count above which the group gets lower priority | count | none | ~70% of hard limit | same | Fairness | — | — |
| `softMemoryLimit` (group) | Memory (absolute or `%` of cluster) above which no new queries start in the group | size or % | none | Split 100% across top-level groups | same | Memory fairness | One team hogs memory | — |
| `softCpuLimit` / `hardCpuLimit` (group) | CPU time per `cpuQuotaPeriod`; soft lowers concurrency, hard stops new queries | duration | none | Set for ad-hoc groups | same | CPU fairness | — | `softCpuLimit` needs `hardCpuLimit` |
| `hardPhysicalDataScanLimit` (group, Trino) | Bytes the group may scan per `physicalDataScanQuotaPeriod` | size | none | Per-team scan budget | same | Scan cost | Cost control | Queries queue once spent |
| `schedulingPolicy` (group) | How sub-groups share the parent | enum `fair`, `weighted_fair`, `weighted`, `query_priority` | `fair` | `weighted_fair` at the top level | same | Fairness | — | — |
| `schedulingWeight` (group) | Weight under weighted policies | count | `1` | e.g. ETL 1, BI 3 | same | — | — | — |
| `cpuQuotaPeriod` (root) | Period for CPU quotas | duration | ⚠️ VERIFY | `1h` | same | — | — | — |
| `physicalDataScanQuotaPeriod` (root, Trino) | Period for scan quotas | duration | ⚠️ VERIFY | `1d` | same | — | — | — |
| `resource-groups.refresh-interval` (db manager) | How often to re-read groups from the database | duration | `1s` | Default | restart | — | — | — |

The full JSON example is in [D.7](#d7-connection-limits) and [M](#m-workload-profiles-production-ready-configurations).

**Official docs:** https://trino.io/docs/current/admin/resource-groups.html · https://prestodb.github.io/docs/current/admin/resource-groups.html

### C.9 Catalogs: Hive, Iceberg and the metastore (Trino 484)

Catalog files live in `etc/catalog/<name>.properties`. Every file starts with `connector.name=`. The command file already shows a Hive-with-Glue and a PostgreSQL catalog; the tables here list the efficiency-related properties.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hive.metastore-cache-ttl` | How long metastore metadata is cached | duration | `0s` (off) | `5m`–`20m` for mostly read clusters | catalog reload | Metastore calls, planning time | Planning is slow on Glue/HMS | Stale partitions until TTL expires |
| `hive.metastore-stats-cache-ttl` | Cache TTL for table/column statistics | duration | `5m` | Default | catalog reload | — | — | — |
| `hive.metastore-cache-maximum-size` | Max cached metastore objects | count | `20000` | Raise for many tables/partitions | catalog reload | Coordinator heap | — | — |
| `hive.metastore-refresh-interval` | Refresh cached entries in the background | duration | none | Slightly below the TTL | catalog reload | Freshness | — | Background metastore calls |
| `hive.metastore-cache.cache-partitions` | Cache partition metadata | boolean | `true` | Default | catalog reload | — | — | — |
| `hive.metastore.glue.max-connections` | Parallel Glue connections | count | `30` | Default; raise for very large partition lists | catalog reload | Glue throttling | — | Glue API throttling |
| `hive.metastore.glue.partitions-segments` | Parallel segments when listing partitions | count | `5` | Default | catalog reload | — | — | — |
| `hive.max-partitions-per-scan` | Max partitions one table scan may read | count | `1,000,000` | 10,000–100,000 on shared clusters | catalog reload | Runaway scans | Full-table scans of huge tables | Blocks legitimate backfills |
| `hive.max-partitions-per-writers` | Max partitions one writer may open | count | `100` | Default | catalog reload | Writer memory | Wide partitioned inserts fail | More memory |
| `hive.storage-format` | Default format for new tables | enum | `PARQUET` (⚠️ VERIFY: older releases defaulted to ORC) | `PARQUET` | catalog reload | Scan cost | — | — |
| `hive.compression-codec` | Default compression for writes | enum | `GZIP` | `ZSTD` (or `SNAPPY` for speed) | catalog reload | Bytes stored and scanned | Always review | ZSTD writes cost more CPU than SNAPPY |
| `hive.target-max-file-size` | Target size of written files | size | `1GB` | Default (256MB–1GB) | catalog reload | File count | — | — |
| `hive.max-split-size` | Max split size | size | `64MB` | Default | catalog reload | Parallelism | — | — |
| `hive.max-outstanding-splits` | Splits buffered per query | count | `1000` | Default | catalog reload | Coordinator memory | — | — |
| `hive.partition-projection-enabled` | Read Athena partition projection table properties | boolean | `true` | Default | catalog reload | Metastore calls | — | — |
| `hive.non-managed-table-writes-enabled` | Allow writes to external tables | boolean | `false` | Leave off unless needed | catalog reload | Data safety | — | — |
| `fs.cache.enabled` | Turn on the filesystem cache for this catalog | boolean | `false` ⚠️ VERIFY | `true` on workers with local NVMe | catalog reload | Object-store reads | Repeated reads of the same files | Local disk |

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `iceberg.catalog.type` | Iceberg catalog backend | enum `hive_metastore`, `glue`, `jdbc`, `rest`, `nessie`, `snowflake` | none (required) | `rest` or `glue` | catalog reload | — | — | — |
| `iceberg.file-format` | Default data file format | enum | `PARQUET` | Default | catalog reload | Scan cost | — | — |
| `iceberg.compression-codec` | Default compression | enum | `ZSTD` | Default | catalog reload | Bytes | — | — |
| `iceberg.target-max-file-size` | Target file size | size | `1GB` | Default | catalog reload | File count | — | — |
| `iceberg.metadata-cache.enabled` | Cache Iceberg metadata files on the coordinator | boolean | `true` | Keep | catalog reload | Planning time | — | — |
| `iceberg.max-partitions-per-writer` | Partitions per writer | count | `100` | Default | catalog reload | — | — | — |
| `iceberg.query-partition-filter-required` | Refuse queries without a partition filter | boolean | `false` | `true` on huge shared tables | catalog reload (also session) | Runaway scans | Cost control | Annoys ad-hoc users |
| `iceberg.expire-snapshots.min-retention` | Smallest retention `expire_snapshots` accepts | duration | `7d` | Default | catalog reload | Time travel, storage | — | — |
| `iceberg.remove-orphan-files.min-retention` | Smallest retention for `remove_orphan_files` | duration | `7d` | Default | catalog reload | Safety | — | — |
| `iceberg.split-manager-threads` | Threads planning splits | count | 2 × coordinator CPUs | Default | catalog reload | Planning time | — | — |
| `iceberg.metadata.parallelism` | Parallel metadata reads | count | `8` | Default | catalog reload | Planning time | — | — |

```properties
# etc/catalog/lake.properties: Iceberg on Glue with caching (starting point)
connector.name=iceberg
iceberg.catalog.type=glue
hive.metastore.glue.region=<region>
iceberg.file-format=PARQUET
iceberg.compression-codec=ZSTD
iceberg.query-partition-filter-required=true
fs.native-s3.enabled=true
s3.region=<region>
fs.cache.enabled=true
fs.cache.directories=/mnt/nvme0/trino-cache
fs.cache.max-disk-usage-percentages=70
```

**PrestoDB:** the Hive connector uses `hive.metastore.uri` / `hive.metastore=glue` and many similar `hive.*` names, but caching names and defaults differ (for example `hive.metastore-cache-ttl` exists ⚠️ VERIFY PrestoDB default). Check the PrestoDB connector page before copying any line above.

**Athena:** there are no catalog files. Tables live in the Glue Data Catalog. Partition projection is configured with table properties (`projection.enabled`, `projection.<col>.type`, …), as the command file shows.

**Official docs:** https://trino.io/docs/current/connector/hive.html · https://trino.io/docs/current/connector/iceberg.html · https://trino.io/docs/current/connector/metastores.html

### C.10 Athena workgroup settings (managed-service only)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `ResultConfiguration.OutputLocation` | S3 location for query results | S3 URI | none | One bucket/prefix per workgroup | managed-service only | Storage cost, access control | Always | — |
| `EnforceWorkGroupConfiguration` | Workgroup settings override client settings | boolean | ⚠️ VERIFY | `true` | managed-service only | Governance | Always for shared workgroups | Clients cannot pick their own result location |
| `BytesScannedCutoffPerQuery` | Cancel any query that scans more than this | bytes | none (no limit) | 100 GB–1 TB for ad-hoc; minimum 10 MB | managed-service only | Cost per query | Always | Cancelled queries are **still billed** for what they scanned |
| `PublishCloudWatchMetricsEnabled` | Send per-query metrics to CloudWatch | boolean | ⚠️ VERIFY | `true` | managed-service only | Monitoring | Always | — |
| `EngineVersion.SelectedEngineVersion` | Engine version for the workgroup | string | `AUTO` ⚠️ VERIFY | `Athena engine version 3` (pinned) | managed-service only | Behaviour changes | — | Pinning delays new features |
| `RequesterPaysEnabled` | Allow reading Requester Pays buckets | boolean | `false` | Default | managed-service only | Cost | — | You pay the bucket's transfer cost |
| `ResultConfiguration.EncryptionConfiguration` | Encrypt results (SSE_S3, SSE_KMS, CSE_KMS) | enum | none ⚠️ VERIFY | `SSE_KMS` | managed-service only | Security | Always for sensitive data | KMS request cost |
| Active DML / DDL query quotas | Concurrent queries per account and region (queued queries count) | count | Region-dependent | Request increases in Service Quotas | managed-service only (Service Quotas) | Throughput | `TooManyRequestsException` | — |
| DML query timeout | Max run time of a DML query | minutes | ⚠️ VERIFY default (30 min) | Raise up to 240 min | managed-service only (Service Quotas) | Long queries | Long ETL | — |

```bash
# Create a governed Athena workgroup (AWS CLI)
aws athena create-work-group \
  --name <team-adhoc> \
  --configuration '{
    "ResultConfiguration": {"OutputLocation": "s3://<results-bucket>/<team-adhoc>/",
                            "EncryptionConfiguration": {"EncryptionOption": "SSE_KMS", "KmsKey": "<kms-key-arn>"}},
    "EnforceWorkGroupConfiguration": true,
    "PublishCloudWatchMetricsEnabled": true,
    "BytesScannedCutoffPerQuery": 214748364800,
    "EngineVersion": {"SelectedEngineVersion": "Athena engine version 3"}
  }'
```

```hcl
# Terraform: the same workgroup
resource "aws_athena_workgroup" "team_adhoc" {
  name = "<team-adhoc>"

  configuration {
    enforce_workgroup_configuration    = true
    publish_cloudwatch_metrics_enabled = true
    bytes_scanned_cutoff_per_query     = 214748364800 # 200 GiB

    engine_version {
      selected_engine_version = "Athena engine version 3"
    }

    result_configuration {
      output_location = "s3://<results-bucket>/<team-adhoc>/"
      encryption_configuration {
        encryption_option = "SSE_KMS"
        kms_key_arn       = "<kms-key-arn>"
      }
    }
  }
}
```

**Official docs:** https://docs.aws.amazon.com/athena/latest/ug/workgroups-manage-queries-control-costs.html · https://docs.aws.amazon.com/athena/latest/ug/service-limits.html · https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/athena_workgroup

### C.11 Deprecated and removed settings / features

| Item | Product | Status | Replacement |
|---|---|---|---|
| `query.max-total-memory-per-node` | Trino | Removed (⚠️ VERIFY exact release, around Trino 369) | `query.max-memory-per-node` + `memory.heap-headroom-per-node` |
| Legacy `hive.s3.*` filesystem properties | Trino | Deprecated, then removed in favour of native filesystems (⚠️ VERIFY removal release) | `fs.native-s3.enabled=true` and `s3.*` properties (also `fs.native-gcs.*`, `fs.native-azure.*`) |
| `experimental.` prefix on spill properties | Trino | Removed long ago; still **current** in PrestoDB | Trino: `spill-enabled`, `spiller-spill-path` |
| Java 17 / Java 21 runtimes | Trino | No longer supported; Trino 484 needs Java 25 | Upgrade the JDK with Trino |
| `FOR SYSTEM_TIME AS OF` time-travel syntax | Athena engine v3 | Deprecated | `FOR TIMESTAMP AS OF` / `FOR VERSION AS OF` |
| Athena engine version 2 | Athena | Retired; workgroups were upgraded to v3 (⚠️ VERIFY date) | Engine version 3 |
| Trino/Presto connectors in Athena | Athena | Never supported | Athena Federated Query (Lambda-based connectors) |

> ⚠️ Danger: Trino logs a startup error and refuses to start when it sees a removed property name. Read every release note between your version and the target version before an upgrade, and grep your `etc/` folder for each removed name.

---

## D. Connection Management & Pooling

**Why this matters.** Trino, PrestoDB and Athena store no data of their own, and they do not keep long-lived database sessions the way PostgreSQL does. A client sends SQL over **HTTP** (a REST protocol). The coordinator answers with a query ID and a `nextUri` link. The client keeps calling that link to fetch result pages until the query finishes. So a "connection" here is mostly a cheap HTTP conversation. A connection pool is not what protects these engines. Three things do: **coordinator queueing** (resource groups), **client timeouts**, and for Athena **API and active-query quotas**. This section answers the usual pooling questions with that in mind.

### D.1 Native connection pooling

- **Supported?** Not as a server feature. There is no server-side pool, because there are no per-client server processes to pool. Each query is its own unit of work.
- **How:** Trino and PrestoDB accept any number of HTTP clients. What they limit is **queries**, through resource groups ([C.8](#c8-resource-groups)). Athena limits **active queries** per account and region (queued ones included) and **API calls per second**.
- **Config / Command:** the main server-side protection is `query.client.timeout` (Trino default `5m`). It cancels a query when the client stops polling, so abandoned clients do not hold resources.

### D.2 External poolers

- **Supported?** Not needed for the engine. A JDBC pool (HikariCP and others) in your application still saves TCP/TLS handshakes and login cost, which matters when authentication is slow (LDAP, OAuth2, Kerberos).
- **How:** pool the JDBC **connections** in the app, as usual. The Trino JDBC driver opens a new query for each statement on the same connection object. Keep the pool small: it does not raise cluster capacity.
- **Config / Command:**

```properties
# HikariCP example for the Trino JDBC driver (application side)
jdbcUrl=jdbc:trino://<coordinator>:443/<catalog>/<schema>?SSL=true&source=<app-name>&clientTags=bi
maximumPoolSize=10
idleTimeout=300000
maxLifetime=1800000
```

### D.3 Database proxies

- **Supported?** Yes, as **External tool (OSS)**: **Trino Gateway** (from the Trino project) sits in front of several Trino clusters. It routes queries by rules (user, source, headers), hides cluster restarts and upgrades, and checks backend health. For PrestoDB, routing is commonly done with a plain HTTP load balancer or the Presto disaggregated coordinator setup ⚠️ VERIFY current PrestoDB routing options.
- **How:** clients connect to the gateway URL. The gateway sends each query to a healthy cluster, then keeps later calls for that query (the `nextUri` polls) on the same cluster.
- **Config / Command:** a normal round-robin load balancer in front of **two coordinators of one cluster** does not work: a Trino cluster has exactly one active coordinator. Put load balancers in front of **separate clusters** through the gateway, not in front of coordinators.

### D.4 Connection multiplexing

- **Supported?** Yes, by design. Many queries from one client can run at the same time, each with its own query ID. The HTTP protocol is stateless between calls, apart from session properties and prepared statements, which the client sends in headers.
- **How:** the client library tracks the query ID and polls each `nextUri`. The CLI and JDBC driver do this for you.
- **Config / Command:** nothing to configure. Note that `SET SESSION` in the JDBC driver is stored in the client and sent with each later query; it is not server-side state.

### D.5 Idle connection management and timeouts

- **Supported?** Yes, on the query level.
- **How:** idle clients cost nothing. Running queries without a polling client are cancelled after `query.client.timeout`. Long-running queries are capped with `query.max-execution-time` and `query.max-run-time` (Trino), or with the Athena DML timeout quota.
- **Config / Command:**

```properties
# Trino etc/config.properties
query.client.timeout=5m
query.max-execution-time=2h
query.max-run-time=3h
```

```sql
-- Per session (for one long job on an interactive cluster)
SET SESSION query_max_execution_time = '6h';
```

### D.6 Connection reuse in drivers

- **Supported?** Yes. Reuse the **client object**, not just the socket.
- **How:**
  - **JDBC / Python (`trino` package):** create one connection per worker thread or pool, and reuse it for many statements.
  - **Athena SDKs (boto3, AWS SDK for Java):** create **one** Athena client per process and reuse it. Creating a client per query adds latency and credential calls. Poll `GetQueryExecution` with back-off (for example 1s, 2s, 4s… up to 10s), because aggressive polling hits API rate limits (`ThrottlingException: Rate exceeded`).
  - **Athena JDBC/ODBC:** use JDBC 2.0.34.1000 or newer (ODBC 1.1.19.1002 or newer) if you want query result reuse.
- **Config / Command:**

```python
# Python: one Athena client reused; polling with back-off
import time, boto3
athena = boto3.client("athena", region_name="<region>")   # create once

def run(sql, workgroup="<workgroup>"):
    qid = athena.start_query_execution(QueryString=sql, WorkGroup=workgroup)["QueryExecutionId"]
    delay = 1
    while True:
        state = athena.get_query_execution(QueryExecutionId=qid)["QueryExecution"]["Status"]["State"]
        if state in ("SUCCEEDED", "FAILED", "CANCELLED"):
            return qid, state
        time.sleep(delay)
        delay = min(delay * 2, 10)
```

### D.7 Connection limits

- **Supported?** Yes, as **query** limits.
- **How:**
  - **Trino / PrestoDB:** resource groups set how many queries run (`hardConcurrencyLimit`) and how many may wait (`maxQueued`). Above `maxQueued`, new queries are rejected with `QUERY_QUEUE_FULL`. Selectors route users, sources and client tags to groups.
  - **Athena:** the **active DML** and **active DDL** query quotas count running **and queued** queries per account and region, shared by all workgroups. Above them you get `TooManyRequestsException`. Raise them in Service Quotas, or use **Capacity Reservations**: queries on a reservation do not count against these quotas.
- **Config / Command:** a starting `etc/resource-groups.json` for a shared Trino cluster:

```json
{
  "rootGroups": [
    {
      "name": "global",
      "softMemoryLimit": "90%",
      "hardConcurrencyLimit": 60,
      "maxQueued": 1000,
      "schedulingPolicy": "weighted_fair",
      "subGroups": [
        {
          "name": "etl",
          "softMemoryLimit": "50%",
          "hardConcurrencyLimit": 8,
          "maxQueued": 100,
          "schedulingWeight": 1
        },
        {
          "name": "bi",
          "softMemoryLimit": "40%",
          "hardConcurrencyLimit": 40,
          "maxQueued": 500,
          "schedulingWeight": 3
        },
        {
          "name": "adhoc",
          "softMemoryLimit": "20%",
          "hardConcurrencyLimit": 10,
          "maxQueued": 200,
          "schedulingWeight": 1,
          "subGroups": [
            {
              "name": "${USER}",
              "softMemoryLimit": "10%",
              "hardConcurrencyLimit": 2,
              "maxQueued": 20
            }
          ]
        }
      ]
    }
  ],
  "selectors": [
    { "source": "(?i).*airflow.*",   "group": "global.etl" },
    { "clientTags": ["bi"],          "group": "global.bi" },
    { "queryType": "DATA_DEFINITION","group": "global.etl" },
    { "group": "global.adhoc.${USER}" }
  ],
  "cpuQuotaPeriod": "1h"
}
```

Selectors are checked top to bottom; the **first match wins**. The last selector is a catch-all. Clients set `source` with `--source <name>` (CLI) or the JDBC `source` property, and tags with `--client-tags bi` or `clientTags=bi`.

### D.8 Connection monitoring

- **Supported?** Yes.
- **How:**
  - **Trino / PrestoDB:** `system.runtime.queries` shows every recent query with its state (`QUEUED`, `RUNNING`, `FINISHED`, `FAILED`), user, source and resource group. The web UI (`/ui/`) shows the same. Resource-group JMX beans (with `jmxExport: true`) show running and queued counts per group.
  - **Athena:** CloudWatch metrics per workgroup (when publishing is on), `ListQueryExecutions`, and the Service Quotas console for active-query usage.
- **Config / Command:**

```sql
-- Trino: queued and running queries by resource group and source
SELECT resource_group_id, source, state, count(*) AS queries
FROM system.runtime.queries
WHERE state IN ('QUEUED', 'RUNNING')
GROUP BY 1, 2, 3
ORDER BY queries DESC;
```

```bash
# Athena: recent query IDs in a workgroup, then details
aws athena list-query-executions --work-group <workgroup> --max-items 50
aws athena batch-get-query-execution --query-execution-ids <id1> <id2>
```

### D.9 Sizing rule of thumb (and why)

- **Trino / PrestoDB running-query limit:** start the total `hardConcurrencyLimit` near **1–2 × the number of worker nodes** for mixed workloads, and lower it to **0.25–0.5 × workers** for heavy ETL groups. *Why:* each query already uses every worker in parallel. Running more queries at once does not add CPU; it splits it, and it raises the risk that memory runs out. Queueing a query for a few seconds is cheaper than killing it.
- **Queue size:** set `maxQueued` to what you can drain within your SLA. For example, 40 running BI queries that take 5 s each drain 480 queries a minute; a queue of 500 is about one minute of waiting.
- **Client pools:** 5–20 JDBC connections per application instance is plenty. *Why:* they only carry HTTP calls.
- **Athena:** keep concurrent submissions per account below the active DML quota, minus a buffer for other teams. When you reach the quota often, compare a quota increase with a Capacity Reservation (see [H.6](#h6-workload-isolation-and-query-cost-controls)).

---

## E. Caching & Resource Optimization

### E.1 Mechanisms at a glance

| Mechanism | Product | Label | What it caches | Where configured |
|---|---|---|---|---|
| Filesystem cache (Alluxio-based) | Trino | Native | Table data file pages on worker local disks | `fs.cache.*` in catalog files (Delta Lake, Hive, Iceberg) |
| Memory metadata cache | Trino | Native | Small files (e.g. Iceberg/Delta metadata) on the coordinator | `cache-manager.name=memory`, `fs.memory-cache.*` ⚠️ VERIFY file location |
| Metastore cache | Trino (and PrestoDB, different defaults) | Native | Table, partition and statistics metadata from HMS/Glue | `hive.metastore-cache-*` in the catalog file |
| Iceberg metadata cache | Trino | Native | Iceberg metadata files | `iceberg.metadata-cache.enabled=true` (default) |
| Query result reuse | Athena | Managed-service only | Full query results in S3 | Per query (console checkbox or API) |
| Materialized views | Trino (Iceberg and others), Athena ⚠️ VERIFY | Native | Pre-computed query results as a table | `CREATE MATERIALIZED VIEW` |
| OS page cache | Trino, PrestoDB | Native (OS) | Recently read spill/cache files | Leave free RAM outside the heap |

### E.2 Trino filesystem cache

The filesystem cache keeps recently read pieces of data files on the workers' local disks. Later queries that read the same files skip the object store. It saves S3 GET requests and latency. It helps most for dashboards that re-read the same hot partitions.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `fs.cache.enabled` | Turn on caching for this catalog | boolean | `false` ⚠️ VERIFY | `true` | catalog reload | Object-store reads | Repeated reads | Local disk |
| `fs.cache.directories` | Local cache directories | paths | none (required) | One per local NVMe disk | catalog reload | Disk I/O | — | — |
| `fs.cache.max-sizes` / `fs.cache.max-disk-usage-percentages` | Size cap per directory (absolute or percent) | size / percent | ⚠️ VERIFY | 50–70% of the disk | catalog reload | Hit ratio | — | Less room for spill if shared |
| `fs.cache.ttl` | How long unused data stays | duration | `7d` | Default; lower for fast-changing tables | catalog reload | Hit ratio | — | — |
| `fs.cache.page-size` | Cache page size | size | `1MB` | Default | catalog reload | — | — | — |
| `node-scheduler.cache-preferred-hosts-count` | How many preferred workers each split may go to (keeps reads on hosts that hold the cache) | count | `2` | Default | restart | Hit ratio vs balance | — | Too low = hot spots |

> Tip: the cache is keyed by file path and modification time, so it works well with immutable files (Iceberg, Delta, most Hive tables). Watch the `AlluxioCacheStats` JMX bean for hit rates (bean name `io.trino.blob.cache.alluxio:type=AlluxioCacheStats,name=<catalog>`).

> ⚠️ Danger: autoscaled or spot workers lose their cache when they leave. On clusters that scale often, the cache may cost more disk than it saves.

### E.3 Metastore caching (Trino)

Planning a query on a Hive or Glue table needs table and partition metadata. Each lookup is a network call. With `hive.metastore-cache-ttl=0s` (the default), every query asks again.

```properties
# etc/catalog/hive.properties: read-mostly cluster on Glue
hive.metastore=glue
hive.metastore.glue.region=<region>
hive.metastore-cache-ttl=10m
hive.metastore-refresh-interval=5m
hive.metastore-cache-maximum-size=50000
```

```sql
-- After an external process adds partitions or changes a table, flush the cache
CALL hive.system.flush_metadata_cache();
CALL hive.system.flush_metadata_cache(schema_name => '<schema>', table_name => '<table>');
```

> ⚠️ Danger: with a long TTL, new partitions written by Spark or Hive are not visible in Trino until the cache expires or you flush it. Pick the TTL from your data-freshness SLA, not from speed alone.

**PrestoDB:** has `hive.metastore-cache-ttl` and `hive.metastore-refresh-interval` as well ⚠️ VERIFY PrestoDB defaults before copying.

### E.4 Iceberg metadata caching (Trino)

`iceberg.metadata-cache.enabled=true` (default) caches Iceberg metadata files (table metadata JSON, manifest lists, manifests) on the coordinator. It shortens planning time for repeated queries on the same snapshot. Keep it on. The bigger lever is to keep metadata small: run `optimize_manifests` and `expire_snapshots` regularly ([K](#k-maintenance--administration)).

### E.5 Athena query result reuse

**Query result reuse** lets Athena return the stored result of an identical earlier query, instead of running it again. A reused result scans **no data**, so it costs nothing extra in per-TB pricing and returns quickly.

- Turned on **per query** (console toggle, or the API parameter on `StartQueryExecution`; ⚠️ VERIFY exact API field names `ResultReuseConfiguration.ResultReuseByAgeConfiguration.MaxAgeInMinutes`).
- Maximum age: default **60 minutes**, up to **7 days**.
- Works only inside the **same workgroup**, for `SELECT` and `EXECUTE` on Glue-catalogued Hive, Hudi, Iceberg and Delta Lake tables.
- Does **not** work with: external Hive metastores or federated catalogs; Lake Formation governed or registered tables, or tables with row/column permissions; non-deterministic queries (for example `now()`, `rand()`); queries touching more than one catalog or more than 20 tables; managed query results; or queries that override the workgroup's result configuration.
- The result can be **stale**: Athena does not check whether the source data changed.

```bash
aws athena start-query-execution \
  --work-group <workgroup> \
  --query-string "SELECT region, sum(amount) FROM <db>.<table> WHERE dt = '<yyyy-mm-dd>' GROUP BY 1" \
  --result-reuse-configuration 'ResultReuseByAgeConfiguration={Enabled=true,MaxAgeInMinutes=60}'
```

### E.6 Materialized views

A **materialized view** stores a query's result as a table and can be refreshed later. It trades storage and refresh cost for fast reads.

```sql
-- Trino with the Iceberg connector
CREATE MATERIALIZED VIEW <catalog>.<schema>.daily_sales
WITH (storage_schema = '<schema_for_storage>')  -- catalog-dependent property ⚠️ VERIFY property form
AS
SELECT dt, region, sum(amount) AS total
FROM <catalog>.<schema>.sales
GROUP BY dt, region;

REFRESH MATERIALIZED VIEW <catalog>.<schema>.daily_sales;
```

- **Trino:** supported by Iceberg (and some other connectors). A refresh recomputes the view; Trino can read it while the source has not changed, and otherwise may fall back to the source query ⚠️ VERIFY freshness behaviour per version.
- **PrestoDB:** materialized view support is connector-specific and more limited ⚠️ VERIFY.
- **Athena:** use **CTAS** or scheduled `INSERT INTO` to build summary tables (the command file shows CTAS). Native Athena materialized views ⚠️ VERIFY availability before relying on them.

### E.7 Memory budget check (Trino / PrestoDB node)

```text
Machine RAM              64 GB
 ├─ OS + page cache       ~10 GB    (not counted in the heap)
 └─ JVM heap (-Xmx)        54 GB
     ├─ heap headroom      ~16 GB   memory.heap-headroom-per-node (30% default)
     └─ query memory pool  ~38 GB
         └─ one query max  ~16 GB   query.max-memory-per-node (30% default)
```

Check: `query.max-memory-per-node + memory.heap-headroom-per-node < -Xmx`. The filesystem cache uses **disk**, not heap. The memory metadata cache uses a small slice of heap (`fs.memory-cache.max-size`, default 2% of heap).

---

## F. Performance Tuning

**Why this matters.** Trino, PrestoDB and Athena do not own the data. They read files from object storage. So the biggest speed-ups come from **reading fewer bytes**, not from engine settings. On Athena, fewer bytes also means a smaller bill, because you pay per byte scanned.

The order of impact, from biggest to smallest, is usually:

1. File format and compression (F.1)
2. Partitioning and partition pruning (F.2, F.3)
3. File sizes (F.4)
4. Table statistics and join order (F.6, F.7)
5. Dynamic filtering and pushdown (F.8, F.9)
6. Engine settings such as memory and task counts (Section C)

The command file covers query-level tips (avoid `SELECT *`, use `approx_distinct`, and so on). See [the command file](../trino-presto-athena.md). This section covers the table and engine side.

### F.1 Columnar formats and compression

A **columnar format** stores each column together on disk. A query that needs 3 of 50 columns reads only those 3. Parquet and ORC are columnar. CSV and JSON are row formats: the engine must read every byte of every row.

Columnar files also store **min/max statistics** per block (a "row group" in Parquet, a "stripe" in ORC). The engine can skip a whole block when the filter value is outside its min/max range. This is called **predicate pushdown into the file reader**.

| Format | Type | Best for | Notes |
|---|---|---|---|
| Parquet | Columnar | Default choice for lakes; best ecosystem support (Spark, Athena, Trino, DuckDB) | Use for new tables unless you have a reason not to |
| ORC | Columnar | Hive-heavy estates; very good Trino reader | Equal to Parquet for most Trino workloads |
| Avro | Row | Streaming landing zones, schema evolution | Convert to Parquet before heavy querying |
| JSON / CSV | Row, text | Raw landing only | Slowest and most expensive on Athena. Never query hot paths on these |

| Codec | Speed | Size | Typical use |
|---|---|---|---|
| ZSTD | Fast to decode, good ratio | Small | Good default for Parquet/ORC in Trino and Iceberg |
| Snappy | Very fast | Larger | Older default in many tools; fine for hot data |
| GZIP | Slow to write | Small | Common Athena CTAS default; OK for cold data |
| LZ4 | Very fast | Larger | Latency-sensitive intermediate data |
| None | n/a | Largest | Avoid |

> **Text files and splitting.** A gzipped CSV file cannot be split. One worker must read the whole file. Many large `.csv.gz` files means slow, serial reads. Convert them to Parquet.

#### F.1.1 Trino

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hive.storage-format` | File format for new Hive tables when the DDL does not say | enum | `ORC` (484) ⚠️ VERIFY | `PARQUET` if other tools read the data | catalog reload (restart in practice) | Write format | Lake standard is Parquet | None for Trino-only use |
| `hive.compression-codec` | Codec for new Hive files | enum | `GZIP` (484) ⚠️ VERIFY | `ZSTD` | catalog reload (restart in practice) | File size, CPU | Always review | ZSTD needs reasonably recent readers in other tools |
| `iceberg.file-format` | Default file format for new Iceberg tables | enum | `PARQUET` (484) | `PARQUET` | catalog reload (restart in practice) | Write format | Rarely | None |
| `iceberg.compression-codec` | Codec for new Iceberg files | enum | `ZSTD` (484) | `ZSTD` | catalog reload (restart in practice) | File size, CPU | Rarely | None |
| `parquet.max-read-block-size` | Max Parquet read block | data size | `16MB` (484) ⚠️ VERIFY | default | catalog reload (restart in practice) | Read memory | Very wide rows | More memory per reader |

Per table, set the format in the DDL:

```sql
-- Trino: Hive connector table
CREATE TABLE lake.sales.orders (
  order_id   BIGINT,
  amount     DECIMAL(12,2),
  order_date DATE
)
WITH (
  format = 'PARQUET',
  partitioned_by = ARRAY['order_date']   -- partition columns must be last
);

-- Trino: Iceberg connector table
CREATE TABLE ice.sales.orders (
  order_id BIGINT,
  amount   DECIMAL(12,2),
  order_ts TIMESTAMP(6)
)
WITH (
  format = 'PARQUET',
  partitioning = ARRAY['day(order_ts)'],
  sorted_by = ARRAY['order_id']
);
```

#### F.1.2 PrestoDB

PrestoDB uses the same idea with `hive.storage-format` and `hive.compression-codec` in the Hive catalog file. Defaults differ by release ⚠️ VERIFY on the [PrestoDB Hive connector page](https://prestodb.io/docs/current/connector/hive.html). Iceberg tables use `format` and `partitioning` table properties, as in Trino.

#### F.1.3 Athena

Athena has no server settings. You choose format and codec per table, in `CREATE TABLE` or CTAS:

```sql
-- Athena CTAS: convert raw JSON to partitioned Parquet + ZSTD
CREATE TABLE analytics.orders_parquet
WITH (
  format = 'PARQUET',
  write_compression = 'ZSTD',
  external_location = 's3://<bucket>/curated/orders/',
  partitioned_by = ARRAY['order_date']
) AS
SELECT order_id, amount, order_date
FROM raw.orders_json;
```

- The default CTAS format is Parquet. The default Parquet codec is GZIP ⚠️ VERIFY for engine v3.
- CTAS and `INSERT INTO` can write at most 100 partitions per query. The command file shows the workaround.

### F.2 Partitioning

A **partition** is a folder of files that share one value of a column, for example `order_date=2026-12-01/`. When a query filters on that column, the engine skips every other folder. This is **partition pruning**.

Rules of thumb (all products):

- Partition on columns you filter by almost every time, usually a date.
- Aim for partitions of **at least a few hundred MB**. Tiny partitions create the small-files problem (F.4).
- Avoid high-cardinality partition keys such as `user_id`. Use **bucketing** (Hive) or a `bucket(n, col)` transform (Iceberg) instead.
- Filter on the **raw partition column**. `WHERE date_format(order_date, '%Y') = '2026'` may stop pruning. Write `WHERE order_date >= DATE '2026-01-01' AND order_date < DATE '2027-01-01'`.

| Table type | How partitions are defined | How the engine finds them |
|---|---|---|
| Hive table (Trino, PrestoDB, Athena) | Folder layout `col=value/`, listed in the metastore | Metastore lookup, or partition projection (F.3) |
| Iceberg table (Trino, PrestoDB, Athena) | Hidden partitioning with transforms (`day(ts)`, `bucket(16, id)`) | Iceberg manifests. No metastore partition list. Users filter on `ts`; pruning still works |

> **Iceberg removes most partition pain.** It tracks files in manifests, not folders. You do not need `MSCK REPAIR` or `sync_partition_metadata`. You can also change the partition scheme later without rewriting old data.

### F.3 Partition projection

**Partition projection** means the engine calculates partition locations from rules in the table properties. It does not ask the metastore for a list. This is much faster for tables with many partitions. It also removes the need to register new partitions.

The command file shows one Athena projection example. The table below shows how the **same idea** is spelled differently in Athena and Trino. Do not mix the two spellings.

| Concept | Athena (`TBLPROPERTIES`) | Trino Hive connector (table / column properties) |
|---|---|---|
| Turn on | `'projection.enabled'='true'` | table property `partition_projection_enabled = true` |
| Column type | `'projection.<col>.type'='date'` (`enum`, `integer`, `date`, `injected`) | column property `partition_projection_type = 'DATE'` (`ENUM`, `INTEGER`, `DATE`, `INJECTED`) |
| Range | `'projection.<col>.range'='2024-01-01,NOW'` | `partition_projection_range = ARRAY['2024-01-01', 'NOW']` |
| Format | `'projection.<col>.format'='yyyy-MM-dd'` | `partition_projection_format = 'yyyy-MM-dd'` |
| Interval | `'projection.<col>.interval'='1'`, `'projection.<col>.interval.unit'='DAYS'` | `partition_projection_interval = 1`, `partition_projection_interval_unit = 'DAYS'` |
| Enum values | `'projection.<col>.values'='a,b,c'` | `partition_projection_values = ARRAY['a','b','c']` |
| Integer digits | `'projection.<col>.digits'='2'` | `partition_projection_digits = 2` |
| Custom path | `'storage.location.template'='s3://<bucket>/t/${dt}/'` | table property `partition_projection_location_template = 's3://<bucket>/t/${dt}/'` |

Trino example, written as Trino DDL:

```sql
CREATE TABLE lake.logs.access (
  request_id VARCHAR,
  status     INTEGER,
  dt         VARCHAR WITH (
    partition_projection_type = 'DATE',
    partition_projection_format = 'yyyy-MM-dd',
    partition_projection_range = ARRAY['2025-01-01', 'NOW'],
    partition_projection_interval = 1,
    partition_projection_interval_unit = 'DAYS'
  )
)
WITH (
  format = 'PARQUET',
  partitioned_by = ARRAY['dt'],
  external_location = 's3://<bucket>/logs/access/',
  partition_projection_enabled = true
);
```

- **Trino:** projection is read by the Hive connector. It is also honoured when Trino reads a table that Athena created with `projection.*` properties in Glue ⚠️ VERIFY on your version.
- **PrestoDB:** no documented partition projection support ⚠️ VERIFY. Register partitions in the metastore instead.
- **Athena:** projection only works for queries. It does not populate Glue. Other tools (Spark, Glue jobs) still see no partitions unless you also register them.

> ⚠️ **Danger:** With projection on, Athena **ignores partitions registered in Glue** for that table. If the template does not match the real folders, queries return **zero rows with no error**. Test with a `SELECT count(*)` on a known date after every change.

### F.4 File sizes and the small-files problem

Each file costs a request to object storage and a split to schedule. Thousands of 1 MB files are far slower than a few 256 MB files holding the same data. On Athena, S3 request time also adds to query time.

| Target | Value | Why |
|---|---|---|
| Data file size | 128 MB – 1 GB | Enough work per split; few S3 requests |
| Parquet row group | 64 – 128 MB ⚠️ VERIFY writer default | Good balance of skipping and read size |
| Files per partition | Tens, not thousands | Planning time grows with file count |

Where small files come from:

- Streaming jobs that commit every few seconds.
- `INSERT INTO ... VALUES` row by row.
- Over-partitioning (too many partition values).
- Too many writer tasks for a small result.

How to fix them:

| Product | Fix |
|---|---|
| Trino + Iceberg | `ALTER TABLE ice.s.t EXECUTE optimize(file_size_threshold => '128MB');` (the command file covers the basic form) |
| Trino + Hive | Rewrite a partition with `INSERT` and session `<catalog>.insert_existing_partitions_behavior = 'OVERWRITE'`, or CTAS into a new table and swap. Keep `scale_writers` on so small outputs get few files |
| PrestoDB + Iceberg | `CALL <catalog>.system.rewrite_data_files(...)` ⚠️ VERIFY procedure name and arguments on 0.300 |
| Athena + Iceberg | `OPTIMIZE <table> REWRITE DATA USING BIN_PACK;` (the command file covers it) |
| Athena + Hive | CTAS into a new table, then swap the location |

Relevant Trino writer settings:

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hive.target-max-file-size` | Target max file size for Hive writes | data size | `1GB` (484) | `512MB`–`1GB` | catalog reload (restart in practice) | File count | Too many small or too few huge files | Bigger files = fewer, slower writes |
| `iceberg.target-max-file-size` | Same for Iceberg (session: `target_max_file_size`) | data size | `1GB` (484) | `512MB`–`1GB` | catalog reload; session-level via `<catalog>.target_max_file_size` | File count | Same | Same |
| `scale-writers` | Start with one writer and add more as data grows | boolean | `true` (484) | `true` | restart; session `scale_writers` | File count, write speed | Keep on | Slightly slower big writes |

### F.5 Bucketing and sort order

- **Hive bucketing** (`bucketed_by`, `bucket_count`) splits each partition into a fixed number of files by hash. Joins and group-bys on the bucket key can avoid a shuffle. It only helps if all writers respect the bucket layout.
- **Iceberg** uses the `bucket(n, col)` partition transform instead.
- **Sort order** (`sorted_by`) puts close values together. Min/max skipping then works much better for range filters on that column. This is the cheapest way to speed up "point lookups" in a lake.

### F.6 Table statistics and the cost-based optimizer

The **cost-based optimizer (CBO)** picks join order and join type using table statistics: row counts, distinct values, null counts and min/max. Without stats, it guesses, and big tables may be broadcast by mistake.

#### Trino

```sql
-- Collect stats (Hive: all partitions, or a subset)
ANALYZE lake.sales.orders;
ANALYZE lake.sales.orders WITH (partitions = ARRAY[ARRAY['2026-12-01']]);

-- Iceberg: limit to useful columns to save time
ANALYZE ice.sales.orders WITH (columns = ARRAY['order_id', 'customer_id']);

-- Check what the optimizer sees
SHOW STATS FOR ice.sales.orders;
```

- Iceberg stores row counts in its metadata. Column NDV (number of distinct values) comes from `ANALYZE` ("extended statistics").
- `iceberg.extended-statistics.enabled` defaults to `true` (484) ⚠️ VERIFY.
- `hive.collect-column-statistics-on-write` collects stats as Trino writes Hive tables. Default `true` (484) ⚠️ VERIFY.

#### PrestoDB

`ANALYZE <table>` is supported for the Hive connector. `SHOW STATS FOR` works the same way. Iceberg support for `ANALYZE` ⚠️ VERIFY on 0.300.

#### Athena

Athena engine v3 has a cost-based optimizer that reads **column statistics from the Glue Data Catalog**. You generate them in Glue (console, or a Glue column-statistics task), not with an Athena `ANALYZE` statement ⚠️ VERIFY current API name (`aws glue start-column-statistics-task-run`).

### F.7 Join tuning

A **broadcast join** copies the small table to every worker. A **partitioned join** hashes both tables across workers. Broadcast is fast when the build side is small. It is a memory disaster when it is not.

| Setting | Trino | PrestoDB | Athena |
|---|---|---|---|
| Join type choice | `join_distribution_type` = `AUTOMATIC` (default) / `BROADCAST` / `PARTITIONED` | `join_distribution_type` same values ⚠️ VERIFY default | No session settings. Relies on CBO + Glue stats |
| Join order | `join_reordering_strategy` = `AUTOMATIC` (default) / `ELIMINATE_CROSS_JOINS` / `NONE` | `join_reordering_strategy` ⚠️ VERIFY default | Without stats, write the **largest table first** (left), smaller tables later |
| Broadcast cap | `join-max-broadcast-table-size` (default `100MB`) | ⚠️ VERIFY | n/a |

```sql
-- Trino / PrestoDB: force partitioned joins for one session
SET SESSION join_distribution_type = 'PARTITIONED';
```

Join tips that work everywhere:

- Filter both sides **before** the join.
- Join on columns with the **same type**. A cast inside the join condition can block dynamic filtering.
- Prefer `EXISTS` or `IN` over a join plus `DISTINCT` for "does it exist?" checks.

### F.8 Dynamic filtering

**Dynamic filtering** collects the join keys from the small (build) side while the query runs. It then sends them to the scan of the large (probe) side. The large table then reads only matching partitions or row groups.

Example: a fact table joined to `dim_date WHERE year = 2026`. Without dynamic filtering, all fact partitions are read. With it, only 2026 partitions are read.

| Product | Status | Key settings |
|---|---|---|
| Trino | Native, on by default | `enable-dynamic-filtering` (`true`), session `enable_dynamic_filtering`; `dynamic-filtering.wait-timeout`-style connector settings such as `hive.dynamic-filtering.wait-timeout` (default `0s`) ⚠️ VERIFY default |
| PrestoDB | Native, more limited ⚠️ VERIFY names | `enable_dynamic_filtering` session ⚠️ VERIFY |
| Athena | Native (engine v3 inherits Trino's behaviour), no settings | None. Write joins that let it work |

How to see it work (Trino):

```sql
EXPLAIN ANALYZE
SELECT sum(f.amount)
FROM ice.sales.orders f
JOIN ice.sales.dim_date d ON f.order_date = d.date_key
WHERE d.year = 2026;
-- Look for "dynamicFilterAssignments" in the plan and
-- "Dynamic filters" with collected domains in the scan stats.
```

- **Raise the wait timeout** (Hive connector) when the build side is slow but very selective. The scan then waits for the filter instead of starting a full read.
- Dynamic filtering works best on **partition columns** and **sorted columns**.

### F.9 Pushdown into connectors

**Pushdown** means Trino asks the source system to do part of the work. For a JDBC catalog (PostgreSQL, MySQL), Trino can push filters, projections, `LIMIT`, aggregations and some joins into the source database.

- Check with `EXPLAIN`: a pushed-down filter shows inside the `TableScan` node, not as a separate `Filter`.
- Large federated joins without pushdown pull whole tables over the network. Copy big remote tables into the lake instead.
- Athena Federated Query (Lambda connectors) supports predicate pushdown per connector ⚠️ VERIFY per connector. Each Lambda call adds latency and Lambda cost.

### F.10 Reading plans: EXPLAIN and EXPLAIN ANALYZE

| Command | What it shows | Products |
|---|---|---|
| `EXPLAIN <query>` | Logical plan: joins, filters, scans | Trino, PrestoDB, Athena |
| `EXPLAIN (TYPE DISTRIBUTED) <query>` | Plan split into fragments (stages) and exchanges | Trino, PrestoDB, Athena |
| `EXPLAIN (TYPE IO, FORMAT JSON) <query>` | Tables, columns and partition constraints read | Trino, PrestoDB ⚠️ VERIFY, Athena |
| `EXPLAIN ANALYZE <query>` | **Runs** the query and shows real rows, CPU, memory, input bytes per operator | Trino, PrestoDB, Athena (billed like a normal query) |
| `EXPLAIN ANALYZE VERBOSE <query>` | Extra operator detail | Trino |

What to look for:

1. **Input bytes per scan.** Large? Check pruning, format and column list.
2. **Rows in vs rows out of a filter.** Huge drop after the scan = the filter was not pushed into the scan.
3. **Exchange (shuffle) size.** Large = consider filtering earlier or a broadcast join.
4. **Skew.** One task with far more rows than others = skewed key. Salt the key or pre-aggregate.
5. **Spill.** Any spilled bytes = memory pressure (see [C.2](#c2-memory)).

The Trino and PrestoDB web UI (`http://<coordinator>:8080/ui/`) shows the same data per stage. Athena shows it in the console under **Query stats** and in `GetQueryRuntimeStatistics`.

### F.11 Iceberg table maintenance for speed

Iceberg keeps every snapshot and every small file until you clean up. Over time, planning slows down. The command file covers the basic `optimize` and `expire_snapshots`. Here is the full set for Trino, with tuning options:

```sql
-- 1. Compact small files (only files under the threshold)
ALTER TABLE ice.sales.orders EXECUTE optimize(file_size_threshold => '128MB');

-- Compact only recent partitions (cheaper)
ALTER TABLE ice.sales.orders EXECUTE optimize
WHERE order_ts >= DATE '2026-12-01';

-- 2. Rewrite manifest files (speeds up planning)
ALTER TABLE ice.sales.orders EXECUTE optimize_manifests;

-- 3. Drop old snapshots (frees storage; limits time travel)
ALTER TABLE ice.sales.orders EXECUTE expire_snapshots(retention_threshold => '7d');

-- 4. Delete files no snapshot references (e.g., from failed writes)
ALTER TABLE ice.sales.orders EXECUTE remove_orphan_files(retention_threshold => '7d');
```

- `expire_snapshots` and `remove_orphan_files` refuse thresholds below `iceberg.expire-snapshots.min-retention` / `iceberg.remove-orphan-files.min-retention` (default `7d` in 484).
- Athena equivalents: `OPTIMIZE ... REWRITE DATA USING BIN_PACK` and `VACUUM` (the command file covers both).
- PrestoDB: Iceberg procedures use `CALL <catalog>.system.<procedure>(...)` ⚠️ VERIFY names on 0.300.

> ⚠️ **Danger:** `remove_orphan_files` with a short retention can delete files that a **running** write is about to commit. Keep at least the 7-day default.

### F.12 Performance checklist (quick)

- [ ] Hot tables are Parquet or ORC, with ZSTD or Snappy.
- [ ] Every large table is partitioned on its main filter column, or is an Iceberg table with a partition transform.
- [ ] Files are 128 MB – 1 GB; no partitions with thousands of tiny files.
- [ ] `ANALYZE` (Trino/PrestoDB) or Glue column stats (Athena) run after big loads.
- [ ] `EXPLAIN ANALYZE` on the top 10 slowest queries reviewed this month.
- [ ] Dynamic filtering is visible in plans for star-schema joins.
- [ ] Iceberg tables have scheduled `optimize` and `expire_snapshots`.

---

## G. Scalability & High Availability

**Why this matters.** These engines hold no data, so "high availability" means two things: queries keep running when a node dies, and users can still submit queries when the coordinator dies. Your data's durability depends on the storage (S3, ADLS, GCS) and the metastore, not on the engine.

### G.1 How each product scales

| Product | Scale reads | Scale writes | Scale concurrency |
|---|---|---|---|
| Trino | Add workers (more splits in parallel) | Add workers; writer scaling (`scale_writers`) | Resource groups ([C.8](#c8-resource-groups)); more clusters behind Trino Gateway |
| PrestoDB | Add workers | Add workers | Resource groups; more clusters; disaggregated coordinator ⚠️ VERIFY status |
| Athena | Automatic (serverless) | Automatic; 100-partition limit per CTAS/INSERT | Account quotas on active DML queries; Capacity Reservations for guaranteed DPUs |

### G.2 The coordinator is a single point of failure

A Trino or PrestoDB cluster has **one** active coordinator. If it dies:

- All running queries on that cluster fail.
- New queries fail until it comes back.
- Workers keep running but have nothing to do.

There is **no built-in coordinator failover** in open-source Trino. Common patterns:

| Pattern | How | Label |
|---|---|---|
| Fast restart | Kubernetes Deployment with 1 coordinator replica and a readiness probe on `/v1/info` | Native + orchestration |
| Two clusters behind a router | [Trino Gateway](https://trinodb.github.io/trino-gateway/) routes users to healthy clusters; drain one, upgrade, switch | External tool (OSS) |
| Managed service | Starburst Galaxy, Amazon EMR, Athena | External tool (commercial) / Managed-service only |
| Client retry | Clients retry on connection failure with back-off | Native (client side) |

### G.3 Worker failures and fault-tolerant execution (Trino)

By default, if one worker fails, every query using it fails. **Fault-tolerant execution (FTE)** fixes this by retrying (see [C.5](#c5-fault-tolerant-execution-trino-only)).

| `retry-policy` | What is retried | Needs exchange manager? | Best for |
|---|---|---|---|
| `NONE` (default) | Nothing | No | Short interactive queries |
| `QUERY` | The whole query | Only for large result sets | Many small queries; spot workers |
| `TASK` | Individual tasks | **Yes** (S3/ADLS/GCS/HDFS/local spooling) | Long batch ETL, very large joins |

- FTE with `TASK` lets a batch job run on **spot/preemptible** workers safely. This is a large cost lever ([H.5](#h5-autoscaling-options-and-limits)).
- FTE adds overhead (spooling to storage). Keep interactive clusters on `NONE` and batch clusters on `TASK`.
- **PrestoDB:** no equivalent of Trino FTE in the main Java engine ⚠️ VERIFY (Presto-on-Spark is the PrestoDB answer for fault-tolerant batch).
- **Athena:** retries are internal and not configurable. A failed query is not charged; you re-run it.

### G.4 Multi-cluster and multi-region

- **Trino Gateway** (OSS) puts several clusters behind one URL. It can route by user, source or header (for example, BI to a small fast cluster, ETL to a big FTE cluster). It also enables blue/green upgrades.
- **Multi-region (Trino/PrestoDB):** run a cluster per region, each reading regional storage. Cross-region reads cost egress ([H.8](#h8-network-and-egress-cost-notes-cloud)).
- **Multi-region (Athena):** Athena is regional. For DR, replicate S3 data (S3 Cross-Region Replication), replicate the Glue catalog (by IaC or a sync job; no native Glue multi-region replication ⚠️ VERIFY), and recreate workgroups from Terraform.

### G.5 Recovery objectives (RPO / RTO)

**RPO** (recovery point objective) is how much data you can lose. **RTO** (recovery time objective) is how long you can be down.

| Failure | What you lose | Typical RPO | Typical RTO | Mechanism | Label |
|---|---|---|---|---|---|
| Worker crash (Trino, no FTE) | Running queries on it | 0 data loss | Seconds (re-run query) | Client retry | built-in |
| Worker crash (Trino, FTE `TASK`) | Nothing visible | 0 | Seconds (task retried) | FTE + exchange manager | built-in |
| Coordinator crash | All running queries | 0 data loss | 1–5 min (restart) | K8s / systemd restart | built-in |
| Coordinator crash, 2 clusters | Running queries on one cluster | 0 | Seconds (gateway reroutes) | Trino Gateway | external |
| Metastore (HMS) DB lost | Table definitions | Last DB backup | Hours | DB backups / RDS snapshots | external |
| Glue Data Catalog | Table definitions | Near 0 (AWS-managed) | Minutes (in-region) | AWS service; IaC for DR | paid |
| Iceberg table bad write | Bad snapshot | 0 (roll back) | Minutes | `rollback_to_snapshot` / time travel | built-in |
| S3 object deleted | Data files | Depends on versioning | Minutes–hours | S3 Versioning, CRR, AWS Backup | paid |
| Whole region down (Athena) | Service in region | Replication lag | Hours (switch region) | S3 CRR + catalog in IaC | paid |
| Config / catalog files lost | Cluster config | Last git commit | Minutes | Config in git + IaC | external |

### G.6 Scaling limits to know

- **Coordinator CPU and heap** limit concurrency and planning of tables with very many files/partitions. Give the coordinator more heap than workers on big clusters.
- **Metastore** calls limit planning on Hive tables with many partitions. Use projection (F.3), caching (E.3) or Iceberg.
- **Athena:** max 1 million partitions per scan; quota on active DML queries per account ⚠️ VERIFY current default per region; `TooManyRequestsException` when exceeded.

---

## H. Resource Utilization & Cost Optimization

**Why this matters.** The two products bill in very different ways:

- **Trino / PrestoDB (self-run or EMR):** you pay for **machines per hour**, busy or idle. Waste = idle or oversized clusters.
- **Athena (per-query mode):** you pay **per TB scanned** (about $5/TB in most regions ⚠️ VERIFY your region; 10 MB minimum per query; DDL and failed queries are free; cancelled queries are billed for data scanned). Waste = scanning bytes you did not need.
- **Athena Capacity Reservations:** you pay **per DPU-hour** ($0.30/DPU-hour, 1-minute minimum ⚠️ VERIFY region), whether queries run or not. One DPU is about 4 vCPU and 16 GB.

### H.1 Detecting over-provisioned resources

| Signal | Where to look | Meaning |
|---|---|---|
| Worker CPU < 20% during business hours | Node metrics, `system.runtime.nodes` | Too many or too large workers |
| Cluster memory reservation < 30% at peak | JMX `ClusterMemoryPool`, web UI | Heap too big or too many nodes |
| Zero queued queries all day, low running count | `system.runtime.queries` | Concurrency headroom far above need |
| Cluster up 24/7, queries only 9–18h | Query history by hour | Missing auto-suspend |
| Capacity Reservation `DPUConsumed` far below allocated | CloudWatch `AWS/Athena` | Too many DPUs reserved |

### H.2 Detecting under-provisioned resources

| Signal | Where to look | Meaning |
|---|---|---|
| Queries fail with `EXCEEDED_*_MEMORY_LIMIT` | `system.runtime.queries.error_code` | Memory limits or node RAM too small |
| Queue time > 10% of wall time | Web UI, `queued_time_ms` | Not enough concurrency or resource-group limits too low |
| Spill bytes growing | JMX spill metrics, `EXPLAIN ANALYZE` | Memory pressure |
| Full GC pauses > 1 s | JVM GC logs, JMX | Heap too small or too much per-query memory |
| Athena `QueryQueueTime` high | CloudWatch | Account concurrency quota reached; consider Capacity Reservations |

### H.3 Right-sizing procedure

1. **Measure two weeks** of query history: peak running queries, peak cluster memory, p95 wall time.
2. **Fix the data first** (formats, partitions, file sizes). This often cuts CPU by more than any resize.
3. **Pick the node shape:** memory-optimized instances for join-heavy work; general-purpose for scan-heavy work. Fewer large workers beat many tiny ones (less exchange overhead).
4. **Set worker count** so peak cluster memory reservation sits at 60–70%.
5. **Split workloads** (BI vs ETL) into resource groups or separate clusters before buying more nodes.
6. **Re-check monthly.** Workloads drift.

### H.4 Idle detection, auto-suspend, pause and scale-to-zero

| Product | Scale-to-zero? | How |
|---|---|---|
| Trino (self-managed) | Not native | Schedule (cron / K8s CronJob) to scale workers to 0 outside hours; keep coordinator small or stop it |
| Trino on K8s | External tool (OSS) | KEDA scaling on queued/running query metrics; scale workers to 0 when idle ⚠️ VERIFY scaler setup |
| Amazon EMR (Trino/PrestoDB) | Managed-service only | Auto-termination after idle timeout; managed scaling down to the minimum |
| Starburst Galaxy | Managed-service only (commercial) | Cluster auto-suspend after idle minutes |
| Athena per-query | Always zero when idle | Nothing to do |
| Athena Capacity Reservations | Managed-service only | Cancel or reduce the reservation outside peak hours (scripted via API); changes can take up to 30 minutes |

Idle check for Trino:

```sql
-- Queries in the last 24 hours, grouped by hour
SELECT date_trunc('hour', created) AS hour, count(*) AS queries
FROM system.runtime.queries
WHERE created > current_timestamp - INTERVAL '1' DAY
GROUP BY 1 ORDER BY 1;
```

> `system.runtime.queries` holds only recent queries in coordinator memory (`query.max-history`, default 100 ⚠️ VERIFY). For long history, use an event listener ([J.4](#j4-event-listeners-and-query-history)).

### H.5 Autoscaling options and limits

- **Graceful shutdown is required.** Before removing a worker, put it in `SHUTTING_DOWN`. It stops taking new tasks, finishes current ones, then exits after `shutdown.grace-period` (default `2m`):

```bash
curl -X PUT -H "Content-type: application/json" \
  -d '"SHUTTING_DOWN"' \
  http://<worker>:8081/v1/info/state
```

- Access control must allow the shutdown call. On K8s, run it in a `preStop` hook and set `terminationGracePeriodSeconds` longer than the grace period plus the longest task.
- **Scale-up only helps new splits.** A running query will use new workers only for stages not yet scheduled.
- **Spot / preemptible workers:** safe for batch only with FTE `TASK` retry ([G.3](#g3-worker-failures-and-fault-tolerant-execution-trino)). Without FTE, one spot reclaim fails every query on that node.
- **Amazon EMR:** managed scaling sets min/max units; use instance fleets with spot for task nodes ⚠️ VERIFY Trino-specific guidance in EMR docs.
- **Athena:** scales automatically per query. The limit is the account quota, not capacity you control (unless you buy Capacity Reservations).

### H.6 Workload isolation and query cost controls

| Control | Trino | PrestoDB | Athena |
|---|---|---|---|
| Separate workloads | Resource groups ([C.8](#c8-resource-groups)), Trino Gateway routing | Resource groups | One **workgroup** per team or app |
| Cap memory per query | `query.max-memory`, `query.max-memory-per-node` | Same names | n/a (serverless) |
| Cap time per query | `query.max-execution-time`, `query.max-run-time` | ⚠️ VERIFY names | Workgroup DML timeout (raise up to 240 min via quota) |
| Cap bytes scanned per query | `query.max-scan-physical-bytes` ⚠️ VERIFY | ⚠️ VERIFY | **`BytesScannedCutoffPerQuery`** (10 MB minimum). Query is cancelled and billed for what it scanned |
| Cap bytes per period | Resource group `cpuQuotaPeriod` / soft CPU limits | Same | Workgroup **data usage alerts** (hourly/daily) → CloudWatch alarm → SNS → Lambda can disable the workgroup |
| Guaranteed capacity | Dedicated cluster | Dedicated cluster | **Capacity Reservation** (min 4 DPU, steps of 4) |
| Chargeback | Resource group + event listener logs | Same | Workgroup tags + Cost Explorer; CloudWatch per-workgroup metrics |

Athena: set a per-query scan limit on a workgroup:

```bash
aws athena update-work-group \
  --work-group <workgroup> \
  --configuration-updates 'BytesScannedCutoffPerQuery=107374182400,EnforceWorkGroupConfiguration=true'
# 100 GB per query. EnforceWorkGroupConfiguration stops clients from overriding settings.
```

**Per-TB vs Capacity Reservations (Athena).** A rough break-even:

```text
Per-TB cost per hour        = TB scanned per hour × $5
Reservation cost per hour   = DPUs × $0.30   (e.g., 24 DPU = $7.20/hour)
Reservation wins when you scan more than ~1.5 TB/hour steadily on 24 DPUs.
```

Use reservations for steady, predictable heavy load or when you need guaranteed concurrency. Use per-TB for spiky or light use. Prices ⚠️ VERIFY on the Athena pricing page for your region.

### H.7 Storage lifecycle

Engines do not store data, but they create data:

| What | Where | Lifecycle action |
|---|---|---|
| Athena query results | Workgroup output location in S3 | S3 lifecycle: expire after 7–30 days |
| Incomplete multipart uploads | Result and table buckets | S3 lifecycle: abort after 1–7 days |
| FTE exchange spooling | Exchange manager base directory | S3 lifecycle: expire after 1 day (Trino cleans up, but failed clusters leave files) |
| Iceberg old snapshots and orphans | Table location | `expire_snapshots`, `remove_orphan_files` (F.11) |
| Hive staging / temp files from failed writes | Table location `_tmp` / staging dirs | Periodic cleanup job ⚠️ VERIFY exact prefixes |
| Cold partitions | Table location | S3 Intelligent-Tiering. **Avoid Glacier** classes for queried tables: Athena and Trino cannot read archived objects |

### H.8 Network and egress cost notes (cloud)

- **Keep compute and data in the same region.** Cross-region S3 reads cost per GB and add latency.
- **Same-AZ placement** for Trino workers cuts inter-AZ shuffle charges on AWS. The trade-off is lower AZ resilience.
- **Use S3 gateway VPC endpoints** so EC2/EKS traffic to S3 avoids NAT gateway charges.
- **Federated queries** (Trino JDBC catalogs, Athena Federated Query) move whole tables across the network if pushdown fails.
- **Large result sets** to clients cost egress. Use `UNLOAD` (Athena) or CTAS to S3 instead of pulling to a laptop.

### H.9 Waste Hunt checklist

- [ ] **Huge scans** — `aws athena batch-get-query-execution --query-execution-ids <ids> --query 'QueryExecutions[].[QueryExecutionId,Statistics.DataScannedInBytes]'` (ids from `aws athena list-query-executions --work-group <wg>`) shows queries > 100 GB → partition the table or convert it to Iceberg.
- [ ] **Row-format tables in hot paths** — `SHOW CREATE TABLE <table>` shows `TEXTFILE`/JSON SerDe → CTAS to Parquet + ZSTD.
- [ ] **No per-query scan limit** — `aws athena get-work-group --work-group <wg> --query 'WorkGroup.Configuration.BytesScannedCutoffPerQuery'` returns null → set a cutoff.
- [ ] **Clients overriding workgroup settings** — `... --query 'WorkGroup.Configuration.EnforceWorkGroupConfiguration'` is false → set true.
- [ ] **Result reuse off for dashboards** — dashboards re-run the same SQL → enable result reuse ([E.5](#e5-athena-query-result-reuse)).
- [ ] **Query results kept forever** — `aws s3api get-bucket-lifecycle-configuration --bucket <results-bucket>` has no expiry → add one.
- [ ] **Incomplete multipart uploads** — same command shows no `AbortIncompleteMultipartUpload` → add it.
- [ ] **Idle Trino cluster** — `SELECT count(*) FROM system.runtime.queries WHERE created > current_timestamp - INTERVAL '1' HOUR` is 0 for hours → schedule scale-down.
- [ ] **Oversized workers** — peak cluster memory reservation < 30% for 2 weeks → fewer or smaller workers.
- [ ] **On-demand workers for batch** — batch cluster has `retry-policy=NONE` and no spot → enable FTE `TASK`, move to spot.
- [ ] **Small files** — Trino: `SELECT count(*), avg(file_size_in_bytes) FROM ice.s."orders$files"` shows avg < 32 MB → schedule `optimize`.
- [ ] **Snapshot pile-up** — `SELECT count(*) FROM ice.s."orders$snapshots"` in the thousands → schedule `expire_snapshots`.
- [ ] **Under-used Capacity Reservation** — CloudWatch `DPUConsumed` / `DPUAllocated` < 40% ⚠️ VERIFY metric names → reduce DPUs.
- [ ] **Cross-region reads** — S3 bucket region differs from Trino/Athena region → move compute or replicate data.

---

## I. Security & Access Management

**Why this matters.** A query engine can read **every** table its catalogs can reach. If the engine has broad S3 or database credentials, then engine-level security is the only thing between a user and all your data.

Three layers to get right:

1. **Authentication** — who is this user?
2. **Authorization** — what may they read or change?
3. **Encryption** — is data safe on the wire and at rest?

### I.1 Authentication (Trino)

Set in `config.properties` on the coordinator. Several types can be combined, tried in order.

```properties
http-server.authentication.type=PASSWORD,OAUTH2
http-server.https.enabled=true
http-server.https.port=8443
http-server.https.keystore.path=/etc/trino/tls/keystore.pem
internal-communication.shared-secret=${ENV:TRINO_SHARED_SECRET}
```

| Type | Use | Label |
|---|---|---|
| `PASSWORD` + file | Small teams, dev. `password-authenticator.name=file`, `file.password-file=/etc/trino/password.db` (bcrypt/PBKDF2 htpasswd) | Native |
| `PASSWORD` + LDAP | Corporate directory. `password-authenticator.name=ldap`, `ldap.url=ldaps://<host>:636`, `ldap.user-bind-pattern=...` | Native |
| `OAUTH2` | SSO for web UI and clients (Okta, Azure AD, Keycloak). `http-server.authentication.oauth2.issuer`, `.client-id`, `.client-secret` | Native |
| `JWT` | Tokens from your own identity system | Native |
| `KERBEROS` | Hadoop estates | Native |
| `CERTIFICATE` | Mutual TLS for service accounts | Native |
| `HEADER` | Behind a trusted proxy that sets the user header ⚠️ VERIFY availability in 484 | Native |

- Authentication **requires HTTPS** on the coordinator (or TLS terminated at a trusted load balancer with `http-server.process-forwarded=true`).
- **`internal-communication.shared-secret`** must be set (same value on every node) when authentication is on. It signs coordinator–worker traffic.
- **Secrets:** use `${ENV:<VAR>}` in any properties file instead of plain text. Inject the variable from your secret store.

### I.2 Authentication (PrestoDB)

PrestoDB supports `PASSWORD` (LDAP and file), `KERBEROS`, `JWT` and `CERTIFICATE` ⚠️ VERIFY exact list for 0.300 on the [PrestoDB security docs](https://prestodb.io/docs/current/security.html). Property names are similar to Trino but **not always identical**. Do not copy Trino files without checking.

### I.3 Authorization (Trino / PrestoDB)

| Option | How | Label |
|---|---|---|
| File-based access control | `access-control.properties`: `access-control.name=file`, `security.config-file=/etc/trino/rules.json`, `security.refresh-period=1m` | Native |
| Open Policy Agent (Trino) | `access-control.name=opa`, `opa.policy.uri=http://<opa>:8181/v1/data/trino/allow` | Native plugin + External tool (OSS) |
| Apache Ranger (Trino) | `access-control.name=ranger` ⚠️ VERIFY built-in plugin version | Native plugin + External tool (OSS) |
| Apache Ranger (PrestoDB) | Ranger plugin for PrestoDB ⚠️ VERIFY | External tool (OSS) |
| SQL `GRANT` / roles | Connector-dependent (e.g., Hive `hive.security=sql-standard`) | Native |
| Starburst built-in access control | Row filters, column masks, UI | External tool (commercial) |

Small `rules.json` example (Trino file-based):

```json
{
  "catalogs": [
    { "group": "admins",   "catalog": ".*",   "allow": "all" },
    { "group": "analysts", "catalog": "lake", "allow": "read-only" },
    { "catalog": "system", "allow": "none" }
  ],
  "tables": [
    { "group": "analysts", "schema": "hr", "table": ".*", "privileges": [] },
    { "group": "analysts", "privileges": ["SELECT"] }
  ]
}
```

- Rules match **top to bottom**; the first match wins. Put deny rules first.
- File-based rules also support **row filters** and **column masks** (`filter`, `mask` keys) ⚠️ VERIFY syntax on your version.
- Map users to groups with a group provider (`group-provider.properties`, e.g., `group-provider.name=file`).

### I.4 Storage credentials

- Give Trino workers an **IAM role** (instance profile or IRSA on EKS), not static keys.
- Scope the role to the buckets the catalogs need. Separate catalogs can use separate roles (`s3.iam-role` per catalog ⚠️ VERIFY property name for native S3 filesystem).
- With file-based access control, users cannot bypass rules, but **the engine role can read everything**. Any user with admin on the cluster effectively has the role's rights.

### I.5 Athena security

Athena uses AWS IAM, not database users.

| Control | How | Label |
|---|---|---|
| Who can run queries | IAM policy on `athena:StartQueryExecution` etc., **scoped to a workgroup ARN** | Managed-service only |
| What tables they see | IAM on Glue (`glue:GetTable`, ...) and S3 `GetObject` | Managed-service only |
| Fine-grained (row, column, cell) | **AWS Lake Formation** permissions and data filters | Managed-service only |
| Result encryption | Workgroup `EncryptionConfiguration`: `SSE_S3`, `SSE_KMS` or `CSE_KMS` | Managed-service only |
| Network | Interface VPC endpoint (PrivateLink) for Athena; S3 gateway endpoint | Managed-service only |
| Audit | AWS CloudTrail logs every Athena API call | Managed-service only |

```json
{
  "Effect": "Allow",
  "Action": ["athena:StartQueryExecution", "athena:GetQueryExecution", "athena:GetQueryResults"],
  "Resource": "arn:aws:athena:<region>:<account-id>:workgroup/<workgroup>"
}
```

> ⚠️ **Danger:** Athena query results land in S3 as plain CSV unless the workgroup encrypts them. Anyone who can read the results bucket can read every result. Lock down the results bucket and enforce encryption with `EnforceWorkGroupConfiguration=true`.

### I.6 Encryption

| Path | Trino / PrestoDB | Athena |
|---|---|---|
| Client → coordinator | HTTPS (`http-server.https.*`) | HTTPS always |
| Coordinator ↔ workers | `internal-communication.https.required=true` ⚠️ VERIFY in 484 plus shared secret | Managed by AWS |
| Data at rest | S3 SSE-S3 / SSE-KMS (bucket default) | Same, plus result encryption |
| Spill files | `spill-encryption-enabled=true` ⚠️ VERIFY name | n/a |
| FTE exchange data | `exchange.encryption-enabled` (default `true`) ⚠️ VERIFY | n/a |

### I.7 Auditing

- **Trino / PrestoDB:** event listeners write every query (user, SQL, tables read, bytes) to HTTP endpoints, Kafka, a database or OpenLineage ([J.4](#j4-event-listeners-and-query-history)).
- **Athena:** CloudTrail for API calls; `ListQueryExecutions` / `GetQueryExecution` for SQL text and stats (kept 45 days ⚠️ VERIFY).

---

## J. Monitoring & Observability

**Why this matters.** Most outages in these engines are slow, not sudden: queues grow, memory creeps up, files multiply. Good monitoring shows the trend before users complain.

### J.1 Built-in sources (Trino / PrestoDB)

| Source | What it gives | How to read it |
|---|---|---|
| Web UI | Live queries, stages, tasks, per-operator stats | `http://<coordinator>:8080/ui/` |
| `system.runtime.queries` | Recent queries: state, user, timings, error code | SQL |
| `system.runtime.nodes` | Nodes, version, state (`active`, `shutting_down`) | SQL |
| `system.runtime.tasks` | Tasks per node, rows, bytes | SQL |
| JMX | JVM and engine metrics (memory pools, query counts, GC) | JMX connector (`jmx.current."<mbean>"`) or a JMX exporter |
| OpenMetrics endpoint (Trino) | Prometheus-format metrics at `/metrics`; extra JMX beans via `openmetrics.jmx-object-names` ⚠️ VERIFY property name | HTTP scrape |
| REST API | `/v1/info`, `/v1/query`, `/v1/node` | HTTP |

```sql
-- Running and queued queries right now
SELECT state, count(*) FROM system.runtime.queries GROUP BY state;

-- Slowest finished queries (recent history only)
SELECT query_id, "user", source, state, queued_time_ms, analysis_time_ms, end - started AS run_time
FROM system.runtime.queries
WHERE state = 'FINISHED'
ORDER BY end - started DESC
LIMIT 20;

-- Failure reasons
SELECT error_type, error_code, count(*) FROM system.runtime.queries
WHERE state = 'FAILED' GROUP BY 1, 2 ORDER BY 3 DESC;

-- Cluster memory via the JMX connector (catalog named jmx)
SELECT * FROM jmx.current."trino.memory:type=ClusterMemoryPool,name=general";  -- ⚠️ VERIFY bean name
```

### J.2 Athena sources

| Source | What it gives |
|---|---|
| CloudWatch namespace `AWS/Athena` | `TotalExecutionTime`, `QueryQueueTime`, `QueryPlanningTime`, `EngineExecutionTime`, `ServiceProcessingTime`, `ProcessedBytes` by `WorkGroup`, `QueryState`, `QueryType`. Needs `PublishCloudWatchMetricsEnabled=true` on the workgroup |
| Capacity Reservation metrics | `DPUAllocated`, `DPUConsumed` ⚠️ VERIFY exact names and dimensions |
| `GetQueryExecution` | Per query: state, bytes scanned, timings, reuse flag |
| `GetQueryRuntimeStatistics` | Per query: stage timeline, rows and bytes per stage |
| EventBridge | "Athena Query State Change" events for alerting on failures |
| CloudTrail | Who called which API |

### J.3 Top 15 metrics to watch

| # | Metric | Product | Alert when |
|---|---|---|---|
| 1 | Queued queries | Trino/PrestoDB | > 0 for 5+ min outside batch windows |
| 2 | Running queries | Trino/PrestoDB | Near resource-group hard limit |
| 3 | Query failure rate by `error_type` | All | `INTERNAL_ERROR` or `INSUFFICIENT_RESOURCES` > 1% |
| 4 | p95 query wall time | All | 2× baseline |
| 5 | p95 queue time (`QueryQueueTime`) | All | > 10% of wall time |
| 6 | Cluster memory reserved / total | Trino/PrestoDB | > 85% sustained |
| 7 | Blocked nodes (memory) | Trino/PrestoDB | > 0 |
| 8 | JVM heap after GC | Trino/PrestoDB | > 80% of `-Xmx` |
| 9 | GC pause time | Trino/PrestoDB | Full GC > 1 s |
| 10 | Active workers | Trino/PrestoDB | Below expected count |
| 11 | Worker CPU | Trino/PrestoDB | > 90% sustained or < 20% (waste) |
| 12 | Spilled bytes | Trino/PrestoDB | Any steady growth |
| 13 | Bytes scanned (`ProcessedBytes`) per workgroup | Athena | Above budget per hour/day |
| 14 | Filesystem cache hit rate | Trino | < 50% for repeat workloads |
| 15 | Metastore / Glue call latency and throttles | All | Rising; `ThrottlingException` in logs |

### J.4 Event listeners and query history

`system.runtime.queries` only keeps recent queries in memory. For history, add an **event listener**. It receives "query created" and "query completed" events.

| Listener | Label | Notes |
|---|---|---|
| HTTP event listener | Native (Trino) | POSTs JSON to your endpoint |
| Kafka event listener | Native (Trino) | Stream to Kafka, then to a lake table |
| MySQL event listener | Native (Trino) | Writes to a MySQL table ⚠️ VERIFY name/status in 484 |
| OpenLineage event listener | Native (Trino) | Lineage to Marquez or other OpenLineage backends |
| Custom listener | Native SPI | Java plugin |
| PrestoDB event listeners | Native SPI ⚠️ VERIFY bundled listeners | |

```properties
# etc/event-listener.properties (Trino)
event-listener.name=http
http-event-listener.connect-ingest-uri=https://<collector>/trino/events
http-event-listener.log-completed=true
```

### J.5 Exporters and dashboards

| Tool | Label | Use |
|---|---|---|
| Trino OpenMetrics `/metrics` | Native | Scrape directly with Prometheus |
| Prometheus JMX exporter (Java agent) | External tool (OSS) | Works for Trino and PrestoDB; add `-javaagent:...` to `jvm.config` |
| Grafana | External tool (OSS) | Dashboards on Prometheus or CloudWatch |
| Amazon CloudWatch | Managed-service only | Athena and EMR metrics, alarms |
| Amazon Managed Service for Prometheus / Grafana | Managed-service only | Hosted Prometheus/Grafana for EKS |
| Datadog Trino integration | External tool (commercial) | Collects JMX metrics ⚠️ VERIFY current integration |
| Starburst Insights | External tool (commercial) | Query history and cost views |

### J.6 Logs

- Trino/PrestoDB server log: `var/log/server.log` under the data directory. Set levels in `etc/log.properties` (e.g., `io.trino=INFO`).
- HTTP request log: `var/log/http-request.log`.
- Turn on **JVM GC logging** in `jvm.config` for memory investigations.

---

## K. Maintenance & Administration

**Why this matters.** The engine itself needs little care. The **tables** it reads, the **metastore** and the **upgrade path** need regular attention.

### K.1 Upgrades

| Product | Release pace | How to upgrade |
|---|---|---|
| Trino | Frequent (often every 1–3 weeks) | All nodes must run the **same version**. No rolling upgrade inside one cluster. Use blue/green: build a new cluster, switch Trino Gateway or DNS, drain the old one. Read release notes for removed properties first: an unknown property stops the server from starting |
| PrestoDB | Roughly monthly ⚠️ VERIFY | Same rule: same version on all nodes. Blue/green recommended |
| Athena | AWS-managed engine versions | Workgroup `EngineVersion`: `AUTO` upgrades for you; pin a version to control timing, and test on a separate workgroup first |
| Amazon EMR | Per EMR release | Bundles a fixed Trino/PrestoDB version; upgrade by launching a cluster on the new release |

Upgrade checklist (Trino/PrestoDB):

1. Read every release note between your version and the target. Search for "removed", "renamed", "default".
2. Check the Java version required (Trino 484 needs Java 25; the official Docker image includes it).
3. Start the new version in staging with **production config files**. Fix startup errors.
4. Replay a sample of real queries (from event-listener logs) and compare timings.
5. Switch traffic, keep the old cluster for quick rollback for one day.

### K.2 Routine admin commands

```sql
-- Trino: refresh metastore cache after external changes
CALL lake.system.flush_metadata_cache();

-- Trino: register Hive partitions written by other tools (command file has more)
CALL lake.system.sync_partition_metadata('sales', 'orders', 'ADD');

-- Kill a runaway query (Trino / PrestoDB)
CALL system.runtime.kill_query(query_id => '<query_id>', message => 'Killed by admin');
```

```bash
# Athena: stop a query
aws athena stop-query-execution --query-execution-id <query_id>

# Trino: drain a worker before maintenance (see H.5)
curl -X PUT -H "Content-type: application/json" -d '"SHUTTING_DOWN"' http://<worker>:8081/v1/info/state
```

### K.3 Maintenance schedule

| Frequency | Task | Product |
|---|---|---|
| Continuous | Alerts on J.3 metrics | All |
| Daily | Review failed queries by error code; top 10 by bytes scanned | All |
| Daily | Iceberg `optimize` on partitions written yesterday (streaming tables) | Trino, Athena |
| Weekly | `expire_snapshots` (keep ≥ 7 days), `optimize_manifests` on busy Iceberg tables | Trino, Athena (`VACUUM`) |
| Weekly | `ANALYZE` changed tables (Trino/PrestoDB) or Glue column stats (Athena) | All |
| Weekly | Review Athena workgroup spend vs budget | Athena |
| Monthly | `remove_orphan_files` (keep ≥ 7 days) | Trino |
| Monthly | Review resource-group limits against queue metrics | Trino, PrestoDB |
| Monthly | Run the [H.9 Waste Hunt](#h9-waste-hunt-checklist) | All |
| Monthly | Plan upgrade to a recent release | Trino, PrestoDB |
| Quarterly | Right-size the cluster (H.3); review Capacity Reservations | All |
| Quarterly | Rotate secrets: shared secret, LDAP bind, OAuth client secret, TLS certificates | Trino, PrestoDB |
| Yearly | DR test: rebuild a cluster and catalog from IaC in a clean account/region | All |

---

## L. Extensions, Plugins & Ecosystem

**Plugins** in Trino and PrestoDB are Java JARs in the `plugin/` directory. Connectors, access control, event listeners and password authenticators are all plugins. Athena does not take plugins; it extends through **Lambda-based federated connectors** and user-defined functions (UDFs) on Lambda.

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| Hive connector | Connector | Query Hive-layout tables on S3/HDFS via HMS or Glue | Bundled; catalog file `connector.name=hive` | Apache-2.0 | Trino, PrestoDB | Trino / PrestoDB projects |
| Iceberg connector | Connector | Iceberg tables: time travel, hidden partitioning, ACID | Bundled; `connector.name=iceberg` | Apache-2.0 | Trino, PrestoDB; Athena native | Trino / PrestoDB projects; AWS |
| Delta Lake connector | Connector | Read/write Delta tables | Bundled; `connector.name=delta_lake` | Apache-2.0 | Trino; PrestoDB ⚠️ VERIFY; Athena read | Trino project |
| Hudi connector | Connector | Read Hudi tables | Bundled; `connector.name=hudi` | Apache-2.0 | Trino, PrestoDB; Athena read | Projects |
| PostgreSQL / MySQL / SQL Server connectors | Connector | Federated queries with pushdown | Bundled | Apache-2.0 | Trino, PrestoDB | Projects |
| Kafka connector | Connector | Query Kafka topics as tables | Bundled | Apache-2.0 | Trino, PrestoDB | Projects |
| Athena Federated Query connectors | Connector (Lambda) | Query DynamoDB, RDS, CloudWatch Logs and more from Athena | Deploy from AWS Serverless Application Repository | Apache-2.0 | Athena only | AWS |
| Trino Gateway | Router / load balancer | Multi-cluster routing, blue/green upgrades | Docker / Helm | Apache-2.0 | Trino | Trino project |
| Trino Helm chart | Deployment | Run Trino on Kubernetes | `helm repo add trino https://trinodb.github.io/charts` | Apache-2.0 | Trino | Trino project |
| Presto C++ (Velox) | Native worker | C++ worker for faster scans and joins | Build or container image ⚠️ VERIFY | Apache-2.0 | PrestoDB | Presto Foundation / Meta / IBM |
| Presto-on-Spark | Execution mode | Run PrestoDB SQL on Spark for fault-tolerant batch | Spark job ⚠️ VERIFY | Apache-2.0 | PrestoDB | Presto Foundation |
| Open Policy Agent | Access control | Policy-as-code authorization | `access-control.name=opa` + OPA server | Apache-2.0 | Trino | OPA / CNCF + Trino plugin |
| Apache Ranger | Access control | Central policies, audit | Ranger admin + plugin | Apache-2.0 | Trino ⚠️ VERIFY version, PrestoDB ⚠️ VERIFY | Apache Software Foundation |
| AWS Lake Formation | Access control | Row/column/cell permissions | AWS console / API | Proprietary (AWS service) | Athena, EMR | AWS |
| Alluxio | Cache | Distributed cache in front of object storage | Separate cluster | Apache-2.0 (community) | Trino, PrestoDB | Alluxio Inc. |
| dbt-trino | Transform tool | dbt models on Trino | `pip install dbt-trino` | Apache-2.0 | Trino, Starburst | Starburst / community |
| dbt-athena | Transform tool | dbt models on Athena | `pip install dbt-athena-community` ⚠️ VERIFY package name | Apache-2.0 | Athena | dbt Labs / community |
| trino-python-client | Driver | Python DB-API / SQLAlchemy | `pip install trino` | Apache-2.0 | Trino | Trino project |
| PyAthena | Driver | Python DB-API for Athena | `pip install pyathena` | MIT | Athena | Community |
| AWS SDK for pandas (awswrangler) | Library | Athena to pandas, CTAS helpers | `pip install awswrangler` | Apache-2.0 | Athena | AWS Labs |
| Apache Superset | BI | Dashboards on Trino/PrestoDB/Athena | Docker / pip | Apache-2.0 | All three | Apache Software Foundation |
| Starburst Enterprise / Galaxy | Distribution / SaaS | Commercial Trino with access control, caching, support | License / SaaS | Commercial | Trino-based | Starburst |
| IBM watsonx.data | Platform | Commercial lakehouse with PrestoDB engine | IBM Cloud / software | Commercial | PrestoDB-based | IBM |

---

## M. Workload Profiles (Production-Ready Configurations)

**Read this first.** These profiles are **starting points**, not final answers. Each one lists its assumptions. If your hardware or workload differs, adjust using the rules in [C](#c-configuration-reference) and measure with the metrics in [J](#j-monitoring--observability). Property names are **Trino 484** unless the profile says otherwise. Do not copy them into PrestoDB without checking [C](#c-configuration-reference).

**When none of these profiles fit: OLTP.** OLTP (online transaction processing) means many tiny reads and writes per second, each touching a few rows, with strict transactions. Trino, PrestoDB and Athena are **not** OLTP engines. They have no row-level indexes for point lookups, every query has planning and scheduling overhead (tens to hundreds of milliseconds), and the lake formats are not built for thousands of single-row updates. Keep OLTP in PostgreSQL, MySQL or similar ([PostgreSQL guide](../postgresql/README.md)) and query a copy (CDC into Iceberg) or federate to it read-only.

### M.1 Local development (single node, laptop or small VM)

**Assumptions:** one machine, 8 vCPU, 16 GB RAM, Docker. One user. Small sample data in MinIO or a local file catalog.

```properties
# etc/config.properties
coordinator=true
node-scheduler.include-coordinator=true
http-server.http.port=8080
discovery.uri=http://localhost:8080
query.max-memory=4GB
query.max-memory-per-node=4GB
memory.heap-headroom-per-node=2GB
```

```text
# etc/jvm.config (key lines)
-server
-Xmx10G
-XX:+UseG1GC
-XX:+ExitOnOutOfMemoryError
```

```bash
docker run -d --name trino -p 8080:8080 trinodb/trino:484
```

**What changed vs defaults:** the coordinator also runs tasks (`node-scheduler.include-coordinator=true`); memory limits sized to a 10 GB heap (4 + 2 < 10).
**Trade-offs:** no isolation, no HA. Never use `include-coordinator=true` in a multi-node production cluster: worker load starves the coordinator.

### M.2 Small interactive cluster (team analytics)

**Assumptions:** 1 coordinator + 4 workers, each 16 vCPU / 64 GB RAM, on Kubernetes or VMs. 5–20 analysts. Data in Iceberg on S3 with Glue or HMS. Queries mostly under 1 minute.

```properties
# etc/config.properties (workers; coordinator similar with coordinator=true)
coordinator=false
discovery.uri=http://<coordinator-host>:8080
query.max-memory=100GB
query.max-memory-per-node=16GB
memory.heap-headroom-per-node=10GB     # 16 + 10 < 52 GB heap
query.max-execution-time=30m
query.max-run-time=45m
```

```text
# etc/jvm.config
-Xmx52G        # ~80% of 64 GB RAM
-XX:+UseG1GC
-XX:+ExitOnOutOfMemoryError
```

```properties
# etc/catalog/lake.properties
connector.name=iceberg
iceberg.catalog.type=glue
fs.native-s3.enabled=true
s3.region=<region>
```

**What changed:** heap at ~80% of RAM; per-node memory below heap minus headroom; 30-minute cap so a bad query cannot hold workers for hours.
**Trade-offs:** coordinator is a single point of failure (see [G.2](#g2-the-coordinator-is-a-single-point-of-failure)); no spill, so the largest joins fail instead of slowing down.

### M.3 Medium shared BI cluster (many teams, mixed queries)

**Assumptions:** 1 coordinator (32 vCPU / 128 GB) + 10–20 workers (32 vCPU / 128 GB). 50–200 users across BI tools, notebooks and scheduled reports. Need fair sharing.

```properties
# etc/config.properties (coordinator)
coordinator=true
node-scheduler.include-coordinator=false
query.max-memory=400GB
query.max-memory-per-node=32GB
memory.heap-headroom-per-node=20GB      # 32 + 20 < 100 GB heap
query.max-execution-time=1h
query.max-run-time=90m
```

```properties
# etc/resource-groups.properties
resource-groups.configuration-manager=file
resource-groups.config-file=etc/resource-groups.json
```

```json
{
  "rootGroups": [
    { "name": "bi",     "softMemoryLimit": "50%", "hardConcurrencyLimit": 40, "maxQueued": 200, "schedulingWeight": 5 },
    { "name": "adhoc",  "softMemoryLimit": "30%", "hardConcurrencyLimit": 15, "maxQueued": 50,  "schedulingWeight": 3 },
    { "name": "etl",    "softMemoryLimit": "40%", "hardConcurrencyLimit": 5,  "maxQueued": 20,  "schedulingWeight": 1 }
  ],
  "rootGroupsSchedulingPolicy": "weighted",
  "selectors": [
    { "source": ".*(superset|tableau|looker).*", "group": "bi" },
    { "user": "svc_etl_.*", "group": "etl" },
    { "group": "adhoc" }
  ]
}
```

**What changed:** resource groups split memory and concurrency by workload; BI gets priority via `schedulingWeight`; every user lands in some group (the last selector catches all).
**Trade-offs:** soft memory limits over 100% in total are allowed, so groups can borrow when others are idle, but a busy day means more queueing. Review queue metrics monthly ([K.3](#k3-maintenance-schedule)).

### M.4 Batch ETL with fault-tolerant execution on spot instances (Trino)

**Assumptions:** dedicated ETL cluster, 1 on-demand coordinator + 10–50 **spot** workers. Multi-hour INSERT/CTAS/MERGE jobs into Iceberg. Latency does not matter; finishing does.

```properties
# etc/config.properties
retry-policy=TASK
query.max-memory=2TB                # with TASK retries, the cluster limit matters less
query.max-memory-per-node=40GB
memory.heap-headroom-per-node=20GB
query.max-execution-time=6h
shutdown.grace-period=2m
```

```properties
# etc/exchange-manager.properties (every node)
exchange-manager.name=filesystem
exchange.base-directories=s3://<exchange-bucket>
exchange.s3.region=<region>
```

**What changed:** `retry-policy=TASK` lets a failed task re-run on another worker, so losing a spot node does not fail the query. Intermediate data goes to S3 through the exchange manager.
**Trade-offs:** slower for short queries (writes intermediate data to S3); S3 request and storage costs; set a lifecycle rule on the exchange bucket. Not available in PrestoDB in the same form ([C.5](#c5-fault-tolerant-execution-trino-only)) or in Athena.

### M.5 High-concurrency dashboards (many small, repeated queries)

**Assumptions:** hundreds of dashboard tiles refreshing every few minutes; queries are small and repeat. 1 coordinator (64 GB+) + workers sized for CPU, not memory.

```properties
# etc/config.properties (coordinator)
query.max-memory=50GB
query.max-memory-per-node=8GB          # many small queries, not few big ones
query.max-execution-time=5m
query.max-run-time=10m
```

```properties
# etc/catalog/lake.properties (Hive/Iceberg/Delta catalogs): local file-system cache on workers
fs.cache.enabled=true
fs.cache.directories=/mnt/nvme/trino-cache
```

**What changed:** low per-query memory and short time limits keep any one tile from hurting others; file-system caching cuts repeated S3 reads ([E.2](#e2-trino-filesystem-cache)). Put frequently used aggregates into pre-computed tables or materialized views.
**Trade-offs:** heavy ad-hoc queries fail fast here by design; send them to another cluster or group. Coordinator CPU becomes the limit at very high query rates; add clusters behind Trino Gateway.

### M.6 Athena ad-hoc workgroup (on-demand pricing)

**Assumptions:** analysts using the console or a BI tool; pay $5 per TB scanned ⚠️ VERIFY regional price; you want a hard cost ceiling per query.

```bash
aws athena create-work-group --name analysts \
  --configuration '{
    "ResultConfiguration": {
      "OutputLocation": "s3://<results-bucket>/analysts/",
      "EncryptionConfiguration": {"EncryptionOption": "SSE_S3"}
    },
    "EnforceWorkGroupConfiguration": true,
    "PublishCloudWatchMetricsEnabled": true,
    "BytesScannedCutoffPerQuery": 107374182400,
    "EngineVersion": {"SelectedEngineVersion": "AUTO"}
  }'
```

**What changed:** each query is cancelled after 100 GB scanned (~$0.50); users cannot override the output location or encryption; CloudWatch metrics are on for dashboards and alarms. Add a workgroup-level data-usage alarm (daily/hourly) for a total budget ([H.6](#h6-workload-isolation-and-query-cost-controls)).
**Trade-offs:** legitimate big queries are cancelled; give a separate workgroup with a higher cutoff to a small trusted group. `AUTO` engine upgrades can change behaviour; pin a version for critical workloads.

### M.7 Athena with Capacity Reservations (predictable, heavy use)

**Assumptions:** steady query volume, spend on scanned bytes is high and predictable, and you need guaranteed concurrency. Capacity Reservations bill per DPU-hour ($0.30 ⚠️ VERIFY regional price), minimum 4 DPU in steps of 4, regardless of bytes scanned.

```bash
aws athena create-capacity-reservation --name etl-capacity --target-dpus 24
aws athena put-capacity-assignment-configuration \
  --capacity-reservation-name etl-capacity \
  --capacity-assignments '[{"WorkgroupNames": ["etl", "reporting"]}]'
```

**What changed:** the assigned workgroups run on reserved DPUs; cost is per hour of reservation, not per TB.
**Trade-offs:** you pay for the reservation while it exists, even when idle; cancel or resize outside busy hours. Break-even: compare (TB scanned per hour × $5) with (DPUs × $0.30). Queries above the reserved capacity queue instead of running.

---

## N. Troubleshooting & Anti-Patterns

**How to use this section.** Find your symptom. Run the "Diagnose" steps before changing anything. Some classic database problems (locks, replication, indexes) look different in a query engine; each entry explains what the problem means here.

### N.1 Connection exhaustion (queries rejected or stuck in queue)

- **Symptom:** clients get `QUERY_QUEUE_FULL` (Trino/PrestoDB), or Athena returns `TooManyRequestsException` / queries stay `QUEUED`.
- **Diagnose:**
  ```sql
  SELECT resource_group_id, state, count(*) FROM system.runtime.queries
  WHERE state IN ('QUEUED','RUNNING') GROUP BY 1, 2 ORDER BY 3 DESC;
  ```
  Athena: compare running queries with the **active DML queries** quota in Service Quotas.
- **Root causes:** `maxQueued` too low; one tool (BI scheduler) submitting bursts; no selector for a new user, so everything lands in one group; Athena account quota reached.
- **Fix:** raise `maxQueued` for the busy group; give the bursty tool its own group with a low `hardConcurrencyLimit`; in Athena request a quota increase or use Capacity Reservations.
- **Prevent:** alert on queued queries per group ([J.3](#j3-top-15-metrics-to-watch)); client-side retry with backoff for Athena throttling.

### N.2 High CPU on workers

- **Symptom:** worker CPU near 100%, queries slow, but memory is fine.
- **Diagnose:** sort queries by CPU time in the Web UI (or the query-completed events from [J.4](#j4-event-listeners-and-query-history)), then run `EXPLAIN ANALYZE <query>` to find the operator with the most CPU. Check for large `ScanFilterProject` on text formats or heavy regex/JSON functions.
- **Root causes:** reading CSV/JSON instead of Parquet/ORC; `LIKE '%x%'`, `regexp_*` or `json_extract` on every row; a cross join or exploding join; too many concurrent queries for the core count.
- **Fix:** convert hot tables to Parquet/ORC ([F.1](#f-performance-tuning)); pre-extract JSON fields into columns; lower `hardConcurrencyLimit`; add workers.
- **Prevent:** set `query.max-cpu-time` (Trino) for ad-hoc groups; review top-CPU queries weekly.

### N.3 High memory / out-of-memory failures

- **Symptom:** `EXCEEDED_LOCAL_MEMORY_LIMIT`, `EXCEEDED_GLOBAL_MEMORY_LIMIT`, `CLUSTER_OUT_OF_MEMORY`; or a worker JVM dies with `OutOfMemoryError`. Athena: "Query exhausted resources at this scale factor".
- **Diagnose:** `EXPLAIN ANALYZE` shows peak memory per operator. Look for a hash join whose build side is the **larger** table, `ORDER BY` without `LIMIT` on huge results, `array_agg`/`map_agg` over millions of rows, or `count(DISTINCT)` on many columns.
- **Root causes:** missing statistics, so the optimizer picks the wrong join side or broadcasts a big table; data skew (one key holds most rows); limits set higher than real heap.
- **Fix:** run `ANALYZE` ([F.6](#f-performance-tuning)); put the smaller table on the right side or set `join_distribution_type = 'PARTITIONED'` for that session; use `approx_distinct` instead of `count(DISTINCT)`; enable spill on batch clusters ([C.4](#c4-spill-to-disk)); Trino batch: `retry-policy=TASK`. Athena: reduce data scanned per query (filters, partitions), split into smaller CTAS steps.
- **Prevent:** keep `query.max-memory-per-node + memory.heap-headroom-per-node < heap`; alert on blocked memory pools.

### N.4 Disk saturation (spill, cache, logs)

- **Symptom:** worker local disk full, spill errors, or the node becomes unhealthy.
- **Diagnose:** `df -h` on spill and cache paths; check `max-spill-per-node`; check `var/log/` size.
- **Root causes:** spill and cache share one small disk; no `max-spill-per-node`; logs not rotated; using the OS disk for spill.
- **Fix:** separate NVMe disks for spill and cache; set `fs.cache.max-sizes` / percentage and `max-spill-per-node` to fit; rotate logs.
- **Prevent:** disk-usage alert at 80%; size spill limits at 50–70% of disk.
- **Athena:** not applicable (no disks to manage). The nearest problem is the **results bucket** growing without a lifecycle rule ([H.7](#h7-storage-lifecycle)).

### N.5 Slow queries

- **Symptom:** a query that used to take seconds now takes minutes.
- **Diagnose:**
  1. `EXPLAIN ANALYZE` (Trino/PrestoDB) or the Athena query stats (`DataScannedInBytes`, planning and queue time).
  2. Is time spent **queued**, **planning**, or **running**?
  3. Did input grow (more files, more partitions)?
- **Root causes:** queued: concurrency limits. Planning: thousands of partitions or files, slow metastore. Running: full scans (no partition filter), small files, missing dynamic filtering, skewed joins.
- **Fix:** add partition filters; compact small files ([F.4](#f-performance-tuning)); partition projection for Athena ([F.3](#f-performance-tuning)); `ANALYZE`; rewrite joins.
- **Prevent:** track p95 query time per resource group or workgroup; alert on regressions.

### N.6 Lock contention (commit conflicts on table formats)

Query engines have no row locks for reads. The nearest problem is **concurrent writers** on the same table.

- **Symptom:** Iceberg `CommitFailedException` / "Failed to commit" errors; Delta concurrent-write conflicts; Hive `INSERT OVERWRITE` jobs that overwrite each other.
- **Diagnose:** find concurrent writers on the same table in query history; check the Iceberg snapshot log (`SELECT * FROM "<table>$snapshots" ORDER BY committed_at DESC`).
- **Root causes:** several jobs writing the same partitions at the same time; `optimize` running during heavy writes; a catalog without atomic commit support.
- **Fix:** schedule writers so they do not overlap; partition writes so jobs touch different partitions; retry the commit; run maintenance in a quiet window.
- **Prevent:** one writer per table where possible; orchestrator-level locks (Airflow pools).

### N.7 Replication lag (metadata and catalog freshness)

There is no replication between Trino nodes. The nearest problem is **stale metadata**: new data exists but the engine does not see it.

- **Symptom:** new partitions or files are missing from results; Athena sees data that Trino does not (or the reverse).
- **Diagnose:** `SHOW PARTITIONS` / `SELECT * FROM "<table>$partitions"`; check `hive.metastore-cache-ttl`; check Glue for the partition.
- **Root causes:** metastore cache TTL; partitions written to S3 but never registered; cross-region Glue copy not finished.
- **Fix:** `CALL <catalog>.system.flush_metadata_cache()`; `CALL <catalog>.system.sync_partition_metadata(...)` (Trino) or `MSCK REPAIR TABLE` (Athena, slow on many partitions); use partition projection or Iceberg.
- **Prevent:** short metastore cache TTL on fast-changing catalogs; prefer Iceberg (no partition registration).

### N.8 Cache misses

- **Symptom:** file-system cache hit rate low; Athena result reuse rarely used.
- **Diagnose:** `AlluxioCacheStats` JMX bean (Trino); Athena `ResultReuseInformation.ReusedPreviousResult` in query details ⚠️ VERIFY field name.
- **Root causes:** cache too small; workers replaced often (autoscaling, spot); queries differ in tiny ways (timestamps in SQL text) so Athena reuse does not match; reuse `MaxAgeInMinutes` too short.
- **Fix:** grow cache; keep a stable core of on-demand workers for cache; make dashboard SQL identical across refreshes; raise reuse max age where staleness is acceptable.
- **Prevent:** track hit ratio monthly; do not enable the cache on clusters that scale to zero often.

### N.9 Connection leaks (abandoned queries)

- **Symptom:** many `RUNNING` queries whose clients disappeared; Athena queries left running from closed notebooks.
- **Diagnose:** Trino: queries with old `last_heartbeat` ⚠️ VERIFY column name in `system.runtime.queries`; Athena: `list-query-executions` with `RUNNING` state older than expected.
- **Root causes:** notebook kernels killed mid-query; BI tools not cancelling on tab close; Athena SDK code that starts queries and never stops them.
- **Fix:** Trino abandons queries after `query.client.timeout` (default `5m`) without a client poll; kill with `system.runtime.kill_query`; Athena: `stop-query-execution`.
- **Prevent:** short `query.max-execution-time` on interactive groups; Athena workgroup per-query scan cutoff; client code that cancels on exit.

### N.10 Excessive indexing (too much metadata, too many stats)

There are no B-tree indexes. The nearest problem is **metadata overhead**: too many snapshots, manifests, statistics or Bloom filters.

- **Symptom:** planning time grows over weeks; Iceberg metadata folder has many thousands of files.
- **Diagnose:** `SELECT count(*) FROM "<table>$snapshots"`; `SELECT count(*) FROM "<table>$manifests"`; size of `metadata/` in S3.
- **Root causes:** streaming writes every minute without `expire_snapshots`; never running `optimize_manifests`; Bloom filters or extra stats on columns nobody filters by.
- **Fix:** `ALTER TABLE <t> EXECUTE expire_snapshots(retention_threshold => '7d')`; `ALTER TABLE <t> EXECUTE optimize_manifests`; drop unneeded Bloom filter columns at write time.
- **Prevent:** weekly maintenance job ([K.3](#k3-maintenance-schedule)).

### N.11 Poor partitioning

- **Symptom:** either full scans (too few partitions or wrong key) or slow planning and tiny files (too many partitions).
- **Diagnose:** Athena `DataScannedInBytes` close to table size for filtered queries; Trino `EXPLAIN` shows no partition predicate on the scan; `SELECT count(*) FROM "<table>$partitions"`.
- **Root causes:** partitioning by a high-cardinality column (user_id); partitioning by a column nobody filters on; Hive tables with `year/month/day/hour` creating millions of tiny partitions.
- **Fix:** repartition by date (day or month) plus maybe one low-cardinality column; Iceberg hidden partitioning (`day(ts)`, `bucket(16, id)`); Athena partition projection.
- **Prevent:** rule of thumb: each partition holds at least ~1 GB or a few files of 128 MB–1 GB ([F.2](#f-performance-tuning)).

### N.12 Unnecessary background jobs

- **Symptom:** cluster busy at night with nothing useful; Athena bill from queries nobody reads.
- **Diagnose:** group query history by `user` and `source` over a week; look for the same SQL repeating every few minutes; Athena: group by workgroup and query text hash.
- **Root causes:** dashboards refreshing every minute on closed browser tabs; old scheduled reports; `MSCK REPAIR TABLE` on a schedule; `ANALYZE` on unchanged tables; Glue crawlers running hourly.
- **Fix:** turn off or slow down refreshes; delete orphan schedules; replace `MSCK REPAIR` with partition projection; analyze only changed tables.
- **Prevent:** quarterly review of scheduled jobs; tag queries with `source` and `client_tags` so owners are known.

### N.13 Engine-specific: "Query exhausted resources at this scale factor" (Athena)

- **Symptom:** Athena query fails with this message.
- **Diagnose:** look for large `ORDER BY` without `LIMIT`, `GROUP BY` with many columns, big joins, `array_agg`/window functions over huge partitions.
- **Root causes:** the query needs more memory on one node than Athena gives it; skewed keys.
- **Fix:** add `LIMIT` to `ORDER BY`; join larger table first (on the left); filter earlier; split into CTAS steps; use approximate functions; Capacity Reservations do not raise per-query memory ⚠️ VERIFY.
- **Prevent:** test heavy queries on a sample; keep Glue statistics up to date.

### N.14 Engine-specific: S3 throttling ("Slow Down") and small files

- **Symptom:** `HIVE_CANNOT_OPEN_SPLIT` or S3 `503 Slow Down` errors; very slow scans of many small files.
- **Diagnose:** count files per partition (`SELECT count(*) FROM "<table>$files"` for Iceberg, `aws s3 ls --recursive | wc -l` for Hive).
- **Root causes:** thousands of small files under one S3 prefix; streaming writers producing tiny files; too much parallelism hitting one prefix.
- **Fix:** compact (`optimize` for Iceberg; CTAS rewrite for Hive); spread data over more prefixes (partitioning).
- **Prevent:** writer settings for target file size ([F.4](#f-performance-tuning)); scheduled compaction.

### N.15 Engine-specific: HIVE_PARTITION_SCHEMA_MISMATCH (Athena / Hive tables)

- **Symptom:** Athena error `HIVE_PARTITION_SCHEMA_MISMATCH` after a column change.
- **Diagnose:** compare the table schema in Glue with each partition's schema (partitions keep their own copy of the column list in Glue).
- **Root causes:** a crawler or ETL changed the table schema but old partitions kept the old types; column types changed (int → string) in new files only.
- **Fix:** update partition schemas to match (re-create partitions, or re-run the crawler with "update all new and existing partitions with metadata from the table" ⚠️ VERIFY option name); for Parquet, read by name; move to Iceberg for safe schema evolution.
- **Prevent:** do not change column types in place; add new columns at the end; use Iceberg.

### N.16 Engine-specific: coordinator overload

- **Symptom:** UI slow, queries slow to start, coordinator CPU or heap high while workers are idle.
- **Diagnose:** coordinator JVM GC and heap metrics ([J.3](#j3-top-15-metrics-to-watch)); number of queries per second; planning time per query.
- **Root causes:** very high query rate (dashboards); huge plans (thousands of partitions or `IN` lists); `node-scheduler.include-coordinator=true` in production; too many queries kept in history (`query.max-history`).
- **Fix:** turn off include-coordinator; give the coordinator a bigger machine; split dashboards to another cluster behind Trino Gateway; reduce partitions scanned.
- **Prevent:** dedicated coordinator; alert on coordinator heap and planning time.

### N.17 Anti-patterns

- **Querying CSV or JSON for repeated analytics.** Convert once to Parquet/ORC/Iceberg. Text formats cost 5–10× more scan and CPU.
- **`SELECT *` on wide tables.** Columnar formats only read columns you name. In Athena you pay for every column read.
- **No partition filter on big tables.** One missing `WHERE dt = ...` can scan years of data.
- **Using Trino/Athena as an OLTP database.** Point lookups and single-row updates are slow and expensive. Use PostgreSQL/MySQL.
- **One giant shared cluster with no resource groups.** One bad query blocks everyone. Use groups and time limits.
- **`node-scheduler.include-coordinator=true` in production.** Workers' load starves the coordinator.
- **Copying Trino properties into PrestoDB (or the other way round).** Names and defaults differ; unknown properties stop startup.
- **Rolling upgrades of mixed versions.** Trino needs the same version on every node. Use blue/green.
- **`MSCK REPAIR TABLE` on a schedule for tables with many partitions.** Use partition projection or Iceberg instead.
- **Streaming tiny files into Hive tables without compaction.** Planning and S3 costs grow every day.
- **Never running `expire_snapshots`.** Metadata and storage grow forever.
- **Athena workgroups without `BytesScannedCutoffPerQuery`.** One mistake can cost hundreds of dollars.
- **Plain-text secrets in catalog files.** Use `${ENV:<name>}` and a secret manager.
- **Running ETL and dashboards on the same cluster at the same time.** ETL spikes break dashboard latency; separate clusters or groups.

---

## O. Quick Reference & Checklists

### O.1 Admin commands (daily use; the [command file](../trino-presto-athena.md) has the full SQL list)

| Task | Trino / PrestoDB | Athena |
|---|---|---|
| Running queries | `SELECT query_id, state, user, query FROM system.runtime.queries WHERE state = 'RUNNING'` | `aws athena list-query-executions --work-group <wg>` |
| Kill a query | `CALL system.runtime.kill_query(query_id => '<id>', message => '<why>')` | `aws athena stop-query-execution --query-execution-id <id>` |
| Cluster nodes | `SELECT * FROM system.runtime.nodes` | — |
| Session settings | `SHOW SESSION` / `SET SESSION <name> = <value>` | — (workgroup settings instead) |
| Plan with real stats | `EXPLAIN ANALYZE <query>` | `EXPLAIN ANALYZE <query>` |
| Refresh metadata | `CALL <catalog>.system.flush_metadata_cache()` (Trino) | `MSCK REPAIR TABLE <t>` (or projection) |
| Drain a worker | `curl -X PUT -d '"SHUTTING_DOWN"' .../v1/info/state` | — |
| Compact Iceberg | `ALTER TABLE <t> EXECUTE optimize` | `OPTIMIZE <t> REWRITE DATA USING BIN_PACK` |
| Expire snapshots | `ALTER TABLE <t> EXECUTE expire_snapshots(retention_threshold => '7d')` | `VACUUM <t>` |

### O.2 Top 20 parameters (Trino 484 unless noted)

| # | Parameter | Scope | One-line rule |
|---|---|---|---|
| 1 | `-Xmx` (jvm.config) | restart | ~70–85% of node RAM |
| 2 | `query.max-memory-per-node` | restart | + headroom < heap |
| 3 | `memory.heap-headroom-per-node` | restart | Default 30% of heap |
| 4 | `query.max-memory` | restart | Largest single query, cluster-wide |
| 5 | `query.max-execution-time` | session-level | 30m–2h on shared clusters |
| 6 | `query.max-run-time` | session-level | Slightly above execution time |
| 7 | `query.client.timeout` | restart | Default 5m; kills abandoned queries |
| 8 | `query.max-cpu-time` | session-level | Cap for ad-hoc groups |
| 9 | `retry-policy` | session-level ⚠️ VERIFY | `TASK` on batch clusters only |
| 10 | `exchange.base-directories` | restart | Object-store path for FTE |
| 11 | `spill-enabled` / `experimental.spill-enabled` (PrestoDB) | session-level | On for batch, with NVMe |
| 12 | `task.concurrency` | session-level | Default; power of 2 |
| 13 | `node-scheduler.include-coordinator` | restart | `false` in production |
| 14 | `join-distribution-type` | session-level | `AUTOMATIC` with stats |
| 15 | `enable-dynamic-filtering` | session-level | Keep `true` |
| 16 | `hive.metastore-cache-ttl` | catalog reload | Short for fast-changing data |
| 17 | `fs.cache.enabled` | catalog reload | On for repeated reads, stable workers |
| 18 | `shutdown.grace-period` | restart | 2m default; > longest task |
| 19 | `BytesScannedCutoffPerQuery` (Athena) | managed-service only | Always set |
| 20 | `EnforceWorkGroupConfiguration` (Athena) | managed-service only | `true` |

### O.3 Performance checklist

- [ ] Hot tables in Parquet/ORC or Iceberg, not CSV/JSON.
- [ ] Partitioned by a column most queries filter on; partitions ≥ ~1 GB.
- [ ] Files 128 MB–1 GB; compaction scheduled.
- [ ] Statistics current (`ANALYZE` or Glue column stats).
- [ ] Dynamic filtering on; `EXPLAIN` shows partition and dynamic filters.
- [ ] Athena: partition projection on tables with many partitions.

### O.4 Production readiness checklist

- [ ] Dedicated coordinator; `include-coordinator=false`.
- [ ] Memory rule holds on every node (per-node + headroom < heap).
- [ ] Resource groups with a catch-all selector and time limits.
- [ ] Graceful shutdown tested; autoscaler drains workers before removal.
- [ ] Blue/green upgrade path (Trino Gateway or DNS) documented and tested.
- [ ] Configs in Git; clusters built from IaC (Helm/Terraform).
- [ ] Athena: engine version pinned for critical workgroups, or `AUTO` tested.

### O.5 Security checklist

- [ ] TLS on client traffic; authentication on (OAuth 2.0, LDAP or Kerberos).
- [ ] `internal-communication.shared-secret` set on all nodes.
- [ ] Access control: file rules, OPA or Ranger (Trino); Lake Formation (Athena).
- [ ] No plain-text secrets in catalog files (`${ENV:<name>}`).
- [ ] Storage access by IAM role, least privilege per catalog.
- [ ] Athena results encrypted (SSE_S3/SSE_KMS) and enforced by workgroup.
- [ ] Query events logged (event listener / CloudTrail) and kept per policy.

### O.6 Monitoring checklist

- [ ] OpenMetrics `/metrics` or JMX exporter scraped into Prometheus.
- [ ] Alerts: queued queries, failed queries, worker count, heap, GC, disk.
- [ ] Event listener sends completed-query events to a store for history.
- [ ] Athena: `PublishCloudWatchMetricsEnabled=true`; alarms on scanned bytes.
- [ ] Dashboards per resource group / workgroup.

### O.7 Cost checklist

- [ ] Athena `BytesScannedCutoffPerQuery` on every workgroup.
- [ ] Workgroup data-usage alarms for daily totals.
- [ ] Capacity Reservations compared with on-demand monthly.
- [ ] Spot workers for batch with FTE; on-demand coordinator.
- [ ] Scale-to-zero or scheduled shutdown for idle dev clusters.
- [ ] S3 lifecycle on results, exchange and spill buckets.
- [ ] [H.9 Waste Hunt](#h9-waste-hunt-checklist) run monthly.

---

## Sources

**Trino (official)**
- Trino documentation (484): https://trino.io/docs/current/ — properties: resource management, query management, spilling, task, exchange, optimizer, node scheduler, writer scaling
- Fault-tolerant execution: https://trino.io/docs/current/admin/fault-tolerant-execution.html
- Resource groups: https://trino.io/docs/current/admin/resource-groups.html
- Graceful shutdown: https://trino.io/docs/current/admin/graceful-shutdown.html
- Hive, Iceberg, metastores, file system cache: https://trino.io/docs/current/connector/hive.html, https://trino.io/docs/current/connector/iceberg.html, https://trino.io/docs/current/object-storage/file-system-cache.html
- Security and access control: https://trino.io/docs/current/security.html
- Monitoring (OpenMetrics, JMX, event listeners): https://trino.io/docs/current/admin/openmetrics.html, https://trino.io/docs/current/admin/event-listeners-http.html
- Release notes: https://trino.io/docs/current/release.html
- Trino Gateway: https://trinodb.github.io/trino-gateway/ — Helm charts: https://trinodb.github.io/charts

**PrestoDB (official)**
- Properties reference: https://prestodb.github.io/docs/current/admin/properties.html
- Resource groups: https://prestodb.github.io/docs/current/admin/resource-groups.html
- Hive connector and security: https://prestodb.io/docs/current/connector/hive.html, https://prestodb.io/docs/current/security.html
- Releases: https://github.com/prestodb/presto/releases

**Amazon Athena (official)**
- User guide: https://docs.aws.amazon.com/athena/latest/ug/what-is.html
- Workgroups and cost controls: https://docs.aws.amazon.com/athena/latest/ug/workgroups-manage-queries-control-costs.html
- Service quotas: https://docs.aws.amazon.com/athena/latest/ug/service-limits.html
- Partition projection: https://docs.aws.amazon.com/athena/latest/ug/partition-projection.html
- Query result reuse: https://docs.aws.amazon.com/athena/latest/ug/reusing-query-results.html
- Capacity Reservations: https://docs.aws.amazon.com/athena/latest/ug/capacity-management.html
- Monitoring with CloudWatch: https://docs.aws.amazon.com/athena/latest/ug/query-metrics-viewing.html
- Pricing: https://aws.amazon.com/athena/pricing/
- Terraform workgroup resource: https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/athena_workgroup

**Table formats and ecosystem**
- Apache Iceberg maintenance: https://iceberg.apache.org/docs/latest/maintenance/
- Open Policy Agent: https://www.openpolicyagent.org/docs/latest/
- Apache Ranger: https://ranger.apache.org/

Last verified: 2026-12-17 (Trino 484, PrestoDB 0.300, Athena engine version 3). Items marked ⚠️ VERIFY were not confirmed in official docs at that date.

**Related guides in this handbook:** [Hive](../hive/README.md) · [PostgreSQL](../postgresql/README.md) · [DuckDB](../duckdb/README.md) · [Trino / Presto / Athena commands](../trino-presto-athena.md)

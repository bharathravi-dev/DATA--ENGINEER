# SQL Server / Azure SQL — Architecture, Configuration & Efficiency Guide

> Commands reference: [../sqlserver.md](../sqlserver.md)
> Versions covered: SQL Server 2019 (15.x), SQL Server 2022 (16.x) and SQL Server 2025 (17.x, generally available 2025-11-18) · Editions / services: Enterprise, Standard, Express, Developer (2019/2022), Enterprise Developer and Standard Developer (2025), Web (2019/2022 only; discontinued in 2025), Azure SQL Database (DTU and vCore: General Purpose, Business Critical, Hyperscale; provisioned and serverless; elastic pools), Azure SQL Managed Instance (General Purpose, Next-gen General Purpose, Business Critical), SQL Server on Azure VMs, Amazon RDS for SQL Server (and RDS Custom)
> Last verified: 2026-12-17 (configuration defaults, MAXDOP/CTFP/worker formulas, tempdb, Query Store, optimized locking, ZSTD backup compression, 2025 editions, Azure serverless/Hyperscale/failover groups, database watcher retirement, and RDS Multi-AZ/read replicas/BYOM/Database Insights checked against Microsoft Learn and AWS docs on this date; lifecycle dates, Linux install, container settings and Arc status checked 2026-12-12)

**How to read this guide.** The command file ([../sqlserver.md](../sqlserver.md)) shows *how to use* T-SQL: tools, data types, syntax, procedures, basic admin and CDC. This guide shows *how to run SQL Server well*: how the engine is built, what to configure, at which scope a setting lives, and how to get the most work out of the least hardware and the fewest licensed cores. Defaults were checked against the Microsoft Learn pages for SQL Server 2025 (17.x), which also document 2019 and 2022 behaviour, and against the Azure SQL and Amazon RDS documentation. The live server is always the final source of truth:

```sql
-- Instance-level options: configured value vs running value, and whether a restart is needed
SELECT name, value, value_in_use, minimum, maximum, is_dynamic, is_advanced, description
FROM sys.configurations
WHERE name = N'<option name>';

-- Database-level options (per database)
SELECT name, value, value_for_secondary, is_value_default
FROM sys.database_scoped_configurations;
```

**Where settings live (read this first).** SQL Server has no single config file. Settings are spread across six layers, and each has its own change scope:

| Layer | How you change it | Change scope (this guide's wording) |
|---|---|---|
| Instance options | `sp_configure` + `RECONFIGURE` | `dynamic (RECONFIGURE)` when `is_dynamic = 1`; `restart` when `is_dynamic = 0`. Options marked **advanced** need `show advanced options = 1` first |
| Instance options outside `sp_configure` | `ALTER SERVER CONFIGURATION` (process affinity, buffer pool extension, hybrid buffer pool, memory-optimized tempdb metadata, failover-cluster properties) | Varies per option; several need a restart (stated per row) |
| Database options | `ALTER DATABASE ... SET ...` (recovery model, RCSI, Query Store, ADR, optimized locking, auto stats, compatibility level) | `dynamic` per database; some need exclusive access (`WITH ROLLBACK IMMEDIATE`) |
| Database-scoped configuration | `ALTER DATABASE SCOPED CONFIGURATION SET ...` (MAXDOP, parameter sniffing, IQP switches) | `dynamic` per database; can differ on AG secondaries (`FOR SECONDARY`) |
| Startup parameters and trace flags | SQL Server Configuration Manager (Windows), `mssql-conf` (Linux), `DBCC TRACEON` | `restart` for startup parameters; `DBCC TRACEON (n, -1)` is `dynamic` but lost at restart |
| Managed-service settings | Azure portal / `az sql ...` CLI / ARM / Bicep; AWS parameter groups and option groups | `managed-service only`; some are `not configurable (managed)` |

**Version note.** SQL Server 2025 (17.x) went GA on 2025-11-18 and, at the time of writing, has had roughly a year of cumulative updates (Amazon RDS lists 17.0.5035.5 / CU10, 2026-10-22). It is a reasonable target for new production builds, especially on Standard edition, which gained a higher core and memory limit and Resource Governor. SQL Server 2019 is in extended support: mainstream support ended 2025-02-28 and extended support ends 2030-01-08. SQL Server 2022 mainstream support ends 2028-01-11 and extended support 2033-01-11. SQL Server 2025 mainstream support ends 2031-01-07 and extended support 2036-01-07 (all dates from the Microsoft Lifecycle pages).

---

## ⚡ Efficiency at a Glance

| Lever | What it saves | Type | Where configured | Section |
|---|---|---|---|---|
| Set `max server memory (MB)` (never leave the default `2147483647`) | Stops the buffer pool starving the OS, thread stacks and other processes; avoids paging and OOM | Native | `sp_configure` (dynamic) | [C](#c-configuration-reference) |
| MAXDOP per NUMA guidance + raise `cost threshold for parallelism` from `5` | CPU wasted on parallel plans for small queries; `CXPACKET`/`CXCONSUMER` waits; worker-thread exhaustion | Native | `sp_configure`, database-scoped `MAXDOP` | [C](#c-configuration-reference), [F](#f-performance-tuning) |
| Client-side connection pooling (ADO.NET/SqlClient, HikariCP for JDBC) | Login cost (TLS + auth) per request; worker threads; memory per connection | Native (driver) / External tool (OSS) | Connection string / pool config | [D](#d-connection-management--pooling) |
| Query Store + fix the top 10 queries | CPU, reads and memory grants: a few queries usually use most of the server | Native (on by default for new DBs since 2022; always on in Azure SQL DB) | `ALTER DATABASE ... SET QUERY_STORE` | [J](#j-monitoring--observability), [F](#f-performance-tuning) |
| Intelligent Query Processing via compatibility level 160/170 (memory grant feedback, DOP feedback, PSP, OPPO) | Spills, over-sized memory grants, excess parallelism, bad parameter-sensitive plans, without code changes | Native (several parts Enterprise-only on the box product) | `ALTER DATABASE ... SET COMPATIBILITY_LEVEL`, database-scoped config | [F](#f-performance-tuning) |
| RCSI + optimized locking (2025, Azure SQL) | Blocking, lock memory, lock escalation; fewer timeouts and retries | Native (optimized locking: Enterprise/Standard 2025; always on in Azure SQL DB) | `ALTER DATABASE ... SET READ_COMMITTED_SNAPSHOT / OPTIMIZED_LOCKING` | [F](#f-performance-tuning) |
| Data compression (ROW/PAGE) and columnstore | Disk, backup size, buffer-pool space and I/O (often 2–10× for analytics data) | Native (all editions since 2016 SP1) | DDL | [F](#f-performance-tuning), [H](#h-resource-utilization--cost-optimization) |
| Backup compression (ZSTD in 2025) + `backup checksum default` | Backup storage, backup window, network to backup target | Native (Enterprise/Standard) | `sp_configure` / `BACKUP ... WITH COMPRESSION` | [K](#k-maintenance--administration) |
| Resource Governor (incl. tempdb space governance in 2025) | Noisy-neighbour CPU, memory grants, I/O and tempdb space from reports/ETL | Native (paid edition: Enterprise ≤2022; Enterprise + Standard in 2025) | `CREATE RESOURCE POOL / WORKLOAD GROUP` | [H](#h-resource-utilization--cost-optimization) |
| Azure SQL Database **serverless** with auto-pause | Compute cost of intermittently used databases (paused = storage only) | Managed-service only | `az sql db update --compute-model Serverless --auto-pause-delay` | [H](#h-resource-utilization--cost-optimization) |
| Azure SQL Database **elastic pools** | Pays for the *peak of the sum* instead of the *sum of the peaks* of many small databases | Managed-service only | `az sql elastic-pool create` | [H](#h-resource-utilization--cost-optimization) |
| Managed Instance **stop/start** schedule (General Purpose) | Compute and licence cost outside office hours | Managed-service only | Portal / `az sql mi start-stop-schedule` | [H](#h-resource-utilization--cost-optimization) |
| Licence levers: Developer editions for non-prod, Standard 2025 instead of Enterprise where features allow, Azure Hybrid Benefit, constrained-vCPU VMs, RDS Optimize CPU | Licence cost per core, usually the largest line item | Native (licensing) / Managed-service only | Edition choice, Azure/AWS settings | [H](#h-resource-utilization--cost-optimization) |
| Readable secondaries (AG, Business Critical read scale-out, Hyperscale replicas) | Moves reporting off the primary so the primary can be smaller | Native (paid edition) / Managed-service only | AG routing, `ApplicationIntent=ReadOnly` | [G](#g-scalability--high-availability) |
| Drop unused and duplicate indexes | Disk, log volume, write latency, buffer pool space, maintenance time | Native | `sys.dm_db_index_usage_stats` | [H](#h-resource-utilization--cost-optimization) |
| Stop blind nightly index REBUILD; maintain by need, update statistics instead | Log volume, AG/backup size, CPU and maintenance window | Native / External tool (OSS: Ola Hallengren) | SQL Agent jobs | [K](#k-maintenance--administration) |
| tempdb: equal-size files (≤ 8 to start), pre-sized, IFI; memory-optimized tempdb metadata where contention exists | Allocation and metadata latch contention; autogrow stalls | Native | Setup / `ALTER DATABASE tempdb` / `ALTER SERVER CONFIGURATION` | [C](#c-configuration-reference) |
| Accelerated Database Recovery (ADR) | Long rollbacks/recovery, log that cannot truncate because of long transactions | Native (2019+; always on in Azure SQL) | `ALTER DATABASE ... SET ACCELERATED_DATABASE_RECOVERY = ON` | [C](#c-configuration-reference), [G](#g-scalability--high-availability) |
| Azure SQL **Redirect** connection policy | Gateway hop latency and gateway throughput limits | Managed-service only | `az sql server conn-policy update` | [D](#d-connection-management--pooling) |
| Hyperscale: pay for allocated storage only, choose 0–4 HA replicas | Storage paid for but unused; replicas you don't need | Managed-service only | Service objective, `--ha-replicas` | [H](#h-resource-utilization--cost-optimization) |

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

SQL Server is a single multi-threaded process (`sqlservr.exe` on Windows, `sqlservr` on Linux) per **instance**. One instance hosts many **databases**; each database has its own data files and its own transaction log. Clients talk to it over **TDS** (Tabular Data Stream, the SQL Server wire protocol) on TCP port 1433 by default.

Inside the process, three layers matter for tuning:

- **Protocol layer**: accepts TDS connections (TCP, named pipes, shared memory), handles TLS and login.
- **Relational engine** (query processor): parses, binds, optimizes and executes queries; owns the plan cache.
- **Storage engine**: buffer manager, access methods (B+tree, heap, columnstore, memory-optimized), lock manager, transaction and log manager.

Underneath all of them sits **SQLOS**, SQL Server's own user-mode scheduling and memory layer. It is why SQL Server behaves the same on Windows and Linux, and why most CPU and memory tuning is done inside SQL Server rather than in the OS.

```mermaid
flowchart TB
    C["Clients (SqlClient, JDBC, ODBC, pyodbc, Go, Node)"] -->|"TDS over TCP 1433 (TLS)"| P["Protocol layer: TDS endpoints, login, TLS"]
    P --> R["Relational engine"]
    subgraph R["Relational engine"]
        PA["Parser"] --> AL["Algebrizer (binding)"] --> OPT["Cost-based optimizer"]
        OPT --> PC[("Plan cache")]
        PC --> EX["Executor (row mode / batch mode)"]
    end
    EX --> S
    subgraph S["Storage engine"]
        AM["Access methods: B+tree, heap, columnstore, In-Memory OLTP"]
        BM["Buffer manager"]
        LM["Lock manager / optimized locking"]
        TL["Transaction and log manager"]
    end
    BM <--> BP[("Buffer pool (8 KB pages)")]
    TL --> LOGB[("Log buffer")]
    LOGB -->|"commit = log flush (write-ahead)"| LDF[("Transaction log .ldf")]
    BP -->|"checkpoint / lazy writer"| MDF[("Data files .mdf / .ndf")]
    S --> TDB[("tempdb (instance-wide)")]
    LDF -->|"log blocks"| AG["Always On AG secondary replicas"]
    subgraph OS["SQLOS: schedulers, workers, memory clerks, async I/O"]
    end
    R -.-> OS
    S -.-> OS
```

### A.2 Thread model: schedulers, workers, tasks

SQL Server does **not** use a process or thread per connection.

- A **scheduler** is created per logical CPU visible to SQL Server (`sys.dm_os_schedulers`). Scheduling is cooperative: a worker runs until it yields (on a wait or after its time quantum).
- A **worker** (thread) is taken from a shared pool sized by `max worker threads` (default `0` = auto). For 64-bit with more than 4 logical CPUs, the automatic value is `512 + ((logical CPUs − 4) × 16)` up to 64 CPUs, and `512 + ((logical CPUs − 4) × 32)` above 64; with 4 or fewer CPUs it is 512.
- A **session** (connection) only holds a worker while it has an active **request**. A parallel query uses several **tasks**, each needing its own worker.

What this means for efficiency:

- Idle connections are cheap compared with PostgreSQL-style process-per-connection: a session costs memory (tens of KB plus the network packet buffers), not a thread.
- **Worker threads are the real concurrency limit.** Blocking chains plus high MAXDOP can exhaust them (`THREADPOOL` waits). Each thread stack (about 2 MB on 64-bit) is allocated *outside* `max server memory`.
- The **Dedicated Admin Connection (DAC)** has a reserved scheduler so you can still log in when workers are exhausted (`sqlcmd -A`).

### A.3 Storage engine and on-disk format

| Concept | What it is |
|---|---|
| Page | 8 KB, the unit of I/O and caching. Rows (except LOB/row-overflow) must fit in a page (8,060 bytes in-row) |
| Extent | 8 contiguous pages (64 KB). Allocation since 2016 uses uniform extents by default |
| Data files | `.mdf` (primary) and `.ndf` (secondary), grouped in **filegroups** |
| Transaction log | `.ldf`, one logical log per database, internally divided into **virtual log files (VLFs)**; written sequentially |
| Heap vs clustered index | A table is either a heap (unordered pages) or a clustered B+tree ordered by the clustering key |
| Columnstore | Column segments of up to ~1,048,576 rows per rowgroup, compressed; a delta store (rowstore) takes trickle inserts |
| In-Memory OLTP | Memory-optimized tables live in memory; durability via checkpoint file pairs in a memory-optimized filegroup |
| Persistent version store (PVS) | With ADR, row versions live in the user database instead of tempdb |

### A.4 Write path (write-ahead logging)

1. A DML statement reads the target pages into the buffer pool (if not already there) and takes locks (or, with optimized locking, a transaction-ID lock).
2. It changes the pages in memory ("dirty pages") and writes log records to the **log buffer**.
3. On `COMMIT`, the log buffer is **hardened** to the `.ldf` (write-ahead logging). The commit returns only after the log write completes (`WRITELOG` wait). With **delayed durability** the commit returns before the flush (risk of data loss, see [C.7](#c7-transactions-locking-and-recovery)).
4. Dirty data pages are written later by **checkpoint** (indirect checkpoint, driven by `TARGET_RECOVERY_TIME`, default 60 seconds for databases created on 2016+) and by the **lazy writer** when memory is needed.
5. In an AG, log blocks are also sent to secondary replicas; synchronous-commit replicas must harden the log before the primary acknowledges the commit.

Write-path tuning therefore targets **log latency** first (fast, dedicated log storage; no small autogrowth increments; sensible transaction sizes), then checkpoint I/O.

### A.5 Read path and query lifecycle

1. **Parse** → syntax tree.
2. **Bind / algebrize** → resolve names and types.
3. **Plan cache lookup** by the batch/statement hash. A hit skips optimization.
4. **Optimize** (cost-based): trivial plan, then search phases. Cardinality estimates come from **statistics** (histograms of up to 200 steps). The CE model version follows the database compatibility level.
5. **Execute**: row mode (one row at a time per operator) or **batch mode** (around 900 rows per batch, vectorized; default for columnstore, and on rowstore at compatibility level 150+ in Enterprise edition). Memory-hungry operators (sort, hash) get a **memory grant** before they start.
6. Pages come from the buffer pool; misses are read from disk, often with **read-ahead**.

### A.6 Memory areas

| Area | What it holds | Bounded by |
|---|---|---|
| Buffer pool | Data and index pages | `max server memory (MB)` (plus edition buffer-pool cap) |
| Plan cache | Compiled plans for batches, procs, prepared statements | Inside `max server memory`; internal pressure limits |
| Query workspace memory | Memory grants for sorts/hashes | Inside `max server memory`; per-query cap via Resource Governor (`REQUEST_MAX_MEMORY_GRANT_PERCENT`, default 25%) |
| Lock memory | Lock structures | Inside `max server memory`; optimized locking reduces it |
| Columnstore object pool | Decompressed column segments | Inside `max server memory`; edition cap (Standard 32 GB) |
| In-Memory OLTP (XTP) | Memory-optimized tables and indexes | Inside `max server memory`; edition cap per database |
| Thread stacks, CLR, linked-server providers, `sp_OA` objects, backup buffers | Non-buffer-pool allocations | **Outside** `max server memory` |

### A.7 I/O model

- Asynchronous, scatter/gather I/O through SQLOS.
- **Read-ahead** for scans (the advanced, larger read-ahead is Enterprise-only).
- **Instant File Initialization (IFI)**: data-file growth skips zeroing when the service account has *Perform volume maintenance tasks*. From 2022, log growth up to 64 MB also benefits.
- tempdb files are opened without write-through since 2019 because tempdb is recreated at startup.

### A.8 Index structures

| Structure | Notes |
|---|---|
| Clustered B+tree | One per table; the table *is* the index. Key choice drives fragmentation and lookup cost |
| Nonclustered B+tree | Up to 999 per table; supports `INCLUDE` columns and filters (`WHERE`) |
| Columnstore (clustered / nonclustered) | Analytics; batch mode; ordered columnstore (2022 clustered; 2025 adds ordered nonclustered) |
| Memory-optimized hash / nonclustered (range) | Only on memory-optimized tables |
| Full-text, spatial, XML | Specialized |
| JSON index | 2025, on the native `json` type |
| Vector index (DiskANN) | 2025, preview (needs `PREVIEW_FEATURES`) |

### A.9 Transactions, isolation and consistency

- Default isolation: **READ COMMITTED** with locking on the box product and Managed Instance. **Azure SQL Database enables RCSI (read committed snapshot) by default**.
- Others: READ UNCOMMITTED (`NOLOCK`), REPEATABLE READ, SERIALIZABLE, SNAPSHOT (needs `ALLOW_SNAPSHOT_ISOLATION ON`).
- Row versions for RCSI/SNAPSHOT live in tempdb's version store, or in the database's PVS when ADR is on.
- **Accelerated Database Recovery (ADR)** (2019+): near-instant rollback and recovery, aggressive log truncation. Always on in Azure SQL Database and Managed Instance.
- **Optimized locking** (2025, Azure SQL): transaction-ID (TID) locking plus lock-after-qualification (LAQ, needs RCSI). Requires ADR. Disabled by default on SQL Server 2025; always on in Azure SQL Database.

### A.10 Replication and distribution model

| Mechanism | What it is | Typical use |
|---|---|---|
| Always On availability groups (AG) | Log-block shipping of a set of databases to up to 8 secondaries (Enterprise; 5 synchronous) | HA, DR, read scale-out |
| Basic AG | Two replicas, one database, no readable secondary (Standard) | HA on Standard |
| Contained AG (2022+) | AG that carries its own logins, jobs and users | Easier failover of instance-level objects |
| Distributed AG | AG of AGs (across clusters/regions) | DR, migrations |
| Failover cluster instance (FCI) | One instance on shared storage, failover between nodes | HA at instance level |
| Log shipping | Scheduled log backups restored on a standby | Cheap DR |
| Transactional / merge / snapshot / peer-to-peer replication | Logical, per-article | Reporting copies, partial data distribution |
| Database mirroring | **Deprecated** | Replace with AGs |
| Managed Instance link | AG-based link from SQL Server to Azure SQL MI | Hybrid DR, migration |
| Fabric mirroring | Change feed into Microsoft Fabric (2025 supports SQL Server on-premises) | Analytics offload |

There is **no native sharding**. Scale-out writes need application-level sharding (for example the Elastic Database client library on Azure SQL Database) or a move to a different architecture.

### A.11 Deployment models

| Model | You manage | Microsoft/AWS manage | Notes |
|---|---|---|---|
| SQL Server on Windows/Linux (bare metal or VM) | Everything | — | Full control; you buy licences |
| Containers / Kubernetes | Everything incl. storage and HA | — | Linux images on Microsoft Container Registry |
| SQL Server on Azure VMs | OS, SQL, HA | Hardware; optional SQL IaaS Agent extension (patching, backup, storage config, licence switching) | Pay-as-you-go or Azure Hybrid Benefit licences |
| Azure SQL Managed Instance | Databases, logins, most instance settings | OS, patching, HA, backups | Near-100% box compatibility (Agent, cross-DB queries, CLR, Service Broker) |
| Azure SQL Database | Databases | Everything else | Database-scoped PaaS; serverless and elastic pools |
| Amazon RDS for SQL Server | Databases, parameter/option groups | OS, patching, backups, Multi-AZ | No `sysadmin`; restricted procedures |
| Amazon RDS Custom for SQL Server | OS-level customization within limits | Automation | For apps needing OS/sysadmin access |
| SQL Server enabled by Azure Arc | Your server | Azure inventory, pay-as-you-go billing, Entra ID, Defender | Management overlay, not a different engine |

### A.12 Editions and limits (2019, 2022, 2025)

**Scale limits per instance** (Database Engine). Source: Microsoft Learn "Editions and supported features" pages for 2019, 2022 and 2025.

| Limit | Enterprise | Standard 2019/2022 | Standard 2025 | Web 2019/2022 | Express 2019/2022 | Express 2025 | Developer |
|---|---|---|---|---|---|---|---|
| Max compute | OS maximum (core-based licensing) | Lesser of 4 sockets or 24 cores | Lesser of 4 sockets or **32 cores** | Lesser of 4 sockets or 16 cores | Lesser of 1 socket or 4 cores | Lesser of 1 socket or 4 cores | Same as the edition it mirrors |
| Max buffer pool memory | OS maximum | 128 GB | **256 GB** | 64 GB | 1,410 MB | 1,410 MB | Same as mirrored edition |
| Columnstore segment cache | Unlimited | 32 GB | 32 GB | 16 GB | 352 MB | 352 MB | Same as mirrored edition |
| Memory-optimized data per database | Unlimited | 32 GB | 32 GB | 16 GB | 352 MB | 352 MB | Same as mirrored edition |
| Max database size | 524 PB | 524 PB | 524 PB | 524 PB | 10 GB | **50 GB** | 524 PB |
| Production use | Yes | Yes | Yes | Only for public web hosting (SPLA) | Yes (free) | Yes (free) | **No** (dev/test only) |

Notes:

- Standard's memory caps apply to the **buffer pool**; columnstore and In-Memory OLTP memory are counted separately, so total process memory can exceed the buffer-pool cap.
- Enterprise with Server + CAL licensing is limited to 20 cores per instance (not available for new agreements).
- **2025 edition changes:** Web edition is discontinued; Express with Advanced Services is folded into Express; Developer is split into **Enterprise Developer** (all Enterprise features) and **Standard Developer** (exactly Standard features, so you can test Standard limits before production). Both are free for non-production use.

**Edition-gated features that matter for efficiency** (`E` = Enterprise, `S` = Standard, `X` = Express):

| Feature | 2019 / 2022 | 2025 | Efficiency relevance |
|---|---|---|---|
| Resource Governor | E only | **E, S** | Workload isolation, memory-grant caps |
| tempdb space resource governance | — | E, S | Stops runaway tempdb growth |
| Optimized locking | — | E, S | Less blocking and lock memory |
| Online and resumable index build/rebuild | E only | E only | Maintenance without downtime |
| Full AGs (multi-DB, readable secondaries, up to 8 secondaries) | E only | E only | Read scale-out |
| Basic AG (2 replicas, 1 DB, no read access) | S | S | HA on Standard |
| Contained / distributed AG | E only | E only | Instance-level object failover, DR |
| Backup to and full/differential backups on secondaries | Copy-only on secondaries | Full and differential on secondaries | Offload backup I/O |
| Batch mode on rowstore, adaptive joins, memory grant feedback (batch/row), DOP feedback, CE feedback, automatic tuning | E only | E only | IQP gains without code changes |
| Batch-mode DOP | E: unlimited; S: 2; X: 1 | Same | Analytics speed on Standard |
| Columnstore, data compression, partitioning | All editions (since 2016 SP1) | All editions | Storage and scan efficiency |
| Aggregate/string predicate pushdown, SIMD for columnstore | E only | E only | Columnstore CPU |
| Buffer pool extension | E, S | E, S | SSD cache when RAM is capped |
| Hybrid buffer pool (persistent memory) | E, S | E, S (direct write: E) | PMEM hardware only |
| Memory-optimized tempdb metadata | E only | E | tempdb metadata contention |
| Read-ahead (advanced), advanced scanning ("merry-go-round") | E only | E only | Large scans |
| TDE | E, S (S since 2019) | E, S | Encryption at rest |
| Backup compression, encrypted backup | E, S | E, S | Backup size |
| Query Store on secondary replicas | — | E only | Tuning read replicas |
| Parallel index operations, parallel DBCC CHECKDB | E only | E only | Shorter maintenance windows |
| Automatic indexed-view matching | E only (others need `NOEXPAND`) | E only | Pre-aggregation |
| Hot add memory | E only | E only | — |
| SQL Server Agent | E, S (not X) | E, S (not X) | Scheduling maintenance |

**Official docs:** [Editions and features of SQL Server 2025](https://learn.microsoft.com/en-us/sql/sql-server/editions-and-components-of-sql-server-2025) · [SQL Server 2022 editions](https://learn.microsoft.com/en-us/sql/sql-server/editions-and-components-of-sql-server-2022) · [SQL Server 2019 editions](https://learn.microsoft.com/en-us/sql/sql-server/editions-and-components-of-sql-server-2019) · [What's new in SQL Server 2025](https://learn.microsoft.com/en-us/sql/sql-server/what-s-new-in-sql-server-2025) · [Thread and task architecture guide](https://learn.microsoft.com/en-us/sql/relational-databases/thread-and-task-architecture-guide) · [Memory management architecture guide](https://learn.microsoft.com/en-us/sql/relational-databases/memory-management-architecture-guide) · [Optimized locking](https://learn.microsoft.com/en-us/sql/relational-databases/performance/optimized-locking) · [SQL Server 2025 lifecycle](https://learn.microsoft.com/en-us/lifecycle/products/sql-server-2025)

---

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Command / tool | Notes |
|---|---|---|
| Windows Setup (GUI) | `setup.exe` | Since 2019 the Database Engine Configuration page proposes MAXDOP, `max server memory` and tempdb file count; accept and review |
| Windows unattended | `setup.exe /Q /ACTION=Install /CONFIGURATIONFILE=<path>\ConfigurationFile.ini /IACCEPTSQLSERVERLICENSETERMS` | Keep `ConfigurationFile.ini` in source control |
| Linux (Ubuntu / RHEL / SLES) | Microsoft package repo, then `sudo apt-get install -y mssql-server` (or `dnf`/`zypper`) and `sudo /opt/mssql/bin/mssql-conf setup` | 2025 adds RHEL 10 and Ubuntu 24.04 support |
| Containers | `mcr.microsoft.com/mssql/server:<tag>` (Linux only) | Dev/CI first; production needs persistent volumes and an HA plan |
| Kubernetes | StatefulSet + PVC; AG on K8s needs a third-party operator | See [B.6](#b6-kubernetes-notes) |
| Azure VM | Azure Marketplace "SQL Server on Windows/Linux" images | Registers with the SQL IaaS Agent extension |
| Azure SQL Database / Managed Instance | Portal, `az sql db create`, `az sql mi create`, Bicep/Terraform | PaaS |
| Amazon RDS | Console, `aws rds create-db-instance --engine sqlserver-ee|sqlserver-se|sqlserver-ex|sqlserver-web ...` | Developer edition via Bring Your Own Media (BYOM) |

Example Linux install of SQL Server 2025 (Ubuntu 24.04):

```bash
# Register the Microsoft repository for SQL Server 2025 (from the Ubuntu quickstart)
curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | sudo gpg --batch --yes --dearmor -o /usr/share/keyrings/microsoft-prod.gpg
curl -fsSL https://packages.microsoft.com/config/ubuntu/24.04/mssql-server-2025.list | sudo tee /etc/apt/sources.list.d/mssql-server-2025.list
sudo apt-get update && sudo apt-get install -y mssql-server
sudo /opt/mssql/bin/mssql-conf setup          # choose edition, set SA password
systemctl status mssql-server --no-pager
```

> These commands match Microsoft's Ubuntu quickstart for SQL Server 2025 (the keyring step applies to 2025 CU1 and later). Ubuntu 26.04 LTS is in preview for 2025 CU11+, and uses a different key (`microsoft-2025.asc`) and list (`config/ubuntu/26.04/mssql-server-preview.list`); check the quickstart before using it.

### B.2 Version management

- **Servicing model:** no service packs since 2017. Fixes ship as **Cumulative Updates (CUs)**; security-only fixes as **GDRs**. Apply CUs regularly (test first); Microsoft recommends staying current.
- **Version vs compatibility level:** upgrading the engine does not change a database's **compatibility level** (150 = 2019, 160 = 2022, 170 = 2025). The optimizer behaviour and many IQP features follow the compatibility level. Upgrade the engine first, keep the old level, capture a Query Store baseline, then raise the level (see [K.2](#k2-upgrades-and-patching)).
- **Azure SQL Database** is always on the latest engine; you control only the compatibility level.
- **Azure SQL Managed Instance** has an **update policy**: *SQL Server 2022*, *SQL Server 2025*, or *Always-up-to-date*. It decides which engine features (and which restore-to-box compatibility) you get.
- **Amazon RDS**: you choose major and minor versions; automatic minor version upgrade is optional.

```sql
SELECT SERVERPROPERTY('ProductVersion')        AS product_version,   -- e.g. 17.0.xxxx.x
       SERVERPROPERTY('ProductLevel')          AS product_level,
       SERVERPROPERTY('ProductUpdateLevel')    AS cu_level,          -- e.g. CU10
       SERVERPROPERTY('Edition')               AS edition,
       SERVERPROPERTY('EngineEdition')         AS engine_edition;    -- 5 = Azure SQL DB, 8 = Managed Instance
SELECT name, compatibility_level FROM sys.databases;
```

### B.3 Config file and log locations

| Platform | Item | Location |
|---|---|---|
| Windows | Startup parameters (`-d`, `-e`, `-l`, `-T<flag>`) | SQL Server Configuration Manager → service → *Startup Parameters* (stored in the registry) |
| Windows | Error log | `C:\Program Files\Microsoft SQL Server\MSSQL<nn>.<INSTANCE>\MSSQL\Log\ERRORLOG` (`nn` = 15/16/17) |
| Windows | Default data/log/backup paths | Server Properties → Database Settings (`SERVERPROPERTY('InstanceDefaultDataPath')`) |
| Linux | Main config | `/var/opt/mssql/mssql.conf` (edit with `mssql-conf`, not by hand) |
| Linux | Data, log, error log | `/var/opt/mssql/data`, `/var/opt/mssql/log/errorlog` |
| Both | Instance options | `sys.configurations` (stored in `master`) |
| Both | Database options | `sys.databases`, `sys.database_scoped_configurations` |
| Azure SQL DB / MI | All | Azure Resource Manager (portal / CLI / ARM); T-SQL for database-level options |
| RDS | Instance options | DB parameter group; features in option groups |

### B.4 Environment variables (Linux and containers)

| Variable | Purpose |
|---|---|
| `ACCEPT_EULA=Y` | Required to start |
| `MSSQL_SA_PASSWORD` | `sa` password (use a secret, not plain text) |
| `MSSQL_PID` | Edition or product key. 2019/2022: `Evaluation`, `Developer`, `Express`, `Web`, `Standard`, `Enterprise` (legacy CAL licensing, max 20 cores), `EnterpriseCore`, or a key. 2025: `Evaluation`, `Express`, `StandardDeveloper`, `Standard`, `EnterpriseDeveloper`, `Enterprise` (legacy), `EnterpriseCore`, or a key. A key has the form `#####-#####-#####-#####-#####` |
| `MSSQL_MEMORY_LIMIT_MB` | Caps total SQL Server memory on Linux (maps to `memory.memorylimitmb`) |
| `MSSQL_TCP_PORT` | Listen port (default 1433) |
| `MSSQL_AGENT_ENABLED` | `true` to enable SQL Server Agent |
| `MSSQL_COLLATION` | Server collation at setup |
| `MSSQL_DATA_DIR`, `MSSQL_LOG_DIR`, `MSSQL_BACKUP_DIR` | Default file locations |
| `MSSQL_ENABLE_HADR` | `1` to enable AG support |

### B.5 Docker Compose example (dev / CI)

```yaml
# docker-compose.yml: SQL Server 2025 for local development and CI
services:
  mssql:
    image: mcr.microsoft.com/mssql/server:2025-latest
    container_name: mssql
    environment:
      ACCEPT_EULA: "Y"
      MSSQL_PID: "EnterpriseDeveloper"  # 2025 edition name (StandardDeveloper mirrors Standard)
      MSSQL_SA_PASSWORD: "${MSSQL_SA_PASSWORD:?set it in .env or your CI secret store}"
      MSSQL_MEMORY_LIMIT_MB: "4096"     # keep the container from taking all host RAM
      MSSQL_AGENT_ENABLED: "true"
    ports:
      - "1433:1433"
    volumes:
      - mssql-data:/var/opt/mssql
    healthcheck:
      test: ["CMD-SHELL", "/opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P \"$$MSSQL_SA_PASSWORD\" -C -Q 'SELECT 1' || exit 1"]
      interval: 10s
      timeout: 5s
      retries: 10
    deploy:
      resources:
        limits:
          memory: 6g
volumes:
  mssql-data:
```

Notes: the image reads the `sa` password only from `MSSQL_SA_PASSWORD` (Microsoft documents no `MSSQL_SA_PASSWORD_FILE` variable), so keep it in an untracked `.env` file or your CI secret store. Microsoft's own examples still pass `MSSQL_PID=Developer` to the 2025 image, but the 2025 edition table lists only `EnterpriseDeveloper` and `StandardDeveloper`. The container needs at least 2 GB of RAM; set `MSSQL_MEMORY_LIMIT_MB` below the container limit so thread stacks and other non-buffer-pool memory still fit.

### B.6 Kubernetes notes

- Microsoft publishes Linux container images and documentation for running SQL Server on Kubernetes (StatefulSet with a PersistentVolumeClaim; the pod restarts on another node for basic availability).
- **Availability groups on Kubernetes** need an operator. Microsoft's docs use **DH2i DxOperator** (External tool (commercial)): there are tutorials for AKS (which also apply to Azure Red Hat OpenShift) and for Rancher Prime. It needs a DxEnterprise license with AG features and tunnels enabled (DH2i offers a free developer license for non-production use).
- **SQL Managed Instance enabled by Azure Arc** runs SQL MI on your own Kubernetes clusters. It is still released regularly (image `v1.49.0_2026-10-13`, October 2026). Indirect connectivity mode was retired in September 2025, so new deployments must connect directly to Azure.
- Use guaranteed QoS (requests = limits), set `MSSQL_MEMORY_LIMIT_MB` to ~80–85% of the pod memory limit, use storage classes with low write latency for the log, and run one SQL Server pod per node where possible (anti-affinity).

### B.7 OS and host settings

**Windows**

- Power plan: *High performance* (or the host/BIOS equivalent). Balanced power plans add CPU latency.
- Grant the service account **Perform volume maintenance tasks** (IFI). Setup offers this checkbox.
- Grant **Lock pages in memory** (LPIM) only when you see paging (error 17890) and only with `max server memory` set.
- Format data/log/tempdb volumes NTFS or ReFS with a **64 KB allocation unit** (common practice).
- Exclude data, log and backup folders from antivirus scanning.

**Linux**

- Use XFS or ext4. Microsoft provides a `tuned` profile recommendation (`mssql`) in its Linux performance best practices.
- `memory.memorylimitmb` (via `mssql-conf`, or `MSSQL_MEMORY_LIMIT_MB`) caps total memory. The default is 80% of physical memory.
- On 2025, tempdb can be placed on **tmpfs** (RAM-backed) on Linux.

```bash
sudo /opt/mssql/bin/mssql-conf set memory.memorylimitmb 28672   # 28 GB on a 32 GB VM
sudo /opt/mssql/bin/mssql-conf traceflag 3226 on                 # suppress successful-backup messages
sudo /opt/mssql/bin/mssql-conf list                              # show all settable options
sudo systemctl restart mssql-server
```

### B.8 Dev / staging / prod differences

| Area | Dev | Staging | Prod |
|---|---|---|---|
| Edition | Developer (2025: Enterprise Developer or **Standard Developer** to match prod) | Same as prod's Developer twin | Licensed Standard/Enterprise or PaaS |
| Recovery model | SIMPLE | Same as prod | FULL (for point-in-time restore) |
| Memory | Container limit + `MSSQL_MEMORY_LIMIT_MB` | Same ratio as prod | `max server memory` per [C.1](#c1-memory) |
| Query Store | On | On | On (READ_WRITE, AUTO capture) |
| HA | None | Same topology as prod if possible | AG / FCI / PaaS HA |
| Azure SQL | Serverless with auto-pause, or the free offer | Serverless or small provisioned | Provisioned or serverless without auto-pause |
| Managed Instance | Stopped outside work hours | Scheduled stop/start | Always on |

### B.9 Config validation commands

```sql
-- 1. Settings changed but not yet in effect (RECONFIGURE missing or restart pending)
SELECT name, value, value_in_use, is_dynamic
FROM sys.configurations
WHERE value <> value_in_use;   -- max/min server memory defaults can legitimately differ (see C.0)

-- 2. Everything that is not at its default
SELECT c.name, c.value_in_use
FROM sys.configurations AS c
WHERE c.value_in_use <> c.minimum AND c.is_advanced IN (0, 1)
ORDER BY c.name;               -- then compare to your baseline script

-- 3. Global trace flags in effect
DBCC TRACESTATUS(-1);

-- 4. Startup parameters and service accounts (Windows and Linux)
SELECT registry_key, value_name, value_data FROM sys.dm_server_registry WHERE value_name LIKE N'SQLArg%';
SELECT servicename, service_account, startup_type_desc, instant_file_initialization_enabled
FROM sys.dm_server_services;

-- 5. Memory model (LOCK_PAGES / LARGE_PAGES / CONVENTIONAL) and CPU layout
SELECT sql_memory_model_desc, cpu_count, hyperthread_ratio, softnuma_configuration_desc, numa_node_count
FROM sys.dm_os_sys_info;

-- 6. Database-level settings that are not default
SELECT name, value FROM sys.database_scoped_configurations WHERE is_value_default = 0;
SELECT name, compatibility_level, recovery_model_desc, is_read_committed_snapshot_on,
       is_accelerated_database_recovery_on, is_query_store_on, page_verify_option_desc
FROM sys.databases;
```

```bash
# Linux
sudo /opt/mssql/bin/mssql-conf list          # supported settings
sudo cat /var/opt/mssql/mssql.conf            # what is set

# Azure SQL Database / Managed Instance
az sql db show -g <rg> -s <server> -n <db> --query "{sku:currentSku, autoPause:autoPauseDelay, minCap:minCapacity, zr:zoneRedundant}"
az sql mi show -g <rg> -n <mi> --query "{tier:sku.tier, vcores:vCores, storageGB:storageSizeInGb, license:licenseType}"

# Amazon RDS
aws rds describe-db-parameters --db-parameter-group-name <pg-name> --source user
```

**Official docs:** [Install SQL Server on Linux (Ubuntu)](https://learn.microsoft.com/en-us/sql/linux/quickstart-install-connect-ubuntu) · [Configure SQL Server container images with environment variables](https://learn.microsoft.com/en-us/sql/linux/sql-server-linux-configure-environment-variables) · [mssql-conf](https://learn.microsoft.com/en-us/sql/linux/sql-server-linux-configure-mssql-conf) · [Performance best practices for SQL Server on Linux](https://learn.microsoft.com/en-us/sql/linux/sql-server-linux-performance-best-practices) · [Database Engine service startup options](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/database-engine-service-startup-options) · [Instant file initialization](https://learn.microsoft.com/en-us/sql/relational-databases/databases/database-instant-file-initialization) · [Azure SQL MI update policy](https://learn.microsoft.com/en-us/azure/azure-sql/managed-instance/update-policy)

---

## C. Configuration Reference

### C.0 How to read the tables

- **Parameter** is the exact name you type: the `sp_configure` name, the `ALTER DATABASE` option, the database-scoped configuration name, or the `mssql-conf` key.
- **Default (version)** is the out-of-the-box value. Where a default changed between 2019, 2022 and 2025, or differs in Azure SQL, the row says so.
- **Starting point** is a sensible first value for a dedicated production server. It is not a law. Measure, then adjust. Where the value comes from community practice rather than Microsoft, the row says "common practice".
- **Change scope** uses six words only: `dynamic (RECONFIGURE)` (an `sp_configure` option that applies after `RECONFIGURE`), `restart` (needs a service restart), `dynamic` (an `ALTER DATABASE` or database-scoped option that applies at once), `session-level` (a `SET` option for one connection), `managed-service only` (set through Azure or AWS, not T-SQL), and `not configurable (managed)`.
- **value vs value_in_use.** After `sp_configure` the new value sits in `value`; `value_in_use` changes only after `RECONFIGURE` (dynamic options) or a restart (static ones). A difference between the two usually means someone forgot `RECONFIGURE` or a restart is pending. Two memory options are known exceptions: `min server memory (MB)` can show a different `value_in_use` than `value` even when nothing is pending ⚠️ VERIFY (exact behaviour not confirmed on Microsoft Learn), and both memory options show sentinel defaults (`0` and `2147483647`).
- **Advanced options.** Many options below are *advanced*. Turn on `show advanced options` once per session of changes:

```sql
EXEC sp_configure 'show advanced options', 1;
RECONFIGURE;
```

- **Azure SQL Database** hides most instance options. Where an option is not settable there, the scope says `not configurable (managed)`. **Azure SQL Managed Instance** allows most `sp_configure` options. **Amazon RDS** exposes many of them through **DB parameter groups** (not `sp_configure`; you have no `sysadmin`).

### C.1 Memory

SQL Server takes memory as it needs it and does not give it back easily. The **buffer pool** (data page cache) is the largest user. Always cap it.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `max server memory (MB)` | Upper limit for the buffer pool and most other engine memory | MB | `2147483647` (all; means "no limit") | Total RAM minus OS reserve; Microsoft suggests about 75% of available memory as a first value, then watch `Available MBytes`. Example: 64 GB RAM → `49152` | dynamic (RECONFIGURE) | Buffer-pool hit ratio, OS paging, other processes on the host | Always on day one; again when RAM or co-located services change | Too high: OS paging and working-set trims. Too low: more disk reads |
| `min server memory (MB)` | Floor the buffer pool will not release below once reached | MB | `0` | Leave `0`, or a modest floor on shared VMs. Do **not** set equal to `max` | dynamic (RECONFIGURE) | Memory available to the OS under pressure | Shared hosts where SQL Server keeps losing memory | Too high starves the OS. SQL Server does not grab it at startup; it only keeps it once reached |
| Lock pages in memory (LPIM) | Windows user right that stops the OS paging out the buffer pool | — (user right) | Not granted (Windows); not applicable on Linux | Grant to the service account on dedicated Windows servers *after* setting `max server memory` | restart | Stability under memory pressure; `sql_memory_model_desc = LOCK_PAGES` | Dedicated Windows hosts, large memory | With no `max server memory` cap, LPIM can starve the OS |
| `min memory per query (KB)` | Minimum memory grant for queries that sort or hash | KB | `1024` | Leave default | dynamic (RECONFIGURE) | Memory grants, `RESOURCE_SEMAPHORE` waits | Rarely; almost never helps | Higher values make grant waits worse |
| `index create memory (KB)` | Memory for index-creation sorts | KB | `0` (dynamic) | Leave `0` | dynamic (RECONFIGURE) | Index build speed | Almost never | Fixed values can starve other work |
| `BUFFER POOL EXTENSION` | Extends the buffer pool to an SSD file (clean pages only) | GB | `OFF` | Leave off when RAM is adequate. Size up to a multiple of `max server memory` ⚠️ VERIFY (maximum ratio by edition) | dynamic (turn on/off with `ALTER SERVER CONFIGURATION`) | Read latency when RAM is short | Standard edition boxes short on RAM with fast local SSD | SSD is far slower than RAM; adds SSD wear. Native (Enterprise/Standard) |
| `memory.memorylimitmb` (Linux) | Total memory SQL Server on Linux may see | MB | 80% of physical memory | Leave default; then set `max server memory` below it | restart | Same as `max server memory`, but a hard outer limit | Containers and small VMs | Too low causes OOM errors inside SQL Server |
| `MSSQL_MEMORY_LIMIT_MB` (containers) | Env-var form of `memory.memorylimitmb` | MB | 80% of the container or host memory | Below the container limit | restart | Container OOM kills | Every container | See B.6 |
| Azure SQL Database memory | Per service objective | — | Fixed by vCores/DTUs | Scale the service objective | not configurable (managed) | Everything | When `avg_memory_usage_percent` stays high | Higher tier costs more |
| RDS `max server memory (MB)` | Same option, set in the DB parameter group | MB | A formula based on the instance class ⚠️ VERIFY (exact RDS formula) | Keep the RDS default unless you run SSRS/SSIS on the instance | managed-service only | Same as on-premises | Large memory-optimized classes | Setting it too high risks the instance's OS |

```sql
-- C.1 memory: set the cap, then confirm the memory model
EXEC sp_configure 'show advanced options', 1;  RECONFIGURE;
EXEC sp_configure 'max server memory (MB)', <mb>;  RECONFIGURE;   -- e.g. 49152 on a 64 GB server

SELECT sql_memory_model_desc FROM sys.dm_os_sys_info;              -- CONVENTIONAL / LOCK_PAGES / LARGE_PAGES
SELECT physical_memory_in_use_kb/1024 AS used_mb,
       memory_utilization_percentage, process_physical_memory_low
FROM sys.dm_os_process_memory;
```

```bash
# Linux host: outer limit (restart), then sp_configure as above
sudo /opt/mssql/bin/mssql-conf set memory.memorylimitmb <mb>
sudo systemctl restart mssql-server
```

> ⚠️ Danger: if you set `max server memory` so low that SQL Server cannot start or you cannot connect, start the instance in **minimal configuration** mode (`-f` startup parameter), fix the value, then restart normally.

### C.2 CPU and parallelism

A **parallel plan** splits one query across several worker threads. It helps big scans; it wastes CPU on small queries.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `max degree of parallelism` (MAXDOP) | Maximum threads per parallel operator | count | `0` = all CPUs (box product; setup since 2019 proposes a value); `8` for new Azure SQL DB and MI databases | One NUMA node ≤ 8 logical CPUs: ≤ that count. One node > 8: `8`. Several nodes ≤ 16 CPUs each: ≤ CPUs per node. Several nodes > 16 each: half the node, max `16` | dynamic (RECONFIGURE) | CPU, `CX*` waits, worker-thread use | New server; heavy `CXPACKET`/`CXCONSUMER`; `THREADPOOL` waits | Too low slows big reports; too high wastes CPU and workers. Can be overridden per DB, per Resource Governor group and per query |
| `cost threshold for parallelism` | Estimated plan cost above which the optimizer considers a parallel plan | cost units (0–32,767) | `5` (Microsoft calls it a starting point, not a recommendation) | `30`–`50` (common practice), then tune with Query Store | dynamic (RECONFIGURE) | Number of parallel plans | Many small queries running in parallel | Too high keeps big queries serial. Not settable in Azure SQL Database |
| `PROCESS AFFINITY` | Binds schedulers to CPUs or NUMA nodes | CPU / node list | `AUTO` | Leave `AUTO` | dynamic | Scheduler placement | Rare: licence or co-location limits | Easy to misconfigure. Replaces deprecated `affinity mask` |
| `SET SOFTNUMA` | Automatic soft-NUMA splits large hardware NUMA nodes (> 8 physical cores) | ON/OFF | `ON` (2016+) | Leave on | restart | Lazy-writer and scheduler distribution | Only on support advice | Turning it off can hurt large hosts |
| `priority boost` | Runs SQL Server at a higher Windows priority | 0/1 | `0` | Keep `0` | restart | OS stability | Never | Deprecated. See Danger below |
| `lightweight pooling` | Fiber mode scheduling | 0/1 | `0` | Keep `0` | restart | Many features (CLR, some XEvents) do not work | Never in modern systems | Not recommended by Microsoft; not supported on Linux |
| Azure SQL DB / MI CPU | Number of vCores | vCores | Chosen at create | Right-size with `sys.dm_db_resource_stats` | managed-service only | Cost and throughput | Sustained `avg_cpu_percent` > 80% | Cost |
| RDS **Optimize CPU** | Fewer cores or 1 thread per core on the instance class | vCPU | All cores, 2 threads per core | Use for licence savings when CPU is not the bottleneck | managed-service only | Licence cost, CPU throughput | Licence-heavy, CPU-light workloads | Less CPU headroom |

```sql
-- C.2 parallelism: example for a single-NUMA 16-CPU server
EXEC sp_configure 'show advanced options', 1;            RECONFIGURE;
EXEC sp_configure 'max degree of parallelism', 8;        RECONFIGURE;
EXEC sp_configure 'cost threshold for parallelism', 50;  RECONFIGURE;

-- Per database (wins over the server value); also on Azure SQL Database
ALTER DATABASE SCOPED CONFIGURATION SET MAXDOP = <n>;
ALTER DATABASE SCOPED CONFIGURATION FOR SECONDARY SET MAXDOP = <n>;  -- AG readable secondaries

-- Check NUMA layout before choosing MAXDOP
SELECT node_id, memory_node_id, online_scheduler_count
FROM sys.dm_os_nodes WHERE node_state_desc = 'ONLINE';
```

MAXDOP **override order** (the first one that is set wins): query hint `OPTION (MAXDOP n)` → Query Store hint → database-scoped `MAXDOP` → Resource Governor workload group `MAX_DOP` → server option. Index DDL also accepts `WITH (MAXDOP = n)`.

> ⚠️ Danger: `priority boost = 1` can starve the operating system and cluster heartbeat threads, causing failovers. It is deprecated and should stay `0`.

### C.3 Connections

SQL Server does not need one OS process per connection, so idle connections are cheap compared with PostgreSQL. Each connection still costs about `3 × network packet size + 94 KB` of memory.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `user connections` | Maximum simultaneous user connections | count (0 = maximum, 32,767) | `0` | Leave `0`; limit at the pool instead | restart ⚠️ VERIFY (believed static; check `is_dynamic`) | Logins refused when reached | Only to protect a shared host | A low value causes outages under bursts |
| `remote admin connections` | Lets the **Dedicated Admin Connection** (DAC, `ADMIN:` prefix) be used from another machine | 0/1 | `0` (local DAC only) | `1` on servers you manage remotely, and always on failover clusters | dynamic (RECONFIGURE) | Ability to log in when the server is hung | Day one | DAC listens on its own port; firewall it |
| `network packet size (B)` | TDS packet size | bytes | `4096` | Leave default | dynamic (RECONFIGURE) | Memory per connection, bulk-load speed | Large bulk loads, only after testing | Larger packets use more memory per connection |
| `remote login timeout (s)` | Timeout for outgoing linked-server logins | seconds | `10` | Leave | dynamic (RECONFIGURE) | Linked-server calls | Slow remote servers | — |
| Azure SQL DB max sessions / workers | Per service objective limits | count | Fixed by tier | Pool connections; scale up if error `10928` appears | not configurable (managed) | Login failures | When you hit the limit | Cost |
| RDS Proxy | Managed connection pool in front of RDS for SQL Server | — | Not created | Use for bursty serverless clients (Lambda) | managed-service only | Connections to the instance | Many short-lived clients | Extra hop; check supported engine versions (2025 support ⚠️ VERIFY) |

```sql
EXEC sp_configure 'remote admin connections', 1;  RECONFIGURE;
-- Connect with DAC when everything else is stuck:  sqlcmd -S ADMIN:<server> -E
```

### C.4 Threads and workers

A **worker** is a thread that runs a task. SQL Server keeps a pool of them. When all are busy, new requests wait on `THREADPOOL`.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `max worker threads` | Size of the worker pool | count (128–65,535) | `0` = automatic: `512 + (logical CPUs − 4) × 16` for 4–64 CPUs; `× 32` above 64 CPUs (2016 SP2/2017+). Examples: 8 CPUs → 576, 16 → 704, 32 → 960, 64 → 1472, 128 → 4480. Halved on hosts with < 2 GB RAM (2017+) | Leave `0` (Microsoft: best for most systems) | dynamic (RECONFIGURE) | Memory (each thread has a stack), `THREADPOOL` waits | Only after finding why workers are busy (blocking, long queries, too much parallelism) | Raising it hides the real problem and uses more memory |
| Azure SQL DB worker limit | Concurrent workers per database / pool | count | Fixed by service objective | Fix blocking first, then scale | not configurable (managed) | Error `10928` | When the limit is hit | Cost |

```sql
-- Are we short of workers?
SELECT max_workers_count FROM sys.dm_os_sys_info;
SELECT SUM(current_workers_count) AS workers, SUM(active_workers_count) AS active,
       SUM(work_queue_count) AS queued_tasks
FROM sys.dm_os_schedulers WHERE status = 'VISIBLE ONLINE';
```

System threads (lazy writer, checkpoint, log writer) do not count against the limit. If every worker is busy, connect with the DAC.

### C.5 Disk, storage and tempdb

**tempdb** is a shared scratch database: temp tables, sorts and hashes that spill, the version store for RCSI and snapshot isolation, and online index builds. It is rebuilt at every start.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| tempdb data file count | Spreads allocation-page contention | files | Setup: min(logical CPUs, 8) | ≤ 8 logical CPUs: one file per CPU. > 8: start with 8; if `PAGELATCH_*` on tempdb pages persists, add files in multiples of 4 | dynamic (`ADD FILE` takes effect at once) | `PAGELATCH_UP/EX` waits on 2:1:1, 2:1:3 | Contention seen | Too many files add little and complicate sizing |
| tempdb file size / growth | Avoids autogrow stalls | MB | 8 MB initial, 64 MB growth per file | Pre-size to the expected peak; all data files the **same size and growth** | restart (new initial size applies at next start; growth is dynamic) | Proportional fill only works with equal files | Day one | Disk space reserved up front |
| `MEMORY_OPTIMIZED TEMPDB_METADATA` | Moves tempdb system tables into memory-optimized tables | ON/OFF | `OFF` (2019+) | `ON` only when you see metadata contention (`PAGELATCH` on system object pages) | restart | Temp-table create/drop rate | Heavy temp-table churn | Uses memory (`MEMORYCLERK_XTP`); no columnstore on temp tables; Native (paid edition: Enterprise in 2025). Not in Azure SQL DB/MI |
| tempdb ADR (2025) | Accelerated Database Recovery for tempdb | ON/OFF | `OFF` | Leave off unless long tempdb rollbacks hurt | restart | tempdb recovery and rollback time | Long-running tempdb transactions | Version store lives in tempdb |
| Tempdb space governance (2025) | `GROUP_MAX_TEMPDB_DATA_MB` / `_PERCENT` per workload group | MB / % | Not set | Cap ad-hoc/reporting groups | dynamic (`ALTER RESOURCE GOVERNOR RECONFIGURE`) | Runaway queries filling tempdb | Shared servers | Capped queries fail instead of filling tempdb |
| Instant file initialization (IFI) | Skips zeroing data files on create/grow/restore | — (Windows right "Perform volume maintenance tasks") | Setup offers it (Windows); log growth ≤ 64 MB also benefits from 2022 | Grant it | restart | Restore, growth and create speed | Always, unless policy forbids | Old deleted data on disk is not zeroed. Not used for data files of TDE-encrypted databases |
| Data/log `FILEGROWTH` | Autogrow increment | MB or % | `64 MB` data and log (inherited from `model`, 2016+) | Fixed MB values (e.g. 256–1024 MB data, 64–512 MB log); never percent on big files | dynamic | Autogrow stalls, VLF count | New databases | Huge log growth increments create large VLFs |
| `PAGE_VERIFY` | Detects torn or corrupt pages | `CHECKSUM` / `TORN_PAGE_DETECTION` / `NONE` | `CHECKSUM` | `CHECKSUM` | dynamic | Corruption detection (errors 823/824/825) | Upgraded databases still on `TORN_PAGE_DETECTION` | Tiny CPU cost |
| `backup compression default` | Compress backups unless told otherwise | 0/1 | `0` | `1` (common practice) | dynamic (RECONFIGURE) | Backup size and time, CPU during backup | Day one | CPU during backup. Native (Enterprise/Standard) |
| `backup compression algorithm` (2022+) | Algorithm used by compressed backups | name/number | `MS_XPRESS` ⚠️ VERIFY (accepted values; ZSTD in 2025) | Default unless testing ZSTD or Intel QAT | dynamic (RECONFIGURE) | Ratio and CPU | Large backups | Restores need a version that understands the algorithm |
| `backup checksum default` | Adds page checksum checking to every backup | 0/1 | `0` | `1` | dynamic (RECONFIGURE) | Finds corruption at backup time | Day one | Small CPU cost |
| `AUTO_SHRINK` | Shrinks files automatically | ON/OFF | `OFF` | `OFF` | dynamic | Fragmentation, CPU, I/O | Never | See Danger |
| `AUTO_CLOSE` | Closes the database when the last user leaves | ON/OFF | `OFF` (historically `ON` for databases created in Express edition) | `OFF` | dynamic | Plan cache and buffer flushes, login delays | Never on servers | See Danger |

```sql
-- C.5 tempdb: 8 equal files of 8 GB with 1 GB growth (adjust to your disk)
ALTER DATABASE tempdb MODIFY FILE (NAME = tempdev, SIZE = 8GB, FILEGROWTH = 1GB);
ALTER DATABASE tempdb ADD FILE (NAME = temp2, FILENAME = '<path>/tempdb2.ndf', SIZE = 8GB, FILEGROWTH = 1GB);
-- ...repeat to temp8

-- Memory-optimized tempdb metadata (restart needed)
ALTER SERVER CONFIGURATION SET MEMORY_OPTIMIZED TEMPDB_METADATA = ON;
SELECT SERVERPROPERTY('IsTempdbMetadataMemoryOptimized');

-- Backups and page checks
EXEC sp_configure 'backup compression default', 1;  RECONFIGURE;
EXEC sp_configure 'backup checksum default', 1;     RECONFIGURE;
ALTER DATABASE <db> SET PAGE_VERIFY CHECKSUM;
ALTER DATABASE <db> SET AUTO_SHRINK OFF;
ALTER DATABASE <db> SET AUTO_CLOSE OFF;
```

> ⚠️ Danger: `PAGE_VERIFY NONE` (disabling checksums) means corruption is read and returned silently, then copied into backups. Keep `CHECKSUM`.

> ⚠️ Danger: `AUTO_SHRINK ON` shrinks and regrows files in a loop, fragments every index and burns CPU and I/O. `AUTO_CLOSE ON` throws away cached plans and pages each time the last user disconnects. Keep both `OFF`.

### C.6 Query Store, plan cache and Intelligent Query Processing

**Query Store** records queries, their plans and runtime statistics inside each user database. It is the flight recorder for performance.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `QUERY_STORE` / `OPERATION_MODE` | Turns capture on (`READ_WRITE`) or freezes it (`READ_ONLY`) | — | `ON (READ_WRITE)` for **new** databases from 2022; `OFF` in 2019; always on in Azure SQL DB and MI. Cannot be enabled on `master` or `tempdb` | `READ_WRITE` on every user database | dynamic | Plan forcing, regression analysis | Day one on 2019 | Small capture overhead; storage in the user database |
| `MAX_STORAGE_SIZE_MB` | Size cap for Query Store data | MB | `1000` from 2019 ⚠️ VERIFY (was `100` in 2016/2017) | 1–2 GB for busy databases | dynamic | Switches to `READ_ONLY` when full (`readonly_reason = 65536`) | When `current_storage_size_mb` nears the cap | Space in the user database |
| `QUERY_CAPTURE_MODE` | Which queries to capture | `ALL` / `AUTO` / `CUSTOM` / `NONE` | `AUTO` from 2019 ⚠️ VERIFY | `AUTO` | dynamic | Noise from trivial queries | Ad-hoc-heavy workloads | `ALL` fills storage fast |
| `SIZE_BASED_CLEANUP_MODE` | Purge oldest data near the cap | `AUTO`/`OFF` | `AUTO` ⚠️ VERIFY | `AUTO` | dynamic | Prevents `READ_ONLY` switch | — | Old history is lost |
| `INTERVAL_LENGTH_MINUTES` | Runtime-stats aggregation interval | minutes | `60` ⚠️ VERIFY | `15`–`60` | dynamic | Granularity vs storage | Short incident windows | Smaller interval uses more storage |
| `STALE_QUERY_THRESHOLD_DAYS` | Retention | days | `30` ⚠️ VERIFY | `30` | dynamic | History length | Compliance or monthly cycles | Storage |
| `WAIT_STATS_CAPTURE_MODE` | Per-query wait stats (2017+) | ON/OFF | `ON` | `ON` | dynamic | Wait analysis per query | — | — |
| `optimize for ad hoc workloads` | Cache only a small stub on first use of an ad-hoc plan | 0/1 | `0` | `1` (common practice) when single-use plans fill the cache | dynamic (RECONFIGURE) | Plan-cache memory | `sys.dm_exec_cached_plans` shows many single-use plans | First re-use recompiles once |
| `OPTIMIZE_FOR_AD_HOC_WORKLOADS` (DB-scoped) | Same, per database | ON/OFF | `OFF` (Azure SQL DB; SQL Server version ⚠️ VERIFY) | `ON` for ad-hoc apps | dynamic | Plan-cache memory | Azure SQL DB | — |
| `PARAMETERIZATION` | `SIMPLE` or `FORCED` parameterization of literals | — | `SIMPLE` | `SIMPLE`; `FORCED` for apps that build SQL strings | dynamic | Compile CPU, plan re-use | High compiles/sec from literal SQL | Can cause parameter-sniffing problems |
| Compatibility level | Turns on optimizer and IQP behaviour | `150` (2019) / `160` (2022) / `170` (2025) | Highest level of the engine for **new** databases; restored or attached databases keep theirs | Latest level after a Query Store baseline (K.2) | dynamic | Plans, IQP features | After upgrades | Plan changes; test first |

```sql
-- C.6 Query Store on a 2019 database (on 2022+ new DBs it is already on)
ALTER DATABASE <db> SET QUERY_STORE = ON
  (OPERATION_MODE = READ_WRITE, QUERY_CAPTURE_MODE = AUTO,
   MAX_STORAGE_SIZE_MB = 2048, SIZE_BASED_CLEANUP_MODE = AUTO,
   INTERVAL_LENGTH_MINUTES = 30, WAIT_STATS_CAPTURE_MODE = ON);

SELECT actual_state_desc, readonly_reason, current_storage_size_mb, max_storage_size_mb
FROM sys.database_query_store_options;

EXEC sp_configure 'optimize for ad hoc workloads', 1;  RECONFIGURE;
```

### C.7 Transactions, locking and recovery

By default SQL Server readers take **shared locks** and wait for writers (pessimistic READ COMMITTED). **RCSI** (read committed snapshot isolation) makes readers read the last committed version from the **version store** instead. **ADR** (Accelerated Database Recovery) keeps row versions in the database (the **persistent version store**, PVS) so rollback and crash recovery finish in seconds.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `READ_COMMITTED_SNAPSHOT` (RCSI) | Readers do not block writers and vice versa | ON/OFF | `OFF` (box, MI); `ON` (Azure SQL DB) | `ON` for OLTP apps (test first) | dynamic (needs exclusive access: `WITH ROLLBACK IMMEDIATE`) | Blocking, tempdb (or PVS with ADR) version store | Readers and writers block each other | Version-store space; code that relied on blocking (queue tables) changes behaviour |
| `ALLOW_SNAPSHOT_ISOLATION` | Allows `SET TRANSACTION ISOLATION LEVEL SNAPSHOT` | ON/OFF | `OFF` (box, MI); `ON` (Azure SQL DB) | `ON` when reports need a consistent multi-statement view | dynamic | Version store | Long consistent reports | Update conflicts (error 3960) must be retried |
| `ACCELERATED_DATABASE_RECOVERY` | Fast recovery and rollback; log truncates despite long transactions | ON/OFF | `OFF` (2019+ box); always `ON` in Azure SQL DB and MI | `ON` for databases with long transactions; required for optimized locking | dynamic (needs exclusive access) | Recovery time, PVS size, log reuse | Long rollbacks, log full from open transactions | PVS space and a background cleaner; small write overhead |
| `OPTIMIZED_LOCKING` (2025) | Transaction-ID locking (TID) and lock after qualification (LAQ): fewer locks, less blocking, less escalation | ON/OFF | `OFF` (2025 box); always on in Azure SQL DB and Fabric; on in MI with the "Always-up-to-date"/2025 update policy | `ON` with ADR + RCSI | dynamic | Lock memory, blocking, escalation | 2025 upgrade of an OLTP database | Needs ADR; LAQ needs RCSI and is skipped with `UPDLOCK`, `HOLDLOCK`, `XLOCK`, `READCOMMITTEDLOCK` hints and `MERGE` |
| `DELAYED_DURABILITY` | Commit returns before the log is flushed | `DISABLED` / `ALLOWED` / `FORCED` | `DISABLED` (always on in tempdb) | `DISABLED` | dynamic | Commit latency, `WRITELOG` waits | Only for data you can lose (staging) | See Danger |
| `RECOVERY` model | How the log is kept and backed up | `FULL` / `BULK_LOGGED` / `SIMPLE` | Copied from `model` (FULL on most editions; Express ⚠️ VERIFY); Azure SQL DB always FULL (not changeable) | `FULL` + log backups for production; `SIMPLE` for dev and staging | dynamic | Point-in-time restore, log growth | When RPO needs change | `FULL` without log backups fills the disk |
| `TARGET_RECOVERY_TIME` | Indirect checkpoint target | seconds | `60` (databases created 2016+); `0` (old automatic checkpoint) on upgraded ones | `60` | dynamic | Checkpoint I/O smoothness, recovery time | Upgraded databases still at `0` | Lower values mean more background writes |
| `recovery interval (min)` | Server-wide automatic checkpoint target (legacy) | minutes | `0` | `0` | dynamic (RECONFIGURE) | Checkpoint bursts | Never; use `TARGET_RECOVERY_TIME` | — |
| `LOCK_ESCALATION` (per table) | When row/page locks become a table lock | `TABLE` / `AUTO` / `DISABLE` | `TABLE` | Default; `AUTO` for partitioned tables | dynamic (`ALTER TABLE`) | Blocking vs lock memory | Escalation blocks others | `DISABLE` can use a lot of lock memory |

```sql
-- C.7 OLTP baseline on SQL Server 2025 (run in a maintenance window: needs exclusive access)
ALTER DATABASE <db> SET READ_COMMITTED_SNAPSHOT ON WITH ROLLBACK IMMEDIATE;
ALTER DATABASE <db> SET ACCELERATED_DATABASE_RECOVERY = ON;
ALTER DATABASE <db> SET OPTIMIZED_LOCKING = ON;          -- 2025; needs ADR
ALTER DATABASE <db> SET TARGET_RECOVERY_TIME = 60 SECONDS;
ALTER DATABASE <db> SET RECOVERY FULL;

SELECT name, is_read_committed_snapshot_on, snapshot_isolation_state_desc,
       is_accelerated_database_recovery_on, delayed_durability_desc, recovery_model_desc,
       target_recovery_time_in_seconds,
       DATABASEPROPERTYEX(name, 'IsOptimizedLockingOn') AS optimized_locking
FROM sys.databases WHERE database_id > 4;
```

> ⚠️ Danger: `DELAYED_DURABILITY = FORCED` makes **every** commit return before its log record reaches disk. A crash, failover or even a clean shutdown without `sys.sp_flush_log` loses transactions the application was told were committed. Use `ALLOWED` plus `COMMIT WITH (DELAYED_DURABILITY = ON)` only for data you can rebuild.

> ⚠️ Danger: `WITH (NOLOCK)` / `READ UNCOMMITTED` is not a performance setting. It can return rows twice, skip rows or read rolled-back data. Turn on RCSI instead. See the gotchas in the [command file](../sqlserver.md).

### C.8 High availability and replication settings

These are set on the **availability group** (AG) and its replicas. An AG is a set of databases that fail over together, with one primary and up to eight secondaries.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Always On enabled (`hadr.hadrenabled` on Linux; Configuration Manager on Windows) | Turns on the AG feature for the instance | 0/1 | `0` | `1` on AG nodes | restart | Whether AGs can be created | Building an AG | — |
| `AVAILABILITY_MODE` | Synchronous or asynchronous commit | `SYNCHRONOUS_COMMIT` / `ASYNCHRONOUS_COMMIT` / `CONFIGURATION_ONLY` | Required at create | Sync inside a data centre; async across regions | dynamic (`ALTER AVAILABILITY GROUP`) | Commit latency (`HADR_SYNC_COMMIT` waits), RPO | DR replicas far away | Sync adds network round trip to each commit |
| `FAILOVER_MODE` | Automatic or manual failover | `AUTOMATIC` / `MANUAL` / `EXTERNAL` (Linux) | Required at create | Automatic between sync replicas | dynamic | RTO | — | Needs sync commit |
| `SEEDING_MODE` | How new replicas get the data | `AUTOMATIC` / `MANUAL` | `MANUAL` | `AUTOMATIC` for small/medium DBs; backup/restore for very large ones | dynamic | Network load during seeding | Adding replicas | Seeding streams the whole database |
| `REQUIRED_SYNCHRONIZED_SECONDARIES_TO_COMMIT` (2017+) | Minimum sync secondaries for a commit | count | `0` | `0`, or `1` when zero data loss matters more than availability | dynamic | Primary stops accepting writes if too few secondaries | Strict RPO = 0 | Writes stall when secondaries are down |
| `SESSION_TIMEOUT` | Ping timeout between replicas | seconds | `10` | `10` | dynamic | False disconnects | Flaky networks | Higher means slower detection |
| `HEALTH_CHECK_TIMEOUT` | Time before the cluster treats the instance as unhealthy | ms | `30000` | `30000` | dynamic | Failover sensitivity | Busy servers with false failovers | Slower detection |
| `FAILURE_CONDITION_LEVEL` | Which health events trigger failover | 1–5 | `3` | `3` | dynamic | Failover sensitivity | Rare | Higher is more trigger-happy |
| `DB_FAILOVER` | Fail over when a database (not the instance) goes offline | ON/OFF | `OFF` | `ON` | dynamic | Database-level health | Most AGs | Extra failovers |
| `SECONDARY_ROLE (ALLOW_CONNECTIONS = ...)` | Readable secondary | `NO` / `READ_ONLY` / `ALL` | `NO` | `READ_ONLY` + read-only routing | dynamic | Read scale-out | Reporting off the primary | Licence: readable secondaries must be licensed |
| `BACKUP_PRIORITY` / `AUTOMATED_BACKUP_PREFERENCE` | Where backups run | 0–100 / `PRIMARY`, `SECONDARY_ONLY`, `SECONDARY`, `NONE` | `50` / `SECONDARY` | Back up on a secondary | dynamic | Primary I/O | Large databases | Only copy-only full backups on secondaries |

```sql
-- C.8 change replica settings
ALTER AVAILABILITY GROUP [<ag>] SET (DB_FAILOVER = ON);
ALTER AVAILABILITY GROUP [<ag>] MODIFY REPLICA ON N'<replica>'
  WITH (SECONDARY_ROLE (ALLOW_CONNECTIONS = READ_ONLY));
```

```bash
# Linux: enable the AG feature (restart)
sudo /opt/mssql/bin/mssql-conf set hadr.hadrenabled 1
sudo systemctl restart mssql-server
```

### C.9 Network and TLS

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| TCP port | Listening port | port | `1433` (default instance); dynamic port for named instances | Fixed port for every instance | restart | Firewall rules, Browser service | Named instances | — |
| Force Encryption (Windows) / `network.forceencryption` (Linux) | Refuse unencrypted connections | 0/1 | `0` | `1` with a CA-signed certificate | restart | Client compatibility | Day one in production | Clients need the right certificate trust |
| Force Strict Encryption (2022+) | TDS 8.0: TLS before any TDS traffic; allows TLS 1.3 | 0/1 | `0` | `1` when all clients support `Encrypt=Strict` | restart | Older drivers cannot connect | Zero-trust networks | Needs recent drivers |
| `network.tlscert`, `network.tlskey`, `network.tlsprotocols` (Linux) | Certificate files and allowed TLS versions | path / list | Not set | Set all three | restart | Encryption | Day one | — |
| Azure SQL **minimal TLS version** | Lowest TLS version accepted | `1.2` / `1.3` | `1.2` (TLS 1.0/1.1 retired in 2025 ⚠️ VERIFY exact date) | `1.2` or `1.3` | managed-service only | Old clients | Day one | — |
| Azure SQL **connection policy** | `Redirect` (client connects to the node directly) or `Proxy` (all traffic through the gateway) | `Default` / `Redirect` / `Proxy` | `Default` (Redirect inside Azure, Proxy from outside) | `Redirect`, and open outbound ports 11000–11999 ⚠️ VERIFY | managed-service only | Latency and throughput | Chatty apps inside Azure | Redirect needs the extra port range open |
| RDS `rds.force_ssl` | Force TLS for every connection | 0/1 | `0` ⚠️ VERIFY (may differ by engine version) | `1` | managed-service only (static parameter: reboot) | Client compatibility | Day one | — |

```bash
# Linux TLS
sudo /opt/mssql/bin/mssql-conf set network.tlscert /etc/ssl/certs/<cert>.pem
sudo /opt/mssql/bin/mssql-conf set network.tlskey /etc/ssl/private/<key>.key
sudo /opt/mssql/bin/mssql-conf set network.tlsprotocols 1.2
sudo /opt/mssql/bin/mssql-conf set network.forceencryption 1
sudo systemctl restart mssql-server

# Azure SQL logical server
az sql server update -g <rg> -n <server> --minimal-tls-version 1.2
az sql server conn-policy update -g <rg> -s <server> --connection-type Redirect

# Amazon RDS
aws rds modify-db-parameter-group --db-parameter-group-name <pg> \
  --parameters "ParameterName=rds.force_ssl,ParameterValue=1,ApplyMethod=pending-reboot"
```

```sql
-- Who is connected without encryption?
SELECT session_id, client_net_address, encrypt_option, auth_scheme, protocol_version
FROM sys.dm_exec_connections WHERE encrypt_option = 'FALSE';
```

### C.10 Timeouts

Most timeouts in SQL Server live in the **client driver**, not the server. The server waits forever for locks unless told otherwise.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `SET LOCK_TIMEOUT` | How long a statement waits for a lock | ms | `-1` (wait forever) | Set in apps that prefer failing fast (e.g. `5000`) | session-level | Blocking chains vs errors (1222) | Interactive apps | App must handle error 1222 |
| `remote query timeout (s)` | Timeout for outgoing linked-server queries | seconds | `600` | Leave, or lower for interactive linked-server use | dynamic (RECONFIGURE) | Linked-server calls | Hanging linked-server calls | Too low kills long remote jobs |
| `query wait (s)` | How long a query waits for a memory grant | seconds | `-1` (= 25 × estimated query cost) | Leave `-1` | dynamic (RECONFIGURE) | `RESOURCE_SEMAPHORE` timeouts (error 8645) | Rarely | — |
| Client **Connect Timeout** (SqlClient) | Time allowed to open a connection | seconds | `15` | `15`–`30`; longer for Azure SQL serverless resume | session-level (connection string) | Failed logins during failover | Azure, AG failover | Longer waits on outages |
| Client **Command Timeout** (SqlClient `CommandTimeout`) | Time a command may run before the client cancels it (attention) | seconds | `30` | Per workload; reports longer | session-level | Cancelled queries; open transactions if the app does not roll back | Long reports | Cancels leave transactions open unless `SET XACT_ABORT ON` |
| `SET XACT_ABORT` | Roll back the whole transaction on most errors, including client timeouts | ON/OFF | `OFF` (but `ON` in natively compiled modules) | `ON` in stored procedures | session-level | Orphaned open transactions | Always | — |

```sql
SET XACT_ABORT ON;
SET LOCK_TIMEOUT 5000;   -- fail after 5 s instead of waiting forever
```

### C.11 Background jobs: statistics, checkpoint and cleanup

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `AUTO_CREATE_STATISTICS` | Create single-column stats when the optimizer needs them | ON/OFF | `ON` | `ON` | dynamic | Plan quality | Never off | — |
| `AUTO_UPDATE_STATISTICS` | Refresh stale stats before compiling | ON/OFF | `ON` (threshold shrinks with table size at compat ≥ 130) | `ON` | dynamic | Plan quality | — | Compile pauses on large tables |
| `AUTO_UPDATE_STATISTICS_ASYNC` | Compile with old stats; refresh in background | ON/OFF | `OFF` | `ON` for OLTP with large tables and tight latency (common practice) | dynamic | Compile waits | Timeouts during stats updates | One more run with old stats |
| `ASYNC_STATS_UPDATE_WAIT_AT_LOW_PRIORITY` (2022, DB-scoped) | Async stats update waits for the schema lock at low priority | ON/OFF | `OFF` | `ON` with async stats | dynamic | Blocking from stats updates | Busy OLTP | Stats may update later |
| Indirect checkpoint | See `TARGET_RECOVERY_TIME` in C.7 | — | — | — | — | — | — | — |
| Ghost cleanup | Background task that removes deleted (ghost) rows | — | Always on | Leave on | not configurable (managed) by setting; trace flag 661 disables it | Space reuse after deletes | Never | Disabling bloats tables |
| ADR version cleaner | Removes old versions from the PVS | — | Automatic | Leave | dynamic (`EXEC sys.sp_persistent_version_cleanup '<db>'` to run now) | PVS size | PVS grows after long transactions | — |
| SQL Server Agent | Scheduler for jobs (backups, maintenance) | — | Installed but off on Linux (`sqlagent.enabled`); Express has no Agent | On | restart (Linux) | Scheduled maintenance | Day one | — |

```sql
ALTER DATABASE <db> SET AUTO_UPDATE_STATISTICS_ASYNC ON;
ALTER DATABASE SCOPED CONFIGURATION SET ASYNC_STATS_UPDATE_WAIT_AT_LOW_PRIORITY = ON;  -- 2022+
```

### C.12 Logging and diagnostics

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Number of error logs | How many `ERRORLOG` files are kept | count | `6` (max 99) | `30`–`99` plus a nightly `sp_cycle_errorlog` (common practice) | dynamic (SSMS → *Configure SQL Server Error Logs*; Linux `errorlog.numerrorlogs` restart) | History for investigations | Day one | Disk space (small) |
| `default trace enabled` | Lightweight built-in trace (config changes, autogrow, etc.) | 0/1 | `1` | `1` | dynamic (RECONFIGURE) | Forensics | Never off | SQL Trace is deprecated; use Extended Events for new work |
| `system_health` XE session | Built-in Extended Events session: deadlocks, severe errors, long waits | — | Running | Leave running | dynamic | Deadlock graphs, error history | — | — |
| `blocked process threshold (s)` | Emits a blocked-process report when a block lasts this long | seconds (0 = off; 5–86,400) | `0` | `10`–`20`, captured by an XE session | dynamic (RECONFIGURE) | Blocking diagnostics | When blocking investigations start | Small overhead from the deadlock monitor |
| Login auditing (Windows registry / SSMS) | Writes failed/successful logins to the error log | none / failed / success / both | Failed logins only | Failed only; use SQL Server Audit for success | restart | Error log volume | Compliance | Successful-login logging floods the log |
| `AlwaysOn_health` XE session | AG state changes and errors | — | Created with the AG | Leave running | dynamic | AG diagnostics | — | — |

```sql
EXEC sp_configure 'blocked process threshold (s)', 15;  RECONFIGURE;
EXEC sp_cycle_errorlog;   -- start a new error log file (schedule nightly)
```

### C.13 Security options

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `xp_cmdshell` | Lets T-SQL run OS commands | 0/1 | `0` | `0` | dynamic (RECONFIGURE) | Attack surface | Avoid; use Agent job steps or PowerShell | Commands run as the service account |
| `clr enabled` | Allows user CLR assemblies | 0/1 | `0` | `0` unless an app needs CLR | dynamic (RECONFIGURE) | Attack surface | Apps with CLR code | — |
| `clr strict security` (2017+) | Treat every assembly as `UNSAFE`; require signing | 0/1 | `1` | `1` | dynamic (RECONFIGURE) | Assembly loading | Never off | — |
| `contained database authentication` | Allows users with passwords inside a database | 0/1 | `0` | `1` only for contained databases / contained AGs | dynamic (RECONFIGURE) | Login portability | Contained databases | Database owners can create logins-like users |
| `cross db ownership chaining` | Ownership chains across databases | 0/1 | `0` | `0` | dynamic (RECONFIGURE) | Privilege escalation risk | Never server-wide | — |
| `Ole Automation Procedures` | `sp_OA*` COM procedures | 0/1 | `0` | `0` | dynamic (RECONFIGURE) | Attack surface | Never | — |
| `Ad Hoc Distributed Queries` | `OPENROWSET`/`OPENDATASOURCE` with ad-hoc providers | 0/1 | `0` | `0` | dynamic (RECONFIGURE) | Attack surface | One-off imports, then off | — |
| `common criteria compliance enabled` | Common Criteria evaluation mode (replaces `c2 audit mode`) | 0/1 | `0` | `0` unless required | restart | Login statistics, overhead | Regulated environments | Overhead |
| `TRUSTWORTHY` (database) | Lets code in the database reach outside it with the owner's rights | ON/OFF | `OFF` (`ON` for `msdb`) | `OFF` | dynamic | Privilege escalation | Never; sign modules instead | See Danger |

```sql
-- Audit the surface area
SELECT name, value_in_use FROM sys.configurations
WHERE name IN ('xp_cmdshell','clr enabled','clr strict security','cross db ownership chaining',
               'Ole Automation Procedures','Ad Hoc Distributed Queries','contained database authentication',
               'remote admin connections');
SELECT name, is_trustworthy_on, SUSER_SNAME(owner_sid) AS owner FROM sys.databases;
```

> ⚠️ Danger: `TRUSTWORTHY ON` on a database owned by `sa` lets any user with `db_owner` (or the right module permissions) become `sysadmin`. Keep it `OFF` and use certificate-signed modules.

### C.14 Resource Governor and limits

**Resource Governor** classifies each new session into a **workload group**, and each group belongs to a **resource pool** with CPU, memory and I/O limits. Native (paid edition: Enterprise up to 2022; Enterprise and Standard in 2025). Not available in Azure SQL Database (it uses Resource Governor internally); available in MI.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Pool `MAX_CPU_PERCENT` | CPU share under contention | % | `100` | e.g. `30` for reports | dynamic (`ALTER RESOURCE GOVERNOR RECONFIGURE`) | CPU fairness | Noisy neighbours | Only applies under contention |
| Pool `CAP_CPU_PERCENT` | Hard CPU cap | % | `100` | Use sparingly | dynamic (RECONFIGURE of RG) | Absolute CPU limit | Chargeback, strict isolation | Idle CPU stays idle |
| Pool `MIN/MAX_MEMORY_PERCENT` | Memory for grants in the pool | % | `0` / `100` | Cap reporting pools | dynamic (RECONFIGURE of RG) | Memory grants | Big reports starve OLTP | Grant waits in the capped pool |
| Pool `MIN/MAX_IOPS_PER_VOLUME` | I/O per disk volume | IOPS | `0` (no limit) | Cap ETL pools | dynamic (RECONFIGURE of RG) | I/O fairness | ETL floods storage | — |
| Group `REQUEST_MAX_MEMORY_GRANT_PERCENT` | Largest grant one query may get | % of pool | `25` | `10`–`25` for reporting groups | dynamic (RECONFIGURE of RG) | Spills vs concurrency | Huge grants block others | Lower causes spills to tempdb |
| Group `MAX_DOP` | Parallelism cap for the group | count | `0` | e.g. `4` for reports | dynamic (RECONFIGURE of RG) | CPU | — | — |
| Group `REQUEST_MAX_CPU_TIME_SEC` | Raises an event (not a kill) when a request exceeds it | seconds | `0` (off) | Monitor long queries | dynamic (RECONFIGURE of RG) | Diagnostics | — | — |
| Group `GROUP_MAX_TEMPDB_DATA_MB` / `_PERCENT` (2025) | tempdb data space for the group | MB / % | Not set | Cap ad-hoc groups | dynamic (RECONFIGURE of RG) | tempdb full events | Shared servers | Queries over the limit fail (error 1138) |

```sql
-- C.14: put reporting logins in a capped pool
CREATE RESOURCE POOL rp_reports WITH (MAX_CPU_PERCENT = 30, MAX_MEMORY_PERCENT = 30);
CREATE WORKLOAD GROUP wg_reports WITH (REQUEST_MAX_MEMORY_GRANT_PERCENT = 15, MAX_DOP = 4)
  USING rp_reports;
GO
CREATE FUNCTION dbo.rg_classifier() RETURNS sysname WITH SCHEMABINDING AS
BEGIN
  RETURN CASE WHEN SUSER_SNAME() = N'<report_login>' THEN N'wg_reports' ELSE N'default' END;
END;
GO
ALTER RESOURCE GOVERNOR WITH (CLASSIFIER_FUNCTION = dbo.rg_classifier);  -- function lives in master
ALTER RESOURCE GOVERNOR RECONFIGURE;
```

### C.15 Database-scoped configurations

Set with `ALTER DATABASE SCOPED CONFIGURATION SET <name> = <value>;` in the target database. Scope is `dynamic`. Most also accept `FOR SECONDARY`. All work in Azure SQL Database. Many need a minimum compatibility level.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `MAXDOP` | Per-database MAXDOP | count | `0` (box); `8` (Azure SQL DB/MI new DBs) | See C.2 | dynamic | Parallelism | Mixed databases on one server | — |
| `LEGACY_CARDINALITY_ESTIMATION` | Use the pre-2014 cardinality estimator | ON/OFF | `OFF` | `OFF`; prefer per-query hints | dynamic | Plans | Regression after an upgrade, as a stop-gap | Loses newer estimator work |
| `PARAMETER_SNIFFING` | Use sniffed parameter values when compiling | ON/OFF | `ON` | `ON` | dynamic | Plan stability | Never globally; fix the few queries | `OFF` gives average plans for all |
| `QUERY_OPTIMIZER_HOTFIXES` | Enable optimizer fixes shipped after RTM | ON/OFF | `OFF` | `OFF`, or `ON` after testing | dynamic | Plans | When a CU fix is needed | Plan changes |
| `PARAMETER_SENSITIVE_PLAN_OPTIMIZATION` (PSP) | Several cached plans for one parameterized query (compat 160) | ON/OFF | `ON` | `ON` | dynamic | Parameter-sniffing issues | — | More plans in cache |
| `CE_FEEDBACK` (2022) | Fixes cardinality estimate model assumptions from feedback (compat 160) | ON/OFF | `ON` | `ON` | dynamic | Plans | — | Needs Query Store |
| `DOP_FEEDBACK` (2022) | Lowers DOP for queries that waste parallelism (compat 160) | ON/OFF | `OFF` in 2022; 2025/Azure default ⚠️ VERIFY | `ON` after testing | dynamic | CPU | CPU-bound servers | Needs Query Store |
| `MEMORY_GRANT_FEEDBACK_PERSISTENCE` / `_PERCENTILE_GRANT` (2022) | Keep grant feedback across restarts; smooth it | ON/OFF | `ON` / `ON` | `ON` | dynamic | Spills, grant waits | — | — |
| `OPTIMIZED_PLAN_FORCING` (2022) | Faster compile of forced plans | ON/OFF | `ON` | `ON` | dynamic | Compile CPU | — | — |
| `OPTIONAL_PARAMETER_OPTIMIZATION` (2025) | Better plans for `WHERE col = @p OR @p IS NULL` patterns (compat 170) | ON/OFF | ⚠️ VERIFY | Default | dynamic | Plans for "catch-all" queries | — | — |
| `TSQL_SCALAR_UDF_INLINING` | Inline scalar UDFs (compat 150) | ON/OFF | `ON` | `ON` | dynamic | CPU of UDF-heavy queries | Regression from inlining | — |
| `BATCH_MODE_ON_ROWSTORE` | Batch mode for rowstore tables (compat 150) | ON/OFF | `ON` | `ON` | dynamic | Analytic query CPU | — | Enterprise-only on the box product |
| `LAST_QUERY_PLAN_STATS` | Keep the last actual plan (`sys.dm_exec_query_plan_stats`) | ON/OFF | `OFF` | `ON` while troubleshooting | dynamic | Diagnostics | Investigations | Small overhead |
| `LIGHTWEIGHT_QUERY_PROFILING` | Low-overhead profiling for live query stats | ON/OFF | `ON` | `ON` | dynamic | Diagnostics | — | — |
| `IDENTITY_CACHE` | Cache identity values | ON/OFF | `ON` | `ON`; `OFF` only if gaps after restart are unacceptable | dynamic | Insert speed vs gaps | Gap-sensitive apps | Slower inserts when `OFF` |
| `ELEVATE_ONLINE` / `ELEVATE_RESUMABLE` | Make index operations online / resumable by default | `OFF` / `WHEN_SUPPORTED` / `FAIL_UNSUPPORTED` | `OFF` | `WHEN_SUPPORTED` on 24×7 systems | dynamic | Blocking during DDL | 24×7 OLTP | Enterprise-only online operations on the box product |
| `ACCELERATED_PLAN_FORCING` | Faster plan forcing (2019) | ON/OFF | `ON` | `ON` | dynamic | Compile CPU | — | — |

```sql
USE <db>;
ALTER DATABASE SCOPED CONFIGURATION SET MAXDOP = 8;
ALTER DATABASE SCOPED CONFIGURATION SET DOP_FEEDBACK = ON;          -- 2022+, compat 160
ALTER DATABASE SCOPED CONFIGURATION SET ELEVATE_ONLINE = WHEN_SUPPORTED;
ALTER DATABASE SCOPED CONFIGURATION CLEAR PROCEDURE_CACHE;          -- clears this DB's plans only
SELECT name, value, value_for_secondary, is_value_default FROM sys.database_scoped_configurations;
```

**Linux `mssql-conf` keys** (all `restart`; see B for install): `memory.memorylimitmb`, `network.tcpport`, `network.tlscert` / `tlskey` / `tlsprotocols` / `forceencryption`, `filelocation.defaultdatadir` / `defaultlogdir` / `defaultbackupdir`, `hadr.hadrenabled`, `sqlagent.enabled`, `errorlog.numerrorlogs`, `telemetry.customerfeedback`, and trace flags with `mssql-conf traceflag <n> on`.

**Managed-service settings.**

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Azure SQL DB PITR retention | Point-in-time restore window | days | `7` (1–35) | `14`–`35` for production | managed-service only | Restore window, backup storage cost | Day one | Storage cost |
| Azure SQL DB long-term retention (LTR) | Weekly/monthly/yearly full backups up to 10 years | ISO 8601 period | Off | Per compliance | managed-service only | Compliance | Regulated data | Storage cost |
| Azure SQL DB serverless auto-pause delay | Idle time before pausing (General Purpose) | minutes | `60` (15–10,080; `-1` disables) | `60` for dev/test | managed-service only | Cost, first-connection delay | Intermittent workloads | Resume takes time; client retry needed |
| Azure SQL DB backup storage redundancy | LRS / ZRS / GRS / GZRS | — | Geo-redundant | GRS for production | managed-service only | Geo-restore ability, cost | At create | Cost |
| RDS DB parameter group | `max server memory (MB)`, `max degree of parallelism`, `cost threshold for parallelism`, `optimize for ad hoc workloads`, `rds.force_ssl`, … | per parameter | Engine default group (read-only) | Create a custom group per engine version | managed-service only (`immediate` for dynamic, `pending-reboot` for static) | Same as on-premises | Day one | Default group cannot be edited |
| RDS option group | Native backup to S3 (`SQLSERVER_BACKUP_RESTORE`), `SQLSERVER_AUDIT`, `TDE`, SSIS/SSAS/SSRS | — | Default (empty) | Add only what you use | managed-service only | Features available | When a feature is needed | Some options cannot be removed once in use (TDE) |
| RDS backup retention | Automated backups and PITR | days | 0–35 (0 disables automated backups) | `7`–`35` | managed-service only | Restore window | Day one | Storage cost |

```bash
# Azure SQL Database
az sql db str-policy set -g <rg> -s <server> -n <db> --retention-days 14
az sql db update -g <rg> -s <server> -n <db> --compute-model Serverless --auto-pause-delay 60

# Amazon RDS: custom parameter group
aws rds create-db-parameter-group --db-parameter-group-name <pg> \
  --db-parameter-group-family sqlserver-se-16.0 --description "<desc>"
aws rds modify-db-parameter-group --db-parameter-group-name <pg> \
  --parameters "ParameterName='max degree of parallelism',ParameterValue=8,ApplyMethod=immediate" \
               "ParameterName='cost threshold for parallelism',ParameterValue=50,ApplyMethod=immediate"
```

### C.16 Deprecated and discontinued settings and features

| Item | Status | Use instead |
|---|---|---|
| `priority boost`, `lightweight pooling` | Deprecated / not recommended | Defaults (`0`) |
| `affinity mask`, `affinity I/O mask`, `affinity64 mask` | Deprecated | `ALTER SERVER CONFIGURATION SET PROCESS AFFINITY` |
| `remote access` | Deprecated | Linked servers with `sp_addlinkedserver` |
| `c2 audit mode` | Deprecated | `common criteria compliance enabled`, SQL Server Audit |
| Database mirroring | Deprecated (since 2012; still present in 2025) | Availability groups (Basic AG on Standard) |
| `text`, `ntext`, `image` types | Deprecated | `varchar(max)`, `nvarchar(max)`, `varbinary(max)` |
| SQL Trace / SQL Server Profiler (for the engine) | Deprecated | Extended Events |
| SQL Server Native Client (SNAC) | Removed from SQL Server 2022 setup | Microsoft OLE DB Driver (MSOLEDBSQL) / ODBC Driver 18 |
| Stretch Database | Deprecated in 2022, removed in 2025 | Archive tables, Azure Blob/Parquet with `CREATE EXTERNAL TABLE AS SELECT` |
| PolyBase Hadoop connectivity, scale-out groups | Removed in 2022 | PolyBase S3/ADLS object-storage connectors |
| Distributed Replay | Removed in 2022 | Query Store / Database Experimentation Assistant (retired) / third-party replay |
| SQL Server Big Data Clusters | Retired (support ended 2025-02-28) | Azure / Fabric analytics |
| Web edition | Discontinued in 2025 | Standard, or Express for small sites |
| Trace flags 1117 / 1118 | No effect for tempdb since 2016 (behaviour is default) | `AUTOGROW_ALL_FILES` / `MIXED_PAGE_ALLOCATION` database options |

> ⚠️ Danger: trace flag `610` (minimally logged inserts into indexed tables) changed meaning across versions and is no longer needed since 2016, where the behaviour is built in. Do not copy old "bulk-load tuning" scripts that turn it on.

**Official docs:** [Server configuration options](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/server-configuration-options-sql-server) · [Server memory configuration options](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/server-memory-server-configuration-options) · [Configure max degree of parallelism](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/configure-the-max-degree-of-parallelism-server-configuration-option) · [Cost threshold for parallelism](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/configure-the-cost-threshold-for-parallelism-server-configuration-option) · [Max worker threads](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/configure-the-max-worker-threads-server-configuration-option) · [tempdb database](https://learn.microsoft.com/en-us/sql/relational-databases/databases/tempdb-database) · [Optimized locking](https://learn.microsoft.com/en-us/sql/relational-databases/performance/optimized-locking) · [ALTER DATABASE SCOPED CONFIGURATION](https://learn.microsoft.com/en-us/sql/t-sql/statements/alter-database-scoped-configuration-transact-sql) · [ALTER DATABASE SET options](https://learn.microsoft.com/en-us/sql/t-sql/statements/alter-database-transact-sql-set-options) · [Resource Governor](https://learn.microsoft.com/en-us/sql/relational-databases/resource-governor/resource-governor) · [Configure SQL Server on Linux with mssql-conf](https://learn.microsoft.com/en-us/sql/linux/sql-server-linux-configure-mssql-conf) · [RDS for SQL Server parameters](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/SQLServer.Concepts.General.FeatureSupport.html)

## D. Connection Management & Pooling

### D.1 The connection model

- SQL Server runs as **one process** with its own scheduler (SQLOS). A connection is a **session** (`session_id`) plus some memory. It is not an OS process.
- Work runs as **requests** (`sys.dm_exec_requests`) on **workers** (C.4). An idle session uses no worker.
- Because of this, a few thousand idle connections are fine. The real limits are workers (`THREADPOOL` waits), memory per connection, and in Azure SQL Database the per-tier session and worker limits.
- **Pooling is done in the client driver.** There is no server-side pooler like PgBouncer. Each distinct connection string gets its own pool.

### D.2 Client-side pooling

| Driver / pool | Pooling | Key settings and defaults | Notes |
|---|---|---|---|
| Microsoft.Data.SqlClient (.NET) | On by default | `Max Pool Size=100`, `Min Pool Size=0` ⚠️ VERIFY, `Connect Timeout=15`, `Pooling=true` | One pool per connection string **and** per Windows identity. `sp_reset_connection` runs when a pooled connection is reused |
| JDBC (mssql-jdbc) + HikariCP | HikariCP pools; the driver itself does not | HikariCP `maximumPoolSize=10` ⚠️ VERIFY, `connectionTimeout=30000` ms | Size the pool near `CPU cores × 2` per app instance as a first guess (common practice) |
| ODBC Driver 18 | Driver-manager pooling (Windows ODBC, unixODBC) | Off by default on unixODBC | `Encrypt=yes` is the default from Driver 18 |
| pyodbc / SQLAlchemy | SQLAlchemy `QueuePool` | `pool_size=5`, `max_overflow=10` | Set `pool_pre_ping=True` for Azure idle timeouts |
| RDS Proxy | Managed pool in front of RDS for SQL Server | Max connections as % of the instance limit | External to the engine; check engine-version support. Managed-service only |

**Connection-string options that matter**

| Option | What it does | When to use |
|---|---|---|
| `MultiSubnetFailover=True` | Tries all listener IPs in parallel | Every AG listener and failover-group connection |
| `ApplicationIntent=ReadOnly` | Asks for a readable secondary through read-only routing | Reports on AG secondaries; Azure SQL Business Critical / Hyperscale read replicas |
| `ConnectRetryCount` / `ConnectRetryInterval` | Idle connection resiliency: silently reconnects a broken idle connection | Azure SQL; defaults `1` and `10` s in SqlClient |
| `Encrypt=True` / `Strict`, `TrustServerCertificate=False` | TLS. SqlClient 4.0+, JDBC 10.2+ and ODBC 18 default to `Encrypt=true` | Always; fix certificates instead of trusting blindly |
| `Application Name=<app>` | Shows in `sys.dm_exec_sessions.program_name` | Always: makes monitoring and Resource Governor classification easy |
| `Max Pool Size`, `Min Pool Size` | Pool bounds | Match the pool to the database's real capacity |

```text
Server=tcp:<listener>,1433;Database=<db>;Authentication=Active Directory Default;
Encrypt=True;MultiSubnetFailover=True;ApplicationIntent=ReadWrite;
Application Name=<app>;Max Pool Size=100;Connect Timeout=30;ConnectRetryCount=3;
```

### D.3 Azure SQL connectivity and transient errors

- **Gateway and connection policy.** Clients first reach a regional **gateway**. With `Redirect` they then talk straight to the database node (lower latency); with `Proxy` all traffic stays on the gateway. See C.9 for the setting.
- **Transient faults** happen during reconfigurations (scaling, patching, failover). Every app must **retry** with back-off. Common error numbers:

| Error | Meaning | Action |
|---|---|---|
| `40613` | Database not currently available | Retry with back-off |
| `40197` | Service error while processing (often a reconfiguration) | Retry |
| `40501` | Service is busy (throttling) | Retry after ≥ 10 s |
| `10928` / `10929` | Resource limit reached (workers/sessions) | Reduce concurrency; scale up |
| `49918` / `49919` / `49920` | Too many operations in progress | Retry later |
| `4060`, `18456` (right after scale) | Login failed during reconfiguration | Retry |

- SqlClient has a built-in **configurable retry logic** (`SqlRetryLogicBaseProvider`). Entity Framework Core has `EnableRetryOnFailure()`.
- Serverless databases that are **paused** take time to resume on the first login. Use a longer connect timeout and a retry.

### D.4 Watching connections

```sql
-- Sessions by app and host
SELECT s.program_name, s.host_name, s.login_name, COUNT(*) AS sessions,
       SUM(CASE WHEN r.session_id IS NULL THEN 1 ELSE 0 END) AS idle
FROM sys.dm_exec_sessions s
LEFT JOIN sys.dm_exec_requests r ON r.session_id = s.session_id
WHERE s.is_user_process = 1
GROUP BY s.program_name, s.host_name, s.login_name
ORDER BY sessions DESC;

-- Open transactions left by sleeping sessions (a classic pool bug)
SELECT s.session_id, s.program_name, s.last_request_end_time, t.transaction_begin_time
FROM sys.dm_exec_sessions s
JOIN sys.dm_tran_session_transactions st ON st.session_id = s.session_id
JOIN sys.dm_tran_active_transactions t ON t.transaction_id = st.transaction_id
WHERE s.status = 'sleeping';
```

Signs of trouble:

- `THREADPOOL` waits: too many concurrent requests (often blocking).
- Logins per second far above zero in `SQLServer:General Statistics`: pooling is off or broken.
- Sleeping sessions with open transactions: the app forgot to commit, or a command timeout fired without `XACT_ABORT`.

**Official docs:** [SqlClient connection pooling](https://learn.microsoft.com/en-us/sql/connect/ado-net/sql-server-connection-pooling) · [Troubleshoot transient connection errors (Azure SQL)](https://learn.microsoft.com/en-us/azure/azure-sql/database/troubleshoot-common-connectivity-issues) · [Connectivity architecture](https://learn.microsoft.com/en-us/azure/azure-sql/database/connectivity-architecture) · [Listener and MultiSubnetFailover](https://learn.microsoft.com/en-us/sql/database-engine/availability-groups/windows/listeners-client-connectivity-application-failover) · [RDS Proxy](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.html)

## E. Caching & Resource Optimization

### E.1 What sits in memory

| Cache | What it holds | How to watch it | How to influence it |
|---|---|---|---|
| **Buffer pool** | 8 KB data and index pages | `sys.dm_os_buffer_descriptors`, `Page life expectancy`, `Buffer cache hit ratio` | `max server memory`, compression, better indexes, fewer scans |
| **Plan cache** | Compiled plans | `sys.dm_exec_cached_plans`, `sys.dm_exec_query_stats` | Parameterized queries, `optimize for ad hoc workloads`, Query Store |
| **Memory grants** | Workspace memory for sorts and hashes | `sys.dm_exec_query_memory_grants`, `RESOURCE_SEMAPHORE` waits | Indexes that avoid sorts, accurate stats, grant feedback, RG caps |
| **Lock memory** | Lock structures | `OBJECTSTORE_LOCK_MANAGER` clerk | Optimized locking (2025), fewer row locks, shorter transactions |
| **Column store object pool** | Columnstore segments | `CACHESTORE_COLUMNSTOREOBJECTPOOL` clerk | Fewer columns read |
| **In-Memory OLTP** | Memory-optimized tables | `MEMORYCLERK_XTP`, `sys.dm_db_xtp_table_memory_stats` | Resource pool binding |

```sql
-- Who uses memory? (top clerks)
SELECT TOP (10) type, SUM(pages_kb)/1024 AS mb
FROM sys.dm_os_memory_clerks GROUP BY type ORDER BY mb DESC;

-- Buffer pool by database
SELECT DB_NAME(database_id) AS db, COUNT(*) * 8 / 1024 AS mb
FROM sys.dm_os_buffer_descriptors GROUP BY database_id ORDER BY mb DESC;

-- Single-use plans wasting cache
SELECT objtype, COUNT(*) AS plans, SUM(CAST(size_in_bytes AS bigint))/1024/1024 AS mb
FROM sys.dm_exec_cached_plans WHERE usecounts = 1 GROUP BY objtype ORDER BY mb DESC;
```

### E.2 Page life expectancy (PLE)

**PLE** is how long (seconds) a page stays in the buffer pool. The old "300 seconds" rule is from small-memory days. Instead:

- Watch the **trend** per NUMA node (`SQLServer:Buffer Node`), not one number.
- A sudden drop means a big scan or a memory-grant spike pushed pages out.
- Check together with `Lazy writes/sec` and read latency.

### E.3 Ways to fit more in memory

1. **Row and page compression** (Native, all editions since 2016 SP1). Pages stay compressed in the buffer pool, so more data fits. Estimate first with `sp_estimate_data_compression_savings`.
2. **Columnstore** for analytic tables: 5–10× smaller is common, and batch mode is faster.
3. **Drop unused indexes** (H.6): every index competes for buffer pool space.
4. **Right data types**: `int` instead of `bigint`, `date` instead of `datetime2`, `varchar` instead of `nvarchar` when Unicode is not needed (or a UTF-8 collation, 2019+).
5. **Buffer pool extension** (C.1) or **hybrid buffer pool** (2019+, persistent memory on Windows/Linux) only on special hardware.

```sql
EXEC sp_estimate_data_compression_savings @schema_name = '<schema>', @object_name = '<table>',
     @index_id = NULL, @partition_number = NULL, @data_compression = 'PAGE';
ALTER INDEX ALL ON <schema>.<table> REBUILD WITH (DATA_COMPRESSION = PAGE, ONLINE = ON);
```

### E.4 In-Memory OLTP

**Memory-optimized tables** live entirely in memory with a lock-free and latch-free design. **Natively compiled procedures** turn T-SQL into machine code.

- Good for: very hot insert paths, session state, staging tables (`SCHEMA_ONLY` tables are not logged at all), and table variables that churn tempdb.
- Needs a `MEMORY_OPTIMIZED_DATA` filegroup. Bind the database to a resource pool to cap its memory.
- Native in all editions since 2016 SP1 (Express and Standard have memory quotas). Azure SQL Database supports it only in Premium/Business Critical.
- Limits: some T-SQL is unsupported; data size is limited by memory.

```sql
ALTER DATABASE <db> ADD FILEGROUP imoltp CONTAINS MEMORY_OPTIMIZED_DATA;
ALTER DATABASE <db> ADD FILE (NAME = imoltp1, FILENAME = '<path>/imoltp1') TO FILEGROUP imoltp;
CREATE TABLE dbo.<session_cache> (
  id int NOT NULL PRIMARY KEY NONCLUSTERED HASH WITH (BUCKET_COUNT = 1000000),
  payload varbinary(4000) NULL
) WITH (MEMORY_OPTIMIZED = ON, DURABILITY = SCHEMA_ONLY);
```

### E.5 Application-side caching

SQL Server has no built-in result cache for user queries. Put read-heavy, rarely changing data in an application cache (Redis, Azure Cache for Redis, ElastiCache). Use **readable secondaries** (G.3) to offload reads that must be fresh-ish.

**Official docs:** [Memory management architecture](https://learn.microsoft.com/en-us/sql/relational-databases/memory-management-architecture-guide) · [Data compression](https://learn.microsoft.com/en-us/sql/relational-databases/data-compression/data-compression) · [In-Memory OLTP overview](https://learn.microsoft.com/en-us/sql/relational-databases/in-memory-oltp/overview-and-usage-scenarios) · [Buffer pool extension](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/buffer-pool-extension) · [Hybrid buffer pool](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/hybrid-buffer-pool)

## F. Performance Tuning

### F.1 Method: waits first

SQL Server records why every worker waited (**wait statistics**). Start there, then go to queries.

1. Snapshot `sys.dm_os_wait_stats` twice, a few minutes apart, and compare (the numbers are cumulative since start).
2. Find the top waits, ignoring benign background waits.
3. Use Query Store to find the queries behind those waits.
4. Fix the query, index or setting. Measure again.

```sql
-- Top waits since startup, minus common benign ones
SELECT TOP (15) wait_type, wait_time_ms/1000 AS wait_s, waiting_tasks_count,
       signal_wait_time_ms/1000 AS signal_s
FROM sys.dm_os_wait_stats
WHERE wait_type NOT IN ('SLEEP_TASK','LAZYWRITER_SLEEP','SQLTRACE_BUFFER_FLUSH','XE_TIMER_EVENT',
  'XE_DISPATCHER_WAIT','REQUEST_FOR_DEADLOCK_SEARCH','LOGMGR_QUEUE','CHECKPOINT_QUEUE',
  'BROKER_TO_FLUSH','BROKER_TASK_STOP','SLEEP_SYSTEMTASK','DIRTY_PAGE_POLL','HADR_FILESTREAM_IOMGR_IOCOMPLETION',
  'SP_SERVER_DIAGNOSTICS_SLEEP','QDS_PERSIST_TASK_MAIN_LOOP_SLEEP','QDS_ASYNC_QUEUE','WAITFOR',
  'SOS_WORK_DISPATCHER','ONDEMAND_TASK_QUEUE','FT_IFTS_SCHEDULER_IDLE_WAIT')
ORDER BY wait_time_ms DESC;
-- Azure SQL Database: use sys.dm_db_wait_stats (database scope)
```

### F.2 Common waits and what they mean

| Wait | Usually means | First things to check |
|---|---|---|
| `PAGEIOLATCH_SH/EX` | Reading data pages from disk | Missing indexes, scans, memory too small, slow storage (`sys.dm_io_virtual_file_stats`) |
| `WRITELOG` | Waiting for log flush on commit | Log on slow disk, many tiny commits (batch them), AG sync commit |
| `LCK_M_*` | Blocking | Long transactions, missing indexes on `UPDATE`/`DELETE` predicates; RCSI; optimized locking |
| `LCK_M_S_XACT_READ` / `_MODIFY` (2025) | Waiting on a transaction-ID lock (optimized locking) | Same as blocking |
| `CXPACKET` / `CXCONSUMER` | Parallel query threads waiting for each other | MAXDOP and cost threshold (C.2), skewed data, bad estimates |
| `SOS_SCHEDULER_YIELD` | CPU pressure | Expensive queries, scans, scalar UDFs |
| `THREADPOOL` | No free workers | Blocking chains, too much parallelism; use the DAC |
| `RESOURCE_SEMAPHORE` | Waiting for a memory grant | Huge grants (bad estimates), too many big queries at once |
| `PAGELATCH_UP/EX` on tempdb | Allocation or metadata contention | tempdb files (C.5), memory-optimized metadata |
| `PAGELATCH_EX` on a user table | Last-page insert contention on an identity key | `OPTIMIZE_FOR_SEQUENTIAL_KEY = ON` (2019+) on the index |
| `HADR_SYNC_COMMIT` | Waiting for a sync AG secondary | Network and secondary log disk |
| `ASYNC_NETWORK_IO` | Client is slow to consume results | Row-by-row app processing, too much data returned |

### F.3 Query Store workflow

Query Store (C.6) keeps history, so you can compare "before" and "after".

1. In SSMS open **Query Store → Regressed Queries** or **Top Resource Consuming Queries**.
2. If a query has a good old plan and a bad new one, **force** the good plan.
3. If no plan is good, add a **Query Store hint** (2022+, and Azure SQL) without changing app code.
4. Fix the root cause later (index, stats, rewrite), then unforce.

```sql
-- Top CPU queries in the last 24 h
SELECT TOP (10) q.query_id, p.plan_id, SUM(rs.count_executions) AS execs,
       SUM(rs.avg_cpu_time * rs.count_executions)/1000 AS total_cpu_ms, MAX(qt.query_sql_text) AS sql_text
FROM sys.query_store_runtime_stats rs
JOIN sys.query_store_runtime_stats_interval i ON i.runtime_stats_interval_id = rs.runtime_stats_interval_id
JOIN sys.query_store_plan p ON p.plan_id = rs.plan_id
JOIN sys.query_store_query q ON q.query_id = p.query_id
JOIN sys.query_store_query_text qt ON qt.query_text_id = q.query_text_id
WHERE i.start_time > DATEADD(hour, -24, SYSUTCDATETIME())
GROUP BY q.query_id, p.plan_id ORDER BY total_cpu_ms DESC;

EXEC sys.sp_query_store_force_plan   @query_id = <qid>, @plan_id = <pid>;
EXEC sys.sp_query_store_unforce_plan @query_id = <qid>, @plan_id = <pid>;
EXEC sys.sp_query_store_set_hints    @query_id = <qid>, @query_hints = N'OPTION (MAXDOP 2, RECOMPILE)';  -- 2022+
EXEC sys.sp_query_store_clear_hints  @query_id = <qid>;
```

### F.4 Intelligent Query Processing (IQP)

IQP is a family of automatic optimizer improvements. Most turn on with the **compatibility level** and need no code change.

| Feature | Compat level | What it fixes |
|---|---|---|
| Adaptive joins, interleaved execution, batch-mode memory grant feedback | 140 (2017) | Wrong join type, bad estimates for multi-statement TVFs, spills |
| Row-mode memory grant feedback, batch mode on rowstore, scalar UDF inlining, table variable deferred compilation, approximate `COUNT DISTINCT` | 150 (2019) | Spills, slow UDFs, table-variable estimates of 1 row |
| Parameter Sensitive Plan optimization (PSP), DOP feedback, CE feedback, grant feedback persistence and percentile, optimized plan forcing | 160 (2022) | Parameter sniffing, over-parallel queries, recurring estimate errors |
| Optional parameter plan optimization, CE feedback for expressions, optimized `sp_executesql` compiles | 170 (2025) | Catch-all `@p IS NULL OR col = @p` queries, compile storms |

Feedback features store what they learned in **Query Store**, so keep it on. Turn individual features off with database-scoped configuration (C.15) or `USE HINT('DISABLE_…')`, not by lowering the compatibility level.

### F.5 Indexing in practice

(Syntax for `CREATE INDEX` is in the [command file](../sqlserver.md).)

- Every table should have a **clustered index**, usually on a narrow, ever-increasing key.
- Add **nonclustered** indexes for frequent `WHERE`, `JOIN` and `ORDER BY` columns; use `INCLUDE` to cover queries.
- Use **filtered indexes** for small hot subsets (`WHERE status = 'open'`).
- Use **columnstore** for large scans and aggregates. A nonclustered columnstore on an OLTP table enables real-time analytics.
- Treat **missing-index DMVs** as hints, not orders. They ignore existing indexes and column order.
- Check usage before adding more (H.6).

```sql
-- Missing-index suggestions, highest estimated benefit first
SELECT TOP (20) d.statement, d.equality_columns, d.inequality_columns, d.included_columns,
       s.user_seeks, s.avg_user_impact, s.avg_total_user_cost
FROM sys.dm_db_missing_index_details d
JOIN sys.dm_db_missing_index_groups g ON g.index_handle = d.index_handle
JOIN sys.dm_db_missing_index_group_stats s ON s.group_handle = g.index_group_handle
ORDER BY s.user_seeks * s.avg_user_impact * s.avg_total_user_cost DESC;
```

### F.6 Statistics

The optimizer estimates row counts from **statistics** (histograms of up to 200 steps).

- Auto-update triggers after a dynamic threshold of changes (about √(1000 × rows) for large tables at compat ≥ 130).
- For large tables with skew, schedule `UPDATE STATISTICS … WITH FULLSCAN` or a higher sample on key columns.
- Use `PERSIST_SAMPLE_PERCENT = ON` so auto-updates keep your sample rate.
- Check when stats were last updated:

```sql
SELECT OBJECT_NAME(s.object_id) AS tbl, s.name, sp.last_updated, sp.rows, sp.rows_sampled, sp.modification_counter
FROM sys.stats s CROSS APPLY sys.dm_db_stats_properties(s.object_id, s.stats_id) sp
WHERE OBJECTPROPERTY(s.object_id, 'IsUserTable') = 1
ORDER BY sp.modification_counter DESC;

UPDATE STATISTICS <schema>.<table> WITH FULLSCAN, PERSIST_SAMPLE_PERCENT = ON;
```

### F.7 Parameter sniffing

The first parameter values used to compile a plan shape the plan for everyone. If one customer has 10 rows and another has 10 million, one plan cannot fit both.

Fixes, from least to most drastic:

1. Compat level 160+ (PSP optimization creates plan variants automatically).
2. `OPTION (RECOMPILE)` on the statement (costs compile CPU each run).
3. `OPTION (OPTIMIZE FOR (@p = <value>))` or `OPTIMIZE FOR UNKNOWN`.
4. Force a good plan in Query Store.
5. Split into separate procedures for small and large cases.

### F.8 Storage and log speed

```sql
-- Latency per file since startup
SELECT DB_NAME(vfs.database_id) AS db, mf.physical_name,
       vfs.io_stall_read_ms / NULLIF(vfs.num_of_reads, 0)  AS avg_read_ms,
       vfs.io_stall_write_ms / NULLIF(vfs.num_of_writes, 0) AS avg_write_ms
FROM sys.dm_io_virtual_file_stats(NULL, NULL) vfs
JOIN sys.master_files mf ON mf.database_id = vfs.database_id AND mf.file_id = vfs.file_id
ORDER BY avg_write_ms DESC;
```

- Log writes should be a few ms or less. Data reads under about 10–20 ms on SSD storage (common practice).
- Put the log on low-latency storage. Separate files only help when the volumes are really separate.
- On Linux, use the `mssql` **tuned** profile and XFS or ext4 (see B).
- On Azure VMs, use Premium SSD v2 or Ultra Disk for the log and turn on read caching only for data disks.

**Official docs:** [Wait types](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-os-wait-stats-transact-sql) · [Monitor performance with Query Store](https://learn.microsoft.com/en-us/sql/relational-databases/performance/monitoring-performance-by-using-the-query-store) · [Query Store best practices](https://learn.microsoft.com/en-us/sql/relational-databases/performance/best-practice-with-the-query-store) · [Query Store hints](https://learn.microsoft.com/en-us/sql/relational-databases/performance/query-store-hints) · [Intelligent query processing](https://learn.microsoft.com/en-us/sql/relational-databases/performance/intelligent-query-processing) · [Index architecture and design guide](https://learn.microsoft.com/en-us/sql/relational-databases/sql-server-index-design-guide) · [Statistics](https://learn.microsoft.com/en-us/sql/relational-databases/statistics/statistics)

## G. Scalability & High Availability

Two words first. **RPO** (recovery point objective) is how much data you can afford to lose, measured in time. **RTO** (recovery time objective) is how long you can afford to be down. Pick these numbers with the business before you pick a feature.

### G.1 Scale up before you scale out

SQL Server scales **up** very well: more cores, more memory, faster storage. Scaling **out** writes across many servers is not built in. The usual path is:

1. Fix queries and indexes (F). This is almost always the cheapest win.
2. Scale up (bigger VM, more memory, faster log disk). Watch edition limits (A.12): Standard 2025 tops out at the lesser of 4 sockets or 32 cores and 256 GB buffer pool.
3. Move reads off the primary: readable secondaries (G.3), Azure read scale-out, or reporting copies.
4. Split the data: partition big tables inside one database (G.6), or shard across databases in the application.

### G.2 High-availability and disaster-recovery options

| Option | Label | What it protects | Readable copy? | Typical RPO / RTO | Notes |
|---|---|---|---|---|---|
| Always On availability group (AG) | Native (paid edition / license): Enterprise | Server, storage and site failure; per group of databases | Yes (Enterprise) | Sync: RPO 0, RTO seconds; async: RPO seconds | Up to 8 secondaries (5 synchronous in 2019+). Needs a cluster manager: WSFC on Windows, Pacemaker on Linux, or `CLUSTER_TYPE = NONE` for read scale only (no automatic failover) |
| Basic availability group | Native: Standard edition | One database, two replicas | No | RPO 0 (sync), RTO seconds | 2 replicas, 1 database per AG; no backups or reads on the secondary |
| Contained AG (2022+) | Native (paid edition / license): Enterprise | Same as AG, plus logins, Agent jobs and users travel with the group | Yes | As AG | Has its own `master` and `msdb` inside the group |
| Distributed AG | Native (paid edition / license): Enterprise | An AG of two AGs, usually across regions or for migrations | Yes (on the second AG) | Async across sites | Good for cross-region DR and low-downtime upgrades |
| Failover cluster instance (FCI) | Native: Standard (2 nodes) and Enterprise | Server failure; whole instance moves | No | RPO 0, RTO 30 s to minutes (instance restart + recovery) | Needs shared storage (SAN, S2D, SMB, or Azure shared disks). Storage is a single point of failure |
| Log shipping | Native | Site failure, human error (with a restore delay) | Yes, in `STANDBY` mode between restores | RPO = backup interval (minutes); RTO = manual | Simple, cheap, works across versions upward |
| Transactional replication | Native | Copies selected tables, not a full HA solution | Yes (subscriber is writable) | Seconds | Use for reporting copies and data distribution, not failover |
| Database mirroring | Native, **deprecated since 2012** | — | — | — | Do not use for new work; use AGs |
| Azure SQL Database built-in HA | Managed-service only | Node and (with zone redundancy) zone failure | Business Critical and Premium: one free read replica; Hyperscale: HA replicas | RPO 0, RTO seconds | Always on, nothing to configure except zone redundancy |
| Azure active geo-replication | Managed-service only | Region failure, per database | Yes | Async, RPO usually under 5 s | Up to four geo-secondaries per database |
| Azure failover groups | Managed-service only | Region failure, group of databases (SQL DB) or whole instance (MI) | Yes, via the read-only listener | Async | Stable listener names; customer-managed failover is recommended; Microsoft-managed grace period is at least 1 hour |
| Managed Instance link | Managed-service only | SQL Server on-premises/VM ↔ Azure SQL MI, using distributed AG technology | Yes | Async (near real time) | DR in Azure for on-premises SQL Server, or online migration |
| Amazon RDS Multi-AZ | Managed-service only | Node and AZ failure | No (standby is not readable) | RPO 0, RTO 1–2 min typical ⚠️ VERIFY | RDS picks database mirroring or AGs by version/edition (2019 Standard 15.00.4073.23+, 2022 and 2025 Standard use AGs) |
| Amazon RDS read replicas | Managed-service only: **Enterprise edition only** | Read scale; cross-region DR | Yes | Async | Single-AZ read replicas supported (2024) |

### G.3 Readable secondaries and read scale-out

A **readable secondary** is a replica that serves read-only queries. It takes reporting load off the primary.

- **On-premises / VM:** set `ALLOW_CONNECTIONS = READ_ONLY` (C.8), configure **read-only routing**, and connect with `ApplicationIntent=ReadOnly`.
- **Licensing:** a secondary that serves reads, backups or `DBCC CHECKDB` must be licensed. A passive secondary used only for failover is covered by Software Assurance (one free passive replica, plus one for DR in Azure).
- **Queries on secondaries run under snapshot isolation**, so the secondary keeps row versions in tempdb. Long reports on a secondary can make the **primary's** log grow if they hold back ghost cleanup.
- Data on an async secondary may lag. Check `sys.dm_hadr_database_replica_states` (`secondary_lag_seconds`, 2016+).
- **Azure SQL Database:** Premium, Business Critical and Hyperscale offer read scale-out. Add `ApplicationIntent=ReadOnly` to the connection string. Hyperscale adds **named replicas** (up to 30), each with its own size and up to 4 HA replicas.

```sql
-- G.3 read-only routing (run on the primary, once per replica)
ALTER AVAILABILITY GROUP [<ag>] MODIFY REPLICA ON N'<replica1>'
  WITH (SECONDARY_ROLE (READ_ONLY_ROUTING_URL = N'TCP://<replica1-fqdn>:1433'));
ALTER AVAILABILITY GROUP [<ag>] MODIFY REPLICA ON N'<replica1>'
  WITH (PRIMARY_ROLE (READ_ONLY_ROUTING_LIST = (N'<replica2>', N'<replica1>')));

-- How far behind is each secondary?
SELECT ar.replica_server_name, DB_NAME(drs.database_id) AS db,
       drs.synchronization_state_desc, drs.log_send_queue_size, drs.redo_queue_size,
       drs.secondary_lag_seconds
FROM sys.dm_hadr_database_replica_states drs
JOIN sys.availability_replicas ar ON ar.replica_id = drs.replica_id;
```

Client connection string: `Server=tcp:<listener>,1433;Database=<db>;ApplicationIntent=ReadOnly;MultiSubnetFailover=True;Encrypt=True`.

### G.4 Azure SQL service tiers and HA

| Tier | Storage model | HA design | Read scale | Max size (database) | Pick it when |
|---|---|---|---|---|---|
| General Purpose (vCore) / Basic, Standard (DTU) | Remote premium storage | One compute node; a new node attaches the storage on failure | No | 4 TB (SQL DB) | Most business apps; budget-friendly |
| Business Critical (vCore) / Premium (DTU) | Local SSD, four-node AG inside the service | Fast failover to a replica | One free read replica | 4 TB | Low latency, fast failover, In-Memory OLTP |
| Hyperscale (SQL DB only) | Page servers + log service, remote | 0–4 HA replicas (`--ha-replicas`) | HA replicas and named replicas | 128 TB | Large or fast-growing databases, fast restore, scale-out reads |

- **Zone redundancy** spreads replicas over availability zones. It is free on Business Critical and Premium and available on General Purpose and Hyperscale ⚠️ VERIFY current regional and pricing rules.
- Azure SQL Managed Instance tiers are General Purpose, Next-gen General Purpose and Business Critical. Instance size and storage limits depend on the tier and hardware.

```bash
# Hyperscale with two HA replicas and zone redundancy
az sql db create -g <rg> -s <server> -n <db> \
  --edition Hyperscale --family Gen5 --capacity 4 \
  --ha-replicas 2 --zone-redundant true

# Failover group for one database (customer-managed failover)
az sql failover-group create -g <rg> -s <primary-server> -n <fog-name> \
  --partner-server <secondary-server> --add-db <db> --failover-policy Manual
```

### G.5 Choosing by RPO and RTO

| Requirement | Self-managed | Azure SQL | Amazon RDS |
|---|---|---|---|
| RPO 0, RTO seconds, same site | Sync AG with automatic failover (Basic AG on Standard) | Built in (any tier); Business Critical for fastest failover | Multi-AZ |
| RPO seconds, region loss | Async AG replica or distributed AG in another region | Failover group or geo-replication | Cross-region read replica (Enterprise) or cross-region automated backups |
| RPO minutes, cheapest | Log shipping or log backups copied off-site | Geo-redundant backups (geo-restore) | Automated backups + snapshot copy to another region |
| Protection from "oops" (bad `DELETE`) | Log backups + point-in-time restore; delayed log shipping | PITR (1–35 days) | PITR (backup retention up to 35 days) |

> An AG or failover group copies mistakes instantly. **HA is not a backup.** Keep tested backups (K.1) for every option above.

### G.6 Partitioning

**Table partitioning** splits one table into ranges (often by date) inside one database. It is in every edition since 2016 SP1.

- It helps **maintenance** most: switch old data out in a metadata-only step, rebuild or compress one partition, put cold partitions on cheaper filegroups.
- It helps queries only when they filter on the partitioning column (**partition elimination**).
- Keep the number of partitions reasonable (hundreds, not tens of thousands), and align indexes with the partition scheme.

```sql
CREATE PARTITION FUNCTION pf_month (date) AS RANGE RIGHT
  FOR VALUES ('2026-01-01', '2026-02-01', '2026-03-01');
CREATE PARTITION SCHEME ps_month AS PARTITION pf_month ALL TO ([PRIMARY]);
-- Create the table or clustered index ON ps_month(<date_column>)

-- Remove the oldest month in one metadata step (2016+)
TRUNCATE TABLE <schema>.<table> WITH (PARTITIONS (1));
```

**Official docs:** [Business continuity and HA/DR for SQL Server](https://learn.microsoft.com/en-us/sql/database-engine/sql-server-business-continuity-dr) · [Always On availability groups overview](https://learn.microsoft.com/en-us/sql/database-engine/availability-groups/windows/overview-of-always-on-availability-groups-sql-server) · [Basic availability groups](https://learn.microsoft.com/en-us/sql/database-engine/availability-groups/windows/basic-availability-groups-always-on-availability-groups) · [Contained availability groups](https://learn.microsoft.com/en-us/sql/database-engine/availability-groups/windows/contained-availability-groups-overview) · [Azure SQL high availability](https://learn.microsoft.com/en-us/azure/azure-sql/database/high-availability-sla-local-zone-redundancy) · [Failover groups (Azure SQL Database)](https://learn.microsoft.com/en-us/azure/azure-sql/database/failover-group-sql-db) · [Hyperscale secondary replicas](https://learn.microsoft.com/en-us/azure/azure-sql/database/service-tier-hyperscale-replicas) · [RDS for SQL Server Multi-AZ](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_SQLServerMultiAZ.html) · [RDS for SQL Server read replicas](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/SQLServer.ReadReplicas.html) · [Partitioned tables and indexes](https://learn.microsoft.com/en-us/sql/relational-databases/partitions/partitioned-tables-and-indexes)

## H. Resource Utilization & Cost Optimization

With SQL Server, **licences usually cost more than the hardware**. Cost work is mostly about using fewer, better-used cores and picking the cheapest edition that does the job.

### H.1 How SQL Server is licensed

| Model | How it works | Notes |
|---|---|---|
| Per core (Enterprise, Standard) | Pay for every physical core, or every virtual core of a VM | Minimum 4 core licences per physical processor or per VM. Enterprise with Software Assurance (SA) can license all physical cores of a host and run unlimited VMs |
| Server + CAL (Standard only) | One server licence plus a Client Access Licence for each user or device | Cheaper for small, known user counts |
| Pay-as-you-go | Billed per hour through Azure (VMs, Azure Arc) or AWS (RDS "License Included") | No upfront licence; good for short-lived or bursty servers |
| Free editions | Express (small apps), Developer (non-production only) | 2025 splits Developer into Enterprise Developer and Standard Developer so dev matches prod features |

Useful rights that cut cost:

- **Passive secondary rights (with SA):** one free passive replica for HA, one for DR, and one for DR in Azure. A replica that serves reads or backups is not passive and must be licensed.
- **Azure Hybrid Benefit:** reuse on-premises licences with SA on Azure SQL Database (vCore), Managed Instance and SQL Server on Azure VMs. It removes the licence part of the price.
- **Standard edition 2025** raised its limits (lesser of 4 sockets or 32 cores, 256 GB buffer pool). Many workloads that once needed Enterprise for memory now fit Standard. Check feature needs (A.12) first.

### H.2 Right-size before you buy more

1. Look at CPU and waits over weeks, not hours (J). Sustained CPU under 30–40% with low `SOS_SCHEDULER_YIELD` waits means there are spare cores.
2. Compare buffer pool size with the working set. Check PLE trends (E.2) and `PAGEIOLATCH_*` waits.
3. Remove the waste first: missing indexes, scans caused by bad statistics, and unused indexes (H.6).
4. Only then move to a smaller (or bigger) size. On Azure and RDS this is a resize; on-premises it may mean fewer licensed cores.

### H.3 Azure SQL cost levers

| Lever | Label | What it does | Use when |
|---|---|---|---|
| vCore vs DTU | Managed-service only | vCore lets you choose cores, memory and storage separately and use Azure Hybrid Benefit and reserved capacity. DTU is a bundled unit | vCore for most new work; DTU for very small, simple databases |
| Serverless (SQL DB, General Purpose and Hyperscale) | Managed-service only | Compute scales between a min and max vCore; billed per second; can **auto-pause** after 15–10,080 minutes (default 60) idle on General Purpose | Dev, test, and apps idle most of the day. A paused database takes time to resume on the first connection |
| Elastic pools | Managed-service only | Many databases share one pool of compute | Multi-tenant SaaS where tenants peak at different times |
| Hyperscale | Managed-service only | Storage grows to 128 TB; compute is separate; fast scaling | Big databases; avoid paying for a larger Business Critical tier just for size |
| Reserved capacity | Managed-service only | Commit to 1 or 3 years of vCores for a discount | Steady production workloads |
| Free offer (SQL DB) | Managed-service only | Up to 100,000 vCore-seconds and 32 GB storage per database per month, on serverless General Purpose | Learning, prototypes, tiny apps |
| Managed Instance stop/start | Managed-service only | Stop a General Purpose instance and pay only for storage | Dev/test instances used in business hours |

```bash
# Serverless General Purpose with auto-pause after 60 minutes
az sql db create -g <rg> -s <server> -n <db> \
  --edition GeneralPurpose --compute-model Serverless --family Gen5 \
  --min-capacity 0.5 --capacity 4 --auto-pause-delay 60

# Apply Azure Hybrid Benefit to an existing vCore database
az sql db update -g <rg> -s <server> -n <db> --license-type BasePrice

# Stop a Managed Instance every evening (start/stop schedule)
# ⚠️ VERIFY the exact --schedule-list JSON format with: az sql mi start-stop-schedule create --help
az sql mi start-stop-schedule create -g <rg> --mi <instance> \
  --schedule-list "[{'startDay':'Monday','startTime':'08:00','stopDay':'Monday','stopTime':'19:00'}]"
```

### H.4 Amazon RDS cost levers

| Lever | Label | Notes |
|---|---|---|
| License Included (LI) | Managed-service only | Licence is in the hourly price. Simplest |
| Bring your own media (BYOM) | Managed-service only | Uses your licences through **License Mobility with active Software Assurance**. Enterprise and Standard for 2019, 2022 and 2025. You upload the installation ISO to S3 and create a custom engine version. You can move LI → BYOM but not back. No SSAS or SSRS. Usage is tracked in AWS License Manager |
| Developer edition on RDS | Managed-service only | `sqlserver-dev-ee` / `sqlserver-dev-se`; for non-production only |
| RDS Custom for SQL Server | Managed-service only | You get OS access, and can bring your own media through a custom engine version (CEV). You take on more of the admin work |
| Reserved instances | Managed-service only | 1 or 3 year commitment for a discount |
| Graviton / instance family | — | SQL Server needs x86 instances; pick memory-optimized (r-family) for buffer-pool-heavy work ⚠️ VERIFY current instance classes for your version |

```bash
# RDS: create a Standard edition BYOM instance (after creating the BYOM engine version)
aws rds create-db-instance --db-instance-identifier <id> \
  --engine sqlserver-se --engine-version <byom-engine-version> \
  --license-model bring-your-own-media \
  --db-instance-class db.r6i.xlarge --allocated-storage 200 \
  --master-username <admin> --manage-master-user-password
```

### H.5 Save storage and I/O

- **Data compression** (row and page): Native, all editions since 2016 SP1. Page compression often shrinks tables 2–4x and cuts reads; it costs some CPU on writes. Test with `sp_estimate_data_compression_savings`.
- **Columnstore** for large fact tables: often 5–10x smaller than rowstore and much faster for scans (E.3).
- **Backup compression** (K.1): smaller backups and faster backups and restores. SQL Server 2025 adds the ZSTD algorithm.
- **Archive cold data**: move old partitions to cheaper storage, or out of the database.
- **Shrink is not a cost tool.** Shrinking data files fragments indexes and the space is usually needed again. Only shrink after a one-off large delete.

```sql
-- Estimate page compression savings for one table
EXEC sys.sp_estimate_data_compression_savings
     @schema_name = N'<schema>', @object_name = N'<table>',
     @index_id = NULL, @partition_number = NULL, @data_compression = N'PAGE';

-- Apply it (ONLINE needs Enterprise or Azure SQL)
ALTER INDEX ALL ON <schema>.<table> REBUILD WITH (DATA_COMPRESSION = PAGE, ONLINE = ON);
```

### H.6 Drop unused indexes

Every nonclustered index slows down every insert, update and delete, uses memory and storage, and must be maintained. Indexes that are written to but never read are pure cost.

`sys.dm_db_index_usage_stats` counts seeks, scans, lookups and updates since the **last instance restart** (and the counts reset when a database goes offline). Collect data across a full business cycle (month end, quarter end) before you drop anything.

```sql
-- Nonclustered indexes with writes but no reads since the last restart
SELECT OBJECT_SCHEMA_NAME(i.object_id) AS schema_name,
       OBJECT_NAME(i.object_id)        AS table_name,
       i.name                          AS index_name,
       ISNULL(s.user_updates, 0)       AS writes,
       ISNULL(s.user_seeks + s.user_scans + s.user_lookups, 0) AS reads
FROM sys.indexes i
LEFT JOIN sys.dm_db_index_usage_stats s
       ON s.object_id = i.object_id AND s.index_id = i.index_id
      AND s.database_id = DB_ID()
WHERE OBJECTPROPERTY(i.object_id, 'IsUserTable') = 1
  AND i.type_desc = 'NONCLUSTERED'
  AND i.is_primary_key = 0 AND i.is_unique_constraint = 0
  AND ISNULL(s.user_seeks + s.user_scans + s.user_lookups, 0) = 0
ORDER BY writes DESC;

-- Check uptime so you know how much history the counters hold
SELECT sqlserver_start_time FROM sys.dm_os_sys_info;
```

Safe drop routine: script the index definition first, disable it (`ALTER INDEX <index> ON <schema>.<table> DISABLE;`) for a cycle, then drop it. Keep unique indexes; they enforce rules even if no query reads them.

**Official docs:** [SQL Server licensing (Microsoft)](https://www.microsoft.com/en-us/licensing/product-licensing/sql-server) · [Editions and features of SQL Server 2025](https://learn.microsoft.com/en-us/sql/sql-server/editions-and-components-of-sql-server-2025) · [Serverless compute tier](https://learn.microsoft.com/en-us/azure/azure-sql/database/serverless-tier-overview) · [Azure SQL Database free offer](https://learn.microsoft.com/en-us/azure/azure-sql/database/free-offer) · [Azure Hybrid Benefit](https://learn.microsoft.com/en-us/azure/azure-sql/azure-hybrid-benefit) · [RDS for SQL Server BYOM](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/sqlserver-byom.html) · [RDS Developer edition](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/sqlserver-dev-edition.html) · [Data compression](https://learn.microsoft.com/en-us/sql/relational-databases/data-compression/data-compression) · [sys.dm_db_index_usage_stats](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-db-index-usage-stats-transact-sql)

## I. Security & Access Management

Two words first. **Authentication** proves who you are. **Authorization** decides what you may do. A **login** lives at the server level; a **user** lives inside a database and is usually mapped to a login.

### I.1 Authentication options

| Method | Label | Where | Notes |
|---|---|---|---|
| Windows authentication (Active Directory, Kerberos) | Native | SQL Server on Windows; on Linux through AD integration | Preferred on-premises. No passwords stored in SQL Server |
| SQL authentication (user name + password) | Native | Everywhere | Enforce the Windows password policy with `CHECK_POLICY = ON`. Turn it off entirely if you do not need it ("Windows authentication mode") |
| Microsoft Entra ID (formerly Azure AD) | Native (2022+ through Azure Arc) / Managed-service only on Azure SQL | Azure SQL DB, MI, SQL Server 2022+ | MFA, managed identities for apps, central offboarding. Azure SQL can be set to **Entra-only authentication** |
| Contained database users | Native | Any; the default style on Azure SQL DB | User and password live inside the database, so the database moves without logins. Turn on `contained database authentication` for on-premises |
| AWS Managed Microsoft AD (Kerberos) | Managed-service only | Amazon RDS | Windows authentication on RDS through a directory you join |

```sql
-- Least-privilege app login and user (on-premises)
CREATE LOGIN [<app_login>] WITH PASSWORD = N'<strong-password>', CHECK_POLICY = ON;
USE [<db>];
CREATE USER [<app_user>] FOR LOGIN [<app_login>];
CREATE ROLE app_rw;
GRANT SELECT, INSERT, UPDATE, DELETE ON SCHEMA::[<schema>] TO app_rw;
GRANT EXECUTE ON SCHEMA::[<schema>] TO app_rw;
ALTER ROLE app_rw ADD MEMBER [<app_user>];

-- Azure SQL: user for a managed identity or Entra group
CREATE USER [<entra-identity-or-group>] FROM EXTERNAL PROVIDER;
ALTER ROLE db_datareader ADD MEMBER [<entra-identity-or-group>];
```

### I.2 Roles and least privilege

- **Do not give apps `sysadmin` or `db_owner`.** Grant on schemas and use custom roles.
- **Disable or rename `sa`** on-premises, and never let apps use it.
- **New fixed server roles (2022+):** granular roles such as `##MS_ServerStateReader##`, `##MS_DatabaseConnector##`, `##MS_DefinitionReader##` and `##MS_LoginManager##`. Use them for monitoring and support staff instead of `sysadmin`. Azure SQL Database has similar `##MS_...##` server roles in the `master` database.
- **Separate duties:** DBAs, auditors and app owners get different roles. `VIEW SERVER SECURITY STATE` and similar 2022 permissions help.
- **Module signing** lets a stored procedure do one privileged thing without granting that right to the caller.
- **Review membership regularly** (query below).

```sql
-- Who holds powerful server roles?
SELECT r.name AS role_name, m.name AS member_name, m.type_desc
FROM sys.server_role_members rm
JOIN sys.server_principals r ON r.principal_id = rm.role_principal_id
JOIN sys.server_principals m ON m.principal_id = rm.member_principal_id
WHERE r.name IN (N'sysadmin', N'securityadmin', N'serveradmin')
ORDER BY r.name, m.name;

-- Grant read-only monitoring rights without sysadmin (2022+)
ALTER SERVER ROLE [##MS_ServerStateReader##] ADD MEMBER [<monitoring_login>];
```

### I.3 Data protection features

| Feature | Label | Protects against | Notes |
|---|---|---|---|
| TLS encryption in transit | Native | Network sniffing | See C.9. Modern drivers default to `Encrypt=true`; use a real certificate. 2022+ supports TLS 1.3 with `Encrypt=strict` (TDS 8.0) |
| Transparent Data Encryption (TDE) | Native (all editions since 2019) / on by default in Azure SQL | Stolen data files and backups | Encrypts files at rest; data is clear in memory and to anyone who can query it. **Back up the certificate and its private key**, or the backups cannot be restored elsewhere |
| Backup encryption | Native | Stolen backup files | `WITH ENCRYPTION (ALGORITHM = AES_256, SERVER CERTIFICATE = <cert>)` |
| Always Encrypted | Native | Rogue DBAs, compromised server | Client driver encrypts columns; the server never sees keys. Limits which queries work on encrypted columns. **Secure enclaves** (2019+ with VBS or HGS; Azure SQL with VBS enclaves) allow rich queries on encrypted data |
| Dynamic Data Masking (DDM) | Native | Casual exposure in app screens | Masks output only. **Not a security boundary**: users with ad-hoc query rights can infer masked values |
| Row-Level Security (RLS) | Native | Users seeing other tenants' rows | A predicate function filters rows per user or tenant |
| Ledger (2022+) | Native | Undetected tampering | Tamper-evident tables with cryptographic digests you can verify |
| SQL Server Audit | Native (database-level audit in all editions since 2016 SP1) | Unknown access and changes | Write to a file, the Windows log, or (Azure) Storage, Log Analytics or Event Hubs |
| Microsoft Defender for SQL | Managed-service only (also for Arc-enabled servers) | Vulnerabilities, SQL injection attempts, odd logins | Vulnerability assessment + threat alerts; paid |

```sql
-- TDE on-premises: master key, certificate, then encryption
USE master;
CREATE MASTER KEY ENCRYPTION BY PASSWORD = N'<strong-password>';
CREATE CERTIFICATE tde_cert WITH SUBJECT = N'TDE certificate';
BACKUP CERTIFICATE tde_cert TO FILE = N'<path>/tde_cert.cer'
  WITH PRIVATE KEY (FILE = N'<path>/tde_cert.pvk',
                    ENCRYPTION BY PASSWORD = N'<strong-password>');
USE [<db>];
CREATE DATABASE ENCRYPTION KEY WITH ALGORITHM = AES_256
  ENCRYPTION BY SERVER CERTIFICATE tde_cert;
ALTER DATABASE [<db>] SET ENCRYPTION ON;
SELECT DB_NAME(database_id), encryption_state_desc, percent_complete
FROM sys.dm_database_encryption_keys;

-- Server audit of failed logins and permission changes
CREATE SERVER AUDIT audit_main TO FILE (FILEPATH = N'<audit-folder>', MAXSIZE = 256 MB)
  WITH (ON_FAILURE = CONTINUE);
CREATE SERVER AUDIT SPECIFICATION audit_main_spec FOR SERVER AUDIT audit_main
  ADD (FAILED_LOGIN_GROUP), ADD (SERVER_ROLE_MEMBER_CHANGE_GROUP),
  ADD (DATABASE_PERMISSION_CHANGE_GROUP)
  WITH (STATE = ON);
ALTER SERVER AUDIT audit_main WITH (STATE = ON);
```

> ⚠️ Danger: losing the TDE certificate (or the Azure Key Vault key for customer-managed TDE) means losing every backup encrypted with it. Store a copy of the certificate and private key outside the server, and test a restore on another server.

> ⚠️ Danger: `ON_FAILURE = SHUTDOWN` on an audit stops the whole instance if the audit target fills up or becomes unreachable. Use it only where regulation requires it, and monitor the target.

### I.4 Network security

- **Do not expose port 1433 to the internet.** Use private networks, VPN, or bastion hosts.
- **Azure SQL:** prefer **private endpoints** and set **public network access = Disabled**. If public access is needed, use server firewall rules with narrow IP ranges, not "Allow Azure services" for everything. Managed Instance lives in your VNet; its public endpoint is off by default.
- **RDS:** keep the instance in private subnets (`--no-publicly-accessible`) and limit the security group to app subnets. Force TLS with the `rds.force_ssl` parameter (static; needs a reboot).
- **Windows Firewall / iptables:** open only the ports you use (1433, the AG endpoint 5022, and the DAC port only locally).
- **Disable features you do not use:** `xp_cmdshell`, OLE Automation, CLR (or keep `clr strict security` on). They are off by default; keep them off.

### I.5 Managed-service security notes

| Item | Azure SQL Database / MI | Amazon RDS for SQL Server |
|---|---|---|
| Admin account | Server admin + Entra admin; no `sysadmin` on SQL DB | Master user is **not** `sysadmin`; some commands are replaced by `rds_*` stored procedures |
| TDE | On by default (service-managed key); customer-managed key in Key Vault optional | `TDE` option in an option group (Enterprise; also Standard on 2019+ ⚠️ VERIFY) |
| Auditing | Azure SQL Auditing to Storage, Log Analytics or Event Hubs | `SQLSERVER_AUDIT` option in an option group; files go to S3 |
| Native backup to files | Not on SQL DB; `BACKUP TO URL` copy-only on MI | `SQLSERVER_BACKUP_RESTORE` option + `rds_backup_database` / `rds_restore_database` to S3 |
| Threat detection | Microsoft Defender for SQL | Amazon GuardDuty RDS Protection (login anomalies) ⚠️ VERIFY SQL Server engine coverage |

```bash
# Azure SQL: disable public access and require Entra-only authentication
az sql server update -g <rg> -n <server> --enable-public-network false
az sql server ad-only-auth enable -g <rg> -n <server>
```

**Official docs:** [Securing SQL Server](https://learn.microsoft.com/en-us/sql/relational-databases/security/securing-sql-server) · [Server-level roles (incl. 2022 fixed roles)](https://learn.microsoft.com/en-us/sql/relational-databases/security/authentication-access/server-level-roles) · [Transparent Data Encryption](https://learn.microsoft.com/en-us/sql/relational-databases/security/encryption/transparent-data-encryption) · [Always Encrypted](https://learn.microsoft.com/en-us/sql/relational-databases/security/encryption/always-encrypted-database-engine) · [Row-Level Security](https://learn.microsoft.com/en-us/sql/relational-databases/security/row-level-security) · [Ledger](https://learn.microsoft.com/en-us/sql/relational-databases/security/ledger/ledger-overview) · [SQL Server Audit](https://learn.microsoft.com/en-us/sql/relational-databases/security/auditing/sql-server-audit-database-engine) · [Azure SQL security overview](https://learn.microsoft.com/en-us/azure/azure-sql/database/security-overview) · [RDS for SQL Server options](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Appendix.SQLServer.Options.html)

## J. Monitoring & Observability

SQL Server tells you a lot about itself through **DMVs** (dynamic management views, `sys.dm_*`), **performance counters**, **Extended Events** (a light event-tracing system) and **Query Store**. Most DMV numbers are cumulative since the last restart, so take two samples and compare them.

### J.1 Key metrics and healthy ranges

| Metric | Where to read it | Healthy range | Alert when | What it usually means |
|---|---|---|---|---|
| CPU % (SQL process) | `sys.dm_os_ring_buffers` (scheduler monitor), OS, Azure/CloudWatch metrics | Under 70% sustained | Over 85% for 10+ minutes | Bad plans, missing indexes, too much parallelism, or simply undersized |
| Signal wait % | `sys.dm_os_wait_stats` (`signal_wait_time_ms` / `wait_time_ms`) | Under 15–20% | Over 25% | CPU pressure: tasks wait for a scheduler |
| Top waits | `sys.dm_os_wait_stats` (F.1, F.2) | Stable over time | A new wait type at the top | The bottleneck changed |
| Page life expectancy | `Buffer Manager: Page life expectancy` | Stable; no sharp drops | Big repeated drops | Memory pressure or large scans (E.2) |
| Memory grants pending | `Memory Manager: Memory Grants Pending` | 0 | Over 0 for minutes | Queries waiting for workspace memory |
| Batch requests/sec | `SQL Statistics: Batch Requests/sec` | Your baseline | Sudden drop or spike | Workload change, or a blocked app |
| Compilations/sec | `SQL Statistics: SQL Compilations/sec` | Under ~10% of batch requests | Over 20% | Ad-hoc SQL without parameters (C.6) |
| Blocked sessions | `sys.dm_exec_requests` (`blocking_session_id <> 0`) | 0 for long | Any block over 30 s | Long transactions, missing indexes (C.7) |
| Deadlocks | `system_health` XE session, `Locks: Number of Deadlocks/sec` | Rare | Repeated | Access order, missing indexes, consider RCSI |
| Data / log I/O latency | `sys.dm_io_virtual_file_stats` | Reads < 10–20 ms, log writes < 2–5 ms (SSD) | Log writes > 10 ms | Slow or busy storage (F.8) |
| Log space used % | `sys.dm_db_log_space_usage`, `DBCC SQLPERF(LOGSPACE)` | Under 70% | Over 80% and growing | Log backup failing, long transaction, replica lag (`log_reuse_wait_desc`) |
| tempdb used | `sys.dm_db_file_space_usage` (in tempdb) | Your baseline | Near file limits | Spills, version store, big sorts |
| AG lag | `sys.dm_hadr_database_replica_states` | Seconds | Send or redo queue growing | Network or secondary I/O |
| Last good backup / CHECKDB | `msdb.dbo.backupset`, `DATABASEPROPERTYEX(..., 'LastGoodCheckDbTime')` | Within policy | Missed window | Broken jobs (K) |

### J.2 Core DMV queries

```sql
-- What is running right now, who blocks whom, and what are they waiting on?
SELECT r.session_id, r.blocking_session_id, r.status, r.wait_type, r.wait_time,
       r.cpu_time, r.logical_reads, DB_NAME(r.database_id) AS db,
       SUBSTRING(t.text, r.statement_start_offset/2 + 1,
         (CASE r.statement_end_offset WHEN -1 THEN DATALENGTH(t.text)
               ELSE r.statement_end_offset END - r.statement_start_offset)/2 + 1) AS statement_text
FROM sys.dm_exec_requests r
CROSS APPLY sys.dm_exec_sql_text(r.sql_handle) t
WHERE r.session_id <> @@SPID AND r.session_id > 50
ORDER BY r.cpu_time DESC;

-- File latency per database file (cumulative since restart)
SELECT DB_NAME(vfs.database_id) AS db, mf.physical_name,
       vfs.io_stall_read_ms  / NULLIF(vfs.num_of_reads, 0)  AS avg_read_ms,
       vfs.io_stall_write_ms / NULLIF(vfs.num_of_writes, 0) AS avg_write_ms
FROM sys.dm_io_virtual_file_stats(NULL, NULL) vfs
JOIN sys.master_files mf ON mf.database_id = vfs.database_id AND mf.file_id = vfs.file_id
ORDER BY avg_write_ms DESC;

-- Why can't the log be reused?
SELECT name, log_reuse_wait_desc, recovery_model_desc FROM sys.databases;

-- Key counters in one query
SELECT object_name, counter_name, instance_name, cntr_value
FROM sys.dm_os_performance_counters
WHERE counter_name IN (N'Page life expectancy', N'Memory Grants Pending',
                       N'Batch Requests/sec', N'SQL Compilations/sec',
                       N'Number of Deadlocks/sec');
```

Note: counters ending in `/sec` are cumulative in this DMV. Sample twice and divide the difference by the seconds between samples.

### J.3 Extended Events

**Extended Events (XE)** replace SQL Trace and Profiler, which are **deprecated since 2012**. The built-in `system_health` session is always on and records deadlocks, severe errors, long latch and lock waits, and memory problems. Read it first.

```sql
-- Deadlock graphs from system_health (ring buffer target)
SELECT xed.value('@timestamp', 'datetime2') AS event_time,
       xed.query('.') AS deadlock_graph
FROM (SELECT CAST(st.target_data AS xml) AS target_data
      FROM sys.dm_xe_session_targets st
      JOIN sys.dm_xe_sessions s ON s.address = st.event_session_address
      WHERE s.name = N'system_health' AND st.target_name = N'ring_buffer') AS d
CROSS APPLY d.target_data.nodes('RingBufferTarget/event[@name="xml_deadlock_report"]') AS x(xed);

-- A light session for statements slower than 1 second
CREATE EVENT SESSION slow_statements ON SERVER
ADD EVENT sqlserver.sql_statement_completed (
    ACTION (sqlserver.database_name, sqlserver.client_app_name, sqlserver.username)
    WHERE duration > 1000000)            -- microseconds
ADD TARGET package0.event_file (SET filename = N'slow_statements', max_file_size = 100)
WITH (MAX_DISPATCH_LATENCY = 30 SECONDS, STARTUP_STATE = ON);
ALTER EVENT SESSION slow_statements ON SERVER STATE = START;
```

On Azure SQL Database, create sessions with `ON DATABASE` instead of `ON SERVER`, and write `event_file` targets to Azure Blob Storage.

> ⚠️ Danger: XE sessions that capture every statement, or that use `query_post_execution_showplan`, can slow a busy server badly. Always filter (duration, database, app) and stop sessions you no longer need.

### J.4 Query Store as a monitor

Query Store (C.6, F.3) keeps query runtime and wait history **inside each database**, so it survives restarts and failovers. Use the built-in reports in SSMS ("Top Resource Consuming Queries", "Regressed Queries", "Query Wait Statistics"), or query `sys.query_store_runtime_stats` and `sys.query_store_wait_stats`. On readable AG secondaries, Query Store for secondaries is available from 2022 (on by default in 2025) ⚠️ VERIFY default state.

### J.5 Managed-service monitoring

| Service | Tool | Label | Notes |
|---|---|---|---|
| Azure SQL DB | `sys.dm_db_resource_stats` | Managed-service only | CPU, data I/O, log I/O and memory % every 15 seconds for about the last hour |
| Azure SQL DB | `sys.resource_stats` (in `master`) | Managed-service only | 5-minute averages for about 14 days |
| Azure SQL DB / MI | Azure Monitor metrics, alerts and diagnostic settings (to Log Analytics) | Managed-service only | Set alerts on CPU %, storage %, deadlocks, failed connections |
| Azure SQL DB / MI | Database watcher | Managed-service only | **Never reached GA and is retiring**: no new or changed watchers from 2026-11-09; it stops working on 2027-04-30. Microsoft points to Database Hub in Microsoft Fabric as the replacement |
| Azure SQL DB | Intelligent Insights / automatic tuning | Managed-service only | Automatic tuning can force last good plans and create or drop indexes |
| Amazon RDS | CloudWatch metrics | Managed-service only | Instance-level CPU, memory, IOPS, latency, free storage |
| Amazon RDS | Enhanced Monitoring | Managed-service only | OS metrics at 1–60 second granularity, including per-process memory |
| Amazon RDS | Performance Insights → **CloudWatch Database Insights** | Managed-service only | The Performance Insights console and its paid long retention reached end of life in 2026 (AWS pages give 2026-06-30 and 2026-07-31 ⚠️ VERIFY). Use Database Insights: Standard mode keeps a short history; Advanced mode keeps longer history and adds fleet views. The Performance Insights API still works |

```sql
-- Azure SQL Database: last hour of resource use (15-second rows)
SELECT end_time, avg_cpu_percent, avg_data_io_percent, avg_log_write_percent,
       avg_memory_usage_percent, max_worker_percent, max_session_percent
FROM sys.dm_db_resource_stats
ORDER BY end_time DESC;
```

```bash
# RDS: turn on Enhanced Monitoring (60 s) and Database Insights advanced mode
aws rds modify-db-instance --db-instance-identifier <id> \
  --monitoring-interval 60 --monitoring-role-arn <role-arn> \
  --database-insights-mode advanced --enable-performance-insights \
  --performance-insights-retention-period 465 --apply-immediately
```

### J.6 External monitoring tools

- **Prometheus / Grafana:** `sql_exporter` or the Grafana Agent / Alloy MSSQL integration. External tool (OSS).
- **Commercial:** SolarWinds SQL Sentry, Redgate Monitor, Datadog, Quest Spotlight. External tool (commercial).
- **Free community scripts:** sp_WhoIsActive, the First Responder Kit (`sp_Blitz`, `sp_BlitzFirst`, `sp_BlitzCache`). External tool (OSS). See L.

**Official docs:** [Monitor and tune for performance](https://learn.microsoft.com/en-us/sql/relational-databases/performance/monitor-and-tune-for-performance) · [sys.dm_os_wait_stats](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-os-wait-stats-transact-sql) · [Extended Events overview](https://learn.microsoft.com/en-us/sql/relational-databases/extended-events/extended-events) · [Use the system_health session](https://learn.microsoft.com/en-us/sql/relational-databases/extended-events/use-the-system-health-session) · [Monitor Azure SQL Database](https://learn.microsoft.com/en-us/azure/azure-sql/database/monitoring-sql-database-azure-monitor) · [sys.dm_db_resource_stats](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-db-resource-stats-azure-sql-database) · [Database watcher overview](https://learn.microsoft.com/en-us/azure/azure-sql/database-watcher-overview) · [CloudWatch Database Insights](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Database-Insights.html) · [RDS Enhanced Monitoring](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_Monitoring.OS.html)

## K. Maintenance & Administration

On-premises and on VMs you own every task below. On Azure SQL Database and Managed Instance, Microsoft runs backups, patching and integrity checks; you still own index and statistics care and restore testing. On RDS, AWS runs backups and patching inside your maintenance window.

### K.1 Backups and restore

Three backup types work together:

- **Full**: the whole database.
- **Differential**: changes since the last full.
- **Log**: the transaction log since the last log backup. Needs the `FULL` (or `BULK_LOGGED`) recovery model. Log backups let you restore to a **point in time** and keep the log file from growing.

A common plan: weekly full, daily differential, log backups every 5–15 minutes. Your RPO equals the log backup interval.

```sql
-- Full backup with checksum and compression
BACKUP DATABASE [<db>] TO DISK = N'<backup-path>/<db>_full.bak'
  WITH CHECKSUM, COMPRESSION, STATS = 10;

-- SQL Server 2025: Zstandard (ZSTD) compression, LEVEL = LOW | MEDIUM | HIGH (default LOW)
BACKUP DATABASE [<db>] TO DISK = N'<backup-path>/<db>_full_zstd.bak'
  WITH CHECKSUM, COMPRESSION (ALGORITHM = ZSTD, LEVEL = MEDIUM);

-- Log backup
BACKUP LOG [<db>] TO DISK = N'<backup-path>/<db>_log_<yyyymmddhhmm>.trn' WITH CHECKSUM, COMPRESSION;

-- Backup straight to Azure Blob Storage (or S3-compatible storage in 2022+)
BACKUP DATABASE [<db>] TO URL = N'https://<account>.blob.core.windows.net/<container>/<db>.bak'
  WITH CHECKSUM, COMPRESSION;

-- Check a backup file is readable (not a full proof: only a restore is)
RESTORE VERIFYONLY FROM DISK = N'<backup-path>/<db>_full.bak' WITH CHECKSUM;

-- Point-in-time restore under a new name
RESTORE DATABASE [<db>_restore] FROM DISK = N'<backup-path>/<db>_full.bak'
  WITH MOVE N'<data-logical-name>' TO N'<data-path>/<db>_restore.mdf',
       MOVE N'<log-logical-name>'  TO N'<log-path>/<db>_restore.ldf', NORECOVERY;
RESTORE LOG [<db>_restore] FROM DISK = N'<backup-path>/<db>_log_<yyyymmddhhmm>.trn'
  WITH STOPAT = N'<yyyy-mm-ddThh:mm:ss>', RECOVERY;
```

Notes:

- Turn on compression and checksums by default with the server options `backup compression default = 1` and `backup checksum default = 1` (C.12). Backups compressed with ZSTD can only be restored on SQL Server 2025 or later. Microsoft lists a known issue with setting ZSTD as the **server default** (`backup compression algorithm = 3`), so pass the algorithm per backup until it is fixed.
- Keep at least one copy off the server and, ideally, immutable (object lock, WORM storage).
- **Test restores** on a schedule. Restore into a test server, run `DBCC CHECKDB`, and time it. That time is your real RTO.
- On an AG you can take backups on a secondary (`COPY_ONLY` full backups and normal log backups); set the preference with `AUTOMATED_BACKUP_PREFERENCE`.

> ⚠️ Danger: switching a database to the `SIMPLE` recovery model breaks the log backup chain. Point-in-time restore is impossible until you switch back and take a new full or differential backup.

| Service | Automated backups | Retention | Notes |
|---|---|---|---|
| Azure SQL Database | Full weekly, differential every 12 or 24 h, log every ~10 min | PITR 1–35 days (default 7); long-term retention (LTR) up to 10 years | Backup storage redundancy: LRS, ZRS or GRS |
| Azure SQL Managed Instance | Same as SQL DB | PITR 1–35 days; LTR up to 10 years | You can also take `COPY_ONLY` backups to URL |
| Amazon RDS | Daily snapshot + log backups every 5 min | 0–35 days (0 turns off automated backups) | Native `.bak` to and from S3 with `rds_backup_database` / `rds_restore_database` (`SQLSERVER_BACKUP_RESTORE` option) |

### K.2 Upgrades and patching

**Cumulative updates (CUs)** are the main way fixes ship. Service packs ended with SQL Server 2017. A **GDR** is a security-only update.

- Apply CUs regularly (for example every 1–3 months), test in staging first, and keep one CU behind on critical systems if you want to let others find regressions.
- **Rolling patching on an AG:** patch the secondaries, fail over, patch the old primary. Downtime is one failover.
- Read the CU notes. Some CUs change behaviour behind trace flags or database-scoped settings.

**Version upgrades** (for example 2019 → 2025):

1. Check support: an in-place upgrade or restore is supported from a limited set of older versions. Read "Supported version and edition upgrades" for the target.
2. Run the **Data Migration Assistant** or **Azure Migrate** / the SQL migration extension to find breaking changes ⚠️ VERIFY current tool name, as DMA is being retired in favour of Azure Migrate.
3. Upgrade the engine first and **keep the old database compatibility level**.
4. Make sure Query Store is on and collect a baseline for a few days.
5. Raise the compatibility level (150 = 2019, 160 = 2022, 170 = 2025). Use Query Store to find regressed queries and force the old plan if needed (F.3).
6. Update statistics after the move.

```sql
-- Current version and patch level
SELECT SERVERPROPERTY('ProductVersion') AS version,
       SERVERPROPERTY('ProductLevel')   AS level,
       SERVERPROPERTY('ProductUpdateLevel') AS cu,
       SERVERPROPERTY('Edition') AS edition;

-- Raise the compatibility level after the baseline
ALTER DATABASE [<db>] SET COMPATIBILITY_LEVEL = 170;
```

### K.3 Integrity checks (DBCC CHECKDB)

`DBCC CHECKDB` reads every page and checks the logical and physical structure. It is the only way to find silent corruption before a restore needs it.

- Run it at least weekly on every database, including system databases. On big databases, split work with `DBCC CHECKTABLE` and `CHECKFILEGROUP` across nights, or run `PHYSICAL_ONLY` most nights and a full check weekly.
- Running it on a restored copy (or a readable secondary) proves the backup **and** offloads the work, but the primary's storage is still not checked. Check each replica's own files sometimes.
- Turn on `PAGE_VERIFY CHECKSUM` (the default for new databases).
- Watch `msdb.dbo.suspect_pages` and errors 823, 824 and 825 (alert on them in SQL Agent).

```sql
DBCC CHECKDB (N'<db>') WITH NO_INFOMSGS, ALL_ERRORMSGS;
DBCC CHECKDB (N'<db>') WITH PHYSICAL_ONLY, NO_INFOMSGS;   -- faster nightly check
SELECT DATABASEPROPERTYEX(N'<db>', 'LastGoodCheckDbTime') AS last_good_checkdb; -- 2016 SP2+
```

> ⚠️ Danger: `DBCC CHECKDB ... REPAIR_ALLOW_DATA_LOSS` deletes damaged data to make the database consistent. Restore from backup first if you can. Use repair only as a last resort, after taking a copy.

### K.4 Index and statistics maintenance

- **Statistics matter more than fragmentation** on SSD storage. Update statistics often on fast-changing tables (F.6).
- **Rebuild or reorganize less often** than old guides say. Old rules (reorganize at 5–30%, rebuild above 30%) came from spinning disks. A common modern approach: rebuild only when fragmentation is high **and** page density is low, or when a specific query improves.
- **Resumable online index rebuild** (2017+, Enterprise or Azure SQL) can pause and continue, which fits maintenance windows.
- **Ola Hallengren's Maintenance Solution** (External tool (OSS)) is the common choice for backups, integrity checks and index work. It runs as SQL Agent jobs.

```sql
-- Fragmentation and page density (LIMITED does not read leaf pages; SAMPLED is better for density)
SELECT OBJECT_NAME(ips.object_id) AS table_name, i.name AS index_name,
       ips.avg_fragmentation_in_percent, ips.avg_page_space_used_in_percent, ips.page_count
FROM sys.dm_db_index_physical_stats(DB_ID(), NULL, NULL, NULL, 'SAMPLED') ips
JOIN sys.indexes i ON i.object_id = ips.object_id AND i.index_id = ips.index_id
WHERE ips.page_count > 1000
ORDER BY ips.avg_fragmentation_in_percent DESC;

-- Resumable online rebuild with a 60-minute cap
ALTER INDEX [<index>] ON <schema>.<table>
  REBUILD WITH (ONLINE = ON, RESUMABLE = ON, MAX_DURATION = 60 MINUTES);
```

```sql
-- Ola Hallengren: index and statistics job step
EXECUTE dbo.IndexOptimize @Databases = 'USER_DATABASES',
  @FragmentationLow = NULL,
  @FragmentationMedium = 'INDEX_REORGANIZE,INDEX_REBUILD_ONLINE,INDEX_REBUILD_OFFLINE',
  @FragmentationHigh = 'INDEX_REBUILD_ONLINE,INDEX_REBUILD_OFFLINE',
  @FragmentationLevel1 = 5, @FragmentationLevel2 = 30,
  @UpdateStatistics = 'ALL', @OnlyModifiedStatistics = 'Y';
```

### K.5 Transaction log care and VLFs

The log is split into **virtual log files (VLFs)**. Many small growths create thousands of VLFs, which slow down startup, recovery, restores and AG redo.

- Pre-size the log, and use a fixed growth (for example 512 MB–8 GB), not a percentage. 2022+ creates fewer VLFs for small growths, and log growths up to 64 MB can use instant file initialization.
- Keep VLF counts in the hundreds, not thousands.
- If the log is huge after an incident, fix the cause (`log_reuse_wait_desc`), back up the log, shrink the log once, then grow it back in big steps.

```sql
-- VLF count per database (2016 SP2+)
SELECT d.name, COUNT(li.vlf_sequence_number) AS vlf_count
FROM sys.databases d
CROSS APPLY sys.dm_db_log_info(d.database_id) li
GROUP BY d.name ORDER BY vlf_count DESC;

-- Set a fixed log growth
ALTER DATABASE [<db>] MODIFY FILE (NAME = N'<log-logical-name>', FILEGROWTH = 1024MB);
```

### K.6 SQL Server Agent and routine jobs

**SQL Server Agent** runs scheduled jobs. It is in every edition except Express, and in Managed Instance. Azure SQL Database has no Agent; use **elastic jobs** (Managed-service only) or Azure Automation.

Typical job list:

| Job | Frequency | Notes |
|---|---|---|
| Full backup | Daily or weekly | Plus differentials if fulls are weekly |
| Log backup | Every 5–15 minutes | Per your RPO |
| DBCC CHECKDB | Weekly (PHYSICAL_ONLY nightly) | K.3 |
| Index / statistics | Nightly or weekly | K.4 |
| History cleanup | Weekly | `sp_delete_backuphistory`, `sp_purge_jobhistory` |
| Error log cycle | Weekly | `sp_cycle_errorlog`; keep 30+ logs (C.12) |

Set up **Database Mail** and **operators**, and add alerts for severity 19–25 and errors 823, 824, 825, so failures reach a person.

```sql
-- Alert on high-severity errors and corruption errors
EXEC msdb.dbo.sp_add_alert @name = N'Severity 024', @severity = 24, @include_event_description_in = 1;
EXEC msdb.dbo.sp_add_alert @name = N'Error 824',    @message_id = 824, @include_event_description_in = 1;
EXEC msdb.dbo.sp_add_notification @alert_name = N'Error 824', @operator_name = N'<operator>', @notification_method = 1;
```

### K.7 Managed maintenance windows

| Service | How patching works | What you control |
|---|---|---|
| Azure SQL Database / MI | Microsoft patches the engine; usually a short reconnect | Pick a **maintenance window** (weekday or weekend night slots) and get advance notifications. Apps need retry logic (D.3) |
| Azure SQL MI update policy | "SQL Server 2022" / "SQL Server 2025" policy, or "Always-up-to-date" | Choose the policy that matches your on-premises version if you use MI link or restore back to SQL Server ⚠️ VERIFY current policy names |
| Amazon RDS | AWS applies OS and minor engine patches in the weekly maintenance window | Set the window; turn `--auto-minor-version-upgrade` on or off; run major upgrades yourself |
| SQL Server on Azure VMs | SQL IaaS Agent extension can register the VM; Azure Update Manager can apply CUs | You choose and schedule the updates |

```bash
# RDS: set the weekly maintenance window (UTC)
aws rds modify-db-instance --db-instance-identifier <id> \
  --preferred-maintenance-window sun:03:00-sun:04:00 --apply-immediately

# Azure SQL DB: pick a maintenance configuration (list ids with: az maintenance public-configuration list)
az sql db update -g <rg> -s <server> -n <db> \
  --maint-config-id <maintenance-configuration-id>
```

**Official docs:** [Backup overview](https://learn.microsoft.com/en-us/sql/relational-databases/backup-restore/backup-overview-sql-server) · [Backup compression (incl. ZSTD)](https://learn.microsoft.com/en-us/sql/relational-databases/backup-restore/backup-compression-sql-server) · [DBCC CHECKDB](https://learn.microsoft.com/en-us/sql/t-sql/database-console-commands/dbcc-checkdb-transact-sql) · [Optimize index maintenance](https://learn.microsoft.com/en-us/sql/relational-databases/indexes/reorganize-and-rebuild-indexes) · [sys.dm_db_log_info](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-db-log-info-transact-sql) · [Supported version and edition upgrades (2025)](https://learn.microsoft.com/en-us/sql/database-engine/install-windows/supported-version-and-edition-upgrades-2025) · [Azure SQL automated backups](https://learn.microsoft.com/en-us/azure/azure-sql/database/automated-backups-overview) · [Azure SQL maintenance window](https://learn.microsoft.com/en-us/azure/azure-sql/database/maintenance-window) · [RDS maintenance window](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_UpgradeDBInstance.Maintenance.html) · [Ola Hallengren Maintenance Solution](https://ola.hallengren.com/)

## L. Extensions, Plugins & Ecosystem

SQL Server has no "extension" system like PostgreSQL. Its ecosystem is built-in features you switch on, companion services, and community tools.

### L.1 Built-in features and companion services

| Feature / service | Label | What it does | Notes |
|---|---|---|---|
| SQL Server Integration Services (SSIS) | Native | ETL packages | Runs in Azure through the Azure-SSIS integration runtime in Data Factory |
| SQL Server Reporting Services (SSRS) | Native | Paginated reports | From 2025, on-premises reporting is consolidated into **Power BI Report Server** ⚠️ VERIFY licensing details |
| Power BI Report Server | Native (paid edition / license): Enterprise + SA | Power BI and paginated reports on-premises | |
| SQL Server Analysis Services (SSAS) | Native | Tabular and multidimensional models | Not on RDS BYOM |
| PolyBase | Native | Query external data (other databases, Parquet/CSV in object storage) with T-SQL | 2022 adds S3-compatible storage; Hadoop connectivity was removed in 2022 |
| Change Data Capture (CDC) | Native | Reads the log and writes changes to change tables | Feeds Debezium and other CDC tools |
| Change Tracking | Native | Lightweight "which rows changed" | For sync scenarios; no old values |
| Machine Learning Services (R, Python) | Native | Run R/Python inside the engine | Check current support status for 2025 ⚠️ VERIFY |
| Full-Text Search | Native | Word and phrase search | Separate component at install |
| JSON (native `json` type in 2025 and Azure SQL), vector type and `VECTOR_DISTANCE` (2025, Azure SQL) | Native | Document and AI/vector workloads | 2025 also adds regular expression functions and calling REST endpoints from T-SQL (`sp_invoke_external_rest_endpoint`) |
| Azure Arc-enabled SQL Server | Managed-service only (Azure control plane) | Inventory, Defender, Entra ID, pay-as-you-go licensing, best-practices assessment for SQL Server outside Azure | |
| Fabric mirroring | Managed-service only | Near-real-time copy of Azure SQL (and SQL Server 2025) data into Microsoft Fabric OneLake | ⚠️ VERIFY supported sources and pricing |

### L.2 Tools for people

| Tool | Label | Use for | Notes |
|---|---|---|---|
| SQL Server Management Studio (SSMS) 21 / 22 | Native (free) | Full admin GUI on Windows | Newer versions ship through the Visual Studio installer |
| VS Code + MSSQL extension | Native (free) | Cross-platform query editor, schema tools, Copilot help | The replacement for Azure Data Studio |
| Azure Data Studio | Native, **retired** | — | Support ended **2026-02-28**. Move to VS Code with the MSSQL extension |
| sqlcmd (go-sqlcmd) | Native (free) | Command-line queries and scripts; can start SQL Server containers (`sqlcmd create mssql`) | The Go version replaces the older ODBC sqlcmd on new installs |
| SqlPackage / DACPAC | Native (free) | Schema deploys, `.bacpac` import/export | Used in CI/CD and Azure migrations |
| Azure Migrate / SQL migration extension | Managed-service only | Assess and migrate to Azure SQL | |

### L.3 Community and commercial tools

| Tool | Label | Use for |
|---|---|---|
| dbatools (PowerShell) | External tool (OSS) | Hundreds of admin commands: migrations, backups tests (`Test-DbaLastBackup`), instance checks |
| Ola Hallengren Maintenance Solution | External tool (OSS) | Backups, CHECKDB, index and statistics jobs (K.4) |
| First Responder Kit (`sp_Blitz`, `sp_BlitzFirst`, `sp_BlitzCache`, `sp_BlitzIndex`) | External tool (OSS) | Health checks and fast triage |
| sp_WhoIsActive | External tool (OSS) | "What is running right now" with waits, blocking and plans |
| tSQLt | External tool (OSS) | Unit tests in T-SQL |
| Flyway, Liquibase | External tool (OSS, with commercial editions) | Versioned schema migrations |
| Debezium SQL Server connector | External tool (OSS) | Stream CDC changes into Kafka |
| Redgate (SQL Compare, Monitor, Flyway Enterprise) | External tool (commercial) | Schema compare, deployment, monitoring |
| SolarWinds SQL Sentry, Quest Spotlight / Toad, Idera | External tool (commercial) | Monitoring and tuning |

```powershell
# dbatools: install, then test the last backups by restoring them to a test instance
Install-Module dbatools -Scope CurrentUser
Test-DbaLastBackup -SqlInstance <prod-instance> -Destination <test-instance>

# First Responder Kit and sp_WhoIsActive come as .sql files; after installing them:
#   EXEC sp_Blitz;  EXEC sp_BlitzFirst @Seconds = 30;  EXEC sp_WhoIsActive @get_plans = 1;
```

```sql
-- Turn on CDC for one table (needs SQL Agent on SQL Server and MI)
USE [<db>];
EXEC sys.sp_cdc_enable_db;
EXEC sys.sp_cdc_enable_table @source_schema = N'<schema>', @source_name = N'<table>',
     @role_name = NULL, @supports_net_changes = 0;
```

> ⚠️ Danger: CDC and transactional replication hold the log until changes are read. If the capture job or the reader stops, the log fills up (`log_reuse_wait_desc = REPLICATION`). Monitor capture latency.

### L.4 Availability on managed services

| Feature | Azure SQL Database | Azure SQL MI | Amazon RDS |
|---|---|---|---|
| SQL Agent | No (elastic jobs instead) | Yes | Yes |
| SSIS / SSRS / SSAS | No (Data Factory, Power BI) | No (Azure-SSIS IR) | SSIS, SSRS, SSAS as options (License Included; not BYOM for SSRS/SSAS) |
| CDC | Yes | Yes | Yes (`msdb.dbo.rds_cdc_enable_db`) |
| CLR | No | Yes (safe assemblies) | No ⚠️ VERIFY |
| Linked servers | No | Yes | Yes (limited) |
| Cross-database queries | Elastic query (preview) | Yes | Yes |
| Full-Text Search | Yes | Yes | Yes |

**Official docs:** [What's new in SQL Server 2025](https://learn.microsoft.com/en-us/sql/sql-server/what-s-new-in-sql-server-2025) · [SSMS](https://learn.microsoft.com/en-us/ssms/) · [MSSQL extension for VS Code](https://learn.microsoft.com/en-us/sql/tools/visual-studio-code-extensions/mssql/mssql-extension-visual-studio-code) · [Azure Data Studio retirement](https://learn.microsoft.com/en-us/azure-data-studio/whats-happening-azure-data-studio) · [go-sqlcmd](https://learn.microsoft.com/en-us/sql/tools/sqlcmd/go-sqlcmd-utility) · [Change Data Capture](https://learn.microsoft.com/en-us/sql/relational-databases/track-changes/about-change-data-capture-sql-server) · [PolyBase](https://learn.microsoft.com/en-us/sql/relational-databases/polybase/polybase-guide) · [T-SQL differences in Azure SQL MI](https://learn.microsoft.com/en-us/azure/azure-sql/managed-instance/transact-sql-tsql-differences-sql-server) · [RDS for SQL Server features](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_SQLServer.html) · [dbatools](https://dbatools.io/) · [First Responder Kit](https://github.com/BrentOzarULTD/SQL-Server-First-Responder-Kit)

## M. Workload Profiles (Production-Ready Configurations)

These profiles are **starting points**. Measure with Query Store and wait statistics (F.1–F.3), then adjust. Each assumes a dedicated server. If other services share the host, lower `max server memory` further.

### M.1 Profile summary

| Setting | OLTP (many short transactions) | Reporting / analytics | Mixed | Dev / test |
|---|---|---|---|---|
| `max server memory (MB)` | RAM minus 10–20% (min 4 GB left for the OS) | Same | Same | Low fixed value (for example 4096) so the laptop stays usable |
| MAXDOP | 4–8, at most cores per NUMA node | 8 (or cores per NUMA node, max 16) | 4–8 | 0 or setup default |
| Cost threshold for parallelism | 50 | 25–50 | 50 | Default 5 is fine |
| Isolation | RCSI on | RCSI or snapshot for reports | RCSI on | RCSI on (match prod) |
| Indexes | Narrow B-tree indexes, few per table | Columnstore on large fact tables | Nonclustered columnstore for reports on OLTP tables | Match prod schema |
| Query Store | `READ_WRITE`, capture `AUTO` | `READ_WRITE`, larger `MAX_STORAGE_SIZE_MB` | `READ_WRITE` | `READ_WRITE` |
| Compatibility level | Latest (160 for 2022, 170 for 2025) after testing | Latest (batch mode on rowstore needs 150+) | Latest | Same as prod |
| Data compression | `ROW` on hot tables if CPU allows | `PAGE` or columnstore | `PAGE` on cold partitions | Optional |
| tempdb | 8 equal files (or one per core up to 8), same growth | Same, more space for sorts and hashes | Same | Setup default |
| Recovery model | FULL + log backups | SIMPLE is fine if reloadable from source | FULL | SIMPLE |

### M.2 OLTP

Goal: low latency for many small transactions, little blocking.

```sql
-- Server level (sp_configure; 'show advanced options' must be 1)
EXEC sp_configure 'show advanced options', 1; RECONFIGURE;
EXEC sp_configure 'max server memory (MB)', <total_ram_mb_minus_os_reserve>;
EXEC sp_configure 'cost threshold for parallelism', 50;
EXEC sp_configure 'max degree of parallelism', <4_to_8>;
EXEC sp_configure 'optimize for ad hoc workloads', 1;
EXEC sp_configure 'backup compression default', 1;
EXEC sp_configure 'backup checksum default', 1;
RECONFIGURE;

-- Database level
ALTER DATABASE [<db>] SET READ_COMMITTED_SNAPSHOT ON WITH ROLLBACK IMMEDIATE;
ALTER DATABASE [<db>] SET ACCELERATED_DATABASE_RECOVERY = ON;   -- 2019+
ALTER DATABASE [<db>] SET QUERY_STORE = ON (OPERATION_MODE = READ_WRITE, QUERY_CAPTURE_MODE = AUTO);
ALTER DATABASE [<db>] SET AUTO_UPDATE_STATISTICS_ASYNC ON;      -- avoids waits on stats updates
ALTER DATABASE [<db>] SET COMPATIBILITY_LEVEL = 160;            -- 170 on 2025, after testing
ALTER DATABASE [<db>] SET PAGE_VERIFY CHECKSUM;
-- 2025 only: optimized locking (needs ADR; lock-after-qualification also needs RCSI)
-- ALTER DATABASE [<db>] SET OPTIMIZED_LOCKING = ON;
```

Also:
- Put the log on fast, low-latency storage. Log write latency limits commit speed.
- Size the log up front so it does not grow in small steps (K.5).
- Keep transactions short. Do not hold a transaction open while waiting for the user or another service.
- `AUTO_UPDATE_STATISTICS_ASYNC` is a trade-off: queries do not wait, but the first runs after big changes may use old statistics.

### M.3 Reporting and analytics

Goal: fast scans and aggregates over large tables.

```sql
EXEC sp_configure 'show advanced options', 1; RECONFIGURE;
EXEC sp_configure 'max degree of parallelism', 8;
EXEC sp_configure 'cost threshold for parallelism', 30;
RECONFIGURE;

-- Columnstore on the large fact table
CREATE CLUSTERED COLUMNSTORE INDEX cci_<fact_table> ON <schema>.<fact_table>;

-- Bigger Query Store for many distinct report queries
ALTER DATABASE [<db>] SET QUERY_STORE (MAX_STORAGE_SIZE_MB = 4096, INTERVAL_LENGTH_MINUTES = 60);

-- Load data with minimal logging where possible (SIMPLE or BULK_LOGGED recovery, TABLOCK)
-- INSERT INTO <schema>.<fact_table> WITH (TABLOCK) SELECT ... ;
```

Also:
- Load in batches of at least 102,400 rows so columnstore rowgroups go straight to compressed form.
- Partition large fact tables by date (G.6) to switch partitions in and out.
- Use Resource Governor (Enterprise) to cap memory grants for ad hoc report users.
- Offload reports to a readable secondary (G.3) or a read replica instead of the primary.

### M.4 Mixed (OLTP plus reports on the same database)

- Start from the OLTP profile.
- Add **nonclustered columnstore indexes** on the tables that reports scan. SQL Server keeps them up to date as rows change ("real-time operational analytics").
- Turn on RCSI so reports do not block writers.
- Move heavy reports to a readable secondary (Enterprise AG), an Azure read scale-out replica (Business Critical, Premium, Hyperscale), or an RDS read replica (Enterprise).
- Use Resource Governor to limit report sessions to a share of CPU and memory.

```sql
-- Resource Governor: cap report users (Enterprise / Developer)
CREATE RESOURCE POOL pool_reports WITH (MAX_CPU_PERCENT = 40, MAX_MEMORY_PERCENT = 30);
CREATE WORKLOAD GROUP wg_reports WITH (REQUEST_MAX_MEMORY_GRANT_PERCENT = 10) USING pool_reports;
GO
CREATE FUNCTION dbo.rg_classifier() RETURNS sysname WITH SCHEMABINDING AS
BEGIN
    RETURN CASE WHEN APP_NAME() LIKE N'<report_app_name>%' THEN N'wg_reports' ELSE N'default' END;
END;
GO
ALTER RESOURCE GOVERNOR WITH (CLASSIFIER_FUNCTION = dbo.rg_classifier);
ALTER RESOURCE GOVERNOR RECONFIGURE;
```

> ⚠️ Danger: a classifier function runs for every new connection. If it is slow or fails, logins are slow or fail. Keep it tiny and create it in `master`.

### M.5 Dev / test

- Use **Developer edition** (free; 2025 has Enterprise Developer and Standard Developer, so you can test against the edition you run in production).
- Use containers for throwaway instances:

```bash
docker run -e "ACCEPT_EULA=Y" -e "MSSQL_SA_PASSWORD=<StrongPassword>" \
  -e "MSSQL_MEMORY_LIMIT_MB=4096" -e "MSSQL_PID=Developer" \
  -p 1433:1433 --name sql-dev -d mcr.microsoft.com/mssql/server:2022-latest
```

- Match production compatibility level, collation and RCSI setting. Most "works on my machine" bugs come from these differences.
- Use SIMPLE recovery and small Query Store size.
- Never copy production data without masking it first (I.3).

### M.6 Azure SQL Database profiles

| Workload | Suggested start | Why |
|---|---|---|
| Steady OLTP | vCore General Purpose, provisioned, 4–8 vCores | Predictable cost |
| Latency-sensitive OLTP | Business Critical | Local SSD, built-in readable secondary |
| Large or fast-growing (over 4 TB) | Hyperscale | Up to 128 TB, fast scale, named replicas |
| Spiky or idle dev databases | General Purpose **serverless**, auto-pause 60 min | Pay per second of use; first connection after pause waits for resume |
| Many small tenant databases | Elastic pool | Share vCores across databases |

```bash
# Serverless General Purpose database, 0.5–4 vCores, auto-pause after 60 minutes
az sql db create --resource-group <rg> --server <server> --name <db> \
  --edition GeneralPurpose --compute-model Serverless --family Gen5 \
  --min-capacity 0.5 --capacity 4 --auto-pause-delay 60 \
  --backup-storage-redundancy Zone
```

```sql
-- Database-scoped settings you still control in Azure SQL Database
ALTER DATABASE SCOPED CONFIGURATION SET MAXDOP = 8;
ALTER DATABASE SCOPED CONFIGURATION SET OPTIMIZE_FOR_AD_HOC_WORKLOADS = ON;
ALTER DATABASE CURRENT SET COMPATIBILITY_LEVEL = 160;   -- 170 when ready
```

In Azure SQL Database you **cannot** change `max server memory`, tempdb files, trace flags or most `sp_configure` options. Microsoft manages them. RCSI and Query Store are on by default.

### M.7 Amazon RDS for SQL Server parameter group

On RDS you change server settings through a **DB parameter group**, not `sp_configure`. Parameter names match the `sp_configure` names.

```bash
# Create a custom parameter group (family matches engine and major version, e.g. sqlserver-ee-16.0 for 2022 EE)
aws rds create-db-parameter-group \
  --db-parameter-group-name <pg-name> \
  --db-parameter-group-family sqlserver-ee-16.0 \
  --description "OLTP profile"

# OLTP starting values
aws rds modify-db-parameter-group --db-parameter-group-name <pg-name> --parameters \
  "ParameterName='max degree of parallelism',ParameterValue=4,ApplyMethod=immediate" \
  "ParameterName='cost threshold for parallelism',ParameterValue=50,ApplyMethod=immediate" \
  "ParameterName='optimize for ad hoc workloads',ParameterValue=1,ApplyMethod=immediate"

# Attach it to the instance (static parameters need a reboot)
aws rds modify-db-instance --db-instance-identifier <instance> \
  --db-parameter-group-name <pg-name> --apply-immediately
```

- RDS sets `max server memory` for you from the instance class. Change it only if you understand the formula ⚠️ VERIFY the current RDS default formula for `max server memory (mb)`.
- Check the family name for SQL Server 2025 with `aws rds describe-db-engine-versions --engine sqlserver-ee` ⚠️ VERIFY.
- Database-level settings (RCSI, Query Store, compatibility level) are plain T-SQL on RDS, as on SQL Server.

**Official docs:** [Server configuration options](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/server-configuration-options-sql-server) · [Columnstore indexes overview](https://learn.microsoft.com/en-us/sql/relational-databases/indexes/columnstore-indexes-overview) · [Resource Governor](https://learn.microsoft.com/en-us/sql/relational-databases/resource-governor/resource-governor) · [Azure SQL serverless](https://learn.microsoft.com/en-us/azure/azure-sql/database/serverless-tier-overview) · [ALTER DATABASE SCOPED CONFIGURATION](https://learn.microsoft.com/en-us/sql/t-sql/statements/alter-database-scoped-configuration-transact-sql) · [RDS SQL Server parameters](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_WorkingWithParamGroups.html)

## N. Troubleshooting & Anti-Patterns

### N.1 Symptom → likely cause → fix

| Symptom | Likely cause | How to confirm | Fix |
|---|---|---|---|
| Whole server slow, CPU near 100% | One or two expensive queries; plan regression; missing index | Query Store "Top resource consuming queries"; `sys.dm_exec_query_stats` | Tune or force the last good plan (F.3); add index; check parallelism settings |
| A query became slow overnight | Plan regression after stats update or parameter sniffing | Query Store "Regressed queries"; several plans for one query | Force good plan; turn on automatic plan correction; PSP optimization (compat 160+) |
| Many sessions waiting, low CPU | Blocking | `sys.dm_exec_requests` `blocking_session_id`; blocked process report (XE) | Find the head blocker; shorten transactions; turn on RCSI |
| Deadlock errors (1205) | Two transactions lock the same objects in different order | `system_health` XE session `xml_deadlock_report` | Access tables in the same order; add supporting indexes; RCSI |
| Log file full (9002) | No log backups (FULL recovery), open transaction, AG/replication/CDC lag | `sys.databases.log_reuse_wait_desc` | Take log backup; kill/commit long transaction; fix the lagging reader (K.5) |
| tempdb full or contention | Large sorts/spills, version store growth, few tempdb files | `sys.dm_db_file_space_usage`; `PAGELATCH_*` waits on tempdb pages | More equal files; find spilling queries; end long snapshot transactions |
| `RESOURCE_SEMAPHORE` waits | Huge memory grants | `sys.dm_exec_query_memory_grants` | Fix estimates (stats); memory grant feedback (compat 140+); Resource Governor caps |
| `PAGEIOLATCH_*` high, PLE dropping | Buffer pool too small or scans of big tables | E.2; `sys.dm_io_virtual_file_stats` latency | Add indexes, compression, more memory; faster storage |
| `WRITELOG` high | Slow log disk or many tiny commits | Log file write latency in `sys.dm_io_virtual_file_stats` | Faster log storage; batch commits; delayed durability only if loss is acceptable |
| `THREADPOOL` waits, logins hang | Worker threads exhausted, usually by blocking or too much parallelism | `sys.dm_os_schedulers`; DAC connection | Fix the blocking chain; raise CTFP; do not just raise max worker threads |
| AG secondary falling behind | Network, slow redo, long-running queries on the secondary | `sys.dm_hadr_database_replica_states` (`log_send_queue_size`, `redo_queue_size`) | Fix network/IO; check blocking on secondary; split heavy work |
| Azure SQL errors 40613, 40197, 40501 | Transient failover or throttling | Error number, Resource Health | Retry with backoff (D.3); scale up if 40501/10928 repeat |
| Azure SQL DB hits log rate limits | `LOG_RATE_GOVERNOR` wait, bulk loads | `sys.dm_db_resource_stats.avg_log_write_percent` | Batch smaller; higher tier; Hyperscale |
| Serverless first query is slow | Database was auto-paused | Activity log shows resume | Longer auto-pause delay or disable it (`-1`) for user-facing apps |
| RDS storage full | Growth, log not truncating | CloudWatch `FreeStorageSpace` | Turn on storage autoscaling; fix log reuse cause |
| Error 18456 (login failed) | Wrong password, wrong default database, disabled login, wrong auth mode | State number in the error log | Fix per state; check mixed mode; check contained users |
| Corruption errors 823/824/825 | Storage problem | `msdb.dbo.suspect_pages`; `DBCC CHECKDB` | Fix storage first; restore from backup; page restore (Enterprise online). `REPAIR_ALLOW_DATA_LOSS` is the last resort |

```sql
-- First look during an incident: what is running, waiting and blocking
SELECT r.session_id, r.status, r.wait_type, r.wait_time, r.blocking_session_id,
       r.cpu_time, r.logical_reads, DB_NAME(r.database_id) AS db,
       SUBSTRING(t.text, 1, 200) AS sql_text
FROM sys.dm_exec_requests AS r
CROSS APPLY sys.dm_exec_sql_text(r.sql_handle) AS t
WHERE r.session_id <> @@SPID
ORDER BY r.cpu_time DESC;

-- Why can't the log be reused?
SELECT name, recovery_model_desc, log_reuse_wait_desc FROM sys.databases;
```

```bash
# When nothing else responds: connect with the Dedicated Admin Connection (DAC)
sqlcmd -S admin:<server> -E           # Windows auth; for remote DAC, 'remote admin connections' must be 1
```

### N.2 Anti-patterns

| Anti-pattern | Why it hurts | Do this instead |
|---|---|---|
| Leaving `max server memory` at the default 2147483647 | SQL Server takes almost all RAM; the OS starts paging | Set it (C.1) |
| `NOLOCK` everywhere | Dirty, missing or duplicated rows | RCSI |
| Shrinking data files on a schedule | Heavy fragmentation; the file grows back | Shrink only once, after a real one-off size drop |
| Auto-growth in 1 MB or percent steps | Many small growths; too many VLFs; pauses | Fixed MB growth sized to the workload (C.5, K.5) |
| FULL recovery model with no log backups | Log grows until the disk fills | Log backups, or SIMPLE if point-in-time restore is not needed |
| Rebuilding every index every night | Wastes I/O and log; little gain on SSD | Update statistics often; rebuild only when it helps (K.4) |
| Trusting backups without restoring them | You find out the backup is bad during an outage | Regular restore tests (`Test-DbaLastBackup`) |
| `sa` or sysadmin for applications | Any SQL injection owns the server | Least-privilege roles (I.2) |
| `xp_cmdshell` enabled "just in case" | Gives OS command access from T-SQL | Keep it off |
| Scalar UDFs and cursors in hot paths | Row-by-row work; blocks parallelism (before inlining) | Set-based SQL; check scalar UDF inlining (compat 150+) |
| Functions on columns in `WHERE` (`WHERE YEAR(order_date) = 2026`) | Index cannot seek | Rewrite as a range |
| Implicit conversions (`nvarchar` parameter vs `varchar` column) | Scans instead of seeks | Match data types |
| One giant tempdb file | Allocation contention | Several equal files (C.5) |
| MAXDOP 1 server-wide to "fix" CXPACKET | Hides the real cause; slows big queries | Raise CTFP, tune the query, set MAXDOP to NUMA-aware value |
| Turning on many trace flags copied from blogs | Many are obsolete in 2019+ or change behaviour unexpectedly | Use database scoped configuration and documented options |
| Ignoring Azure transient errors in the app | Failovers become user-visible errors | Retry logic with backoff (D.3) |
| Treating RDS Multi-AZ standby as a read replica | The standby is not readable | Use read replicas (Enterprise) for reads |

> ⚠️ Danger: `DBCC CHECKDB ... REPAIR_ALLOW_DATA_LOSS` deletes damaged data to make the database consistent. Use it only when there is no good backup, and take a copy first.

**Official docs:** [Troubleshoot high CPU](https://learn.microsoft.com/en-us/troubleshoot/sql/database-engine/performance/troubleshoot-high-cpu-usage-issues) · [Troubleshoot a full transaction log (9002)](https://learn.microsoft.com/en-us/sql/relational-databases/logs/troubleshoot-a-full-transaction-log-sql-server-error-9002) · [Understand and resolve blocking](https://learn.microsoft.com/en-us/troubleshoot/sql/database-engine/performance/understand-resolve-blocking) · [Deadlocks guide](https://learn.microsoft.com/en-us/sql/relational-databases/sql-server-deadlocks-guide) · [Diagnostic connection for administrators](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/diagnostic-connection-for-database-administrators) · [Troubleshoot Azure SQL connectivity](https://learn.microsoft.com/en-us/azure/azure-sql/database/troubleshoot-common-errors-issues)

## O. Quick Reference & Checklists

### O.1 New server checklist (SQL Server on a VM or on-premises)

- [ ] Supported version and latest CU installed (K.2). Edition matches what you licensed.
- [ ] Data, log, tempdb and backups on separate volumes; 64 KB allocation unit on Windows data/log volumes.
- [ ] Instant file initialization granted to the service account (Windows; Linux has it by default for data files).
- [ ] "Lock pages in memory" decided and documented (Windows).
- [ ] `max server memory (MB)` set; `min server memory` left low unless you have a reason.
- [ ] MAXDOP and cost threshold for parallelism set (C.2).
- [ ] tempdb: equal-size files, fixed growth (C.5).
- [ ] `optimize for ad hoc workloads`, `backup compression default`, `backup checksum default` on.
- [ ] `remote admin connections` on (DAC reachable remotely).
- [ ] Windows/Entra authentication preferred; `sa` disabled or renamed; strong password policy.
- [ ] TLS enforced; certificate from a trusted CA (C.9).
- [ ] `xp_cmdshell`, CLR (unless needed), Ad Hoc Distributed Queries off.
- [ ] Model database: sensible initial size, growth, recovery model.
- [ ] Database Mail and SQL Agent alerts for severity 17–25 and errors 823, 824, 825.
- [ ] Error log count raised (for example 30) and recycled weekly.

### O.2 Before go-live checklist

- [ ] Backups (full, differential, log) scheduled; **restore tested** and timed against RTO.
- [ ] RPO/RTO agreed and HA/DR built to match (G.5).
- [ ] Failover tested (AG, FCI, Azure failover group, RDS Multi-AZ reboot with failover).
- [ ] CHECKDB scheduled (or on a restored copy) (K.3).
- [ ] Index and statistics jobs scheduled (K.4).
- [ ] Query Store on, `READ_WRITE`, with enough storage.
- [ ] RCSI decision made and tested.
- [ ] Compatibility level set and tested.
- [ ] Monitoring and alerts: CPU, waits, blocking, log space, disk, AG lag, failed jobs (J.1).
- [ ] Least-privilege logins for apps; auditing on where required; TDE / Always Encrypted where required.
- [ ] Application has retry logic for transient errors (D.3) and uses the listener / failover group endpoint.
- [ ] Load test run at expected peak plus headroom.

### O.3 Monthly checklist

- [ ] Apply the latest CU after testing (or confirm managed maintenance ran).
- [ ] Review Query Store regressed and top-consuming queries.
- [ ] Review wait statistics trend.
- [ ] Review unused and missing indexes (H.6).
- [ ] Check data and log file growth; plan capacity for the next 6–12 months.
- [ ] Check VLF counts (K.5).
- [ ] Review failed logins and audit findings.
- [ ] Confirm a restore test ran and passed.
- [ ] Check support end dates for your version (A.12) and Azure/AWS retirement notices.

### O.4 Key numbers

| Item | Value |
|---|---|
| `max server memory` default | 2147483647 MB (effectively "all") |
| Cost threshold for parallelism default | 5 |
| MAXDOP default (setup 2019+) | Based on cores per NUMA node, max 8 per guideline |
| tempdb data files at setup | One per logical core, up to 8 |
| tempdb defaults (2016+) | 8 MB initial size, 64 MB growth per file |
| Standard edition limits (2025) | Lesser of 4 sockets or 32 cores; 256 GB buffer pool |
| Express edition limits (2025) | 4 cores; 1,410 MB buffer pool; 50 GB per database |
| Basic AG (Standard) | 2 replicas, 1 database per AG |
| AG session timeout default | 10 seconds |
| AG health check timeout default | 30,000 ms |
| AG failure condition level default | 3 |
| Azure SQL DB PITR retention | 1–35 days (default 7) |
| Azure serverless auto-pause delay | 15–10,080 minutes (default 60); `-1` disables |
| Azure Hyperscale max size | 128 TB |
| Hyperscale HA replicas / named replicas | 0–4 / up to 30 |
| Azure SQL free offer | 100,000 vCore-seconds and 32 GB storage per month, per database |
| Columnstore compressed rowgroup | Up to 1,048,576 rows; bulk load direct to compressed at 102,400+ |
| Azure transient error numbers | 40613, 40197, 40501, 10928, 10929, 49918, 49919, 49920 |
| Azure Data Studio | Retired 2026-02-28 |
| Azure SQL database watcher | Preview; no new or edited watchers from 2026-11-09; stops 2027-04-30 |
| RDS Performance Insights | End of life mid-2026 (date ⚠️ VERIFY); replaced by CloudWatch Database Insights |

### O.5 Where to change a setting

| Setting type | SQL Server | Azure SQL Database | Azure SQL MI | Amazon RDS |
|---|---|---|---|---|
| Server options | `sp_configure` / `mssql-conf` (Linux) | Not available | Some `sp_configure` options | DB parameter group |
| Database options | `ALTER DATABASE` | `ALTER DATABASE` | `ALTER DATABASE` | `ALTER DATABASE` |
| Per-database query settings | `ALTER DATABASE SCOPED CONFIGURATION` | Same | Same | Same |
| Trace flags | Startup parameter or `DBCC TRACEON` | Not available | Limited set | Parameter group, limited set ⚠️ VERIFY |
| Size / compute | Hardware or VM size | Service tier, vCores | Service tier, vCores | Instance class |

**Official docs:** [Server configuration options](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/server-configuration-options-sql-server) · [Performance center for SQL Server](https://learn.microsoft.com/en-us/sql/relational-databases/performance/performance-center-for-sql-server-database-engine-and-azure-sql-database) · [Checklist: Best practices for SQL Server on Azure VMs](https://learn.microsoft.com/en-us/azure/azure-sql/virtual-machines/windows/performance-guidelines-best-practices-checklist) · [Azure SQL Database resource limits](https://learn.microsoft.com/en-us/azure/azure-sql/database/resource-limits-vcore-single-databases) · [Best practices for RDS SQL Server](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_BestPractices.html)

## Sources

- [SQL Server documentation (Microsoft Learn)](https://learn.microsoft.com/en-us/sql/sql-server/)
- [Server memory configuration options](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/server-memory-server-configuration-options)
- [Install SQL Server on Linux (Ubuntu)](https://learn.microsoft.com/en-us/sql/linux/quickstart-install-connect-ubuntu)
- [mssql-conf](https://learn.microsoft.com/en-us/sql/linux/sql-server-linux-configure-mssql-conf)
- [Azure SQL documentation](https://learn.microsoft.com/en-us/azure/azure-sql/)
- [Configure the max degree of parallelism](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/configure-the-max-degree-of-parallelism-server-configuration-option)
- [Configure the cost threshold for parallelism](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/configure-the-cost-threshold-for-parallelism-server-configuration-option)
- [Configure max worker threads](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/configure-the-max-worker-threads-server-configuration-option)
- [tempdb database](https://learn.microsoft.com/en-us/sql/relational-databases/databases/tempdb-database)
- [Monitor performance by using the Query Store](https://learn.microsoft.com/en-us/sql/relational-databases/performance/monitoring-performance-by-using-the-query-store)
- [Optimized locking](https://learn.microsoft.com/en-us/sql/relational-databases/performance/optimized-locking)
- [Editions and supported features of SQL Server 2025](https://learn.microsoft.com/en-us/sql/sql-server/editions-and-components-of-sql-server-2025)
- [Backup compression (including ZSTD in 2025)](https://learn.microsoft.com/en-us/sql/relational-databases/backup-restore/backup-compression-sql-server)
- [Always On availability groups overview](https://learn.microsoft.com/en-us/sql/database-engine/availability-groups/windows/overview-of-always-on-availability-groups-sql-server)
- [Azure SQL Database serverless](https://learn.microsoft.com/en-us/azure/azure-sql/database/serverless-tier-overview)
- [Hyperscale replicas](https://learn.microsoft.com/en-us/azure/azure-sql/database/service-tier-hyperscale-replicas)
- [Failover groups overview (Azure SQL Database)](https://learn.microsoft.com/en-us/azure/azure-sql/database/failover-group-sql-db)
- [Database watcher overview (retirement notice)](https://learn.microsoft.com/en-us/azure/azure-sql/database-watcher-overview)
- [What's happening to Azure Data Studio](https://learn.microsoft.com/en-us/azure-data-studio/whats-happening-azure-data-studio)
- [Azure SQL Database free offer](https://learn.microsoft.com/en-us/azure/azure-sql/database/free-offer)
- [Amazon RDS for SQL Server](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_SQLServer.html)
- [RDS SQL Server Multi-AZ deployments](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_SQLServerMultiAZ.html)
- [RDS SQL Server read replicas](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/SQLServer.ReadReplicas.html)
- [RDS SQL Server licensing (including bring your own media)](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/SQLServer.Concepts.General.Licensing.html)
- [CloudWatch Database Insights](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Database-Insights.html)
- [Amazon RDS Proxy](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.html)

# SQL Server / Azure SQL — Architecture, Configuration & Efficiency Guide

> Commands reference: [../sqlserver.md](../sqlserver.md)
> Versions covered: SQL Server 2019 (15.x), SQL Server 2022 (16.x) and SQL Server 2025 (17.x, generally available 2025-11-18) · Editions / services: Enterprise, Standard, Express, Developer (2019/2022), Enterprise Developer and Standard Developer (2025), Web (2019/2022 only; discontinued in 2025), Azure SQL Database (DTU and vCore: General Purpose, Business Critical, Hyperscale; provisioned and serverless; elastic pools), Azure SQL Managed Instance (General Purpose, Next-gen General Purpose, Business Critical), SQL Server on Azure VMs, Amazon RDS for SQL Server (and RDS Custom)
> Last verified: 2026-12-12 (lifecycle dates, editions limits, Linux install, container settings and Arc status checked against Microsoft Learn on this date)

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

<!-- Sections C-O are placeholders so links in this guide resolve. Replace each one when the section is written. -->

## C. Configuration Reference

> **Planned: not written yet** (see the handbook's [PROGRESS.md](../../PROGRESS.md)). Until it is, use the [command file](../sqlserver.md) and the Microsoft Learn pages in [Sources](#sources).

### C.1 Memory

Key setting: `max server memory (MB)`. Never leave the default (`2147483647`); leave room for the OS, thread stacks and other processes. Dynamic (`RECONFIGURE`).

### C.7 Transactions, locking and recovery

Key settings to cover: RCSI (`READ_COMMITTED_SNAPSHOT`), Accelerated Database Recovery, optimized locking (2025), delayed durability (risk of losing committed transactions on a crash), recovery model.

## D. Connection Management & Pooling

> **Planned: not written yet** (see the handbook's [PROGRESS.md](../../PROGRESS.md)). Until it is, use the [command file](../sqlserver.md) and the Microsoft Learn pages in [Sources](#sources).

## E. Caching & Resource Optimization

> **Planned: not written yet** (see the handbook's [PROGRESS.md](../../PROGRESS.md)). Until it is, use the [command file](../sqlserver.md) and the Microsoft Learn pages in [Sources](#sources).

## F. Performance Tuning

> **Planned: not written yet** (see the handbook's [PROGRESS.md](../../PROGRESS.md)). Until it is, use the [command file](../sqlserver.md) and the Microsoft Learn pages in [Sources](#sources).

## G. Scalability & High Availability

> **Planned: not written yet** (see the handbook's [PROGRESS.md](../../PROGRESS.md)). Until it is, use the [command file](../sqlserver.md) and the Microsoft Learn pages in [Sources](#sources).

## H. Resource Utilization & Cost Optimization

> **Planned: not written yet** (see the handbook's [PROGRESS.md](../../PROGRESS.md)). Until it is, use the [command file](../sqlserver.md) and the Microsoft Learn pages in [Sources](#sources).

## I. Security & Access Management

> **Planned: not written yet** (see the handbook's [PROGRESS.md](../../PROGRESS.md)). Until it is, use the [command file](../sqlserver.md) and the Microsoft Learn pages in [Sources](#sources).

## J. Monitoring & Observability

> **Planned: not written yet** (see the handbook's [PROGRESS.md](../../PROGRESS.md)). Until it is, use the [command file](../sqlserver.md) and the Microsoft Learn pages in [Sources](#sources).

## K. Maintenance & Administration

> **Planned: not written yet** (see the handbook's [PROGRESS.md](../../PROGRESS.md)). Until it is, use the [command file](../sqlserver.md) and the Microsoft Learn pages in [Sources](#sources).

### K.2 Upgrades and patching

Upgrade the engine first, keep the database compatibility level, capture a Query Store baseline, then raise the level (150 = 2019, 160 = 2022, 170 = 2025).

## L. Extensions, Plugins & Ecosystem

> **Planned: not written yet** (see the handbook's [PROGRESS.md](../../PROGRESS.md)). Until it is, use the [command file](../sqlserver.md) and the Microsoft Learn pages in [Sources](#sources).

## M. Workload Profiles (Production-Ready Configurations)

> **Planned: not written yet** (see the handbook's [PROGRESS.md](../../PROGRESS.md)). Until it is, use the [command file](../sqlserver.md) and the Microsoft Learn pages in [Sources](#sources).

## N. Troubleshooting & Anti-Patterns

> **Planned: not written yet** (see the handbook's [PROGRESS.md](../../PROGRESS.md)). Until it is, use the [command file](../sqlserver.md) and the Microsoft Learn pages in [Sources](#sources).

## O. Quick Reference & Checklists

> **Planned: not written yet** (see the handbook's [PROGRESS.md](../../PROGRESS.md)). Until it is, use the [command file](../sqlserver.md) and the Microsoft Learn pages in [Sources](#sources).

## Sources

- [SQL Server documentation (Microsoft Learn)](https://learn.microsoft.com/en-us/sql/sql-server/)
- [Server memory configuration options](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/server-memory-server-configuration-options)
- [Install SQL Server on Linux (Ubuntu)](https://learn.microsoft.com/en-us/sql/linux/quickstart-install-connect-ubuntu)
- [mssql-conf](https://learn.microsoft.com/en-us/sql/linux/sql-server-linux-configure-mssql-conf)
- [Azure SQL documentation](https://learn.microsoft.com/en-us/azure/azure-sql/)

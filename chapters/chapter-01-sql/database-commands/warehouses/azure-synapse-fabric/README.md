# Azure Synapse Analytics & Microsoft Fabric Data Warehouse — Architecture, Configuration & Efficiency Guide

> Commands reference: [../azure-synapse-fabric.md](../azure-synapse-fabric.md)
> Versions covered: Azure Synapse Analytics (Gen2 dedicated SQL pool, `DW100c`–`DW30000c`; serverless SQL pool; Apache Spark pools) and Microsoft Fabric (F SKUs `F2`–`F2048`; Fabric Data Warehouse; Lakehouse SQL analytics endpoint), as documented on Microsoft Learn in December 2026 · Editions / services: Synapse dedicated SQL pool (formerly SQL DW, provisioned), Synapse serverless SQL pool (pay per TB processed), Synapse Spark pools, Synapse pipelines, Fabric capacity (F SKU, trial, Power BI Premium P SKU legacy), Fabric Warehouse, SQL analytics endpoint, Fabric Spark, Data Factory in Fabric, Power BI Direct Lake
> Last verified: 2026-12-17 (dedicated pool service levels, memory and concurrency limits, result set caching, serverless data-processed billing and cost control, Fabric throttling stages, Fabric Warehouse result set caching, query insights views, data clustering and time travel checked against Microsoft Learn on this date; items marked ⚠️ VERIFY were not re-checked)

**How to read this guide.** The command file ([../azure-synapse-fabric.md](../azure-synapse-fabric.md)) shows *how to use* these services: endpoints, distribution DDL, CTAS, `COPY INTO`, PolyBase, CETAS, workload groups, DMVs, `OPENROWSET`, clone and time-travel syntax, plus interview questions. This guide shows *how to run them well*: how the engines are built, which knobs exist (and which are hidden by the managed service), at which scope each setting lives, and how to get the most work out of the fewest DWUs, terabytes scanned and capacity units (CU). Every feature carries one label: `Native` (built into the engine, no extra cost beyond normal compute/storage) · `Native (paid edition / license)` (needs a higher SKU or extra paid option) · `Managed-service only` (exists only because this is a managed Azure/Fabric service: portal, ARM, capacity admin settings) · `External tool (OSS)` · `External tool (commercial)`. "Default" always means the documented out-of-the-box value. "Starting point" is a rule of thumb to begin load testing from, never a promise of the best value. Items marked ⚠️ VERIFY could not be confirmed on Microsoft Learn on the verification date: check them before you rely on them.

**Four products, four rule sets (never blend them).** "Synapse" and "Fabric" are umbrella names. Each engine below has its own billing model, its own knobs and its own limits. This guide gives each one its own sub-section and never mixes their settings:

| Engine | What it is | You pay for | You size it with | Main knobs you own |
|---|---|---|---|---|
| **Synapse dedicated SQL pool** | Provisioned MPP warehouse, T-SQL, 60 distributions | Compute per hour at the chosen `DWxxxc` level (0 when paused) + storage | Service level (`DW100c`–`DW30000c`) | Distribution, index type, partitioning, statistics, result set caching, materialized views, workload groups, pause/scale |
| **Synapse serverless SQL pool** | On-demand T-SQL over files in the lake (Parquet, Delta, CSV, JSON) | Data processed per TB (minimum 10 MB per query) | Nothing to size; built-in endpoint per workspace | File format and size, folder layout, `filepath()` pruning, statistics, views/external tables, cost-control limits |
| **Synapse Spark pool** | Managed Apache Spark clusters | vCore-hours while nodes run | Node size, node count, autoscale, auto-pause | Node size/family, autoscale min/max, auto-pause delay, Spark config, library management |
| **Fabric Warehouse / SQL analytics endpoint** | Serverless-style T-SQL engine over Delta Parquet in OneLake, inside a shared Fabric capacity | The capacity (F SKU) per hour (0 when paused) + OneLake storage; optional overage billing | Capacity SKU (`F2`–`F2048`) shared by every Fabric workload in it | Capacity size, surge protection, V-Order, data clustering, statistics, result set caching, table design, workspace placement |

**Where settings live (read this first).** None of these engines has a config file you can edit. Settings live in six layers:

| Layer | How you change it | Change scope (this guide's wording) |
|---|---|---|
| Azure resource (workspace, pool, Fabric capacity) | Azure portal, `az synapse ...`, `az fabric ...`, ARM/Bicep/Terraform | `managed-service only` (scale and pause are online operations but cancel running queries on dedicated pools) |
| Database options | `ALTER DATABASE <db> SET ...` (result set caching, auto statistics, V-Order, encryption) | `dynamic` per database/item; some must run in `master` |
| Database objects | `CREATE/ALTER TABLE ... WITH (DISTRIBUTION, CLUSTERED COLUMNSTORE INDEX, PARTITION, CLUSTER BY)`, `CREATE STATISTICS`, `CREATE MATERIALIZED VIEW`, `CREATE WORKLOAD GROUP/CLASSIFIER` | `dynamic`, but table shape changes need a rebuild (CTAS + rename) |
| Session settings | `SET RESULT_SET_CACHING`, `SET LABEL` via `OPTION (LABEL = ...)`, query hints | `session-level` |
| Fabric tenant / capacity admin settings | Fabric Admin portal (tenant settings, capacity settings: surge protection, notifications, workloads) | `managed-service only` |
| Hidden engine internals | Memory, parallelism, tempdb sizing, file layout, compaction, Fabric SQL pool sizing | `not configurable (managed)` |

**Product status and direction (2026).** Every Synapse page on Microsoft Learn now carries a tip that steers new projects to Microsoft Fabric and links to a migration guide and the Fabric Migration Assistant. Synapse dedicated SQL pool, serverless SQL pool and Spark pools are still supported, still receive fixes and still have SLAs, but new warehouse features (data clustering, Fabric result set caching, query insights, zero-copy clone, time travel) land in Fabric. No retirement date for Synapse dedicated or serverless SQL pools was published on the verification date ⚠️ VERIFY before quoting one. Practical advice: keep running stable Synapse estates, but design new work for Fabric, and plan migrations with the Migration Assistant (section [B.9](#b9-migrating-from-synapse-dedicated-sql-pool-to-fabric-warehouse)).

**No prices in this guide.** Prices change by region, currency and agreement. Use the official pages: [Microsoft Fabric pricing](https://azure.microsoft.com/pricing/details/microsoft-fabric/) and [Azure Synapse Analytics pricing](https://azure.microsoft.com/pricing/details/synapse-analytics/).

---

## ⚡ Efficiency at a Glance

| Lever | What it saves | Type | Where configured | Section |
|---|---|---|---|---|
| Pause dedicated SQL pools and Fabric capacities outside working hours | All compute billing while paused (storage still billed) | Managed | Portal, `az synapse sql pool pause`, Fabric capacity suspend, automation runbook | [H](#h-resource-utilization--cost-optimization) |
| Right-size `DWxxxc` / F SKU from measured use, not from peak guesses | Paying for idle DWUs or CUs 24×7 | Managed | Service objective / capacity SKU | [H](#h-resource-utilization--cost-optimization) |
| Hash-distribute big fact tables on a high-cardinality join column; replicate small dimensions | Data movement (shuffle/broadcast) that dominates query time | Native | `CREATE TABLE ... WITH (DISTRIBUTION = ...)` | [F](#f-performance-tuning) |
| Keep clustered columnstore row groups near 1,048,576 rows (load with a bigger resource class, rebuild when trimmed) | Scan I/O, CPU and poor compression | Native | Load process, `ALTER INDEX ... REBUILD` | [F](#f-performance-tuning), [K](#k-maintenance--administration) |
| Do not over-partition dedicated pool tables (≈ 1M rows per distribution per partition) | Tiny row groups, slow scans, wasted metadata | Native | `PARTITION (...)` clause | [C](#c-configuration-reference) |
| Result set caching for repeated dashboard queries | Compute and concurrency slots on cache hits | Native | `ALTER DATABASE ... SET RESULT_SET_CACHING ON` (dedicated, off by default; Fabric, on by default) | [E](#e-caching--resource-optimization) |
| Materialized views for repeated aggregations (dedicated pool) | Repeated joins/aggregations at query time | Native | `CREATE MATERIALIZED VIEW` | [E](#e-caching--resource-optimization) |
| Workload groups with `CAP_PERCENTAGE_RESOURCE` and importance | Noisy ETL starving BI; over-sized memory grants | Native | `CREATE WORKLOAD GROUP` / `CLASSIFIER` | [C](#c-configuration-reference), [D](#d-connection-management--pooling) |
| Serverless: Parquet/Delta + folder partitions + `filepath()` + explicit column list | TB processed per query (the whole bill) | Native | Lake layout, query text | [F](#f-performance-tuning) |
| Serverless cost-control limits (daily/weekly/monthly TB) | Runaway serverless bills | Native | `sp_set_data_processed_limit` or Synapse Studio | [H](#h-resource-utilization--cost-optimization) |
| Fabric: keep V-Order on for read-heavy tables, use data clustering on selective filter columns | CU and time per query via file skipping | Native | Warehouse setting, `WITH (CLUSTER BY (...))` | [F](#f-performance-tuning) |
| Fabric surge protection + capacity notifications | One runaway job throttling every workload in the capacity | Managed | Fabric Admin portal → capacity settings | [H](#h-resource-utilization--cost-optimization) |
| Separate capacities (or workspaces) for ETL and BI in Fabric | Interactive rejection caused by background carry-forward | Managed | Workspace → capacity assignment | [G](#g-scalability--high-availability) |
| Power BI Direct Lake instead of Import refresh or DirectQuery | Refresh compute, duplicate storage, DirectQuery CU per visual | Native (paid edition / license) | Semantic model storage mode | [D](#d-connection-management--pooling) |
| Spark pool auto-pause and autoscale | Idle vCore-hours | Managed | Spark pool settings | [C](#c-configuration-reference) |
| Batch loads (`COPY INTO` with large files, no singleton `INSERT`) | Tiny files/row groups, per-statement overhead, Fabric CU | Native | Load pipelines | [F](#f-performance-tuning) |
| Use query insights / `sys.dm_pdw_*` to find the top 20 queries before scaling | Scaling up to hide two bad queries | Native | T-SQL | [J](#j-monitoring--observability) |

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

All examples use **FoodRun**, a made-up food-delivery app. Its warehouse holds `orders` (one row per order, the big fact table), `order_items` (lines of each order, the biggest table), `deliveries` (one row per delivery attempt), `restaurants` and `couriers` (small dimensions).

### A.1 The pieces

| Piece | Product | What it does |
|---|---|---|
| Synapse workspace | Synapse | Azure resource that groups pools, pipelines, linked services, a managed identity and a primary ADLS Gen2 account. Has a dedicated endpoint (`<ws>.sql.azuresynapse.net`), a serverless endpoint (`<ws>-ondemand.sql.azuresynapse.net`) and a dev endpoint for Studio |
| Dedicated SQL pool | Synapse | One provisioned MPP database. Compute (nodes) and storage (Azure Storage) are separate, so you can pause compute and keep data |
| Control node | Synapse dedicated | Receives every connection, parses T-SQL, builds a distributed plan (the "DSQL plan"), coordinates steps, returns results. One per pool |
| Compute nodes | Synapse dedicated | 1 to 60 nodes, depending on the service level. Each runs a SQL Server engine over a subset of the 60 distributions |
| Distributions | Synapse dedicated | Always **60** storage buckets per pool. Each table row lives in exactly one distribution (hash, round-robin) or in all of them (replicated, as a cached copy per node) |
| Data Movement Service (DMS) | Synapse dedicated | Moves rows between distributions/nodes when a join or aggregation needs it (shuffle, broadcast). Data movement is usually the biggest cost in a slow query |
| Serverless SQL pool | Synapse | Built-in, always-on, auto-scaling distributed query engine (Polaris) that reads files in the lake. No storage of its own except metadata (views, external tables, credentials) |
| Spark pool | Synapse | A definition of a Spark cluster (node size, count, autoscale). Clusters spin up per session and auto-pause |
| Fabric capacity | Fabric | A pool of capacity units (CU) bought as an F SKU. Every Fabric item in workspaces assigned to it (Warehouse, Spark, Dataflows, Power BI, Real-Time Intelligence) shares it |
| Fabric Warehouse | Fabric | Read/write T-SQL warehouse. Stores tables as Delta Lake (Parquet + transaction log) in OneLake. Compute is serverless, distributed (same Polaris engine family as Synapse serverless) and auto-scales inside the capacity |
| SQL analytics endpoint | Fabric | Read-only T-SQL endpoint created automatically for each Lakehouse (and mirrored database). Reads the Lakehouse Delta tables; you can add views, functions and security |
| OneLake | Fabric | One logical data lake per tenant (built on ADLS Gen2). Shortcuts point to other storage without copying |

### A.2 Process model: MPP versus serverless

**Dedicated SQL pool (provisioned MPP).** You buy a fixed amount of compute measured in cDWU (compute Data Warehouse Units; the `c` in `DW1000c` means Gen2). More cDWU means more compute nodes and more memory. The control node turns each query into steps; each step runs in parallel on all 60 distributions, then DMS moves data if needed. Concurrency is limited by memory: every query gets a memory grant from its resource class or workload group, and queries that do not fit wait in a queue.

Service levels, nodes and memory (from Microsoft Learn, *Memory and concurrency limits*):

| Service level | Compute nodes | Distributions per node | Memory per pool (GB) | Max concurrent queries (workload groups) | Min `REQUEST_MIN_RESOURCE_GRANT_PERCENT` |
|---|---|---|---|---|---|
| DW100c | 1 | 60 | 60 | 4 | 25 |
| DW200c | 1 | 60 | 120 | 8 | 12.5 |
| DW300c | 1 | 60 | 180 | 12 | 8 |
| DW400c | 1 | 60 | 240 | 16 | 6.25 |
| DW500c | 1 | 60 | 300 | 20 | 5 |
| DW1000c | 2 | 30 | 600 | 32 | 3 |
| DW1500c | 3 | 20 | 900 | 32 | 3 |
| DW2000c | 4 | 15 | 1,200 | 48 | 2 |
| DW2500c | 5 | 12 | 1,500 | 48 | 2 |
| DW3000c | 6 | 10 | 1,800 | 64 | 1.5 |
| DW5000c | 10 | 6 | 3,000 | 64 | 1.5 |
| DW6000c | 12 | 5 | 3,600 | 128 | 0.75 |
| DW7500c | 15 | 4 | 4,500 | 128 | 0.75 |
| DW10000c | 20 | 3 | 6,000 | 128 | 0.75 |
| DW15000c | 30 | 2 | 9,000 | 128 | 0.75 |
| DW30000c | 60 | 1 | 18,000 | 128 | 0.75 |

Microsoft notes that node counts are for reference only. Size with cDWU and measure.

**Serverless SQL pool.** There is nothing to size. The engine splits each query into tasks over files, runs them on a shared, elastic pool of compute, and bills only for data processed. Speed depends on file layout (format, size, partition folders) far more than on any setting.

**Spark pool.** A pool is only a template. When a notebook or job starts a session, Synapse creates a cluster of the given node size and count, runs Spark, and deletes the cluster after the auto-pause delay.

**Fabric Warehouse.** Compute is serverless inside your capacity. The engine allocates "vnodes" from internal SQL pools (separate pools for `SELECT` work and for ingestion/DML, so loads do not starve reports), scales out per query, and charges the CU-seconds used against the capacity. You never pick a node count. Fabric smooths that usage over time (see A.6).

### A.3 Storage

| Engine | Format | Where | Notes |
|---|---|---|---|
| Dedicated pool | Clustered columnstore (default), heap, or clustered rowstore index; optional nonclustered indexes | Azure Storage managed by the service | 60 distributions; each partition in each distribution is its own columnstore. Ideal row group = 1,048,576 rows |
| Serverless pool | Your files: Parquet, Delta Lake (read only), CSV, JSON lines | Your ADLS Gen2 / Blob / Cosmos DB analytical store | Engine reads with predicate and column pruning on Parquet/Delta |
| Spark pool | Any (Delta, Parquet, CSV...) | ADLS Gen2 | Lake database tables are shared with serverless SQL as external tables |
| Fabric Warehouse | Delta Lake (Parquet with V-Order) + Delta log | OneLake, managed by the warehouse | Automatic compaction and checkpointing; history kept for the data retention period (default 30 days, configurable 1–120) |
| SQL analytics endpoint | Lakehouse Delta tables | OneLake | Read-only for tables; metadata sync discovers new tables/columns |

### A.4 Write path

**Dedicated pool.** Client → control node → for `COPY INTO`/PolyBase loads, compute nodes read files in parallel straight from storage (the control node does not touch rows) → rows are hashed to distributions → columnstore inserts go to a delta store (rowstore) until a row group compresses. Bulk loads of at least 102,400 rows per distribution per partition go straight to compressed row groups ⚠️ VERIFY threshold for Synapse. Memory pressure during load produces *trimmed* row groups (far fewer than 1,048,576 rows), which hurts scans for the life of the table. DML takes table-level locks for writes in most cases, so concurrent writers to one table serialize.

**Serverless pool.** Writes only through CETAS (`CREATE EXTERNAL TABLE AS SELECT`), which writes Parquet or CSV files to the lake. CETAS output counts as data processed.

**Fabric Warehouse.** Every write (`INSERT`, `UPDATE`, `DELETE`, `MERGE`, `COPY INTO`, CTAS) writes new Parquet files and a Delta log entry. Updates and deletes write deletion vectors or rewritten files; a background task compacts small files ⚠️ VERIFY exact mechanism. Writes are transactional (snapshot isolation). Two transactions that modify the same table can conflict; the second one fails and must retry.

### A.5 Read path and query lifecycle

**Dedicated pool**

1. Session lands on the control node and is classified into a workload group (classifier → user name, role, label, context, time).
2. The query waits for a memory grant and a concurrency slot. Waiting shows up in `sys.dm_pdw_exec_requests.status = 'Suspended'` and in `sys.dm_pdw_resource_waits`.
3. If result set caching is on and a cached result matches, the result comes from the cache with no slot used.
4. The optimizer (cost-based, using statistics on the control node) produces a distributed plan: a series of steps (`OnOperation`, `ShuffleMoveOperation`, `BroadcastMoveOperation`, `ReturnOperation`...) visible in `sys.dm_pdw_request_steps`.
5. Each step runs as 60 parallel SQL queries (`sys.dm_pdw_sql_requests`) and DMS moves rows between steps (`sys.dm_pdw_dms_workers`).
6. The control node assembles and returns the result.

**Serverless pool.** Parse → read file metadata (Parquet footers, Delta log) → prune folders (`filepath()`, partition columns) and row groups (statistics) → distributed tasks read only the needed columns → aggregate → return. Each byte read, moved or written counts towards billing.

**Fabric Warehouse.** Parse → check result set cache → optimizer uses automatically created statistics → plan runs on vnodes from the SELECT pool → reads Delta files from OneLake through a local SSD and memory cache (`data_scanned_memory_mb`, `data_scanned_disk_mb`, `data_scanned_remote_storage_mb` in query insights) → file skipping from Delta statistics and data clustering → return. The CU-seconds used are reported to the capacity.

### A.6 Fabric capacity model: CU, bursting, smoothing and throttling

A Fabric F SKU gives a fixed rate of capacity units: `F64` = 64 CU. Jobs may *burst* above that rate to finish faster; Fabric then *smooths* the consumption over time so that short spikes do not trigger throttling:

| Operation type | Examples | Smoothed over |
|---|---|---|
| Interactive | Power BI report queries, DAX, some SQL queries from interactive tools | At least 5 minutes, up to 64 minutes |
| Background | Almost all Warehouse T-SQL, pipelines, Spark jobs, dataflows, semantic model refresh | 24 hours |

Fabric reports almost all Warehouse and SQL analytics endpoint operations as *background*, so they are smoothed over 24 hours. Usage is tracked in 30-second timepoints (2,880 per 24 hours). When smoothed usage exceeds the capacity, the excess becomes *overage* that is carried forward and must be "burned down" by future idle capacity. Throttling stages:

| Future usage already consumed | What happens |
|---|---|
| Up to 10 minutes | Overage protection: nothing is throttled |
| 10 to 60 minutes | Interactive delay: new interactive operations wait 20 seconds |
| 60 minutes to 24 hours | Interactive rejection: new interactive operations are rejected |
| More than 24 hours | Background rejection: all new requests are rejected |

Operations already running are not stopped. A rejected request returns `CapacityLimitExceeded` ("Your organization's Fabric compute capacity has exceeded its limits. Try again later."). Ways out: wait for burndown, scale the SKU up, pause and resume the capacity (which bills the accumulated overage at once), or turn on capacity overage billing where available (billed at a higher rate; see the pricing page). Surge protection (section [H](#h-resource-utilization--cost-optimization)) can reject background jobs earlier so interactive users keep working.

### A.7 Distribution model (dedicated pool)

| Distribution | How rows are placed | Use for | Avoid when |
|---|---|---|---|
| `HASH(<col>)` (or multi-column hash) | Deterministic hash of the column(s) → one of 60 distributions | Large fact tables (> 2 GB compressed) joined or aggregated on that column: `orders` and `order_items` on `order_id` | The column has few distinct values, many NULLs, a dominant value (skew), or is mainly used in `WHERE` |
| `ROUND_ROBIN` (default when not specified) | Even spread, no key | Staging tables, loads, tables with no good key | Tables joined often (every join moves data) |
| `REPLICATE` | Full copy cached on each compute node (one copy in storage, rebuilt per node on first read after a change) | Small dimensions (< 2 GB compressed): `restaurants`, `couriers` | Tables with frequent writes (each change invalidates the replicated cache) |

Fabric Warehouse has **no** user-facing distribution: the engine distributes data automatically. Use data clustering instead (section [F](#f-performance-tuning)).

### A.8 Transactions, consistency and isolation

| Engine | Isolation | Notes |
|---|---|---|
| Dedicated pool | `READ UNCOMMITTED` by default; `READ_COMMITTED_SNAPSHOT` can be turned on per database (`ALTER DATABASE <db> SET READ_COMMITTED_SNAPSHOT ON`, run from master) | Large transactions are logged per distribution; keep them small. Rollback of a huge failed `DELETE` can take hours |
| Serverless pool | Reads files as they are at read time; Delta reads a consistent snapshot | No transactions over data |
| Fabric Warehouse | Snapshot isolation for all transactions | Write–write conflicts are detected at table level; the losing transaction fails and must be retried. Cross-warehouse transactions within one workspace are supported ⚠️ VERIFY |

### A.9 Deployment models

| Model | Product | Notes |
|---|---|---|
| Synapse workspace (Azure resource) | Synapse | Managed VNet and data exfiltration protection must be chosen at workspace creation |
| Standalone dedicated SQL pool (formerly SQL DW) | Synapse | Older "SQL DW" logical-server form; can be upgraded into a workspace experience ⚠️ VERIFY current naming |
| Fabric capacity (Azure resource `Microsoft.Fabric/capacities`) | Fabric | Bought in Azure; assigned to workspaces in the Fabric portal |
| Fabric trial capacity | Fabric | Time-limited trial equivalent to an F64 ⚠️ VERIFY trial size and length |
| Power BI Premium P SKU | Fabric | Legacy capacity type that can run Fabric items; Microsoft has announced the move from P SKUs to F SKUs ⚠️ VERIFY timeline |

### A.10 Architecture diagram

```mermaid
flowchart LR
    subgraph Clients
        BI[Power BI / Excel]
        ETL[Pipelines / dbt / Spark]
        APP[SSMS / sqlcmd / JDBC]
    end

    subgraph Synapse["Azure Synapse workspace"]
        CN[Control node] --> CMP[Compute nodes<br/>60 distributions]
        CMP <--> DMS[Data Movement Service]
        SLS[Serverless SQL pool<br/>pay per TB]
        SPK[Spark pools]
    end

    subgraph Fabric["Microsoft Fabric capacity (F SKU, shared CU)"]
        WH[Warehouse<br/>read/write T-SQL]
        SAE[SQL analytics endpoint<br/>read-only T-SQL]
        FSPK[Fabric Spark]
        PBI[Semantic models<br/>Direct Lake]
    end

    ADLS[(ADLS Gen2<br/>Parquet / Delta / CSV)]
    OL[(OneLake<br/>Delta Parquet, V-Order)]
    SYNSTORE[(Dedicated pool storage<br/>columnstore)]

    APP --> CN
    APP --> SLS
    APP --> WH
    ETL --> CN
    ETL --> SPK
    ETL --> WH
    CMP --> SYNSTORE
    SLS --> ADLS
    SPK --> ADLS
    WH --> OL
    SAE --> OL
    FSPK --> OL
    OL -. shortcuts .-> ADLS
    PBI --> OL
    BI --> PBI
    BI --> CN
```

**Official docs:** [Dedicated SQL pool architecture](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/overview-architecture) · [Memory and concurrency limits](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/memory-concurrency-limits) · [Distributed tables guidance](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-tables-distribute) · [Fabric Data Warehouse overview](https://learn.microsoft.com/en-us/fabric/data-warehouse/data-warehousing) · [Fabric throttling](https://learn.microsoft.com/en-us/fabric/enterprise/throttling) · [Fabric Warehouse transactions](https://learn.microsoft.com/en-us/fabric/data-warehouse/transactions)

---

## B. Installation & Environment Configuration

There is nothing to install on a server. "Installation" means creating Azure or Fabric resources, wiring identity and networking, and installing client tools.

### B.1 Client tools

| Tool | Label | Install | Use for |
|---|---|---|---|
| `sqlcmd` (Go version, `go-sqlcmd`) | External tool (OSS) | `brew install sqlcmd` / `winget install sqlcmd` | Scripts and CI; supports Microsoft Entra ID auth (`-G`, `--authentication-method`) |
| SQL Server Management Studio (SSMS) | External tool (commercial, free of charge) | Microsoft download (Windows) | Admin, DMVs, query plans for dedicated pools and Fabric Warehouse |
| VS Code + MSSQL extension | External tool (OSS) | VS Code marketplace | Cross-platform query editing; replaces Azure Data Studio, which Microsoft retired in 2026 ⚠️ VERIFY retirement date |
| Azure CLI (`az synapse`, `az fabric`) | External tool (OSS) | `brew install azure-cli`; `az extension add --name microsoft-fabric` ⚠️ VERIFY extension name | Provision, scale, pause, firewall rules |
| Fabric CLI (`fab`) | External tool (OSS) | `pip install ms-fabric-cli` ⚠️ VERIFY package name | Workspace and item automation from a shell |
| Synapse Studio / Fabric portal | Managed-service only | Browser | Notebooks, pipelines, SQL editor, monitoring hubs |
| ODBC Driver 18 / JDBC (`mssql-jdbc`) / `Microsoft.Data.SqlClient` | External tool (OSS / free) | Package managers | Application connections (TDS protocol) |

### B.2 Provision a Synapse workspace and dedicated SQL pool (Azure CLI)

```bash
# Variables (replace placeholders)
RG=<resource-group>
LOC=<region>
WS=<workspace-name>
SA=<adls-gen2-account>
FS=<filesystem>

# 1. Resource group and ADLS Gen2 storage (hierarchical namespace on)
az group create -n "$RG" -l "$LOC"
az storage account create -n "$SA" -g "$RG" -l "$LOC" \
  --sku Standard_LRS --kind StorageV2 --hns true
az storage fs create -n "$FS" --account-name "$SA" --auth-mode login

# 2. Workspace (choose managed VNet / exfiltration protection NOW: cannot be changed later)
az synapse workspace create -n "$WS" -g "$RG" -l "$LOC" \
  --storage-account "$SA" --file-system "$FS" \
  --sql-admin-login-user <sql-admin> --sql-admin-login-password '<strong-password>' \
  --enable-managed-virtual-network true

# 3. Dedicated SQL pool (start small; scale later)
az synapse sql pool create -n foodrun_dw --workspace-name "$WS" -g "$RG" \
  --performance-level DW100c

# 4. Pause when not used (compute billing stops; storage still billed)
az synapse sql pool pause  -n foodrun_dw --workspace-name "$WS" -g "$RG"
az synapse sql pool resume -n foodrun_dw --workspace-name "$WS" -g "$RG"

# 5. Scale
az synapse sql pool update -n foodrun_dw --workspace-name "$WS" -g "$RG" \
  --performance-level DW500c
```

> ⚠️ Danger: Scaling or pausing a dedicated SQL pool cancels every running query and rolls back open transactions. A pause during a large `INSERT`/`DELETE` rollback can take a long time. Check `sys.dm_pdw_exec_requests` for running work before you scale or pause.

### B.3 Provision with Bicep (dedicated pool) and Terraform (Fabric capacity)

```bicep
// Bicep: dedicated SQL pool inside an existing workspace
param workspaceName string
param location string = resourceGroup().location

resource ws 'Microsoft.Synapse/workspaces@2021-06-01' existing = {
  name: workspaceName
}

resource dw 'Microsoft.Synapse/workspaces/sqlPools@2021-06-01' = {
  parent: ws
  name: 'foodrun_dw'
  location: location
  sku: {
    name: 'DW100c'
  }
  properties: {
    collation: 'SQL_Latin1_General_CP1_CI_AS'
    createMode: 'Default'
    storageAccountType: 'GRS'   // geo-redundant backups; 'LRS' to opt out
  }
}
```

```hcl
# Terraform (azurerm provider): Fabric capacity
resource "azurerm_fabric_capacity" "foodrun" {
  name                   = "<capacityname>"     # lowercase letters and digits
  resource_group_name    = "<resource-group>"
  location               = "<region>"
  administration_members = ["<admin-upn-or-object-id>"]
  sku {
    name = "F8"
    tier = "Fabric"
  }
}
```

The `azurerm_fabric_capacity` resource and the `microsoft/fabric` Terraform provider (workspaces, warehouses, lakehouses) are documented in the Terraform Registry ⚠️ VERIFY resource arguments against your provider version.

### B.4 Provision Fabric capacity, workspace and warehouse

```bash
# Fabric capacity is an Azure resource
az fabric capacity create --resource-group <resource-group> --capacity-name <capacityname> \
  --location <region> --sku "{name:F8,tier:Fabric}" \
  --administration "{members:[<admin-upn>]}"          # ⚠️ VERIFY exact az fabric syntax

az fabric capacity suspend --resource-group <resource-group> --capacity-name <capacityname>
az fabric capacity resume  --resource-group <resource-group> --capacity-name <capacityname>
```

Workspaces and warehouses are Fabric items, created through the Fabric REST API (`https://api.fabric.microsoft.com/v1`) with a Microsoft Entra token:

```bash
TOKEN=$(az account get-access-token --resource https://api.fabric.microsoft.com --query accessToken -o tsv)

# Create a workspace on a capacity
curl -s -X POST https://api.fabric.microsoft.com/v1/workspaces \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"displayName":"foodrun-prod","capacityId":"<capacity-guid>"}'

# Create a warehouse in it
curl -s -X POST https://api.fabric.microsoft.com/v1/workspaces/<workspace-guid>/warehouses \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"displayName":"foodrun_wh"}'
```

Get the SQL connection string from the warehouse settings in the portal (format `<id>.datawarehouse.fabric.microsoft.com`).

### B.5 Where configuration lives

| What | Synapse dedicated | Synapse serverless | Spark pool | Fabric Warehouse / endpoint |
|---|---|---|---|---|
| Compute size | Pool service level | none | Pool node size/count/autoscale | Capacity SKU |
| Network | Workspace firewall, managed VNet, private endpoints | Same workspace | Same workspace (managed VNet) | Tenant/workspace private links, workspace IP firewall, managed private endpoints ⚠️ VERIFY availability per region |
| Identity | Microsoft Entra ID + SQL logins | Microsoft Entra ID + SQL logins | Workspace managed identity, Entra ID | Microsoft Entra ID only (no SQL auth) |
| Database options | `ALTER DATABASE` (some from `master`) | `ALTER DATABASE` | n/a | `ALTER DATABASE` on the item; item settings in portal |
| Workload management | Workload groups / classifiers / resource classes | none (engine-managed) | Spark configs | Capacity settings; workspace workload management settings ⚠️ VERIFY |
| Tenant-wide | Azure Policy | Azure Policy | Azure Policy | Fabric Admin portal tenant settings |

### B.6 Validate a new environment

```sql
-- Dedicated pool: service level and status (run in master)
SELECT db.name, ds.edition, ds.service_objective
FROM sys.database_service_objectives AS ds
JOIN sys.databases AS db ON ds.database_id = db.database_id;

-- Dedicated pool: options you care about
SELECT name, is_result_set_caching_on, is_auto_create_stats_on,
       is_read_committed_snapshot_on, is_encrypted
FROM sys.databases;

-- Fabric Warehouse: options for the current item
SELECT name, compatibility_level, collation_name, is_result_set_caching_on
FROM sys.databases WHERE database_id = DB_ID();

-- Serverless: current cost-control limits
SELECT name, value, value_in_use
FROM sys.configurations
WHERE name LIKE 'Data processed %';
```

```bash
# Connect with Microsoft Entra ID (interactive or default credential)
sqlcmd -S <ws>.sql.azuresynapse.net -d foodrun_dw --authentication-method ActiveDirectoryDefault -Q "SELECT @@VERSION"
sqlcmd -S <id>.datawarehouse.fabric.microsoft.com -d foodrun_wh --authentication-method ActiveDirectoryDefault -Q "SELECT DB_NAME()"
```

### B.7 Dev, staging and prod differences

| Concern | Dev | Staging | Prod |
|---|---|---|---|
| Dedicated pool size | `DW100c`, paused outside hours | Same as prod for load tests, paused otherwise | Sized from measured workload; scheduled scale up/down |
| Fabric capacity | Small F SKU or trial; shared | Separate capacity or same SKU as prod for tests | Own capacity; separate ETL and BI capacities for big estates |
| Data | Sampled or synthetic FoodRun data | Production-like volume | Real |
| Network | Public endpoint + firewall to office IPs | Private endpoints | Private endpoints, managed VNet, exfiltration protection |
| Identity | Developers as workspace Contributors | Deploy via service principal | Service principals/managed identities only; humans get Viewer + SQL grants |
| Deployment | Manual / Git-integrated workspace | CI/CD pipelines (SQL projects, deployment pipelines) | Same artifacts promoted, no manual DDL |
| Result set caching | Off (to see real timings) | As prod | Dedicated: on for BI pools; Fabric: default on |

### B.8 Source control and CI/CD

- **Dedicated pool / Fabric Warehouse schema:** SQL Database Projects (`.sqlproj`, SDK-style with `Microsoft.Build.Sql`) build a `.dacpac`; deploy with `SqlPackage /Action:Publish`. Fabric Warehouse supports SQL projects and Git integration ⚠️ VERIFY feature coverage for your object types.
- **Synapse workspace artifacts** (pipelines, notebooks, SQL scripts): Git integration with Azure DevOps or GitHub; deploy with the Synapse workspace deployment task.
- **Fabric items:** workspace Git integration plus deployment pipelines (dev → test → prod stages), or the `fabric-cicd` Python library ⚠️ VERIFY library name.

### B.9 Migrating from Synapse dedicated SQL pool to Fabric Warehouse

Microsoft's direction is Fabric. Plan the move in steps:

1. **Assess.** Run the Fabric **Migration Assistant** (Fabric portal → Warehouse → Migrate). It imports a DACPAC of the dedicated pool, translates the schema, reports objects that need changes and copies data.
2. **Know the T-SQL gaps.** Fabric Warehouse ignores or rejects `DISTRIBUTION`, `CLUSTERED COLUMNSTORE INDEX`, `PARTITION` and index options (storage is Delta Parquet, managed automatically). Check unsupported features in the migration guide (for example some data types, `IDENTITY` behaviour, materialized views, workload groups) ⚠️ VERIFY the current list before planning.
3. **Move data.** Use the assistant, or CETAS from the dedicated pool to Parquet in ADLS, then `COPY INTO` or a OneLake shortcut + CTAS in Fabric.
4. **Redesign performance features.** Distribution and partitioning become data clustering (`CLUSTER BY`), result set caching (on by default) and good file layout. Workload groups become capacity sizing, separate capacities/workspaces and surge protection.
5. **Re-point consumers.** Power BI models can move to Direct Lake; connection strings change to the Fabric SQL endpoint; SQL logins are not supported (Entra ID only).
6. **Run in parallel, compare, cut over, then pause and delete the dedicated pool.**

**Official docs:** [Create a Synapse workspace](https://learn.microsoft.com/en-us/azure/synapse-analytics/quickstart-create-workspace-cli) · [az synapse sql pool](https://learn.microsoft.com/en-us/cli/azure/synapse/sql/pool) · [Fabric REST API: Warehouses](https://learn.microsoft.com/en-us/rest/api/fabric/warehouse/items) · [Migrate from Synapse dedicated SQL pool to Fabric](https://learn.microsoft.com/en-us/fabric/data-warehouse/migration-synapse-dedicated-sql-pool-warehouse) · [Fabric Migration Assistant](https://learn.microsoft.com/en-us/fabric/data-warehouse/migration-assistant) · [Fabric Warehouse T-SQL surface area](https://learn.microsoft.com/en-us/fabric/data-warehouse/tsql-surface-area)

---

## C. Configuration Reference

### C.0 How to read these tables

- **Default (version)**: the documented out-of-the-box value and where it applies. It is *not* a recommendation.
- **Starting point**: a rule of thumb to start load testing from. Validate it with your own workload.
- **Change scope** uses this guide's words: `dynamic` (takes effect at once, online), `session-level`, `managed-service only` (portal / CLI / ARM change to the Azure or Fabric resource), `not configurable (managed)` (the service decides; listed so you stop looking for it). `reload` and `restart` do not apply to these services, but a dedicated pool scale is effectively a restart: it cancels running queries.

Each product has its own table. Never copy a setting from one product to another.

### C.1 Synapse dedicated SQL pool: compute and database settings

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Service level (`DWxxxc`) | Amount of compute, memory and concurrency | cDWU | Chosen at creation (portal suggests `DW1000c`) ⚠️ VERIFY portal default | `DW100c`–`DW500c` for dev; for prod, size from measured load (run top queries at two levels, compare) | managed-service only (online, but cancels running queries; takes minutes) | Memory per query, max concurrency, node count, cost | Queue time high and queries memory-bound; or CPU low most of the day (scale down) | Higher level = higher hourly bill; scale operations interrupt work |
| Pause / resume | Stop compute billing | state | Running after creation | Pause dev/test nightly and on weekends; schedule prod pause if no 24×7 users | managed-service only | All queries cancelled; replicated table and data caches are cold after resume | Predictable idle windows | First queries after resume are slower (cold cache, replicated tables rebuild) |
| `RESULT_SET_CACHING` | Cache final results of repeated queries | on/off | `OFF` | `ON` for BI/dashboard pools with repeated identical queries | dynamic (`ALTER DATABASE <db> SET RESULT_SET_CACHING ON` run in `master`) | Hits use no concurrency slot; cache up to 1 TB per database | Repeated dashboard queries on slowly changing data | Results > 1 GB stress the control node; cache space; invalidated by any change to the tables |
| Session `RESULT_SET_CACHING` | Turn cache use off/on for one session | on/off | Follows database | Turn `OFF` in benchmark sessions | session-level (`SET RESULT_SET_CACHING OFF`) | That session only | Measuring true query time | None |
| `AUTO_CREATE_STATISTICS` | Create single-column statistics automatically when the optimizer needs them | on/off | `ON` for new pools ⚠️ VERIFY | Keep `ON`, and add multi-column stats yourself for join columns | dynamic (`ALTER DATABASE <db> SET AUTO_CREATE_STATISTICS ON`) | Plan quality | Never turn off unless you manage all stats manually | Auto-create can add a delay to the first query that needs a stat |
| Statistics update | Refresh existing statistics | manual | No automatic **update** of statistics on dedicated pools ⚠️ VERIFY | `UPDATE STATISTICS <table>` after loads that change > 10–20 % of rows | dynamic | Row estimates, data-movement choices | After every large load, after partition switches | Full-scan updates take time on huge tables; use `WITH SAMPLE` |
| `READ_COMMITTED_SNAPSHOT` | Readers see last committed version instead of dirty reads | on/off | `OFF` (isolation is `READ UNCOMMITTED`) | `ON` when users must not see partial loads | dynamic, run from `master`; needs no other connections ⚠️ VERIFY | Consistency of reads during loads | Readers and writers overlap | Version store overhead in tempdb |
| Transparent data encryption | Encrypt data at rest | on/off | `ON` for new pools ⚠️ VERIFY | Keep on | dynamic | Compliance | Never off in prod | Negligible |
| Backup storage redundancy (`storageAccountType`) | Where automatic restore points and geo-backups live | GRS / LRS | `GRS` | `GRS` for prod, `LRS` for dev | managed-service only (set at create) | Geo-restore possible or not | Dev pools that do not need geo-restore | LRS removes geo-restore |
| Collation | Default string comparison and sort | name | `SQL_Latin1_General_CP1_CI_AS` | Keep default unless the app needs case-sensitive or UTF-8 | managed-service only (set at create, cannot change) | Join results, sort order, string filter behaviour | Before creation only | Mixed collations cause errors and slow conversions |
| Maintenance window | When Azure applies updates | day + time window | Assigned by Azure | Pick quiet hours | managed-service only | Brief disconnects during maintenance | Always set in prod | None |

### C.2 Synapse dedicated SQL pool: table design settings

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `DISTRIBUTION` | How rows spread over 60 distributions | `HASH(col[,col])` / `ROUND_ROBIN` / `REPLICATE` | `ROUND_ROBIN` | `HASH(order_id)` on `orders`, `order_items`, `deliveries`; `REPLICATE` on `restaurants`, `couriers`; `ROUND_ROBIN` on staging | dynamic, but needs rebuild (CTAS + `RENAME OBJECT`) | Data movement, skew, load speed | Skew > 10 % between distributions, or `ShuffleMoveOperation` dominates plans | Wrong key causes skew; replicate on busy tables causes rebuilds |
| Index type | Physical storage of the table | `CLUSTERED COLUMNSTORE INDEX` / `HEAP` / `CLUSTERED INDEX (col)` | `CLUSTERED COLUMNSTORE INDEX` | CCI for facts > 60M rows; `HEAP` for staging and transient tables; clustered rowstore for small lookup tables with singleton seeks | dynamic, needs rebuild | Compression, scan speed, load speed | Staging tables (heap loads faster), small tables (< 60M rows rarely benefit from CCI) | CCI hates small trickle inserts; heap scans everything |
| `ORDER (col)` on CCI (ordered CCI) | Sort data inside the columnstore for segment elimination | column list | Unordered | Order by the most common range filter (`order_date`) for very large facts | dynamic, needs rebuild | Segment elimination on range filters | Range-filter queries read too many segments | Ordered builds use more memory and time; build with `MAXDOP 1` for perfect order ⚠️ VERIFY |
| `PARTITION (col RANGE RIGHT FOR VALUES (...))` | Split a table into partitions for load/switch and elimination | boundary values | None (one partition) | Monthly partitions only when each partition holds at least ≈ 1M rows **per distribution** (≈ 60M rows per partition) ⚠️ VERIFY rule of thumb | dynamic, change via CTAS or `SPLIT`/`MERGE` on empty partitions | Partition elimination, fast `SWITCH` for loads/deletes | Daily loads and retention deletes by date | Too many partitions = tiny row groups, worse compression |
| Statistics objects | Row-count and histogram info for the optimizer | per column(s) | Auto-created single-column | Create on join, `GROUP BY`, `WHERE` columns; multi-column on composite joins | dynamic | Plan quality | Plans show bad estimates | Stats take time to build/update |
| Materialized view | Pre-computed, auto-maintained aggregates | object | None | For repeated aggregations used by dashboards | dynamic | Optimizer can use it automatically for matching queries | Repeated expensive joins/aggregations | Extra storage, slower loads (views maintained on DML), overhead column `overhead_ratio` in `DBCC PDW_SHOWMATERIALIZEDVIEWOVERHEAD` ⚠️ VERIFY |
| `IDENTITY` | Surrogate key | column property | None | Use for dimension keys only; values are not contiguous | dynamic at create | Uniqueness | Need generated keys | Gaps; not ordered across distributions |
| `PRIMARY KEY` / `UNIQUE` | Hint for the optimizer | constraint | None | Only `NONCLUSTERED NOT ENFORCED`; add only if data is truly unique | dynamic | Plans | Data is guaranteed unique by the load process | Not enforced: wrong data gives wrong results |

### C.3 Synapse dedicated SQL pool: workload management

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Resource class (`smallrc`, `mediumrc`, `largerc`, `xlargerc`) | Dynamic memory share per query | % of memory | Every user is in `smallrc` (3 % memory); classes give 3 / 10 / 22 / 70 % | Prefer workload groups instead; if used, `largerc` for load users | dynamic (`EXEC sp_addrolemember 'largerc', '<user>'`) | Memory per query, concurrency | Loads produce trimmed row groups | Big classes reduce concurrency; dynamic classes capped at 32 concurrent queries |
| Static resource class (`staticrc10`–`staticrc80`) | Fixed slots per query regardless of level | concurrency slots (1–128) | none assigned | Rarely; workload groups replace them | dynamic | Fixed memory per query | Need predictable memory at any level | Wasted memory at large levels |
| `MIN_PERCENTAGE_RESOURCE` (workload group) | Reserved resources for the group | % | 0 | ETL 30, BI 30, ad hoc 0 | dynamic (`CREATE/ALTER WORKLOAD GROUP`) | Guaranteed isolation | A group starves at busy times | Reserved resources are not shared when idle |
| `CAP_PERCENTAGE_RESOURCE` | Maximum resources the group can use | % | 100 | Ad hoc 20–30, ETL 60 | dynamic | Stops one group taking everything | Noisy neighbours | A low cap slows that group even when the pool is idle |
| `REQUEST_MIN_RESOURCE_GRANT_PERCENT` | Minimum memory per request | % | Must be ≥ the per-level minimum (25 at DW100c … 0.75 at DW6000c+) | ETL 5–10 at mid levels; BI = level minimum | dynamic | Memory per query and concurrency (`MIN / REQUEST_MIN` = guaranteed concurrent requests) | Spills or trimmed row groups (raise); queuing with low memory use (lower) | Higher = fewer concurrent queries |
| `REQUEST_MAX_RESOURCE_GRANT_PERCENT` | Upper bound per request if free | % | Equals `REQUEST_MIN` | ETL a bit above min | dynamic | Lets queries use idle memory | Bursty loads | Can reduce concurrency |
| `IMPORTANCE` (group or classifier) | Queue order for waiting requests and lock access | `LOW`…`HIGH` | `NORMAL` | BI `ABOVE_NORMAL`, ad hoc `BELOW_NORMAL` | dynamic | Who runs first when queued | Executive dashboards wait behind ad hoc queries | Low-importance work can wait a long time |
| `QUERY_EXECUTION_TIMEOUT_SEC` | Cancel runaway queries in the group | seconds | 0 (no limit) | Ad hoc 1,800 | dynamic | Protection from runaways | Ad hoc users run unbounded queries | Legit long queries are cancelled |
| Classifier `MEMBERNAME`, `WLM_LABEL`, `WLM_CONTEXT`, `START_TIME`/`END_TIME` | Route requests to groups | attributes | none | Classify by role + `OPTION (LABEL = 'etl:...')` | dynamic | Correct group for each request | Adding a new tool or team | Overlapping classifiers resolved by weighting; test with `sys.dm_pdw_exec_requests.group_name` |

```sql
-- FoodRun dedicated pool workload groups (starting point at DW1000c, validate with load tests)
CREATE WORKLOAD GROUP wg_bi
WITH ( MIN_PERCENTAGE_RESOURCE = 30, CAP_PERCENTAGE_RESOURCE = 100,
       REQUEST_MIN_RESOURCE_GRANT_PERCENT = 3, IMPORTANCE = ABOVE_NORMAL );

CREATE WORKLOAD GROUP wg_etl
WITH ( MIN_PERCENTAGE_RESOURCE = 30, CAP_PERCENTAGE_RESOURCE = 60,
       REQUEST_MIN_RESOURCE_GRANT_PERCENT = 10, REQUEST_MAX_RESOURCE_GRANT_PERCENT = 20 );

CREATE WORKLOAD GROUP wg_adhoc
WITH ( MIN_PERCENTAGE_RESOURCE = 0, CAP_PERCENTAGE_RESOURCE = 25,
       REQUEST_MIN_RESOURCE_GRANT_PERCENT = 3, IMPORTANCE = BELOW_NORMAL,
       QUERY_EXECUTION_TIMEOUT_SEC = 1800 );

CREATE WORKLOAD CLASSIFIER wc_powerbi WITH ( WORKLOAD_GROUP = 'wg_bi',  MEMBERNAME = '<powerbi-service-principal>' );
CREATE WORKLOAD CLASSIFIER wc_loader  WITH ( WORKLOAD_GROUP = 'wg_etl', MEMBERNAME = '<etl-identity>' );
CREATE WORKLOAD CLASSIFIER wc_analyst WITH ( WORKLOAD_GROUP = 'wg_adhoc', MEMBERNAME = '<analysts-role>' );
```

### C.4 Synapse serverless SQL pool settings

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Daily / weekly / monthly data-processed limit | Hard budget on TB processed | TB | No limit | Set all three; daily ≈ expected peak day × 1.5 | dynamic (`EXEC sp_set_data_processed_limit @type = N'daily', @limit_tb = <n>`) or Synapse Studio | New queries rejected once the budget is used; running queries finish | Always in prod and dev | A low limit blocks legit work until the period resets |
| File format | Bytes read per query | format | Whatever you write | Parquet or Delta, Snappy-compressed | dynamic (rewrite data) | Column pruning, row-group skipping | Querying CSV/JSON repeatedly | Conversion effort |
| File size | Parallelism and per-file overhead | MB | Whatever you write | 100 MB–10 GB per file ⚠️ VERIFY range; avoid thousands of tiny files | dynamic (compaction job) | Scan speed | Many < 10 MB files | Very large files reduce parallelism |
| Folder partitioning + `filepath()` | Skip folders | folder levels | None | `/orders/year=YYYY/month=MM/` and filter with `r.filepath(1)` | dynamic (layout + query) | Data processed | Most queries filter on date | Too many small partitions hurt |
| Statistics on `OPENROWSET` / external table columns | Row estimates for joins | per column | Auto-created for Parquet columns used in filters/joins ⚠️ VERIFY; CSV stats are manual | `sp_create_openrowset_statistics` on CSV join columns | dynamic | Join order | Bad join performance on CSV | Stats on CSV read the whole file (billed) |
| Collation of string columns over Parquet/Delta | Correct and fast string predicates | collation | Database default | Database collation `Latin1_General_100_BIN2_UTF8` | dynamic (`ALTER DATABASE ... COLLATE`, or column `COLLATE`) | Predicate pushdown on strings | Slow string filters, conversion warnings | BIN2 is case-sensitive |
| Result-set size | Bytes returned to client count as processed (intermediate) | bytes | n/a | Aggregate in SQL, return small results | dynamic (query) | Cost | Clients pull raw rows | None |
| Concurrency / memory | Engine resources | n/a | not configurable (managed) | n/a | not configurable (managed) | n/a | n/a | n/a |

### C.5 Synapse Spark pool settings

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Node size | vCores and memory per node | Small (4 vCore) … XXLarge (64 vCore) ⚠️ VERIFY sizes | Chosen at creation (portal suggests Medium) | Small/Medium for dev; Medium/Large for ETL | managed-service only (pool update; new sessions use it) | Per-node memory, cost per hour | OOM on executors (up), idle cores (down) | Larger nodes cost more per hour |
| Autoscale min/max nodes | Elastic node count | nodes | Autoscale on, min 3 ⚠️ VERIFY | Min 3, max sized to the biggest job | managed-service only | Cost and speed | Jobs wait for nodes or nodes idle | Scale-out takes minutes |
| Auto-pause delay | Delete idle cluster after N minutes | minutes | 15 ⚠️ VERIFY | 10–15 for interactive; 5 for jobs | managed-service only | Idle vCore-hours | Always set | Short delay = cold starts |
| Dynamic executor allocation | Executors grow/shrink inside a session | executors | Off ⚠️ VERIFY | On for mixed jobs | managed-service only / session (`spark.dynamicAllocation.*`) | Session cost | Long notebooks with idle phases | Executor churn |
| Spark runtime version | Spark, Delta, Python versions | version | Latest GA at creation | Use a supported runtime; plan upgrades before end of support | managed-service only | Features, support | Runtime end of support | Upgrade testing |
| Session-level Spark config | Shuffle partitions, AQE, etc. | key/value | Spark defaults (AQE on in Spark 3.x) | `spark.sql.shuffle.partitions` ≈ 2–3 × total cores for medium data | session-level (`%%configure`, `spark.conf.set`) | Job speed | Skewed or slow shuffles | Wrong value causes tiny tasks or spills |

### C.6 Fabric capacity settings (shared by Warehouse, Spark, Power BI and more)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Capacity SKU (`F2`–`F2048`) | Rate of capacity units | CU (F64 = 64 CU) | Chosen at creation | Start with the smallest SKU that passes a load test of the busiest day; F64 or above if viewers without Power BI Pro licences must read reports ⚠️ VERIFY licensing rule | managed-service only (online; no query cancellation ⚠️ VERIFY) | All workloads in the capacity; throttling thresholds | Capacity Metrics shows sustained > 80 % or throttling events | Larger SKU = higher hourly cost; reserved capacity is cheaper per hour but committed (see pricing page) |
| Pause / resume | Stop billing | state | Running | Pause dev/test capacities outside hours | managed-service only | All items unavailable while paused; carried-forward overage billed at pause | Predictable idle windows | Pausing a throttled capacity bills its accumulated overage immediately |
| Surge protection (background rejection threshold) | Reject new background jobs before the capacity gets into interactive throttling | % of capacity over 24 h ⚠️ VERIFY unit | Off ⚠️ VERIFY | Turn on for capacities shared by ETL and BI | managed-service only (Admin portal → capacity settings) | Background jobs rejected early; interactive users protected | Background jobs regularly push the capacity into throttling | Rejected background jobs need retries |
| Capacity overage billing | Pay for usage above the SKU instead of being throttled | on/off + limit | Off ⚠️ VERIFY availability | Only for short known peaks | managed-service only | Removes throttling at extra cost | Month-end spikes | Overage is billed at a higher rate (see pricing page) |
| Autoscale billing for Spark | Bill Spark separately (pay as you go) instead of from the capacity | on/off + max CU | Off | On when Spark spikes hurt Warehouse/BI on the same capacity | managed-service only | Spark no longer consumes capacity CU | Spark and BI share a capacity | Separate, variable Spark bill |
| Capacity notifications | Alert admins at % usage | % | Off | 80 % and 100 % | managed-service only | Early warning | Always | None |
| Workspace → capacity assignment | Which workloads share CU | assignment | Workspace on the capacity chosen at creation | Separate ETL and BI capacities when both are heavy | managed-service only | Isolation | Throttling caused by another team | More capacities to size and pay |

### C.7 Fabric Warehouse and SQL analytics endpoint settings

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Result set caching | Reuse results of repeated `SELECT`s | on/off | `ON` (Warehouse and SQL analytics endpoint) | Keep on | dynamic (`ALTER DATABASE <item> SET RESULT_SET_CACHING OFF`) or per query `OPTION (USE HINT ('DISABLE_RESULT_SET_CACHE'))` | CU and time on hits; cache evicted after 24 h unused | Turn off per query for benchmarks | Rarely negative; cache creation adds small overhead |
| V-Order | Write-time Parquet optimization for fast reads (Power BI Direct Lake, SQL) | on/off | `ON` for Warehouse ⚠️ VERIFY | Keep on for read-heavy; consider off for write-heavy staging warehouses | dynamic (`ALTER DATABASE CURRENT SET VORDER = OFF`) ⚠️ VERIFY: may be irreversible | Read speed vs write cost | Staging/landing warehouse with heavy writes and few reads | Off = slower reads, Direct Lake slower |
| Data clustering (`CLUSTER BY`) | Co-locate rows with similar values for file skipping | 1–4 columns | None | `CLUSTER BY (order_date, restaurant_id)` on large `orders` if queries filter on them | dynamic at create only (change via CTAS) | Fewer files read on filters; more CU during ingestion | Big tables with selective `WHERE` filters | Preview feature; extra ingestion cost; does not help equality joins |
| Data retention / time travel period | How long history is kept for time travel and clones | days | 30 (configurable 1–120) | 7–30 for most; longer only for audit needs | managed-service only (warehouse settings) ⚠️ VERIFY where | Storage of old file versions | Need longer restore window, or want less storage | Longer = more OneLake storage |
| Automatic statistics | Create/refresh histograms automatically | on/off | On, not user-configurable ⚠️ VERIFY | Add manual `CREATE STATISTICS` only for proven bad estimates | not configurable (managed) / dynamic for manual stats | Plan quality | Bad estimates after big loads | Manual stats need maintenance |
| Compaction, checkpointing, garbage collection | File maintenance | n/a | Automatic | n/a | not configurable (managed) | Read speed | n/a | n/a |
| Collation | Case sensitivity | name | `Latin1_General_100_BIN2_UTF8` (case-sensitive); case-insensitive warehouses can be created via REST/API ⚠️ VERIFY | Decide at creation | managed-service only (at create) | String compare | Before creation | Mixing collations across items causes errors |
| SQL analytics endpoint metadata sync | Discover new Lakehouse tables/columns | automatic | Automatic | Refresh on demand after big schema changes | managed-service only (portal or REST refresh) | Freshness of endpoint schema | New tables not visible yet | n/a |
| SQL pools / memory / parallelism | Engine resources | n/a | not configurable (managed) | n/a | not configurable (managed) | n/a | Watch `queryinsights.sql_pool_insights` | n/a |

**Official docs:** [Memory and concurrency limits](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/memory-concurrency-limits) · [Workload management](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-workload-management) · [Table partitions](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-tables-partition) · [Serverless cost control](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/data-processed) · [Spark pool configurations](https://learn.microsoft.com/en-us/azure/synapse-analytics/spark/apache-spark-pool-configurations) · [Fabric throttling](https://learn.microsoft.com/en-us/fabric/enterprise/throttling) · [Fabric result set caching](https://learn.microsoft.com/en-us/fabric/data-warehouse/result-set-caching) · [Fabric data clustering](https://learn.microsoft.com/en-us/fabric/data-warehouse/data-clustering) · [V-Order](https://learn.microsoft.com/en-us/fabric/data-warehouse/v-order)

---


## D. Connection Management & Pooling

A data warehouse is not an OLTP database. FoodRun's warehouse gets **few, long queries** (dashboards, ETL, analysts), not thousands of tiny ones. Connections are cheap compared to the queries. The scarce resource is **concurrency slots / memory** (dedicated), **data scanned** (serverless) or **capacity units** (Fabric). Pooling still matters for two reasons: login handshakes through the gateway are slow (Entra ID tokens, TLS, redirect), and BI tools open many short connections.

### D.1 The connection model (per product)

| Product | Protocol / endpoint | What happens on connect | What limits you |
|---|---|---|---|
| Synapse dedicated SQL pool | TDS on port 1433 to `<workspace>.sql.azuresynapse.net` | Gateway authenticates (SQL or Entra ID), opens a session on the control node | Session limit ⚠️ VERIFY (docs list 1024 concurrent open sessions); query concurrency limited by slots (DWU/25, max 128 queries) |
| Synapse serverless SQL pool | TDS on 1433 to `<workspace>-ondemand.sql.azuresynapse.net` | Gateway → serverless control node | Concurrency is managed by the service; data processed budget |
| Fabric Warehouse / SQL analytics endpoint | TDS on 1433 to the workspace SQL connection string (`*.datawarehouse.fabric.microsoft.com`) | Entra ID only; gateway routes to the warehouse | Capacity CU and throttling; `sql_pool_insights` pressure |
| Synapse Spark / Fabric Spark | Livy / notebooks / Spark sessions | A session spins up executors (cold start) | Pool size, vCore quota, session timeouts |

**The key idea:** in a warehouse you pool connections to save login time, but you **limit concurrency** to protect memory. Those are two different knobs.

### D.2 The eight pooling questions

| # | Question | Supported? | How | Config | Command / where |
|---|---|---|---|---|---|
| 1 | Native server-side connection pooling | No (no server-side pooler like PgBouncer) | Each TDS session maps to one server session; reuse is done on the client | n/a | n/a |
| 2 | External poolers | Not needed / no common OSS pooler for TDS | Client driver pools (ADO.NET, JDBC/HikariCP, ODBC) do the job | Driver settings (D.3) | n/a |
| 3 | Database proxies | Yes: the Azure SQL **gateway** (managed) in front of every endpoint | Gateway authenticates and routes. Connection policy (proxy vs redirect) applies to Azure SQL; for Synapse/Fabric it is fixed ⚠️ VERIFY | Managed-service only | Firewall/private endpoint rules on the workspace |
| 4 | Connection multiplexing | No | One session runs one request at a time (MARS is not supported on dedicated pools ⚠️ VERIFY) | Turn MARS off in drivers | `MultipleActiveResultSets=False` |
| 5 | Idle connection management and timeouts | Partly | Server drops idle sessions after a gateway idle timeout (~30 min for Azure SQL gateway ⚠️ VERIFY); clients should prune idle pooled connections earlier | Driver idle timeout (`Connection Lifetime`, HikariCP `idleTimeout`, `maxLifetime`) | `KILL '<session_id>'` (dedicated) / `KILL <spid>` (Fabric) |
| 6 | Connection reuse (driver pools) | Yes | ADO.NET pools by default; HikariCP for Java; pyodbc pooling; Go `database/sql`; Node `mssql` pool | See D.3 | n/a |
| 7 | Connection limits | Yes (fixed by service) | Dedicated: session cap and concurrency slots; Fabric: capacity; serverless: service-managed | Workload groups cap concurrency (`CAP_PERCENTAGE_RESOURCE`, `REQUEST_MIN_RESOURCE_GRANT_PERCENT`) | `CREATE WORKLOAD GROUP` (C.3) |
| 8 | Connection monitoring | Yes | DMVs and query insights | n/a | D.5 queries |

### D.3 Client-side pooling settings (copy and adapt)

**.NET (Microsoft.Data.SqlClient)**: pooling is on by default.

```text
Server=tcp:foodrun-syn.sql.azuresynapse.net,1433;Database=foodrun_dw;
Authentication=Active Directory Default;Encrypt=True;TrustServerCertificate=False;
Pooling=True;Min Pool Size=0;Max Pool Size=20;Connection Lifetime=1800;
Connect Timeout=30;ConnectRetryCount=3;ConnectRetryInterval=10;
MultipleActiveResultSets=False;Application Name=foodrun-etl
```

**Java (HikariCP + mssql-jdbc)**:

```properties
jdbcUrl=jdbc:sqlserver://foodrun-syn.sql.azuresynapse.net:1433;database=foodrun_dw;encrypt=true;trustServerCertificate=false;authentication=ActiveDirectoryDefault;applicationName=foodrun-api;loginTimeout=30
maximumPoolSize=10
minimumIdle=2
idleTimeout=600000
maxLifetime=1500000
connectionTimeout=30000
keepaliveTime=300000
```

**Python (pyodbc)**: ODBC driver manager pooling plus one connection per worker.

```python
import pyodbc
pyodbc.pooling = True  # must be set before the first connect

CONN = (
    "Driver={ODBC Driver 18 for SQL Server};"
    "Server=tcp:foodrun-ws.datawarehouse.fabric.microsoft.com,1433;"
    "Database=foodrun_wh;Encrypt=yes;"
    "Authentication=ActiveDirectoryMsi;"   # managed identity
    "APP=foodrun-loader;"
)

def run(sql, params=()):
    with pyodbc.connect(CONN, timeout=30) as cn:
        cur = cn.cursor()
        cur.execute(sql, params)
        return cur.fetchall()
```

**Go (`database/sql` + go-mssqldb)**:

```go
db, _ := sql.Open("sqlserver", dsn)
db.SetMaxOpenConns(10)
db.SetMaxIdleConns(2)
db.SetConnMaxIdleTime(10 * time.Minute)
db.SetConnMaxLifetime(25 * time.Minute)
```

**Node.js (`mssql`)**:

```javascript
const pool = new sql.ConnectionPool({
  server: 'foodrun-syn-ondemand.sql.azuresynapse.net',
  database: 'foodrun_lake',
  authentication: { type: 'azure-active-directory-default' },
  options: { encrypt: true, appName: 'foodrun-dashboard' },
  pool: { max: 10, min: 0, idleTimeoutMillis: 600000 },
  connectionTimeout: 30000,
  requestTimeout: 0 // let long warehouse queries finish; control with workload groups instead
});
```

**Sizing rule of thumb.** Size the pool from the **concurrency the warehouse can run**, not from the number of app threads:

- Dedicated: max concurrent queries = min(128, DWU/25 slots ÷ slots per query). DW1000c with `smallrc` queries runs 32 at once. Pools across all apps should add up to **about 1–2× that number**. More connections only make queries wait in the queue (`Suspended` state) while holding sessions.
- Fabric: no slot formula is published. Start with **10 per app**, watch `queryinsights.sql_pool_insights.is_pool_under_pressure`, and lower if pressure appears.
- Serverless: start with **10 per app**. Cost is driven by data scanned, not connections.

**Why:** extra connections do not add CPU. They add queued queries, memory grants, and longer tail latency.

### D.4 Transient errors, gateway behaviour and retries

All three SQL endpoints sit behind a managed gateway. Connections can drop during:

- scale or pause of a dedicated pool (all sessions are killed; see B.2 Danger)
- service maintenance windows (dedicated pools let you pick a maintenance schedule)
- Fabric throttling: interactive requests are delayed, then rejected with `CapacityLimitExceeded`

Retry pattern (exponential back-off, only for idempotent reads or for loads that are safe to re-run):

```python
import time, pyodbc

TRANSIENT = ("40613", "40501", "40197", "49918", "4060", "10928", "10929", "CapacityLimitExceeded")

def run_with_retry(sql, attempts=5):
    for i in range(attempts):
        try:
            return run(sql)
        except pyodbc.Error as e:
            if any(code in str(e) for code in TRANSIENT) and i < attempts - 1:
                time.sleep(min(60, 2 ** i * 5))   # 5, 10, 20, 40, 60 s
                continue
            raise
```

> ⚠️ Danger: Do **not** blindly retry `CapacityLimitExceeded`. Retries burn more CU and extend throttling. Back off for minutes, not seconds, and fix the overload (H.6).

**Power BI connection modes** (these decide how many connections hit the warehouse):

| Mode | What hits the warehouse | Effect |
|---|---|---|
| Import | Only during dataset refresh | Fewest connections; data is stale between refreshes |
| DirectQuery | Every visual on every page view runs SQL | Many concurrent queries; size workload groups and RSC for it |
| Direct Lake (Fabric) | Power BI reads Delta/Parquet from OneLake directly; falls back to DirectQuery when it can't | Very few SQL queries; watch fallback (E.7) |

### D.5 Watching connections

**Dedicated SQL pool:**

```sql
-- Who is connected, from where, with which app
SELECT session_id, login_name, app_name, client_id, status, login_time, query_count
FROM sys.dm_pdw_exec_sessions
WHERE status <> 'Closed'
ORDER BY login_time;

-- Running vs queued requests (queued = waiting for concurrency slots)
SELECT status, COUNT(*) AS requests
FROM sys.dm_pdw_exec_requests
WHERE status IN ('Running','Suspended')
GROUP BY status;

-- Which requests are waiting for a resource grant (queued for memory / slots)
SELECT w.session_id, w.request_id, w.type, w.state, w.object_name, w.request_time
FROM sys.dm_pdw_waits w
WHERE w.state = 'Queued';

-- Idle sessions older than 2 hours (candidate leaks)
SELECT session_id, login_name, app_name, login_time
FROM sys.dm_pdw_exec_sessions
WHERE status = 'Idle' AND login_time < DATEADD(hour, -2, GETDATE());

-- Kill a stuck session
KILL 'SID1234';
```

**Serverless SQL pool and Fabric Warehouse** (SQL Server-style DMVs):

```sql
SELECT s.session_id, s.login_name, s.program_name, s.status,
       s.last_request_end_time, r.status AS request_status, r.total_elapsed_time
FROM sys.dm_exec_sessions s
LEFT JOIN sys.dm_exec_requests r ON r.session_id = s.session_id
WHERE s.is_user_process = 1
ORDER BY s.last_request_end_time;
```

**Fabric history** (30 days):

```sql
SELECT TOP 50 session_id, login_name, program_name, session_start_time, session_end_time
FROM queryinsights.exec_sessions_history
ORDER BY session_start_time DESC;
```

**Spark pools:** sessions show in Synapse Studio → Monitor → Apache Spark applications, or Fabric Monitoring hub. Set the session idle timeout (C.5) so forgotten notebooks stop.

**Official docs:** [Connection strings (dedicated)](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/connection-strings) · [Connect to Fabric Warehouse](https://learn.microsoft.com/en-us/fabric/data-warehouse/connectivity) · [Memory and concurrency limits](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/memory-concurrency-limits) · [Monitor workload with DMVs](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-manage-monitor) · [Query insights](https://learn.microsoft.com/en-us/fabric/data-warehouse/query-insights) · [SQL connection pooling (ADO.NET)](https://learn.microsoft.com/en-us/sql/connect/ado-net/sql-server-connection-pooling) · [Direct Lake overview](https://learn.microsoft.com/en-us/fabric/fundamentals/direct-lake-overview)

---

## E. Caching & Resource Optimization

A cache hit in a warehouse saves three things at once: time, concurrency slots (dedicated), and CU or scanned data (Fabric, serverless). This section walks through each cache, one at a time.

### E.1 Cache map

| Cache | Product | Native or external | Default | What it stores | Invalidation | Monitor |
|---|---|---|---|---|---|---|
| Result set cache | Dedicated | Native | OFF | Final query results | Any data/schema change of underlying tables; 48 h unused; 1 TB cap | `sys.dm_pdw_exec_requests.result_cache_hit` |
| Materialized views | Dedicated | Native | n/a (you create them) | Pre-aggregated results, kept in sync | Maintained automatically on base table change (delta store) | `DBCC PDW_SHOWMATERIALIZEDVIEWOVERHEAD` |
| Adaptive cache (local SSD columnstore cache) | Dedicated (Gen2) | Native | Always on | Hot columnstore segments on compute-node SSD | LRU; cleared on pause/scale | Azure Monitor "Adaptive cache hit percentage" / "used percentage" |
| Replicated table cache | Dedicated | Native | Automatic for replicated tables | Full copy of a replicated table per compute node | Any DML on the table, scale operations | `sys.pdw_replicated_table_cache_state` |
| Result set cache | Fabric Warehouse / SQL endpoint | Native | ON | Final query results | Underlying data change; 24 h unused | `queryinsights.exec_requests_history.result_cache_hit` |
| In-memory and SSD (disk) cache | Fabric Warehouse / SQL endpoint | Native | Always on, not configurable | Recently read column data | Automatic | `data_scanned_memory_mb`, `data_scanned_disk_mb`, `data_scanned_remote_storage_mb` |
| Direct Lake column cache | Fabric + Power BI | Native | On | Columns paged into Power BI memory | Reframing after data change | Power BI / DAX Studio, fallback events |
| Statistics / file metadata cache | Serverless | Native | Automatic stats on Parquet; manual for CSV | Histograms, file lists | Recomputed on demand | `sys.stats` on external tables |
| Spark cache (`CACHE TABLE`, `df.cache()`) | Spark pools | Native | Off | DataFrames/tables in executor memory/disk | Session end or `UNCACHE` | Spark UI → Storage |

### E.2 Dedicated SQL pool: result set caching

**How it works.** When on, the final result of an eligible `SELECT` is stored in the user database. The next identical query (same text, same user context, same data) is served from cache **without using a concurrency slot** and without touching compute nodes. Pausing keeps the cache.

**Enable/disable:**

```sql
-- Run in master
ALTER DATABASE foodrun_dw SET RESULT_SET_CACHING ON;

-- Check
SELECT name, is_result_set_caching_on FROM sys.databases;

-- Per session (e.g. for benchmarks)
SET RESULT_SET_CACHING OFF;

-- Space used and purge
DBCC SHOWRESULTCACHESPACEUSED;
DBCC DROPRESULTSETCACHE;
```

**Not cached** (from the docs): queries with non-deterministic functions such as `GETDATE()`, user-defined functions, tables with row-level security or column-level security, rows larger than 64 KB, results larger than 10 GB, and queries on tables that changed since the cache entry was created.

**TTL and size.** Entries not used for 48 hours are evicted; the cache is capped at 1 TB per database and is trimmed when it approaches that.

**Hit ratio:**

```sql
SELECT
  COUNT(*) AS select_requests,
  SUM(CASE WHEN result_cache_hit = 1 THEN 1 ELSE 0 END) AS hits,
  CAST(100.0 * SUM(CASE WHEN result_cache_hit = 1 THEN 1 ELSE 0 END) / NULLIF(COUNT(*),0) AS decimal(5,1)) AS hit_pct
FROM sys.dm_pdw_exec_requests
WHERE command LIKE 'SELECT%' AND submit_time > DATEADD(hour, -24, GETDATE());
```

`result_cache_hit` = 1 hit, 0 miss, negative = the reason the cache was not used (see docs for codes).

**When to use:** dashboards that repeat the same queries over data that changes a few times a day (FoodRun "orders per city yesterday").
**When not to:** tables loaded every few minutes (the cache is invalidated constantly and you pay the creation cost for nothing).

### E.3 Dedicated SQL pool: materialized views

**How it works.** A materialized view stores the result of an aggregate query, distributed like a table. The optimizer can use it **automatically** even when the query names the base tables. Changes to base tables go to a delta store and are merged on rebuild.

```sql
CREATE MATERIALIZED VIEW dbo.mv_daily_restaurant_sales
WITH (DISTRIBUTION = HASH(restaurant_id))
AS
SELECT o.restaurant_id,
       CAST(o.order_ts AS date) AS order_date,
       COUNT_BIG(*)             AS orders,
       SUM(oi.quantity * oi.unit_price) AS gross_sales
FROM dbo.orders o
JOIN dbo.order_items oi ON oi.order_id = o.order_id
GROUP BY o.restaurant_id, CAST(o.order_ts AS date);

-- Does the plan use it? Look for the MV name in the plan
EXPLAIN SELECT restaurant_id, SUM(oi.quantity * oi.unit_price)
FROM dbo.orders o JOIN dbo.order_items oi ON oi.order_id = o.order_id
GROUP BY restaurant_id;

-- How much delta has piled up (overhead_ratio > ~1 = rebuild soon)
DBCC PDW_SHOWMATERIALIZEDVIEWOVERHEAD ("dbo.mv_daily_restaurant_sales");

-- Rebuild
ALTER MATERIALIZED VIEW dbo.mv_daily_restaurant_sales REBUILD;

-- Disable (keeps definition, frees storage)
ALTER MATERIALIZED VIEW dbo.mv_daily_restaurant_sales DISABLE;
```

⚠️ VERIFY: the exact list of allowed SELECT constructs (supported aggregates, required `COUNT_BIG`, no `ORDER BY`, etc.) and the overhead threshold to rebuild — check the `CREATE MATERIALIZED VIEW AS SELECT` page before relying on them.

**Memory/storage cost:** extra storage per view plus extra write work on every base-table load.
**When to use:** a few heavy, repeated aggregations over big fact tables.
**When not to:** many near-duplicate views (each slows loads), or tables that are fully reloaded every hour.

Fabric Warehouse does **not** offer `CREATE MATERIALIZED VIEW` today. ⚠️ VERIFY: Fabric "materialized lake views" exist for Lakehouse (Spark SQL) as a separate feature; check status before using.

### E.4 Dedicated SQL pool: adaptive cache (local SSD)

**How it works.** Gen2 dedicated pools keep frequently read **columnstore** segments on local NVMe SSDs of the compute nodes. Not configurable. It is cleared by pause and scale, so the first queries after resume are slower ("cold cache").

**Monitor:** Azure portal → SQL pool → Metrics → *Adaptive cache hit percentage* and *Adaptive cache used percentage*.

| Hit % | Used % | Meaning | Action |
|---|---|---|---|
| High | Any | Working set fits | Nothing |
| Low | High | Working set bigger than cache | Scale up, or reduce data read (partition elimination, fewer columns) |
| Low | Low | Data is not columnstore, or queries read everything once | Check that big tables are CCI; check row group quality (F.4) |

**When not to rely on it:** pools that pause every night (cache is cold every morning). Warm it with a scheduled query on the key tables after resume.

### E.5 Dedicated SQL pool: replicated table cache

**How it works.** A `REPLICATE` table is stored round-robin, and a full copy is built on each compute node the first time it is queried after a change. While the copy is being built, queries are slower.

```sql
-- Which replicated tables have a valid cache
SELECT t.name, c.state
FROM sys.tables t
JOIN sys.pdw_replicated_table_cache_state c ON c.object_id = t.object_id
JOIN sys.pdw_table_distribution_properties p ON p.object_id = t.object_id
WHERE p.distribution_policy_desc = 'REPLICATE';

-- Warm the cache right after a load (any SELECT triggers the rebuild)
SELECT TOP 1 * FROM dbo.restaurants;
```

**Good fit:** small dimensions like `restaurants`, `couriers` (docs guidance: under about 2 GB compressed), rarely updated.
**Bad fit:** a table updated every few minutes; every change triggers a rebuild on all nodes (see N.14).

### E.6 Fabric Warehouse: result set cache and in-memory/SSD caching

**Result set caching** is **on by default** for Warehouse and SQL analytics endpoint.

```sql
-- Turn off for the whole item (rare)
ALTER DATABASE foodrun_wh SET RESULT_SET_CACHING OFF;

-- Skip it for one query (benchmarks)
SELECT city, COUNT(*) FROM dbo.orders GROUP BY city
OPTION (USE HINT ('DISABLE_RESULT_SET_CACHE'));
```

Not used when, among others: the tables are smaller than 100k rows, the estimated result is over 10k rows, the statement is DML or CTAS, it uses temp tables, cross-database queries, explicit transactions, non-deterministic or window functions, dynamic data masking or RLS, time travel, or non-default `SET` options. Entries unused for 24 hours are evicted.

**In-memory and disk cache** (always on): column data read from OneLake is kept in memory and on local SSD. You cannot size it, but you can see how well it works:

```sql
SELECT TOP 50
  query_hash,
  COUNT(*)                                   AS runs,
  SUM(CASE WHEN result_cache_hit = 2 THEN 1 ELSE 0 END) AS rsc_hits,
  SUM(data_scanned_memory_mb)                AS mem_mb,
  SUM(data_scanned_disk_mb)                  AS ssd_mb,
  SUM(data_scanned_remote_storage_mb)        AS remote_mb,
  CAST(100.0 * SUM(data_scanned_memory_mb + data_scanned_disk_mb)
       / NULLIF(SUM(data_scanned_memory_mb + data_scanned_disk_mb + data_scanned_remote_storage_mb),0) AS decimal(5,1)) AS local_cache_pct
FROM queryinsights.exec_requests_history
WHERE start_time > DATEADD(day, -1, GETUTCDATE())
GROUP BY query_hash
ORDER BY remote_mb DESC;
```

`result_cache_hit`: 2 = hit, 1 = cache entry created, 0 = not applicable.

A high `remote_mb` for a frequently run query means it re-reads OneLake each time: check data clustering (F.8), column choice (`SELECT *`), and whether the capacity is so busy that cache is evicted.

### E.7 Direct Lake and Power BI

Direct Lake lets Power BI semantic models read Delta tables in OneLake **without importing** and without SQL queries in the common case. Columns are paged into memory on demand.

- **Fallback:** when a model uses a SQL analytics endpoint view, RLS defined in the warehouse, or exceeds guardrails for the SKU, queries **fall back to DirectQuery**, which runs SQL against the warehouse and costs more CU. ⚠️ VERIFY: current guardrail values per SKU and the `DirectLakeBehavior` property options.
- **Reframing:** after new data lands, the model reframes to the latest Delta version; cached columns are reloaded.
- **Efficiency tip:** keep V-Order on for tables read by Direct Lake; avoid views in Direct Lake models when you can point at tables.

### E.8 Serverless SQL pool: statistics and metadata

Serverless has no data cache you can rely on between queries. It saves work through:

- **Automatic statistics on Parquet** columns used in filters/joins (created on first use). For CSV, create them yourself:

```sql
-- On an OPENROWSET-based query (CSV)
EXEC sys.sp_create_openrowset_statistics N'
SELECT courier_id FROM OPENROWSET(
  BULK ''https://foodrunlake.dfs.core.windows.net/raw/deliveries/*.csv'',
  FORMAT = ''CSV'', PARSER_VERSION = ''2.0'', HEADER_ROW = TRUE) AS r';

-- On an external table
CREATE STATISTICS st_deliveries_courier ON dbo.ext_deliveries (courier_id) WITH FULLSCAN, NORECOMPUTE;
```

- **Partition pruning** with `filepath()` and Delta partition columns (F.7). This is the real "cache" of serverless: data you never read is free.
- **CETAS** (`CREATE EXTERNAL TABLE AS SELECT`) to write a smaller Parquet result once and query it many times.

### E.9 Spark pools

```python
orders = spark.read.format("delta").load("abfss://lake@foodrunlake.dfs.core.windows.net/silver/orders")
orders.cache()          # memory and disk
orders.count()          # materialize
# ... several actions ...
orders.unpersist()
```

Only cache a DataFrame you reuse several times in the same session; caching a once-read table only costs memory. Fabric Spark also has an intelligent cache for remote files (on by default ⚠️ VERIFY).

### E.10 What to cache first (FoodRun)

| Workload | Best tool | Why |
|---|---|---|
| CEO dashboard, same 20 queries all day, data loaded nightly | RSC (dedicated: turn on; Fabric: already on) | Zero compute for repeats |
| "Revenue per restaurant per day" over 2 years of `order_items` | Materialized view (dedicated) or a summary table built by the pipeline (Fabric) | Aggregation done once |
| `restaurants`, `couriers` joined to everything | Replicated tables (dedicated) | No data movement in joins |
| Analysts exploring raw `deliveries` JSON in the lake | Serverless + Parquet/CETAS + `filepath()` | Less data scanned |
| Power BI on Fabric | Direct Lake on V-Ordered tables | Few SQL queries at all |

**Official docs:** [Result set caching (dedicated)](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/performance-tuning-result-set-caching) · [Materialized views](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/performance-tuning-materialized-views) · [Replicated tables](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/design-guidance-for-replicated-tables) · [Fabric result set caching](https://learn.microsoft.com/en-us/fabric/data-warehouse/result-set-caching) · [Fabric caching](https://learn.microsoft.com/en-us/fabric/data-warehouse/caching) · [Serverless statistics](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/develop-tables-statistics) · [Direct Lake](https://learn.microsoft.com/en-us/fabric/fundamentals/direct-lake-overview)

---

## F. Performance Tuning

Most warehouse slowness comes from three things: **moving data between nodes**, **reading more data than needed**, and **waiting in a queue**. Each sub-section below attacks one of them.

### F.1 Query optimization basics

| Rule | Why it matters here | FoodRun example |
|---|---|---|
| Select only the columns you need | Columnstore and Parquet read per column; `SELECT *` reads all of them and costs more (serverless/Fabric bill by data/CU) | `SELECT order_id, total_amount` instead of `SELECT *` from `orders` |
| Filter on partition / clustering columns | Lets the engine skip partitions, row groups or files | `WHERE order_date >= '2026-12-01'` |
| Join on the distribution column (dedicated) | Join runs locally on each distribution, no shuffle | `orders` and `order_items` both `HASH(order_id)` |
| Use the smallest correct data types | Less memory per row, better compression, fewer spills | `restaurant_id int`, not `nvarchar(100)` |
| Avoid scalar UDFs in big queries | Blocks result set caching; row-by-row work | Inline the expression |
| Prefer CTAS over `UPDATE`/`DELETE` of large ranges (dedicated) | CTAS is minimally logged and parallel | Rebuild `deliveries_2026` with CTAS then switch |
| Label queries | Easy to find in DMVs / query insights | `OPTION (LABEL = 'etl:load_orders')` |

### F.2 Distribution and skew (dedicated)

Every table lives in **60 distributions**. A good hash column spreads rows evenly and is used in joins and `GROUP BY`.

```sql
-- Rows and space per distribution for one table
DBCC PDW_SHOWSPACEUSED('dbo.orders');

-- Skew % for all tables (largest distribution vs average)
WITH t AS (
  SELECT s.name + '.' + tb.name AS table_name,
         nps.distribution_id,
         SUM(nps.row_count) AS row_count
  FROM sys.schemas s
  JOIN sys.tables tb ON tb.schema_id = s.schema_id
  JOIN sys.pdw_table_mappings tm ON tm.object_id = tb.object_id
  JOIN sys.pdw_nodes_tables nt ON nt.name = tm.physical_name
  JOIN sys.dm_pdw_nodes_db_partition_stats nps
       ON nps.object_id = nt.object_id AND nps.pdw_node_id = nt.pdw_node_id
       AND nps.distribution_id = nt.distribution_id AND nps.index_id IN (0,1)
  GROUP BY s.name, tb.name, nps.distribution_id
)
SELECT table_name,
       SUM(row_count) AS total_rows,
       MAX(row_count) AS max_dist_rows,
       AVG(row_count) AS avg_dist_rows,
       CAST(100.0 * (MAX(row_count) - AVG(row_count)) / NULLIF(MAX(row_count),0) AS decimal(5,1)) AS skew_pct
FROM t
GROUP BY table_name
HAVING SUM(row_count) > 1000000
ORDER BY skew_pct DESC;
```

**Investigation trigger:** skew above about 10% on a big table. Common causes: hashing on a column with many `NULL`s or a default value (e.g. `courier_id = -1` for unassigned deliveries), or a low-cardinality column (`city`).

**Fix:** pick another column (high cardinality, few NULLs, used in joins), or a multi-column hash ⚠️ VERIFY (multi-column distribution is documented as preview/GA depending on date), and rebuild with CTAS:

```sql
CREATE TABLE dbo.deliveries_new
WITH (DISTRIBUTION = HASH(order_id), CLUSTERED COLUMNSTORE INDEX)
AS SELECT * FROM dbo.deliveries;

RENAME OBJECT dbo.deliveries     TO deliveries_old;
RENAME OBJECT dbo.deliveries_new TO deliveries;
```

| Table (FoodRun) | Suggested distribution | Why |
|---|---|---|
| `orders` (billions) | `HASH(order_id)` | Unique, joins to `order_items` and `deliveries` |
| `order_items` | `HASH(order_id)` | Co-located join with `orders` |
| `deliveries` | `HASH(order_id)` | Same join key; `courier_id` has NULLs before assignment |
| `restaurants`, `couriers` | `REPLICATE` | Small dimensions joined everywhere |
| `stg_orders_raw` (staging) | `ROUND_ROBIN`, `HEAP` | Fastest load; reshaped by CTAS afterwards |

Fabric Warehouse has **no distribution choice**: the engine distributes data itself. Skew tuning does not apply there.

### F.3 Index types and when each fits

| Index / storage | Product | Fits | Avoid when |
|---|---|---|---|
| Clustered columnstore (CCI) — default | Dedicated | Big tables (roughly > 60M rows, so each distribution gets full row groups) | Tiny tables, tables with heavy singleton updates |
| Ordered CCI (`ORDER (col)`) | Dedicated | Range filters on one column (`order_ts`) → better segment elimination | Very frequent small loads that break ordering |
| Heap | Dedicated | Staging tables loaded then reshaped | Queried tables |
| Clustered rowstore index | Dedicated | Small tables with point lookups | Large scans |
| Nonclustered rowstore index | Dedicated | Highly selective lookups on CCI tables | Every column "just in case" (slows loads) |
| Data clustering (`CLUSTER BY`) | Fabric Warehouse (preview) | Selective filters on 1–4 columns | Equality joins only; small tables |
| No user indexes | Fabric Warehouse, serverless | Managed Parquet/Delta | n/a |

```sql
-- Ordered CCI on orders (dedicated)
CREATE TABLE dbo.orders_ordered
WITH (DISTRIBUTION = HASH(order_id), CLUSTERED COLUMNSTORE INDEX ORDER (order_ts))
AS SELECT * FROM dbo.orders
OPTION (MAXDOP 1);  -- docs: MAXDOP 1 gives the best ordering quality, at the cost of load time
```

### F.4 Columnstore row group health (dedicated)

A healthy row group holds close to **1,048,576 rows**. Small ("trimmed") row groups mean worse compression and more segments to scan. Causes: memory pressure during load (resource class too small), small batch loads, too many partitions.

```sql
SELECT
  t.name AS table_name,
  rg.state_desc,
  COUNT(*)                       AS row_groups,
  AVG(rg.total_rows)             AS avg_rows,
  SUM(CASE WHEN rg.total_rows < 100000 THEN 1 ELSE 0 END) AS tiny_groups,
  rg.trim_reason_desc
FROM sys.dm_pdw_nodes_db_column_store_row_group_physical_stats rg
JOIN sys.pdw_nodes_tables nt ON nt.object_id = rg.object_id
     AND nt.pdw_node_id = rg.pdw_node_id AND nt.distribution_id = rg.distribution_id
JOIN sys.pdw_table_mappings tm ON tm.physical_name = nt.name
JOIN sys.tables t ON t.object_id = tm.object_id
GROUP BY t.name, rg.state_desc, rg.trim_reason_desc
ORDER BY tiny_groups DESC;
```

| `trim_reason_desc` | Meaning | Fix |
|---|---|---|
| `MEMORY_LIMITATION` | Load ran with too little memory | Load with a larger resource class / workload group (`staticrc40`+) |
| `BULKLOAD` | Batch smaller than 102,400 rows went to delta store or a small group | Load in bigger batches |
| `REORG` / `DICTIONARY_SIZE` | Wide strings, dictionary limits | Narrow string columns |

Repair:

```sql
ALTER INDEX ALL ON dbo.orders REBUILD;                       -- whole table (offline for that table)
ALTER INDEX ALL ON dbo.orders REBUILD PARTITION = 12;         -- one partition
ALTER INDEX ALL ON dbo.orders REORGANIZE;                     -- compress open/closed delta row groups, online
```

> ⚠️ Danger: `REBUILD` takes an exclusive lock on the table (or partition) and uses a lot of memory. Run it in a maintenance window with a large resource class, and rebuild per partition on huge tables.

### F.5 Reading an execution plan (dedicated), annotated

```sql
EXPLAIN WITH_RECOMMENDATIONS
SELECT r.city, COUNT_BIG(*) AS orders, SUM(o.total_amount) AS revenue
FROM dbo.orders o
JOIN dbo.restaurants r ON r.restaurant_id = o.restaurant_id
WHERE o.order_ts >= '2026-12-01'
GROUP BY r.city;
```

Simplified output and how to read it:

```xml
<dsql_query number_nodes="2" number_distributions="60" number_distributions_per_node="30">
  <sql>SELECT r.city ...</sql>
  <materialized_view_candidates> ... </materialized_view_candidates>   <!-- (1) suggested MV -->
  <dsql_operations total_cost="0.82" total_number_operations="4">
    <dsql_operation operation_type="RND_ID"> ... </dsql_operation>         <!-- (2) temp table id -->
    <dsql_operation operation_type="ON"> CREATE TABLE [TEMP_ID_7] ...      <!-- (3) temp table on every distribution -->
    <dsql_operation operation_type="SHUFFLE_MOVE">                          <!-- (4) DATA MOVEMENT -->
      <operation_cost cost="0.81" accumulative_cost="0.81" average_rowsize="20" output_rows="5400000" />
      <source_statement>SELECT [o].[restaurant_id], [o].[total_amount] FROM [orders] ...</source_statement>
      <destination_table>[TEMP_ID_7]</destination_table>
      <shuffle_columns>restaurant_id;</shuffle_columns>
    </dsql_operation>
    <dsql_operation operation_type="RETURN"> ... </dsql_operation>         <!-- (5) final result -->
  </dsql_operations>
</dsql_query>
```

1. **`materialized_view_candidates`** (only with `WITH_RECOMMENDATIONS`): the engine suggests an MV definition that would serve this query.
2. **Movement types to watch:** `SHUFFLE_MOVE` (re-hash rows across distributions), `BROADCAST_MOVE` (copy a table to every distribution: fine for small tables, terrible for big ones), `PARTITION_MOVE` (bring everything to one place: usually a sign of a bad pattern), `TRIM_MOVE`, `MOVE`. `RETURN` and `ON` operations are normal.
3. Here the shuffle exists because `restaurants` is not replicated, so `orders` (hashed on `order_id`) is re-hashed on `restaurant_id`. **Fix:** make `restaurants` `REPLICATE`; the plan then shows no data movement step.
4. `output_rows` far from reality → statistics are stale (F.6).

**After the query has run**, look at the real steps:

```sql
-- Find the request
SELECT TOP 20 request_id, status, total_elapsed_time, [label], command
FROM sys.dm_pdw_exec_requests
ORDER BY total_elapsed_time DESC;

-- Steps of one request: which step was slow, and how many rows moved
SELECT step_index, operation_type, location_type, status, total_elapsed_time, row_count, command
FROM sys.dm_pdw_request_steps
WHERE request_id = 'QID12345'
ORDER BY step_index;

-- Per-distribution time for a slow step (spot skew at runtime)
SELECT distribution_id, total_elapsed_time, row_count
FROM sys.dm_pdw_sql_requests
WHERE request_id = 'QID12345' AND step_index = 2
ORDER BY total_elapsed_time DESC;

-- Data movement detail
SELECT * FROM sys.dm_pdw_dms_workers
WHERE request_id = 'QID12345' AND step_index = 2;
```

**Fabric Warehouse plans:** use `SET SHOWPLAN_XML ON` in SSMS or the **estimated / actual plan** buttons in the Fabric query editor ⚠️ VERIFY (feature availability per tool), and `queryinsights` columns (`allocated_cpu_time_ms`, `data_scanned_*`).

### F.6 Statistics

| Product | Auto-create | Auto-update | What you do |
|---|---|---|---|
| Dedicated | Yes when `AUTO_CREATE_STATISTICS ON` (default ON for new pools ⚠️ VERIFY) | No automatic update ⚠️ VERIFY (docs advise updating after loads) | `UPDATE STATISTICS` after each significant load |
| Serverless | Yes for Parquet; CSV needs manual | Recomputed on demand | `sp_create_openrowset_statistics` / `CREATE STATISTICS` |
| Fabric Warehouse | Yes (automatic, including after large changes) ⚠️ VERIFY | Yes ⚠️ VERIFY | Manual `CREATE STATISTICS ... WITH FULLSCAN` only for proven estimate problems |

```sql
-- Dedicated: when were stats last updated?
SELECT sm.name AS schema_name, tb.name AS table_name, st.name AS stats_name,
       STATS_DATE(st.object_id, st.stats_id) AS last_updated
FROM sys.stats st
JOIN sys.tables tb  ON tb.object_id = st.object_id
JOIN sys.schemas sm ON sm.schema_id = tb.schema_id
ORDER BY last_updated;

-- After loading orders
UPDATE STATISTICS dbo.orders;
CREATE STATISTICS st_orders_restaurant ON dbo.orders (restaurant_id) WITH SAMPLE 20 PERCENT;
```

### F.7 Serverless SQL pool: read less data

Serverless bills by data processed. Every MB you skip is a direct saving (rounded up per MB, minimum 10 MB per query).

```sql
-- 1. Parquet/Delta, not CSV/JSON (columnar + compressed = far less data read)
-- 2. Prune folders with filepath()
SELECT r.filepath(1) AS yr, r.filepath(2) AS mo, COUNT(*) AS deliveries
FROM OPENROWSET(
       BULK 'https://foodrunlake.dfs.core.windows.net/silver/deliveries/year=*/month=*/*.parquet',
       FORMAT = 'PARQUET') AS r
WHERE r.filepath(1) = '2026' AND r.filepath(2) IN ('11','12')
GROUP BY r.filepath(1), r.filepath(2);

-- 3. Delta: partition columns prune automatically
SELECT COUNT(*) FROM OPENROWSET(
  BULK 'https://foodrunlake.dfs.core.windows.net/silver/orders_delta/',
  FORMAT = 'DELTA') AS o
WHERE o.order_date = '2026-12-16';

-- 4. Explicit, narrow types with WITH (avoid varchar(8000) inference)
SELECT * FROM OPENROWSET(
  BULK 'https://foodrunlake.dfs.core.windows.net/raw/couriers/*.parquet', FORMAT='PARQUET')
WITH (courier_id int, city varchar(40) COLLATE Latin1_General_100_BIN2_UTF8, vehicle varchar(10)) AS c;

-- 5. How much did today cost?
SELECT * FROM sys.dm_external_data_processed;
```

Extra guidance from the best-practices page: keep files between roughly 100 MB and 10 GB, keep storage and workspace in the **same region**, and use the `Latin1_General_100_BIN2_UTF8` collation on string filter columns so predicates push down into Parquet.

### F.8 Fabric Warehouse: data clustering, V-Order and tuning

```sql
-- Create a clustered table (preview): 1–4 columns, set at creation
CREATE TABLE dbo.orders
(
  order_id      bigint      NOT NULL,
  restaurant_id int         NOT NULL,
  courier_id    int         NULL,
  order_date    date        NOT NULL,
  city          varchar(40) NOT NULL,
  total_amount  decimal(12,2)
)
WITH (CLUSTER BY (order_date, restaurant_id));

-- Change clustering: CTAS into a new table
CREATE TABLE dbo.orders_c WITH (CLUSTER BY (city, order_date))
AS SELECT * FROM dbo.orders;

-- Which columns are clustered
SELECT t.name, c.name AS column_name, ic.data_clustering_ordinal
FROM sys.index_columns ic
JOIN sys.tables t  ON t.object_id = ic.object_id
JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
WHERE ic.data_clustering_ordinal > 0;
```

Rules from the docs: not for `bit`, LOB types, `varbinary`, `uniqueidentifier` or `IDENTITY` columns; works best when each load batch has at least about 1M rows; costs extra CU on ingestion; does not help equality joins.

**V-Order** is a write-time Parquet layout that speeds up reads (SQL and Direct Lake). Keep it on for read-heavy warehouses.

**Other Fabric tuning:**
- Load with `COPY INTO` or `INSERT ... SELECT` in big batches; avoid many tiny `INSERT ... VALUES` (each creates small files).
- Use `varchar` with sized lengths, not `varchar(max)`.
- Use query insights to find the top CPU and top remote-scan queries (J.4).

### F.9 Partitioning and partition switching (dedicated)

Partitioning helps **loading and deleting** (switch in / switch out) more than querying. Every partition is split again across 60 distributions, so too many partitions make row groups tiny.

⚠️ VERIFY: the docs rule of thumb is about **1 million rows per distribution per partition** for good CCI quality, i.e. a partition should hold at least ~60M rows. With 2 billion `orders` per year, monthly partitions are fine; daily partitions are not.

```sql
CREATE TABLE dbo.orders
(
  order_id bigint NOT NULL, restaurant_id int NOT NULL, courier_id int NULL,
  order_ts datetime2 NOT NULL, order_month int NOT NULL, total_amount decimal(12,2)
)
WITH
(
  DISTRIBUTION = HASH(order_id),
  CLUSTERED COLUMNSTORE INDEX,
  PARTITION (order_month RANGE RIGHT FOR VALUES (202601,202602,202603,202604,202605,202606,
                                                202607,202608,202609,202610,202611,202612))
);

-- Load a month into a staging table with the SAME structure and boundaries, then switch in
ALTER TABLE dbo.orders_stage SWITCH PARTITION 13 TO dbo.orders PARTITION 13 WITH (TRUNCATE_TARGET = ON);

-- Rows per partition
SELECT p.partition_number, SUM(p.rows) AS rows
FROM sys.partitions p
WHERE p.object_id = OBJECT_ID('dbo.orders') AND p.index_id IN (0,1)
GROUP BY p.partition_number ORDER BY p.partition_number;
```

**Fabric:** no user partitioning in Warehouse; use data clustering. **Serverless / Spark:** partition the lake folders (`year=/month=`), keep partitions large (hundreds of MB to a few GB per file).

### F.10 Loading fast: batching and bulk paths

| Product | Fastest path | Avoid |
|---|---|---|
| Dedicated | `COPY INTO` from ADLS (Parquet or compressed CSV), into a round-robin heap staging table, then CTAS | Singleton `INSERT`s; loading through the control node with SSIS row-by-row |
| Fabric Warehouse | `COPY INTO`, `INSERT ... SELECT` from Lakehouse/OneLake, pipelines copy activity | Small trickle inserts (many tiny files, more CU) |
| Serverless | Not a load target (read-only over lake, except CETAS) | n/a |
| Spark | Write Delta in large files; `optimizeWrite` | Many tiny files per micro-batch |

```sql
-- Dedicated: COPY INTO staging, run under a load workload group (more memory per query)
COPY INTO dbo.stg_orders_raw
FROM 'https://foodrunlake.blob.core.windows.net/landing/orders/2026/12/16/*.parquet'
WITH (
  FILE_TYPE = 'PARQUET',
  CREDENTIAL = (IDENTITY = 'Managed Identity'),
  AUTO_CREATE_TABLE = 'OFF'
)
OPTION (LABEL = 'etl:copy_orders_20261216');

-- Fabric Warehouse: same command shape
COPY INTO dbo.orders
FROM 'https://foodrunlake.dfs.core.windows.net/landing/orders/2026/12/16/*.parquet'
WITH (FILE_TYPE = 'PARQUET');
```

For CSV, split input into many files (at least one per distribution, i.e. multiples of 60 on dedicated) and compress them (gzip) to use all readers.

### F.11 Locking and concurrency

| Product | Model | What blocks | Tips |
|---|---|---|---|
| Dedicated | Table-level / partition-level locks; `READ UNCOMMITTED` default isolation, optional `READ_COMMITTED_SNAPSHOT` | DDL, `REBUILD`, `SWITCH`, `TRUNCATE` take exclusive locks; queued queries hold sessions | Turn on RCSI for mixed BI + ETL; schedule DDL; check `sys.dm_pdw_lock_waits` |
| Fabric Warehouse | Snapshot isolation; table-level conflict detection for writes | Two transactions writing the same table → one fails with a conflict error | Serialize writers per table; retry the loser |
| Serverless | Read-only queries | Nothing (no locks on lake files) | Use Delta to avoid reading half-written files |

```sql
-- Dedicated: who waits on whom
SELECT w.session_id, w.type, w.object_type, w.object_name, w.request_id, w.request_time, w.state
FROM sys.dm_pdw_lock_waits w;

-- Dedicated: turn on read committed snapshot (run in master)
ALTER DATABASE foodrun_dw SET READ_COMMITTED_SNAPSHOT ON;
```

### F.12 Slow-query analysis workflow

1. **Find it.** Dedicated: top `total_elapsed_time` in `sys.dm_pdw_exec_requests`. Fabric: `queryinsights.long_running_queries`. Serverless: `sys.dm_exec_requests` and Synapse Studio → Monitor → SQL requests.
2. **Was it waiting or working?** Dedicated: `status = 'Suspended'` or entries in `sys.dm_pdw_waits` = queued for slots → workload management problem, not the query. Fabric: `is_pool_under_pressure` in `sql_pool_insights`.
3. **Which step?** `sys.dm_pdw_request_steps` (dedicated). Long `SHUFFLE_MOVE`/`BROADCAST_MOVE` → distribution problem (F.2). One slow distribution → skew.
4. **Too much data read?** Fabric `data_scanned_remote_storage_mb`; serverless `data processed`. Add filters, clustering, pruning.
5. **Bad estimates?** Update statistics (F.6).
6. **Re-run with a label** and compare.

### F.13 Spark pool tuning (short)

- Turn on **autoscale** and **dynamic allocation**; size executors for the job, not the biggest job of the year.
- Keep shuffle partitions sane (`spark.sql.shuffle.partitions`) or rely on AQE (on by default in Spark 3.x).
- Write fewer, larger files (`OPTIMIZE` on Delta, `optimizeWrite`); Fabric Spark offers V-Order on write.
- Session-level config in a notebook:

```python
spark.conf.set("spark.sql.adaptive.enabled", "true")
spark.conf.set("spark.sql.shuffle.partitions", "200")
```

**Official docs:** [Distributed tables design](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-tables-distribute) · [Columnstore quality](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-memory-optimizations-for-columnstore-compression) · [EXPLAIN](https://learn.microsoft.com/en-us/sql/t-sql/queries/explain-transact-sql) · [Statistics (dedicated)](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/develop-tables-statistics) · [Serverless best practices](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/best-practices-serverless-sql-pool) · [Table partitions](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-tables-partition) · [COPY INTO](https://learn.microsoft.com/en-us/sql/t-sql/statements/copy-into-transact-sql) · [Fabric data clustering](https://learn.microsoft.com/en-us/fabric/data-warehouse/data-clustering) · [Fabric performance guidelines](https://learn.microsoft.com/en-us/fabric/data-warehouse/guidelines-warehouse-performance) · [Transactions in Fabric Warehouse](https://learn.microsoft.com/en-us/fabric/data-warehouse/transactions)

---

## G. Scalability & High Availability

Labels used here: **built-in** (the service does it), **requires external infra** (you build it), **paid / managed only** (costs extra capacity or a paid feature).

### G.1 Scaling options

| Product | Vertical (scale up/down) | Horizontal / concurrency | Labels | Notes |
|---|---|---|---|---|
| Dedicated | Change DWU (DW100c → DW30000c); takes minutes; cancels running queries | Fixed 60 distributions; more DWU = more compute nodes and slots (max 128 concurrent queries) | built-in | No read replicas inside one pool; scale-out of reads = RSC, MVs, or a second pool from restore |
| Serverless | Not sizable; service allocates compute per query | Automatic | built-in | Limit cost, not size (H.7) |
| Spark | Node size (Small → XXXLarge) | Autoscale nodes min–max; dynamic executor allocation | built-in | Fabric Spark: starter pools and custom pools |
| Fabric | Change F SKU (F2 → F2048) | Bursting and smoothing inside the SKU; split work across capacities | built-in / paid | Scaling the SKU is quick and does not cancel queries ⚠️ VERIFY |

```bash
# Dedicated: scale
az synapse sql pool update -g $RG --workspace-name $WS -n foodrun_dw --performance-level DW1500c

# Fabric: scale the capacity SKU
az fabric capacity update -g $RG --capacity-name foodruncap --sku "{name:F64,tier:Fabric}"
```

> ⚠️ Danger: Scaling a dedicated pool kills every running and queued query and every open transaction is rolled back. Wait for ETL to finish, or drain workload groups first.

### G.2 Replication, failover and availability

| Item | Dedicated | Serverless | Fabric Warehouse | Label |
|---|---|---|---|---|
| Local redundancy of data | Azure Storage (premium, locally redundant) under the pool | Your ADLS account (choose LRS/ZRS/GRS) | OneLake (zone-redundant where the region supports it ⚠️ VERIFY) | built-in |
| Compute failover | Service restarts failed nodes automatically | Service-managed | Service-managed | built-in |
| Read replicas | Not available | n/a | Not available (use SQL analytics endpoints over mirrored/shortcut data for read offload) | n/a |
| Cross-region | Geo-backup + geo-restore to another region | Lake storage GRS/RA-GRS | Fabric BCDR: OneLake data replication setting on the capacity ⚠️ VERIFY; you recreate items in the paired region | built-in (geo-backup), paid (BCDR storage) |
| Zone redundancy | ⚠️ VERIFY | via storage account | ⚠️ VERIFY per region | built-in where available |

### G.3 Backup and restore

**Dedicated SQL pool** (built-in):

- **Automatic restore points:** snapshots taken throughout the day ⚠️ VERIFY (docs: at least every 8 hours), kept for **7 days**.
- **User-defined restore points:** up to **42** ⚠️ VERIFY, also kept 7 days. Take one before risky changes.
- **Geo-backup:** one per day copied to the paired region ⚠️ VERIFY (can be turned off to save storage).
- A **paused** pool takes no new automatic restore points ⚠️ VERIFY; take a user-defined one before pausing for a long time.
- Restore creates a **new** pool; you then rename or redirect clients.

```powershell
# User-defined restore point (PowerShell; az CLI has no direct verb ⚠️ VERIFY)
New-AzSynapseSqlPoolRestorePoint -WorkspaceName foodrun-syn -Name foodrun_dw -RestorePointLabel "before_orders_rebuild_20261217"

# List restore points
Get-AzSynapseSqlPoolRestorePoint -WorkspaceName foodrun-syn -Name foodrun_dw
```

```bash
# Restore to a new pool from a point in time
az synapse sql pool restore -g $RG --workspace-name $WS -n foodrun_dw \
  --dest-name foodrun_dw_restored --time 2026-12-16T22:00:00Z
```

**Serverless:** nothing to back up in the pool except metadata (views, external tables, credentials) → keep it in source control (B.8). The data is in ADLS: use soft delete, versioning, and GRS on the storage account.

**Fabric Warehouse** (built-in):

- **Restore in place** to a system or user-defined restore point in the retention period ⚠️ VERIFY (feature naming and retention).
- **Time travel** in queries: `OPTION (FOR TIMESTAMP AS OF '2026-12-16T22:00:00')` (UTC), within the retention period (default 30 days, 1–120). Not inside views; dropping a table drops its history.
- **Zero-copy clones:** `CREATE TABLE dbo.orders_backup AS CLONE OF dbo.orders;` optionally `AT '2026-12-16T22:00:00'`.

```sql
-- What did yesterday's orders look like before the bad update?
SELECT COUNT(*), SUM(total_amount)
FROM dbo.orders
WHERE order_date = '2026-12-15'
OPTION (FOR TIMESTAMP AS OF '2026-12-16T22:00:00');

-- Recover the table as a clone from that time
CREATE TABLE dbo.orders_recovered AS CLONE OF dbo.orders AT '2026-12-16T22:00:00';
```

### G.4 Typical RPO/RTO per pattern

These are **achievable ranges in practice, not guarantees**. Measure your own with restore drills.

| Pattern | Product | Typical RPO | Typical RTO | Label |
|---|---|---|---|---|
| Automatic restore point restore (same region) | Dedicated | Up to ~8 h (time since last snapshot) ⚠️ VERIFY | Tens of minutes to hours (grows with data size) | built-in |
| User-defined restore point before change | Dedicated | 0 relative to that point | Same as above | built-in |
| Geo-restore from geo-backup | Dedicated | Up to ~24 h | Hours | built-in |
| Re-run pipelines from lake (bronze → gold) | All | Whatever is in the lake (minutes) | Hours (rebuild cost) | requires external infra (your pipelines) |
| Time travel / clone | Fabric Warehouse | Seconds (any point in retention) | Minutes | built-in |
| Restore in place | Fabric Warehouse | Restore point granularity ⚠️ VERIFY | Minutes | built-in |
| Fabric BCDR to paired region | Fabric | Replication lag, not published ⚠️ VERIFY | Hours (recreate items, repoint) | paid / managed only (capacity setting) |
| Serverless | Lake storage RA-GRS | Storage replication (minutes, async) | Minutes to recreate views from source control | requires external infra |

### G.5 Multi-region and DR patterns (FoodRun)

1. **Lake-first DR (all products).** Bronze/silver data lives in ADLS/OneLake with GRS or BCDR replication. Warehouse objects are code (dbt / SQL projects). DR = recreate pool or warehouse in the paired region, run the gold build. Cheap, slow.
2. **Dedicated + geo-restore.** Use daily geo-backup; script the restore (B.2 commands) and DNS/connection string switch. Medium cost, RPO about a day.
3. **Fabric + BCDR + mirrored code.** Turn on BCDR for the capacity holding gold warehouses, keep workspace items in Git, and practice recreating in the second region.

**Official docs:** [Backup and restore (dedicated)](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/backup-and-restore) · [Geo-restore](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-restore-from-geo-backup) · [Scale compute](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/quickstart-scale-compute-portal) · [Fabric time travel](https://learn.microsoft.com/en-us/fabric/data-warehouse/time-travel) · [Fabric restore in place](https://learn.microsoft.com/en-us/fabric/data-warehouse/restore-in-place) · [Fabric table clones](https://learn.microsoft.com/en-us/fabric/data-warehouse/clone-table) · [Fabric reliability / BCDR](https://learn.microsoft.com/en-us/fabric/security/experience-specific-guidance)

---

## H. Resource Utilization & Cost Optimization

Prices change and differ by region and agreement, so this guide gives **no prices**. Use the [Azure Synapse pricing page](https://azure.microsoft.com/pricing/details/synapse-analytics/), the [Microsoft Fabric pricing page](https://azure.microsoft.com/pricing/details/microsoft-fabric/) and the [Azure pricing calculator](https://azure.microsoft.com/pricing/calculator/).

**What you pay for, per product:**

| Product | Compute billing unit | Storage billing | Biggest waste source |
|---|---|---|---|
| Dedicated | DWU-hours while **online** (paused = no compute charge) | Data + snapshots (incl. geo-backup) | Pools left running nights/weekends; oversized DWU |
| Serverless | Data processed (per MB, min 10 MB per query) | Your ADLS account | CSV/JSON scans without pruning; `SELECT *` |
| Spark | vCore-hours of running nodes | ADLS | Idle sessions, oversized pools, small-file rewrites |
| Fabric | Capacity Units (CU) per second of the F SKU while active (pay-as-you-go) or reserved | OneLake storage (+ BCDR, + soft-deleted data ⚠️ VERIFY) | Capacity sized for peak; capacity never paused; background refresh churn |

### H.1 Over-provisioning signals

Thresholds below are **investigation triggers, not rules**. Look at at least two weeks of data, including month-end.

| Product | Signal | Where to look | Trigger to investigate |
|---|---|---|---|
| Dedicated | DWU used % low most of the day | Azure Monitor metric `DWU used percentage` ⚠️ VERIFY metric name | p95 < 30 % over 14 days |
| Dedicated | Few queries, no queuing | `sys.dm_pdw_exec_requests` status `Suspended` count | Nothing ever waits for a slot |
| Dedicated | Pool online when no one queries | Requests per hour = 0 for long periods | ≥ 8 idle hours/day |
| Fabric | CU % low | Capacity Metrics app, utilization chart | p95 < 40 % and no throttling ever |
| Fabric | Capacity on 24/7 for a 9–5 team | Capacity Metrics timeline | Flat near-zero nights |
| Spark | Executors idle | Spark UI / monitoring hub | Many nodes allocated, little task time |

### H.2 Under-provisioning signals

| Product | Signal | Where to look | Trigger to investigate |
|---|---|---|---|
| Dedicated | Queries waiting for resources | `sys.dm_pdw_exec_requests WHERE status='Suspended'`; `sys.dm_pdw_resource_waits` | Regular queuing in business hours |
| Dedicated | tempdb pressure / spills | `sys.dm_pdw_nodes_db_session_space_usage` ⚠️ VERIFY; Azure Monitor `Tempdb used percentage` | Sustained > 70 % |
| Dedicated | Adaptive cache churn | `Cache hit percentage` low + `Cache used percentage` high | Hit % falling while used % ~100 % |
| Fabric | Throttling | Capacity Metrics app overages / `CapacityLimitExceeded` errors | Any interactive delay in business hours |
| Fabric | Carry-forward keeps growing | Capacity Metrics, "overage" / burndown | Burndown never reaches zero overnight |
| Serverless | Timeouts on large scans | Query errors, `sys.dm_exec_requests_history` | Fix data layout before anything else (no size knob) |

### H.3 Right-sizing steps

1. **Measure two weeks** (H.1/H.2 signals) including the busiest day (FoodRun: Friday dinner + month-end finance close).
2. **Fix the data first.** Skew, bad distribution, missing statistics, trimmed row groups (F.2–F.6) make any size look too small.
3. **Separate workloads** (H.7). One big ETL burst often drives the size choice for everyone.
4. **Change one step at a time** (DW1000c → DW500c, F64 → F32), keep it for a full week, compare.
5. **Schedule sizes** if the shape is predictable: scale up before the nightly load, down after.
6. **Record the decision** with the evidence; review quarterly (K.7).

### H.4 Pause and auto-pause

| Product | Pause? | How | Label |
|---|---|---|---|
| Dedicated | Yes, manual or scheduled | `az synapse sql pool pause/resume`; schedule with Azure Automation, Logic Apps, or a pipeline Web activity | built-in action, scheduling = requires external infra |
| Serverless | Nothing to pause (no idle charge) | n/a | built-in |
| Spark | Auto-pause after idle minutes (default 15 ⚠️ VERIFY) | Pool setting `autoPause` | built-in |
| Fabric | Yes, pause/resume the capacity (pay-as-you-go only) | Azure portal, `az fabric capacity suspend/resume`, REST | built-in action, scheduling = external |

```bash
# Dedicated: pause at 22:00, resume at 05:00 (run from Automation / pipeline)
az synapse sql pool pause  -g $RG --workspace-name $WS -n foodrun_dw
az synapse sql pool resume -g $RG --workspace-name $WS -n foodrun_dw

# Spark: auto-pause after 10 idle minutes
az synapse spark pool update -g $RG --workspace-name $WS -n foodrunspark \
  --enable-auto-pause true --delay 10

# Fabric capacity
az fabric capacity suspend -g $RG --capacity-name foodruncap
az fabric capacity resume  -g $RG --capacity-name foodruncap
```

> ⚠️ Danger: Pausing a Fabric capacity that is carrying **overage (carry-forward)** bills the remaining smoothed usage right away ⚠️ VERIFY, and every item on that capacity (warehouses, semantic models, reports) becomes unavailable. Pausing a dedicated pool cancels running queries. Check for active work first (J.1 / J.4).

### H.5 Autoscale and its limits

- **Dedicated:** no autoscale. DWU changes are manual or scripted.
- **Serverless:** automatic by design; limit cost with H.8 instead.
- **Spark:** autoscale between min and max nodes, plus dynamic executor allocation. Set the max to a number you are willing to pay for at peak.
- **Fabric:** no automatic SKU change. **Bursting** lets a job use more than the SKU for a short time; **smoothing** spreads the cost (H.6). Optional **autoscale billing for Spark** moves Spark to separate pay-as-you-go ⚠️ VERIFY (preview/GA status).

```bash
az synapse spark pool update -g $RG --workspace-name $WS -n foodrunspark \
  --enable-auto-scale true --min-node-count 3 --max-node-count 10
```

### H.6 Fabric capacity: smoothing, throttling and surge protection

Fabric measures usage in **30-second timepoints**. Instead of charging peaks as they happen, it **smooths** them:

| Operation type | Examples | Smoothed over |
|---|---|---|
| Interactive | Warehouse/SQL endpoint queries from users, report DAX queries | 5 to 64 minutes |
| Background | Pipelines, Spark jobs, dataflows, semantic model refresh, warehouse loads ⚠️ VERIFY classification of warehouse queries | 24 hours |

When smoothed usage goes over the SKU, the overage is **carried forward** and throttling steps in by stage:

| Future usage already consumed | What happens |
|---|---|
| ≤ 10 minutes | **Overage protection**: nothing is throttled |
| 10 to 60 minutes | **Interactive delay**: new interactive operations wait 20 seconds |
| 60 minutes to 24 hours | **Interactive rejection**: new interactive operations are rejected |
| > 24 hours | **Background rejection**: background jobs are rejected too |

The error clients see is `CapacityLimitExceeded`. Retrying in a loop makes it worse (D.4).

**How to fix overload (in order):**

1. **Find the top consumers** in the Capacity Metrics app (item + operation), and in query insights (J.4).
2. **Fix them:** better data layout (F.8), smaller result sets, fewer refreshes, incremental loads.
3. **Move timing:** run background jobs when interactive use is low (their 24-hour smoothing still counts, but it spreads).
4. **Isolate:** put heavy ETL workspaces on a separate capacity so reports stay responsive.
5. **Surge protection** ⚠️ VERIFY: capacity-level setting that rejects new background jobs when usage crosses a limit you set, protecting interactive users.
6. **Scale the SKU** only after steps 1–5, and size to the smoothed p95, not the raw peak.

> ⚠️ Danger: Scaling a capacity up to escape throttling, then straight back down, does not remove the carried-forward overage you already built; it is still burned down or billed ⚠️ VERIFY. Fix the cause.

### H.7 Workload isolation

**Dedicated: workload groups and classifiers** (built-in). Guarantee ETL a share and cap ad-hoc users.

```sql
-- 30 % reserved for nightly loads, may grow to 60 %
CREATE WORKLOAD GROUP wg_foodrun_etl
WITH ( MIN_PERCENTAGE_RESOURCE = 30,
       CAP_PERCENTAGE_RESOURCE = 60,
       REQUEST_MIN_RESOURCE_GRANT_PERCENT = 10,
       QUERY_EXECUTION_TIMEOUT_SEC = 7200 );

-- Ad-hoc analysts: no guarantee, capped, short timeout
CREATE WORKLOAD GROUP wg_foodrun_adhoc
WITH ( MIN_PERCENTAGE_RESOURCE = 0,
       CAP_PERCENTAGE_RESOURCE = 25,
       REQUEST_MIN_RESOURCE_GRANT_PERCENT = 3,
       QUERY_EXECUTION_TIMEOUT_SEC = 900 );

CREATE WORKLOAD CLASSIFIER wc_etl
WITH ( WORKLOAD_GROUP = 'wg_foodrun_etl', MEMBERNAME = 'etl_loader', IMPORTANCE = HIGH );

CREATE WORKLOAD CLASSIFIER wc_analysts
WITH ( WORKLOAD_GROUP = 'wg_foodrun_adhoc', MEMBERNAME = 'foodrun_analysts', IMPORTANCE = BELOW_NORMAL );
```

**Fabric:** isolation is by **capacity** and **workspace** (one capacity per environment or per heavy workload). Inside a warehouse there are no user-defined workload groups ⚠️ VERIFY (workload management is automatic, with separate SELECT vs ingestion pools).

**Serverless:** isolation by cost limits (H.8) and by separate workspaces.

### H.8 Query cost controls

```sql
-- Serverless: data-processed budgets (in TB). Queries that would go over are rejected.
EXEC sp_set_data_processed_limit @type = N'daily',   @limit_tb = 1;
EXEC sp_set_data_processed_limit @type = N'weekly',  @limit_tb = 4;
EXEC sp_set_data_processed_limit @type = N'monthly', @limit_tb = 12;

-- Usage so far
SELECT type, data_processed_mb FROM sys.dm_external_data_processed;

-- Current limits
SELECT * FROM sys.configurations WHERE name LIKE 'Data processed %';
```

```sql
-- Dedicated: hard timeout per workload group (see H.7)
ALTER WORKLOAD GROUP wg_foodrun_adhoc WITH ( QUERY_EXECUTION_TIMEOUT_SEC = 600 );
```

- **Client-side timeouts** (all products): `CommandTimeout` (.NET), `Statement.setQueryTimeout` (JDBC), `timeout` (pyodbc).
- **Fabric:** no per-query budget inside the warehouse ⚠️ VERIFY; control cost with capacity size, surge protection, and query insights reviews.
- **Spark:** cap with pool max nodes and per-session executor limits.

### H.9 Storage lifecycle and egress

| Item | Action | Label |
|---|---|---|
| ADLS raw files (serverless / Spark) | Lifecycle policy: hot → cool after 30 days → archive after 180 days for bronze; never archive files that views read | built-in (storage) |
| Small files | Compact to 100 MB–1 GB Parquet/Delta files (`OPTIMIZE` in Spark) | built-in |
| Delta history | `VACUUM` old files after retention; keep enough for time travel needs | built-in |
| Dedicated snapshots | Delete unneeded user-defined restore points; turn off geo-backup on non-prod ⚠️ VERIFY | built-in |
| Dropped dedicated pools | A final snapshot is kept for 7 days ⚠️ VERIFY; delete leftover dev pools | built-in |
| Fabric OneLake | Remove unused tables, old clones; retention for soft-deleted data counts as storage ⚠️ VERIFY | built-in |
| Egress | Keep compute and storage in the **same region**; cross-region reads and downloads to on-prem cost bandwidth | n/a |

### H.10 Waste Hunt

Run these monthly (K.7). Each one is small, safe to run, and points to money.

- [ ] **Dedicated pool online with no work**: count requests per hour over the last days (DMV keeps ~10,000 recent requests).
  ```sql
  SELECT DATEPART(hour, submit_time) AS hr, COUNT(*) AS requests
  FROM sys.dm_pdw_exec_requests
  WHERE submit_time > DATEADD(day, -2, GETDATE()) AND session_id <> SESSION_ID()
  GROUP BY DATEPART(hour, submit_time) ORDER BY hr;
  ```
- [ ] **Non-prod pools never paused**: list pools and their state.
  ```bash
  az synapse sql pool list -g $RG --workspace-name $WS --query "[].{name:name,sku:sku.name,status:status}" -o table
  ```
- [ ] **Fabric capacities running 24/7 for dev/test**: list capacities and states.
  ```bash
  az fabric capacity list --query "[].{name:name,sku:sku.name,state:state}" -o table
  ```
- [ ] **Serverless top data-processed queries**: find scans that read the most.
  ```sql
  SELECT TOP 20 start_time, data_processed_mb, total_elapsed_time_ms, LEFT(command, 200) AS cmd
  FROM sys.dm_exec_requests_history
  ORDER BY data_processed_mb DESC;
  ```
- [ ] **CSV/JSON read by serverless every day**: look for `FORMAT = 'CSV'` views over hot data; convert to Parquet/Delta.
  ```sql
  SELECT name, OBJECT_DEFINITION(object_id) AS def
  FROM sys.views
  WHERE OBJECT_DEFINITION(object_id) LIKE '%CSV%';
  ```
- [ ] **Unused tables in dedicated pool**: largest tables not touched by recent requests.
  ```sql
  SELECT t.name, SUM(p.rows) AS row_count
  FROM sys.tables t JOIN sys.partitions p ON t.object_id = p.object_id AND p.index_id <= 1
  GROUP BY t.name ORDER BY row_count DESC;
  -- compare names against sys.dm_pdw_exec_requests.command text over the last week
  ```
- [ ] **Replicated tables that are too large** (> ~2 GB compressed is the doc guidance): switch to hash.
  ```sql
  SELECT t.name, tdp.distribution_policy_desc
  FROM sys.tables t JOIN sys.pdw_table_distribution_properties tdp ON t.object_id = tdp.object_id
  WHERE tdp.distribution_policy_desc = 'REPLICATE';
  -- then check size: DBCC PDW_SHOWSPACEUSED('dbo.restaurants');
  ```
- [ ] **Unused materialized views**: they cost storage and load time.
  ```sql
  SELECT v.name FROM sys.views v JOIN sys.indexes i ON v.object_id = i.object_id
  WHERE i.index_id = 1;  -- materialized views have a clustered index
  -- check usage: EXPLAIN on top queries, or DBCC PDW_SHOWMATERIALIZEDVIEWOVERHEAD('dbo.mv_daily_orders');
  ```
- [ ] **User-defined restore points piling up**:
  ```powershell
  Get-AzSynapseSqlPoolRestorePoint -WorkspaceName foodrun-syn -Name foodrun_dw | Where-Object RestorePointType -eq 'DISCRETE'
  ```
- [ ] **Spark pools without auto-pause** or with a high max-nodes:
  ```bash
  az synapse spark pool list -g $RG --workspace-name $WS \
    --query "[].{name:name,autoPause:autoPause.enabled,delay:autoPause.delayInMinutes,max:autoScale.maxNodeCount}" -o table
  ```
- [ ] **Small files in the lake** (slow and costly scans):
  ```python
  # Fabric / Synapse Spark notebook
  spark.sql("DESCRIBE DETAIL foodrun.orders").select("numFiles", "sizeInBytes").show()
  ```
- [ ] **Fabric warehouse queries that never hit the cache and scan a lot**:
  ```sql
  SELECT TOP 20 distributed_statement_id, total_elapsed_time_ms, allocated_cpu_time_ms,
         data_scanned_remote_storage_mb, result_cache_hit, LEFT(command, 200) AS cmd
  FROM queryinsights.exec_requests_history
  WHERE start_time > DATEADD(day, -7, GETUTCDATE())
  ORDER BY data_scanned_remote_storage_mb DESC;
  ```
- [ ] **Semantic models refreshing more often than data changes** (Fabric background CU): review refresh schedules.
  ```bash
  # Power BI REST: list refresh schedules
  curl -s -H "Authorization: Bearer $TOKEN" \
    "https://api.powerbi.com/v1.0/myorg/groups/$WORKSPACE_ID/datasets/$DATASET_ID/refreshSchedule"
  ```
- [ ] **Storage lifecycle missing on raw zone**:
  ```bash
  az storage account management-policy show -g $RG --account-name $SA
  ```

**Official docs:** [Pause and resume dedicated](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/pause-and-resume-compute-portal) · [Workload management](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-workload-management) · [Serverless cost control](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/data-processed) · [Fabric throttling](https://learn.microsoft.com/en-us/fabric/enterprise/throttling) · [Fabric capacity smoothing](https://learn.microsoft.com/en-us/fabric/enterprise/fabric-operations) · [Spark pool autoscale](https://learn.microsoft.com/en-us/azure/synapse-analytics/spark/apache-spark-autoscale) · [Pricing (Synapse)](https://azure.microsoft.com/pricing/details/synapse-analytics/) · [Pricing (Fabric)](https://azure.microsoft.com/pricing/details/microsoft-fabric/)

---

## I. Security & Access Management

| Control | Dedicated | Serverless | Fabric Warehouse / SQL endpoint | Label |
|---|---|---|---|---|
| Authentication | Microsoft Entra ID + SQL auth | Entra ID + SQL auth | **Entra ID only** (no SQL logins) | Native |
| Workspace roles | Synapse RBAC (Synapse Administrator, SQL Administrator, Contributor…) | Same | Workspace roles Admin / Member / Contributor / Viewer + item sharing | Native |
| Object permissions | GRANT / DENY / REVOKE, database roles | Same (on views, external tables, credentials) | GRANT / DENY / REVOKE, database roles | Native |
| Row-level security | Yes (security policy + predicate function) | No ⚠️ VERIFY | Yes | Native |
| Column-level security | Yes (GRANT SELECT on columns) | Yes on views | Yes | Native |
| Dynamic data masking | Yes | No ⚠️ VERIFY | Yes | Native |
| Encryption at rest | TDE (service key on by default for new pools ⚠️ VERIFY); customer-managed key at workspace level | Storage encryption on your ADLS | OneLake encryption at rest; CMK for Fabric workspaces ⚠️ VERIFY | Native / CMK = Native with Key Vault |
| Encryption in transit | TLS 1.2+ | TLS 1.2+ | TLS 1.2+ | Native |
| Network | Managed VNet, data exfiltration protection, private endpoints, firewall rules ⚠️ VERIFY details | Same | Private links (tenant/workspace level), managed private endpoints, trusted workspace access ⚠️ VERIFY | Native (some need F SKU) |
| Auditing | Azure SQL auditing to Storage / Log Analytics / Event Hubs | Same | SQL audit logs for Fabric Warehouse ⚠️ VERIFY GA | Native |
| Lake data access | Managed identity / workspace identity to ADLS | Managed identity, SAS, or user passthrough | OneLake security roles ⚠️ VERIFY (preview status) | Native |

### I.1 Least-privilege FoodRun roles

The idea: users get roles, roles get permissions on **schemas**, nobody gets `db_owner` for daily work.

```sql
-- Schemas by purpose
CREATE SCHEMA stg;   -- loads land here
CREATE SCHEMA core;  -- orders, order_items, restaurants, couriers, deliveries
CREATE SCHEMA rpt;   -- views for reports

-- Roles
CREATE ROLE foodrun_loader;
CREATE ROLE foodrun_analyst;
CREATE ROLE foodrun_support;

-- Loader: write staging, merge into core, no reading of reports
GRANT SELECT, INSERT, UPDATE, DELETE, ALTER ON SCHEMA::stg  TO foodrun_loader;
GRANT SELECT, INSERT, UPDATE, DELETE        ON SCHEMA::core TO foodrun_loader;
GRANT ADMINISTER DATABASE BULK OPERATIONS TO foodrun_loader;   -- COPY INTO (dedicated)

-- Analyst: read reports and core, nothing else
GRANT SELECT ON SCHEMA::rpt  TO foodrun_analyst;
GRANT SELECT ON SCHEMA::core TO foodrun_analyst;
DENY  SELECT ON core.couriers(phone_number, bank_account) TO foodrun_analyst;  -- column-level

-- Support: only report views
GRANT SELECT ON SCHEMA::rpt TO foodrun_support;

-- Members (Entra groups, not individuals)
CREATE USER [sg-foodrun-analysts] FROM EXTERNAL PROVIDER;   -- dedicated / serverless
ALTER ROLE foodrun_analyst ADD MEMBER [sg-foodrun-analysts];
-- Fabric: users come from the workspace / item sharing; still use GRANT for object-level rules
```

### I.2 Row-level security: each restaurant sees only its orders

```sql
CREATE SCHEMA sec;
GO
CREATE FUNCTION sec.fn_restaurant_filter(@restaurant_id INT)
RETURNS TABLE WITH SCHEMABINDING
AS RETURN
  SELECT 1 AS allowed
  FROM core.restaurant_users ru
  WHERE ru.restaurant_id = @restaurant_id
    AND ru.user_name = USER_NAME()
  UNION ALL
  SELECT 1 WHERE IS_ROLEMEMBER('foodrun_analyst') = 1;
GO
CREATE SECURITY POLICY sec.orders_by_restaurant
ADD FILTER PREDICATE sec.fn_restaurant_filter(restaurant_id) ON core.orders
WITH (STATE = ON);
```

> ⚠️ Danger: RLS and CLS make queries **skip the result set cache** (E.2) and can change plans. Test performance with the policy on, not only as an admin.

### I.3 Dynamic data masking

```sql
ALTER TABLE core.couriers ALTER COLUMN phone_number
  ADD MASKED WITH (FUNCTION = 'partial(0,"XXX-XXX-",4)');
ALTER TABLE core.couriers ALTER COLUMN email
  ADD MASKED WITH (FUNCTION = 'email()');
GRANT UNMASK TO foodrun_support;   -- only if really needed
```

Masking hides values in results; it is **not** encryption. A user with ad-hoc query rights can still infer values with `WHERE` filters.

### I.4 Secrets and identities

- Use **managed identity** (workspace identity in Synapse, workspace identity / service principal in Fabric) to reach ADLS, Key Vault and sources. No storage keys in code.
- Keep remaining secrets (source DB passwords, API keys) in **Azure Key Vault**, referenced from linked services / connections.
- Serverless credentials:

```sql
CREATE DATABASE SCOPED CREDENTIAL cred_foodrun_lake WITH IDENTITY = 'Managed Identity';
CREATE EXTERNAL DATA SOURCE foodrun_lake
WITH ( LOCATION = 'https://foodrunlake.dfs.core.windows.net/raw', CREDENTIAL = cred_foodrun_lake );
```

### I.5 Network and audit

```bash
# Dedicated / serverless: turn on auditing to Log Analytics
az synapse sql audit-policy update -g $RG --workspace-name $WS \
  --state Enabled --log-analytics-target-state Enabled --log-analytics-workspace-resource-id $LAW_ID

# Workspace firewall: remove "allow all" rules used during setup
az synapse workspace firewall-rule list -g $RG --workspace-name $WS -o table
az synapse workspace firewall-rule delete -g $RG --workspace-name $WS --name allowAll --yes
```

> ⚠️ Danger: **Managed VNet and data exfiltration protection can only be chosen when the Synapse workspace is created** ⚠️ VERIFY. Decide before go-live; changing later means a new workspace and migration.

**Edition / SKU gates** ⚠️ VERIFY: Fabric private links, managed private endpoints, CMK and some governance features require an F SKU (not trial / not Power BI Premium P SKU in every case). Check the feature page before designing around it.

**Official docs:** [Synapse security white paper](https://learn.microsoft.com/en-us/azure/synapse-analytics/guidance/security-white-paper-introduction) · [Synapse RBAC](https://learn.microsoft.com/en-us/azure/synapse-analytics/security/synapse-workspace-synapse-rbac) · [Managed VNet](https://learn.microsoft.com/en-us/azure/synapse-analytics/security/synapse-workspace-managed-vnet) · [Fabric Warehouse security](https://learn.microsoft.com/en-us/fabric/data-warehouse/security) · [Fabric RLS](https://learn.microsoft.com/en-us/fabric/data-warehouse/row-level-security) · [Fabric DDM](https://learn.microsoft.com/en-us/fabric/data-warehouse/dynamic-data-masking) · [Fabric security overview](https://learn.microsoft.com/en-us/fabric/security/security-overview)

---

## J. Monitoring & Observability

### J.1 Dedicated SQL pool: DMVs

| View | What it tells you |
|---|---|
| `sys.dm_pdw_exec_requests` | Recent ~10,000 requests: status, times, resource class, `result_cache_hit` |
| `sys.dm_pdw_request_steps` | Steps of a distributed plan (moves, returns) with row counts and times |
| `sys.dm_pdw_sql_requests` | Per-distribution SQL for a step (find the slow distribution) |
| `sys.dm_pdw_dms_workers` | Data Movement Service work per step |
| `sys.dm_pdw_waits` / `sys.dm_pdw_resource_waits` | Lock waits and queuing for concurrency slots |
| `sys.dm_pdw_exec_sessions` | Sessions, logins, client apps |
| `sys.dm_pdw_nodes_db_column_store_row_group_physical_stats` | Row group health (F.4) |
| `sys.dm_workload_management_workload_groups_stats` | Workload group usage (H.7) |

### J.2 Serverless

- `sys.dm_exec_requests_history` — completed queries with `data_processed_mb` and errors.
- `sys.dm_external_data_processed` — usage against the daily/weekly/monthly budgets (H.8).
- Synapse Studio **Monitor → SQL requests** for a visual list.

### J.3 Spark

- Synapse Studio / Fabric **Monitoring hub** → Spark applications.
- Spark UI and Spark History Server: stages, skewed tasks, spill, shuffle size.
- Diagnostic emitters can send Spark logs and metrics to Log Analytics, Storage or Event Hubs ⚠️ VERIFY config keys.

### J.4 Fabric Warehouse: query insights

Built into every warehouse and SQL analytics endpoint, in the `queryinsights` schema. Keeps **30 days**; new queries can take **up to 15 minutes** to appear.

| View | Use |
|---|---|
| `queryinsights.exec_requests_history` | Every completed query: elapsed time, `allocated_cpu_time_ms`, `data_scanned_remote_storage_mb`, `result_cache_hit` |
| `queryinsights.exec_sessions_history` | Sessions |
| `queryinsights.long_running_queries` | Queries grouped by shape, sorted by median time |
| `queryinsights.frequently_run_queries` | Most-run query shapes |

```sql
-- Top CPU queries, last 7 days
SELECT TOP 20 query_hash, COUNT(*) AS runs,
       SUM(allocated_cpu_time_ms) AS cpu_ms, AVG(total_elapsed_time_ms) AS avg_ms,
       MAX(LEFT(command, 200)) AS sample
FROM queryinsights.exec_requests_history
WHERE start_time > DATEADD(day, -7, GETUTCDATE())
GROUP BY query_hash ORDER BY cpu_ms DESC;

-- Top remote-scan queries (candidates for CLUSTER BY / better filters, F.8)
SELECT TOP 20 query_hash, SUM(data_scanned_remote_storage_mb) AS remote_mb, COUNT(*) AS runs
FROM queryinsights.exec_requests_history
WHERE start_time > DATEADD(day, -7, GETUTCDATE())
GROUP BY query_hash ORDER BY remote_mb DESC;
```

Live queries: `sys.dm_exec_requests` and `sys.dm_exec_sessions` (filter `session_id <> @@SPID`).

### J.5 Fabric Capacity Metrics app

A Microsoft-provided Power BI app (install from AppSource, admin only). Shows CU usage per item and operation, smoothing, overages, throttling stages and carry-forward (H.6). It is the **only** place to see capacity-wide pressure; warehouse query insights do not show CU.

### J.6 Platform metrics and integrations

| Integration | Products | Label | Notes |
|---|---|---|---|
| **Azure Monitor metrics** | Dedicated, serverless, Spark | Native | DWU used %, CPU %, tempdb used %, cache hit/used %, active/queued queries, data processed |
| **Diagnostic settings → Log Analytics** | Dedicated (`SqlRequests`, `RequestSteps`, `ExecRequests`, `DmsWorkers`, `Waits`), Synapse workspace, Spark | Native | Keeps history beyond DMV retention; query with KQL ⚠️ VERIFY category names |
| **Fabric workspace monitoring** | Fabric (Eventhouse-based logs per workspace) | Native ⚠️ VERIFY GA status | Query logs with KQL |
| **Azure Monitor alerts / action groups** | Dedicated, Spark | Native | Email/Teams/webhook on thresholds |
| **Grafana** | Azure Monitor datasource (metrics + Log Analytics) | External tool (OSS) / Azure Managed Grafana | Dashboards across Azure services |
| **Datadog** | Azure integration | External tool (commercial) | Pulls Azure Monitor metrics |
| **New Relic** | Azure integration | External tool (commercial) | Pulls Azure Monitor metrics |
| **Prometheus** | — | — | **No official Prometheus exporter** for Synapse or Fabric. Use Azure Monitor / Grafana, or a community exporter at your own risk. |

```bash
# Send dedicated pool logs to Log Analytics
az monitor diagnostic-settings create --name foodrun-dw-diag \
  --resource $POOL_ID --workspace $LAW_ID \
  --logs '[{"category":"ExecRequests","enabled":true},{"category":"RequestSteps","enabled":true},{"category":"Waits","enabled":true}]' \
  --metrics '[{"category":"AllMetrics","enabled":true}]'
```

```kusto
// Log Analytics: slowest dedicated requests in the last 24 h
SynapseSqlPoolExecRequests
| where TimeGenerated > ago(24h) and Status == "Completed"
| extend dur_s = datetime_diff('second', EndTime, StartTime)
| top 20 by dur_s desc
| project StartTime, dur_s, ResourceClass, Command
```

### J.7 Key metrics and what "bad" looks like

These are starting points for alerts; tune them to your baseline.

| Metric | Product | Looks bad when | First check |
|---|---|---|---|
| DWU used % | Dedicated | > 90 % for long periods with queuing | Top requests (J.1), skew (F.2) |
| Queued queries | Dedicated | Regular in business hours | Resource classes, workload groups |
| Tempdb used % | Dedicated | > 70 % sustained | Large moves (`ShuffleMove`), spills |
| Adaptive cache hit % | Dedicated | Falling while used % is ~100 % | Scale up or reduce scanned columns |
| Data processed per day | Serverless | Near the daily limit by noon | Top scans (H.10) |
| CU % (smoothed) | Fabric | > 80 % for hours | Capacity Metrics top items |
| Throttling stage | Fabric | Any interactive delay | H.6 steps |
| Failed requests | All | Rising trend | Error text, auth changes |
| Row groups < 100k rows | Dedicated | > 20 % of row groups | F.4 rebuild plan |
| Spark job spill / skew | Spark | One task 10x the median | Repartition, salting |

### J.8 Top 15 monitoring queries / commands

```sql
-- 1. Dedicated: running and queued requests
SELECT request_id, status, submit_time, total_elapsed_time, resource_class, LEFT(command, 120) AS cmd
FROM sys.dm_pdw_exec_requests WHERE status IN ('Running','Suspended') ORDER BY submit_time;

-- 2. Dedicated: slowest completed requests today
SELECT TOP 20 request_id, total_elapsed_time, resource_class, LEFT(command, 120) AS cmd
FROM sys.dm_pdw_exec_requests
WHERE status = 'Completed' AND submit_time > CAST(GETDATE() AS DATE)
ORDER BY total_elapsed_time DESC;

-- 3. Dedicated: steps of one request (where did the time go?)
SELECT step_index, operation_type, location_type, status, total_elapsed_time, row_count
FROM sys.dm_pdw_request_steps WHERE request_id = 'QID12345' ORDER BY step_index;

-- 4. Dedicated: who is waiting for what
SELECT session_id, type, object_name, request_id, state FROM sys.dm_pdw_waits;

-- 5. Dedicated: slot / resource waits
SELECT * FROM sys.dm_pdw_resource_waits;

-- 6. Dedicated: sessions by app and login
SELECT login_name, app_name, COUNT(*) AS sessions FROM sys.dm_pdw_exec_sessions
WHERE status <> 'Closed' GROUP BY login_name, app_name;

-- 7. Dedicated: skew per table (F.2)
DBCC PDW_SHOWSPACEUSED('core.orders');

-- 8. Dedicated: result set cache hit rate today
SELECT result_cache_hit, COUNT(*) FROM sys.dm_pdw_exec_requests
WHERE submit_time > CAST(GETDATE() AS DATE) GROUP BY result_cache_hit;

-- 9. Dedicated: workload group usage
SELECT * FROM sys.dm_workload_management_workload_groups_stats;

-- 10. Serverless: top data processed
SELECT TOP 20 data_processed_mb, total_elapsed_time_ms, LEFT(command, 120) AS cmd
FROM sys.dm_exec_requests_history ORDER BY data_processed_mb DESC;

-- 11. Serverless: budget used
SELECT type, data_processed_mb FROM sys.dm_external_data_processed;

-- 12. Fabric: running queries now
SELECT session_id, status, start_time, total_elapsed_time, LEFT(r.command, 120) AS cmd
FROM sys.dm_exec_requests r WHERE session_id <> @@SPID;

-- 13. Fabric: long-running query shapes
SELECT TOP 20 * FROM queryinsights.long_running_queries ORDER BY median_total_elapsed_time_ms DESC;

-- 14. Fabric: most frequent query shapes
SELECT TOP 20 * FROM queryinsights.frequently_run_queries ORDER BY number_of_runs DESC;
```

```bash
# 15. Azure Monitor: dedicated DWU used % for the last day
az monitor metrics list --resource $POOL_ID --metric "DWUUsedPercent" \
  --interval PT1H --start-time $(date -u -v-1d +%Y-%m-%dT%H:%MZ) -o table   # ⚠️ VERIFY metric id
```

**Official docs:** [Monitor dedicated with DMVs](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-manage-monitor) · [Synapse monitoring with Azure Monitor](https://learn.microsoft.com/en-us/azure/synapse-analytics/monitoring/how-to-monitor-using-azure-monitor) · [Fabric query insights](https://learn.microsoft.com/en-us/fabric/data-warehouse/query-insights) · [Fabric Capacity Metrics app](https://learn.microsoft.com/en-us/fabric/enterprise/metrics-app) · [Fabric workspace monitoring](https://learn.microsoft.com/en-us/fabric/fundamentals/workspace-monitoring-overview) · [Grafana Azure Monitor datasource](https://grafana.com/docs/grafana/latest/datasources/azure-monitor/)

---

## K. Maintenance & Administration

### K.1 Backup and restore (summary)

Commands are in G.3. Routine: take a **user-defined restore point** before every risky deploy (dedicated), and run a **restore drill** each quarter that measures real RTO. In Fabric, test time travel and clone on a copy of `orders`.

### K.2 Deploy and migrate

| Tool | Use | Products |
|---|---|---|
| **SQL database projects + SqlPackage (DACPAC)** | Schema as code; `Publish` diffs and deploys | Dedicated, serverless (limited), Fabric Warehouse |
| **dbt** (`dbt-synapse`, `dbt-fabric`) | Transformations as SELECT models + tests | Dedicated, Fabric Warehouse |
| **Fabric Git integration + deployment pipelines** | Promote items Dev → Test → Prod | Fabric |
| **Synapse Git integration + ARM/workspace templates** | Promote pipelines, notebooks, scripts | Synapse |
| **Fabric migration assistant** ⚠️ VERIFY | Move dedicated pool schema/code into a Fabric Warehouse (B.9) | Dedicated → Fabric |

```bash
# Extract the dedicated pool schema, then publish it to a test pool
SqlPackage /Action:Extract /SourceConnectionString:"$DW_CONN" /TargetFile:foodrun_dw.dacpac
SqlPackage /Action:Script  /SourceFile:foodrun_dw.dacpac /TargetConnectionString:"$TEST_CONN" /OutputPath:deploy.sql
SqlPackage /Action:Publish /SourceFile:foodrun_dw.dacpac /TargetConnectionString:"$TEST_CONN"
```

> ⚠️ Danger: Review `deploy.sql` (the `Script` action) before `Publish` to production. A changed distribution column makes SqlPackage rebuild the table with CTAS, which can take hours on `orders`.

### K.3 Index and statistics maintenance (dedicated)

```sql
-- Rebuild the columnstore for one hot partition (less impact than whole table)
ALTER INDEX ALL ON core.orders REBUILD PARTITION = 12;

-- Reorganize to compress open delta row groups (online)
ALTER INDEX cci_orders ON core.orders REORGANIZE;

-- Update statistics after big loads
UPDATE STATISTICS core.orders;
UPDATE STATISTICS core.order_items (stat_order_id) WITH FULLSCAN;
```

Fabric Warehouse has **no index maintenance**: compaction and statistics are automatic ⚠️ VERIFY (manual `UPDATE STATISTICS` is still allowed). Lakehouse tables: run `OPTIMIZE` and `VACUUM` from Spark or table maintenance.

### K.4 Cleanup

- Drop staging tables after loads (`stg.*_YYYYMMDD`); keep a naming rule so the cleanup is safe.
- Remove unused external tables, credentials and data sources (serverless).
- `VACUUM` Delta tables with a retention that still covers your time travel needs.
- Delete stale user-defined restore points and dev pools (H.10).

### K.5 Health-check script (dedicated)

```sql
-- 1. Tables with skew > 10 %
-- (run DBCC PDW_SHOWSPACEUSED per large table, or the skew query in F.2)
-- 2. Row group quality
SELECT OBJECT_NAME(rg.object_id) AS tbl,
       SUM(CASE WHEN rg.total_rows < 100000 THEN 1 ELSE 0 END) AS small_rgs,
       COUNT(*) AS all_rgs
FROM sys.dm_pdw_nodes_db_column_store_row_group_physical_stats rg
GROUP BY OBJECT_NAME(rg.object_id) ORDER BY small_rgs DESC;
-- 3. Stale statistics (older than 7 days)
SELECT OBJECT_NAME(s.object_id) AS tbl, s.name, STATS_DATE(s.object_id, s.stats_id) AS updated
FROM sys.stats s JOIN sys.tables t ON s.object_id = t.object_id
WHERE STATS_DATE(s.object_id, s.stats_id) < DATEADD(day, -7, GETDATE());
-- 4. Queued requests right now
SELECT COUNT(*) AS queued FROM sys.dm_pdw_exec_requests WHERE status = 'Suspended';
-- 5. Result set cache status
SELECT name, is_result_set_caching_on FROM sys.databases;
```

### K.6 Upgrades and patching

All four engines are **managed**: Microsoft patches the SQL engine, OS and Spark runtime. Your jobs:

- Watch Azure Service Health and the Fabric release plan / "What's new" pages.
- Set a **maintenance window** for dedicated pools so updates land in quiet hours.
- Pin and test the **Spark runtime version**; move off a runtime before its end-of-support date.
- Re-test driver versions (ODBC 18, mssql-jdbc) on a schedule.

```bash
az synapse sql pool update -g $RG --workspace-name $WS -n foodrun_dw \
  --maintenance-window-day Sunday --maintenance-window-time 02:00   # ⚠️ VERIFY CLI flags
```

### K.7 Maintenance schedule

| When | Task | Product |
|---|---|---|
| **Daily** | Check failed loads and pipeline runs | All |
| Daily | Look at queued queries / throttling events | Dedicated / Fabric |
| Daily | Update statistics on tables loaded today | Dedicated |
| Daily | Check serverless budget used | Serverless |
| **Weekly** | Top 20 slow and costly queries (J.8) | All |
| Weekly | Row group health and skew for large tables | Dedicated |
| Weekly | Capacity Metrics review (CU trend, overages) | Fabric |
| Weekly | `OPTIMIZE` small-file Delta tables | Spark / Lakehouse |
| **Monthly** | Waste Hunt (H.10) | All |
| Monthly | Access review: roles, workspace members, firewall rules | All |
| Monthly | Rebuild partitions with poor row groups | Dedicated |
| Monthly | Review pause schedules and SKU sizes | Dedicated / Fabric |
| **Quarterly** | Restore drill + RTO measurement | All |
| Quarterly | Spark runtime / driver version review | Spark / clients |
| Quarterly | Right-sizing decision review (H.3) | Dedicated / Fabric |

**Official docs:** [SqlPackage](https://learn.microsoft.com/en-us/sql/tools/sqlpackage/sqlpackage) · [Manage columnstore indexes](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-memory-optimizations-for-columnstore-compression) · [Statistics (dedicated)](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-tables-statistics) · [Maintenance schedules](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/maintenance-scheduling) · [Fabric deployment pipelines](https://learn.microsoft.com/en-us/fabric/cicd/deployment-pipelines/intro-to-deployment-pipelines) · [Fabric Warehouse statistics](https://learn.microsoft.com/en-us/fabric/data-warehouse/statistics)

---

## L. Extensions, Plugins & Ecosystem

Synapse and Fabric have no user-installable engine extensions. The ecosystem is drivers, tools and integrations.

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| SSMS | IDE | Query, DMVs, object explorer | Installer (Windows) | Free (Microsoft) | Dedicated, serverless, Fabric | Microsoft |
| VS Code + mssql extension | IDE | Query and SQL projects | VS Code marketplace | Free / MIT ⚠️ VERIFY | All SQL endpoints | Microsoft |
| SqlPackage | Deploy | DACPAC extract/publish | `dotnet tool install -g microsoft.sqlpackage` | Free (Microsoft) | Dedicated, Fabric Warehouse | Microsoft |
| dbt-synapse | Transform | dbt adapter for dedicated pools | `pip install dbt-synapse` | Apache 2.0 | Dedicated | Community (dbt-msft) |
| dbt-fabric | Transform | dbt adapter for Fabric Warehouse | `pip install dbt-fabric` | MIT ⚠️ VERIFY | Fabric Warehouse | Microsoft |
| ODBC Driver 18 for SQL Server | Driver | ODBC access (pyodbc, R) | OS package | Free (Microsoft) | All SQL endpoints | Microsoft |
| mssql-jdbc | Driver | JDBC access | Maven `com.microsoft.sqlserver:mssql-jdbc` | MIT | All SQL endpoints | Microsoft |
| Microsoft.Data.SqlClient | Driver | .NET access | NuGet | MIT | All SQL endpoints | Microsoft |
| Azure Data Factory / Synapse pipelines / Fabric Data Factory | Ingestion | Copy and orchestrate | Built-in | Managed-service only | All | Microsoft |
| Fabric Mirroring | Ingestion | Near-real-time copy of Azure SQL, Cosmos DB, Snowflake and more into OneLake | Built-in | Managed-service only | Fabric | Microsoft |
| Power BI | BI | Reports, Direct Lake / DirectQuery (E.7) | Built-in / Desktop | Native (paid license) | All | Microsoft |
| Microsoft Purview | Governance | Catalog, lineage, sensitivity labels | Azure resource / Fabric built-in | Native (paid tiers) | All | Microsoft |
| semantic-link (SemPy) | Python lib | Read semantic models and run DAX from notebooks | `%pip install semantic-link` | Microsoft license ⚠️ VERIFY | Fabric | Microsoft |
| Great Expectations | Data quality | Expectations on tables/DataFrames | `pip install great_expectations` | Apache 2.0 | Spark, SQL endpoints | Community / GX |
| Terraform azurerm | IaC | Synapse workspaces, pools, Spark pools | Terraform registry | MPL 2.0 | Synapse | HashiCorp + Microsoft |
| Terraform fabric provider | IaC | Fabric workspaces, items, capacities assignment | Terraform registry `microsoft/fabric` | MPL 2.0 | Fabric | Microsoft |
| Azure Data Studio | IDE | (Retired; use VS Code) ⚠️ VERIFY retirement date | — | — | — | Microsoft |

**Official docs:** [dbt Fabric setup](https://learn.microsoft.com/en-us/fabric/data-warehouse/tutorial-setup-dbt) · [Connectivity to Fabric Warehouse](https://learn.microsoft.com/en-us/fabric/data-warehouse/connectivity) · [Fabric Mirroring](https://learn.microsoft.com/en-us/fabric/mirroring/overview) · [Semantic link](https://learn.microsoft.com/en-us/fabric/data-science/semantic-link-overview) · [Terraform provider for Fabric](https://learn.microsoft.com/en-us/fabric/admin/terraform-provider) ⚠️ VERIFY URL · [Microsoft Purview with Fabric](https://learn.microsoft.com/en-us/fabric/governance/microsoft-purview-fabric)

---

## M. Workload Profiles (Production-Ready Configurations)

> These profiles are **starting points to validate with load testing**, not final answers. Run your real FoodRun queries at expected concurrency, watch J.7 metrics, then adjust one setting at a time. For new projects, Microsoft points new warehouse work toward **Fabric**; the dedicated settings are for existing Synapse estates.

### M.1 Local dev

- **Assumptions:** one developer, sample data (≤ 10 GB), no SLA. There is **no local emulator** for Synapse or Fabric.
- **Config:** Fabric trial or the smallest F SKU shared by the team, paused outside work hours; or serverless SQL over a dev ADLS container. dbt or SQL project runs locally against it.

```bash
az fabric capacity create -g $RG --capacity-name foodrundev --sku "{name:F2,tier:Fabric}" \
  --administration "{members:[dev-lead@contoso.com]}" --location westeurope
```
```sql
EXEC sp_set_data_processed_limit @type = N'daily', @limit_tb = 0.1;  -- serverless sandbox guardrail
```

- **Why:** cheapest always-available target; budgets stop runaway scans.
- **Trade-offs:** small SKU throttles quickly (H.6); behaviour of large data (skew, spills) is not visible.

### M.2 Small prod

- **Assumptions:** < 1 TB, nightly load, ~20 report users, 8-to-6 usage.
- **Config:** Fabric F8–F16 with one Warehouse; or dedicated DW100c–DW500c **paused at night**.

```sql
-- Dedicated: turn on result set caching (run in master)
ALTER DATABASE foodrun_dw SET RESULT_SET_CACHING ON;
```
- **Changed vs dev:** a dedicated capacity/pool for prod only; pause schedule (H.4); RSC on.
- **Why:** reports repeat the same queries; nights are idle.
- **Trade-offs:** pause means no access at night; cold cache after resume.

### M.3 Medium prod

- **Assumptions:** 1–10 TB, hourly loads, 100+ users, some ad-hoc analysts.
- **Config:** Fabric F32–F64, ETL workspace on its own capacity if throttling appears; or dedicated DW1000c–DW2000c with workload groups (H.7).

```sql
CREATE WORKLOAD GROUP wg_foodrun_etl   WITH (MIN_PERCENTAGE_RESOURCE = 30, CAP_PERCENTAGE_RESOURCE = 60, REQUEST_MIN_RESOURCE_GRANT_PERCENT = 10);
CREATE WORKLOAD GROUP wg_foodrun_adhoc WITH (MIN_PERCENTAGE_RESOURCE = 0,  CAP_PERCENTAGE_RESOURCE = 25, REQUEST_MIN_RESOURCE_GRANT_PERCENT = 3, QUERY_EXECUTION_TIMEOUT_SEC = 900);
```
- **Changed vs small:** workload isolation; hash distribution reviewed for `orders`/`order_items` on `order_id` (F.2); materialized views for daily restaurant sales (E.3).
- **Why:** loads and reports now overlap.
- **Trade-offs:** reserved percentages sit idle when ETL is not running.

### M.4 High-throughput (ingestion)

- **Assumptions:** continuous ingestion of order events, many concurrent small loads.
- **Config:** land events in OneLake/ADLS (Eventstream, Spark Structured Streaming, or Mirroring), then **micro-batch** `COPY INTO` every few minutes; never singleton `INSERT`s.

```sql
COPY INTO stg.order_events
FROM 'https://foodrunlake.dfs.core.windows.net/events/2026/12/17/*.parquet'
WITH (FILE_TYPE = 'PARQUET', CREDENTIAL = (IDENTITY = 'Managed Identity'));
```
- **Changed vs medium:** batching layer; staging as round-robin heap (dedicated) then CTAS/merge into CCI.
- **Why:** columnstore and MPP engines love big batches (≥ 1M rows per distribution for dedicated row groups).
- **Trade-offs:** minutes of latency; real-time dashboards belong in Real-Time Intelligence (Eventhouse/KQL) instead.

### M.5 Read-heavy (dashboards)

- **Assumptions:** hundreds of concurrent dashboard users, same queries repeat.
- **Config:** Power BI **Direct Lake** (E.7) or Import over the gold warehouse; RSC on; replicated dimension tables (`restaurants`, `couriers`) in dedicated; Fabric data clustering on `order_date` (F.8).

```sql
CREATE TABLE core.restaurants WITH (DISTRIBUTION = REPLICATE, CLUSTERED COLUMNSTORE INDEX)
AS SELECT * FROM stg.restaurants;
```
- **Changed vs medium:** move repeated reads to caches and the semantic model.
- **Why:** dedicated pools cap at 128 concurrent queries; Fabric interactive CU is smoothed only 5–64 min.
- **Trade-offs:** cache staleness until refresh; Direct Lake falls back to DirectQuery when limits are exceeded.

### M.6 Write-heavy (OLTP)

- **This profile does not fit.** Synapse and Fabric warehouses are analytical engines: single-row writes, high-frequency updates and many small transactions are slow and costly here.
- **Alternative:** run FoodRun's order-taking app on **Azure SQL Database**, **SQL database in Fabric**, or **Azure Cosmos DB**, and use **Fabric Mirroring** (or CDC + pipelines) to bring data to OneLake for analytics.
- **Trade-offs:** two systems to run; analytics is seconds-to-minutes behind.

### M.7 Analytics (large scans, data science)

- **Assumptions:** 10 TB+, wide aggregations, notebooks.
- **Config:** Lakehouse Delta tables with V-Order, read by Spark and the SQL analytics endpoint; Fabric F64+ or dedicated DW3000c+ only for heavy SQL; serverless for exploration with budgets.

```python
spark.conf.set("spark.sql.parquet.vorder.default", "true")   # ⚠️ VERIFY key and default per runtime
spark.sql("OPTIMIZE foodrun.orders ZORDER BY (order_date)")
```
- **Changed vs read-heavy:** shift from caches to data layout (file size, clustering, partition pruning).
- **Why:** big scans gain more from reading less data than from more compute.
- **Trade-offs:** maintenance jobs (`OPTIMIZE`, `VACUUM`) use background CU.

**Official docs:** [Fabric Warehouse performance guidelines](https://learn.microsoft.com/en-us/fabric/data-warehouse/guidelines-warehouse-performance) · [Dedicated best practices](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/best-practices-dedicated-sql-pool) · [Serverless best practices](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/best-practices-serverless-sql-pool) · [Fabric Mirroring](https://learn.microsoft.com/en-us/fabric/mirroring/overview) · [Direct Lake](https://learn.microsoft.com/en-us/fabric/fundamentals/direct-lake-overview)

---

## N. Troubleshooting & Anti-Patterns

Each problem follows **Symptom → Diagnose → Root causes → Fix → Prevent**.

### N.1 Connection exhaustion
- **Symptom:** new logins fail or hang; dedicated pool reports too many sessions (limit 1024 ⚠️ VERIFY).
- **Diagnose:** `SELECT app_name, COUNT(*) FROM sys.dm_pdw_exec_sessions WHERE status <> 'Closed' GROUP BY app_name;`
- **Root causes:** pool size per app instance × instances too high; BI tools opening many sessions.
- **Fix:** lower client `Max Pool Size`; `KILL 'SIDnnn'` orphaned sessions.
- **Prevent:** sizing rule in D.3; one pool per service, not per request.

### N.2 High CPU / DWU used near 100 %
- **Symptom:** everything slow, DWU used % or Fabric CU % pinned.
- **Diagnose:** J.8 #2 (dedicated) or J.4 top CPU (Fabric).
- **Root causes:** a few bad queries, data movement from wrong distribution, missing filters.
- **Fix:** tune the top 5 queries first (F.12); only then scale.
- **Prevent:** weekly top-query review (K.7).

### N.3 High memory / spills
- **Symptom:** queries slow with large tempdb use; low-quality row groups after loads.
- **Diagnose:** tempdb used % metric; `sys.dm_pdw_nodes_db_column_store_row_group_physical_stats` trim reasons `MEMORY_LIMITATION`.
- **Root causes:** loader on a small resource class; huge sorts and hash joins.
- **Fix:** load with a larger static resource class (`staticrc40`+) or a workload group with higher `REQUEST_MIN_RESOURCE_GRANT_PERCENT`.
- **Prevent:** dedicated loader user and classifier (H.7).

### N.4 Disk / tempdb saturation
- **Symptom:** `tempdb` full errors; storage growing fast.
- **Diagnose:** Azure Monitor `Tempdb used percentage`; `DBCC PDW_SHOWSPACEUSED`.
- **Root causes:** `ShuffleMove`/`BroadcastMove` of large tables; leftover staging tables.
- **Fix:** align distribution keys on join columns; drop staging tables.
- **Prevent:** distribution review in design (F.2); cleanup job (K.4).

### N.5 Slow queries
- **Symptom:** one report or job got slower.
- **Diagnose:** `EXPLAIN` and `sys.dm_pdw_request_steps` (F.5); Fabric query insights history for the same `query_hash`.
- **Root causes:** stale statistics, data growth, new skew, plan change.
- **Fix:** `UPDATE STATISTICS`; fix skew; rewrite with filters on partition/clustering columns.
- **Prevent:** statistics after loads; alert on p95 duration per query shape.

### N.6 Lock contention
- **Symptom:** queries `Suspended` waiting on objects.
- **Diagnose:** `sys.dm_pdw_waits`, `sys.dm_pdw_lock_waits`.
- **Root causes:** loads updating tables while reports read (no RCSI); long DDL like index rebuild.
- **Fix:** enable `READ_COMMITTED_SNAPSHOT` (dedicated); swap tables with `RENAME OBJECT` or partition switch.
- **Prevent:** load into staging, then switch (F.9).

### N.7 Replication lag (geo-backup, mirroring, SQL endpoint sync)
- **Symptom:** geo-restore point older than expected; mirrored or Lakehouse data missing from the SQL analytics endpoint.
- **Diagnose:** restore point list (G.3); mirroring monitoring page; SQL endpoint metadata sync status ⚠️ VERIFY.
- **Root causes:** paused pool (no snapshots); source throttling; large Delta logs slowing endpoint sync.
- **Fix:** take a user-defined restore point; trigger metadata refresh; compact Delta tables.
- **Prevent:** alert on mirroring lag; `OPTIMIZE` regularly.

### N.8 Cache misses
- **Symptom:** repeated report queries don't speed up.
- **Diagnose:** `result_cache_hit` in J.8 #8 or Fabric `exec_requests_history`.
- **Root causes:** RSC off (dedicated default); non-deterministic functions; RLS/CLS; data changes evict the cache.
- **Fix:** turn RSC on; remove `GETDATE()` from report SQL (pass the date as a parameter).
- **Prevent:** report SQL style guide (E.2).

### N.9 Connection leaks
- **Symptom:** session count climbs all day, falls only on app restart.
- **Diagnose:** sessions by `app_name` and `login_time` (D.5).
- **Root causes:** code not closing connections/readers; notebooks left open.
- **Fix:** `using`/`with` blocks; idle timeout in the pool.
- **Prevent:** code review; alert on session count trend.

### N.10 Excessive indexing
- **Symptom:** loads slow; storage grows; little query gain.
- **Diagnose:** `SELECT * FROM sys.indexes WHERE object_id = OBJECT_ID('core.orders');`
- **Root causes:** OLTP habits: many nonclustered indexes on CCI tables.
- **Fix:** drop unused secondary indexes; rely on CCI, ordered CCI or clustering.
- **Prevent:** index changes need a measured query to justify them.

### N.11 Poor partitioning
- **Symptom:** row groups tiny; partition elimination doesn't help.
- **Diagnose:** row counts per partition per distribution.
- **Root causes:** daily partitions on a dedicated pool (60 distributions × hundreds of partitions = tiny row groups).
- **Fix:** monthly or yearly partitions; aim for ≥ 1M rows per distribution per partition ⚠️ VERIFY.
- **Prevent:** do the math before creating partitions (F.9).

### N.12 Unnecessary background jobs
- **Symptom:** Fabric CU busy at night; background rejection on the next day.
- **Diagnose:** Capacity Metrics app → background operations by item.
- **Root causes:** refresh schedules every 15 min on data that changes daily; duplicated pipelines.
- **Fix:** align schedules to data arrival; event-based triggers.
- **Prevent:** monthly Waste Hunt (H.10).

### N.13 Data skew
- **Symptom:** one distribution finishes long after the others.
- **Diagnose:** `DBCC PDW_SHOWSPACEUSED('core.orders');` skew query in F.2.
- **Root causes:** distribution column with few values or many NULLs (e.g. `courier_id` for unassigned orders).
- **Fix:** CTAS to a new table distributed on a high-cardinality column (`order_id`), then rename.
- **Prevent:** check cardinality and NULLs before choosing the key.

### N.14 Replicated table rebuild storms
- **Symptom:** first queries after each load are slow; `BroadcastMove` steps appear.
- **Diagnose:** `SELECT * FROM sys.pdw_replicated_table_cache_state;`
- **Root causes:** replicated tables modified often, or too large (> ~2 GB).
- **Fix:** warm up after loads with `SELECT TOP 1 * FROM core.restaurants;`; switch big ones to hash.
- **Prevent:** replicate only small, slowly changing dimensions.

### N.15 Trimmed row groups
- **Symptom:** many row groups < 100k rows; scans slower than expected.
- **Diagnose:** trim reasons query (F.4).
- **Root causes:** small trickle loads, memory pressure, dictionary size.
- **Fix:** `ALTER INDEX ... REBUILD` per partition with a large resource class.
- **Prevent:** batch loads (M.4); loader resource class (N.3).

### N.16 Fabric throttling
- **Symptom:** `CapacityLimitExceeded`; 20-second delays; reports failing.
- **Diagnose:** Capacity Metrics app throttling and overage charts.
- **Root causes:** one heavy item, burst of refreshes, capacity sized for average not p95.
- **Fix:** H.6 steps; pause retry loops.
- **Prevent:** surge protection; separate ETL capacity; alerts on CU %.

### N.17 Serverless TB blowup
- **Symptom:** data processed jumps from GB to TB; budget hit.
- **Diagnose:** J.8 #10.
- **Root causes:** CSV/JSON scans; wildcard paths without `filepath()` filters; `SELECT *` on wide files.
- **Fix:** convert to Parquet/Delta; filter on `filepath()`; select columns.
- **Prevent:** `sp_set_data_processed_limit`; views that always include partition filters.

**Common anti-patterns:** using a warehouse for OLTP (M.6) · singleton `INSERT` loops · daily partitions on dedicated · round-robin for large fact tables that join · `SELECT *` from serverless · scaling up instead of fixing skew · retrying throttled requests in a tight loop.

**Official docs:** [Troubleshoot dedicated SQL pool](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-troubleshoot) · [Troubleshoot serverless](https://learn.microsoft.com/en-us/troubleshoot/azure/synapse-analytics/serverless-sql/serverless-sql-performance) ⚠️ VERIFY URL · [Fabric Warehouse troubleshooting](https://learn.microsoft.com/en-us/fabric/data-warehouse/troubleshoot-fabric-data-warehouse) · [Fabric throttling](https://learn.microsoft.com/en-us/fabric/enterprise/throttling)

---

## O. Quick Reference & Checklists

### O.1 Essential admin commands

```bash
az synapse sql pool pause|resume -g $RG --workspace-name $WS -n foodrun_dw        # stop/start dedicated billing
az synapse sql pool update -g $RG --workspace-name $WS -n foodrun_dw --performance-level DW1000c
az fabric capacity suspend|resume -g $RG --capacity-name foodruncap
az fabric capacity update -g $RG --capacity-name foodruncap --sku "{name:F64,tier:Fabric}"
```
```sql
ALTER DATABASE foodrun_dw SET RESULT_SET_CACHING ON;                 -- dedicated, run in master
SELECT * FROM sys.dm_pdw_exec_requests WHERE status IN ('Running','Suspended');
KILL 'QID12345';                                                     -- dedicated request
DBCC PDW_SHOWSPACEUSED('core.orders');                               -- skew
UPDATE STATISTICS core.orders;
EXEC sp_set_data_processed_limit @type = N'daily', @limit_tb = 1;   -- serverless budget
SELECT TOP 20 * FROM queryinsights.long_running_queries;            -- Fabric
CREATE TABLE core.orders_copy AS CLONE OF core.orders;              -- Fabric zero-copy clone
```

### O.2 Top 20 parameters

| # | Parameter | Product | Starting point |
|---|---|---|---|
| 1 | Service objective (DWU) | Dedicated | Smallest that meets load window; DW100c dev |
| 2 | Pause schedule | Dedicated | Pause outside business + load hours |
| 3 | `RESULT_SET_CACHING` | Dedicated | ON for report databases |
| 4 | Resource class / workload group | Dedicated | `staticrc40`-like grant for loaders |
| 5 | `MIN/CAP_PERCENTAGE_RESOURCE` | Dedicated | ETL 30/60, ad-hoc 0/25 |
| 6 | `QUERY_EXECUTION_TIMEOUT_SEC` | Dedicated | 900 for ad-hoc |
| 7 | `DISTRIBUTION` per table | Dedicated | HASH(order_id) facts, REPLICATE small dims |
| 8 | `READ_COMMITTED_SNAPSHOT` | Dedicated | ON |
| 9 | Partition grain | Dedicated | Monthly or coarser |
| 10 | `sp_set_data_processed_limit` daily | Serverless | Set before first user |
| 11 | File format | Serverless/Spark | Parquet / Delta |
| 12 | F SKU | Fabric | Smoothed p95 CU, not raw peak |
| 13 | Capacity pause | Fabric | Dev/test paused nights |
| 14 | Surge protection | Fabric | ON for shared capacities ⚠️ VERIFY |
| 15 | Result set caching | Fabric | ON (default) |
| 16 | Data clustering `CLUSTER BY` | Fabric | `order_date` on big facts (preview) |
| 17 | Time travel retention | Fabric | 30 days default (1–120) |
| 18 | Spark auto-pause | Spark | 10–15 min |
| 19 | Spark autoscale min/max | Spark | 3 / budget-limited max |
| 20 | Client `Max Pool Size` + retry | Clients | D.3 sizing rule; backoff, not loops |

### O.3 Performance checklist
- [ ] Facts hash-distributed on a high-cardinality join key; skew < 10 %
- [ ] Small dimensions replicated (dedicated) and warmed after loads
- [ ] Statistics updated after every large load
- [ ] Row groups mostly ≥ 100k rows (target ~1M)
- [ ] Serverless reads Parquet/Delta with `filepath()` pruning
- [ ] Fabric big facts clustered on common filters; top queries reviewed weekly

### O.4 Production readiness checklist
- [ ] Restore drill done; RTO measured and written down
- [ ] User-defined restore point step in every deploy (dedicated)
- [ ] Schema in source control (SQL project / dbt / Fabric Git)
- [ ] Workload isolation configured (groups or separate capacities)
- [ ] Maintenance window set; Spark runtime support date known
- [ ] OLTP workloads kept off the warehouse (M.6)

### O.5 Security checklist
- [ ] Entra ID groups only; no shared SQL logins for people
- [ ] Least-privilege roles per schema (I.1); no daily `db_owner`
- [ ] RLS / CLS / masking on courier and customer personal data
- [ ] Managed identity + Key Vault; no keys in code
- [ ] Private endpoints / managed VNet decided before go-live
- [ ] Auditing to Log Analytics; firewall "allow all" removed

### O.6 Monitoring checklist
- [ ] Diagnostic settings send logs + metrics to Log Analytics
- [ ] Capacity Metrics app installed and reviewed weekly
- [ ] Alerts: DWU/CU %, queued queries, failed loads, serverless budget
- [ ] Top 15 queries (J.8) saved and run weekly
- [ ] Dashboard in Azure Monitor workbooks or Grafana

### O.7 Cost / efficiency checklist
- [ ] Non-prod pools and capacities pause automatically
- [ ] SKU / DWU right-sized with two weeks of data (H.3)
- [ ] Serverless budgets set (daily/weekly/monthly)
- [ ] Spark auto-pause and max nodes set
- [ ] Lifecycle policy on raw lake zones; small files compacted
- [ ] Monthly Waste Hunt done (H.10); pricing checked on the official pricing pages

### O.8 Commonly used tools
SSMS · VS Code + mssql · SqlPackage · dbt (dbt-synapse, dbt-fabric) · Synapse Studio · Fabric portal · Fabric Capacity Metrics app · Azure CLI (`az synapse`, `az fabric`) · Azure Monitor + Log Analytics · Power BI · Microsoft Purview · Terraform (azurerm, fabric) · Great Expectations.

**Official docs:** [Dedicated SQL pool docs](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/) · [Fabric Data Warehouse docs](https://learn.microsoft.com/en-us/fabric/data-warehouse/) · [az synapse CLI](https://learn.microsoft.com/en-us/cli/azure/synapse) · [az fabric CLI](https://learn.microsoft.com/en-us/cli/azure/fabric) ⚠️ VERIFY URL

---

## Sources

All checked against official documentation; last verified 2026-12-17. Items marked ⚠️ VERIFY were not confirmed in this pass.

- Azure Synapse Analytics overview — https://learn.microsoft.com/en-us/azure/synapse-analytics/overview-what-is
- Dedicated SQL pool memory and concurrency limits — https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/memory-concurrency-limits
- Dedicated SQL pool capacity limits — https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-service-capacity-limits
- Result set caching (dedicated) — https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/performance-tuning-result-set-caching
- Distributed tables design — https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-tables-distribute
- Workload management — https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-workload-management
- Backup and restore (dedicated) — https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/backup-and-restore
- Serverless SQL pool cost control — https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/data-processed
- Serverless SQL pool best practices — https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/best-practices-serverless-sql-pool
- Fabric Data Warehouse overview — https://learn.microsoft.com/en-us/fabric/data-warehouse/data-warehousing
- Fabric result set caching — https://learn.microsoft.com/en-us/fabric/data-warehouse/result-set-caching
- Fabric query insights — https://learn.microsoft.com/en-us/fabric/data-warehouse/query-insights
- Fabric data clustering — https://learn.microsoft.com/en-us/fabric/data-warehouse/data-clustering
- Fabric time travel — https://learn.microsoft.com/en-us/fabric/data-warehouse/time-travel
- Fabric throttling — https://learn.microsoft.com/en-us/fabric/enterprise/throttling
- Fabric Capacity Metrics app — https://learn.microsoft.com/en-us/fabric/enterprise/metrics-app
- Migrate dedicated SQL pool to Fabric — https://learn.microsoft.com/en-us/fabric/data-warehouse/migration-synapse-dedicated-sql-pool-warehouse
- Pricing (no prices copied here) — https://azure.microsoft.com/pricing/details/synapse-analytics/ · https://azure.microsoft.com/pricing/details/microsoft-fabric/

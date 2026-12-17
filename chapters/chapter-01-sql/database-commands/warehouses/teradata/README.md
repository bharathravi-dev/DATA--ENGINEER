# Teradata — Architecture, Configuration & Efficiency Guide

> Commands reference: [../teradata.md](../teradata.md)
> Versions covered: **Teradata Database Engine 20 (20.00)**, the current release line on VantageCloud Enterprise, VantageCloud Lake and VantageCore (released mid-2025; the exact latest maintenance build is ⚠️ VERIFY), with notes for sites still on **17.20** (where older docs call the engine "Advanced SQL Engine"). Tools: **Teradata Tools and Utilities (TTU) 20.00** (BTEQ, TPT, ODBC, Studio). Behaviour that changed between versions is called out inline.
> Editions / services: **VantageCloud Enterprise** (Teradata-managed, on AWS, Azure or Google Cloud) · **VantageCloud Lake** (cloud-native: primary cluster + elastic **compute groups**, Block File System + **Object File System** on object storage; sold as Standard, Lake and Lake+ packages) · **VantageCore** (self-managed: **IntelliFlex** appliance and **VMware** virtual edition) · **ClearScape Analytics Experience** (free hosted sandbox for learning). Licensing and price lists are links only: see [teradata.com/cloud/pricing](https://www.teradata.com/cloud/pricing).
> Last verified: 2026-12-17 (checked against docs.teradata.com on this date: Database Engine 20 release pages, DBS Control field pages (MaxLoadTasks, MaxParseTreeSegs, DeadLockTimeout, EnableTempBLC and the TempBLC* fields), Teradata System Limits (session limits), gtwcontrol, the Workload Management User Guide 20.00 (TASM vs TIWM comparison), DBQL limit options and recommended scenarios, the DSA User Guide, TPT 20.00 sessions and instances, the BTEQ 20.00 changes page, VantageCloud Lake compute profiles, OFS overview and consumption estimates, the Open Table Format guide, plus the dbt-teradata, Airflow provider and Datadog integration pages. Many Teradata pages sit behind a login or are version-specific; values we could not re-confirm against a primary page are marked ⚠️ VERIFY.)

**How to read this guide.** The command file ([../teradata.md](../teradata.md)) shows *how to type things*: connecting with BTEQ, Studio, `teradatasql` and JDBC; `HELP` / `SHOW`; the `DBC` views; the Primary Index types; `SET` vs `MULTISET`; volatile and global temporary tables; `QUALIFY`, `SAMPLE`, `MERGE`; `COLLECT STATISTICS`; the EXPLAIN phrase table; and the load utilities (FastLoad, MultiLoad, TPump, FastExport, TPT). This guide explains *how Teradata works underneath and how to run it fast, stable and cheap*. It links back to the command file instead of repeating its syntax. Every feature carries one label:
`Native` (in the Teradata engine on every edition) · `Native (paid edition / license)` (needs a specific license, package or add-on, for example TASM in the Enterprise workload-management tier, Teradata Intelligent Memory, or the Lake+ package) · `Managed-service only` (exists only in VantageCloud, for example Lake compute groups, OFS, the Vantage Console consumption pages) · `External tool (OSS)` · `External tool (commercial)`.
"Default" always means the documented out-of-the-box value. "Starting point" is a rule of thumb to begin load testing from, never a promise of the best value.

**The live server is the final source of truth.** Defaults move between releases, Teradata support often tunes a system at installation, and VantageCloud hides most node settings. Before you trust a number in this guide, ask your own system:

```sql
-- Engine version and release
SELECT InfoKey, InfoData FROM DBC.DBCInfoV;          -- VERSION, RELEASE, LANGUAGE SUPPORT MODE ...

-- Space limits and usage for the FoodRun database (summed over all AMPs)
SELECT DatabaseName,
       SUM(MaxPerm)/1e9      AS max_perm_gb,
       SUM(CurrentPerm)/1e9  AS used_perm_gb,
       SUM(MaxSpool)/1e9     AS max_spool_gb,
       SUM(PeakSpool)/1e9    AS peak_spool_gb
FROM DBC.DiskSpaceV
WHERE DatabaseName IN ('foodrun', 'foodrun_bi')
GROUP BY 1;

-- Is query logging on, and for whom?
SELECT * FROM DBC.DBQLRulesV;

-- Which profile does each FoodRun user have?
SELECT UserName, ProfileName, DefaultDatabase, DefaultAccount
FROM DBC.UsersV WHERE UserName LIKE 'foodrun%';
```

On self-managed systems (VantageCore), an administrator on a node can also print every DBS Control field with `dbscontrol` → `display` (see B.9).

**Where settings live in Teradata.** There is no single `teradata.conf`. Settings are spread over seven layers. For a given query, the most specific layer wins (query band → session → user → profile → system):

| Layer | Examples | How you change it | Change scope |
|---|---|---|---|
| **DBS Control** record (a global distributed object, GDO) | `DeadLockTimeout`, `MaxLoadTasks`, `MaxParseTreeSegs`, `DBQLFlushRate`, `BlockLevelCompression`, `EnableTempBLC`, `DisableSyncScan` | `dbscontrol` utility on a node: `display`, `modify <group> <field#> = <value>`, `write` | dynamic (many) / restart (some, stated per field) / not configurable (managed) on VantageCloud |
| **Control GDO** (`ctl`) | FSG cache percent, restart behaviour, start-up options | `ctl` utility on a node | restart (most) / not configurable (managed) |
| **Gateway GDO** (`gtwcontrol`) | sessions per gateway, logon timeouts, connection TLS options | `gtwcontrol` utility | dynamic or restart, per option / not configurable (managed) |
| **Workload management rule set** (TASM / TIWM) | workloads, throttles, filters, exceptions, planned environments, health conditions | Viewpoint **Workload Designer** portlet, then *Activate* | dynamic (activation swaps the rule set) |
| **Users and profiles** (DDL in the data dictionary) | `SPOOL`, `TEMPORARY`, `PERM`, default database, account string, password rules, query band | `CREATE/MODIFY PROFILE`, `CREATE/MODIFY USER` | dynamic (new sessions; spool changes apply at next request) |
| **Session** | `SET QUERY_BAND ... FOR SESSION`, `SET SESSION ISOLATION LEVEL`, transaction mode (chosen at logon), `DATABASE foodrun` | SQL, driver connection parameters | session-level |
| **Request / transaction** | `SET QUERY_BAND ... FOR TRANSACTION`, `LOCKING ... FOR ACCESS`, `USING` request modifiers | SQL | per query |

On **VantageCloud Lake**, you also configure **compute groups** and **compute profiles** with SQL (`CREATE COMPUTE GROUP`, `CREATE COMPUTE PROFILE`) or the console. These control how much elastic compute runs and when (`Managed-service only`).

---

## ⚡ Efficiency at a Glance

The question this guide answers: *how do I make Teradata touch the fewest rows on the fewest AMPs, keep every AMP equally busy, and pay for the least idle capacity, without falling over?* In Teradata, almost every efficiency problem comes back to one of four things:

- **The Primary Index.** It decides which AMP owns a row and whether a join needs redistribution.
- **Statistics.** They decide whether the optimizer picks a good plan.
- **Workload management.** It decides who gets CPU and I/O when the system is busy.
- **Space.** Spool is enforced *per AMP*, so a skewed query fails early.

The levers are listed roughly in order of impact.

| Lever | What it saves | Type (Native/Paid/Managed/External) | Where configured | Section |
|---|---|---|---|---|
| Choose a Primary Index that spreads rows evenly **and** matches the most common join and access key (`order_id` on `orders` and `order_items`) | Redistribution, spool, skewed "hot AMP" CPU, often 10× | Native | `CREATE TABLE ... PRIMARY INDEX (...)` | A, F |
| Collect and refresh statistics (`USING THRESHOLD`), plus `COLLECT SUMMARY STATISTICS` after every load | Bad plans: product joins, wrong join order, spool blow-ups | Native | `COLLECT STATISTICS`, Viewpoint Stats Manager | F, K |
| Partition big fact tables by date (PPI / `RANGE_N`) and filter on the partition column | Rows read per query, enables cheap `DELETE ... ALL`-style range drops | Native | `PARTITION BY RANGE_N(...)` | F, H |
| Throttle concurrency and isolate workloads (TASM throttles, filters, exceptions; TIWM basic tiers) | AWT exhaustion, flow control, BI starved by ETL | Native / Native (paid edition / license) (TASM) | Viewpoint Workload Designer | C, H, N |
| Per-user spool limits through profiles (`SPOOL = ...`) | Runaway product joins filling the system | Native | `CREATE PROFILE ... AS SPOOL = ...` | C, I |
| Compression: multi-value (`COMPRESS (...)`), algorithmic (ALC), block-level (BLC) and temperature-based BLC | Perm space (often 30–60 %), I/O per scan | Native / Native (paid edition / license) (temperature BLC needs Intelligent Memory/TVS features ⚠️ VERIFY) | Column DDL, DBS Control `BlockLevelCompression`, `EnableTempBLC` | E, H |
| Column partitioning (columnar) for wide, read-mostly tables such as `app_events` | Bytes read when queries touch few columns | Native | `PARTITION BY COLUMN` on a `NO PRIMARY INDEX` table | F |
| Join indexes and aggregate join indexes for the top repeated BI aggregations | Rows scanned per dashboard query | Native | `CREATE JOIN INDEX` | E, F |
| Load with FastLoad / TPT Load or `teradatasql` FastLoad, not row-at-a-time `INSERT` | Load time, AWTs, transient-journal I/O | Native | TPT script, driver escape `{fn teradata_try_fastload}` | F |
| Query bands on every session (`App`, `Job`, `Team`) | Lets you classify, throttle and charge back by workload | Native | `SET QUERY_BAND` | C, H, J |
| DBQL on with `THRESHOLD` summary for tactical users and full logging for the rest | You cannot tune what you do not measure; summary keeps DBQL small | Native | `BEGIN QUERY LOGGING` | J |
| VantageCloud Lake: compute groups with min/max cluster counts, schedules (`START_TIME`/`END_TIME`) and suspend when idle | Idle compute units | Managed-service only | `CREATE COMPUTE PROFILE`, console | G, H |
| Move cold history to object storage (OFS on Lake, or `WRITE_NOS` / Iceberg via `DATALAKE`) and query it with `READ_NOS` / foreign tables | Block-storage cost for data read once a quarter | Native / Managed-service only (OFS) | `WRITE_NOS`, `CREATE FOREIGN TABLE`, `CREATE DATALAKE` | H |
| Use `LOCKING ROW FOR ACCESS` in BI views | Readers blocked by ETL writes | Native | View DDL | F, N |
| Drop unused secondary and join indexes (each one slows loads and needs stats) | Load time, perm space, maintenance | Native | `DBC.QryLogObjectsV` usage check, `DROP INDEX` | H, N |
| Keep a small pool of sessions per app (sessions are expensive; 120 per PE) | PE session slots, logon storms | External tool (OSS) (HikariCP, SQLAlchemy pool) | Client pool config | D |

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

Teradata is a **shared-nothing massively parallel processing (MPP)** relational database. It was built in the 1980s to run very large analytic queries on many machines at once, and the core idea has not changed: every table is split by a **hash of its Primary Index** across many independent units of parallelism called **AMPs**. Each AMP owns its slice of disk and does its share of every step of every query. A query is as fast as the **slowest** AMP. That single fact explains most Teradata tuning advice.

In FoodRun terms: the operational app (PostgreSQL, say) holds the current state of each order. Teradata holds years of `orders`, `order_items`, `deliveries` and `app_events`, and answers questions such as "on-time delivery rate per city, per courier type, per hour, for the last three years" for hundreds of analysts and dashboards at once.

### A.1 The pieces

| Piece | What it is | FoodRun analogy |
|---|---|---|
| **Node** | One physical or virtual server (CPUs, memory, disk/storage attachment) running the Teradata software | A kitchen building |
| **Vproc** (virtual processor) | A software process group inside a node. Two main kinds: PE and AMP | Staff roles in the kitchen |
| **PE (Parsing Engine)** | Accepts sessions, checks syntax and rights, uses the **optimizer** to build a plan, splits it into **steps**, and dispatches the steps to AMPs. Each PE handles up to **120 sessions** | The front desk that takes orders and writes the ticket |
| **AMP (Access Module Processor)** | Owns a set of virtual disks and the rows that hash to it. Does reading, writing, sorting, joining, aggregating, locking and journaling for its rows | A cook with their own station and fridge |
| **BYNET** | The interconnect between nodes (hardware BYNET on older appliances, software/ethernet-based on newer and cloud systems). Carries step messages, row redistribution and merges | The kitchen pass and runners |
| **Vdisk / pdisk** | Each AMP's logical disk, built from physical disk slices (pdisks) | The cook's fridge |
| **Clique** | A group of nodes sharing access to the same storage, so an AMP can migrate to another node in the clique if its node fails | Two kitchens sharing one cold store |
| **Hot standby node (HSN)** | A spare node that AMPs can move to after a node failure, so performance does not drop | A spare kitchen kept warm |
| **Fallback** | A second copy of each row on a different AMP in the same **cluster** of AMPs (table option `FALLBACK`) | Every recipe card photocopied and kept at a neighbour's station |
| **TVS (Teradata Virtual Storage)** | Maps logical storage to physical devices and can move data by temperature (hot/warm/cold) | Moving rarely used stock to the back room |
| **Data dictionary (DBC)** | System database holding users, objects, rights, statistics, space and logs | The restaurant's master file |

### A.2 Process and thread model

- The engine runs on Linux (SUSE-based on appliances and cloud) as the **PDE** (Parallel Database Extensions) layer plus the database software. PDE starts and supervises the vprocs.
- Each **AMP** has a fixed pool of **AMP Worker Tasks (AWTs)**, the threads that do the work for query steps. The default pool per AMP is commonly **80** (some sites raise it) ⚠️ VERIFY for your system. Each concurrently running step on an AMP holds at least one AWT; load utilities hold several.
- When an AMP has no free AWT for a new message type, it enters **flow control**: the AMP refuses new work messages and the sender retries. Users see this as queries that hang at "dispatching". This is the most common cause of "the whole system is slow but CPU is not 100 %".
- A **PE** runs the session, parser, optimizer, dispatcher and the gateway connection for its sessions. Parsing is CPU work on the PE's node; the data work happens on the AMPs.
- The **gateway** (one per node) owns TCP connections from clients (default port **1025**) and passes them to a PE.

> ⚠️ Danger: Raising the AWT count per AMP is not a free performance boost. More AWTs means more concurrent steps fighting over the same CPU, memory and I/O, and can make flow control worse. Fix concurrency with workload management throttles first (C.15, H.5).

### A.3 Storage: hashing, rows, blocks and cylinders

1. For every row, Teradata applies its **hash function** to the Primary Index column values. The result is a 32-bit **row hash**.
2. Part of the row hash is a **hash bucket** number. The **hash map** says which AMP owns which bucket. So the PI value alone decides the row's AMP.
3. Inside an AMP, rows are stored in **data blocks** sorted by row ID (partition number + row hash + uniqueness value). Blocks live in **cylinders**; the **file system** (managed by the AMP) keeps a **Master Index** (in memory) and **Cylinder Indexes** to find blocks.
4. A **NoPI** table (`NO PRIMARY INDEX`) puts rows on AMPs round-robin or by session; good for staging loads, poor for joins.
5. A **Primary AMP index (PA)** places rows on an AMP by hash but does not sort within the AMP by hash. It is common with column partitioning.
6. **Partitioned Primary Index (PPI)** adds a partition number in front of the row hash, so rows in the same date range sit together and the optimizer can skip whole partitions (**partition elimination**). **MLPPI** is multi-level partitioning.
7. **Column partitioning** stores each column (or column group) in its own containers, compressed automatically, so a query reading 3 of 60 columns reads far less.

Physical design consequences:

| Design choice | Effect |
|---|---|
| PI with few distinct values (for example `city_id` on a 3-billion-row `app_events` table) | A few AMPs own most rows → **skew**: those AMPs do most of the work, run out of spool first and set the query's speed |
| Same PI on two tables joined on that column (`order_id` on `orders` and `order_items`) | **AMP-local join**: no row movement over BYNET |
| Different PI | The optimizer must **redistribute** (re-hash rows to the right AMP in spool) or **duplicate** the smaller table to all AMPs |

### A.4 Write path

1. The client sends `INSERT`, `UPDATE`, `DELETE`, `MERGE` or a load-utility data stream to the gateway, then the PE.
2. The PE parses, checks rights, plans and dispatches steps.
3. Each AMP owning affected rows takes a **lock** (rowhash, rowkey, partition-range or table level, see A.11).
4. The AMP writes the **before image** to the **Transient Journal (TJ)**, so the change can be rolled back. (Load utilities into empty tables and `INSERT ... SELECT` into empty tables skip most TJ work, which is why they are fast.)
5. The row is changed in the data block in the **FSG cache** (the file segment cache in memory) and written to storage. If the table has `FALLBACK`, the AMP also sends the change to the fallback AMP.
6. Secondary indexes, join indexes and hash indexes on the table are updated in the same transaction. Each one is extra work on every write.
7. At commit (`ET;` in Teradata mode, `COMMIT` in ANSI mode, or end of request), locks are released and TJ entries are discarded.

### A.5 Read path and query lifecycle

1. **Logon:** the client connects to the gateway; the gateway assigns the session to a PE. Logon authenticates (TD2, LDAP, Kerberos, JWT and so on, see I.1).
2. **Parse:** the PE's parser checks the **request cache** for an identical, already-planned request. If it finds one, it skips planning (E.4).
3. **Resolve and authorize:** names are resolved using the **data dictionary cache**; access rights are checked.
4. **Optimize:** the cost-based optimizer uses **statistics** (collected, or random-AMP samples when none exist) to choose join order, join methods (merge, hash, nested, product, dynamic hash), redistribution or duplication, and partition elimination. **Incremental Planning and Execution (IPE)** can plan part of a query, run it, and use the real results to plan the rest.
5. **Generate steps:** the plan is turned into **AMP steps** (what `EXPLAIN` prints, see F.3).
6. **Dispatch:** the dispatcher sends each step to all AMPs, a group of AMPs, or one AMP. Before dispatch, **workload management** classifies the request into a workload and may **delay** it (throttle), **reject** it (filter), or change its priority.
7. **Execute:** each AMP runs the step on its rows, using AWTs, the FSG cache and spool. Intermediate results go to **spool** tables. Redistribution sends rows over the BYNET.
8. **Return:** the final spool is sorted/merged and returned to the client through the PE.

A request that names a single PI value (`WHERE order_id = 123`) touches **one AMP**: this is a "single-AMP" or **tactical** query and finishes in milliseconds. A request without a PI filter is an **all-AMP** operation.

### A.6 Memory model

| Area | Lives on | What it holds | How to size |
|---|---|---|---|
| **FSG cache** | Each node, shared by its AMPs | Data blocks, cylinder indexes, spool blocks | Percent of node memory left after the OS and vprocs (`ctl` field "FSG Cache Percent"; default ⚠️ VERIFY) |
| **Request cache** | Each PE | Plans for recently seen requests | Not normally tuned |
| **Dictionary cache** | Each PE | Recently used dictionary rows (tables, columns, rights) | Not normally tuned |
| **AMP working memory** | Each AMP | Sort buffers, hash-join tables, redistribution buffers | Controlled indirectly (DBS Control memory fields, ⚠️ VERIFY names per release) |
| **Teradata Intelligent Memory (TIM)** | Node memory | The hottest data blocks, kept in a very fast memory tier | Licensed feature, ⚠️ VERIFY availability per platform |

**Spool space** is disk, not memory: it is unused perm space that queries borrow for intermediate results. A user's spool limit is divided **evenly across AMPs**, so on a 100-AMP system a 100 GB spool limit is 1 GB per AMP. A skewed step that puts 2 GB on one AMP fails with error **2646 "No more spool space"** even though 99 AMPs are nearly empty.

### A.7 I/O model

- Reads and writes go through the AMP file system and the FSG cache. Full-table scans read large blocks sequentially; single-AMP PI access reads one or a few blocks.
- **Synchronized scan** lets several queries scanning the same large table share one pass over the blocks (DBS Control `DisableSyncScan`; default enabled ⚠️ VERIFY).
- **Block-level compression (BLC)** trades CPU for fewer bytes read and written (E.6).
- **TVS** places hot cylinders on the fastest storage and can migrate them as temperature changes.
- Cloud editions use cloud block storage (for example EBS-class volumes) under the AMPs; VantageCloud Lake also has the **Object File System (OFS)** that stores tables directly in object storage with a local cache.

### A.8 Index structures (summary)

| Structure | Purpose | Cost | Label |
|---|---|---|---|
| **UPI / NUPI** (unique / non-unique primary index) | Distribution and single-AMP access | None extra (it *is* the row location) | Native |
| **NoPI** | Fast staging loads | All-AMP access for everything | Native |
| **Primary AMP index** | Distribution without row-hash ordering, for columnar tables | As NoPI for lookups | Native |
| **PPI / MLPPI** | Partition elimination on ranges, usually dates | Slightly larger rows; PI-only access must probe partitions unless the partition column is also filtered | Native |
| **Column partitioning** | Read only the needed columns | Slower single-row inserts and updates | Native |
| **USI** (unique secondary index) | Two-AMP lookup on a unique non-PI column (`order_number`) | Subtable on every AMP, updated on every write | Native |
| **NUSI** (non-unique secondary index) | All-AMP lookup on a non-unique column, AMP-local subtable | Updated on every write; often ignored by the optimizer without stats | Native |
| **Join index** (single-table, multi-table, aggregate, sparse) | Precomputed join, aggregate or redistribution; the optimizer uses it automatically | Maintained on every write to the base tables; blocks some load utilities | Native |
| **Hash index** | Older, simpler form of single-table join index | Same as join index | Native |

### A.9 Replication and protection

- **Fallback** (table option): a second copy of each row on another AMP in the same AMP cluster. Protects against loss of one AMP's storage; doubles perm space and write I/O.
- **RAID / cloud storage redundancy**: protects against disk failure below the AMP.
- **Cliques and hot standby nodes** (on-prem): protect against node failure; AMPs migrate.
- **Permanent journals** (table option): before/after images kept for roll-forward recovery; rarely used today.
- **Between systems**: there is no built-in streaming replica of the whole database. Use **DSA** backup/restore, **Data Mover** (copy tables between Teradata systems, `Native (paid edition / license)`), **QueryGrid** (federated queries), or dual-load ETL (see G).

### A.10 Distribution (sharding)

Distribution is automatic and fixed by the **Primary Index** (or round-robin for NoPI). There is no user-managed sharding. Adding AMPs (a **reconfiguration**) re-hashes rows to the new hash map; newer releases support reconfiguration with less downtime ⚠️ VERIFY for your platform. On VantageCloud Lake, elastic **compute groups** add compute without moving the primary cluster's data.

### A.11 Consistency and transactions

- **Two transaction modes**, chosen per session at logon:
  - **Teradata mode (BTET)**: each request is its own transaction unless you wrap it in `BT; ... ET;`. A failed statement rolls back the whole transaction. String comparisons are **not** case-specific by default.
  - **ANSI mode**: a transaction stays open until `COMMIT` or `ROLLBACK`. A failed statement rolls back only that statement (unless it is a deadlock). Comparisons are case-specific.
- **Isolation:** the default is **serializable**, implemented with locks. `LOCKING ... FOR ACCESS` (or `SET SESSION CHARACTERISTICS AS TRANSACTION ISOLATION LEVEL READ UNCOMMITTED`) gives a "dirty read" that is never blocked by writers.
- **Lock levels:** database, table/view, partition range, **rowhash** (all rows with one row hash) and **rowkey** (partition + rowhash).
- **Lock severities:** ACCESS < READ < WRITE < EXCLUSIVE. ACCESS is compatible with everything except EXCLUSIVE.
- **Deadlocks:** the system checks every **DeadLockTimeout** seconds (DBS Control; default **240**, range 10–3600, change needs a restart), aborts the youngest transaction and returns error **2631**.
- **Load isolation (LDI):** a table created `WITH ISOLATED LOADING` lets readers see the last committed version while a load runs (`LOCKING ... FOR LOAD COMMITTED`) ⚠️ VERIFY syntax per release.

### A.12 Deployment models

| Model | Who runs it | Storage | Elasticity | Label |
|---|---|---|---|---|
| **VantageCore IntelliFlex** | You (with Teradata support), in your data centre | Local enterprise storage, cliques, HSN | Add nodes (reconfiguration) | Native |
| **VantageCore VMware** | You, on vSphere | VMware datastores | Add VMs (reconfiguration) | Native |
| **VantageCloud Enterprise** | Teradata (managed), on AWS / Azure / Google Cloud | Cloud block storage (+ NOS reads from object storage) | Scale up/down/out by request; consumption pricing ⚠️ VERIFY options per cloud | Managed-service only |
| **VantageCloud Lake** | Teradata (managed), cloud-native | Primary cluster on **BFS** (block file system) + **OFS** tables on object storage | **Compute groups** with autoscaling, schedules and suspend | Managed-service only |
| **ClearScape Analytics Experience** | Teradata, free hosted environment | Small, temporary | None | Managed-service only (learning only) |

### A.13 Architecture diagram

```mermaid
flowchart LR
    subgraph Clients["FoodRun clients"]
        BI["BI dashboards<br/>(JDBC pool)"]
        ETL["Nightly ETL<br/>(TPT / dbt)"]
        DS["Data science<br/>(teradataml)"]
    end

    subgraph Node1["Node 1"]
        GW1["Gateway<br/>port 1025 / 443"]
        PE1["PE: parser,<br/>optimizer,<br/>dispatcher"]
        TASM["Workload mgmt<br/>(TASM / TIWM)"]
        A1["AMP 1<br/>AWTs + spool"]
        A2["AMP 2"]
        FSG1["FSG cache"]
    end

    subgraph Node2["Node 2"]
        A3["AMP 3"]
        A4["AMP 4"]
        FSG2["FSG cache"]
    end

    BY(("BYNET<br/>interconnect"))
    D1[("vdisks<br/>AMP 1-2")]
    D2[("vdisks<br/>AMP 3-4")]
    OBJ[("Object storage<br/>NOS / OFS / Iceberg")]
    DBC[("DBC dictionary<br/>DBQL, stats, space")]

    BI --> GW1
    ETL --> GW1
    DS --> GW1
    GW1 --> PE1
    PE1 --> TASM
    TASM -->|"steps"| BY
    BY --> A1 & A2 & A3 & A4
    A1 & A2 --- FSG1 --- D1
    A3 & A4 --- FSG2 --- D2
    A1 -. "READ_NOS / WRITE_NOS" .-> OBJ
    PE1 -. "dictionary cache" .-> DBC
```

Reading the diagram: the PE turns SQL into steps. Workload management decides *when* each request may start. The BYNET carries steps to every AMP and moves rows between AMPs when a join needs it. Each AMP works only on its own rows and its own spool.

**Official docs:** [Database Introduction: Vantage hardware and software architecture](https://docs.teradata.com/r/Enterprise_IntelliFlex_VMware/Database-Introduction/Vantage-Hardware-and-Software-Architecture/Virtual-Processors/Parsing-Engine) · [Database Engine 20 release](https://docs.teradata.com/r/Teradata-VantageCloud-Enterprise/Database-Engine-20) · [VantageCloud Lake architecture](https://docs.teradata.com/r/Lake-Getting-Started-with-VantageCloud-Lake/VantageCloud-Lake-Structure-Capabilities-and-Compatibility/VantageCloud-Lake-Architecture) · [DeadLockTimeout](https://docs.teradata.com/r/Enterprise_IntelliFlex_VMware/Database-Utilities/DBS-Control-dbscontrol/DBS-Control-Fields/DeadLockTimeout)

---


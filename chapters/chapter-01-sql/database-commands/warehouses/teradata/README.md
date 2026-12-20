# Teradata — Architecture, Configuration & Efficiency Guide

> Commands reference: [../teradata.md](../teradata.md)
> Versions covered: **Teradata Database Engine 20 (20.00)**, the current release line on VantageCloud Enterprise, VantageCloud Lake and VantageCore (released mid-2025; ⚠️ VERIFY the latest maintenance build in the Database Engine 20 release notes on docs.teradata.com), with notes for sites still on **17.20** (where older docs call the engine "Advanced SQL Engine"). Tools: **Teradata Tools and Utilities (TTU) 20.00** (BTEQ, TPT, ODBC, Studio). Behaviour that changed between versions is called out inline.
> Editions / services: **VantageCloud Enterprise** (Teradata-managed, on AWS, Azure or Google Cloud) · **VantageCloud Lake** (cloud-native: primary cluster + elastic **compute groups**, Block File System + **Object File System** on object storage; sold as Standard, Lake and Lake+ packages) · **VantageCore** (self-managed: **IntelliFlex** appliance and **VMware** virtual edition) · **ClearScape Analytics Experience** (free hosted sandbox for learning). Licensing and price lists are links only: see [teradata.com/cloud/pricing](https://www.teradata.com/cloud/pricing).
> Last verified: 2026-12-19 (checked against docs.teradata.com: Database Engine 20 release pages, DBS Control field pages (MaxLoadTasks, MaxLoadAWT, DeadLockTimeOut, DBQLFlushRate, PermDBAllocUnit, DateForm, DisableSyncScan, PPICacheThrP, MiniCylPackLowCylProd, MaxParseTreeSegs, EnableTempBLC and the TempBLC* fields), Teradata System Limits (session limits), gtwcontrol, the Workload Management User Guide 20.00 (TASM vs TIWM comparison), DBQL limit options and recommended scenarios, the DSA User Guide, TPT 20.00 sessions and instances, the BTEQ 20.00 changes page, VantageCloud Lake compute profiles, OFS overview and consumption estimates, the Open Table Format guide, plus the dbt-teradata, Airflow provider and Datadog integration pages; PyPI pages for teradatasql, teradataml, teradatasqlalchemy and dbt-teradata; the Teradata/python-driver README on GitHub; Maven Central `com.teradata.jdbc:terajdbc`; the Teradata SQL extension page on the VS Code Marketplace. Many Teradata pages sit behind a login or are version-specific; values we could not re-confirm against a primary page are marked ⚠️ VERIFY.)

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
- Each **AMP** has a fixed pool of **AMP Worker Tasks (AWTs)**, the threads that do the work for query steps. The default pool per AMP is **80** (some sites raise it). Each concurrently running step on an AMP holds at least one AWT; load utilities hold several.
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
- **Synchronized scan** lets several queries scanning the same large table share one pass over the blocks (DBS Control `DisableSyncScan`; default `FALSE`, so it is on; a change takes effect after the next restart).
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


## B. Installation & Environment Configuration

Teradata is not something you `apt install` on a laptop. You get it in one of four ways, and the way you get it decides which settings you can touch.

### B.1 Pick an environment

| Option | What you get | Cost | Who controls the settings | Good for |
|---|---|---|---|---|
| **ClearScape Analytics Experience** | A small hosted Vantage system in the browser, with Jupyter notebooks | Free (time-limited environments ⚠️ VERIFY current limits) | Teradata | Learning SQL, Primary Index, stats, NOS, the FoodRun examples |
| **Vantage Express** | A virtual machine image (VMware, VirtualBox, UTM) with a 1-node, few-AMP system | Free download (registration needed) | You (you are DBC) | Learning admin: `dbscontrol`, users, profiles, DBQL |
| **VantageCloud Enterprise** | Managed Vantage on AWS, Azure or Google Cloud | Paid (consumption or subscription) | Shared: Teradata runs the platform, you run users, workloads, stats | Production |
| **VantageCloud Lake** | Cloud-native Vantage: a primary cluster plus elastic **compute groups**, block (BFS) and object (OFS) storage | Paid (consumption, compute units) | Shared, more managed than Enterprise | Production with bursty or many-team workloads |
| **VantageCore** (on-premises / IntelliFlex / VMware) | Your own hardware or private cloud | Paid license | You | Regulated or very large estates |

For this course, start with **ClearScape Analytics Experience**. Move to **Vantage Express** only when you want to practise DBA tasks that need node access.

### B.2 Version matrix

| Component | Version used in this guide | Notes |
|---|---|---|
| Teradata Database engine (Vantage) | 20.00 | 17.20 is still common on older systems; most SQL in this guide also works there ⚠️ VERIFY per feature |
| Teradata Tools and Utilities (TTU) | 20.00 | BTEQ, TPT, FastLoad, MultiLoad, FastExport, TPump, ODBC, CLIv2 |
| `teradatasql` (Python driver) | Current PyPI release | Pure driver, no TTU needed |
| Teradata JDBC driver | 20.00.x | `terajdbc.jar` (17.20 and older: `terajdbc4.jar`) |
| `teradataml` | Current PyPI release | DataFrame API that pushes work into Vantage |
| Viewpoint | Matching the engine release | Web console for monitoring, TASM, stats |

### B.3 Ports and network

| Port | Used by | Notes |
|---|---|---|
| 1025 | Database gateway (all drivers, BTEQ, TPT) | The classic Teradata port |
| 443 | TLS connections to the gateway on newer releases and on VantageCloud | Driver setting `sslmode` / `encryptdata` decides the protocol. teradatasql defaults: `dbs_port` 1025, `https_port` 443; ask your DBA which one your site opens |
| 443 | Viewpoint, ClearScape notebooks, Lake console | HTTPS |

Open only these from the networks that need them. On VantageCloud use private links (AWS PrivateLink, Azure Private Link, Google Private Service Connect) instead of public IPs where possible.

### B.4 Start with ClearScape Analytics Experience

1. Sign up at the ClearScape Analytics Experience site and create an environment.
2. Note the **host**, the user (often `demo_user`) and the password you set.
3. Open the built-in Jupyter, or connect from your laptop with Python:

```bash
python -m pip install --upgrade teradatasql teradataml
```

```python
import teradatasql

with teradatasql.connect(host="<host>", user="<user>", password="<password>") as con:
    with con.cursor() as cur:
        cur.execute("SELECT InfoKey, InfoData FROM DBC.DBCInfoV")
        for row in cur.fetchall():
            print(row)   # VERSION, RELEASE, LANGUAGE SUPPORT MODE ...
```

### B.5 Vantage Express on a laptop

Vantage Express needs a 64-bit host with virtualisation turned on. Plan for **at least 4 CPU cores, 8 GB RAM for the VM and 60–100 GB of free disk** ⚠️ VERIFY against the current download page.

```bash
# After importing the image into VirtualBox (example names):
VBoxManage list vms
VBoxManage startvm "<vantage-express-vm-name>" --type headless

# Inside the VM (as root), check the database state:
pdestate -a          # "PDE state is RUN/STARTED" means the database is up
```

Default logon on Express images is `dbc` / `dbc`. **Change it the first time you log on.**

```sql
MODIFY USER dbc AS PASSWORD = "<new-strong-password>";
```

> ⚠️ Danger: Do not expose a Vantage Express VM with the default `dbc` password on any shared network. `dbc` owns every object in the system.

### B.6 Install client tools (TTU)

TTU comes from the Teradata Downloads site as a bundle per operating system.

| OS | Package format | Typical command |
|---|---|---|
| Windows | `.exe` / `.msi` installer | Run the TTU setup and pick BTEQ, TPT, ODBC |
| Linux (RHEL, SUSE, Ubuntu) | `.rpm` / `.deb` in a tarball | `sudo ./setup.bat` style script or `rpm -ivh` per package ⚠️ VERIFY |
| macOS | `.pkg` | Double-click installer (BTEQ, TPT, ODBC) |

Check the install:

```bash
bteq <<'BTEQ'
.LOGON <host>/<user>,<password>
SELECT SESSION, USER, DATABASE;
.LOGOFF
.QUIT
BTEQ
```

If you only need Python, skip TTU and use `teradatasql`. It talks to the database directly.

### B.7 Create the FoodRun space and users

In Teradata, a **database** and a **user** are both space owners. Space flows down a hierarchy from `DBC`. Build FoodRun like this:

```sql
-- Run as DBC or an admin user with enough space
CREATE DATABASE foodrun FROM dbc AS
    PERM = 200e9,            -- 200 GB, divided evenly across all AMPs
    SPOOL = 500e9,
    TEMPORARY = 50e9;

CREATE DATABASE foodrun_stage FROM foodrun AS PERM = 50e9;   -- landing tables
CREATE DATABASE foodrun_views FROM foodrun AS PERM = 0;      -- views only, no data

CREATE USER foodrun_etl FROM foodrun AS
    PERM = 0,
    SPOOL = 200e9,
    PASSWORD = "<etl-password>",
    DEFAULT DATABASE = foodrun_stage;

CREATE USER foodrun_bi FROM foodrun AS
    PERM = 0,
    SPOOL = 50e9,
    PASSWORD = "<bi-password>",
    DEFAULT DATABASE = foodrun_views;
```

Two beginner points:

- `PERM` and `SPOOL` are **divided by the number of AMPs**. A 50 GB spool on a 100-AMP system means 0.5 GB per AMP. A skewed query runs out on one AMP while the others are nearly empty.
- Put data in `foodrun`, landing tables in `foodrun_stage`, and give BI users **views** in `foodrun_views`. Grant on views, not tables (section I).

### B.8 The first FoodRun table

```sql
CREATE MULTISET TABLE foodrun.orders, FALLBACK
(
    order_id       BIGINT       NOT NULL,
    customer_id    BIGINT       NOT NULL,
    restaurant_id  INTEGER      NOT NULL,
    order_ts       TIMESTAMP(0) NOT NULL,
    order_date     DATE         NOT NULL,
    status         VARCHAR(20)  CHARACTER SET LATIN NOT CASESPECIFIC
                   COMPRESS ('DELIVERED', 'CANCELLED', 'PLACED'),
    total_amount   DECIMAL(10,2) NOT NULL
)
PRIMARY INDEX (order_id)
PARTITION BY RANGE_N (order_date BETWEEN DATE '2022-01-01' AND DATE '2030-12-31'
                      EACH INTERVAL '1' MONTH, NO RANGE, UNKNOWN);
```

What each choice does:

- `MULTISET` allows duplicate rows, so the database skips the duplicate-row check on insert. `SET` tables pay for that check.
- `FALLBACK` keeps a second copy of each row on another AMP in the same cluster (G.2).
- `PRIMARY INDEX (order_id)` spreads rows evenly, because order ids are unique, and lets `order_items` join on the same AMP if it also uses `order_id` as its Primary Index.
- `COMPRESS (...)` stores the three most common status values in the table header, not in every row (H.2).
- `PARTITION BY RANGE_N` puts one month in each partition, so a date filter reads only those months (F.5).

### B.9 Read the system settings (`dbscontrol` → `display`)

On a self-managed system (VantageCore, Vantage Express), DBS Control settings are read and changed from a node:

```bash
# As root (or the Teradata admin OS user) on a node
dbscontrol
```

```text
display general          -- show the General group
display performance      -- Performance group (for example MaxLoadTasks, MaxLoadAWT)
display compression      -- BLC settings
modify general <field-number> = <value>
write                    -- save the change
quit
```

- Some fields apply at once. Others need a database restart. Each field's page in the DBS Control reference says when a change takes effect.
- On **VantageCloud** you normally cannot run `dbscontrol`. Ask Teradata support, or use the console settings they expose.
- Before changing anything, save the output: `dbscontrol` → `display` and copy the result into your change ticket.

Other node utilities you will see in admin docs: `ctl` (Control GDO), `gtwcontrol` (gateway), `cnsterm` (database console windows), `ferret` (space and cylinder tools) and `pdestate` (system state).

**Official docs:** [ClearScape Analytics Experience](https://www.teradata.com/getting-started/demos/clearscape-analytics) · [Vantage Express](https://downloads.teradata.com/download/database/teradata-express) · [teradatasql on PyPI](https://pypi.org/project/teradatasql/) · [Utilities: DBS Control](https://docs.teradata.com/search/all?query=DBS+Control+utility)

---

## C. Configuration Reference

Teradata has far fewer "knobs in a file" than PostgreSQL or MySQL. Most tuning comes from **table design, statistics and workload rules**, not from system parameters. The parameters below are the ones a data engineer is most likely to meet. Defaults change between releases and platforms. Read your system's real value first (B.9, or the DBC views in J) Defaults without a mark were checked against the 20.00 DBS Control field pages. Those pages give defaults for the Active EDW platform, and other platforms may differ, so trust your own system's value over this table.

How to read the "Change scope" column:

- **Online:** takes effect for new requests without a restart.
- **Restart:** needs a database restart (`tpareset`).
- **Logon:** takes effect at the next logon of the user.
- **Session / Request:** set by the client for itself.

### C.1 DBS Control: General group

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `DeadLockTimeOut` | How often global deadlock detection runs | seconds | 240 (range 10–3600) | Keep default; 30–45 if dictionary deadlocks occur, as low as 10 for tactical workloads | Restart (takes effect after the next restart) | How long a deadlocked request waits before one victim is aborted | Many short ETL transactions that deadlock (N.16) | Lower values cost a little CPU for more frequent checks |
| `SessionMode` | System default transaction mode for new sessions | TERA / ANSI | TERA | TERA unless your tools expect ANSI | Logon | Commit behaviour, case sensitivity of comparisons, error on truncation | Standardising on ANSI SQL across tools | Mixing modes across apps causes subtle bugs (D.5) |
| `DateForm` | Default date format (`IntegerDate` or `ANSIDate`) | enum | IntegerDate | ANSIDate | Logon | How dates print and parse in BTEQ and drivers | New systems, to avoid `YY/MM/DD` surprises | Old scripts that rely on integer dates can break |
| `MaxParseTreeSegs` | Memory the parser may use to build a plan | segments | Release-specific ⚠️ VERIFY | Default | Online ⚠️ VERIFY | Very large SQL (generated BI queries, long `IN` lists) | Error 3710 / 3711 "insufficient memory to parse" ⚠️ VERIFY codes | Higher values let one request use more PE memory |
| `RollbackPriority` | Whether rollbacks run at the priority of the aborted request | TRUE / FALSE | FALSE (FALSE = rollbacks run at system priority; TRUE = in the aborted request's workload). ⚠️ VERIFY the default on the DBS Control RollbackPriority page | Default | Online ⚠️ VERIFY | Speed of rollbacks after an aborted big `UPDATE` / `DELETE` | Long rollbacks blocking the system | TRUE makes rollbacks slower but less disruptive |
| `ExternalAuthentication` | Allow LDAP / Kerberos / SSO logons | ON / OFF / ONLY | ON ⚠️ VERIFY | ON (or ONLY when every user is directory-managed) | Restart ⚠️ VERIFY | Who can log on and how | Moving to directory accounts | ONLY blocks local `TD2` users, including break-glass accounts |

### C.2 DBS Control: Performance group

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `MaxLoadTasks` | Maximum concurrent FastLoad, MultiLoad and FastExport jobs | jobs | 5 (range 0–15, or 0–30 when `MaxLoadAWT` > 0; ignored when TASM utility throttles are on) | Use TASM utility throttles instead where available | Online | Load concurrency | Loads queue in the "Delay" state | Too many load jobs exhaust AWTs (N.15) |
| `MaxLoadAWT` | AWTs per AMP that load utilities may use together | AWTs | 0 (meaning "use MaxLoadTasks"); maximum is 60 % of AWTs per AMP (48 of 80) | 50 % or less of AWTs per AMP | Online | Load concurrency vs query work | Many small TPT jobs | Too high starves queries of AWTs |
| `DisableSyncScan` | Turn off synchronised full-table scans | TRUE / FALSE | FALSE | FALSE | Restart (takes effect after the next restart) | Several queries scanning the same table share reads | Almost never | TRUE makes concurrent scans read the same blocks separately |
| `DBQLFlushRate` | How often DBQL caches are written to DBQL tables | seconds | 600 (range 1–3600; `dbscontrol` warns below 600) | 600 (lower to 300 if dashboards need fresher DBQL, or run `FLUSH QUERY LOGGING` when needed) | Online | Freshness of `DBC.QryLogV` vs write overhead | Near real-time query dashboards | Lower values mean more small writes to DBC |
| `PPICacheThrP` | Memory used to process many partitions at once | tenths of a percent (range 0–500, so 0–50 %) | 10 (= 1.0 %; Teradata says the default is enough for most sites) | Default | Online | Joins and scans over row-partitioned tables | Very many partitions per query | More memory per query, less cache for others |

### C.3 DBS Control: File System group

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `FreeSpacePercent` | Space left empty in each cylinder at load time | percent | 0 ⚠️ VERIFY | 0 for append-only tables; 5–15 for tables with many updates and inserts in the middle | Online (new loads) | Cylinder splits and migrations during later inserts | Heavy `UPDATE` / random `INSERT` workloads | More perm space used up front |
| `MiniCylPackLowCylProd` | Free cylinders per AMP below which a mini cylinder pack starts | cylinders | 10 (per the 17.x field page) | Default | Online | Background packing work | Frequent mini-cylpacks in the event log | Higher values pack earlier and use more background I/O |
| `PermDBAllocUnit` | Allocation unit for permanent data blocks | sectors | 1 (Teradata recommends leaving the default) | Default | Online (new blocks) | Block growth | Rarely | Bigger units can waste space on small tables |
| `PermDBSize` | Maximum size of a permanent data block | sectors | 254 (127 KB) on older releases; larger (up to 1 MB) on newer ⚠️ VERIFY | Default (larger blocks suit scans) | Online (new blocks) | Rows per I/O | Mostly scan workloads vs mostly single-row lookups | Large blocks make single-row access read more |

### C.4 DBS Control: Compression group

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `BlockLevelCompression` | Allow block-level compression at all | ON / OFF | OFF on many systems ⚠️ VERIFY | ON, then enable per table with `BLOCKCOMPRESSION` | Online | Perm space, I/O | Space pressure on large, read-mostly tables | CPU to compress and decompress (H.3) |
| `CompressPermPrimaryDBs`, `CompressSpoolDBs` and similar | Which kinds of data BLC applies to by default | enum | Release-specific ⚠️ VERIFY | Table-level control (`BLOCKCOMPRESSION = AUTOTEMP`/`MANUAL`) | Online | Which tables get compressed | When moving to temperature-based BLC | System-wide settings surprise teams that expect table-level control |
| `EnableTempBLC` | Temperature-based BLC (compress cold data only) | TRUE / FALSE | FALSE ⚠️ VERIFY | TRUE where licensed | Online ⚠️ VERIFY | CPU spent only on cold blocks | Large history tables with a hot recent tail | Needs Teradata Virtual Storage temperature tracking; Native (paid edition / license) ⚠️ VERIFY |

### C.5 Gateway (`gtwcontrol`)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Sessions per PE | Maximum concurrent sessions each PE accepts | sessions | 120 | 120 (fixed; add PEs for more) | — | Total session capacity = 120 × number of PEs | Session limit errors at peak | More PEs cost node resources |
| Logon timeout / connection timeout | How long the gateway waits for a logon to finish | seconds | ⚠️ VERIFY | Default | Online ⚠️ VERIFY | Slow LDAP servers cause logon failures | LDAP/Kerberos latency | Long timeouts hold gateway resources |
| Authentication defaults (`-a` options) | Default logon mechanism and whether TD2 is allowed | enum | TD2 ⚠️ VERIFY | LDAP for people, TD2 only for service users if policy allows | Online ⚠️ VERIFY | Security posture | Directory integration | Locking out tools that cannot send the chosen mechanism |

### C.6 Users and databases

```sql
CREATE USER foodrun_api FROM foodrun AS
    PERM = 0,
    SPOOL = 20e9,
    TEMPORARY = 5e9,
    PASSWORD = "<api-password>",
    DEFAULT DATABASE = foodrun_views,
    PROFILE = p_tactical,
    ACCOUNT = '$H-foodrun_api';    -- account string, used for priority and charge-back

MODIFY USER foodrun_api AS SPOOL = 30e9;
```

| Setting | Purpose | Unit | Default | Starting point | Change scope |
|---|---|---|---|---|---|
| `PERM` | Maximum permanent space owned | bytes (split per AMP) | 0 | Only on databases that hold tables | Online |
| `SPOOL` | Maximum intermediate result space | bytes (split per AMP) | Parent's spool | Sized from DBQL `SpoolUsage` peaks × 1.5 | Next request |
| `TEMPORARY` | Space for global temporary table instances | bytes (split per AMP) | Parent's temp | Only for users that use GTTs | Next request |
| `DEFAULT DATABASE` | Unqualified object names resolve here | name | User's own space | The views database | Logon |
| `PROFILE` | Settings shared by many users (C.7) | name | none | One profile per workload type | Logon |
| `ACCOUNT` | Account string (priority prefix and charge-back) | text | user name | `'$M-<team>'` style ⚠️ VERIFY prefix meaning on TASM systems | Logon |

### C.7 Profiles

A profile is a named set of settings. Users that share a profile all get its values, which overrides the user-level value for the same setting.

```sql
CREATE PROFILE p_bi AS
    DEFAULT DATABASE = foodrun_views,
    SPOOL = 50e9,
    TEMPORARY = 5e9,
    PASSWORD = (EXPIRE = 90, MINCHAR = 12, MAXLOGONATTEMPTS = 5,
                LOCKEDUSEREXPIRE = 30, REUSE = 10, DIGITS = 'R', SPECCHAR = 'R'),
    QUERY_BAND = 'Team=bi;' DEFAULT;          -- ⚠️ VERIFY QUERY_BAND clause on your release

CREATE PROFILE p_etl AS
    DEFAULT DATABASE = foodrun_stage,
    SPOOL = 200e9;

CREATE PROFILE p_tactical AS
    SPOOL = 10e9;

MODIFY USER foodrun_bi  AS PROFILE = p_bi;
MODIFY USER foodrun_etl AS PROFILE = p_etl;
```

Use profiles for every human and service user. Changing one profile then fixes hundreds of users at once.

> ⚠️ Danger: `SPOOL = NULL` in a profile means "use the user's own value", not "unlimited". Setting a very large spool to stop errors only hides a bad plan or skew (N.14).

### C.8 Session settings

```sql
SET SESSION DATABASE foodrun_views;
SET SESSION DATEFORM = ANSIDATE;
SET TIME ZONE INTERVAL '05:30' HOUR TO MINUTE;   -- or a named zone ⚠️ VERIFY time zone names
SET SESSION CHARACTERISTICS AS TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;  -- dirty reads, BI only
SET QUERY_BAND = 'App=foodrun_bi;Job=daily_sales;Team=bi;' FOR SESSION;
```

| Setting | Purpose | Default | Starting point | Trade-offs |
|---|---|---|---|---|
| `TRANSACTION ISOLATION LEVEL` | `SERIALIZABLE` (default) or `READ UNCOMMITTED` (same as `LOCKING ... FOR ACCESS`) | SERIALIZABLE | Leave default; use `LOCKING ROW FOR ACCESS` in BI views instead | Dirty reads can see rows that are later rolled back |
| `QUERY_BAND` | Name/value pairs that TASM, DBQL and charge-back read | none | Always set `App`, `Job`, `Team` | None worth mentioning |
| `DATEFORM` | Date format for this session | System `DateForm` | `ANSIDATE` | Old scripts may expect integer dates |

### C.9 Request-level settings

| Setting | Example | Purpose |
|---|---|---|
| Locking modifier | `LOCKING TABLE foodrun.orders FOR ACCESS SELECT ...` | Read without waiting for writers |
| Request query band | `SET QUERY_BAND = 'Report=top_restaurants;' FOR TRANSACTION;` | Tag one transaction |
| `EXPLAIN` | `EXPLAIN SELECT ...` | Show the plan without running it (F.3) |
| `DIAGNOSTIC HELPSTATS ON FOR SESSION` | Before `EXPLAIN` | Adds "suggested statistics" to EXPLAIN output (F.4) |

### C.10 Character sets and collation

| Setting | Purpose | Starting point |
|---|---|---|
| Column `CHARACTER SET LATIN` vs `UNICODE` | Storage per character (1 vs 2 bytes in the database ⚠️ VERIFY UTF-16 storage) | `LATIN` for codes and statuses, `UNICODE` for names, addresses and free text |
| Session character set (`UTF8`, `ASCII`) | How the client sends and receives text | `UTF8` for every modern client |
| `CASESPECIFIC` / `NOT CASESPECIFIC` | Whether `'abc' = 'ABC'` | `NOT CASESPECIFIC` in TERA mode is the default; be explicit in DDL |

### C.11 Space settings at a glance

| Space | Holds | Enforced | Released |
|---|---|---|---|
| Perm | Tables, join indexes, stored procedures | Per AMP: owner's PERM ÷ AMPs | When rows are deleted |
| Spool | Intermediate and final result sets | Per AMP: user's SPOOL ÷ AMPs | At the end of the request (volatile tables: end of session) |
| Temporary | Global temporary table instances | Per AMP | At end of session |

### C.12 Lake: compute groups and profiles

On VantageCloud Lake, analytic work can run on **compute groups** separate from the primary cluster. A compute **profile** inside a group says how many compute clusters of what size run and when.

```sql
-- ⚠️ VERIFY exact syntax and instance names on your Lake release
CREATE COMPUTE GROUP cg_foodrun_bi;

CREATE COMPUTE PROFILE cp_bi_daytime IN cg_foodrun_bi,
    INSTANCE = TD_COMPUTE_SMALL,
    INSTANCE TYPE = STANDARD
USING
    MIN_COMPUTE_COUNT (1)
    MAX_COMPUTE_COUNT (3)
    SCALING_POLICY ('STANDARD')
    START_TIME ('0 8 * * MON-FRI')
    END_TIME ('0 20 * * MON-FRI')
    COOLDOWN_PERIOD (60);

MODIFY USER foodrun_bi AS COMPUTE GROUP = cg_foodrun_bi;
```

| Setting | Purpose | Unit | Starting point | Trade-offs |
|---|---|---|---|---|
| `INSTANCE` | Size of each compute cluster | T-shirt size | Smallest that meets the SLA | Bigger instances cost more per hour |
| `MIN_COMPUTE_COUNT` / `MAX_COMPUTE_COUNT` | Elastic range of clusters | clusters | 1 / 2–3 | High max hides bad queries behind spend |
| `START_TIME` / `END_TIME` | Cron schedule when the profile is active | cron | Working hours for BI | Off-hours queries fall back to the primary cluster or wait ⚠️ VERIFY |
| `COOLDOWN_PERIOD` | Wait before scaling in | minutes | 30–60 | Too short means scale-in/out flapping |

### C.13 Driver settings (client side)

These live in the connection string. Section D covers pooling.

| Setting (`teradatasql` name) | Purpose | Default | Starting point |
|---|---|---|---|
| `logmech` | Logon mechanism (`TD2`, `LDAP`, `KRB5`, `JWT`, `BROWSER`, ...) | `TD2` | `LDAP` or `BROWSER` for people, `TD2`/`JWT` for services |
| `encryptdata` | Encrypt data on the wire (legacy encryption) | `false` | `true` if you cannot use TLS |
| `sslmode` | TLS mode (`DISABLE`, `ALLOW`, `PREFER`, `REQUIRE`, `VERIFY-CA`, `VERIFY-FULL`) | `PREFER` | `VERIFY-FULL` in production |
| `tmode` | Transaction mode for this connection (`DEFAULT`, `ANSI`, `TERA`) | `DEFAULT` | Set explicitly; do not rely on the system default |
| `dbs_port` | Gateway port | `1025` | Default unless your site differs |
| `connect_timeout` / `request_timeout` | Time before giving up: `connect_timeout` in **milliseconds**, `request_timeout` in seconds | `10000` (10 s) / `0` (no limit) | `30000` / per workload |

### C.14 Where *not* to tune

Beginners often look for a "work_mem" or "shared_buffers" equivalent. In Teradata, **FSG cache size, AWTs per AMP and memory split are set by Teradata at install time** and usually left alone. If queries are slow, the order to look is: plan (EXPLAIN), statistics, Primary Index and skew, partitioning, workload rules, and only then system parameters.

### C.15 Workload management (TASM and TIWM)

Workload management decides **who runs, how many run at once, and who gets CPU first**.

- **TIWM (Teradata Integrated Workload Management)** is the basic version included with the database. It has fixed tiers and simpler rules.
- **TASM (Teradata Active System Management)** is the full version: Native (paid edition / license) on VantageCore, and included with VantageCloud Enterprise ⚠️ VERIFY per contract.

Both are configured in **Viewpoint → Workload Designer** as a **rule set**.

| Rule type | What it does | FoodRun example |
|---|---|---|
| **Filter** | Rejects a request before it runs | Reject unconstrained product joins from `foodrun_bi` |
| **System throttle** | Limits concurrent queries for a class | At most 5 concurrent queries with `Team=adhoc` |
| **Utility throttle** | Limits concurrent load jobs | At most 3 TPT Load jobs at once |
| **Workload** | Groups requests by user, account, query band, estimated time | `WD-Tactical` (API lookups), `WD-BI`, `WD-ETL`, `WD-Adhoc` |
| **Exception** | Acts on a running request that breaks a rule | Move a BI query to a lower tier if it uses more than 300 CPU seconds |
| **State / planned environments** | Different rules by time of day or system health | Daytime: BI first. Night: ETL first |

Starting rule set for FoodRun:

1. **WD-Tactical** (top tier): `foodrun_api` user, expected under 1 second, all-AMP steps rejected or demoted.
2. **WD-BI**: query band `Team=bi`, throttle of 10–15 concurrent queries.
3. **WD-ETL**: query band `Team=etl` or utility jobs, utility throttle of 3.
4. **WD-Adhoc** (lowest): everyone else, throttle of 5, exception at 600 CPU seconds.

> ⚠️ Danger: A throttle that is too low makes queries wait in the **delay queue** while the system looks idle. Check the Workload Monitor delay queue after every rule change.

**Official docs:** [DBS Control fields (Utilities)](https://docs.teradata.com/search/all?query=DBS+Control+fields) · [SQL Data Definition Language: CREATE PROFILE](https://docs.teradata.com/search/all?query=CREATE+PROFILE) · [Workload Management (TASM) User Guide](https://docs.teradata.com/search/all?query=Workload+Designer+TASM) · [VantageCloud Lake: compute groups](https://docs.teradata.com/search/all?query=CREATE+COMPUTE+PROFILE)

---

## D. Connection Management & Pooling

### D.1 How a session reaches the database

```text
client driver ──TCP 1025──▶ Gateway (one per node) ──▶ PE (parse, optimise, dispatch)
                                                        │
                                                        ▼ BYNET
                                                     AMPs (do the work)
```

- A **session** is a logged-on connection. Each one is bound to one PE.
- Each PE accepts **120 sessions**. A system with 10 PEs therefore accepts about 1,200 sessions.
- A session holds a small amount of PE memory even when idle. Sessions are cheap compared with PostgreSQL processes, but they are capped, so idle BI tools can still fill a system.

### D.2 Counting sessions

```sql
-- Sessions per user right now
SELECT UserName, COUNT(*) AS sessions
FROM DBC.SessionInfoV
GROUP BY 1
ORDER BY 2 DESC;

-- Sessions per PE (LogonSource tells you which client host)
SELECT LogonSource, COUNT(*) AS sessions
FROM DBC.SessionInfoV
GROUP BY 1
ORDER BY 2 DESC;
```

### D.3 Pooling with Python (`teradatasql` + SQLAlchemy)

`teradatasql` has no built-in pool. Use SQLAlchemy's pool through `teradatasqlalchemy`.

```python
# pip install teradatasqlalchemy
from sqlalchemy import create_engine, text

engine = create_engine(
    "teradatasql://foodrun_api:<password>@<host>/"
    "?logmech=TD2&tmode=ANSI&sslmode=VERIFY-FULL",
    pool_size=5,          # sessions kept open
    max_overflow=5,       # extra sessions at peak
    pool_pre_ping=True,   # test the session before handing it out
    pool_recycle=3600,    # replace sessions older than 1 hour
)

with engine.connect() as conn:
    rows = conn.execute(
        text("SELECT order_id, status FROM foodrun_views.orders_v WHERE order_id = :id"),
        {"id": 1001},
    ).fetchall()
```

### D.4 Pooling with Java (Teradata JDBC + HikariCP)

```java
HikariConfig cfg = new HikariConfig();
cfg.setJdbcUrl("jdbc:teradata://<host>/DATABASE=foodrun_views,TMODE=ANSI,"
             + "LOGMECH=TD2,SSLMODE=VERIFY-FULL,CHARSET=UTF8");
cfg.setUsername("foodrun_api");
cfg.setPassword(System.getenv("TD_PASSWORD"));
cfg.setMaximumPoolSize(10);
cfg.setMinimumIdle(2);
cfg.setIdleTimeout(600_000);      // 10 min
cfg.setMaxLifetime(1_800_000);    // 30 min
cfg.setConnectionTestQuery("SELECT 1");
HikariDataSource ds = new HikariDataSource(cfg);
```

> ⚠️ VERIFY: Teradata JDBC 20.x supports `Connection.isValid()`. If so, drop `setConnectionTestQuery` and let HikariCP use `isValid()`.

### D.5 Transaction mode: ANSI vs TERA

| Behaviour | TERA mode | ANSI mode |
|---|---|---|
| Commit | Each request is its own transaction unless wrapped in `BT; ... ET;` | Nothing commits until `COMMIT` |
| String compare | Not case-sensitive by default | Case-sensitive by default |
| Truncation on insert | Silently truncates | Raises an error |
| Error in a transaction | Rolls back the whole transaction | Rolls back only the failing request ⚠️ VERIFY |

Rule of thumb: **set `tmode` explicitly in every connection string** and use the same mode for an application's whole life. Pools that mix modes produce bugs that only show up in production.

### D.6 Sizing a pool

1. Find concurrent active queries at peak from DBQL (J.2), not concurrent users.
2. Pool size per app instance ≈ (peak active queries for that app ÷ number of instances) + 20 %.
3. Add up every pool on every instance. The total must stay well under 120 × PEs, with room for ETL and admins.
4. Remember that TASM throttles (C.15) limit **running** queries, not sessions. A pool of 50 behind a throttle of 10 means 40 sessions waiting in the delay queue.

### D.7 Logon storms

A **logon storm** is hundreds of sessions logging on at once, for example when 200 app pods restart together or a BI tool refreshes every dashboard at 9:00.

Signs: logon latency in seconds, LDAP server overload, gateway errors, `DBC.LogOnOffV` showing bursts.

Fixes:

- Use pools with `minimumIdle` small and a random start delay per pod.
- Stagger BI schedules (9:00, 9:05, 9:10 instead of all at 9:00).
- Cache LDAP group lookups on the directory side.
- For load jobs, reuse sessions across TPT steps instead of logging on per step.

### D.8 Load utility sessions

FastLoad, MultiLoad, FastExport and TPT Load/Update/Export operators open **many sessions per job** (by default up to one per AMP ⚠️ VERIFY). Set `MaxSessions` in TPT so ten parallel loads do not take hundreds of sessions.

```text
DEFINE OPERATOR load_orders
TYPE LOAD
ATTRIBUTES (
    VARCHAR TdpId        = '<host>',
    VARCHAR UserName     = 'foodrun_etl',
    VARCHAR UserPassword = @TdPassword,
    VARCHAR TargetTable  = 'foodrun_stage.orders_stg',
    VARCHAR LogTable     = 'foodrun_stage.orders_stg_log',
    INTEGER MaxSessions  = 8,
    INTEGER MinSessions  = 2
);
```

**Official docs:** [Teradata SQL Driver for Python](https://github.com/Teradata/python-driver) · [Teradata JDBC Driver reference](https://teradata-docs.s3.amazonaws.com/doc/connectivity/jdbc/reference/current/frameset.html) · [Teradata SQLAlchemy dialect](https://pypi.org/project/teradatasqlalchemy/) · [TPT Reference: MaxSessions](https://docs.teradata.com/search/all?query=TPT+MaxSessions)

---

## E. Caching & Resource Optimization

### E.1 Memory on a node, in plain words

| Memory area | What it holds | Who sizes it |
|---|---|---|
| **FSG cache** (File Segment cache) | Data blocks, index blocks, spool blocks the AMPs are using | Set by Teradata at install; most of node memory |
| **Teradata Intelligent Memory (TIM)** | Hot data kept in memory longer across queries | Native (paid edition / license) ⚠️ VERIFY; on by default on many VantageCloud tiers |
| **PE memory** | Parser, dictionary cache, request cache | Fixed per PE |
| **AMP worker task (AWT) memory** | Each running step uses an AWT | Fixed AWTs per AMP (often 80 ⚠️ VERIFY; configurable up to more on newer releases) |

There is no `shared_buffers` to set. If memory is short, the fix is usually fewer spool-heavy queries or more nodes, not a parameter.

### E.2 FSG cache behaviour

- Blocks are kept by **least recently used** order.
- Full-table scans of very large tables use a **"don't keep"** policy so one scan does not flush hot data ⚠️ VERIFY exact behaviour on 20.00.
- **Synchronized scans** let several queries reading the same table share block reads (`DisableSyncScan = FALSE`, C.2).

### E.3 Teradata Intelligent Memory (TIM)

TIM watches which data is read most and keeps the **hottest** data in memory. It works with Teradata Virtual Storage (TVS), which moves hot data to faster storage and cold data to slower storage.

You do not tune TIM table by table. You check it is on and look at its hit rate in Viewpoint or ResUsage (J.4).

### E.4 Request cache

The PE keeps parsed and optimised plans in the **request cache**. A plan is reused when the same SQL text comes again with different parameter values.

Do this so FoodRun's API hits the cache:

```python
# Good: same text, parameter changes → cached plan reused
cur.execute("SELECT status FROM foodrun_views.orders_v WHERE order_id = ?", [order_id])

# Bad: new text every time → parse and optimise every time
cur.execute(f"SELECT status FROM foodrun_views.orders_v WHERE order_id = {order_id}")
```

The second form is also a SQL injection risk.

> ⚠️ VERIFY: On recent releases the optimizer may build a **specific plan** for some parameterised queries (peeking at values) instead of reusing a generic plan, when that is cheaper. Check `EXPLAIN` for "generic" vs "specific" wording.

### E.5 Spool

Spool is temporary space for intermediate and final results. It is the closest thing to "query memory" a data engineer controls.

| Cause of high spool | Fix |
|---|---|
| Missing statistics, so the optimizer duplicates a large table to all AMPs | Collect stats (F.4) |
| Skewed join column, so one AMP gets most rows | Change the join or redistribute (N.13) |
| `SELECT *` of wide tables | Select only needed columns |
| Product join from a missing join condition | Add the join condition (N.17) |

```sql
-- Top spool users in the last day (needs DBQL, J.2)
SELECT UserName, MAX(SpoolUsage) / 1e9 AS max_spool_gb
FROM DBC.QryLogV
WHERE StartTime > CURRENT_TIMESTAMP - INTERVAL '1' DAY
GROUP BY 1
ORDER BY 2 DESC;
```

### E.6 Block-level compression (BLC)

BLC compresses whole data blocks on disk. Reads decompress them in memory.

```sql
-- Table-level control (BlockLevelCompression must be ON in DBS Control, C.4)
CREATE MULTISET TABLE foodrun.orders_history, FALLBACK,
    BLOCKCOMPRESSION = MANUAL          -- or AUTOTEMP / ALWAYS / NEVER ⚠️ VERIFY options
( ... )
PRIMARY INDEX (order_id);

-- Compress an existing table's data once
-- ⚠️ VERIFY: Ferret COMPRESS command or INSERT-SELECT with the query band below
SET QUERY_BAND = 'BlockCompression=Yes;' FOR SESSION;
INSERT INTO foodrun.orders_history_new SELECT * FROM foodrun.orders_history;
```

| Good fit | Poor fit |
|---|---|
| Large history tables read in scans | Small, hot tables updated often |
| Cold partitions (with temperature-based BLC) | Tables already well compressed by MVC/ALC (gain is smaller) |
| Systems short on space with spare CPU | Systems already CPU-bound |

### E.7 Join indexes (stored, maintained results)

A **join index** is like a materialised view that Teradata keeps up to date on every write. The optimizer uses it automatically when it helps.

```sql
-- Daily revenue per restaurant, kept up to date automatically
CREATE JOIN INDEX foodrun.ji_daily_revenue AS
SELECT restaurant_id,
       CAST(created_at AS DATE) AS order_date,
       SUM(total_amount) AS revenue,
       COUNT(*) AS orders
FROM foodrun.orders
GROUP BY restaurant_id, CAST(created_at AS DATE)
PRIMARY INDEX (restaurant_id);
```

| Type | Use |
|---|---|
| Single-table join index | A copy of a table with a different PI, so joins on another column are AMP-local |
| Multi-table join index | Pre-joined tables |
| Aggregate join index | Pre-summed results (above) |
| Sparse join index | Has a `WHERE`, so only part of the table is kept |

> ⚠️ Danger: Every join index slows every `INSERT`, `UPDATE` and `DELETE` on its base tables, and it blocks FastLoad and MultiLoad on them (drop and recreate around loads). Only build one when DBQL proves a frequent query needs it.

### E.8 Volatile and global temporary tables

| Type | Definition kept | Data kept | Space used | Good for |
|---|---|---|---|---|
| Volatile table | Session only | Session only | Spool | Scratch steps in one ETL session |
| Global temporary table (GTT) | Permanent (in the dictionary) | Session only | Temporary | Repeated scratch tables with stats |

```sql
CREATE VOLATILE TABLE vt_today AS (
    SELECT order_id, restaurant_id, total_amount
    FROM foodrun.orders
    WHERE CAST(created_at AS DATE) = CURRENT_DATE
) WITH DATA
PRIMARY INDEX (restaurant_id)
ON COMMIT PRESERVE ROWS;

COLLECT STATISTICS COLUMN (restaurant_id) ON vt_today;
```

**Official docs:** [Database Administration: memory and FSG cache](https://docs.teradata.com/search/all?query=FSG+cache) · [SQL Data Definition Language: CREATE JOIN INDEX](https://docs.teradata.com/search/all?query=CREATE+JOIN+INDEX) · [Block-level compression](https://docs.teradata.com/search/all?query=block-level+compression) · [Teradata Intelligent Memory](https://docs.teradata.com/search/all?query=Teradata+Intelligent+Memory)

---

## F. Performance Tuning

The order to work in: **EXPLAIN → statistics → Primary Index and skew → partitioning → SQL rewrite → workload rules.**

### F.1 Primary Index and data distribution

Every row is hashed on its **Primary Index (PI)** value. The hash decides which AMP stores the row. A good PI spreads rows evenly. A bad PI piles rows onto a few AMPs, and every query then waits for the slowest AMP.

| PI choice for `foodrun.orders` | Distribution | Access |
|---|---|---|
| `order_id` (unique) | Even | Fast single-order lookups |
| `restaurant_id` | Skewed (big chains have far more orders) | AMP-local joins to restaurants |
| `status` | Very skewed (few values) | Never do this |
| `NO PRIMARY INDEX` (NoPI) | Even, random | Good for staging tables loaded fast and read once |

### F.2 Measuring skew

```sql
-- Rows per AMP for a candidate PI column (run before choosing a PI)
SELECT HASHAMP(HASHBUCKET(HASHROW(restaurant_id))) AS amp_no,
       COUNT(*) AS rows_on_amp
FROM foodrun.orders
GROUP BY 1
ORDER BY 2 DESC;

-- Space skew of existing tables (0 = perfect, 100 = all on one AMP)
SELECT DatabaseName, TableName,
       SUM(CurrentPerm) / 1e9 AS total_gb,
       100 * (1 - AVG(CurrentPerm) / NULLIFZERO(MAX(CurrentPerm))) AS skew_pct
FROM DBC.TableSizeV
WHERE DatabaseName IN ('foodrun', 'foodrun_stage')
GROUP BY 1, 2
HAVING SUM(CurrentPerm) > 1e9
ORDER BY skew_pct DESC;
```

Rule of thumb: keep skew under 10 % for large tables. Over 25 % needs action.

### F.3 EXPLAIN

```sql
EXPLAIN
SELECT r.name, SUM(o.total_amount) AS revenue
FROM foodrun.orders o
JOIN foodrun.restaurants r ON r.restaurant_id = o.restaurant_id
WHERE o.created_at >= DATE '2026-12-01'
GROUP BY r.name;
```

| Phrase in EXPLAIN | What it means | Good or bad |
|---|---|---|
| "by way of the unique primary index" | Single-AMP, single-row access | Best |
| "by way of an all-rows scan" | Full table scan | Fine for big reports, bad for API lookups |
| "we do an all-AMPs RETRIEVE step ... from N partitions" | Partition elimination worked | Good (F.5) |
| "redistributed by the hash code of" | Rows moved between AMPs to join | Normal, costly on big tables |
| "duplicated on all AMPs" | Small table copied to every AMP | Good for small tables, terrible for big ones |
| "product join" | Every row compared with every row | Usually a missing join condition or missing stats |
| "with high confidence" / "with low confidence" / "with no confidence" | How sure the optimizer is of row counts | Low / no confidence = collect stats |
| "estimated time is ..." | Optimizer's cost estimate | Compare plans, not wall-clock time |

### F.4 Statistics

Teradata's optimizer **needs** statistics. Without them it guesses from random AMP samples.

```sql
-- Typical stats for FoodRun orders
COLLECT STATISTICS
    COLUMN (order_id),
    COLUMN (restaurant_id),
    COLUMN (customer_id),
    COLUMN (CAST(created_at AS DATE)) AS st_order_date,  -- expression stats ⚠️ VERIFY syntax on 20.00
    COLUMN (PARTITION),
    COLUMN (restaurant_id, status)
ON foodrun.orders;

-- Refresh only when enough data changed (threshold logic)
COLLECT STATISTICS USING THRESHOLD 10 PERCENT AND THRESHOLD 7 DAYS
    COLUMN (restaurant_id)
ON foodrun.orders;

-- Cheap table-level row counts after every load
COLLECT SUMMARY STATISTICS ON foodrun.orders;

-- Ask the optimizer what it wants
DIAGNOSTIC HELPSTATS ON FOR SESSION;
EXPLAIN SELECT ... ;          -- the end of the EXPLAIN lists suggested COLLECT STATISTICS

-- See what exists and how old it is
HELP STATISTICS foodrun.orders;
SHOW STATISTICS VALUES COLUMN (restaurant_id) ON foodrun.orders;
```

Always collect on: PI columns, join columns, common `WHERE` columns, the `PARTITION` column of PPI tables, and multi-column pairs used together.

> ⚠️ VERIFY: Teradata 16.x+ has **AutoStats** (Viewpoint Stats Manager) that can schedule and choose stats automatically. Check whether your site uses it before adding manual jobs.

### F.5 Partitioned Primary Index (PPI)

Row partitioning groups rows on each AMP by a partitioning expression. Queries that filter on that expression skip whole partitions (**partition elimination**).

```sql
-- From B.8: monthly partitions on created_at
PARTITION BY RANGE_N(
    CAST(created_at AS DATE) BETWEEN DATE '2022-01-01' AND DATE '2030-12-31'
    EACH INTERVAL '1' MONTH,
    NO RANGE, UNKNOWN
)
```

| Partitioning choice | Use |
|---|---|
| `RANGE_N` on date | Time-series facts (orders, deliveries, events) |
| `CASE_N` | A small number of named groups (for example `status`) |
| Multi-level (MLPPI) | Date first, then region, when both are common filters |
| Column partitioning (columnar, F.6) | Wide tables where queries read few columns |

Tips:

- Filter on the **same expression** used in `PARTITION BY` (here `CAST(created_at AS DATE)`), or elimination may not happen.
- Add future ranges before they are needed: `ALTER TABLE foodrun.orders MODIFY PRIMARY INDEX ADD RANGE BETWEEN DATE '2031-01-01' AND DATE '2031-12-31' EACH INTERVAL '1' MONTH;` ⚠️ VERIFY syntax.
- Drop old ranges to purge data instantly: `ALTER TABLE ... MODIFY PRIMARY INDEX DROP RANGE BETWEEN ... WITH DELETE;` ⚠️ VERIFY.
- Always collect stats on `COLUMN (PARTITION)`.

### F.6 Column partitioning (columnar)

```sql
CREATE MULTISET TABLE foodrun.order_events_col
( event_id BIGINT, order_id BIGINT, event_type VARCHAR(30), event_ts TIMESTAMP(0), payload JSON(16000) )
NO PRIMARY INDEX
PARTITION BY COLUMN;
```

Columnar suits wide, append-only tables queried for a few columns. It needs NoPI (or a primary AMP index), and single-row updates are slow. Native (paid edition / license) on some platforms ⚠️ VERIFY.

### F.7 Loading fast

| Tool / operator | Best for | Notes |
|---|---|---|
| TPT **Load** (FastLoad protocol) | Big loads into an **empty** table | No secondary indexes, join indexes or triggers on the target |
| TPT **Update** (MultiLoad protocol) | Big inserts/updates/deletes into populated tables | Limited secondary index support ⚠️ VERIFY |
| TPT **Stream** (TPump protocol) | Continuous trickle loads | Row-level locks, can run alongside queries |
| TPT **Export** (FastExport protocol) | Big extracts | Use instead of `SELECT` from a driver for millions of rows |
| `teradatasql` with `{fn teradata_try_fastload}` | Python loads of 100k+ rows | Uses FastLoad from the driver |
| NOS `READ_NOS` / `WRITE_NOS` | Parquet/CSV in object storage | No load step at all (H.4) |

FoodRun pattern: TPT Load into empty `foodrun_stage.orders_stg` (NoPI) → `INSERT ... SELECT` / `MERGE` into `foodrun.orders` in one transaction → `COLLECT SUMMARY STATISTICS`.

```sql
MERGE INTO foodrun.orders AS t
USING foodrun_stage.orders_stg AS s
  ON t.order_id = s.order_id
WHEN MATCHED THEN UPDATE SET status = s.status, total_amount = s.total_amount
WHEN NOT MATCHED THEN INSERT (order_id, customer_id, restaurant_id, status, total_amount, created_at)
     VALUES (s.order_id, s.customer_id, s.restaurant_id, s.status, s.total_amount, s.created_at);
```

### F.8 Locking for readers

By default a `SELECT` takes a READ lock, which waits behind a WRITE lock from a load. For BI views, use an ACCESS lock so readers never wait.

```sql
REPLACE VIEW foodrun_views.orders_v AS
LOCKING ROW FOR ACCESS
SELECT order_id, customer_id, restaurant_id, status, total_amount, created_at
FROM foodrun.orders;
```

Trade-off: ACCESS lets a reader see rows from a load that has not committed yet (a dirty read). That is usually fine for dashboards and wrong for finance reconciliations.

### F.9 SQL habits that matter in Teradata

| Habit | Why |
|---|---|
| Join on columns with the **same data type** | Different types force redistribution and can disable PI joins |
| Match the PI of tables you join often | Same-PI joins are AMP-local (no redistribution) |
| Avoid functions on the PI column in `WHERE` | `WHERE CAST(order_id AS VARCHAR(20)) = '1001'` cannot use the PI |
| Use `QUALIFY` instead of a sub-query to filter window results | Simpler plan |
| Break huge multi-join reports into volatile-table steps | Smaller spool per step, better estimates with stats |
| Prefer `UNION ALL` over `UNION` when duplicates are impossible | Skips a sort/dedupe step |

### F.10 Secondary indexes

| Type | What it is | Cost |
|---|---|---|
| Unique secondary index (USI) | Separate subtable; two-AMP access | Extra perm space; slows writes |
| Non-unique secondary index (NUSI) | Subtable on the same AMP as the rows | Used only when selective enough |
| Hash index / join index (E.7) | Alternative storage of rows | Heavier maintenance |

Check that the optimizer actually uses an index (DBQL object use, J.2) before keeping it (H.6).

**Official docs:** [SQL Request and Transaction Processing (EXPLAIN, optimizer)](https://docs.teradata.com/search/all?query=EXPLAIN+request+modifier) · [COLLECT STATISTICS](https://docs.teradata.com/search/all?query=COLLECT+STATISTICS+USING+THRESHOLD) · [Row partitioning (PPI)](https://docs.teradata.com/search/all?query=RANGE_N+partitioned+primary+index) · [Teradata Parallel Transporter Reference](https://docs.teradata.com/search/all?query=Teradata+Parallel+Transporter+Reference)

---

## G. Scalability & High Availability

### G.1 Scaling out

Teradata is **shared-nothing**: each AMP owns its slice of every table. Scaling means adding nodes (and therefore AMPs), then **reconfiguring** so rows rehash across the new AMPs.

| Platform | How you scale | Downtime |
|---|---|---|
| VantageCore (on-premises) | Add nodes, run reconfig | Planned outage for the reconfig ⚠️ VERIFY "online reconfig" support on 20.00 |
| VantageCloud Enterprise | Change the instance size/count in the console | Teradata-managed window |
| VantageCloud Lake | Add compute clusters (C.12) for queries; primary cluster for writes | Compute scales online |

Because rows move by hash on reconfig, a well-chosen PI stays well distributed after scaling.

### G.2 FALLBACK

FALLBACK keeps a **second copy of every row on a different AMP** in the same cluster.

```sql
CREATE MULTISET TABLE foodrun.orders, FALLBACK ( ... );   -- B.8
ALTER TABLE foodrun_stage.orders_stg, NO FALLBACK;        -- staging can be reloaded
```

| Table type | FALLBACK? | Why |
|---|---|---|
| Core facts and dimensions | Yes | Survive an AMP or disk failure with no outage |
| Staging / work tables | No | Reloadable; saves half the space and write I/O |
| Dictionary (DBC) | Always | Built in |

> ⚠️ Danger: Without FALLBACK, a down AMP makes the table unreadable until the AMP is repaired. On cloud platforms with storage-level redundancy, check with Teradata whether FALLBACK is still recommended for your tier ⚠️ VERIFY.

### G.3 Clusters (AMP groups)

AMPs are grouped into **clusters** (often 2–8 AMPs). A row's fallback copy is always in the same cluster but on a different AMP. The system survives one AMP down per cluster. Two AMPs down in the same cluster stops the system.

### G.4 Cliques and hot standby nodes (on-premises)

- A **clique** is a group of nodes sharing access to the same disk arrays. If a node fails, its AMPs (vprocs) migrate to another node in the clique. Queries in flight restart; the system keeps running at reduced speed.
- A **hot standby node** is an idle node in the clique. On failure, the failed node's vprocs move to the standby, so performance stays the same.

### G.5 BYNET

The **BYNET** is the internal network between nodes. It carries row redistribution, duplication and result merging. It is redundant (two networks). On VantageCloud it is virtual and managed by Teradata.

### G.6 Disaster recovery

| Option | What it does | RPO / RTO (typical) |
|---|---|---|
| DSA backup to object storage | Full + incremental backups (K.2) | Hours / hours |
| Dual active systems with **Data Mover** | Copies tables to a second system on a schedule | Minutes–hours / minutes |
| **Unity** / dual active load | Same loads run on two systems ⚠️ VERIFY current product name | Near zero / minutes |
| VantageCloud Enterprise DR option | Teradata-managed replica in another region | Per contract ⚠️ VERIFY |

### G.7 Scaling reads and concurrency

- TASM throttles (C.15) protect the system from too many concurrent queries.
- On Lake, put BI on its own **compute group** so it scales without touching ETL.
- Join indexes and aggregate tables cut repeated heavy work (E.7).
- Tactical (single-AMP) queries scale almost linearly because they touch one AMP.

**Official docs:** [Database Design: FALLBACK](https://docs.teradata.com/search/all?query=FALLBACK+protection) · [Introduction to Teradata: cliques and vproc migration](https://docs.teradata.com/search/all?query=clique+vproc+migration) · [Data Stream Architecture (DSA)](https://docs.teradata.com/search/all?query=Data+Stream+Architecture) · [Teradata Data Mover](https://docs.teradata.com/search/all?query=Data+Mover)

---

## H. Resource Utilization & Cost Optimization

Teradata cost comes from three places: **space** (PERM, SPOOL, TEMP), **CPU and I/O per query** (what the AMPs burn), and, on VantageCloud, **compute time** (how long compute groups or nodes run). This section shows how to measure each one for FoodRun and how to cut it.

### H.1 Space overview — where the bytes go

| Space type | What it holds | How you pay | Main lever |
|---|---|---|---|
| PERM | Tables, join indexes, secondary indexes, fallback copies | Disk you buy or rent | MVC, BLC, drop unused objects, drop old partitions |
| SPOOL | Intermediate query results | Must be reserved free space | Better plans (stats, PI choice), spool limits in profiles |
| TEMP | Global temporary table rows | Reserved free space | Drop GTT rows when done (ON COMMIT DELETE ROWS) |
| Object storage (Lake / NOS) | Data in S3 / Azure Blob / GCS | Cloud storage bill + egress | Parquet, partition paths, lifecycle rules |

Find the biggest tables in the FoodRun databases:

```sql
SELECT  DatabaseName,
        TableName,
        SUM(CurrentPerm) / (1024*1024*1024) AS current_gb,
        SUM(PeakPerm)    / (1024*1024*1024) AS peak_gb
FROM    DBC.TableSizeV
WHERE   DatabaseName IN ('foodrun', 'foodrun_stage')
GROUP BY 1, 2
ORDER BY current_gb DESC;
```

Find databases that are close to their PERM limit:

```sql
SELECT  DatabaseName,
        SUM(MaxPerm)     / (1024*1024*1024) AS max_gb,
        SUM(CurrentPerm) / (1024*1024*1024) AS used_gb,
        CAST(100 * SUM(CurrentPerm) / NULLIFZERO(SUM(MaxPerm)) AS DECIMAL(5,1)) AS pct_used
FROM    DBC.DiskSpaceV
GROUP BY 1
HAVING  pct_used > 80
ORDER BY pct_used DESC;
```

### H.2 Multi-Value Compression (MVC)

MVC stores up to 255 frequent values of a column once in the table header and replaces them in each row with a few presence bits. It is `Native`, costs almost no CPU to read, and is the first thing to try on wide fact tables.

Good candidates in FoodRun: `order_status` (a handful of values), `city`, `payment_method`, nullable columns that are mostly NULL.

```sql
-- Find the most common values first
SELECT  order_status, COUNT(*) AS n
FROM    foodrun.orders
GROUP BY 1
ORDER BY n DESC;

-- Add MVC to an existing column (table must be empty or you rebuild it — see note)
CREATE TABLE foodrun.orders_mvc AS foodrun.orders WITH NO DATA;

ALTER TABLE foodrun.orders_mvc
  ADD order_status COMPRESS ('DELIVERED', 'CANCELLED', 'PLACED', 'PICKED_UP');

INSERT INTO foodrun.orders_mvc SELECT * FROM foodrun.orders;
```

> ⚠️ VERIFY — On recent releases `ALTER TABLE ... ADD column COMPRESS (...)` can change compression on a populated table for some column types; for others you must rebuild the table. Check the "ALTER TABLE" rules for your release before running on a large table.

- **Saves:** often 20–50 % on fact tables with low-cardinality columns. ⚠️ VERIFY against your own data with the before/after size query in H.1.
- **Costs:** a little more DDL work when the list of values changes; values not in the list are stored normally.

### H.3 ALC and BLC — trade-offs

| Method | Label | What it compresses | CPU cost | When to use |
|---|---|---|---|---|
| MVC | `Native` | Repeated column values | Very low | Always try first |
| ALC (Algorithmic Compression) | `Native` | Individual column values with a function (e.g. Unicode → Latin) | Low–medium, on read and write | Long text columns with a known pattern |
| BLC (Block-Level Compression) | `Native` (some platforms enable it by default) | Whole data blocks | Medium–high on write, some on read | Cold or history data; tables read rarely |
| Temperature-based BLC (TBBLC) | `Native` ⚠️ VERIFY availability per platform | Only cold blocks | Low on hot data | Mixed hot/cold tables |

```sql
-- Turn on BLC for a cold history table (see C.4 for the system setting)
CREATE TABLE foodrun.orders_2022
  , BLOCKCOMPRESSION = MANUAL
  AS foodrun.orders WITH NO DATA;

-- Load it, then compress the blocks using Ferret (K.4) or a re-INSERT with BLC on
```

> ⚠️ VERIFY — the exact `BLOCKCOMPRESSION` option values (`DEFAULT`, `AUTOTEMP`, `MANUAL`, `NEVER`) and whether `ALWAYS` applies depend on release and on the `BlockLevelCompression` DBS Control setting.

- **Rule of thumb:** use BLC on data older than about a year that is still kept online; skip it on the current month of `foodrun.orders` where loads and tactical reads happen.
- **Watch:** CPU on load jobs after turning BLC on. If ETL windows grow, use temperature-based BLC or limit BLC to history tables.

### H.4 Native Object Store (NOS) — READ_NOS and WRITE_NOS

NOS lets Teradata read and write files in object storage (S3, Azure Blob, GCS) without loading them first. Label: `Native` (Vantage 17.0 and later ⚠️ VERIFY exact first release per platform).

Use it to keep cold FoodRun data in cheap storage and still query it with SQL.

```sql
-- 1. An authorization object holds the cloud credentials (never put keys in SQL text)
CREATE AUTHORIZATION foodrun.auth_s3
  USER     '<access_key_id>'
  PASSWORD '<secret_access_key>';

-- 2. Read Parquet files in place
SELECT  TOP 10 *
FROM    READ_NOS (
          USING
            LOCATION ('/s3/<bucket>.s3.amazonaws.com/foodrun/orders_archive/')
            AUTHORIZATION (foodrun.auth_s3)
            RETURNTYPE ('NOSREAD_RECORD')
        ) AS t;

-- 3. A foreign table makes it look like a normal table
CREATE FOREIGN TABLE foodrun.orders_archive_ft
, EXTERNAL SECURITY foodrun.auth_s3
USING (
  LOCATION ('/s3/<bucket>.s3.amazonaws.com/foodrun/orders_archive/')
  STOREDAS ('PARQUET')
);

-- 4. Write old rows out to object storage (archive 2022)
SELECT * FROM WRITE_NOS (
  ON ( SELECT * FROM foodrun.orders
       WHERE order_ts < TIMESTAMP '2023-01-01 00:00:00' )
  PARTITION BY order_date ORDER BY order_date
  USING
    LOCATION ('/s3/<bucket>.s3.amazonaws.com/foodrun/orders_archive/')
    AUTHORIZATION (foodrun.auth_s3)
    STOREDAS ('PARQUET')
    COMPRESSION ('SNAPPY')
) AS w;
```

> ⚠️ VERIFY — the `PARTITION BY ... ORDER BY` form and `ON` clause shape for WRITE_NOS, and that `order_date` exists as a column (FoodRun's DDL in B.8 has `order_ts`; derive a date column in the ON query if needed).

**Cost notes:**

- Object storage is far cheaper per GB than block storage, but every READ_NOS scan pays cloud GET requests and, across regions, egress. Keep the bucket in the same region as the system.
- Use Parquet with partition folders (`/order_year=2022/order_month=01/`) and filter on them so READ_NOS skips files.
- Lifecycle rules in the cloud (e.g. move to an infrequent-access tier after 90 days) cut cost further. That is set in the cloud console, not in Teradata.

### H.5 Throttles and concurrency — the cost of "too many at once"

Running more queries at once does not make the system faster after a point; it only makes each query slower and uses more spool. TASM/TIWM throttles (C.15) limit how many queries of a kind run together.

| Situation | Without a throttle | With a throttle |
|---|---|---|
| 200 BI dashboard queries at 9:00 | All start; AWTs run out; tactical lookups wait (N.15) | 20 run, 180 queue for a few seconds; tactical stays fast |
| Ad-hoc user runs 10 big joins | Spool peaks; other queries fail with 2646 | Only 2 run; spool stays under limit |

Starting points for FoodRun (validate with load tests):

| Workload | Concurrency limit | Why |
|---|---|---|
| WD-Tactical | No throttle | Short, single-AMP; must never queue |
| WD-BI | 15–30 ⚠️ VERIFY for your node count | Dashboards; queue is acceptable for seconds |
| WD-ETL | 4–8 utility jobs (load slots) | Matches `MaxLoadTasks` (C.2) |
| WD-Adhoc | 2–5 | Protect everyone else from runaway SQL |

**On VantageCloud Lake**, idle compute groups cost money. Use compute profiles (C.12) to shrink `cg_foodrun_bi` outside business hours and set the minimum cluster count to 0 where allowed ⚠️ VERIFY (some plans keep a minimum of 1).

### H.6 Drop unused indexes and join indexes

Every secondary index (SI), join index (JI) and hash index costs PERM space and slows every INSERT, UPDATE and DELETE on the base table, because Teradata must keep them in step.

**Step 1 — turn on object logging** (part of DBQL, see J.2):

```sql
BEGIN QUERY LOGGING WITH OBJECTS ON ALL;
```

**Step 2 — after 30–60 days, find indexes and JIs never used:**

```sql
-- Objects in FoodRun databases
WITH all_objs AS (
  SELECT DatabaseName, TableName, TableKind
  FROM   DBC.TablesV
  WHERE  DatabaseName IN ('foodrun')
  AND    TableKind IN ('I', 'N')          -- I = join index, N = hash index
),
used AS (
  SELECT DISTINCT ObjectDatabaseName, ObjectTableName
  FROM   DBC.QryLogObjectsV
  WHERE  CollectTimeStamp > CURRENT_TIMESTAMP - INTERVAL '60' DAY
)
SELECT  a.*
FROM    all_objs a
LEFT JOIN used u
  ON    u.ObjectDatabaseName = a.DatabaseName
 AND    u.ObjectTableName    = a.TableName
WHERE   u.ObjectTableName IS NULL;
```

> ⚠️ VERIFY — column names in `DBC.QryLogObjectsV` (`ObjectDatabaseName`, `ObjectTableName`, `ObjectType`, `CollectTimeStamp`) on your release. Secondary indexes appear with `ObjectType = 'Idx'` and an `ObjectNum`; match them to `DBC.IndicesV`.

**Step 3 — drop with a rollback plan:**

```sql
SHOW JOIN INDEX foodrun.ji_daily_revenue;   -- save the DDL first
DROP JOIN INDEX foodrun.ji_daily_revenue;
DROP INDEX idx_orders_customer ON foodrun.orders;
```

### H.7 Drop old partitions instead of DELETE

FoodRun's `orders` table is partitioned by month (B.8). Removing a whole month is much cheaper by partition than by row:

```sql
-- Fast: removes the partition's rows without logging each row (when the table qualifies)
ALTER TABLE foodrun.orders
  MODIFY PRIMARY INDEX
  DROP RANGE BETWEEN DATE '2022-01-01' AND DATE '2022-12-31' EACH INTERVAL '1' MONTH
  WITH DELETE;

-- Slow: logs every row in the transient journal
DELETE FROM foodrun.orders WHERE order_ts < TIMESTAMP '2023-01-01 00:00:00';
```

> ⚠️ VERIFY — the exact `ALTER TABLE ... DROP RANGE` syntax for a `RANGE_N` on a TIMESTAMP column cast to DATE (B.8). Test on a copy first; `WITH DELETE` removes data permanently. Archive with WRITE_NOS (H.4) or DSA (K.2) before dropping.

> ⚠️ Danger: `WITH DELETE` cannot be undone except by restore. Always take a DSA backup or a NOS archive of the range first.

### H.8 Cost checklist

- [ ] MVC on every low-cardinality column of the top 10 tables
- [ ] BLC only on cold/history tables, CPU watched after enabling
- [ ] Data older than the retention window archived to object storage with WRITE_NOS
- [ ] Old partitions dropped with `DROP RANGE`, not `DELETE`
- [ ] Unused SIs and JIs found with DBQL object logging and dropped
- [ ] Throttles on BI and ad-hoc workloads
- [ ] Lake compute groups scaled down outside business hours
- [ ] Spool limits set in profiles (C.7) so one query cannot eat the system

**Official docs:** [Database Design: Compression](https://docs.teradata.com/search/all?query=multivalue+compression) · [Block-Level Compression](https://docs.teradata.com/search/all?query=block-level+compression) · [Native Object Store: READ_NOS / WRITE_NOS](https://docs.teradata.com/search/all?query=READ_NOS+WRITE_NOS) · [Workload Management: throttles](https://docs.teradata.com/search/all?query=TASM+throttle) · [SQL DDL: ALTER TABLE partitioning](https://docs.teradata.com/search/all?query=ALTER+TABLE+DROP+RANGE)

---

## I. Security & Access Management

Security in Teradata has five layers: **who can log on** (I.1), **what they can touch** (I.2–I.3), **how traffic is protected** (I.4), **which rows and columns they see** (I.5–I.6), and **what gets recorded** (I.7).

### I.1 Logon mechanisms

The client picks a mechanism with `logmech` (C.13). The server must allow it (set in the TDGSS configuration, usually by the platform team).

| Mechanism | `logmech` value | Label | Best for | Notes |
|---|---|---|---|---|
| Teradata 2 | `TD2` | `Native` | Local dev, service accounts with vault-managed passwords | Password stored in Teradata; default mechanism |
| LDAP | `LDAP` | `Native` | Company users from Active Directory / OpenLDAP | Teradata checks the password against the directory; user can be mapped to a Teradata user or be a "directory user" |
| Kerberos | `KRB5` | `Native` | Windows / Linux single sign-on inside a company network | No password in connection strings |
| JSON Web Token | `JWT` | `Native` (the database user must allow logon with a null password) | Apps that already have an OAuth / OIDC token | Token passed as `logdata` |
| Browser (OIDC) | `BROWSER` | `Native` on VantageCloud (OIDC Authorization Code Flow with PKCE) | Humans using Studio, Python, DBeaver with company SSO | Opens a browser for the identity provider |
| TDNEGO | `TDNEGO` | `Native` | Let client and server agree | Automatically picks a suitable GSS-API method (such as Kerberos); never picks the OIDC methods |

Examples:

```bash
# BTEQ with LDAP
bteq <<'BTEQ'
.LOGMECH LDAP
.LOGDATA authcid=<directory_user> password=<password>
.LOGON <host>/
SELECT SESSION;
.LOGOFF
.QUIT
BTEQ
```

```python
# teradatasql with browser SSO (VantageCloud)
import teradatasql
con = teradatasql.connect(host="<host>", logmech="BROWSER", encryptdata="true", sslmode="VERIFY-FULL")
```

```python
# teradatasql with JWT from your identity provider
con = teradatasql.connect(host="<host>", logmech="JWT", logdata="token=<jwt_token>",
                          sslmode="VERIFY-FULL")
```

### I.2 Users, databases and ownership

- A **user** is a database that can log on. Objects a user creates live in its own space unless they write `<db>.<table>`.
- **Ownership** gives implicit rights. The creator of a database owns everything inside it. Keep application tables in `foodrun`, not in personal users.
- Never let humans log on as the owner of `foodrun`. Give them roles instead.

```sql
-- Owner account that nobody logs on with day-to-day
CREATE USER foodrun_owner FROM dbc AS
  PERM = 0,
  PASSWORD = "<strong_password>",
  DEFAULT DATABASE = foodrun;
```

### I.3 Roles and grants

Roles group rights so you grant once and add users to the role.

```sql
CREATE ROLE foodrun_read;
CREATE ROLE foodrun_write;

-- Read role: the views database only (never the base tables)
GRANT SELECT ON foodrun_views TO foodrun_read;

-- Write role: stage and base tables, for ETL
GRANT SELECT, INSERT, UPDATE, DELETE ON foodrun_stage TO foodrun_write;
GRANT SELECT, INSERT, UPDATE, DELETE ON foodrun       TO foodrun_write;

-- The views database needs rights on the base tables WITH GRANT OPTION
-- so that users of the views do not need rights on the tables themselves
GRANT SELECT ON foodrun TO foodrun_views WITH GRANT OPTION;

-- Assign roles to users
GRANT foodrun_read  TO foodrun_bi;
GRANT foodrun_write TO foodrun_etl;

-- Make it the default role so it is active at logon
MODIFY USER foodrun_bi  AS DEFAULT ROLE = foodrun_read;
MODIFY USER foodrun_etl AS DEFAULT ROLE = foodrun_write;
```

Check who has what:

```sql
SELECT  RoleName, DatabaseName, TableName, AccessRight
FROM    DBC.AllRoleRightsV
WHERE   RoleName IN ('foodrun_read', 'foodrun_write')
ORDER BY 1, 2, 3;

SELECT  Grantee, RoleName, DefaultRole
FROM    DBC.RoleMembersV
WHERE   RoleName LIKE 'foodrun%';
```

> ⚠️ VERIFY — `DBC.RoleMembersV` column names (`Grantee`, `RoleName`, `WithAdmin`, `DefaultRole`) on your release.

**Least-privilege rules:**

- Grant on the views database, not on `foodrun` base tables, for BI users.
- Never grant `ALL` or `DROP TABLE` to BI or app users.
- Use `GRANT ... TO role`, never directly to a user, so leavers are removed in one place.
- Remove `PUBLIC` rights you do not need: `REVOKE ALL ON foodrun FROM PUBLIC;` ⚠️ VERIFY effect on existing system views before running.

### I.4 Profiles and password rules

Profiles (C.7) also carry password rules:

```sql
MODIFY PROFILE p_bi AS
  PASSWORD = (
    EXPIRE     = 90,     -- days
    MINCHAR    = 12,
    MAXLOGONATTEMPTS = 5,
    LOCKEDUSEREXPIRE = 30, -- minutes until unlock
    REUSE      = 10,     -- days before reuse ⚠️ VERIFY unit
    DIGITS     = 'R',    -- R = required
    SPECCHAR   = 'R'
  );
```

> ⚠️ VERIFY — allowed values for `DIGITS`, `SPECCHAR` (`Y`, `N`, `R` and others) and the unit of `REUSE` in your release's "CREATE PROFILE" reference.

System-wide password defaults live in `DBC.SysSecDefaults` and are changed by the DBA.

### I.5 Encryption in transit (TLS)

| Setting | Where | Value for production |
|---|---|---|
| `sslmode` | Driver (teradatasql, JDBC) | `VERIFY-FULL` (checks the certificate and host name) |
| `encryptdata` | Driver | `true` (Teradata's own encryption; needed for older gateways) |
| HTTPS port | Server | teradatasql defaults: `https_port` 443 (TLS, common on VantageCloud) and `dbs_port` 1025 (classic); ask your DBA which one your site opens |
| Certificates | Client trust store | Install the CA that signed the server certificate |

```python
con = teradatasql.connect(
    host="<host>", user="foodrun_api", password="<password>",
    sslmode="VERIFY-FULL", sslca="/path/to/ca.pem")
```

> ⚠️ Danger: `sslmode=ALLOW` or `PREFER` silently falls back to unencrypted traffic if TLS fails. Use `REQUIRE` at minimum, `VERIFY-FULL` in production.

**Encryption at rest:** on VantageCloud it is handled by the cloud provider's disk encryption (`Managed-service only`). On-premises, it depends on self-encrypting drives or storage-array features ⚠️ VERIFY with your hardware vendor.

### I.6 Row-level security (RLS) and column masking

**Row-level security** — Teradata RLS uses **CONSTRAINT objects** (`Native`). Each user gets a constraint value; each row carries a constraint column; UDFs decide if the user can see, insert, update or delete the row.

Simpler and more common: **views that filter by user**. Example — city managers see only their city's orders:

```sql
-- Mapping table: which user manages which city
CREATE TABLE foodrun.user_city (
  user_name VARCHAR(128) NOT NULL,
  city      VARCHAR(64)  NOT NULL
) PRIMARY INDEX (user_name);

INSERT INTO foodrun.user_city VALUES ('city_mgr_chennai', 'Chennai');

-- The view filters using the logged-on user
REPLACE VIEW foodrun_views.orders_my_city AS
LOCKING ROW FOR ACCESS
SELECT o.*
FROM   foodrun.orders o
JOIN   foodrun.user_city u
  ON   u.city = o.city
 AND   u.user_name = USER;

GRANT SELECT ON foodrun_views.orders_my_city TO city_mgr_chennai;
```

> ⚠️ VERIFY — `foodrun.orders` in B.8 must contain a `city` column for this example; if it holds `restaurant_id` only, join through `foodrun.restaurants`.

**Column masking** — use views that hide or mask columns. Teradata has no general dynamic-masking feature like some other databases ⚠️ VERIFY for your release (check for "dynamic data masking" in VantageCloud docs).

```sql
REPLACE VIEW foodrun_views.customers_masked AS
LOCKING ROW FOR ACCESS
SELECT customer_id,
       SUBSTR(phone, 1, 2) || '******' || SUBSTR(phone, CHARACTER_LENGTH(phone) - 1, 2) AS phone_masked,
       city,
       signup_date
FROM   foodrun.customers;
```

For protecting the stored values themselves, **Protegrity** or similar column-encryption tools are used (`External tool (commercial)`).

### I.7 Access logging and audit

DBQL (J.2) records queries. **Access logging** records rights checks (who tried to touch what, and whether it was allowed).

```sql
-- Log every failed attempt to read the customers table
BEGIN LOGGING DENIALS WITH TEXT ON EACH SELECT ON foodrun.customers;

-- Log every DROP in the foodrun database (successes too)
BEGIN LOGGING ON EACH DROP TABLE ON foodrun;

-- Read the log
SELECT  LogDate, LogTime, UserName, AccLogResult, StatementType, DatabaseName, TVMName
FROM    DBC.AccessLogV
WHERE   LogDate >= CURRENT_DATE - 7
ORDER BY LogDate DESC, LogTime DESC;
```

> ⚠️ VERIFY — the `AccLogResult` values (`G` granted, `D` denied) and column names in `DBC.AccessLogV`.

Also check logons:

```sql
SELECT  LogDate, LogTime, UserName, Event, ClientIpAddress
FROM    DBC.LogOnOffV
WHERE   Event <> 'Logon'           -- failed logons, bad passwords, locked users
AND     LogDate >= CURRENT_DATE - 1
ORDER BY LogDate DESC, LogTime DESC;
```

> ⚠️ Danger: `BEGIN LOGGING ... ON EACH ...` on a busy table writes one row per check. Log denials, DDL and sensitive tables only; do not log every SELECT on `foodrun.orders`.

### I.8 Secure defaults checklist

- [ ] Change the `dbc` password at install; store it in a vault; nobody logs on as `dbc` day to day
- [ ] Create a separate DBA user with only the rights it needs
- [ ] Company users log on with LDAP, Kerberos or browser SSO, not TD2
- [ ] Service accounts (`foodrun_etl`, `foodrun_api`) use TD2 or JWT with passwords/tokens from a vault, rotated
- [ ] `sslmode=VERIFY-FULL` on every client
- [ ] BI users read views only; base tables are never granted to people
- [ ] Rights granted to roles, not users
- [ ] Profiles with password rules and spool limits on every user
- [ ] Access logging on denials and DDL; LogOnOffV reviewed weekly
- [ ] Unused users locked or dropped (check `DBC.UsersV` last logon)

**Official docs:** [Security Administration](https://docs.teradata.com/search/all?query=Security+Administration) · [TDGSS logon mechanisms](https://docs.teradata.com/search/all?query=logon+mechanism+TDGSS) · [Row-Level Security](https://docs.teradata.com/search/all?query=row+level+security+constraint) · [Access logging](https://docs.teradata.com/search/all?query=BEGIN+LOGGING) · [teradatasql driver options](https://github.com/Teradata/python-driver)

---

## J. Monitoring & Observability

### J.1 Overview — what to watch and where

| Question | Source | Section |
|---|---|---|
| Which queries are slow or costly? | DBQL (`DBC.QryLogV`) | J.2 |
| Who is logged on right now, what are they running? | `DBC.SessionInfoV`, Viewpoint Query Monitor | J.3, J.5 |
| Is any database out of space? Any table skewed? | `DBC.DiskSpaceV`, `DBC.TableSizeV` | J.3 |
| Which user burns the most CPU? | `DBC.AMPUsageV`, DBQL | J.3 |
| Is the system (CPU, I/O, AWTs) saturated? | ResUsage tables (SPMA, SVPR, SAWT) | J.4 |
| Are logons failing? | `DBC.LogOnOffV` | J.3 |
| Long-term trends | PDCR history tables | K.6 |

### J.2 DBQL — Database Query Log

DBQL is the most important monitoring tool in Teradata. It records each query: who ran it, when, CPU, I/O, spool, steps and (optionally) the SQL text and objects used.

```sql
-- Standard production logging for most users
BEGIN QUERY LOGGING WITH SQL, OBJECTS LIMIT SQLTEXT=0 ON ALL;

-- Detailed step logging for the ETL user only (more rows, use briefly)
BEGIN QUERY LOGGING WITH STEPINFO, EXPLAIN ON foodrun_etl;

-- Tactical app: thousands of tiny queries — summarise instead of logging each
BEGIN QUERY LOGGING LIMIT SUMMARY = 1, 5, 10 CPUTIME ON foodrun_api;

-- Log only queries above 100 CPU seconds in full, count the rest
BEGIN QUERY LOGGING LIMIT THRESHOLD = 100 CPUTIME ON foodrun_bi;

-- See what is turned on
SHOW QUERY LOGGING ON ALL;
SELECT * FROM DBC.DBQLRulesV;

-- Turn off
END QUERY LOGGING ON foodrun_etl;
```

> ⚠️ VERIFY — `LIMIT SUMMARY` units (seconds by default, `CPUTIME` = hundredths of a second in some releases, `IOCOUNT`, `ELAPSEDSEC`) and the `SQLTEXT=0` meaning (store none of the SQL in the main table; full text goes to `DBQLSqlTbl` when `WITH SQL` is set).

**Main DBQL views:**

| View | What it holds |
|---|---|
| `DBC.QryLogV` | One row per query: user, start/end, CPU, I/O, spool, error code, query band |
| `DBC.QryLogSQLV` | Full SQL text (when `WITH SQL`) |
| `DBC.QryLogObjectsV` | Databases, tables, columns, indexes used (when `WITH OBJECTS`) |
| `DBC.QryLogStepsV` | Per-step detail (when `WITH STEPINFO`) |
| `DBC.QryLogExplainV` | The plan (when `WITH EXPLAIN`) |
| `DBC.QryLogSummaryV` | Counts per bucket (when `LIMIT SUMMARY`) |

**Top 20 CPU queries yesterday:**

```sql
SELECT  TOP 20
        q.UserName,
        q.QueryBand,
        q.StartTime,
        q.AMPCPUTime,
        q.TotalIOCount,
        q.SpoolUsage / (1024*1024*1024) AS spool_gb,
        q.NumResultRows,
        CAST(q.AMPCPUTime / NULLIFZERO(q.MaxAMPCPUTime * q.NumOfActiveAMPs) AS DECIMAL(6,2)) AS cpu_parallel_eff,
        SUBSTR(s.SqlTextInfo, 1, 200) AS sql_start
FROM    DBC.QryLogV q
LEFT JOIN DBC.QryLogSQLV s
  ON    s.ProcID = q.ProcID AND s.QueryID = q.QueryID
WHERE   CAST(q.StartTime AS DATE) = CURRENT_DATE - 1
ORDER BY q.AMPCPUTime DESC;
```

`cpu_parallel_eff` near 1.0 means work was spread evenly across AMPs; near 0 means one AMP did most of it (skew — see N.13).

**Queries that failed:**

```sql
SELECT  UserName, ErrorCode, ErrorText, COUNT(*) AS n
FROM    DBC.QryLogV
WHERE   CAST(StartTime AS DATE) >= CURRENT_DATE - 1
AND     ErrorCode <> 0
GROUP BY 1, 2, 3
ORDER BY n DESC;
```

**By FoodRun app (uses the query band set in C.8):**

```sql
SELECT  GetQueryBandValue(QueryBand, 0, 'App') AS app,
        COUNT(*)            AS queries,
        SUM(AMPCPUTime)     AS cpu_sec,
        AVG(EXTRACT(SECOND FROM (FirstRespTime - StartTime))) AS avg_resp_sec
FROM    DBC.QryLogV
WHERE   CAST(StartTime AS DATE) = CURRENT_DATE - 1
GROUP BY 1
ORDER BY cpu_sec DESC;
```

> ⚠️ VERIFY — `GetQueryBandValue` argument order and the `avg_resp_sec` calculation (interval arithmetic on TIMESTAMP needs care; `(FirstRespTime - StartTime) SECOND(4)` is another form).

DBQL rows stay in memory caches and are flushed every `DBQLFlushRate` seconds (C.2), so the newest queries may not show for up to that long.

### J.3 Key DBC views

```sql
-- Space per database (J.3a)
SELECT  DatabaseName,
        SUM(CurrentPerm)/1e9 AS used_gb,
        SUM(MaxPerm)/1e9     AS max_gb,
        SUM(CurrentSpool)/1e9 AS spool_now_gb,
        SUM(PeakSpool)/1e9    AS spool_peak_gb
FROM    DBC.DiskSpaceV
WHERE   DatabaseName LIKE 'foodrun%'
GROUP BY 1;

-- Table skew (J.3b) — see F.2 for the full query
SELECT  DatabaseName, TableName,
        CAST(100 * (1 - AVG(CurrentPerm) / NULLIFZERO(MAX(CurrentPerm))) AS DECIMAL(5,1)) AS skew_pct
FROM    DBC.TableSizeV
WHERE   DatabaseName = 'foodrun'
GROUP BY 1, 2
HAVING  skew_pct > 20
ORDER BY skew_pct DESC;

-- CPU and I/O per user since the last reset (J.3c)
SELECT  UserName,
        SUM(CpuTime)  AS cpu_sec,
        SUM(DiskIO)   AS io_count
FROM    DBC.AMPUsageV
GROUP BY 1
ORDER BY cpu_sec DESC;

-- Sessions now (J.3d) — see D.2 for more
SELECT  UserName, COUNT(*) AS sessions
FROM    DBC.SessionInfoV
GROUP BY 1
ORDER BY sessions DESC;

-- Failed logons last 24 h (J.3e)
SELECT  UserName, Event, COUNT(*) AS n
FROM    DBC.LogOnOffV
WHERE   LogDate >= CURRENT_DATE - 1
AND     Event <> 'Logon'
GROUP BY 1, 2
ORDER BY n DESC;
```

> ⚠️ VERIFY — `DBC.AMPUsageV` counters keep growing until reset with `DBC.ClearAccounting` (or the PDCR job); use deltas, not raw values, for daily numbers.

### J.4 ResUsage — system-level metrics

ResUsage tables sample node and vproc metrics every logging period (often 600 s for history, 60 s for near-real-time ⚠️ VERIFY your site's setting).

| Table / view | Level | Key columns (examples) |
|---|---|---|
| `DBC.ResUsageSpma` (SPMA) | Node | CPU busy, I/O wait, memory, BYNET traffic |
| `DBC.ResUsageSvpr` (SVPR) | Vproc (AMP / PE) | CPU and I/O per AMP — spots hot AMPs |
| `DBC.ResUsageSawt` (SAWT) | AMP | AWTs in use, flow control events (N.15) |
| `DBC.ResUsageSps` (SPS) | Workload | CPU per workload definition (C.15) |
| `DBC.ResUsageSldv` (SLDV) | Logical device | Disk I/O and latency |

Turn tables on with the `ctl` / `dbscontrol` utility or Viewpoint (DBA task):

```text
ctl
  SCREEN RSS
  -- set "SPMA table logging" = on, "Logging rate" = 600
  WRITE
  QUIT
```

> ⚠️ VERIFY — the ctl screen names and options for ResUsage on your release. On VantageCloud these are managed for you (`Managed-service only`) and exposed through views and the console.

Node CPU over the last day:

```sql
SELECT  TheDate, TheTime, NodeID,
        CAST(100 * (CPUUServ + CPUUExec) / NULLIFZERO(CPUUServ + CPUUExec + CPUIoWait + CPUIdle) AS DECIMAL(5,1)) AS cpu_busy_pct
FROM    DBC.ResUsageSpma
WHERE   TheDate >= CURRENT_DATE - 1
ORDER BY TheDate, TheTime, NodeID;
```

> ⚠️ VERIFY — the CPU column names in SPMA (`CPUUServ`, `CPUUExec`, `CPUIoWait`, `CPUIdle`) for your release.

### J.5 Viewpoint (and the VantageCloud console)

**Teradata Viewpoint** (`Native (paid edition / license)` on-premises; the VantageCloud console provides similar views, `Managed-service only`) is the web UI DBAs use most.

| Portlet | Use it to |
|---|---|
| Query Monitor | See running queries, their state, CPU and skew; abort a runaway query |
| My Queries | Let a user see their own running queries |
| System Health | Red/amber/green for CPU, AWTs, flow control, space |
| Space Usage | Watch databases near their limits |
| Workload Monitor / Designer | View and change TASM/TIWM rules (C.15) |
| Lock Viewer | Find who blocks whom (N.6, N.16) |
| Rewind | Replay the system state at a past time |
| Alerts | Email/SNMP when a threshold is crossed |

### J.6 Alerts for FoodRun — starting thresholds

| Metric | Warning | Critical | Source |
|---|---|---|---|
| Node CPU busy | > 85 % for 15 min | > 95 % for 15 min | ResUsage SPMA / Viewpoint |
| AMP flow control events | Any in 5 min | Repeated over 15 min | ResUsage SAWT |
| Database PERM used (`foodrun`) | > 80 % | > 90 % | DiskSpaceV |
| System free space | < 25 % | < 15 % | DiskSpaceV on `DBC` |
| Table skew (top tables) | > 20 % | > 50 % | TableSizeV |
| Queries blocked > 5 min | Any | > 5 at once | Lock Viewer / DBQL `DelayTime` |
| Tactical response time (`App=foodrun_api`) | p95 > 1 s | p95 > 3 s | DBQL query band |
| Failed logons per user | > 5 / h | User locked | LogOnOffV |
| Error 2646 (spool) count | > 5 / h | > 50 / h | DBQL ErrorCode |
| DSA backup job | Ran late | Failed | DSA / Viewpoint |

These are starting points; tune after two weeks of baselines.

**External tools:** Prometheus exporters and Grafana dashboards for Teradata exist from the community (`External tool (OSS)`) ⚠️ VERIFY maintenance status; Datadog, Dynatrace and Splunk have Teradata integrations (`External tool (commercial)`).

**Official docs:** [Database Query Log](https://docs.teradata.com/search/all?query=Database+Query+Log+DBQL) · [Data Dictionary: DBC views](https://docs.teradata.com/search/all?query=Data+Dictionary+views) · [Resource Usage Macros and Tables](https://docs.teradata.com/search/all?query=Resource+Usage+Macros+and+Tables) · [Viewpoint User Guide](https://docs.teradata.com/search/all?query=Viewpoint+User+Guide)

---

## K. Maintenance & Administration

### K.1 Routine schedule for FoodRun

| Frequency | Task | How |
|---|---|---|
| Every load | Collect stats on changed tables (threshold-based) | `COLLECT STATISTICS ... USING THRESHOLD` (F.4) or AutoStats |
| Daily | Check failed jobs, space, skew, failed logons | J.3 queries, Viewpoint alerts |
| Daily | Incremental/cumulative backup of `foodrun` | DSA (K.2) |
| Daily | Move DBQL and ResUsage to history | PDCR (K.6) |
| Weekly | Full backup | DSA |
| Weekly | Review top CPU queries and unused objects | J.2, H.6 |
| Monthly | Drop/archive old partitions, add new ones | H.7, K.5 |
| Monthly | Check fragmentation, run PACKDISK if needed | Ferret (K.4) |
| Quarterly | Restore test of a backup to a test system | DSA |
| Quarterly | Review users, roles, password expiry | I.3, I.8 |
| Per release | Plan upgrades and test on a non-prod system | K.8 |

### K.2 Backup and restore with DSA

**Data Stream Architecture (DSA)** is Teradata's current backup tool (`Native (paid edition / license)` on-premises; VantageCloud includes managed backups, `Managed-service only`). It replaced the legacy **ARC / ARCMAIN** utility.

DSA pieces:

- **DSC (DSA Controller)** — the server that holds job definitions.
- **DSA ClientHandler / Media servers** — move data to the target.
- **Targets** — NetBackup, disk file systems, AWS S3, Azure Blob, GCS.
- **Viewpoint BAR portlet** or the **`dsc` command line** to define and run jobs.

```bash
# Example: run an existing backup job from the command line
dsc run_job -n foodrun_daily_backup

# Check its status
dsc job_status -n foodrun_daily_backup

# List saved backups (save sets)
dsc list_save_sets -n foodrun_daily_backup
```

> ⚠️ VERIFY — the exact `dsc` sub-command names and flags (`run_job`, `job_status`, `list_save_sets`, `-n`) in the DSA Command Line Reference for your DSA version. Jobs are usually created in the Viewpoint BAR portlet first, then exported to XML for version control.

**Backup types:**

| Type | What it saves | When |
|---|---|---|
| Full | All data of the selected objects | Weekly |
| Delta | Changes since the last backup of any type | Daily ⚠️ VERIFY naming |
| Cumulative | Changes since the last full | Daily, faster restore than chained deltas |
| Dictionary only | DDL, users, rights | Before every big change |

**Restore and copy:**

- **Restore** puts objects back on the same system.
- **Copy** puts them on a different system (e.g. prod → test) and can rename the database.
- **Table-level restore** is possible; you do not need to restore the whole database.

**Legacy ARC** (for old sites only):

```text
LOGON <host>/dbc,<password>;
ARCHIVE DATA TABLES (foodrun) ALL, RELEASE LOCK, FILE=ARCHIVE;
LOGOFF;
```

> ⚠️ Danger: test restores regularly. A backup that has never been restored is not a backup.

### K.3 CheckTable — data integrity check

CheckTable checks table headers, row hash order, index consistency and more. It runs from the **Database Console (DBW)** or `cnsterm`.

```text
check foodrun.orders at level two;
check foodrun at level one;
check all tables at level pendingop;
```

- **Level one / two / three** — more checks at each level, more time and locks.
- Run level one weekly on key tables; level two or three only when a problem is suspected or during maintenance windows.

> ⚠️ VERIFY — CheckTable lock behaviour per level (some levels take read locks that block writes) and whether `concurrent mode` is available on your release.

### K.4 Ferret — space and block maintenance

Ferret is a console utility for low-level disk work:

| Command | What it does | When |
|---|---|---|
| `SHOWSPACE` | Free and used cylinders | Monthly |
| `SHOWBLOCKS` | Block sizes per table | When tuning block size |
| `PACKDISK` | Packs cylinders to the `FreeSpacePercent` target (C.3) | When too many cylinders are partly empty |
| `SCANDISK` | Checks the file system for errors | After a crash or on support's advice |
| `COMPRESS` / `UNCOMPRESS` | Applies or removes BLC on a table ⚠️ VERIFY command name | After changing BLC settings (H.3) |

```text
start ferret
SHOWSPACE
SCOPE TABLE (foodrun.orders)
PACKDISK FREESPACEPERCENT = 10
```

> ⚠️ VERIFY — Ferret syntax and scope forms for your release. Normally the system runs mini-cylpacks by itself; manual PACKDISK is rare.

> ⚠️ Danger: SCANDISK and PACKDISK on all tables can run for hours and add I/O. Schedule them in maintenance windows and only when support or a clear metric asks for it.

### K.5 Statistics and partition maintenance

```sql
-- Refresh all existing stats on a table (only re-collects what is stale when THRESHOLD is set)
COLLECT STATISTICS ON foodrun.orders;

-- See when stats were last collected
SELECT  DatabaseName, TableName, ColumnName, LastCollectTimeStamp, RowCount
FROM    DBC.StatsV
WHERE   DatabaseName = 'foodrun'
ORDER BY LastCollectTimeStamp;

-- Add next year's partitions to orders
ALTER TABLE foodrun.orders
  MODIFY PRIMARY INDEX
  ADD RANGE BETWEEN DATE '2031-01-01' AND DATE '2031-12-31' EACH INTERVAL '1' MONTH;
```

> ⚠️ VERIFY — `DBC.StatsV` column names, and the ADD RANGE syntax for the `RANGE_N` in B.8 (it ends at 2030; plan to extend before then).

### K.6 PDCR — Performance Data Collection and Reporting

PDCR is a Teradata-supplied set of databases, tables and jobs that copy DBQL, ResUsage and other logs from the fast DBC tables into **history tables** each day, then purge DBC. It gives months or years of trends without filling DBC space.

- Installed by Teradata or the DBA team (`Native (paid edition / license)` ⚠️ VERIFY: often bundled with support contracts).
- Databases usually named `PDCRDATA`, `PDCRINFO`.
- Typical retention: 13 months of DBQL detail, longer for summaries.

If you do not have PDCR, write a daily job:

```sql
INSERT INTO foodrun_dba.qrylog_hist
SELECT * FROM DBC.DBQLogTbl WHERE CAST(StartTime AS DATE) = CURRENT_DATE - 1;
```

### K.7 Purging DBC logs

DBC logs grow forever unless cleaned. Purge only after copying to history (K.6).

```sql
-- DBQL (after moving to history)
DELETE FROM DBC.DBQLogTbl     WHERE CAST(StartTime AS DATE) < CURRENT_DATE - 7;
DELETE FROM DBC.DBQLSqlTbl    WHERE CAST(CollectTimeStamp AS DATE) < CURRENT_DATE - 7;
DELETE FROM DBC.DBQLObjTbl    WHERE CAST(CollectTimeStamp AS DATE) < CURRENT_DATE - 7;

-- Logon/logoff and access log history
DELETE FROM DBC.EventLog      WHERE LogDate < CURRENT_DATE - 90;
DELETE FROM DBC.AccLogTbl     WHERE LogDate < CURRENT_DATE - 90;
```

> ⚠️ VERIFY — table names and date columns, and use the supplied macros where they exist (e.g. `DBC.DelEventLog` ⚠️ VERIFY). Some DBC tables require `dbc` or special rights to delete from.

> ⚠️ Danger: deleting from DBC tables is permanent and some are needed for audit. Confirm retention rules with security/compliance first.

### K.8 Upgrades

- **On-premises:** Teradata Customer Services usually performs major upgrades (e.g. 17.20 → 20.00). You plan the window and test.
- **VantageCloud:** upgrades are scheduled by Teradata (`Managed-service only`); you choose maintenance windows in the console ⚠️ VERIFY.

Before an upgrade:

- [ ] Read the release notes for changed defaults and removed features
- [ ] Back up DBC (dictionary) and user data with DSA
- [ ] Capture baseline: top 100 queries from DBQL with CPU and elapsed time
- [ ] Upgrade a test system first and re-run the baseline
- [ ] Check client drivers (teradatasql, JDBC, ODBC, TTU) are supported on the new release
- [ ] Re-collect stats on key tables after the upgrade if the optimizer changed

**Official docs:** [Data Stream Architecture](https://docs.teradata.com/search/all?query=Data+Stream+Architecture+DSA) · [Utilities: CheckTable, Ferret](https://docs.teradata.com/search/all?query=CheckTable+Ferret+utilities) · [PDCR](https://docs.teradata.com/search/all?query=PDCR+Performance+Data+Collection) · [Database Administration](https://docs.teradata.com/search/all?query=Database+Administration)

---

## L. Extensions, Plugins & Ecosystem

Teradata has no "extension" system like PostgreSQL. Its ecosystem is a set of **client tools, drivers, utilities and add-on products**. The table lists the ones a FoodRun data engineer is most likely to meet.

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| **BTEQ** | Client utility | Run SQL scripts and reports from the shell | Teradata Tools and Utilities (TTU) package | `Native` (free download with TTU) | All supported releases | Teradata |
| **TPT (Teradata Parallel Transporter)** | Load / unload | Fast parallel load (Load, Update, Stream, Export operators) | TTU package | `Native` (free download with TTU) ⚠️ VERIFY | All supported releases | Teradata |
| **FastLoad / MultiLoad / FastExport / TPump** | Legacy load utilities | Older stand-alone load tools; TPT replaces them | TTU package | `Native` | Still shipped ⚠️ VERIFY deprecation status | Teradata |
| **teradatasql** | Python driver | DB-API 2.0 driver; wheel with a bundled native (Go) library, no ODBC needed | `pip install teradatasql` | `External tool (commercial)` — free download, proprietary Teradata License Agreement | Python 3.7+ (64-bit), database 16.20+ | Teradata |
| **teradataml** | Python analytics | Pandas-like DataFrames that push work into Vantage, plus ClearScape functions | `pip install teradataml` | `External tool (commercial)` — free, proprietary Teradata licence | Python 3.8+, SQLAlchemy 2.0+, teradatasql 20.0.0.26+; database 17.10+ ⚠️ VERIFY in the teradataml release notes on PyPI | Teradata |
| **teradatasqlalchemy** | Python ORM dialect | SQLAlchemy dialect on top of teradatasql | `pip install teradatasqlalchemy` | `External tool (commercial)` — free, proprietary Teradata licence | SQLAlchemy 1.4 / 2.x | Teradata |
| **Teradata JDBC Driver** | Java driver | JDBC Type 4 driver (`terajdbc.jar`; 17.20 and older: `terajdbc4.jar`) | Maven Central `com.teradata.jdbc:terajdbc` | Free download (Teradata Generic Download License) | Java 8+ ⚠️ VERIFY in the release notes at github.com/Teradata/jdbc-driver | Teradata |
| **Teradata ODBC Driver** | ODBC driver | For BI tools, Excel, Power BI | TTU package or standalone download | Free download | Windows, Linux, macOS | Teradata |
| **dbt-teradata** | Transformation | dbt adapter for building models in Vantage | `pip install dbt-teradata` | `External tool (OSS)` — Apache 2.0 | dbt-core 1.12+ (installed separately since 1.8); Python 3.10–3.14 | Teradata |
| **apache-airflow-providers-teradata** | Orchestration | Airflow hooks and operators (`TeradataOperator`, S3/Azure transfer) | `pip install apache-airflow-providers-teradata` | `External tool (OSS)` — Apache 2.0 | Airflow 2.x | Apache Airflow community |
| **Teradata Studio / Studio Express** | IDE | SQL editor, object browser, data transfer | Download from Teradata Downloads | Free | Windows, macOS, Linux | Teradata |
| **Teradata VS Code extension** | IDE | "Teradata SQL" extension: connect and run SQL from VS Code | VS Code Marketplace | Free | VS Code | Teradata |
| **Viewpoint** | Monitoring / admin UI | Query monitor, workload management, alerts (J.5) | Appliance / VM from Teradata | `Native (paid edition / license)` | On-premises; cloud uses console | Teradata |
| **DSA** | Backup / restore | Backup to NetBackup, disk, S3, Azure, GCS (K.2) | Teradata-installed | `Native (paid edition / license)` | 16.x+ | Teradata |
| **Data Mover** | Data copy | Copy tables between Teradata systems (prod → DR, prod → test) | Teradata-installed | `Native (paid edition / license)` | Same or newer target release | Teradata |
| **QueryGrid** | Data federation | Query Hive, Spark, Presto/Trino, Oracle, other Teradata systems from SQL | Teradata-installed connectors | `Native (paid edition / license)` | Connector-specific | Teradata |
| **NOS (Native Object Store)** | Data lake access | `READ_NOS`, `WRITE_NOS`, foreign tables on S3/Azure/GCS (H.4) | Built in | `Native` (Vantage 17.0+) ⚠️ VERIFY edition | Vantage 17.0+ | Teradata |
| **ClearScape Analytics** | In-database analytics / ML | 100+ functions: `TD_` statistical, ML, time series, BYOM model scoring | Built in to Vantage | `Native` / `Native (paid edition / license)` for some features ⚠️ VERIFY | Vantage 17.20+ | Teradata |
| **Vantage Analytics Library (VAL)** | Analytics | Older descriptive stats and modelling functions | Installed in `val` database | `Native` ⚠️ VERIFY | Vantage | Teradata |
| **Unity** | High availability | Routes sessions and keeps multiple systems in sync | Teradata-installed | `Native (paid edition / license)` | On-premises | Teradata |
| **Protegrity / Voltage** | Data protection | Column tokenisation and encryption UDFs | Vendor installer | `External tool (commercial)` | Vendor matrix | Protegrity / OpenText |

**FoodRun picks (starting point):**

- **Loading:** TPT for big batch files; `teradatasql` + `executemany` with `fastload` escape for medium Python loads; NOS for files already in S3.
- **Transformation:** dbt-teradata models that build `foodrun` marts from `foodrun_stage`.
- **Orchestration:** Airflow with `apache-airflow-providers-teradata`.
- **Analytics:** teradataml for data scientists so data stays in Vantage.

```python
# teradatasql: fast bulk insert using the FastLoad protocol
import teradatasql

with teradatasql.connect(host="<host>", user="foodrun_etl", password="<password>") as con:
    con.autocommit = False  # FastLoad needs auto-commit off
    with con.cursor() as cur:
        cur.executemany(
            "{fn teradata_require_fastload}INSERT INTO foodrun_stage.orders_load VALUES (?, ?, ?, ?, ?)",
            rows,  # list of tuples
        )
        con.commit()
```

> **FastLoad through teradatasql** (from the driver README): it loads only into an empty permanent table, so load a staging table first. Turn auto-commit off before the load (`con.autocommit = False`). Use `{fn teradata_try_fastload}` (falls back to normal inserts when FastLoad can't be used) or `{fn teradata_require_fastload}` (fails instead). After the load, read problems with `{fn teradata_nativesql}{fn teradata_get_errors}` and `{fn teradata_nativesql}{fn teradata_get_warnings}`. It pays off from roughly 100,000 rows. It cannot load duplicate rows into a MULTISET table that has a primary index. The classic FastLoad rule (no secondary indexes on the target) is from the FastLoad utility reference, ⚠️ VERIFY it there for your release.

```yaml
# dbt profiles.yml for FoodRun
foodrun:
  target: dev
  outputs:
    dev:
      type: teradata
      host: <host>
      user: foodrun_etl
      password: "{{ env_var('TD_PASSWORD') }}"
      schema: foodrun_dev
      tmode: ANSI
      logmech: TD2
      threads: 4
```

**Official docs:** [Teradata Tools and Utilities](https://docs.teradata.com/search/all?query=Teradata+Tools+and+Utilities) · [Teradata Parallel Transporter](https://docs.teradata.com/search/all?query=Teradata+Parallel+Transporter) · [teradatasql](https://github.com/Teradata/python-driver) · [dbt-teradata](https://github.com/Teradata/dbt-teradata) · [Airflow Teradata provider](https://airflow.apache.org/docs/apache-airflow-providers-teradata/stable/index.html) · [ClearScape Analytics](https://docs.teradata.com/search/all?query=ClearScape+Analytics)

---

## M. Workload Profiles (Production-Ready Configurations)

Each profile is a **starting point**. Validate it with load tests and a few weeks of DBQL data before treating it as final. Teradata sizing is mostly about **nodes, AMPs and workload rules**, not memory knobs — many DBS Control fields are best left at defaults unless Teradata support recommends a change.

> ⚠️ VERIFY — every numeric value below against your release, your platform (on-premises, VantageCloud Lake, VantageCloud Enterprise) and support guidance.

### M.1 Local dev (ClearScape Analytics Experience / Vantage Express)

**Assumptions:** one developer, Vantage Express VM (or the free ClearScape Analytics Experience cloud environment), small FoodRun sample (< 10 GB).

```sql
CREATE DATABASE foodrun_dev FROM dbc AS PERM = 5e9, SPOOL = 5e9;
CREATE USER dev_user FROM foodrun_dev AS PASSWORD = "<password>", PERM = 0, SPOOL = 2e9;
BEGIN QUERY LOGGING WITH SQL, OBJECTS ON ALL;   -- full logging is fine at this size
```

- **What changed:** generous spool; full DBQL so you can learn from it; no workload rules.
- **Trade-offs:** VM has 2–4 AMPs, so skew and parallel behaviour look different from production. Not for performance tests.

### M.2 Small production

**Assumptions:** 1–4 nodes or a small VantageCloud instance; < 5 TB; 50–100 users; one nightly ETL.

| Area | Setting |
|---|---|
| Spool per user | BI 200 GB, ETL 500 GB, ad hoc 100 GB (profiles `p_bi`, `p_etl`) |
| Workloads | Tactical / BI / ETL / Adhoc (C.15) with simple throttles |
| Throttle | Adhoc max 5 concurrent; ETL max 4 |
| DBQL | `WITH SQL, OBJECTS` on all; `LIMIT SUMMARY` on tactical user |
| Stats | Collect after each load with `USING THRESHOLD 10 PERCENT` |
| Backup | DSA weekly full, daily cumulative |

- **What changed:** basic throttles and spool limits stop one bad query from hurting all.
- **Trade-offs:** little room for growth; one big ad hoc query can still use most CPU without priority tiers.

### M.3 Medium production

**Assumptions:** 8–20 nodes; 10–100 TB; 300+ users; several ETL streams; dashboards.

| Area | Setting |
|---|---|
| Workload management | Full TASM (or TIWM) with tiers: Tactical tier, SLG tier for BI and ETL, Timeshare for ad hoc |
| Throttles | Per workload (H.5); a system throttle on queries over 10 000 CPU sec estimate |
| Exceptions | Abort ad hoc queries with CPU skew > 50 % after 600 CPU sec ⚠️ VERIFY exception options |
| Partitioning | Monthly PPI on all fact tables; MLPPI where a second filter (city) is common |
| Compression | MVC on all large tables; BLC on cold history |
| PDCR | On; 13 months DBQL detail |

- **What changed:** priority tiers and exceptions protect dashboards from ad hoc work.
- **Trade-offs:** more rules to maintain; rule changes need testing.

### M.4 High-throughput (many short queries — FoodRun API)

**Assumptions:** `foodrun_api` sends thousands of single-row lookups per second by `order_id`.

| Area | Setting |
|---|---|
| Access path | Every API query uses the PI (`WHERE order_id = ?`) → single-AMP, one-row read |
| Workload | WD-Tactical in the Tactical tier, with a tactical exception (demote if > 2 CPU sec per node) |
| Sessions | Connection pool in the app (e.g. 20–50 sessions) — reuse sessions, do not log on per request |
| Request cache | Use parameterised SQL so plans are reused |
| DBQL | `LIMIT SUMMARY` for `foodrun_api` (J.2) |
| Profile | `p_tactical` with small spool (5 GB) |

- **What changed:** single-AMP access, reuse of plans and sessions.
- **Trade-offs:** any API query that misses the PI becomes an all-AMP scan and harms everyone. Check DBQL for `NumOfActiveAMPs > 1` in this workload.

### M.5 Read-heavy (BI dashboards)

**Assumptions:** 200 analysts, Power BI/Tableau refreshing every 15 min, mostly aggregates by day and city.

| Area | Setting |
|---|---|
| Summary data | Aggregate join index (`foodrun.ji_daily_revenue`) or a nightly summary table |
| Stats | Full stats on all join and filter columns |
| PPI | Dashboards filter by date → partition elimination |
| Workload | WD-BI with SLG target (e.g. 90 % under 10 s); throttle refresh-heavy service accounts |
| Caching | Use BI tool extracts for heavy, slow-changing dashboards |

- **What changed:** pre-aggregation and partition elimination cut CPU per refresh.
- **Trade-offs:** join indexes slow loads and take space; summary tables need refresh logic.

### M.6 Write-heavy (continuous loads)

**Assumptions:** orders and delivery events arrive every minute from Kafka; nightly bulk loads too.

| Area | Setting |
|---|---|
| Micro-batch | Land files every 1–5 min, load with TPT Stream/Update operator or `teradatasql` batches into staging, then `MERGE` |
| Staging tables | `NO PRIMARY INDEX` (NoPI) for fastest landing ⚠️ VERIFY suitability per load pattern |
| Target | MERGE into PI tables; avoid many secondary indexes and join indexes on hot targets |
| Stats | Threshold-based, not after every micro-batch |
| Workload | WD-ETL with its own throttle so loads queue instead of piling up |
| Locks | Use `LOCKING ROW FOR ACCESS` in readers; keep load transactions short |

- **What changed:** staged micro-batches and fewer indexes on hot tables.
- **Trade-offs:** data is a few minutes behind; NoPI tables need redistribution when joined.

### M.7 Analytics (data science, large scans)

**Assumptions:** data scientists run teradataml and ClearScape functions on 2+ years of orders.

| Area | Setting |
|---|---|
| Spool | Larger spool in a dedicated profile (e.g. 2 TB) |
| Workload | WD-Analytics in a lower tier or Timeshare "Low"; run heavy jobs off-peak |
| Data | Columnar (column-partitioned) copies of wide fact tables for scan-heavy work |
| Lake | VantageCloud Lake: separate compute group with autoscale (C.14), so analytics never touches BI compute |
| Lake data | Read history from object storage with NOS instead of keeping it all in block storage |

- **What changed:** isolation of heavy scans by tier or compute group.
- **Trade-offs:** columnar tables are slow for single-row access and updates; extra compute groups cost money.

**Official docs:** [Workload Management (TASM/TIWM)](https://docs.teradata.com/search/all?query=Workload+Management+TASM) · [Compute groups (VantageCloud Lake)](https://docs.teradata.com/search/all?query=compute+groups+VantageCloud+Lake) · [Column partitioning](https://docs.teradata.com/search/all?query=column+partitioning) · [Database Design](https://docs.teradata.com/search/all?query=Database+Design)

---

## N. Troubleshooting & Anti-Patterns

Each issue follows the same shape: **Symptom → Diagnose → Root causes → Fix → Prevent.**

### N.1 Connection (session) exhaustion

- **Symptom:** new logons fail or hang; error 3134 or "too many sessions" ⚠️ VERIFY error code; apps time out at connect.
- **Diagnose:**
  ```sql
  SELECT UserName, ClientProgramName, COUNT(*) AS sessions
  FROM   DBC.SessionInfoV GROUP BY 1, 2 ORDER BY 3 DESC;
  ```
  Each PE handles a limited number of sessions (often 120 per PE ⚠️ VERIFY), so total sessions = PEs × limit.
- **Root causes:** apps open a session per request; pools sized too large; sessions left open by notebooks.
- **Fix:** abort idle sessions (Viewpoint or `SELECT SYSLIB.AbortSessions(...)` ⚠️ VERIFY function); fix the app to use a pool.
- **Prevent:** pool sizes per app; `MaxLogonAttempts` and session limits per profile/workload; alert on sessions > 80 % of capacity.

### N.2 High CPU

- **Symptom:** node CPU > 95 % for long periods; all queries slow; Viewpoint red.
- **Diagnose:** top CPU queries in DBQL (J.2); CPU per workload in ResUsage SPS (J.4); Query Monitor for running ones.
- **Root causes:** product joins (N.17), missing stats, skew (N.13), too many concurrent ad hoc queries, heavy ClearScape jobs during peak.
- **Fix:** abort or demote the top offender; collect stats; rewrite the query.
- **Prevent:** throttles and exceptions (H.5, M.3); review top 20 CPU queries weekly.

### N.3 High memory

- **Symptom:** FSG cache hit rates drop, more physical I/O; out-of-memory errors in UDFs or big hash joins; in Lake, compute group restarts ⚠️ VERIFY.
- **Diagnose:** ResUsage SPMA memory columns; DBQL for queries with huge spool; check UDF/Script Table Operator use.
- **Root causes:** many large hash joins at once; Python/R scripts in Script Table Operator using too much memory; too many concurrent queries.
- **Fix:** throttle concurrency; reduce rows before joins; limit script memory.
- **Prevent:** keep DBS memory settings at Teradata-recommended values; never raise per-AMP memory without support.

### N.4 Disk saturation (space or I/O)

- **Symptom:** error 2644 "no more room in database" ⚠️ VERIFY; I/O wait high; loads fail.
- **Diagnose:** `DBC.DiskSpaceV` (J.3a); ResUsage SLDV for I/O latency; `DBC.TableSizeV` for the biggest tables.
- **Root causes:** history never purged; no compression; temporary tables left behind; one skewed table filling one AMP (a database is "full" when **any** AMP hits its share).
- **Fix:** drop old partitions (H.7), apply MVC/BLC (H.2–H.3), give more PERM from a parent.
- **Prevent:** alerts at 80/90 % (J.6); retention rules; regular skew checks.

### N.5 Slow queries

- **Symptom:** a report that took 2 min now takes 30 min.
- **Diagnose:**
  ```sql
  EXPLAIN SELECT ...;               -- look for "product join", "all-AMP retrieve", "low confidence", "redistributed by hash"
  DIAGNOSTIC HELPSTATS ON FOR SESSION;
  EXPLAIN SELECT ...;               -- now ends with recommended COLLECT STATISTICS statements
  ```
  Compare DBQL rows for the query over time (CPU, I/O, spool, `NumOfActiveAMPs`).
- **Root causes:** stale or missing stats; data growth; partition elimination lost (function on the partition column); plan change after upgrade.
- **Fix:** collect the recommended stats; rewrite so partition column is filtered directly (`order_ts >= DATE '2026-01-01'`, not `EXTRACT(YEAR FROM order_ts) = 2026`).
- **Prevent:** stats schedule (K.5); DBQL baseline of key reports; check plans before releases.

### N.6 Lock contention (blocking)

- **Symptom:** queries "delayed" or blocked for minutes; ETL waits on BI or BI waits on ETL.
- **Diagnose:** Viewpoint Lock Viewer; `showlocks` / Lock Display utility; DBQL `DelayTime` and `WDDelayTime` ⚠️ VERIFY columns.
- **Root causes:** readers use default READ locks on tables that ETL writes (WRITE lock waits for them, then new readers queue behind it); long transactions; DDL during business hours.
- **Fix:** add `LOCKING ROW FOR ACCESS` to BI views (B.10 view `foodrun_views.orders_v` already does this); abort the long blocker.
- **Prevent:** all BI access through ACCESS-lock views; DDL only in maintenance windows; short ETL transactions.

### N.7 Replication lag (DR / dual systems)

- **Symptom:** the DR or second system is hours behind; reports differ between systems.
- **Diagnose:** Data Mover / Unity job history; compare `MAX(updated_ts)` in both systems.
- **Root causes:** network limits; copy jobs scheduled after the load window ran over; huge full-table copies instead of incremental.
- **Fix:** switch to incremental (partition-based) copies; give copy jobs their own workload.
- **Prevent:** monitor lag as a metric (J.6); copy only changed partitions.

> Teradata has no built-in streaming replica like PostgreSQL; "replication" here means Data Mover, Unity, DSA copy or custom jobs. ⚠️ VERIFY options on VantageCloud (managed DR).

### N.8 Cache misses (request cache and FSG cache)

- **Symptom:** high parsing CPU on PEs; many short identical queries but each is parsed again; more physical reads than expected.
- **Diagnose:** DBQL `ParserCPUTime` vs `AMPCPUTime`; `CacheFlag` column ⚠️ VERIFY; ResUsage cache hit rates.
- **Root causes:** apps send literals instead of parameters (`WHERE order_id = 1001` instead of `?`); many full scans flushing cache.
- **Fix:** parameterise queries in drivers; use PI access for tactical queries.
- **Prevent:** code review rule: no string-built SQL in apps.

### N.9 Connection (session) leaks

- **Symptom:** session count for one app grows all day until N.1 happens.
- **Diagnose:** `DBC.SessionInfoV` grouped by `ClientProgramName` and `LogonTime`; many old idle sessions.
- **Root causes:** code that does not close connections on errors; notebooks left open.
- **Fix:** use `with teradatasql.connect(...)` blocks; abort idle sessions older than N hours.
- **Prevent:** idle session timeout ⚠️ VERIFY setting name per release/profile; pools with max-age.

### N.10 Excessive indexing

- **Symptom:** loads slow; space high; many secondary indexes or join indexes that DBQL shows nobody uses.
- **Diagnose:** H.6 query on `DBC.QryLogObjectsV` for index use; `HELP INDEX foodrun.orders;`
- **Root causes:** indexes added "just in case"; old reports retired but their JIs kept.
- **Fix:** drop unused SIs and JIs (H.6) after confirming with 30+ days of DBQL OBJECTS data.
- **Prevent:** each new index needs an owner and a reason; review quarterly.

### N.11 Poor partitioning

- **Symptom:** queries filtered by date still scan every row; or too many tiny partitions hurt performance.
- **Diagnose:** `EXPLAIN` — look for "a single partition" / "n partitions" vs "all-rows scan"; `SELECT PARTITION, COUNT(*) FROM foodrun.orders GROUP BY 1;`
- **Root causes:** partition column not in WHERE; function wrapping the column; daily partitions over 20 years; PI not related to how data is joined.
- **Fix:** rewrite filters; repartition with `ALTER TABLE ... MODIFY PRIMARY INDEX` on an empty table or by copy (INSERT-SELECT into new table) — ⚠️ VERIFY what ALTER allows on populated tables.
- **Prevent:** partition on the column used in most filters; monthly is a common grain for FoodRun-sized facts.

### N.12 Unnecessary background jobs

- **Symptom:** CPU or I/O busy at quiet times; maintenance work collides with ETL.
- **Diagnose:** DBQL by user for DBA/service accounts; check AutoStats, PDCR, DSA, CheckTable schedules.
- **Root causes:** stats collected on every table nightly regardless of change; overlapping backup and loads; old cron jobs nobody owns.
- **Fix:** use `USING THRESHOLD` stats; move backups outside the load window; remove orphan jobs.
- **Prevent:** a single maintenance calendar (K.1).

### N.13 Skew and hot AMPs (Teradata-specific)

- **Symptom:** a query runs on all AMPs but takes as long as one AMP doing everything; one AMP's disk fills first (N.4).
- **Diagnose:**
  ```sql
  -- Distribution of the current PI values
  SELECT HASHAMP(HASHBUCKET(HASHROW(customer_id))) AS amp_no, COUNT(*) AS n
  FROM   foodrun.orders GROUP BY 1 ORDER BY 2 DESC;
  ```
  Table skew (J.3b); DBQL `cpu_parallel_eff` (J.2); ResUsage SVPR per AMP.
- **Root causes:** PI on a low-cardinality or lumpy column (e.g. `city_id`, `status`); NULL-heavy join columns redistributing to one AMP; a few "whale" customers.
- **Fix:** choose a PI with many distinct, evenly spread values (FoodRun uses `order_id`); for join skew use partial redistribution (PRPD) — let the optimizer do it by collecting stats with skewed values ⚠️ VERIFY.
- **Prevent:** run the hash distribution query before choosing a PI (B.4).

### N.14 Spool space exhaustion (error 2646)

- **Symptom:** `2646: No more spool space in <user>`.
- **Diagnose:** DBQL `SpoolUsage` for the failing query; `EXPLAIN` for product joins or huge redistributions; `DBC.DiskSpaceV` `PeakSpool`.
- **Root causes:** missing join condition; skewed intermediate data (spool limit is per AMP, so one hot AMP fails the whole query); the query really needs more spool.
- **Fix:** fix the query first; only then raise spool in the profile.
- **Prevent:** do not "fix" 2646 by giving everyone huge spool — spool limits are a safety net.

> ⚠️ Danger: setting spool to the whole system for ad hoc users removes the only guard against runaway queries filling every AMP.

### N.15 AWT exhaustion and flow control

- **Symptom:** everything pauses; Viewpoint shows "flow control"; even tiny queries wait.
- **Diagnose:** ResUsage SAWT (`FlowControlled`, AWTs in use ⚠️ VERIFY columns); Viewpoint System Health.
- **Root causes:** too many concurrent queries each needing AWTs (AMP worker tasks) on every AMP; big loads plus big reports at the same time.
- **Fix:** reduce concurrency with throttles; let reserved AWTs for tactical work protect the API (TASM reserves ⚠️ VERIFY).
- **Prevent:** system and workload throttles (H.5); avoid raising the AWT count without Teradata support.

### N.16 Deadlocks (error 2631)

- **Symptom:** `2631: Transaction ABORTed due to deadlock`.
- **Diagnose:** DBQL rows with `ErrorCode = 2631`; check which jobs ran together.
- **Root causes:** two jobs lock the same tables in opposite order; row-hash locks upgraded from READ to WRITE in the same transaction; DDL plus DML.
- **Fix:** retry the transaction (drivers can catch 2631); use `LOCKING ... FOR WRITE` at the start when you will update.
- **Prevent:** always lock tables in the same order across jobs; keep transactions short; use MERGE instead of SELECT-then-UPDATE.

### N.17 Product joins from missing statistics or join conditions

- **Symptom:** huge spool and CPU; EXPLAIN says "joined using a product join" with a big row estimate.
- **Diagnose:** `EXPLAIN` — product join plus "low confidence" or "no confidence"; `DIAGNOSTIC HELPSTATS`.
- **Root causes:** a missing `ON` predicate (or a typo joining a column to itself); no stats so the optimizer thinks a table is tiny; OR conditions in joins.
- **Fix:** add the join condition; collect stats on join columns; split OR joins into UNION ALL.
- **Prevent:** lint SQL for missing joins; stats on all PI and join columns.

### N.18 Anti-patterns

| Anti-pattern | Why it hurts | Do this instead |
|---|---|---|
| PI on a low-cardinality column (`status`, `city_id`) | Skew, hot AMPs, spool errors | PI on a high-cardinality key (`order_id`) |
| `SELECT *` from wide fact tables in dashboards | Reads every column and spool | Select needed columns; use summary tables |
| Function on the partition column in WHERE | Loses partition elimination | Filter the raw column with ranges |
| No statistics, or stats never refreshed | Bad plans, product joins | Threshold-based stats after loads |
| Readers without `LOCKING ROW FOR ACCESS` | Block or wait on ETL | ACCESS-lock views for BI |
| Many singleton INSERTs from apps | Slow, high parsing overhead | Batch inserts, TPT, FastLoad protocol |
| Huge spool given "to stop 2646 errors" | Runaway queries fill the system | Fix the query; keep sensible spool |
| SET tables for big loads where duplicates cannot occur | Duplicate-row checks cost CPU | MULTISET tables (B.3) |
| Logging every tactical query in full DBQL | DBQL grows huge | `LIMIT SUMMARY` for tactical users |
| Unused secondary/join indexes kept forever | Slower loads, wasted space | Review with DBQL OBJECTS, drop |
| Using `dbc` user for apps or ETL | Full rights, no audit separation | Dedicated users and roles (I.2–I.3) |
| Copying all data out to Python for analysis | Slow, data leaves governance | teradataml / ClearScape in-database |
| DDL during business hours | Locks and plan changes | Maintenance windows |

**Official docs:** [Messages (error codes)](https://docs.teradata.com/search/all?query=Teradata+Database+Messages) · [SQL Request and Transaction Processing](https://docs.teradata.com/search/all?query=SQL+Request+and+Transaction+Processing) · [EXPLAIN and DIAGNOSTIC HELPSTATS](https://docs.teradata.com/search/all?query=DIAGNOSTIC+HELPSTATS) · [Workload Management](https://docs.teradata.com/search/all?query=Workload+Management+flow+control)

---

## O. Quick Reference & Checklists

### O.1 Admin commands you will type most often

| Task | Command (BTEQ / SQL) |
|---|---|
| Log on (BTEQ) | `.LOGON <host>/<user>,<password>` · `.LOGMECH LDAP` before it for LDAP |
| Who am I / which DB | `SELECT USER, DATABASE, SESSION;` |
| List tables in a DB | `HELP DATABASE foodrun;` |
| Table / view DDL | `SHOW TABLE foodrun.orders;` · `SHOW VIEW foodrun_views.orders_v;` |
| Column list | `HELP TABLE foodrun.orders;` |
| Plan of a query | `EXPLAIN SELECT ...;` |
| Missing stats hints | `DIAGNOSTIC HELPSTATS ON FOR SESSION;` then `EXPLAIN ...` |
| Collect stats | `COLLECT STATISTICS COLUMN (order_ts) ON foodrun.orders;` |
| Show stats | `HELP STATISTICS foodrun.orders;` |
| Space per database | `SELECT DatabaseName, SUM(CurrentPerm)/1e9 AS perm_gb, SUM(MaxPerm)/1e9 AS max_gb FROM DBC.DiskSpaceV GROUP BY 1 ORDER BY 2 DESC;` |
| Give more space | `MODIFY DATABASE foodrun AS PERM = <bytes>;` |
| Active sessions | `SELECT UserName, SessionNo, LogonSource FROM DBC.SessionInfoV;` |
| Abort a session | `SELECT SYSLIB.AbortSessions(1, '<user>', <session_no>, 'Y', 'Y');` ⚠️ VERIFY (function name / args per release) |
| Locks blocking me | Viewpoint **Lock Viewer**, or `showlocks` utility from Database Window ⚠️ VERIFY |
| Turn query logging on | `BEGIN QUERY LOGGING WITH SQL, OBJECTS LIMIT SQLTEXT=0 ON ALL;` |
| Turn query logging off | `END QUERY LOGGING ON ALL;` |
| Grant read to a role | `GRANT SELECT ON foodrun_views TO foodrun_read;` |
| Who has what | `SELECT * FROM DBC.AllRightsV WHERE DatabaseName = 'foodrun';` |
| Backup job (DSA) | `dsc run_job -n <job_name>` · `dsc job_status -n <job_name>` |
| Table check | `checktable` → `CHECK foodrun.orders AT LEVEL ONE;` |

### O.2 Top 20 parameters / knobs

Teradata has few "postgresql.conf"-style knobs. Most tuning is done with **DBS Control** fields, **user / profile** settings, **TASM workloads** and **table design**. Change DBS Control only with your DBA team or Teradata support.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Primary Index choice (table DDL) | Spreads rows across AMPs | column(s) | First column if not given (20.00) ⚠️ VERIFY | High-cardinality join key, e.g. `order_id` | Table (rebuild) | Skew, join speed | Skew factor > ~10 % | Wrong PI = hot AMP |
| `PARTITION BY RANGE_N` | Lets queries skip partitions | ranges | None | Monthly on `order_ts` | Table | Scan cost, load speed | Big tables filtered by date | More partitions = more overhead on PI access |
| `SPOOL` (user / profile) | Max work space per user | bytes | Parent's spool ⚠️ VERIFY | BI: 10–20 % of system spool | User / profile, next request | Runaway queries | Error 2646 seen often | Too high lets one query hurt everyone |
| `TEMPORARY` (user / profile) | Space for global temp tables | bytes | Parent's ⚠️ VERIFY | Size of biggest GTT × 2 | User / profile | ETL using GTTs | ETL fails on temp space | Takes space from parent |
| `PERM` (database) | Max permanent space | bytes | Set at CREATE | Data size × 1.3 | Database, immediate | Loads fail when full | Error 2644 | Over-allocating hides growth |
| `FALLBACK` (table / DB) | Second copy of each row on another AMP | on/off | Depends on DB default ⚠️ VERIFY | ON for prod facts | Table | Availability, 2× space | Prod tables | Doubles perm space and write cost |
| `MaxLogonAttempts` (security defaults) | Lock user after N bad logons | count | 0 = no lock ⚠️ VERIFY | 5 | System / profile | Brute-force risk | Always set in prod | Too low = support tickets |
| `PasswordExpire` (profile) | Days before password must change | days | 0 = never ⚠️ VERIFY | 90 (humans), 0 for service users with vaults | Profile | Compliance | Policy requires | Service-account outages if forgotten |
| `DBQLFlushRate` (DBS Control) | How often DBQL cache goes to disk | seconds | 600 | 600 | System, next flush | DBQL freshness vs. I/O | Need near-real-time DBQL | Lower = more I/O |
| `FreeSpacePercent` (DBS Control / table) | Space left free in cylinders on load | % | 0 ⚠️ VERIFY | 0 for append-only, 10–20 for updated tables | System / table | Update speed, space | Heavy UPDATE tables | Wastes space on static tables |
| `MaxLoadTasks` / `MaxLoadAWT` (DBS Control) | Concurrent FastLoad/MultiLoad jobs and AWTs they may use | count | 5 / 0 | Leave default; use TASM utility throttles | System | Load concurrency vs. query AWTs | Many parallel loads queue | Too high starves queries of AWTs |
| `DisableAutoStats` / AutoStats settings | Automatic stats collection | flag | ⚠️ VERIFY | Use Viewpoint Stats Manager | System | Plan quality | Stats often stale | Collection jobs use CPU |
| `PermDBAllocUnit` (DBS Control) | Unit for perm space allocation per AMP | sectors | 1 | Leave default | System | Space rounding | Many tiny databases | Rarely worth changing |
| TASM throttle (per workload) | Max concurrent queries in a workload | queries | None | WD-Adhoc: 5, WD-BI: 20 | Ruleset, on activate | Queue time, fairness | Ad-hoc floods | Queries wait instead of running |
| TASM exception (CPU / skew) | Act on runaway queries | CPU s / % | None | Abort ad-hoc > 10 000 CPU s | Ruleset | Protects SLAs | Repeat offenders | False aborts on real big jobs |
| Workload priority / tier | Share of CPU / I/O | tier / % | ⚠️ VERIFY | Tactical tier for API | Ruleset | Latency of tactical work | API SLAs missed | Lower tiers slow down |
| Multi-Value Compression (MVC) | Store frequent values once | per column | Off | Top 255 values of low-card columns ⚠️ VERIFY | Column DDL | Space, I/O | Big fact tables | DDL change, needs analysis |
| Block-Level Compression (BLC) | Compress data blocks | flag / level | Depends on platform ⚠️ VERIFY | On for cold data | System / table | Space vs. CPU | Space pressure | CPU to compress/decompress |
| `QUERY_BAND` (session / txn) | Tag queries with app / job | key=value | None | `'app=foodrun_etl;job=<job>;'` | Session | Workload routing, DBQL reporting | Always | None worth noting |
| TLS / `sslmode` (driver) | Encrypt client traffic | mode | `PREFER` (teradatasql) | `VERIFY-FULL` (teradatasql) | Client connection | Security | Always in prod | Needs cert setup |

> ⚠️ Danger: DBS Control changes are system-wide. A wrong value can slow or stop the whole system. Record the old value, change one field at a time, and test in non-prod first.

### O.3 Checklists

**Performance**
- [ ] Every big table has a PI with low skew (check `DBC.TableSizeV` skew).
- [ ] Join columns share the same PI where possible (AMP-local joins).
- [ ] Date-filtered fact tables use `RANGE_N` partitions.
- [ ] Stats are collected on PI, partition columns, join and filter columns.
- [ ] `EXPLAIN` shows no unexpected product joins or "all-AMP" redistribution of huge tables.
- [ ] Hot summaries use a join index or aggregate table.
- [ ] TASM workloads separate tactical, BI, ETL and ad-hoc.

**Production readiness**
- [ ] FALLBACK on for prod tables (or a clear reason why not).
- [ ] DSA backups scheduled and one restore tested this quarter.
- [ ] Space alerts at 80 % and 90 % per database.
- [ ] Spool limits set through profiles, not per user by hand.
- [ ] Runbook covers 2646 (spool), 2644 (perm), 2631 (deadlock), blocked sessions.
- [ ] Upgrade plan follows the K.8 checklist.

**Security**
- [ ] No one uses `DBC` for daily work.
- [ ] Access goes through roles (`foodrun_read`, `foodrun_write`), not direct grants.
- [ ] Users read through views (`foodrun_views`), not base tables.
- [ ] LDAP / Kerberos for humans; vault-held secrets for service users.
- [ ] `MaxLogonAttempts` and password rules set in profiles.
- [ ] TLS on all client connections.
- [ ] Access logging (`BEGIN LOGGING`) on sensitive tables ⚠️ VERIFY scope.
- [ ] Column-level protection for PII (row-level security or Protegrity/Voltage).

**Monitoring**
- [ ] DBQL on for all users, with SQL text for at least ad-hoc and BI.
- [ ] PDCR (or your own history copy) keeps DBQL and ResUsage beyond DBC purge.
- [ ] Daily report: top 20 CPU queries, failed queries, skewed queries.
- [ ] Viewpoint alerts for blocked sessions, AWT exhaustion, flow control, space.
- [ ] Query bands set by every app so usage can be split by app.

**Cost**
- [ ] MVC on large low-cardinality columns.
- [ ] BLC (or temperature-based compression) on cold data.
- [ ] Old partitions archived or dropped by policy.
- [ ] Unused tables found through DBQL object logging and removed.
- [ ] For VantageCloud Lake: compute groups sized and auto-suspended outside working hours (`cp_bi_daytime`).
- [ ] Ad-hoc workload throttled so it cannot force a bigger system.

**Official docs:** [Database Administration](https://docs.teradata.com/search/all?query=Database+Administration+Teradata+Vantage) · [Utilities (DBS Control)](https://docs.teradata.com/search/all?query=DBS+Control+utility) · [Security Administration](https://docs.teradata.com/search/all?query=Security+Administration) · [Workload Management](https://docs.teradata.com/search/all?query=Workload+Management+TASM)

---

## Sources

All links below were used to write this guide. Items marked `⚠️ VERIFY` above still need checking against the docs for your exact release.

- Teradata documentation home: https://docs.teradata.com/
- [SQL Data Definition Language](https://docs.teradata.com/search/all?query=SQL+Data+Definition+Language)
- [SQL Data Manipulation Language](https://docs.teradata.com/search/all?query=SQL+Data+Manipulation+Language)
- [SQL Functions, Expressions, and Predicates](https://docs.teradata.com/search/all?query=SQL+Functions+Expressions+and+Predicates)
- [SQL Request and Transaction Processing](https://docs.teradata.com/search/all?query=SQL+Request+and+Transaction+Processing)
- [Database Design](https://docs.teradata.com/search/all?query=Database+Design+Teradata)
- [Database Administration](https://docs.teradata.com/search/all?query=Database+Administration+Teradata+Vantage)
- [Data Dictionary (DBC views)](https://docs.teradata.com/search/all?query=Data+Dictionary+DBC+views)
- [Resource Usage Macros and Tables](https://docs.teradata.com/search/all?query=Resource+Usage+Macros+and+Tables)
- [Utilities (DBS Control, CheckTable, Ferret)](https://docs.teradata.com/search/all?query=Teradata+Utilities+DBS+Control)
- [Security Administration](https://docs.teradata.com/search/all?query=Security+Administration)
- [Workload Management (TASM / TIWM)](https://docs.teradata.com/search/all?query=Workload+Management+TASM)
- [Messages (error codes)](https://docs.teradata.com/search/all?query=Teradata+Database+Messages)
- [Basic Teradata Query (BTEQ)](https://docs.teradata.com/search/all?query=Basic+Teradata+Query+Reference)
- [Teradata Parallel Transporter](https://docs.teradata.com/search/all?query=Teradata+Parallel+Transporter+Reference)
- [Data Stream Architecture (DSA)](https://docs.teradata.com/search/all?query=Data+Stream+Architecture)
- [Viewpoint](https://docs.teradata.com/search/all?query=Teradata+Viewpoint)
- [VantageCloud Lake](https://docs.teradata.com/search/all?query=VantageCloud+Lake)
- [Native Object Store (NOS)](https://docs.teradata.com/search/all?query=Native+Object+Store)
- teradatasql Python driver: https://github.com/Teradata/python-driver
- teradataml: https://pypi.org/project/teradataml/
- dbt-teradata: https://github.com/Teradata/dbt-teradata
- Airflow Teradata provider: https://airflow.apache.org/docs/apache-airflow-providers-teradata/stable/index.html
- ClearScape Analytics Experience (free sandbox): https://clearscape.teradata.com/

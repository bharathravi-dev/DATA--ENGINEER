# Amazon Redshift — Architecture, Configuration & Efficiency Guide

> Commands reference: [01-commands.md](01-commands.md) · Practice data: none yet for Redshift. The PostgreSQL sample ([../../../sample-data/postgresql.sql](../../../sample-data/postgresql.sql)) loads with small edits: drop indexes, and add `DISTKEY`/`SORTKEY` if you want.
> Versions covered: Redshift is a managed, continuously patched service. Provisioned clusters run engine **1.0** and get numbered patches (Patch 204 → 208 during Sep–Dec 2026) on the **current** or **trailing** maintenance track. **Redshift Serverless** is patched by AWS with no track to choose. Features in Preview are marked *(Preview)*.
> Editions / services: provisioned clusters on **RG** (Graviton, newest), **RA3** (managed storage) and **DC2** (legacy, local SSD); **Redshift Serverless** (namespaces + workgroups, billed in RPU-hours); Redshift Spectrum / data lake queries; data sharing; zero-ETL integrations; streaming ingestion; Query Editor v2. Prices are not quoted here; see the [Amazon Redshift pricing page](https://aws.amazon.com/redshift/pricing/).
> Last verified: 2026-12-17 (checked against docs.aws.amazon.com/redshift: quotas and limits, node types, Serverless compute capacity, parameter groups, cluster versions. Values that change often, or that could not be re-confirmed on a live page in this pass, are marked ⚠️ VERIFY.)

**How to read this guide.** The command file ([01-commands.md](01-commands.md)) shows *how to type things*: connecting with `psql`, `DISTSTYLE`/`SORTKEY` syntax, `COPY`, `UNLOAD`, `MERGE`, `SUPER`, Spectrum, `VACUUM`/`ANALYZE`/`EXPLAIN`. This guide explains *how Redshift works and how to make it cheap and fast*. Every feature carries one label:
`Native` (part of the Redshift engine; works on provisioned and Serverless unless the text says otherwise) · `Native (paid edition / license)` (Redshift has no editions. This label marks features **billed on top of** base compute, such as concurrency scaling beyond the free credits, Spectrum scans, or Multi-AZ's second set of nodes) · `Managed-service only` (Redshift is itself an AWS-managed service, so *everything* is managed in one sense. Here the label marks things that exist **only as AWS control-plane features**, outside the SQL engine: Serverless AI-driven scaling, elastic resize, snapshots, relocation, Advisor, usage limits, the Data API) · `External tool (OSS)` · `External tool (commercial)`.
"Default" always means the documented out-of-the-box value. "Starting point" is a rule of thumb to begin testing from, never a promise of the best value.

**Where settings live in Redshift.** There is no `postgresql.conf` and no shell on the nodes. Settings live at six layers, and the most specific layer wins:

| Layer | Examples | How you change it | Change scope |
|---|---|---|---|
| Cluster / workgroup (control plane) | node type and count, Serverless base/max RPU, price-performance target, maintenance track and window, Multi-AZ, enhanced VPC routing, port, KMS key, snapshot retention | Console, `aws redshift modify-cluster`, `aws redshift-serverless update-workgroup`, Terraform | managed-service only (some changes cause a resize or brief interruption) |
| Parameter group (provisioned) / workgroup config parameters (Serverless) | `statement_timeout`, `require_ssl`, `auto_analyze`, `auto_mv`, `search_path`, `enable_user_activity_logging`, `wlm_json_configuration` | `aws redshift modify-cluster-parameter-group`, `update-workgroup --config-parameters` | dynamic or **restart** (reboot), per parameter |
| WLM configuration (provisioned) | auto vs manual WLM, queues, priorities, SQA, QMR rules, concurrency scaling per queue | `wlm_json_configuration` parameter | mostly dynamic; some properties are static (reboot) |
| Database / user / role | `ALTER DATABASE ... ISOLATION LEVEL`, `CONNECTION LIMIT`, `ALTER USER ... SESSION TIMEOUT`, `ALTER USER ... SET search_path`, RBAC grants, schema `QUOTA` | SQL | dynamic (new sessions) |
| Table | `DISTSTYLE`, `DISTKEY`, `SORTKEY`, `ENCODE`, `BACKUP NO`, RLS on/off, masking policies | DDL `CREATE/ALTER TABLE` | dynamic (some changes rewrite the table in the background) |
| Session | `SET statement_timeout`, `SET enable_result_cache_for_session`, `SET wlm_query_slot_count`, `SET query_group` | `SET` | session-level |

---

## ⚡ Efficiency at a Glance

The question this guide answers: *how do I make Redshift do the most work with the fewest node-hours or RPU-hours, with nothing idle, over-provisioned or scanning blocks it does not need?* The bill is **compute (node-hours on provisioned, RPU-hours on Serverless) + managed storage + extras (concurrency scaling beyond free credits, Spectrum scans, backups beyond the free amount, Multi-AZ)**. Every lever below cuts one of those. They are listed roughly in order of impact.

| Lever | What it saves | Type (Native/Paid/Managed/External) | Where configured | Section |
|---|---|---|---|---|
| Choose the right deployment: Serverless for spiky/idle-heavy, provisioned RG/RA3 + reserved nodes for steady 24×7 | Idle compute (Serverless bills only while queries run) | Managed-service only | Console / CLI / Terraform | B, H |
| Serverless: low **base RPU** + capped **max RPU** + **usage limits** (RPU-hours) | Runaway compute | Managed-service only | Workgroup settings, usage limits | C, H |
| Serverless AI-driven scaling with a price-performance target (default *Balanced*) | Over-provisioned base capacity | Managed-service only | Workgroup → Performance and cost controls | C, H |
| Pause dev/test clusters on a schedule | Node-hours when nobody works (you pay only storage while paused) | Managed-service only | Scheduled actions | H |
| Sort keys on the filter column (dates) so **zone maps** skip blocks | Disk I/O, CPU per query | Native | `SORTKEY` / `SORTKEY AUTO` | F |
| Distribution: `DISTKEY` on the big join column, `ALL` for small dimensions, or `AUTO` | Network redistribution (`DS_BCAST`, `DS_DIST_BOTH`) | Native | `DISTSTYLE` / `DISTKEY` | A, F |
| Leave Automatic Table Optimization (ATO) on: `AUTO` dist/sort/encode | Engineer time + mis-designed tables | Native | Table DDL (default for new tables) | E, F |
| Column compression (`ENCODE AUTO`, AZ64, ZSTD) | Storage, I/O | Native | Table DDL | F, H |
| Auto WLM with **query priorities** + **SQA** for short queries | Queue waits, "small query stuck behind ETL" | Native | `wlm_json_configuration` | C, D |
| Concurrency scaling only on the BI queue, capped by a usage limit | Burst cost beyond free credits | Native (paid edition / license) | WLM queue + usage limit | E, G, H |
| Result cache (on by default) + materialized views with auto refresh for dashboards | Repeat compute | Native | Session param, `CREATE MATERIALIZED VIEW ... AUTO REFRESH YES` | E |
| Load with `COPY` from many equal files (a multiple of slices), never row-by-row `INSERT` | Load time, commit queue | Native | ETL code | F |
| QMR rules (provisioned) / query limits (Serverless) to abort runaway queries | Wasted compute | Native | WLM JSON / workgroup config | C, H |
| Keep cold history in S3 (Iceberg/Parquet) and query with Spectrum / data lake queries | Managed storage | Native (paid edition / license) | External schemas | E, H |
| Snapshot retention set on purpose; delete old manual snapshots | Backup storage | Managed-service only | Snapshot settings | G, H |
| Zero-ETL from Aurora/RDS/DynamoDB instead of self-built CDC pipelines | Pipeline compute + operations | Managed-service only | Zero-ETL integration | F, M |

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

Redshift is a **massively parallel processing (MPP), columnar, shared-nothing** data warehouse. It speaks the PostgreSQL wire protocol, and its SQL started from PostgreSQL 8.0.2. But inside it is a very different engine. There are no B-tree indexes, rows are stored by column in 1 MB blocks, every table is spread across many **slices**, and each query is compiled into code that runs on all slices at once. It is built to scan and join billions of rows. It is not built to fetch one row by key thousands of times a second (see [M.6](#m6-write-heavy--oltp--where-redshift-does-not-fit)).

### A.1 Process model: leader, compute nodes, slices

| Part | What it does | You control |
|---|---|---|
| **Leader node** | Takes client connections, parses SQL, plans, compiles query segments, sends them to compute nodes, merges final results, keeps the catalog. Runs leader-only functions (for example `NOW()` on catalog tables, `pg_*` catalog queries). Holds the **result cache**. | Nothing directly. On multi-node clusters the leader is free (you pay only for compute nodes). |
| **Compute nodes** | Store data and run the compiled segments. They send intermediate rows to each other (redistribution) and send results to the leader. | Node type and count (provisioned) or RPUs (Serverless). |
| **Slices** | Each compute node is split into slices. A slice owns part of the node's memory and disk and processes the rows that were distributed to it. This is the unit of parallelism. | Fixed by node type (see table). Elastic resize can change slices per node but keeps the total. |
| **Single-node cluster** | Leader and compute share one node. | rg.large / ra3.large / ra3.xlplus single-node only. Not recommended for production. |

Node specs from the AWS node-type table (verified 2026-12-17):

| Node type | vCPU | RAM (GiB) | Default slices/node | Managed storage limit/node | Nodes at create |
|---|---|---|---|---|---|
| rg.large | 2 | 16 | 2 | 1 TB single / 8 TB multi | 1 or 2–16 |
| rg.xlarge | 4 | 32 | 2 | 32 TB | 2–16 (elastic to 32) |
| rg.4xlarge | 16 | 128 | 8 | 128 TB | 2–32 (elastic to 64) |
| rg.12xlarge | 48 | 384 | 16 | 128 TB | 2–128 |
| ra3.large | 2 | 16 | 2 | 1 TB single / 8 TB multi | 1 or 2–16 |
| ra3.xlplus | 4 | 32 | 2 | 4 TB single / 32 TB multi | 1 or 2–16 (elastic to 32) |
| ra3.4xlarge | 12 | 96 | 4 | 128 TB | 2–32 (elastic to 64) |
| ra3.16xlarge | 48 | 384 | 16 | 128 TB | 2–128 |
| dc2.* (legacy) | — | — | — | local SSD only, no managed storage | ⚠️ VERIFY current DC2 availability and any end-of-life dates on the node-type page |

**RG nodes** are Graviton-based and, unlike RA3, include an *integrated data lake query engine* that runs on the cluster's own compute. RA3 uses the separate Redshift Spectrum fleet for S3 queries (billed per data scanned). Single-node rg.large clusters arrived in Patch 204 (Sep 2026).

**Serverless** has no visible nodes. You buy capacity in **RPUs (Redshift Processing Units)**, where 1 RPU = 16 GB of memory. A **namespace** holds the storage objects: databases, schemas, tables, users, KMS key. A **workgroup** holds the compute: base/max RPU, network, endpoint, config parameters. One namespace is attached to one workgroup.

### A.2 Storage: columnar blocks, zone maps, managed storage

- **Columnar, 1 MB blocks.** Each column is stored in its own chain of 1 MB blocks, compressed with its own encoding. A query that reads 3 of 40 columns reads about 3/40 of the bytes.
- **Zone maps.** For every block, Redshift keeps the min and max value in memory. A predicate like `order_ts >= '2026-12-01'` skips every block whose max is earlier. This works well only when the data is **sorted** on that column, which is why the sort key matters so much. Zone maps are the closest thing Redshift has to an index.
- **No indexes.** `PRIMARY KEY`, `UNIQUE` and `FOREIGN KEY` are **informational only**: not enforced, but the planner uses them. (The command file covers the syntax.)
- **Redshift Managed Storage (RMS)** (RG, RA3, Serverless): the durable copy lives in S3. Each node has large local SSDs that act as a tiered cache of hot blocks. Data moves between them automatically. Storage is billed separately from compute, so you size compute for the work, not for the data volume.
- **DC2** (legacy): data lives only on local SSD, so storage is tied to node count. "Disk full" is a real failure mode there.
- **Unsorted region and deleted rows.** `UPDATE` = delete + insert. Deleted rows are marked and remain on disk until `VACUUM DELETE`. New rows go to an **unsorted region** until `VACUUM SORT` (or automatic vacuum sort) merges them. Both make scans read more blocks.
- **Mirroring.** On multi-node provisioned clusters, data on each node is mirrored to another node's disks. RMS adds S3 durability.

### A.3 Distribution: how rows land on slices

| `DISTSTYLE` | How rows are placed | Use for |
|---|---|---|
| `AUTO` (default) | Redshift picks `ALL` while the table is small, then switches to `EVEN` or `KEY` from observed joins | Most tables, unless you know better |
| `KEY` | hash(`DISTKEY` column) → slice | Big fact tables joined on that column (`orders.order_id` ↔ `order_items.order_id`) |
| `EVEN` | round-robin | Big tables with no dominant join column |
| `ALL` | a full copy on the first slice of every node | Small, slowly changing dimensions (`restaurants`, `cities`) |

When two tables share a `DISTKEY` and are joined on it, the join is **collocated**: each slice joins its own rows with no network traffic. Otherwise the planner must redistribute (`DS_DIST_*`) or broadcast (`DS_BCAST_INNER`) rows, and that is often the single largest cost in a slow Redshift query.

### A.4 Write path

1. Client sends `COPY` (preferred), `INSERT ... SELECT`, `MERGE`, or row `INSERT`.
2. The leader plans. For `COPY`, each slice reads input files in parallel. That is why the number of files should be a multiple of the slice count.
3. Rows are hashed or round-robined to their slices, compressed per column, and appended to the **unsorted region**.
4. **Commit**: commits go through a cluster-wide **commit queue**, one at a time. Many small transactions serialize here (see [N.15](#n15-commit-queue-contention)).
5. Background jobs later run automatic vacuum delete/sort, auto analyze and ATO.

### A.5 Read path and query lifecycle

```mermaid
flowchart LR
    C[Client: JDBC / ODBC / psql / Data API] -->|port 5439, TLS| L[Leader node]
    L --> RC{Result cache hit?}
    RC -- yes --> C
    RC -- no --> P[Parse + plan + compile segments]
    P --> W[WLM: queue / priority / SQA]
    W -->|short query| SQA[Short query acceleration]
    W -->|queued too long| CS[Concurrency scaling cluster]
    W --> CN1[Compute node 1: slices 0..n]
    W --> CN2[Compute node 2: slices 0..n]
    CN1 <-->|redistribute / broadcast| CN2
    CN1 --> RMS[(Managed storage: local SSD cache + S3)]
    CN2 --> RMS
    CN1 -->|external tables| S3[(S3 data lake via Spectrum or RG data lake engine)]
    CN1 --> L
    CN2 --> L
    L -->|merge, final sort, LIMIT| C
```

Step by step:

1. **Connect.** A session is a process on the leader. Each session holds memory, so thousands of idle sessions still cost something.
2. **Result cache check.** If the same SQL ran before, the underlying tables have not changed and the user has permission, the leader returns the cached result. No compute node is touched.
3. **Plan and compile.** The optimizer uses table statistics (from `ANALYZE` / auto analyze) and dist/sort metadata. Segments are compiled to machine code. Compiled segments are cached, including in a serverless compilation cache shared across clusters, so the first run of a new query shape is slower than repeats.
4. **WLM admission.** The query goes into a queue. Auto WLM decides concurrency and memory. Short queries may go to SQA. If queuing is long and concurrency scaling is enabled, the query may run on a transient scaling cluster.
5. **Execute.** Each slice scans its blocks (skipping by zone map), filters, joins, aggregates, and spills to disk if its memory grant is too small.
6. **Return.** Results stream back via the leader. Very large result sets should be `UNLOAD`ed to S3 instead.

### A.6 Memory and I/O

- Memory per node is fixed by node type (Serverless: 16 GB per RPU). WLM divides it among running queries.
  - **Auto WLM** (default): Redshift picks concurrency and the memory grant per query from its estimates.
  - **Manual WLM**: you set `query_concurrency` and `memory_percent_to_use` per queue. A query gets queue memory ÷ slots, times `wlm_query_slot_count`.
- When a hash join, sort or aggregate does not fit, it **spills to disk**. You can see this in `SYS_QUERY_DETAIL.spilled_block_local_disk` / `spilled_block_remote_disk`. Spills are the most common hidden cause of slow queries.
- I/O is sequential block reads. Fewer blocks (columns × sorted pruning × compression) means faster queries. On RMS, a "remote read" means the block was not in the local SSD cache.

### A.7 Transactions and isolation

- Full ACID transactions with MVCC snapshots.
- Two isolation levels: **SERIALIZABLE** and **SNAPSHOT**. You set the level per database: `CREATE DATABASE ... ISOLATION LEVEL SNAPSHOT` or `ALTER DATABASE foodrun ISOLATION LEVEL SERIALIZABLE`. AWS documents SNAPSHOT as the default for new databases on Serverless and newer provisioned clusters ⚠️ VERIFY for your cluster: `SELECT datname, datconfig FROM pg_database_info;` or `SELECT * FROM svv_database_isolation_level` ⚠️ VERIFY view name.
- Under SERIALIZABLE, concurrent writers to the same table can fail with **`ERROR: 1023 Serializable isolation violation`**. SNAPSHOT isolation reduces these errors: transactions only conflict when they write the same rows.
- Writes take table-level locks. `TRUNCATE` commits implicitly. DDL inside a transaction holds an `AccessExclusiveLock` until commit.
- **Idle transaction timeout: 6 hours** (not configurable). An open transaction blocks vacuum and holds locks, so close it.

### A.8 Replication, sharing and deployment models

Redshift has no user-visible primary/replica replication. Instead it offers:

| Mechanism | What it gives | Label |
|---|---|---|
| Node mirroring + RMS in S3 | Durability inside one cluster | Managed-service only |
| **Multi-AZ** (RA3 provisioned; ⚠️ VERIFY RG support) | Compute in two Availability Zones behind one endpoint; automatic failover | Native (paid edition / license) — you pay for both sets of nodes |
| **Data sharing** | Live, read (and optionally write) access to the same RMS data from other clusters/workgroups, accounts or Regions, with no copy | Native (RG, RA3, Serverless only) |
| Snapshots + cross-Region copy | Backups and DR | Managed-service only |
| **Concurrency scaling** | Transient extra clusters for bursts | Native (paid edition / license), with free credits |

**Deployment shapes**

- **Provisioned single cluster:** one cluster handles everything.
- **Hub-and-spoke with data sharing:** an ETL producer feeds BI and data-science consumers. Each consumer is sized for its own workload.
- **Serverless:** one workgroup per team or workload, with namespaces shared through data sharing.
- **Hybrid:** a provisioned cluster runs the steady ETL, and Serverless consumers serve spiky ad-hoc use.

### A.9 Deprecations to know

| Item | Status | Do instead |
|---|---|---|
| **Python UDFs** (`CREATE FUNCTION ... LANGUAGE plpythonu`) | No longer supported after **2026-06-30**; enforcement is phased (AWS banner and blog) | SQL UDFs, Lambda UDFs, or move logic into ETL |
| DC2 node types | Legacy; AWS recommends RG or RA3 ⚠️ VERIFY retirement dates | Upgrade to RA3/RG (elastic or classic resize, or snapshot restore) |
| AQUA as a separate option | Folded into RA3 automatically; no setting ⚠️ VERIFY | Nothing to do |
| `max_cursor_result_set_size` parameter | Deprecated | Use `UNLOAD` for large exports |
| Interleaved sort keys | Still supported but rarely worth it: needs `VACUUM REINDEX`, and ATO won't manage them | Compound sort key or `SORTKEY AUTO` |

**Official docs:** [System architecture](https://docs.aws.amazon.com/redshift/latest/dg/c_high_level_system_architecture.html) · [Clusters and node types](https://docs.aws.amazon.com/redshift/latest/mgmt/working-with-clusters.html) · [Columnar storage](https://docs.aws.amazon.com/redshift/latest/dg/c_columnar_storage_disk_mem_mgmnt.html) · [Distribution styles](https://docs.aws.amazon.com/redshift/latest/dg/c_choosing_dist_sort.html) · [Serverless overview](https://docs.aws.amazon.com/redshift/latest/mgmt/serverless-whatis.html) · [Isolation levels](https://docs.aws.amazon.com/redshift/latest/dg/c_serial_isolation.html)

---

## B. Installation & Environment Configuration

There is nothing to install on a server. "Installation" means creating a cluster or a Serverless namespace + workgroup inside a VPC, then installing **client** drivers and tools.

### B.1 Ways to create Redshift

| Method | Good for | Label |
|---|---|---|
| Console (with **Help me choose** sizing for RG/RA3) | First cluster, learning | Managed-service only |
| AWS CLI (`aws redshift ...`, `aws redshift-serverless ...`) | Scripts, repeatable dev setups | Managed-service only |
| Terraform (`aws_redshift_cluster`, `aws_redshiftserverless_*`) | Production, reviewed infrastructure-as-code | External tool (OSS) |
| CloudFormation / CDK (`AWS::Redshift::Cluster`, `AWS::RedshiftServerless::Workgroup`) | AWS-native IaC | Managed-service only |
| Serverless **express configuration** (Patch 207): fixed 64 RPU base, optional max 64–1024 RPU, minimal choices | Fast start for a trial | Managed-service only — ⚠️ VERIFY exact options |

**Provisioned cluster (FoodRun, small production):**

```bash
aws redshift create-cluster-parameter-group \
  --parameter-group-name foodrun-pg --parameter-group-family redshift-2.0 \
  --description "FoodRun custom parameters"

aws redshift create-cluster \
  --cluster-identifier foodrun-dw \
  --node-type ra3.xlplus --number-of-nodes 2 \
  --master-username fr_admin --manage-master-password \
  --db-name foodrun \
  --cluster-subnet-group-name <private-subnet-group> \
  --vpc-security-group-ids <sg-id> \
  --iam-roles arn:aws:iam::<account-id>:role/<redshift-s3-role> \
  --cluster-parameter-group-name foodrun-pg \
  --encrypted --kms-key-id <kms-key-arn> \
  --no-publicly-accessible \
  --maintenance-track-name current \
  --preferred-maintenance-window sun:03:00-sun:03:30 \
  --automated-snapshot-retention-period 7 \
  --enhanced-vpc-routing
```

`--manage-master-password` stores the admin password in AWS Secrets Manager instead of in your shell history.

**Serverless (FoodRun analytics):**

```bash
aws redshift-serverless create-namespace \
  --namespace-name foodrun \
  --admin-username fr_admin --manage-admin-password \
  --db-name foodrun \
  --iam-roles arn:aws:iam::<account-id>:role/<redshift-s3-role> \
  --kms-key-id <kms-key-arn>

aws redshift-serverless create-workgroup \
  --workgroup-name foodrun-wg --namespace-name foodrun \
  --base-capacity 32 --max-capacity 128 \
  --subnet-ids <subnet-a> <subnet-b> <subnet-c> \
  --security-group-ids <sg-id> \
  --enhanced-vpc-routing --no-publicly-accessible \
  --config-parameters parameterKey=max_query_execution_time,parameterValue=3600 \
                      parameterKey=require_ssl,parameterValue=true
```

Serverless needs subnets in at least three Availability Zones ⚠️ VERIFY (the docs have required 3 subnets in 3 AZs). You can use either `--base-capacity` or the AI-driven `--price-performance-target`, not both ⚠️ VERIFY flag shape.

### B.2 Versions and maintenance tracks

- **Engine version**: 1.0, with patches. Check it with `SELECT version();` (shows a PostgreSQL 8.0.2 string plus the Redshift build, e.g. `Redshift 1.0.635771`).
- **Maintenance tracks (provisioned)**:
  - **Current**: gets the newest patch.
  - **Trailing**: stays one patch behind, for teams that want others to find regressions first. In Dec 2026 the current track was on Patches 207/208 and the trailing track on 206.
  - **Preview** tracks exist only for preview features. Never use them for production.
- **Maintenance window**: a weekly 30-minute window. You can **defer** maintenance for up to 45 days ⚠️ VERIFY with `aws redshift modify-cluster-maintenance --defer-maintenance`.
- **Serverless**: AWS patches automatically. You cannot pick a track.

```bash
aws redshift modify-cluster --cluster-identifier foodrun-dw --maintenance-track-name trailing
aws redshift describe-cluster-tracks --maintenance-track-name current
```

### B.3 Where configuration lives

| Thing | Location |
|---|---|
| Engine parameters | **Parameter group** (provisioned). The default `default.redshift-2.0` cannot be edited, so always create a custom one. Serverless: workgroup `config-parameters`. |
| WLM | `wlm_json_configuration` parameter in the parameter group (provisioned only; Serverless manages WLM itself) |
| Network | VPC, subnet group, security groups, endpoint, port (default **5439**) |
| Secrets | AWS Secrets Manager (managed admin password) or IAM temporary credentials |
| Client config | `~/.pgpass`, `PG*` env vars for `psql`, JDBC URL properties, ODBC DSN |

### B.4 Client environment variables

`psql` and libpq-based tools honour the standard PostgreSQL variables:

```bash
export PGHOST=<cluster-endpoint>.redshift.amazonaws.com   # or <workgroup>.<account>.<region>.redshift-serverless.amazonaws.com
export PGPORT=5439
export PGDATABASE=foodrun
export PGUSER=fr_analyst
export PGSSLMODE=verify-full
export PGSSLROOTCERT=$HOME/.postgresql/redshift-ca-bundle.crt   # download the bundle from AWS docs
export PGCONNECT_TIMEOUT=10
psql -c "select current_user, version();"
```

For IAM auth, get temporary credentials and pass them as user/password (see [I.1](#i1-authentication)).

### B.5 Docker / Kubernetes / local development

- **There is no local Redshift and no official Docker image.** Options:
  - A **PostgreSQL** container for unit-testing SQL. Postgres accepts much of Redshift's SQL but not `DISTKEY`, `SORTKEY`, `ENCODE`, `COPY ... FROM 's3://'`, `SUPER`/PartiQL, or `QUALIFY` ⚠️ VERIFY current Postgres feature gaps.
  - A small **Serverless workgroup at 4–8 RPU**, or a single-node `rg.large`/`ra3.large` that you pause when not in use.
  - dbt with `dbt-postgres` for logic tests, then `dbt-redshift` in CI against a real dev workgroup.
- On Kubernetes, run only clients (dbt, Airflow, apps, pgbouncer). Give pods IAM through IRSA / EKS Pod Identity and use IAM auth or the Data API.

### B.6 Dev / stage / prod

| Env | Shape | Notes |
|---|---|---|
| Dev | Serverless 4–8 RPU (or single-node rg.large paused on schedule) | Usage limit with **deactivate** action |
| Stage | Same deployment type as prod, smaller | Restore prod snapshots, masked by DDM |
| Prod | Sized from real workload; Multi-AZ if the SLA needs it | Custom parameter group, auto WLM priorities, alarms |

Keep dev/stage/prod in **separate AWS accounts** where possible, and use data sharing to give dev read access to a masked prod copy.

### B.7 Validate a new environment

```sql
SELECT version();                                       -- engine build
SELECT current_user, current_database();
SHOW search_path;
SHOW statement_timeout;
SHOW enable_result_cache_for_session;
SELECT node, slice FROM stv_slices ORDER BY 1,2;         -- slices per node (provisioned)
SELECT * FROM svv_table_info LIMIT 5;                     -- can read system views
SELECT * FROM sys_query_history ORDER BY start_time DESC LIMIT 5;
```

```bash
aws redshift describe-clusters --cluster-identifier foodrun-dw \
  --query 'Clusters[0].[ClusterStatus,NodeType,NumberOfNodes,ClusterVersion,MaintenanceTrackName,Encrypted,PubliclyAccessible,MultiAZ]'
aws redshift-serverless get-workgroup --workgroup-name foodrun-wg \
  --query 'workgroup.[status,baseCapacity,maxCapacity,enhancedVpcRouting,publiclyAccessible]'
```

**Official docs:** [Creating a cluster](https://docs.aws.amazon.com/redshift/latest/mgmt/create-cluster.html) · [Serverless workgroups and namespaces](https://docs.aws.amazon.com/redshift/latest/mgmt/serverless-workgroup-namespace.html) · [Cluster versions](https://docs.aws.amazon.com/redshift/latest/mgmt/cluster-versions.html) · [Maintenance tracks](https://docs.aws.amazon.com/redshift/latest/mgmt/working-with-clusters.html#rs-mgmt-maintenance-tracks) · [Connecting with psql](https://docs.aws.amazon.com/redshift/latest/mgmt/connecting-from-psql.html)

---

## C. Configuration Reference

Redshift exposes **far fewer knobs** than a self-hosted database. Memory, threads, checkpoints and the WAL are managed by AWS. What you *can* set lives in the parameter group (provisioned), the workgroup config (Serverless), the WLM JSON, and per-user/per-session `SET`.

### C.0 Classic database settings → Redshift equivalent

| Classic setting (PostgreSQL / MySQL style) | Redshift equivalent | Configurable? |
|---|---|---|
| `shared_buffers` / buffer pool | Fixed per node type; RMS local SSD cache | not configurable (managed) |
| `work_mem` / sort buffer | WLM memory per slot; `wlm_query_slot_count` (session) | session-level / manual WLM only |
| `max_connections` | 2,000 per RA3/RG cluster, 2,000 per Serverless workgroup | not configurable (managed); limit per user/DB with `CONNECTION LIMIT` |
| `max_parallel_workers` | Slices (node type × node count) or RPUs | managed-service only (resize) |
| `checkpoint_*`, WAL, `fsync` | Not applicable | not configurable (managed) |
| `autovacuum` | Automatic vacuum delete/sort (always on) + `auto_analyze` | partially (restart for `auto_analyze`) |
| Query cache | Result cache, `enable_result_cache_for_session` | session-level |
| `statement_timeout` | `statement_timeout` (parameter group / session), `max_query_execution_time` (Serverless), QMR | dynamic |
| `idle_session_timeout` | 4 h provisioned / 1 h Serverless; `ALTER USER ... SESSION TIMEOUT` | per user |
| `log_min_duration_statement` | `SYS_QUERY_HISTORY` (always on) + audit logging | managed-service only |
| Replication settings | Multi-AZ, snapshots, cross-Region snapshot copy, data sharing | managed-service only |
| `ssl` | `require_ssl` (default **true** since 2025-01-10) | restart |
| `default_transaction_isolation` | `ALTER DATABASE ... ISOLATION LEVEL` | per database |

### C.1 Memory

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Node type / RPU | Total memory (16 GB per RPU on Serverless) | node / RPU | none (chosen at create) | Size from real query memory + spill data | managed-service only | All queries | Persistent spills, queue waits | Cost grows linearly |
| `memory_percent_to_use` (manual WLM queue) | Share of memory for a queue | % | auto WLM manages it | Only with manual WLM: ETL 40, BI 40, ad-hoc 20 | dynamic | Queries in queue | Only if you moved off auto WLM | Unused memory in idle queues is wasted |
| `wlm_query_slot_count` | Slots (memory) one query takes in manual WLM | slots | 1 | 1; raise to 3–5 for one big `VACUUM`/`INSERT ... SELECT` | session-level | Concurrency of that queue | A heavy job spills | Fewer slots left for others; ignored by auto WLM ⚠️ VERIFY |

```sql
SET wlm_query_slot_count TO 4;   -- manual WLM only
VACUUM FULL foodrun.orders;
RESET wlm_query_slot_count;
```

### C.2 CPU / parallelism

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Number of nodes | Slices = parallelism | nodes | chosen at create | 2 nodes minimum for production | managed-service only (elastic resize: minutes) | Everything | CPU > 80% sustained, spills | Cost |
| Serverless `base-capacity` | RPUs at the start of each query burst | RPU | **128** | 8–32 for small teams; tune from `ComputeCapacity` | managed-service only (may cancel running queries) | Latency, cost | Queries slow at start of day | Higher base = higher minimum per-second bill while busy |
| Serverless `max-capacity` | Ceiling the workgroup can scale to | RPU | not set (no ceiling below the account limit) ⚠️ VERIFY | 2–4 × base | managed-service only | Cost ceiling | Always set in production | Too low = queued queries |
| Price-performance target (AI-driven scaling) | Let Redshift pick capacity; slider from *Optimizes for cost* to *Optimizes for performance* | level (5 steps; *Balanced* in the middle) | **enabled, Balanced** for new workgroups | Balanced; watch 1–3 days after a change | managed-service only | Latency vs cost | Recommended for 8–512 base RPU workloads | Less predictable per-query RPU |
| `max_concurrency_scaling_clusters` | Max transient clusters | clusters | **1** | 1–3 | dynamic | Burst cost | BI queue waits at peak | Each cluster bills per second after free credits |

```bash
aws redshift-serverless update-workgroup --workgroup-name foodrun-wg --base-capacity 16 --max-capacity 64
aws redshift modify-cluster-parameter-group --parameter-group-name foodrun-pg \
  --parameters ParameterName=max_concurrency_scaling_clusters,ParameterValue=2,ApplyType=dynamic
```

### C.3 Connections

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Max connections | Cluster/workgroup ceiling | connections | **2,000** (RA3, RG, Serverless) | not configurable | not configurable (managed) | All clients | — | Hard limit; pool to stay under it |
| User `CONNECTION LIMIT` | Cap per user (for example the BI service account) | connections | `UNLIMITED` | BI tool 100, ETL 20, each human 5 | dynamic | That user | A tool opens hundreds | Too low = login errors |
| Database `CONNECTION LIMIT` | Cap per database | connections | `UNLIMITED` | Set when several teams share a cluster | dynamic | That DB | Noisy neighbour DB | — |
| QEv2 connections per user | Query Editor v2 sessions | connections | **3** (admin can set 1–10) | 3 | managed-service only | QEv2 users | Analysts hit the limit | More sessions on the leader |

```sql
ALTER USER bi_tableau CONNECTION LIMIT 100;
ALTER DATABASE foodrun CONNECTION LIMIT 1500;
```

### C.4 Threads / workers

**Does not apply as a tunable.** Redshift has no worker-thread settings. Parallelism comes from slices (provisioned) or RPUs (Serverless). In manual WLM, `query_concurrency` per queue (max **50** total slots across user queues) is the closest knob:

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `query_concurrency` (manual WLM) | Parallel queries per queue | slots | 5 (manual WLM default queue) ⚠️ VERIFY | Total across queues ≤ 15 | dynamic | Memory per query | Queue waits with low CPU | More slots = less memory each = more spills |

### C.5 Disk / storage

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Managed storage | Data capacity (RG/RA3/Serverless) | TB | auto-scales up to the per-node limit | — | not configurable (managed) | Storage bill | — | Billed per GB-month used |
| Schema `QUOTA` | Cap storage per schema | MB/GB/TB | `UNLIMITED` | Sandbox schemas 100 GB | dynamic | Writes to the schema fail at the cap | Shared clusters | Jobs fail on breach |
| `BACKUP NO` (table) | Exclude staging tables from snapshots | flag | `BACKUP YES` | `NO` for rebuildable staging | dynamic (DDL) | Snapshot size | Large scratch tables | Not restorable |
| Automated snapshot retention | Days kept | days | **1** ⚠️ VERIFY (range 0–35) | 7 for prod | managed-service only | Backup storage | Compliance | Longer = more storage |

```sql
CREATE SCHEMA sandbox_ana QUOTA 100 GB;
ALTER SCHEMA sandbox_ana QUOTA 200 GB;
CREATE TABLE staging.orders_raw (LIKE foodrun.orders) BACKUP NO;
```

### C.6 Cache

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `enable_result_cache_for_session` | Use the leader-node result cache | bool | **on** | on | session-level (also user default via `ALTER USER ... SET`) | Repeat queries | Turn off only for benchmarks | None in normal use |
| `auto_mv` | Let Redshift create automatic MVs | bool | **true** | true | dynamic ⚠️ VERIFY | Background compute + storage | Turn off if MVs are fully managed by dbt | Uses some background capacity |
| MV `AUTO REFRESH` | Keep an MV fresh automatically | flag | `NO` | `YES` for dashboard MVs | dynamic (DDL) | Freshness | Dashboards | Background refresh compute |

### C.7 Query execution

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `search_path` | Schema lookup order | list | `$user, public` | `foodrun, public` | dynamic / session-level | Name resolution | Always set per app user | — |
| `datestyle` | Date output format | text | `ISO, MDY` | default | dynamic / session | Output | Rarely | — |
| `enable_case_sensitive_identifier` | Case-sensitive quoted identifiers | bool | **false** | false (set true only for JSON keys with case) | dynamic / session | Identifier matching | Case-sensitive SUPER fields | Confusing for users |
| `extra_float_digits` | Float output precision | int | **0** | 0 | dynamic / session | Output | Exact float export | — |
| `query_group` | Label to route queries to a WLM queue | text | `default` | set per job: `SET query_group TO 'etl'` | session-level | WLM routing | ETL vs BI separation | Must match WLM config |
| `enable_large_strings_opt_in` | Opt in to large SUPER strings (up to 16,000,000 bytes, Patch 206) | text | not set | leave unset unless needed | ⚠️ VERIFY | SUPER size | Large JSON | More memory |

### C.8 Transactions

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Database isolation level | SNAPSHOT or SERIALIZABLE | enum | SNAPSHOT for new DBs ⚠️ VERIFY per cluster | SNAPSHOT for concurrent ETL | per database (`ALTER DATABASE`; needs no other connections) | Concurrent writes | 1023 errors | SERIALIZABLE is stricter |
| Idle transaction timeout | Kill idle open transactions | hours | **6** | — | not configurable (managed) | Locks, vacuum | — | — |

```sql
ALTER DATABASE foodrun ISOLATION LEVEL SNAPSHOT;
```

### C.9 Replication

**Classic replication does not apply.** The equivalents are all control-plane settings:

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Multi-AZ | Second AZ of compute | flag | off | on for tier-1 RA3 prod | managed-service only | Availability | SLA needs AZ failover | Double compute cost |
| Cross-Region snapshot copy | DR copy | Region + days | off | on, 7 days, for prod | managed-service only | RPO for Region loss | DR policy | Copy + storage cost |
| Data sharing | Live read/write sharing | — | none | producer/consumer for workload isolation | dynamic (SQL) | Isolation | Many teams | Consumer compute billed separately |

```bash
aws redshift enable-snapshot-copy --cluster-identifier foodrun-dw --destination-region <dr-region> --retention-period 7
aws redshift modify-cluster --cluster-identifier foodrun-dw --multi-az
```

### C.10 Network

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Port | Listener port | port | **5439** | 5439 (or custom in 5431–5455 / 8191–8215 if you need relocation/Multi-AZ ⚠️ VERIFY ranges) | managed-service only | Firewall rules | Corporate policy | Relocation needs certain ranges |
| `PubliclyAccessible` | Public IP on endpoint | flag | false (new clusters/workgroups) ⚠️ VERIFY | false | managed-service only | Attack surface | Never for prod | Need VPN / bastion / PrivateLink |
| Enhanced VPC routing | Force COPY/UNLOAD traffic through your VPC | flag | false | true (then add an S3 gateway endpoint) | managed-service only | Network path, auditing | Compliance | Need VPC endpoints/NAT or loads fail |

### C.11 Timeouts

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `statement_timeout` | Abort statements running longer | ms | **0** (no limit) | 3,600,000 (1 h) cluster-wide; 300,000 for BI user | dynamic / session-level | All statements | Always set a ceiling | Long ETL needs a per-session override |
| `max_query_execution_time` (Serverless) | Abort long queries in the workgroup | s | 86,399 (24 h hard max) ⚠️ VERIFY default | 3,600 | managed-service only | All queries | Always | Same as above |
| User `SESSION TIMEOUT` | Idle session cut-off for a user | s | cluster default: 4 h provisioned / 1 h Serverless | 1,800 for BI accounts | dynamic | Idle sessions | Tools leave sessions open | Reconnect cost |
| QMR `query_execution_time` | Per-queue runaway guard | s | none | 1,800 on ad-hoc queue (abort) | dynamic | Queue | Ad-hoc users | Kills legit long queries |

```sql
ALTER USER bi_tableau SET statement_timeout TO 300000;
ALTER USER bi_tableau SESSION TIMEOUT 1800;
```

> ⚠️ Danger: `statement_timeout = 0` (the default) lets one bad cross join run for hours and hold WLM memory. Always set a cluster-wide ceiling, and raise it only per session for known long jobs.

### C.12 Background jobs

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `auto_analyze` | Background statistics | bool | **true** | true | restart ⚠️ VERIFY | Plan quality | Never off in prod | Small background load |
| Automatic vacuum delete/sort | Reclaim deleted rows, sort | — | always on | — | not configurable (managed) | Scan speed | — | Runs when load is low; may lag behind heavy churn |
| ATO (Automatic Table Optimization) | Changes dist/sort/encoding for `AUTO` tables | per table | on for tables created with `AUTO` (default) | keep `AUTO` unless you have a measured reason | dynamic (DDL) | Table layout | — | Background rewrites |
| Maintenance window | Weekly patch time | 30 min | assigned by AWS | low-traffic hour | managed-service only | Restart | Always pick yours | Patching restarts cluster |

```sql
ALTER TABLE foodrun.deliveries ALTER DISTSTYLE AUTO;
ALTER TABLE foodrun.deliveries ALTER SORTKEY AUTO;
ALTER TABLE foodrun.deliveries ALTER ENCODE AUTO;
```

### C.13 Logging

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Audit logging (connection, user, user activity logs) | Who connected / changed users / ran what | — | off | on → CloudWatch Logs (easier) or S3 | managed-service only | Compliance | All prod | Log storage |
| `enable_user_activity_logging` | Include every query's text in the user activity log | bool | **false** | true in prod | restart | Log volume | Audit needs | Log volume |

```bash
aws redshift enable-logging --cluster-identifier foodrun-dw \
  --log-destination-type cloudwatch --log-exports connectionlog userlog useractivitylog
```

### C.14 Security

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `require_ssl` | Reject non-TLS connections | bool | **true** (default since 2025-01-10; older custom groups may be false) | true | restart | Clients | Check old parameter groups | Old clients without TLS fail |
| `use_fips_ssl` | FIPS-validated TLS | bool | **false** | true only if required | restart | Clients | FedRAMP etc. | Fewer cipher suites |
| Encryption (KMS) | At-rest encryption | flag + key | encrypted by default for new clusters ⚠️ VERIFY | customer-managed KMS key | managed-service only (re-encrypt is a resize-like operation) | Data at rest | Always | KMS key management |

### C.15 Resource limits

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Serverless usage limit | RPU-hours per day/week/month; action log / emit-metric / deactivate | RPU-hours | none | prod: emit-metric at 80% of budget; dev: deactivate | managed-service only | Cost | Always | Deactivate stops all queries |
| Provisioned usage limits | Cap concurrency scaling time, Spectrum TB, cross-Region sharing | minutes / TB | none | concurrency scaling 60 min/day | managed-service only | Cost | Always if feature used | Disable = queries queue |
| QMR rules | Log / hop / abort / change priority on metrics | per rule | none (auto WLM has none) | see [F.10](#f10-workload-management-wlm-in-depth) | dynamic | Runaway queries | Always for ad-hoc | False positives |
| Serverless query limits | Per-workgroup limits such as `max_query_execution_time` (other metrics in the console) | varies | none | as QMR | managed-service only | Runaway queries | Always | — |

```bash
aws redshift-serverless create-usage-limit \
  --resource-arn <workgroup-arn> --usage-type serverless-compute \
  --amount 200 --period daily --breach-action emit-metric
aws redshift create-usage-limit --cluster-identifier foodrun-dw \
  --feature-type concurrency-scaling --limit-type time --amount 60 --period daily --breach-action disable
```

**Terraform sketch (parameter group + Serverless):**

```hcl
resource "aws_redshift_parameter_group" "foodrun" {
  name   = "foodrun-pg"
  family = "redshift-2.0"
  parameter { name = "require_ssl"                  value = "true" }
  parameter { name = "statement_timeout"            value = "3600000" }
  parameter { name = "enable_user_activity_logging" value = "true" }
  parameter { name = "max_concurrency_scaling_clusters" value = "2" }
  parameter {
    name  = "wlm_json_configuration"
    value = jsonencode([
      { query_group = ["etl"], user_group = ["etl"], auto_wlm = true, priority = "low",  concurrency_scaling = "off" },
      { user_group = ["bi"],   auto_wlm = true, priority = "high", concurrency_scaling = "auto" },
      { auto_wlm = true, priority = "normal" },
      { short_query_queue = true }
    ])
  }
}

resource "aws_redshiftserverless_workgroup" "foodrun" {
  workgroup_name = "foodrun-wg"
  namespace_name = "foodrun"
  base_capacity  = 32
  max_capacity   = 128
  config_parameter { parameter_key = "max_query_execution_time" parameter_value = "3600" }
  config_parameter { parameter_key = "require_ssl"              parameter_value = "true" }
}
```

> ⚠️ Danger: changing `wlm_json_configuration` between auto and manual WLM, and some static WLM properties, only take effect after a **reboot**. A maintenance restart does **not** apply pending parameter changes. Plan a reboot in a quiet window and check `aws redshift describe-clusters --query 'Clusters[0].ClusterParameterGroups'` for `pending-reboot`.

**Official docs:** [Parameter groups](https://docs.aws.amazon.com/redshift/latest/mgmt/working-with-parameter-groups.html) · [WLM configuration](https://docs.aws.amazon.com/redshift/latest/mgmt/workload-mgmt-config.html) · [Serverless capacity](https://docs.aws.amazon.com/redshift/latest/mgmt/serverless-capacity.html) · [Usage limits](https://docs.aws.amazon.com/redshift/latest/mgmt/managing-cluster-usage-limits.html) · [Quotas and limits](https://docs.aws.amazon.com/redshift/latest/mgmt/amazon-redshift-limits.html)

---

## D. Connection Management & Pooling

### D.1 How does Redshift handle connections?

Every client connection lands on the **leader node** (or the Serverless endpoint). The leader parses, plans and compiles, then sends work to the compute slices. Each connection costs leader memory and a session process. Redshift is built for **tens to hundreds of concurrent queries, not thousands**. Extra queries simply wait in WLM queues. The connection count itself is capped at **2,000** per RA3/RG cluster or Serverless workgroup.

The important split:

- **Connections**: how many clients are logged in. Cheap while idle, up to 2,000.
- **Running queries**: how many queries actually run at once. Decided by WLM (auto WLM picks the number; manual WLM has at most 50 slots). Everything else queues.

So opening more connections does **not** give you more throughput. It only adds more queued queries.

### D.2 Is there a built-in pooler?

**No.** There is no server-side pooler. Your options:

| Option | Label | Notes |
|---|---|---|
| Client-side pool in the app (HikariCP, `redshift_connector` + your own pool, SQLAlchemy `QueuePool`) | External tool (OSS) | Best default for apps and services |
| pgbouncer in front of Redshift | External tool (OSS) | Works because Redshift speaks the PG protocol; use **session** mode ⚠️ VERIFY transaction mode with your drivers |
| **Redshift Data API** (HTTP, no persistent connection) | Managed-service only | Async calls; no pool needed; good for Lambda, Step Functions, serverless apps |
| BI tool built-in pools (Tableau, Power BI gateway, QuickSight) | External tool (commercial) / Managed-service only | Cap them with `ALTER USER ... CONNECTION LIMIT` |

### D.3 Recommended pool size

Start from WLM concurrency, not CPU cores:

```
pool_size_per_app ≈ (queries you want running at once for that app) + 2 spare
total of all pools ≤ about 2 × (expected concurrent running queries)   # extra ones just queue
```

FoodRun example: auto WLM usually runs about 10–25 queries at once on a 4-node ra3.4xlarge ⚠️ VERIFY for your cluster in `SYS_QUERY_HISTORY`.
- BI pool: 20
- dbt: 8 threads
- Airflow loaders: 4
- API service through the Data API: no pool

### D.4 Pool settings that matter

| Setting | Starting point | Why |
|---|---|---|
| Max pool size | 10–20 per service | More just queues in WLM |
| Min idle | 0–2 | Idle sessions still count toward 2,000 and the idle timeout |
| Max lifetime | 30 min (below the 1 h Serverless idle timeout) | Avoid server-side kills; pick up DNS changes after failover/relocation |
| Idle timeout | 5–10 min | Release sessions |
| Connection timeout | 10–30 s | Serverless may resume or scale; first connect can be slower |
| Validation query | `SELECT 1` (or driver `isValid`) | Cheap; served by the leader |
| TCP keepalive | on | NAT gateways and load balancers drop idle TCP |

### D.5 Driver examples

**JDBC (Redshift JDBC 2.x) + HikariCP:**

```properties
jdbcUrl=jdbc:redshift://<endpoint>:5439/foodrun?ssl=true&sslmode=verify-full&tcpKeepAlive=true&ApplicationName=foodrun-api
# IAM auth instead of a password:
# jdbcUrl=jdbc:redshift:iam://<cluster-id>:<region>/foodrun?DbUser=<db-user>&AutoCreate=false
maximumPoolSize=15
minimumIdle=2
maxLifetime=1800000
idleTimeout=300000
connectionTimeout=30000
```

**Python (`redshift_connector`, the AWS driver):**

```python
import redshift_connector
conn = redshift_connector.connect(
    iam=True,
    cluster_identifier="foodrun-dw",      # or: host="<workgroup endpoint>", is_serverless=True, serverless_work_group="foodrun-wg"
    database="foodrun",
    db_user="fr_analyst",
    region="<region>",
    ssl=True, sslmode="verify-full",
    timeout=30,
)
conn.autocommit = True
with conn.cursor() as cur:
    cur.execute("select restaurant_id, count(*) from foodrun.orders where order_ts >= %s group by 1", ("2026-12-01",))
    rows = cur.fetchall()
```

**Data API (no connection pool at all):**

```bash
id=$(aws redshift-data execute-statement --workgroup-name foodrun-wg --database foodrun \
      --sql "select count(*) from foodrun.orders where order_ts::date = current_date" \
      --query Id --output text)
aws redshift-data describe-statement --id "$id"
aws redshift-data get-statement-result --id "$id"
```

Data API rate limits (per account per Region): ExecuteStatement 30 TPS, BatchExecuteStatement 20, DescribeStatement 100, GetStatementResult 20, CancelStatement 3. Poll `DescribeStatement` with back-off rather than in a tight loop.

**Node.js:** `pg` with `ssl: { rejectUnauthorized: true }`, `max: 10`, or `@aws-sdk/client-redshift-data`. **Go:** `pgx` / `pgxpool` (Redshift does not support every PG feature; disable automatic prepared-statement caching if you see errors ⚠️ VERIFY). **.NET:** `Npgsql` with `Server Compatibility Mode=Redshift` ⚠️ VERIFY, or the official Redshift ODBC 2.x driver.

### D.6 pgbouncer in front of Redshift

```ini
[databases]
foodrun = host=<cluster-endpoint>.redshift.amazonaws.com port=5439 dbname=foodrun

[pgbouncer]
listen_addr = 0.0.0.0
listen_port = 6432
auth_type = scram-sha-256          ; client → pgbouncer; Redshift itself uses md5/sha256/IAM
auth_file = /etc/pgbouncer/userlist.txt
pool_mode = session                ; safest: temp tables, SET, query_group survive
default_pool_size = 20
max_client_conn = 500
reserve_pool_size = 5
server_lifetime = 1800
server_idle_timeout = 300
server_reset_query = ''            ; ⚠️ VERIFY: DISCARD ALL is not supported on Redshift
ignore_startup_parameters = extra_float_digits,search_path
server_tls_sslmode = require       ; Redshift requires TLS by default
tcp_keepalive = 1
```

> ⚠️ Danger: in `transaction` pool mode, session state (`SET query_group`, `SET statement_timeout`, temp tables, `SET SESSION AUTHORIZATION`) leaks between clients. That can route an ad-hoc query to the ETL queue, or worse. Use session mode unless every client is stateless.

### D.7 Timeouts and idle sessions

- Idle **session** timeout: 4 h provisioned / 1 h Serverless by default. Override per user with `ALTER USER <u> SESSION TIMEOUT <seconds>`.
- Idle **transaction** timeout: 6 h, fixed. An open transaction blocks vacuum and can hold locks. Use autocommit in BI tools.
- `statement_timeout` limits running time ([C.11](#c11-timeouts)).

```sql
-- Who is connected, and since when (provisioned)
SELECT process AS pid, user_name, db_name, starttime, trim(application_name) AS app
FROM stv_sessions ORDER BY starttime;

-- Sessions and their state (works on Serverless too)
SELECT session_id, user_id, database_name, start_time, status, session_timeout
FROM sys_session_history WHERE end_time IS NULL ORDER BY start_time;

-- Kill one
SELECT pg_terminate_backend(<pid>);
```

### D.8 Read replicas and routing

There are **no read replicas**. For read scale-out:

1. **Concurrency scaling** adds transient clusters for queued reads (and some writes) automatically ([G.3](#g3-concurrency-scaling)).
2. **Data sharing**: one producer writes; several consumer clusters or workgroups read live data with their own compute. Route BI to a consumer and ETL to the producer.
3. **Multi-AZ** keeps a second AZ of compute, and can serve read *and* write queries from both ⚠️ VERIFY; it is mainly for availability.

### D.9 Connection storms

Symptoms: a dashboard opens hundreds of connections at 09:00, or a failover makes all apps reconnect at once. Defences:
- per-user `CONNECTION LIMIT`
- pool max size
- jittered retry with exponential back-off in clients
- Data API for bursty serverless callers
- for Serverless, keep `base-capacity` high enough that the morning burst does not wait for scale-up

### D.10 Monitoring connections

```sql
SELECT count(*) AS sessions, user_name
FROM stv_sessions GROUP BY user_name ORDER BY 1 DESC;

SELECT event, recordtime, remotehost, username, application_name
FROM stl_connection_log
WHERE recordtime > dateadd(hour,-1,getdate()) ORDER BY recordtime DESC LIMIT 50;
```

CloudWatch: `DatabaseConnections` (provisioned). Alarm at 1,500 (75% of 2,000).

**Official docs:** [Connecting to Redshift](https://docs.aws.amazon.com/redshift/latest/mgmt/connecting-to-cluster.html) · [JDBC 2.x driver](https://docs.aws.amazon.com/redshift/latest/mgmt/jdbc20-install.html) · [Python connector](https://docs.aws.amazon.com/redshift/latest/mgmt/python-redshift-driver.html) · [Data API](https://docs.aws.amazon.com/redshift/latest/mgmt/data-api.html) · [Quotas (connections)](https://docs.aws.amazon.com/redshift/latest/mgmt/amazon-redshift-limits.html)

---

## E. Caching & Resource Optimization

Redshift has several caches and "pre-compute" features. Each one has a clear use and a clear limit.

### E.1 Result cache

- **What**: the leader node keeps the results of recent `SELECT`s. An identical query is answered from cache **without using compute**, if the underlying tables have not changed and the user has permission.
- **Default**: on (`enable_result_cache_for_session`).
- **Will not be used** when:
  - the query uses non-deterministic functions (`getdate()`, `random()`, `current_timestamp`)
  - the result is too large ⚠️ VERIFY limits
  - it reads external (Spectrum) tables. Since Patch 208, Iceberg results *can* be cached ⚠️ VERIFY scope.
  - it is a system table query
  - the source table changed
- **Check hits**:

```sql
SELECT result_cache_hit, count(*), round(avg(elapsed_time)/1e6,2) AS avg_s
FROM sys_query_history
WHERE start_time > dateadd(day,-1,getdate()) AND query_type = 'SELECT'
GROUP BY 1;
```

**FoodRun tip**: replace `order_ts >= getdate() - 7` in dashboards with a literal date or `current_date - 7`. Literal dates can hit the cache; `getdate()` cannot ⚠️ VERIFY that `current_date` is cache-friendly.

### E.2 Compiled code (segment) cache

Each query is compiled to machine code. Compiled segments are cached and shared across sessions; Redshift also has a serverless compilation farm. The first run of a new query shape can be noticeably slower. Repeat queries with different literals reuse the compiled code.
- Label: Native, not configurable.
- See compile time per query in `SYS_QUERY_DETAIL` (`compile_time`) ⚠️ VERIFY column name, or `SVL_COMPILE` (provisioned).

### E.3 Materialized views (MVs)

| Feature | What it does | Label |
|---|---|---|
| `CREATE MATERIALIZED VIEW` | Stores a query result | Native |
| Incremental refresh | Refreshes only changed rows for supported SQL (joins, aggregates, some outer joins) | Native |
| `AUTO REFRESH YES` | Refreshes in the background when base tables change; interval configurable since Patch 206 ⚠️ VERIFY syntax | Native |
| Automatic query rewrite | Uses an MV for a query that does not name it | Native |
| **Automated MVs** (`auto_mv`) | Redshift creates and drops MVs from your workload | Native |
| Streaming ingestion MV | MV on Kinesis/MSK streams | Native |
| MVs on Iceberg / data lake tables (Patch 205) | Pre-compute lake data | Native |

```sql
CREATE MATERIALIZED VIEW foodrun.mv_daily_restaurant_sales
BACKUP NO
AUTO REFRESH YES
AS
SELECT o.restaurant_id,
       trunc(o.order_ts)        AS order_day,
       count(*)                  AS orders,
       sum(o.total_amount)       AS revenue
FROM foodrun.orders o
GROUP BY 1,2;

REFRESH MATERIALIZED VIEW foodrun.mv_daily_restaurant_sales;   -- manual refresh

SELECT mv_name, state, refresh_type, start_time, end_time, status
FROM sys_mv_refresh_history ORDER BY start_time DESC LIMIT 20;

SELECT name, is_stale, state, autorefresh, autorewrite
FROM stv_mv_info WHERE schema = 'foodrun';
```

`state` / `refresh_type` show whether a refresh was **incremental** or **full** (recompute). A full recompute on a large table is expensive. Rewrite the MV so it qualifies for incremental refresh ⚠️ VERIFY the column values in SYS_MV_REFRESH_HISTORY.

> ⚠️ Danger: `AUTO REFRESH YES` on an MV over a table that gets thousands of small inserts per hour can keep the cluster busy with refreshes. Check `SYS_MV_REFRESH_HISTORY` after you turn it on.

### E.4 Local SSD cache of managed storage (RA3 / RG / Serverless)

Hot blocks live on local NVMe SSD; the full copy lives in Redshift Managed Storage (RMS, backed by S3). Redshift moves blocks by temperature, and you cannot configure it. Keep the **hot working set** (for example the last 90 days of `orders`) smaller than the cache by using good sort keys, so scans touch fewer blocks. Watch `ReadLatency` and `SYS_QUERY_DETAIL` blocks read from remote ⚠️ VERIFY column names.

### E.5 Automatic Table Optimization (ATO) and Advisor

- `DISTSTYLE AUTO`, `SORTKEY AUTO` and `ENCODE AUTO` are the defaults when you omit them. Redshift watches queries and changes the layout in the background.
- `SVV_ALTER_TABLE_RECOMMENDATIONS` shows pending recommendations. `SVL_AUTO_WORKER_ACTION` shows what ATO did.
- **Advisor** (console) suggests sort/dist keys, compression, COPY file splitting, and more.

```sql
SELECT type, database, table_id, group_id, ddl, auto_eligible
FROM svv_alter_table_recommendations;

SELECT table_id, type, status, eventtime, previous_state
FROM svl_auto_worker_action ORDER BY eventtime DESC LIMIT 20;
```

### E.6 Concurrency scaling

Adds transient clusters when queries queue (provisioned, and only for queues with `concurrency_scaling = auto`). Billed per second after free credits ⚠️ VERIFY current credit rule: historically 1 free hour per 24 h of main-cluster runtime, up to 30 h banked.
- Supports reads, and COPY / INSERT / DELETE / UPDATE / CTAS on RA3 ⚠️ VERIFY current list. Temp tables are supported since Patch 208.
- Serverless scales itself; this setting does not apply there.

### E.7 Compression and memory efficiency

- `ENCODE AUTO` (default) usually picks **AZ64** for numbers/dates/timestamps and **LZO/ZSTD** for strings.
- Leave the **first sort-key column raw** or lightly compressed if many queries filter on it. Redshift handles this with ENCODE AUTO ⚠️ VERIFY current guidance.
- Use the narrowest types: `VARCHAR(64)` not `VARCHAR(65535)`. Redshift allocates memory for the declared width during some operations, so wide columns cause spills.
- `ANALYZE COMPRESSION foodrun.app_events;` suggests encodings (it takes a lock, so run it off-peak).

### E.8 Data lake caching and external tables

Spectrum / external tables read S3 on every query, with no Redshift cache except the Iceberg result cache (Patch 208). For hot external data, either:
1. load it into a local table, or
2. create an MV over the external table (incremental for Iceberg since Patch 205).

**Official docs:** [Result caching](https://docs.aws.amazon.com/redshift/latest/dg/c_challenges_achieving_high_performance_queries.html#result-caching) · [Materialized views](https://docs.aws.amazon.com/redshift/latest/dg/materialized-view-overview.html) · [Automatic table optimization](https://docs.aws.amazon.com/redshift/latest/dg/t_Creating_tables.html) · [Concurrency scaling](https://docs.aws.amazon.com/redshift/latest/dg/concurrency-scaling.html) · [Compression encodings](https://docs.aws.amazon.com/redshift/latest/dg/c_Compression_encodings.html)

---

## F. Performance Tuning

Four things decide most Redshift performance:
1. **Read fewer blocks**: sort keys and zone maps.
2. **Move less data between nodes**: distribution.
3. **Keep tables healthy**: sorted, vacuumed, analyzed.
4. **Do not starve or overload WLM.**

### F.1 Reading EXPLAIN

```sql
EXPLAIN
SELECT r.cuisine, count(*) AS orders, sum(o.total_amount) AS revenue
FROM foodrun.orders o
JOIN foodrun.restaurants r ON r.restaurant_id = o.restaurant_id
WHERE o.order_ts >= '2026-12-01'
GROUP BY r.cuisine;
```

```
XN HashAggregate  (cost=...)
  ->  XN Hash Join DS_DIST_ALL_NONE  (cost=...)          <- restaurants is DISTSTYLE ALL: no data moved
        Hash Cond: ("outer".restaurant_id = "inner".restaurant_id)
        ->  XN Seq Scan on orders o  (cost=... rows=...)
              Filter: (order_ts >= '2026-12-01 00:00:00'::timestamp)   <- zone maps prune blocks if order_ts is the sort key
        ->  XN Hash  (cost=...)
              ->  XN Seq Scan on restaurants r
```

Join redistribution labels, from best to worst:

| Label | Meaning | Action |
|---|---|---|
| `DS_DIST_NONE` | Both tables already collocated on the join key | Ideal |
| `DS_DIST_ALL_NONE` | Inner table is `DISTSTYLE ALL` | Ideal for small dimensions |
| `DS_DIST_INNER` | Inner table redistributed | OK if inner is small |
| `DS_DIST_OUTER` | Outer table redistributed | Review keys |
| `DS_BCAST_INNER` | Inner table copied to every node | Bad for big inner tables; make it ALL or use the same DISTKEY |
| `DS_DIST_ALL_INNER` | Whole inner table sent to one slice | Usually means the outer is `DISTSTYLE ALL`; review |
| `DS_DIST_BOTH` | Both sides redistributed | Worst; fix distribution |

`EXPLAIN` shows the plan only. For **actual** rows, time and spills per step, use `SYS_QUERY_DETAIL` or the **Query Profiler** in Query Editor v2.

```sql
SELECT query_id, stream_id, segment_id, step_id, step_name, table_name,
       input_rows, output_rows, duration/1000 AS ms,
       spilled_block_local_disk, spilled_block_remote_disk
FROM sys_query_detail
WHERE query_id = <query_id>
ORDER BY stream_id, segment_id, step_id;
```

### F.2 Sort keys and zone maps (the "index" of Redshift)

Each 1 MB block stores min/max per column (a **zone map**). With a sort key on `order_ts`, a filter on `order_ts` skips almost every block.

| Type | Use when | FoodRun example |
|---|---|---|
| Compound (default type) | Filters mostly use the leading column(s) | `orders` SORTKEY(`order_ts`) |
| Interleaved | Equal filtering on several columns; rarely worth the extra vacuum cost | Avoid unless measured |
| `SORTKEY AUTO` | You are not sure yet | Default; ATO picks |

```sql
CREATE TABLE foodrun.orders (
  order_id       BIGINT       NOT NULL,
  customer_id    BIGINT       NOT NULL,
  restaurant_id  INT          NOT NULL,
  courier_id     INT,
  order_ts       TIMESTAMP    NOT NULL,
  status         VARCHAR(16)  NOT NULL,
  total_amount   DECIMAL(10,2)
)
DISTKEY (order_id)
COMPOUND SORTKEY (order_ts, restaurant_id);
```

Rules:
- Put the most common **range filter** column first, usually a timestamp.
- Do not wrap the sort column in functions in `WHERE`. `WHERE trunc(order_ts) = '2026-12-01'` can prune less well than `WHERE order_ts >= '2026-12-01' AND order_ts < '2026-12-02'` ⚠️ VERIFY current optimizer behaviour.
- Check effectiveness:

```sql
SELECT query_id, table_name, input_rows, output_rows, is_rrscan
FROM sys_query_detail
WHERE query_id = <query_id> AND step_name = 'scan';    -- ⚠️ VERIFY is_rrscan availability in SYS views; STL_SCAN has is_rrscan
```

### F.3 Distribution

| Style | Use for | FoodRun |
|---|---|---|
| `KEY` | Large tables joined on the same column | `orders` and `order_items` both `DISTKEY(order_id)` → `DS_DIST_NONE` join |
| `ALL` | Small, slow-changing dimensions (a few million rows or less) | `restaurants`, `couriers` |
| `EVEN` | No dominant join; staging | `app_events` staging |
| `AUTO` | Default; starts ALL for small tables, moves to KEY/EVEN as they grow | New tables |

Skew check:

```sql
SELECT "table", diststyle, tbl_rows, skew_rows, skew_sortkey1, unsorted, stats_off, pct_used
FROM svv_table_info
WHERE schema = 'foodrun'
ORDER BY skew_rows DESC NULLS LAST;
```

`skew_rows` above about **2–4** means one slice holds far more rows than another, so that slice finishes last. Do not use low-cardinality or null-heavy columns (`status`, `courier_id` with many nulls) as DISTKEY.

### F.4 Loading fast (COPY)

- Always load with **`COPY`** from S3, never with many single-row `INSERT`s.
- Split input into files whose **count is a multiple of the slice count**, each about 1 MB–1 GB compressed after compression. Use Parquet/ORC where possible.
- Use a manifest, or `COPY ... JOB CREATE` (auto-copy from S3) for continuous file arrival.
- Use `IAM_ROLE default` (or `IAM_ROLE 'SESSION'` since Patch 205 for identity propagation).

```sql
COPY foodrun.orders
FROM 's3://<bucket>/foodrun/orders/2026/12/17/'
IAM_ROLE default
FORMAT AS PARQUET;

-- Errors and stats
SELECT * FROM sys_load_error_detail ORDER BY start_time DESC LIMIT 20;
SELECT table_name, loaded_rows, loaded_bytes, file_format, duration/1e6 AS s
FROM sys_load_history ORDER BY start_time DESC LIMIT 20;
```

- **Upserts**: `MERGE` (native) or the staging table + `DELETE ... USING` + `INSERT` pattern, inside **one transaction**, as a batch.
- **Deep copy** (`CREATE TABLE new AS SELECT ...` / `INSERT INTO new SELECT * FROM old`) is often faster than `VACUUM FULL` on a very unsorted table.

### F.5 Spectrum / data lake queries

- Partition external tables by the columns you filter on (`event_date`). Since `ALTER TABLE ADD PARTITION` adds at most 100 partitions at once, prefer Glue crawlers / partition projection ⚠️ VERIFY Redshift support for projection.
- Use Parquet/ORC with good row-group sizes, and prune columns: `SELECT *` on external tables scans everything and bills by bytes scanned.
- Push filters and aggregations down. Check with `SVL_S3QUERY_SUMMARY` / `SYS_EXTERNAL_QUERY_DETAIL`.
- S3 data must be in the **same Region** as the cluster.

### F.6 Vacuum, sort and analyze

Auto vacuum delete/sort and `auto_analyze` run in the background. Step in manually when `svv_table_info.unsorted` > 20% or `stats_off` > 10 on big tables after a large load.

```sql
VACUUM DELETE ONLY foodrun.orders;                  -- reclaim deleted rows
VACUUM SORT ONLY foodrun.orders TO 95 PERCENT;      -- sort, stop at 95%
VACUUM RECLUSTER foodrun.app_events;                -- sort only the unsorted part (fast, for big append tables)
VACUUM foodrun.orders BOOST;                        -- more resources; blocks concurrent deletes/updates
ANALYZE foodrun.orders PREDICATE COLUMNS;           -- stats only for columns used in filters/joins

SELECT table_name, status, vacuum_type, start_time, end_time FROM sys_vacuum_history ORDER BY start_time DESC LIMIT 20;
SELECT table_id, status, start_time, end_time FROM sys_analyze_history ORDER BY start_time DESC LIMIT 20;
```

Vacuum BOOST on Serverless needs base capacity of at least 8 RPU.

### F.7 Writing efficient SQL

- Select only the columns you need. In a column store, each extra column costs I/O.
- Filter on the sort key with plain comparisons.
- Join on the distribution key when you can.
- Prefer `UNION ALL` to `UNION` unless you need de-duplication.
- Use `APPROXIMATE COUNT(DISTINCT ...)` / `APPROXIMATE PERCENTILE_DISC` for dashboards.
- Avoid cross joins and nested-loop joins (`STL_ALERT_EVENT_LOG` will flag them).
- Use `QUALIFY` for "latest row per key" instead of a self-join:

```sql
SELECT *
FROM foodrun.deliveries
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY updated_at DESC) = 1;
```

### F.8 Alerts the engine already raises

```sql
SELECT query, trim(event) AS event, trim(solution) AS solution, event_time
FROM stl_alert_event_log
WHERE event_time > dateadd(day,-1,getdate())
ORDER BY event_time DESC LIMIT 50;
```

Typical events and what they mean:
- "Missing query planner statistics": run ANALYZE.
- "Very selective query filter": consider a better sort key.
- "Nested Loop Join in the query plan": add a join condition.
- "Distributed a large number of rows across the network": review DISTKEY.
- "Scanned a large number of deleted rows": run VACUUM.

### F.9 Locks

Redshift takes table-level locks: `AccessShareLock` for reads, `ShareRowExclusiveLock` for writes, `AccessExclusiveLock` for DDL and some ops. Long-running transactions holding locks are the usual cause of "my DDL hangs".

```sql
SELECT l.table_id, t."table", l.lock_owner_pid, l.lock_status, l.last_update
FROM stv_locks l LEFT JOIN svv_table_info t ON t.table_id = l.table_id
ORDER BY l.last_update;

SELECT xid, pid, txn_owner, txn_db, lock_mode, relation, granted, txn_start
FROM svv_transactions ORDER BY txn_start;
```

### F.10 Workload management (WLM) in depth

**Auto WLM** (default, recommended) decides concurrency and memory per query. You give each queue a **priority**: `highest`, `high`, `normal`, `low`, `lowest`, or `critical` (critical only one at a time, superuser only ⚠️ VERIFY).

**Short Query Acceleration (SQA)** runs short queries in a fast lane. It is on by default with auto WLM.

**Query monitoring rules (QMR)**: up to 25 rules per queue ⚠️ VERIFY count. Actions:
- `log`
- `hop` (manual WLM only)
- `abort`
- `change_priority` (auto WLM only)

FoodRun WLM JSON (auto WLM):

```json
[
  { "user_group": ["etl"], "query_group": ["etl"], "auto_wlm": true,
    "priority": "low", "concurrency_scaling": "off",
    "rules": [
      { "rule_name": "etl_spill_guard",
        "predicate": [ { "metric_name": "query_temp_blocks_to_disk", "operator": ">", "value": 100000 } ],
        "action": "log" } ] },
  { "user_group": ["bi"], "auto_wlm": true, "priority": "high", "concurrency_scaling": "auto",
    "rules": [
      { "rule_name": "bi_runaway",
        "predicate": [ { "metric_name": "query_execution_time", "operator": ">", "value": 300 } ],
        "action": "abort" } ] },
  { "user_group": ["adhoc"], "auto_wlm": true, "priority": "lowest",
    "rules": [
      { "rule_name": "adhoc_big_scan",
        "predicate": [ { "metric_name": "scan_row_count", "operator": ">", "value": 10000000000 } ],
        "action": "change_priority", "value": "lowest" },
      { "rule_name": "adhoc_nested_loop",
        "predicate": [ { "metric_name": "nested_loop_join_row_count", "operator": ">", "value": 1000000000 } ],
        "action": "abort" } ] },
  { "auto_wlm": true, "priority": "normal" },
  { "short_query_queue": true }
]
```

Apply it:

```bash
aws redshift modify-cluster-parameter-group --parameter-group-name foodrun-pg \
  --parameters ParameterName=wlm_json_configuration,ParameterValue="$(jq -c . wlm.json)",ApplyType=dynamic
```

Change priority at runtime (superuser or granted):

```sql
SELECT change_query_priority(<query_id>, 'high');
SELECT change_session_priority(<pid>, 'low');
SELECT change_user_priority('fr_analyst', 'lowest');
```

Check where time goes:

```sql
SELECT user_id, service_class_name, query_priority,
       count(*) AS q,
       round(avg(queue_time)/1e6,2)     AS avg_queue_s,
       round(avg(execution_time)/1e6,2) AS avg_exec_s
FROM sys_query_history
WHERE start_time > dateadd(hour,-24,getdate())
GROUP BY 1,2,3 ORDER BY avg_queue_s DESC;
```

> ⚠️ Danger: with manual WLM, setting `wlm_query_slot_count` close to the queue's concurrency makes one session take the whole queue's memory, and every other query in that queue waits. Reset it right after the big statement.

### F.11 Serverless-specific tuning

- **Base RPU** sets the starting speed; small base values suit spiky low-volume use.
- Use AI-driven scaling (price-performance target) when the workload varies. Watch for 1–3 days after you change it.
- Long queries that scale up mid-run keep the capacity they started with ⚠️ VERIFY.
- `SYS_QUERY_HISTORY.compute_type` shows whether a query ran on main or scaled compute ⚠️ VERIFY values.

**Official docs:** [Query performance tuning](https://docs.aws.amazon.com/redshift/latest/dg/c-optimizing-query-performance.html) · [Query plan](https://docs.aws.amazon.com/redshift/latest/dg/c-the-query-plan.html) · [Sort keys](https://docs.aws.amazon.com/redshift/latest/dg/t_Sorting_data.html) · [Distribution styles](https://docs.aws.amazon.com/redshift/latest/dg/c_choosing_dist_sort.html) · [Loading best practices](https://docs.aws.amazon.com/redshift/latest/dg/c_loading-data-best-practices.html) · [Auto WLM](https://docs.aws.amazon.com/redshift/latest/dg/automatic-wlm.html) · [QMR](https://docs.aws.amazon.com/redshift/latest/dg/cm-c-wlm-query-monitoring-rules.html)

---

## G. Scalability & High Availability

### G.1 Scaling options at a glance

| Option | Direction | Downtime | Typical time | Label |
|---|---|---|---|---|
| **Elastic resize** | Add/remove nodes, or change node type | Short pause; connections dropped briefly, queries may be cancelled ⚠️ VERIFY | ~10–15 min | Managed-service only |
| **Classic resize** | Any node type/count change elastic cannot do | Cluster **read-only** for hours–days | Long | Managed-service only |
| Snapshot + restore to new size | Any | New endpoint; cut over yourself | Depends on size | Managed-service only |
| **Concurrency scaling** | More concurrent queries (not bigger queries) | None | Seconds | Native (paid edition / license) beyond free credits |
| **Serverless base/max RPU** | Bigger or smaller compute | Editing base may cancel running queries | Minutes | Managed-service only |
| **Data sharing** | Separate compute per team on the same data | None | — | Native |
| Pause / resume (provisioned) | Stop compute billing | Cluster unavailable while paused | Minutes | Managed-service only |

```bash
aws redshift resize-cluster --cluster-identifier foodrun-dw --node-type ra3.4xlarge --number-of-nodes 4   # elastic by default
aws redshift resize-cluster --cluster-identifier foodrun-dw --number-of-nodes 6 --classic                  # classic
aws redshift describe-resize --cluster-identifier foodrun-dw
```

> ⚠️ Danger: a **classic resize** keeps the cluster read-only for its whole duration, which can be many hours for large clusters. Schedule it, warn users, and test the duration on a snapshot restore first. Prefer elastic resize.

### G.2 Vertical vs horizontal

- **Horizontal** (more nodes): more slices, more parallel scan, more storage/cache. This is the usual answer for a growing warehouse.
- **Vertical** (bigger node type): more memory per slice, so fewer spills for big joins and sorts.
- Moving **DC2 → RA3/RG**: separates storage from compute; DC2 is legacy ⚠️ VERIFY retirement date.

### G.3 Concurrency scaling

- Turn it on per WLM queue (`"concurrency_scaling": "auto"`).
- Cap clusters with `max_concurrency_scaling_clusters` (default 1, max 10 adjustable).
- Cap spend with a usage limit (`--feature-type concurrency-scaling`).

Watch:
- `ConcurrencyScalingActiveClusters`, `ConcurrencyScalingSeconds` (CloudWatch)
- `SYS_QUERY_HISTORY.compute_type` ⚠️ VERIFY

### G.4 Data sharing for isolation

```sql
-- On the producer (ETL cluster)
CREATE DATASHARE foodrun_share;
ALTER DATASHARE foodrun_share ADD SCHEMA foodrun;
ALTER DATASHARE foodrun_share ADD ALL TABLES IN SCHEMA foodrun;
GRANT USAGE ON DATASHARE foodrun_share TO NAMESPACE '<consumer-namespace-guid>';

-- On the consumer (BI workgroup)
CREATE DATABASE foodrun_shared FROM DATASHARE foodrun_share OF NAMESPACE '<producer-namespace-guid>';
SELECT count(*) FROM foodrun_shared.foodrun.orders;
```

Writes through data sharing (multi-warehouse writes) let several warehouses write to the same database ⚠️ VERIFY GA scope. Cross-account and cross-Region sharing are supported; cross-Region data transfer is billed separately.

### G.5 High availability

| Failure | Provisioned single-AZ | Provisioned Multi-AZ | Serverless |
|---|---|---|---|
| Node failure | Auto-replaced; queries fail and must be retried; minutes of disruption | Same | Handled by AWS |
| AZ failure | Cluster unavailable until AZ recovers, or **relocate** (RA3, if relocation enabled) | Fails over to the other AZ; same endpoint; RTO about minutes ⚠️ VERIFY | Recovered by AWS ⚠️ VERIFY RTO |
| Region failure | Restore from cross-Region snapshot copy | Same | Restore from cross-Region snapshot/recovery point copy ⚠️ VERIFY |
| Bad data / dropped table | Restore table from snapshot | Same | Restore table from snapshot/recovery point |

```bash
aws redshift modify-cluster --cluster-identifier foodrun-dw --availability-zone-relocation
aws redshift modify-cluster --cluster-identifier foodrun-dw --multi-az
aws redshift failover-primary-compute --cluster-identifier foodrun-dw     # test Multi-AZ failover
```

### G.6 Backups, RPO and RTO

| Mechanism | Frequency | Retention | RPO | RTO | Label |
|---|---|---|---|---|---|
| Automated snapshots (provisioned) | About every 8 h or 5 GB per node of changes | Default 1 day ⚠️ VERIFY, up to 35 | ≤ 8 h | Restore: minutes to hours (RA3 restores are lazy: queryable fast, then hydrate) | Managed-service only |
| Manual snapshots | On demand / scheduled | Until deleted (or set days) | Your schedule | Same | Managed-service only |
| Serverless recovery points | Every 30 min | 24 h | 30 min | Minutes–hours | Managed-service only |
| Serverless snapshots | Manual / scheduled ⚠️ VERIFY | Until deleted | Your schedule | Same | Managed-service only |
| Cross-Region snapshot copy | Follows snapshots | Configurable | ≤ snapshot interval + copy time | Restore in other Region | Managed-service only |
| Table restore | From any snapshot | — | Snapshot time | Minutes | Managed-service only |
| `UNLOAD` to S3 (Parquet) | Your schedule | S3 lifecycle | Your schedule | Reload time | Native |

```bash
aws redshift create-cluster-snapshot --cluster-identifier foodrun-dw --snapshot-identifier foodrun-pre-migration-20261217
aws redshift restore-table-from-cluster-snapshot --cluster-identifier foodrun-dw \
  --snapshot-identifier <snapshot-id> --source-database-name foodrun --source-schema-name foodrun \
  --source-table-name orders --target-database-name foodrun --target-schema-name restore --new-table-name orders_20261216
aws redshift-serverless restore-from-recovery-point --namespace-name foodrun --workgroup-name foodrun-wg --recovery-point-id <id>
```

> ⚠️ Danger: `aws redshift delete-cluster --skip-final-cluster-snapshot` deletes the cluster **and its automated snapshots**. Always take a final snapshot (`--final-cluster-snapshot-identifier`) unless the data truly is disposable.

### G.7 Scaling limits to remember

- 128 RA3/RG nodes per cluster, 200 nodes per account per Region (adjustable).
- 2,000 connections per cluster/workgroup.
- Serverless base up to 512 RPU (1,024 in some Regions).
- 60 databases per provisioned cluster, 100 on Serverless.
- 9,900 schemas per database ⚠️ VERIFY; 200,000 tables (Serverless and large RA3).

**Official docs:** [Resizing clusters](https://docs.aws.amazon.com/redshift/latest/mgmt/resizing-cluster.html) · [Multi-AZ](https://docs.aws.amazon.com/redshift/latest/mgmt/managing-cluster-multi-az.html) · [Relocation](https://docs.aws.amazon.com/redshift/latest/mgmt/managing-cluster-recovery.html) · [Snapshots](https://docs.aws.amazon.com/redshift/latest/mgmt/working-with-snapshots.html) · [Serverless snapshots and recovery points](https://docs.aws.amazon.com/redshift/latest/mgmt/serverless-snapshots-recovery-points.html) · [Data sharing](https://docs.aws.amazon.com/redshift/latest/dg/datashare-overview.html)

---

## H. Resource Utilization & Cost Optimization

Prices change and differ by Region. **This guide gives no prices.** Use the [Redshift pricing page](https://aws.amazon.com/redshift/pricing/) and the AWS Pricing Calculator.

### H.1 What you pay for

| Meter | Provisioned | Serverless |
|---|---|---|
| Compute | Per node-hour, billed per second while running (not while paused); or Reserved Instances (1 or 3 years) | Per RPU-hour, billed per second **while queries run** (with a 60-second minimum per active period ⚠️ VERIFY) |
| Managed storage (RMS) | Per GB-month (RA3/RG) | Per GB-month |
| Concurrency scaling | Per second beyond free credits | Included in RPU usage |
| Spectrum / data lake queries | Per TB scanned | Included in RPU usage ⚠️ VERIFY |
| Backup storage | Manual snapshots and long retention beyond the free amount | Snapshots beyond recovery points |
| Data transfer | Cross-AZ / cross-Region / internet egress | Same |
| Multi-AZ | Second set of compute | — |

### H.2 Provisioned vs Serverless: which is cheaper?

- **Serverless** wins for: spiky or idle-heavy use (dev, nightly-only, a few dashboards), unknown size, small teams.
- **Provisioned + Reserved Instances** wins for: steady 24×7 load with high utilization. Reserved nodes are the biggest single discount for always-on clusters.
- Measure, don't guess: for a week, compare `SYS_SERVERLESS_USAGE` RPU-seconds × the RPU price with node-hours × node price (from the pricing page).

```sql
-- Serverless: compute used per day
SELECT trunc(start_time) AS day,
       round(sum(compute_seconds)/3600.0, 1) AS rpu_hours,
       max(compute_capacity) AS peak_rpu
FROM sys_serverless_usage
WHERE start_time > dateadd(day,-14,getdate())
GROUP BY 1 ORDER BY 1;
```

### H.3 Right-sizing provisioned clusters

- CPU sustained < 30% and disk < 50% for weeks → fewer nodes or a smaller node type.
- CPU high, many spills, queue waits → more nodes, or fix the top queries first (often cheaper).
- **Pause** dev/test clusters outside work hours with scheduled actions:

```bash
aws redshift create-scheduled-action --scheduled-action-name foodrun-dev-pause \
  --target-action '{"PauseCluster":{"ClusterIdentifier":"foodrun-dev"}}' \
  --schedule "cron(0 20 ? * MON-FRI *)" --iam-role arn:aws:iam::<account-id>:role/<scheduler-role>
aws redshift create-scheduled-action --scheduled-action-name foodrun-dev-resume \
  --target-action '{"ResumeCluster":{"ClusterIdentifier":"foodrun-dev"}}' \
  --schedule "cron(0 7 ? * MON-FRI *)" --iam-role arn:aws:iam::<account-id>:role/<scheduler-role>
```

Scheduled **resize** (for example 2 nodes at night, 6 during business hours) is also possible with `ResizeCluster` target actions.

### H.4 Right-sizing Serverless

- Start with a **small base** (8–32 RPU) and a **max** of 2–4× base. Use AI-driven scaling for variable loads.
- Set **usage limits**: `emit-metric` / `log` at 80% of budget, `deactivate` for dev workgroups.
- Separate workgroups per workload (ETL, BI, ad-hoc) so each has its own limits and its cost is visible.
- Idle Serverless costs **compute nothing**, but storage and snapshots still bill.

> ⚠️ Danger: setting `max-capacity` very high (for example 1,024 RPU) with no usage limit lets one runaway query or a looping job burn a month's budget in hours. Always pair max capacity with a usage limit and `max_query_execution_time`.

### H.5 Storage cost

- Drop or `UNLOAD` + drop old partitions of `app_events` (keep 13 months hot, archive the rest to S3 Parquet and query with Spectrum).
- `BACKUP NO` on rebuildable staging tables.
- Delete old manual snapshots; set retention on them.
- Compression (`ENCODE AUTO`) typically shrinks data several times; check `svv_table_info.encoded`.

```sql
UNLOAD ('SELECT * FROM foodrun.app_events WHERE event_ts < ''2025-12-01''')
TO 's3://<bucket>/archive/app_events/'
IAM_ROLE default
FORMAT AS PARQUET
PARTITION BY (event_date);
```

### H.6 Query cost hygiene

- Every query uses compute. On Serverless, cost is roughly RPU × seconds, so slow queries cost money directly.
- The top 20 queries by total time usually account for most of the bill:

```sql
SELECT left(query_text, 120) AS q, user_id, count(*) AS runs,
       round(sum(execution_time)/1e6/3600, 2) AS exec_hours,
       round(avg(execution_time)/1e6, 1)      AS avg_s
FROM sys_query_history
WHERE start_time > dateadd(day,-7,getdate()) AND status = 'success'
GROUP BY 1,2 ORDER BY exec_hours DESC LIMIT 20;
```

### H.7 Reserved nodes and Savings

- Reserved nodes: 1- or 3-year commitment for provisioned RA3/RG. Check coverage in Cost Explorer.
- Serverless reservations: a commitment option exists for Serverless RPU ⚠️ VERIFY name and terms on the pricing page.
- Tag clusters/workgroups (`team`, `env`, `cost-center`) and turn on cost allocation tags.

### H.8 Waste Hunt

- [ ] **Check** (idle provisioned clusters): `aws cloudwatch get-metric-statistics --namespace AWS/Redshift --metric-name CPUUtilization --dimensions Name=ClusterIdentifier,Value=<id> --statistics Average --period 86400 --start-time <14-days-ago> --end-time <now>`. Average < 5% means pause it, schedule it, or move it to Serverless.
- [ ] **Check** (dev clusters running at night): `aws redshift describe-scheduled-actions`. No pause action on dev/test means add one.
- [ ] **Check** (Serverless base too high): `SELECT max(compute_capacity), avg(compute_capacity) FROM sys_serverless_usage WHERE start_time > dateadd(day,-7,getdate());`. If the peak stays near base and queries are fast, try a lower base.
- [ ] **Check** (missing usage limits): `aws redshift-serverless list-usage-limits --resource-arn <workgroup-arn>` and `aws redshift describe-usage-limits --cluster-identifier <id>`. Empty means add them.
- [ ] **Check** (concurrency scaling spend): CloudWatch `ConcurrencyScalingSeconds` per day vs the free credit. Cap it with a usage limit.
- [ ] **Check** (unused tables): tables not scanned in 90 days:
  ```sql
  SELECT t."schema", t."table", t.size AS mb
  FROM svv_table_info t
  WHERE t.table_id NOT IN (SELECT DISTINCT table_id FROM sys_query_detail
                           WHERE start_time > dateadd(day,-90,getdate()) AND table_id IS NOT NULL)
  ORDER BY t.size DESC LIMIT 50;   -- ⚠️ VERIFY: SYS view retention may be shorter than 90 days; keep your own history
  ```
- [ ] **Check** (huge staging tables): `SELECT "schema","table",size FROM svv_table_info WHERE "schema" LIKE 'stag%' ORDER BY size DESC;`. Truncate after use, mark `BACKUP NO`.
- [ ] **Check** (old manual snapshots): `aws redshift describe-cluster-snapshots --snapshot-type manual --end-time <cutoff-date> --query 'Snapshots[].[SnapshotIdentifier,TotalBackupSizeInMegaBytes]'`. Delete or set retention.
- [ ] **Check** (uncompressed columns): `SELECT "table", encoded FROM svv_table_info WHERE encoded = 'N';`. Use `ALTER TABLE ... ALTER ENCODE AUTO`.
- [ ] **Check** (over-wide VARCHAR): find `varchar(65535)` columns with `SELECT table_name, column_name, character_maximum_length FROM svv_columns WHERE table_schema='foodrun' AND character_maximum_length > 4096;`.
- [ ] **Check** (MVs nobody reads): MVs with frequent refreshes but no queries in 30 days, from `SYS_MV_REFRESH_HISTORY` vs `SYS_QUERY_DETAIL`. Drop them or turn off `AUTO REFRESH`.
- [ ] **Check** (repeated identical dashboard queries missing the cache): `SELECT result_cache_hit, count(*) FROM sys_query_history WHERE user_id = <bi_user_id> GROUP BY 1;`. Low hit rate means remove `getdate()` from the dashboards.
- [ ] **Check** (Spectrum scans with no partition pruning): `SELECT query, s3_scanned_bytes/1e9 AS gb, s3query_returned_rows FROM svl_s3query_summary ORDER BY s3_scanned_bytes DESC LIMIT 20;` ⚠️ VERIFY columns. Add partitions, use Parquet.
- [ ] **Check** (Multi-AZ on non-critical clusters): `aws redshift describe-clusters --query 'Clusters[].[ClusterIdentifier,MultiAZ]'` ⚠️ VERIFY field value. Multi-AZ doubles compute.
- [ ] **Check** (no Reserved coverage on 24×7 clusters): Cost Explorer → Reservations → Coverage for Redshift.

**Official docs:** [Redshift pricing](https://aws.amazon.com/redshift/pricing/) · [Serverless billing](https://docs.aws.amazon.com/redshift/latest/mgmt/serverless-billing.html) · [Usage limits](https://docs.aws.amazon.com/redshift/latest/mgmt/managing-cluster-usage-limits.html) · [Scheduled actions](https://docs.aws.amazon.com/redshift/latest/mgmt/working-with-scheduled-actions.html) · [Reserved nodes](https://docs.aws.amazon.com/redshift/latest/mgmt/purchase-reserved-node-instance.html)

---

## I. Security & Access Management

Security has two layers:
- **AWS layer:** IAM, VPC, KMS, CloudTrail. This controls who can manage the cluster and how the network reaches it.
- **Database layer:** users, roles, GRANTs, RLS, masking. This controls who can see which rows and columns.

### I.1 Authentication

| Method | How it works | Label | When to use |
|---|---|---|---|
| Database user + password | `CREATE USER app_rw PASSWORD '...'`; MD5 or SHA-256 hash | Native | Legacy apps, quick tests |
| Admin password in Secrets Manager | `--manage-master-password` on cluster, `--manage-admin-password` on Serverless namespace; auto-rotated | Managed-service only | Always for the admin user |
| IAM temporary credentials | `GetClusterCredentials` / `GetClusterCredentialsWithIAM` (provisioned), `GetCredentials` (Serverless). Drivers do this with `iam=true` | Managed-service only | Humans and jobs that already have AWS roles |
| Federated IdP (Okta, Entra ID, ADFS, Ping) | SAML or OIDC through the JDBC/ODBC IdP plugins; groups become database roles | Managed-service only | Company SSO for analysts |
| IAM Identity Center + trusted identity propagation | User identity flows from QuickSight / QEv2 / Lake Formation into Redshift (expanded in Patch 207) | Managed-service only | One identity across the AWS analytics stack |
| Data API | Uses IAM or a Secrets Manager secret; no open socket | Managed-service only | Lambda, Step Functions, serverless apps |

```sql
-- Password policy example (FoodRun service user)
CREATE USER svc_dbt PASSWORD 'Use-A-Secret-Manager-1!' CONNECTION LIMIT 20 SESSION TIMEOUT 3600;
ALTER USER svc_dbt VALID UNTIL '2027-06-30';
```

```python
# IAM auth with redshift_connector: no password in code
import redshift_connector
conn = redshift_connector.connect(
    iam=True, database="foodrun", db_user="analyst_ana",
    cluster_identifier="foodrun-prod", region="eu-west-1",
    auto_create=False, db_groups=["analysts"])
```

### I.2 Authorization: users, groups, roles

- **Roles** are the modern way (RBAC). Roles can be nested, and they can hold both object privileges and system privileges.
- **Groups** are the older way. They still work, but use roles for new designs.
- **System-defined roles:** `sys:superuser`, `sys:dba`, `sys:secadmin`, `sys:operator`, `sys:monitor`.
  - Example: give the on-call engineer `sys:operator` and `sys:monitor` instead of superuser.

```sql
CREATE ROLE foodrun_reader;
CREATE ROLE foodrun_writer;
GRANT ROLE foodrun_reader TO ROLE foodrun_writer;            -- nesting

GRANT USAGE ON SCHEMA foodrun TO ROLE foodrun_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA foodrun TO ROLE foodrun_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA foodrun GRANT SELECT ON TABLES TO ROLE foodrun_reader;

GRANT INSERT, UPDATE, DELETE ON foodrun.orders, foodrun.order_items TO ROLE foodrun_writer;

GRANT ROLE foodrun_reader TO analyst_ana;
GRANT ROLE sys:monitor   TO oncall_omar;

-- Column-level grant: support staff can see who ordered, but not the address
GRANT SELECT (order_id, customer_id, status, created_at) ON foodrun.orders TO ROLE support_agent;

-- What does a role have?
SELECT * FROM svv_role_grants WHERE role_name = 'foodrun_writer';
SELECT * FROM svv_relation_privileges WHERE identity_name = 'foodrun_reader' LIMIT 20;
```

> ⚠️ Danger: `GRANT ... ON ALL TABLES` only covers tables that exist **now**. Without `ALTER DEFAULT PRIVILEGES` (for each object owner), new tables silently become invisible to readers, and someone then "fixes" it by granting superuser.

### I.3 Row-level security (RLS)

Use RLS for one table shared by many tenants or regions, for example "a city manager sees only their city's orders".

```sql
CREATE RLS POLICY pol_city
WITH (city_id INT)
USING (city_id = (SELECT city_id FROM foodrun.manager_city WHERE manager_name = current_user));

ATTACH RLS POLICY pol_city ON foodrun.orders TO ROLE city_manager;
ALTER TABLE foodrun.orders ROW LEVEL SECURITY ON;   -- without this the policy does nothing

-- Who is exempt? Superusers are not automatically exempt; grant IGNORE RLS explicitly
GRANT IGNORE RLS TO ROLE foodrun_admin;
SELECT * FROM svv_rls_policy;
SELECT * FROM svv_rls_attached_policy;
```

- RLS works on tables, views, late-binding views, and MVs (with some limits ⚠️ VERIFY: MV and data-sharing support).
- RLS is evaluated on every query. Keep the policy lookup table small, and give it `DISTSTYLE ALL`.

### I.4 Dynamic data masking (DDM)

```sql
CREATE MASKING POLICY mask_phone
WITH (phone VARCHAR(20))
USING ('***-***-' || RIGHT(phone, 4));

CREATE MASKING POLICY mask_none          -- pass-through: shows the real value
WITH (phone VARCHAR(20))
USING (phone);

ATTACH MASKING POLICY mask_phone ON foodrun.couriers(phone) TO PUBLIC PRIORITY 10;
ATTACH MASKING POLICY mask_none  ON foodrun.couriers(phone) TO ROLE dispatch_lead PRIORITY 20;  -- higher priority wins
SELECT * FROM svv_attached_masking_policy;
```

- Masking can also call SQL UDFs or Lambda UDFs, for example for tokenization.
- Masking policies are evaluated at query time. The data on disk is unchanged.

### I.5 Encryption

| Area | Setting | Label | Notes |
|---|---|---|---|
| At rest | KMS (AWS-owned or customer-managed key). New clusters are encrypted by default ⚠️ VERIFY date | Native | Use a customer-managed key (CMK) for key-rotation control and cross-account snapshot sharing |
| In transit | TLS. `require_ssl` = true by default for new/restored clusters with the default parameter group since 2025-01-10 | Native | Clients should use `sslmode=verify-full` |
| Post-quantum TLS | Hybrid key exchange X25519MLKEM768 supported (Patch 205) | Native | Needs a client TLS stack that supports it ⚠️ VERIFY |
| Snapshot copy cross-Region | Needs a snapshot copy grant for a KMS key in the destination | Managed-service only | Plan this before you need DR |
| COPY/UNLOAD | `ENCRYPTED`, `KMS_KEY_ID` on UNLOAD; S3 SSE for sources | Native | |

> ⚠️ Danger: setting `require_ssl = false` on a parameter group lets passwords and query results cross the network in clear text. If an old client cannot do TLS, upgrade the driver; don't downgrade the cluster.

### I.6 Network isolation

- Private subnets only. `--no-publicly-accessible`.
- Security groups: allow port 5439 only from app subnets and bastion / VPN CIDRs.
- **Enhanced VPC routing:** forces COPY/UNLOAD S3 traffic through your VPC, so S3 VPC endpoint policies and flow logs apply.
- **Redshift-managed VPC endpoints:** let another VPC or account reach the cluster privately.
- **Interface VPC endpoints (PrivateLink):** for the Redshift API and Data API.

> ⚠️ Danger: `PubliclyAccessible = true` plus a security group open to `0.0.0.0/0` puts the database login page on the internet. Automated scanners find port 5439 within hours.

### I.7 Auditing

| Log | What it records | How to enable | Label |
|---|---|---|---|
| Connection log | Logins, logouts, failed auth, IP, driver | Audit logging → S3 or CloudWatch | Managed-service only |
| User log | CREATE/ALTER/DROP USER changes | Same | Managed-service only |
| User activity log | Every SQL statement text | Audit logging **and** parameter `enable_user_activity_logging = true` | Managed-service only |
| CloudTrail | API calls (create, modify, delete cluster, GetClusterCredentials) | On by default for 90 days of management events | Managed-service only |
| System views | `SYS_CONNECTION_LOG`, `SYS_USERLOG`, `SYS_QUERY_HISTORY` | Always on (limited retention) | Native |

```sql
-- Failed logins in the last day
SELECT event_time, user_name, remote_host, event
FROM sys_connection_log
WHERE event ILIKE '%failed%' AND event_time > dateadd(day,-1,getdate())
ORDER BY event_time DESC;   -- ⚠️ VERIFY event values
```

### I.8 Data lake and sharing permissions

- **Spectrum** uses an IAM role (`IAM_ROLE` on `CREATE EXTERNAL SCHEMA`). Scope that role to the S3 prefixes it needs.
  - With **Lake Formation**, table-level and column-level grants are managed centrally instead.
- `IAM_ROLE 'SESSION'` (Patch 205) runs COPY/UNLOAD/Spectrum with the caller's own federated identity ⚠️ VERIFY scope.
- **Data sharing:** the producer controls which objects are shared. The consumer controls who in its account can use them. RLS and DDM on the producer apply to the shared objects ⚠️ VERIFY.

### I.9 Compliance notes

- Redshift is in scope for many AWS compliance programs (SOC, PCI DSS, HIPAA eligible, ISO, FedRAMP in some Regions). Check AWS Artifact and "AWS services in scope". The service being in scope does not make **your** configuration compliant.
- PII in FoodRun: customer names, phone numbers, addresses, courier locations.
  - Mask them with DDM, restrict them with column grants, and keep raw PII out of `app_events`.

**Official docs:** [Security overview](https://docs.aws.amazon.com/redshift/latest/mgmt/iam-redshift-user-mgmt.html) · [IAM authentication](https://docs.aws.amazon.com/redshift/latest/mgmt/generating-user-credentials.html) · [RBAC](https://docs.aws.amazon.com/redshift/latest/dg/t_Roles.html) · [RLS](https://docs.aws.amazon.com/redshift/latest/dg/t_rls.html) · [Dynamic data masking](https://docs.aws.amazon.com/redshift/latest/dg/t_ddm.html) · [Audit logging](https://docs.aws.amazon.com/redshift/latest/mgmt/db-auditing.html) · [Enhanced VPC routing](https://docs.aws.amazon.com/redshift/latest/mgmt/enhanced-vpc-routing.html)

---

## J. Monitoring & Observability

### J.1 Where the signals live

| Source | Granularity | Retention | Use for |
|---|---|---|---|
| `SYS_*` monitoring views | Per query / per step | About 7 days ⚠️ VERIFY | Query-level diagnosis, works on provisioned **and** Serverless |
| `STL_*` / `STV_*` / `SVL_*` views | Per query / slice | 2–5 days | Older provisioned-only detail (being replaced by `SYS_*`) |
| CloudWatch `AWS/Redshift` | 1-minute cluster/node/queue metrics | 15 months (rolled up) | Alarms, dashboards |
| CloudWatch `AWS/Redshift-Serverless` | Workgroup metrics | 15 months | Serverless capacity and cost |
| Console query monitoring / QEv2 Query Profiler | Visual plan per query | Follows SYS views | Humans looking at one slow query |
| Redshift Advisor | Recommendations | Rolling | Sort/dist keys, compression, WLM, skew |
| EventBridge events | Cluster events (resize, patch, failure) | — | Paging on lifecycle events |

> Keep history: SYS views are short-lived. Copy `sys_query_history` into a table daily (or export via the Data API) if you want trends longer than a week.

```sql
CREATE TABLE IF NOT EXISTS ops.query_history_archive AS
SELECT * FROM sys_query_history WHERE 1=0;

INSERT INTO ops.query_history_archive
SELECT * FROM sys_query_history
WHERE start_time >= (SELECT coalesce(max(start_time),'2000-01-01') FROM ops.query_history_archive);
```

### J.2 Key system views (cheat sheet)

| View | What you get |
|---|---|
| `SYS_QUERY_HISTORY` | One row per query: user, status, `queue_time`, `execution_time`, `elapsed_time` (µs), `result_cache_hit`, `compute_type` (main / concurrency scaling) |
| `SYS_QUERY_DETAIL` | Per step: rows, bytes, `spilled_block_local_disk`, `spilled_block_remote_disk`, table scanned |
| `SYS_QUERY_TEXT` | Full SQL text in 4,000-character chunks |
| `SYS_LOAD_HISTORY` / `SYS_LOAD_ERROR_DETAIL` | COPY runs and bad rows |
| `SYS_UNLOAD_HISTORY` | UNLOAD runs |
| `SYS_SESSION_HISTORY` / `SYS_CONNECTION_LOG` | Sessions and logins |
| `SYS_TRANSACTION_HISTORY` | Commits, rollbacks, isolation level ⚠️ VERIFY |
| `SYS_MV_REFRESH_HISTORY` / `SYS_MV_STATE` | MV refreshes |
| `SYS_VACUUM_HISTORY` / `SYS_ANALYZE_HISTORY` | Maintenance runs, auto vs manual |
| `SYS_SERVERLESS_USAGE` | RPU capacity and compute seconds |
| `SYS_EXTERNAL_QUERY_DETAIL` | Spectrum / data lake scans |
| `SVV_TABLE_INFO` | Size, skew, unsorted %, stats_off, encoding |
| `STL_ALERT_EVENT_LOG` | Planner alerts (missing stats, nested loop, large broadcast) |
| `STV_LOCKS`, `SVV_TRANSACTIONS` | Current locks and open transactions |
| `STV_WLM_QUERY_STATE`, `STV_WLM_SERVICE_CLASS_STATE` | Live queue state (provisioned) |
| `SVV_ALTER_TABLE_RECOMMENDATIONS` | Pending automatic table optimization (ATO) changes |

### J.3 Ready-made queries

```sql
-- Running now (both deployment types)
SELECT query_id, user_id, status, queue_time/1e6 AS queued_s,
       datediff(second, start_time, getdate()) AS running_s, left(query_text,100)
FROM sys_query_history WHERE status IN ('running','queued') ORDER BY start_time;

-- Slowest queries in the last 24 h
SELECT query_id, elapsed_time/1e6 AS s, queue_time/1e6 AS q_s, left(query_text,120)
FROM sys_query_history
WHERE start_time > dateadd(hour,-24,getdate()) AND query_type = 'SELECT'
ORDER BY elapsed_time DESC LIMIT 20;

-- Queries that spilled to disk
SELECT query_id, sum(spilled_block_local_disk + spilled_block_remote_disk) AS spilled_blocks
FROM sys_query_detail
WHERE start_time > dateadd(hour,-24,getdate())
GROUP BY 1 HAVING sum(spilled_block_local_disk + spilled_block_remote_disk) > 0
ORDER BY 2 DESC LIMIT 20;

-- Table health (skew, unsorted, stale stats)
SELECT "schema","table", tbl_rows, size AS mb, skew_rows, unsorted, stats_off, diststyle, sortkey1
FROM svv_table_info WHERE "schema" = 'foodrun' ORDER BY size DESC;

-- Planner warnings this week
SELECT trim(event) AS event, trim(solution) AS solution, count(*)
FROM stl_alert_event_log WHERE event_time > dateadd(day,-7,getdate())
GROUP BY 1,2 ORDER BY 3 DESC;
```

### J.4 Top 15 metrics to watch

| # | Metric | Source | Healthy | Alert when | Means |
|---|---|---|---|---|---|
| 1 | `CPUUtilization` (leader + compute) | CloudWatch | Peaks are fine | > 90% for 30 min | Undersized cluster or bad queries |
| 2 | `PercentageDiskSpaceUsed` | CloudWatch | < 70% (DC2); RA3 spills to RMS | > 80% | DC2: disk-full risk; RA3: hot set larger than cache |
| 3 | `WLMQueueLength` | CloudWatch | ~0 most of the time | > 5 for 10 min | Not enough slots or concurrency |
| 4 | `WLMQueueWaitTime` | CloudWatch | Seconds | > 60 s p95 | Users waiting before execution starts |
| 5 | `QueryDuration` (by WLM queue) | CloudWatch | Stable baseline | 2× baseline | Regression, stats, skew |
| 6 | `DatabaseConnections` | CloudWatch | Well under the limit | > 70% of the limit | Missing pooling, leaked connections |
| 7 | `HealthStatus` | CloudWatch | 1 | 0 | Cluster unhealthy |
| 8 | `MaintenanceMode` | CloudWatch | 0 | 1 outside the window | Unexpected maintenance |
| 9 | `CommitQueueLength` | CloudWatch | 0–1 | > 5 | Too many small commits ([N.15](#n15-commit-queue-contention)) |
| 10 | `ConcurrencyScalingActiveClusters` / `ConcurrencyScalingSeconds` | CloudWatch | Bursts only | Constant use | Base cluster too small; check credits/cost |
| 11 | `ComputeCapacity` (RPU) | CloudWatch Serverless | Near base | Stuck at max | Serverless capped; queries queue |
| 12 | `ComputeSeconds` | CloudWatch Serverless | Matches budget | Usage-limit alarm | Cost |
| 13 | `QueriesQueued` / `QueriesRunning` | CloudWatch Serverless | Queued ~0 | Queued > 0 for 10 min | Max RPU too low |
| 14 | Spilled blocks per query | `SYS_QUERY_DETAIL` | 0 for most queries | Daily total rising | Memory pressure, bad joins |
| 15 | Tables with `stats_off` > 10 or `unsorted` > 20% | `SVV_TABLE_INFO` | Few | Growing | Auto maintenance not keeping up |

```bash
# Example alarm: queue wait for the BI queue
aws cloudwatch put-metric-alarm --alarm-name foodrun-prod-wlm-wait \
  --namespace AWS/Redshift --metric-name WLMQueueWaitTime \
  --dimensions Name=ClusterIdentifier,Value=foodrun-prod Name=QueueName,Value=bi \
  --statistic Average --period 300 --evaluation-periods 3 \
  --threshold 60000000 --comparison-operator GreaterThanThreshold \
  --alarm-actions arn:aws:sns:<region>:<account-id>:dba-oncall
# ⚠️ VERIFY: unit of WLMQueueWaitTime (microseconds) and QueueName dimension values
```

### J.5 Tools

| Tool | Label | Use |
|---|---|---|
| Console "Query and loads" + QEv2 Query Profiler | Managed-service only | Visual plan, step timings |
| Redshift Advisor | Managed-service only | Recommendations |
| CloudWatch dashboards and alarms | Managed-service only | Metrics, paging |
| Amazon Managed Grafana (CloudWatch data source) | Managed-service only | Team dashboards |
| `amazon-redshift-utils` (AdminScripts, AdminViews) | External tool (OSS) | Classic DBA scripts (some STL-based) |
| Datadog / New Relic / Dynatrace integrations | External tool (commercial) | Unified monitoring |

**Official docs:** [Monitoring views (SYS)](https://docs.aws.amazon.com/redshift/latest/dg/serverless_views-monitoring.html) · [CloudWatch metrics](https://docs.aws.amazon.com/redshift/latest/mgmt/metrics-listing.html) · [Serverless monitoring](https://docs.aws.amazon.com/redshift/latest/mgmt/serverless-monitoring.html) · [SYS_QUERY_HISTORY](https://docs.aws.amazon.com/redshift/latest/dg/SYS_QUERY_HISTORY.html) · [Advisor](https://docs.aws.amazon.com/redshift/latest/dg/advisor.html)

---

## K. Maintenance & Administration

### K.1 What AWS does for you, and what you still do

| Task | Who | Notes |
|---|---|---|
| OS / engine patching | AWS, in your maintenance window | You pick the track (current / trailing) and can defer |
| Automated snapshots | AWS | Retention 1–35 days provisioned; Serverless recovery points ⚠️ VERIFY retention |
| Hardware replacement | AWS | Node failures are replaced automatically |
| Auto VACUUM DELETE / SORT, auto ANALYZE | AWS (background, when load is low) | You still run them after huge loads |
| Automatic table optimization (ATO) | AWS, for `AUTO` tables | Check `svv_alter_table_recommendations` |
| Schema migrations | **You** | dbt, Flyway, Liquibase |
| Grants, users, roles | **You** | |
| Cost and capacity | **You** | Section [H](#h-resource-utilization--cost-optimization) |
| Long-term query history | **You** | SYS views are short-lived |

### K.2 Backup and restore operations

```bash
# Manual snapshot before a risky change
aws redshift create-cluster-snapshot --cluster-identifier foodrun-prod \
  --snapshot-identifier foodrun-prod-pre-migration-2026-12-17 --manual-snapshot-retention-period 30

# Restore one table from a snapshot into the live cluster
aws redshift restore-table-from-cluster-snapshot --cluster-identifier foodrun-prod \
  --snapshot-identifier foodrun-prod-pre-migration-2026-12-17 \
  --source-database-name foodrun --source-schema-name foodrun --source-table-name orders \
  --target-database-name foodrun --target-schema-name restore --new-table-name orders_20261217

# Serverless snapshot
aws redshift-serverless create-snapshot --namespace-name foodrun-ns \
  --snapshot-name foodrun-ns-2026-12-17 --retention-period 30
```

- Test restores every quarter: restore to a new cluster, run row-count checks, then delete it.
- A logical export also works: `UNLOAD` each table to S3 Parquet. This is useful for moving to another engine or for long-term archive.

### K.3 Upgrades and patching

- Redshift has no "major version upgrade" step. Patches roll in by track:
  - **current:** latest patch.
  - **trailing:** one patch behind.
  - **preview:** test new features.
- Read the [cluster versions page](https://docs.aws.amazon.com/redshift/latest/mgmt/cluster-versions.html) before each patch (Patch 208 was the latest at 2026-12-14).

```bash
aws redshift modify-cluster --cluster-identifier foodrun-prod \
  --preferred-maintenance-window sun:03:00-sun:03:30 --maintenance-track-name trailing
aws redshift modify-cluster-maintenance --cluster-identifier foodrun-prod \
  --defer-maintenance --defer-maintenance-duration 14     # ⚠️ VERIFY max deferral (45 days)
```

- Python UDFs: Redshift ends support for **Python UDFs after 2026-06-30** ⚠️ VERIFY exact behaviour of existing functions.
  - Move them to SQL UDFs or Lambda UDFs.

```sql
SELECT n.nspname AS schema, p.proname
FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
JOIN pg_language l ON l.oid = p.prolang
WHERE l.lanname = 'plpythonu';
```

### K.4 Schema migrations

| Tool | Label | Notes |
|---|---|---|
| dbt-redshift | External tool (OSS) | Most common for ELT models. Supports `dist`, `sort`, `bind: false` for late-binding views |
| Flyway | External tool (OSS / commercial editions) | Versioned SQL scripts. Redshift support ⚠️ VERIFY which edition |
| Liquibase | External tool (OSS) | Changelogs; Redshift extension |
| AWS SCT | Managed-service only (free tool) | Converts Oracle/Teradata/Netezza/SQL Server schemas to Redshift |
| AWS DMS | Managed-service only | Moves data and CDC from OLTP sources (often replaced by zero-ETL now) |

Safe-change patterns:

- Prefer `ALTER TABLE ... ALTER DISTKEY / SORTKEY / ENCODE` (online) over deep copies.
- For a column type change: add the new column, backfill it, swap the names, and drop the old one.
- Use late-binding views (`WITH NO SCHEMA BINDING`) so you can drop and recreate base tables without dropping BI views.
- Wrap DDL plus a reload in one transaction when possible. Redshift DDL is transactional.

### K.5 Health-check SQL (run weekly)

```sql
-- 1. Tables needing attention
SELECT "schema","table", size AS mb, unsorted, stats_off, skew_rows, encoded
FROM svv_table_info
WHERE unsorted > 20 OR stats_off > 10 OR skew_rows > 4 OR encoded = 'N'
ORDER BY size DESC;

-- 2. Long-running open transactions (block vacuum, hold locks)
SELECT xid, pid, txn_owner, txn_start, datediff(minute, txn_start, getdate()) AS minutes
FROM svv_transactions WHERE datediff(minute, txn_start, getdate()) > 30;

-- 3. Users with superuser
SELECT usename FROM pg_user WHERE usesuper;

-- 4. Last successful vacuum / analyze per table
SELECT table_id, max(end_time) FROM sys_vacuum_history GROUP BY 1 ORDER BY 2 LIMIT 20;

-- 5. Failed loads in the last week
SELECT start_time, table_name, file_name, error_message
FROM sys_load_error_detail WHERE start_time > dateadd(day,-7,getdate()) LIMIT 50;
```

### K.6 Maintenance schedule

| When | Task |
|---|---|
| **Daily** | Check alarms (queue wait, disk, CPU, health). Review failed loads (`SYS_LOAD_ERROR_DETAIL`). Archive `sys_query_history` into `ops.query_history_archive`. Check Serverless RPU-hours vs budget. |
| **After every large load / delete** | `ANALYZE` the changed tables; `VACUUM SORT ONLY` / `VACUUM DELETE ONLY` if auto vacuum is behind. |
| **Weekly** | Run the K.5 health checks. Review the top 20 queries by total time. Read `STL_ALERT_EVENT_LOG`. Check Advisor. Check concurrency scaling usage. |
| **Monthly** | Waste Hunt (H.8). Review users/roles and remove leavers. Check snapshot list and retention. Review WLM queues and QMR. Check upcoming patches and Python-UDF / deprecation notices. |
| **Quarterly** | Restore test from snapshot. DR drill (cross-Region snapshot or relocation). Reserved-node coverage review. Access review for the audit. |
| **Yearly** | Node type / Serverless vs provisioned re-evaluation. Key rotation policy review. |

**Official docs:** [Snapshots](https://docs.aws.amazon.com/redshift/latest/mgmt/working-with-snapshots.html) · [Maintenance windows and tracks](https://docs.aws.amazon.com/redshift/latest/mgmt/working-with-clusters.html#rs-maintenance-windows) · [Cluster versions](https://docs.aws.amazon.com/redshift/latest/mgmt/cluster-versions.html) · [VACUUM](https://docs.aws.amazon.com/redshift/latest/dg/r_VACUUM_command.html) · [ANALYZE](https://docs.aws.amazon.com/redshift/latest/dg/r_ANALYZE.html)

---

## L. Extensions, Plugins & Ecosystem

Redshift has **no `CREATE EXTENSION`**. You cannot install PostgreSQL extensions such as PostGIS, pg_stat_statements, or pg_cron. The "extensions" are built-in features, AWS integrations, and outside tools.

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| redshift_connector | Driver (Python) | DB-API driver with IAM/IdP auth | `pip install redshift_connector` | Apache-2.0 | Provisioned + Serverless | AWS |
| Redshift JDBC / ODBC drivers | Driver | BI tools, Java apps, IAM/IdP plugins | Download / Maven `com.amazon.redshift:redshift-jdbc42` | Apache-2.0 (JDBC) ⚠️ VERIFY ODBC | Both | AWS |
| Redshift Data API | HTTP API | Run SQL without a connection | AWS SDK / CLI `aws redshift-data` | AWS service | Both | AWS |
| AWS SDK for pandas (awswrangler) | Python library | DataFrames ↔ Redshift via COPY/UNLOAD | `pip install awswrangler` | Apache-2.0 | Both | AWS Labs |
| dbt-redshift | Transformation | ELT models, tests | `pip install dbt-redshift` | Apache-2.0 | Both | dbt Labs |
| Airflow Amazon provider | Orchestration | `RedshiftDataOperator`, `S3ToRedshiftOperator` | `pip install apache-airflow-providers-amazon` | Apache-2.0 | Both | Apache Airflow community |
| AWS Glue | ETL / catalog | Spark ETL; Data Catalog for Spectrum | Console | AWS service | Both | AWS |
| Zero-ETL integrations | Replication | Aurora MySQL/PostgreSQL, RDS, DynamoDB, some SaaS → Redshift | Console / CLI `create-integration` | AWS service | Both (RA3/Serverless) | AWS |
| Streaming ingestion | Ingestion | Kinesis Data Streams / MSK → MV | SQL `CREATE EXTERNAL SCHEMA ... FROM KINESIS` | Native | Both | AWS |
| Redshift Spectrum / Iceberg | Data lake | Query S3 Parquet/ORC/Iceberg | SQL `CREATE EXTERNAL SCHEMA` | Native (paid edition / license) on provisioned | Both | AWS |
| Lambda UDF | UDF | Call any code (tokenize, geocode) from SQL | `CREATE EXTERNAL FUNCTION ... LAMBDA` | Native | Both | AWS |
| Redshift ML | ML | `CREATE MODEL` trains via SageMaker Autopilot; LLMs via Bedrock | SQL | Native (SageMaker/Bedrock billed) | Both | AWS |
| Query Editor v2 | IDE | Browser SQL, notebooks, charts, Query Profiler | Console | AWS service | Both | AWS |
| Amazon Q generative SQL | AI assistant | Natural language → SQL inside QEv2 | Console setting | AWS service ⚠️ VERIFY pricing tier | Both | AWS |
| AWS SCT / DMS | Migration | Schema conversion, data movement | Download / console | AWS | Both | AWS |
| PgBouncer | Pooler | Session pooling in front of Redshift | Package manager | ISC | Partly (see [D](#d-connection-management--pooling)) | Community |
| Flyway / Liquibase | Migrations | Versioned DDL | Download | Apache-2.0 (community) | Both ⚠️ VERIFY | Redgate / Liquibase |
| QuickSight, Tableau, Power BI, Looker | BI | Dashboards | Connector built in | Commercial | Both | Vendors |
| Lake Formation | Governance | Central data lake permissions | Console | AWS service | Both | AWS |
| amazon-redshift-utils | Admin scripts | AdminViews, ColumnEncodingUtility, WLM tools | `git clone` | Apache-2.0 | Mostly provisioned | AWS Labs (community) |

### L.1 Built-in feature examples

```sql
-- Lambda UDF: mask a courier phone with company tokenizer
CREATE EXTERNAL FUNCTION foodrun.tokenize(VARCHAR) RETURNS VARCHAR
STABLE LAMBDA 'foodrun-tokenizer' IAM_ROLE default;

-- Redshift ML: predict late deliveries
CREATE MODEL foodrun.late_delivery
FROM (SELECT distance_km, hour_of_day, restaurant_id, is_late FROM foodrun.delivery_features)
TARGET is_late
FUNCTION predict_late
IAM_ROLE default
SETTINGS (S3_BUCKET '<bucket>');

SELECT order_id, predict_late(distance_km, hour_of_day, restaurant_id) FROM foodrun.open_deliveries;
```

**Official docs:** [Drivers](https://docs.aws.amazon.com/redshift/latest/mgmt/connecting-to-cluster.html) · [Data API](https://docs.aws.amazon.com/redshift/latest/mgmt/data-api.html) · [Zero-ETL](https://docs.aws.amazon.com/redshift/latest/mgmt/zero-etl-using.html) · [Streaming ingestion](https://docs.aws.amazon.com/redshift/latest/dg/materialized-view-streaming-ingestion.html) · [Lambda UDFs](https://docs.aws.amazon.com/redshift/latest/dg/udf-creating-a-lambda-sql-udf.html) · [Redshift ML](https://docs.aws.amazon.com/redshift/latest/dg/machine_learning.html)

---

## M. Workload Profiles (Production-Ready Configurations)

Each profile gives a starting point, not a final answer. Measure with [J](#j-monitoring--observability), then adjust.

### M.1 BI dashboards (many small, repeated queries)

FoodRun case: 300 city managers open the "orders today" dashboard every morning.

| Setting | Value | Why |
|---|---|---|
| Deployment | Serverless base 32–64 RPU, max 128–256; or provisioned + concurrency scaling | Morning spike, quiet nights |
| `enable_result_cache_for_session` | on (default) | Identical queries return instantly |
| Dashboard SQL | No `getdate()` / `random()` inside cached queries; filter by date literal | Keeps the cache usable |
| Materialized views | `AUTO REFRESH YES` on daily aggregates | Pre-computed |
| WLM | Auto WLM; BI queue priority `high`; SQA on | Short queries jump the queue |
| Concurrency scaling | `auto` on BI queue; usage limit with `disable` action | Absorb spikes, cap cost |
| Sort key | `order_date` / `created_at` | Zone-map pruning on date filters |
| `max_query_execution_time` | 300 s for the BI role/workgroup | Stop runaway dashboard queries |

### M.2 ELT / batch transformation (dbt, nightly)

| Setting | Value | Why |
|---|---|---|
| Deployment | Separate workgroup / cluster for ETL (data sharing to BI) | Isolation |
| Loading | `COPY` from S3 Parquet; files 100 MB–1 GB, count a multiple of slices | Parallel load |
| Staging tables | `CREATE TEMP TABLE` or `BACKUP NO`; `TRUNCATE` instead of `DELETE` | Fast, no vacuum debt |
| Upserts | `MERGE` (or `DELETE` + `INSERT` in one transaction) | Atomic |
| Commits | Batch many statements per transaction | Avoids commit queue ([N.15](#n15-commit-queue-contention)) |
| WLM | ETL queue priority `normal`/`low`; `wlm_query_slot_count` raised only for big steps (manual WLM) | Memory for big joins |
| After load | `ANALYZE` changed tables (or `analyze_threshold_percent`) | Fresh stats |

### M.3 Ad-hoc analytics / data science

| Setting | Value | Why |
|---|---|---|
| Deployment | Own Serverless workgroup, base 8–32 RPU, usage limit `deactivate` | Cost cap |
| QMR | Abort queries > 30 min, or with nested loop joins / huge scans | Protect cluster |
| Spectrum / Iceberg | Raw `app_events` history in S3 | Cheap storage, scan what you need |
| Roles | Read-only roles; DDM on PII | Safe exploration |
| `statement_timeout` | 1800000 ms (30 min) at user level | Guard rail |

### M.4 Near-real-time / streaming

FoodRun case: courier GPS events from Kinesis show up in an ops map within seconds.

```sql
CREATE EXTERNAL SCHEMA kds
FROM KINESIS
IAM_ROLE 'arn:aws:iam::<account-id>:role/redshift-streaming';

CREATE MATERIALIZED VIEW foodrun.courier_pings_mv
DISTKEY(courier_id) SORTKEY(approximate_arrival_timestamp)
AUTO REFRESH YES AS
SELECT approximate_arrival_timestamp,
       partition_key,
       JSON_EXTRACT_PATH_TEXT(from_varbyte(kinesis_data,'utf-8'),'courier_id')::INT AS courier_id,
       JSON_PARSE(from_varbyte(kinesis_data,'utf-8'))                               AS payload
FROM kds."foodrun-courier-pings"
WHERE CAN_JSON_PARSE(kinesis_data);
```

| Setting | Value | Why |
|---|---|---|
| Ingestion | Streaming ingestion MV (Kinesis / MSK) | Seconds of latency, no Firehose hop |
| Refresh | `AUTO REFRESH YES` or schedule `REFRESH MATERIALIZED VIEW` every N seconds | Latency vs compute |
| Retention | Move old rows to an archive table / S3 daily | Keep the MV small |
| OLTP sources | Zero-ETL from Aurora for orders | Near-real-time without pipelines |

### M.5 Mixed workload (one cluster for everything)

Mixed workloads are common in small teams.

| Setting | Value | Why |
|---|---|---|
| WLM | Auto WLM with 3 queues: `etl` (normal), `bi` (high), `adhoc` (low) + SQA | Priorities instead of fixed slots |
| QMR | `adhoc`: abort > 15 min; `bi`: log > 60 s | Contain the noisy neighbour |
| Concurrency scaling | On for `bi` only | Spikes go to extra clusters |
| Schedules | ETL finishes before 07:00 local | Avoid overlap with dashboards |
| Next step | Split into producer (ETL) + consumer (BI) with data sharing when contention stays high | Real isolation |

### M.6 Write-heavy / OLTP — where Redshift does not fit

**Redshift is not an OLTP database.** Do not use it as the app database behind the FoodRun mobile app (place order, update order status, assign courier). Reasons:

- Every commit goes through a cluster-wide commit queue. Hundreds of small transactions per second will queue.
- Single-row `INSERT`/`UPDATE` is slow: columnar 1 MB blocks are rewritten, and deleted rows need `VACUUM`.
- Primary keys, foreign keys, and unique constraints are **not enforced**. Duplicates will happen.
- Connections are limited (2,000), and per-query compile/plan overhead makes millisecond latency unrealistic.
- Isolation is serializable (or snapshot) ⚠️ VERIFY default for new databases. Concurrent writers to the same table often hit serializable isolation errors (1023).

**Use instead:**

| Need | Use | Then into Redshift via |
|---|---|---|
| Relational OLTP (orders, payments) | Amazon Aurora PostgreSQL / MySQL or RDS | Zero-ETL integration |
| Key-value, very high write rate (cart, sessions, courier location) | Amazon DynamoDB | Zero-ETL integration (DynamoDB → Redshift) |
| Event firehose | Kinesis Data Streams / MSK | Streaming ingestion MV |
| Low-latency serving of pre-computed results | ElastiCache / DynamoDB | UNLOAD or app-level export |

If you must write to Redshift often: micro-batch writes into S3 every 1–5 minutes, then `COPY` + `MERGE` in **one** transaction per batch.

### M.7 Data lakehouse (S3 + Iceberg + Redshift)

| Setting | Value | Why |
|---|---|---|
| Storage | Apache Iceberg tables in S3 (Glue Data Catalog or S3 Tables) | Open format shared with Spark/Athena |
| Hot data | Local Redshift tables for last 3–13 months | Fastest queries |
| Cold data | Iceberg / Parquet partitioned by date | Low storage cost |
| Caching | Data lake query result cache (Patch 208) and MVs over Iceberg (Patch 205) | Repeat queries fast |
| Governance | Lake Formation permissions | One policy across engines |
| Writes | Redshift can write to Iceberg ⚠️ VERIFY scope (INSERT / CTAS support by patch) | Single copy of data |

### M.8 Summary

| Profile | Deployment | Key levers | Main risk |
|---|---|---|---|
| BI dashboards | Serverless mid-size or provisioned + CS | Result cache, MVs, SQA, high priority | Cache busting with `getdate()` |
| ELT batch | Dedicated ETL compute | COPY, MERGE, batched commits, ANALYZE | Commit queue, vacuum debt |
| Ad-hoc | Small Serverless + usage limit | QMR, timeouts, Spectrum | Runaway scans |
| Streaming | Streaming MV / zero-ETL | Auto refresh, retention | MV growth |
| Mixed | Auto WLM 3 queues + CS | Priorities, QMR, data sharing | Noisy neighbours |
| OLTP | **Not Redshift**: Aurora / DynamoDB | Zero-ETL into Redshift | Using Redshift as an app DB |
| Lakehouse | Redshift + Iceberg on S3 | Partitioning, caching, Lake Formation | Small files, no partition pruning |

**Official docs:** [Best practices for designing tables](https://docs.aws.amazon.com/redshift/latest/dg/c_designing-tables-best-practices.html) · [Best practices for loading data](https://docs.aws.amazon.com/redshift/latest/dg/c_loading-data-best-practices.html) · [Streaming ingestion](https://docs.aws.amazon.com/redshift/latest/dg/materialized-view-streaming-ingestion.html) · [Zero-ETL](https://docs.aws.amazon.com/redshift/latest/mgmt/zero-etl-using.html) · [Querying Iceberg](https://docs.aws.amazon.com/redshift/latest/dg/querying-iceberg.html)

---

## N. Troubleshooting & Anti-Patterns

Each problem uses the same steps: **Symptom → Diagnose → Root causes → Fix → Prevent**.

### N.1 Slow queries

- **Symptom:** a dashboard that took 3 s now takes 40 s.
- **Diagnose:** split `elapsed_time` into `queue_time` + `execution_time` in `SYS_QUERY_HISTORY`, then `EXPLAIN` and read the step detail in `SYS_QUERY_DETAIL`.
- **Root causes:**
  - queue wait, not execution
  - `DS_BCAST_INNER` / `DS_DIST_BOTH` redistribution
  - no zone-map pruning (filter not on the sort key, or the column is wrapped in a function)
  - stale stats
  - unsorted region
  - spill to disk
- **Fix:**
  - queue → WLM / concurrency scaling
  - redistribution → DISTKEY on the join column, or `DISTSTYLE ALL` for small dimensions
  - pruning → filter directly on the sort-key column
  - `ANALYZE`, `VACUUM SORT ONLY`
- **Prevent:** baseline the top queries and alarm on `QueryDuration`. Code review checklist: filters on sort keys, joins on dist keys.

### N.2 High CPU

- **Symptom:** `CPUUtilization` above 90% for hours.
- **Diagnose:** top queries by `execution_time` (H.6). Check `STL_ALERT_EVENT_LOG` for nested loops.
- **Root causes:** nested loop joins (missing join condition), huge `DISTINCT`/`ORDER BY`, regex on big text, too many concurrent heavy queries.
- **Fix:** rewrite the query, add join predicates, pre-aggregate into MVs, limit `adhoc` with QMR.
- **Prevent:** QMR rule `nested_loop_join_row_count > 1000000 → abort` on the ad-hoc queue.

### N.3 Memory pressure / spill

- **Symptom:** queries slow, `spilled_block_*` > 0, disk usage jumps during queries.
- **Diagnose:** spill query in J.3. Look for hash joins on big tables and wide `VARCHAR(65535)` columns.
- **Root causes:** too little memory per slot (manual WLM), oversized VARCHARs (memory is sized on the declared width), huge hash tables from bad distribution.
- **Fix:** auto WLM, or raise `wlm_query_slot_count` for that one session. Right-size VARCHARs. Co-locate the joins.
- **Prevent:** schema review for VARCHAR widths; alarm on the daily total of spilled blocks.

### N.4 Connection exhaustion

- **Symptom:** `FATAL: connection limit exceeded` / `too many connections`.
- **Diagnose:** `SELECT user_name, count(*) FROM sys_session_history WHERE end_time IS NULL GROUP BY 1;` ⚠️ VERIFY column. CloudWatch `DatabaseConnections`.
- **Root causes:** each app instance opens its own big pool; Lambda without the Data API; leaked connections; per-user `CONNECTION LIMIT` too low.
- **Fix:** shrink pools (see [D](#d-connection-management--pooling)); use the Data API for Lambda; set `idle_session_timeout` / `SESSION TIMEOUT` per user.
- **Prevent:** alarm at 70% of the limit; one pooler layer per app.

### N.5 Locks and deadlocks

- **Symptom:** a query "hangs", or `ERROR: deadlock detected`.
- **Diagnose:**
  ```sql
  SELECT l.table_id, t."table", l.lock_owner_pid, l.lock_mode, l.lock_status
  FROM stv_locks l LEFT JOIN svv_table_info t ON t.table_id = l.table_id;
  SELECT * FROM svv_transactions WHERE lockable_object_type IS NOT NULL;
  ```
- **Root causes:** a long open transaction (often a BI tool with autocommit off) holding a lock while ETL wants `AccessExclusiveLock` for `TRUNCATE`/DDL; two jobs updating tables in a different order.
- **Fix:** `SELECT pg_terminate_backend(<pid>);` for the blocker. Make jobs touch tables in a fixed order.
- **Prevent:** autocommit on in BI tools; `idle_in_transaction_session_timeout`-style limits through the idle transaction timeout ⚠️ VERIFY parameter name; avoid DDL during business hours.

### N.6 Disk full

- **Symptom:** `Disk Full` error and failed queries (mostly DC2); RA3 slows as the hot set outgrows local SSD.
- **Diagnose:** `PercentageDiskSpaceUsed`; biggest tables in `svv_table_info`; spill per query.
- **Root causes:** deleted rows not vacuumed; huge intermediate results; uncompressed columns; DC2 sized too small.
- **Fix:** `VACUUM DELETE ONLY` on big tables; drop staging tables; compress; resize; migrate DC2 → RA3.
- **Prevent:** alarm at 80%; staging cleanup in every job.

### N.7 Snapshot / DR problems

- **Symptom:** cross-Region snapshot copy lagging or failing; restore takes far longer than planned.
- **Diagnose:** `aws redshift describe-cluster-snapshots`, the events console, CloudTrail errors (KMS grant missing).
- **Root causes:** missing snapshot copy grant for KMS; retention too short in the destination; restore RTO never tested.
- **Fix:** create the grant; re-enable the copy.
- **Prevent:** quarterly restore test (K.6) and document the measured RTO.

### N.8 Timeouts

- **Symptom:** queries cancelled at a fixed time, or the client disconnects.
- **Diagnose:** `status = 'canceled'` / `aborted` in `SYS_QUERY_HISTORY`; `STL_WLM_RULE_ACTION` for QMR actions ⚠️ VERIFY Serverless equivalent; client / NLB idle timeouts.
- **Root causes:** `statement_timeout`, WLM queue timeout, QMR abort, Serverless `max_query_execution_time`, network idle timeout on long queries.
- **Fix:** raise the right limit for that role only; use the Data API (async) for long jobs; set TCP keepalives in the driver.
- **Prevent:** document all timeout layers in one place (C.11, [Timeouts](#c11-timeouts)).

### N.9 Bad plans after data change

- **Symptom:** a query flips from hash join to nested loop or broadcast after a big load.
- **Diagnose:** `EXPLAIN`; `stats_off` in `svv_table_info`; "missing statistics" in `STL_ALERT_EVENT_LOG`.
- **Fix:** `ANALYZE foodrun.orders;` (or `ANALYZE PREDICATE COLUMNS`).
- **Prevent:** ANALYZE as the last step of each load job.

### N.10 Result cache misses

- **Symptom:** the same dashboard query recomputes every time.
- **Diagnose:** `result_cache_hit = false` in `SYS_QUERY_HISTORY` for identical text.
- **Root causes:** non-deterministic functions (`getdate()`), different users without the same permissions, the table changed since the last run, the result is too large to cache.
- **Fix:** use date literals or parameters; MVs for heavy aggregates.
- **Prevent:** BI SQL style guide.

### N.11 Load (COPY) failures

- **Symptom:** `Load into table 'orders' failed. Check 'sys_load_error_detail'`.
- **Diagnose:**
  ```sql
  SELECT start_time, file_name, line_number, column_name, error_code, error_message
  FROM sys_load_error_detail ORDER BY start_time DESC LIMIT 20;
  ```
- **Root causes:** wrong delimiter/format, values longer than the column, bad dates, UTF-8 issues, IAM role missing S3/KMS permission.
- **Fix:** fix the source, or use `MAXERROR`, `ACCEPTINVCHARS`, `TRUNCATECOLUMNS`, `DATEFORMAT 'auto'` deliberately.
- **Prevent:** load Parquet instead of CSV; contract tests on files before COPY.

### N.12 Permission errors

- **Symptom:** `permission denied for relation orders` or `for schema foodrun`.
- **Diagnose:** `SELECT has_table_privilege('analyst_ana','foodrun.orders','select');` and `has_schema_privilege(...,'usage')`; `svv_relation_privileges`.
- **Root causes:** missing `USAGE` on the schema; the table was created after the GRANT without default privileges; RLS returning zero rows (looks like "no data", not an error).
- **Fix:** grant `USAGE`; `ALTER DEFAULT PRIVILEGES FOR USER <owner>`.
- **Prevent:** roles + default privileges managed in code (dbt grants / Terraform).

### N.13 Data skew

- **Symptom:** one slice works while the others idle; `skew_rows` high in `svv_table_info`.
- **Diagnose:**
  ```sql
  SELECT "table", diststyle, skew_rows FROM svv_table_info WHERE skew_rows > 4 ORDER BY skew_rows DESC;
  SELECT restaurant_id, count(*) FROM foodrun.orders GROUP BY 1 ORDER BY 2 DESC LIMIT 10;  -- hot key?
  ```
- **Root causes:**
  - The DISTKEY has a few very frequent values. For example, one restaurant chain owns 40% of orders.
  - The DISTKEY column has many NULLs.
- **Fix:** choose a higher-cardinality DISTKEY (`order_id`), or `DISTSTYLE AUTO` / `EVEN`. Use `ALTER TABLE ... ALTER DISTSTYLE`.
- **Prevent:** check the value distribution before choosing a DISTKEY.

### N.14 Disk spill and disk full on DC2

- **Symptom:** DC2 cluster disk usage swings from 60% to 100% during the nightly batch.
- **Diagnose:** spill query (J.3) during the batch window; `PercentageDiskSpaceUsed` at 1-minute resolution.
- **Root causes:** intermediate results of big joins on fixed local SSD; DC2 has no managed storage overflow.
- **Fix:** break the batch into steps with temp tables; add nodes; **migrate to RA3** (storage separates from compute).
- **Prevent:** keep DC2 below 70% at rest. ⚠️ VERIFY current DC2 availability for new clusters.

### N.15 Commit queue contention

- **Symptom:** many small jobs are slow, even though each query is fast. CloudWatch `CommitQueueLength` > 0 for long periods.
- **Diagnose:**
  ```sql
  -- Commits per minute
  SELECT date_trunc('minute', start_time) AS m, count(*) AS commits
  FROM sys_transaction_history
  WHERE status = 'committed' AND start_time > dateadd(hour,-1,getdate())
  GROUP BY 1 ORDER BY 2 DESC LIMIT 20;   -- ⚠️ VERIFY column names
  -- Provisioned: time spent waiting in the commit queue
  SELECT xid, datediff(ms, startqueue, startwork) AS queue_ms, datediff(ms, startwork, endtime) AS commit_ms
  FROM stl_commit_stats WHERE node = -1 ORDER BY queue_ms DESC LIMIT 20;
  ```
- **Root causes:** commits are serialized cluster-wide. Common causes:
  - row-by-row inserts with autocommit
  - an ORM or Kafka sink sending one transaction per message
  - many parallel dbt models each committing
- **Fix:** group statements into one transaction (`BEGIN; ... COMMIT;`). Load with COPY + MERGE in batches. Use streaming ingestion instead of single inserts.
- **Prevent:** a "no single-row DML" rule for apps; see [M.6](#m6-write-heavy--oltp--where-redshift-does-not-fit).

### N.16 Stale stats, unsorted regions, and WLM queue waits

- **Symptom:** a gradual slowdown over weeks, with no code change.
- **Diagnose:**
  - `svv_table_info.stats_off` and `unsorted`
  - `SYS_VACUUM_HISTORY` / `SYS_ANALYZE_HISTORY`, to see whether auto runs are happening
  - `WLMQueueWaitTime`
- **Root causes:**
  - Auto vacuum and auto analyze only run when the cluster is quiet. A cluster that is always busy never gets them.
  - Queue waits grow as users are added.
- **Fix:**
  - Schedule `VACUUM` and `ANALYZE` in a quiet window.
  - Use `VACUUM BOOST` on provisioned clusters. On Serverless, vacuum boost needs ≥ 8 RPU.
  - Raise capacity, or enable concurrency scaling ([G.3](#g3-concurrency-scaling)).
- **Prevent:** run the weekly K.5 checks, and review WLM ([F.10](#f10-workload-management-wlm-in-depth)) every quarter.

### N.17 Anti-patterns

| Anti-pattern | Why it hurts | Do instead |
|---|---|---|
| Using Redshift as the app (OLTP) database | Commit queue, no constraints, latency | Aurora / DynamoDB + zero-ETL (M.6) |
| Single-row `INSERT` loops | Commit queue, tiny blocks | COPY / multi-row INSERT / MERGE in batches |
| `SELECT *` on wide tables | Columnar: reads every column | Name the columns |
| `VARCHAR(65535)` everywhere | Memory sized on declared width → spills | Right-size columns |
| DISTKEY on a skewed or low-cardinality column | One slice does all the work | High-cardinality key or AUTO |
| Interleaved sort keys on growing tables | Expensive VACUUM REINDEX | Compound sort key on date |
| Functions on sort-key columns in WHERE | No zone-map pruning | Filter on the raw column |
| `DELETE` all rows of staging | Vacuum debt | `TRUNCATE` |
| Superuser for apps/BI | No guard rails; bypasses limits | Roles + least privilege |
| Many tiny files in S3 for COPY/Spectrum | Per-file overhead | 100 MB–1 GB files, Parquet |
| No usage limits on Serverless | Bill shock | Usage limits + max RPU |
| Manual WLM with 50 slots | Each slot gets a tiny slice of memory | Auto WLM, or fewer slots |
| Long-open BI transactions | Locks, block vacuum | Autocommit, idle timeouts |
| Assuming PK/UNIQUE are enforced | Silent duplicates | Dedupe in MERGE; tests in dbt |
| Disabling `require_ssl` / public endpoint | Data exposure | TLS + private subnets |

**Official docs:** [Troubleshooting queries](https://docs.aws.amazon.com/redshift/latest/dg/queries-troubleshooting.html) · [Load error reference](https://docs.aws.amazon.com/redshift/latest/dg/r_Load_Error_Reference.html) · [Serializable isolation](https://docs.aws.amazon.com/redshift/latest/dg/c_serial_isolation.html) · [STL_ALERT_EVENT_LOG](https://docs.aws.amazon.com/redshift/latest/dg/r_STL_ALERT_EVENT_LOG.html) · [Query monitoring rules](https://docs.aws.amazon.com/redshift/latest/dg/cm-c-wlm-query-monitoring-rules.html)

---

## O. Quick Reference & Checklists

### O.1 Admin commands you will use most

The command file ([01-commands.md](01-commands.md)) covers everyday SQL. The commands below are the admin and operations ones.

```sql
-- Who is connected, and what is running right now
SELECT session_id, user_name, database_name, start_time, status
FROM   sys_session_history WHERE status = 'Running';
SELECT query_id, user_id, status, elapsed_time/1e6 AS secs, LEFT(query_text, 80)
FROM   sys_query_history WHERE status = 'running' ORDER BY start_time;

-- Stop a runaway query, or end a whole session
CANCEL <pid>;
SELECT pg_cancel_backend(<pid>);
SELECT pg_terminate_backend(<pid>);

-- Who is blocking whom (locks)
SELECT * FROM svv_transactions WHERE lockable_object_type = 'transactionid' OR granted = false;

-- Table health: skew, unsorted %, stale stats, size
SELECT "table", diststyle, sortkey1, skew_rows, unsorted, stats_off, size AS mb, tbl_rows
FROM   svv_table_info ORDER BY size DESC LIMIT 20;

-- Advisor output (sort/dist keys, ANALYZE, etc.)
SELECT * FROM svv_alter_table_recommendations;

-- Manual maintenance when automatic is not enough
VACUUM SORT ONLY foodrun.orders TO 95 PERCENT;
VACUUM DELETE ONLY foodrun.orders;
ANALYZE foodrun.orders PREDICATE COLUMNS;

-- Load and unload
COPY foodrun.orders FROM 's3://foodrun-raw/orders/' IAM_ROLE default FORMAT AS PARQUET;
SELECT * FROM sys_load_error_detail ORDER BY start_time DESC LIMIT 20;
UNLOAD ('SELECT * FROM foodrun.orders WHERE order_ts < ''2025-01-01''')
TO 's3://foodrun-archive/orders/' IAM_ROLE default FORMAT AS PARQUET PARTITION BY (city);

-- Session knobs
SET statement_timeout TO 300000;          -- 5 minutes, in ms
SET enable_result_cache_for_session TO off;  -- for benchmarking only
SET query_group TO 'dashboards';          -- route to a manual WLM queue
SET wlm_query_slot_count TO 3;            -- manual WLM: borrow slots for one big job
```

```bash
# Provisioned cluster
aws redshift describe-clusters --query 'Clusters[].[ClusterIdentifier,NodeType,NumberOfNodes,ClusterStatus]'
aws redshift pause-cluster  --cluster-identifier foodrun-dw
aws redshift resume-cluster --cluster-identifier foodrun-dw
aws redshift create-cluster-snapshot --cluster-identifier foodrun-dw --snapshot-identifier foodrun-pre-release
aws redshift resize-cluster --cluster-identifier foodrun-dw --node-type ra3.4xlarge --number-of-nodes 4

# Serverless
aws redshift-serverless list-workgroups
aws redshift-serverless update-workgroup --workgroup-name foodrun-wg --base-capacity 32 --max-capacity 128
aws redshift-serverless create-usage-limit --resource-arn <workgroup-arn> \
  --usage-type serverless-compute --amount 500 --period monthly --breach-action deactivate

# Data API (no driver, no connection to keep open)
aws redshift-data execute-statement --workgroup-name foodrun-wg --database dev \
  --sql "SELECT COUNT(*) FROM foodrun.orders"
aws redshift-data get-statement-result --id <statement-id>
```

### O.2 Top 20 parameters

| # | Parameter / setting | Where | What it does | FoodRun starting value | Label |
|---|---|---|---|---|---|
| 1 | Base capacity (RPU) | Serverless workgroup | Starting compute; sets the floor of cost and speed | 8–32 for dev, 32–128 for prod | `Managed-service only` |
| 2 | Max capacity (RPU) | Serverless workgroup | Hard ceiling on scaling, and so on cost | 2–4× base | `Managed-service only` |
| 3 | Price-performance target | Serverless workgroup | AI-driven scaling: cost-first ↔ speed-first | Balanced | `Managed-service only` |
| 4 | Usage limits | Serverless / cluster | Alert, log, or deactivate when RPU-hours or concurrency-scaling time passes a limit | Monthly limit + alert | `Managed-service only` |
| 5 | Node type and count | Provisioned cluster | Compute and managed-storage tier | Smallest RA3 that keeps the hot data and SLA | `Native` |
| 6 | `wlm_json_configuration` | Parameter group | Auto vs manual WLM, queues, priorities, QMR | Auto WLM with priorities | `Native` |
| 7 | Short query acceleration | WLM | Fast lane for short queries | On | `Native` |
| 8 | `max_concurrency_scaling_clusters` | Parameter group | Cap on burst clusters | 1–3 | `Native` |
| 9 | Query monitoring rules | WLM / Serverless | Log, hop, or abort bad queries | Abort > 30 min scans on BI queue | `Native` |
| 10 | `statement_timeout` | Parameter group / session / user | Kills long statements (ms) | 300000 for BI users | `Native` |
| 11 | `max_query_execution_time` | Serverless workgroup | Serverless query time limit (seconds) | 1800 | `Managed-service only` |
| 12 | Session timeout | `CREATE/ALTER USER ... SESSION TIMEOUT` | Closes idle sessions (seconds) | 3600 for humans | `Native` |
| 13 | `require_ssl` | Parameter group / workgroup | Forces TLS | `true` | `Native` |
| 14 | `enable_user_activity_logging` | Parameter group / workgroup | Logs every query text to the audit log | `true` in prod | `Native` |
| 15 | `auto_analyze` | Parameter group | Background ANALYZE | `true` | `Native` |
| 16 | `auto_mv` | Parameter group / workgroup | Automatic materialized views | `true` | `Native` |
| 17 | `enable_result_cache_for_session` | Session | Result cache on/off | `on` (off only for tests) | `Native` |
| 18 | `search_path` | Parameter group / user / session | Default schema lookup | `'$user', foodrun, public` | `Native` |
| 19 | `enable_case_sensitive_identifier` | Parameter group / session | Case-sensitive names (helps with Spark/Iceberg tools) | `false` unless needed | `Native` |
| 20 | Automated snapshot retention / maintenance track | Cluster settings | Recovery window; Current vs Trailing patch track | 7–35 days; Trailing for prod | `Managed-service only` |

> The full parameter list, with defaults and notes, is in [C. Configuration Reference](#c-configuration-reference). Timeout settings are in [C.11 Timeouts](#c11-timeouts).

### O.3 Performance checklist

- [ ] Every big fact table has a sort key that matches the most common filter (usually a date like `order_ts`), or `SORTKEY AUTO`.
- [ ] Large tables that are joined together share a `DISTKEY` on the join column (for example `orders` and `order_items` on `order_id`).
- [ ] Small dimension tables (cities, cuisines) use `DISTSTYLE ALL` or `AUTO`.
- [ ] `svv_table_info.skew_rows` is below about 4 for the big tables.
- [ ] Columns use `ENCODE AUTO` (the default); you did not force `RAW` on sort-key columns without testing.
- [ ] `stats_off` is below 10 and `unsorted` is below 20% on hot tables, or automatic vacuum and analyze are keeping up.
- [ ] Dashboards query materialized views with `AUTO REFRESH YES`, not the raw fact tables.
- [ ] Result cache is on, and repeated dashboard queries show `result_cache_hit = true`.
- [ ] `EXPLAIN` for the top 10 queries shows no `DS_BCAST_INNER` or `DS_DIST_BOTH` on large tables.
- [ ] `sys_query_detail` shows no big `spilled_block_local_disk` / disk spill on top queries ⚠️ VERIFY (column name).
- [ ] Loads use `COPY` from many files of similar size (a multiple of slice count), never single-row `INSERT`s.
- [ ] `SELECT *` is not used in dashboards; only needed columns are read.
- [ ] Short query acceleration is on, and BI queries have higher WLM priority than ETL.
- [ ] Spectrum / Iceberg tables are partitioned and stored as Parquet, and queries filter on the partition column.

### O.4 Production readiness checklist

- [ ] Right deployment picked: Serverless for spiky or unknown load; provisioned RA3 (with reserved nodes) for steady 24×7 load ([H.2](#h-resource-utilization--cost-optimization)).
- [ ] The cluster or workgroup is in private subnets, with `PubliclyAccessible = false`.
- [ ] Multi-AZ (provisioned RA3) or a cross-Region snapshot copy is set up if the recovery target needs it.
- [ ] Automated snapshot retention is set; a manual snapshot is taken before every big release.
- [ ] A restore from snapshot has been tested in the last quarter, and the time it took is written down.
- [ ] Maintenance window is at a quiet hour; prod uses the Trailing track (or Current, after testing on staging).
- [ ] WLM is configured (auto WLM + priorities, or manual queues), with QMR rules for runaway queries.
- [ ] Concurrency scaling is on for BI queues, with a usage limit.
- [ ] Serverless: base RPU, max RPU, and a monthly usage limit are set.
- [ ] Apps connect through a pool or the Data API, and close idle sessions ([D](#d-connection-management--pooling)).
- [ ] Python UDFs have been moved to Lambda UDFs or SQL UDFs (Python UDF support ends after 2026-06-30).
- [ ] Schema changes go through version control (dbt, Flyway or Liquibase), not hand-run SQL.
- [ ] CloudWatch alarms exist for the metrics in [J](#j-monitoring--observability).
- [ ] Runbook covers: resize, restore, failover, credentials rotation, and the troubleshooting cases in [N](#n-troubleshooting--anti-patterns).

### O.5 Security checklist

- [ ] Humans sign in with IAM Identity Center or IAM federation (`GetClusterCredentials` / `GetCredentials`), not shared passwords.
- [ ] The admin password is in Secrets Manager (`--manage-master-password`) and rotates.
- [ ] Access uses roles (RBAC): `foodrun_analyst`, `foodrun_etl`, `foodrun_admin`; nobody works day to day as the admin user.
- [ ] `PUBLIC` has no `CREATE` on schemas, and no broad grants on sensitive tables.
- [ ] Row-level security limits city managers to their own city's orders.
- [ ] Dynamic data masking hides customer phone numbers and emails from analysts.
- [ ] `require_ssl = true`; clients use `sslmode=verify-full`.
- [ ] Encryption at rest with AWS KMS (a customer managed key if your policy needs it).
- [ ] Enhanced VPC routing is on, so `COPY`/`UNLOAD` traffic stays inside the VPC.
- [ ] Security groups allow port 5439 only from app subnets and the bastion / VPN.
- [ ] Audit logging (connection, user, user activity) goes to CloudWatch Logs or S3, with retention set.
- [ ] CloudTrail records Redshift and Redshift Serverless API calls.
- [ ] `COPY`/`UNLOAD` use IAM roles, never access keys in SQL.
- [ ] Data shares and Lake Formation grants are reviewed every quarter.

### O.6 Monitoring checklist

- [ ] CloudWatch alarms on: `CPUUtilization`, `PercentageDiskSpaceUsed`, `HealthStatus`, `MaintenanceMode`, `WLMQueueLength`, `QueryDuration` (provisioned); `ComputeCapacity`, `ComputeSeconds`, `QueryRuntimeBreakdown` (Serverless) ⚠️ VERIFY (exact Serverless metric names).
- [ ] A daily query lists the 20 slowest and the 20 most expensive queries from `sys_query_history`.
- [ ] A daily check of `stl_alert_event_log` for missing stats, nested loops and large broadcasts.
- [ ] A weekly table-health report from `svv_table_info` (skew, unsorted, stats_off, size).
- [ ] Load failures (`sys_load_error_detail`) raise an alert in the data team's channel.
- [ ] Concurrency scaling usage and Serverless RPU-hours are on a dashboard, next to the budget.
- [ ] AWS Budgets / Cost Anomaly Detection is on for Redshift.
- [ ] Event subscriptions (Amazon SNS) send cluster events: failures, maintenance, resizes.
- [ ] System-view data you need for more than a few days is copied to a history table ⚠️ VERIFY (retention per view).

### O.7 Cost checklist

- [ ] Pricing reviewed on the [official pricing page](https://aws.amazon.com/redshift/pricing/), not on old blog posts.
- [ ] Dev and test clusters pause at night and on weekends (scheduled actions), or run on Serverless with a low base RPU.
- [ ] Steady prod clusters use reserved nodes; Serverless prod checks whether Serverless reservations fit.
- [ ] Serverless max RPU and a monthly usage limit are set, so a bad query cannot run up the bill.
- [ ] Concurrency scaling has a usage limit and a cap on clusters.
- [ ] Old manual snapshots are deleted; snapshot retention matches the real recovery need.
- [ ] Cold history is unloaded to S3 (Parquet) and queried with Spectrum, not kept in managed storage.
- [ ] Spectrum queries filter on partitions and read Parquet, so they scan fewer bytes.
- [ ] Unused tables (no scans in 90 days) are found with `sys_query_detail` / `svv_table_info` and dropped or unloaded.
- [ ] Dashboards hit materialized views and the result cache instead of re-scanning facts.
- [ ] The Waste Hunt in [H.8](#h-resource-utilization--cost-optimization) is run every quarter.

### O.8 Tools

| Tool | Use it for | Label |
|---|---|---|
| Amazon Redshift Query Editor v2 | Browser SQL, charts, saved queries, notebooks | `Managed-service only` |
| Amazon Redshift console | Cluster / workgroup setup, query monitoring, Advisor | `Managed-service only` |
| AWS CLI (`redshift`, `redshift-serverless`, `redshift-data`) | Scripting admin tasks | `Managed-service only` |
| Redshift Data API | SQL over HTTPS from Lambda, Step Functions, apps | `Managed-service only` |
| Amazon CloudWatch | Metrics, alarms, audit log destination | `Managed-service only` |
| AWS CloudTrail | API audit trail | `Managed-service only` |
| Amazon Redshift Advisor | Sort/dist key, compression and other advice | `Managed-service only` |
| AWS Schema Conversion Tool / DMS | Migrating from other warehouses | `Managed-service only` |
| `redshift_connector` (Python), JDBC, ODBC drivers | App and BI connections | `Native` |
| `psql` | Quick admin sessions (PostgreSQL wire protocol) | `External tool (OSS)` |
| dbt (`dbt-redshift`) | Transformations, tests, docs | `External tool (OSS)` |
| Flyway / Liquibase | Versioned schema migrations | `External tool (OSS)` |
| DBeaver | Desktop SQL client | `External tool (OSS)` |
| Apache Airflow / Amazon MWAA | Orchestrating loads and refreshes | `External tool (OSS)` / `Managed-service only` |
| Tableau, Power BI, Amazon QuickSight | Dashboards | `External tool (commercial)` / `Managed-service only` |

**Official docs:** [Redshift Management Guide](https://docs.aws.amazon.com/redshift/latest/mgmt/welcome.html) · [Redshift Database Developer Guide](https://docs.aws.amazon.com/redshift/latest/dg/welcome.html) · [Redshift SQL reference](https://docs.aws.amazon.com/redshift/latest/dg/cm_chap_SQLCommandsReference.html) · [AWS CLI redshift-serverless](https://docs.aws.amazon.com/cli/latest/reference/redshift-serverless/) · [Amazon Redshift pricing](https://aws.amazon.com/redshift/pricing/)

---

## Sources

All accessed 2026-12-17.

- Amazon Redshift pricing: https://aws.amazon.com/redshift/pricing/
- Amazon Redshift Management Guide: https://docs.aws.amazon.com/redshift/latest/mgmt/welcome.html
- Amazon Redshift Database Developer Guide: https://docs.aws.amazon.com/redshift/latest/dg/welcome.html
- Cluster versions (patch release notes): https://docs.aws.amazon.com/redshift/latest/mgmt/cluster-versions.html
- Amazon Redshift Serverless: https://docs.aws.amazon.com/redshift/latest/mgmt/working-with-serverless.html
- Serverless capacity (RPU): https://docs.aws.amazon.com/redshift/latest/mgmt/serverless-capacity.html
- Serverless billing: https://docs.aws.amazon.com/redshift/latest/mgmt/serverless-billing.html
- Clusters and nodes: https://docs.aws.amazon.com/redshift/latest/mgmt/working-with-clusters.html
- Multi-AZ deployments: https://docs.aws.amazon.com/redshift/latest/mgmt/managing-cluster-multi-az.html
- Parameter groups: https://docs.aws.amazon.com/redshift/latest/mgmt/working-with-parameter-groups.html
- Quotas and limits: https://docs.aws.amazon.com/redshift/latest/mgmt/amazon-redshift-limits.html
- Workload management: https://docs.aws.amazon.com/redshift/latest/dg/cm-c-implementing-workload-management.html
- Automatic WLM: https://docs.aws.amazon.com/redshift/latest/dg/automatic-wlm.html
- Short query acceleration: https://docs.aws.amazon.com/redshift/latest/dg/wlm-short-query-acceleration.html
- Query monitoring rules: https://docs.aws.amazon.com/redshift/latest/dg/cm-c-wlm-query-monitoring-rules.html
- Concurrency scaling: https://docs.aws.amazon.com/redshift/latest/dg/concurrency-scaling.html
- Result caching: https://docs.aws.amazon.com/redshift/latest/dg/c_challenges_achieving_high_performance_queries.html#result-caching
- Materialized views: https://docs.aws.amazon.com/redshift/latest/dg/materialized-view-overview.html
- Distribution styles: https://docs.aws.amazon.com/redshift/latest/dg/c_choosing_dist_sort.html
- Sort keys: https://docs.aws.amazon.com/redshift/latest/dg/t_Sorting_data.html
- Automatic table optimization: https://docs.aws.amazon.com/redshift/latest/dg/t_Creating_tables.html
- VACUUM: https://docs.aws.amazon.com/redshift/latest/dg/r_VACUUM_command.html
- COPY: https://docs.aws.amazon.com/redshift/latest/dg/r_COPY.html
- UNLOAD: https://docs.aws.amazon.com/redshift/latest/dg/r_UNLOAD.html
- Serializable isolation: https://docs.aws.amazon.com/redshift/latest/dg/c_serial_isolation.html
- SYS monitoring views: https://docs.aws.amazon.com/redshift/latest/dg/serverless_views-monitoring.html
- CloudWatch metrics (provisioned): https://docs.aws.amazon.com/redshift/latest/mgmt/metrics-listing.html
- Monitoring Redshift Serverless (CloudWatch metrics): https://docs.aws.amazon.com/redshift/latest/mgmt/serverless-monitoring.html
- Serverless audit logging: https://docs.aws.amazon.com/redshift/latest/mgmt/serverless-audit-logging.html
- Usage limits: https://docs.aws.amazon.com/redshift/latest/mgmt/managing-cluster-usage-limits.html
- Querying Apache Iceberg tables: https://docs.aws.amazon.com/redshift/latest/dg/querying-iceberg.html
- Role-based access control: https://docs.aws.amazon.com/redshift/latest/dg/t_Roles.html
- Row-level security: https://docs.aws.amazon.com/redshift/latest/dg/t_rls.html
- Dynamic data masking: https://docs.aws.amazon.com/redshift/latest/dg/t_ddm.html
- Database audit logging: https://docs.aws.amazon.com/redshift/latest/mgmt/db-auditing.html
- Data encryption: https://docs.aws.amazon.com/redshift/latest/mgmt/security-server-side-encryption.html
- Enhanced VPC routing: https://docs.aws.amazon.com/redshift/latest/mgmt/enhanced-vpc-routing.html
- Data sharing: https://docs.aws.amazon.com/redshift/latest/dg/datashare-overview.html
- Redshift Spectrum: https://docs.aws.amazon.com/redshift/latest/dg/c-using-spectrum.html
- Zero-ETL integrations: https://docs.aws.amazon.com/redshift/latest/mgmt/zero-etl-using.html
- Streaming ingestion: https://docs.aws.amazon.com/redshift/latest/dg/materialized-view-streaming-ingestion.html
- Redshift Data API: https://docs.aws.amazon.com/redshift/latest/mgmt/data-api.html
- Redshift ML: https://docs.aws.amazon.com/redshift/latest/dg/machine_learning.html
- Lambda UDFs: https://docs.aws.amazon.com/redshift/latest/dg/udf-creating-a-lambda-sql-udf.html
- Snapshots: https://docs.aws.amazon.com/redshift/latest/mgmt/working-with-snapshots.html
- Pausing and resuming clusters: https://docs.aws.amazon.com/redshift/latest/mgmt/rs-mgmt-pause-resume-cluster.html
- Reserved nodes: https://docs.aws.amazon.com/redshift/latest/mgmt/purchase-reserved-node-instance.html
- redshift_connector (GitHub): https://github.com/aws/amazon-redshift-python-driver
- dbt-redshift: https://docs.getdbt.com/docs/core/connect-data-platform/redshift-setup

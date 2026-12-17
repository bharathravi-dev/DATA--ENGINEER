# Snowflake — Architecture, Configuration & Efficiency Guide

> Commands reference: [../snowflake.md](../snowflake.md) · Practice data: [../../../sample-data/snowflake.sql](../../../sample-data/snowflake.sql)
> Versions covered: Snowflake is a SaaS product with no versions you install. New releases roll out every week and are staged across accounts over a day or two. Changes that can break existing code ship separately in monthly **behavior change bundles** named `YYYY_NN` (A.9). Run `SELECT CURRENT_VERSION();` to see the release your account is on. This guide follows the docs and release notes up to the date below. Features still in Preview are marked *(Preview)*.
> Editions / services: **Standard**, **Enterprise**, **Business Critical** and **Virtual Private Snowflake (VPS)**, on AWS, Azure and Google Cloud. Warehouse types: standard (Gen1 and Gen2), Snowpark-optimized, adaptive and interactive. Serverless features (Snowpipe, serverless tasks, auto-clustering, Search Optimization, materialized-view refresh, replication and others) are billed separately from warehouses.
> Last verified: 2026-12-17 (checked against docs.snowflake.com: CREATE WAREHOUSE, Gen2 and adaptive warehouses, the parameters reference, resource monitors, budgets, editions, compute cost, Account Usage, behavior change management, the MFA rollout and hybrid-table limits. Anything we could not confirm in this pass, or that changes often, is marked ⚠️ VERIFY. Check those against the linked page before you rely on them.)

**How to read this guide.** The command file ([../snowflake.md](../snowflake.md)) shows *how to type things*: `CREATE WAREHOUSE`, `VARIANT`, `QUALIFY`, time travel, `COPY INTO`, streams, tasks, grants. This guide explains *how Snowflake works and how to make it cheap, fast and safe*. Every feature carries one label:
`Native` (works on every edition) · `Native (paid edition / license)` (needs a higher edition, usually Enterprise or Business Critical; the edition is named each time) · `Managed-service only` (Snowflake only exists as a managed service, so every feature is "managed" in a sense. We use this label only for things Snowflake runs on your behalf **that you cannot configure or turn off**: the cloud services layer, micro-partitioning, fail-safe, the metadata store, background compaction) · `External tool (OSS)` · `External tool (commercial)`.
"Default" always means the documented out-of-the-box value. "Starting point" is a rule of thumb to begin testing from, never a promise of the best value.

**Where settings live in Snowflake.** There is no server, no config file and no restart. Settings live at several levels, and **the most specific level wins** (object beats session beats user beats account):

| Level | Examples | How you change it | Change scope |
|---|---|---|---|
| Organization | Accounts, org-wide usage views, org-level budgets, replication between accounts | `CREATE ACCOUNT`, `ORGADMIN` / `GLOBALORGADMIN` functions | dynamic |
| Account | `NETWORK_POLICY`, `MIN_DATA_RETENTION_TIME_IN_DAYS`, `PERIODIC_DATA_REKEYING`, default `TIMEZONE`, `STATEMENT_TIMEOUT_IN_SECONDS` | `ALTER ACCOUNT SET ...` (ACCOUNTADMIN) | dynamic (new sessions and statements) |
| User | Default role, default warehouse, `NETWORK_POLICY`, session-parameter defaults for that user, `TYPE = PERSON / SERVICE` | `ALTER USER ... SET ...` | dynamic (next session) |
| Session | `QUERY_TAG`, `TIMEZONE`, `USE_CACHED_RESULT`, `STATEMENT_TIMEOUT_IN_SECONDS`, `AUTOCOMMIT` | `ALTER SESSION SET ...`, driver connection options | session-level |
| Warehouse | Size, type, generation, cluster counts, `AUTO_SUSPEND`, `MAX_CONCURRENCY_LEVEL`, statement timeouts, resource monitor | `CREATE / ALTER WAREHOUSE` | dynamic (size change applies to new queries) |
| Database / schema / table | `DATA_RETENTION_TIME_IN_DAYS`, `MAX_DATA_EXTENSION_TIME_IN_DAYS`, `TRANSIENT`, clustering keys, Search Optimization, tags, policies | `CREATE / ALTER DATABASE / SCHEMA / TABLE` | dynamic |
| Task / pipe / dynamic table | Schedules, `TARGET_LAG`, `SUSPEND_TASK_AFTER_NUM_FAILURES`, `PIPE_EXECUTION_PAUSED` | `CREATE / ALTER TASK / PIPE / DYNAMIC TABLE` | dynamic |

`SHOW PARAMETERS [LIKE '<pattern>'] IN ACCOUNT | USER <name> | SESSION | WAREHOUSE <name> | TABLE <name>` shows the value at each level and the `level` column tells you where it was set.

---

## ⚡ Efficiency at a Glance

The question this guide answers: *how do I make Snowflake do the most work for the fewest credits, with nothing running idle, nothing over-sized and nothing stored longer than it needs to be?* In Snowflake the bill is **warehouse credits (per second, 60 s minimum per resume) + serverless credits + cloud services above the free 10% + storage (including time travel and fail-safe bytes) + data transfer**. Every lever below cuts one of those. They are listed roughly in order of impact.

| Lever | What it saves | Type (Native/Paid/Managed/External) | Where configured | Section |
|---|---|---|---|---|
| `AUTO_SUSPEND = 60` (seconds) on every warehouse that does not serve a cache-sensitive BI load | Idle credits, which are often the biggest waste in a new account | Native | `ALTER WAREHOUSE ... SET AUTO_SUSPEND` | C.1, H |
| One warehouse per workload (load, transform, BI, ad hoc, data science) | Over-sizing, noisy neighbours, and a clear per-team bill | Native | `CREATE WAREHOUSE` + grants | B, H |
| Right-size: start XSMALL/SMALL, size up only when Query Profile shows spilling or long scans | Credits (each size step doubles the hourly rate) | Native | `WAREHOUSE_SIZE` | F, H |
| Scale **out** (multi-cluster) for concurrency, scale **up** for big queries; never both by reflex | Credits and queueing | Native (paid edition / license): multi-cluster needs Enterprise | `MIN/MAX_CLUSTER_COUNT`, `SCALING_POLICY` | C.1, G |
| Resource monitors on every warehouse + budgets for serverless and AI | Runaway spend | Native | `CREATE RESOURCE MONITOR`, Snowsight budgets | C.11, H |
| `STATEMENT_TIMEOUT_IN_SECONDS` on warehouses and service users (default is 2 days) | Runaway queries that burn credits for hours | Native | `ALTER WAREHOUSE / USER / ACCOUNT` | C.10 |
| Transient tables and short `DATA_RETENTION_TIME_IN_DAYS` for staging and scratch data | Time-travel and fail-safe storage on high-churn tables | Native | `CREATE TRANSIENT TABLE`, schema/database default | E, H |
| Pruning-friendly loads (sort by date on insert) and clustering keys only on very large, well-filtered tables | Micro-partitions scanned | Native (clustering) / Managed-service only (auto-clustering credits) | `CLUSTER BY` | F |
| Result cache (24 h, free) and stable query text for dashboards | Whole repeated queries | Native | Default on (`USE_CACHED_RESULT`) | E |
| Gen2 standard warehouses for DML-heavy and scan-heavy work | Run time per job (fewer credits if faster than the rate difference) | Native (region-dependent) | `GENERATION = '2'` | C.1, F |
| Dynamic tables with a realistic `TARGET_LAG` instead of 1-minute tasks | Constant warehouse wake-ups | Native | `CREATE DYNAMIC TABLE ... TARGET_LAG` | F, H |
| Query Acceleration Service with a capped scale factor for spiky big scans | Over-sizing a warehouse for a few outlier queries | Native (paid edition / license): Enterprise | `ENABLE_QUERY_ACCELERATION`, `QUERY_ACCELERATION_MAX_SCALE_FACTOR` | F |
| `QUERY_TAG` on every pipeline and service + `QUERY_ATTRIBUTION_HISTORY` | Finds who spends what | Native | `ALTER SESSION SET QUERY_TAG`, Account Usage | J, H |
| Drop unused clones, old Search Optimization and unused materialized views | Storage and serverless maintenance credits | Native | Waste Hunt queries | H.8 |
| Keep cloud services cheap: avoid thousands of tiny queries, `SHOW` loops and single-row inserts | Cloud services credits above the 10% adjustment | Native | Client and pipeline design | D, H |
| Adaptive warehouses for mixed or unpredictable workloads | Manual sizing and idle clusters | Native (paid edition / license): Enterprise, select regions | `CREATE ADAPTIVE WAREHOUSE` | C.1, H |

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

### A.1 The one-paragraph version

Snowflake separates **storage**, **compute** and **services**. All table data lives once, in Snowflake's own compressed columnar files (micro-partitions) inside the cloud provider's object storage (S3, Azure Blob or Google Cloud Storage). Compute is a set of **virtual warehouses**: clusters of machines you start, stop and resize in seconds, each with its own CPU, memory and local SSD cache. Any number of warehouses can read the same data at the same time without slowing each other down. A shared **cloud services layer** sits on top: it logs you in, parses and optimizes SQL, keeps all metadata (which micro-partition holds which value ranges), runs transactions and serves the result cache. You pay for warehouses by the second while they run, for serverless features by what they use, and for storage by the terabyte per month. The command file sketches this in one picture ([../snowflake.md §1](../snowflake.md)). This section goes deeper.

### A.2 Big-picture diagram

```mermaid
flowchart TB
    subgraph Clients["Clients"]
        SS[Snowsight web UI]
        CLI[Snowflake CLI / SnowSQL]
        DRV[JDBC / ODBC / Python / Go / .NET / Node.js drivers]
        API[SQL API - REST]
        BI[BI tools, dbt, Airflow]
    end

    subgraph CS["Cloud services layer (Managed-service only)"]
        AUTH[Authentication + access control]
        OPT[Parser + optimizer]
        META[(Metadata store:<br/>micro-partition min/max,<br/>row counts, versions)]
        TXN[Transaction manager]
        RC[(Result cache - 24 h)]
    end

    subgraph Compute["Compute"]
        WH1[Warehouse WH_LOAD<br/>XSMALL]
        WH2[Warehouse WH_TRANSFORM<br/>MEDIUM Gen2]
        WH3[Warehouse WH_BI<br/>SMALL x 1-4 clusters]
        SL[Serverless compute:<br/>Snowpipe, serverless tasks,<br/>auto-clustering, SOS, MV refresh]
        LC[(Local SSD cache<br/>per warehouse)]
    end

    subgraph Storage["Storage layer - cloud object storage"]
        MP[(Micro-partitions<br/>50-500 MB uncompressed,<br/>columnar, immutable)]
        TT[(Time travel versions)]
        FS[(Fail-safe - 7 days,<br/>Managed-service only)]
        ICE[(Iceberg tables in<br/>your own bucket)]
    end

    Clients --> CS
    CS --> Compute
    WH1 --- LC
    WH2 --- LC
    WH3 --- LC
    Compute --> Storage
    SL --> Storage
```

### A.3 Components

| Component | What it does | You control | Label |
|---|---|---|---|
| Cloud services layer | Login, SQL compile, optimizer, metadata, access checks, transactions, result cache, `SHOW`/`DESCRIBE` | Nothing directly; you only pay for it above the 10% daily adjustment (H.1) | Managed-service only |
| Virtual warehouse | Runs queries, DML and loads. One or more clusters of compute nodes, each with memory and local SSD | Type, size, generation, cluster count, suspend/resume, timeouts | Native |
| Serverless compute | Snowpipe, serverless tasks, auto-clustering, Search Optimization maintenance, materialized-view refresh, replication, Query Acceleration | Turn features on or off; budgets track them | Native / Native (paid edition / license) |
| Storage layer | Micro-partitions in object storage, compressed, encrypted at rest | Retention, transient vs permanent, clustering | Native |
| Metadata store | Min/max and distinct counts per column per micro-partition, row counts, table versions | Nothing (it is why `COUNT(*)` and `MIN/MAX` on a table can return without a warehouse) | Managed-service only |
| Result cache | Stores query results for 24 h (extended on each reuse, up to 31 days) | `USE_CACHED_RESULT` per session | Native |
| Local disk cache | Micro-partition data cached on the warehouse's SSD; lost on suspend | Indirectly, through `AUTO_SUSPEND` | Native |
| Fail-safe | 7 days of extra recovery after time travel ends, by Snowflake Support only | Nothing (choose transient/temporary tables to avoid it) | Managed-service only |

### A.4 Object hierarchy

```text
Organization (ORGADMIN / GLOBALORGADMIN)
└── Account  (one region, one cloud, one edition)
    ├── Users, roles, database roles, network policies, integrations
    ├── Warehouses, resource monitors, compute pools
    └── Database
        └── Schema
            ├── Tables (permanent / transient / temporary / hybrid / Iceberg / dynamic / external)
            ├── Views, materialized views, secure views
            ├── Stages, file formats, pipes, streams, tasks
            ├── Functions, procedures (SQL, JavaScript, Python, Java, Scala)
            └── Policies (masking, row access, aggregation, projection), tags
```

An **account** lives in exactly one cloud region. To be in two regions you need two accounts in one organization, plus replication (G.4). The edition is set per account.

### A.5 Query lifecycle (what happens when FoodRun runs a query)

FoodRun's ops dashboard asks: "revenue per city for yesterday".

```sql
SELECT r.city, SUM(o.total_amount) AS revenue
FROM foodrun_prod.marts.orders o
JOIN foodrun_prod.marts.restaurants r ON r.restaurant_id = o.restaurant_id
WHERE o.order_date = CURRENT_DATE - 1
GROUP BY r.city;
```

1. **Connect.** The driver authenticates (key-pair, OAuth or SSO) against the cloud services layer and gets a session token. No warehouse is involved yet.
2. **Compile.** Cloud services parses the SQL, checks privileges and policies (masking, row access) and builds a plan.
3. **Result cache check.** If the exact same query text ran in the last 24 h, the role has access, and the underlying data has not changed, the stored result comes back. **No warehouse runs and no warehouse credits are used.**
4. **Prune.** The optimizer reads micro-partition metadata. Only partitions whose `order_date` min/max range covers yesterday are kept. On a table loaded in date order this can skip 99%+ of partitions.
5. **Resume the warehouse** if it is suspended and `AUTO_RESUME = TRUE` (60 s minimum billing starts now).
6. **Execute.** The warehouse reads the needed columns of the kept partitions, first from its local SSD cache, then from object storage. Joins and aggregations run in memory. If memory runs out, data **spills** to local disk, then to remote storage (very slow).
7. **Return.** Results go back to the client in chunks and are saved in the result cache.
8. **Record.** The query appears in `INFORMATION_SCHEMA.QUERY_HISTORY` at once and in `SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY` within about 45 minutes.

### A.6 Micro-partitions and pruning

- Every table is split automatically into **micro-partitions** of 50–500 MB of uncompressed data (much smaller on disk). You never create or name them. `Managed-service only`.
- Each micro-partition stores every column separately (columnar) and is **immutable**. An `UPDATE` or `DELETE` writes new micro-partitions and marks the old ones as no longer current. The old ones stay for time travel and fail-safe, which is why churny tables cost storage (E.6).
- For every column in every micro-partition, Snowflake keeps min, max, distinct count and null count. This is what makes pruning work: a filter like `order_date = '2026-12-16'` skips every partition whose range cannot contain that date.
- Pruning works only as well as data is **ordered**. Data loaded day by day is naturally clustered by date. Data that has been updated randomly for months is not, and every query scans more partitions. Fix that with a clustering key (F.4) or by re-sorting the table.
- Pruning does not help when the filter wraps the column in a function (`WHERE TO_CHAR(order_ts,'YYYY-MM-DD') = ...`) in many cases, or when the filter is on a column with values spread across every partition (such as a random UUID).

### A.7 The three caches

| Cache | Where | Lives for | Cost when hit | Cleared by |
|---|---|---|---|---|
| Metadata | Cloud services | Always | No warehouse; may count as cloud services | Never; always current |
| Result cache | Cloud services | 24 h from last use, renewed on each reuse, up to 31 days from first run | No warehouse credits | Data change in a referenced table, different query text, non-deterministic functions such as `CURRENT_TIMESTAMP()`, `USE_CACHED_RESULT = FALSE` |
| Warehouse (local disk) cache | Local SSD of each warehouse cluster | While the warehouse runs | Normal warehouse credits, but faster | Warehouse suspend, resize (new nodes start cold) |

E covers how to get the most out of each.

### A.8 Editions at a glance

| Capability | Standard | Enterprise | Business Critical | VPS |
|---|---|---|---|---|
| Time travel window | 0–1 day | up to 90 days | up to 90 days | up to 90 days |
| Fail-safe (7 days, permanent tables) | ✓ | ✓ | ✓ | ✓ |
| Multi-cluster warehouses | — | ✓ | ✓ | ✓ |
| Materialized views, Search Optimization, Query Acceleration | — | ✓ | ✓ | ✓ |
| Column-level security (masking), row access policies, tag-based masking | — | ✓ | ✓ | ✓ |
| Periodic rekeying of encrypted data | — | ✓ | ✓ | ✓ |
| Database and share replication | ✓ | ✓ | ✓ | ✓ |
| Failover / failback and client redirect | — | — | ✓ | ✓ |
| Tri-Secret Secure (customer-managed key + Snowflake key) | — | — | ✓ | ✓ |
| Private connectivity (AWS PrivateLink, Azure Private Link, GCP Private Service Connect) | — | — | ✓ | ✓ |
| HIPAA / HITRUST, PCI DSS support | — | — | ✓ (HIPAA needs a signed BAA) | ✓ |
| Separate, dedicated Snowflake environment | — | — | — | ✓ |

Prices per credit differ by edition, cloud and region. Check the [pricing page](https://www.snowflake.com/en/pricing-options/) and the Service Consumption Table; this guide never quotes them.

### A.9 Release model and behavior change bundles

- **Weekly releases.** New features and fixes ship every week, rolled out across accounts in stages. You cannot pick or pin a release. `SELECT CURRENT_VERSION();` shows yours. Enterprise and higher accounts can ask for **early access** to a release on designated accounts (⚠️ VERIFY the current name of this option).
- **Behavior change bundles.** Changes that might break existing code (a function now returns a different type, a default flips) are grouped into a bundle named `YYYY_NN` (for example `2026_07`). Bundles come out about monthly, except November and December. Each bundle goes through:
  1. **Testing period** (about a month): disabled by default. You can turn it on in a test account to check your code.
  2. **Opt-out period** (about a month): enabled by default. You can still turn it off to buy time.
  3. **Generally enabled**: on for everyone. Earlier opt-outs are cleared.
- Manage bundles with system functions (run as ACCOUNTADMIN):

```sql
SELECT SYSTEM$BEHAVIOR_CHANGE_BUNDLE_STATUS('2026_07');   -- ⚠️ VERIFY bundle id
SELECT SYSTEM$ENABLE_BEHAVIOR_CHANGE_BUNDLE('2026_07');   -- test it early
SELECT SYSTEM$DISABLE_BEHAVIOR_CHANGE_BUNDLE('2026_07');  -- opt out during the opt-out period
```

> ⚠️ Danger: opting out only delays a change; it never avoids it. Put "check pending behavior change bundles" into the monthly maintenance list (K.6) and run your dbt/test suite in a dev account with the next bundle turned on.

### A.10 Consistency, transactions and constraints

- **Isolation:** `READ COMMITTED` only. Each statement sees data committed before it started. Inside an explicit transaction, a statement also sees the transaction's own changes.
- **Autocommit** is on by default. Use `BEGIN ... COMMIT` for multi-statement changes.
- **Locks:** DML takes table-level locks for standard tables (more precisely, it locks the affected micro-partitions, but in practice concurrent `UPDATE`/`DELETE`/`MERGE` on the same table often wait for each other). `INSERT` and `COPY` can run concurrently. Waiting statements time out after `LOCK_TIMEOUT` (default 43,200 s = 12 h). ⚠️ VERIFY exact locking granularity for your table type.
- **Hybrid tables** use row-level locking and enforce primary keys (A.11, M.6).
- **Constraints:** `PRIMARY KEY`, `UNIQUE` and `FOREIGN KEY` are stored but **not enforced** on standard tables; only `NOT NULL` is enforced. The command file lists this gotcha. The optimizer can use declared constraints with the `RELY` property for join elimination (F.9).

### A.11 Where Snowflake is the wrong tool

| Need | Why Snowflake struggles | Better choice |
|---|---|---|
| OLTP: thousands of single-row reads and writes per second with millisecond latency | Standard tables are columnar and immutable; each DML rewrites micro-partitions; per-statement overhead is tens of milliseconds or more | PostgreSQL, MySQL, Aurora, Cloud SQL, Azure SQL. Inside Snowflake: hybrid tables for modest operational loads, or Snowflake Postgres (⚠️ VERIFY availability) |
| Sub-10 ms key lookups at very high QPS | Each query goes through cloud services compile | Redis, DynamoDB, Cassandra; interactive tables for low-latency analytics |
| Full-text search engine features (relevance ranking, fuzzy search) | Search Optimization speeds up `SEARCH()` and point lookups but is not a search engine | Elasticsearch / OpenSearch |
| Tiny datasets (a few GB) with constant small queries all day | Warehouse must run all day to answer them | A small Postgres or DuckDB |
| Graph traversal | SQL recursion only | Neo4j |

**Official docs:** [Key concepts & architecture](https://docs.snowflake.com/en/user-guide/intro-key-concepts) · [Micro-partitions & clustering](https://docs.snowflake.com/en/user-guide/tables-clustering-micropartitions) · [Editions](https://docs.snowflake.com/en/user-guide/intro-editions) · [Behavior change management](https://docs.snowflake.com/en/release-notes/bcr-bundles/managing-behavior-change-releases) · [Transactions](https://docs.snowflake.com/en/sql-reference/transactions)

---

## B. Installation & Environment Configuration

### B.1 Ways to get started

There is nothing to install on a server. "Installation" means: create an account, choose cloud + region + edition, then set up clients, roles, warehouses and guard rails.

| Path | Use it for | Label |
|---|---|---|
| Trial account (signup page) | Learning; credits included; pick edition, cloud and region at signup | Native |
| `CREATE ACCOUNT` as ORGADMIN / GLOBALORGADMIN | New accounts in an existing organization (dev, prod, DR) | Native |
| Cloud marketplace (AWS / Azure / GCP) | Billing through your cloud agreement | Native |
| Snowflake CLI (`snow`) | Current command-line tool: SQL, Snowpark, Streamlit, Native Apps, connections | Native (OSS client) |
| SnowSQL | Older CLI; still works, but new work goes to Snowflake CLI (⚠️ VERIFY deprecation timeline) | Native |
| Snowsight | Web UI: worksheets, notebooks, cost management, Query Profile | Native |
| Terraform `snowflakedb/snowflake` provider | Infrastructure as code for warehouses, roles, grants, users | External tool (OSS) — now maintained by Snowflake |
| Local emulators | Not available. There is no local Snowflake. Use a small dev account and XSMALL warehouses | — |

> Region choice is permanent for an account. Pick the region next to your other data (to avoid egress) and check that the features you need (Gen2, adaptive warehouses, hybrid tables, Cortex models) exist there.

### B.2 Minimal setup for FoodRun with SQL

Run as ACCOUNTADMIN once, then stop using ACCOUNTADMIN for daily work.

```sql
USE ROLE SYSADMIN;

-- 1. Databases and schemas: raw landing, staging (churny), marts (served)
CREATE DATABASE IF NOT EXISTS foodrun_prod DATA_RETENTION_TIME_IN_DAYS = 7;
CREATE SCHEMA  IF NOT EXISTS foodrun_prod.raw;
CREATE TRANSIENT SCHEMA IF NOT EXISTS foodrun_prod.staging DATA_RETENTION_TIME_IN_DAYS = 0;
CREATE SCHEMA  IF NOT EXISTS foodrun_prod.marts;

-- 2. One warehouse per workload, all small, all quick to suspend
CREATE WAREHOUSE IF NOT EXISTS wh_load
  WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 60 AUTO_RESUME = TRUE INITIALLY_SUSPENDED = TRUE
  STATEMENT_TIMEOUT_IN_SECONDS = 3600 COMMENT = 'COPY / Snowpipe follow-up loads';

CREATE WAREHOUSE IF NOT EXISTS wh_transform
  WAREHOUSE_SIZE = MEDIUM GENERATION = '2' AUTO_SUSPEND = 60 AUTO_RESUME = TRUE
  INITIALLY_SUSPENDED = TRUE STATEMENT_TIMEOUT_IN_SECONDS = 7200 COMMENT = 'dbt models';

CREATE WAREHOUSE IF NOT EXISTS wh_bi
  WAREHOUSE_SIZE = SMALL MIN_CLUSTER_COUNT = 1 MAX_CLUSTER_COUNT = 3 SCALING_POLICY = STANDARD
  AUTO_SUSPEND = 300 AUTO_RESUME = TRUE INITIALLY_SUSPENDED = TRUE
  STATEMENT_TIMEOUT_IN_SECONDS = 600 STATEMENT_QUEUED_TIMEOUT_IN_SECONDS = 120
  COMMENT = 'Dashboards (multi-cluster needs Enterprise)';

CREATE WAREHOUSE IF NOT EXISTS wh_adhoc
  WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 60 AUTO_RESUME = TRUE INITIALLY_SUSPENDED = TRUE
  STATEMENT_TIMEOUT_IN_SECONDS = 1800 COMMENT = 'Analysts, notebooks';

-- 3. Guard rail before anyone runs anything
USE ROLE ACCOUNTADMIN;
CREATE RESOURCE MONITOR IF NOT EXISTS rm_foodrun_monthly
  WITH CREDIT_QUOTA = <monthly_credits> FREQUENCY = MONTHLY START_TIMESTAMP = IMMEDIATELY
  TRIGGERS ON 75 PERCENT DO NOTIFY
           ON 90 PERCENT DO SUSPEND
           ON 100 PERCENT DO SUSPEND_IMMEDIATE;
ALTER WAREHOUSE wh_adhoc SET RESOURCE_MONITOR = rm_foodrun_monthly;
```

Roles, users and grants for this layout are in I.3. Loading syntax (stages, `COPY INTO`, Snowpipe) is in the command file ([../snowflake.md §6](../snowflake.md)).

### B.3 Snowflake CLI connection setup

```bash
# Install (pick one)
pipx install snowflake-cli          # or: brew install snowflake-cli  (⚠️ VERIFY tap name)

# Create a named connection that uses key-pair auth (no password)
snow connection add --connection-name foodrun_dev \
  --account <orgname>-<accountname> --user <svc_user> \
  --authenticator SNOWFLAKE_JWT --private-key-file ~/.snowflake/rsa_key.p8 \
  --role FOODRUN_TRANSFORMER --warehouse WH_TRANSFORM --database FOODRUN_PROD

snow connection test -c foodrun_dev
snow sql -c foodrun_dev -q "SELECT CURRENT_VERSION(), CURRENT_ROLE(), CURRENT_WAREHOUSE();"
```

Connections are stored in `~/.snowflake/config.toml` (or `connections.toml`). Keep the private key outside the repo and `chmod 600` both files.

Account identifiers: prefer `<orgname>-<accountname>`. The older account locator form (`xy12345.ap-south-1.aws`) still works but breaks when you move or replicate accounts.

### B.4 Terraform skeleton

```hcl
terraform {
  required_providers {
    snowflake = {
      source  = "snowflakedb/snowflake"
      version = "~> 2.0"   # ⚠️ VERIFY the current major version
    }
  }
}

provider "snowflake" {
  organization_name = "<orgname>"
  account_name      = "<accountname>"
  user              = "<terraform_svc_user>"
  authenticator     = "SNOWFLAKE_JWT"
  private_key       = file("~/.snowflake/terraform_key.p8")
  role              = "SYSADMIN"
}

resource "snowflake_warehouse" "wh_transform" {
  name                         = "WH_TRANSFORM"
  warehouse_size               = "MEDIUM"
  auto_suspend                 = 60
  auto_resume                  = true
  initially_suspended          = true
  statement_timeout_in_seconds = 7200
  resource_monitor             = "RM_FOODRUN_MONTHLY"
  comment                      = "dbt models"
}

resource "snowflake_database" "foodrun_prod" {
  name                        = "FOODRUN_PROD"
  data_retention_time_in_days = 7
}
```

> ⚠️ Danger: the Terraform provider has had breaking changes between major versions (resource names and attribute names changed). Pin the version, read the migration guide before upgrading, and run `terraform plan` in a dev account first.

### B.5 Environment layout (recommended)

| Environment | How | Why |
|---|---|---|
| Dev | Separate account, or a separate database `FOODRUN_DEV` with zero-copy clones of prod | Clones cost nothing until data changes; separate account isolates ACCOUNTADMIN mistakes |
| CI | `CREATE DATABASE foodrun_ci_<run_id> CLONE foodrun_prod;` then drop at the end | Tests on real-shaped data without copying it |
| Prod | Own account (best) or own databases + warehouses + roles | Least privilege, clean billing |
| DR | Second account in another region + replication/failover groups (Business Critical for failover) | G.4 |

Naming conventions that pay off: `WH_<WORKLOAD>` for warehouses, `<DB>_<ACCESS>` for access roles (`FOODRUN_PROD_READ`), functional roles by job (`FOODRUN_ANALYST`), and `QUERY_TAG` = `<team>:<pipeline>:<step>`.

### B.6 Validate the setup

```sql
SELECT CURRENT_VERSION(), CURRENT_ACCOUNT(), CURRENT_REGION(), CURRENT_ROLE();

SHOW WAREHOUSES;                                   -- size, type, auto_suspend, resource_constraint (Gen1/Gen2)
SHOW PARAMETERS LIKE '%TIMEOUT%' IN ACCOUNT;       -- statement and lock timeouts
SHOW PARAMETERS LIKE 'DATA_RETENTION%' IN DATABASE foodrun_prod;
SHOW RESOURCE MONITORS;

-- Every warehouse has a monitor and a sane auto-suspend?
SELECT "name", "size", "auto_suspend", "resource_monitor", "max_cluster_count"
FROM TABLE(RESULT_SCAN(LAST_QUERY_ID(-4)))   -- the SHOW WAREHOUSES above
WHERE "auto_suspend" IS NULL OR "auto_suspend" = 0 OR "auto_suspend" > 600
   OR "resource_monitor" = 'null';
```

`RESULT_SCAN(LAST_QUERY_ID(-n))` reads the output of an earlier `SHOW` command so you can filter it with SQL. Count back carefully, or run `SHOW WAREHOUSES` again right before. In newer releases, the `->>` pipe operator does the same in one statement: `SHOW WAREHOUSES ->> SELECT ... FROM $1 WHERE ...`.

**Official docs:** [Snowflake CLI](https://docs.snowflake.com/en/developer-guide/snowflake-cli/index) · [Account identifiers](https://docs.snowflake.com/en/user-guide/admin-account-identifier) · [CREATE WAREHOUSE](https://docs.snowflake.com/en/sql-reference/sql/create-warehouse) · [Terraform provider](https://registry.terraform.io/providers/snowflakedb/snowflake/latest/docs) · [Access control best practices](https://docs.snowflake.com/en/user-guide/security-access-control-considerations)

---

## C. Configuration Reference

Snowflake has no `postgresql.conf`. Its "config" is (1) warehouse properties, (2) parameters set at account / user / session / object level, and (3) object properties such as retention and clustering. This section lists them by the standard handbook groups. Units matter: most timeouts are **seconds**, task timeouts are **milliseconds**, retention is **days**.

How the classic groups map onto Snowflake:

| Classic group | Snowflake equivalent | Subsection |
|---|---|---|
| CPU / parallelism | Warehouse type, size, generation; adaptive performance level | C.1 |
| Memory | Warehouse size; Snowpark-optimized `RESOURCE_CONSTRAINT` | C.2 |
| Threads / workers | `MAX_CONCURRENCY_LEVEL`, multi-cluster, client prefetch threads | C.3 |
| Connections | Session keep-alive, client result settings, multi-statement | C.4 |
| Disk / storage | Time travel retention, extension, transient tables, Iceberg serialization | C.5 |
| Cache | `USE_CACHED_RESULT` (local cache has no knob) | C.6 |
| Query execution | QAS, `SEARCH_PATH`, `QUERY_TAG`, formats, `TIMEZONE` | C.7 |
| Transactions | `AUTOCOMMIT`, `LOCK_TIMEOUT`, `TRANSACTION_ABORT_ON_ERROR` | C.8 |
| Replication | Replication / failover group schedule, initial size limit | C.9 |
| Timeouts | Statement, queued, task timeouts | C.10 |
| Background jobs | Tasks, serverless task sizing, pipes, auto-clustering | C.11 |
| Logging | `LOG_LEVEL`, `TRACE_LEVEL`, `METRIC_LEVEL`, `EVENT_TABLE` | C.12 |
| Security | Network policy, rekeying, stage and unload controls, OAuth blocklists | C.13 |
| Network | Network rules, private connectivity settings | C.14 |
| Resource limits | Resource monitors, budgets, account quotas | C.15 |

### C.1 Compute: warehouse type, size and generation (CPU / parallelism)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `WAREHOUSE_TYPE` | Kind of compute | `STANDARD` / `'SNOWPARK-OPTIMIZED'` / `ADAPTIVE` | `STANDARD` | STANDARD for SQL; SNOWPARK-OPTIMIZED only for memory-heavy Python/ML | dynamic (STANDARD ↔ SNOWPARK-OPTIMIZED needs the warehouse suspended, ⚠️ VERIFY) | Memory per node, rate per hour | UDFs or ML training run out of memory | Snowpark-optimized costs more per hour |
| `WAREHOUSE_SIZE` | Compute per cluster (each step doubles nodes and credits/hour) | `XSMALL` … `X6LARGE` | `XSMALL` (SQL `CREATE WAREHOUSE`); `MEDIUM` for Snowpark-optimized. Snowsight may pre-fill a larger size (⚠️ VERIFY) | XSMALL for loads and ad hoc; SMALL/MEDIUM for transforms; increase one step at a time | dynamic: running queries keep old size, new and queued queries use the new size | Speed of large queries, spilling, cost | Query Profile shows remote spilling or long scan time with low queueing | Double the size ≠ half the time for small queries; you just pay double |
| `GENERATION` | Gen1 or Gen2 hardware/software for standard warehouses | `'1'` / `'2'` | `'2'` for new standard warehouses where Gen2 is available (⚠️ VERIFY per region) | `'2'` for DML-heavy and scan-heavy pipelines | dynamic, but suspend first: changing while running bills both until old queries finish | DML and scan speed; credits per hour differ (see Service Consumption Table) | Benchmark shows Gen2 finishes enough faster to beat the rate difference | Not on X5LARGE/X6LARGE; not in a few regions (AWS Zurich and Cape Town, GCP Dammam, Azure US Gov); a DR region without Gen2 cannot resume the warehouse after failover |
| `RESOURCE_CONSTRAINT` | For Snowpark-optimized: memory per node and CPU arch (see C.2). For standard: `STANDARD_GEN_1` / `STANDARD_GEN_2` as an alternative to `GENERATION` | enum | `MEMORY_16X` (Snowpark-optimized) | Use `GENERATION` for standard warehouses | dynamic (suspend first) | Memory, cost | See C.2 | — |
| `MAX_QUERY_PERFORMANCE_LEVEL` (adaptive only) | Biggest "size" a single query may use | `XSMALL` … `X4LARGE` (⚠️ VERIFY upper bound) | `XLARGE` | Start at `LARGE`; raise if big queries are slow | dynamic | Per-query speed, cost ceiling | Big transforms run slower than on the old fixed warehouse | Higher = bigger possible bill per query |
| `QUERY_THROUGHPUT_MULTIPLIER` (adaptive only) | How much concurrency capacity Snowflake may add | integer | `2` | 2 for teams; 4+ for BI with many users | dynamic | Queueing, cost | Queries queue at peak | Higher = more parallel spend |

```sql
-- Standard Gen2 for FoodRun dbt runs
ALTER WAREHOUSE wh_transform SUSPEND;
ALTER WAREHOUSE wh_transform SET GENERATION = '2';
ALTER WAREHOUSE wh_transform RESUME IF SUSPENDED;  -- or let AUTO_RESUME do it

-- Adaptive warehouse for the analyst pool (Enterprise, select regions)
CREATE ADAPTIVE WAREHOUSE wh_analysts
  WITH MAX_QUERY_PERFORMANCE_LEVEL = LARGE
       QUERY_THROUGHPUT_MULTIPLIER = 4
  COMMENT = 'Self-sizing analyst warehouse';

-- Convert an existing standard warehouse in place (online)
ALTER WAREHOUSE wh_adhoc SET WAREHOUSE_TYPE = 'ADAPTIVE';
```

Adaptive warehouses replace `WAREHOUSE_SIZE`, `MIN/MAX_CLUSTER_COUNT`, `SCALING_POLICY`, QAS settings and suspend/resume: Snowflake sizes each query and bills per query. You cannot set size or cluster counts on them, and you cannot convert X5LARGE/X6LARGE, Snowpark-optimized or interactive warehouses to adaptive.

### C.2 Memory (Snowpark-optimized warehouses)

Memory on a standard warehouse is fixed by size; there is no memory knob. For memory-hungry Python (pandas in a stored procedure, ML training, large UDF state), use a Snowpark-optimized warehouse and pick the memory per node:

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `RESOURCE_CONSTRAINT = MEMORY_1X` | 16 GB per node, sizes XSMALL–X4LARGE | enum | — | Small Python jobs that only need a bit more than standard | dynamic (suspend first) | Memory, cost | Standard warehouse OOM on light UDFs | Less memory than 16X |
| `MEMORY_16X` | 256 GB per node, sizes MEDIUM–X6LARGE | enum | ✓ default for Snowpark-optimized | Most ML training in a procedure | dynamic (suspend first) | Memory | Single-node training needs RAM | Starts at MEDIUM, so a higher floor |
| `MEMORY_64X` | 1 TB per node, sizes LARGE–X4LARGE | enum | — | Only after 16X fails | dynamic (suspend first) | Memory | Very large in-memory models | *(Preview)*, AWS only (⚠️ VERIFY current status) |
| `*_X86` variants (`MEMORY_1X_x86`, `MEMORY_16X_x86`, `MEMORY_64X_x86`) | Force x86 CPU architecture | enum | — | Only for packages that need x86 | dynamic (suspend first) | Library compatibility | A Python wheel is x86-only | Smaller size range |

```sql
CREATE WAREHOUSE wh_ds_train
  WAREHOUSE_TYPE = 'SNOWPARK-OPTIMIZED' WAREHOUSE_SIZE = MEDIUM
  RESOURCE_CONSTRAINT = 'MEMORY_16X'
  AUTO_SUSPEND = 60 AUTO_RESUME = TRUE INITIALLY_SUSPENDED = TRUE
  COMMENT = 'Courier ETA model training';
```

### C.3 Concurrency (threads / workers)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `MAX_CONCURRENCY_LEVEL` | How many SQL statements a single cluster runs at once before new ones queue. A target, not a hard rule: complex queries may lower it | statements | `8` | 8; lower (4) for heavy transforms so each gets more resources; raise (12–16) only for many tiny queries | dynamic (warehouse) | Per-query resources, queueing | Heavy queries spill when run together (lower it) or tiny queries queue (raise it, or go multi-cluster) | Raising it gives each query less memory and CPU |
| `MAX_CLUSTER_COUNT` | Upper limit of clusters for multi-cluster | clusters | `1` | 2–4 for BI; 1 for ETL | dynamic | Concurrency, cost ceiling | Queues build at peak (`QUEUED_LOAD` in WAREHOUSE_LOAD_HISTORY) | Needs Enterprise. Each extra cluster bills like a full warehouse. Upper limit depends on size (⚠️ VERIFY: 10 by default, higher on request) |
| `MIN_CLUSTER_COUNT` | Clusters always running while the warehouse runs | clusters | `1` | 1 (auto-scale mode) | dynamic | Cost floor | Peak is predictable and must have zero queueing (set MIN = MAX = Maximized mode) | Maximized mode bills every cluster all the time it runs |
| `SCALING_POLICY` | How eagerly clusters are added and removed | `STANDARD` / `ECONOMY` | `STANDARD` | STANDARD for interactive BI; ECONOMY for batch that can wait | dynamic | Queueing vs cost | Extra clusters start and stop for short peaks (ECONOMY) | ECONOMY only adds a cluster if it would be busy for about 6 minutes (⚠️ VERIFY), so short queues stay |
| `CLIENT_PREFETCH_THREADS` | Threads the driver uses to download result chunks in parallel | threads | `4` | 4; raise for large result downloads on big client machines | session-level | Client download speed, client memory | Fetching millions of rows is slow | More client memory |
| `CLIENT_MEMORY_LIMIT` | Max client memory for result chunks | MB | `1536` | Default | session-level | Client OOM | Driver runs out of memory fetching big results | — |

```sql
-- BI warehouse: scale out for many users, not up
ALTER WAREHOUSE wh_bi SET
  MIN_CLUSTER_COUNT = 1 MAX_CLUSTER_COUNT = 4 SCALING_POLICY = 'STANDARD'
  MAX_CONCURRENCY_LEVEL = 8;

-- Transform warehouse: fewer, heavier statements
ALTER WAREHOUSE wh_transform SET MAX_CONCURRENCY_LEVEL = 4;
```

### C.4 Connections and client sessions

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `CLIENT_SESSION_KEEP_ALIVE` | Keep an idle session from expiring by sending heartbeats | boolean | `FALSE` | FALSE; TRUE only for long-lived app connections that must not re-login | session-level (also user, account) | Re-auth frequency, open sessions | App errors with "session expired" after idle periods (session tokens last about 4 h idle, ⚠️ VERIFY) | Sessions that never die; keep-alive does **not** keep a warehouse running |
| `CLIENT_SESSION_KEEP_ALIVE_HEARTBEAT_FREQUENCY` | Seconds between heartbeats | seconds (900–3600) | `3600` | Default | session-level | — | Network drops idle connections sooner | More cloud services calls |
| `CLIENT_RESULT_CHUNK_SIZE` | Max size of each result chunk the driver downloads | MB | `160` | Default; lower (48–96) for memory-tight clients | session-level | Client memory | Client OOM on big results | Smaller = more round trips |
| `MULTI_STATEMENT_COUNT` | Statements allowed in one API call (0 = any number) | count | `1` | 1 for apps (protects against injection); 0 in trusted scripts | session-level | Safety | Running script files through a driver | 0 makes injection worse |
| `JDBC_QUERY_RESULT_FORMAT` / `PYTHON_CONNECTOR_QUERY_RESULT_FORMAT` | Result wire format | `ARROW` / `JSON` | `ARROW` | ARROW | session-level | Fetch speed | Old driver with JSON-only bugs | JSON is slower |
| `ABORT_DETACHED_QUERY` | Cancel a query when its client connection is lost | boolean | `FALSE` | TRUE for interactive/BI users; FALSE for pipelines that submit async queries | session-level (also user, account) | Wasted compute from abandoned queries | Users close tabs and queries keep running | Async patterns that disconnect on purpose get cancelled (after about 5 min, ⚠️ VERIFY) |

```sql
-- Analysts: abandoned queries should die
ALTER USER <analyst_user> SET ABORT_DETACHED_QUERY = TRUE;

-- A long-lived API service that idles between bursts
ALTER USER svc_foodrun_api SET CLIENT_SESSION_KEEP_ALIVE = TRUE;
```

### C.5 Storage, retention and durability (disk / storage)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `DATA_RETENTION_TIME_IN_DAYS` | Time travel window (query, clone, UNDROP old versions) | days | `1` (0–1 on Standard, 0–90 on Enterprise+ for permanent objects; 0–1 for transient/temporary) | Marts: 7; raw: 1–7; staging/scratch: 0 (transient) | dynamic (account, database, schema, table; lowest level wins) | Storage of changed and deleted data, recovery options | Need longer undo (raise) or table is rebuilt daily (lower) | Longer = more storage on churny tables; lowering it purges old versions (moved to fail-safe for permanent tables) |
| `MIN_DATA_RETENTION_TIME_IN_DAYS` | Account-wide floor; effective retention = max(this, object value) | days | `0` | 1 in prod so nobody can set 0 on a permanent table by accident | dynamic (account only; ACCOUNTADMIN) | Safety floor, storage | Compliance demands a minimum undo window | Applies to every object, including churny ones |
| `MAX_DATA_EXTENSION_TIME_IN_DAYS` | How far Snowflake may extend retention to keep an unconsumed **stream** from going stale | days (0–90) | `14` | Default; 0 for tables whose streams may go stale safely | dynamic (database, schema, table) | Storage, stream staleness | Streams on churny tables keep old data too long | 0 = streams go stale after normal retention |
| Table kind: `PERMANENT` / `TRANSIENT` / `TEMPORARY` | Whether fail-safe applies and how long data lives | — | `PERMANENT` | TRANSIENT for staging and rebuildable tables; TEMPORARY for session scratch | fixed at creation (recreate to change) | Fail-safe storage (7 days of extra bytes for permanent tables) | Table is fully rebuilt by a pipeline | Transient = no fail-safe recovery by Support |
| Fail-safe | Disaster recovery by Snowflake Support after time travel ends | days | `7` (permanent tables) | — | not configurable (managed) | Storage | Avoid it with transient/temporary tables | Not self-service; best-effort recovery |
| `STORAGE_SERIALIZATION_POLICY` (Iceberg tables) | Parquet encoding choices | `COMPATIBLE` / `OPTIMIZED` | `OPTIMIZED` (⚠️ VERIFY) | COMPATIBLE if other engines (Spark, Trino) read the files | fixed at creation (⚠️ VERIFY) | Interop vs Snowflake speed | Other engines fail to read the files | OPTIMIZED may use encodings other engines do not support |
| `ENABLE_DATA_COMPACTION` (Iceberg) | Let Snowflake compact small files in Snowflake-managed Iceberg tables | boolean | `TRUE` (⚠️ VERIFY) | TRUE | dynamic | File count, read speed | Another tool compacts the files | Compaction uses credits |

```sql
-- Account floor + per-layer retention for FoodRun
ALTER ACCOUNT SET MIN_DATA_RETENTION_TIME_IN_DAYS = 1;
ALTER DATABASE foodrun_prod SET DATA_RETENTION_TIME_IN_DAYS = 7;
ALTER SCHEMA  foodrun_prod.raw SET DATA_RETENTION_TIME_IN_DAYS = 3;

-- Staging table rebuilt every run: no fail-safe, no time travel
CREATE OR REPLACE TRANSIENT TABLE foodrun_prod.staging.stg_order_items
  DATA_RETENTION_TIME_IN_DAYS = 0
AS SELECT * FROM foodrun_prod.raw.order_items_json;   -- placeholder transform
```

> ⚠️ Danger: setting `DATA_RETENTION_TIME_IN_DAYS = 0` on a permanent table removes time travel at once. Combined with a bad `DELETE`, the only way back is a Support case against fail-safe, which is best-effort and slow. Never set 0 on a mart that is not rebuilt from source.

### C.6 Cache

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `USE_CACHED_RESULT` | Reuse results of identical queries for 24 h | boolean | `TRUE` | TRUE everywhere | session-level (also user, account) | Credits, latency | Benchmarking only (set FALSE in the benchmark session) | Never turn it off for real workloads |
| Local disk cache | Micro-partition data cached on warehouse SSD | — | On; lost on suspend | Keep BI warehouses up a few minutes (`AUTO_SUSPEND` 300–600) so the cache stays warm | not configurable (managed); influenced by `AUTO_SUSPEND` | Scan speed | Dashboards are slow after every resume | Longer suspend delay = more idle credits |

### C.7 Query execution

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `ENABLE_QUERY_ACCELERATION` | Offload parts of big scans to serverless compute | boolean | `TRUE` for new standard Gen2 warehouses; `FALSE` for Snowpark-optimized; converting Gen1→Gen2 does **not** turn it on | TRUE on ad hoc and BI warehouses with outlier scans | dynamic (warehouse) | Outlier query speed, serverless credits | `SYSTEM$ESTIMATE_QUERY_ACCELERATION` shows eligible queries | Needs Enterprise; extra credits per accelerated query |
| `QUERY_ACCELERATION_MAX_SCALE_FACTOR` | Cap on how much extra compute QAS may lease (as a multiple of warehouse size) | multiplier (0–100; 0 = no limit) | `8` | 2–4 to start | dynamic (warehouse) | Cost ceiling | QAS bills are higher than expected (lower it) | Low cap = less speedup |
| `QUERY_TAG` | Free-text label stored with each query | string (≤ 2000 chars) | none | `team:pipeline:step` or JSON | session-level (also user, account) | Cost attribution | Always set for services and pipelines | None |
| `SEARCH_PATH` | Schemas searched for unqualified function names | list | `$current, $public` | Default; fully qualify names in prod code | session-level | Name resolution | Shared UDF schema | Hidden behaviour if changed |
| `TIMEZONE` | Session time zone | IANA name | `America/Los_Angeles` | `Etc/UTC` for pipelines; users' own zone for BI | session-level (also user, account) | `CURRENT_TIMESTAMP()`, `TIMESTAMP_LTZ` display | Always set explicitly at account level | Changing it mid-project changes results of LTZ code |
| `TIMESTAMP_TYPE_MAPPING` | What `TIMESTAMP` means | `TIMESTAMP_NTZ` / `_LTZ` / `_TZ` | `TIMESTAMP_NTZ` | Default; use explicit types in DDL | session-level | Type of new columns | — | See command file gotchas |
| `QUOTED_IDENTIFIERS_IGNORE_CASE` | Treat `"orderId"` as `ORDERID` | boolean | `FALSE` | FALSE (changing it later breaks existing mixed-case objects) | session-level (also account, object) | Identifier resolution | Tools that quote everything | Can make existing objects unreachable |
| `ERROR_ON_NONDETERMINISTIC_MERGE` | Fail a MERGE when one target row matches several source rows | boolean | `TRUE` | TRUE | session-level | Data correctness | Never (fix the duplicates instead) | — |
| `ROWS_PER_RESULTSET` | Hard cap on rows returned to a client | rows | `0` (no cap) | 0; set a cap (100,000) for analyst users | session-level (also user) | Client memory, accidental huge downloads | Analysts run `SELECT *` into Excel | Silent truncation risk |

```sql
-- Pipeline sessions: UTC + query tag
ALTER USER svc_foodrun_dbt SET TIMEZONE = 'Etc/UTC' QUERY_TAG = 'data-eng:dbt:prod';

-- Ad hoc warehouse with capped QAS
ALTER WAREHOUSE wh_adhoc SET ENABLE_QUERY_ACCELERATION = TRUE QUERY_ACCELERATION_MAX_SCALE_FACTOR = 4;
```

### C.8 Transactions

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `AUTOCOMMIT` | Commit each statement on its own | boolean | `TRUE` | TRUE; use explicit `BEGIN … COMMIT` for multi-step changes | session-level | Atomicity | Driver frameworks expecting autocommit off | Off = forgotten open transactions hold locks |
| `LOCK_TIMEOUT` | How long a statement waits for a lock | seconds | `43200` (12 h) | 300–900 for pipelines so blocked jobs fail visibly | session-level (also user, account) | Wait time | Two jobs update the same table | Too low = spurious failures |
| `TRANSACTION_ABORT_ON_ERROR` | Abort the whole transaction when a statement in it fails | boolean | `FALSE` | TRUE for pipelines (all-or-nothing) | session-level | Partial changes | Multi-statement loads | Callers must handle the abort |
| `TRANSACTION_DEFAULT_ISOLATION_LEVEL` | Isolation level | — | `READ COMMITTED` (only value) | — | not configurable (managed) | — | — | No serializable isolation for standard tables |

```sql
ALTER USER svc_foodrun_dbt SET LOCK_TIMEOUT = 900 TRANSACTION_ABORT_ON_ERROR = TRUE;
```

### C.9 Replication

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `REPLICATION_SCHEDULE` (on replication / failover group) | How often the secondary refreshes | `'<n> MINUTE'` or `'USING CRON …'` | none (manual refresh) | `'10 MINUTE'` for prod DR; hourly for analytics copies | dynamic | RPO, replication credits, transfer cost | RPO target | Shorter = more credits and transfer |
| `OBJECT_TYPES` / `ALLOWED_DATABASES` (group) | What is replicated (databases, users, roles, warehouses, integrations, network policies, …) | list | — | Include account objects (users, roles, warehouses) in the failover group, not just databases | dynamic | Completeness of DR | Adding new databases | More objects = bigger refresh |
| `INITIAL_REPLICATION_SIZE_LIMIT_IN_TB` | Safety limit on the first refresh size | TB | `10.0` (⚠️ VERIFY) | Raise deliberately before a large first copy | dynamic (account) | Accidental big transfer bill | First replication of a large database | — |

```sql
-- Business Critical: failover group from the primary account
CREATE FAILOVER GROUP fg_foodrun
  OBJECT_TYPES = USERS, ROLES, WAREHOUSES, RESOURCE MONITORS, DATABASES, NETWORK POLICIES, INTEGRATIONS
  ALLOWED_DATABASES = foodrun_prod
  ALLOWED_INTEGRATION_TYPES = SECURITY INTEGRATIONS, API INTEGRATIONS
  ALLOWED_ACCOUNTS = <orgname>.<dr_account>
  REPLICATION_SCHEDULE = '10 MINUTE';
```

### C.10 Timeouts

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `STATEMENT_TIMEOUT_IN_SECONDS` | Cancel a statement that runs longer than this | seconds (0–604800; 0 = the 7-day maximum) | `172800` (2 days) | BI warehouse 600; ad hoc 1800; transform 7200; account 14400 | dynamic (account, user, session, **warehouse**; the lowest non-zero value of session and warehouse wins) | Runaway cost | Always set on day one | Too low kills legitimate big jobs |
| `STATEMENT_QUEUED_TIMEOUT_IN_SECONDS` | Cancel a statement that waits in a warehouse queue longer than this | seconds | `0` (never) | 60–300 on BI so users get an error instead of a hang | dynamic (account, user, session, warehouse) | User experience | Dashboards hang at peak | Errors at peak; fix capacity too |
| `USER_TASK_TIMEOUT_MS` | Max run time for one task run | **milliseconds** | `3600000` (1 h) | Set per task to 2× its normal run time | dynamic (task, schema, database, account) | Stuck tasks | Long-running tasks | Too low cancels real work |
| `LOCK_TIMEOUT` | See C.8 | seconds | `43200` | 300–900 | session-level | — | — | — |

```sql
ALTER ACCOUNT   SET STATEMENT_TIMEOUT_IN_SECONDS = 14400;
ALTER WAREHOUSE wh_bi    SET STATEMENT_TIMEOUT_IN_SECONDS = 600  STATEMENT_QUEUED_TIMEOUT_IN_SECONDS = 120;
ALTER WAREHOUSE wh_adhoc SET STATEMENT_TIMEOUT_IN_SECONDS = 1800;
```

> ⚠️ Danger: the default statement timeout is **two days**. A cross join on a 4XLARGE warehouse left running over a weekend uses every credit that warehouse can burn in 48 hours. Set warehouse timeouts before you hand out access.

### C.11 Background jobs (tasks, pipes, serverless)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `SUSPEND_TASK_AFTER_NUM_FAILURES` | Auto-suspend a task after this many failures in a row | count (0 = never) | `10` | 3 | dynamic (task, schema, database, account) | Repeated failing runs burning credits | Always | Must monitor and resume suspended tasks |
| `TASK_AUTO_RETRY_ATTEMPTS` | Retry a failed task graph | count | `0` | 1–2 for flaky upstreams | dynamic (task, account) | Resilience | Transient failures | Hides real failures if high |
| `USER_TASK_MINIMUM_TRIGGER_INTERVAL_IN_SECONDS` | Minimum gap between triggered task runs | seconds (10–604800) | `30` | 60–300 for triggered tasks on busy streams | dynamic | Wake-ups, cost | Triggered tasks fire constantly | Adds latency |
| `USER_TASK_MANAGED_INITIAL_WAREHOUSE_SIZE` | First size for serverless tasks before Snowflake learns | size | `MEDIUM` (⚠️ VERIFY) | XSMALL for small tasks | dynamic (task) | First-run cost | Many small serverless tasks | Too small = slow first runs |
| `SERVERLESS_TASK_MIN_STATEMENT_SIZE` / `SERVERLESS_TASK_MAX_STATEMENT_SIZE` | Bounds for serverless task sizing | size | `XSMALL` / `X2LARGE` (⚠️ VERIFY) | Cap MAX at MEDIUM unless proven | dynamic (task) | Cost ceiling | Serverless task bills spike | Too low = missed schedules |
| `PIPE_EXECUTION_PAUSED` | Pause a Snowpipe | boolean | `FALSE` | — | dynamic (pipe, schema, account) | Ingestion | Maintenance windows | Files pile up; resume within the 14-day event window (⚠️ VERIFY) |
| Dynamic table `TARGET_LAG` | Max staleness allowed | time (`'5 minutes'` … ) or `DOWNSTREAM` | none (required) | As long as the business allows (often 15–60 minutes) | dynamic | Refresh frequency, warehouse wake-ups | Users need fresher data | Short lag = warehouse rarely suspends |
| Automatic clustering | Background re-sorting of tables with a clustering key | — | On for tables with `CLUSTER BY` | Suspend on tables in heavy backfill | dynamic (`ALTER TABLE … SUSPEND / RESUME RECLUSTER`) | Serverless credits | During big reloads | Suspended = pruning decays |

```sql
ALTER ACCOUNT SET SUSPEND_TASK_AFTER_NUM_FAILURES = 3;

CREATE OR REPLACE TASK foodrun_prod.marts.t_refresh_courier_kpis
  USER_TASK_MANAGED_INITIAL_WAREHOUSE_SIZE = 'XSMALL'      -- serverless
  SCHEDULE = 'USING CRON 0 * * * * UTC'
  USER_TASK_TIMEOUT_MS = 600000
AS
  CALL foodrun_prod.marts.refresh_courier_kpis();
```

### C.12 Logging and telemetry

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `LOG_LEVEL` | Minimum log level that UDFs/procedures write to the event table | `TRACE` … `FATAL` / `OFF` | `OFF` | `WARN` in prod; `INFO`/`DEBUG` in dev | dynamic (account, database, schema, function/procedure, session) | Event table size, cost | Debugging Python/Java code | Ingestion into the event table uses serverless credits |
| `TRACE_LEVEL` | Whether spans/events are recorded | `ALWAYS` / `ON_EVENT` / `OFF` | `OFF` | `ON_EVENT` | dynamic (same levels) | Volume | Tracing a slow procedure | ALWAYS is noisy |
| `METRIC_LEVEL` | CPU/memory metrics from handler code | `ALL` / `NONE` | `NONE` | NONE; ALL while tuning | dynamic | Volume | Profiling UDFs | Extra rows |
| `EVENT_TABLE` | Which event table receives logs and traces | table name | `SNOWFLAKE.TELEMETRY.EVENTS` (⚠️ VERIFY: default event table for new accounts) | A dedicated table in an ops database | dynamic (account; also database-level ⚠️ VERIFY) | Where to look | Central ops database | — |

```sql
ALTER ACCOUNT SET LOG_LEVEL = 'WARN' TRACE_LEVEL = 'ON_EVENT';
ALTER PROCEDURE foodrun_prod.marts.refresh_courier_kpis() SET LOG_LEVEL = 'INFO';  -- just this one
```

### C.13 Security

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `NETWORK_POLICY` | Attach a network policy (allowed/blocked IPs or network rules) | policy name | none (any IP) | Account policy for all users + stricter user policies for service users | dynamic (account, user, security integration) | Who can connect from where | Day one | A wrong policy locks everyone out (keep a break-glass path) |
| `PERIODIC_DATA_REKEYING` | Re-encrypt data older than a year with new keys | boolean | `FALSE` | TRUE when compliance needs it | dynamic (account) | Compliance | Regulated data | Needs Enterprise; extra storage while old files are kept ⚠️ VERIFY |
| `REQUIRE_STORAGE_INTEGRATION_FOR_STAGE_CREATION` | Block external stages that embed credentials | boolean | `FALSE` | TRUE | dynamic (account) | Credential leakage | Day one | All stages need an integration |
| `REQUIRE_STORAGE_INTEGRATION_FOR_STAGE_OPERATION` | Same for using stages | boolean | `FALSE` | TRUE | dynamic (account) | Same | Day one | Same |
| `PREVENT_UNLOAD_TO_INLINE_URL` | Block `COPY INTO 's3://…'` with a URL in the statement | boolean | `FALSE` | TRUE | dynamic (account, user) | Data exfiltration | Day one | Ad hoc unloads need a named stage |
| `PREVENT_UNLOAD_TO_INTERNAL_STAGES` | Block unloads to internal stages (then `GET`) | boolean | `FALSE` | TRUE for analyst users with sensitive data | dynamic (account, user) | Exfiltration | PII environments | Blocks legitimate exports |
| `ENFORCE_NETWORK_RULES_FOR_INTERNAL_STAGES` | Apply network policies to internal stage access too | boolean | `FALSE` | TRUE | dynamic (account) | Exfiltration from stages | Strict perimeter | Check driver behaviour |
| `OAUTH_ADD_PRIVILEGED_ROLES_TO_BLOCKED_LIST` / `EXTERNAL_OAUTH_ADD_PRIVILEGED_ROLES_TO_BLOCKED_LIST` | Block ACCOUNTADMIN/SECURITYADMIN/ORGADMIN via OAuth | boolean | `TRUE` | TRUE | dynamic (account) | Admin token theft | Never turn off | — |
| `ENABLE_IDENTIFIER_FIRST_LOGIN` | Ask for the user name first, then show the right login method | boolean | `FALSE` | TRUE when mixing SSO and other methods | dynamic (account) | Login UX | Multiple IdPs | — |
| `CLIENT_ENCRYPTION_KEY_SIZE` | Key size for client-side encryption of internal stage files | bits (128 / 256) | `128` | 256 if policy demands | dynamic (account) | Compliance | Policy requires AES-256 | Slight CPU on client |
| `ALLOW_CLIENT_MFA_CACHING` / `ALLOW_ID_TOKEN` | Cache MFA / SSO tokens in drivers to reduce prompts | boolean | `FALSE` / `FALSE` | TRUE for humans using desktop tools | dynamic (account) | Login friction | Many MFA prompts from BI tools | Cached tokens on laptops |

```sql
ALTER ACCOUNT SET
  REQUIRE_STORAGE_INTEGRATION_FOR_STAGE_CREATION = TRUE
  REQUIRE_STORAGE_INTEGRATION_FOR_STAGE_OPERATION = TRUE
  PREVENT_UNLOAD_TO_INLINE_URL = TRUE
  ENABLE_IDENTIFIER_FIRST_LOGIN = TRUE;
```

### C.14 Network

| Setting | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Network rules (`CREATE NETWORK RULE … MODE = INGRESS / EGRESS / INTERNAL_STAGE`) | Named lists of IPv4 ranges, private endpoint IDs or host names | rule | none | One rule per source (office VPN, BI SaaS, CI runners) | dynamic | Access | New source | More objects to manage |
| Network policy `ALLOWED_NETWORK_RULE_LIST` / `BLOCKED_NETWORK_RULE_LIST` | Combine rules into a policy | policy | none | Prefer rules over the older `ALLOWED_IP_LIST` | dynamic | Access | — | — |
| Private connectivity (AWS PrivateLink, Azure Private Link, GCP Private Service Connect) | Reach Snowflake without the public internet | — | Off | Business Critical prod accounts that hold PII | managed-service only (enable via `SYSTEM$AUTHORIZE_PRIVATELINK` and support steps) | Network path | Compliance | Needs Business Critical; DNS work |
| External access integrations (egress) | Let UDFs/procedures call external APIs | integration | none | Only specific host names via EGRESS rules | dynamic | Exfiltration risk | Calling a geocoding API | Each integration is a door out |

```sql
CREATE NETWORK RULE foodrun_prod.security.nr_office_vpn
  MODE = INGRESS TYPE = IPV4 VALUE_LIST = ('203.0.113.0/24');
CREATE NETWORK POLICY np_foodrun_humans ALLOWED_NETWORK_RULE_LIST = ('foodrun_prod.security.nr_office_vpn');
ALTER ACCOUNT SET NETWORK_POLICY = np_foodrun_humans;   -- test with one user first!
```

### C.15 Resource limits (cost guard rails)

| Setting | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Resource monitor `CREDIT_QUOTA` | Credits allowed per period | credits | none | Last 3 months' average × 1.2 per warehouse group | dynamic | Spend | Monthly | Not exact: warehouses can overshoot while suspend takes effect |
| `FREQUENCY` | Reset period | `DAILY` / `WEEKLY` / `MONTHLY` / `YEARLY` / `NEVER` | `MONTHLY` | MONTHLY for budgets; DAILY on ad hoc warehouses | dynamic | Granularity | Daily burn matters more than monthly | — |
| `TRIGGERS … DO NOTIFY / SUSPEND / SUSPEND_IMMEDIATE` | Actions at % of quota | percent | none | NOTIFY 75, SUSPEND 90, SUSPEND_IMMEDIATE 100 | dynamic | Spend, availability | — | Up to 5 NOTIFY, 1 SUSPEND, 1 SUSPEND_IMMEDIATE per monitor; resets at 00:00 UTC |
| Budgets (account + custom) | Track warehouses **and** serverless and AI features; alert only | credits per month | Account budget off until activated | Activate account budget; custom budgets per team via tags | dynamic | Visibility | Day one | Never suspends anything; refresh up to about 6.5 h (1 h tier costs more) |
| Account and object limits (e.g. 10,000 … ⚠️ VERIFY) | Hard platform limits | — | — | — | not configurable (managed); some raised via Support | — | — | — |

```sql
USE ROLE ACCOUNTADMIN;
CREATE OR REPLACE RESOURCE MONITOR rm_adhoc_daily
  WITH CREDIT_QUOTA = <daily_credits> FREQUENCY = DAILY START_TIMESTAMP = IMMEDIATELY
  NOTIFY_USERS = (<admin_user>)
  TRIGGERS ON 80 PERCENT DO NOTIFY
           ON 100 PERCENT DO SUSPEND;
ALTER WAREHOUSE wh_adhoc SET RESOURCE_MONITOR = rm_adhoc_daily;
```

**Official docs:** [Parameters](https://docs.snowflake.com/en/sql-reference/parameters) · [CREATE WAREHOUSE](https://docs.snowflake.com/en/sql-reference/sql/create-warehouse) · [Gen2 warehouses](https://docs.snowflake.com/en/user-guide/warehouses-gen2) · [Adaptive warehouses](https://docs.snowflake.com/en/user-guide/warehouses-adaptive) · [Snowpark-optimized warehouses](https://docs.snowflake.com/en/user-guide/warehouses-snowpark-optimized) · [Resource monitors](https://docs.snowflake.com/en/user-guide/resource-monitors) · [Budgets](https://docs.snowflake.com/en/user-guide/budgets)

---

## D. Connection Management & Pooling

### D.1 The short answer

Snowflake has **no server-side connection pooler** and no `max_connections` you tune. Sessions live in the cloud services layer, and they are cheap: an open session uses **no warehouse credits**. A warehouse is only woken by a query that needs compute. So the classic pooling problem ("too many backends eat RAM") becomes two different problems:

1. **Queueing on warehouses**: too many *concurrent queries*, not too many connections.
2. **Login and cloud-services overhead**: apps that open a new session per request pay authentication time and cloud services work every time.

### D.2 Classic concepts mapped to Snowflake

| Classic concept | Equivalent in Snowflake | Who controls it |
|---|---|---|
| `max_connections` | No hard per-account connection limit you set; protective limits exist (⚠️ VERIFY: concurrent sessions per user) | Snowflake (managed) |
| Backend process per connection | Session object in cloud services | Snowflake (managed) |
| Server-side pooler (PgBouncer) | None. Use client-side pools (HikariCP, SQLAlchemy `QueuePool`) | You (client) |
| Worker slots / concurrency | `MAX_CONCURRENCY_LEVEL` per cluster + extra clusters | You (warehouse) |
| Wait queue / `statement_timeout` in queue | Warehouse queue + `STATEMENT_QUEUED_TIMEOUT_IN_SECONDS` | You (warehouse, user, session) |
| Idle connection timeout | Session expiry after about 4 h idle unless `CLIENT_SESSION_KEEP_ALIVE` (⚠️ VERIFY) | Snowflake + you (client parameter) |
| Read replicas | More clusters (multi-cluster) or another warehouse on the same data | You |
| Connection over private network | AWS PrivateLink / Azure Private Link / GCP PSC | You + Snowflake (Business Critical) |

### D.3 The eight pooling questions

| # | Question | Snowflake answer |
|---|---|---|
| 1 | Does it need a pooler? | No server pooler. Use the **client-side** pool of your driver or framework for apps that issue many short queries; pipelines and BI tools manage their own sessions. |
| 2 | What happens when connections run out? | Connections rarely "run out". What runs out is warehouse **concurrency**: queries wait in the queue (`QUEUED_LOAD`), then fail if `STATEMENT_QUEUED_TIMEOUT_IN_SECONDS` is set. |
| 3 | What is the per-connection cost? | No warehouse cost while idle. Each login and metadata call uses cloud services, which is billed only above 10% of daily warehouse usage (see H.1). |
| 4 | How to size the pool? | Pool size ≈ the number of concurrent queries you want, which should be ≤ `MAX_CONCURRENCY_LEVEL × MAX_CLUSTER_COUNT` of the target warehouse. A pool of 100 against an XSMALL single-cluster warehouse just builds a queue. |
| 5 | Session vs transaction pooling? | Sessions carry state (role, warehouse, `QUERY_TAG`, temporary tables, session variables). Reset them when you return a connection to the pool, or use one pool per role/warehouse. |
| 6 | How to detect leaks? | `SNOWFLAKE.ACCOUNT_USAGE.SESSIONS` + `LOGIN_HISTORY` (counts per user and client), plus driver-side pool metrics. See N.9. |
| 7 | Timeouts that matter? | `STATEMENT_TIMEOUT_IN_SECONDS`, `STATEMENT_QUEUED_TIMEOUT_IN_SECONDS`, `LOCK_TIMEOUT`, `ABORT_DETACHED_QUERY`, driver login and network timeouts (C.10, C.4). |
| 8 | HA / failover for connections? | Business Critical **client redirect**: apps connect to a *connection URL* (`<org>-<connection>.snowflakecomputing.com`) that you point at the primary or secondary account (G.4). |

### D.4 Drivers and connectors

| Client | Notes |
|---|---|
| JDBC | `jdbc:snowflake://<org>-<account>.snowflakecomputing.com/?warehouse=wh_bi&db=foodrun_prod&role=FOODRUN_ANALYST` |
| Python connector | `snowflake-connector-python`; `pandas` extras for Arrow fetch; used by Snowpark and dbt |
| ODBC | BI tools on Windows/Linux |
| Go, Node.js, .NET, PHP PDO | Official drivers |
| Snowflake SQL API | REST `POST /api/v2/statements`; async by default for long statements; no driver needed (⚠️ VERIFY current concurrency and result size limits) |
| Snowpark (Python/Java/Scala) | DataFrame API that compiles to SQL; same session model |
| Kafka connector / Snowpipe Streaming SDK | Row-level ingest; uses its own channels, not normal sessions |

Keep drivers current: Snowflake publishes a support policy with an end-of-support date per driver version, and very old drivers stop being able to connect (⚠️ VERIFY current minimum versions on the client support page).

### D.5 A sensible client pool (Python, SQLAlchemy)

```python
# pip install snowflake-sqlalchemy
from sqlalchemy import create_engine, text
from sqlalchemy.pool import QueuePool

engine = create_engine(
    "snowflake://svc_foodrun_api@<org>-<account>/foodrun_prod/marts"
    "?warehouse=wh_api&role=FOODRUN_PROD_READ",
    connect_args={
        "private_key_file": "/secrets/svc_foodrun_api.p8",   # key-pair auth, no password
        "client_session_keep_alive": True,
        "session_parameters": {"QUERY_TAG": "app:courier-eta-api:read",
                               "STATEMENT_TIMEOUT_IN_SECONDS": 60},
    },
    poolclass=QueuePool,
    pool_size=8,          # = MAX_CONCURRENCY_LEVEL of wh_api (single cluster)
    max_overflow=0,       # do not build a hidden queue in front of Snowflake's queue
    pool_pre_ping=True,
    pool_recycle=3600,
)

with engine.connect() as conn:
    print(conn.execute(text("SELECT COUNT(*) FROM orders")).scalar())
```

### D.6 Session state hygiene

A pooled session keeps whatever the last user set. Before returning a connection, or at checkout:

```sql
USE ROLE FOODRUN_PROD_READ;
USE WAREHOUSE wh_api;
ALTER SESSION UNSET QUERY_TAG;          -- or set the next caller's tag
```

Temporary tables and session variables survive until the session ends; do not rely on them across pooled requests.

### D.7 Keep-alive: what it does and does not do

- `CLIENT_SESSION_KEEP_ALIVE = TRUE` keeps the **session token** valid. It does **not** keep a warehouse running and costs no warehouse credits.
- Without it, idle sessions expire and the driver must log in again; for MFA users that means another prompt.
- Leaving thousands of keep-alive sessions open is mostly a hygiene and audit problem, not a cost one.

### D.8 Watching sessions and logins

```sql
-- Logins per user and client in the last day (≈2 h latency)
SELECT user_name, reported_client_type, reported_client_version,
       COUNT(*) AS logins, COUNT_IF(is_success = 'NO') AS failures
FROM snowflake.account_usage.login_history
WHERE event_timestamp > DATEADD(day, -1, CURRENT_TIMESTAMP())
GROUP BY ALL
ORDER BY logins DESC;

-- Sessions created per hour for the API user (≈3 h latency)
SELECT DATE_TRUNC('hour', created_on) AS hr, COUNT(*) AS sessions
FROM snowflake.account_usage.sessions
WHERE user_name = 'SVC_FOODRUN_API'
  AND created_on > DATEADD(day, -1, CURRENT_TIMESTAMP())
GROUP BY 1 ORDER BY 1;
```

Thousands of logins per hour from one service user means the app is not pooling.

### D.9 Queueing is the real "connection exhaustion"

```sql
-- Queued vs running load per warehouse, last 7 days (5-minute buckets)
SELECT warehouse_name,
       AVG(avg_running)     AS avg_running,
       AVG(avg_queued_load) AS avg_queued,
       MAX(avg_queued_load) AS peak_queued
FROM snowflake.account_usage.warehouse_load_history
WHERE start_time > DATEADD(day, -7, CURRENT_TIMESTAMP())
GROUP BY warehouse_name
ORDER BY peak_queued DESC;
```

Live view without latency: `SELECT * FROM TABLE(INFORMATION_SCHEMA.WAREHOUSE_LOAD_HISTORY(DATE_RANGE_START => DATEADD('hour', -1, CURRENT_TIMESTAMP()), WAREHOUSE_NAME => 'WH_BI'));`

Fixes, in order: more clusters (many small queries), bigger size (few big queries), a separate warehouse for the noisy workload, or a lower `MAX_CONCURRENCY_LEVEL` if queries spill when run together.

### D.10 Private connectivity and network paths

- **Public endpoint + network policy**: default; fine for most teams when combined with network rules (C.14) and key-pair or SSO authentication.
- **PrivateLink / Private Link / Private Service Connect**: Business Critical. Traffic stays on the cloud provider backbone. Use the `privatelink` host names returned by `SYSTEM$GET_PRIVATELINK_CONFIG()`.
- **Client redirect**: connection URLs for DR (G.4); needs Business Critical.
- **Outbound from Snowflake** (UDFs calling APIs): external access integrations with EGRESS network rules.

**Official docs:** [Drivers](https://docs.snowflake.com/en/developer-guide/drivers) · [SQL API](https://docs.snowflake.com/en/developer-guide/sql-api/index) · [Warehouse concurrency (MAX_CONCURRENCY_LEVEL)](https://docs.snowflake.com/en/sql-reference/parameters#max-concurrency-level) · [Multi-cluster warehouses](https://docs.snowflake.com/en/user-guide/warehouses-multicluster) · [Client redirect](https://docs.snowflake.com/en/user-guide/client-redirect) · [SESSIONS view](https://docs.snowflake.com/en/sql-reference/account-usage/sessions) · [PrivateLink (AWS)](https://docs.snowflake.com/en/user-guide/admin-security-privatelink)

---

## E. Caching & Resource Optimization

### E.1 Four layers that act like a cache

| Layer | Where | Lifetime | Costs credits to use? | Your control |
|---|---|---|---|---|
| Metadata cache | Cloud services | Always | No (cloud services) | None; serves `COUNT(*)`, `MIN/MAX` on many columns, and pruning |
| Result cache | Cloud services | 24 h from last reuse, up to 31 days from first run | No warehouse needed | `USE_CACHED_RESULT`; write deterministic SQL |
| Local disk (warehouse) cache | SSD on warehouse nodes | Until the warehouse suspends or resizes | Warehouse is running | `AUTO_SUSPEND`, keep similar queries on the same warehouse |
| Precomputed objects (MVs, dynamic tables, SOS) | Storage + serverless or warehouse compute | Until base data changes | Yes (maintenance) | Create only when they pay back |

The command file covers the basics; this section is about **when each one pays off**.

### E.2 Getting result cache hits

A query reuses a cached result only when:
- the SQL text is the same (whitespace and case of keywords may matter ⚠️ VERIFY normalisation rules),
- the underlying micro-partitions have not changed,
- it does not use functions evaluated at run time such as `CURRENT_TIMESTAMP()`, `RANDOM()`, `UUID_STRING()` or external functions,
- the role has the needed privileges,
- the table is not a hybrid table (no result cache).

Practical tips for FoodRun dashboards:
- Replace `WHERE order_ts > DATEADD(day, -7, CURRENT_TIMESTAMP())` with a date literal computed by the BI tool or rounded to the day (`CURRENT_DATE()` is fine: the result stays cached for the day ⚠️ VERIFY).
- Load fact tables in batches (every 15 minutes) instead of trickle inserts, so cached results survive between batches.

```sql
-- Hit rate per warehouse: queries served without the warehouse show warehouse_size IS NULL and bytes_scanned = 0
SELECT warehouse_name,
       COUNT(*)                                       AS queries,
       COUNT_IF(bytes_scanned = 0 AND execution_time < 50) AS likely_result_cache
FROM snowflake.account_usage.query_history
WHERE start_time > DATEADD(day, -7, CURRENT_TIMESTAMP())
  AND query_type = 'SELECT'
GROUP BY 1 ORDER BY queries DESC;
```

(The heuristic above is approximate; Query Profile shows "QUERY RESULT REUSE" for a definite answer.)

### E.3 Warehouse cache vs AUTO_SUSPEND

`percentage_scanned_from_cache` in `QUERY_HISTORY` shows how much of each scan came from local SSD.

| Workload | Suggested `AUTO_SUSPEND` | Why |
|---|---|---|
| Batch loads, scheduled transforms | 60 s | Cache rarely reused between runs; idle minutes are pure waste |
| BI dashboards with steady users | 300–600 s | Warm cache makes repeat dashboard tiles fast |
| Ad hoc analyst warehouse | 60–300 s | Bursty; measure |
| Serverless / adaptive | n/a | Snowflake manages it |

```sql
SELECT warehouse_name,
       AVG(percentage_scanned_from_cache) AS avg_cache_pct,
       COUNT(*) AS queries
FROM snowflake.account_usage.query_history
WHERE start_time > DATEADD(day, -7, CURRENT_TIMESTAMP())
  AND bytes_scanned > 0
GROUP BY 1 ORDER BY queries DESC;
```

If `wh_bi` shows a low cache percentage *and* resumes many times per hour, a slightly longer `AUTO_SUSPEND` can save both time and credits. If the cache percentage is already low with a long suspend, shorten it.

### E.4 Memory: what you can and cannot do

- No buffer pool, `work_mem` or heap setting. Memory per query = warehouse size ÷ concurrent queries.
- When a query runs out of memory, it **spills** to local disk, then to remote storage (`bytes_spilled_to_local_storage`, `bytes_spilled_to_remote_storage`). Remote spill is the signal to act (F.3).
- Memory levers: a bigger size, a lower `MAX_CONCURRENCY_LEVEL`, a Snowpark-optimized warehouse for Python, or a query that processes less data (pruning, early filters, avoiding `SELECT *` on wide VARIANT).

### E.5 Materialized views, dynamic tables, search optimization: when they pay back

| Feature | Good for | Maintenance cost | Edition | Avoid when |
|---|---|---|---|---|
| Materialized view | Repeated aggregation or filter on **one** table; external tables | Serverless refresh on every base change | Enterprise | Base table changes constantly; you need joins (not supported) |
| Dynamic table | Multi-table transforms with a freshness target | Warehouse refresh per `TARGET_LAG` (incremental where possible) | All | Lag tighter than needed keeps warehouses awake |
| Search optimization (SOS) | Point lookups / selective filters (`WHERE order_id = …`, `ILIKE`, VARIANT paths, geo) on big tables | Serverless build and maintenance + storage | Enterprise | Low-selectivity filters or small tables |
| Clustering key | Range filters on large tables (`order_date`) | Serverless reclustering | All | Tables under about 1 TB or with good natural order |
| Query acceleration (QAS) | Outlier scans on otherwise right-sized warehouses | Per accelerated query | Enterprise | Queries that are slow for reasons other than scan |

```sql
-- Will SOS help? Estimate before enabling
SELECT SYSTEM$ESTIMATE_SEARCH_OPTIMIZATION_COSTS('foodrun_prod.marts.fct_orders', 'EQUALITY(order_id)');

-- Enable only for specific columns and methods
ALTER TABLE foodrun_prod.marts.fct_orders ADD SEARCH OPTIMIZATION ON EQUALITY(order_id, customer_id);
```

### E.6 Table types and storage-side "memory"

Churny tables (rebuilt or heavily updated daily) pile up time-travel and fail-safe bytes. Check with `TABLE_STORAGE_METRICS`:

```sql
SELECT table_catalog, table_schema, table_name, is_transient,
       ROUND(active_bytes/POWER(1024,3),1)       AS active_gb,
       ROUND(time_travel_bytes/POWER(1024,3),1)  AS tt_gb,
       ROUND(failsafe_bytes/POWER(1024,3),1)     AS failsafe_gb,
       ROUND(retained_for_clone_bytes/POWER(1024,3),1) AS clone_gb
FROM snowflake.account_usage.table_storage_metrics
WHERE deleted = FALSE
ORDER BY failsafe_bytes + time_travel_bytes DESC
LIMIT 20;
```

When `failsafe_gb` is several times `active_gb`, the table is a candidate for **TRANSIENT** (if it can be rebuilt) plus lower retention.

### E.7 Temporary vs transient vs permanent (cost view)

| Kind | Time travel | Fail-safe | Lives | Use for |
|---|---|---|---|---|
| Permanent | 0–90 days (Enterprise) | 7 days | Until dropped | Marts, raw data you cannot reload |
| Transient | 0–1 day | None | Until dropped | Staging, dbt intermediate models, rebuildable tables |
| Temporary | 0–1 day | None | Session | Scratch inside one job |

Tip: `CREATE TRANSIENT DATABASE foodrun_dev` makes every table in it transient by default, which suits dev and CI.

### E.8 Clones and storage

Zero-copy clones share micro-partitions until either side changes. Long-lived clones of churny tables keep old partitions alive (`retained_for_clone_bytes`). Drop dev clones after use, or create them in a transient database.

### E.9 Interactive tables and warehouses (low-latency serving)

For very low-latency, high-concurrency reads (dashboards, APIs) Snowflake offers **interactive tables** served by **interactive warehouses**. They are always-on style serving warehouses with their own limits and billing (⚠️ VERIFY: GA scope announced December 2025 for select AWS regions; check regions, query timeout limits and supported features). Treat them as a serving layer for a known set of queries, not as a general warehouse replacement.

**Official docs:** [Using persisted query results](https://docs.snowflake.com/en/user-guide/querying-persisted-results) · [Warehouse considerations / caching](https://docs.snowflake.com/en/user-guide/warehouses-considerations) · [Materialized views](https://docs.snowflake.com/en/user-guide/views-materialized) · [Search optimization](https://docs.snowflake.com/en/user-guide/search-optimization-service) · [Transient and temporary tables](https://docs.snowflake.com/en/user-guide/tables-temp-transient) · [TABLE_STORAGE_METRICS](https://docs.snowflake.com/en/sql-reference/account-usage/table_storage_metrics) · [Interactive tables](https://docs.snowflake.com/en/user-guide/interactive)

---

## F. Performance Tuning

### F.1 The tuning loop

1. **Find** the expensive queries: `QUERY_ATTRIBUTION_HISTORY` (credits) and `QUERY_HISTORY` (time, bytes, spill).
2. **Read** the Query Profile: most expensive operator, partitions scanned vs total, spill, queue time, "exploding" joins.
3. **Fix the query or the data layout** first (pruning, filters, join keys, clustering).
4. **Then** change compute: size up for big queries, scale out for concurrency, QAS for outliers.
5. **Measure again** with `USE_CACHED_RESULT = FALSE` in the test session.

### F.2 Find the worst queries

```sql
-- Top 20 query patterns by compute credits, last 7 days (QUERY_ATTRIBUTION_HISTORY ≈8 h latency)
SELECT query_parameterized_hash,
       ANY_VALUE(query_id)                 AS sample_query_id,
       COUNT(*)                            AS runs,
       ROUND(SUM(credits_attributed_compute), 2) AS credits,
       ANY_VALUE(warehouse_name)           AS warehouse
FROM snowflake.account_usage.query_attribution_history
WHERE start_time > DATEADD(day, -7, CURRENT_TIMESTAMP())
GROUP BY 1
ORDER BY credits DESC
LIMIT 20;

-- Then look at the details for a sample
SELECT query_text, warehouse_size, total_elapsed_time/1000 AS secs,
       partitions_scanned, partitions_total,
       bytes_spilled_to_local_storage, bytes_spilled_to_remote_storage,
       queued_overload_time, compilation_time
FROM snowflake.account_usage.query_history
WHERE query_id = '<sample_query_id>';
```

Note: `QUERY_ATTRIBUTION_HISTORY` excludes idle time and very short queries (under about 100 ms ⚠️ VERIFY), so it will not add up to the warehouse bill; idle time shows up in H.8.

### F.3 Reading the signals

| Signal in profile / history | Meaning | First fix |
|---|---|---|
| `partitions_scanned ≈ partitions_total` on a big table | No pruning | Filter on the clustering column; add a clustering key (F.4); avoid functions on the filter column |
| `bytes_spilled_to_remote_storage > 0` | Out of memory | Reduce data early; size up one step; lower concurrency; Gen2 |
| High `queued_overload_time` | Warehouse busy | Multi-cluster or separate warehouse (D.9) |
| High `queued_provisioning_time` | Warehouse resuming or resizing | Normal after suspend; if it hurts, longer `AUTO_SUSPEND` on BI |
| High `compilation_time` | Huge SQL, many views, many micro-partitions metadata | Simplify generated SQL; avoid giant `IN` lists; break up views |
| Join output rows ≫ input rows | Exploding join (missing key) | Fix join condition; dedupe dimension |
| `UNION` instead of `UNION ALL`, `SELECT DISTINCT` everywhere | Extra sorts | Use `UNION ALL`; remove unneeded `DISTINCT` |
| Lots of time in "Remote Disk I/O" | Cold cache, wide scans | Select fewer columns; keep BI warehouse warm |

### F.4 Clustering keys: only for big tables with clear filter columns

```sql
-- How well is fct_orders clustered for date filters?
SELECT SYSTEM$CLUSTERING_INFORMATION('foodrun_prod.marts.fct_orders', '(order_date)');
-- Look at average_depth and the partition_depth_histogram: low depth (close to 1) = good pruning

-- Add a key (automatic clustering starts in the background; serverless credits)
ALTER TABLE foodrun_prod.marts.fct_orders CLUSTER BY (order_date, city_id);

-- Watch what it costs
SELECT table_name, SUM(credits_used) AS credits, SUM(num_rows_reclustered) AS rows
FROM snowflake.account_usage.automatic_clustering_history
WHERE start_time > DATEADD(day, -30, CURRENT_TIMESTAMP())
GROUP BY 1 ORDER BY credits DESC;
```

Rules of thumb:
- Consider a key only on tables of **many terabytes** or with thousands of micro-partitions where pruning is poor.
- 1–3 columns, lowest cardinality first; use expressions to reduce cardinality (`TO_DATE(order_ts)` instead of the timestamp).
- Data that is loaded in time order is often naturally clustered on date. Measure before adding a key.
- Tables updated randomly all day are expensive to keep clustered.

### F.5 Scale up vs scale out vs QAS

| Problem | Lever | Why |
|---|---|---|
| One big query is slow, spills | **Scale up** (size) | More memory and CPU per query |
| Many queries wait | **Scale out** (clusters) | More parallel slots |
| Mostly fine, but a few queries scan huge ranges | **QAS** | Pay only for the outliers |
| Mixed workloads fight each other | **Separate warehouses** | Isolation and clear attribution |
| You cannot predict size and load | **Adaptive warehouse** | Snowflake picks per query |
| DML-heavy pipelines | **Gen2** | Faster DML and scans (benchmark first) |

```sql
-- Which recent queries would benefit from QAS on wh_adhoc?
SELECT query_id, eligible_query_acceleration_time, upper_limit_scale_factor
FROM snowflake.account_usage.query_acceleration_eligible
WHERE warehouse_name = 'WH_ADHOC'
  AND start_time > DATEADD(day, -7, CURRENT_TIMESTAMP())
ORDER BY eligible_query_acceleration_time DESC
LIMIT 20;

-- For a single query
SELECT PARSE_JSON(SYSTEM$ESTIMATE_QUERY_ACCELERATION('<query_id>'));
```

### F.6 Query-writing patterns that matter in Snowflake

- **Filter on raw columns**, not on functions of them: `WHERE order_date >= '2026-12-01'` prunes; `WHERE TO_CHAR(order_ts,'YYYY-MM') = '2026-12'` may not.
- **Select only the columns you need**: storage is columnar; `SELECT *` on a wide VARIANT table reads everything.
- **Extract hot VARIANT paths into typed columns** in staging; pruning and statistics work much better on typed columns.
- **Avoid row-by-row loops** in procedures; use set-based SQL.
- **Batch small DML**: many tiny `INSERT`s create many tiny micro-partitions and lots of cloud services work. Use `COPY`, Snowpipe Streaming or `INSERT … SELECT` batches.
- **MERGE** with a selective `ON` and pre-filtered source (only changed rows from a stream).
- **Use `QUALIFY`** instead of nested window subqueries (see command file §4).
- **Large `IN (...)` lists** from apps: load the values into a temp table and join.

### F.7 Dynamic tables: lag, refresh mode and warehouses

```sql
CREATE OR REPLACE DYNAMIC TABLE foodrun_prod.marts.dt_courier_daily
  TARGET_LAG = '30 minutes'
  WAREHOUSE  = wh_transform
  REFRESH_MODE = AUTO            -- INCREMENTAL where the query allows it
AS
SELECT courier_id, DATE(delivered_at) AS d, COUNT(*) AS deliveries, AVG(minutes_late) AS avg_late
FROM foodrun_prod.staging.stg_deliveries
GROUP BY 1, 2;

-- Did it manage to refresh incrementally?
SELECT name, refresh_mode, refresh_mode_reason, target_lag
FROM TABLE(INFORMATION_SCHEMA.DYNAMIC_TABLES()) WHERE name = 'DT_COURIER_DAILY';
```

- `TARGET_LAG = DOWNSTREAM` on intermediate tables lets the final table drive refreshes.
- If `refresh_mode` falls back to `FULL`, find the non-incremental construct (`refresh_mode_reason`) and rewrite it.
- Each refresh wakes the warehouse: a 1-minute lag means the warehouse effectively never suspends.

### F.8 Materialized views vs dynamic tables vs scheduled tasks

| Need | Best fit |
|---|---|
| Single-table aggregation, always exactly fresh, queried constantly | Materialized view (Enterprise) |
| Multi-table pipeline with a freshness target, declarative | Dynamic table |
| Complex procedural steps, external calls, exact schedule | Task (+ stream for CDC) |
| Point lookups on a huge table | Search optimization |

### F.9 Constraints as optimizer hints (`RELY`)

Primary, unique and foreign keys are **not enforced** on standard tables (only `NOT NULL` is). With `RELY`, the optimizer may use them to **eliminate unneeded joins** (for example a view joining `fct_orders` to `dim_restaurant` when the query selects no restaurant columns).

```sql
ALTER TABLE foodrun_prod.marts.dim_restaurant ADD CONSTRAINT pk_restaurant PRIMARY KEY (restaurant_id) RELY;
ALTER TABLE foodrun_prod.marts.fct_orders ADD CONSTRAINT fk_orders_restaurant
  FOREIGN KEY (restaurant_id) REFERENCES foodrun_prod.marts.dim_restaurant (restaurant_id) RELY;
```

> ⚠️ Danger: `RELY` is a promise. If the data actually has duplicate keys, join elimination can return **wrong results**. Test uniqueness in your pipeline (dbt `unique` tests) before adding `RELY`.

**Official docs:** [Query Profile](https://docs.snowflake.com/en/user-guide/ui-snowsight-activity) · [Optimizing warehouses for performance](https://docs.snowflake.com/en/user-guide/performance-query-warehouse) · [Clustering keys](https://docs.snowflake.com/en/user-guide/tables-clustering-keys) · [Query acceleration](https://docs.snowflake.com/en/user-guide/query-acceleration-service) · [Dynamic tables](https://docs.snowflake.com/en/user-guide/dynamic-tables-about) · [Join elimination](https://docs.snowflake.com/en/user-guide/join-elimination) · [QUERY_ATTRIBUTION_HISTORY](https://docs.snowflake.com/en/sql-reference/account-usage/query_attribution_history)

---

## G. Scalability & High Availability

### G.1 What is already highly available

Inside one region, Snowflake runs across **multiple availability zones**. Storage is the cloud provider's object store (replicated across zones). Cloud services are multi-node. If a warehouse node fails, Snowflake replaces it and retries; you do nothing. What is **not** automatic: protection against a full **region** outage, an account-level mistake, or a bad deployment of your own code.

### G.2 Scaling compute

| Direction | How | Online? | Edition |
|---|---|---|---|
| Up / down | `ALTER WAREHOUSE … SET WAREHOUSE_SIZE` | Yes; running queries finish on old size | All |
| Out / in | Multi-cluster (`MIN/MAX_CLUSTER_COUNT`, `SCALING_POLICY`) | Yes, automatic | Enterprise |
| Per query | QAS; adaptive warehouses | Yes | Enterprise |
| By workload | Separate warehouses per team/job | Yes | All |
| Across accounts | Data sharing (readers bring their own warehouses) | Yes | All (sharing across regions needs replication) |

Storage scales without limits you manage. There is no sharding or partitioning to set up.

### G.3 Isolation patterns

- **Warehouse per workload** (load, transform, BI, ad hoc, data science). Most important single pattern for performance *and* cost attribution.
- **Account per environment** (dev / prod) in an organization, or at least database per environment with separate roles.
- **Reader accounts or data sharing** for partners: they query your data with their own (or your managed) compute.

### G.4 Cross-region and cross-cloud DR

| Feature | What it does | Edition |
|---|---|---|
| Database replication | Read-only secondary database in another account (region/cloud) | All editions |
| Replication groups | Replicate a set of databases and account objects together, point-in-time consistent | All editions (account objects ⚠️ VERIFY edition for some types) |
| **Failover groups** | Same, plus promote the secondary to primary | Business Critical |
| **Client redirect** (connection objects) | One URL that you switch to the new primary | Business Critical |
| Snowpipe / stages / tasks in DR | Replicated with caveats; tasks resume per schedule after failover | Check per object type ⚠️ VERIFY |

```sql
-- Secondary account (DR region)
CREATE FAILOVER GROUP fg_foodrun AS REPLICA OF <org>.<primary_account>.fg_foodrun;

-- Connection object for client redirect (primary)
CREATE CONNECTION foodrun_conn;
ALTER CONNECTION foodrun_conn ENABLE FAILOVER TO ACCOUNTS <org>.<dr_account>;
-- Secondary
CREATE CONNECTION foodrun_conn AS REPLICA OF <org>.<primary_account>.foodrun_conn;

-- During a region outage, run in the DR account:
ALTER FAILOVER GROUP fg_foodrun PRIMARY;
ALTER CONNECTION foodrun_conn PRIMARY;
```

Monitor lag and cost:

```sql
SELECT * FROM TABLE(INFORMATION_SCHEMA.REPLICATION_GROUP_REFRESH_HISTORY('fg_foodrun'));

SELECT replication_group_name, SUM(credits_used) credits, SUM(bytes_transferred)/POWER(1024,3) gb
FROM snowflake.account_usage.replication_group_usage_history
WHERE start_time > DATEADD(day, -30, CURRENT_TIMESTAMP())
GROUP BY 1;
```

> ⚠️ Danger: a DR region must support the same features you use. Gen2 warehouses are not available in every region; after failover a Gen2 warehouse cannot resume where Gen2 does not exist. Hybrid tables are **not** replicated. Test failover before you need it.

### G.5 RPO / RTO

| Scenario | Mechanism | RPO | RTO | Availability |
|---|---|---|---|---|
| Node or AZ failure | Built-in multi-AZ | 0 | Seconds–minutes (automatic) | **Built-in** |
| Accidental `DELETE`/`UPDATE` | Time travel (`AT`/`BEFORE`, clone) | 0 within retention | Minutes | **Built-in** (retention > 1 day needs Enterprise) |
| Accidental `DROP` | `UNDROP` | 0 within retention | Minutes | **Built-in** |
| Data lost after time travel ended | Fail-safe (Snowflake Support) | Best effort | Hours–days | **Paid-managed only** (Support process; permanent tables only) |
| Region outage, read-only continuity | Database/replication groups | = replication schedule (e.g. 10 min) | Minutes to repoint readers | **Built-in** feature, needs a **second account** (requires external infra: another region account) |
| Region outage, full read/write | Failover groups + client redirect | = replication schedule | Minutes (manual promote) | **Paid-managed only** (Business Critical) |
| Cloud provider–wide or Snowflake-wide issue | Cross-cloud replication; or exports to your own object storage | Schedule / export frequency | Hours | Cross-cloud: built-in feature; own exports: **requires external infra** |
| Logical corruption spread to replica | Time travel on primary; clones; your own backups (`COPY INTO @stage`) | Depends | Hours | **Requires external infra** for independent backups |
| Snapshots kept independent of time travel | **Snapshots / backups** feature for immutable point-in-time copies (⚠️ VERIFY: name, edition and GA status) | Snapshot schedule | Minutes–hours | ⚠️ VERIFY |

### G.6 Testing DR

- Run a scheduled **failover drill** each quarter: promote the secondary in a staging failover group, run smoke tests, fail back.
- Check that users, roles, network policies, integrations, warehouses and resource monitors arrived in the secondary (they must be in `OBJECT_TYPES`).
- Confirm the DR account has: matching edition, Gen2 availability, PrivateLink/DNS for the connection URL, and secrets for external stages.

### G.7 Sharing as a scaling tool

Secure data sharing lets other accounts (another FoodRun business unit, a restaurant partner) read live data **without copying it**; the consumer pays for the compute it uses. Cross-region consumers need the data replicated or **listing auto-fulfillment** (Marketplace/private listings), which uses replication credits on the provider side.

**Official docs:** [Replication and failover overview](https://docs.snowflake.com/en/user-guide/account-replication-intro) · [Client redirect](https://docs.snowflake.com/en/user-guide/client-redirect) · [Multi-cluster warehouses](https://docs.snowflake.com/en/user-guide/warehouses-multicluster) · [Time Travel](https://docs.snowflake.com/en/user-guide/data-time-travel) · [Fail-safe](https://docs.snowflake.com/en/user-guide/data-failsafe) · [Secure data sharing](https://docs.snowflake.com/en/user-guide/data-sharing-intro)

---

## H. Resource Utilization & Cost Optimization

> **Pricing rule for this guide:** no prices appear here. Credit prices depend on edition, cloud, region and contract. Check the [Snowflake pricing page](https://www.snowflake.com/en/pricing-options/) and your own contract. The [Service Consumption Table](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf) lists the credit rates for each feature.

### H.1 How Snowflake bills you

| Meter | What it measures | How it is counted | Main lever |
|---|---|---|---|
| **Virtual warehouse compute** | Credits while a warehouse is running | Per second, **60 s minimum each time it resumes**. Each size step up doubles the credits per hour. Multi-cluster: each running cluster bills | `AUTO_SUSPEND`, size, one warehouse per workload, cluster count |
| **Cloud services** | Metadata, compilation, login, result cache lookups | Billed **only above 10 % of that day's warehouse compute**. Serverless usage is not part of the 10 % base | Avoid metadata-heavy patterns (huge `SHOW` loops, thousands of tiny queries, very frequent `COPY` listing) |
| **Serverless features** | Snowpipe, serverless tasks, automatic clustering, MV refresh, search optimization, QAS, replication, dynamic tables (on their warehouse), Cortex/AI and more | Credits for each feature at its own rate (Service Consumption Table) | Turn off what nobody uses (Waste Hunt H.8) |
| **Storage** | Compressed bytes: active + Time Travel + Fail-safe + stage files | Monthly average, per TB | Transient tables, shorter retention, fewer long-lived clones of churny tables |
| **Data transfer** | Bytes leaving the region or cloud (replication, unload, external functions) | Per byte, varies by route | Keep consumers in the same region; replicate only what DR needs |

> **Why the 10 % rule matters:** if a workload runs only tiny queries on an XSMALL warehouse, cloud services can go above 10 % and start billing. `METERING_DAILY_HISTORY.CREDITS_ADJUSTMENT_CLOUD_SERVICES` shows the free allowance you got each day.

```sql
-- Daily compute vs cloud services vs the free adjustment (last 30 days)
SELECT usage_date,
       SUM(credits_used_compute)              AS compute,
       SUM(credits_used_cloud_services)       AS cloud_services,
       SUM(credits_adjustment_cloud_services) AS adjustment,
       SUM(credits_billed)                    AS billed
FROM snowflake.account_usage.metering_daily_history
WHERE usage_date >= DATEADD(day, -30, CURRENT_DATE())
GROUP BY usage_date
ORDER BY usage_date;
```

### H.2 Guard rails: monitors, budgets, timeouts

You need three kinds of guard rail, and they do different jobs:

| Guard rail | Covers | Can it stop spend? | Who sets it | Notes |
|---|---|---|---|---|
| **Resource monitor** | User-managed warehouses only (one account-level monitor + one per warehouse; up to 500 warehouses per monitor) | **Yes**: `SUSPEND` (after running queries finish) or `SUSPEND_IMMEDIATE` (cancels them) | `ACCOUNTADMIN` creates; can delegate `MONITOR`/`MODIFY` | Does **not** cover serverless features or AI. Cloud services credits count toward the quota but cannot be suspended. Not exact; set the suspend threshold around 90 % |
| **Budget** | Account-wide or a custom group of objects (warehouses, serverless features; some only via tags) | **No**: notifies (email, queue, webhook) and can call a stored procedure | Budget admin roles | Monthly (UTC). Refreshes within about 6.5 h; a 1-hour refresh tier exists and costs more (`SET_REFRESH_TIER`). Does not track hybrid tables |
| **`STATEMENT_TIMEOUT_IN_SECONDS`** | One query at a time, per warehouse/user/session | **Yes**, cancels the query | Owner of the object | Default is 172800 (2 days). Always set per warehouse |
| **`STATEMENT_QUEUED_TIMEOUT_IN_SECONDS`** | Time waiting in the queue | **Yes**, cancels the queued query | Owner | Default 0 (wait for ever) |

```sql
USE ROLE ACCOUNTADMIN;

-- Account-wide monthly cap for FoodRun
CREATE OR REPLACE RESOURCE MONITOR rm_foodrun_monthly
  WITH CREDIT_QUOTA = 1000            -- credits, not money; set from your budget
       FREQUENCY = MONTHLY
       START_TIMESTAMP = IMMEDIATELY
       NOTIFY_USERS = (DATA_PLATFORM_ADMIN)   -- a user name; notification must be enabled for that user
  TRIGGERS ON 50 PERCENT DO NOTIFY
           ON 75 PERCENT DO NOTIFY
           ON 90 PERCENT DO SUSPEND
           ON 100 PERCENT DO SUSPEND_IMMEDIATE;
ALTER ACCOUNT SET RESOURCE_MONITOR = rm_foodrun_monthly;

-- Daily cap for the ad-hoc warehouse only
CREATE OR REPLACE RESOURCE MONITOR rm_adhoc_daily
  WITH CREDIT_QUOTA = 20 FREQUENCY = DAILY START_TIMESTAMP = IMMEDIATELY
  TRIGGERS ON 80 PERCENT DO NOTIFY
           ON 100 PERCENT DO SUSPEND;
ALTER WAREHOUSE wh_adhoc SET RESOURCE_MONITOR = rm_adhoc_daily;
```

> ⚠️ Danger: a monitor on `SUSPEND_IMMEDIATE` at 100 % will cancel the nightly dbt run halfway through. Put the hard stop on ad-hoc and BI warehouses. For the pipeline warehouse, use `NOTIFY` plus a budget, so the business can decide.

```sql
-- Budget for serverless spend (monitors cannot see it)
USE ROLE ACCOUNTADMIN;
CREATE SNOWFLAKE.CORE.BUDGET foodrun_prod.marts.bud_foodrun_serverless();
CALL foodrun_prod.marts.bud_foodrun_serverless!SET_SPENDING_LIMIT(300);           -- credits per month
CALL foodrun_prod.marts.bud_foodrun_serverless!SET_EMAIL_NOTIFICATIONS(
       'foodrun_budget_email_int', 'data-platform@foodrun.example');
CALL foodrun_prod.marts.bud_foodrun_serverless!ADD_RESOURCE(
       SYSTEM$REFERENCE('DATABASE', 'foodrun_prod', 'SESSION', 'applybudget'));
```

⚠️ VERIFY: the exact budget method names and the `SYSTEM$REFERENCE` privilege keyword can change between releases. Check the budgets page before you copy this.

### H.3 Rightsizing warehouses

Size is a trade: a bigger warehouse costs more per second but may finish in fewer seconds. If a query's time halves when you double the size, the cost stays the same and users wait less. If the time barely drops, you are paying for nothing.

| Signal (Query Profile / QUERY_HISTORY) | Means | Action |
|---|---|---|
| `bytes_spilled_to_remote_storage` > 0 | Not enough memory | Size **up** one step (or Snowpark-optimized for ML) |
| `bytes_spilled_to_local_storage` large | Memory tight | Size up, or reduce the data (filters, pruning) |
| Doubling the size gives < 30 % speed-up | Query is not parallel enough (small data, single-threaded UDF) | Size **down** |
| `queued_overload_time` high, single queries fast | Too many queries at once | Scale **out** (multi-cluster), not up |
| `partitions_scanned` ≈ `partitions_total` on big tables | Poor pruning | Fix filters/clustering first (F.4), then size |
| Warehouse busy < 20 % of the time it is running | Idle billing | Shorter `AUTO_SUSPEND`, merge with another light warehouse |

**Gen2 standard warehouses** (C.1) cost more per credit-hour but often finish DML-heavy and scan-heavy jobs faster. Test with your own jobs: run the same dbt model on Gen1 and Gen2 and compare `credits × time` from `QUERY_ATTRIBUTION_HISTORY`.

### H.4 Auto-suspend and auto-resume

- Default `AUTO_SUSPEND` is 600 s for warehouses made with SQL. That is 10 minutes of paid idle after every burst.
- **Starting point: 60 s** for load, transform and ad-hoc warehouses. 300 s for BI, where the warehouse's local disk cache (E.1) helps dashboards.
- Values below 60 do not save money: each resume bills at least 60 s anyway.
- Leave `AUTO_RESUME = TRUE`. Without it, the first query fails.
- Never set `AUTO_SUSPEND = 0` or `NULL` on a production warehouse unless you truly need it always on (rare: a latency-critical API). It means "never suspend".

### H.5 Storage costs

| Driver | Check | Fix |
|---|---|---|
| Time Travel on churny tables (rewritten daily) | `TABLE_STORAGE_METRICS.time_travel_bytes` ≫ `active_bytes` | Lower `DATA_RETENTION_TIME_IN_DAYS` (e.g. 1) |
| Fail-safe (7 days, permanent tables only) | `failsafe_bytes` large on staging | Make staging **transient** (no Fail-safe) |
| Clones that kept old micro-partitions alive | `retained_for_clone_bytes` | Drop old dev clones |
| Files left in internal stages | `STAGE_STORAGE_USAGE_HISTORY` | `PURGE = TRUE` on `COPY`, or `REMOVE @stage` |
| Dropped tables still in Time Travel/Fail-safe | `deleted = TRUE` rows in `TABLE_STORAGE_METRICS` | Wait, or lower retention before dropping |

FoodRun uses `staging` as a transient schema with retention 0 (B.2). That one decision removes most Fail-safe cost.

### H.6 Serverless costs

Serverless features run on Snowflake-managed compute. They are easy to turn on and easy to forget:

| Feature | Cost driver | Watch with |
|---|---|---|
| Automatic clustering | Rewrites partitions after DML; high on tables that change all day | `AUTOMATIC_CLUSTERING_HISTORY` |
| Search optimization | Builds and maintains search access paths | `SEARCH_OPTIMIZATION_HISTORY` |
| Materialized views | Refresh after every base-table change | `MATERIALIZED_VIEW_REFRESH_HISTORY` |
| Snowpipe / Snowpipe Streaming | Per file/GB ingested | `PIPE_USAGE_HISTORY` |
| Serverless tasks | Compute per run | `SERVERLESS_TASK_HISTORY` |
| Query acceleration | Extra compute per accelerated query | `QUERY_ACCELERATION_HISTORY` |
| Replication | Refresh compute + transfer | `REPLICATION_GROUP_USAGE_HISTORY` |
| Cortex / AI functions | Tokens or pages processed | `CORTEX_FUNCTIONS_USAGE_HISTORY` ⚠️ VERIFY (view names change as features move to GA) |

Resource monitors do not see any of these. Put them in a **budget** (H.2).

### H.7 Attribution: who spent it?

1. **One warehouse per workload** (`wh_load`, `wh_transform`, `wh_bi`, `wh_adhoc`). Warehouse = cost centre without extra work.
2. **Object tags** on warehouses and databases (`cost_center`, `team`). Budgets and `TAG_REFERENCES` can group by tag.
3. **`QUERY_TAG`** per session, format `<team>:<pipeline>:<step>`, set in the dbt profile or the driver connection.
4. **`QUERY_ATTRIBUTION_HISTORY`** gives compute credits per query (excludes idle time and very short queries).

```sql
-- Credits per team, from query tags (last 7 days)
SELECT SPLIT_PART(query_tag, ':', 1) AS team,
       SPLIT_PART(query_tag, ':', 2) AS pipeline,
       ROUND(SUM(credits_attributed_compute), 2) AS credits
FROM snowflake.account_usage.query_attribution_history
WHERE start_time >= DATEADD(day, -7, CURRENT_TIMESTAMP())
GROUP BY 1, 2
ORDER BY credits DESC;
```

```sql
-- Tag the warehouse with its cost centre
CREATE TAG IF NOT EXISTS foodrun_prod.marts.cost_center;
ALTER WAREHOUSE wh_bi SET TAG foodrun_prod.marts.cost_center = 'analytics';
```

### H.8 Waste Hunt

Run these once a month (K.6). Each item says what to look for and what to do.

- [ ] **Idle billing: warehouses that run but do little work**

```sql
-- Billed credits vs credits used by queries, per warehouse (last 30 days)
WITH billed AS (
  SELECT warehouse_name, SUM(credits_used_compute) AS billed
  FROM snowflake.account_usage.warehouse_metering_history
  WHERE start_time >= DATEADD(day, -30, CURRENT_TIMESTAMP())
  GROUP BY 1),
used AS (
  SELECT warehouse_name, SUM(credits_attributed_compute) AS used
  FROM snowflake.account_usage.query_attribution_history
  WHERE start_time >= DATEADD(day, -30, CURRENT_TIMESTAMP())
  GROUP BY 1)
SELECT b.warehouse_name, ROUND(b.billed, 1) AS billed,
       ROUND(COALESCE(u.used, 0), 1) AS used_by_queries,
       ROUND(100 * (1 - COALESCE(u.used, 0) / NULLIF(b.billed, 0)), 0) AS idle_pct
FROM billed b LEFT JOIN used u USING (warehouse_name)
ORDER BY idle_pct DESC;
```
Fix: `idle_pct` above about 40 % → lower `AUTO_SUSPEND` or merge warehouses.

- [ ] **Warehouses that never suspend**

```sql
SHOW WAREHOUSES;
SELECT "name", "size", "auto_suspend", "auto_resume", "state"
FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()))
WHERE "auto_suspend" IS NULL OR "auto_suspend" = 0 OR "auto_suspend" > 600;
```
Fix: `ALTER WAREHOUSE … SET AUTO_SUSPEND = 60;`

- [ ] **Oversized warehouses (no spill, fast queries)**

```sql
SELECT warehouse_name, warehouse_size,
       COUNT(*) AS queries,
       MEDIAN(execution_time) / 1000 AS median_exec_s,
       SUM(bytes_spilled_to_local_storage) AS local_spill
FROM snowflake.account_usage.query_history
WHERE start_time >= DATEADD(day, -14, CURRENT_TIMESTAMP())
  AND warehouse_size IN ('Large', 'X-Large', '2X-Large', '3X-Large', '4X-Large')
GROUP BY 1, 2
HAVING median_exec_s < 5 AND local_spill = 0
ORDER BY queries DESC;
```
Fix: try one size smaller and compare run time.

- [ ] **Churny permanent tables paying for Time Travel and Fail-safe**

```sql
SELECT table_catalog, table_schema, table_name,
       ROUND(active_bytes / POWER(1024, 3), 1)      AS active_gb,
       ROUND(time_travel_bytes / POWER(1024, 3), 1) AS tt_gb,
       ROUND(failsafe_bytes / POWER(1024, 3), 1)    AS fs_gb
FROM snowflake.account_usage.table_storage_metrics
WHERE deleted = FALSE
  AND (time_travel_bytes + failsafe_bytes) > 2 * active_bytes
ORDER BY tt_gb + fs_gb DESC
LIMIT 25;
```
Fix: rebuilt-every-day tables → transient, or retention 1 day.

- [ ] **Old clones and dropped-but-retained data**

```sql
SELECT table_catalog, table_schema, table_name, clone_group_id,
       ROUND(retained_for_clone_bytes / POWER(1024, 3), 1) AS retained_gb
FROM snowflake.account_usage.table_storage_metrics
WHERE retained_for_clone_bytes > 0
ORDER BY retained_for_clone_bytes DESC
LIMIT 25;
```
Fix: drop dev/test clones older than their sprint.

- [ ] **Serverless features nobody uses**

```sql
-- Search optimization and clustering spend per table (last 30 days)
SELECT 'SOS' AS feature, database_name, schema_name, table_name, SUM(credits_used) AS credits
FROM snowflake.account_usage.search_optimization_history
WHERE start_time >= DATEADD(day, -30, CURRENT_TIMESTAMP())
GROUP BY 1, 2, 3, 4
UNION ALL
SELECT 'CLUSTERING', database_name, schema_name, table_name, SUM(credits_used)
FROM snowflake.account_usage.automatic_clustering_history
WHERE start_time >= DATEADD(day, -30, CURRENT_TIMESTAMP())
GROUP BY 1, 2, 3, 4
ORDER BY credits DESC;
```
Fix: compare with `ACCESS_HISTORY`. If the table is rarely read, `ALTER TABLE … DROP SEARCH OPTIMIZATION;` or `SUSPEND RECLUSTER`.

- [ ] **Most expensive repeated queries**

```sql
SELECT query_parameterized_hash,
       ANY_VALUE(query_tag) AS sample_tag,
       COUNT(*) AS runs,
       ROUND(SUM(credits_attributed_compute), 2) AS credits
FROM snowflake.account_usage.query_attribution_history
WHERE start_time >= DATEADD(day, -30, CURRENT_TIMESTAMP())
GROUP BY 1
ORDER BY credits DESC
LIMIT 20;
```
Fix: the top few usually deserve a dynamic table, a better clustering key or a result-cache-friendly rewrite (E.2).

- [ ] **Failing or over-scheduled tasks**

```sql
SELECT name, state, COUNT(*) AS runs,
       COUNT_IF(state = 'FAILED') AS failed
FROM snowflake.account_usage.task_history
WHERE scheduled_time >= DATEADD(day, -7, CURRENT_TIMESTAMP())
GROUP BY 1, 2
ORDER BY failed DESC, runs DESC;
```
Fix: a task that runs every minute and finds no new stream data still wakes its warehouse. Add `WHEN SYSTEM$STREAM_HAS_DATA('…')` or schedule less often.

- [ ] **Unused warehouses and users**: warehouses with no metering for 60 days; users with no login for 90 days (`LOGIN_HISTORY`). Drop or disable them.

**Official docs:** [Understanding compute cost](https://docs.snowflake.com/en/user-guide/cost-understanding-compute) · [Resource monitors](https://docs.snowflake.com/en/user-guide/resource-monitors) · [Budgets](https://docs.snowflake.com/en/user-guide/budgets) · [Attributing cost](https://docs.snowflake.com/en/user-guide/cost-attributing) · [Storage costs](https://docs.snowflake.com/en/user-guide/cost-understanding-data-storage) · [Pricing page](https://www.snowflake.com/en/pricing-options/)

---

## I. Security & Access Management

> [`../snowflake.md` §9](../snowflake.md) shows the basic commands (roles, grants, masking). This section covers how to lay out access for a whole account, and the 2025–2026 authentication changes.

### I.1 Access model in one picture

Snowflake mixes two models:
- **Role-based access control (RBAC):** privileges go to roles, and roles go to users or to other roles.
- **Discretionary access control (DAC):** every object has an owner role that can grant on it.

The system roles:

| Role | Use it for | Never use it for |
|---|---|---|
| `ORGADMIN` / `GLOBALORGADMIN` | Accounts in the organization, org-level usage | Daily work |
| `ACCOUNTADMIN` | Billing, monitors, account parameters, break-glass | Owning objects, running pipelines, default role of anyone |
| `SECURITYADMIN` | Grants, network policies, `MANAGE GRANTS` | Creating data objects |
| `USERADMIN` | Creating users and roles | Grants on data |
| `SYSADMIN` | Parent of all custom functional roles; owns warehouses/databases | Being granted directly to people for queries |
| `PUBLIC` | Nothing sensitive (every user has it) | Any grant on production data |

Rules:
- Give `ACCOUNTADMIN` to **at least 2 and few** people, each with MFA.
- Grant every custom role up to `SYSADMIN`, so admins can see and manage the objects.
- **Database roles** (`CREATE DATABASE ROLE`) keep grants inside one database. They travel with replication and sharing, which account roles do not.
- **Managed access schemas** (`WITH MANAGED ACCESS`) stop object owners from granting on their own objects; only the schema owner or `MANAGE GRANTS` can.

### I.2 Access roles vs functional roles

The common pattern has two layers:
1. **Access roles** (usually database roles) hold privileges: `foodrun_prod.marts_read`, `foodrun_prod.marts_write`.
2. **Functional roles** (account roles) match jobs: `FOODRUN_ANALYST`, `FOODRUN_TRANSFORMER`. They are granted the access roles.

Users get functional roles only. To change what analysts can see, you change one grant, not 40 users.

### I.3 FoodRun roles, users and grants

```sql
USE ROLE USERADMIN;
CREATE ROLE IF NOT EXISTS FOODRUN_LOADER;
CREATE ROLE IF NOT EXISTS FOODRUN_TRANSFORMER;
CREATE ROLE IF NOT EXISTS FOODRUN_ANALYST;
CREATE ROLE IF NOT EXISTS FOODRUN_PROD_READ;
GRANT ROLE FOODRUN_LOADER, FOODRUN_TRANSFORMER, FOODRUN_ANALYST, FOODRUN_PROD_READ TO ROLE SYSADMIN;

USE ROLE SYSADMIN;
CREATE DATABASE ROLE IF NOT EXISTS foodrun_prod.raw_write;
CREATE DATABASE ROLE IF NOT EXISTS foodrun_prod.marts_read;
CREATE DATABASE ROLE IF NOT EXISTS foodrun_prod.marts_write;

-- Loader writes raw only
GRANT USAGE ON DATABASE foodrun_prod TO DATABASE ROLE foodrun_prod.raw_write;
GRANT USAGE, CREATE TABLE, CREATE STAGE, CREATE PIPE ON SCHEMA foodrun_prod.raw
      TO DATABASE ROLE foodrun_prod.raw_write;
GRANT INSERT, SELECT ON FUTURE TABLES IN SCHEMA foodrun_prod.raw TO DATABASE ROLE foodrun_prod.raw_write;

-- Readers of marts
GRANT USAGE ON DATABASE foodrun_prod TO DATABASE ROLE foodrun_prod.marts_read;
GRANT USAGE ON SCHEMA foodrun_prod.marts TO DATABASE ROLE foodrun_prod.marts_read;
GRANT SELECT ON ALL TABLES IN SCHEMA foodrun_prod.marts TO DATABASE ROLE foodrun_prod.marts_read;
GRANT SELECT ON FUTURE TABLES IN SCHEMA foodrun_prod.marts TO DATABASE ROLE foodrun_prod.marts_read;
GRANT SELECT ON FUTURE DYNAMIC TABLES IN SCHEMA foodrun_prod.marts TO DATABASE ROLE foodrun_prod.marts_read;

-- Writers of marts (dbt)
GRANT DATABASE ROLE foodrun_prod.marts_read TO DATABASE ROLE foodrun_prod.marts_write;
GRANT USAGE, CREATE TABLE, CREATE VIEW, CREATE DYNAMIC TABLE
      ON SCHEMA foodrun_prod.marts TO DATABASE ROLE foodrun_prod.marts_write;

-- Functional roles get access roles + a warehouse
GRANT DATABASE ROLE foodrun_prod.raw_write   TO ROLE FOODRUN_LOADER;
GRANT DATABASE ROLE foodrun_prod.marts_write TO ROLE FOODRUN_TRANSFORMER;
GRANT DATABASE ROLE foodrun_prod.marts_read  TO ROLE FOODRUN_ANALYST;
GRANT DATABASE ROLE foodrun_prod.marts_read  TO ROLE FOODRUN_PROD_READ;
GRANT USAGE ON WAREHOUSE wh_load      TO ROLE FOODRUN_LOADER;
GRANT USAGE ON WAREHOUSE wh_transform TO ROLE FOODRUN_TRANSFORMER;
GRANT USAGE ON WAREHOUSE wh_bi        TO ROLE FOODRUN_ANALYST;
GRANT USAGE ON WAREHOUSE wh_adhoc     TO ROLE FOODRUN_ANALYST;
GRANT USAGE ON WAREHOUSE wh_api       TO ROLE FOODRUN_PROD_READ;

-- Service users: TYPE = SERVICE, key-pair auth, no password
USE ROLE USERADMIN;
CREATE USER IF NOT EXISTS svc_foodrun_dbt
  TYPE = SERVICE
  DEFAULT_ROLE = FOODRUN_TRANSFORMER
  DEFAULT_WAREHOUSE = wh_transform
  RSA_PUBLIC_KEY = 'MIIBIjANBgkqh...';      -- paste the public key, not the private one
CREATE USER IF NOT EXISTS svc_foodrun_api
  TYPE = SERVICE
  DEFAULT_ROLE = FOODRUN_PROD_READ
  DEFAULT_WAREHOUSE = wh_api
  RSA_PUBLIC_KEY = 'MIIBIjANBgkqh...';

USE ROLE SECURITYADMIN;
GRANT ROLE FOODRUN_TRANSFORMER TO USER svc_foodrun_dbt;
GRANT ROLE FOODRUN_PROD_READ   TO USER svc_foodrun_api;
```

> ⚠️ Danger: `GRANT … ON ALL TABLES` covers only tables that exist now. Without the matching `ON FUTURE TABLES` grant, every new dbt model is invisible to analysts until someone notices. Future grants at schema level override those at database level.

### I.4 Authentication: the MFA and password changes

Snowflake is removing single-factor password sign-in in phases:

| Phase | Dates | Change |
|---|---|---|
| 1 | Sep 2025 – Jan 2026 | MFA required for password sign-in to Snowsight for `TYPE = PERSON` users |
| 2 | May – Jul 2026 | New human users must use MFA; no new `LEGACY_SERVICE` users |
| 3 | Aug – Oct 2026 | Single-factor password sign-in blocked; `LEGACY_SERVICE` users converted to `SERVICE` |

⚠️ VERIFY: the exact month for your account depends on Snowflake's rollout schedule and any exemptions on your contract. Check the deprecation page.

| User TYPE | Who | Allowed authentication |
|---|---|---|
| `PERSON` (or NULL) | Humans | SSO (SAML/OAuth), password + MFA, passkeys/authenticator apps |
| `SERVICE` | Pipelines, apps, BI service accounts | Key-pair, OAuth (client credentials / external OAuth), programmatic access tokens (PATs), workload identity federation. **No passwords** |
| `LEGACY_SERVICE` | Old service accounts still on passwords | Being removed (phase 3) |

What to do now:
1. `SHOW USERS;` and find users with `has_password = true` and no MFA.
2. Move pipelines to `TYPE = SERVICE` with key-pair auth (rotate with `RSA_PUBLIC_KEY_2`).
3. Use **SCIM** from your identity provider (Okta, Entra ID) to create and remove human users.
4. Use **PATs** for tools that can only send a password-style secret. ⚠️ VERIFY: PATs need a network policy on the user by default.
5. Use **workload identity federation** (AWS IAM, Azure managed identity, GCP service account) for code that runs in the cloud, so no long-lived secret exists. ⚠️ VERIFY: feature status per cloud.

```sql
-- Rotate a key with no downtime
ALTER USER svc_foodrun_dbt SET RSA_PUBLIC_KEY_2 = 'MIIBIjANBgkqh...new...';
-- deploy the new private key to the dbt runner, then:
ALTER USER svc_foodrun_dbt UNSET RSA_PUBLIC_KEY;
```

### I.5 Network policies and network rules

- A **network rule** is a list of IPs, VPC endpoint IDs or hosts (schema object).
- A **network policy** groups allowed and blocked rules. It can be applied at **account**, **user** or **security integration** level. The most specific level wins.

```sql
USE ROLE SECURITYADMIN;
CREATE NETWORK RULE foodrun_prod.security.nr_office_vpn
  MODE = INGRESS TYPE = IPV4 VALUE_LIST = ('203.0.113.0/24');
CREATE NETWORK RULE foodrun_prod.security.nr_etl_vpce
  MODE = INGRESS TYPE = AWSVPCEID VALUE_LIST = ('vpce-0abc1234def567890');

CREATE NETWORK POLICY np_foodrun_humans
  ALLOWED_NETWORK_RULE_LIST = ('foodrun_prod.security.nr_office_vpn');
CREATE NETWORK POLICY np_foodrun_services
  ALLOWED_NETWORK_RULE_LIST = ('foodrun_prod.security.nr_etl_vpce');

ALTER USER svc_foodrun_dbt SET NETWORK_POLICY = np_foodrun_services;
-- Test with one user first, then:
-- ALTER ACCOUNT SET NETWORK_POLICY = np_foodrun_humans;
```

> ⚠️ Danger: setting an account-level policy that does not include your own IP locks you out. Apply it to one test user first, and keep a break-glass admin whose user-level policy is known to work.

Private connectivity (AWS PrivateLink, Azure Private Link, GCP Private Service Connect) needs **Business Critical** or higher (D.10).

### I.6 Data protection: masking, row access, tags

| Feature | What it does | Edition |
|---|---|---|
| Dynamic data masking | Masking policy on a column; result depends on `CURRENT_ROLE()` / `IS_ROLE_IN_SESSION()` | Enterprise+ |
| Tag-based masking | Attach the masking policy to a **tag**; every column with that tag is masked | Enterprise+ |
| Row access policy | Filter rows per role/user (e.g. a city manager sees only their city) | Enterprise+ |
| Projection policy | Column can be used in filters but not shown | Enterprise+ |
| Aggregation policy | Only aggregated results allowed (min group size) | Enterprise+ |
| Classification | Finds PII columns and sets system tags | Enterprise+ |
| External tokenization | Calls an external function to detokenize | Enterprise+ |

```sql
-- Tag-based masking for courier phone numbers
CREATE TAG IF NOT EXISTS foodrun_prod.security.pii ALLOWED_VALUES 'phone', 'email', 'address';

CREATE MASKING POLICY IF NOT EXISTS foodrun_prod.security.mask_pii_string AS (val STRING)
RETURNS STRING ->
  CASE WHEN IS_ROLE_IN_SESSION('FOODRUN_PII_READER') THEN val
       ELSE '***MASKED***' END;

ALTER TAG foodrun_prod.security.pii SET MASKING POLICY foodrun_prod.security.mask_pii_string;
ALTER TABLE foodrun_prod.marts.dim_courier MODIFY COLUMN phone
  SET TAG foodrun_prod.security.pii = 'phone';
```

Use `IS_ROLE_IN_SESSION` rather than `CURRENT_ROLE() =`, so the policy also works with role hierarchies and secondary roles.

### I.7 Encryption and key management

- All data is encrypted at rest (AES-256) and in transit (TLS 1.2+). You cannot turn this off.
- **Periodic rekeying** of data older than a year: Enterprise+ (`PERIODIC_DATA_REKEYING = TRUE`).
- **Tri-Secret Secure:** your own key in your cloud's KMS combined with Snowflake's key. If you revoke it, Snowflake can no longer read your data. Business Critical+.

### I.8 Auditing and posture

| Tool | Answers | Notes |
|---|---|---|
| `ACCOUNT_USAGE.LOGIN_HISTORY` | Who signed in, from where, with which method, failures | 1-year retention, about 2 h latency |
| `ACCOUNT_USAGE.ACCESS_HISTORY` | Which columns each query read and wrote; lineage | Enterprise+, about 3 h latency |
| `ACCOUNT_USAGE.GRANTS_TO_ROLES` / `GRANTS_TO_USERS` | Who has what (incl. revoked, with `deleted_on`) | For access reviews (K.4) |
| **Trust Center** | Scanner packages (e.g. CIS benchmark) that flag risky settings: users without MFA, broad grants, missing network policy | ⚠️ VERIFY: which scanner packages are on by default and their serverless cost |
| **Snowflake Horizon** | Umbrella name for governance features (classification, lineage, policies, Trust Center) | Marketing umbrella, not one object |

```sql
-- Who still signs in with a password only (last 30 days)
SELECT user_name, first_authentication_factor, second_authentication_factor,
       COUNT(*) AS logins
FROM snowflake.account_usage.login_history
WHERE event_timestamp >= DATEADD(day, -30, CURRENT_TIMESTAMP())
  AND is_success = 'YES'
  AND first_authentication_factor = 'PASSWORD'
  AND second_authentication_factor IS NULL
GROUP BY 1, 2, 3
ORDER BY logins DESC;
```

```sql
-- Who read the courier phone column this week
SELECT ah.user_name, ah.query_start_time, obj.value:"objectName"::STRING AS object_name
FROM snowflake.account_usage.access_history ah,
     LATERAL FLATTEN(ah.base_objects_accessed) obj,
     LATERAL FLATTEN(obj.value:"columns") col
WHERE ah.query_start_time >= DATEADD(day, -7, CURRENT_TIMESTAMP())
  AND obj.value:"objectName"::STRING = 'FOODRUN_PROD.MARTS.DIM_COURIER'
  AND col.value:"columnName"::STRING = 'PHONE';
```

**Official docs:** [Access control overview](https://docs.snowflake.com/en/user-guide/security-access-control-overview) · [Database roles](https://docs.snowflake.com/en/user-guide/security-access-control-considerations) · [Planning for the deprecation of single-factor passwords](https://docs.snowflake.com/en/user-guide/security-mfa-rollout) · [Key-pair authentication](https://docs.snowflake.com/en/user-guide/key-pair-auth) · [Network policies](https://docs.snowflake.com/en/user-guide/network-policies) · [Column-level security](https://docs.snowflake.com/en/user-guide/security-column-intro) · [Row access policies](https://docs.snowflake.com/en/user-guide/security-row-intro) · [Trust Center](https://docs.snowflake.com/en/user-guide/trust-center/overview) · [Access history](https://docs.snowflake.com/en/user-guide/access-history)

---

## J. Monitoring & Observability

### J.1 Where the numbers live

| Source | Latency | Retention | Use it for |
|---|---|---|---|
| `SNOWFLAKE.ACCOUNT_USAGE` views | 45 min to 3 h (8 h for `QUERY_ATTRIBUTION_HISTORY`) | 1 year | Trends, cost, audits, dashboards |
| `SNOWFLAKE.ORGANIZATION_USAGE` views | Up to about 24 h ⚠️ VERIFY | 1 year | Many accounts in one place |
| `INFORMATION_SCHEMA` table functions (`QUERY_HISTORY()`, `WAREHOUSE_LOAD_HISTORY()`, `TASK_HISTORY()`, `COPY_HISTORY()`) | None (live) | 7 days to 6 months, per function | "What is happening right now" |
| Snowsight **Query Profile** / **Query History** | Live | 14 days in the UI | One slow query |
| Snowsight **Cost Management** | Same as ACCOUNT_USAGE | 1 year | Spend by warehouse, tag, service |
| **Event table** (logs, traces, metrics from UDFs/procedures/Native Apps) | Seconds to minutes | Until you delete | Code-level debugging |

Latency of the views used most in this guide:

| Latency | Views |
|---|---|
| 45 min | `QUERY_HISTORY`, `TASK_HISTORY` |
| 90 min | `TABLE_STORAGE_METRICS` |
| 2 h | `STORAGE_USAGE`, `LOGIN_HISTORY` |
| 3 h | `WAREHOUSE_METERING_HISTORY`, `WAREHOUSE_LOAD_HISTORY`, `WAREHOUSE_EVENTS_HISTORY`, `METERING_DAILY_HISTORY`, `ACCESS_HISTORY`, `AUTOMATIC_CLUSTERING_HISTORY`, `SEARCH_OPTIMIZATION_HISTORY`, `MATERIALIZED_VIEW_REFRESH_HISTORY`, `QUERY_ACCELERATION_HISTORY`, `SERVERLESS_TASK_HISTORY`, `PIPE_USAGE_HISTORY`, `SESSIONS` |
| 8 h | `QUERY_ATTRIBUTION_HISTORY` |

> Alerts that must fire within minutes should read `INFORMATION_SCHEMA` functions, not `ACCOUNT_USAGE`.

Give a monitoring role read access without `ACCOUNTADMIN`:

```sql
USE ROLE ACCOUNTADMIN;
CREATE ROLE IF NOT EXISTS FOODRUN_MONITOR;
GRANT DATABASE ROLE SNOWFLAKE.USAGE_VIEWER      TO ROLE FOODRUN_MONITOR;
GRANT DATABASE ROLE SNOWFLAKE.GOVERNANCE_VIEWER TO ROLE FOODRUN_MONITOR;
GRANT MONITOR ON WAREHOUSE wh_bi TO ROLE FOODRUN_MONITOR;   -- repeat per warehouse
```

### J.2 Live checks (no latency)

```sql
-- Running and queued queries on wh_bi right now
SELECT query_id, user_name, execution_status, warehouse_name,
       DATEDIFF('second', start_time, CURRENT_TIMESTAMP()) AS age_s, LEFT(query_text, 80) AS q
FROM TABLE(foodrun_prod.INFORMATION_SCHEMA.QUERY_HISTORY_BY_WAREHOUSE(
       WAREHOUSE_NAME => 'WH_BI', RESULT_LIMIT => 200))
WHERE execution_status IN ('RUNNING', 'QUEUED', 'BLOCKED')
ORDER BY age_s DESC;

-- Load in 5-minute buckets for the last 2 hours
SELECT start_time, avg_running, avg_queued_load, avg_queued_provisioning, avg_blocked
FROM TABLE(foodrun_prod.INFORMATION_SCHEMA.WAREHOUSE_LOAD_HISTORY(
       DATE_RANGE_START => DATEADD('hour', -2, CURRENT_TIMESTAMP()),
       WAREHOUSE_NAME => 'WH_BI'));
```

### J.3 Event tables and tracing

Logs, spans and metrics from Python/Java/Scala/JavaScript handlers, Snowpark Container Services and Native Apps go to an **event table**. Since 2024 a default event table `SNOWFLAKE.TELEMETRY.EVENTS` exists ⚠️ VERIFY (whether it is active by default in your account).

```sql
ALTER ACCOUNT SET LOG_LEVEL = WARN;           -- or set per database / procedure
ALTER ACCOUNT SET TRACE_LEVEL = ON_EVENT;
ALTER PROCEDURE foodrun_prod.marts.refresh_courier_kpis() SET LOG_LEVEL = INFO;

SELECT timestamp, resource_attributes:"snow.executable.name"::STRING AS proc,
       record:"severity_text"::STRING AS level, value::STRING AS message
FROM SNOWFLAKE.TELEMETRY.EVENTS
WHERE record_type = 'LOG' AND timestamp >= DATEADD('hour', -1, CURRENT_TIMESTAMP())
ORDER BY timestamp DESC;
```

Logging costs serverless credits for ingestion. Keep `LOG_LEVEL` at `WARN` in production and raise it only for one object while you debug.

### J.4 Top 15 metrics

| # | Metric | Source | Healthy | Investigate when |
|---|---|---|---|---|
| 1 | Credits per day, per warehouse | `WAREHOUSE_METERING_HISTORY` | Stable week-to-week | > 25 % jump vs 4-week average |
| 2 | Cloud services ratio | `METERING_DAILY_HISTORY` | < 10 % (free) | Billed cloud services > 0 for days in a row |
| 3 | Idle ratio (billed − attributed) | H.8 query | < 30 % | > 40 % |
| 4 | Queued time (`queued_overload_time`) | `QUERY_HISTORY` | p95 < 5 s on BI | p95 > 30 s |
| 5 | Provisioning queue (`queued_provisioning_time`) | `QUERY_HISTORY` | Near 0 | Repeated seconds after each resume |
| 6 | Remote spill bytes | `QUERY_HISTORY` | 0 | Any recurring remote spill |
| 7 | Pruning ratio (`partitions_scanned / partitions_total`) | `QUERY_HISTORY` | Low on big tables | > 0.8 on tables > 1 TB |
| 8 | Result cache hit rate (`percentage_scanned_from_cache`, reuse) | `QUERY_HISTORY` | High on BI | Drop after a change to dashboards |
| 9 | Failed queries per hour | `QUERY_HISTORY` (`execution_status = 'FAIL'`) | Low, flat | Spike |
| 10 | Task failures | `TASK_HISTORY` | 0 | Any in production |
| 11 | Dynamic table lag vs target | `DYNAMIC_TABLE_REFRESH_HISTORY` | Within `TARGET_LAG` | Behind for > 2 cycles |
| 12 | Pipe / COPY errors | `COPY_HISTORY`, `PIPE_USAGE_HISTORY` | 0 | Any failed file |
| 13 | Storage by type (active / TT / FS / stage) | `STORAGE_USAGE`, `TABLE_STORAGE_METRICS` | TT+FS < active | TT+FS > 2× active |
| 14 | Failed logins / password-only logins | `LOGIN_HISTORY` | 0 password-only | Any after phase 3 (I.4) |
| 15 | Replication lag (secondary vs primary) | `REPLICATION_GROUP_REFRESH_HISTORY` | Within RPO | Older than RPO |

### J.5 Alerts inside Snowflake

An **ALERT** object runs a condition on a schedule (or on new data) and, if it returns rows, runs an action (send email/webhook, insert a row, call a procedure).

```sql
CREATE NOTIFICATION INTEGRATION IF NOT EXISTS foodrun_email_int
  TYPE = EMAIL ENABLED = TRUE ALLOWED_RECIPIENTS = ('data-platform@foodrun.example');

CREATE OR REPLACE ALERT foodrun_prod.marts.alert_bi_queueing
  WAREHOUSE = wh_adhoc
  SCHEDULE = '15 MINUTE'
  IF (EXISTS (
        SELECT 1
        FROM TABLE(foodrun_prod.INFORMATION_SCHEMA.QUERY_HISTORY_BY_WAREHOUSE(
               WAREHOUSE_NAME => 'WH_BI', RESULT_LIMIT => 1000))
        WHERE start_time >= DATEADD('minute', -15, CURRENT_TIMESTAMP())
          AND queued_overload_time > 30000))
  THEN
    CALL SYSTEM$SEND_EMAIL('foodrun_email_int', 'data-platform@foodrun.example',
         'wh_bi queueing', 'Queries waited > 30 s in the last 15 min. Check MAX_CLUSTER_COUNT.');

ALTER ALERT foodrun_prod.marts.alert_bi_queueing RESUME;   -- alerts start suspended
```

An alert that checks every minute keeps its warehouse awake. Run alerts **serverless** (omit `WAREHOUSE`) or on a schedule of 15 minutes or more.

**Official docs:** [Account Usage](https://docs.snowflake.com/en/sql-reference/account-usage) · [Organization Usage](https://docs.snowflake.com/en/sql-reference/organization-usage) · [Information Schema](https://docs.snowflake.com/en/sql-reference/info-schema) · [Event tables](https://docs.snowflake.com/en/developer-guide/logging-tracing/event-table-setting-up) · [Alerts](https://docs.snowflake.com/en/user-guide/alerts) · [Monitor query activity](https://docs.snowflake.com/en/user-guide/ui-snowsight-activity)

---

## K. Maintenance & Administration

Snowflake has no `VACUUM`, `ANALYZE`, index rebuild or patching for you to do. Maintenance here means **changes, cleanup, reviews and upgrades of the things you own**.

### K.1 Schema changes

- DDL is metadata-only for most changes (`ADD COLUMN`, `RENAME`, widening `VARCHAR`). It does not rewrite the table.
- `ALTER TABLE … SWAP WITH` swaps two tables in one metadata step: build the new version beside the old one, then swap.
- Each DDL statement commits any open transaction. Do not mix DDL and DML in one transaction expecting a rollback.
- Use a migration tool (schemachange, dbt, Terraform for account objects; L) so changes are reviewed and repeatable.

### K.2 Zero-copy clones for testing

```sql
-- Full copy of production for a release test, in seconds, no extra storage at first
CREATE DATABASE foodrun_release_test CLONE foodrun_prod;
-- run the migration + dbt build against it, compare row counts, then
DROP DATABASE foodrun_release_test;
```

Clones only cost storage for the micro-partitions that change after cloning. Old clones of churny tables keep old partitions alive (H.8). Grants on the source are **not** copied for a database/schema clone unless you use `COPY GRANTS` at table level ⚠️ VERIFY (child objects keep their grants inside a cloned container).

### K.3 Behavior change releases (BCR)

Snowflake ships behaviour changes in **bundles**. Each bundle is disabled by default for a while, then enabled by default, then permanent.

```sql
-- Check whether a bundle is on (bundle names look like '2026_07')
SELECT SYSTEM$BEHAVIOR_CHANGE_BUNDLE_STATUS('2026_07');
-- Test it early in a dev account
SELECT SYSTEM$ENABLE_BEHAVIOR_CHANGE_BUNDLE('2026_07');
-- Opt out for a short time if something breaks (only while the bundle allows it)
SELECT SYSTEM$DISABLE_BEHAVIOR_CHANGE_BUNDLE('2026_07');
```

⚠️ VERIFY: the current bundle name. Read the [behavior change log](https://docs.snowflake.com/en/release-notes/behavior-change-log) each month.

### K.4 Access reviews

```sql
-- Who holds ACCOUNTADMIN or SECURITYADMIN
SELECT grantee_name AS user_name, role, created_on
FROM snowflake.account_usage.grants_to_users
WHERE role IN ('ACCOUNTADMIN', 'SECURITYADMIN') AND deleted_on IS NULL;

-- Users who have not signed in for 90 days
SELECT name, type, last_success_login, disabled
FROM snowflake.account_usage.users
WHERE deleted_on IS NULL
  AND (last_success_login IS NULL OR last_success_login < DATEADD(day, -90, CURRENT_TIMESTAMP()));
```

### K.5 Clients and drivers

- Keep drivers (JDBC, ODBC, Python connector, Go, .NET, Node.js) within Snowflake's support window. Very old versions lose support and may stop connecting ⚠️ VERIFY (the client support policy page lists minimum versions).
- Move scripts from **SnowSQL** to the **Snowflake CLI** (`snow`), which is where new features go (B.3).
- Pin the driver version in `requirements.txt` / `pom.xml` and upgrade on purpose, after testing on the dev account.

### K.6 Maintenance schedule

| When | Task | How |
|---|---|---|
| Daily | Check failed tasks, pipes, dynamic tables | J.4 metrics 10–12 / ALERT objects |
| Daily | Credit spend vs yesterday | `WAREHOUSE_METERING_HISTORY`, Snowsight Cost Management |
| Weekly | Top 20 expensive queries | H.8 "most expensive repeated queries" |
| Weekly | Queueing and spill per warehouse | J.4 metrics 4–6 |
| Monthly | **Waste Hunt** (all of H.8) | H.8 |
| Monthly | BCR bundle status and behaviour change log | K.3 |
| Monthly | Resource monitor and budget thresholds still match the plan | `SHOW RESOURCE MONITORS`, budgets UI |
| Quarterly | Access review: admins, stale users, password-only logins | K.4, I.8 |
| Quarterly | Rotate service user keys / PATs | I.4 |
| Quarterly | DR failover test (if you use failover groups) | G.6 |
| Quarterly | Driver and CLI versions | K.5 |
| Yearly | Edition fit (are Enterprise/BC features really used?) | Compare with the A.8 edition table |

**Official docs:** [ALTER TABLE … SWAP WITH](https://docs.snowflake.com/en/sql-reference/sql/alter-table) · [Cloning considerations](https://docs.snowflake.com/en/user-guide/object-clone) · [Behavior change management](https://docs.snowflake.com/en/release-notes/intro-bcr-releases) · [Client support policy](https://docs.snowflake.com/en/release-notes/requirements) · [Snowflake CLI](https://docs.snowflake.com/en/developer-guide/snowflake-cli/index)

---

## L. Extensions, Plugins & Ecosystem

Snowflake has no extensions to install into the engine. The "ecosystem" is first-party platform features plus clients and tools around them.

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| Snowpark (Python/Java/Scala) | Compute API | DataFrame API and UDFs/procedures that run inside warehouses | `pip install snowflake-snowpark-python` | Apache-2.0 (client) | Python versions listed in the docs ⚠️ VERIFY | Snowflake |
| Snowflake Python connector | Driver | DB-API driver; base for SQLAlchemy and dbt | `pip install snowflake-connector-python` | Apache-2.0 | Python 3.9+ ⚠️ VERIFY | Snowflake |
| JDBC / ODBC / Go / .NET / Node.js drivers | Driver | Apps and BI tools | Maven, ODBC installer, `go get`, NuGet, npm | Apache-2.0 (most) | Client support policy (K.5) | Snowflake |
| Snowflake CLI (`snow`) | CLI | SQL, Snowpark, Streamlit and Native App deployment; replaces SnowSQL | `pip install snowflake-cli` or `brew` ⚠️ VERIFY tap name | Apache-2.0 | All editions | Snowflake |
| SnowSQL | CLI (legacy) | Old SQL shell | Installer | Proprietary | Maintenance only ⚠️ VERIFY end-of-support date | Snowflake |
| Streamlit in Snowflake | App framework | Data apps that run inside the account, with its RBAC | Snowsight / `snow streamlit deploy` | Platform feature | Commercial regions ⚠️ VERIFY | Snowflake |
| Snowflake Cortex (AI/ML functions, Cortex Search, Cortex Analyst) | AI | LLM functions in SQL, search, text-to-SQL | Built in | Platform feature (serverless credits) | Region-dependent model availability | Snowflake |
| Snowpark Container Services | Compute | Run containers (APIs, GPUs) next to data | Built in (compute pools) | Platform feature | Region-dependent ⚠️ VERIFY | Snowflake |
| Native App Framework | Distribution | Package code + data as an app for other accounts | `snow app` | Platform feature | Provider/consumer accounts | Snowflake |
| Snowflake Marketplace | Data sharing | Buy/get third-party data and apps | Snowsight | Per listing | Cross-region via auto-fulfilment | Snowflake + providers |
| Snowpipe / Snowpipe Streaming | Ingestion | File auto-ingest; row-level streaming (SDK) | Built in; Java/Python SDK | Platform feature; SDK Apache-2.0 | All editions | Snowflake |
| Snowflake Connector for Kafka | Ingestion | Kafka topics → tables (Snowpipe or Streaming) | Kafka Connect plugin (Maven/Confluent Hub) | Apache-2.0 | Kafka Connect 2.x/3.x ⚠️ VERIFY | Snowflake |
| Openflow | Ingestion | Managed connectors (based on Apache NiFi) for SaaS/DB sources | Snowsight | Platform feature | ⚠️ VERIFY GA scope and deployment options | Snowflake |
| dbt (Core / Cloud) + dbt-snowflake | Transformation | SQL models, tests, docs | `pip install dbt-snowflake` | Apache-2.0 (Core) | Current dbt versions | dbt Labs |
| dbt Projects on Snowflake | Transformation | Run dbt inside Snowflake | Built in | Platform feature | ⚠️ VERIFY GA status | Snowflake |
| Terraform provider `snowflakedb/snowflake` | IaC | Warehouses, roles, grants, users as code | `terraform init` | MIT | v2.x ⚠️ VERIFY | Snowflake (community start) |
| schemachange | Migrations | Versioned SQL migration scripts | `pip install schemachange` | Apache-2.0 | Python 3 | Snowflake Labs (community) |
| Apache Iceberg tables + Snowflake Open Catalog | Open table format | Iceberg tables readable by Spark/Trino; Polaris-based catalog | Built in / Open Catalog account | Apache-2.0 (Polaris) | Iceberg spec v2 ⚠️ VERIFY v3 | Snowflake + Apache |
| Spark connector | Integration | Read/write Snowflake from Spark | Maven `spark-snowflake` | Apache-2.0 | Spark 3.x ⚠️ VERIFY | Snowflake |

Pick from first-party features first (they share RBAC, billing and monitoring). Add a third-party tool only when it fills a real gap, and put its credits in a budget (H.2).

**Official docs:** [Snowpark](https://docs.snowflake.com/en/developer-guide/snowpark/index) · [Drivers](https://docs.snowflake.com/en/developer-guide/drivers) · [Snowflake CLI](https://docs.snowflake.com/en/developer-guide/snowflake-cli/index) · [Streamlit in Snowflake](https://docs.snowflake.com/en/developer-guide/streamlit/about-streamlit) · [Cortex](https://docs.snowflake.com/en/guides-overview-ai-features) · [Kafka connector](https://docs.snowflake.com/en/user-guide/kafka-connector) · [Openflow](https://docs.snowflake.com/en/user-guide/data-integration/openflow/about) · [Terraform provider](https://registry.terraform.io/providers/snowflakedb/snowflake/latest/docs)

---

## M. Workload Profiles (Production-Ready Configurations)

Each profile shows warehouse settings. These are **starting points validated with load testing**: run your real queries, watch J.4 metrics for a week, then adjust. Credit amounts in monitors are examples, not advice; set them from your own budget.

### M.1 Local dev

**Assumptions:** 1–3 engineers, small samples or clones, no SLA, a separate dev account or database.

```sql
CREATE WAREHOUSE IF NOT EXISTS wh_dev
  WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 60 AUTO_RESUME = TRUE
  INITIALLY_SUSPENDED = TRUE
  STATEMENT_TIMEOUT_IN_SECONDS = 900;
CREATE DATABASE IF NOT EXISTS foodrun_dev CLONE foodrun_prod;   -- or a sampled copy
ALTER DATABASE foodrun_dev SET DATA_RETENTION_TIME_IN_DAYS = 0;
CREATE OR REPLACE RESOURCE MONITOR rm_dev_daily WITH CREDIT_QUOTA = 5 FREQUENCY = DAILY
  START_TIMESTAMP = IMMEDIATELY TRIGGERS ON 100 PERCENT DO SUSPEND_IMMEDIATE;
ALTER WAREHOUSE wh_dev SET RESOURCE_MONITOR = rm_dev_daily;
```

**What changed:** smallest size, 15-minute timeout, no Time Travel, hard daily cap.
**Trade-offs:** large test queries are slow; a clone of prod holds real PII, so apply the same masking policies or use synthetic data.

### M.2 Small prod

**Assumptions:** one team, < 1 TB, nightly batch + a few dashboards, Standard or Enterprise edition.

```sql
CREATE WAREHOUSE IF NOT EXISTS wh_load      WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 60
  STATEMENT_TIMEOUT_IN_SECONDS = 3600;
CREATE WAREHOUSE IF NOT EXISTS wh_transform WAREHOUSE_SIZE = SMALL  AUTO_SUSPEND = 60
  STATEMENT_TIMEOUT_IN_SECONDS = 7200;
CREATE WAREHOUSE IF NOT EXISTS wh_bi        WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 300
  STATEMENT_TIMEOUT_IN_SECONDS = 600 STATEMENT_QUEUED_TIMEOUT_IN_SECONDS = 120;
ALTER DATABASE foodrun_prod SET DATA_RETENTION_TIME_IN_DAYS = 1;
```

**What changed vs dev:** three warehouses (load / transform / BI) for isolation and attribution; account monitor `rm_foodrun_monthly` (H.2).
**Trade-offs:** no multi-cluster on Standard edition, so busy mornings queue on `wh_bi`.

### M.3 Medium prod

**Assumptions:** several teams, 1–50 TB, hourly loads, 20–100 BI users, Enterprise edition.

```sql
ALTER WAREHOUSE wh_transform SET WAREHOUSE_SIZE = MEDIUM RESOURCE_CONSTRAINT = STANDARD_GEN_2
  MAX_CONCURRENCY_LEVEL = 4;
ALTER WAREHOUSE wh_bi SET WAREHOUSE_SIZE = SMALL MIN_CLUSTER_COUNT = 1 MAX_CLUSTER_COUNT = 4
  SCALING_POLICY = STANDARD AUTO_SUSPEND = 300;
ALTER WAREHOUSE wh_adhoc SET WAREHOUSE_SIZE = XSMALL ENABLE_QUERY_ACCELERATION = TRUE
  QUERY_ACCELERATION_MAX_SCALE_FACTOR = 4 STATEMENT_TIMEOUT_IN_SECONDS = 1800;
ALTER DATABASE foodrun_prod SET DATA_RETENTION_TIME_IN_DAYS = 7;
ALTER SCHEMA foodrun_prod.staging SET DATA_RETENTION_TIME_IN_DAYS = 0;  -- transient schema
```

**What changed:** Gen2 for the heavy dbt jobs, multi-cluster BI, QAS for unpredictable ad-hoc scans, budgets for serverless, query tags per team.
**Trade-offs:** multi-cluster and QAS can raise spend quickly; caps (`MAX_CLUSTER_COUNT`, scale factor) and monitors are what keep it bounded.

### M.4 High-throughput ingestion

**Assumptions:** continuous events (orders, courier GPS) from Kafka, seconds-to-minutes freshness.

```sql
-- Prefer Snowpipe Streaming (Kafka connector) for rows, Snowpipe for files: no warehouse to size.
CREATE PIPE IF NOT EXISTS foodrun_prod.raw.pipe_deliveries AUTO_INGEST = TRUE AS
  COPY INTO foodrun_prod.raw.deliveries
  FROM @foodrun_prod.raw.stg_s3_deliveries
  FILE_FORMAT = (TYPE = PARQUET) MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE;

CREATE OR REPLACE DYNAMIC TABLE foodrun_prod.marts.dt_courier_daily
  TARGET_LAG = '5 minutes' WAREHOUSE = wh_transform REFRESH_MODE = INCREMENTAL AS
  SELECT courier_id, DATE(delivered_at) AS d, COUNT(*) AS deliveries
  FROM foodrun_prod.raw.deliveries GROUP BY 1, 2;
```

**What changed:** serverless ingest instead of a warehouse polling with `COPY`; files sized 100–250 MB compressed; incremental dynamic tables downstream.
**Trade-offs:** a very short `TARGET_LAG` keeps `wh_transform` awake all day. Ask what freshness the business needs; 5 minutes vs 1 hour is a big cost difference.

### M.5 Read-heavy (BI / dashboards / embedded analytics)

**Assumptions:** hundreds of users, the same dashboards many times a day, p95 under a few seconds.

```sql
ALTER WAREHOUSE wh_bi SET WAREHOUSE_SIZE = SMALL MIN_CLUSTER_COUNT = 2 MAX_CLUSTER_COUNT = 6
  SCALING_POLICY = STANDARD AUTO_SUSPEND = 600;
ALTER TABLE foodrun_prod.marts.fct_orders CLUSTER BY (order_date, city_id);
ALTER TABLE foodrun_prod.marts.dim_restaurant ADD SEARCH OPTIMIZATION ON EQUALITY(restaurant_id);
```

**What changed:** a warm minimum of 2 clusters at peak (lower outside peak with a scheduled task), longer suspend to keep the local disk cache, pre-aggregated marts, clustering on dashboard filters.
**Trade-offs:** `MIN_CLUSTER_COUNT = 2` bills two clusters whenever the warehouse runs. Interactive warehouses/tables (E.9) may suit sub-second APIs better ⚠️ VERIFY.

### M.6 Write-heavy / OLTP: Snowflake is not an OLTP database

Say it plainly: **standard Snowflake tables are not for OLTP.** They are column-oriented, stored in immutable micro-partitions, and every single-row `UPDATE` rewrites a whole micro-partition. Expect hundreds of milliseconds to seconds per statement, table-level write locks for concurrent DML on the same table (limit of about 20 waiting DML statements per table ⚠️ VERIFY), and no unique/foreign-key enforcement.

**What to use instead for the FoodRun order-taking app:**
- An OLTP database (PostgreSQL, Aurora, Cloud SQL, Azure SQL, or Snowflake Postgres ⚠️ VERIFY GA status and regions) as the system of record.
- CDC into Snowflake (Openflow, Kafka + Debezium, or a vendor tool) for analytics.

**Hybrid tables** (Unistore) are Snowflake's row-store option for light transactional work next to analytics:

| Topic | Hybrid tables |
|---|---|
| Availability | GA in commercial AWS and Azure regions ⚠️ VERIFY GCP; not in SnowGov or trial accounts |
| Good for | Small lookups by primary key, app state, a few thousand writes per second, joining fresh rows with analytic tables |
| Enforced | `PRIMARY KEY` (required), `UNIQUE`, `FOREIGN KEY`; row-level locking |
| Limits | About 2 TB active row-store data per database; about 16,000 operations/s per database at 80/20 read/write ⚠️ VERIFY (quota may be raised by support); 200 databases with hybrid tables per account |
| Not supported | Clustering keys, data sharing, dynamic tables, Fail-safe, materialized views, QAS, replication, search optimization, Snowpipe, `UNDROP`, streams, transient/temporary tables, result cache |
| Time Travel | `AT(TIMESTAMP => …)` only |
| Transactions | Must stay within one database |
| Cost | Compute (warehouse) + row-store storage + request charges; budgets do not track them (H.2) |

```sql
CREATE SCHEMA IF NOT EXISTS foodrun_prod.app;
CREATE HYBRID TABLE IF NOT EXISTS foodrun_prod.app.order_state (
  order_id      NUMBER PRIMARY KEY,
  status        VARCHAR(20) NOT NULL,
  courier_id    NUMBER,
  updated_at    TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
  INDEX idx_courier (courier_id)
);
CREATE WAREHOUSE IF NOT EXISTS wh_api WAREHOUSE_SIZE = XSMALL MIN_CLUSTER_COUNT = 1
  MAX_CLUSTER_COUNT = 3 AUTO_SUSPEND = 300 STATEMENT_TIMEOUT_IN_SECONDS = 30;
```

**For write-heavy analytics** (not OLTP): batch writes (`COPY`, `INSERT … SELECT`, `MERGE` once per batch), never row-by-row loops; one writer per table at a time; Gen2 for `MERGE`/`UPDATE`-heavy dbt models.
**Trade-offs:** hybrid tables add features you cannot use elsewhere (DR replication is missing, G.4). If the app's uptime matters, keep the system of record outside Snowflake.

### M.7 Analytics / data science

**Assumptions:** large scans, feature engineering, model training with Snowpark.

```sql
CREATE WAREHOUSE IF NOT EXISTS wh_ds_train
  WAREHOUSE_SIZE = MEDIUM WAREHOUSE_TYPE = 'SNOWPARK-OPTIMIZED'
  RESOURCE_CONSTRAINT = MEMORY_16X AUTO_SUSPEND = 60 INITIALLY_SUSPENDED = TRUE
  STATEMENT_TIMEOUT_IN_SECONDS = 14400;
CREATE ADAPTIVE WAREHOUSE IF NOT EXISTS wh_analysts
  MAX_QUERY_PERFORMANCE_LEVEL = LARGE QUERY_THROUGHPUT_MULTIPLIER = 2;   -- see C.1; Enterprise, select regions
```

**What changed:** Snowpark-optimized memory for training; adaptive warehouse for mixed analyst queries; longer timeout for training only.
**Trade-offs:** Snowpark-optimized warehouses cost more per hour and only pay off when memory is the limit; check spill (J.4 #6) first.

### M.8 Profile summary

| Profile | Warehouse(s) | Size | Clusters | AUTO_SUSPEND | Statement timeout | Retention | Key extra |
|---|---|---|---|---|---|---|---|
| Local dev | `wh_dev` | XSMALL | 1 | 60 | 900 | 0 | Daily monitor, hard stop |
| Small prod | load / transform / bi | XS / S / XS | 1 | 60 / 60 / 300 | 1–2 h / 600 | 1 | Account monitor |
| Medium prod | + adhoc | XS–M (Gen2) | BI 1–4 | 60–300 | 600–7200 | 7 (staging 0) | QAS, budgets, tags |
| High-throughput | Snowpipe(+Streaming), `wh_transform` | serverless + M | 1 | 60 | 7200 | 1–7 | Dynamic tables, file sizing |
| Read-heavy | `wh_bi` | S | 2–6 | 600 | 600 | 7 | Clustering, SOS, pre-aggregates |
| Write-heavy / OLTP | external OLTP + CDC; hybrid tables + `wh_api` | XS | 1–3 | 300 | 30 | n/a | Not OLTP — see M.6 |
| Analytics / DS | `wh_ds_train`, `wh_analysts` | M (MEM 16X) / adaptive | 1 | 60 | 4 h | 7 | Snowpark-optimized |

**Official docs:** [Warehouse considerations](https://docs.snowflake.com/en/user-guide/warehouses-considerations) · [Multi-cluster warehouses](https://docs.snowflake.com/en/user-guide/warehouses-multicluster) · [Snowpark-optimized warehouses](https://docs.snowflake.com/en/user-guide/warehouses-snowpark-optimized) · [Hybrid tables](https://docs.snowflake.com/en/user-guide/tables-hybrid) · [Hybrid table limitations](https://docs.snowflake.com/en/user-guide/tables-hybrid-limitations) · [Snowpipe Streaming](https://docs.snowflake.com/en/user-guide/snowpipe-streaming/data-load-snowpipe-streaming-overview)

---

## N. Troubleshooting & Anti-Patterns

Each issue follows **Symptom → Diagnose → Root causes → Fix → Prevent**. Several classic database problems do not exist in Snowflake as such; for those, the closest Snowflake concern is covered instead.

### N.1 Connection exhaustion

*Not applicable as such: Snowflake has no server-side connection limit you tune.* **Equivalent concern: queueing and session/login throttling.**
- **Symptom:** dashboards spin; queries show `QUEUED`; drivers report login throttling or "too many sessions" ⚠️ VERIFY exact error text.
- **Diagnose:** `queued_overload_time` in `QUERY_HISTORY`; J.2 live load; logins per minute in `LOGIN_HISTORY`.
- **Root causes:** one warehouse for everything; `MAX_CLUSTER_COUNT = 1`; apps that open a new session per query.
- **Fix:** multi-cluster or adaptive for BI; split workloads; reuse sessions with a pool (D.5).
- **Prevent:** `STATEMENT_QUEUED_TIMEOUT_IN_SECONDS`; alert on queueing (J.5).

### N.2 High CPU

*Not visible as such.* **Equivalent concern: a warehouse that is always busy.**
- **Symptom:** warehouse never suspends; `avg_running` near the concurrency limit all day.
- **Diagnose:** `WAREHOUSE_LOAD_HISTORY`; top queries by `credits_attributed_compute`.
- **Root causes:** heavy queries scheduled at once; full scans from missing filters; tasks or alerts every minute.
- **Fix:** tune the top queries (F); spread schedules; size up only if spill appears.
- **Prevent:** Waste Hunt monthly (H.8); per-warehouse monitors.

### N.3 High memory

**Equivalent concern: spilling.**
- **Symptom:** queries slow down sharply; Query Profile shows "Bytes spilled to remote storage".
- **Diagnose:** `bytes_spilled_to_local_storage`, `bytes_spilled_to_remote_storage` in `QUERY_HISTORY`.
- **Root causes:** huge joins or `GROUP BY` on many distinct keys; exploding joins (missing join key); warehouse too small; Python UDFs holding data in memory.
- **Fix:** fix the join; filter earlier; size up one step; Snowpark-optimized for ML.
- **Prevent:** alert on remote spill (J.4 #6).

### N.4 Disk saturation

*Not applicable: storage is elastic.* **Equivalent concern: storage cost growth.**
- **Symptom:** storage bill rises while row counts don't.
- **Diagnose:** `TABLE_STORAGE_METRICS` (Time Travel, Fail-safe, clone bytes); `STAGE_STORAGE_USAGE_HISTORY`.
- **Root causes:** churny permanent tables with long retention; forgotten clones; files left in stages.
- **Fix:** transient tables, lower retention, drop clones, `PURGE`/`REMOVE` stage files (H.5).
- **Prevent:** retention defaults per schema; Waste Hunt.

### N.5 Slow queries

- **Symptom:** a query or dashboard got slower or was always slow.
- **Diagnose:** Query Profile: most expensive operator, pruning (`partitions_scanned` vs `partitions_total`), spill, queueing, compile time. Compare with an earlier run by `query_parameterized_hash`.
- **Root causes:** poor pruning (functions on filter columns, wrong clustering); exploding joins; `SELECT *` on wide tables; queueing (not execution); large `IN` lists; UDFs per row.
- **Fix:** filter on clustered columns directly; clustering key or SOS (F.4, E.5); pre-aggregate with dynamic tables; QAS for scan-heavy outliers.
- **Prevent:** review new dbt models with Query Profile; weekly top-20 (K.6).

### N.6 Lock contention

- **Symptom:** DML waits; `execution_status = 'BLOCKED'`; errors about a statement waiting too long for a lock.
- **Diagnose:** `SHOW LOCKS IN ACCOUNT;` `SHOW TRANSACTIONS;` `blocked_time` / `transaction_blocked_time` in `QUERY_HISTORY`.
- **Root causes:** two jobs running `MERGE`/`UPDATE`/`DELETE` on the same table; open explicit transactions left by a client; row-by-row DML loops.
- **Fix:** `SELECT SYSTEM$ABORT_TRANSACTION(<txn_id>);` serialise writers per table (one task graph); batch DML.
- **Prevent:** `LOCK_TIMEOUT` (default 43200 s) lowered for apps; `TRANSACTION_ABORT_ON_ERROR`; `AUTOCOMMIT` on.

### N.7 Replication lag

- **Symptom:** the secondary account is older than the RPO.
- **Diagnose:** `REPLICATION_GROUP_REFRESH_HISTORY` (phase, duration); `SHOW REPLICATION GROUPS;` (`next_scheduled_refresh`, `replication_schedule`).
- **Root causes:** refresh interval longer than RPO; huge daily rewrites (churn replicates in full); many objects in one group.
- **Fix:** shorter `REPLICATION_SCHEDULE`; split groups by criticality; reduce churn (incremental models).
- **Prevent:** alert on lag (J.4 #15); quarterly DR test (G.6).

### N.8 Cache misses

- **Symptom:** the same dashboard query costs credits every time.
- **Diagnose:** `QUERY_HISTORY`: no result reuse; `percentage_scanned_from_cache` low after each resume.
- **Root causes:** non-deterministic functions (`CURRENT_TIMESTAMP()`, `RANDOM()`), different query text, base data changed, `USE_CACHED_RESULT = FALSE`, very short `AUTO_SUSPEND` on BI (drops the local disk cache).
- **Fix:** deterministic SQL from BI tools; round time filters to the day; `AUTO_SUSPEND` 300–600 on BI only.
- **Prevent:** BI query templates reviewed for cache use (E.2, E.3).

### N.9 Connection leaks

- **Symptom:** many open sessions; idle warehouses kept awake by `SELECT 1` keep-alives.
- **Diagnose:** `SESSIONS` and `LOGIN_HISTORY` per client and user (D.8); `CLIENT_SESSION_KEEP_ALIVE` in client configs.
- **Root causes:** apps that never close connections; heartbeats in pools; notebooks left open.
- **Fix:** close sessions; pool with a max size and idle timeout; heartbeats only where needed.
- **Prevent:** session policies (`SESSION_IDLE_TIMEOUT_MINS`) for humans; review client settings at onboarding.

### N.10 Excessive indexing

*Not applicable: standard tables have no indexes.* **Equivalent concern: too many clustering keys, SOS paths and MVs.**
- **Symptom:** serverless credits grow; `AUTOMATIC_CLUSTERING_HISTORY`, `SEARCH_OPTIMIZATION_HISTORY` dominate spend.
- **Diagnose:** H.8 "serverless features nobody uses"; `ACCESS_HISTORY` reads per table.
- **Root causes:** SOS added "just in case"; clustering on high-churn tables; MVs on frequently updated tables.
- **Fix:** drop unused SOS/MVs; `SUSPEND RECLUSTER`; replace MVs with dynamic tables at a longer lag.
- **Prevent:** every new SOS/clustering key needs a measured query it speeds up.

### N.11 Poor partitioning

**Equivalent concern: poor micro-partition clustering.**
- **Symptom:** `partitions_scanned` ≈ `partitions_total` for date-filtered queries.
- **Diagnose:** `SELECT SYSTEM$CLUSTERING_INFORMATION('foodrun_prod.marts.fct_orders', '(order_date)');` look at `average_depth`.
- **Root causes:** data loaded out of order; filters wrapped in functions; clustering key with very high cardinality (raw timestamps).
- **Fix:** `CLUSTER BY (order_date, city_id)` (low-to-high cardinality); load in date order; filter on the raw column.
- **Prevent:** clustering keys only on large (multi-TB) tables with a stable filter pattern (F.4).

### N.12 Unnecessary background jobs

- **Symptom:** credits at night or weekends with no users.
- **Diagnose:** `WAREHOUSE_METERING_HISTORY` by hour; `TASK_HISTORY`, `SERVERLESS_TASK_HISTORY`, `ALERT_HISTORY`, dynamic table refreshes.
- **Root causes:** tasks every minute with no new data; alerts on a warehouse; dynamic tables with a short `TARGET_LAG` nobody needs; forgotten Trust Center scanners.
- **Fix:** `WHEN SYSTEM$STREAM_HAS_DATA()`; longer schedules; suspend unused tasks/DTs (`ALTER … SUSPEND`).
- **Prevent:** owner and purpose tag on every scheduled object.

### N.13 Snowflake-specific: credits spike after a "harmless" change

- **Symptom:** daily credits double overnight.
- **Diagnose:** compare `WAREHOUSE_METERING_HISTORY` per warehouse and `METERING_DAILY_HISTORY` per service type before/after.
- **Root causes:** `AUTO_SUSPEND` set to 0/NULL; `MIN_CLUSTER_COUNT` raised; size raised for a test and never lowered; QAS scale factor 0 (no cap); new SOS on a big table.
- **Fix:** revert; add the change to a Terraform-managed config.
- **Prevent:** warehouses only via IaC (B.4); monitors with `NOTIFY` at 50/75 %.

### N.14 Snowflake-specific: cloud services billed above 10 %

- **Symptom:** `credits_used_cloud_services` > `credits_adjustment_cloud_services` most days.
- **Diagnose:** `QUERY_HISTORY` grouped by `query_type` with `credits_used_cloud_services`.
- **Root causes:** very many tiny queries (`SHOW`, `DESCRIBE`, metadata polling by tools); complex query compile; `COPY` over stages with millions of files.
- **Fix:** batch tiny queries; reduce BI tool metadata refresh; organise stage paths by date and use them in `COPY`.
- **Prevent:** watch J.4 #2.

### N.15 Snowflake-specific: service users locked out by MFA/password changes

- **Symptom:** a pipeline fails to log in after a rollout phase (I.4).
- **Diagnose:** `LOGIN_HISTORY` (`error_message`, `first_authentication_factor`); `SHOW USERS` (`type`, `has_password`).
- **Root causes:** pipeline still on a password; user `TYPE` = `PERSON` or `LEGACY_SERVICE`.
- **Fix:** `ALTER USER … SET TYPE = SERVICE`, key-pair or OAuth/PAT/workload identity.
- **Prevent:** inventory of service users; key rotation on a schedule (K.6).

### N.16 Snowflake-specific: dynamic table or task graph falls behind

- **Symptom:** marts are stale; `DYNAMIC_TABLE_REFRESH_HISTORY` shows refreshes longer than `TARGET_LAG` or `FULL` refreshes when you expected `INCREMENTAL`.
- **Diagnose:** `SHOW DYNAMIC TABLES` (`refresh_mode`, `refresh_mode_reason`); refresh history; warehouse queueing.
- **Root causes:** non-incremental constructs in the query; upstream DT with a longer lag; shared, busy warehouse.
- **Fix:** rewrite for incremental refresh (F.7); give DTs their own warehouse; set `TARGET_LAG = DOWNSTREAM` on intermediate DTs.
- **Prevent:** check `refresh_mode` when each DT is created.

### N.17 Anti-patterns

| Anti-pattern | Why it hurts | Do this instead |
|---|---|---|
| One big warehouse for everyone | No isolation, no cost attribution, always awake | One warehouse per workload (B.5) |
| `AUTO_SUSPEND` 0/NULL or 3600 "to keep it warm" | Pays for idle hours | 60 s (300–600 for BI) |
| Sizing up to fix queueing | Bigger ≠ more concurrency for small queries | Multi-cluster / adaptive |
| Using Snowflake as the OLTP store for the app | Slow single-row DML, locks, no enforced keys on standard tables | External OLTP + CDC, or hybrid tables within limits (M.6) |
| Row-by-row `INSERT`/`UPDATE` loops | Each statement rewrites micro-partitions | Batch `COPY`/`MERGE` |
| Permanent tables for staging | Fail-safe + Time Travel on throwaway data | Transient schema, retention 0 |
| `SELECT *` on wide tables in dashboards | Reads every column file | Select needed columns |
| SOS / clustering "just in case" | Serverless credits forever | Add only with a measured win |
| Password service users | Blocked by the MFA rollout | `TYPE = SERVICE` + key-pair / OAuth |
| Granting to `PUBLIC` or using `ACCOUNTADMIN` daily | Over-privilege, no audit trail per role | Functional + access roles (I.2) |
| Resource monitor with `SUSPEND_IMMEDIATE` on the pipeline warehouse | Half-finished loads | Notify + budget on pipelines; hard stop on ad-hoc |
| Monitoring alerts from `ACCOUNT_USAGE` for real-time issues | 45 min – 3 h late | `INFORMATION_SCHEMA` functions (J.2) |

**Official docs:** [Query Profile](https://docs.snowflake.com/en/user-guide/ui-snowsight-activity) · [Transactions and locking](https://docs.snowflake.com/en/sql-reference/transactions) · [Clustering information](https://docs.snowflake.com/en/sql-reference/functions/system_clustering_information) · [Dynamic table refresh](https://docs.snowflake.com/en/user-guide/dynamic-tables-refresh) · [Exploring compute cost](https://docs.snowflake.com/en/user-guide/cost-exploring-compute)

---

## O. Quick Reference & Checklists

### O.1 Admin commands you will type every week

```sql
-- Who am I, where am I
SELECT CURRENT_ACCOUNT(), CURRENT_REGION(), CURRENT_ROLE(), CURRENT_WAREHOUSE(), CURRENT_VERSION();

-- Warehouses
SHOW WAREHOUSES;
ALTER WAREHOUSE wh_adhoc SET WAREHOUSE_SIZE = 'SMALL' AUTO_SUSPEND = 60;
ALTER WAREHOUSE wh_adhoc SUSPEND;
ALTER WAREHOUSE wh_bi SET MIN_CLUSTER_COUNT = 1 MAX_CLUSTER_COUNT = 3 SCALING_POLICY = 'STANDARD';

-- Running and recent queries
SELECT query_id, user_name, warehouse_name, execution_status, total_elapsed_time/1000 AS secs
FROM TABLE(foodrun_prod.INFORMATION_SCHEMA.QUERY_HISTORY(RESULT_LIMIT => 50))
ORDER BY start_time DESC;
SELECT SYSTEM$CANCEL_QUERY('<query_id>');
ALTER USER svc_foodrun_dbt ABORT ALL QUERIES;

-- Locks and transactions
SHOW LOCKS IN ACCOUNT;
SHOW TRANSACTIONS IN ACCOUNT;
SELECT SYSTEM$ABORT_TRANSACTION(<transaction_id>);

-- Objects and storage
SHOW TABLES IN SCHEMA foodrun_prod.marts;
SELECT SYSTEM$CLUSTERING_INFORMATION('foodrun_prod.marts.fct_orders', '(order_date)');
UNDROP TABLE foodrun_prod.marts.fct_orders;
CREATE TABLE foodrun_prod.marts.fct_orders_before_fix CLONE foodrun_prod.marts.fct_orders
  AT (OFFSET => -3600);

-- Security
SHOW GRANTS TO ROLE foodrun_analyst;
SHOW GRANTS OF ROLE foodrun_pii_reader;
SHOW USERS;
ALTER USER svc_foodrun_api SET TYPE = SERVICE;
SHOW NETWORK POLICIES;

-- Pipelines
SHOW TASKS IN DATABASE foodrun_prod;
EXECUTE TASK foodrun_prod.marts.refresh_courier_kpis_task;
SHOW DYNAMIC TABLES IN DATABASE foodrun_prod;
ALTER DYNAMIC TABLE foodrun_prod.marts.dt_courier_daily REFRESH;
SELECT SYSTEM$PIPE_STATUS('foodrun_prod.raw.pipe_orders');

-- Cost
SHOW RESOURCE MONITORS;
SHOW PARAMETERS LIKE '%TIMEOUT%' IN ACCOUNT;
```

> ⚠️ Danger: `ALTER USER … ABORT ALL QUERIES` and `SYSTEM$ABORT_TRANSACTION` roll back in-flight work. Check what the user or transaction is running first.

### O.2 Top 20 parameters and properties

| # | Name | Level | Default | FoodRun setting | Why |
|---|---|---|---|---|---|
| 1 | `AUTO_SUSPEND` | Warehouse | 600 (SQL) | 60 (300 for `wh_bi`) | Stop paying for idle time |
| 2 | `AUTO_RESUME` | Warehouse | TRUE | TRUE | Queries wake the warehouse |
| 3 | `WAREHOUSE_SIZE` | Warehouse | XSMALL (SQL) | Per workload (B.5) | Each step doubles the rate |
| 4 | `MIN/MAX_CLUSTER_COUNT` | Warehouse | 1 / 1 | BI 1/3 | Concurrency, not speed |
| 5 | `SCALING_POLICY` | Warehouse | STANDARD | STANDARD (ECONOMY for batch) | Queueing vs cost |
| 6 | `STATEMENT_TIMEOUT_IN_SECONDS` | Acct/WH/User/Session | 172800 | 3600 ad-hoc, 14400 load | Kill runaway queries |
| 7 | `STATEMENT_QUEUED_TIMEOUT_IN_SECONDS` | Acct/WH/User/Session | 0 (none) | 600 on `wh_bi` | Fail fast instead of waiting forever |
| 8 | `RESOURCE_MONITOR` | Warehouse/Account | none | `rm_adhoc_daily`, `rm_dev_daily` | Hard credit cap |
| 9 | `ENABLE_QUERY_ACCELERATION` + `QUERY_ACCELERATION_MAX_SCALE_FACTOR` | Warehouse | FALSE / 8 | TRUE / 4 on `wh_adhoc` | Burst for scan-heavy outliers |
| 10 | `DATA_RETENTION_TIME_IN_DAYS` | Acct/DB/Schema/Table | 1 | 7 marts, 0 staging | Time Travel window and storage |
| 11 | `MIN_DATA_RETENTION_TIME_IN_DAYS` | Account | 0 | 1 | Stops retention being set to 0 by mistake |
| 12 | `LOCK_TIMEOUT` | Acct/User/Session | 43200 | 600 for `svc_foodrun_api` | Don't wait 12 h for a lock |
| 13 | `USE_CACHED_RESULT` | Acct/User/Session | TRUE | TRUE | Free repeated results |
| 14 | `TIMEZONE` | Acct/User/Session | America/Los_Angeles | UTC | Consistent timestamps |
| 15 | `QUERY_TAG` | Acct/User/Session | empty | dbt model / dashboard name | Cost attribution (H.7) |
| 16 | `NETWORK_POLICY` | Account/User | none | `np_foodrun_humans`, `np_foodrun_services` | Network allow-list |
| 17 | `PREVENT_UNLOAD_TO_INLINE_URL` | Account | FALSE | TRUE | Stops data exfiltration via `COPY INTO 'url'` |
| 18 | `REQUIRE_STORAGE_INTEGRATION_FOR_STAGE_CREATION` / `…_OPERATION` | Account | FALSE | TRUE | No stages with inline keys |
| 19 | `EVENT_TABLE` | Acct/DB | `SNOWFLAKE.TELEMETRY.EVENTS` ⚠️ VERIFY | default | Logs and traces (J.3) |
| 20 | `SUSPEND_TASK_AFTER_NUM_FAILURES` / `USER_TASK_TIMEOUT_MS` | Acct/DB/Schema/Task | 10 / 3600000 | 3 / per task | Stop failing tasks burning credits |

```sql
ALTER ACCOUNT SET TIMEZONE = 'UTC';
ALTER ACCOUNT SET MIN_DATA_RETENTION_TIME_IN_DAYS = 1;
ALTER ACCOUNT SET PREVENT_UNLOAD_TO_INLINE_URL = TRUE;
ALTER ACCOUNT SET REQUIRE_STORAGE_INTEGRATION_FOR_STAGE_CREATION = TRUE;
ALTER ACCOUNT SET REQUIRE_STORAGE_INTEGRATION_FOR_STAGE_OPERATION = TRUE;
ALTER WAREHOUSE wh_bi SET STATEMENT_QUEUED_TIMEOUT_IN_SECONDS = 600;
ALTER WAREHOUSE wh_adhoc SET STATEMENT_TIMEOUT_IN_SECONDS = 3600;
ALTER USER svc_foodrun_api SET LOCK_TIMEOUT = 600;
```

### O.3 Performance checklist

- [ ] Each workload has its own warehouse (load, transform, BI, ad-hoc, API, DS).
- [ ] Queueing fixed with clusters/adaptive, slowness fixed with size or SQL.
- [ ] No remote spill in the top-20 queries by credits.
- [ ] Large tables prune well (`partitions_scanned` / `partitions_total` low for common filters).
- [ ] Clustering keys only on multi-TB tables with a stable filter; depth checked monthly.
- [ ] SOS only where a measured point-lookup query needs it.
- [ ] BI tools send deterministic SQL so the result cache works.
- [ ] Dynamic tables refresh `INCREMENTAL`; intermediate DTs use `TARGET_LAG = DOWNSTREAM`.
- [ ] dbt models tagged with `QUERY_TAG`; slow models reviewed in Query Profile.

### O.4 Production readiness checklist

- [ ] Edition chosen with DR, masking and retention needs in mind (A.8).
- [ ] All objects created by Terraform/Snowflake CLI from Git (B.4); no hand-made prod objects.
- [ ] Separate dev/test/prod (accounts or databases) with zero-copy clones for test data.
- [ ] Time Travel 7 days on marts; staging transient.
- [ ] Failover group `fg_foodrun` + client redirect `foodrun_conn` (Business Critical+), DR test done (G.6).
- [ ] Service users are `TYPE = SERVICE` with key-pair/OAuth.
- [ ] Timeouts set at account and warehouse level.
- [ ] Alerts wired to `foodrun_email_int`; on-call knows the runbook (N).
- [ ] BCR bundle changes reviewed before each enablement (K.4).

### O.5 Security checklist

- [ ] ≤ 3 `ACCOUNTADMIN` users, all with MFA, none used daily.
- [ ] Functional roles granted access roles; nothing granted to `PUBLIC`.
- [ ] Future grants or managed access schemas on prod.
- [ ] Network policies for humans and services; network rules reviewed quarterly.
- [ ] Masking/row access policies on PII (`security` schema), tag-based where possible.
- [ ] `PREVENT_UNLOAD_TO_INLINE_URL` and storage-integration parameters on.
- [ ] Trust Center scanners enabled and findings triaged.
- [ ] `ACCESS_HISTORY` and `LOGIN_HISTORY` reviewed (or shipped to the SIEM).
- [ ] Keys and PATs rotated on schedule; unused users disabled.
- [ ] Tri-Secret Secure / private connectivity considered for regulated data.

### O.6 Monitoring checklist

- [ ] J.4 top 15 metrics on a dashboard.
- [ ] Real-time checks use `INFORMATION_SCHEMA` functions; trends use `ACCOUNT_USAGE`.
- [ ] Alerts: BI queueing (`alert_bi_queueing`), failed tasks, pipe errors, DT lag, replication lag, failed logins.
- [ ] Event table receives logs from procedures and UDFs.
- [ ] `ORGANIZATION_USAGE` dashboard for multi-account spend.
- [ ] Weekly top-20 query review; monthly Waste Hunt (K.6).

### O.7 Cost checklist

- [ ] Account-level monitor `rm_foodrun_monthly` (notify 50/75, suspend ~90 %) plus per-warehouse monitors for ad-hoc and dev.
- [ ] Budgets for serverless and AI spend (monitors don't cover them).
- [ ] `AUTO_SUSPEND` 60 on every non-BI warehouse.
- [ ] No warehouse with `MIN_CLUSTER_COUNT` > 1 without a reason.
- [ ] Cloud services below the 10 % threshold most days.
- [ ] Storage: transient staging, short retention, clones and stage files cleaned.
- [ ] Serverless features (SOS, clustering, MVs, DTs, tasks) reviewed monthly.
- [ ] Cost per team via tags and `QUERY_ATTRIBUTION_HISTORY`.
- [ ] Prices checked only on the official pricing page and your contract — never hard-coded in docs.

### O.8 Tools

| Tool | Use it for |
|---|---|
| Snowsight | Query Profile, cost management pages, Trust Center, worksheets |
| Snowflake CLI (`snow`) | Scripts, CI/CD, Streamlit/Native App deploys (B.3) |
| Terraform provider (`snowflakedb/snowflake`) | Warehouses, roles, grants, monitors as code |
| dbt (Core, Cloud, or dbt Projects on Snowflake) | Transformations with tests and docs |
| Snowpark (Python/Java/Scala) | DataFrame code that runs inside Snowflake |
| Python connector / JDBC / ODBC / Go / Node.js drivers | App and tool connectivity (D) |
| SQL API | HTTP access without a driver |
| Kafka connector / Snowpipe Streaming | Low-latency ingestion |
| `schemachange` | Simple versioned SQL migrations |
| Horizon Catalog | Tags, lineage, classification, data quality |

**Official docs:** [SQL command reference](https://docs.snowflake.com/en/sql-reference-commands) · [Parameters](https://docs.snowflake.com/en/sql-reference/parameters) · [Security best practices](https://docs.snowflake.com/en/user-guide/security-best-practices) · [Managing cost](https://docs.snowflake.com/en/guides-overview-cost)

---

## Sources

All accessed 2026-12-17. Official Snowflake documentation only.

- Snowflake pricing options — https://www.snowflake.com/en/pricing-options/ (the only place to check prices)
- Snowflake Service Consumption Table — https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf
- Release notes — https://docs.snowflake.com/en/release-notes/new-features
- Behavior change log — https://docs.snowflake.com/en/release-notes/behavior-changes
- Key concepts & architecture — https://docs.snowflake.com/en/user-guide/intro-key-concepts
- Editions — https://docs.snowflake.com/en/user-guide/intro-editions
- Supported cloud regions — https://docs.snowflake.com/en/user-guide/intro-regions
- Virtual warehouses overview — https://docs.snowflake.com/en/user-guide/warehouses-overview
- Gen2 standard warehouses — https://docs.snowflake.com/en/user-guide/warehouses-gen2
- Multi-cluster warehouses — https://docs.snowflake.com/en/user-guide/warehouses-multicluster
- Adaptive warehouses — https://docs.snowflake.com/en/user-guide/warehouses-adaptive ⚠️ VERIFY URL
- Snowpark-optimized warehouses — https://docs.snowflake.com/en/user-guide/warehouses-snowpark-optimized
- Query Acceleration Service — https://docs.snowflake.com/en/user-guide/query-acceleration-service
- CREATE WAREHOUSE — https://docs.snowflake.com/en/sql-reference/sql/create-warehouse
- Micro-partitions & clustering — https://docs.snowflake.com/en/user-guide/tables-clustering-micropartitions
- Automatic clustering — https://docs.snowflake.com/en/user-guide/tables-auto-reclustering
- Search optimization — https://docs.snowflake.com/en/user-guide/search-optimization-service
- Materialized views — https://docs.snowflake.com/en/user-guide/views-materialized
- Dynamic tables — https://docs.snowflake.com/en/user-guide/dynamic-tables-about
- Hybrid tables — https://docs.snowflake.com/en/user-guide/tables-hybrid
- Hybrid tables limitations — https://docs.snowflake.com/en/user-guide/tables-hybrid-limitations
- Apache Iceberg tables — https://docs.snowflake.com/en/user-guide/tables-iceberg
- Persisted query results — https://docs.snowflake.com/en/user-guide/querying-persisted-results
- Query Profile — https://docs.snowflake.com/en/user-guide/ui-snowsight-activity
- Transactions — https://docs.snowflake.com/en/sql-reference/transactions
- Parameters — https://docs.snowflake.com/en/sql-reference/parameters
- Time Travel — https://docs.snowflake.com/en/user-guide/data-time-travel
- Fail-safe — https://docs.snowflake.com/en/user-guide/data-failsafe
- Zero-copy cloning — https://docs.snowflake.com/en/user-guide/object-clone
- Replication & failover — https://docs.snowflake.com/en/user-guide/account-replication-intro
- Client redirect — https://docs.snowflake.com/en/user-guide/client-redirect
- Snapshots / backups — https://docs.snowflake.com/en/user-guide/backups ⚠️ VERIFY URL
- Loading data / COPY INTO — https://docs.snowflake.com/en/user-guide/data-load-overview
- Snowpipe — https://docs.snowflake.com/en/user-guide/data-load-snowpipe-intro
- Snowpipe Streaming — https://docs.snowflake.com/en/user-guide/snowpipe-streaming/data-load-snowpipe-streaming-overview
- Streams & tasks — https://docs.snowflake.com/en/user-guide/data-pipelines-intro
- Serverless tasks — https://docs.snowflake.com/en/user-guide/tasks-intro
- Alerts — https://docs.snowflake.com/en/user-guide/alerts
- Understanding overall cost — https://docs.snowflake.com/en/user-guide/cost-understanding-overall
- Compute cost — https://docs.snowflake.com/en/user-guide/cost-understanding-compute
- Exploring compute cost — https://docs.snowflake.com/en/user-guide/cost-exploring-compute
- Resource monitors — https://docs.snowflake.com/en/user-guide/resource-monitors
- Budgets — https://docs.snowflake.com/en/user-guide/budgets
- Cost attribution — https://docs.snowflake.com/en/user-guide/cost-attributing
- Access control overview — https://docs.snowflake.com/en/user-guide/security-access-control-overview
- Access control best practices — https://docs.snowflake.com/en/user-guide/security-access-control-considerations
- MFA / authentication — https://docs.snowflake.com/en/user-guide/security-mfa
- Key-pair authentication — https://docs.snowflake.com/en/user-guide/key-pair-auth
- Programmatic access tokens — https://docs.snowflake.com/en/user-guide/programmatic-access-tokens
- Network policies & rules — https://docs.snowflake.com/en/user-guide/network-policies
- Masking policies — https://docs.snowflake.com/en/user-guide/security-column-ddm-intro
- Encryption key management — https://docs.snowflake.com/en/user-guide/security-encryption-manage
- Trust Center — https://docs.snowflake.com/en/user-guide/trust-center/overview
- ACCOUNT_USAGE — https://docs.snowflake.com/en/sql-reference/account-usage
- ORGANIZATION_USAGE — https://docs.snowflake.com/en/sql-reference/organization-usage
- INFORMATION_SCHEMA — https://docs.snowflake.com/en/sql-reference/info-schema
- Event tables / logging & tracing — https://docs.snowflake.com/en/developer-guide/logging-tracing/logging-tracing-overview
- Snowflake CLI — https://docs.snowflake.com/en/developer-guide/snowflake-cli/introduction/introduction
- Drivers — https://docs.snowflake.com/en/developer-guide/drivers
- SQL API — https://docs.snowflake.com/en/developer-guide/sql-api/index
- Snowpark — https://docs.snowflake.com/en/developer-guide/snowpark/index
- Kafka connector — https://docs.snowflake.com/en/user-guide/kafka-connector
- Cortex AI — https://docs.snowflake.com/en/guides-overview-ai-features
- Snowflake Postgres — https://docs.snowflake.com/en/user-guide/snowflake-postgres/about ⚠️ VERIFY URL
- Openflow — https://docs.snowflake.com/en/user-guide/data-integration/openflow/about
- dbt Projects on Snowflake — https://docs.snowflake.com/en/user-guide/data-engineering/dbt-projects-on-snowflake
- Terraform provider — https://registry.terraform.io/providers/snowflakedb/snowflake/latest/docs

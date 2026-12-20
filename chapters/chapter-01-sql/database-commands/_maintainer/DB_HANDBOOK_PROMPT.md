# Database Architect's Handbook — Generation Prompt

> How to use: paste **Part 1 (Master Prompt)** into your coding agent (Claude Code, etc.) from the root of the `database-commands` repo.
> If the agent runs out of context or stops partway, paste **Part 2 (Resume Prompt)**. It picks up from `PROGRESS.md`.
> To rebuild a single database later, use **Part 3 (Single-Database Prompt)**.
>
> **Layout change (December 2026):** the prompts below were written for the old layout, `<category>/<db>.md` (commands) plus `<category>/<db>/README.md` (guide). Files now live in one folder per database: `<category>/<db>/README.md` (short start page), `<category>/<db>/01-commands.md` (commands) and `<category>/<db>/02-architecture-guide.md` (guide). When you run a prompt, write the guide to `02-architecture-guide.md` and link to `01-commands.md`. `PROGRESS.md` and `validate.sh` are in this `_maintainer/` folder; run the validator with `bash _maintainer/validate.sh` from `database-commands/`.

---

## PART 1 — MASTER PROMPT

````markdown
# Role

You are a Principal Database Architect, DBA, Database Performance Engineer and Database Reliability Engineer, with production experience across OLTP, NoSQL, distributed, analytical and cloud-warehouse systems.

Your job is to turn this `database-commands` repository into a production-grade **Database Architecture, Configuration & Efficiency Handbook**.

The main question every guide must answer is:
**"How do I run this database so that it does the most work with the fewest resources, and nothing sits idle, over-provisioned or wasted?"**
Examples of what I mean: PgBouncer in front of PostgreSQL, auto-suspend in Snowflake, on-demand vs provisioned capacity in DynamoDB, DRCP in Oracle, pause/resume in Synapse, and so on. Find the equivalent levers for every database.

---

## 0. Hard Rules (read before doing anything)

1. **Never modify or delete** an existing `<db>.md` command file. You may only *link* to it.
2. **Never invent** parameters, defaults, commands, extensions, editions or capabilities. If you cannot confirm something from official vendor documentation, mark it inline as `⚠️ VERIFY` and list it in the completion report.
3. **Defaults ≠ recommendations.** Every config table must separate:
   - `Default`: the documented default, with the version it applies to
   - `Starting point`: workload-dependent guidance, written as a rule or formula where possible (e.g. "~25% of RAM as a starting point on a dedicated host"), never as a universal magic number
4. **State units** for every parameter (bytes, KB, pages, ms, seconds, count, %).
5. **State change scope** for every parameter: `dynamic` / `reload` / `restart` / `session-level` / `managed-service only` / `not configurable (managed)`.
6. **Label every feature** with one of: `Native` · `Native (paid edition / license)` · `Managed-service only` · `External tool (OSS)` · `External tool (commercial)`.
7. **Mark deprecated or removed features** with the version they were deprecated or removed in (e.g. MySQL query cache removed in 8.0).
8. **Do not copy-paste between databases.** If a section does not apply (e.g. connection pooling for DuckDB, an in-process engine), say so explicitly and explain what the equivalent concern is instead.
9. **Commands must be runnable** as written, with placeholders clearly marked as `<placeholder>`.
10. **Cite sources.** Each major section ends with an `**Official docs:**` line containing links. Record `Last verified: YYYY-MM-DD` at the top of each guide.
11. **Dangerous settings** (fsync off, `synchronous=OFF`, `appendfsync no`, `consistency ONE` for critical writes, disabling auth, etc.) get a `> ⚠️ Danger:` callout explaining the data-loss or security risk.

---

## 1. Phase 1: Inspect

1. Read the root `README.md` and **every** `<category>/<db>.md` file.
2. For each database, note: what the command file covers, its version assumptions, and any gaps.
3. Create `PROGRESS.md` at the repo root with this table and keep it updated after **every** database:

| # | Category | Database | Folder | Guide status | Sections complete (A–O) | VERIFY items | Notes |
|---|---|---|---|---|---|---|---|

Status values: `todo` → `in-progress` → `drafted` → `validated`.

Do not proceed until all 23 rows exist.

---

## 2. Phase 2: Create the folder structure

For each existing `<category>/<db>.md`, create `<category>/<db>/README.md` using the **same slug** as the command file:

```text
nosql/      cassandra, cosmosdb, dynamodb, elasticsearch, hbase, mongodb, neo4j, redis
sql/        duckdb, hive, mysql, oracle, postgresql, spark-sql-databricks, sqlite, sqlserver, trino-presto-athena
warehouses/ azure-synapse-fabric, bigquery, clickhouse, redshift, snowflake, teradata
```

**Multi-product files.** `trino-presto-athena`, `spark-sql-databricks` and `azure-synapse-fabric` each cover more than one product. In those guides, give each product its own sub-section wherever behaviour differs (e.g. Trino vs Presto vs Athena workgroups; open-source Spark vs Databricks; Synapse dedicated SQL pool vs serverless SQL pool vs Fabric capacity). Never blend their settings together.

---

## 3. Phase 3: Write each guide

Work **one database at a time**: research → write → self-check → save → update `PROGRESS.md` → next.
Do not batch-generate placeholder skeletons for all 23 and fill them later.

### Required order of work
1. postgresql, mysql, mongodb, redis (the most widely used; set the quality bar)
2. The rest of `sql/`
3. The rest of `nosql/`
4. All of `warehouses/`

### Required guide template (every README.md, in this order)

```markdown
# <Database> — Architecture, Configuration & Efficiency Guide

> Commands reference: [../<db>.md](../<db>.md)
> Versions covered: <e.g. PostgreSQL 15–17> · Editions / services: <OSS, Enterprise, managed service names>
> Last verified: YYYY-MM-DD

## ⚡ Efficiency at a Glance
<!-- THE MOST IMPORTANT SECTION. 10–20 rows. -->
| Lever | What it saves | Type (Native/Paid/Managed/External) | Where configured | Section |
|---|---|---|---|---|
<!-- e.g. PgBouncer transaction pooling | backend processes & RAM | External OSS | pgbouncer.ini | D -->

## Table of Contents

## A. Architecture
## B. Installation & Environment Configuration
## C. Configuration Reference
## D. Connection Management & Pooling
## E. Caching & Resource Optimization
## F. Performance Tuning
## G. Scalability & High Availability
## H. Resource Utilization & Cost Optimization
## I. Security & Access Management
## J. Monitoring & Observability
## K. Maintenance & Administration
## L. Extensions, Plugins & Ecosystem
## M. Workload Profiles (Production-Ready Configurations)
## N. Troubleshooting & Anti-Patterns
## O. Quick Reference & Checklists
## Sources
```

### What each section must contain

**A. Architecture**: process/thread model, storage engine(s), on-disk format, write path, read path, query lifecycle (parse → plan → optimize → execute), memory areas, I/O model, index structures, replication model, distribution/sharding model, transaction and consistency/isolation model, deployment models (self-managed, container, K8s operator, managed cloud). Include one Mermaid diagram of the architecture.

**B. Installation & Environment**: install methods (package manager, binary, Docker, Helm/Operator, managed service), version management, config file locations per platform, environment variables, Docker Compose example, Kubernetes notes (name the official or most-used operator), dev/staging/prod differences, and **config validation commands** (e.g. `postgres -C`, `mysqld --validate-config`, `redis-server --test-memory`, `nodetool getconfig`, `SHOW PARAMETERS` and so on).

**C. Configuration Reference**: grouped into: Memory · CPU/Parallelism · Connections · Threads/Workers · Disk/Storage · Cache · Query execution · Transactions · Replication · Network · Timeouts · Background jobs · Logging · Security · Resource limits.
For **each important parameter**, use this table format:

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|

Follow each group with a concrete config snippet in the real file syntax (`postgresql.conf`, `my.cnf`, `mongod.conf`, `redis.conf`, `cassandra.yaml`, `elasticsearch.yml`, `jvm.options`, `hbase-site.xml`, `neo4j.conf`, `config.xml`/`users.xml`, `ALTER SYSTEM`, `ALTER WAREHOUSE`, CLI/Terraform for managed services, and so on).

**D. Connection Management & Pooling** (critical). Answer all eight questions explicitly, each with "Supported? / How / Config / Command":
1. Native connection pooling
2. External poolers
3. Database proxies (self-hosted and cloud, e.g. RDS Proxy, Azure SQL gateway)
4. Connection multiplexing
5. Idle connection management and timeouts
6. Connection reuse (driver-level pool settings for the main drivers: Java/HikariCP, Node, Python, Go, .NET where relevant)
7. Connection limits (server-side and per user/role/db)
8. Connection monitoring (queries/commands to see who is connected, idle, waiting)

Include a **sizing rule of thumb with its reasoning** (e.g. why `max_connections` should stay low behind a pooler), and a full example config for the main pooler. If the database is serverless, in-process or HTTP-API-based (DuckDB, SQLite, BigQuery, DynamoDB, Athena, Cosmos DB), explain what replaces pooling (SDK client reuse, keep-alive, concurrency/slot limits, request throttling).

**E. Caching & Resource Optimization**: for each mechanism (buffer pool, shared buffers, OS page cache, block/row/key cache, query/result cache, plan cache, prepared statements, materialized views, projections, SSD/local disk cache, external caches such as Redis/DAX/integrated cache, CDN where relevant), give: how it works · native/external · config · enable/disable command · invalidation · TTL · memory cost · how to monitor hit ratio · when to use / when not to.

**F. Performance Tuning**: query optimization, every index type the DB supports (and when each fits), reading execution plans (with a real annotated example), slow-query analysis, partitioning, sharding, parallelism, batching, bulk load/update fastest paths, vacuum/compaction/merge/cleanup, statistics, locking and deadlock prevention, read/write path tuning, storage layout/compression. Real commands throughout.

**G. Scalability & HA**: vertical vs horizontal, read replicas, write scaling, sharding/partitioning, replication modes, automatic failover (and what provides it), load balancing, multi-region, backup/restore, PITR, DR patterns, with a table of **typical RPO/RTO per pattern** framed as achievable ranges, not guarantees. Mark each item `built-in` vs `requires external infra` vs `paid / managed only`.

**H. Resource Utilization & Cost Optimization** (core of this project):
- How to detect **over-provisioned** resources (signals + exact queries/metrics + thresholds framed as investigation triggers)
- How to detect **under-provisioned** resources (same format)
- Right-sizing procedure (step by step)
- Idle detection and **auto-suspend / pause / scale-to-zero / auto-termination** where supported
- Autoscaling options and their limits
- Workload isolation (resource groups, WLM, warehouses, reservations, Resource Governor, and so on)
- Query cost controls (max bytes billed, statement timeouts, resource monitors, scan limits)
- Storage lifecycle: retention, TTL, tiering, archival, compression codecs and ratios trade-offs
- Network/egress cost notes for cloud services
- A **"Waste Hunt" checklist**: 10–15 concrete checks, each with the command or query to run

**I. Security**: authn methods, authz/RBAC, least-privilege role example, encryption at rest and in transit (TLS config snippet), secret management integration, network restrictions/IP allowlists/private endpoints, audit logging, data masking, row-level and column-level security, backup encryption. Mark edition-gated features.

**J. Monitoring & Observability**: system views/tables/commands, key metrics with what "bad" looks like, slow query logs, connection, replication lag, memory/disk pressure, cache hit ratio, CPU/I/O. Integration: Prometheus exporter (name the actual exporter), Grafana dashboard IDs where official ones exist, OpenTelemetry, Datadog, New Relic, and the cloud-native service. Provide a **Top 15 monitoring queries/commands** block.

**K. Maintenance & Administration**: backup and restore commands, migration tools, schema-migration tooling, index and stats maintenance, cleanup/archival, compaction/vacuum, health-check script, upgrade paths (major vs minor), patching, replication health checks. Include a sample daily/weekly/monthly maintenance schedule.

**L. Extensions, Plugins & Ecosystem**: table with: Name · Category (extension/plugin/driver/proxy/tool) · Purpose · Install · License · Compatibility · Maintained by. Only include tools that actually exist and are maintained; mark archived projects.

**M. Workload Profiles**: seven profiles: Local dev · Small prod · Medium prod · High-throughput · Read-heavy · Write-heavy · Analytics. For each: assumptions (vCPU, RAM, storage type, data size, concurrency), full config snippet, what changed vs the previous profile and why, and trade-offs. State plainly that these are **starting points to be validated with load testing**, not optimal values. If a profile does not fit the database (e.g. write-heavy OLTP on BigQuery), say so and explain the right alternative.

**N. Troubleshooting & Anti-Patterns**: for each of: connection exhaustion, high CPU, high memory, disk saturation, slow queries, lock contention, replication lag, cache misses, connection leaks, excessive indexing, poor partitioning, unnecessary background jobs, plus 3–5 database-specific issues. Use the format **Symptom → Diagnose (commands) → Root causes → Fix → Prevent**.

**O. Quick Reference**: essential admin commands, top 20 parameters, and checklists (performance tuning, production readiness, security, monitoring, cost/efficiency), as Markdown checkboxes. Commonly used tools.

**Sources**: list all official docs used, with links.

---

## 4. Database-Specific Research Checklist

At minimum, cover these database-specific mechanisms. They are a floor, not a ceiling. Verify each against official docs before writing.

### SQL
| Database | Must investigate |
|---|---|
| PostgreSQL | process-per-connection model, PgBouncer (session/transaction/statement modes and their limits on prepared statements/advisory locks), Pgpool-II, `shared_buffers`, `work_mem`, `maintenance_work_mem`, `effective_cache_size`, WAL and checkpoints, autovacuum tuning and bloat, `idle_in_transaction_session_timeout`, `pg_stat_statements`, partitioning, logical vs physical replication, Patroni, extensions (pg_partman, pg_repack, TimescaleDB, PostGIS, pgvector, Citus) |
| MySQL | InnoDB buffer pool (size, instances, chunk), redo log capacity, `innodb_flush_log_at_trx_commit`, `sync_binlog`, thread_cache, thread pool (Enterprise vs Percona/MariaDB), ProxySQL, MySQL Router, InnoDB Cluster/Group Replication, query cache removal in 8.0, Performance Schema, sys schema, `wait_timeout` |
| Oracle | SGA/PGA (`sga_target`, `pga_aggregate_target`, `pga_aggregate_limit`, `memory_target`), DRCP, Oracle Connection Manager, UCP, server result cache, AWR/ASH/ADDM (state the Diagnostics/Tuning Pack license requirement), Resource Manager, Data Guard, RAC, Partitioning and In-Memory as licensed options, Automatic Indexing (Autonomous/edition limits) |
| SQL Server | `max server memory`, MAXDOP, cost threshold for parallelism, tempdb configuration, Query Store, Intelligent Query Processing, Resource Governor (edition), client-side ADO.NET/JDBC pooling, Always On AGs, columnstore, In-Memory OLTP, Azure SQL serverless auto-pause, edition limits table |
| SQLite | embedded, single-writer model, `journal_mode=WAL`, `synchronous`, `cache_size`, `mmap_size`, `busy_timeout`, `temp_store`, `VACUUM`/`auto_vacuum`, `ANALYZE`/`PRAGMA optimize`, no server-side pooling (explain app-level connection reuse), Litestream/LiteFS for replication |
| DuckDB | in-process OLAP, `memory_limit`, `threads`, `temp_directory`/spilling, `preserve_insertion_order`, Parquet/CSV/JSON readers, extensions (httpfs, iceberg, delta, postgres/mysql scanners), concurrency model (single process writer), MotherDuck as a managed option |
| Hive | HiveServer2, Metastore (and its backing DB connection pool), Tez vs MR vs Spark engines, LLAP, vectorization, CBO, partitioning and bucketing, ACID tables and compaction, statistics, HS2 session/idle timeouts |
| Spark SQL / Databricks | AQE, `spark.sql.shuffle.partitions`, broadcast join threshold, dynamic allocation, executor memory/overhead, Photon, Delta Lake (OPTIMIZE, Z-ORDER, liquid clustering, VACUUM, deletion vectors), disk cache, cluster autoscaling and **auto-termination**, SQL warehouses (classic/pro/serverless), cluster policies, Unity Catalog, job vs all-purpose compute cost |
| Trino / Presto / Athena | coordinator/worker model, `query.max-memory`, `query.max-memory-per-node`, spill to disk, resource groups, fault-tolerant execution, connectors and catalog config, dynamic filtering; Athena workgroups, per-query data-scanned limits, query result reuse, partition projection, columnar formats and compression to cut scan cost |

### NoSQL
| Database | Must investigate |
|---|---|
| MongoDB | WiredTiger cache, compression, driver pool settings (`maxPoolSize`, `minPoolSize`, `maxConnecting`, `maxIdleTimeMS`, `waitQueueTimeoutMS`), `net.maxIncomingConnections`, mongos pooling, replica sets and read/write concerns, sharding and shard key design, index types, profiler, TTL indexes, Atlas auto-scaling and tiers |
| Redis | single-threaded execution + I/O threads, `maxmemory` and eviction policies, `maxclients`, client output buffer limits, client eviction (`maxmemory-clients`), `timeout`, `tcp-keepalive`, RDB vs AOF and `appendfsync`, pipelining, Sentinel, Cluster and cluster-aware clients, `SLOWLOG`, `LATENCY`, memory fragmentation and active defrag, Valkey fork and licensing change note |
| Cassandra | JVM/GC tuning, memtables, commitlog, SSTables, compaction strategies (STCS, LCS, TWCS, UCS where version supports it), key/row/chunk caches, consistency levels, repair (nodetool, Reaper), tombstones and `gc_grace_seconds`, native transport limits, driver pooling and token-aware routing, `nodetool` diagnostics |
| Elasticsearch | JVM heap sizing rules, shard sizing and count, shard allocation awareness, `refresh_interval`, translog, ILM and data tiers (hot/warm/cold/frozen), searchable snapshots, node query cache, shard request cache, fielddata, circuit breakers, thread pools, bulk API tuning, OpenSearch divergence note |
| DynamoDB | on-demand vs provisioned capacity, auto scaling, adaptive capacity, partition key design and hot partitions, GSIs/LSIs, DAX, TTL, Standard vs Standard-IA table classes, reserved capacity, PITR, global tables, SDK client reuse and HTTP keep-alive, CloudWatch metrics including throttling |
| Cosmos DB | RU/s model, provisioned vs autoscale vs serverless, partition key design, indexing policy (include/exclude paths, composite indexes), 5 consistency levels and RU cost, integrated cache and dedicated gateway, TTL, analytical store, SDK singleton client and direct vs gateway mode, burst capacity, priority-based execution |
| HBase | HMaster/RegionServer, MemStore, BlockCache (on-heap/BucketCache), WAL, minor/major compaction, region splits and pre-splitting, row key design, ZooKeeper, HDFS short-circuit reads, RegionServer handler counts, client connection reuse |
| Neo4j | page cache, heap sizing, transaction memory limits (`db.memory.transaction.*`), query plan cache, `EXPLAIN`/`PROFILE`, index types, clustering (primaries/secondaries) by edition, driver connection pool settings, Bolt connector, Community vs Enterprise feature table |

### Warehouses
| Database | Must investigate |
|---|---|
| Snowflake | warehouse sizes and credit model, **auto-suspend / auto-resume**, multi-cluster warehouses and scaling policy, query acceleration service, result cache vs warehouse local disk cache vs metadata cache, resource monitors, statement timeouts, clustering keys and automatic clustering cost, search optimization, materialized views, Time Travel and Fail-safe storage cost, transient tables, `ACCOUNT_USAGE` views for cost |
| BigQuery | on-demand vs capacity (editions, slots, reservations, autoscaling, baseline/commitments), partitioning and clustering, `maximum_bytes_billed`, dry run, BI Engine, materialized views, query result cache, `INFORMATION_SCHEMA.JOBS` for cost analysis, long-term storage pricing, physical vs logical storage billing, table expiration |
| Redshift | node types and RA3 managed storage, Redshift Serverless (RPU base capacity, max capacity, usage limits), WLM (auto vs manual), query priorities, concurrency scaling and its free credits, short query acceleration, distribution styles and sort keys, automatic table optimization, VACUUM/ANALYZE, materialized views, pause/resume for provisioned clusters; check AQUA's current status before mentioning it |
| ClickHouse | MergeTree family engines, primary key/ORDER BY and sparse index, partitions and their pitfalls, data skipping indexes, projections, materialized views, compression codecs, query cache, `max_memory_usage`, `max_threads`, `max_concurrent_queries`, merges and too-many-parts, TTL moves/deletes, tiered storage, quotas and settings profiles, ClickHouse Cloud idling |
| Azure Synapse / Fabric | Synapse dedicated SQL pool (DWU scaling, **pause/resume**, distributions, workload groups/classifiers/importance, result set caching, materialized views, CCI health), serverless SQL pool (pay per TB processed, cost control limits), Spark pools autoscale/auto-pause; Fabric capacities (F SKUs, CU, smoothing and bursting, throttling, pause/resume, Capacity Metrics app), Fabric Warehouse vs Lakehouse SQL endpoint, V-Order |
| Teradata | AMPs, PEs, BYNET, primary index and data distribution/skew, PPI and columnar, collect statistics, TASM/workload management, spool space limits, compression (MVC, ALC, BLC), Vantage (cloud and VantageCloud Lake) differences, DBQL for query logging |

---

## 5. Phase 4: Self-Check after each guide

Before marking a guide `drafted`:
- [ ] All sections A–O and "Efficiency at a Glance" present and non-empty (or explicitly "Not applicable because …")
- [ ] Every parameter row has unit, default (with version), and change scope
- [ ] No defaults presented as recommendations
- [ ] Every feature labelled Native / Paid / Managed / External
- [ ] Deprecated features marked
- [ ] Dangerous settings have ⚠️ callouts
- [ ] At least one official doc link per section
- [ ] All `⚠️ VERIFY` items copied into `PROGRESS.md`
- [ ] Link back to `../<db>.md` works
- [ ] No content copied from another database's guide

---

## 6. Phase 5: Update the root README.md

Keep all existing content. Add a **Database Navigation** section:

| Category | Database | Commands | Architecture & Configuration | Key efficiency levers |
|---|---|---|---|---|
| SQL | PostgreSQL | [Commands](./sql/postgresql.md) | [Guide](./sql/postgresql/README.md) | PgBouncer, autovacuum, shared_buffers |

Include all 23 rows. Add a short "How to use this handbook" paragraph and a legend for the Native/Paid/Managed/External labels.

---

## 7. Phase 6: Repository-Wide Validation

Run and report results of:

```bash
# 1. Every command file has a matching guide
for f in nosql/*.md sql/*.md warehouses/*.md; do
  d="${f%.md}"; [ -f "$d/README.md" ] || echo "MISSING GUIDE: $d/README.md"
done

# 2. Every guide has all required sections
for g in */*/README.md; do
  for s in "Efficiency at a Glance" "## A\." "## B\." "## C\." "## D\." "## E\." "## F\." "## G\." "## H\." "## I\." "## J\." "## K\." "## L\." "## M\." "## N\." "## O\." "Last verified"; do
    grep -q "$s" "$g" || echo "$g missing: $s"
  done
done

# 3. Original command files untouched
git status --porcelain -- '*/*.md' | grep -v '/README.md' || echo "Command files unchanged"

# 4. Broken relative links (requires: npm i -g markdown-link-check)
find . -name "*.md" -not -path "./node_modules/*" -exec markdown-link-check -q {} \;

# 5. Count open verification items
grep -rn "⚠️ VERIFY" --include=README.md . | wc -l
```

Fix everything found, then re-run.

---

## 8. Final Deliverables & Completion Report

Write `COMPLETION_REPORT.md` containing:
1. Folder tree of the final repo
2. Table: database · versions covered · guide length (lines) · sections complete · VERIFY count
3. Per database: the top 5 efficiency levers documented
4. All `⚠️ VERIFY` items, grouped by database
5. Features that are edition-gated, licensed, or managed-service only
6. Capabilities that could not be documented, or official docs that were unavailable
7. Validation script output

---

## 9. Execution Discipline

- Work incrementally: **save each guide to disk as soon as it's done** and update `PROGRESS.md`.
- Do **not** stop after the first few databases. Continue until all 23 are `validated`.
- If context runs low, finish the current database, update `PROGRESS.md`, and stop cleanly with a note saying where to resume.
- Depth over breadth: a guide that is shorter but correct beats a long one with invented settings.
- Target size per guide: roughly 1,200–3,000 lines of Markdown, depending on how much the database actually exposes. Do not pad.
````

---

## PART 2 — RESUME PROMPT

```markdown
Continue the Database Architect's Handbook task in this repository.

1. Read `PROGRESS.md` and the master prompt in `DB_HANDBOOK_PROMPT.md` (Part 1). Follow every rule in it.
2. Re-check the most recently `in-progress` guide: finish any missing sections and run the Phase 4 self-check on it.
3. Continue with the next `todo` database in the required order.
4. Update `PROGRESS.md` after each database.
5. When all 23 are `drafted`, run Phases 5 and 6 and write `COMPLETION_REPORT.md`.

Do not rewrite guides that are already `validated` unless the validation script flags them.
```

---

## PART 3 — SINGLE-DATABASE PROMPT

```markdown
Using all rules, the template and the self-check from Part 1 of `DB_HANDBOOK_PROMPT.md`, write (or fully rebuild) only:

`<category>/<db>/README.md` for **<Database name>**, versions **<x–y>**, editions/services **<list>**.

Extra focus for this database: <e.g. "connection pooling under Kubernetes with 200 app pods", "cutting Snowflake credit spend", "Cassandra repair and tombstones">.

Read `<category>/<db>.md` first so the guide complements it rather than repeating it. Update its row in `PROGRESS.md` when done.
```

# ClickHouse — Architecture, Configuration & Efficiency Guide

> Commands reference: [../clickhouse.md](../clickhouse.md)
> Versions covered: ClickHouse open source **26.3 LTS** and **26.8 LTS** (the two supported LTS lines on the date below), the monthly stable line up to **26.11** (released 2026-11-24), with notes for teams still on **25.3 LTS / 25.8 LTS**. Behaviour that changed between versions is called out inline, for example "async inserts on by default from 26.2/26.3", "text index GA in 26.2" and "lightweight UPDATE (beta)".
> Editions / services: **ClickHouse OSS** (Apache 2.0, self-managed; single node, or cluster with ReplicatedMergeTree + ClickHouse Keeper) · **ClickHouse Cloud** (Basic, Scale and Enterprise tiers; SharedMergeTree on object storage; Gen 1 and Gen 2 compute) · **ClickHouse Cloud BYOC** (Cloud control plane, data plane in your own AWS/GCP account) · third-party managed offerings (Altinity.Cloud, Aiven, NetApp Instaclustr, DoubleCloud-style services) are mentioned only where they differ.
> Last verified: 2026-12-17 (checked against clickhouse.com/docs on this date: changelog (26.11), the 26.3 and 26.8 LTS release posts, server settings, session settings, MergeTree settings, async inserts, query cache, lightweight UPDATE, text indexes, Cloud tiers, warehouses, compute generations, billing overview and the Prometheus endpoint. Values we could not re-confirm against a primary page are marked ⚠️ VERIFY.)

**How to read this guide.** The command file ([../clickhouse.md](../clickhouse.md)) shows *how to type things*: connecting, `CREATE TABLE ... ENGINE = MergeTree`, the MergeTree family, materialized views, mutations, `s3()` reads, the Kafka engine, `ON CLUSTER` DDL and the basic `system.*` queries. This guide explains *how ClickHouse works underneath and how to run it fast, stable and cheap*. It links back to the command file instead of repeating its syntax. Every feature carries one label:
`Native` (in open-source ClickHouse) · `Native (paid edition / license)` (needs a paid ClickHouse Cloud tier such as Scale or Enterprise; OSS has no paid edition) · `Managed-service only` (exists only in ClickHouse Cloud, e.g. SharedMergeTree, idling, warehouses, ClickPipes) · `External tool (OSS)` · `External tool (commercial)`.
"Default" always means the documented out-of-the-box value. "Starting point" is a rule of thumb to begin load testing from, never a promise of the best value.

**The live server is the final source of truth.** Defaults move between releases, and ClickHouse Cloud overrides many of them. Before you trust a number in this guide, ask your own server:

```sql
-- Session/query settings: current value, default, whether someone changed it
SELECT name, value, default, changed, description
FROM system.settings
WHERE name IN ('max_memory_usage','max_threads','async_insert','wait_for_async_insert');

-- Server settings (config.xml): current value and whether a change needs a restart
SELECT name, value, default, changeable_without_restart
FROM system.server_settings
WHERE name LIKE '%memory%' OR name LIKE 'background%pool%';

-- MergeTree (table-level) settings
SELECT name, value, default FROM system.merge_tree_settings
WHERE name IN ('parts_to_delay_insert','parts_to_throw_insert','index_granularity');

SELECT version();
```

**Where settings live in ClickHouse.** There are five layers, and the most specific one wins for a given query:

| Layer | Examples | How you change it | Change scope |
|---|---|---|---|
| Server config (`config.xml` + `config.d/*.xml\|yaml`) | ports, memory cap, caches, background pools, storage policies, Keeper, macros, Prometheus | Edit files; most are picked up by the config reloader | reload (many) / restart (ports, some pools) / not configurable (managed) in Cloud for most |
| Users config (`users.xml` + `users.d/`) or SQL access control | users, roles, **settings profiles**, quotas, constraints | Edit files, or `CREATE USER / ROLE / SETTINGS PROFILE / QUOTA` | dynamic |
| Table settings | `index_granularity`, `parts_to_throw_insert`, `storage_policy`, TTL, `enable_block_number_column` | `CREATE TABLE ... SETTINGS`, `ALTER TABLE ... MODIFY SETTING` | dynamic (some only at creation) |
| Session | `SET max_threads = 8` | `SET`, HTTP URL params, driver settings | session-level |
| Query | `SELECT ... SETTINGS max_memory_usage = 10e9` | `SETTINGS` clause | per query |

---

## ⚡ Efficiency at a Glance

The question this guide answers: *how do I make ClickHouse read the fewest granules, write the fewest parts and keep the fewest idle cores and bytes, without falling over?* In ClickHouse, almost every efficiency problem comes back to one of three things: **the table's `ORDER BY`** (how much data a query must read), **the insert pattern** (how many parts the merges must clean up) and **memory limits** (what happens when a query is bigger than RAM). The levers are listed roughly in order of impact.

| Lever | What it saves | Type (Native/Paid/Managed/External) | Where configured | Section |
|---|---|---|---|---|
| Design `ORDER BY` (primary key) around the most common filters, low-cardinality columns first | Granules read, CPU, I/O, often 10–1000× | Native | `CREATE TABLE ... ORDER BY` | A, F |
| Batch inserts (≥ 1,000 rows, ideally 10k–100k+, ≤ ~1 insert/sec per table) or use async inserts | Parts created, merge CPU, "too many parts" outages | Native | Client code; `async_insert` setting | C, F, N |
| Partition by a coarse time unit (usually month or day), never by a high-cardinality column | Part count, file handles, Keeper load | Native | `PARTITION BY` | F, N |
| Right codecs: `LowCardinality(String)`, `Delta`/`DoubleDelta` + `ZSTD` for time/counters, `ZSTD(1–3)` for cold columns | Disk and object-storage bytes, I/O | Native | Column `CODEC(...)` | E, H |
| Materialized views / projections for the top repeated aggregations | Rows scanned per dashboard query | Native | `CREATE MATERIALIZED VIEW`, `ADD PROJECTION` | E, F |
| Data-skipping indexes (`minmax`, `set`, `bloom_filter`, `text`) on non-key filter columns | Granules read for "needle" queries | Native | `INDEX ... TYPE ... GRANULARITY n` | F |
| TTL: delete old rows, `RECOMPRESS` warm data, `MOVE TO VOLUME 'cold'` | Disk cost, hot-tier size | Native | `TTL` clause, storage policy | E, H, K |
| Per-user memory/threads/time limits through settings profiles + quotas | Runaway queries, noisy neighbours | Native | `CREATE SETTINGS PROFILE`, `CREATE QUOTA` | C, H, I |
| Spill to disk for big `GROUP BY`/`ORDER BY` (`max_bytes_ratio_before_external_group_by/sort`) | OOM kills, over-sized RAM | Native | Session / profile settings | C, F |
| Workload scheduling (`CREATE WORKLOAD`, `CREATE RESOURCE`) to separate ETL from dashboards | Contention, over-provisioning for peaks | Native | SQL DDL | C, H |
| Query cache for repeated identical dashboard queries | CPU for repeated reads | Native | `use_query_cache = 1` + `<query_cache>` | E |
| Cloud idling + autoscaling (scale to zero when unused) | Idle compute bill | Managed-service only | Cloud console / API | H |
| Compute-compute separation (warehouses: separate ETL and BI services on one copy of data) | Over-sizing one service for mixed load | Native (paid edition / license) (Scale/Enterprise tiers) | Cloud console | G, H |
| Avoid `OPTIMIZE ... FINAL` and heavy `ALTER ... UPDATE/DELETE` on schedule; prefer lightweight deletes, `ReplacingMergeTree`, partition drops | Write amplification, merge CPU, disk | Native | Schema + ops runbooks | K, N |
| Do not `SELECT *`; select only needed columns | Bytes read (columnar storage) | Native | Query text | F |
| Cap fan-out: a few MVs per source table, not dozens | Insert latency, parts per insert | Native | Schema design | N |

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

ClickHouse is a **column-oriented OLAP database** that runs as one C++ binary (`clickhouse`). It was built to answer aggregate queries over billions of rows in well under a second. It achieves this through four habits: it stores each column separately and compressed, it keeps data **sorted** by a key, it reads data in big **vectorized** blocks with many threads, and it does almost no row-level bookkeeping (no row locks, no per-row MVCC).

In FoodRun terms: the app writes millions of `app_events` (screen views, taps, location pings) and `deliveries` status rows per hour. The operational database (PostgreSQL, say) keeps the current state of each order. ClickHouse keeps the **history** and answers questions like "average delivery time per city per hour for the last 90 days" in milliseconds.

### A.1 The pieces

| Piece | What it is | Label |
|---|---|---|
| `clickhouse-server` | The server process. One process per node, many threads inside. | Native |
| `clickhouse-client` | Interactive CLI over the native TCP protocol. | Native |
| `clickhouse-local` | The same engine without a server: query local files or S3 from the shell. | Native |
| ClickHouse Keeper | Raft-based coordination service (ZooKeeper-compatible protocol), used for replication and `ON CLUSTER` DDL. Runs embedded in the server or as a separate `clickhouse-keeper` process. | Native |
| Apache ZooKeeper | The older coordination service. Still supported; Keeper is the recommended replacement. | External tool (OSS) |
| MergeTree engine family | The main storage engines: sorted parts, background merges. | Native |
| `Distributed` table engine | A "view" over shards that fans a query out and merges the results. | Native |
| SharedMergeTree | Cloud's storage engine: all data in object storage, metadata in Keeper, any replica can read any part. | Managed-service only |
| ClickHouse Cloud services / warehouses | Managed compute replicas, idling, autoscaling, compute-compute separation. | Managed-service only |
| ClickPipes | Managed ingestion from Kafka, S3, Postgres CDC and others into Cloud. | Managed-service only |
| chDB | ClickHouse engine embedded in a Python (and other language) process. | External tool (OSS) (maintained by ClickHouse Inc.) |

### A.2 Process and thread model

- **One process, many thread pools.** There is no process-per-connection. A connection is handled by a thread from the server's global thread pool (`max_thread_pool_size`, default 10000). A query then grabs up to `max_threads` worker threads to run its pipeline.
- **Query pipeline threads.** Each `SELECT` is compiled into a pipeline of processors (read → filter → aggregate → sort → output). The pipeline runs on `max_threads` threads (default: the number of physical CPU cores the server sees). One heavy query can therefore use every core, which is good for one user and bad for fifty.
- **Background pools.** Separate pools do the housekeeping:
  - merges and mutations: `background_pool_size` (default 16) × `background_merges_mutations_concurrency_ratio` (default 2) = up to 32 merge/mutation tasks
  - `background_move_pool_size` for TTL moves between disks
  - `background_fetches_pool_size` for replicas pulling parts from each other
  - `background_schedule_pool_size` for replication queue processing, Kafka consumption and other periodic tasks
  - `background_common_pool_size` for cleanup work
- **Concurrency guard.** `concurrent_threads_soft_limit_ratio_to_cores` / `concurrent_threads_soft_limit_num` cap the total query threads so that 100 concurrent queries do not each get `max_threads` and thrash the CPU. ⚠️ VERIFY the current default ratio for your version with `system.server_settings`.

### A.3 Storage: parts, granules, marks and the sparse index

This is the most important idea in ClickHouse. Read it twice.

1. **Every `INSERT` creates a new *part*.** A part is a directory on disk (or a set of objects in S3) holding the rows of that insert, **sorted by the table's `ORDER BY` key**. Inside a part, each column is a separate compressed file (the *wide* format). Small parts use a *compact* format, where all columns share one file.
2. **A part is split into *granules*.** A granule is 8,192 rows by default (`index_granularity`), further capped by `index_granularity_bytes` (10 MiB by default, ⚠️ VERIFY), the *adaptive granularity*. The granule is the **smallest unit ClickHouse ever reads**. Even if you need one row, it reads the whole granule of that column.
3. **The primary index is sparse.** `primary.idx` stores the primary-key values of only the **first row of every granule**. A 1-billion-row table at 8,192 rows per granule has only about 122,000 index entries, small enough to stay in memory. To find rows, ClickHouse binary-searches this small index to pick candidate granules. It does not find individual rows.
4. **Marks map granules to bytes.** For each column, a `.mrk` file says "granule N starts at byte offset X in the compressed file, at offset Y once decompressed". The mark cache keeps these in memory.
5. **Background merges.** Parts in the same partition are merged in the background into bigger parts, much like an LSM tree. Merging is where `ReplacingMergeTree` removes duplicates, `SummingMergeTree` adds up rows, and TTL deletes expired rows. **Merges are eventual**: you can never assume a merge has happened.
6. **Partitions.** `PARTITION BY` groups parts. Parts are never merged across partitions. A partition is the unit of `DROP PARTITION`, `DETACH`, `MOVE PARTITION` and TTL moves. It is **not** an index. Partition pruning (via a min/max of the partition key) is a coarse first filter, while the primary key does the fine filtering.

```text
orders (ORDER BY (city_id, toStartOfHour(ordered_at), order_id), PARTITION BY toYYYYMM(ordered_at))

partition 202612
 ├── part 202612_1_1_0      ← one insert
 ├── part 202612_2_2_0      ← another insert
 └── part 202612_1_57_3     ← result of merging inserts 1..57 (level 3)
        ├── primary.idx        one key per 8,192-row granule
        ├── city_id.bin / .cmrk2   compressed column + marks
        ├── ordered_at.bin / .cmrk2
        ├── total_amount.bin / .cmrk2
        ├── skp_idx_*.idx      data-skipping index files (if any)
        ├── checksums.txt, columns.txt, count.txt, minmax_ordered_at.idx, partition.dat
```

The part name `202612_1_57_3` reads as: partition `202612`, block numbers 1 to 57, merge level 3.

### A.4 Write path

1. The client sends `INSERT` (native TCP, HTTP, or through the async-insert buffer).
2. The server splits the block by partition. **One insert touching 30 days in a daily-partitioned table creates 30 parts.** `max_partitions_per_insert_block` (default 100) throws an error beyond that.
3. For each partition it sorts the rows by `ORDER BY`, compresses each column with its codec, writes the files and fsyncs (configurable), then atomically renames the temp directory into an active part.
4. Materialized views attached to the table run **synchronously** on the inserted block and write their own parts into their target tables.
5. For `Replicated*MergeTree`, the part is registered in Keeper (with a block hash for **insert deduplication**). Other replicas see the log entry and fetch the part.
6. Later, background merges combine small parts into large ones.

**Async inserts** (on by default from 26.2/26.3; see C.7): the server buffers many small inserts in memory and flushes them as one part when a size (`async_insert_max_data_size`), count or time (`async_insert_busy_timeout_*`) limit is reached. With `wait_for_async_insert = 1` the client gets its acknowledgement only after the flush, so durability is the same as a normal insert.

### A.5 Read path and query lifecycle

1. **Parse → analyze → plan.** The new *analyzer* (default since 24.3, ⚠️ VERIFY exact release) resolves names and types and rewrites the query.
2. **Partition pruning.** It uses the partition min/max indexes to skip whole partitions.
3. **Primary-key pruning.** It binary-searches `primary.idx` to find the candidate granule ranges. `EXPLAIN indexes = 1` shows "Granules: 312/120000".
4. **Skip-index pruning.** Data-skipping indexes drop more granules.
5. **PREWHERE.** It reads the filter columns first, evaluates the filter, then reads the remaining columns only for granules (and rows) that passed. The optimizer moves suitable `WHERE` conditions to `PREWHERE` automatically.
6. **Vectorized execution.** Columns are processed in blocks of up to `max_block_size` (65,409 by default) rows with SIMD-friendly loops, in parallel over `max_threads` streams.
7. **Aggregation/sort/join** happen in memory. They can spill to disk when the external-aggregation/sort thresholds are hit.
8. **Distributed queries.** The initiator node sends a rewritten query to one replica of each shard, gets partial aggregation states back and merges them.

### A.6 Memory model

- **Server cap.** `max_server_memory_usage` (absolute) or `max_server_memory_usage_to_ram_ratio` (default **0.9** of RAM). The server refuses or kills work that would cross it (`MEMORY_LIMIT_EXCEEDED`, code 241).
- **Per query.** `max_memory_usage` (default **0 = unlimited** in OSS; ClickHouse Cloud sets it from the replica's RAM).
- **Per user.** `max_memory_usage_for_user` caps all of a user's queries together.
- **Overcommit.** With memory overcommit, a query can go above its soft limit while there is free memory. When the server is under pressure, the query with the biggest overcommit ratio is killed first (`memory_overcommit_ratio_denominator`, `memory_usage_overcommit_max_wait_microseconds`).
- **Merges.** `merges_mutations_memory_usage_to_ram_ratio` (default **0.5**) is a soft cap on memory used by merges and mutations.
- **Caches.** The mark cache (default **5 GiB**), uncompressed cache (default **0**, off), index mark cache (default 5 GiB), query cache (default 1 GiB max), page cache (default 0, off), the filesystem cache for remote disks, and the newer columns cache. Each of these is a fixed share of RAM that queries cannot use. `cache_size_to_ram_max_ratio` (default 0.5) shrinks caches automatically on small machines.
- **Dynamic hard limit.** `memory_worker_dynamic_hard_limit` (default 1) lets the server recompute its hard memory limit at runtime, for example when a container's cgroup limit changes.

### A.7 I/O model

- **Big sequential reads.** Granules are read in contiguous ranges, and compressed blocks are 64 KiB–1 MiB (`min_compress_block_size` / `max_compress_block_size`).
- **Local disks.** It uses the OS page cache by default. `min_bytes_to_use_direct_io` and `local_filesystem_read_method` tune the read path.
- **Object storage (S3/GCS/Azure).** Data lives on an `s3`/`azure_blob_storage` disk, usually wrapped in a **filesystem cache** on local NVMe. Reads are parallel range GETs (`remote_filesystem_read_method = threadpool`).
- **Write amplification** comes from merges. Each row is rewritten about `log(parts)` times. Big inserts and sensible partitions keep this low.

### A.8 Index structures (summary)

| Structure | Granularity | What it prunes | Notes |
|---|---|---|---|
| Partition min/max index | Per part | Whole parts | Automatic for `PARTITION BY` columns |
| Primary (sparse) index | Per granule | Granule ranges | From `ORDER BY` / `PRIMARY KEY` (the primary key must be a prefix of `ORDER BY`) |
| `minmax` skip index | N granules | Granule blocks | Good for columns correlated with the sort order |
| `set(N)` skip index | N granules | Granule blocks | Low-cardinality-per-block columns (`status`) |
| `bloom_filter` skip index | N granules | Granule blocks | Equality / `IN` on high-cardinality columns (`courier_id`) |
| `tokenbf_v1` / `ngrambf_v1` | N granules | Granule blocks | **Deprecated for full-text** in favour of the `text` index |
| `text` index (inverted) | Per part | Rows/granules by token | **GA since 26.2** (experimental ≤ 25.11, beta 25.12–26.1) |
| `vector_similarity` index | Per part | Approximate nearest neighbour | For embeddings; ⚠️ VERIFY GA status on your version |
| Projections | Per part | A hidden, differently sorted/aggregated copy | The optimizer picks a projection automatically |
| Statistics (column stats) | Per part | Better PREWHERE / join order | Column statistics on by default from 26.8 (per the release call) ⚠️ VERIFY |

### A.9 Replication

- **Self-managed:** `ReplicatedMergeTree` (and `Replicated*` variants). Replication is **multi-leader and asynchronous**: you can insert into any replica. Each replica writes its part locally and logs it in Keeper. The other replicas **fetch** the part (copy the bytes) or, for merges, may run the same merge locally. Keeper stores only metadata, never data.
- **Insert deduplication.** The last `replicated_deduplication_window` block hashes are kept in Keeper, so retrying the exact same insert block is a no-op.
- **Quorum writes.** `insert_quorum = 2` makes the insert succeed only after 2 replicas have the part. `select_sequential_consistency` then guarantees you read what you wrote.
- **Cloud:** SharedMergeTree. Parts are written **once** to object storage, and every replica sees the same parts through shared metadata. There are no fetches between replicas, and adding a replica does not copy data. Managed-service only.

### A.10 Sharding

- **Self-managed:** a `remote_servers` cluster definition plus a `Distributed` table over local `ReplicatedMergeTree` tables (syntax in [../clickhouse.md §10](../clickhouse.md)). The sharding key decides which shard receives an insert that goes through the Distributed table. You can also insert into local tables directly, which is the faster option.
- **There is no automatic resharding.** Adding a shard means only new data goes to it (by weight), or you copy and rebalance yourself.
- **Cloud:** no user-visible shards. One service scales vertically (bigger replicas) and horizontally (more replicas), and **parallel replicas** let one query use all replicas.

### A.11 Consistency and transactions

- **No multi-statement ACID transactions** in production use. Experimental `BEGIN/COMMIT` exists for MergeTree (`allow_experimental_transactions`). Do not plan on it. ⚠️ VERIFY its status in your release.
- **Each insert block is atomic** within one partition. A multi-partition insert can be partly visible if it fails midway.
- **Replication is eventually consistent.** A read on replica B right after a write on replica A may miss the row unless you use `insert_quorum` + `select_sequential_consistency`, or sticky routing.
- **Updates and deletes are asynchronous mutations** (rewrite parts), lightweight deletes (mask column) or lightweight updates (patch parts, **beta**). None of them are row-level OLTP operations.

### A.12 Deployment models

| Model | What you run | Label |
|---|---|---|
| Single node (bare metal / VM / Docker) | One `clickhouse-server` | Native |
| Replicated, single shard | 2–3 replicas + 3 Keeper nodes | Native |
| Sharded + replicated | N shards × 2–3 replicas + 3 Keeper nodes + Distributed tables | Native |
| Kubernetes | Altinity `clickhouse-operator` (CRD `ClickHouseInstallation`), or the official ClickHouse operator ⚠️ VERIFY its maturity | External tool (OSS) |
| ClickHouse Cloud (Basic / Scale / Enterprise) | Nothing: you get service endpoints | Managed-service only |
| BYOC | Cloud-managed data plane in your VPC | Managed-service only (⚠️ VERIFY tier) |
| Embedded (chDB) / serverless file queries (`clickhouse-local`) | A library or CLI | External tool (OSS) / Native |

### A.13 Architecture diagram

```mermaid
flowchart LR
    subgraph Clients
        APP[FoodRun services<br/>Kafka / batch loaders]
        BI[Grafana / BI / analysts]
    end
    APP -->|INSERT batches<br/>HTTP 8123 / native 9000| LB[Load balancer or chproxy]
    BI -->|SELECT| LB
    LB --> S1R1[shard1 replica1<br/>clickhouse-server]
    LB --> S1R2[shard1 replica2]
    LB --> S2R1[shard2 replica1]
    LB --> S2R2[shard2 replica2]
    subgraph Node["Inside one server"]
        direction TB
        Q[Query pipeline<br/>max_threads] --> IDX[Sparse primary index<br/>+ mark cache]
        IDX --> PARTS[(Parts on disk<br/>hot NVMe → cold S3)]
        MRG[Background merges<br/>background_pool_size] --> PARTS
    end
    S1R1 -.metadata, dedup log.-> K[(ClickHouse Keeper<br/>3-node Raft quorum)]
    S1R2 -.-> K
    S2R1 -.-> K
    S2R2 -.-> K
    S1R1 <-->|part fetch| S1R2
    S2R1 <-->|part fetch| S2R2
```

In ClickHouse Cloud, replace the shard/replica boxes with "N compute replicas" that all read the same object-storage bucket through SharedMergeTree, and replace the part-fetch arrows with shared storage.

**Official docs:** [Architecture overview](https://clickhouse.com/docs/architecture/introduction) · [MergeTree](https://clickhouse.com/docs/engines/table-engines/mergetree-family/mergetree) · [Sparse primary indexes](https://clickhouse.com/docs/optimize/sparse-primary-indexes) · [Replication](https://clickhouse.com/docs/engines/table-engines/mergetree-family/replication) · [SharedMergeTree](https://clickhouse.com/docs/cloud/reference/shared-merge-tree) · [ClickHouse Keeper](https://clickhouse.com/docs/guides/sre/keeper/clickhouse-keeper)

---

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Command / where | Good for | Label |
|---|---|---|---|
| Single-binary quick install | `curl https://clickhouse.com/ \| sh` then `./clickhouse server` | Laptop, quick trials | Native |
| DEB/RPM packages (official repo) | `apt-get install clickhouse-server clickhouse-client` (after adding `packages.clickhouse.com`) | VMs and bare metal in production | Native |
| Docker image | `docker run -d --name ch -p 8123:8123 -p 9000:9000 --ulimit nofile=262144:262144 clickhouse/clickhouse-server:<version>` | Dev, CI, containers | Native |
| Kubernetes (Altinity operator) | `kubectl apply -f https://raw.githubusercontent.com/Altinity/clickhouse-operator/master/deploy/operator/clickhouse-operator-install-bundle.yaml` | Self-managed K8s clusters | External tool (OSS) |
| Homebrew (macOS) | `brew install --cask clickhouse` ⚠️ VERIFY cask name | Local dev | External tool (OSS) |
| ClickHouse Cloud | Console at `console.clickhouse.cloud`, Terraform provider `ClickHouse/clickhouse`, or the Cloud API | Managed production | Managed-service only |
| Altinity Stable builds | Altinity's long-supported builds of LTS releases | Teams wanting extended support | External tool (commercial) for support; builds are OSS |

**Pick a release line on purpose.**
- **Production self-managed:** the newest **LTS** (26.8 today, or 26.3 if you need a longer-tested build). LTS lines get backports for about one year. ⚠️ VERIFY exact EOL dates on the [changelog / support page](https://clickhouse.com/docs/whats-new/changelog).
- **Monthly stable** (26.9, 26.10, 26.11, …) gives you features sooner. Only the last three stable releases receive fixes.
- **ClickHouse Cloud** upgrades automatically. You choose a release channel per service (fast / regular / slow ⚠️ VERIFY channel names) and maintenance windows on higher tiers.

**Read the backward-incompatible list before every upgrade.** Examples that bite FoodRun-like teams:
- `async_insert` became `1` by default in 26.2/26.3. Inserts may now be buffered unless you set it back.
- 26.8 caps HTTP headers at 1,000 fields and 4 KB names. Proxies that add many headers can break.
- Pin old behaviour temporarily with the `compatibility` setting, e.g. `SET compatibility = '25.8'` or in a profile.

### B.2 Version check

```bash
clickhouse-client --query "SELECT version(), uptime()"
curl -s 'http://localhost:8123/?query=SELECT%20version()'
clickhouse-server --version
```

### B.3 Configuration file locations (self-managed)

| File / folder | Purpose |
|---|---|
| `/etc/clickhouse-server/config.xml` | Main server config shipped by the package. **Do not edit**: it is overwritten on upgrade. |
| `/etc/clickhouse-server/config.d/*.xml` or `*.yaml` | Your overrides, merged on top of `config.xml` in alphabetical order. Put each concern in its own file (`10-memory.xml`, `20-storage.xml`, `30-prometheus.xml`). |
| `/etc/clickhouse-server/users.xml` | Default users and profiles (shipped). |
| `/etc/clickhouse-server/users.d/*.xml` | Your user/profile overrides. |
| `/var/lib/clickhouse/` | Data (`store/`, `data/`, `metadata/`), access storage (`access/`) and the preprocessed config. |
| `/var/lib/clickhouse/preprocessed_configs/config.xml` | **The merged result**: read this to see what the server actually loaded. |
| `/var/log/clickhouse-server/clickhouse-server.log` and `.err.log` | Server and error logs. |
| `/etc/clickhouse-keeper/keeper_config.xml` | Standalone Keeper config. |

Override example: `config.d/10-memory.xml` (XML) and the same in YAML.

```xml
<clickhouse>
    <max_server_memory_usage_to_ram_ratio>0.85</max_server_memory_usage_to_ram_ratio>
    <mark_cache_size>5368709120</mark_cache_size>
    <!-- remove an inherited element -->
    <listen_host remove="remove">::</listen_host>
</clickhouse>
```

```yaml
# config.d/10-memory.yaml
max_server_memory_usage_to_ram_ratio: 0.85
mark_cache_size: 5368709120
```

Substitutions such as `<password from_env="CH_DEFAULT_PASSWORD"/>`, `from_zk="/path"` and `incl="..."` let you keep secrets out of files (see I.5).

### B.4 Environment variables

| Variable | Used by | Purpose |
|---|---|---|
| `CLICKHOUSE_CONFIG` | server | Path to the main config file |
| `CLICKHOUSE_USER`, `CLICKHOUSE_PASSWORD`, `CLICKHOUSE_DB` | Docker image entrypoint | Create the default user/db at first start |
| `CLICKHOUSE_DEFAULT_ACCESS_MANAGEMENT` | Docker image | `1` lets the default user run `CREATE USER` |
| `CLICKHOUSE_SKIP_USER_SETUP` | Docker image | `1` skips the entrypoint user setup (when you mount your own users.d) ⚠️ VERIFY |
| `CLICKHOUSE_HOST`, `CLICKHOUSE_PORT`, `CLICKHOUSE_USER`, `CLICKHOUSE_PASSWORD` | `clickhouse-client` (recent versions) | Connection defaults ⚠️ VERIFY which client versions read them |
| Any name used in `from_env="..."` | server config | Secret injection |

### B.5 Docker Compose: single node for local dev

```yaml
# docker-compose.yml — FoodRun local analytics
services:
  clickhouse:
    image: clickhouse/clickhouse-server:26.8   # pin an LTS tag, never :latest in shared envs
    container_name: foodrun-ch
    ports:
      - "8123:8123"   # HTTP
      - "9000:9000"   # native TCP
      - "9363:9363"   # Prometheus metrics (enabled in config.d below)
    environment:
      CLICKHOUSE_DB: foodrun
      CLICKHOUSE_USER: foodrun_admin
      CLICKHOUSE_PASSWORD: ${CH_PASSWORD:?set CH_PASSWORD}
      CLICKHOUSE_DEFAULT_ACCESS_MANAGEMENT: "1"
    ulimits:
      nofile: { soft: 262144, hard: 262144 }
    volumes:
      - ch-data:/var/lib/clickhouse
      - ch-logs:/var/log/clickhouse-server
      - ./config.d:/etc/clickhouse-server/config.d:ro
      - ./users.d:/etc/clickhouse-server/users.d:ro
    healthcheck:
      test: ["CMD", "wget", "-qO-", "http://localhost:8123/ping"]
      interval: 10s
      retries: 5
volumes:
  ch-data: {}
  ch-logs: {}
```

### B.6 Docker Compose: 1 shard × 2 replicas + 3 Keeper (staging shape)

Only the important parts are shown. Each server needs a `config.d/cluster.xml` with `remote_servers`, `zookeeper` (pointing at Keeper) and per-node `macros`.

```yaml
services:
  keeper1: { image: clickhouse/clickhouse-keeper:26.8, volumes: ["./keeper1.xml:/etc/clickhouse-keeper/keeper_config.xml"] }
  keeper2: { image: clickhouse/clickhouse-keeper:26.8, volumes: ["./keeper2.xml:/etc/clickhouse-keeper/keeper_config.xml"] }
  keeper3: { image: clickhouse/clickhouse-keeper:26.8, volumes: ["./keeper3.xml:/etc/clickhouse-keeper/keeper_config.xml"] }
  ch1:
    image: clickhouse/clickhouse-server:26.8
    volumes: ["./ch1/config.d:/etc/clickhouse-server/config.d:ro"]
    depends_on: [keeper1, keeper2, keeper3]
  ch2:
    image: clickhouse/clickhouse-server:26.8
    volumes: ["./ch2/config.d:/etc/clickhouse-server/config.d:ro"]
    depends_on: [keeper1, keeper2, keeper3]
```

```xml
<!-- ch1/config.d/cluster.xml (ch2 identical except replica macro) -->
<clickhouse>
  <remote_servers>
    <foodrun_cluster>
      <shard>
        <internal_replication>true</internal_replication>
        <replica><host>ch1</host><port>9000</port></replica>
        <replica><host>ch2</host><port>9000</port></replica>
      </shard>
    </foodrun_cluster>
  </remote_servers>
  <zookeeper>
    <node><host>keeper1</host><port>9181</port></node>
    <node><host>keeper2</host><port>9181</port></node>
    <node><host>keeper3</host><port>9181</port></node>
  </zookeeper>
  <macros>
    <cluster>foodrun_cluster</cluster>
    <shard>01</shard>
    <replica>ch1</replica>
  </macros>
  <distributed_ddl><path>/clickhouse/task_queue/ddl</path></distributed_ddl>
</clickhouse>
```

```xml
<!-- keeper1.xml (server_id 2 and 3 on the others) -->
<clickhouse>
  <listen_host>0.0.0.0</listen_host>
  <keeper_server>
    <tcp_port>9181</tcp_port>
    <server_id>1</server_id>
    <log_storage_path>/var/lib/clickhouse-keeper/log</log_storage_path>
    <snapshot_storage_path>/var/lib/clickhouse-keeper/snapshots</snapshot_storage_path>
    <coordination_settings>
      <operation_timeout_ms>10000</operation_timeout_ms>
      <session_timeout_ms>30000</session_timeout_ms>
    </coordination_settings>
    <raft_configuration>
      <server><id>1</id><hostname>keeper1</hostname><port>9234</port></server>
      <server><id>2</id><hostname>keeper2</hostname><port>9234</port></server>
      <server><id>3</id><hostname>keeper3</hostname><port>9234</port></server>
    </raft_configuration>
  </keeper_server>
</clickhouse>
```

> ⚠️ Danger: Keeper needs an **odd** number of nodes (3 or 5). With 2 Keeper nodes, losing one loses quorum, and every replicated table goes **read-only**. Put Keeper on separate disks (ideally separate hosts) from heavy ClickHouse merges: Keeper is latency-sensitive.

### B.7 Kubernetes (Altinity clickhouse-operator)

```yaml
apiVersion: "clickhouse.altinity.com/v1"
kind: "ClickHouseInstallation"
metadata:
  name: foodrun
spec:
  configuration:
    zookeeper:
      nodes:
        - host: keeper-foodrun   # a ClickHouseKeeperInstallation or external Keeper service
          port: 2181
    clusters:
      - name: main
        layout:
          shardsCount: 2
          replicasCount: 2
    settings:
      max_server_memory_usage_to_ram_ratio: 0.85
    profiles:
      default/max_memory_usage: 10000000000
  templates:
    podTemplates:
      - name: ch-pod
        spec:
          containers:
            - name: clickhouse
              image: clickhouse/clickhouse-server:26.8
              resources:
                requests: { cpu: "8", memory: "32Gi" }
                limits:   { memory: "32Gi" }      # memory limit = request avoids OOM surprises
    volumeClaimTemplates:
      - name: data
        spec:
          accessModes: [ReadWriteOnce]
          resources: { requests: { storage: 500Gi } }
```

Set the memory **limit** equal to the request. ClickHouse reads the cgroup limit and applies `max_server_memory_usage_to_ram_ratio` to it. ⚠️ VERIFY the operator version and the `ClickHouseKeeperInstallation` CRD for your operator release.

### B.8 Dev / staging / production differences

| Aspect | Dev | Staging | Production |
|---|---|---|---|
| Topology | 1 node (Docker) | Same shape as prod, smaller nodes | ≥ 2 replicas per shard, 3 Keeper nodes, or Cloud Scale/Enterprise |
| Version | Same LTS as prod | Same LTS; next LTS for upgrade rehearsal | Pinned LTS |
| Memory limits | Defaults | Same profiles as prod | Profiles with `max_memory_usage`, quotas |
| Async inserts | As in prod | As in prod | Explicitly set (don't rely on the default flip) |
| Logging | `information` | `information` | `information` + `query_log` TTL + Prometheus |
| Backups | None | Restore drill target | `BACKUP` to S3 on a schedule, tested restores |
| Access | default user OK | Named users | `default` user disabled/locked, RBAC, TLS |

### B.9 Validate configuration before restart

```bash
# 1. Does the merged config parse? (the server writes preprocessed_configs on load)
sudo -u clickhouse clickhouse-server --config-file=/etc/clickhouse-server/config.xml --help >/dev/null && echo "binary OK"
# 2. Show the merged config the server will use (extract-from-config tool)
clickhouse extract-from-config --config-file /etc/clickhouse-server/config.xml --key max_server_memory_usage_to_ram_ratio
# 3. Reload without restart and check what changed
clickhouse-client --query "SYSTEM RELOAD CONFIG"
clickhouse-client --query "SELECT name, value, changed FROM system.server_settings WHERE changed"
# 4. Errors from the last reload
grep -i 'error\|exception' /var/log/clickhouse-server/clickhouse-server.err.log | tail -20
```

`SYSTEM RELOAD CONFIG` applies reloadable settings. `system.server_settings.changeable_without_restart` tells you which ones need a restart (values: `No`, `IncreaseOnly`, `DecreaseOnly`, `Yes`).

**Official docs:** [Install](https://clickhouse.com/docs/install) · [Configuration files](https://clickhouse.com/docs/operations/configuration-files) · [Network ports](https://clickhouse.com/docs/guides/sre/network-ports) · [Keeper guide](https://clickhouse.com/docs/guides/sre/keeper/clickhouse-keeper) · [Updating / upgrade](https://clickhouse.com/docs/operations/update) · [Changelog](https://clickhouse.com/docs/whats-new/changelog)

---

## C. Configuration Reference

How to read the tables:
- **Change scope:**
  - `dynamic`: applies to new queries immediately (session/profile/query level).
  - `reload`: server setting picked up by `SYSTEM RELOAD CONFIG` or the automatic config reloader.
  - `restart`: needs a server restart.
  - `table`: set per table with `SETTINGS` / `MODIFY SETTING`.
  - `not configurable (managed)`: fixed in ClickHouse Cloud.
- **Cloud values:** where ClickHouse Cloud ships a different default, it appears as "Cloud: …".
- **Check live values** with `system.settings`, `system.server_settings` and `system.merge_tree_settings` (see the top of this guide).

### C.1 Memory

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `max_server_memory_usage_to_ram_ratio` | Server-wide memory cap as a share of RAM (or cgroup limit) | ratio | 0.9 (25.x–26.11) | 0.8–0.9; lower if other processes share the host | reload | All queries, merges, caches | Host shares RAM with Keeper/agents; OOM-killer events | Lower = fewer OOM kills, less usable memory |
| `max_server_memory_usage` | Absolute server cap (overrides the ratio when > 0) | bytes | 0 (use ratio) | Leave 0 | reload | Same as above | Fixed-size containers where you want an exact number | Easy to forget when resizing |
| `max_memory_usage` | Per-query memory limit | bytes | 0 = unlimited (OSS); Cloud: derived from replica RAM | 25–50% of RAM for analysts, more for ETL users | dynamic (profile/session/query) | Big GROUP BY / JOIN / sort | Any multi-user system | Too low → `MEMORY_LIMIT_EXCEEDED` errors |
| `max_memory_usage_for_user` | Sum of one user's concurrent queries | bytes | 0 (unlimited) | 50–70% of RAM for heavy users | dynamic | Noisy neighbours | Shared clusters | Blocks bursts of parallel queries |
| `merges_mutations_memory_usage_to_ram_ratio` | Soft cap on memory used by merges/mutations | ratio | 0.5 | 0.5 | reload | Merge throughput vs query memory | Merges starve queries, or the reverse | Lower = merges may lag → parts pile up |
| `memory_overcommit_ratio_denominator` | Overcommit tracker: which query is killed first under pressure | bytes | 1 GiB ⚠️ VERIFY | Default | dynamic | Fairness under pressure | Wrong queries get killed | Complex to reason about |
| `memory_usage_overcommit_max_wait_microseconds` | How long a query waits for memory before failing | µs | 5,000,000 ⚠️ VERIFY | Default | dynamic | Latency under pressure | Many transient memory spikes | Longer waits hide pressure |
| `max_bytes_ratio_before_external_group_by` | Spill GROUP BY to disk when the query uses this share of its memory limit | ratio | 0.5 | 0.5 (keep) | dynamic | Big aggregations finish instead of OOM | Large `GROUP BY order_id` style queries | Spill is slower (disk I/O) |
| `max_bytes_ratio_before_external_sort` | Same for ORDER BY | ratio | 0.5 | 0.5 | dynamic | Big sorts | Sorting billions of rows | Slower with spill |
| `max_bytes_before_external_group_by` / `..._sort` | Absolute spill thresholds (older method) | bytes | 0 (disabled) | Leave 0 when the ratio is used | dynamic | Same | Versions before the ratio settings | Must be set per profile |
| `max_threads_min_free_memory_per_thread` | Reduce `max_threads` when free memory is low | bytes | 1073741824 | Default | dynamic | Prevents OOM from too many threads | Rarely | — |
| `memory_worker_dynamic_hard_limit` | Recompute hard limit at runtime (cgroups) | bool | 1 | 1 | restart ⚠️ VERIFY | Container resizes | Never in K8s | — |

```sql
-- FoodRun: analysts capped at 20 GB/query and spill big group-bys
CREATE SETTINGS PROFILE IF NOT EXISTS analyst_profile SETTINGS
    max_memory_usage = 20000000000,
    max_memory_usage_for_user = 40000000000,
    max_bytes_ratio_before_external_group_by = 0.5,
    max_bytes_ratio_before_external_sort = 0.5;
```

### C.2 CPU / Parallelism

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `max_threads` | Threads per query pipeline | threads | auto = number of physical cores ⚠️ VERIFY wording | Cores for few users; cores/4–cores/2 for dashboards with many users | dynamic | Single-query latency vs concurrency | Many concurrent users | Lower = slower big queries, more throughput |
| `concurrent_threads_soft_limit_ratio_to_cores` | Total query threads = ratio × cores | ratio | ⚠️ VERIFY (2 in recent versions) | Default | reload | Prevents oversubscription | CPU thrash with many queries | Too low queues queries |
| `concurrent_threads_soft_limit_num` | Absolute version of the above | threads | 0 (no limit) | 0 | reload | Same | Fixed sizing | — |
| `max_insert_threads` | Threads for `INSERT ... SELECT` | threads | 0 (= 1 thread historically; 26.8 changed behaviour ⚠️ VERIFY) | 4–16 for big backfills | dynamic | Backfill speed | Large `INSERT SELECT` | More parts per insert |
| `max_final_threads` | Threads for `SELECT ... FINAL` | threads | = `max_threads` | Default | dynamic | FINAL queries | — | — |
| `allow_experimental_parallel_reading_from_replicas` / `enable_parallel_replicas` | One query uses all replicas | 0/1/2 | 0 (OSS); Cloud: on for some services ⚠️ VERIFY | 1 for large scans on Cloud | dynamic | Scan latency | Large analytical scans | More resource use per query |
| `max_parallel_replicas` | Number of replicas used | count | 1000 ⚠️ VERIFY | Number of replicas | dynamic | Same | With parallel replicas | — |

```sql
-- Dashboard users: many concurrent short queries -> fewer threads each
ALTER SETTINGS PROFILE dashboard_profile SETTINGS max_threads = 4;
-- One-off heavy backfill
INSERT INTO orders_v2 SELECT * FROM orders SETTINGS max_insert_threads = 8, max_threads = 16;
```

### C.3 Connections

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `max_connections` | Max simultaneous client connections (all protocols) | connections | 4096 ⚠️ VERIFY | 4096 | restart ⚠️ VERIFY | Connection storms | Thousands of short-lived clients | Each idle connection costs little, but threads do |
| `max_concurrent_queries` | Max queries running at once (server-wide) | queries | 0 = unlimited per docs; bundled config.xml ships a value ⚠️ VERIFY; Cloud raised from 100 → 1000 | 100–200 on 16–32 cores | reload | Overload protection | Too many queries thrash | Excess queries get `TOO_MANY_SIMULTANEOUS_QUERIES` |
| `max_concurrent_select_queries` / `max_concurrent_insert_queries` | Per-type caps | queries | 0 (unlimited) | Reserve room for inserts: e.g. select 150, insert 50 | reload | Insert starvation | Dashboards block ingestion | Needs monitoring |
| `max_concurrent_queries_for_user` | Per-user query cap | queries | 0 | 10–30 for BI service accounts | dynamic (profile) | Noisy neighbours | A BI tool opens many parallel queries | Users see errors at the cap |
| `max_concurrent_queries_for_all_users` | Cap for all users, excluding those with special grants | queries | 0; Cloud: 1000 | Slightly under `max_concurrent_queries` | dynamic | Keeps admin headroom | Shared clusters | — |
| `queue_max_wait_ms` | Wait for a query slot instead of failing | ms | 0 ⚠️ VERIFY | 5000 | dynamic | Burst tolerance | Spiky dashboards | Hidden latency |
| `keep_alive_timeout` | HTTP keep-alive idle timeout | seconds | 30 ⚠️ VERIFY (was 3 in older versions) | 10–30 | restart ⚠️ VERIFY | HTTP connection reuse | Load balancers with longer idle timeout | Open sockets |
| `listen_host` | Interfaces to bind | address | `::1`/`127.0.0.1` in packages (localhost only) | Private interface only | restart | Exposure | Any multi-host setup | `0.0.0.0` exposes to all networks |

```xml
<!-- config.d/30-connections.xml -->
<clickhouse>
    <max_connections>4096</max_connections>
    <max_concurrent_queries>150</max_concurrent_queries>
    <max_concurrent_insert_queries>50</max_concurrent_insert_queries>
    <listen_host>10.0.1.15</listen_host>
</clickhouse>
```

### C.4 Threads / Workers (background pools)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `background_pool_size` | Threads for merges and mutations | threads | 16 | 16; up to cores/2 on write-heavy nodes | reload (increase only) ⚠️ VERIFY | Merge throughput, part count | Parts keep growing ("too many parts") | Less CPU for queries |
| `background_merges_mutations_concurrency_ratio` | Tasks per pool thread | ratio | 2 | 2 | reload ⚠️ VERIFY | Concurrent merges | Many small merges | Memory spikes |
| `background_move_pool_size` | TTL moves between disks/volumes | threads | 8 | 8 | reload ⚠️ VERIFY | Hot→cold moves | Tiered storage lags | I/O |
| `background_fetches_pool_size` | Replica fetches | threads | 16 ⚠️ VERIFY | 16 | reload ⚠️ VERIFY | Replication catch-up | Replica lag after outage | Network |
| `background_schedule_pool_size` | Replication queue, Kafka, misc tasks | threads | 512 ⚠️ VERIFY | Default | restart ⚠️ VERIFY | Replicated tables count | Thousands of replicated tables | — |
| `background_common_pool_size` | Cleanup and other tasks | threads | 8 ⚠️ VERIFY | Default | reload ⚠️ VERIFY | Old part cleanup | Cleanup lag | — |
| `background_distributed_schedule_pool_size` | Sending Distributed inserts to shards | threads | 16 ⚠️ VERIFY | Default | restart ⚠️ VERIFY | Distributed insert backlog | Backlog in `system.distribution_queue` | — |
| `max_thread_pool_size` | Global thread pool cap | threads | 10000 | Default | restart | Everything | Thread exhaustion errors | — |
| `max_parts_cleaning_thread_pool_size` | Removal of outdated parts | threads | 128 | Default | restart | Disk reclaim speed | — | — |

```xml
<clickhouse>
    <background_pool_size>24</background_pool_size>
    <background_move_pool_size>8</background_move_pool_size>
</clickhouse>
```

### C.5 Disk / Storage

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `path` | Data directory | path | `/var/lib/clickhouse/` | Fast local NVMe | restart | Everything | New disk layout | — |
| `storage_configuration` (disks, policies) | Multi-disk, S3 disks, tiered volumes | XML section | single `default` disk | `hot` NVMe + `cold` S3 with cache | restart (adding disks: reload ⚠️ VERIFY) | Cost, latency | Data outgrows NVMe | Remote reads slower without cache |
| `index_granularity` (table) | Rows per granule | rows | 8192 | 8192 | table (creation) | Index size vs read precision | Point lookups on huge rows (lower) | Lower = larger index in memory |
| `index_granularity_bytes` (table) | Adaptive granule max size | bytes | 10485760 ⚠️ VERIFY | Default | table | Granule size with wide rows | — | — |
| `min_bytes_for_wide_part` (table) | Below this size, parts are compact | bytes | 10485760 ⚠️ VERIFY | Default | table | Small-part overhead | — | — |
| `storage_policy` (table) | Which policy a table uses | name | `default` | `hot_cold` for large time-series | table (creation; can switch to a superset) | Tiering | Adding tiers | — |
| `max_bytes_to_merge_at_max_space_in_pool` (table) | Largest merged part | bytes | 161061273600 (150 GiB) | Default | table | Part size ceiling | Very large tables on big disks | Bigger parts = longer merges |
| `prefer_fetch_merged_part_size_threshold` (table) | Fetch instead of merge locally above this size | bytes | 10 GiB ⚠️ VERIFY | Default | table | Replica CPU vs network | CPU-bound replicas | Network cost |
| `ttl_only_drop_parts` (table) | TTL drops whole parts instead of rewriting | bool | 0 | 1 when TTL aligns with partitions | table | Merge cost of TTL | Time-partitioned tables | Rows can outlive TTL until the whole part expires |

```xml
<!-- config.d/20-storage.xml: hot NVMe + cold S3 with local cache -->
<clickhouse>
  <storage_configuration>
    <disks>
      <hot><path>/var/lib/clickhouse/</path></hot>
      <s3_cold>
        <type>s3</type>
        <endpoint>https://<bucket>.s3.<region>.amazonaws.com/clickhouse/cold/</endpoint>
        <use_environment_credentials>true</use_environment_credentials>
      </s3_cold>
      <s3_cold_cache>
        <type>cache</type>
        <disk>s3_cold</disk>
        <path>/var/lib/clickhouse/s3_cache/</path>
        <max_size>200Gi</max_size>
      </s3_cold_cache>
    </disks>
    <policies>
      <hot_cold>
        <volumes>
          <hot><disk>hot</disk></hot>
          <cold><disk>s3_cold_cache</disk></cold>
        </volumes>
        <move_factor>0.1</move_factor>
      </hot_cold>
    </policies>
  </storage_configuration>
</clickhouse>
```

### C.6 Cache

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `mark_cache_size` | Cache for `.mrk` marks | bytes | 5368709120 (5 GiB) | 5 GiB; more for many large tables | reload ⚠️ VERIFY | Read latency | `MarkCacheMisses` high | RAM not available to queries |
| `index_mark_cache_size` | Marks of skip indexes | bytes | 5368709120 | Default | reload ⚠️ VERIFY | Skip-index reads | Heavy skip-index use | RAM |
| `uncompressed_cache_size` | Cache of decompressed blocks | bytes | 0 (off) | 0; 8–16 GiB only for repeated short queries | reload ⚠️ VERIFY | CPU for hot data | Very repetitive point queries | Large RAM use, low hit rate for scans |
| `use_uncompressed_cache` | Per-query switch | bool | 0 | 0 | dynamic | — | With the above | — |
| `index_uncompressed_cache_size` | Decompressed skip-index blocks | bytes | 0 | 0 | reload | — | — | — |
| `query_cache` (`max_size_in_bytes`, `max_entries`, `max_entry_size_in_bytes`, `max_entry_size_in_rows`) | Server-side result cache | bytes / count | 1073741824 / 1024 / 1048576 / 30000000 | Default | reload | Repeated dashboard queries | Same queries repeat within seconds/minutes | Stale results within TTL |
| `use_query_cache` | Use the query cache in this query | bool | 0 | 1 for dashboard profile | dynamic | — | Dashboards | Staleness |
| `query_cache_ttl` | How long a cached result is valid | seconds | 60 | 60–300 | dynamic | Freshness | — | Longer = staler |
| `page_cache_max_size` (with `use_page_cache_for_disks_without_file_cache`) | Userspace page cache for remote disks | bytes | 0 (off) | 0 unless reading S3 without a filesystem cache | reload ⚠️ VERIFY | Remote reads | Remote reads without a filesystem cache | RAM |
| `columns_cache_size` / `columns_cache_size_to_ram_ratio` | Cache of deserialized columns (newer versions) | bytes / ratio | 2147483648 / 0.1 | Default | reload ⚠️ VERIFY | Repeated reads | — | RAM |
| `cache_size_to_ram_max_ratio` | Shrinks caches on small-RAM hosts | ratio | 0.5 | Default | restart ⚠️ VERIFY | Small VMs | — | — |
| Filesystem cache (`<type>cache</type>` disk) | Local cache in front of S3/Azure disks | bytes | n/a (configured per disk) | 10–20% of the remote data's hot set | restart / reload ⚠️ VERIFY | S3 read latency | Any object-storage disk | Local disk |

### C.7 Query execution (inserts and reads)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `async_insert` | Server-side buffering of small inserts | bool | **1 from 26.2/26.3**; 0 in ≤ 25.8 | 1 for many small producers; 0 for large batch loaders | dynamic | Part count, insert latency | Many clients sending tiny inserts | Data visible only after flush |
| `wait_for_async_insert` | Ack after flush (1) or immediately (0) | bool | 1 | **1** (durable) | dynamic | Durability | Never set 0 for important data | 0 = fire-and-forget, data loss on crash |
| `wait_for_async_insert_timeout` | Max wait for flush | seconds | 120 | Default | dynamic | Client timeouts | — | — |
| `async_insert_max_data_size` | Flush when the buffer reaches this size | bytes | 10485760; Cloud: 104857600 | 10–100 MiB | dynamic | Part size | Larger parts wanted | Higher latency to visibility |
| `async_insert_busy_timeout_max_ms` / `_min_ms` | Flush time bounds (adaptive) | ms | 200 / 50; Cloud max: 1000 | 200–1000 | dynamic | Freshness vs part count | — | — |
| `async_insert_use_adaptive_busy_timeout` | Adapt flush interval to load | bool | 1 | 1 | dynamic | — | — | — |
| `async_insert_max_query_number` | Flush after N queries | count | 450 | Default | dynamic | — | — | — |
| `async_insert_deduplicate` | Dedup retried async inserts (replicated) | bool | 0 | 1 if clients retry | dynamic | Exactly-once-ish | Retries cause duplicates | Keeper load |
| `async_insert_threads` | Threads flushing async buffers | threads | 16 | Default | restart ⚠️ VERIFY | — | — | — |
| `max_insert_block_size` | Rows per block formed from input | rows | 1048449 | Default | dynamic | Part size | — | — |
| `min_insert_block_size_rows` / `_bytes` | Squash small blocks together | rows / bytes | 1048449 / ~256 MiB ⚠️ VERIFY | Default | dynamic | Part count from `INSERT SELECT` | — | Memory |
| `max_partitions_per_insert_block` | Fail inserts touching too many partitions | partitions | 100 | 100 | dynamic | Protects from bad partition keys | Rare backfills (raise for one query) | Raising hides a bad design |
| `max_block_size` | Rows per processing block | rows | 65409 | Default | dynamic | CPU cache efficiency | — | — |
| `optimize_move_to_prewhere` | Auto-move filters to PREWHERE | bool | 1 | 1 | dynamic | Bytes read | — | — |
| `allow_experimental_analyzer` / `enable_analyzer` | New analyzer | bool | 1 (default since 24.3 ⚠️ VERIFY) | 1 | dynamic | Query correctness and speed | Temporarily off if a query regresses | Old analyzer is no longer developed |
| `join_algorithm` | Join implementation | enum | `default` (hash / parallel_hash) ⚠️ VERIFY | Default; `grace_hash` or `partial_merge` for huge right tables | dynamic | Join memory | Joins OOM | Slower |
| `compatibility` | Use defaults of an older version | version | empty | Only during upgrades | dynamic | Everything | Upgrade regressions | Must be removed later |

```sql
-- FoodRun mobile app events: thousands of producers, tiny batches
ALTER USER app_events_writer SETTINGS async_insert = 1, wait_for_async_insert = 1,
    async_insert_busy_timeout_max_ms = 1000, async_insert_max_data_size = 52428800;
-- Nightly loader: big batches, no buffering
ALTER USER nightly_loader SETTINGS async_insert = 0;
```

### C.8 Transactions

ClickHouse has no production-ready multi-statement transactions.
- **Single-insert atomicity:** each insert block is atomic within a partition. Native.
- **Experimental transactions:** `allow_experimental_transactions` (server) together with `BEGIN TRANSACTION … COMMIT` works for MergeTree only. ⚠️ VERIFY status in 26.x. Not recommended for production.
- **Idempotent retries:** `insert_deduplicate` (default 1 for replicated tables) and `insert_deduplication_token` make retries safe.
- **Exactly-once-ish ingestion** comes from `ReplacingMergeTree` + a version column + deduplication tokens, not from transactions.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `insert_deduplicate` | Dedup identical insert blocks (replicated tables) | bool | 1 | 1 | dynamic | Retry safety | Never disable for at-least-once pipelines | Keeper storage for hashes |
| `insert_deduplication_token` | User-supplied dedup token | string | empty | Batch id from your pipeline | dynamic (per insert) | Retry safety for re-split batches | Kafka/Flink batch retries | — |
| `non_replicated_deduplication_window` (table) | Enable dedup on plain MergeTree | blocks | 0 (off) | 100–1000 if retries happen | table | Retry safety on single node | Single node with retries | Memory/disk for hashes |
| `replicated_deduplication_window` (table) | Number of block hashes kept | blocks | 1000 ⚠️ VERIFY (was 100 in older versions) | Default | table | Retry window | Very high insert rates | Keeper size |

### C.9 Replication

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `insert_quorum` | Replicas that must confirm an insert | count / `auto` | 0 (off) | 0; `2` for must-not-lose data | dynamic | Durability | Critical tables (payments) | Insert latency, fails if replicas are down |
| `insert_quorum_parallel` | Allow parallel quorum inserts | bool | 1 | 1 | dynamic | Throughput | — | — |
| `select_sequential_consistency` | Read only quorum-confirmed data | bool | 0 | 0; 1 for read-after-write | dynamic | Consistency | Read-your-writes required | Slower, fails when lagging |
| `max_replica_delay_for_distributed_queries` | Skip replicas lagging more than this | seconds | 300 | 60–300 | dynamic | Stale reads | Freshness-sensitive dashboards | Fewer replicas eligible |
| `fallback_to_stale_replicas_for_distributed_queries` | Use stale replicas when none are fresh | bool | 1 | 1 | dynamic | Availability vs freshness | — | — |
| `load_balancing` | Replica choice for Distributed queries | enum | `random` | `nearest_hostname` or `in_order` for cache locality | dynamic | Cache hit ratio, latency | Multi-AZ setups | Uneven load |
| `distributed_ddl_task_timeout` | Wait for `ON CLUSTER` DDL | seconds | 180 | Default; `0` in Cloud when idled services hang DDL | dynamic | DDL behaviour | Large clusters | — |
| `replicated_max_ratio_of_wrong_parts` (table) | Refuse to start if many parts are broken | ratio | 0.5 ⚠️ VERIFY | Default | table | Safety | — | — |

### C.10 Network

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `tcp_port` / `tcp_port_secure` | Native protocol ports | port | 9000 / 9440 (secure: off unless configured) | 9440 only (TLS) in prod | restart | Clients | Always use TLS across networks | — |
| `http_port` / `https_port` | HTTP interface | port | 8123 / 8443 | 8443 only | restart | HTTP clients, JDBC | — | — |
| `interserver_http_port` / `interserver_https_port` | Replica part fetches | port | 9009 / 9010 | 9010 (TLS) | restart | Replication | — | — |
| `mysql_port` / `postgresql_port` | Wire-protocol compatibility | port | off (9004 / 9005 in sample configs) | Off unless needed | restart | BI tools | Tools that only speak MySQL/PG | Smaller attack surface when off |
| `network_compression_method` | Compression between servers | enum | `LZ4` | `LZ4`; `ZSTD` across regions | dynamic | Egress volume | Cross-region Distributed queries | CPU |
| `max_network_bandwidth_for_all_users` / `max_network_bandwidth` | Throttle network | bytes/s | 0 (no limit) | 0 | dynamic | Fairness | Backups/fetches saturate NIC | — |
| `max_replicated_fetches_network_bandwidth_for_server` | Throttle replica fetches | bytes/s | 0 | Set during rebuilds | reload ⚠️ VERIFY | Replica rebuild impact | New replica catching up | Slower catch-up |

### C.11 Timeouts

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `max_execution_time` | Kill query after N seconds | seconds | 0 (no limit) | 60–300 for dashboards; 3600 for ETL | dynamic | Runaway queries | Always set per profile | Long legit queries fail |
| `timeout_overflow_mode` | `throw` or `break` (return partial) | enum | `throw` | `throw` | dynamic | — | — | `break` gives partial results silently |
| `connect_timeout` / `receive_timeout` / `send_timeout` | Client/inter-server socket timeouts | seconds | 10 / 300 / 300 | Default | dynamic | Slow networks | — | — |
| `http_receive_timeout` / `http_send_timeout` | HTTP socket timeouts | seconds | 30 ⚠️ VERIFY | Default | dynamic | HTTP loads | Slow uploads | — |
| `lock_acquire_timeout` | Wait for table lock (DDL vs query) | seconds | 120 | Default | dynamic | DDL blocking | — | — |
| `idle_connection_timeout` | Close idle native connections | seconds | 3600 | Default | dynamic | Open sockets | — | — |

### C.12 Background jobs (merges, mutations, TTL)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `parts_to_delay_insert` (table) | Slow inserts when a partition has this many active parts | parts | 1000 | Default | table | Back-pressure | Never raise to hide a bad insert pattern | — |
| `parts_to_throw_insert` (table) | Reject inserts ("Too many parts") | parts | 3000 | Default | table | Outage protection | Only briefly during recovery | Raising increases read cost |
| `max_delay_to_insert` (table) | Max insert delay when delaying | seconds | 1 | Default | table | Insert latency | — | — |
| `max_parts_in_total` (table) | Total active parts across partitions | parts | 100000 | Default | table | — | Too many partitions | — |
| `inactive_parts_to_throw_insert` (table) | Reject when too many outdated parts | parts | 0 (off) | Default | table | — | — | — |
| `merge_with_ttl_timeout` (table) | Min interval between TTL-delete merges | seconds | 14400 (4 h) | Default; lower for strict retention | table | Disk reclaim speed | Fast TTL deletion needed | More merges |
| `materialize_ttl_after_modify` (table / setting) | Rewrite existing parts after `MODIFY TTL` | bool | 1 | 0 on huge tables, then `MATERIALIZE TTL` off-peak | dynamic | Huge mutation after TTL change | Large tables | Old data keeps old TTL |
| `mutations_sync` | Wait for mutation to finish | 0/1/2 | 0 (async) | 0; 2 in scripts that need it | dynamic | Script correctness | — | Blocks the client |
| `number_of_free_entries_in_pool_to_execute_mutation` (table) | Keep free slots for merges before running mutations | slots | 20 ⚠️ VERIFY | Default | table | Merge vs mutation priority | — | — |
| `min_age_to_force_merge_seconds` (table) | Force-merge parts older than this | seconds | 0 (off) | 3600 on tables queried with FINAL | table | Fewer parts → cheaper FINAL | ReplacingMergeTree + FINAL | Extra merges |

```sql
ALTER TABLE foodrun.deliveries MODIFY SETTING min_age_to_force_merge_seconds = 3600, ttl_only_drop_parts = 1;
```

### C.13 Logging

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `logger.level` | Server log level | enum | `trace` in shipped config ⚠️ VERIFY | `information` in prod | reload | Log volume | Always in prod | Less detail |
| `logger.size` / `logger.count` | Rotation | size / count | `1000M` / `10` | Default | reload | Disk | — | — |
| `query_log` (`<query_log>` + `log_queries`) | Log every query | section / bool | enabled; `log_queries = 1` | On with TTL | reload / dynamic | Diagnostics | Always on | Disk |
| `query_log.ttl` (`<ttl>event_date + INTERVAL 30 DAY DELETE</ttl>`) | Retention for system log tables | expr | none ⚠️ VERIFY (Cloud sets TTL) | 14–30 days | reload (new table) | Disk | Always set | Shorter history |
| `log_queries_min_query_duration_ms` | Only log slower queries | ms | 0 | 0; 100 on very high-QPS systems | dynamic | Log volume | Huge QPS | Fast queries invisible |
| `log_queries_probability` | Sample query log | ratio | 1 | 1 | dynamic | Volume | Huge QPS | Sampled data |
| `part_log` | Log part creations/merges | section | ⚠️ VERIFY if enabled by default | Enable | reload | Merge analysis | Debugging too-many-parts | Disk |
| `text_log` / `trace_log` / `metric_log` / `asynchronous_metric_log` | System logs | section | varies | Keep metric logs with TTL; disable unneeded ones | reload | Disk, background inserts | Small nodes | Less history |
| `opentelemetry_span_log` | OTel spans | section | on when tracing is used | — | reload | Tracing | — | — |

```xml
<clickhouse>
  <logger><level>information</level><size>500M</size><count>10</count></logger>
  <query_log>
    <database>system</database><table>query_log</table>
    <ttl>event_date + INTERVAL 30 DAY DELETE</ttl>
    <flush_interval_milliseconds>7500</flush_interval_milliseconds>
  </query_log>
  <trace_log remove="1"/>   <!-- only if you don't use the sampling profiler -->
</clickhouse>
```

### C.14 Security

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `access_control_improvements` + `users_without_row_policies_can_read_rows` | Safe defaults for row policies | section | ⚠️ VERIFY defaults (`true` in new configs) | Keep the secure option | restart | Row security | Using row policies | — |
| `user_directories` (`local_directory`, `ldap`) | Where SQL-created users live / external users | section | `users_xml` + `local_directory` | Add `ldap` if needed | restart | AuthN | Central identity | — |
| `openSSL.server` (`certificateFile`, `privateKeyFile`, `verificationMode`) | TLS for server ports | section | not configured | Certificates from your CA | restart | Encryption in transit | Always in prod | Cert management |
| `default_password_type` | Hash used for new passwords | enum | `sha256_password` ⚠️ VERIFY | `sha256_password` or `bcrypt_password` | dynamic ⚠️ VERIFY | Password storage | — | bcrypt is slower to verify |
| `allow_plaintext_password` / `allow_no_password` | Allow weak passwords | bool | 1 / 1 ⚠️ VERIFY | **0 / 0** | restart ⚠️ VERIFY | Security | Production | Breaks legacy users |
| `readonly` (setting) | 1 = read-only, 2 = read + set settings | 0/1/2 | 0 | 1 for BI service users | dynamic | Safety | Read-only roles | — |
| `allow_ddl` | Allow DDL | bool | 1 | 0 for app users | dynamic | Safety | — | — |
| Settings constraints (`<constraints>` / `CONSTRAINT ... MIN/MAX/READONLY` in profiles) | Stop users raising limits | — | none | Set on every limit you rely on | dynamic | Limits actually enforced | Always | — |

### C.15 Resource limits (query complexity, quotas, workloads)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `max_rows_to_read` / `max_bytes_to_read` | Abort queries that would scan too much | rows / bytes | 0 | Dashboards: e.g. 1e10 rows | dynamic | Runaway scans | Self-service users | Legit big queries fail |
| `read_overflow_mode` | `throw` or `break` | enum | `throw` | `throw` | dynamic | — | — | — |
| `max_result_rows` / `max_result_bytes` | Limit result size | rows / bytes | 0 | 1e6 rows for BI | dynamic | Client OOM | Ad-hoc tools | — |
| `max_rows_to_group_by` + `group_by_overflow_mode` | Limit distinct groups | rows | 0 | — | dynamic | Memory | — | `any` mode gives approximate results |
| `max_partitions_to_read` | Fail queries reading too many partitions | partitions | -1 (no limit) | 100 for dashboards on monthly partitions | dynamic | Full scans | — | — |
| `force_primary_key` / `force_index_by_date` | Fail queries that can't use the primary key / date index | bool | 0 | 1 for app users on big tables | dynamic | Prevents full scans | Large shared tables | Ad-hoc friction |
| Quotas (`CREATE QUOTA`) | Limits per interval: queries, errors, result_rows, read_rows, execution_time; from 26.11 any profile event | per interval | none | Per role | dynamic | Fair usage, cost | Multi-tenant | — |
| Workload scheduling (`CREATE RESOURCE`, `CREATE WORKLOAD`, `workload` setting) | Share CPU/IO between workloads with weights, priorities and limits | — | none | `etl` vs `bi` workloads | dynamic | Isolation | Mixed load on one cluster | Setup complexity |
| `workloads_respect_server_memory_limit` | Let workload scheduling consider server memory | bool | 0 | 0 ⚠️ VERIFY maturity | runtime | — | — | — |
| `max_table_size_to_drop` / `max_partition_size_to_drop` (server) | Block accidental big drops | bytes | 50000000000 (50 GB); Cloud table drop: 1 TB | Default | reload | Safety | — | Needs a flag file / setting override to drop large tables |

```sql
CREATE RESOURCE cpu_res (MASTER THREAD, WORKER THREAD);
CREATE WORKLOAD all;
CREATE WORKLOAD etl IN all SETTINGS weight = 3;
CREATE WORKLOAD bi  IN all SETTINGS weight = 1, max_concurrent_threads = 32;
-- route a user's queries
ALTER USER grafana_ro SETTINGS workload = 'bi';
ALTER USER nightly_loader SETTINGS workload = 'etl';

CREATE QUOTA bi_quota FOR INTERVAL 1 hour MAX queries = 5000, read_rows = 50000000000 TO grafana_ro;
```

⚠️ VERIFY the exact `CREATE RESOURCE` syntax for your version (CPU resources were added after IO resources). See the [workload scheduling page](https://clickhouse.com/docs/operations/workload-scheduling).

**Official docs:** [Session settings](https://clickhouse.com/docs/operations/settings/settings) · [Server settings](https://clickhouse.com/docs/operations/server-configuration-parameters/settings) · [MergeTree settings](https://clickhouse.com/docs/operations/settings/merge-tree-settings) · [Query complexity](https://clickhouse.com/docs/operations/settings/query-complexity) · [Memory overcommit](https://clickhouse.com/docs/operations/settings/memory-overcommit) · [Constraints on settings](https://clickhouse.com/docs/operations/settings/constraints-on-settings) · [Quotas](https://clickhouse.com/docs/operations/quotas) · [Workload scheduling](https://clickhouse.com/docs/operations/workload-scheduling) · [Async inserts](https://clickhouse.com/docs/optimize/asynchronous-inserts)

---

## D. Connection Management & Pooling

**The main idea:** in ClickHouse a connection is cheap. A *query* is expensive, because one query can use every core (`max_threads`). So you size for **concurrent queries**, not for connections. Many short dashboard queries are fine. Many heavy scans at the same moment are not.

### D.1 The eight pooling questions

| # | Question | Supported? | How | Config | Command / check |
|---|---|---|---|---|---|
| 1 | Is there a built-in server-side pooler (like PgBouncer)? | **No** | Each native TCP connection is a session. Each HTTP request is stateless unless you pass `session_id`. The server limits concurrency, not pooling. | `max_connections`, `max_concurrent_queries`, `max_concurrent_queries_for_user` (C.3) | `SELECT metric, value FROM system.metrics WHERE metric LIKE '%Connection%'` |
| 2 | Is there a recommended external pooler or proxy? | Yes: `External tool (OSS)` | **chproxy** (HTTP only) handles per-user limits, queueing, caching and spreading load over replicas. HAProxy, Nginx and Envoy handle plain HTTP or TCP load balancing. | chproxy `config.yml` (D.4) | `curl http://chproxy:9090/metrics` |
| 3 | Do drivers pool on the client side? | Yes, in the driver | clickhouse-go v2 (`MaxOpenConns`, `MaxIdleConns`, `ConnMaxLifetime`), JDBC with HikariCP, clickhouse-connect (urllib3 pool manager) | Driver options (D.5) | Driver metrics; `system.processes` grouped by `user` |
| 4 | What are the maximum connections and how do you size them? | `Native` | `max_connections` is a hard socket limit. The real limit that matters is `max_concurrent_queries`. | Server config | `SELECT value FROM system.server_settings WHERE name IN ('max_connections','max_concurrent_queries')` |
| 5 | How are idle connections closed? | `Native` | HTTP: `keep_alive_timeout`. Native TCP: the `idle_connection_timeout` session setting (default 3600 s ⚠️ VERIFY). TCP keep-alive probes: `tcp_keep_alive_timeout`. | Server config / profile | `SELECT name, value FROM system.settings WHERE name IN ('idle_connection_timeout','tcp_keep_alive_timeout')` |
| 6 | How do you spot connection leaks? | `Native` | Watch the `TCPConnection` / `HTTPConnection` gauges over time, and count `system.processes` by `client_hostname`. | — | J.4 queries 1 and 2 |
| 7 | Session and transaction mode? | Partial | HTTP sessions (`session_id` + `session_timeout`, default 60 s) are **pinned to one server**. Temporary tables and `SET` need them. Behind a load balancer, use sticky routing or avoid sessions. | URL params `session_id`, `session_timeout`, `session_check` | `curl 'http://ch:8123/?session_id=abc&query=SELECT+1'` |
| 8 | Managed-service specifics? | `Managed-service only` | Cloud endpoints sit behind a load balancer (HTTPS 8443, native TLS 9440). **Idled services wake on the first connection**, which takes a few seconds, so clients need retries and a generous connect timeout. With compute-compute separation, each service in a warehouse has its own endpoint (E.g. writers vs. BI). | Cloud console: idling and scaling | Cloud console → service → Connect |

> ⚠️ Danger: Do not put a TCP load balancer in front of native-protocol **writes** and expect `insert_deduplicate` to cover client retries everywhere. A retry sent to a *different replica* is still deduplicated for Replicated tables, because the block hashes live in Keeper. It is **not** deduplicated for non-replicated MergeTree. Use Replicated tables, or async inserts with deduplication, before you rely on retries.

### D.2 Where the limits live

```text
Client pool (driver)  →  [optional chproxy / LB]  →  ClickHouse server
 MaxOpenConns per pod       per-user concurrency,        max_connections         (sockets)
                            queue, cache                 max_concurrent_queries  (running queries)
                                                         ..._for_user / profile  (per user)
                                                         workload scheduling     (CPU/IO share, C.15)
```

When a server-side limit is hit, the query fails with `TOO_MANY_SIMULTANEOUS_QUERIES` (error 202). It waits at most `queue_max_wait_ms` first, and that setting defaults to 0, so in practice the query fails at once. If you want queueing, put it in **chproxy** (`max_queue_size`, `max_queue_time`) or in your app. From 25.x you can also use **workload scheduling** with `max_concurrent_threads` / `max_waiting_queries` on a workload ⚠️ VERIFY (version and exact names).

### D.3 Sizing rule

1. **Heavy queries:** `concurrent_heavy ≈ physical_cores ÷ max_threads_per_query`. Example: 32 cores with `max_threads = 8` gives about 4 heavy scans at full speed. More than that and they time-slice and all get slower.
2. **Light dashboard queries** (under 100 ms, reading few granules): 20–50 per node is normal.
3. **App pool size:** `pool_per_instance = ceil(target_concurrency_for_this_user ÷ app_instances)`. The sum over all pods must stay at or below `max_concurrent_queries_for_user` for that user.
4. **Writers:** use **few connections with big batches**. 1–4 insert connections per table per node is plenty. If you have many small writers, use async inserts (C.7) so the server batches for you.
5. **Headroom:** keep `max_concurrent_queries_for_all_users` a little below `max_concurrent_queries` so an admin can still log in during an incident.

### D.4 External pooler: chproxy (`External tool (OSS)`, MIT)

chproxy is an HTTP proxy written for ClickHouse. It maps outside users to inside users, limits concurrency per user, queues requests, spreads load over replicas (and skips unhealthy ones), and can cache responses.

```yaml
# /etc/chproxy/config.yml  -- FoodRun dashboards (field names ⚠️ VERIFY against chproxy docs for your version)
server:
  http:
    listen_addr: ":9090"
    allowed_networks: ["10.20.0.0/16"]        # BI subnet only

users:
  - name: "bi_dashboard"                     # what Grafana/Metabase log in as
    password: "${BI_PROXY_PASSWORD}"           # chproxy expands env vars in config ⚠️ VERIFY
    to_cluster: "foodrun"
    to_user: "grafana_ro"                    # real ClickHouse user (read-only role)
    max_concurrent_queries: 30
    max_execution_time: 60s
    requests_per_minute: 1200
    max_queue_size: 200                      # queue instead of failing with error 202
    max_queue_time: 15s
    cache: "dash_cache"

clusters:
  - name: "foodrun"
    nodes: ["ch-1:8123", "ch-2:8123"]        # both replicas of shard 1
    heartbeat:
      interval: 5s
      timeout: 2s
    users:
      - name: "grafana_ro"
        password: "${GRAFANA_RO_PASSWORD}"
        max_concurrent_queries: 40

caches:
  - name: "dash_cache"
    mode: "file_system"
    file_system:
      dir: "/var/cache/chproxy"
      max_size: 2Gb
    expire: 30s
```

What it buys you: BI tools that open 50 tabs at once get queued instead of failing. Dead replicas are skipped. Repeated panels hit the proxy cache. It does **not** handle the native TCP protocol.

### D.5 Driver pools (FoodRun examples)

**Go — clickhouse-go v2 (native protocol, writer service):**

```go
conn, err := clickhouse.Open(&clickhouse.Options{
    Addr: []string{"ch-1:9000", "ch-2:9000"},
    Auth: clickhouse.Auth{
        Database: "foodrun",
        Username: "app_events_writer",
        Password: os.Getenv("CH_PASSWORD"),
    },
    ConnOpenStrategy: clickhouse.ConnOpenRoundRobin, // spread pods over replicas
    MaxOpenConns:     4,                             // writers: few conns, big batches
    MaxIdleConns:     2,
    ConnMaxLifetime:  time.Hour,                     // recycle so new replicas get traffic
    DialTimeout:      10 * time.Second,              // Cloud: allow time to wake from idle
    Compression:      &clickhouse.Compression{Method: clickhouse.CompressionLZ4},
    Settings: clickhouse.Settings{
        "async_insert":          1,
        "wait_for_async_insert": 1, // durable ack; 0 = fire-and-forget (can lose data)
    },
})
```

**Python — clickhouse-connect (HTTP, dashboard API):**

```python
import os, clickhouse_connect
from clickhouse_connect.driver import httputil

pool = httputil.get_pool_manager(maxsize=16, num_pools=2)   # ⚠️ VERIFY argument names
client = clickhouse_connect.get_client(
    host="abc123.eu-west-1.aws.clickhouse.cloud", port=8443, secure=True,
    username="grafana_ro", password=os.environ["CH_PASSWORD"],
    database="foodrun", pool_mgr=pool,
    connect_timeout=10, send_receive_timeout=60,
    settings={"max_execution_time": 30, "use_query_cache": 1},
)
```

**Java — clickhouse-java JDBC + HikariCP:**

```properties
jdbcUrl=jdbc:clickhouse://ch-1:8123,ch-2:8123/foodrun?ssl=false   # multi-host failover ⚠️ VERIFY URL form for your driver version
username=nightly_loader
maximumPoolSize=6
minimumIdle=1
idleTimeout=300000
maxLifetime=1800000           # keep below LB / keep_alive idle timeouts
connectionTimeout=15000
```

### D.6 Load balancing across replicas

| Layer | How | Notes |
|---|---|---|
| Client | Several hosts in the driver plus round-robin or random | Simplest. Recycle connections (`ConnMaxLifetime`) so a recovered replica gets traffic again. |
| Proxy | chproxy, HAProxy, cloud LB | Health checks. Use `GET /ping` or `/replicas_status` on port 8123. |
| Inside a `Distributed` query | `load_balancing` setting: `random` (default), `nearest_hostname`, `in_order`, `first_or_random`, `round_robin`, `hostname_levenshtein_distance` ⚠️ VERIFY | Chooses which replica of each shard serves the sub-query. `max_replica_delay_for_distributed_queries` (default 300 s) skips lagging replicas. |
| Cloud | Built-in endpoint LB | `Managed-service only`. Each service in a warehouse has its own hostname. |

```bash
# Health check endpoints (self-managed, HTTP port)
curl -s http://ch-1:8123/ping                       # "Ok." if the process is up
curl -s 'http://ch-1:8123/replicas_status'          # "Ok." if no replica is too far behind
```

### D.7 Full FoodRun example (medium production)

- **Shape:** 2 shards × 2 replicas, 32 cores and 128 GiB per node.
- **Users:** 3 writer pods (`app_events_writer`), 6 API pods (dashboard queries), Grafana through chproxy, and 1 nightly batch job.

| Caller | Path | Pool per instance | Total | Server cap |
|---|---|---|---|---|
| app_events_writer (3 pods) | native 9000, round-robin | 4 | 12 | profile `max_concurrent_queries_for_user = 20` |
| API (6 pods) | HTTP 8123 via internal LB | 5 | 30 | `dashboard_profile` cap 40 |
| Grafana (via chproxy) | HTTP 9090 → 8123 | proxy limit 30 + queue 200 | 30 | `grafana_ro` cap 40 |
| nightly_loader | native 9000 | 2 | 2 | cap 4, `max_threads = 16` |
| **Server** | — | — | ~74 | `max_concurrent_queries = 150`, `..._for_all_users = 140`, `max_connections = 4096` |

```xml
<!-- /etc/clickhouse-server/users.d/foodrun_limits.xml -->
<clickhouse>
  <profiles>
    <dashboard_profile>
      <max_concurrent_queries_for_user>40</max_concurrent_queries_for_user>
      <max_execution_time>30</max_execution_time>
      <max_threads>4</max_threads>              <!-- many light queries share cores -->
      <use_query_cache>1</use_query_cache>
      <query_cache_ttl>60</query_cache_ttl>
    </dashboard_profile>
  </profiles>
</clickhouse>
```

**Official docs:** [Server settings (max_connections, max_concurrent_queries, keep_alive_timeout)](https://clickhouse.com/docs/operations/server-configuration-parameters/settings) · [Session settings (load_balancing, idle_connection_timeout)](https://clickhouse.com/docs/operations/settings/settings) · [HTTP interface (sessions, /ping, /replicas_status)](https://clickhouse.com/docs/interfaces/http) · [Native TCP interface](https://clickhouse.com/docs/interfaces/tcp) · [Language clients](https://clickhouse.com/docs/integrations/language-clients) · [Workload scheduling](https://clickhouse.com/docs/operations/workload-scheduling) · chproxy: https://www.chproxy.org/

---

## E. Caching & Resource Optimization

ClickHouse has **many small caches, each for a different layer**, rather than one big buffer pool. The OS page cache is still important: ClickHouse reads local files through it. So do not give all RAM to ClickHouse caches.

### E.1 Cache map

| Cache | Layer | Type | Default | Config | Enable / disable | Invalidation / TTL |
|---|---|---|---|---|---|---|
| **Mark cache** | Granule offsets (`.mrk*`) | `Native` | 5 GiB | `mark_cache_size` (server) | Always on | LRU/SLRU. Entries drop when parts are merged away. |
| **Index mark cache** | Skip-index marks | `Native` | 5 GiB | `index_mark_cache_size` | Always on | Same as above |
| **Primary index cache** | Primary key (`primary.idx`) in memory | `Native` | ⚠️ VERIFY (newer versions can load the PK lazily and cache it) | `primary_index_cache_size`, `use_primary_key_cache` (MergeTree) ⚠️ VERIFY | MergeTree setting | Part lifetime |
| **Uncompressed cache** | Decompressed blocks | `Native` | 0 (off) | `uncompressed_cache_size` + `use_uncompressed_cache = 1` | Per query/profile | LRU. Only small reads (≤ `merge_tree_max_rows_to_use_cache`) fill it. |
| **Query result cache** | Final result sets | `Native` | 1 GiB, off per query | `<query_cache>` + `use_query_cache` | Per query/profile | **TTL only** (`query_cache_ttl`, 60 s). It is **not** invalidated when data changes. |
| **Query condition cache** | Which granules matched a `WHERE` filter | `Native` (25.3+) | On (`use_query_condition_cache`) ⚠️ VERIFY default per version | `query_condition_cache_size` ⚠️ VERIFY | Per query | Tied to part names. New parts are evaluated fresh. |
| **Filesystem cache** | Local SSD copy of object-storage (S3/GCS/Azure) data | `Native` | Off until you configure a `cache` disk | `<type>cache</type>` disk, `enable_filesystem_cache` | Disk config + per query | LRU/SLRU by size. Parts are immutable, so there are no stale reads. |
| **Userspace page cache** | RAM cache for remote reads that bypass the OS cache | `Native` (24.x+) | Off | `page_cache_max_size` (server), `use_page_cache_for_disks_without_file_cache` | Per query | LRU |
| **OS page cache** | Local disk files | OS | All free RAM | Linux | — | Kernel |
| **Compiled expression cache** | JIT-compiled expressions | `Native` | 128 MiB ⚠️ VERIFY | `compiled_expression_cache_size`, `compile_expressions` | Per query | LRU |
| **Schema inference cache** | Inferred schemas for `s3()`/`file()` | `Native` | On | `schema_inference_use_cache_for_s3` etc. | Per query | File modification time |
| **DNS cache** | Host names of replicas and endpoints | `Native` | On | `dns_cache_update_period` | — | `SYSTEM DROP DNS CACHE` |
| **Managed cache (Cloud)** | SharedMergeTree on object storage with local SSD cache | `Managed-service only` | Managed | Not configurable (managed); some query-level settings still apply | — | Managed |

> **Note on "columns cache":** some newer releases talk about caching deserialized columns. I could not confirm a stable setting name for it in the docs on 2026-12-17. ⚠️ VERIFY in `system.server_settings WHERE name ILIKE '%cache%'` on your version before you depend on it.

### E.2 Mark cache (the one that matters most)

- **How it works:** to read a granule, ClickHouse needs its offset in the column file. The `.mrk` files hold those offsets. The mark cache keeps them in RAM, so a query does not read mark files from disk every time.
- **Memory cost:** about 2 × 8 bytes per granule per column (more for compact or wide parts). A table with 10 billion rows, 8,192 rows per granule and 50 columns has about 1.2 million granules × 50 columns × 16 B ≈ 1 GiB of marks.
- **When to grow it:** `MarkCacheMisses` keeps rising during steady query load and `MarkCacheBytes` sits at the limit.

```sql
-- Hit ratio since server start
SELECT
    sumIf(value, event = 'MarkCacheHits')   AS hits,
    sumIf(value, event = 'MarkCacheMisses') AS misses,
    round(hits / nullIf(hits + misses, 0), 4) AS hit_ratio
FROM system.events
WHERE event IN ('MarkCacheHits', 'MarkCacheMisses');

-- Current size of the main caches
SELECT metric, formatReadableSize(value) AS size
FROM system.asynchronous_metrics
WHERE metric IN ('MarkCacheBytes', 'UncompressedCacheBytes', 'QueryCacheBytes',
                 'IndexMarkCacheBytes', 'FilesystemCacheBytes')   -- names ⚠️ VERIFY per version
ORDER BY metric;
```

**Target:** above 0.95 on a warm server. A low ratio right after a restart is normal.

### E.3 Uncompressed cache

- **How it works:** keeps *decompressed* blocks, so a repeated small read skips decompression.
- **Use it when:** you have many short, repeated point lookups on hot data (for example, "status of order X" on `foodrun.orders`).
- **Do not use it when:** queries scan large ranges. Big reads do not fill it anyway (`merge_tree_max_rows_to_use_cache`, `merge_tree_max_bytes_to_use_cache`), and it takes RAM from queries and the OS cache.
- **Monitor:** `UncompressedCacheHits` / `UncompressedCacheMisses` in `system.events`.

```xml
<!-- config.d/uncompressed_cache.xml -->
<clickhouse><uncompressed_cache_size>8589934592</uncompressed_cache_size></clickhouse>
```
```sql
-- Turn it on only for the lookup profile
ALTER SETTINGS PROFILE dashboard_profile SETTINGS use_uncompressed_cache = 1;
```

### E.4 Query result cache

- **How it works:** stores the final result keyed on the query's AST and the settings that affect the result. The cache is checked only if `use_query_cache = 1`.
- **Consistency:** results are **not** invalidated when new data arrives. They expire after `query_cache_ttl`. Use it only where results may be 1–5 minutes stale (dashboards).
- **Non-deterministic functions** such as `now()` and `rand()`: by default the query throws an error instead of caching (`query_cache_nondeterministic_function_handling = 'throw'`). Set it to `'save'` or `'ignore'` deliberately.
- **Only cache expensive queries:** `query_cache_min_query_duration` (ms) and `query_cache_min_query_runs` (run N times before caching).
- **Isolation:** entries are private to a user by default (`query_cache_share_between_users = 0`). Row policies are respected. Keep it that way for multi-tenant data.

```xml
<!-- config.d/query_cache.xml -->
<clickhouse>
  <query_cache>
    <max_size_in_bytes>2147483648</max_size_in_bytes>   <!-- 2 GiB -->
    <max_entries>2048</max_entries>
    <max_entry_size_in_bytes>10485760</max_entry_size_in_bytes>
    <max_entry_size_in_rows>1000000</max_entry_size_in_rows>
  </query_cache>
</clickhouse>
```

```sql
-- Grafana panel: deliveries per city in the last hour
SELECT city, count() AS deliveries
FROM foodrun.deliveries
WHERE delivered_at >= toStartOfHour(now()) - INTERVAL 1 HOUR
GROUP BY city
SETTINGS use_query_cache = 1, query_cache_ttl = 60,
         query_cache_nondeterministic_function_handling = 'save',
         query_cache_min_query_duration = 200;

SELECT query, result_size, stale, expires_at FROM system.query_cache;   -- what is cached
SYSTEM DROP QUERY CACHE;                                                   -- clear it
```

**Monitor:** `QueryCacheHits` / `QueryCacheMisses` in `system.events`. In `system.query_log`, the `query_cache_usage` column shows `Read`, `Write` or `None`.

### E.5 Filesystem cache (object storage)

- **How it works:** a `cache` disk wraps an `s3` / `gcs` / `azure_blob_storage` disk and keeps recently read file segments on local SSD. Parts never change, so the cache never serves stale data.
- **Where it matters:** S3-backed cold tiers (see C.5) and S3-only tables. In ClickHouse Cloud it is managed for you.

```xml
<!-- config.d/storage_s3_cache.xml -->
<clickhouse>
  <storage_configuration>
    <disks>
      <s3_cold>
        <type>s3</type>
        <endpoint>https://foodrun-ch-cold.s3.eu-west-1.amazonaws.com/data/</endpoint>
        <use_environment_credentials>true</use_environment_credentials>
      </s3_cold>
      <s3_cold_cache>
        <type>cache</type>
        <disk>s3_cold</disk>
        <path>/var/lib/clickhouse/disks/s3_cold_cache/</path>
        <max_size>200Gi</max_size>
        <cache_on_write_operations>1</cache_on_write_operations>  <!-- fill on insert/merge -->
      </s3_cold_cache>
    </disks>
  </storage_configuration>
</clickhouse>
```

```sql
-- Hit ratio by bytes
SELECT
    sumIf(value, event = 'CachedReadBufferReadFromCacheBytes')  AS from_cache,
    sumIf(value, event = 'CachedReadBufferReadFromSourceBytes') AS from_s3,
    round(from_cache / nullIf(from_cache + from_s3, 0), 3)        AS byte_hit_ratio
FROM system.events;

SELECT cache_name, formatReadableSize(sum(size)) FROM system.filesystem_cache GROUP BY cache_name;
SYSTEM DROP FILESYSTEM CACHE;   -- clears all; use the cache name to clear one
```

Useful per-query settings: `enable_filesystem_cache`, `read_from_filesystem_cache_if_exists_otherwise_bypass_cache` (good for one-off backfills that should not push out hot data), `enable_filesystem_cache_on_write_operations`, `filesystem_cache_max_download_size` ⚠️ VERIFY.

### E.6 Userspace page cache

This is for remote reads that have **no** filesystem cache. It keeps data in RAM instead of on local disk. Turn on with `page_cache_max_size` (server) plus `use_page_cache_for_disks_without_file_cache = 1` (query or profile). Monitor `PageCacheHits` / `PageCacheMisses` ⚠️ VERIFY event names. Most self-managed clusters on local NVMe do not need it.

### E.7 Pre-computed results: materialized views, projections, dictionaries

These are the biggest "caches" in ClickHouse. They do the work once at insert time (or on a schedule) instead of at every query.

| Feature | Label | How it stays fresh | Memory / storage cost | Best for |
|---|---|---|---|---|
| **Incremental MV** (`TO` target table) | `Native` | Runs on every insert into the source table (only the new block) | Extra table on disk | Rollups: orders per restaurant per minute |
| **Refreshable MV** (`REFRESH EVERY 10 MINUTE`) | `Native` | Re-runs the whole query on a schedule | Extra table | Joins and full recomputes, top-N lists |
| **Projection** | `Native` | Maintained inside each part, chosen by the optimizer | Extra columns inside each part | A second sort order or a pre-aggregation on the same table |
| **Dictionary** | `Native` | `LIFETIME(MIN 300 MAX 600)` reload from a source | RAM (layout `HASHED`, `FLAT`, `RANGE_HASHED`, ...) | Small dimension lookups: restaurant → city |
| **Skip index** | `Native` | Built per part | Small | Filters on non-key columns (see F) |

```sql
-- Dictionary: restaurants (dimension) kept in RAM, refreshed every 5–10 minutes
CREATE DICTIONARY foodrun.restaurant_dict
(
    restaurant_id UInt64,
    name          String,
    city          LowCardinality(String)
)
PRIMARY KEY restaurant_id
SOURCE(CLICKHOUSE(DB 'foodrun' TABLE 'restaurants'))
LIFETIME(MIN 300 MAX 600)
LAYOUT(HASHED());

SELECT dictGet('foodrun.restaurant_dict', 'city', restaurant_id) AS city, count()
FROM foodrun.orders
WHERE order_date = today()
GROUP BY city;

-- Memory used by dictionaries
SELECT name, status, formatReadableSize(bytes_allocated) AS ram, element_count, last_successful_update_time
FROM system.dictionaries;
```

MV syntax and the Kafka → MV pattern are already in the [command file](../clickhouse.md). Section F.6 covers when to pick an MV and when to pick a projection.

### E.8 Choosing a cache

| Symptom | Try first | Then |
|---|---|---|
| The same dashboard query runs 100× per minute | Query cache (TTL 30–60 s) or chproxy cache | Incremental MV for the rollup |
| Point lookups are slow but scan little data | Check `MarkCacheMisses` | Uncompressed cache for that profile |
| S3 cold-tier reads are slow | Filesystem cache on local SSD | Move hot partitions back with TTL (C.5) |
| A JOIN to a small dimension table is slow | Dictionary + `dictGet` | `join_algorithm` tuning (F) |
| One filter column is not in `ORDER BY` | Skip index | Projection with another sort order |

### E.9 Clearing caches (testing only)

```sql
SYSTEM DROP MARK CACHE;
SYSTEM DROP UNCOMPRESSED CACHE;
SYSTEM DROP QUERY CACHE;
SYSTEM DROP FILESYSTEM CACHE;
SYSTEM DROP COMPILED EXPRESSION CACHE;
SYSTEM RELOAD DICTIONARY foodrun.restaurant_dict;
```

> ⚠️ Danger: Dropping caches on a busy production server sends every query to disk or S3 at once. Latency spikes and S3 request costs go up. Do it only on a test node or during a quiet window, and only when you are measuring cold-cache performance.

**Official docs:** [Caches overview](https://clickhouse.com/docs/operations/caches) · [Query cache](https://clickhouse.com/docs/operations/query-cache) · [Storing data / external disks and cache](https://clickhouse.com/docs/operations/storing-data) · [Server settings (cache sizes)](https://clickhouse.com/docs/operations/server-configuration-parameters/settings) · [Dictionaries](https://clickhouse.com/docs/sql-reference/dictionaries) · [Refreshable MVs](https://clickhouse.com/docs/materialized-view/refreshable-materialized-view) · [Projections](https://clickhouse.com/docs/data-modeling/projections) · [SYSTEM statements](https://clickhouse.com/docs/sql-reference/statements/system)

---

## F. Performance Tuning

**The main idea:** in ClickHouse, speed comes from **reading less**. That means fewer parts, fewer granules, fewer columns and fewer bytes per column. Most tuning is table design: `ORDER BY`, `PARTITION BY`, data types and codecs. Server knobs matter much less.

### F.1 Method: measure, change one thing, measure again

1. Find the expensive queries in `system.query_log` (J.4 query 5).
2. Run `EXPLAIN indexes = 1` to see how many parts and granules survive each index (F.3).
3. Check `read_rows` / `read_bytes` against the result size. Reading 1 billion rows to return 10 rows usually means the key is wrong for this query.
4. Fix in this order: **key and partition design → data types and codecs → skip indexes or projections → MVs → settings**.
5. Re-run with `SETTINGS log_comment = 'tune-v2'` and compare the two `query_log` rows.

### F.2 Primary key (ORDER BY) design

The sparse primary index stores one entry per granule (8,192 rows by default). A filter can skip granules only for **a prefix of the `ORDER BY` key**. The basic `CREATE TABLE` is in the [command file](../clickhouse.md). These are the design rules:

| Rule | Why | FoodRun example |
|---|---|---|
| Put columns you filter on most at the front | Prefix filters prune the most granules | `restaurant_id` first for restaurant dashboards |
| Low-cardinality columns before high-cardinality ones | Better pruning and better compression | `(city, restaurant_id, order_date, order_id)` |
| Time usually goes after the main entity | Range filters still prune inside each entity | `order_date` after `restaurant_id` |
| Keep it short (3–5 columns) | The primary index stays in RAM | Do not add `customer_email` |
| `PRIMARY KEY` can be a prefix of `ORDER BY` | Smaller index, same sort | `PRIMARY KEY (city, restaurant_id)` |
| One table cannot serve every access path | There is only one sort order | Use a projection or MV for "by courier_id" (F.6) |

**Partitioning is not indexing.** Partition by month (or by day only if you have huge daily volume and TTL by day). Aim for fewer than about 1,000 partitions per table. Never partition by a high-cardinality column like `restaurant_id`. That creates too many parts (N.13).

### F.3 Reading an `EXPLAIN indexes = 1` plan

```sql
EXPLAIN indexes = 1
SELECT restaurant_id, sum(total_amount)
FROM foodrun.orders
WHERE restaurant_id = 42
  AND order_date >= '2026-12-01'
  AND status = 'cancelled'
GROUP BY restaurant_id;
```

Typical output (numbers shortened). The arrows are notes, not part of the output:

```text
Expression ((Project names + Projection))
  Aggregating
    Expression (Before GROUP BY)
      Expression
        ReadFromMergeTree (foodrun.orders)
        Indexes:
          MinMax                                   ← min/max of partition-key columns per part
            Keys: order_date
            Condition: (order_date in [20788, +Inf))
            Parts: 12/40                           ← 28 parts skipped without opening them
            Granules: 3100/98000
          Partition                                ← partition pruning (toYYYYMM(order_date))
            Keys: toYYYYMM(order_date)
            Parts: 12/40
            Granules: 3100/98000
          PrimaryKey                               ← sparse index on ORDER BY prefix
            Keys: restaurant_id, order_date
            Condition: and((restaurant_id in [42, 42]), (order_date in [20788, +Inf)))
            Parts: 12/12
            Granules: 14/3100                      ← the big win: 3100 → 14 granules
          Skip
            Name: idx_status                       ← skip index (set) on status
            Description: set GRANULARITY 4
            Parts: 6/12
            Granules: 8/14                         ← final: ~8 × 8192 rows read
```

How to read it:

- **Good plan:** each index step makes the `Granules` count much smaller. The final granule count × `index_granularity` is roughly how many rows are read.
- **Bad plan:** `PrimaryKey ... Granules: 3100/3100`. The filter is not on a key prefix (for example, only `status` or only `order_date` when `restaurant_id` comes first).
- **No `Indexes:` block at all:** the filter wraps the key column in a function the index cannot use, or the table is not MergeTree.
- `WHERE` conditions move to **PREWHERE** automatically (`optimize_move_to_prewhere = 1`). This reads the filter columns first and the other columns only for rows that match.

Other EXPLAIN forms:

```sql
EXPLAIN ESTIMATE SELECT ...;            -- parts / rows / marks per table, without running it
EXPLAIN PIPELINE SELECT ...;            -- processors and threads (parallelism)
EXPLAIN actions = 1 SELECT ...;         -- expressions per step (find costly functions)
EXPLAIN SYNTAX SELECT ...;              -- the query after rewrites (old analyzer)
EXPLAIN QUERY TREE SELECT ...;          -- the analyzer's query tree (new analyzer)
```

### F.4 Skip (data-skipping) indexes

| Type | Good for | Not for | Notes |
|---|---|---|---|
| `minmax` | Columns that rise with the sort key (timestamps, ids) | Random values | Very cheap |
| `set(N)` | Few distinct values per granule block (`status`) | High-cardinality columns | `N` caps distinct values stored |
| `bloom_filter` | Equality / `IN` on high-cardinality columns (`courier_id`) | Ranges | Has false positives; tune the rate |
| **`text` index** (GA in 26.2) | Full-text search on `String` columns: `hasToken`, `searchAny`, `searchAll` ⚠️ VERIFY function names | Numeric columns | Replaces `tokenbf_v1` / `ngrambf_v1` for full-text, which are deprecated for that use |
| `vector_similarity` | ANN search on embeddings | Exact filters | Separate feature, see docs |

```sql
ALTER TABLE foodrun.orders ADD INDEX idx_courier courier_id TYPE bloom_filter(0.01) GRANULARITY 4;
ALTER TABLE foodrun.orders MATERIALIZE INDEX idx_courier;      -- builds for old parts (a mutation)

-- Is the index used?  Check the Skip block in EXPLAIN indexes = 1, and:
SELECT table, name, type_full, formatReadableSize(data_compressed_bytes) AS size
FROM system.data_skipping_indices WHERE database = 'foodrun';
```

> ⚠️ Danger: `MATERIALIZE INDEX` rewrites index files for every old part. On a multi-terabyte table, run it per partition (`IN PARTITION '202612'`) and watch `system.mutations`.

### F.5 Data types and codecs

| Do | Instead of | Effect |
|---|---|---|
| `LowCardinality(String)` for fewer than about 10,000 distinct values | `String` | Dictionary encoding: smaller and faster GROUP BY |
| The smallest fitting type (`UInt32`, `Date`, `DateTime`) | `Int64`, `String` dates | Fewer bytes read |
| Non-`Nullable` with a default value | `Nullable(T)` | Avoids an extra null-map column |
| `Enum8` for fixed sets | `String` | 1 byte per value |
| `CODEC(Delta, ZSTD(1))` on timestamps and counters | Default LZ4 only | Often 2–10× smaller |
| `CODEC(Gorilla)` / `FPC` on float metrics | Default | Better for slowly changing floats |
| `CODEC(T64, ZSTD)` on small integers in big types | Default | Strips unused high bits |

```sql
-- Compression ratio per column: find the columns worth re-coding
SELECT name, type, compression_codec,
       formatReadableSize(data_compressed_bytes)   AS compressed,
       formatReadableSize(data_uncompressed_bytes) AS raw,
       round(data_uncompressed_bytes / nullIf(data_compressed_bytes, 0), 1) AS ratio
FROM system.columns
WHERE database = 'foodrun' AND table = 'deliveries'
ORDER BY data_compressed_bytes DESC
LIMIT 15;
```

The server-wide default codec is set in `<compression>` (C.5). `ZSTD(1)` is a common choice when you have spare CPU and pay for storage or I/O.

### F.6 Materialized view or projection?

| Question | Projection | Incremental MV | Refreshable MV |
|---|---|---|---|
| Lives in the same table? | Yes, inside each part | No, a separate target table | No, a separate target table |
| Picked automatically by the optimizer? | Yes | No, you query the target | No |
| Supports JOINs? | No | Only the inserted block joins | Yes, full query |
| Consistent with the source? | Always (part-level) | At insert time. Deletes and updates in the source are **not** reflected. | As of the last refresh |
| Write cost | Each insert and merge also writes the projection | Each insert runs the MV query | Periodic full run |
| FoodRun use | Second sort order `(courier_id, delivered_at)` on `deliveries` | Orders per restaurant per minute (`SummingMergeTree` target) | Daily top-100 restaurants by rating |

```sql
ALTER TABLE foodrun.deliveries
    ADD PROJECTION by_courier (SELECT * ORDER BY courier_id, delivered_at);
ALTER TABLE foodrun.deliveries MATERIALIZE PROJECTION by_courier;
```

Projections and lightweight deletes or updates interact in version-specific ways (`lightweight_mutation_projection_mode`) ⚠️ VERIFY before you combine them.

### F.7 JOINs

- Put the **smaller** table on the right side (or let the analyzer swap them; newer versions reorder joins automatically, see `query_plan_join_swap_table` ⚠️ VERIFY).
- Filter both sides **before** the join, in subqueries or CTEs.
- For small dimensions, use a **dictionary** and `dictGet` (E.7) instead of a JOIN.
- `join_algorithm`: the default lets ClickHouse pick between `direct`, `parallel_hash` and `hash` ⚠️ VERIFY default list per version. Use `grace_hash` or `partial_merge` when the right side does not fit in memory.
- `any` joins (`ANY LEFT JOIN`) are cheaper when you need only one match.

```sql
SELECT r.city, count() AS late_deliveries
FROM (SELECT restaurant_id FROM foodrun.deliveries
      WHERE delivered_at >= today() - 7 AND delay_minutes > 15) AS d
INNER JOIN (SELECT restaurant_id, city FROM foodrun.restaurants) AS r USING (restaurant_id)
GROUP BY r.city
SETTINGS join_algorithm = 'parallel_hash';
```

### F.8 Insert performance

| Rule | Why |
|---|---|
| 10,000–1,000,000 rows per insert, or async inserts | Each insert creates at least one part. Many small parts → merge storm → "too many parts" (N.13). |
| About 1 insert per second per table at most for sync inserts | Same reason |
| Rows in one insert should fall into few partitions | One part is created **per partition touched**. `max_partitions_per_insert_block` (default 100) guards this. |
| Native format or RowBinary from drivers | Less parsing than JSON or CSV |
| Insert into local tables, not through `Distributed`, at high volume | Skips the extra hop and the background send queue |
| `async_insert = 1` for many small producers | The server buffers and flushes by size or time (C.7) |

### F.9 Parallelism and memory-heavy queries

- `max_threads` (default: number of cores) is the per-query thread count. Lower it for many concurrent light queries. Leave it at the default for a few big scans.
- **Parallel replicas** let one query use several replicas of a shard (`enable_parallel_replicas = 1`, `max_parallel_replicas`). This is mainly a Cloud feature; on self-managed clusters it is still maturing ⚠️ VERIFY status for your version.
- **Spill to disk** instead of failing: `max_bytes_before_external_group_by` and `max_bytes_before_external_sort`. Set them to about half of `max_memory_usage`. Newer versions also have ratio-based settings (`max_bytes_ratio_before_external_group_by`) ⚠️ VERIFY.
- `optimize_aggregation_in_order = 1` helps when `GROUP BY` matches an `ORDER BY` prefix.

### F.10 FINAL and deduplicating engines

`FINAL` merges rows at read time for `ReplacingMergeTree` and similar engines. It is much faster in recent versions (it runs in parallel and skips partitions that need no merge). It still costs more than a plain read.

| Option | When |
|---|---|
| `SELECT ... FINAL` | Correctness needed, table is not huge, or combined with partition filters |
| `do_not_merge_across_partitions_select_final = 1` | The dedup key always stays inside one partition |
| `argMax(col, version) ... GROUP BY key` | Large scans where you control the aggregation |
| `final = 1` in a profile | Make all reads of such tables use FINAL (be careful) |
| Avoid `OPTIMIZE ... FINAL` on a schedule | Rewrites whole partitions. See the best-practices link below. |

### F.11 Profiling a single query

```sql
-- 1. Run with a tag
SELECT ... SETTINGS log_comment = 'deliveries-dash-v1', query_profiler_cpu_time_period_ns = 10000000;

-- 2. What it cost
SELECT query_duration_ms, read_rows, formatReadableSize(read_bytes) AS read,
       formatReadableSize(memory_usage) AS mem,
       ProfileEvents['SelectedMarks'] AS marks,
       ProfileEvents['OSCPUVirtualTimeMicroseconds'] AS cpu_us
FROM system.query_log
WHERE log_comment = 'deliveries-dash-v1' AND type = 'QueryFinish'
ORDER BY event_time DESC LIMIT 1;

-- 3. Where the CPU went (needs trace_log and introspection functions)
SELECT arrayStringConcat(arrayMap(x -> demangle(addressToSymbol(x)), trace), ';') AS stack,
       count() AS samples
FROM system.trace_log
WHERE query_id = '<query_id>' AND trace_type = 'CPU'
GROUP BY stack ORDER BY samples DESC LIMIT 10
SETTINGS allow_introspection_functions = 1;
```

In `clickhouse-client`, `SET send_logs_level = 'trace'` streams the server's log lines for your query. It shows the chosen parts, granules and the time for each step.

### F.12 Benchmarking

```bash
# Run one query 200 times with 8 concurrent clients and print latency percentiles
echo "SELECT city, count() FROM foodrun.deliveries WHERE delivered_at >= now() - INTERVAL 1 DAY GROUP BY city" \
  | clickhouse-benchmark --host ch-1 --concurrency 8 --iterations 200 --user grafana_ro --password "$CH_PASSWORD"
```

Test with production-like data volume, a warm and a cold cache (E.9), and the real concurrency from D.7.

**Official docs:** [Sparse primary indexes](https://clickhouse.com/docs/optimize/sparse-primary-indexes) · [Choosing a primary key](https://clickhouse.com/docs/best-practices/choosing-a-primary-key) · [Choosing a partitioning key](https://clickhouse.com/docs/best-practices/choosing-a-partitioning-key) · [EXPLAIN](https://clickhouse.com/docs/sql-reference/statements/explain) · [Skip indexes](https://clickhouse.com/docs/optimize/skipping-indexes) · [Text indexes](https://clickhouse.com/docs/reference/engines/table-engines/mergetree-family/textindexes) · [Compression](https://clickhouse.com/docs/data-compression/compression-in-clickhouse) · [Projections](https://clickhouse.com/docs/data-modeling/projections) · [Insert strategy](https://clickhouse.com/docs/best-practices/selecting-an-insert-strategy) · [Avoid OPTIMIZE FINAL](https://clickhouse.com/docs/best-practices/avoid-optimize-final) · [Parallel replicas](https://clickhouse.com/docs/deployment-guides/parallel-replicas) · [Sampling query profiler](https://clickhouse.com/docs/operations/optimizing-performance/sampling-query-profiler) · [Performance test](https://clickhouse.com/docs/operations/performance-test)

---

## G. Scalability & High Availability

### G.1 How ClickHouse scales

| Direction | How | When |
|---|---|---|
| **Scale up** (bigger node) | More cores and RAM. One query already uses all cores. | First choice. One node can handle billions of rows. |
| **Replicas** (copies) | `ReplicatedMergeTree` + Keeper. All replicas take writes (multi-master). | High availability, and more concurrent reads |
| **Shards** (split data) | Local tables on each shard + a `Distributed` table | Data or write volume too big for one node |
| **Parallel replicas** | One query split across replicas | Big scans, mostly Cloud (F.9) |
| **Compute-compute separation** | Several compute groups over one shared storage | `Managed-service only` (Scale and Enterprise tiers) |

The `ReplicatedMergeTree` + `ON CLUSTER` + `Distributed` syntax is in the [command file](../clickhouse.md) (§10). This section covers the design choices.

### G.2 Replication behaviour

- **Async by default.** An insert succeeds after it is written on **one** replica. The others fetch the part through the interserver port (9009) using the replication log in Keeper.
- **Quorum writes:** `insert_quorum = 2` (or `'auto'` = majority) waits until N replicas have the part. Slower, but there is no data loss if one node dies right after the insert. Combine with `select_sequential_consistency = 1` to read only quorum-confirmed data.
- **Deduplication:** each inserted block's hash is kept in Keeper (`replicated_deduplication_window`), so a retried insert is not stored twice.
- **Lag:** `system.replicas.absolute_delay` and `queue_size`. Lagging replicas are skipped by distributed reads after `max_replica_delay_for_distributed_queries`.
- **Keeper loss = read-only:** if a replica cannot reach Keeper, its replicated tables go **read-only**. Inserts fail; reads continue (N.13).

### G.3 Sharding choices

| Sharding key | Pros | Cons |
|---|---|---|
| `rand()` | Even data spread | Every query hits every shard; no local joins |
| `cityHash64(restaurant_id)` | One restaurant on one shard; local aggregation per restaurant | Hot restaurants make hot shards |
| `cityHash64(customer_id)` | Good for customer-level analytics | Restaurant queries fan out |

> ⚠️ Danger: Self-managed ClickHouse does **not** rebalance shards for you. When you add a shard, old data stays where it was. You can give the new shard a higher `<weight>` so new inserts go there, or move data yourself (`INSERT ... SELECT` from the old shards, or partition-level `FETCH PARTITION` / `ATTACH PARTITION` steps). The old `clickhouse-copier` tool is deprecated. Plan the shard count for 1–2 years ahead.

### G.4 Keeper (coordination)

- Use **3 nodes** (survives 1 failure) or **5** (survives 2). Never 2 or 4: same fault tolerance, more cost.
- Run Keeper on **separate, small hosts with fast disks** in production. Embedded Keeper inside clickhouse-server is fine for dev.
- Keeper stores only metadata (part names, replication queue, dedup hashes, DDL queue). It does **not** store table data.
- Watch: `mntr` 4-letter command, `system.zookeeper_connection`, `ZooKeeperUserExceptions` events.

```bash
echo mntr | nc keeper1 9181 | egrep 'zk_server_state|zk_avg_latency|zk_outstanding_requests|zk_followers'
echo ruok | nc keeper1 9181    # imok
```

### G.5 ClickHouse Cloud model (`Managed-service only`)

- **SharedMergeTree:** data lives in object storage, and metadata lives in a managed Keeper-like service. Compute replicas are stateless. Adding a replica does not copy data.
- **Tiers:** **Basic** runs a single replica (no HA). **Scale** and **Enterprise** run multiple replicas across availability zones and support compute-compute separation (warehouses).
- **Scaling:** Gen 1 services have vertical autoscaling and idling on all tiers. Gen 2 uses manual or scheduled scaling. Check which generation your service runs on in the console ([compute generations](https://clickhouse.com/docs/products/cloud/features/compute-generations)).
- **Warehouses:** one primary service plus child services share the same storage. Example: put the writer service apart from the BI service so dashboards never slow down ingestion. A child can be made read-only.

### G.6 Failover

There is no primary to fail over in ReplicatedMergeTree. Every replica can serve reads and writes.

1. Clients or the proxy detect the failure (`/ping`, connection error).
2. They retry on another replica (D.6). Retried inserts are deduplicated.
3. The failed replica catches up from Keeper and the other replicas when it returns.
4. If a replica's disk is lost, recreate the table metadata and run `SYSTEM RESTORE REPLICA` (when the metadata in Keeper was lost) or let it re-fetch parts ⚠️ VERIFY the right procedure for your case in the replication docs.

### G.7 Multi-region and disaster recovery

| Pattern | How | Watch out |
|---|---|---|
| Replicas in a 2nd region | Same shard, replica in another region | Keeper quorum must survive a region loss (needs 3 sites). Cross-region inserts with `insert_quorum` are slow. |
| Backups to another region's bucket | `BACKUP ... TO S3(...)` on a schedule (K.1) | RPO = time between backups |
| Two independent clusters, dual-write | App or Kafka writes to both | You own consistency checks |
| Cloud | Backups are built in; cross-region backup export depends on tier ⚠️ VERIFY | See the Cloud backups page |

### G.8 RPO / RTO options

| Option | Typical RPO | Typical RTO | Type |
|---|---|---|---|
| 2+ replicas, async replication, same region | Seconds (inserts acknowledged by 1 replica can be lost if that node dies before others fetch) | Seconds (client retry) | Built-in |
| Replicas + `insert_quorum = 2` | ~0 for acknowledged inserts | Seconds | Built-in |
| Replica in a 2nd region + 3-site Keeper | Seconds to minutes (cross-region lag) | Minutes | Built-in + external infra |
| `BACKUP` to S3 every 24 h (incremental with `base_backup`) | Up to 24 h | Hours (depends on size and network) | Built-in + external infra (object storage) |
| clickhouse-backup (Altinity) to S3 | As scheduled | Hours | External tool (OSS) |
| Kafka retained 7 days + replay into a new cluster | Minutes (topic retention) | Hours | External infra |
| ClickHouse Cloud automatic backups | Backup interval for your tier ⚠️ VERIFY | Restore creates a **new service**; time depends on size | Managed-service only |
| Cloud Scale/Enterprise multi-AZ replicas | ~0 inside a region | Seconds | Managed-service only |

> ⚠️ Danger: Replication is not a backup. `DROP TABLE`, `TRUNCATE` or a bad `ALTER ... DELETE` is replicated to every replica in seconds. Keep real backups, and set `max_table_size_to_drop` / `max_partition_size_to_drop` (C.14) as a guard.

### G.9 Capacity planning rules of thumb

- **Storage:** raw size ÷ compression ratio (5–15× is common for events; measure with F.5) × replicas × 1.3 headroom for merges. Merges need free space for the new part while the old ones still exist.
- **RAM:** enough for the largest `GROUP BY`/`JOIN` at your concurrency, plus caches (E), plus about 20–30% for the OS page cache.
- **CPU:** scans run at roughly hundreds of MB/s to a few GB/s per core, depending on codec and query ⚠️ VERIFY with `clickhouse-benchmark` on your data.
- **Keeper:** small, but the disk must be fast (low fsync latency).

**Official docs:** [Replication](https://clickhouse.com/docs/engines/table-engines/mergetree-family/replication) · [Replication architecture](https://clickhouse.com/docs/architecture/replication) · [Horizontal scaling](https://clickhouse.com/docs/architecture/horizontal-scaling) · [Scaling clusters](https://clickhouse.com/docs/guides/sre/scaling-clusters) · [Distributed engine](https://clickhouse.com/docs/engines/table-engines/special/distributed) · [ClickHouse Keeper](https://clickhouse.com/docs/guides/sre/keeper/clickhouse-keeper) · [SharedMergeTree](https://clickhouse.com/docs/cloud/reference/shared-merge-tree) · [Compute-compute separation](https://clickhouse.com/docs/cloud/reference/compute-compute-separation) · [Cloud tiers](https://clickhouse.com/docs/products/cloud/features/cloud-tiers) · [Cloud backups](https://clickhouse.com/docs/cloud/manage/backups)

---

## H. Resource Utilization & Cost Optimization

Prices change. For current rates, see the [ClickHouse pricing page](https://clickhouse.com/pricing) and your cloud provider's pricing pages. This section covers **what drives cost** and **how to cut it**.

### H.1 What you pay for

| Deployment | Cost drivers |
|---|---|
| **Self-managed** (VMs/K8s) | Compute instances (always on), block storage (provisioned size, not used size), object storage + request counts for S3 tiers, cross-AZ replication traffic, egress, Keeper nodes, your team's time |
| **ClickHouse Cloud** `Managed-service only` | Compute (billed by usage over time while the service runs; idle services stop compute billing), storage (compressed data in object storage, plus backups), data transfer (egress, cross-region), ClickPipes ingestion. Tier (Basic / Scale / Enterprise) changes features and rates. See the [billing overview](https://clickhouse.com/docs/products/cloud/reference/billing/billing-overview). |
| **BYOC** | Compute and storage in your own cloud account + a ClickHouse fee ⚠️ VERIFY current BYOC terms |

### H.2 Over- and under-provisioning signals

| Signal | Query / metric | Means |
|---|---|---|
| CPU under 20% at peak for weeks | `system.asynchronous_metric_log` `OSUserTimeNormalized` ⚠️ VERIFY name | **Over-provisioned.** Use smaller nodes, or idle sooner in Cloud. |
| Memory peak well below the limit | `max(memory_usage)` in `query_log` vs `MemoryTracking` | Over-provisioned RAM, or caches too small to matter |
| Disk under 30% used with no growth plan | `system.disks` | Over-provisioned block storage |
| CPU above 80% for long periods, queries queueing or hitting error 202 | `system.metrics` `Query`, `query_log` exceptions | **Under-provisioned**, or bad queries (fix F first) |
| `MEMORY_LIMIT_EXCEEDED` (241) errors | `query_log WHERE exception_code = 241` | Under-provisioned, or missing spill settings (F.9) |
| Merges never catch up (parts count keeps rising) | `system.parts` count per partition | Under-provisioned disk I/O or CPU, or too many small inserts |

**Right-sizing rule:** size for the **p95 of a busy day plus 30%**. Do not size for the one heavy report that runs at 03:00. Run that one on a separate service or warehouse, or schedule it.

### H.3 Idle resources

- **Cloud idling** (`Managed-service only`): services stop compute after a period of no queries (minimum idle time is configurable in the console). It is **on by default**. Good for dev, staging and ad-hoc BI. Turn it off for services that need instant answers, or that receive DDL from other services (an idle service can delay `ON CLUSTER`-style DDL; `distributed_ddl_task_timeout = 0` is the documented workaround) ⚠️ VERIFY.
- **Self-managed:** scale non-production clusters down at night (K8s replicas to 0, or stop VMs). Keep data on persistent volumes.
- **Unused tables:** tables never read in 90 days (query below) are candidates to drop or move to S3.

### H.4 Autoscaling and scaling

| Where | What it does | Label |
|---|---|---|
| Cloud Gen 1 | Vertical autoscaling between a min and max size, plus idling, on all tiers | `Managed-service only` |
| Cloud Gen 2 | Manual or scheduled scaling ⚠️ VERIFY current options | `Managed-service only` |
| Cloud horizontal | Add or remove replicas in the console or API (Scale / Enterprise) | `Managed-service only` |
| Self-managed K8s | Operator changes replica count; no automatic data-aware autoscaling | `External tool (OSS)` (Altinity operator) |

### H.5 Workload isolation

- **Cloud warehouses** (`Managed-service only`): separate compute for ingest, BI and data science over the same storage. No data copy and no extra storage fee for the separation; each service is billed for its own compute.
- **Self-managed:** workload scheduling (C.15), settings profiles with `max_threads`, `max_memory_usage` and `max_concurrent_queries_for_user`, and separate replicas for heavy reports (route them with chproxy or DNS).

### H.6 Cost controls

| Control | How |
|---|---|
| Stop runaway queries | Profiles: `max_execution_time`, `max_rows_to_read`, `max_bytes_to_read`, `max_result_rows` (C.15). Constraints stop users raising them. |
| Per-user budgets | `CREATE QUOTA` per hour or day on `queries`, `read_rows`, `read_bytes`, `execution_time`. From 26.11, quotas can also limit any ProfileEvent ⚠️ VERIFY syntax. |
| Cloud spending | Max scaling size, idling, and usage alerts in the console ⚠️ VERIFY current budget-alert features |
| Ingestion cost | Batch inserts (fewer S3 PUTs and fewer merges) |

### H.7 Storage lifecycle

```sql
-- FoodRun: hot on NVMe for 30 days, then S3 (storage policy from C.5), delete after 2 years
ALTER TABLE foodrun.deliveries
    MODIFY TTL delivered_at + INTERVAL 30 DAY TO VOLUME 'cold',
               delivered_at + INTERVAL 730 DAY DELETE;

-- Roll old rows up instead of deleting them (GROUP BY TTL)
ALTER TABLE foodrun.order_events
    MODIFY TTL event_time + INTERVAL 90 DAY
        GROUP BY restaurant_id, toStartOfDay(event_time)
        SET events = sum(events);      -- ⚠️ VERIFY columns match your table's ORDER BY prefix
```

Set `ttl_only_drop_parts = 1` (MergeTree setting) when TTL lines up with partitions. Then whole parts are dropped instead of rewritten, which is much cheaper.

### H.8 Egress and data transfer

- Keep BI tools, apps and ClickHouse **in the same region**. Cross-region and internet egress is billed by the cloud provider.
- Use **compression on the wire**: HTTP `Accept-Encoding: zstd`/`gzip` with `enable_http_compression = 1`, or LZ4/ZSTD in native drivers.
- Cross-AZ replication traffic is billed on most clouds. Two replicas in two AZs is usually worth it. Three or more AZs is a cost choice.
- Export large results to S3 with `INSERT INTO FUNCTION s3(...)` in the same region, instead of pulling them through a client.

### H.9 Waste Hunt (run monthly)

| # | Check | Query / action | Fix |
|---|---|---|---|
| 1 | Tables nobody reads | J.4 query 14 (tables not in `query_log` for 90 days) | Drop, or TTL to S3 |
| 2 | Columns with poor compression | F.5 query | `LowCardinality`, smaller types, codecs |
| 3 | `String` columns with few distinct values | `uniq(col)` on a sample | `LowCardinality(String)` |
| 4 | Too many parts / small parts | `SELECT table, count() FROM system.parts WHERE active GROUP BY table ORDER BY 2 DESC` | Batch or async inserts (F.8) |
| 5 | Partitions too small (daily partitions on a small table) | Rows and bytes per partition in `system.parts` | Partition by month |
| 6 | Unused skip indexes | `system.query_log` `ProfileEvents` does not show granules skipped ⚠️ VERIFY event name; or test with `use_skip_indexes = 0` | Drop the index |
| 7 | Projections and MVs nobody queries | `query_log.projections` and `query_log.tables` usage | Drop them; they cost on every insert |
| 8 | Heavy repeated dashboard queries | Top `normalized_query_hash` by total CPU | Query cache, MV, or longer refresh interval in the BI tool |
| 9 | Detached parts left on disk | `SELECT count(), formatReadableSize(sum(bytes_on_disk)) FROM system.detached_parts` | Review, then `ALTER TABLE ... DROP DETACHED PART` |
| 10 | Old backups past retention | Bucket listing / Cloud backup list | Lifecycle rules on the bucket |
| 11 | Logs in `system.*_log` tables growing forever | `system.parts WHERE database = 'system'` | Add a TTL to the log tables (C.13) |
| 12 | Non-production services always on | Cloud console usage view | Turn on idling, or schedule scaling |
| 13 | Oversized nodes (CPU p95 under 20%) | H.2 | Go down one size |
| 14 | Replicas you do not need | Reads per replica in `query_log` by `hostname()` | Drop to 2 replicas for non-critical data |
| 15 | Data that could be aggregated | Raw events kept forever but only daily rollups are queried | `GROUP BY` TTL (H.7) or MV + shorter raw TTL |

**Official docs:** [Billing overview](https://clickhouse.com/docs/products/cloud/reference/billing/billing-overview) · [Pricing](https://clickhouse.com/pricing) · [Cloud tiers](https://clickhouse.com/docs/products/cloud/features/cloud-tiers) · [Warehouses](https://clickhouse.com/docs/products/cloud/features/infrastructure/warehouses) · [Compute generations](https://clickhouse.com/docs/products/cloud/features/compute-generations) · [TTL guide](https://clickhouse.com/docs/guides/developer/ttl) · [ALTER TTL](https://clickhouse.com/docs/sql-reference/statements/alter/ttl) · [Quotas](https://clickhouse.com/docs/operations/quotas) · [Query complexity](https://clickhouse.com/docs/operations/settings/query-complexity)

---

## I. Security & Access Management

### I.1 Authentication

| Method | Label | Notes |
|---|---|---|
| Password (`sha256_password`, `double_sha1_password`, `bcrypt_password`) | `Native` | Never use `plaintext_password` in production. `bcrypt` is slower to brute-force. |
| SSL client certificate (`ssl_certificate`, CN or SAN) | `Native` | Good for services. Needs TLS on the port. |
| SSH keys (`ssh_key`) | `Native` | For `clickhouse-client` users ⚠️ VERIFY availability per version |
| LDAP (external authenticator or LDAP user directory) | `Native` | Map LDAP groups to ClickHouse roles |
| Kerberos | `Native` | Through GSS-API on HTTP and native |
| HTTP external authenticator / JWT | `Native` (JWT in some builds is `Managed-service only`) ⚠️ VERIFY | Check the docs for your version |
| Cloud console SSO (SAML) | `Managed-service only` (Enterprise tier) | For console login. Database users are separate. |
| Cloud database users | `Managed-service only` | Created in the console or with SQL |

```sql
CREATE USER grafana_ro IDENTIFIED WITH sha256_password BY '...'
    HOST IP '10.20.0.0/16'                        -- only from the BI subnet
    SETTINGS PROFILE 'dashboard_profile';

CREATE USER app_events_writer IDENTIFIED WITH ssl_certificate CN 'app-events-writer.foodrun.internal';
```

### I.2 RBAC: least-privilege FoodRun example

```sql
-- Roles
CREATE ROLE foodrun_reader;
CREATE ROLE foodrun_writer;
CREATE ROLE foodrun_etl;
CREATE ROLE foodrun_pii_reader;

-- Reader: SELECT on non-PII tables only
GRANT SELECT ON foodrun.orders     TO foodrun_reader;
GRANT SELECT ON foodrun.deliveries TO foodrun_reader;
GRANT dictGet ON foodrun.restaurant_dict TO foodrun_reader;

-- Column-level grant: customers without email/phone
GRANT SELECT(customer_id, city, signup_date) ON foodrun.customers TO foodrun_reader;
GRANT SELECT ON foodrun.customers TO foodrun_pii_reader;        -- full row, few people

-- Writer: INSERT only on the raw events table
GRANT INSERT ON foodrun.order_events TO foodrun_writer;

-- ETL: insert + manage partitions on its own tables, no DROP TABLE
GRANT SELECT, INSERT, ALTER DELETE, ALTER UPDATE ON foodrun.* TO foodrun_etl;
GRANT ALTER DROP PARTITION ON foodrun.daily_rollups TO foodrun_etl;  -- ⚠️ VERIFY privilege name

-- Users get roles
GRANT foodrun_reader TO grafana_ro;
GRANT foodrun_writer TO app_events_writer;
GRANT foodrun_etl    TO nightly_loader;

SHOW GRANTS FOR grafana_ro;
```

Turn on SQL-driven access control (`access_management = 1`) only for admin users. Keep the `default` user locked down: give it a strong password, restrict it to localhost, or remove it.

### I.3 Row policies (multi-tenant)

```sql
-- Restaurant partners see only their own restaurant's orders
CREATE ROW POLICY partner_rows ON foodrun.orders
    USING restaurant_id = getSetting('SQL_partner_restaurant_id')   -- custom setting ⚠️ VERIFY pattern
    TO partner_role;

-- Simpler fixed policy
CREATE ROW POLICY london_only ON foodrun.deliveries USING city = 'London' TO analyst_london;
```

> ⚠️ Danger: As soon as **one** row policy exists on a table, users **without** a policy on that table see **no rows** ⚠️ VERIFY current behaviour for your version. Add a `USING 1` policy for roles that should see everything.

### I.4 Encryption in transit (TLS)

```xml
<!-- config.d/tls.xml -->
<clickhouse>
  <https_port>8443</https_port>
  <tcp_port_secure>9440</tcp_port_secure>
  <interserver_https_port>9010</interserver_https_port>
  <!-- close the plain ports in production -->
  <http_port remove="1"/>
  <tcp_port remove="1"/>
  <openSSL>
    <server>
      <certificateFile>/etc/clickhouse-server/certs/server.crt</certificateFile>
      <privateKeyFile>/etc/clickhouse-server/certs/server.key</privateKeyFile>
      <caConfig>/etc/clickhouse-server/certs/ca.crt</caConfig>
      <verificationMode>relaxed</verificationMode>     <!-- 'strict' to require client certs -->
      <disableProtocols>sslv2,sslv3,tlsv1,tlsv1_1</disableProtocols>
      <preferServerCiphers>true</preferServerCiphers>
    </server>
    <client>
      <caConfig>/etc/clickhouse-server/certs/ca.crt</caConfig>
      <verificationMode>strict</verificationMode>
    </client>
  </openSSL>
</clickhouse>
```

Keeper also supports TLS between nodes and to clients (`secure` in `zookeeper` config and Raft settings). Cloud enforces TLS on all endpoints.

### I.5 Secrets

- Do not write passwords into `config.xml`. Use `from_env` or `from_zk` substitution: `<password from_env="CH_S3_SECRET"/>`.
- Use **named collections** for S3, Kafka and database credentials, so users can use a connection without seeing the secret.
- Store SQL user passwords as hashes (`sha256_hex` / `bcrypt`), not plaintext.

```xml
<named_collections>
  <foodrun_s3>
    <url>https://foodrun-exports.s3.eu-west-1.amazonaws.com/</url>
    <access_key_id from_env="FOODRUN_S3_KEY"/>
    <secret_access_key from_env="FOODRUN_S3_SECRET"/>
  </foodrun_s3>
</named_collections>
```

### I.6 Network security

| Control | Self-managed | Cloud |
|---|---|---|
| Bind address | `listen_host` to private IPs only | Managed |
| Firewall | Allow 8443/9440 from apps; 9009/9010 and Keeper 9181/9234 between nodes only (ports in B) | IP access list per service (`Managed-service only`) |
| Private connectivity | VPC peering, private subnets | AWS PrivateLink, GCP Private Service Connect, Azure Private Link on **Scale and Enterprise** tiers (`Managed-service only`) |
| Per-user host limits | `HOST IP`, `HOST NAME` on `CREATE USER` | Same (SQL) |

### I.7 Audit

- `system.query_log`: every query with `user`, `client_hostname`, `address` and `query`. Keep it for your audit period with a TTL (C.13).
- `system.session_log`: logins, logouts and failed logins (enable it in config).
- Ship both to a separate store (SIEM) if auditors need it tamper-proof. Anyone with `ALTER` on `system` tables could change them.

```sql
-- Failed logins in the last day
SELECT event_time, user, client_address, auth_failure_reason   -- ⚠️ VERIFY column names
FROM system.session_log
WHERE type = 'LoginFailure' AND event_time > now() - INTERVAL 1 DAY
ORDER BY event_time DESC;
```

### I.8 Data protection

| Feature | Label | Notes |
|---|---|---|
| Encryption at rest, self-managed | `Native` | `encrypted` disk type (AES-128/256-CTR) wrapping a local or S3 disk; or OS / volume encryption |
| Column encryption functions | `Native` | `encrypt()` / `decrypt()` with keys you manage |
| Masking | `Native` (patterns) | Views or column grants hiding PII; `query_masking_rules` to scrub secrets from logs. Native masking policies exist in newer versions or Cloud ⚠️ VERIFY |
| Backup encryption | `Native` | Encrypt the S3 bucket (SSE-KMS); `BACKUP ... SETTINGS password = '...'` for zip archives ⚠️ VERIFY |
| Cloud encryption at rest | `Managed-service only` | On by default |
| Customer-managed keys (CMEK / TDE) | `Managed-service only` (Enterprise tier) | Your KMS key |
| HIPAA / PCI compliance options | `Managed-service only` (Enterprise tier) | See Cloud tiers page |

**Official docs:** [Access rights (RBAC)](https://clickhouse.com/docs/operations/access-rights) · [Users settings](https://clickhouse.com/docs/operations/settings/settings-users) · [CREATE ROW POLICY](https://clickhouse.com/docs/sql-reference/statements/create/row-policy) · [LDAP](https://clickhouse.com/docs/operations/external-authenticators/ldap) · [Kerberos](https://clickhouse.com/docs/operations/external-authenticators/kerberos) · [Configuring SSL](https://clickhouse.com/docs/guides/sre/configuring-ssl) · [Network ports](https://clickhouse.com/docs/guides/sre/network-ports) · [Named collections](https://clickhouse.com/docs/operations/named-collections) · [Configuration files (from_env)](https://clickhouse.com/docs/operations/configuration-files) · [Cloud IP filters](https://clickhouse.com/docs/cloud/security/setting-ip-filters) · [Cloud Private Link](https://clickhouse.com/docs/cloud/security/private-link-overview) · [Cloud tiers](https://clickhouse.com/docs/products/cloud/features/cloud-tiers)

---

## J. Monitoring & Observability

### J.1 What to watch (golden signals for ClickHouse)

| Signal | Source | Warn | Page someone |
|---|---|---|---|
| Queries running | `system.metrics` `Query` | > 70% of `max_concurrent_queries` | Error 202 appearing |
| Query errors | `query_log` `type IN ('ExceptionBeforeStart','ExceptionWhileProcessing')` | Error rate > 1% | > 5%, or any 241 (memory) storm |
| Query latency p95 (by `normalized_query_hash`) | `query_log` | 2× baseline | 5× baseline |
| Active parts per partition | `system.parts` | > 300 | Near `parts_to_throw_insert` (C.7) |
| Delayed / rejected inserts | `system.events` `DelayedInserts`, `RejectedInserts` | Any `Delayed` | Any `Rejected` |
| Replication queue size / delay | `system.replicas` `queue_size`, `absolute_delay` | delay > 60 s | delay > 300 s, or `is_readonly = 1` |
| Mutations not done | `system.mutations` `is_done = 0` | Older than 1 h | `latest_fail_reason` not empty |
| Memory | `MemoryTracking` vs `max_server_memory_usage` | > 80% | > 90% |
| Disk free | `system.disks` | < 25% | < 10% (merges need space) |
| Keeper health | `mntr`: `zk_avg_latency`, `zk_outstanding_requests` | Latency > 10 ms | Lost quorum / no leader |

### J.2 Prometheus

**Self-managed** (`Native`): the server has a built-in exporter.

```xml
<!-- config.d/prometheus.xml -->
<clickhouse>
  <prometheus>
    <endpoint>/metrics</endpoint>
    <port>9363</port>
    <metrics>true</metrics>
    <events>true</events>
    <asynchronous_metrics>true</asynchronous_metrics>
    <errors>true</errors>
  </prometheus>
</clickhouse>
```

```bash
curl -s 127.0.0.1:9363/metrics | grep -E 'ClickHouseMetrics_Query |ClickHouseProfileEvents_FailedQuery'
```

Keeper has its own Prometheus section in its config (same shape, different port) ⚠️ VERIFY port in your Keeper config.

**ClickHouse Cloud** (`Managed-service only`): a Prometheus-compatible endpoint per service or per organization, using an API key with basic auth.

```yaml
# prometheus.yml
scrape_configs:
  - job_name: foodrun-clickhouse-cloud
    scheme: https
    metrics_path: /v1/organizations/<ORG_ID>/services/<SERVICE_ID>/prometheus
    params:
      filtered_metrics: ["true"]        # smaller curated set
    basic_auth:
      username: <API_KEY_ID>
      password: <API_KEY_SECRET>
    honor_labels: true
    static_configs:
      - targets: ["api.clickhouse.cloud"]
```

### J.3 Dashboards, tracing and APM

| Tool | Label | Notes |
|---|---|---|
| Built-in `/dashboard` page (HTTP port) | `Native` | Quick charts from `system` tables, no setup |
| Cloud console monitoring tabs | `Managed-service only` | Service health, query insights, resource charts |
| Grafana + official ClickHouse data source plugin | `External tool (OSS)` | Query `system` tables directly. The plugin ships with ready dashboards (cluster, query analysis, data analysis) ⚠️ VERIFY dashboard list |
| Grafana + Prometheus dashboards | `External tool (OSS)` | Community dashboards on grafana.com ⚠️ VERIFY dashboard IDs before importing |
| OpenTelemetry | `Native` | Accepts W3C `traceparent` on HTTP. Writes spans to `system.opentelemetry_span_log`, which you can export |
| Datadog | `External tool (commercial)` | ClickHouse integration (Prometheus-based in newer agents) ⚠️ VERIFY |
| ClickStack (HyperDX) | `External tool (OSS)` / `Managed-service only` | ClickHouse's own observability stack, storing logs, metrics and traces in ClickHouse ⚠️ VERIFY packaging |

### J.4 Top 15 monitoring queries

```sql
-- 1. Connections right now, by protocol
SELECT metric, value FROM system.metrics
WHERE metric IN ('TCPConnection','HTTPConnection','MySQLConnection','PostgreSQLConnection','InterserverConnection');

-- 2. Running queries by client host and user
SELECT client_hostname, user, count() AS running, max(elapsed) AS longest_s
FROM system.processes GROUP BY client_hostname, user ORDER BY running DESC;

-- 3. Long-running queries now (candidates for KILL QUERY)
SELECT query_id, user, elapsed, formatReadableSize(memory_usage) AS mem, read_rows, substring(query, 1, 120) AS q
FROM system.processes WHERE elapsed > 30 ORDER BY elapsed DESC;

-- 4. Errors in the last hour, grouped
SELECT exception_code, errorCodeToName(exception_code) AS name, count() AS n, any(substring(query,1,100)) AS example
FROM system.query_log
WHERE event_time > now() - INTERVAL 1 HOUR AND type IN ('ExceptionBeforeStart','ExceptionWhileProcessing')
GROUP BY exception_code ORDER BY n DESC;

-- 5. Most expensive query shapes in the last day (by total CPU time)
SELECT normalized_query_hash, count() AS runs,
       round(sum(ProfileEvents['OSCPUVirtualTimeMicroseconds']) / 1e6) AS cpu_s,
       quantile(0.95)(query_duration_ms) AS p95_ms,
       formatReadableSize(sum(read_bytes)) AS read,
       any(substring(query, 1, 120)) AS example
FROM system.query_log
WHERE type = 'QueryFinish' AND event_date >= today() - 1
GROUP BY normalized_query_hash ORDER BY cpu_s DESC LIMIT 20;

-- 6. Memory-hungry queries
SELECT event_time, user, formatReadableSize(memory_usage) AS mem, substring(query,1,120)
FROM system.query_log WHERE type = 'QueryFinish' AND event_date = today()
ORDER BY memory_usage DESC LIMIT 10;

-- 7. Active parts per partition (too-many-parts early warning)
SELECT database, table, partition, count() AS parts
FROM system.parts WHERE active GROUP BY database, table, partition
HAVING parts > 100 ORDER BY parts DESC;

-- 8. Insert rate and size per table (are inserts batched?)
SELECT table, count() AS new_parts, round(avg(rows)) AS avg_rows_per_part
FROM system.part_log
WHERE event_type = 'NewPart' AND event_time > now() - INTERVAL 1 HOUR
GROUP BY table ORDER BY new_parts DESC;

-- 9. Merges running now
SELECT database, table, round(elapsed) AS s, round(progress * 100) AS pct, num_parts,
       formatReadableSize(total_size_bytes_compressed) AS size
FROM system.merges ORDER BY elapsed DESC;

-- 10. Mutations not finished
SELECT database, table, mutation_id, command, create_time, parts_to_do, latest_fail_reason
FROM system.mutations WHERE is_done = 0 ORDER BY create_time;

-- 11. Replication health
SELECT database, table, is_readonly, is_session_expired, queue_size, absolute_delay,
       active_replicas, total_replicas
FROM system.replicas
WHERE is_readonly OR queue_size > 50 OR absolute_delay > 60 OR active_replicas < total_replicas;

-- 12. Disk space
SELECT name, path, formatReadableSize(free_space) AS free, formatReadableSize(total_space) AS total,
       round(100 * free_space / total_space, 1) AS free_pct
FROM system.disks;

-- 13. Biggest tables and compression ratio
SELECT database, table, formatReadableSize(sum(data_compressed_bytes)) AS compressed,
       round(sum(data_uncompressed_bytes) / sum(data_compressed_bytes), 1) AS ratio, sum(rows) AS rows
FROM system.parts WHERE active GROUP BY database, table ORDER BY sum(data_compressed_bytes) DESC LIMIT 20;

-- 14. Tables nobody read in 90 days (needs 90 days of query_log)
SELECT t.database, t.name
FROM system.tables AS t
LEFT JOIN (
    SELECT DISTINCT arrayJoin(tables) AS full_name
    FROM system.query_log
    WHERE type = 'QueryFinish' AND query_kind = 'Select' AND event_date >= today() - 90
) AS used ON used.full_name = concat(t.database, '.', t.name)
WHERE t.database NOT IN ('system','INFORMATION_SCHEMA','information_schema')
  AND used.full_name = '';

-- 15. Server-wide error counters since start (includes errors not tied to a query)
SELECT name, code, value, last_error_time, last_error_message
FROM system.errors ORDER BY last_error_time DESC LIMIT 20;
```

### J.5 Alert thresholds (starting points)

| Alert | Rule |
|---|---|
| Too many parts | Max active parts in any partition > 300 for 10 min |
| Replica read-only | `system.replicas.is_readonly = 1` for any table, 1 min |
| Replication lag | `absolute_delay > 300` s for 10 min |
| Stuck mutation | `is_done = 0` and `create_time < now() - 1 hour` |
| Error spike | Failed queries > 5% of all queries over 5 min |
| Memory | `MemoryTracking` > 90% of the server limit for 5 min |
| Disk | Free < 15% on any disk |
| Keeper | Leader missing, or `zk_outstanding_requests` > 100 |
| Server restart | `Uptime` asynchronous metric reset |

**Official docs:** [Monitoring](https://clickhouse.com/docs/operations/monitoring) · [Prometheus integration](https://clickhouse.com/docs/integrations/prometheus) · [Server settings (prometheus)](https://clickhouse.com/docs/operations/server-configuration-parameters/settings) · [System tables](https://clickhouse.com/docs/operations/system-tables) · [query_log](https://clickhouse.com/docs/operations/system-tables/query_log) · [part_log](https://clickhouse.com/docs/operations/system-tables/part_log) · [OpenTelemetry](https://clickhouse.com/docs/operations/opentelemetry) · [Grafana plugin](https://clickhouse.com/docs/integrations/grafana) · [Sampling query profiler](https://clickhouse.com/docs/operations/optimizing-performance/sampling-query-profiler)

---

## K. Maintenance & Administration

### K.1 Backups

| Method | Label | Use when |
|---|---|---|
| `BACKUP` / `RESTORE` SQL to S3, Azure Blob, GCS (S3 API) or a local disk | `Native` | Default choice for self-managed. Supports full and incremental (`base_backup`), and async with `ASYNC` |
| `clickhouse-backup` (Altinity) | `External tool (OSS)` | Older clusters, or you want its CLI, retention and remote-storage features |
| `ALTER TABLE ... FREEZE` (hard-link snapshot) | `Native` | Quick local snapshot before a risky change |
| Cloud automatic backups | `Managed-service only` | On by default. Frequency and retention are configurable on higher tiers; you can also export backups to your own bucket ⚠️ VERIFY tier limits |

```sql
-- FoodRun: weekly full backup of the database
BACKUP DATABASE foodrun
  TO S3('https://foodrun-backups.s3.eu-west-1.amazonaws.com/ch/full-2026-12-13/', '<key>', '<secret>')
  ASYNC;                       -- returns an id; watch system.backups

-- Daily incremental on top of the last full
BACKUP DATABASE foodrun
  TO S3('https://foodrun-backups.s3.eu-west-1.amazonaws.com/ch/inc-2026-12-14/', '<key>', '<secret>')
  SETTINGS base_backup = S3('https://foodrun-backups.s3.eu-west-1.amazonaws.com/ch/full-2026-12-13/', '<key>', '<secret>');

-- Progress
SELECT id, name, status, error, start_time, end_time, formatReadableSize(total_size) FROM system.backups ORDER BY start_time DESC;

-- Restore one table under a new name, to test the backup
RESTORE TABLE foodrun.orders AS foodrun.orders_restore_test
  FROM S3('https://foodrun-backups.s3.eu-west-1.amazonaws.com/ch/full-2026-12-13/', '<key>', '<secret>');
```

Use a named collection (I.5) instead of putting keys in SQL. Keep backups in another account or region, with S3 Object Lock if you need immutability.

> ⚠️ Danger: A backup you have never restored is not a backup. Restore one table into a scratch name every month (K.5), and time it. That time is your real RTO.

### K.2 Schema migrations

| Tool | Label | Notes |
|---|---|---|
| `golang-migrate` (clickhouse driver) | `External tool (OSS)` | Plain SQL up/down files |
| Atlas | `External tool (OSS)` / commercial cloud | Declarative schema diff with ClickHouse support ⚠️ VERIFY feature level |
| dbt (`dbt-clickhouse`) | `External tool (OSS)` | Models and incremental tables; good for transforms, not for DDL of raw tables |
| Flyway | `External tool (commercial)` / community edition | ClickHouse support ⚠️ VERIFY edition |
| Liquibase (community extension) | `External tool (OSS)` | ⚠️ VERIFY maturity |

Rules:
- `ALTER TABLE ADD COLUMN` and `DROP COLUMN` are metadata-only and fast. `MODIFY COLUMN` type changes and `MODIFY ORDER BY` beyond appending new columns are **mutations** or not allowed. To change the `ORDER BY` key, create a new table and `INSERT ... SELECT`, then `EXCHANGE TABLES`.
- On clusters, use `ON CLUSTER` (self-managed) or the Replicated database engine. Cloud runs DDL on all replicas for you.

```sql
-- Swap a rebuilt table in at once
CREATE TABLE foodrun.orders_v2 AS foodrun.orders ENGINE = ReplicatedMergeTree ORDER BY (restaurant_id, order_date, order_id);  -- ⚠️ VERIFY engine args for your cluster
INSERT INTO foodrun.orders_v2 SELECT * FROM foodrun.orders;
EXCHANGE TABLES foodrun.orders AND foodrun.orders_v2;
```

### K.3 Upgrades

1. Read the changelog for **every** release between your version and the target. Look for "Backward Incompatible Change" sections.
2. Prefer **LTS** releases (26.3, 26.8) for production. Stable releases ship monthly.
3. Upgrade **one replica** first, run it for a day, then the rest. Replicas on mixed versions work during a rolling upgrade.
4. Settings with `compatibility = '26.3'` keep old setting defaults while you test new ones.
5. Upgrade Keeper separately; it is backward compatible across a rolling upgrade ⚠️ VERIFY for your versions.
6. Cloud upgrades are automatic (`Managed-service only`). You can choose a release channel (fast / regular / slow) and maintenance windows on some tiers ⚠️ VERIFY.

### K.4 Health-check script (self-managed)

```bash
#!/usr/bin/env bash
# foodrun-ch-health.sh — run from cron every 5 minutes, alert on non-zero exit
set -euo pipefail
CH="clickhouse-client --secure --host ${CH_HOST:-localhost} --user monitor --password ${CH_MONITOR_PW}"

curl -sf "https://${CH_HOST:-localhost}:8443/ping" >/dev/null || { echo "ping failed"; exit 2; }

RO=$($CH -q "SELECT count() FROM system.replicas WHERE is_readonly")
PARTS=$($CH -q "SELECT max(c) FROM (SELECT count() c FROM system.parts WHERE active GROUP BY database, table, partition)")
STUCK=$($CH -q "SELECT count() FROM system.mutations WHERE is_done = 0 AND create_time < now() - INTERVAL 1 HOUR")
FREE=$($CH -q "SELECT min(round(100 * free_space / total_space)) FROM system.disks")

echo "readonly=$RO max_parts=$PARTS stuck_mutations=$STUCK min_free_pct=$FREE"
[ "$RO" -eq 0 ] && [ "$PARTS" -lt 300 ] && [ "$STUCK" -eq 0 ] && [ "$FREE" -gt 15 ] || exit 1
```

### K.5 Maintenance schedule

| When | Task |
|---|---|
| **Daily** | Check J.4 queries 4, 7, 10, 11, 12 (errors, parts, mutations, replication, disk). Confirm last night's backup in `system.backups`. Look at top-5 expensive queries (J.4 query 5). |
| **Weekly** | Full backup. Review slow-query shapes and new users/grants. Check `system.detached_parts`. Check that `system.*_log` tables respect their TTL. |
| **Monthly** | Restore test (K.1). Run the Waste Hunt (H.9). Review the changelog for a newer patch of your LTS. Rotate passwords and certificates that are due. Review quotas and profiles. |
| **Quarterly** | Upgrade to the latest patch of your LTS (or next LTS). Capacity review (G.9). DR drill: fail over to a replica or restore into another region. Access review of roles. |

> ⚠️ Danger: Do not schedule `OPTIMIZE TABLE ... FINAL` as routine maintenance. It rewrites whole partitions and competes with normal merges. Use it only for a specific reason, on one partition (F.10).

**Official docs:** [Backup and restore](https://clickhouse.com/docs/operations/backup) · [BACKUP statement](https://clickhouse.com/docs/sql-reference/statements/backup) · [Cloud backups](https://clickhouse.com/docs/cloud/manage/backups) · [Updating ClickHouse](https://clickhouse.com/docs/operations/update) · [ALTER](https://clickhouse.com/docs/sql-reference/statements/alter) · [Changelog](https://clickhouse.com/docs/whats-new/changelog) · [SYSTEM statements](https://clickhouse.com/docs/sql-reference/statements/system) · [dbt integration](https://clickhouse.com/docs/integrations/dbt)

---

## L. Extensions, Plugins & Ecosystem

ClickHouse has no extension system like PostgreSQL's. Most features are built into the server binary. The ecosystem is drivers, ingest tools, proxies and operators.

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| Table engines: Kafka, S3, Iceberg, DeltaLake, PostgreSQL, MySQL | Integration (built in) | Read or stream external data | Built in | Apache-2.0 | All current versions; Iceberg and Delta features grow each release | ClickHouse Inc. |
| UDFs: SQL `CREATE FUNCTION` and executable UDFs | Extensibility | Custom functions (SQL lambdas, or scripts over stdin/stdout) | Built in / config | Apache-2.0 | All current versions | ClickHouse Inc. |
| ClickPipes | Managed ingest | Kafka, S3, Postgres CDC, MySQL CDC into Cloud | Cloud console | Commercial | Cloud only (`Managed-service only`) | ClickHouse Inc. |
| clickhouse-local / chDB | Embedded engine | Run SQL on files without a server; chDB is in-process for Python | Binary / `pip install chdb` | Apache-2.0 | Tracks server releases | ClickHouse Inc. |
| Official drivers (Go, Python `clickhouse-connect`, Java JDBC/client-v2, Node.js, Rust, C++) | Driver | App connectivity | Package managers | Apache-2.0 | See each driver's matrix | ClickHouse Inc. |
| ClickHouse Keeper | Coordination | ZooKeeper replacement for replication and DDL | Built in / separate binary | Apache-2.0 | Same versions as server | ClickHouse Inc. |
| chproxy | Proxy | Routing, per-user limits, response cache (D.4) | Binary / Docker | MIT | HTTP interface | Community (ContentSquare) ⚠️ VERIFY |
| Altinity Kubernetes Operator | Operator | Clusters on Kubernetes | Helm / kubectl | Apache-2.0 | Self-managed only | Altinity |
| ClickHouse Kubernetes operator (official) | Operator | Clusters on Kubernetes | Helm | ⚠️ VERIFY | ⚠️ VERIFY availability | ClickHouse Inc. |
| clickhouse-backup | Backup | Backups to S3/GCS/Azure, retention | Binary / Docker | MIT | Self-managed only | Altinity |
| dbt-clickhouse | Transformation | dbt adapter | `pip install dbt-clickhouse` | Apache-2.0 | dbt Core current | ClickHouse Inc. |
| Grafana ClickHouse data source | Visualisation | Dashboards from SQL | Grafana plugin catalog | Apache-2.0 | Grafana 10+ ⚠️ VERIFY | Grafana Labs + ClickHouse Inc. |
| Kafka Connect sink (ClickHouse) | Ingest | Exactly-once Kafka to ClickHouse | Connect plugin | Apache-2.0 | Kafka Connect | ClickHouse Inc. |
| Vector / Fluent Bit / OTel Collector exporters | Ingest | Logs and metrics into ClickHouse | Each tool's config | MPL-2.0 / Apache-2.0 | HTTP or native | Each project |
| Debezium / PeerDB (CDC) | CDC | Replicate OLTP changes | Connector / service | Apache-2.0 / ELv2 ⚠️ VERIFY | Use ReplacingMergeTree targets | Red Hat community / ClickHouse Inc. (PeerDB) |
| Superset, Metabase, Tableau, Power BI, Looker | BI | Reporting | Drivers/connectors | Mixed (OSS and commercial) | Via HTTP/JDBC/ODBC | Each vendor |

**Official docs:** [Integrations](https://clickhouse.com/docs/integrations/language-clients) · [Kafka](https://clickhouse.com/docs/integrations/kafka) · [ClickPipes](https://clickhouse.com/docs/integrations/clickpipes) · [chDB](https://clickhouse.com/docs/chdb) · [clickhouse-local](https://clickhouse.com/docs/operations/utilities/clickhouse-local) · [Iceberg engine](https://clickhouse.com/docs/engines/table-engines/integrations/iceberg) · [DeltaLake engine](https://clickhouse.com/docs/engines/table-engines/integrations/deltalake) · [dbt](https://clickhouse.com/docs/integrations/dbt) · [Grafana](https://clickhouse.com/docs/integrations/grafana)

---

## M. Workload Profiles (Production-Ready Configurations)

> These are **starting points**, not answers. Every number below assumes the hardware stated, and must be checked with your own data and a load test (`clickhouse-benchmark`, F.12) before production. Server settings go in `config.d/*.xml`. Query settings go in a profile in `users.d/*.xml`. In Cloud, most server settings are `not configurable (managed)`; use profiles and `ALTER USER ... SETTINGS` instead.

### M.1 Local dev (laptop, Docker, 4 vCPU / 8 GB)

**Assumptions:** one node, small FoodRun sample, one developer.

```xml
<clickhouse>
  <max_server_memory_usage_to_ram_ratio>0.5</max_server_memory_usage_to_ram_ratio>
  <mark_cache_size>268435456</mark_cache_size>          <!-- 256 MiB -->
  <max_concurrent_queries>20</max_concurrent_queries>
  <logger><level>information</level></logger>
  <query_log><ttl>event_date + INTERVAL 3 DAY DELETE</ttl></query_log>
</clickhouse>
```

**What changed and why:** less memory and a smaller mark cache so the laptop stays usable; short log retention. **Trade-offs:** not representative of production speed. Never copy this to prod.

### M.2 Small production (1 shard × 2 replicas, 8 vCPU / 32 GB, NVMe, 3 Keeper nodes)

**Assumptions:** under 1 TB compressed, a few dashboards, batched inserts every few seconds.

```xml
<clickhouse>
  <max_server_memory_usage_to_ram_ratio>0.8</max_server_memory_usage_to_ram_ratio>
  <max_concurrent_queries>100</max_concurrent_queries>
  <mark_cache_size>2147483648</mark_cache_size>          <!-- 2 GiB -->
</clickhouse>
<!-- users.d profile 'default' -->
<profiles><default>
  <max_memory_usage>8000000000</max_memory_usage>
  <max_execution_time>120</max_execution_time>
  <async_insert>1</async_insert>
  <wait_for_async_insert>1</wait_for_async_insert>
</default></profiles>
```

**What changed and why:** 2 replicas for HA; per-query memory cap so one query cannot take the node; async inserts for small writers. **Trade-offs:** no sharding, so growth means bigger nodes. Two replicas survive one failure only.

### M.3 Medium production (2 shards × 2 replicas, 16 vCPU / 64 GB) — FoodRun default

**Assumptions:** 1–10 TB compressed, BI + app events + nightly ETL. Full example in D.7.

```xml
<profiles>
  <dashboard_profile>
    <max_threads>8</max_threads>
    <max_memory_usage>10000000000</max_memory_usage>
    <max_execution_time>30</max_execution_time>
    <use_query_cache>1</use_query_cache>
    <query_cache_ttl>60</query_cache_ttl>
    <readonly>1</readonly>
  </dashboard_profile>
  <etl_profile>
    <max_memory_usage>30000000000</max_memory_usage>
    <max_bytes_ratio_before_external_group_by>0.5</max_bytes_ratio_before_external_group_by>
    <max_bytes_ratio_before_external_sort>0.5</max_bytes_ratio_before_external_sort>
    <!-- older versions without the ratio settings: max_bytes_before_external_group_by / _sort in bytes -->
    <max_execution_time>3600</max_execution_time>
  </etl_profile>
</profiles>
```

**What changed and why:** dashboards are capped and cached; ETL can use more memory and spills `GROUP BY` / `ORDER BY` to disk at half its limit. Workload scheduling (C.15) can give dashboards priority. **Trade-offs:** cache can show data up to 60 s old; spills are slower than RAM.

### M.4 High-throughput ingest (event stream, 500k+ rows/s)

**Assumptions:** Kafka or ClickPipes feeding `foodrun.order_events`; queries are mostly MVs.

```xml
<profiles><ingest_profile>
  <async_insert>1</async_insert>
  <wait_for_async_insert>1</wait_for_async_insert>
  <async_insert_max_data_size>104857600</async_insert_max_data_size>   <!-- 100 MiB -->
  <min_insert_block_size_rows>1000000</min_insert_block_size_rows>
  <max_insert_threads>4</max_insert_threads>
</ingest_profile></profiles>
<!-- Keep MergeTree parts_to_delay_insert (1000) and parts_to_throw_insert (3000) at their defaults (C.7) -->
```

**What changed and why:** larger batches mean fewer parts and less merge work; the parts limits stay at their defaults as a safety net. **Trade-offs:** async inserts add a little latency before data is visible. If merges still fall behind, add CPU or batch more; do not raise the parts limits to hide it. Few MVs on the hot table (each MV is another insert).

### M.5 Read-heavy (customer-facing dashboards, many short queries)

**Assumptions:** hundreds of concurrent users, p95 under 1 s, data changes every minute.

- More replicas (or Cloud replicas / a read-only warehouse) behind a load balancer.
- `max_threads` 2–4 per query so many queries run at once.
- Query cache or chproxy cache; MVs or projections for the top 10 query shapes.
- `max_concurrent_queries` raised to match, with `max_concurrent_queries_for_user` to protect fairness.
- `load_balancing = 'nearest_hostname'` or `in_order` for stable cache hits (D.6).

**Trade-offs:** more replicas means more storage (self-managed) and more compute cost; caches can serve slightly old data.

### M.6 Write-heavy (CDC from the FoodRun Postgres, many updates)

**Assumptions:** Debezium/PeerDB/ClickPipes CDC into `ReplacingMergeTree(version, is_deleted)`.

```sql
CREATE TABLE foodrun.orders_cdc
(
    order_id UInt64, status LowCardinality(String), amount Decimal(10,2),
    updated_at DateTime64(3), version UInt64, is_deleted UInt8
)
ENGINE = ReplacingMergeTree(version, is_deleted)
ORDER BY order_id;
-- Read the latest state:
SELECT * FROM foodrun.orders_cdc FINAL WHERE order_id = 42;
```

**What changed and why:** updates become inserts of a newer version; merges remove old versions. **Trade-offs:** reads need `FINAL` or `argMax` for exact results (F.10); deletes need the `is_deleted` column. Avoid `ALTER UPDATE` for row-by-row changes.

### M.7 Analytics / data science (large ad-hoc scans, joins)

**Assumptions:** few users, big queries over months of data; separate from dashboards.

- Separate replica, cluster or Cloud warehouse so ad-hoc work cannot slow dashboards (H.5).
- High `max_memory_usage` with spill settings (M.3 `etl_profile`); `join_algorithm = 'auto'` or `'grace_hash'` for big joins (F.7).
- Parallel replicas for very large scans (`enable_parallel_replicas`) ⚠️ VERIFY setting name for your version.
- Quotas on `read_bytes` per day to stop surprise full scans (H.6).

**Trade-offs:** separate compute costs money; idle it when not in use (Cloud idling or scheduled scale-down).

**Official docs:** [Settings](https://clickhouse.com/docs/operations/settings/settings) · [Server settings](https://clickhouse.com/docs/operations/server-configuration-parameters/settings) · [MergeTree settings](https://clickhouse.com/docs/operations/settings/merge-tree-settings) · [Settings profiles](https://clickhouse.com/docs/operations/settings/settings-profiles) · [Asynchronous inserts](https://clickhouse.com/docs/optimize/asynchronous-inserts) · [ReplacingMergeTree](https://clickhouse.com/docs/engines/table-engines/mergetree-family/replacingmergetree) · [Parallel replicas](https://clickhouse.com/docs/deployment-guides/parallel-replicas) · [Workload scheduling](https://clickhouse.com/docs/operations/workload-scheduling) · [Usage recommendations](https://clickhouse.com/docs/operations/tips)

---

## N. Troubleshooting & Anti-Patterns

Each item: **Symptom → Diagnose → Root causes → Fix → Prevent.** Query numbers refer to J.4.

### N.1 Connection exhaustion
- **Symptom:** clients get `TOO_MANY_SIMULTANEOUS_QUERIES` (202), or connection refused / timeouts at the load balancer.
- **Diagnose:** J.4 queries 1 and 2; compare with `max_concurrent_queries` and `max_connections` (C.3).
- **Root causes:** BI tool opening one query per panel with no limit; clients not reusing connections; slow queries holding slots.
- **Fix:** per-user caps (`max_concurrent_queries_for_user`), chproxy in front (D.4), kill the long queries (J.4 query 3).
- **Prevent:** driver pools sized by D.3; `max_execution_time` on every profile.

### N.2 High CPU
- **Symptom:** CPU near 100%, latency up for everyone.
- **Diagnose:** J.4 query 5 (by CPU) and query 9 (merges). Split query CPU from merge CPU.
- **Root causes:** full scans from an `ORDER BY` key that does not match filters; too many small parts causing merge storms; heavy `FINAL`.
- **Fix:** fix the top query shape (F.2–F.3); lower `max_threads` for dashboards; batch inserts.
- **Prevent:** workload scheduling (C.15); review new query shapes weekly.

### N.3 High memory / OOM
- **Symptom:** `MEMORY_LIMIT_EXCEEDED` (241), or the OS kills `clickhouse-server`.
- **Diagnose:** J.4 query 6; `system.asynchronous_metrics` `MemoryResident`; `dmesg` for OOM killer.
- **Root causes:** big `GROUP BY` or joins with no spill; `max_server_memory_usage_to_ram_ratio` too high on a shared host; huge caches.
- **Fix:** spill settings (C.1, F.9); `grace_hash` join; put the smaller table on the right of the join.
- **Prevent:** per-profile `max_memory_usage`; leave 10–20% RAM for the OS and page cache.

### N.4 Disk saturation
- **Symptom:** disk full, inserts fail, merges stop ("not enough space").
- **Diagnose:** J.4 queries 12 and 13; `system.detached_parts`; size of `system.*_log` tables.
- **Root causes:** no TTL; system logs growing; merges need free space roughly equal to the parts they merge; forgotten `FREEZE` shadow copies.
- **Fix:** drop old partitions (`ALTER TABLE ... DROP PARTITION`), clean `shadow/`, add TTL, move cold data to S3 (H.7).
- **Prevent:** alert at 15% free (J.5); TTL on every large table and on system logs.

### N.5 Slow queries
- **Symptom:** dashboards that used to take 200 ms now take seconds.
- **Diagnose:** `EXPLAIN indexes = 1` (F.3); `read_rows` vs `result_rows` in `query_log`; parts count.
- **Root causes:** filter does not use the primary key prefix; data growth; too many parts; mark cache misses (E.2).
- **Fix:** projection or MV for that shape (F.6); skip index if selective (F.4); better types (F.5).
- **Prevent:** design `ORDER BY` from the top query list before loading data.

### N.6 Lock contention (DDL and mutations)
- **Symptom:** `ALTER` or `DROP` waits; queries block on `TABLE_IS_DROPPED` / lock timeouts.
- **Diagnose:** `system.processes` for long `ALTER`; `system.mutations`; `lock_acquire_timeout` errors.
- **Root causes:** a long `SELECT` holding a table lock while DDL waits; many mutations queued.
- **Fix:** run DDL in quiet windows; kill blocking queries; avoid many small `ALTER UPDATE`s.
- **Prevent:** use lightweight deletes or `ReplacingMergeTree` instead of mutations (M.6).

### N.7 Replication lag
- **Symptom:** replicas return different row counts; `absolute_delay` grows.
- **Diagnose:** J.4 query 11; `system.replication_queue` `last_exception`, `num_tries`.
- **Root causes:** a replica's slow disk or network; Keeper latency; big merges being fetched; a stuck queue entry.
- **Fix:** fix the slow node; `SYSTEM RESTART REPLICA db.table` for a stuck queue; `SYSTEM SYNC REPLICA` to wait.
- **Prevent:** same hardware on all replicas; Keeper on dedicated fast disks (G.4).

### N.8 Cache misses
- **Symptom:** the same query is slow every time; `MarkCacheMisses` high; S3 reads repeated.
- **Diagnose:** E.2 and E.5 hit-ratio queries.
- **Root causes:** caches too small for the working set; restarts clearing caches; filesystem cache off for S3 disks.
- **Fix:** raise `mark_cache_size`; enable the filesystem cache on S3 disks; query cache for dashboards.
- **Prevent:** size caches from the hot data set, not the total data (E.8).

### N.9 Connection leaks
- **Symptom:** `TCPConnection` / `HTTPConnection` keep growing while queries stay flat.
- **Diagnose:** J.4 query 1 over time; group by `client_hostname` (query 2).
- **Root causes:** apps creating a new client per request and never closing it; keep-alive longer than the load balancer's idle timeout.
- **Fix:** one shared client/pool per process (D.5); align keep-alive timeouts (D.2).
- **Prevent:** alert on connection count vs a baseline.

### N.10 Excessive indexing (too many skip indexes / projections)
- **Symptom:** slow inserts and merges, little read benefit.
- **Diagnose:** `system.data_skipping_indices` sizes; `query_log.projections` usage; insert time per part in `part_log`.
- **Root causes:** skip indexes added "just in case"; projections on every column.
- **Fix:** drop unused ones (Waste Hunt 6 and 7).
- **Prevent:** add an index only with a before/after `EXPLAIN indexes = 1`.

### N.11 Poor partitioning
- **Symptom:** "Too many partitions for single INSERT block" (error 252); thousands of tiny parts.
- **Diagnose:** count partitions and rows per partition in `system.parts`.
- **Root causes:** partition key with high cardinality (by `customer_id` or by day on small tables).
- **Fix:** rebuild with `PARTITION BY toYYYYMM(...)` (K.2 swap method).
- **Prevent:** partition only for lifecycle (TTL, drop); aim for tens to low thousands of partitions in total.

### N.12 Unnecessary background jobs
- **Symptom:** merges, mutations or refreshes using CPU with no one reading the results.
- **Diagnose:** `system.merges`, `system.mutations`, `system.view_refreshes` (refreshable MVs).
- **Root causes:** refreshable MVs on short intervals; MVs feeding unused tables; old Kafka consumers.
- **Fix:** drop or slow down the jobs; `SYSTEM STOP VIEW` for refreshable MVs during investigation ⚠️ VERIFY.
- **Prevent:** owners and a purpose written in the table `COMMENT`.

### N.13 ClickHouse-specific problems

**Too many parts** (error 252 `TOO_MANY_PARTS`, or inserts delayed)
- **Diagnose:** J.4 queries 7 and 8 (avg rows per new part).
- **Root causes:** many small inserts (rows per insert in the hundreds); partition key too fine; merges starved of CPU or disk.
- **Fix:** batch on the client (10k–1M rows, about 1 insert per second per table) or turn on `async_insert`; fix the partition key.
- **Prevent:** alert at 300 parts per partition; never "fix" by only raising `parts_to_throw_insert`.

**Stuck mutations**
- **Diagnose:** J.4 query 10; `latest_fail_reason`.
- **Root causes:** a mutation that fails on some rows (bad type cast); too many mutations queued; not enough free disk.
- **Fix:** `KILL MUTATION WHERE mutation_id = '...'`, then fix and rerun.
- **Prevent:** test mutations on a copy; prefer lightweight `DELETE`/`UPDATE` or table rebuilds.

**Keeper problems / read-only replicas**
- **Symptom:** inserts fail with `TABLE_IS_READ_ONLY`; `is_readonly = 1` in `system.replicas`.
- **Diagnose:** `echo mntr | nc keeper1 9181`; Keeper logs; `system.zookeeper_connection`.
- **Root causes:** Keeper lost quorum; Keeper disk slow or full; session expired after a long GC or network split; metadata lost on one replica.
- **Fix:** restore Keeper quorum first; then `SYSTEM RESTART REPLICA`; for lost metadata `SYSTEM RESTORE REPLICA db.table`.
- **Prevent:** 3 (or 5) Keeper nodes on separate hosts with fast disks; monitor `zk_avg_latency`.

**Materialized view fan-out**
- **Symptom:** inserts into one table are slow or fail; errors mention an MV.
- **Root causes:** many MVs on one source; an MV doing joins per insert block; a failing MV blocks the source insert.
- **Fix:** merge MVs; move joins into dictionaries (E.7); `materialized_views_ignore_errors` only for non-critical MVs ⚠️ VERIFY.
- **Prevent:** keep MVs per source table small in number; test insert speed after adding each.

**`FINAL` cost**
- **Symptom:** queries on `ReplacingMergeTree` with `FINAL` are many times slower.
- **Fix:** filter on the primary key so `FINAL` touches fewer parts; `argMax` patterns; `do_not_merge_across_partitions_select_final = 1` when versions never cross partitions (F.10).
- **Prevent:** design partitions so all versions of a row stay in one partition.

### N.14 Anti-patterns

| Anti-pattern | Why it hurts | Do instead |
|---|---|---|
| Row-by-row inserts | Too many parts, merge storms | Batch or async inserts |
| `ALTER UPDATE` for OLTP-style updates | Each is a mutation that rewrites parts | `ReplacingMergeTree`, lightweight updates (beta) |
| `SELECT *` on wide tables | Reads every column file | Select only needed columns |
| `Nullable` everywhere | Extra null map per column, slower | Default values unless null has meaning |
| Using ClickHouse as the system of record for transactions | No multi-statement ACID transactions | Keep OLTP in Postgres; CDC into ClickHouse |
| Scheduled `OPTIMIZE FINAL` | Rewrites data constantly | Let merges work; use `FINAL` at read time if needed |
| Big joins with the large table on the right | Right side is loaded into memory | Large table on the left, or dictionaries |
| One huge Distributed cluster for everything | Noisy neighbours | Separate compute (warehouses, replicas) per workload |

**Official docs:** [Best practices](https://clickhouse.com/docs/best-practices) · [Avoid mutations](https://clickhouse.com/docs/best-practices/avoid-mutations) · [Avoid OPTIMIZE FINAL](https://clickhouse.com/docs/best-practices/avoid-optimize-final) · [Insert strategy](https://clickhouse.com/docs/best-practices/selecting-an-insert-strategy) · [Partitioning key](https://clickhouse.com/docs/best-practices/choosing-a-partitioning-key) · [SYSTEM statements](https://clickhouse.com/docs/sql-reference/statements/system) · [Keeper](https://clickhouse.com/docs/guides/sre/keeper/clickhouse-keeper) · [Replication](https://clickhouse.com/docs/engines/table-engines/mergetree-family/replication)

---

## O. Quick Reference & Checklists

### O.1 Admin commands

```sql
SELECT version(); SELECT uptime();
SHOW PROCESSLIST;                                   -- or system.processes
KILL QUERY WHERE query_id = '...' SYNC;
KILL MUTATION WHERE database = 'foodrun' AND mutation_id = '...';
SYSTEM RELOAD CONFIG;                               -- apply 'reload'-scope settings
SYSTEM FLUSH LOGS;                                  -- write buffered system logs now
SYSTEM SYNC REPLICA foodrun.orders;                 -- wait until replica caught up
SYSTEM RESTART REPLICA foodrun.orders;              -- re-init Keeper session for a table
SYSTEM STOP MERGES foodrun.orders; SYSTEM START MERGES foodrun.orders;
SHOW CREATE TABLE foodrun.orders;
SHOW GRANTS FOR grafana_ro;
SELECT * FROM system.settings WHERE changed;        -- settings changed in this session/profile
SELECT * FROM system.server_settings WHERE changed; -- server settings not at default
```

### O.2 Top 20 parameters

| # | Parameter | Default | Scope |
|---|---|---|---|
| 1 | `max_server_memory_usage_to_ram_ratio` | 0.9 | reload |
| 2 | `max_memory_usage` | 0 (unlimited, OSS) | dynamic (profile) |
| 3 | `max_bytes_ratio_before_external_group_by` | 0.5 | dynamic |
| 4 | `max_threads` | auto (cores) | dynamic |
| 5 | `max_concurrent_queries` | see C.3 ⚠️ VERIFY | reload |
| 6 | `max_concurrent_queries_for_user` | 0 | dynamic (profile) |
| 7 | `max_execution_time` | 0 | dynamic |
| 8 | `async_insert` | 1 from 26.2/26.3; 0 earlier | dynamic |
| 9 | `parts_to_delay_insert` | 1000 | table |
| 10 | `parts_to_throw_insert` | 3000 | table |
| 11 | `background_pool_size` | 16 | reload (increase only) ⚠️ VERIFY |
| 12 | `mark_cache_size` | 5 GiB | reload ⚠️ VERIFY |
| 13 | `uncompressed_cache_size` | 0 | reload ⚠️ VERIFY |
| 14 | `use_query_cache` | 0 | dynamic |
| 15 | `index_granularity` | 8192 | table (creation) |
| 16 | `ttl_only_drop_parts` | 0 | table |
| 17 | `max_partitions_per_insert_block` | 100 | dynamic |
| 18 | `insert_quorum` | 0 | dynamic |
| 19 | `max_table_size_to_drop` | 50 GB (Cloud: 1 TB) | reload |
| 20 | `join_algorithm` | `default` ⚠️ VERIFY | dynamic |

### O.3 Performance checklist
- [ ] `ORDER BY` key starts with the columns most queries filter on (low cardinality first)
- [ ] `EXPLAIN indexes = 1` shows granules skipped for the top 10 queries
- [ ] Inserts are batched (avg rows per new part in the thousands or more) or use `async_insert`
- [ ] Partition key is coarse (month or day on big tables), used for lifecycle
- [ ] `LowCardinality` on repeated strings; smallest numeric types; codecs on time-series columns
- [ ] MVs or projections for the heaviest repeated query shapes
- [ ] Spill settings on for ETL and analyst profiles
- [ ] Dashboards have a profile with `max_threads`, `max_execution_time` and query cache

### O.4 Production readiness checklist
- [ ] At least 2 replicas per shard, in different AZs; 3 Keeper nodes (self-managed)
- [ ] Backups to S3 in another account/region, with a tested restore (K.1)
- [ ] TTL on large tables and on `system.*_log` tables
- [ ] Settings profiles and quotas for every user type
- [ ] Prod running an LTS release; upgrade plan written (K.3)
- [ ] Disk alerts at 15% free; parts alert at 300 per partition
- [ ] `max_table_size_to_drop` left on; Danger callouts in runbooks read

### O.5 Security checklist
- [ ] `default` user locked (password, localhost only, or removed)
- [ ] TLS on, plain ports closed (I.4); Cloud IP access list or Private Link
- [ ] Every app has its own user with least-privilege roles (I.2)
- [ ] Secrets via `from_env` / named collections, not in config files
- [ ] Row policies for multi-tenant data, with a `USING 1` policy for full-access roles
- [ ] `query_log` and `session_log` kept for the audit period and shipped off-box
- [ ] Encryption at rest (disk, bucket SSE, or Cloud default / CMEK on Enterprise)

### O.6 Monitoring checklist
- [ ] Prometheus endpoint scraped (self-managed :9363 or Cloud API endpoint)
- [ ] Alerts from J.5 created and tested
- [ ] Grafana dashboard for queries, parts, merges, replication, disk
- [ ] Keeper metrics scraped
- [ ] Daily review of J.4 query 5 (expensive queries)

### O.7 Cost checklist
- [ ] Waste Hunt (H.9) run this month
- [ ] Non-production services idle or scaled down outside working hours
- [ ] Cold data on S3 via TTL moves; old data aggregated or deleted
- [ ] Heavy ad-hoc work on separate compute that idles
- [ ] Quotas on `read_bytes` for ad-hoc users
- [ ] Pricing reviewed on the [pricing page](https://clickhouse.com/pricing) (no prices kept in this guide)

### O.8 Tools quick list

| Task | Tool |
|---|---|
| Shell / scripts | `clickhouse-client`, `clickhouse-local` |
| Load test | `clickhouse-benchmark` |
| Proxy / caching | chproxy |
| Kubernetes | Altinity operator |
| Backups | `BACKUP`/`RESTORE`, clickhouse-backup |
| Migrations | golang-migrate, Atlas, dbt |
| Monitoring | Built-in Prometheus endpoint, Grafana plugin, Cloud console |

**Official docs:** [SQL statements: SYSTEM](https://clickhouse.com/docs/sql-reference/statements/system) · [Settings](https://clickhouse.com/docs/operations/settings/settings) · [Server settings](https://clickhouse.com/docs/operations/server-configuration-parameters/settings) · [Cloud production readiness](https://clickhouse.com/docs/products/cloud/guides/production-readiness) · [Usage recommendations](https://clickhouse.com/docs/operations/tips)

---

## Sources

All accessed 2026-12-17.

- ClickHouse — Session settings: https://clickhouse.com/docs/operations/settings/settings
- ClickHouse — Server configuration parameters: https://clickhouse.com/docs/operations/server-configuration-parameters/settings
- ClickHouse — MergeTree settings: https://clickhouse.com/docs/operations/settings/merge-tree-settings
- ClickHouse — Query complexity restrictions: https://clickhouse.com/docs/operations/settings/query-complexity
- ClickHouse — Memory overcommit: https://clickhouse.com/docs/operations/settings/memory-overcommit
- ClickHouse — Settings profiles: https://clickhouse.com/docs/operations/settings/settings-profiles
- ClickHouse — Constraints on settings: https://clickhouse.com/docs/operations/settings/constraints-on-settings
- ClickHouse — Configuration files: https://clickhouse.com/docs/operations/configuration-files
- ClickHouse — Caches: https://clickhouse.com/docs/operations/caches
- ClickHouse — Query cache: https://clickhouse.com/docs/operations/query-cache
- ClickHouse — Workload scheduling: https://clickhouse.com/docs/operations/workload-scheduling
- ClickHouse — Quotas: https://clickhouse.com/docs/operations/quotas
- ClickHouse — External disks for storing data: https://clickhouse.com/docs/operations/storing-data
- ClickHouse — Usage recommendations: https://clickhouse.com/docs/operations/tips
- ClickHouse — Updating ClickHouse: https://clickhouse.com/docs/operations/update
- ClickHouse — Backup and restore: https://clickhouse.com/docs/operations/backup
- ClickHouse — Access rights: https://clickhouse.com/docs/operations/access-rights
- ClickHouse — LDAP: https://clickhouse.com/docs/operations/external-authenticators/ldap
- ClickHouse — Kerberos: https://clickhouse.com/docs/operations/external-authenticators/kerberos
- ClickHouse — Monitoring: https://clickhouse.com/docs/operations/monitoring
- ClickHouse — OpenTelemetry: https://clickhouse.com/docs/operations/opentelemetry
- ClickHouse — System tables: https://clickhouse.com/docs/operations/system-tables
- ClickHouse — ClickHouse Keeper: https://clickhouse.com/docs/guides/sre/keeper/clickhouse-keeper
- ClickHouse — Network ports: https://clickhouse.com/docs/guides/sre/network-ports
- ClickHouse — Configuring SSL: https://clickhouse.com/docs/guides/sre/configuring-ssl
- ClickHouse — Scaling clusters: https://clickhouse.com/docs/guides/sre/scaling-clusters
- ClickHouse — Architecture: horizontal scaling: https://clickhouse.com/docs/architecture/horizontal-scaling
- ClickHouse — Architecture: replication: https://clickhouse.com/docs/architecture/replication
- ClickHouse — Parallel replicas: https://clickhouse.com/docs/deployment-guides/parallel-replicas
- ClickHouse — MergeTree engine: https://clickhouse.com/docs/engines/table-engines/mergetree-family/mergetree
- ClickHouse — Data replication: https://clickhouse.com/docs/engines/table-engines/mergetree-family/replication
- ClickHouse — ReplacingMergeTree: https://clickhouse.com/docs/engines/table-engines/mergetree-family/replacingmergetree
- ClickHouse — Distributed engine: https://clickhouse.com/docs/engines/table-engines/special/distributed
- ClickHouse — Text indexes: https://clickhouse.com/docs/reference/engines/table-engines/mergetree-family/textindexes
- ClickHouse — Sparse primary indexes: https://clickhouse.com/docs/optimize/sparse-primary-indexes
- ClickHouse — Data skipping indexes: https://clickhouse.com/docs/optimize/skipping-indexes
- ClickHouse — Asynchronous inserts: https://clickhouse.com/docs/optimize/asynchronous-inserts
- ClickHouse — Projections: https://clickhouse.com/docs/data-modeling/projections
- ClickHouse — Compression: https://clickhouse.com/docs/data-compression/compression-in-clickhouse
- ClickHouse — Best practices: https://clickhouse.com/docs/best-practices
- ClickHouse — TTL guide: https://clickhouse.com/docs/guides/developer/ttl
- ClickHouse — Lightweight delete: https://clickhouse.com/docs/guides/developer/lightweight-delete
- ClickHouse — UPDATE statement: https://clickhouse.com/docs/reference/statements/update
- ClickHouse — BACKUP statement: https://clickhouse.com/docs/sql-reference/statements/backup
- ClickHouse — SYSTEM statements: https://clickhouse.com/docs/sql-reference/statements/system
- ClickHouse — CREATE ROW POLICY: https://clickhouse.com/docs/sql-reference/statements/create/row-policy
- ClickHouse — Named collections: https://clickhouse.com/docs/operations/named-collections
- ClickHouse — Prometheus integration: https://clickhouse.com/docs/integrations/prometheus
- ClickHouse — Grafana plugin: https://clickhouse.com/docs/integrations/grafana
- ClickHouse — Language clients: https://clickhouse.com/docs/integrations/language-clients
- ClickHouse — ClickPipes: https://clickhouse.com/docs/integrations/clickpipes
- ClickHouse — Cloud tiers: https://clickhouse.com/docs/products/cloud/features/cloud-tiers
- ClickHouse — Cloud billing overview: https://clickhouse.com/docs/products/cloud/reference/billing/billing-overview
- ClickHouse — Cloud warehouses: https://clickhouse.com/docs/products/cloud/features/infrastructure/warehouses
- ClickHouse — Cloud compute generations: https://clickhouse.com/docs/products/cloud/features/compute-generations
- ClickHouse — SharedMergeTree: https://clickhouse.com/docs/cloud/reference/shared-merge-tree
- ClickHouse — Cloud backups: https://clickhouse.com/docs/cloud/manage/backups
- ClickHouse — Cloud IP filters: https://clickhouse.com/docs/cloud/security/setting-ip-filters
- ClickHouse — Cloud Private Link: https://clickhouse.com/docs/cloud/security/private-link-overview
- ClickHouse — Changelog: https://clickhouse.com/docs/whats-new/changelog
- ClickHouse — Release 26.8 blog: https://clickhouse.com/blog/clickhouse-release-26-08
- ClickHouse — Release 26.3 presentation: https://presentations.clickhouse.com/2026-release-26.3/
- ClickHouse — Pricing: https://clickhouse.com/pricing
- chproxy — Documentation: https://www.chproxy.org/

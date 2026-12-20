# MongoDB — Architecture, Configuration & Efficiency Guide

> Commands reference: [01-commands.md](01-commands.md)
> Versions covered: MongoDB 7.0, 8.0 and 9.0 (current stable as of this date), with notes on the 8.1–8.3 minor releases. 6.0 and earlier are end-of-life and are mentioned only for history.
> Editions / services: MongoDB Community Server (SSPL), MongoDB Enterprise Advanced (commercial), MongoDB Atlas (managed: Free, Flex and Dedicated clusters; Atlas Core and Atlas Infinite editions). Compatible-but-different services (Amazon DocumentDB, Azure Cosmos DB for MongoDB) are out of scope; see the note in section A.
> Last verified: 2026-12-12 (server parameters, driver pool defaults, Atlas limits/settings/billing, mongosync and deprecations checked against mongodb.com/docs on this date)

**How to read this guide.** Every feature carries one label:
`Native` (in Community Server) · `Native (paid edition / license)` (Enterprise Advanced, and usually Atlas too) · `Managed-service only` (Atlas) · `External tool (OSS)` · `External tool (commercial)`.
"Default" always means the documented out-of-the-box value. "Starting point" is a rule of thumb to begin load testing from, never a promise of the best value.

---

## ⚡ Efficiency at a Glance

The question this guide answers: *how do I make MongoDB do the most work with the fewest resources, with nothing sitting idle or over-provisioned?* These are the levers, roughly in order of impact.

| Lever | What it saves | Type (Native/Paid/Managed/External) | Where configured | Section |
|---|---|---|---|---|
| Right indexes (ESR rule, covered queries, drop unused indexes) | CPU, disk I/O, WiredTiger cache, write amplification | Native | `createIndex`, `$indexStats` | F, H |
| One long-lived `MongoClient` per process + sized driver pool (`maxPoolSize`, `minPoolSize`, `maxIdleTimeMS`) | Server threads and RAM per connection, TLS/auth handshakes | Native (driver) | Connection string / driver options | D |
| WiredTiger cache sizing (default 50% of (RAM − 1 GB)); set explicitly in containers | RAM; avoids OOM kills and swap | Native | `storage.wiredTiger.engineConfig.cacheSizeGB` / `cacheSizePct` | C, E |
| Block compression choice (`snappy` default, `zstd` for colder/larger data) | Disk space, storage cost, I/O | Native | `storage.wiredTiger.collectionConfig.blockCompressor`, per collection | C, H |
| TTL indexes | Storage; removes manual purge jobs | Native | `createIndex(..., {expireAfterSeconds})` | E, H |
| Schema design: embed what is read together, bound arrays, avoid `$lookup` on hot paths | Round trips, CPU, cache footprint | Native | Data model | F |
| Read preference / secondaries / analytics nodes for reporting | Primary CPU; isolates analytics | Native; analytics nodes are Managed-service only | Driver `readPreference`, Atlas node config | G, H |
| Server-side time limits (`maxTimeMS`, `defaultMaxTimeMS` 8.0+, per-shape `maxTimeMS` 9.0+, `maxEstimatedScanBytes` 9.0+) | Runaway query CPU and memory | Native | Query option, `setClusterParameter`, `setQuerySettings`, `setParameter` | F, H |
| Atlas cluster tier auto-scaling (reactive + predictive) with min/max bounds | Over-provisioned compute; manual resizing | Managed-service only | Atlas UI / CLI / Terraform | H |
| Atlas pause (M10+, up to 30 days) for idle non-prod clusters | Most compute cost while idle (storage still billed) | Managed-service only | Atlas UI / CLI | H |
| Free / Flex clusters for dev, test and tiny apps | Dedicated-cluster cost | Managed-service only | Atlas | H |
| Atlas Online Archive (tiering to object storage) | Hot-cluster storage for cold data | Managed-service only | Atlas | H |
| `autoCompact` (8.0+) / `compact` after large deletes | Reclaims disk held by WiredTiger free space | Native | `db.runCommand({autoCompact: true})` | K |
| Time series collections (bucketed, compressed) for metrics/events | Storage and index size for time-stamped data | Native | `createCollection(..., {timeseries})` | F, H |
| Network compression (`snappy,zstd,zlib` server default) | Cross-AZ / cross-region egress | Native | `net.compression.compressors`, URI `compressors=` | C, H |
| Ingress admission control and connection-establishment rate limiting (8.0.12+/8.2+) | Protects CPU from connection storms | Native | `setParameter` | D |
| Sharding only when one replica set is truly out of headroom; good shard key | Avoids paying for mongos, config servers and extra shards too early | Native | `sh.shardCollection` | G |
| Atlas Infinite (public preview): compute separated from storage, read-only nodes without initial sync | Pre-provisioning for peaks; storage scales without tier change | Managed-service only | Atlas | A, H |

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

### A.1 The pieces

| Component | What it is | Label |
|---|---|---|
| `mongod` | The database server process. Stores data, runs queries, takes part in replication. | Native |
| `mongos` | The query router for sharded clusters. Holds no user data; routes each operation to the right shard(s) and merges results. | Native |
| Config servers | A replica set (`sharding.clusterRole: configsvr`) that stores sharding metadata: which chunk ranges live on which shard. From 8.0 a config server can also hold user data ("config shard"). | Native |
| `mongot` | The search process behind MongoDB Search (full-text) and Vector Search. On Atlas it runs on the cluster nodes or on separate Search Nodes; for self-managed Community you install and run `mongot` yourself alongside `mongod` (MongoDB's deployment-options page) ⚠️ VERIFY minimum server version and GA status for your build. | Native (Atlas: Managed) |
| Drivers | Official client libraries (Java, Node.js, Python, Go, C#, etc.). They own connection pooling, server discovery, retries and read-preference routing. | Native |
| `mongosh` | The interactive shell. | Native |
| Database Tools | `mongodump`, `mongorestore`, `mongoexport`, `mongoimport`, `mongostat`, `mongotop`, `bsondump`. Versioned separately from the server. | Native |

**Terms used throughout.** A *document* is a BSON (binary JSON) record, max 16 MB. A *collection* is a group of documents (like a table). A *replica set* is a group of `mongod` processes holding the same data: one *primary* takes writes, *secondaries* copy them. The *oplog* (operations log) is the capped collection `local.oplog.rs` that secondaries replay. A *shard* is one replica set holding part of a sharded collection's data.

### A.2 Process and thread model

- `mongod` is **one multi-threaded process** per instance. There is no process-per-connection model like PostgreSQL.
- Each client connection is served by a dedicated server thread. The `net.serviceExecutor` option (an alternative "adaptive" model) was **removed in 5.0**, so this is the only model in 7.0–9.0.
- Each connection costs memory (thread stack plus session state). The current production notes and Atlas limits pages publish no per-connection figure, so measure it on your own workload (compare `serverStatus` memory before and after opening a batch of connections). This is why thousands of idle connections waste RAM and why driver pool sizing matters (section D).
- Background threads include: WiredTiger eviction and checkpoint threads, the TTL monitor (deletes expired documents, every 60 s by default), replication fetcher/applier threads (`replWriterThreadCount`, default 16), the balancer (on the config server primary), FTDC (Full-Time Diagnostic Data Capture, writes `diagnostic.data`), and index builders.
- Memory allocator: TCMalloc. **8.0 upgraded TCMalloc to per-CPU caches**, which changes OS tuning: from 8.0 you should *enable* Transparent Huge Pages (THP), whereas 7.0 and earlier say *disable* THP (section B.6).

### A.3 Storage engine: WiredTiger

WiredTiger is the default and, in Community, the only storage engine (`storage.engine: wiredTiger`). The in-memory engine (`inMemory`) is **Enterprise only**. MMAPv1 was removed in 4.2.

| Aspect | How WiredTiger works |
|---|---|
| On-disk format | One file per collection and one per index (`collection-*.wt`, `index-*.wt`) under `dbPath`, plus `WiredTiger.wt` metadata, `journal/`, `diagnostic.data/`. Data is stored as B-trees. Options: `directoryPerDB`, `directoryForIndexes`. |
| Concurrency | Document-level concurrency using MVCC (multi-version concurrency control): readers see a snapshot and do not block writers. Write conflicts on the same document are retried internally. |
| Compression | Collections: block compression (default `snappy`; also `zstd`, `zlib`, `none`). Indexes: prefix compression (default on). Journal: `snappy` by default. |
| Durability | Write-ahead **journal** plus periodic **checkpoints**. Journaling is always on since 6.1 (`storage.journal.enabled` and `--nojournal` were removed). The journal is synced at least every `commitIntervalMs` (default 100 ms) and immediately for writes with `j: true` (implied by `w: "majority"` by default). Checkpoints flush a consistent snapshot every 60 s (`syncdelay`). |
| Cache | The WiredTiger internal cache holds **uncompressed** pages. The OS file-system cache holds **compressed** file blocks. MongoDB uses both (section E). |
| Concurrency control | Storage-engine "tickets" limit concurrent transactions into WiredTiger. From 7.0 the limit is adjusted dynamically (max 128 each for reads and writes); a ticket count of 0 is no longer by itself a sign of overload. |

### A.4 Write path

1. Driver picks the primary (server selection) and checks a connection out of its pool.
2. `mongod` parses the command, checks auth, and (8.0+) passes the ingress admission queue if one is configured.
3. The write is applied in a WiredTiger transaction: document plus every affected index entry. The oplog entry is written in the same storage transaction.
4. The journal record is written to the journal buffer; it is fsynced on the next journal commit (≤ `commitIntervalMs`) or immediately if the write asks for `j: true`.
5. Secondaries pull oplog entries (they *fetch*, the primary does not push) and apply them in parallel batches.
6. Acknowledgement follows the **write concern**: `w: 1` returns after the primary applied it; `w: "majority"` (the implicit default since 5.0 for most topologies) returns after a majority of voting members have it. From **8.0**, `"majority"` returns once a majority have *written the oplog entry*, not applied it, which is faster; a secondary read right after may not yet show the write unless you use a causally consistent session.
7. Dirty pages are written to data files at the next checkpoint.

### A.5 Read path and query lifecycle

1. **Parse and canonicalize** the query into a *query shape* (the query with literal values removed).
2. **Plan cache lookup.** If a cached plan exists for the plan-cache shape, it is used (with a check that it still performs).
3. **Plan selection.** Otherwise the planner enumerates candidate index plans and runs them in a short *trial period* (multi-planning); the plan that produces results fastest wins and is cached. 8.3 adds a cost-based ranker that takes over multi-planning in some cases. 8.0 added **express** plans (`EXPRESS_IXSCAN`, `EXPRESS_UPDATE`, ...) that skip planning for simple `_id` equality and similar queries.
4. **Execute** in one of two engines: the classic engine or the slot-based execution engine (SBE). The server picks automatically.
5. Pages come from the WiredTiger cache, else from the OS file cache (decompress), else from disk.
6. Results are returned in batches through a cursor (`getMore` for later batches). Idle cursors are killed after `cursorTimeoutMillis` (default 600000 ms = 10 min).

Operators can steer plans with **query settings** (`setQuerySettings`, 8.0+), which replace the deprecated *index filters* (deprecated in 8.0). 9.0 adds per-shape `maxTimeMS` and `queryKnobs` in query settings.

### A.6 Memory areas

| Area | Sized by | Notes |
|---|---|---|
| WiredTiger cache | `cacheSizeGB` / `cacheSizePct`; default larger of 50% of (RAM − 1 GB) or 256 MB | Uncompressed working set. |
| OS file-system cache | Whatever RAM is free | Compressed data files. Do not starve it. |
| Connections | ~per-connection thread stack and buffers | Scale with connection count. |
| Query execution | Per-stage 100 MB limit for blocking stages (sort, group) before spilling to disk (`allowDiskUseByDefault: true`) | 9.0 adds a **per-operation** limit: default the larger of 1 GB or 20% of server memory (`internalQueryMaxMemoryUsageBytesPerOperation`). |
| Plan cache (SBE) | `planCacheSize`, default 5% of RAM | Classic-engine plan cache is separate and small. |
| Index builds | `maxIndexBuildMemoryUsageMegabytes`, default 200 MB | Outside the WiredTiger cache. |

### A.7 Index structures

All regular indexes are B-tree indexes stored in WiredTiger. Index *types* (single field, compound, multikey, text, 2dsphere, 2d, hashed, wildcard, compound wildcard, partial, sparse, unique, TTL, hidden, clustered) are covered in section F.3. MongoDB Search and Vector Search indexes are **not** B-trees in `mongod`; they are Lucene-based indexes maintained by `mongot`, fed from change streams.

### A.8 Replication model

- **Replica set**: up to 50 members, at most 7 voting. Elections use a Raft-like protocol (protocol version 1). MongoDB documents that the median time before a cluster elects a new primary should not typically exceed 12 seconds with default replica configuration settings (`settings.electionTimeoutMillis` default 10000 ms; tunable).
- Member types: primary, secondary, arbiter (votes, no data), hidden, delayed, priority 0. Atlas adds read-only and analytics nodes.
- Asynchronous log shipping via the oplog; durability is controlled per operation with write concern.
- Flow control (`enableFlowControl`, default true) slows the primary when majority-committed lag exceeds `flowControlTargetLagSeconds` (default 10 s).

### A.9 Sharding (distribution) model

- Data is partitioned by a **shard key** into **chunks** (contiguous key ranges). Strategies: ranged, hashed, and zoned (pin ranges to shards).
- `mongos` routes using a cached routing table from the config servers. Queries that include the shard key are *targeted*; others are *scatter-gather* (broadcast to all shards).
- The **balancer** moves chunks so data size is even. From 7.0 the **AutoMerger** merges adjacent chunks automatically.
- Since 5.0 you can `reshardCollection`; 4.4+ can `refineCollectionShardKey`; 8.0 adds `moveCollection`, `unshardCollection` and config shards.

### A.10 Transactions, consistency and isolation

- Single-document operations are always atomic.
- Multi-document ACID transactions work on replica sets and sharded clusters. Isolation is **snapshot** isolation (`readConcern: "snapshot"` inside the transaction).
- Default transaction lifetime: `transactionLifetimeLimitSeconds` = 60 s. Lock wait inside a transaction: `maxTransactionLockRequestTimeoutMillis` = 5 ms (then the transaction aborts with a transient error the driver can retry).
- 9.0 caps concurrently open multi-document transactions at `maxConcurrentMultiDocumentTransactions` (default 10000; also in 8.3.7).
- Read concern levels: `local` (default), `available`, `majority`, `linearizable`, `snapshot`. `enableMajorityReadConcern` is always true from 5.0.
- Causal consistency is available through client sessions.

### A.11 Deployment models

| Model | Notes | Label |
|---|---|---|
| Self-managed on VMs / bare metal | Full control; you own backup, HA, upgrades, OS tuning. | Native |
| Containers (Docker) | Official `mongo` image (Docker Official Image) and MongoDB's `mongodb/mongodb-community-server` / enterprise images. Set the cache size explicitly. | Native |
| Kubernetes | **MongoDB Controllers for Kubernetes (MCK)**, which merged the old Community Operator and Enterprise Operator (Apache 2.0). Percona Operator for MongoDB is a popular OSS alternative. | External tool (OSS) |
| Enterprise Advanced + Ops Manager | Self-hosted automation, monitoring and backup. | Native (paid edition / license) |
| MongoDB Atlas | Fully managed on AWS, Azure, Google Cloud. **Atlas Core** = classic coupled compute+storage (Free, Flex, Dedicated M10+). **Atlas Infinite** = separated compute and storage, public preview in 2026, runs 9.x on Auto Upgrades. | Managed-service only |

> Compatibility note: Amazon DocumentDB and Azure Cosmos DB for MongoDB implement the MongoDB wire protocol but are different engines. Their configuration, limits and cost levers differ; nothing in this guide should be assumed to apply to them. See the [Cosmos DB command file](../cosmosdb/01-commands.md) (full guide planned).

### A.12 Architecture diagram

```mermaid
flowchart LR
    subgraph App["Application tier"]
        D1["Driver (MongoClient + pool)"]
        D2["Driver (MongoClient + pool)"]
    end
    subgraph Routers["Query routers"]
        M1["mongos"]
        M2["mongos"]
    end
    CFG[("Config server replica set (configsvr)")]
    subgraph S1["Shard 1 (replica set)"]
        P1["Primary mongod"]
        S1a["Secondary"]
        S1b["Secondary"]
    end
    subgraph S2["Shard 2 (replica set)"]
        P2["Primary mongod"]
        S2a["Secondary"]
        S2b["Secondary"]
    end
    subgraph Inside["Inside one mongod"]
        NET["Network layer: thread per connection, ingress queue (8.0+)"]
        QP["Query layer: parse, plan cache, planner, classic/SBE"]
        WT["WiredTiger: cache, MVCC, tickets"]
        J["Journal (WAL)"]
        DF["Data files: collection and index B-trees"]
        OPL["Oplog: local.oplog.rs"]
        NET --> QP --> WT
        WT --> J
        WT --> DF
        WT --> OPL
    end
    D1 --> M1
    D2 --> M2
    M1 --> P1
    M1 --> P2
    M2 --> P1
    M2 --> P2
    M1 -.-> CFG
    M2 -.-> CFG
    P1 -- "oplog fetch" --> S1a
    P1 -- "oplog fetch" --> S1b
    P2 -- "oplog fetch" --> S2a
    P2 -- "oplog fetch" --> S2b
    P1 -.-> Inside
```

(The oplog arrows show data flow; in reality secondaries pull from their sync source.)

**Official docs:** [WiredTiger](https://www.mongodb.com/docs/manual/core/wiredtiger/) · [Journaling](https://www.mongodb.com/docs/manual/core/journaling/) · [Replication](https://www.mongodb.com/docs/manual/replication/) · [Sharding](https://www.mongodb.com/docs/manual/sharding/) · [Query plans](https://www.mongodb.com/docs/manual/core/query-plans/) · [Transactions](https://www.mongodb.com/docs/manual/core/transactions/) · [8.0 release notes](https://www.mongodb.com/docs/manual/release-notes/8.0/) · [9.0 release notes](https://www.mongodb.com/docs/manual/release-notes/9.0/) · [Atlas Core](https://www.mongodb.com/docs/atlas/atlas-core-edition/) · [Atlas Infinite](https://www.mongodb.com/docs/atlas/infinite/atlas-infinite-landing/)

---

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Command / where | Notes |
|---|---|---|
| RHEL / Rocky / Amazon Linux (yum/dnf) | Add `repo.mongodb.org` repo file, then `sudo dnf install -y mongodb-org` | Package `mongodb-enterprise` for Enterprise. |
| Ubuntu / Debian (apt) | Import MongoDB GPG key, add the `repo.mongodb.org/apt` source, then `sudo apt-get install -y mongodb-org` | The distro's own `mongodb` package is old or absent; use MongoDB's repo. |
| macOS (Homebrew) | `brew tap mongodb/brew && brew install mongodb-community@8.0` | Dev only. |
| Tarball | Download from mongodb.com download center, extract, run `bin/mongod --config <file>` | Air-gapped installs. |
| Docker | `docker run -d --name mongo -p 27017:27017 mongo:8.0` | See Compose example below. |
| Kubernetes | MCK operator (Helm chart `mongodb-kubernetes`); or Percona Operator for MongoDB | Section B.5. |
| Atlas | UI, Atlas CLI (`atlas clusters create`), Admin API, Terraform provider `mongodb/mongodbatlas` | No server install. |
| Atlas local dev | `atlas deployments setup --type local` (runs a local Atlas-like deployment in a container, including Search) | Dev only. |

Install `mongosh` and the Database Tools separately (`mongodb-mongosh`, `mongodb-database-tools` packages).

### B.2 Version management

- Version numbers are `X.Y.Z`. **Majors** (7.0, 8.0, 9.0) are for everyone. **Minors** (8.1, 8.2, 8.3) went to Atlas and, for 8.2+, Enterprise Advanced. From 9.0 there is an annual **Feature Update** release (`x.5`) for self-managed and Atlas Manual Upgrades; other 9.x minors are Atlas Auto Upgrades only.
- Before 9.0 you cannot skip minor releases when upgrading through minors; majors upgrade one step at a time (7.0 → 8.0 → 9.0).
- Binary upgrade and **FCV** (feature compatibility version) are separate steps. Raising FCV is the point of no return for easy downgrade.
- Each major is supported for five years; Enterprise customers can buy two more years of Extended Lifecycle Support. Check the lifecycle page before planning.

```javascript
// What am I running?
db.version()
db.adminCommand({ getParameter: 1, featureCompatibilityVersion: 1 })
db.adminCommand({ buildInfo: 1 }).modules   // [ "enterprise" ] on Enterprise builds
```

### B.3 Config file and data locations

| Platform | Config file | Default `dbPath` (package) | Log |
|---|---|---|---|
| RHEL / Amazon Linux (yum) | `/etc/mongod.conf` | `/var/lib/mongo` | `/var/log/mongodb/mongod.log` |
| Ubuntu / Debian (apt) | `/etc/mongod.conf` | `/var/lib/mongodb` | `/var/log/mongodb/mongod.log` |
| macOS (brew, Intel) | `/usr/local/etc/mongod.conf` | `/usr/local/var/mongodb` | `/usr/local/var/log/mongodb/` |
| macOS (brew, Apple silicon) | `/opt/homebrew/etc/mongod.conf` | `/opt/homebrew/var/mongodb` | `/opt/homebrew/var/log/mongodb/` |
| Windows (MSI) | `<install dir>\bin\mongod.cfg` | `<install dir>\data` | `<install dir>\log` |
| Binary with no config | n/a | `/data/db` (Linux/macOS), `\data\db` (Windows) | stdout |

The config file is YAML. Command-line flags override it. The Linux package init scripts assume the default `dbPath`; if you change it, update the service unit and SELinux context.

Useful environment variables:

| Variable | Purpose |
|---|---|
| `GLIBC_TUNABLES=glibc.pthread.rseq=0` | Required on many glibc ≥ 2.35 systems so 8.0+ TCMalloc can use per-CPU caches. |
| `MONGODB_CONFIG_OVERRIDE_NOFORK=true` | Overrides `processManagement.fork` (used by service managers). |
| `MONGO_INITDB_ROOT_USERNAME` / `MONGO_INITDB_ROOT_PASSWORD` | Docker official image only: create the first admin user on an empty volume. |

### B.4 Docker Compose (3-member replica set, dev/staging)

```yaml
# docker-compose.yml — dev/staging only. Use a secrets manager for real credentials.
services:
  mongo1:
    image: mongo:8.0
    command: ["mongod", "--replSet", "rs0", "--bind_ip_all", "--keyFile", "/etc/mongo/keyfile",
              "--wiredTigerCacheSizeGB", "1"]
    environment:
      MONGO_INITDB_ROOT_USERNAME: admin
      MONGO_INITDB_ROOT_PASSWORD: <strong-password>
    volumes: ["m1:/data/db", "./keyfile:/etc/mongo/keyfile:ro"]
    ports: ["27017:27017"]
    deploy: { resources: { limits: { memory: 3g } } }
  mongo2:
    image: mongo:8.0
    command: ["mongod", "--replSet", "rs0", "--bind_ip_all", "--keyFile", "/etc/mongo/keyfile",
              "--wiredTigerCacheSizeGB", "1"]
    volumes: ["m2:/data/db", "./keyfile:/etc/mongo/keyfile:ro"]
    deploy: { resources: { limits: { memory: 3g } } }
  mongo3:
    image: mongo:8.0
    command: ["mongod", "--replSet", "rs0", "--bind_ip_all", "--keyFile", "/etc/mongo/keyfile",
              "--wiredTigerCacheSizeGB", "1"]
    volumes: ["m3:/data/db", "./keyfile:/etc/mongo/keyfile:ro"]
    deploy: { resources: { limits: { memory: 3g } } }
volumes: { m1: {}, m2: {}, m3: {} }
```

```bash
# keyfile: 6–1024 base64 chars, readable only by the mongod user (uid 999 in the official image)
openssl rand -base64 756 > keyfile && chmod 400 keyfile && sudo chown 999:999 keyfile
docker compose up -d
docker compose exec mongo1 mongosh -u admin -p '<strong-password>' --eval '
rs.initiate({_id:"rs0", members:[{_id:0,host:"mongo1:27017"},{_id:1,host:"mongo2:27017"},{_id:2,host:"mongo3:27017"}]})'
```

Why `--wiredTigerCacheSizeGB 1` with a 3 GB memory limit: WiredTiger may size its cache from the host's RAM, not the container limit, in some environments. Always set it explicitly in containers, at about 50% of (container limit − 1 GB) as a starting point.

### B.5 Kubernetes notes

- **MongoDB Controllers for Kubernetes (MCK)** is MongoDB's operator (merged Community + Enterprise operators, Apache 2.0). Community deployments use the `MongoDBCommunity` resource; Enterprise deployments use `MongoDB` / `MongoDBMultiCluster` resources and need Ops Manager or Cloud Manager. MCK also deploys self-managed Search (`mongot`).
- **Percona Operator for MongoDB** (Apache 2.0) runs Percona Server for MongoDB with Percona Backup for MongoDB built in.
- Use a StorageClass backed by SSD with `volumeBindingMode: WaitForFirstConsumer`, XFS where you can choose, pod anti-affinity across zones, and set memory requests = limits so WiredTiger sizing is predictable.
- Set `cacheSizeGB` (or `cacheSizePct`) explicitly.

### B.6 OS preparation (self-managed, Linux)

| Setting | Recommendation | Why |
|---|---|---|
| File system | XFS strongly recommended for data volumes (EXT4 acceptable) | WiredTiger performance issues on EXT4. |
| Mount options | `noatime` | Avoid access-time writes. |
| Transparent Huge Pages | **8.0+: enable** (`always`, `defrag=defer+madvise`, `khugepaged/max_ptes_none=0`); **7.0 and earlier: disable** | 8.0 TCMalloc with per-CPU caches benefits from THP. |
| `vm.swappiness` | `1` (or `0`) | Avoid swapping the cache. |
| NUMA | Disable zone reclaim (`vm.zone_reclaim_mode=0`), start `mongod` with `numactl --interleave=all`, disable `numad` | Avoid NUMA stalls. |
| Readahead | 8–32 sectors on data volumes | Random I/O pattern. |
| `ulimit -n` | ≥ 64000 (startup warning below this) | Files + connections. |
| `tcp_keepalive_time` | 120 s | Cloud load balancers silently drop idle connections; values > 300 s are overridden by `mongod`. |
| Clock sync | chrony / NTP / systemd-timesyncd | Required for sharded clusters and oplog retention by hours. |

```bash
# Check THP and rseq status after start (8.0+)
cat /sys/kernel/mm/transparent_hugepage/enabled
mongosh --quiet --eval 'db.serverStatus().tcmalloc.usingPerCPUCaches'   // want: true
```

### B.7 Dev / staging / prod differences

| Concern | Dev | Staging | Prod |
|---|---|---|---|
| Topology | Standalone or single-node replica set (needed for transactions and change streams) | 3-member replica set, same version as prod | 3+ member replica set across 3 failure domains; shard only when needed |
| Auth / TLS | Auth on even locally if data is real | Same as prod | `authorization: enabled`, `requireTLS`, keyFile or x.509 between members |
| Cache | Small fixed `cacheSizeGB` | Proportional to prod | Default or explicit, per section C |
| Profiler | `slowOp` at low threshold to catch bad queries early | `slowOp` | `off` or `slowOp` with `slowOpSampleRate`; rely on slow-query log |
| `notablescan` | Optional `true` to catch unindexed queries | Optional | **Never** (breaks unindexed admin queries); use `maxEstimatedScanBytes` (9.0+) |
| Atlas | Free/Flex or local Atlas | Smaller dedicated tier, pause when idle | Dedicated tier with auto-scaling bounds |

### B.8 Config validation commands

```bash
# Print the effective configuration and exit (validates YAML and option names)
mongod --config /etc/mongod.conf --outputConfig

# Show options that a running instance was started with
mongosh --quiet --eval 'printjson(db.adminCommand({ getCmdLineOpts: 1 }).parsed)'

# Show all server parameters, filtered to those changeable at runtime (8.0+ supports setAt)
mongosh --quiet --eval 'printjson(db.adminCommand({ getParameter: { allParameters: true, setAt: "runtime" } }))' | head -50
mongosh --quiet --eval 'db.adminCommand({ getParameter: 1, wiredTigerConcurrentReadTransactions: 1 })'

# Startup warnings (THP, ulimit, access control, NUMA)
mongosh --quiet --eval 'db.adminCommand({ getLog: "startupWarnings" })'

# Host memory as seen by WiredTiger (containers!)
mongosh --quiet --eval 'db.hostInfo().system'
```

Note: in 9.0.0 (and 8.3.9, 8.2.13, 8.0.30, 7.0.41) `security.authorization` became case-sensitive: `Enabled` now fails startup. Older builds silently ignored the wrong case and **left authorization off**. Validate this value after every config change.

**Official docs:** [Install MongoDB](https://www.mongodb.com/docs/manual/installation/) · [Configuration file options](https://www.mongodb.com/docs/manual/reference/configuration-options/) · [Production notes](https://www.mongodb.com/docs/manual/administration/production-notes/) · [TCMalloc performance](https://www.mongodb.com/docs/manual/administration/tcmalloc-performance/) · [MongoDB versions and upgrade paths](https://www.mongodb.com/docs/mongodb-versions/) · [MongoDB Controllers for Kubernetes](https://www.mongodb.com/docs/kubernetes/) · [Docker official image](https://hub.docker.com/_/mongo)

---

## C. Configuration Reference

MongoDB has three configuration layers. Know which one a setting lives in, because that decides its change scope.

| Layer | How you set it | Change scope |
|---|---|---|
| Config file (`mongod.conf`, YAML) and command-line flags | Edit file, restart | `restart` (a rolling restart on a replica set means no downtime) |
| Server parameters (`setParameter`) | `setParameter:` block in the config file, `--setParameter` flag, or `db.adminCommand({setParameter: 1, ...})` at runtime | `dynamic` if the parameter is runtime-settable, otherwise `restart`. Runtime changes are lost on restart unless also put in the file. Set per node (each shard member and each `mongos`). |
| Cluster parameters (`setClusterParameter`, 6.0+) | `db.adminCommand({setClusterParameter: {...}})` | `dynamic`, cluster-wide, persisted |
| Atlas | Cluster tier, Additional Settings / Advanced Configuration, Admin API `processArgs`, Terraform | `managed-service only`; many file options are `not configurable (managed)`. On M10+ Atlas exposes a subset: oplog size (only when storage auto-scaling is off; minimum 990 MB), minimum oplog window (default 24 h), server-side JavaScript, logging of redacted query data (7.1+), minimum TLS version, custom cipher suites, require indexes, default write concern (default majority) and transaction lifetime (minimum 1 s). |

Version notes: defaults below are from the 9.0 manual and are the same for 7.0 and 8.0 unless the cell says otherwise.

### C.1 Memory

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `storage.wiredTiger.engineConfig.cacheSizeGB` | Max size of the WiredTiger internal cache | GB (float; 0.25–10000) | Larger of 50% of (RAM − 1 GB) or 0.256 GB (all versions covered) | Leave default on a dedicated host. In containers or multi-instance hosts set to ~50% of (memory limit − 1 GB). | restart; Atlas: not configurable (managed, follows tier) | Hit ratio, eviction pressure, OOM risk | Containers; several `mongod` per host; other big consumers on the box | Bigger cache starves the OS file cache (which holds compressed data) and connection/query memory. MongoDB says avoid raising above default. |
| `storage.wiredTiger.engineConfig.cacheSizePct` | Same, as a % of RAM | % (≤ 80) | Not set (uses formula above). Documented in the current manual but absent from the 8.0 manual ⚠️ VERIFY the exact release that added it | Use instead of `cacheSizeGB` when the VM may be resized, so the cache follows RAM | restart | As above | Vertical-scaling-friendly templates | Mutually exclusive with `cacheSizeGB`. |
| `storage.inMemory.engineConfig.inMemorySizeGB` | Total data size for the in-memory engine | GB | 50% of RAM − 1 GB | Size to full data + indexes + oplog with headroom | restart | Writes fail when full | Only with `storage.engine: inMemory` (Enterprise) | No persistence; data lost on restart. |
| `maxIndexBuildMemoryUsageMegabytes` | Memory for concurrent index builds on one collection | MB | 200 (min 50) | Raise to 500–1000 when building many indexes on very large collections, if RAM allows | dynamic | Build speed, spills to temp files | Slow builds on big collections | Memory is outside the WiredTiger cache; can cause OOM. |
| `planCacheSize` | SBE plan cache size | % of RAM or `MB`/`GB` string | `"5%"` (6.3+) | Default; raise only if `planCache` evictions are high and many distinct shapes | dynamic | Plan reuse | Huge numbers of query shapes | Memory taken from everything else. |
| `internalQueryMaxMemoryUsageBytesPerOperation` | Per-operation memory cap across all tracked stages | bytes | max(1 GB, 20% of process memory) (9.0+) | Default; lower on small nodes running ad-hoc analytics | dynamic; also per shape via query settings | Protects node from one huge query | Analytics on OLTP primaries | Legit large aggregations may fail with `ExceededMemoryLimit`. |
| `allowDiskUseByDefault` | Let blocking stages spill above 100 MB | boolean | `true` (6.0+) | Keep `true`; size disk for temp files | dynamic | Disk usage under `dbPath/_tmp` | Set `false` on tiny-disk nodes to force failures instead of spills | Spilling is slow and uses disk. |
| `tcmallocReleaseRate` | Rate TCMalloc returns free memory to the OS | bytes/s | 0 (8.0+; 1.0 in 7.0). Platforms using tcmalloc-gperf, such as Windows, PPC and s390x, keep the earlier behaviour | Default unless RSS stays high after load drops | dynamic | RSS vs CPU | Shared hosts where returning RAM matters | Releasing faster costs CPU. |
| `tcmallocEnableBackgroundThread` | Background thread that releases memory | boolean | `true` (8.0+) | Default (releases memory even when `tcmallocReleaseRate` is 0) | restart (startup only) | RSS | Rarely | — |

```yaml
# mongod.conf — memory (container with 16 GiB limit)
storage:
  wiredTiger:
    engineConfig:
      cacheSizeGB: 7.5        # ~50% of (16 - 1) GiB
setParameter:
  maxIndexBuildMemoryUsageMegabytes: 500
```

### C.2 CPU / parallelism and threads / workers

MongoDB has few CPU knobs; it uses one thread per connection plus background workers. Most CPU tuning is query and index work (section F).

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `storageEngineConcurrentReadTransactions` / `...WriteTransactions` (aliases `wiredTigerConcurrentRead/WriteTransactions`) | Read/write tickets into WiredTiger | count | Dynamic algorithm since 7.0 (max 128 each) | **Leave dynamic.** MongoDB says contact Support before fixing a value. | dynamic | Throughput under overload | Only on Support's advice | A fixed value disables the adaptive algorithm. |
| `replWriterThreadCount` | Threads applying oplog on secondaries | count (1–256, capped at 4× cores) | 16 | Default; raise to cores×2 on big secondaries with lag on write-heavy loads | dynamic | Replication lag | Secondaries lag while CPU idle | More contention on hot documents. |
| `maxNumActiveUserIndexBuilds` | Concurrent index build commands | count | 3 | Default | dynamic | Cache pressure during builds | Many tenants building indexes | Each build consumes cache and I/O. |
| `taskExecutorPoolSize` (mongos) | Number of mongos→shard connection pools | count | 1 (≤ 0 means "number of cores", clamped 4–64) | Default 1 | dynamic | Outbound connection count | Very high-QPS mongos with pool contention | More pools = more shard connections. |
| `ingressAdmissionControllerTicketPoolSize` | Max operations admitted through the ingress queue | count | 1000000 (= unbounded) (8.0+) | Default; MongoDB warns not to change unless directed | dynamic | Queueing at the front door | Overload protection under guidance | A low value queues healthy traffic. |

### C.3 Connections and network

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `net.maxIncomingConnections` | Max simultaneous client connections | count | Linux: (RLIMIT_NOFILE / 2) × 0.8 (8.1+, 8.0.16+, 7.0.31+); Windows: 1,000,000. For older patch levels, check the manual for your exact version | Set a **hard ceiling** = sum over app instances of `maxPoolSize` × 1.2 + admin/monitoring headroom | restart; Atlas: fixed per tier (the Atlas limits page gives M10 = 1500 connections per node as an example; check the tier table for your provider). Atlas also rate-limits new connections (always on for M10/M20; on M30+ from 9.0) | RAM, threads | Always set explicitly in prod so a leak hits a limit instead of OOM | Too low → app errors at peak. |
| `net.bindIp` / `net.bindIpAll` | Interfaces to listen on | list / bool | `localhost` / `false` | Explicit private IPs only | restart | Exposure | Always in prod | `bindIpAll` + auth off = open database. |
| `net.port` | Listen port | port | 27017 (27018 shardsvr, 27019 configsvr) | Default | restart | — | Port conflicts | — |
| `net.compression.compressors` | Wire compression offered | list | `snappy,zstd,zlib` | Default; client chooses via URI `compressors=` | restart | Egress bytes vs CPU | Cross-region / cross-AZ traffic | CPU on both ends. `disabled` turns off. |
| `net.ipv6` | Enable IPv6 | bool | `false` | As network needs | restart | — | IPv6 networks | Also set `bindIp`. |
| `ingressConnectionEstablishmentRateLimiterEnabled` | Rate-limit new connections | bool | `false` (8.2; also 8.1.1, 8.0.12, and per serverStatus docs 7.0.23) | Enable on clusters that suffer connection storms after app deploys/failover | dynamic | Protects CPU during storms | Reconnect storms | Clients may see slower connects. |
| `ingressConnectionEstablishmentRatePerSec` | New connections allowed per second | connections/s | disabled (min 1) | ~2–5× normal connect rate at peak, then tune | dynamic | As above | With the limiter on | Too low slows recovery after failover. |
| `ingressConnectionEstablishmentMaxQueueDepth` | Queue depth for pending connects | count | 0 (rejects any connect that would queue) | Some headroom, e.g. equal to RatePerSec | dynamic | Rejected connects | With the limiter on | — |
| `slowConnectionThresholdMillis` | Log slow connection establishment | ms | 100 (6.3+) | Default | dynamic | Diagnostics | Debugging TLS/DNS slowness | — |

```yaml
# mongod.conf — connections and network
net:
  port: 27017
  bindIp: 127.0.0.1,10.0.1.15     # private address only
  maxIncomingConnections: 3000     # = app pools x 1.2 + headroom
  compression:
    compressors: zstd,snappy
setParameter:
  ingressConnectionEstablishmentRateLimiterEnabled: true    # 8.0.12+ / 8.2+
  ingressConnectionEstablishmentRatePerSec: 200
  ingressConnectionEstablishmentMaxQueueDepth: 200
```

### C.4 Disk / storage

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `storage.dbPath` | Data directory | path | `/data/db` (package configs: `/var/lib/mongo` or `/var/lib/mongodb`) | Dedicated XFS volume | restart | — | Always in prod | Package init scripts expect default. |
| `storage.directoryPerDB` | One subdirectory per database | bool | `false` | `true` if you want per-DB volumes | restart; existing deployments need dump/restore or initial sync | Layout | New deployments only | Cannot flip in place. |
| `storage.wiredTiger.engineConfig.directoryForIndexes` | Separate `collection/` and `index/` dirs | bool | `false` | `true` to put indexes on a separate volume (symlink) | restart; needs resync to change | I/O split | Very write-heavy with separate fast volume | More moving parts. |
| `storage.wiredTiger.collectionConfig.blockCompressor` | Default compressor for **new** collections | enum `none`/`snappy`/`zlib`/`zstd` | `snappy` | `snappy` for hot OLTP; `zstd` for large, colder or archive data | restart (affects new collections only); per collection via `createCollection` | Disk size, CPU | Storage cost dominates | `zstd` uses more CPU; `zlib` is slower than `zstd`. Existing collections keep their compressor. |
| `storage.wiredTiger.engineConfig.zstdCompressionLevel` | zstd level | integer | 6 (5.0+); range −7..22 in 8.2+, 1..22 in 8.0 | Default; 1–3 for CPU-bound write-heavy | restart | Ratio vs CPU | Tuning zstd | Check range before downgrade. |
| `storage.wiredTiger.indexConfig.prefixCompression` | Prefix compression for new indexes | bool | `true` | Keep `true` | restart (new indexes only) | Index size | Almost never | Off = bigger indexes. |
| `storage.wiredTiger.engineConfig.journalCompressor` | Journal compression | enum | `snappy` | Default | restart | Journal I/O | Rarely | — |
| `storage.oplogMinRetentionHours` | Keep oplog entries at least N hours | hours (double) | 0 (size-based only) | Set ≥ longest expected secondary outage / maintenance window, e.g. 24–72 h | restart, or dynamic via `replSetResizeOplog` | Disk, resync safety | Long maintenance windows, CDC consumers | Oplog can grow without bound and fill the disk. |
| `replication.oplogSizeMB` | Max oplog size (uncompressed) | MB | 5% of free disk (min 990 MB, max default 50 GB) | Size for ≥ 24–72 h of writes at peak (`rs.printReplicationInfo()`) | Only at first creation; afterwards dynamic via `replSetResizeOplog` | Replication window | Write-heavy or CDC | Disk. |
| `indexBuildMinAvailableDiskSpaceMB` | Refuse/cancel index builds below this free disk | MB (0–8 TB; 0 disables) | 500 (7.1+) | Default; raise to ~2× the largest expected index size on big collections | dynamic | Disk-full protection | Tight disks | Too high blocks builds needlessly. |

```yaml
# mongod.conf — storage
storage:
  dbPath: /var/lib/mongo
  directoryPerDB: true
  oplogMinRetentionHours: 48
  wiredTiger:
    engineConfig:
      journalCompressor: snappy
    collectionConfig:
      blockCompressor: snappy     # hot data; use zstd per collection for cold data
    indexConfig:
      prefixCompression: true
replication:
  replSetName: rs0
  oplogSizeMB: 51200              # only used when the oplog is first created
```

```javascript
// Per-collection compressor override
db.createCollection("events_archive", {
  storageEngine: { wiredTiger: { configString: "block_compressor=zstd" } }
})
// Resize oplog online (MB) and set min retention (hours)
db.adminCommand({ replSetResizeOplog: 1, size: 102400, minRetentionHours: 48 })
```

### C.5 Durability and journaling

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `storage.journal.commitIntervalMs` | Max time between journal syncs | ms (1–500) | 100 | Default | restart (also `journalCommitInterval` parameter, dynamic) | Window of un-synced `w:1, j:false` writes | Rarely | Lower = more fsyncs; higher = bigger loss window. |
| `storage.syncPeriodSecs` / `syncdelay` | Checkpoint interval | seconds | 60 | **Do not change** in production (official guidance) | restart / dynamic | Checkpoint size and recovery time | Never in prod | `0` makes the journal grow until the disk is full. |
| `storage.journal.enabled` | — | — | **Removed in 6.1** (journaling always on) | — | — | — | — | — |

> ⚠️ Danger: `syncPeriodSecs: 0` (or `syncdelay: 0`) stops checkpoints; the journal then grows until the disk fills. Writes with `w: 0`, or `w: 1` with `j: false`, can be lost on crash or on failover (rolled back). Use `w: "majority"` for data you cannot lose.

### C.6 Cache-related and background jobs

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `ttlMonitorEnabled` | TTL deletion thread | bool | `true` | `true` | dynamic | Expired data cleanup | Pause during a bulk load or incident | Expired docs pile up. |
| `enableAutoCompaction` | Run background compaction at startup | bool | `false` (8.1.0+) | `false`; use `autoCompact` command deliberately | restart | Disk reclaim vs I/O | Collections with heavy delete churn | Compaction I/O and some blocking. |
| `diagnosticDataCollectionEnabled` | FTDC on/off | bool | `true` | Keep `true` (Support needs it) | dynamic | Small CPU/disk | Never off in prod | — |
| `diagnosticDataCollectionDirectorySizeMB` | Max size of `diagnostic.data` | MB | 500 (8.3+ / 9.0); 200 before 8.3 | Default | dynamic | Disk | Tiny disks | Less history for Support. |
| `enableFlowControl` | Throttle primary to keep majority lag bounded | bool | `true` | `true` | dynamic | Write latency vs lag | Disable only with a reason | Off = lag can grow unbounded and `w:majority` stalls. |
| `flowControlTargetLagSeconds` | Target majority-commit lag | seconds | 10 | Default (MongoDB: decreasing is more useful than increasing) | dynamic | As above | Strict staleness needs | Lower = more throttling. |
| `minSnapshotHistoryWindowInSeconds` | History kept for snapshot reads | seconds | 300 (5.0+) | Default | dynamic | Cache pressure | Long `atClusterTime` reads | Larger = more cache pinned. Never `0` on config servers. |

### C.7 Query execution and timeouts

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `defaultMaxTimeMS` (cluster parameter) `{ readOperations: N }` | Default time limit for reads (`find`, `aggregate` without `$out`/`$merge`, `count`, `distinct`, `dbHash`) | ms | 0 = no limit (8.0+) | p99.9 of normal read latency × 10, e.g. 5000–30000 ms for OLTP; long jobs set their own `maxTimeMS` | dynamic, cluster-wide | Kills runaway reads | Every OLTP cluster on 8.0+ | Legit long reads must opt out with `maxTimeMS`. Writes not covered. |
| `maxEstimatedScanBytes` | Reject unbounded collection scans over N uncompressed bytes at plan time | bytes (uncompressed logical) | −1 (disabled) (9.0+) | Size of your largest "small" collection × 2; test with `maxEstimatedScanBytesDryRun: true` first | dynamic | Prevents accidental full scans | 9.0+ OLTP | Analysts' ad-hoc scans get rejected. |
| `notablescan` | Reject any query that needs a collection scan | bool | `false` | Dev/test only | dynamic | — | Catch missing indexes in CI | Breaks unindexed admin/maintenance queries in prod. |
| `cursorTimeoutMillis` | Kill idle cursors | ms | 600000 (10 min) | Default; lower (e.g. 300000) if apps leak cursors | dynamic | Memory held by idle cursors | Cursor leaks | Slow consumers lose cursors. |
| `internalQueryMaxSingleExpressionMemoryUsageBytes` | Memory for one expression evaluation | bytes | 100 MB (9.0) | Default | dynamic | — | Rarely | — |

```javascript
// 8.0+: default read timeout of 15 s for the whole cluster
db.adminCommand({ setClusterParameter: { defaultMaxTimeMS: { readOperations: 15000 } } })
db.adminCommand({ getClusterParameter: "defaultMaxTimeMS" })
```

### C.8 Transactions

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `transactionLifetimeLimitSeconds` | Abort transactions older than this | seconds (min 1) | 60 | Keep ≤ 60; lower (10–30) for OLTP to protect the cache | dynamic (set on every shard member) | Cache pressure from pinned snapshots | Long transactions hurting cache | Long batch transactions abort; split them. |
| `maxTransactionLockRequestTimeoutMillis` | Lock wait before aborting a transaction | ms | 5 | Default; raise to 20–50 if you see many `LockTimeout` aborts on brief DDL | dynamic | Abort rate | Frequent transient aborts | Longer waits hold resources. |
| `maxConcurrentMultiDocumentTransactions` | Cap on open client transactions | count | 10000 (9.0; 8.3.7) | Default | dynamic | Protection | Large fleets with many open transactions | `TooManyOpenTransactions` errors. |
| `transactionTooLargeForCacheThreshold` | Don't retry transactions rolled back for cache pressure if they used more than this share of the dirty cache | fraction of dirty cache (dirty cache ≈ 20% of cache) | 0.75 (6.2+) | Default; `1.0` disables | dynamic | Cache pressure; `TransactionTooLargeForCache` errors | Big transactions failing | Splitting transactions is the real fix. |

### C.9 Replication and sharding

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `replication.replSetName` | Replica set name | string | none | Always set, even single node | restart | Enables oplog, transactions, change streams | Always | — |
| `settings.electionTimeoutMillis` (replica set config) | Time before secondaries call an election | ms | 10000 | Default; lower (5000) only on very stable networks | dynamic via `rs.reconfig()` | Failover time vs false elections | Strict RTO | Flapping elections on noisy networks. |
| `settings.chainingAllowed` (rs config) | Secondaries can sync from secondaries | bool | `true` | `true`; `false` if you need lowest lag from primary | dynamic via `rs.reconfig()` | Primary network load | Lag-sensitive reads | More load on primary. |
| `writeConcernMajorityJournalDefault` (rs config) | `w:majority` implies journaled | bool | `true` | Keep `true` | dynamic via `rs.reconfig()` | Durability | Never set `false` in prod | ⚠️ `false` allows acknowledged majority writes to be lost. |
| `initialSyncMethod` | `logical` or `fileCopyBased` | enum | `logical` (5.2+) | `fileCopyBased` for large data sets (Enterprise only) | restart | Initial sync time | Multi-TB members | Enterprise license. |
| `sharding.clusterRole` | `configsvr` or `shardsvr` | enum | none | — | restart | — | Sharded clusters | — |
| `replication.localPingThresholdMs` (mongos) | Latency window for secondary reads | ms | 15 | Default | restart | Read spread | Multi-AZ reads | Bigger window sends reads farther. |
| `ShardingTaskExecutorPool*` (mongos/mongod) | Outbound pools to shards | see section D | see section D | see section D | dynamic | — | — | — |
| `readHedgingMode` | Hedged reads | — | **Removed in 8.1** (no effect) | — | — | — | — | — |

### C.10 Logging and profiling

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `operationProfiling.mode` | Profiler: `off`, `slowOp`, `all` | enum | `off` | `off` in prod (use slow-query log); `slowOp` per DB when investigating | restart; per DB dynamic with `db.setProfilingLevel()` | Writes to `system.profile` | Investigations | `all` is expensive; profiler data may expose query values. Not on `mongos`. |
| `operationProfiling.slowOpThresholdMs` (`slowms`) | Slow-op threshold for log and profiler | ms | 100 | 100 for OLTP; 500–2000 for analytics nodes | restart; dynamic with `db.setProfilingLevel(level, {slowms})` | Log volume | Noise or blind spots | Lower = more log I/O. Measured on `workingMillis` (excludes lock/flow-control waits). |
| `operationProfiling.slowOpSampleRate` | Fraction of slow ops logged/profiled | 0.0–1.0 | 1.0 | 1.0; 0.1–0.5 on very busy nodes | restart / dynamic | Log volume | Log flood | Miss some slow ops. |
| `operationProfiling.slowOpInProgressThresholdMs` | Log still-running slow queries (new in 8.3) | ms | 5000 | Default | restart; dynamic via `db.setProfilingLevel()` (8.3+) | Visibility of stuck ops | — | — |
| `operationProfiling.filter` | Expression to choose what is logged/profiled | query doc string | none | e.g. `'{ millis: { $gt: 500 } }'` | restart / dynamic | Precision | Targeted capture | Overrides slowms and sample rate. |
| `systemLog.destination` / `path` / `logAppend` / `logRotate` | Where and how to log | — | stdout / — / `false` / `rename` | `file`, `logAppend: true`, `logRotate: reopen` with logrotate | restart | Disk | Always in prod | — |
| `systemLog.verbosity` | Global log level | 0–5 | 0 | 0 | restart; dynamic with `db.setLogLevel()` | Log volume | Debugging | High levels flood disk. |

### C.11 Security (summary; details in section I)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `security.authorization` | RBAC on/off | `enabled`/`disabled` (case-sensitive from 9.0.0, 8.3.9, 8.2.13, 8.0.30, 7.0.41) | `disabled` | `enabled` | restart | Everything | Always in prod | — |
| `security.keyFile` / `security.clusterAuthMode` | Internal member auth | path / enum | none / `keyFile` | x.509 for prod, keyFile for small sets | restart (rolling) | — | Always with replica sets | — |
| `net.tls.mode` | TLS | `disabled`/`allowTLS`/`preferTLS`/`requireTLS` | not set (= disabled) | `requireTLS` | restart (rolling upgrade path through `allowTLS`/`preferTLS`) | CPU for TLS | Always in prod | — |
| `security.javascriptEnabled` | Server-side JS (`$where`, `$function`, `$accumulator`, mapReduce) | bool | `true` | `false` unless needed | restart | Attack surface | Hardening | Breaks apps using those operators. |
| `enableLocalhostAuthBypass` | First-user creation via localhost | bool | `true` | Leave default; it closes itself after the first user | restart | — | — | — |

> ⚠️ Danger: `authorization: disabled` together with `bindIpAll: true` (or a public `bindIp`) exposes every database to anyone who can reach the port. This combination is behind most "ransomed MongoDB" incidents.

### C.12 Resource limits

| Limit | Value | Notes |
|---|---|---|
| Max BSON document size | 16 MB | Use GridFS or references for bigger data. |
| Max nesting depth | 100 levels | — |
| Blocking stage memory (`$sort`, `$group`) | 100 MB per stage before spilling | `allowDiskUse` controls spill. |
| Per-operation memory (9.0) | max(1 GB, 20% of process memory) | `internalQueryMaxMemoryUsageBytesPerOperation`. |
| Indexes per collection | 64 | — |
| Replica set members | 50 (7 voting) | — |
| `maxSessions` | 1,000,000 cached sessions | startup only. |

**Official docs:** [Configuration file options](https://www.mongodb.com/docs/manual/reference/configuration-options/) · [Server parameters](https://www.mongodb.com/docs/manual/reference/parameters/) · [Cluster parameters](https://www.mongodb.com/docs/manual/reference/cluster-parameters/) · [defaultMaxTimeMS](https://www.mongodb.com/docs/manual/reference/cluster-parameters/defaultmaxtimems/) · [Oplog sizing](https://www.mongodb.com/docs/manual/core/replica-set-oplog/) · [MongoDB limits](https://www.mongodb.com/docs/manual/reference/limits/) · [Atlas connection limits](https://www.mongodb.com/docs/atlas/reference/atlas-limits/)

---

## D. Connection Management & Pooling

**The short version.** In MongoDB the *driver* is the connection pooler. There is no PgBouncer-style server-side pooler, and you rarely need one. What you do need is: one `MongoClient` per process, created once and reused; a pool sized to real concurrency; and a hard `net.maxIncomingConnections` ceiling on the server. In sharded clusters, `mongos` is the multiplexer: many client connections in, a smaller set of pooled connections out to each shard.

### D.1 Native connection pooling

| Question | Answer |
|---|---|
| Supported? | **Yes, in every official driver** (Native). The server itself does not pool client connections; `mongos` and `mongod` pool their *outbound* connections to other members. |
| How | Each `MongoClient` keeps one pool per server it talks to (primary and any secondaries it reads from) plus 1–2 monitoring connections per server for topology discovery. Operations check out a connection, run, and return it. |
| Config | URI options `maxPoolSize`, `minPoolSize`, `maxConnecting`, `maxIdleTimeMS`, `waitQueueTimeoutMS`, `timeoutMS` (section D.6). |
| Command | `mongodb://<user>:<password>@h1:27017,h2:27017,h3:27017/?replicaSet=rs0&maxPoolSize=50&minPoolSize=5&maxIdleTimeMS=300000&maxConnecting=2` |

Documented URI defaults (drivers may differ; check your driver):

| Option | Meaning | Unit | Default |
|---|---|---|---|
| `maxPoolSize` | Max connections per server in this client's pool (in use + idle) | count | 100 |
| `minPoolSize` | Connections kept open even when idle | count | 0 |
| `maxConnecting` | Connections a pool may be establishing at once (throttles connection storms) | count | 2 (not supported by the Rust driver) |
| `maxIdleTimeMS` | Close a pooled connection idle longer than this | ms | Not stated in the manual; 0 / unset = no idle limit in most drivers (.NET differs, see D.6) |
| `waitQueueTimeoutMS` | Max wait to check out a connection | ms | Driver-specific |
| `timeoutMS` (client-side operation timeout, "CSOT") | One budget covering server selection, checkout and execution | ms | No default; when set, the driver ignores the older per-step timeouts |
| `connectTimeoutMS` | TCP connect timeout | ms | 10000 |
| `socketTimeoutMS` | Socket send/receive timeout | ms | No timeout |
| `serverSelectionTimeoutMS` | How long to wait for a suitable server | ms | 30000 |
| `heartbeatFrequencyMS` | Topology check interval | ms | 10000 (multi-threaded drivers) |
| `localThresholdMS` | Latency window for choosing among eligible servers | ms | 15 |

### D.2 External poolers

| Question | Answer |
|---|---|
| Supported? | **Not needed and not common.** There is no widely used, maintained OSS connection pooler for the MongoDB wire protocol comparable to PgBouncer. |
| How | Pool in the driver. For many short-lived processes (serverless functions, PHP-FPM workers, CGI), reduce connection churn by reusing the client across invocations and keeping per-process pools small. |
| Config | n/a |
| Command | n/a |

> If you find a third-party "MongoDB connection pooler/proxy", treat it as unsupported for transactions, sessions and retryable writes unless it explicitly documents support. Check its documentation before production use.

### D.3 Database proxies and load balancers

| Question | Answer |
|---|---|
| Supported? | Partly. `mongos` is MongoDB's own routing proxy (Native). Layer-4 load balancers are supported **only in front of `mongos`** with drivers in **load-balanced mode** (`loadBalanced=true`). |
| How | Replica sets: **no load balancer**; drivers must see every member to follow elections (SDAM, server discovery and monitoring). Sharded clusters: either list several `mongos` hosts in the URI (driver spreads load using `localThresholdMS`) or put an L4 LB in front of `mongos` and use `loadBalanced=true`. Atlas uses load-balanced mode for private endpoints to sharded clusters. |
| Config | URI `loadBalanced=true` (single host, no `replicaSet`, no `directConnection`). `mongos` needs to be configured to accept load-balanced connections ⚠️ VERIFY the `mongos` load-balancer setting for your version. |
| Command | `mongodb://<user>:<password>@mongos-lb.internal:27017/?loadBalanced=true&tls=true` |

Cloud equivalents: there is no "RDS Proxy for MongoDB". Atlas private endpoints (AWS PrivateLink, Azure Private Link, GCP Private Service Connect) are network paths, not poolers (Managed-service only).

### D.4 Connection multiplexing

| Question | Answer |
|---|---|
| Supported? | Yes, via `mongos` (Native). |
| How | Each client connection to `mongos` is served by a `mongos` thread; `mongos` sends work to shards over **TaskExecutor connection pools** that are shared by all clients. Thousands of app connections can map to a few hundred shard connections. `mongod` uses the same pools for shard-to-shard traffic (migrations, `$lookup`). A single `mongod` does **not** multiplex clients; one client connection = one server thread. |
| Config | `ShardingTaskExecutorPool*` parameters on `mongos` (below). |
| Command | `db.adminCommand({ connPoolStats: 1 })` on `mongos` |

| Parameter (mongos / mongod) | Purpose | Unit | Default | Starting point | Change scope |
|---|---|---|---|---|---|
| `ShardingTaskExecutorPoolMaxSize` | Max outbound connections per pool to one `mongod` | count | 32767 self-managed; Atlas: 250 for `mongos`, 32767 for `mongod` | Cap when shards see too many connections from routers: e.g. shard `maxIncomingConnections` × 0.7 ÷ (number of `mongos` × `taskExecutorPoolSize`) | dynamic |
| `ShardingTaskExecutorPoolMinSize` | Connections kept per pool per host | count | 1 | Default; raise to warm pools on very spiky routers | dynamic |
| `ShardingTaskExecutorPoolMaxConnecting` | Concurrent connection setups per pool | count | 2 | Default; raise slowly if `mongos` is slow to ramp after restart | dynamic |
| `ShardingTaskExecutorPoolHostTimeoutMS` | Drop all connections to a host idle this long | ms | 300000 (5 min) | Default | dynamic |
| `ShardingTaskExecutorPoolMaxQueueDepth` | Max queued connection requests before rejecting | count | 0 = unlimited (8.2+) | Set to bound memory under overload | dynamic |
| `ShardingTaskExecutorPoolReplicaSetMatching` | Policy for min pool sizes within replica sets | enum | `automatic` (mongos behaves as `matchPrimaryNode`) | Default | dynamic |
| `taskExecutorPoolSize` | Number of pools | count | 1 | Default | dynamic |
| `warmMinConnectionsInShardingTaskExecutorPoolOnStartup` (mongos) | Pre-open `MinSize` connections to each shard host before accepting clients | bool | `true` | Default | restart (startup only) |

### D.5 Idle connection management and timeouts

| Question | Answer |
|---|---|
| Supported? | Client side: yes (`maxIdleTimeMS`, `minPoolSize`). Server side: **no idle-connection timeout** for client connections; `mongod` keeps an idle socket until the client closes it or TCP keepalive detects a dead peer. Idle **cursors** (`cursorTimeoutMillis`, 10 min) and idle **sessions** (logical session timeout, 30 min) are cleaned up server-side. |
| How | Set `maxIdleTimeMS` slightly **below** any firewall/NAT/LB idle timeout between app and database, so the driver closes connections before the network silently drops them. Keep `tcp_keepalive_time` at 120 s on servers and clients. |
| Config | URI `maxIdleTimeMS=<ms>`; OS `net.ipv4.tcp_keepalive_time = 120`. |
| Command | `sudo sysctl -w net.ipv4.tcp_keepalive_time=120` |

Typical cloud idle timeouts to stay under: AWS NAT Gateway 350 s; AWS NLB 350 s (configurable on newer NLBs); Azure Load Balancer 4 min default ⚠️ VERIFY current values in your cloud provider's docs (not checked against AWS/Azure docs). A safe pattern is `maxIdleTimeMS=240000` (4 min) plus keepalive 120 s.

### D.6 Connection reuse in the main drivers

Rule 1: **create one client per process at startup and share it**; it is thread-safe. Rule 2: never create a client per request. Rule 3: in pre-fork servers (Gunicorn, uWSGI, PHP-FPM, Node cluster), create the client **after** fork.

| Driver | Pool settings (defaults) | Example |
|---|---|---|
| Java (sync / reactive) | `maxSize` 100, `minSize` 0, `maxWaitTime` 120000 ms, `maxConnectionIdleTime` 0 (no limit), `maxConnectionLifeTime` 0, `maxConnecting` 2 | see below |
| Node.js | `maxPoolSize` 100, `minPoolSize` 0, `maxIdleTimeMS` 0, `waitQueueTimeoutMS` 0 (no limit), `maxConnecting` 2 | see below |
| Python (PyMongo, incl. `AsyncMongoClient`) | `maxPoolSize` 100, `minPoolSize` 0, `maxIdleTimeMS` None, `waitQueueTimeoutMS` None, `maxConnecting` 2. Motor is deprecated in favour of PyMongo's async API (deprecated May 14, 2025; end of life May 14, 2026; critical bug fixes only until May 14, 2027). | see below |
| Go | `SetMaxPoolSize` 100, `SetMinPoolSize` 0, `SetMaxConnIdleTime` 0, `SetMaxConnecting` 2 | see below |
| .NET / C# | `MaxConnectionPoolSize` 100, `MinConnectionPoolSize` 0, `MaxConnectionIdleTime` 10 min, `MaxConnectionLifeTime` 30 min, `WaitQueueTimeout` 2 min, `MaxConnecting` 2 | see below |

```java
// Java: one MongoClient for the whole application (e.g. a Spring singleton bean)
MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(new ConnectionString(System.getenv("MONGODB_URI")))
    .applyToConnectionPoolSettings(b -> b
        .maxSize(50)
        .minSize(5)
        .maxConnecting(2)
        .maxConnectionIdleTime(240, TimeUnit.SECONDS)
        .maxWaitTime(2, TimeUnit.SECONDS))          // fail fast instead of queuing for minutes
    .timeout(10, TimeUnit.SECONDS)                    // CSOT (experimental in the Java driver; ⚠️ VERIFY first driver version)
    .applicationName("orders-api")
    .build();
MongoClient client = MongoClients.create(settings);
```

```javascript
// Node.js: module-level singleton
const { MongoClient } = require("mongodb");
const client = new MongoClient(process.env.MONGODB_URI, {
  maxPoolSize: 50, minPoolSize: 5, maxIdleTimeMS: 240000, maxConnecting: 2,
  waitQueueTimeoutMS: 2000, appName: "orders-api",
});
await client.connect();       // reuse `client` everywhere
```

```python
# Python: one client per process; create it after fork in Gunicorn (post_fork hook or lazily)
from pymongo import MongoClient
client = MongoClient(
    os.environ["MONGODB_URI"], maxPoolSize=50, minPoolSize=5,
    maxIdleTimeMS=240_000, maxConnecting=2, timeoutMS=10_000, appname="orders-api",
)
```

```go
// Go
opts := options.Client().ApplyURI(os.Getenv("MONGODB_URI")).
    SetMaxPoolSize(50).SetMinPoolSize(5).SetMaxConnecting(2).
    SetMaxConnIdleTime(240 * time.Second).SetAppName("orders-api")
client, err := mongo.Connect(opts)   // v2 driver signature; v1 takes a context first
```

```csharp
// .NET: register MongoClient as a singleton in DI
var settings = MongoClientSettings.FromConnectionString(Environment.GetEnvironmentVariable("MONGODB_URI"));
settings.MaxConnectionPoolSize = 50;
settings.MinConnectionPoolSize = 5;
settings.MaxConnectionIdleTime = TimeSpan.FromMinutes(4);
settings.ApplicationName = "orders-api";
builder.Services.AddSingleton<IMongoClient>(new MongoClient(settings));
```

**Serverless functions (AWS Lambda, Azure Functions, Cloud Run).** Create the client *outside* the handler so warm invocations reuse it, and keep `maxPoolSize` small (1–5): each concurrent function instance is its own pool, so 500 concurrent Lambdas × `maxPoolSize=100` could ask for 50,000 connections. On Atlas, the per-node connection limit (section C.3) is the ceiling.

Always set `appName`: it shows up in logs, `$currentOp` and Atlas, which makes it easy to see which service holds the connections.

### D.7 Connection limits

| Question | Answer |
|---|---|
| Supported? | Server-wide limit: yes (`net.maxIncomingConnections`). **Per user / role / database limits: not supported** in MongoDB. Atlas: fixed per-node limits by tier and class, plus connection *rate* limits (new connections/s; always on for M10/M20, and on M30+ from 9.0). |
| How | Enforce per-service budgets in the driver (`maxPoolSize`) and with separate database users per service so you can see (not cap) who uses what. |
| Config | `net.maxIncomingConnections` in `mongod.conf` / `mongos` config. |
| Command | `db.serverStatus().connections` → `current`, `available`, `totalCreated`, `active`, `rejected` (6.3+), `queuedForEstablishment` and `establishmentRateLimit` (8.2; also 8.1.1, 8.0.12, 7.0.23) |

### D.8 Connection monitoring

| Question | Answer |
|---|---|
| Supported? | Yes (Native). |
| How | `serverStatus().connections`, `$currentOp` with `idleConnections`, connection log lines ("Connection accepted" / "Connection ended", with client metadata and `appName`), `connPoolStats` on `mongos`, Atlas Connections chart. |
| Config | none |
| Command | see below |

```javascript
// Totals
db.serverStatus().connections
// { current: 412, available: 2588, totalCreated: 9123, active: 37, ... }

// Who is connected, grouped by app name and client IP (includes idle connections)
db.getSiblingDB("admin").aggregate([
  { $currentOp: { allUsers: true, idleConnections: true } },
  { $group: { _id: { app: "$appName", ip: { $arrayElemAt: [ { $split: ["$client", ":"] }, 0 ] } },
              conns: { $sum: 1 }, active: { $sum: { $cond: ["$active", 1, 0] } } } },
  { $sort: { conns: -1 } }
])

// Operations waiting for something (locks, tickets, flow control)
db.getSiblingDB("admin").aggregate([
  { $currentOp: { allUsers: true } },
  { $match: { $or: [ { waitingForLock: true }, { waitingForFlowControl: true } ] } }
])

// Execution queues / ticket usage (8.0+ name; 7.0 used wiredTiger.concurrentTransactions)
db.serverStatus().queues.execution

// mongos outbound pools
db.adminCommand({ connPoolStats: 1 }).totalInUse
```

### D.9 Sizing rule of thumb (with reasoning)

1. **Per-instance pool = peak concurrent in-flight operations, not threads.** By Little's law, concurrency = throughput × latency. An app instance doing 1,000 ops/s at 5 ms average needs about 5 connections in use on average; size `maxPoolSize` at roughly 3–5× the average (for bursts and tail latency), here 20–25, rather than the default 100.
2. **Server budget.** Sum over every client process: `maxPoolSize` × (number of members it talks to) + 2 monitoring connections per member. Keep the total for any one node under ~80% of `net.maxIncomingConnections` (or the Atlas tier limit), leaving room for failover reconnects, admin tools, backups and monitoring.
3. **Why lower is better.** Each connection costs a thread and memory on `mongod`. More connections than WiredTiger can run concurrently do not add throughput; they queue inside the server instead of in the driver, and a failover makes them all reconnect at once (a *connection storm*). Small pools with a short `waitQueueTimeoutMS` / `timeoutMS` fail fast and visibly.
4. **`minPoolSize` > 0 only for latency-sensitive services**, to avoid the first-request handshake (TCP + TLS + SCRAM can take tens of ms). Multiply it by instance count before setting it; 200 pods × `minPoolSize=10` = 2,000 idle connections.
5. **Keep `maxConnecting` at 2** unless pools are slow to fill after deploys; raising it increases storm risk. For storms on the server side, use the 8.0.12+/8.2+ connection-establishment rate limiter.

### D.10 Full example: sharded cluster with routers

```yaml
# mongos.conf — 3 routers, 4 shards, each shard primary capped at 6000 connections
net:
  port: 27017
  bindIp: 10.0.2.10
  maxIncomingConnections: 8000          # app connections per router
sharding:
  configDB: cfg/cfg1.internal:27019,cfg2.internal:27019,cfg3.internal:27019
setParameter:
  ShardingTaskExecutorPoolMaxSize: 1200  # 6000 x 0.6 / 3 routers / 1 pool
  ShardingTaskExecutorPoolMinSize: 10
  ShardingTaskExecutorPoolMaxConnecting: 2
  ShardingTaskExecutorPoolHostTimeoutMS: 300000
```

```text
# Application URI (list several routers; driver load-balances within localThresholdMS)
mongodb://<user>:<password>@mongos1.internal:27017,mongos2.internal:27017,mongos3.internal:27017/?tls=true&maxPoolSize=40&minPoolSize=2&maxIdleTimeMS=240000&appName=orders-api&retryWrites=true&w=majority
```

**Official docs:** [Connection pool overview](https://www.mongodb.com/docs/manual/administration/connection-pool-overview/) · [Tuning your connection pool settings](https://www.mongodb.com/docs/manual/tutorial/connection-pool-performance-tuning/) · [Connection string options](https://www.mongodb.com/docs/manual/reference/connection-string-options/) · [Sharding parameters (TaskExecutor pools)](https://www.mongodb.com/docs/manual/reference/parameters/#sharding-parameters) · [Atlas connection limits](https://www.mongodb.com/docs/atlas/reference/atlas-limits/) · [Drivers](https://www.mongodb.com/docs/drivers/) · [Manage connections with AWS Lambda](https://www.mongodb.com/docs/atlas/manage-connections-aws-lambda/)

---

## E. Caching & Resource Optimization

MongoDB has **two memory caches that matter** (WiredTiger cache and the OS file-system cache) and **no query result cache**. Most "caching" wins come from keeping the working set (hot documents plus the indexes they use) in RAM.

### E.1 WiredTiger internal cache

| Aspect | Detail |
|---|---|
| How it works | Holds uncompressed B-tree pages for collections and indexes. Reads that miss are read from the OS cache or disk and decompressed. Writes create dirty pages that the checkpoint and eviction threads write out. |
| Native / external | Native |
| Config | `storage.wiredTiger.engineConfig.cacheSizeGB` or `cacheSizePct` (section C.1). Atlas: fixed by tier. |
| Enable / disable | Always on. |
| Invalidation | Not applicable (it is the storage engine's buffer pool; always consistent). Pages are evicted LRU-style when the cache passes its eviction target. |
| TTL | None; pressure-based eviction. |
| Memory cost | Default the larger of 50% of (RAM − 1 GB) or 256 MB. |
| Monitor | `db.serverStatus().wiredTiger.cache` (see below). |
| When to use / not | Always. Do not raise it above default without a reason; the OS cache and per-connection/query memory need the rest. |

Eviction behaviour, in plain terms: when the cache passes an *eviction target* (WiredTiger default 80% full) background eviction threads start; at the *eviction trigger* (95%) application threads are drafted to help evict, which shows up as latency spikes. Dirty data has its own target and trigger (the MongoDB parameter docs confirm "the dirty cache is limited to 20% of the total cache size"; dirty target 5% is the WiredTiger default) ⚠️ VERIFY the 80% / 95% / 5% values: they are WiredTiger defaults that the MongoDB docs don't list, and MongoDB may tune them.

```javascript
// Cache health snapshot
const c = db.serverStatus().wiredTiger.cache;
({
  usedPct:   (100 * c["bytes currently in the cache"] / c["maximum bytes configured"]).toFixed(1),
  dirtyPct:  (100 * c["tracked dirty bytes in the cache"] / c["maximum bytes configured"]).toFixed(1),
  missRatio: (c["pages read into cache"] / c["pages requested from the cache"]).toFixed(4),
  appThreadEvictions: c["pages evicted by application threads"]   // should stay near 0; growth = cache pressure
})
```

How to read it (investigation triggers, not hard rules): used % steadily at 95%+ with rising application-thread evictions → working set does not fit; dirty % above ~5% for long periods → write pressure or checkpoints can't keep up; miss ratio rising after a deploy → new query pattern or missing index pulling cold data.

### E.2 OS file-system cache

| Aspect | Detail |
|---|---|
| How it works | Linux page cache holds the **compressed** blocks of WiredTiger files. A WiredTiger miss that hits the page cache costs a decompress but no disk I/O. |
| Native / external | OS (outside MongoDB) |
| Config | Indirect: whatever RAM is left after the WiredTiger cache, connections and query memory. |
| Enable / disable | Always on (MongoDB does not use O_DIRECT for data files). |
| Invalidation | Kernel-managed. |
| TTL | None. |
| Memory cost | All free RAM. |
| Monitor | `free -m` (buff/cache), `vmstat 1` (`bi` = blocks read from disk), `iostat -x 1`. |
| When to use / not | Always. This is why a 64 GB host with a 31.5 GB WiredTiger cache can still serve a compressed working set larger than 31.5 GB efficiently. |

### E.3 Query result cache

**Not applicable: MongoDB has no server-side query result cache.** Every query executes against the current data. Equivalents:
- Precompute results with an **on-demand materialized view** (`$merge` / `$out`, below).
- Put a read-through cache (Redis, Valkey, Memcached, an in-process LRU) in front for hot, rarely changing reads. External tool (OSS). Invalidate on write or with a short TTL. See [../../nosql/redis/README.md](../redis/02-architecture-guide.md).

### E.4 Plan cache (and query settings)

| Aspect | Detail |
|---|---|
| How it works | After multi-planning picks a winning index plan for a query shape, the plan is cached. Later queries of the same shape reuse it; if a cached plan performs much worse than expected it is re-planned. |
| Native / external | Native |
| Config | `planCacheSize` (SBE plan cache, default 5% of RAM). Steer plans with `setQuerySettings` (8.0+); index filters are deprecated (8.0). |
| Enable / disable | Always on; clear with `db.<coll>.getPlanCache().clear()`. |
| Invalidation | Cleared for a collection on index creation/drop, collection drop, and `mongod` restart; individual entries are evicted when full. |
| TTL | None. |
| Memory cost | Up to `planCacheSize`. |
| Monitor | `db.<coll>.aggregate([{ $planCacheStats: {} }])`, `serverStatus().metrics.query.planCache`. |
| When to use / not | Automatic. Use query settings to pin an index only after proving the planner chooses badly; revisit after upgrades. |

```javascript
db.orders.aggregate([{ $planCacheStats: {} }, { $project: { planCacheShapeHash: 1, isActive: 1, works: 1 } }])
// Pin an index for one query shape (8.0+)
db.adminCommand({
  setQuerySettings: { find: "orders", filter: { status: "A", customerId: 1 }, $db: "shop" },
  settings: { indexHints: { ns: { db: "shop", coll: "orders" }, allowedIndexes: ["customerId_1_status_1"] } }
})
```

### E.5 Prepared statements

**Not applicable.** MongoDB has no prepared statements; queries are BSON documents, not SQL text, so there is no parse-cost to amortise and no SQL-injection-through-concatenation risk if you pass values as BSON. The plan cache plays the "reuse planning work" role. Watch for **operator injection** instead (e.g. user input `{"$gt": ""}`): validate input types.

### E.6 Materialized views and views

| Aspect | Standard view (`createView`) | On-demand materialized view (`$merge` / `$out`) |
|---|---|---|
| How it works | Stored aggregation pipeline run at read time | Pipeline output written into a real collection |
| Label | Native | Native |
| Config | `db.createView(name, source, pipeline)` | Schedule the aggregation (cron, Atlas Triggers, app job) |
| Invalidation / refresh | Always current | Stale until next run; `$merge` can incrementally upsert changed rows |
| Memory cost | None stored; computed per query | Storage plus indexes on the result |
| When to use | Security projections, simple reshaping | Dashboards, rollups, heavy aggregates read often |
| When not | Heavy pipelines read frequently | Data that must be real-time |

```javascript
// Incremental daily rollup: only re-aggregate the last 2 days and upsert
db.orders.aggregate([
  { $match: { createdAt: { $gte: new Date(Date.now() - 2*864e5) } } },
  { $group: { _id: { day: { $dateTrunc: { date: "$createdAt", unit: "day" } }, store: "$storeId" },
              revenue: { $sum: "$amount" }, orders: { $sum: 1 } } },
  { $merge: { into: "daily_store_revenue", on: "_id", whenMatched: "replace", whenNotMatched: "insert" } }
])
```

### E.7 Index residency and covered queries

- An index that a hot query uses should fit in RAM along with the hot documents. Check sizes with `db.<coll>.stats().indexSizes` and compare the total to the WiredTiger cache size.
- **Covered queries** (all filtered and projected fields are in the index, `_id` excluded or in the index) never fetch the document: less cache, less I/O. Look for `totalDocsExamined: 0` in explain.
- **Hidden indexes** (`db.coll.hideIndex(...)`) let you test removing an index without dropping it; the index is still maintained on writes.

### E.8 SSD / local disk cache

**Not applicable as a separate MongoDB feature.** There is no secondary SSD cache tier in WiredTiger. Equivalent levers: put `dbPath` on NVMe/SSD; on Atlas, the **Local NVMe SSD** class gives local storage for high-IOPS workloads (Managed-service only; tier auto-scaling is not available on that class).

### E.9 In-memory storage engine as a cache

`storage.engine: inMemory` (Native (paid edition / license), Enterprise only) keeps all data in RAM with no on-disk persistence. Use for ephemeral, latency-critical data (session store, cache tier) where a replica set with an on-disk *hidden* member can provide durability. Not for system-of-record data.

### E.10 External caches and CDN

| Option | Label | Use |
|---|---|---|
| Redis / Valkey / Memcached in front of MongoDB | External tool (OSS) | Hot key lookups, rate limits, sessions. Invalidate on write or with TTL. |
| Application in-process cache (Caffeine, lru-cache) | External tool (OSS) | Reference data (country lists, feature flags). |
| CDN | External | Only for public, cacheable API responses; not a database concern. |

### E.11 Other resource optimizations

- **TTL indexes** delete expired documents in the background (monitor runs every 60 s; deletes are throttled, so very high expiry rates can lag). They keep collections and indexes small, which keeps the working set small.
- **Time series collections** store measurements in compressed buckets, using much less storage and cache than one-document-per-reading.
- **Projection**: return only the fields you need; it cuts network and driver memory even when the server still reads the whole document.
- **Clustered collections** (5.3+): the collection is stored in `_id` order with no separate `_id` index, saving one index for time-ordered or key-lookup data.

**Official docs:** [WiredTiger cache](https://www.mongodb.com/docs/manual/core/wiredtiger/#memory-use) · [Query plans and plan cache](https://www.mongodb.com/docs/manual/core/query-plans/) · [Query settings](https://www.mongodb.com/docs/manual/reference/command/setquerysettings/) · [Views and on-demand materialized views](https://www.mongodb.com/docs/manual/core/materialized-views/) · [In-memory engine](https://www.mongodb.com/docs/manual/core/inmemory/) · [serverStatus wiredTiger.cache](https://www.mongodb.com/docs/manual/reference/command/serverstatus/)

---

## F. Performance Tuning

### F.1 Order of attack

1. Find the expensive query shapes (slow-query log, profiler, Atlas Query Insights / `$queryStats`).
2. Fix **indexes** for those shapes (ESR rule).
3. Fix **schema/access pattern** if indexes can't help (unbounded arrays, `$lookup` on hot paths, huge documents).
4. Check **cache fit** (section E) and **disk** latency.
5. Only then scale up or out.

### F.2 Query optimization basics

- **Filter on indexed fields; sort on indexed fields.** An in-memory sort (`SORT` stage) of many documents is a red flag.
- **ESR rule** for compound indexes: **E**quality fields first, then **S**ort fields, then **R**ange fields.
- **Avoid unanchored regex and `$where`/`$function`** on hot paths: they can't use indexes efficiently (prefix regex `^abc` can).
- **Avoid `$ne` / `$nin` as the main selective filter**; they match most of the index.
- **Paginate with a range on an indexed key** (`{_id: {$gt: lastId}}` + `limit`) rather than large `skip()`.
- **`$match` and `$project` early** in aggregations; `$lookup` only against an indexed `foreignField`.
- **Bound arrays.** Every element of an indexed array creates an index key (multikey). Arrays that grow without limit bloat indexes and documents.
- **Use `limit`** when you only need a few results; 9.0's `maxEstimatedScanBytes` does not reject limited queries.

### F.3 Index types and when each fits

| Index type | Create | Fits | Notes |
|---|---|---|---|
| Single field | `createIndex({ email: 1 })` | Equality/range on one field | Direction doesn't matter for single field. |
| Compound | `createIndex({ customerId: 1, status: 1, createdAt: -1 })` | Multi-field filters + sort | Prefix rule; ESR order; direction matters for mixed sorts. |
| Multikey | Automatic when an indexed field is an array | Querying array elements | At most one array field per compound index entry. |
| Unique | `{ unique: true }` | Business keys | In sharded collections must include the shard key prefix. |
| Partial | `{ partialFilterExpression: { status: "active" } }` | Index only the hot subset | Query must include the filter to use it. Preferred over sparse. |
| Sparse | `{ sparse: true }` | Fields often missing | Superseded by partial for most uses. |
| TTL | `{ expireAfterSeconds: N }` on a date field | Expiring data | Single-field only (or partial). |
| Hashed | `createIndex({ userId: "hashed" })` | Hashed shard keys, equality | No range queries. |
| Text | `createIndex({ title: "text", body: "text" })` | Basic keyword search | One per collection; for relevance, facets and fuzzy search use MongoDB Search. |
| 2dsphere | `createIndex({ loc: "2dsphere" })` | GeoJSON on a sphere | `$near`, `$geoWithin`. |
| 2d | `createIndex({ xy: "2d" })` | Legacy flat coordinates | Prefer 2dsphere. |
| Wildcard | `createIndex({ "attrs.$**": 1 })` | Unknown/variable attribute names | Indexes every matching path; write cost. |
| Compound wildcard (7.0+) | `createIndex({ tenantId: 1, "attrs.$**": 1 })` | Attribute pattern scoped by a fixed field | — |
| Hidden | `db.c.hideIndex("name")` | Test dropping an index | Still maintained on writes. |
| Clustered (5.3+) | `createCollection("c", { clusteredIndex: { key: { _id: 1 }, unique: true } })` | Ordered `_id` access, time-ordered data | Collection-level option. |
| Time series secondary | `createIndex({ "meta.sensorId": 1, ts: 1 })` | Time series queries | On time series collections. |
| MongoDB Search / Vector Search | `db.c.createSearchIndex(...)` | Full-text relevance, facets, vector similarity | Runs in `mongot`; Atlas or self-managed (GA 2026 for Community/Enterprise). |

```javascript
// Index builds: one createIndexes call for several indexes shares one collection scan
db.orders.createIndexes([
  { customerId: 1, status: 1, createdAt: -1 },
  { sku: 1 }
], { commitQuorum: "votingMembers" })
```
Index builds on replica sets are **simultaneous** on all data-bearing members (4.4+) and hold exclusive locks only briefly at start and end. They still consume I/O and cache; build big indexes off-peak.

### F.4 Reading an execution plan (annotated)

```javascript
db.orders.find({ customerId: 42, status: "SHIPPED" })
         .sort({ createdAt: -1 }).limit(20)
         .explain("executionStats")
```

```text
queryPlanner.winningPlan:
  LIMIT (limitAmount: 20)
    FETCH                                   ← reads documents for returned keys
      IXSCAN  { customerId: 1, status: 1, createdAt: -1 }
              indexBounds: customerId [42,42], status ["SHIPPED","SHIPPED"],
                           createdAt [MaxKey, MinKey]       ← walking the index backwards = sorted, no SORT stage
executionStats:
  nReturned: 20
  totalKeysExamined: 20                     ← keys examined ≈ returned: ideal
  totalDocsExamined: 20                     ← docs examined ≈ returned: ideal
  executionTimeMillis: 1
```

Bad version, same query with only `{ customerId: 1 }` indexed:

```text
winningPlan:
  SORT (memLimit 104857600, limitAmount 20)  ← blocking in-memory sort
    FETCH  filter: { status: { $eq: "SHIPPED" } }   ← filtering after fetch
      IXSCAN { customerId: 1 }
executionStats:
  nReturned: 20
  totalKeysExamined: 18450
  totalDocsExamined: 18450                   ← 922 docs read per doc returned
  executionTimeMillis: 214
```

What to look for: `COLLSCAN` (full collection scan); `SORT` stage (in-memory sort); `totalDocsExamined` ≫ `nReturned`; `rejectedPlans` that look better (planner chose badly); `EXPRESS_*` stages (8.0+, the fast path for `_id` and similar lookups). On sharded clusters `explain` shows `SHARD_MERGE` and which shards were targeted; many shards for a query that includes the shard key means the shard key is not in the filter as you think.

### F.5 Slow query analysis

```javascript
// 1. Slow-query log (always available): ops slower than slowms appear as "Slow query" log lines
db.setProfilingLevel(0, { slowms: 100, sampleRate: 1.0 })   // level 0 = profiler off, but sets slowms for the log

// 2. Profiler for one database while investigating (not on mongos)
db.setProfilingLevel(1, { slowms: 50 })
db.system.profile.find({ millis: { $gt: 50 } }).sort({ ts: -1 }).limit(10).pretty()
// Group by shape (8.0+ queryShapeHash)
db.system.profile.aggregate([
  { $group: { _id: "$queryShapeHash", ns: { $first: "$ns" }, n: { $sum: 1 }, avgMs: { $avg: "$millis" },
              docsExamined: { $avg: "$docsExamined" }, nreturned: { $avg: "$nreturned" } } },
  { $sort: { n: -1 } }, { $limit: 20 }
])
db.setProfilingLevel(0)   // turn it off again

// 3. Currently running long operations
db.currentOp({ active: true, secs_running: { $gt: 5 } })
db.killOp(<opid>)
```

```bash
# Parse the JSON log for slow queries (structured logging since 4.4)
grep '"Slow query"' /var/log/mongodb/mongod.log | jq -c '{ns: .attr.ns, ms: .attr.durationMillis, plan: .attr.planSummary, keys: .attr.keysExamined, docs: .attr.docsExamined, n: .attr.nreturned}' | sort | uniq -c | sort -rn | head
```

Atlas adds the **Performance Advisor** (index suggestions, M10+), **Query Profiler** and **Query Insights** built on `$queryStats` (`$queryStats` is enabled on Atlas M10+; Managed-service only).

### F.6 Partitioning

**MongoDB has no table partitioning in the SQL sense.** Equivalents:
- **Sharding** (horizontal partitioning across replica sets), section G.
- **Time series collections**: internally bucketed by time and `metaField`.
- **Collection-per-period** (e.g. `events_2026_12`) to make archiving a `drop()` instead of a mass delete. Trade-off: queries spanning periods need `$unionWith` or app logic.
- **TTL indexes** for rolling retention.
- **Zoned sharding** to pin ranges (for example by region or by date) to specific shards or hardware tiers.

### F.7 Sharding for performance (shard key design)

A good shard key has **high cardinality**, **low frequency** (no single value dominates) and is **not monotonically increasing** (or writes all go to one "hot" shard), and it appears in most queries so they are targeted.

| Pattern | Good for | Watch out |
|---|---|---|
| Hashed `_id` or hashed `userId` | Even write distribution | Range queries become scatter-gather. |
| Compound `{ tenantId: 1, createdAt: 1 }` | Multi-tenant queries targeted by tenant | Huge tenants become jumbo chunks; consider `{ tenantId: 1, _id: "hashed" }`. |
| `{ region: 1, ... }` with zones | Data residency | Uneven region sizes. |
| Monotonic `{ createdAt: 1 }` alone | — | All inserts hit the last chunk. Avoid. |

Tools: `analyzeShardKey` (7.0+) estimates cardinality, frequency and monotonicity from real data and sampled queries; `configureQueryAnalyzer` samples queries; `reshardCollection` (5.0+) changes the key online; `refineCollectionShardKey` adds suffix fields.

```javascript
db.adminCommand({ analyzeShardKey: "shop.orders", key: { customerId: 1, createdAt: 1 } })
sh.shardCollection("shop.orders", { customerId: "hashed" })
sh.reshardCollection("shop.orders", { customerId: 1, createdAt: 1 })   // online, needs ~2x space during the operation
```

### F.8 Parallelism

There is **no intra-query parallelism** within one `mongod` (one operation runs on one thread). Parallelism comes from many concurrent operations, from sharding (a scatter-gather runs on shards in parallel), and from tools (`mongorestore --numParallelCollections`, `--numInsertionWorkersPerCollection`, Spark connector partitioning). Don't expect a bigger CPU count to speed up one large aggregation; expect it to raise total throughput.

### F.9 Batching and bulk loading (fastest paths)

| Path | How | Notes |
|---|---|---|
| `insertMany` unordered | `db.c.insertMany(docs, { ordered: false })` | Send large arrays; drivers split them at the server's batch limits (100,000 operations or 48 MB per message). Unordered continues past errors and lets `mongos` send to shards in parallel. |
| `bulkWrite` (collection) | Mixed inserts/updates/deletes in one round trip | Use `ordered: false` when order doesn't matter. |
| `bulkWrite` command (8.0+) | One request across **multiple collections** | Exposed as client-level bulk write (MongoDB 8.0+ with, for example, Node.js driver 6.10+ or PyMongo 4.9+; check other drivers' docs). |
| `mongoimport` | `mongoimport --uri=<uri> -c <coll> --file=data.json --numInsertionWorkers=8 --writeConcern='{w:1}'` | JSON/CSV/TSV. |
| `mongorestore` | `mongorestore --uri=<uri> --numParallelCollections=4 --numInsertionWorkersPerCollection=4 --noIndexRestore dump/` then build indexes | Build indexes after load. |
| Initial load into a sharded cluster | Shard the collection while it is still **empty** (a hashed key creates chunks on every shard up front; 7.2+ creates one per shard), then load | Avoids loading everything onto one shard and waiting for the balancer to move it. |

For a one-off initial load you can use `w: 1` and add the secondaries' catch-up time; for ongoing ingestion keep `w: "majority"`.

> ⚠️ Danger: `w: 0` (fire-and-forget) loses errors and data silently. Don't use it for anything you need to keep.

### F.10 Cleanup, compaction and "vacuum"

There is no VACUUM. Deleted space inside WiredTiger files is reused for new data in that collection but is **not returned to the OS** until you compact or resync.
- `compact` (per collection; 7.3+ `freeSpaceTargetMB`, 8.0 `dryRun`) and `autoCompact` (8.0+, background) reclaim space; Native, all editions.
- Initial sync of a member rebuilds files compactly (rolling resync is the classic way to shrink a replica set).
- See section K for commands.

### F.11 Statistics

MongoDB keeps **no optimizer statistics** to maintain (no ANALYZE). Plan choice is empirical (trial runs), so there is nothing to refresh. What you do maintain: `$indexStats` (usage counters, reset on restart) to find unused indexes, and `collStats`/`dbStats` for sizes.

### F.12 Locking, write conflicts and deadlocks

- Locking is multi-granular: intent locks at global/database/collection level and **document-level concurrency** inside WiredTiger. Normal CRUD does not block other CRUD on different documents.
- Two writers updating the **same document** cause a *write conflict*; WiredTiger retries one internally. Hot documents (global counters, a "last seen" field on one shared doc) serialise writes. Fix: shard the counter (N sub-docs), use `$inc` on per-entity docs, or batch.
- **Deadlocks** in the SQL sense do not occur for single-document writes. In multi-document transactions, conflicts abort one transaction with `WriteConflict` / `TransientTransactionError`; drivers' `withTransaction` / callback API retries automatically. Keep transactions short (<1 s ideally), touch documents in a consistent order, and stay well under the 60 s lifetime.
- DDL (create/drop index, collection drop/rename) takes collection-level exclusive locks briefly; avoid during peaks.

### F.13 Read and write path tuning

| Goal | Lever |
|---|---|
| Lower write latency | Keep `w: "majority"` (8.0 made it faster); put secondaries in low-latency zones; fewer indexes; avoid huge documents (rewriting a 2 MB doc for a 10-byte change is expensive). |
| Higher write throughput | Batch (`insertMany`/`bulkWrite` unordered); hashed shard key; fewer indexes; `snappy` rather than `zstd` on hot collections. |
| Lower read latency | Covered queries; working set in cache; `readPreference: nearest` for geo-distributed reads that tolerate staleness. |
| Offload reads | Secondaries / analytics nodes with `readPreference: secondaryPreferred` + `maxStalenessSeconds` (≥ 90). |
| Large documents | Use projections; move rarely read big blobs to a separate collection (subset pattern). |

### F.14 Storage layout and compression

| Compressor | Ratio | CPU | Use |
|---|---|---|---|
| `snappy` (default) | Moderate | Low | Hot OLTP data |
| `zstd` (level 6 default) | Higher | Moderate | Large collections, logs, archives, cost-sensitive storage |
| `zlib` | High | Higher than zstd for similar ratio | Legacy; prefer zstd |
| `none` | 1× | None | Already-compressed payloads (images, compressed blobs) |

Ratios depend entirely on data; measure with `db.c.stats().wiredTiger["block-manager"]` sizes and `storageSize` vs `size`. Also: shorter field names reduce document size in uncompressed cache (compression on disk hides most of this, but the cache holds uncompressed pages).

**Official docs:** [Indexes](https://www.mongodb.com/docs/manual/indexes/) · [ESR rule](https://www.mongodb.com/docs/manual/tutorial/equality-sort-range-guideline/) · [Explain results](https://www.mongodb.com/docs/manual/reference/explain-results/) · [Database profiler](https://www.mongodb.com/docs/manual/tutorial/manage-the-database-profiler/) · [Shard keys](https://www.mongodb.com/docs/manual/core/sharding-shard-key/) · [analyzeShardKey](https://www.mongodb.com/docs/manual/reference/command/analyzeshardkey/) · [Bulk write](https://www.mongodb.com/docs/manual/core/bulk-write-operations/) · [Time series](https://www.mongodb.com/docs/manual/core/timeseries-collections/) · [Transactions in production](https://www.mongodb.com/docs/manual/core/transactions-production-consideration/)

---

## G. Scalability & High Availability

### G.1 Scaling options at a glance

| Option | What it scales | Label | Notes |
|---|---|---|---|
| Vertical (bigger VM / higher Atlas tier) | Everything on one replica set | built-in (self-managed: you resize; Atlas: tier change or auto-scaling, rolling, no downtime expected) | First lever; simplest. |
| Read scaling with secondaries | Reads that tolerate staleness | built-in | Secondaries still apply every write, so they don't reduce write load. |
| Atlas read-only nodes | Reads, often in other regions | paid / managed only | Don't vote; can't become primary. |
| Atlas analytics nodes | Isolated analytics reads | paid / managed only | Separate tier possible; target with `readPreferenceTags: nodeType:ANALYTICS`. |
| Sharding | Writes, data size, reads | built-in (needs `mongos` + config servers = more infra) | The only way to scale writes past one primary. |
| Atlas Infinite read-only nodes | Reads; start in minutes without initial sync | paid / managed only (public preview) | Sharding not supported on Infinite during preview. |

### G.2 Replica sets: replication modes and write/read concerns

Replication is **asynchronous log shipping** made as strong as you need with **write concern**:

| Write concern | Meaning | Durability on failover |
|---|---|---|
| `w: 0` | No acknowledgement | Can lose writes silently. ⚠️ |
| `w: 1` | Primary applied it | Can be **rolled back** if the primary fails before replicating. |
| `w: "majority"` (implicit default since 5.0, except some arbiter topologies) | Majority have it (8.0+: written to their oplog) and journaled (with `writeConcernMajorityJournalDefault: true`) | Survives failover. |
| `w: <n>` / tag sets | N members / custom tags (e.g. one per region) | As configured. |
| `wtimeoutMS` | Deprecated in drivers in favour of `timeoutMS` | — |

| Read concern | Returns | Cost |
|---|---|---|
| `local` (default) | Latest data on the node; may be rolled back | Cheapest |
| `available` | Like local; on sharded clusters may return orphans | Cheapest |
| `majority` | Data acknowledged by a majority | Slightly more |
| `linearizable` | Reflects all majority writes before the read; primary only | Expensive; use with `maxTimeMS` |
| `snapshot` | Point-in-time across documents (transactions, `atClusterTime`) | Pins history in cache |

Read preference: `primary` (default), `primaryPreferred`, `secondary`, `secondaryPreferred`, `nearest`; plus tag sets and `maxStalenessSeconds` (min 90).

> ⚠️ Danger: **PSA** (primary-secondary-arbiter) sets: if the secondary is down, `w: "majority"` writes can't be acknowledged and majority-committed point stops moving, which raises cache pressure on the primary. Prefer three data-bearing members (PSS). Only one arbiter is allowed by default (`allowMultipleArbiters`).

### G.3 Automatic failover

| Item | Detail | Label |
|---|---|---|
| Who provides it | The replica set itself (elections, protocol version 1) | built-in |
| Detection | Heartbeats every 2 s; election after `electionTimeoutMillis` (default 10000 ms) without contact with the primary | built-in |
| Client side | Drivers discover the new primary; **retryable writes** (`retryWrites=true`, default) and **retryable reads** (default) retry once on transient errors | built-in |
| Typical write unavailability | The election (MongoDB: median should not typically exceed 12 s with defaults) plus driver server-selection and retry time; measure it in your environment | — |
| Controlled step-down | `rs.stepDown(60)` waits for a secondary to catch up first (catch-up period) | built-in |
| Sharded clusters | Each shard and the config server replica set fail over independently; `mongos` follows | built-in |

```javascript
rs.status().members.map(m => ({ name: m.name, state: m.stateStr, health: m.health, optime: m.optimeDate }))
rs.printSecondaryReplicationInfo()   // lag per secondary
rs.conf().settings              // electionTimeoutMillis, chainingAllowed, heartbeatTimeoutSecs
rs.stepDown(60, 10)             // step down for 60 s, wait up to 10 s for a secondary to catch up
```

### G.4 Load balancing

Done by the **driver** (server selection by read preference and the `localThresholdMS` latency window) and by `mongos` for sharded clusters. External L4 balancers only in front of `mongos` with `loadBalanced=true` (section D.3). Never place a TCP load balancer in front of replica set members.

### G.5 Sharding and write scaling

- Topology: ≥ 2 shards (each a 3-member replica set), a 3-member config server replica set (or a **config shard**, 8.0+, which saves a separate config replica set on small clusters), and ≥ 2 `mongos` (often one per app host or per app pool).
- Balancer: moves data to even out *data size* per shard. Schedule a window if migrations hurt peak latency: `sh.setBalancerState(true)`, `db.settings.updateOne({_id:"balancer"}, {$set:{activeWindow:{start:"01:00", stop:"05:00"}}}, {upsert:true})` on the `config` database.
- AutoMerger (7.0+) merges small adjacent chunks; `balancerMigrationsThrottlingMs` and `chunkDefragmentationThrottlingMS` throttle background work.
- `moveCollection` (8.0+) moves an *unsharded* collection to another shard; `unshardCollection` (8.0+) reverses sharding; `reshardCollection` (5.0+) changes the key.
- Adding a shard is online; data moves gradually. Removing a shard drains it.

### G.6 Multi-region

| Pattern | How | Label |
|---|---|---|
| Single replica set across 3 regions (e.g. 2+2+1 members) | Survives a full region loss; writes pay cross-region majority latency | built-in (requires external infra: networking) |
| Primary region + read-only nodes elsewhere | Local reads, central writes | built-in (self-managed hidden/priority 0 members) / paid-managed (Atlas read-only nodes) |
| Zoned sharding by region | Data residency, local writes per region | built-in |
| Atlas Global Clusters | Managed zoned sharding with location-aware shard key | paid / managed only |
| Cluster-to-cluster sync (`mongosync`) | One-way continuous sync between clusters for one-time migrations (the mongosync FAQ says disaster recovery and analytics use cases are not supported) | built-in tool (licence: the LICENSE file in the mongosync installation directory) |

### G.7 Backup, restore and point-in-time recovery

| Method | What | PITR | Sharded-consistent | Label |
|---|---|---|---|---|
| `mongodump` / `mongorestore` | Logical BSON dump; `--oplog` captures changes during the dump (replica set) | Only to end of dump (`--oplogReplay`) | Not by itself; 7.1+ `fsync` lock on `mongos` lets you take a consistent self-managed sharded backup | Native |
| File-system / volume snapshots (LVM, EBS, Azure/GCP disk snapshots) | Block-level copy of `dbPath` (journal on the same volume, or `fsyncLock` first) | With oplog replay tooling | Needs coordinated snapshots + balancer stopped | requires external infra |
| `$backupCursor`-based tools | Hot physical backup | Varies | Varies | Enterprise-internal API ⚠️ VERIFY public availability |
| Ops Manager / Cloud Manager backup | Continuous backup with PITR | Yes | Yes | paid (Enterprise Advanced) / managed |
| Atlas Cloud Backup + Continuous Cloud Backup | Scheduled snapshots + oplog-based PITR | Yes (to the second within the window you configure) | Yes | managed only |
| Percona Backup for MongoDB (PBM) | Logical and physical backups to S3/Azure/GCS/filesystem, PITR via oplog slicing | Yes | Yes | External tool (OSS) |

```bash
# Logical dump of a replica set with consistent point (oplog)
mongodump --uri="mongodb://<user>:<password>@h1,h2,h3/?replicaSet=rs0&authSource=admin&readPreference=secondary" \
          --oplog --gzip --archive=/backup/rs0-$(date +%F).archive.gz
# Restore, replaying the captured oplog
mongorestore --uri="mongodb://<user>:<password>@target:27017/?authSource=admin" \
             --oplogReplay --gzip --archive=/backup/rs0-2026-12-10.archive.gz
```

`mongodump` is fine for small databases (tens of GB) and for logical exports; it is slow for large data and puts read load on the source. For TB-scale, use snapshots, PBM, Ops Manager or Atlas backups. **Test restores regularly**; an untested backup is a hope, not a backup.

### G.8 DR patterns and typical RPO / RTO

These are achievable ranges with good operations, **not guarantees**. Measure yours with drills.

| Pattern | Typical RPO | Typical RTO | Label |
|---|---|---|---|
| Replica set, 3 members in one region across AZs, `w: majority` | 0 for acknowledged majority writes (AZ loss) | Seconds (~10–30 s election + driver retry) | built-in |
| Replica set spanning 3 regions, `w: majority` | 0 for acknowledged writes (region loss) | Seconds to a minute | built-in (requires external infra: cross-region network) |
| Primary region + delayed hidden member (e.g. 1 h) | Protects against bad deploys/deletes: restore from the delayed member | Minutes to hours | built-in |
| Nightly `mongodump` to object storage | Up to 24 h | Hours (proportional to size; index rebuilds) | Native + external storage |
| Snapshots every N hours + oplog PITR (PBM / Ops Manager) | Seconds to minutes | Tens of minutes to hours | External OSS / paid |
| Atlas Continuous Cloud Backup | Seconds to ~1 min within PITR window ⚠️ VERIFY | Minutes to hours depending on size | managed only |
| Atlas multi-region cluster | 0 for acknowledged majority writes | Seconds to minutes | managed only |
| `mongosync` to a standby cluster | Seconds to minutes of lag | Minutes (cut-over) | Native tool |

**Official docs:** [Replica set deployment architectures](https://www.mongodb.com/docs/manual/core/replica-set-architectures/) · [Write concern](https://www.mongodb.com/docs/manual/reference/write-concern/) · [Read concern](https://www.mongodb.com/docs/manual/reference/read-concern/) · [Read preference](https://www.mongodb.com/docs/manual/core/read-preference/) · [Elections](https://www.mongodb.com/docs/manual/core/replica-set-elections/) · [Balancer](https://www.mongodb.com/docs/manual/core/sharding-balancer-administration/) · [Backup methods](https://www.mongodb.com/docs/manual/core/backups/) · [Atlas backup](https://www.mongodb.com/docs/atlas/backup-restore-cluster/) · [mongosync](https://www.mongodb.com/docs/cluster-to-cluster-sync/current/)

---

## H. Resource Utilization & Cost Optimization

The aim: every GB of RAM holds hot data, every core does useful query work, and nothing runs (or is billed) when no one needs it.

### H.1 Detect over-provisioned resources

Thresholds are **investigation triggers**, not rules. Look at 2–4 weeks including peaks.

| Resource | Signals | How to measure | Investigate when |
|---|---|---|---|
| CPU | Low CPU at peak | Atlas "Normalized System CPU"; `top`/`mpstat`; `serverStatus().opcounters` trend | Peak normalized CPU < ~30% for weeks |
| RAM / cache | Cache never fills; few reads into cache | `wiredTiger.cache` "bytes currently in the cache" vs "maximum bytes configured"; "pages read into cache" per second | Cache < ~60% used at peak *and* near-zero page reads per second |
| Disk space | Lots of free space, or space held by deleted data | `db.stats()` `fsUsedSize`/`fsTotalSize`; `compact` with `dryRun: true` (8.0+) | Free > ~50% and no growth plan; reclaimable space > 20% |
| IOPS | Provisioned IOPS far above use | `iostat -x` r/s + w/s; Atlas Disk IOPS | Peak IOPS < ~30% of provisioned |
| Connections | Pools far bigger than active use | `serverStatus().connections` `current` vs `active` | `active` < 10% of `current` consistently |
| Indexes | Indexes never used | `$indexStats` `accesses.ops` since restart | 0 ops over a full business cycle |
| Replica members | More secondaries than needed for HA/reads | `rs.conf()`, read distribution per member | Secondaries with ~zero reads and HA already satisfied by 3 members |
| Shards | Shards mostly idle | Per-shard opcounters, data size | Total data and ops would fit in fewer shards with headroom |

### H.2 Detect under-provisioned resources

| Resource | Signals | How to measure | Investigate when |
|---|---|---|---|
| Cache | Cache at eviction trigger; app threads evicting | `pages evicted by application threads` rising; used ~95%; dirty > 5–10% | Sustained, with latency rising |
| Disk I/O | High await, queue depth | `iostat -x 1` (`await`, `%util`); Atlas Disk Latency / Queue Depth | Read/write latency > ~5–10 ms on SSD sustained |
| CPU | High CPU, run queue | `mpstat`, Atlas CPU, steal time on burstable tiers | > ~75–80% sustained at peak; CPU steal on M10/M20 |
| Execution queues | Operations waiting for tickets | `serverStatus().queues.execution` (8.0+) queued counts; 7.0: `wiredTiger.concurrentTransactions` | Queue length persistently > 0 (since 7.0, tickets at 0 alone isn't overload) |
| Replication | Secondaries lag; oplog window shrinking | `rs.printSecondaryReplicationInfo()`, `rs.printReplicationInfo()` | Lag > a few seconds sustained; oplog window < 24 h |
| Connections | Near the limit; rejections | `connections.available`, `connections.rejected` | `available` < 20% of limit |
| Disk space | Running out | `db.stats()` fs fields, Atlas disk % | > 80% used (Atlas Core blocks writes near full; see IWM thresholds) |

### H.3 Right-sizing procedure (step by step)

1. **Fix queries first.** Unindexed queries make every node look under-sized. Clear the top 10 slow shapes (section F).
2. **Measure the working set**: total size of indexes used by hot queries + hot documents. Compare to the WiredTiger cache.
3. **Record peak metrics** for 2–4 weeks: CPU, cache used/dirty, page reads/s, disk IOPS and latency, connections, oplog window.
4. **Pick the target**: smallest size where peak CPU < ~60–70%, working set fits in cache with ~20% headroom, disk latency stays low, and the oplog window ≥ your maintenance window.
5. **Change one dimension at a time** (tier, IOPS, storage) and observe for a full cycle.
6. **On Atlas**, prefer enabling auto-scaling with a sensible **min and max tier** over hand-sizing to peak; check the scaling history.
7. **Re-run quarterly** and after large feature launches.

### H.4 Idle detection, pause and scale-to-zero

| Option | Behaviour | Label |
|---|---|---|
| Atlas pause (M10+) | Pause for up to 30 days; Atlas auto-resumes after 30 days. While paused you pay storage (GB-hours) and a reduced per-node instance fee, nothing else. No reads/writes; Search Nodes' data is deleted and rebuilt on resume. | Managed-service only |
| Atlas Free clusters (formerly M0) | Auto-paused after 30 days of inactivity | Managed-service only |
| Atlas Flex clusters | Can't be paused; small shared clusters with usage-based pricing by ops/sec tiers, capped at $30 per month | Managed-service only |
| Atlas Serverless instances | **Retired**: replaced by Flex (migration in 2025). Don't design around them. | — |
| Self-managed | No built-in idle suspend. Use scheduled shutdown of non-prod VMs/K8s (scale StatefulSet to 0) with data on persistent volumes. | External (your scheduler) |

```bash
# Atlas CLI: pause / resume a non-prod cluster (schedule with cron or CI)
atlas clusters pause <clusterName> --projectId <projectId>
atlas clusters start <clusterName> --projectId <projectId>
# Kubernetes (Percona/MCK-managed sets differ; check the operator's "pause" field before scaling)
kubectl scale statefulset <mongo-statefulset> --replicas=0 -n <namespace>
```

Idle signals to automate on: zero `opcounters` growth and zero `connections.active` (excluding monitoring) for N hours; Atlas "Connections" and "Opcounters" flat for days on dev/staging.

### H.5 Autoscaling options and limits

| Option | What scales | Limits | Label |
|---|---|---|---|
| Atlas Core reactive tier auto-scaling | Cluster tier up/down within your min/max | Not on the Local NVMe SSD class; scale-up after sustained high CPU/memory or IWM queued/rejected operations; scale-down only after ≥ 24 h since the last down-scale and low CPU/memory over 10 min **and** 4 h windows. Criteria are subject to change. | Managed-service only |
| Atlas predictive auto-scaling | Scales **up** ahead of forecast cyclical spikes | Eligible clusters only; no predictive down-scaling | Managed-service only |
| Atlas Core storage auto-scaling | Disk grows when any data-bearing node reaches 90% disk used | On by default (you can opt out); storage only grows ⚠️ VERIFY shrink options | Managed-service only |
| Atlas Infinite | Tier auto-scaling; storage grows automatically with data; optional max storage limit (writes blocked when reached) | Public preview; M10–M60 General, M40–M60 Low-CPU; no sharding in preview | Managed-service only |
| Self-managed | None built-in. Use your platform (VM resize with rolling restart; K8s VPA is risky for databases; prefer planned changes) | Manual | External |

Terraform users: ignore tier drift caused by auto-scaling (e.g. `lifecycle { ignore_changes = [ ... instance_size ...] }`) so `terraform apply` doesn't undo it ⚠️ VERIFY attribute path for your provider version.

### H.6 Workload isolation

MongoDB has **no resource groups / WLM / resource governor**. Isolation is done by *where* work runs:

| Technique | How | Label |
|---|---|---|
| Analytics nodes | Atlas analytics nodes (own tier) + `readPreference=secondary&readPreferenceTags=nodeType:ANALYTICS` | Managed-service only |
| Tagged secondaries | Self-managed: add `tags: { workload: "reporting" }` to a priority-0 or hidden member and route with `readPreferenceTags` | Native |
| Hidden members | Invisible to normal reads; for backups/ETL with direct connection | Native |
| Separate clusters | Different SLAs → different clusters; sync with change streams or `mongosync` | Native |
| Query rejection filters | Block a known-bad query shape (8.0+) via `setQuerySettings` with `reject: true` | Native |
| Atlas IWM (9.0+, Dedicated) | Ingress queueing, prioritising short operations, connection rate limiting, optional Load Shedding | Managed-service only |

```javascript
// Block a runaway query shape cluster-wide (8.0+)
db.adminCommand({
  setQuerySettings: { find: "events", filter: { payload: { $regex: "x" } }, $db: "app" },
  settings: { reject: true }
})
```

### H.7 Query cost controls

| Control | Scope | Label |
|---|---|---|
| `maxTimeMS` on operations | Per operation | Native |
| `defaultMaxTimeMS` (8.0+) | Cluster-wide default for reads | Native |
| Per-shape `maxTimeMS` via query settings (9.0+) | One query shape | Native |
| `maxEstimatedScanBytes` (9.0+) | Reject unbounded collection scans on big collections (dry-run mode available) | Native |
| `internalQueryMaxMemoryUsageBytesPerOperation` (9.0+) | Memory per operation | Native |
| `allowDiskUse: false` | Prevent big spills | Native |
| Driver `timeoutMS` (CSOT) | Client-side budget | Native (driver) |
| Atlas Data Federation / Online Archive query limits | Bytes processed per query ⚠️ VERIFY current controls | Managed-service only |

### H.8 Storage lifecycle

| Lever | Effect | Label |
|---|---|---|
| TTL indexes | Delete documents after N seconds | Native |
| Collection-per-period + `drop()` | Instant, I/O-free retention | Native |
| Time series collections (+ `expireAfterSeconds`) | Compressed buckets; built-in expiry | Native |
| `zstd` for large/cold collections | Smaller files (ratio data-dependent; often noticeably better than snappy) | Native |
| `compact` / `autoCompact` | Return free space to the OS after deletes | Native |
| Atlas Online Archive | Moves aged documents (by a date field or custom criteria) to MongoDB-managed object storage, still queryable through a federated connection string; M10+; not on Flex or (in preview) Infinite | Managed-service only |
| Atlas Data Federation | Query data in S3/Azure Blob/GCS and Atlas together; `$out` to object storage in Parquet/JSON for the lake | Managed-service only |
| Export to the lakehouse | Spark connector / Kafka connector / Debezium to Parquet/Delta/Iceberg; then TTL in MongoDB | External tool (OSS) |
| Backup retention policy | Snapshot and PITR window size drive backup storage cost | Managed / Native |

### H.9 Network and egress cost notes

- Cloud providers bill **cross-AZ** and **cross-region** traffic. Replication traffic between members in different AZs/regions counts; so does driver traffic from an app in another AZ.
- Turn on **wire compression** (`compressors=zstd` or `snappy` in the URI; server offers `snappy,zstd,zlib` by default) for cross-region clients and members.
- Use `readPreference: nearest` + tags to keep reads in-region.
- Atlas tabulates data transfer costs daily. Pricing varies by cloud provider and by source and destination region; on-premises, cross-provider and cross-continent traffic cost the most, and incoming Live Migration transfer is free. Check the Atlas data transfer costs page for rates; do not rely on numbers from this guide.
- Return less data: projections and `limit`. A query returning 2,000 full 20 KB documents moves 40 MB.

### H.10 Atlas pricing model (no prices)

Dedicated clusters bill **per node per hour** by tier and class, plus **storage** (and provisioned IOPS where chosen), **backup** storage, **data transfer**, and add-ons (Search Nodes, analytics nodes, Online Archive / Data Federation by data processed and stored). Free clusters cost nothing; Flex clusters are capped low-cost shared clusters. Check [mongodb.com/pricing](https://www.mongodb.com/pricing) for current numbers (prices change; this guide does not quote them).

### H.11 Waste Hunt checklist

Run these quarterly. Each has a command.

- [ ] **Unused indexes** (0 ops since restart over a full business cycle):
  ```javascript
  db.getCollectionNames().forEach(c => db[c].aggregate([{ $indexStats: {} }]).forEach(i => { if (i.accesses.ops === 0 && i.name !== "_id_") print(c, i.name, i.accesses.since) }))
  ```
- [ ] **Duplicate / prefix-redundant indexes** (an index `{a:1}` is redundant if `{a:1, b:1}` exists, unless it's unique/partial/TTL):
  ```javascript
  db.orders.getIndexes().map(i => JSON.stringify(i.key))
  ```
- [ ] **Index size vs cache** (indexes bigger than the cache = thrashing):
  ```javascript
  db.stats().indexSize / db.serverStatus().wiredTiger.cache["maximum bytes configured"]
  ```
- [ ] **Reclaimable disk space** after big deletes (8.0+ dry run):
  ```javascript
  db.runCommand({ compact: "<collection>", dryRun: true })
  ```
- [ ] **Collections with no TTL that should expire** (logs, sessions, events):
  ```javascript
  db.getCollectionNames().filter(c => !db[c].getIndexes().some(i => i.expireAfterSeconds !== undefined))
  ```
- [ ] **Largest collections and their compressor**:
  ```javascript
  db.getCollectionNames().map(c => ({ c, gb: db[c].stats().storageSize/2**30, cfg: (db[c].stats().wiredTiger||{}).creationString?.match(/block_compressor=\w+/)?.[0] })).sort((a,b)=>b.gb-a.gb).slice(0,10)
  ```
- [ ] **Idle connections** (pools far too big):
  ```javascript
  const k = db.serverStatus().connections; ({ current: k.current, active: k.active, idlePct: (100*(k.current-k.active)/k.current).toFixed(0) })
  ```
- [ ] **Connections by app** (find the over-pooled service):
  ```javascript
  db.getSiblingDB("admin").aggregate([{ $currentOp: { allUsers: true, idleConnections: true } }, { $group: { _id: "$appName", n: { $sum: 1 } } }, { $sort: { n: -1 } }])
  ```
- [ ] **Low CPU at peak** (Atlas metrics or): `mpstat 60 60` during the busiest hour.
- [ ] **Cache over-sized** (cache mostly empty, no page reads):
  ```javascript
  const c = db.serverStatus().wiredTiger.cache; [c["bytes currently in the cache"]/c["maximum bytes configured"], c["pages read into cache"]]
  ```
- [ ] **Oplog far larger than needed** (window in hours):
  ```javascript
  rs.printReplicationInfo()   // "log length start to end"
  ```
- [ ] **Non-prod Atlas clusters running 24×7**: `atlas clusters list --projectId <projectId> --output json` and check which are paused.
- [ ] **Profiler left on** (`all` level wastes I/O):
  ```javascript
  db.adminCommand({ listDatabases: 1, nameOnly: true }).databases.forEach(d => { const p = db.getSiblingDB(d.name).getProfilingStatus(); if (p.was > 0) print(d.name, JSON.stringify(p)) })
  ```
- [ ] **Scatter-gather queries on sharded clusters** (shard key not in filter): check slow log entries with many `nShards`, or `explain` showing all shards.
- [ ] **Backup retention longer than policy** (Atlas backup policy / PBM `pbm list`).

**Official docs:** [Atlas auto-scaling](https://www.mongodb.com/docs/atlas/cluster-autoscaling/) · [Compute auto-scaling on Atlas Core](https://www.mongodb.com/docs/atlas/cluster-autoscaling-compute-core/) · [Pause, resume, terminate](https://www.mongodb.com/docs/atlas/pause-terminate-cluster/) · [Intelligent Workload Management](https://www.mongodb.com/docs/atlas/intelligent-workload-management/) · [Online Archive](https://www.mongodb.com/docs/atlas/online-archive/overview/) · [Atlas cluster sizing](https://www.mongodb.com/docs/atlas/sizing-tier-selection/) · [compact](https://www.mongodb.com/docs/manual/reference/command/compact/) · [Operation rejection filters](https://www.mongodb.com/docs/manual/tutorial/operation-rejection-filters/) · [Atlas pricing](https://www.mongodb.com/pricing)

---

## I. Security & Access Management

### I.1 Authentication methods

| Method | Use | Label |
|---|---|---|
| SCRAM-SHA-256 (default) / SCRAM-SHA-1 | Username + password users | Native |
| x.509 certificates | Clients and cluster members (`clusterAuthMode: x509`) | Native |
| keyFile | Shared-secret auth between replica set / sharded members | Native |
| LDAP proxy auth and LDAP authorization | Corporate directory | Native (paid edition / license); **deprecated since 8.0**, to be removed in a future release |
| Kerberos (GSSAPI) | AD / Kerberos environments | Native (paid edition / license) |
| OpenID Connect (OIDC) / workload identity federation | SSO for humans and workloads (7.0+) | Native (paid edition / license); Atlas |
| `MONGODB-AWS` (IAM roles/users) | AWS workloads without passwords | Managed-service only (Atlas) |
| Atlas UI / API access | Org/project roles, SSO, API keys / service accounts | Managed-service only |

### I.2 Authorization (RBAC)

Built-in roles: `read`, `readWrite`, `dbAdmin`, `dbOwner`, `userAdmin`, `clusterMonitor`, `clusterManager`, `hostManager`, `backup`, `restore`, `readAnyDatabase`, `readWriteAnyDatabase`, `userAdminAnyDatabase`, `root`, and `directShardOperations` (8.0+, for direct shard access). Custom roles grant actions on a database or **specific collection**.

Least-privilege example: an app that reads/writes two collections, a read-only reporting user, and a monitoring user.

```javascript
use admin
db.createRole({
  role: "ordersApp",
  privileges: [
    { resource: { db: "shop", collection: "orders" },   actions: ["find", "insert", "update", "remove"] },
    { resource: { db: "shop", collection: "customers" }, actions: ["find", "update"] }
  ],
  roles: []
})
db.createUser({ user: "orders_api", pwd: passwordPrompt(), roles: [ { role: "ordersApp", db: "admin" } ],
                mechanisms: ["SCRAM-SHA-256"] })
db.createUser({ user: "reporting", pwd: passwordPrompt(), roles: [ { role: "read", db: "shop" } ] })
db.createUser({ user: "metrics", pwd: passwordPrompt(), roles: [ { role: "clusterMonitor", db: "admin" }, { role: "read", db: "local" } ] })

// Audit who has what
db.getUsers({ showPrivileges: false })
db.getRoles({ showPrivileges: true, showBuiltinRoles: false })
```

Avoid giving apps `dbOwner`, `readWriteAnyDatabase` or `root`. Create one user per service so connection counts and audit trails are attributable.

### I.3 Encryption in transit (TLS)

```yaml
# mongod.conf — TLS for clients and members, x.509 between members
net:
  tls:
    mode: requireTLS
    certificateKeyFile: /etc/mongo/tls/server.pem      # cert + key
    CAFile: /etc/mongo/tls/ca.pem
    disabledProtocols: TLS1_0,TLS1_1
    allowConnectionsWithoutCertificates: true          # clients use SCRAM; members use x.509
security:
  authorization: enabled
  clusterAuthMode: x509
```

Rolling migration to TLS on a live set: `allowTLS` → `preferTLS` → `requireTLS`, one member at a time (and the same for `clusterAuthMode` `keyFile` → `sendKeyFile` → `sendX509` → `x509`). Client URI: `tls=true` (Atlas requires TLS always).

> ⚠️ Danger: `tlsAllowInvalidCertificates=true`, `tlsAllowInvalidHostnames=true` or `tlsInsecure=true` in a client URI disables certificate validation and allows man-in-the-middle attacks. Use only in throwaway dev.

### I.4 Encryption at rest

| Option | How | Label |
|---|---|---|
| WiredTiger encrypted storage engine | `security.enableEncryption: true` with a **KMIP** server (`security.kmip.*`) or a local keyfile (testing only); AES256-CBC default (`AES256-GCM` option); per-database keys | Native (paid edition / license) |
| Disk / volume encryption | LUKS/dm-crypt, cloud volume encryption (EBS, Azure Disk, GCP PD) | External (OS/cloud) — the Community option |
| Atlas | Always encrypted at rest by the cloud provider; optional **Customer Key Management** (AWS KMS, Azure Key Vault, Google Cloud KMS) | Managed-service only |
| Atlas Infinite | Data encrypted before leaving the compute node; CMK/BYOK supported | Managed-service only (preview) |
| Client-Side Field Level Encryption (CSFLE) | Driver encrypts fields before sending. **Explicit** encryption works with Community; **automatic** encryption needs Enterprise or Atlas | Native / Native (paid edition / license) |
| Queryable Encryption | Encrypted fields stay queryable: equality (GA 7.0), range (GA 8.0), prefix/suffix/substring (GA 9.0). Automatic mode needs Enterprise or Atlas. `mongocryptd` is deprecated in 9.0; use the Automatic Encryption Shared Library | Native / Native (paid edition / license) |
| Audit log encryption | `auditLog` KMIP key or local key file (5.3+/6.0+) | Native (paid edition / license) |

```yaml
# Enterprise: encrypted storage with KMIP
security:
  enableEncryption: true
  kmip:
    serverName: kmip.internal
    port: 5696
    clientCertificateFile: /etc/mongo/kmip/client.pem
    serverCAFile: /etc/mongo/kmip/ca.pem
```

### I.5 Secret management

- Store keyFile contents, TLS private keys and user passwords in a secrets manager (HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, GCP Secret Manager); render them to files with restrictive permissions at deploy time.
- **HashiCorp Vault database secrets engine** has a MongoDB plugin that creates short-lived users on demand, and a MongoDB Atlas plugin for Atlas database users. External tool (OSS / commercial depending on Vault edition).
- Prefer OIDC / workload identity or `MONGODB-AWS` (Atlas) over static passwords where available.
- Never put credentials in the connection string committed to source control; read the URI from the environment or a secret mount.

### I.6 Network restrictions

| Control | Self-managed | Atlas |
|---|---|---|
| Listen address | `net.bindIp` private IPs only | n/a |
| Firewall / security groups | Allow 27017–27019 only from app subnets and members | IP Access List (project-level) |
| Private connectivity | VPC design | Private endpoints (AWS PrivateLink, Azure Private Link, GCP Private Service Connect), VPC/VNet peering |
| Disable server-side JS | `security.javascriptEnabled: false` | Advanced configuration option |

### I.7 Audit logging

`auditLog` (Native (paid edition / license); Atlas M10+ as Managed-service only). Filter to what you need; JSON to file costs more than BSON. 8.0 adds the OCSF schema option; 7.1 added runtime audit configuration via the `auditConfig` cluster parameter.

```yaml
auditLog:
  destination: file
  format: BSON
  path: /var/log/mongodb/audit.bson
  filter: '{ atype: { $in: ["authenticate", "createUser", "dropUser", "grantRolesToUser", "dropCollection", "dropDatabase", "shutdown"] } }'
setParameter:
  auditAuthorizationSuccess: false     # true logs every authorized CRUD op: big performance and volume cost
```

### I.8 Data masking, row-level and column-level security

MongoDB has **no native dynamic data masking or row-level security policies**. Patterns:

| Need | Pattern | Label |
|---|---|---|
| Column-level | Collection-level privileges; read-only **views** that `$project` out sensitive fields, with users granted only the view | Native |
| Row-level | Views that filter by the caller's roles using the `$$USER_ROLES` system variable (7.0+), plus privileges only on the view | Native |
| Masking | Views with `$set`/`$concat` to mask (e.g. last 4 digits); or CSFLE/Queryable Encryption so the server never sees plaintext | Native / paid for automatic encryption |
| Log redaction | `security.redactClientLogData: true` keeps document values out of logs | Native (paid edition / license) |

```javascript
// Row-level-like view: rows tagged with an allowed role
db.createView("orders_for_role", "orders", [
  { $match: { $expr: { $in: ["$visibleToRole", "$$USER_ROLES.role"] } } },
  { $project: { cardNumber: 0 } }                         // column-level hide
])
```

### I.9 Backup encryption

`mongodump` output is plain BSON; encrypt it at rest in the destination (S3 SSE-KMS, encrypted volumes) and in transit (TLS). With the Enterprise encrypted storage engine, file-system snapshots are encrypted. Atlas backups are encrypted, and use your key if Customer Key Management is on. PBM supports server-side encryption options of the object store.

> ⚠️ Danger: running without `security.authorization: enabled` (the default is `disabled`) on any network-reachable host. Also check after upgrades to 9.0.0 / 8.0.30 / 7.0.41: mis-cased `authorization: Enabled` that older builds silently ignored now fails startup, which is good, but it means those older nodes had been running **without** auth.

**Official docs:** [Security checklist](https://www.mongodb.com/docs/manual/administration/security-checklist/) · [Authentication](https://www.mongodb.com/docs/manual/core/authentication/) · [Built-in roles](https://www.mongodb.com/docs/manual/reference/built-in-roles/) · [TLS](https://www.mongodb.com/docs/manual/core/security-transport-encryption/) · [Encryption at rest](https://www.mongodb.com/docs/manual/core/security-encryption-at-rest/) · [Queryable Encryption](https://www.mongodb.com/docs/manual/core/queryable-encryption/) · [CSFLE](https://www.mongodb.com/docs/manual/core/csfle/) · [Auditing](https://www.mongodb.com/docs/manual/core/auditing/) · [Atlas security](https://www.mongodb.com/docs/atlas/setup-cluster-security/)

---

## J. Monitoring & Observability

### J.1 Built-in sources

| Source | What it gives | Where |
|---|---|---|
| `db.serverStatus()` | Everything: connections, opcounters, WiredTiger cache, queues, network, memory (tcmalloc), repl, metrics.* | Native |
| `db.currentOp()` / `$currentOp` | Running and idle operations, waits, `appName`, `queryShapeHash` | Native |
| `db.adminCommand({ top: 1 })` / `mongotop` | Time spent per collection (read/write) | Native |
| `mongostat` | Per-second ops, cache %, queues, connections | Native (Database Tools) |
| `rs.status()`, `rs.printReplicationInfo()`, `rs.printSecondaryReplicationInfo()` | Member states, lag, oplog window | Native |
| `db.stats()`, `$collStats`, `$indexStats` | Sizes, index usage | Native |
| Slow-query log and profiler | Slow operations with plan summary | Native |
| FTDC (`diagnostic.data`) | High-resolution metrics archive for Support (and some tools) | Native |
| `sh.status()`, `config.changelog`, `balancerStatus` | Sharding health, migrations | Native |
| `$queryStats` | Aggregated per-query-shape statistics (9.0: sampled by default for reads and writes) | Managed-service only (enabled on Atlas M10+) |
| Atlas Metrics, Real-Time Performance Panel, Query Insights, Performance Advisor, alerts | Managed dashboards | Managed-service only |

### J.2 Key metrics and what "bad" looks like

| Area | Metric | Bad looks like (investigation trigger) |
|---|---|---|
| Connections | `connections.current` vs limit; `connections.rejected` | > 80% of limit; any rejections |
| Throughput | `opcounters.*` per second | Sudden drops (stall) or unexplained spikes (retry storm) |
| Latency | `opLatencies.reads/writes/commands` (`latency`/`ops` = avg µs) | p50/p99 rising vs baseline |
| Queues | `queues.execution` (8.0+) queued; `globalLock.currentQueue` | Persistently > 0 |
| Cache | used %, dirty %, application-thread evictions | ~95% used with app evictions; dirty > 5–10% sustained |
| Disk | I/O latency, `%util`, free space | > 5–10 ms SSD latency; > 80% full |
| Replication | Lag per secondary; oplog window | Lag > few seconds sustained; window < 24 h |
| Elections | `rs.status()` term changes; log "Starting an election" | Elections without planned maintenance |
| Query efficiency | `metrics.queryExecutor.scanned` / `scannedObjects` vs `metrics.document.returned` | Scanned/returned ratio ≫ 10 |
| Cursors | `metrics.cursor.open.total`, `timedOut` | Growing open cursors; timeouts (leaks) |
| Transactions | `transactions.currentOpen`, `totalAborted` | Abort rate rising |
| Memory | `tcmalloc` heap, RSS vs RAM | RSS approaching RAM (OOM risk) |
| Sharding | Balancer errors, jumbo chunks, data imbalance | Failed migrations; one shard much bigger |
| TTL | `metrics.ttl.deletedDocuments`, `passes` | TTL falling behind (expired docs still present) |

### J.3 Integrations

| Tool | What | Label |
|---|---|---|
| **Percona MongoDB Exporter** (`percona/mongodb_exporter`) | Prometheus exporter for `mongod`/`mongos`, replica set and sharding metrics | External tool (OSS, Apache 2.0) |
| Percona Monitoring and Management (PMM) | Prometheus/Grafana-based stack with MongoDB dashboards and query analytics | External tool (OSS) |
| Grafana dashboards | No official MongoDB-published dashboard ID; PMM's dashboards and community dashboards for the Percona exporter exist ⚠️ VERIFY a specific dashboard ID before standardising on it | External tool (OSS) |
| Atlas Prometheus integration | Atlas exposes a Prometheus discovery/scrape endpoint for cluster metrics (M10+) | Managed-service only |
| Ops Manager / Cloud Manager | Monitoring, alerts, automation, backup; Ops Manager can expose metrics to Prometheus | Native (paid edition / license) / managed |
| OpenTelemetry Collector | `mongodb` receiver (server metrics) and `mongodbatlas` receiver (Atlas API) in `opentelemetry-collector-contrib` | External tool (OSS) |
| Driver telemetry | Command monitoring and connection-pool (CMAP) events in all drivers; some drivers emit OpenTelemetry spans ⚠️ VERIFY per driver | Native |
| Datadog | MongoDB integration (agent check) and MongoDB Atlas integration; Database Monitoring support | External tool (commercial) |
| New Relic | MongoDB on-host integration and Atlas integration | External tool (commercial) |
| Cloud native | Atlas metrics/alerts (Atlas); for self-managed on cloud, CloudWatch / Azure Monitor / Cloud Monitoring via agents | Managed / External |

```bash
# Percona exporter, connecting with a clusterMonitor user
mongodb_exporter --mongodb.uri="mongodb://metrics:<password>@127.0.0.1:27017/admin" --collect-all --web.listen-address=":9216"
```

### J.4 Top 15 monitoring queries / commands

```javascript
// 1. One-screen health: connections, ops, queues
(() => { const s = db.serverStatus(); return { conns: s.connections, ops: s.opcounters, queues: s.queues?.execution } })()

// 2. WiredTiger cache used/dirty %
(() => { const c = db.serverStatus().wiredTiger.cache, m = c["maximum bytes configured"];
  return { used: (100*c["bytes currently in the cache"]/m).toFixed(1), dirty: (100*c["tracked dirty bytes in the cache"]/m).toFixed(1) } })()

// 3. Average latency per op type (microseconds)
(() => { const l = db.serverStatus().opLatencies; return Object.fromEntries(Object.entries(l).map(([k,v]) => [k, v.ops ? Math.round(v.latency/v.ops) : 0])) })()

// 4. Long-running operations
db.currentOp({ active: true, secs_running: { $gte: 3 } }).inprog.map(o => ({ opid: o.opid, secs: o.secs_running, ns: o.ns, op: o.op, app: o.appName, plan: o.planSummary }))

// 5. Connections by app
db.getSiblingDB("admin").aggregate([{ $currentOp: { allUsers: true, idleConnections: true } }, { $group: { _id: "$appName", n: { $sum: 1 } } }, { $sort: { n: -1 } }])

// 6. Replication lag per secondary
rs.printSecondaryReplicationInfo()

// 7. Oplog window (hours of history)
rs.printReplicationInfo()

// 8. Member states
rs.status().members.map(m => [m.name, m.stateStr, m.health, m.syncSourceHost])

// 9. Busiest collections (cumulative time since start, microseconds)
Object.entries(db.adminCommand({ top: 1 }).totals).filter(([k]) => k !== "note").map(([ns, t]) => [ns, t.total.time]).sort((a,b) => b[1]-a[1]).slice(0,10)

// 10. Index usage for a collection
db.orders.aggregate([{ $indexStats: {} }, { $project: { name: 1, ops: "$accesses.ops", since: "$accesses.since" } }])

// 11. Collection and index sizes
db.orders.aggregate([{ $collStats: { storageStats: {} } }, { $project: { size: "$storageStats.size", storage: "$storageStats.storageSize", indexes: "$storageStats.totalIndexSize" } }])

// 12. Scan efficiency (scanned docs per returned doc)
(() => { const m = db.serverStatus().metrics; return (m.queryExecutor.scannedObjects / Math.max(1, m.document.returned)).toFixed(2) })()

// 13. Open / timed-out cursors
db.serverStatus().metrics.cursor

// 14. Sharding: balancer and distribution
sh.status(); db.adminCommand({ balancerStatus: 1 })

// 15. Startup / config warnings and recent errors
db.adminCommand({ getLog: "startupWarnings" }); db.adminCommand({ getLog: "global" }).log.slice(-20)
```

```bash
mongostat --uri="mongodb://metrics:<password>@127.0.0.1:27017/?authSource=admin" 5      # every 5 s
mongotop  --uri="mongodb://metrics:<password>@127.0.0.1:27017/?authSource=admin" 15
```

**Official docs:** [Monitoring for MongoDB](https://www.mongodb.com/docs/manual/administration/monitoring/) · [serverStatus](https://www.mongodb.com/docs/manual/reference/command/serverstatus/) · [$currentOp](https://www.mongodb.com/docs/manual/reference/operator/aggregation/currentop/) · [mongostat](https://www.mongodb.com/docs/database-tools/mongostat/) · [Log messages](https://www.mongodb.com/docs/manual/reference/log-messages/) · [$queryStats](https://www.mongodb.com/docs/manual/reference/operator/aggregation/querystats/) · [Atlas monitoring](https://www.mongodb.com/docs/atlas/monitoring-alerts/) · [Atlas Prometheus integration](https://www.mongodb.com/docs/atlas/tutorial/prometheus-integration/) · [Percona MongoDB exporter](https://github.com/percona/mongodb_exporter)

---

## K. Maintenance & Administration

### K.1 Backup and restore commands

See G.7 for the method comparison. Common commands:

```bash
# Logical backup of one database, compressed archive
mongodump --uri="mongodb://<user>:<password>@<host>:27017/?authSource=admin&readPreference=secondary" \
          --db=shop --gzip --archive=/backup/shop-$(date +%F).gz

# Restore into a different database name
mongorestore --uri="mongodb://<user>:<password>@<host>:27017/?authSource=admin" \
             --gzip --archive=/backup/shop-2026-12-10.gz --nsFrom='shop.*' --nsTo='shop_restore.*'

# File-system snapshot of a secondary (journal on the same volume makes fsyncLock optional, but it's the safe default)
mongosh --eval 'db.fsyncLock()'
#   ... take EBS/LVM snapshot of the dbPath volume ...
mongosh --eval 'db.fsyncUnlock()'

# Sharded cluster (7.1+): lock all shards from mongos, snapshot every shard + config server, unlock
mongosh "mongodb://<mongos>:27017" --eval 'sh.stopBalancer(); db.adminCommand({ fsync: 1, lock: true })'
#   ... snapshots ...
mongosh "mongodb://<mongos>:27017" --eval 'db.adminCommand({ fsyncUnlock: 1 }); sh.startBalancer()'

# Percona Backup for MongoDB
pbm backup --type=physical
pbm list
pbm restore <backup_name>
```

### K.2 Migration tools

| Tool | Purpose | Label |
|---|---|---|
| `mongosync` (Cluster-to-Cluster Sync) | Continuous one-way sync between clusters for one-time migrations and major-version jumps (not for DR) | Native tool (licence: LICENSE file in the download) |
| Atlas Live Migration | Migrate self-managed or other Atlas clusters into Atlas | Managed-service only |
| `mongodump`/`mongorestore`, `mongoexport`/`mongoimport` | Offline / small migrations, JSON/CSV exchange | Native |
| MongoDB Relational Migrator | Map and migrate relational schemas (Oracle, SQL Server, PostgreSQL, MySQL...) to MongoDB | Native tool (free) |
| MongoDB Kafka Connector | Source (change streams) and sink connector | Native (Apache 2.0) |
| Debezium MongoDB connector | CDC from change streams to Kafka | External tool (OSS) |
| MongoDB Spark Connector (10.x) | Batch and streaming read/write for Spark | Native (Apache 2.0) |

### K.3 Schema-migration tooling

MongoDB has optional schema validation (`$jsonSchema` validators), so "migrations" are usually index changes, validators and data back-fills.

| Tool | Stack | Label |
|---|---|---|
| `migrate-mongo` | Node.js | External tool (OSS) |
| Mongock | Java / Spring | External tool (OSS; commercial tier exists) |
| Liquibase MongoDB extension | JVM / CLI | External tool (OSS) |
| `golang-migrate` (mongodb driver) | Go / CLI | External tool (OSS) |
| Flyway MongoDB support | JVM / CLI | External tool ⚠️ VERIFY current support level |

Pattern for safe changes: (1) deploy code that reads old and new shapes; (2) back-fill in batches with `bulkWrite` and a throttle; (3) add or tighten the validator with `validationAction: "warn"` first, then `"error"`; (4) remove old-shape support.

```javascript
db.runCommand({ collMod: "payments", validator: { $jsonSchema: { bsonType: "object", required: ["amount","currency"] } },
                validationLevel: "moderate", validationAction: "warn" })
```

### K.4 Index and statistics maintenance

- No statistics to refresh (F.11). Review `$indexStats` monthly; hide (`hideIndex`) before dropping; drop after a full cycle.
- Rebuilding indexes is rarely needed. `reIndex` is deprecated since 6.0, and on MongoDB 5.0+ it can only run on standalone instances; use drop + create (or resync a member) if an index is suspected corrupt, after `validate`.
- `db.<coll>.validate({ full: true })` checks structures (heavy; run on a secondary or off-peak).

### K.5 Cleanup, archival and compaction

```javascript
// How much would compact reclaim? (8.0+)
db.runCommand({ compact: "events", dryRun: true })
// Compact one collection (blocking behaviour depends on version; run on secondaries first, then step down the primary)
db.runCommand({ compact: "events", freeSpaceTargetMB: 1024 })
// Background compaction for the whole node (8.0+); stop with { autoCompact: false }
db.runCommand({ autoCompact: true, freeSpaceTargetMB: 1024, runOnce: true })
// Batched archival delete (avoid one giant deleteMany during peak)
let n; do { const ids = db.events.find({ ts: { $lt: ISODate("2026-01-01") } }, { _id: 1 }).limit(5000).toArray().map(d => d._id);
  n = ids.length ? db.events.deleteMany({ _id: { $in: ids } }).deletedCount : 0; sleep(200) } while (n > 0)
```

### K.6 Health-check script

```bash
#!/usr/bin/env bash
# mongo-health.sh — quick health check. Usage: MONGODB_URI='mongodb://metrics:<password>@host:27017/?authSource=admin' ./mongo-health.sh
set -euo pipefail
mongosh "$MONGODB_URI" --quiet --eval '
const s = db.serverStatus();
const c = s.wiredTiger.cache, max = c["maximum bytes configured"];
const out = {
  host: s.host, version: s.version, uptimeH: (s.uptime/3600).toFixed(1),
  conns: `${s.connections.current}/${s.connections.current + s.connections.available} (rejected ${s.connections.rejected ?? "n/a"})`,
  cacheUsedPct: (100*c["bytes currently in the cache"]/max).toFixed(1),
  cacheDirtyPct: (100*c["tracked dirty bytes in the cache"]/max).toFixed(1),
  appThreadEvictions: c["pages evicted by application threads"],
  queued: s.queues?.execution ?? s.globalLock?.currentQueue,
};
try {
  const rs = db.adminCommand({ replSetGetStatus: 1 });
  const p = rs.members.find(m => m.stateStr === "PRIMARY");
  out.members = rs.members.map(m => `${m.name}:${m.stateStr}:${p && m.optimeDate ? (p.optimeDate - m.optimeDate)/1000 : "?"}s`);
} catch (e) { out.members = "not a replica set" }
out.startupWarnings = db.adminCommand({ getLog: "startupWarnings" }).totalLinesWritten;
printjson(out);
'
```

### K.7 Upgrade paths

| Upgrade | Path | Notes |
|---|---|---|
| Patch (8.0.x → 8.0.y) | Rolling: secondaries one at a time, `rs.stepDown()`, then old primary | No FCV change. Do it regularly. |
| Major (7.0 → 8.0 → 9.0) | One major at a time. Upgrade binaries rolling, run a soak period, then `setFeatureCompatibilityVersion` | Read the compatibility-changes page first; drivers must support the target. |
| Minor releases (8.1–8.3) | Atlas / Enterprise only; before 9.0 you couldn't skip minors | From 9.0 self-managed gets the annual x.5 Feature Update release instead. |
| Sharded cluster order | Disable balancer → config servers → shards → `mongos` → enable balancer → FCV | Follow the release's sharded upgrade page exactly. |
| Downgrade | Only to the immediately previous version, and only if FCV wasn't raised (or was pinned) | Plan rollback before raising FCV. |

```javascript
db.adminCommand({ getParameter: 1, featureCompatibilityVersion: 1 })
db.adminCommand({ setFeatureCompatibilityVersion: "9.0", confirm: true })   // 7.0+ requires confirm: true
```

### K.8 Patching and OS work

Rolling restarts: patch one secondary, wait for `SECONDARY` and lag ~0, repeat; then `rs.stepDown()` and patch the old primary. Keep driver `retryWrites`/`retryReads` on so apps ride through the step-down.

### K.9 Replication health checks

```javascript
rs.status().members.forEach(m => print(m.name, m.stateStr, m.health, m.lastHeartbeatMessage || ""))
rs.printSecondaryReplicationInfo()
rs.printReplicationInfo()
db.adminCommand({ replSetGetStatus: 1 }).optimes        // lastCommittedOpTime vs appliedOpTime: majority commit point moving?
```

### K.10 Maintenance schedule

| Frequency | Task |
|---|---|
| Daily | Check alerts; replication lag and oplog window; disk free %; backup job success; slow-query top 10; connection count vs limit. |
| Weekly | Review new query shapes and Performance Advisor/explain for regressions; check balancer and failed migrations; patch-level review; verify a restore of last night's backup to a scratch environment (automated). |
| Monthly | `$indexStats` review (hide/drop unused); storage growth and compaction candidates (`compact` dry run); right-sizing review (H.3); user/role audit; certificate expiry (`tlsX509ExpirationWarningThresholdDays`); Waste Hunt (H.11). |
| Quarterly | DR drill (failover + restore); upgrade planning; capacity forecast; review Atlas auto-scaling history and min/max bounds. |

**Official docs:** [Backup and restore tools](https://www.mongodb.com/docs/database-tools/) · [fsync](https://www.mongodb.com/docs/manual/reference/command/fsync/) · [compact](https://www.mongodb.com/docs/manual/reference/command/compact/) · [autoCompact](https://www.mongodb.com/docs/manual/reference/command/autocompact/) · [Schema validation](https://www.mongodb.com/docs/manual/core/schema-validation/) · [Upgrade procedures (release notes)](https://www.mongodb.com/docs/manual/release-notes/) · [setFeatureCompatibilityVersion](https://www.mongodb.com/docs/manual/reference/command/setfeaturecompatibilityversion/) · [Cluster-to-Cluster Sync](https://www.mongodb.com/docs/cluster-to-cluster-sync/current/) · [Percona Backup for MongoDB](https://docs.percona.com/percona-backup-mongodb/)

---

## L. Extensions, Plugins & Ecosystem

MongoDB has **no in-server extension mechanism** like PostgreSQL extensions. The ecosystem is drivers, companion processes, tools and services.

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| MongoDB Community Server | server | The database | Packages / Docker | SSPL v1 | — | MongoDB, Inc. |
| MongoDB Enterprise Advanced | server + tools | Adds in-memory engine, encryption at rest (KMIP), auditing, LDAP/Kerberos/OIDC, automatic CSFLE/QE, log redaction, FIPS, Ops Manager, support | Licensed packages | Commercial | Same versions as Community | MongoDB, Inc. |
| `mongot` (MongoDB Search & Vector Search) | companion process | Full-text and vector search | Atlas, or self-managed binary / MCK | SSPL (self-managed) | self-managed ⚠️ VERIFY minimum server version | MongoDB, Inc. |
| `mongosh` | tool | Shell | Package / binary | Apache 2.0 | All supported servers | MongoDB, Inc. |
| MongoDB Database Tools | tool | dump/restore/import/export/stat/top | Package | Apache 2.0 | All supported servers | MongoDB, Inc. |
| MongoDB Compass | tool | GUI, explain visualiser, schema analysis | Desktop installer | SSPL | All supported servers | MongoDB, Inc. |
| Atlas CLI | tool | Manage Atlas and local Atlas deployments | Package / brew | Apache 2.0 | Atlas | MongoDB, Inc. |
| Official drivers (Java, Node.js, Python, Go, C#, C/C++, Rust, PHP, Ruby, Kotlin, Swift, Scala) | driver | Client access with pooling | Package managers | Apache 2.0 | Check the driver compatibility matrix | MongoDB, Inc. |
| MongoDB Controllers for Kubernetes (MCK) | operator | K8s deployments (Community, Enterprise, Search) | Helm | Apache 2.0 | Supported K8s versions per release | MongoDB, Inc. |
| Ops Manager / Cloud Manager | tool | Automation, monitoring, backup | Self-hosted / SaaS | Commercial | Enterprise | MongoDB, Inc. |
| `mongosync` | tool | Cluster-to-cluster sync | Binary | LICENSE file shipped in the download | Check the supported source/target version pairs in the mongosync docs | MongoDB, Inc. |
| Relational Migrator | tool | RDBMS → MongoDB migration | Desktop / server | Free (proprietary) | — | MongoDB, Inc. |
| MongoDB Kafka Connector | connector | Kafka source/sink | Confluent Hub / Maven | Apache 2.0 | Kafka Connect | MongoDB, Inc. |
| MongoDB Spark Connector 10.x | connector | Spark batch/streaming | Maven | Apache 2.0 | Spark 3.x | MongoDB, Inc. |
| Percona Server for MongoDB | server (drop-in) | Community-compatible build with hot backup, audit, LDAP, KMIP/Vault encryption, in-memory engine at no licence cost | Packages / Docker | SSPL | Tracks MongoDB major versions | Percona |
| Percona Backup for MongoDB (PBM) | tool | Logical/physical backups, PITR | Packages | Apache 2.0 | Community, PSMDB (physical, incremental and snapshot-based backups need PSMDB; current PBM needs PSMDB 7.0+ for physical) | Percona |
| Percona Operator for MongoDB | operator | K8s with PBM | Helm / manifests | Apache 2.0 | PSMDB | Percona |
| Percona MongoDB Exporter | exporter | Prometheus metrics | Binary / Docker | Apache 2.0 | — | Percona |
| PMM | monitoring | Dashboards + query analytics | Docker | AGPL-3.0 | — | Percona |
| Debezium MongoDB connector | CDC | Change streams → Kafka | Kafka Connect plugin | Apache 2.0 | Replica sets / sharded | Debezium (Red Hat sponsored) |
| Mongoose | ODM | Node.js schema/models | npm | MIT | — | Community |
| Spring Data MongoDB | ODM | Java/Spring repositories | Maven | Apache 2.0 | — | Spring (Broadcom) |
| Beanie / MongoEngine | ODM | Python ODMs | pip | Apache 2.0 / MIT | — | Community |
| migrate-mongo, Mongock, Liquibase MongoDB ext. | migration | Schema/data migrations | npm / Maven | MIT / Apache 2.0 | — | Community / vendors |
| Studio 3T | GUI | IDE for MongoDB (SQL query, migration) | Desktop | Commercial | — | 3T Software Labs |

Removed or retired (don't start new work on these): MMAPv1 engine (removed 4.2); Atlas Device SDKs (end of life and removed September 30, 2025); Atlas Device Sync (deprecated); Atlas Data API and HTTPS endpoints (deprecated ⚠️ VERIFY end-of-life date); Atlas Serverless instances (replaced by Flex); Atlas Data Lake (deprecated in favour of Data Federation ⚠️ VERIFY); hedged reads (removed 8.1); index filters (deprecated 8.0); `mongocryptd` (deprecated 9.0); LDAP (deprecated 8.0); map-reduce (deprecated 5.0); Motor async driver (deprecated May 14, 2025 in favour of PyMongo Async; end of life May 14, 2026; critical bug fixes until May 14, 2027).

**Official docs:** [Drivers](https://www.mongodb.com/docs/drivers/) · [Compatibility tables](https://www.mongodb.com/docs/drivers/compatibility/) · [Tools](https://www.mongodb.com/docs/tools-and-connectors/) · [Kafka Connector](https://www.mongodb.com/docs/kafka-connector/current/) · [Spark Connector](https://www.mongodb.com/docs/spark-connector/current/) · [MongoDB Search self-managed](https://www.mongodb.com/docs/search/self-managed/current/) · [Percona Server for MongoDB](https://docs.percona.com/percona-server-for-mongodb/) · [Debezium MongoDB connector](https://debezium.io/documentation/reference/stable/connectors/mongodb.html)

---

## M. Workload Profiles (Production-Ready Configurations)

> These are **starting points to validate with load testing**, not optimal values. Hardware numbers are assumptions so the arithmetic is visible; change them to match yours. All profiles assume MongoDB 8.0 or 9.0 on Linux with XFS, THP enabled per the 8.0+ guidance, and TLS + auth on (except local dev). Each profile lists only what changes from the previous one.

### M.1 Local development

**Assumptions:** laptop, 4–8 vCPU, 16 GB RAM shared with IDE and browser; data < 5 GB; 1–5 connections; Docker or Atlas local.

```yaml
# mongod.conf — local dev: single-node replica set (enables transactions and change streams)
net:
  port: 27017
  bindIp: 127.0.0.1
storage:
  dbPath: /data/db
  wiredTiger:
    engineConfig:
      cacheSizeGB: 1
replication:
  replSetName: rs0
  oplogSizeMB: 1024
operationProfiling:
  mode: slowOp
  slowOpThresholdMs: 20          # surface slow queries early
security:
  authorization: enabled         # practise like prod; use a local admin user
setParameter:
  notablescan: false             # set true temporarily in CI to catch unindexed queries
```

Why: a single-node replica set behaves like prod for transactions/change streams; a fixed 1 GB cache leaves the laptop usable; a low `slowms` catches bad queries before they ship. Trade-off: not representative for performance numbers. Atlas alternative: Free cluster or `atlas deployments setup --type local`.

### M.2 Small production

**Assumptions:** 3 members (PSS) across 3 AZs, each 2–4 vCPU, 8 GB RAM, 100–200 GB SSD (~3,000 IOPS); data 20–50 GB, working set < 3 GB; up to ~300 connections; one app with 4–6 instances.

```yaml
# mongod.conf — small production (each member)
net:
  port: 27017
  bindIp: 127.0.0.1,<private-ip>
  maxIncomingConnections: 1000
  tls:
    mode: requireTLS
    certificateKeyFile: /etc/mongo/tls/server.pem
    CAFile: /etc/mongo/tls/ca.pem
storage:
  dbPath: /var/lib/mongo
  # cache: default = 0.5 x (8 - 1) = 3.5 GB
replication:
  replSetName: rs0
  oplogSizeMB: 10240             # used only at creation; aim for >= 48 h window
security:
  authorization: enabled
  clusterAuthMode: x509
  javascriptEnabled: false
operationProfiling:
  mode: off
  slowOpThresholdMs: 100
systemLog:
  destination: file
  path: /var/log/mongodb/mongod.log
  logAppend: true
  logRotate: reopen
processManagement:
  timeZoneInfo: /usr/share/zoneinfo
```

App URI: `maxPoolSize=20&minPoolSize=0&maxIdleTimeMS=240000&retryWrites=true&w=majority&appName=<service>`.
What changed vs dev: three data-bearing members for HA, TLS and x.509 member auth, explicit connection ceiling (6 instances × 20 × 3 members ≈ 360 + monitoring), profiler off (slow log still on). Trade-off: no sharding; vertical scaling only. Atlas equivalent: M20/M30 with auto-scaling min M20 / max M40.

### M.3 Medium production

**Assumptions:** 3 members, each 8 vCPU, 64 GB RAM, 1 TB NVMe or provisioned-IOPS SSD (10k+ IOPS); data 300–500 GB, working set 30–40 GB; 1,000–2,000 connections from ~20 app instances; mixed read/write.

```yaml
# mongod.conf — medium production (changes vs small)
net:
  maxIncomingConnections: 4000
  compression:
    compressors: zstd,snappy
storage:
  directoryPerDB: true
  oplogMinRetentionHours: 48
  # cache default = 0.5 x (64 - 1) = 31.5 GB; leave ~30 GB for OS file cache + connections
replication:
  oplogSizeMB: 51200
operationProfiling:
  mode: off
  slowOpThresholdMs: 100
  slowOpSampleRate: 0.5
setParameter:
  transactionLifetimeLimitSeconds: 30
  ingressConnectionEstablishmentRateLimiterEnabled: true    # 8.0.12+ / 8.2+
  ingressConnectionEstablishmentRatePerSec: 300
  ingressConnectionEstablishmentMaxQueueDepth: 300
```

Plus, once per cluster: `db.adminCommand({ setClusterParameter: { defaultMaxTimeMS: { readOperations: 15000 } } })`.
What changed: oplog retention guaranteed by hours, connection-storm protection, wire compression for cross-AZ, default read timeout, shorter transactions. Trade-off: more operational settings to keep consistent across members (manage with config management). Atlas equivalent: M50/M60 class General, auto-scaling bounds M40–M80.

### M.4 High-throughput (sharded)

**Assumptions:** 50k–200k ops/s; 4 shards × 3 members, each 16 vCPU / 128 GB / 2 TB NVMe; 3-member config server replica set (4 vCPU / 16 GB); 6 `mongos` co-located with app pools; data 4–6 TB; hashed or compound shard key validated with `analyzeShardKey`.

```yaml
# shard member mongod.conf (changes vs medium)
sharding:
  clusterRole: shardsvr
net:
  port: 27018
  maxIncomingConnections: 10000
storage:
  wiredTiger:
    engineConfig:
      journalCompressor: snappy
setParameter:
  replWriterThreadCount: 32           # 2x cores capped at 4x; helps secondaries keep up
```

```yaml
# mongos.conf
net:
  port: 27017
  maxIncomingConnections: 20000
sharding:
  configDB: cfg/cfg1:27019,cfg2:27019,cfg3:27019
setParameter:
  ShardingTaskExecutorPoolMaxSize: 1000     # 10000 x 0.6 / 6 routers ≈ 1000 per shard host
  ShardingTaskExecutorPoolMinSize: 10
  ingressConnectionEstablishmentRateLimiterEnabled: true
  ingressConnectionEstablishmentRatePerSec: 500
  ingressConnectionEstablishmentMaxQueueDepth: 500
```

What changed: horizontal write scaling; per-router outbound pool caps so shards aren't flooded; more oplog appliers. Trade-off: shard key mistakes are expensive (reshard needs ~2× space and time); more components to monitor; cross-shard transactions cost more. Atlas equivalent: sharded M60+ cluster (sharding on Atlas Core requires M30+; not available on Atlas Infinite during preview).

### M.5 Read-heavy

**Assumptions:** 90%+ reads, staleness of a few seconds acceptable for most reads; 5 members (3 electable in the primary region, 2 priority-0 read members, or Atlas read-only nodes in a second region); 32 GB RAM each; working set fits in cache.

```javascript
// rs.reconfig: two read-only members tagged for app reads
cfg = rs.conf()
cfg.members[3].priority = 0; cfg.members[3].tags = { use: "reads" }
cfg.members[4].priority = 0; cfg.members[4].tags = { use: "reads" }
rs.reconfig(cfg)
```

App URI for staleness-tolerant reads: `readPreference=secondaryPreferred&readPreferenceTags=use:reads&readPreferenceTags=&maxStalenessSeconds=90`.

What changed: reads go to tagged secondaries (the empty tag set falls back to any secondary); covered indexes for top shapes; optionally a Redis cache for the hottest keys. Trade-off: secondaries apply all writes too, so they need the same disk and similar RAM; stale reads; read-your-own-writes needs `primary` or causal sessions.

### M.6 Write-heavy

**Assumptions:** sustained inserts/updates (IoT, events, logs), few secondary indexes, 3 members with NVMe; 16 vCPU / 64 GB; ~30k writes/s per replica set before sharding.

```yaml
# changes vs medium
storage:
  wiredTiger:
    collectionConfig:
      blockCompressor: snappy        # cheaper CPU than zstd on the hot path
replication:
  oplogSizeMB: 102400                # high write volume burns oplog window fast
setParameter:
  replWriterThreadCount: 32
```

App side: `insertMany`/`bulkWrite` with `ordered: false` in batches; `w: "majority"` (8.0's faster majority acks help); time series collections for measurements; TTL or collection-per-day for retention; avoid monotonically increasing shard keys if sharded (use hashed). Trade-off: fewer indexes means some queries go to a separate read model (materialized view or the lakehouse).

> ⚠️ Danger: `w: 1` or `w: 0` is tempting here for throughput. `w: 1` writes can be rolled back on failover; `w: 0` loses errors entirely. Prefer batching over weakening the write concern.

### M.7 Analytics

**Assumptions:** heavy aggregations over large ranges, ad-hoc analyst queries.

MongoDB is an operational database; **large-scale OLAP belongs in a warehouse or lakehouse.** The right pattern is to isolate analytics from OLTP and offload the heavy work:
- **Atlas analytics nodes** (own tier, `readPreferenceTags: nodeType:ANALYTICS`) or a self-managed **hidden / priority-0 tagged member** for in-place aggregations.
- **On-demand materialized views** (`$merge`) for recurring rollups.
- **Export** via the Spark connector, Kafka connector/Debezium, or Atlas Data Federation `$out` to Parquet in object storage, then query in Spark/Databricks, BigQuery, Snowflake, etc. See the [Spark SQL / Databricks command file](../../sql/spark-sql-databricks/01-commands.md) (full guide planned).

```yaml
# analytics member (hidden, priority 0) — changes vs medium
operationProfiling:
  slowOpThresholdMs: 2000            # long queries are normal here
setParameter:
  allowDiskUseByDefault: true
  # 9.0: consider raising internalQueryMaxMemoryUsageBytesPerOperation on this member only
```

Analysts' sessions set their own `maxTimeMS` (e.g. 10 min) because the cluster-wide `defaultMaxTimeMS` is tuned for OLTP. Trade-off: hidden members don't serve normal reads and add replication load; analytics on secondaries still compete for disk with replication.

**Official docs:** [Production notes](https://www.mongodb.com/docs/manual/administration/production-notes/) · [Replica set tag sets](https://www.mongodb.com/docs/manual/tutorial/configure-replica-set-tag-sets/) · [Atlas analytics nodes](https://www.mongodb.com/docs/atlas/reference/replica-set-tags/) · [Atlas cluster tiers](https://www.mongodb.com/docs/atlas/manage-clusters/) · [Time series best practices](https://www.mongodb.com/docs/manual/core/timeseries/timeseries-best-practices/)

---

## N. Troubleshooting & Anti-Patterns

Format: **Symptom → Diagnose → Root causes → Fix → Prevent.**

### N.1 Connection exhaustion
- **Symptom:** clients get "connection refused"/timeouts; log shows `connection refused because too many open connections`; Atlas alert "Connections % of configured limit".
- **Diagnose:** `db.serverStatus().connections` (`current`, `available`, `rejected`); connections by `appName` (J.4 #5); `ulimit -n` of the `mongod` process (`cat /proc/$(pidof mongod)/limits`).
- **Root causes:** too many app instances × large `maxPoolSize`; client created per request; serverless fan-out; failover reconnect storm; low file-descriptor limit.
- **Fix:** lower `maxPoolSize`; make the client a singleton; raise `ulimit -n` and `maxIncomingConnections` only if RAM allows; enable the connection-establishment rate limiter (8.0.12+/8.2+).
- **Prevent:** connection budget per service (D.9); alert at 70–80% of limit; `appName` everywhere.

### N.2 High CPU
- **Symptom:** CPU near 100%, latency up, queues growing.
- **Diagnose:** `db.currentOp({active:true})` sorted by `secs_running`; slow log `planSummary: COLLSCAN` or `docsExamined` ≫ `nreturned`; `top` for `mongod` threads; Atlas Query Insights; CPU steal on burstable tiers.
- **Root causes:** missing indexes; regex/`$where`; in-memory sorts; huge `$lookup`; too many connections thrashing; TLS handshake storms; burstable instance credits exhausted.
- **Fix:** add/adjust indexes (ESR); `killOp` runaway ops; block a shape with query settings `reject: true`; move analytics to a separate member; scale up.
- **Prevent:** `defaultMaxTimeMS` / `maxEstimatedScanBytes`; index review in CI (`explain` on key queries); avoid burstable tiers for steady prod load.

### N.3 High memory / OOM kills
- **Symptom:** `mongod` killed by the kernel OOM killer; RSS close to RAM; swap use.
- **Diagnose:** `dmesg -T | grep -i oom`; `db.serverStatus().tcmalloc`, `.mem`; `hostInfo().system.memLimitMB` vs container limit; connection count; big aggregations in `currentOp`.
- **Root causes:** cache sized from host RAM inside a smaller container; too many connections; large in-memory sorts/aggregations; many concurrent index builds; another process on the host.
- **Fix:** set `cacheSizeGB`/`cacheSizePct` explicitly; cut connections; use `allowDiskUse` and indexes for sorts; (9.0) rely on the per-operation memory limit and query memory load shedding parameters.
- **Prevent:** dedicated hosts; memory request = limit in K8s; alert on RSS > 85% of RAM; `vm.swappiness=1`.

### N.4 Disk saturation (I/O or space)
- **Symptom:** high disk latency/`%util`; checkpoints slow; Atlas Core blocks writes when free space drops below thresholds (IWM write-blocking).
- **Diagnose:** `iostat -x 1`; `db.stats()` fs fields; dirty cache %; `compact` dry run; oplog size vs `oplogMinRetentionHours`.
- **Root causes:** working set bigger than cache (reads from disk); write bursts; under-provisioned IOPS; oplog grown due to min retention; deleted space not reclaimed; `_tmp` spill files from big sorts.
- **Fix:** add IOPS / faster disk; more RAM; `compact`/`autoCompact`; reduce oplog retention; enable storage auto-scaling on Atlas.
- **Prevent:** alert at 70–80% disk; growth forecast; TTL/archival; keep readahead 8–32 on data volumes.

### N.5 Slow queries
- **Symptom:** p95/p99 latency up; "Slow query" log lines.
- **Diagnose:** F.5 (slow log, profiler, `explain("executionStats")`); compare `rejectedPlans`; check `planCacheShapeHash` changes after deploys.
- **Root causes:** missing/wrong-order compound index; plan flip to a worse cached plan; large `skip`; unbounded result sets; `$lookup` without index on `foreignField`.
- **Fix:** ESR index; `setQuerySettings` to pin index if planner misbehaves; range pagination; projections; `limit`.
- **Prevent:** explain checks in code review; Performance Advisor on Atlas; query shape dashboards.

### N.6 Lock contention / write conflicts
- **Symptom:** high `writeConflicts` in slow log; transactions aborting with `WriteConflict`; ops `waitingForLock` in `currentOp`.
- **Diagnose:** `db.serverStatus().locks`; `$currentOp` filter `waitingForLock: true`; slow log `writeConflicts` field; DDL in `currentOp`.
- **Root causes:** hot documents (global counters); long transactions touching many docs; index builds or other DDL during peak; `collMod`/`renameCollection` bursts.
- **Fix:** split hot documents; shorten transactions; schedule DDL off-peak; use `$inc` on per-entity docs.
- **Prevent:** design for spread writes; transactions < 1 s; `maxTransactionLockRequestTimeoutMillis` default unless proven.

### N.7 Replication lag
- **Symptom:** secondaries seconds/minutes behind; `w:majority` writes slow; flow control throttling the primary; stale secondary reads.
- **Diagnose:** `rs.printSecondaryReplicationInfo()`; `serverStatus().flowControl`; secondary disk/CPU; network between members; `replSetGetStatus` `syncSourceHost`.
- **Root causes:** secondary weaker than primary; disk I/O on secondary (analytics queries running there); bulk writes; cross-region latency; index builds; chained replication through a lagging member.
- **Fix:** match hardware; move analytics off; raise `replWriterThreadCount` if CPU idle; `chainingAllowed: false` if chaining hurts; throttle bulk jobs.
- **Prevent:** identical hardware across electable members; oplog window ≥ 48 h; alert on lag > 10 s.

### N.8 Cache misses (working set doesn't fit)
- **Symptom:** high "pages read into cache"/s; disk reads rising; latency correlated with cold data access.
- **Diagnose:** E.1 cache snapshot; index sizes vs cache; `mongotop` for which collections drive reads.
- **Root causes:** data/index growth; unindexed scans pulling cold docs into cache; large documents where small parts are read; too many indexes.
- **Fix:** drop unused indexes; covered queries; subset pattern; archive cold data (TTL / Online Archive); more RAM.
- **Prevent:** track working-set size vs cache monthly; capacity plan.

### N.9 Connection leaks
- **Symptom:** connection count climbs steadily without traffic growth; open cursor count grows; `cursorTimeoutMillis` kills.
- **Diagnose:** connections by `appName` and client IP over time; `metrics.cursor.open.total`, `metrics.cursor.timedOut`; driver CMAP events (connection checked out but never checked in).
- **Root causes:** new `MongoClient` per request or per job without `close()`; forking after client creation; cursors not exhausted or closed; `noCursorTimeout` cursors.
- **Fix:** singleton client; close clients in short-lived scripts; iterate cursors fully or close them; avoid `noCursorTimeout`.
- **Prevent:** alert on connection growth rate; code review rule "no client construction outside bootstrap".

### N.10 Excessive indexing
- **Symptom:** slow writes; index size ≫ data size; cache pressure.
- **Diagnose:** `$indexStats` (unused); `getIndexes()` for prefix-redundant indexes; `collStats` `totalIndexSize`; many wildcard indexes.
- **Root causes:** "index every field" habits; leftover indexes from old features; wildcard indexes on broad paths.
- **Fix:** hide then drop unused/redundant indexes; replace several single-field indexes with one compound ESR index; partial indexes for hot subsets.
- **Prevent:** index changes go through review with `explain` evidence; monthly `$indexStats` review.

### N.11 Poor partitioning (bad shard key)
- **Symptom:** one shard hot (CPU/disk) while others idle; jumbo chunks; constant migrations; most queries scatter-gather.
- **Diagnose:** `sh.status()`; `db.<coll>.getShardDistribution()`; per-shard opcounters; `analyzeShardKey`; slow log with many `nShards`.
- **Root causes:** monotonically increasing key (timestamps, ObjectId) for inserts; low-cardinality key; key not in common query filters.
- **Fix:** `reshardCollection` to a better key (needs space and time) or `refineCollectionShardKey` to add cardinality; zone sharding for skew.
- **Prevent:** `analyzeShardKey` with sampled real queries before sharding; load test with production-shaped data.

### N.12 Unnecessary background jobs
- **Symptom:** periodic latency spikes unrelated to traffic.
- **Diagnose:** `currentOp` during spikes (index builds, `compact`, `validate`, TTL deletes, balancer migrations, backups, analytics jobs); `config.changelog` for migrations; log for checkpoints taking long.
- **Root causes:** balancer running all day; TTL mass-expiry at one moment (all docs share the same expiry time); backups/mongodump on the primary; profiler `all` left on; `autoCompact` running continuously.
- **Fix:** balancer `activeWindow`; spread TTL expiry (jitter); back up from a secondary/hidden member; profiler off; `autoCompact` with `runOnce`.
- **Prevent:** inventory of scheduled jobs; alerts correlated with job schedules.

### N.13 MongoDB-specific: documents approaching 16 MB / unbounded arrays
- **Symptom:** `BSONObjectTooLarge` errors; updates getting slower over time for the same document; huge multikey indexes.
- **Diagnose:** `db.c.aggregate([{ $project: { s: { $bsonSize: "$$ROOT" } } }, { $sort: { s: -1 } }, { $limit: 5 }])`; array lengths with `$size`.
- **Root causes:** embedding unbounded children (comments, events, logs) in a parent document.
- **Fix:** move children to their own collection referencing the parent (or bucket pattern: N children per doc); keep a bounded "recent N" array (`$push` with `$slice`).
- **Prevent:** schema review rule "embed only bounded data"; validators with `maxItems`.

### N.14 MongoDB-specific: rollbacks and "lost" writes after failover
- **Symptom:** after an election, some acknowledged writes are missing; `rollback` directory appears under `dbPath`.
- **Diagnose:** log "rollback"; `dbPath/rollback/` files; app write concern settings.
- **Root causes:** writes acknowledged with `w: 1` (or `w: 0`) on a primary that failed before replicating.
- **Fix:** recover data from rollback files (`bsondump`); switch to `w: "majority"`.
- **Prevent:** `w: "majority"` (implicit default since 5.0, but apps/drivers may override); PSS not PSA.

### N.15 MongoDB-specific: secondary "too stale" (oplog window too short)
- **Symptom:** member stuck in `RECOVERING`, log "too stale to catch up"; needs full resync.
- **Diagnose:** `rs.printReplicationInfo()` (window) vs how long the member was down; write rate during maintenance.
- **Root causes:** oplog sized for normal load; long maintenance or network partition; heavy write bursts (bulk loads) burn the window.
- **Fix:** resync the member (initial sync; `fileCopyBased` on Enterprise is faster for big data).
- **Prevent:** `replSetResizeOplog` to a window ≥ 48–72 h at peak; `oplogMinRetentionHours`; alert when window < 24 h.

### N.16 MongoDB-specific: overload with healthy-looking tickets (7.0+)
- **Symptom:** latency high while read/write ticket "available" numbers look odd or zero.
- **Diagnose:** since 7.0 tickets are dynamic; look at **queued** operations (`queues.execution` in 8.0+), not available tickets; check ingress queue and rate-limiter metrics.
- **Root causes:** genuine overload (too much work per second), not a ticket setting.
- **Fix:** reduce work (indexes, caching, offload reads); scale; on Atlas 9.0+ consider Load Shedding.
- **Prevent:** don't "tune" ticket counts by hand; alert on sustained queueing.

**Official docs:** [Diagnostics FAQ](https://www.mongodb.com/docs/manual/faq/diagnostics/) · [Replica set troubleshooting](https://www.mongodb.com/docs/manual/tutorial/troubleshoot-replica-sets/) · [Sharded cluster troubleshooting](https://www.mongodb.com/docs/manual/tutorial/troubleshoot-sharded-clusters/) · [Rollbacks](https://www.mongodb.com/docs/manual/core/replica-set-rollbacks/) · [Data modeling](https://www.mongodb.com/docs/manual/data-modeling/) · [Atlas overload errors](https://www.mongodb.com/docs/atlas/overload-errors/)

---

## O. Quick Reference & Checklists

### O.1 Essential admin commands

```javascript
db.version(); db.adminCommand({ buildInfo: 1 }).modules
db.adminCommand({ getCmdLineOpts: 1 }).parsed
db.adminCommand({ getParameter: 1, <parameterName>: 1 })
db.adminCommand({ setParameter: 1, <parameterName>: <value> })
db.adminCommand({ getClusterParameter: "defaultMaxTimeMS" })
db.serverStatus(); db.stats(); db.<coll>.stats()
db.currentOp({ active: true, secs_running: { $gte: 5 } }); db.killOp(<opid>)
rs.status(); rs.conf(); rs.printReplicationInfo(); rs.printSecondaryReplicationInfo(); rs.stepDown(60)
sh.status(); sh.getBalancerState(); sh.stopBalancer(); sh.startBalancer()
db.<coll>.getIndexes(); db.<coll>.aggregate([{ $indexStats: {} }]); db.<coll>.hideIndex("<name>")
db.<coll>.find(<filter>).explain("executionStats")
db.setProfilingLevel(1, { slowms: 100 }); db.getProfilingStatus()
db.adminCommand({ replSetResizeOplog: 1, size: <MB>, minRetentionHours: <hours> })
db.runCommand({ compact: "<coll>", dryRun: true })
db.adminCommand({ setFeatureCompatibilityVersion: "<version>", confirm: true })
```

### O.2 Top 20 parameters

| # | Parameter | Default | Scope |
|---|---|---|---|
| 1 | `storage.wiredTiger.engineConfig.cacheSizeGB` / `cacheSizePct` | max(50% × (RAM − 1 GB), 256 MB) | restart |
| 2 | `net.maxIncomingConnections` | Linux (RLIMIT_NOFILE/2)×0.8 (8.1+, 8.0.16+, 7.0.31+) | restart |
| 3 | Driver `maxPoolSize` | 100 | client |
| 4 | Driver `minPoolSize` | 0 | client |
| 5 | Driver `maxIdleTimeMS` | 0 / unset (no limit, most drivers) | client |
| 6 | Driver `maxConnecting` | 2 | client |
| 7 | `defaultMaxTimeMS.readOperations` | 0 (8.0+) | dynamic (cluster) |
| 8 | `storage.wiredTiger.collectionConfig.blockCompressor` | `snappy` | restart (new collections) |
| 9 | `replication.oplogSizeMB` | 5% free disk (990 MB–50 GB) | creation; then `replSetResizeOplog` |
| 10 | `storage.oplogMinRetentionHours` | 0 | restart / `replSetResizeOplog` |
| 11 | `operationProfiling.slowOpThresholdMs` | 100 ms | restart / dynamic |
| 12 | `operationProfiling.mode` | `off` | restart / per-DB dynamic |
| 13 | `transactionLifetimeLimitSeconds` | 60 s | dynamic |
| 14 | `security.authorization` | `disabled` | restart |
| 15 | `net.tls.mode` | (unset = disabled) | restart |
| 16 | `net.compression.compressors` | `snappy,zstd,zlib` | restart |
| 17 | `ShardingTaskExecutorPoolMaxSize` | 32767 (Atlas `mongos`: 250) | dynamic |
| 18 | `replWriterThreadCount` | 16 | dynamic |
| 19 | `cursorTimeoutMillis` | 600000 ms | dynamic |
| 20 | `maxEstimatedScanBytes` | −1 (disabled) (9.0+) | dynamic |

### O.3 Performance tuning checklist
- [ ] Top 10 query shapes identified (slow log / profiler / Query Insights)
- [ ] Each has an ESR-ordered index; `totalDocsExamined` ≈ `nReturned`; no `SORT` stage on hot paths
- [ ] No `COLLSCAN` on collections > a few thousand docs in OLTP paths
- [ ] Pagination uses range queries, not large `skip`
- [ ] Arrays bounded; documents well under 16 MB
- [ ] Working set (hot docs + used indexes) fits in WiredTiger cache with headroom
- [ ] Bulk writes batched and unordered where possible
- [ ] THP enabled (8.0+) / disabled (≤ 7.0); `usingPerCPUCaches: true` on 8.0+
- [ ] XFS, `noatime`, readahead 8–32, `swappiness` 1, NUMA interleave

### O.4 Production readiness checklist
- [ ] 3+ data-bearing members across 3 failure domains (no PSA unless justified)
- [ ] `w: "majority"` for important writes; `retryWrites`/`retryReads` on
- [ ] Oplog window ≥ 48 h at peak
- [ ] Explicit `net.maxIncomingConnections`; connection budget documented
- [ ] Cache size explicit in containers
- [ ] Backups automated **and restore-tested**; PITR where RPO requires
- [ ] Monitoring + alerts (J.2) wired to on-call
- [ ] Upgrade plan: patch cadence, FCV policy, driver compatibility
- [ ] `defaultMaxTimeMS` (8.0+) and app `timeoutMS` set
- [ ] Runbooks for failover, disk full, connection storm, restore

### O.5 Security checklist
- [ ] `security.authorization: enabled` (exact lower-case value)
- [ ] `bindIp` private only; firewall/IP access list; private endpoints on Atlas
- [ ] TLS `requireTLS`, TLS 1.0/1.1 disabled; no `tlsInsecure` in clients
- [ ] Member auth via x.509 (or keyFile with secret management)
- [ ] One least-privilege user per service; no app uses `root`
- [ ] Encryption at rest (Enterprise KMIP, Atlas CMK, or disk encryption)
- [ ] CSFLE / Queryable Encryption for regulated fields
- [ ] Audit log on (Enterprise / Atlas) with a focused filter
- [ ] `javascriptEnabled: false` unless needed
- [ ] Backups encrypted; credentials rotated; LDAP users planned for migration (LDAP deprecated 8.0)

### O.6 Monitoring checklist
- [ ] Connections vs limit, rejections
- [ ] Opcounters and op latencies (p50/p99)
- [ ] Execution queues (8.0+) / ticket queueing
- [ ] Cache used %, dirty %, app-thread evictions
- [ ] Disk latency, IOPS, free space
- [ ] Replication lag, oplog window, elections
- [ ] Slow-query rate by shape
- [ ] Balancer/migration errors (sharded)
- [ ] Backup success and age
- [ ] Certificate expiry

### O.7 Cost / efficiency checklist
- [ ] Unused and redundant indexes removed (H.11)
- [ ] Pools sized by Little's law, not defaults
- [ ] TTL / time series / collection-per-period for expiring data
- [ ] `zstd` on large cold collections; `compact` after big deletes
- [ ] Non-prod Atlas clusters paused off-hours or on Flex/Free
- [ ] Atlas auto-scaling on with sensible min/max; history reviewed
- [ ] Analytics isolated (analytics nodes / hidden member) or exported to the lakehouse
- [ ] Wire compression for cross-AZ/region traffic; reads kept in-region
- [ ] Online Archive (Atlas) for aged data still needing occasional queries
- [ ] Backup retention matches policy, not "forever"

### O.8 Commonly used tools
`mongosh` · Compass · Atlas UI / Atlas CLI · `mongodump`/`mongorestore` · `mongoexport`/`mongoimport` · `mongostat`/`mongotop` · `mongosync` · Ops Manager · Percona Backup for MongoDB · Percona MongoDB Exporter + Prometheus/Grafana or PMM · Kafka / Spark connectors · Debezium.

Command syntax for CRUD, aggregation and indexes: see [01-commands.md](01-commands.md).

**Official docs:** [mongosh methods](https://www.mongodb.com/docs/manual/reference/method/) · [Database commands](https://www.mongodb.com/docs/manual/reference/command/) · [Production notes](https://www.mongodb.com/docs/manual/administration/production-notes/) · [Security checklist](https://www.mongodb.com/docs/manual/administration/security-checklist/) · [Operations checklist](https://www.mongodb.com/docs/manual/administration/production-checklist-operations/)

---

## Sources

All accessed 2026-12-10 (MongoDB manual pages reflect the 9.0 manual unless a versioned page is linked).

- MongoDB Manual — Configuration file options: https://www.mongodb.com/docs/manual/reference/configuration-options/
- MongoDB Manual — Server parameters: https://www.mongodb.com/docs/manual/reference/parameters/
- MongoDB Manual — Cluster parameters / defaultMaxTimeMS: https://www.mongodb.com/docs/manual/reference/cluster-parameters/defaultmaxtimems/
- MongoDB Manual — Connection string options: https://www.mongodb.com/docs/manual/reference/connection-string-options/
- MongoDB Manual — Connection pool overview: https://www.mongodb.com/docs/manual/administration/connection-pool-overview/
- MongoDB Manual — Production notes: https://www.mongodb.com/docs/manual/administration/production-notes/
- MongoDB Manual — TCMalloc performance optimization: https://www.mongodb.com/docs/manual/administration/tcmalloc-performance/
- MongoDB Manual — WiredTiger storage engine: https://www.mongodb.com/docs/manual/core/wiredtiger/
- MongoDB Manual — Replica set oplog: https://www.mongodb.com/docs/manual/core/replica-set-oplog/
- MongoDB Manual — serverStatus: https://www.mongodb.com/docs/manual/reference/command/serverstatus/
- MongoDB Manual — getParameter: https://www.mongodb.com/docs/manual/reference/command/getparameter/
- MongoDB Manual — autoCompact: https://www.mongodb.com/docs/manual/reference/command/autocompact/
- MongoDB Manual — compact: https://www.mongodb.com/docs/manual/reference/command/compact/
- MongoDB Manual — $queryStats: https://www.mongodb.com/docs/manual/reference/operator/aggregation/querystats/
- MongoDB Manual — Query settings (setQuerySettings): https://www.mongodb.com/docs/manual/reference/command/setquerysettings/
- MongoDB Manual — Release notes 9.0: https://www.mongodb.com/docs/manual/release-notes/9.0/
- MongoDB Manual — Release notes 8.3: https://www.mongodb.com/docs/manual/release-notes/8.3/
- MongoDB Manual — Release notes 8.0: https://www.mongodb.com/docs/manual/release-notes/8.0/
- MongoDB Manual — Release notes 7.0: https://www.mongodb.com/docs/manual/release-notes/7.0/
- MongoDB Versions and Upgrade Paths: https://www.mongodb.com/docs/mongodb-versions/
- MongoDB Atlas — Atlas Core overview: https://www.mongodb.com/docs/atlas/atlas-core-edition/
- MongoDB Atlas — Atlas Infinite overview: https://www.mongodb.com/docs/atlas/infinite/atlas-infinite-landing/
- MongoDB Atlas — Auto-scaling: https://www.mongodb.com/docs/atlas/cluster-autoscaling/
- MongoDB Atlas — Compute auto-scaling on Atlas Core: https://www.mongodb.com/docs/atlas/cluster-autoscaling-compute-core/
- MongoDB Atlas — Intelligent Workload Management: https://www.mongodb.com/docs/atlas/intelligent-workload-management/
- MongoDB Atlas — Service limits (connection limits, rate limits): https://www.mongodb.com/docs/atlas/reference/atlas-limits/
- MongoDB Atlas — Manage clusters (Free / Flex / Dedicated): https://www.mongodb.com/docs/atlas/manage-clusters/
- MongoDB Atlas — Pause, resume, terminate: https://www.mongodb.com/docs/atlas/pause-terminate-cluster/
- MongoDB Atlas — Online Archive: https://www.mongodb.com/docs/atlas/online-archive/overview/
- MongoDB Atlas — Flex limitations: https://www.mongodb.com/docs/atlas/reference/flex-limitations/
- MongoDB Controllers for Kubernetes: https://www.mongodb.com/docs/kubernetes/
- MongoDB Search & Vector Search for Community (GA announcement): https://www.mongodb.com/products/updates/now-ga-mongodb-search-and-vector-search-for-community-edition/
- MongoDB pricing: https://www.mongodb.com/pricing
- MongoDB support lifecycles: https://www.mongodb.com/legal/support-policy/lifecycles
- Percona MongoDB exporter: https://github.com/percona/mongodb_exporter
- Percona Backup for MongoDB: https://docs.percona.com/percona-backup-mongodb/
- Percona Server for MongoDB: https://docs.percona.com/percona-server-for-mongodb/
- Debezium MongoDB connector: https://debezium.io/documentation/reference/stable/connectors/mongodb.html

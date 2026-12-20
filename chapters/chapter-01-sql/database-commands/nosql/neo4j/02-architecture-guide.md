# Neo4j — Architecture, Configuration & Efficiency Guide

> Commands reference: [01-commands.md](01-commands.md)
> Versions covered: Neo4j 2026.x calendar releases (current is 2026.11, released 10 Dec 2026) and the 5.26 LTS line (latest patch 5.26.35). Notes are included for 2025.x, the first year of calendar versioning (`YYYY.MM.Patch`, which started with 2025.01.0). 4.4 is mentioned only for history.
> Editions / services: Neo4j Community Edition (GPLv3), Neo4j Enterprise Edition (commercial, includes the Infinigraph sharded option as a separate subscription), Neo4j AuraDB (managed: Free, Professional, Business Critical, Virtual Dedicated Cloud) and AuraDS (managed Graph Data Science).
> Last verified: 2026-12-17 (configuration settings, memory guidance, store formats, Cypher 25 version selection, index types, clustering basics and Python driver pool defaults checked against neo4j.com/docs on this date)

**How to read this guide.** Every feature carries one label:
`Native` (in Community Edition) · `Native (paid edition / license)` (Enterprise Edition, and usually Aura too) · `Managed-service only` (Aura) · `External tool (OSS)` · `External tool (commercial)`.
"Default" always means the documented out-of-the-box value. "Starting point" is a rule of thumb to begin load testing from, never a promise of the best value.

**The running example.** Every example uses FoodRun, a made-up food-delivery app, stored as a graph:

```text
(:Customer)-[:PLACED]->(:Order)-[:FROM]->(:Restaurant)-[:IN_ZONE]->(:Zone)
(:Order)-[:CONTAINS {qty}]->(:MenuItem)<-[:SERVES]-(:Restaurant)
(:Courier)-[:DELIVERED {minutes}]->(:Order)
(:Courier)-[:WORKS_IN]->(:Zone)
(:Customer)-[:LIVES_IN]->(:Zone)
```

The commands file ([01-commands.md](01-commands.md)) teaches Cypher itself: creating nodes, `MATCH`, paths, `LOAD CSV` and the SQL-to-Cypher cheat sheet. This guide is about the engine underneath: how it is built, how to configure it, and how to get the most work out of the least hardware.

---

## ⚡ Efficiency at a Glance

The question this guide answers: *how do I make Neo4j do the most work with the fewest resources, with nothing sitting idle or over-provisioned?* These are the levers, roughly in order of impact.

| Lever | What it saves | Type (Native/Paid/Managed/External) | Where configured | Section |
|---|---|---|---|---|
| Page cache sized to hold the store (data + native indexes) × 1.2 | Disk reads; the single biggest latency win | Native | `server.memory.pagecache.size` | C, E |
| Heap with initial = max, sized for concurrent transaction state, not "as big as possible" | GC pauses, wasted RAM | Native | `server.memory.heap.initial_size` / `max_size` | C, E |
| Indexes and constraints on every lookup property (range, text, point, token lookup) | Full label scans, CPU, page cache churn | Native (uniqueness); key / existence / type constraints are Native (paid edition / license) | `CREATE INDEX`, `CREATE CONSTRAINT` | F |
| Parameterised Cypher (`$customerId`, never string concatenation) | Re-planning CPU; plan-cache misses | Native | Application code, query cache settings | E, F |
| `EXPLAIN` / `PROFILE` driven tuning (cut db hits, avoid Cartesian products, bound variable-length paths) | CPU, heap, page cache | Native | Cypher | F |
| Batching writes with `UNWIND` lists and `CALL { ... } IN TRANSACTIONS` | Transaction overhead, lock contention, heap spikes | Native | Cypher | F |
| `neo4j-admin database import` for initial bulk loads (offline) | Hours of transactional loading | Native (incremental import is Native (paid edition / license)) | `neo4j-admin` | F, K |
| One long-lived driver per process, sessions per unit of work, managed transactions | Bolt threads, TLS handshakes, retries done by hand | Native (driver) | Driver config | D |
| Read routing (`execute_read` / `routing_="r"`) to secondaries in a cluster | Primary CPU; scales reads horizontally | Native (paid edition / license) | Driver + cluster topology | D, G |
| Transaction memory limits (`db.memory.transaction.max`, `dbms.memory.transaction.total.max`) | Out-of-memory crashes from one runaway query | Native | `neo4j.conf` (dynamic) | C, N |
| Transaction timeout (`db.transaction.timeout`) | Runaway query CPU, held locks | Native | `neo4j.conf` (dynamic) | C, H |
| Block store format (default since 5.22 in Enterprise, and in Community from 2026.11) | Fewer page faults per traversal, more data per page | Native | `db.format`, `neo4j-admin database migrate` | A, C |
| Query log threshold instead of logging everything | Disk I/O, log volume | Native | `db.logs.query.threshold` | C, J |
| Transaction log retention sized to your backup schedule | Disk space | Native | `db.tx_log.rotation.retention_policy` | C, K |
| AuraDB Free / Professional for dev; pause idle Professional instances | Idle compute cost | Managed-service only | Aura console / Aura CLI | H |
| Secondaries only when reads truly saturate the primaries; 3 primaries for HA, not 5 by default | Extra servers that add write latency | Native (paid edition / license) | `CREATE DATABASE ... TOPOLOGY` | G, H |
| GDS projections dropped after use; `estimate` before running an algorithm | Heap (projections live in heap) | External tool (OSS) / Native (paid edition / license) for GDS Enterprise | GDS procedures | E, L |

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

### A.1 The one-paragraph picture

Neo4j is a **native graph database**. "Native" here means two things. First, relationships are stored as real records on disk that point straight at their start and end nodes, so following a relationship is a pointer hop, not a join or an index lookup. This is called **index-free adjacency**. Second, the storage, the transaction engine and the query engine were all built for graphs, rather than putting a graph layer on top of a relational or key-value store. The cost of a traversal depends on how much of the graph you touch, not on the total size of the database. That is the whole reason to pick Neo4j over a relational database for connected data.

### A.2 Process and thread model

| Part | What it is | Notes |
|---|---|---|
| One JVM process | Neo4j runs as a single Java process per server (`neo4j console` or the service) | Java 21 is required for 2025.x/2026.x ⚠️ VERIFY (check the "System requirements" page for the exact JDK version for your release) |
| Bolt server | Binary protocol on port 7687 that drivers and `cypher-shell` speak | Has its own thread pool (`server.bolt.thread_pool_min_size` 5, `max_size` 400) |
| HTTP server | Port 7474: Neo4j Browser, the HTTP Query API | HTTPS on 7473 when enabled |
| Worker threads | Run query work, especially the parallel runtime | `server.threads.worker_count` defaults to the number of processors |
| Background jobs | Checkpointer, index population, page cache flushing, log rotation, cluster replication | Checkpoint I/O can be capped (`db.checkpoint.iops.limit`, Enterprise) |
| Cluster ports (Enterprise) | Discovery, Raft, transaction shipping, routing, backup | Backup defaults to port 6362 ⚠️ VERIFY; cluster ports 5000 / 6000 / 7000 / 7688 ⚠️ VERIFY |

One Bolt connection is served by one Bolt thread **while it is doing work**. Idle connections do not hold a thread. That is why 400 threads can serve many more open connections than 400, as long as they are not all busy at once.

### A.3 Storage: how a graph lies on disk

A database lives in a folder under `data/databases/<name>/`, with transaction logs in `data/transactions/<name>/`.

| Store | Holds | Why it matters |
|---|---|---|
| Node store | Fixed-size node records with a pointer to the first relationship and first property | Fixed size means "node 42" is found by arithmetic: record size × 42 |
| Relationship store | Fixed-size relationship records: start node, end node, type, and pointers to the next/previous relationship of each node | This doubly linked chain is what makes traversal a pointer hop |
| Relationship group store | Groups a "dense" node's relationships by type and direction | Stops a node with 1 million `PLACED` relationships from slowing down a `WORKS_IN` lookup |
| Property store | Property records chained from the node or relationship | Long strings and arrays spill into dynamic stores |
| Token stores | Label, relationship type and property key names | Names are stored once; records hold small integer IDs |
| Schema store + index files | Index and constraint definitions; native index files (range, point, token lookup) | Native indexes live in the page cache; Lucene-based ones (text/full-text) and vector indexes use OS memory |
| Transaction logs | Append-only record of committed transactions | Used for crash recovery, backups, cluster catch-up and CDC |

### A.4 Store formats

The store format decides how those records are laid out. This changed a lot in recent versions, so check yours.

| Format | Status | Max nodes | Notes |
|---|---|---|---|
| `block` | GA in Enterprise since 5.16, Enterprise default since 5.22. GA and default in **Community from 2026.11** (unless `db.format` is set) | 2^48 (Enterprise); 2^35 (Community) | Keeps a node, its properties and relationship pointers together in blocks, so one page read brings in more of what a query needs. Required for native `VECTOR` properties |
| `aligned` | Community default before 2026.11 | 2^35 (about 34 billion) | Fine for most single-instance installs |
| `standard` | Deprecated in 5.23 | 2^35 | Migrate away |
| `high_limit` | Enterprise only, deprecated in 5.23 | 2^50 | Its only migration target is `block` |

The 2026 LTS is announced as the last release that supports the `standard` and `high_limit` formats (supported until the end of 2029). Check your format with:

```cypher
SHOW DATABASES YIELD name, store;
```

> ⚠️ Danger: Migrating the store format (`neo4j-admin database migrate --to-format=block`) is an **offline** operation. It changes internal element IDs, needs free disk equal to the database size, and repopulates every index. Never rely on `elementId()` / `id()` values surviving it, and take a backup first.

### A.5 Write path

What happens when a FoodRun app runs `CREATE (o:Order {id: $orderId})` and commits:

1. The driver sends the query over Bolt. The server finds or builds a plan (see A.7).
2. While the transaction runs, changes are kept in **transaction state**, mostly in the JVM heap. Nothing is written to the store files yet.
3. On commit, Neo4j takes the locks it needs, validates constraints, and appends the change to the **transaction log**, which is flushed to disk (fsync). This is the durability point.
4. The change is applied to the store pages **in the page cache**. Those pages are now "dirty" (changed in memory, not yet on disk).
5. Index updates are applied.
6. Later, a **checkpoint** writes dirty pages to the store files. By default a checkpoint runs every 15 minutes, or every 100,000 transactions, or every 250 MiB of log volume, whichever comes first.
7. In a cluster, step 3 is replaced by Raft: the writer (leader) sends the transaction to the other primaries and commits once a majority confirms.

### A.6 Read path

1. The plan says where to start, for example an index seek on `:Customer(id)`.
2. Neo4j reads the node record. If its page is in the page cache, that is a memory access ("page hit"). If not, it is a disk read ("page fault"), and the page is loaded into the cache.
3. It follows relationship pointers to neighbour records. Each hop is another record read, usually from the page cache.
4. Results stream back to the driver in batches (the driver's **fetch size**, 1,000 records by default ⚠️ VERIFY per driver).

The goal of most tuning is simple: **make step 2 almost always a page hit**.

### A.7 Query lifecycle

```text
Cypher text  ->  parse  ->  semantic check  ->  logical plan (cost-based planner, uses statistics)
             ->  physical plan (runtime: slotted / pipelined / parallel)
             ->  cached in the query cache (key = query text + Cypher version + some settings)
             ->  executed  ->  results streamed over Bolt
```

| Runtime | What it does | Edition |
|---|---|---|
| Slotted | Interpreted, row-at-a-time with fixed "slots" for variables | Native |
| Pipelined | Processes batches of rows through fused operators; usually fastest for transactional queries | Native (paid edition / license) |
| Parallel | Spreads one read-only query over many worker threads | Native (paid edition / license) ⚠️ VERIFY (the comparison page lists it, but the edition marks were not visible when checked; Aura offers it on larger instances) |

The planner re-plans a cached query when statistics have changed enough, at most every `dbms.cypher.min_replan_interval` (default 10s).

**Cypher versions.** Since 2025.06 there are two Cypher languages: **Cypher 5** (frozen at that point) and **Cypher 25** (where new features go, such as the `SEARCH` clause for vector indexes and graph types). You pick one per server (`db.query.default_language`), per database (`ALTER DATABASE foodrun SET DEFAULT LANGUAGE CYPHER 25`), or per query (start the query with `CYPHER 25`). New installs from 2026.02 set Cypher 25 explicitly in the shipped `neo4j.conf`; if the setting is missing, the default is still `CYPHER_5`.

### A.8 Memory areas

```text
+---------------------------------------- server RAM ----------------------------------------+
|  OS reserve (file system, Lucene/vector indexes, other processes)   ~1 GB+ starting point   |
|  JVM heap   (transaction state, query execution, plan cache, GDS projections)              |
|  Page cache (off-heap: node, relationship, property stores + native indexes)               |
|  Other off-heap (Netty/Bolt buffers, direct memory, thread stacks)                          |
+---------------------------------------------------------------------------------------------+
```

- **Page cache:** off-heap cache of store file pages (8 KiB pages ⚠️ VERIFY). The most important memory setting.
- **Heap:** Java objects. Query execution and transaction state live here. Too small means `OutOfMemoryError` or constant GC; too large means long GC pauses and less RAM for the page cache.
- **OS memory:** Lucene-backed text/full-text indexes and vector indexes are read through the OS file cache, not the page cache. Leave room for them.

### A.9 I/O model

- Store reads and writes go through the page cache, which uses memory-mapped style page management with its own eviction. `server.memory.pagecache.directio` (default `false`) can bypass the OS cache on Linux.
- The transaction log is the only synchronous write on commit (an fsync per commit, or per group of commits batched together).
- Checkpoints are the big background write; Enterprise can cap their I/O with `db.checkpoint.iops.limit` (default 600).

### A.10 Indexes (short version; details in F)

| Kind | Types | Used how |
|---|---|---|
| Performance indexes | Range, text, point, token lookup | Picked automatically by the planner |
| Search indexes | Full-text (Lucene), vector (HNSW) | Called explicitly by your query |

Two token lookup indexes (one for labels, one for relationship types) exist by default. Do not drop them: they make `MATCH (o:Order)` fast.

### A.11 Replication and distribution

| Mode | Edition | How it works |
|---|---|---|
| Single instance | Native | One server, all databases on it. Community allows `system` plus one user database |
| Cluster (autonomous clustering) | Native (paid edition / license) | A pool of servers. Each **database** has its own topology of primaries and secondaries, and Neo4j places them on servers |
| Primaries | Native (paid edition / license) | Raft group. One is the writer (leader). Commits need a majority. M = 2F + 1: 3 primaries survive 1 failure, 5 survive 2. Max 11 |
| Secondaries | Native (paid edition / license) | Asynchronous copies that pull transactions. Scale reads, may lag. Max 20 |
| Composite databases | Native (paid edition / license) | One query spans several databases (federation / manual sharding) |
| Infinigraph / sharded property databases (2025.12+) | Native (paid edition / license), separate subscription | Automatic sharding: graph topology kept together, property data spread across shards |

### A.12 Transactions and isolation

- Full ACID transactions.
- Isolation is **read committed** by default. A transaction sees only committed data, but a value it read once can change before it reads it again.
- Writes take **exclusive locks** on the nodes and relationships they change (and on the nodes at both ends when a relationship is created or deleted). Locks are held until commit or rollback.
- Deadlocks are detected automatically. One transaction is rolled back with a `DeadlockDetected` error, which is retryable. Managed transactions in the drivers retry it for you.
- In a cluster, **bookmarks** give causal consistency: a session that wrote something will read its own write, even if the read goes to a secondary.

### A.13 Deployment models

| Model | Label | Good for |
|---|---|---|
| Neo4j Desktop / Docker / tarball, Community | Native | Learning, dev, small single-instance production |
| Enterprise on VMs or bare metal | Native (paid edition / license) | Full control, clusters, online backup |
| Kubernetes with the official Helm charts | Native (paid edition / license) for clusters; Community for single instance | Teams already on K8s |
| AuraDB Free / Professional / Business Critical / Virtual Dedicated Cloud | Managed-service only | No servers to run; backups and upgrades handled |
| AuraDS | Managed-service only | Graph Data Science workloads |

### A.14 Architecture diagram

```mermaid
flowchart LR
    App["FoodRun app<br/>(one driver per process)"] -- "Bolt 7687<br/>neo4j+s://" --> Router
    Browser["Neo4j Browser / Query"] -- "HTTP 7474" --> S1
    subgraph Cluster["Neo4j cluster (Enterprise)"]
        Router{{"Routing table<br/>writer vs readers"}}
        S1["Server 1<br/>primary (writer)"]
        S2["Server 2<br/>primary"]
        S3["Server 3<br/>primary"]
        S4["Server 4<br/>secondary"]
        Router -- writes --> S1
        Router -- reads --> S4
        S1 -- "Raft (sync, majority)" --> S2
        S1 -- "Raft" --> S3
        S2 -. "tx log pull (async)" .-> S4
    end
    subgraph Node["Inside one server (JVM)"]
        Heap["Heap: tx state,<br/>query execution, plan cache"]
        PC["Page cache:<br/>stores + native indexes"]
        TxLog[("Transaction log<br/>(fsync on commit)")]
        Store[("Store files<br/>(written at checkpoint)")]
        Heap --> TxLog
        Heap --> PC
        PC -- checkpoint --> Store
    end
    S1 --- Node
```

**Official docs:** [Operations Manual — Introduction](https://neo4j.com/docs/operations-manual/current/introduction/) · [Store formats](https://neo4j.com/docs/operations-manual/current/database-internals/store-formats/) · [Clustering introduction](https://neo4j.com/docs/operations-manual/current/clustering/introduction/) · [Cypher version selection](https://neo4j.com/docs/cypher-manual/current/queries/select-version/)

---

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Label | Command / where | Best for |
|---|---|---|---|
| Docker image | Native | `docker run -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/<password> neo4j:2026.11` (Community) or `neo4j:2026.11-enterprise` | Dev, CI, containers |
| Tarball / zip | Native | Download from the Deployment Center, unpack, `bin/neo4j console` | Full control on Linux/macOS |
| Linux packages | Native | Debian/Ubuntu `apt install neo4j`, RHEL `dnf install neo4j` from the Neo4j repository | Servers managed with systemd |
| Neo4j Desktop | Native | Desktop app with local DBMS management | Learning on a laptop |
| Helm charts | Native; clusters are Native (paid edition / license) | `helm repo add neo4j https://helm.neo4j.com/neo4j` then `helm install` | Kubernetes |
| AuraDB / AuraDS | Managed-service only | console.neo4j.io, Aura CLI, Aura API, Terraform provider ⚠️ VERIFY (official vs community provider) | No ops |

For Enterprise images you must accept the licence: `-e NEO4J_ACCEPT_LICENSE_AGREEMENT=yes` (or `=eval` for the evaluation licence ⚠️ VERIFY).

### B.2 Which version to install

| Choose | When |
|---|---|
| Latest calendar release (2026.11) | New projects that want new features (Cypher 25, block format in Community, vector improvements). Monthly releases; only the latest gets fixes |
| 5.26 LTS | You need a long support window and cannot upgrade monthly |
| The upcoming 2026 LTS | Plan to move LTS users onto it once released. Its version number was not published when checked ⚠️ VERIFY |
| 4.4 | Do not use for anything new (end of life) |

### B.3 Where configuration lives

| File / place | Purpose |
|---|---|
| `conf/neo4j.conf` | Main settings file (`key=value`). Package installs: `/etc/neo4j/neo4j.conf` |
| `conf/neo4j-admin.conf` | Settings for `neo4j-admin` commands (for example memory for `import`) ⚠️ VERIFY exact name |
| `conf/user-logs.xml`, `conf/server-logs.xml` | Log4j2 logging configuration (log levels, rotation) |
| `conf/neo4j.conf` → `server.jvm.additional` | Extra JVM flags (GC options, etc.) |
| `NEO4J_CONF` env var | Points to a different conf folder |
| `NEO4J_HOME` env var | Install root |
| Docker env vars | Any setting can be given as an env var (see B.4) |
| Cypher `CREATE/ALTER DATABASE ... SET OPTION` | Per-database options such as default language and store format |
| Aura console | The only place to change Aura settings; most server settings are not configurable (managed) |

### B.4 Environment variables in Docker

Docker images translate env vars into `neo4j.conf` settings:

- Prefix with `NEO4J_`.
- Replace `.` with `_`.
- Replace a real `_` in the setting name with `__` (double underscore).

| Setting | Docker env var |
|---|---|
| `server.memory.pagecache.size` | `NEO4J_server_memory_pagecache_size` |
| `server.memory.heap.max_size` | `NEO4J_server_memory_heap_max__size` |
| `db.transaction.timeout` | `NEO4J_db_transaction_timeout` |
| `dbms.security.procedures.unrestricted` | `NEO4J_dbms_security_procedures_unrestricted` |

Other useful image variables: `NEO4J_AUTH` (`neo4j/<password>` or `none`), `NEO4J_PLUGINS` (for example `'["apoc", "graph-data-science"]'`), `NEO4J_ACCEPT_LICENSE_AGREEMENT`.

### B.5 Docker Compose (local dev, FoodRun)

```yaml
# docker-compose.yml — single Neo4j for FoodRun development
services:
  neo4j:
    image: neo4j:2026.11            # pin a version; never use :latest in shared setups
    container_name: foodrun-neo4j
    ports:
      - "7474:7474"                 # Browser / HTTP
      - "7687:7687"                 # Bolt (drivers, cypher-shell)
    environment:
      NEO4J_AUTH: "neo4j/change-me-please"
      NEO4J_PLUGINS: '["apoc"]'
      NEO4J_server_memory_heap_initial__size: "1g"
      NEO4J_server_memory_heap_max__size: "1g"     # initial = max
      NEO4J_server_memory_pagecache_size: "1g"
      NEO4J_db_transaction_timeout: "60s"          # stop runaway dev queries
      NEO4J_db_logs_query_threshold: "500ms"
    volumes:
      - neo4j-data:/data
      - neo4j-logs:/logs
      - ./import:/import                           # files for LOAD CSV
    mem_limit: 3g                                  # heap + page cache + ~1 GB for OS/off-heap
volumes:
  neo4j-data:
  neo4j-logs:
```

### B.6 Kubernetes (Helm)

```bash
helm repo add neo4j https://helm.neo4j.com/neo4j
helm repo update

# Single instance (Community) — values file sets password, volume size and memory
helm install foodrun-graph neo4j/neo4j -f values.yaml

# Enterprise cluster: install the same chart once per server with the same
# neo4j.minimumClusterSize / cluster name, and acceptLicenseAgreement: "yes"
```

```yaml
# values.yaml (sketch) ⚠️ VERIFY key names against the chart version you use
neo4j:
  name: foodrun-graph
  password: "change-me-please"
  edition: community            # or enterprise
  resources:
    cpu: "2"
    memory: "8Gi"
volumes:
  data:
    mode: defaultStorageClass
    defaultStorageClass:
      requests:
        storage: 50Gi
config:
  server.memory.heap.initial_size: "2g"
  server.memory.heap.max_size: "2g"
  server.memory.pagecache.size: "4g"
```

> ⚠️ Danger: In Kubernetes, the container memory limit must be larger than heap + page cache + off-heap overhead. If heap + page cache equals the limit, the kernel will OOM-kill the pod under load.

### B.7 Dev vs staging vs production

| Topic | Dev | Staging | Production |
|---|---|---|---|
| Edition | Community or Aura Free | Same edition as prod | Enterprise or AuraDB Professional / Business Critical |
| Memory | Small fixed values | Same ratios as prod, smaller box | Calculated (see C.1) and load-tested |
| Auth | On (default) | On, real roles | On, RBAC, SSO where available |
| TLS | Off locally is acceptable | On | On for Bolt and HTTPS; HTTP disabled or internal only |
| Query log | Threshold low (e.g. 100ms) | Threshold as prod | Threshold 1s–2s, parameters masked or off |
| Backups | None | Test restores here | Scheduled online backups + restore tests |
| `server.default_listen_address` | `localhost` (default) | `0.0.0.0` behind firewall | `0.0.0.0` behind firewall / private network |

### B.8 Validate configuration before restarting

```bash
# Checks neo4j.conf for unknown keys and invalid values ⚠️ VERIFY command name in your version
bin/neo4j-admin server validate-config

# Ask Neo4j for a memory recommendation for this machine and these databases
bin/neo4j-admin server memory-recommendation --docker   # --docker prints env-var form

# See what the running server actually uses (Cypher)
SHOW SETTINGS YIELD name, value, isDynamic WHERE name STARTS WITH 'server.memory';
```

Unknown keys in `neo4j.conf` cause startup to fail by default (strict validation), which protects you from typos ⚠️ VERIFY (`server.config.strict_validation.enabled`, default `true`).

**Official docs:** [Installation](https://neo4j.com/docs/operations-manual/current/installation/) · [Docker](https://neo4j.com/docs/operations-manual/current/docker/) · [Kubernetes](https://neo4j.com/docs/operations-manual/current/kubernetes/) · [Configuration — neo4j.conf](https://neo4j.com/docs/operations-manual/current/configuration/neo4j-conf/)

---

## C. Configuration Reference

### C.0 Configuration layers

| Layer | How you set it | Change scope |
|---|---|---|
| `neo4j.conf` (or Docker env vars) | Edit file, restart | restart (most memory, network, thread settings) |
| Dynamic settings | `CALL dbms.setConfigValue('db.transaction.timeout', '30s')` | dynamic (not persisted to the file; also edit `neo4j.conf`) |
| Per database | `CREATE / ALTER DATABASE ... SET OPTION ...` / `SET DEFAULT LANGUAGE` | dynamic (some options only at create time) |
| Per transaction | Driver transaction config: `timeout`, `metadata` | session-level |
| Per query | `CYPHER 25 runtime=parallel ...` prefixes, `USING INDEX` hints | session-level (per query) |
| Aura | Aura console / API: instance size, Cypher version org setting | managed-service only / not configurable (managed) |

List which settings are dynamic:

```cypher
SHOW SETTINGS YIELD name, value, isDynamic WHERE isDynamic RETURN name, value ORDER BY name;
```

> Version note: Neo4j 5 renamed almost every setting (`dbms.memory.heap.max_size` became `server.memory.heap.max_size`, and so on). Blog posts written for 4.x use old names that fail strict validation in 5.x and 2025.x+. The prefixes are: `server.*` (this server), `db.*` (each database), `dbms.*` (whole DBMS or cluster), `initial.*` (only used when something is first created).

### C.1 Memory

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `server.memory.pagecache.size` | Off-heap cache for store files and native indexes | bytes (`k`/`m`/`g`) | Unset: heuristic at startup (about 50% of RAM minus heap ⚠️ VERIFY) (2026.11) | (store + native index size) × 1.2, from `memory-recommendation` | restart | Read latency, disk I/O | Always set explicitly in production and containers | Too big starves heap and OS |
| `server.memory.heap.initial_size` | JVM starting heap | bytes | Unset: JVM heuristic (2026.11) | Same as `max_size` | restart | GC behaviour | Always set equal to max | None worth having |
| `server.memory.heap.max_size` | JVM maximum heap | bytes | Unset: JVM heuristic (2026.11) | 8–31 GB on a dedicated server; 1–4 GB for small installs | restart | Query concurrency, tx state, GDS | Heap OOM, long GC | Above ~31 GB loses compressed pointers; bigger heaps mean longer pauses |
| `dbms.memory.transaction.total.max` | Cap on memory for **all** running transactions on the server | bytes | Unset = 70% of heap (2026.11) | Leave default; lower if GDS or other heap users share the JVM | dynamic | OOM protection | Heap OOMs under concurrency | Too low rejects legit queries |
| `db.memory.transaction.total.max` | Cap for all transactions **in one database** | bytes | `0B` = unlimited (min 10 MiB) | Set per DB on multi-tenant servers | dynamic | Noisy-neighbour control | Several DBs on one server | Extra tuning |
| `db.memory.transaction.max` | Cap for **one** transaction | bytes | `0B` = unlimited (min 1 MiB) | 1–2 GB on a 16 GB heap | dynamic | Stops one runaway query | Always set in shared prod | Big imports need batching |
| `dbms.memory.tracking.enable` | Track allocations per transaction | boolean | `true` | `true` | restart ⚠️ VERIFY | Needed for the limits above and `SHOW TRANSACTIONS` memory columns | Rarely | Tiny overhead |
| `db.memory.pagecache.warmup.enable` | Reload the previously hot pages after restart | boolean | `true` | `true` | restart ⚠️ VERIFY | Fast "warm" restarts | Keep on | Warmup I/O right after start |
| `db.memory.pagecache.warmup.preload` | Load the **whole** store into the page cache at start | boolean | `false` | `true` only when page cache ≥ store | restart ⚠️ VERIFY | Cold-start latency | Page cache holds everything | Long startup I/O |
| `server.memory.pagecache.directio` | Bypass the OS file cache for store files (Linux) | boolean | `false` | `false` | restart | Double caching | Large dedicated servers, after testing | Needs page cache sized right |
| `server.memory.pagecache.flush.buffer.enabled` | Batch page writes during checkpoints | boolean | `false` | `true` on slow disks after testing | dynamic | Checkpoint speed | Long checkpoints | More memory during flush |
| `server.memory.pagecache.flush.buffer.size_in_pages` | Size of that flush buffer | pages (1–512) | `128` | `128` | dynamic | Checkpoint I/O pattern | Tuning checkpoints | — |
| `server.memory.query_cache.per_db_cache_num_entries` | Plan cache entries per database | count | `1000` | `1000`; raise if `query cache misses` grow with many distinct queries | dynamic | Planning CPU | Many distinct parameterised queries | Heap use |

```properties
# neo4j.conf — memory for a dedicated 32 GB server, store ≈ 15 GB
server.memory.heap.initial_size=8g
server.memory.heap.max_size=8g           # initial = max avoids heap resizing pauses
server.memory.pagecache.size=18g         # 15 GB store x 1.2
# leaves ~6 GB for OS, Lucene/vector indexes and off-heap buffers

db.memory.transaction.max=1g             # one query cannot eat the heap
# dbms.memory.transaction.total.max left at default (70% of heap)
db.memory.pagecache.warmup.enable=true
```

**The memory sizing rule in one line:** OS reserve (1 GB+, more if you use Lucene/vector indexes) + heap + page cache ≤ RAM, with swap turned off.

### C.2 CPU, parallelism and threads

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `server.threads.worker_count` | Worker threads for query execution (parallel runtime, etc.) | count | Number of processors (500 if > 500 CPUs) | Default | restart | CPU usage | Sharing the host with other services | Fewer = less parallelism |
| `server.cypher.parallel.worker_limit` | Max workers one parallel-runtime query may use | count | `0` (= all available) (Enterprise) | Half the cores on mixed workloads | restart | Analytics speed vs fairness | Parallel queries starve OLTP | Lower = slower analytics |
| `server.bolt.thread_pool_min_size` | Bolt threads kept alive when idle | count | `5` | Default | restart | Burst latency | Very bursty traffic | Idle threads use a little memory |
| `server.bolt.thread_pool_max_size` | Max Bolt threads = max **concurrently busy** connections | count | `400` | Default; lower on small boxes (e.g. 4 × cores) | restart | Concurrency, heap | Too many concurrent queries thrash CPU | Too low = requests queue/fail |
| `server.bolt.thread_pool_keep_alive` | How long idle Bolt threads above min are kept | duration | `5m` | Default | restart | Thread churn | Rarely | — |
| `dbms.cypher.planner` | Planner choice | enum | `DEFAULT` (cost) | Default | restart ⚠️ VERIFY | Plan quality | Never in practice | — |
| `dbms.cypher.min_replan_interval` | Minimum time before a cached plan may be re-planned | duration | `10s` | Default | dynamic ⚠️ VERIFY | Planning CPU vs plan freshness | Plans flip often | Stale plans |

```properties
# CPU / threads — 8 vCPU server shared by OLTP and occasional analytics
# server.threads.worker_count left at default (= processors)
server.cypher.parallel.worker_limit=4      # one analytics query may use at most 4 workers
server.bolt.thread_pool_max_size=200       # 8 cores do not run 400 busy queries well
```

### C.3 Connections and network

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `server.default_listen_address` | Interface all connectors bind to | address | `localhost` | `0.0.0.0` on servers behind a firewall | restart | Reachability, security | Any remote access | Exposed if no firewall |
| `server.default_advertised_address` | Address advertised to drivers and cluster peers | address | `localhost` ⚠️ VERIFY | The DNS name clients use | restart | Routing tables | Clusters, Docker, K8s | Wrong value breaks `neo4j://` routing |
| `server.bolt.enabled` | Turn Bolt on/off | boolean | `true` | `true` | restart | — | — | — |
| `server.bolt.listen_address` | Bolt port | address | `:7687` ⚠️ VERIFY | Default | restart | — | Port clash | — |
| `server.http.enabled` / `server.https.enabled` | HTTP (7474) / HTTPS (7473) | boolean | HTTP `true`, HTTPS `false` ⚠️ VERIFY | Prod: HTTPS on, HTTP off or internal | restart | Browser, Query API | Production hardening | Browser needs one of them |
| `server.bolt.connection_keep_alive` | Server-side keep-alive check interval for idle Bolt connections | duration | `1m` | Default | restart ⚠️ VERIFY | Detects dead clients | Firewalls dropping idle TCP | More pings |
| `server.bolt.tls_level` | `DISABLED`, `OPTIONAL`, `REQUIRED` | enum | `DISABLED` ⚠️ VERIFY | `REQUIRED` in prod | restart | Security | Always in prod | TLS CPU cost (small) |

```properties
server.default_listen_address=0.0.0.0
server.default_advertised_address=graph1.foodrun.internal
server.bolt.listen_address=:7687
server.http.enabled=false          # Browser over HTTPS only
server.https.enabled=true
server.bolt.tls_level=REQUIRED
```

### C.4 Disk and storage

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `db.format` | Store format for **new** databases | enum | `block` (2026.11; Community switched from `aligned` in 2026.11) | `block` | restart (applies to new DBs) | Traversal efficiency, limits | Never go back to deprecated formats | `block` needs a migration for old stores |
| `server.directories.data` | Data folder | path | `data` | Fast local SSD / NVMe | restart | I/O latency | Always on a dedicated volume | — |
| `server.directories.transaction.logs.root` | Transaction log folder | path | `data/transactions` | Separate volume if disks are slow | restart | Commit latency | High write volume | More volumes to manage |
| `db.tx_log.rotation.size` | Size of one transaction log file | bytes | `256MiB` (min 128 KiB) | Default | dynamic | Number of files | Rarely | — |
| `db.tx_log.rotation.retention_policy` | How much transaction log to keep | `N files` / `N days` / size / `keep_all` / `false` | `2 days 2G` | Enough to cover the time between backups (differential backups and secondaries read from it) | dynamic | Disk space, backup/catch-up | Disk filling up, or diff backups failing | Too little = full backups and full store copies |
| `db.tx_log.preallocate` | Preallocate log files | boolean | `true` | `true` (set `false` on some network/CoW file systems) | dynamic | Write latency | ZFS/btrfs/thin volumes | — |

> ⚠️ Danger: Never delete files in `data/transactions/` by hand to free disk. Neo4j needs them for recovery. Lower `db.tx_log.rotation.retention_policy` instead and let Neo4j prune at the next checkpoint.

```properties
server.directories.data=/var/lib/neo4j/data
server.directories.transaction.logs.root=/var/lib/neo4j/txlogs   # separate NVMe volume
db.tx_log.rotation.retention_policy=1 days 4G                     # nightly full + hourly diff backups
```

### C.5 Cache (plan cache)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `server.memory.query_cache.per_db_cache_num_entries` | Cached plans per database | count | `1000` | Default | dynamic | Planning CPU | Many distinct query shapes | Heap |
| `server.memory.query_cache.sharing_enabled` | One shared plan cache for all DBs instead of one per DB | boolean | `false` | `true` on servers with many small DBs | restart | Heap use | Dozens of databases | Hot DB can evict others' plans |
| `server.memory.query_cache.shared_cache_num_entries` | Size of the shared cache | count | `1000` | Number of DBs × typical distinct queries | dynamic | Planning CPU | With sharing enabled | Heap |
| `server.db.query_cache_size` | Old name (deprecated in 5.7) | count | `1000` | Do not use | — | — | Replace it | — |

```properties
server.memory.query_cache.per_db_cache_num_entries=2000   # FoodRun has ~1,200 distinct parameterised queries
```

The page cache is covered in C.1 and section E.

### C.6 Query execution

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `db.query.default_language` | Cypher version for new queries when none is given | `CYPHER_5` / `CYPHER_25` | `CYPHER_5` if unset; shipped `neo4j.conf` sets `CYPHER_25` for new installs from 2026.02 | `CYPHER_25` for new projects | restart ⚠️ VERIFY (per-DB override is dynamic) | Feature set | Upgrading an existing app | Cypher 5 apps may need small rewrites |
| `dbms.cypher.planner` | Planner | enum | `DEFAULT` | Default | restart ⚠️ VERIFY | Plans | Never | — |
| `dbms.cypher.min_replan_interval` | Re-plan throttle | duration | `10s` | Default | dynamic ⚠️ VERIFY | Plan freshness | — | — |
| Per-query `runtime=` | Choose `slotted`, `pipelined`, `parallel` | prefix | Planner chooses (pipelined in Enterprise) | Only for analytics (`CYPHER runtime=parallel`) | session-level | CPU spread | Big read-only analytics | Parallel uses many cores for one query |

```cypher
// Per-query choices
CYPHER 25 runtime=parallel
MATCH (z:Zone)<-[:IN_ZONE]-(r:Restaurant)<-[:FROM]-(o:Order)
RETURN z.name, count(o) AS orders ORDER BY orders DESC;
```

### C.7 Transactions

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `db.transaction.timeout` | Server-side max run time per transaction | duration | `0s` (no limit) | `30s`–`120s` for OLTP databases | dynamic | Runaway queries, held locks | Always set in prod | Long legit jobs need a per-tx override |
| `db.transaction.concurrent.maximum` | Max concurrent transactions per database | count | `1000` | Default | dynamic | Overload protection | Extreme concurrency | Rejections when hit |
| `db.lock.acquisition.timeout` | Max wait for a lock | duration | `0s` (wait forever, deadlock detection still applies) | `10s`–`30s` | dynamic | Lock pile-ups | Hot nodes (e.g. one busy Restaurant) | Fast failures instead of waits |
| `db.shutdown_transaction_end_timeout` | Grace period for running transactions at shutdown | duration | `10s` | Default | restart ⚠️ VERIFY | Clean shutdown | Long batch jobs | — |
| `db.memory.transaction.max` | Per-transaction memory cap (see C.1) | bytes | `0B` | 1–2 GB | dynamic | OOM safety | Always in shared prod | — |

```properties
db.transaction.timeout=60s
db.lock.acquisition.timeout=15s
db.memory.transaction.max=1g
```

### C.8 Replication and clustering (Enterprise)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `initial.server.mode_constraint` | Which roles this server may host: `PRIMARY`, `SECONDARY`, `NONE` | enum | `NONE` (either) | `NONE`; `SECONDARY` for read-only servers | restart (first start) | Placement | Dedicated read servers | Less placement freedom |
| `dbms.cluster.endpoints` (discovery) | Addresses of servers used to find the cluster | list | — ⚠️ VERIFY (name changed in 2025.x from `dbms.cluster.discovery.endpoints`) | List of all core servers | restart | Cluster formation | Always in a cluster | — |
| `initial.dbms.default_primaries_count` | Primaries for new databases by default | count | `1` ⚠️ VERIFY | `3` for production | restart (first start) | HA | Production clusters | More write latency |
| `initial.dbms.default_secondaries_count` | Secondaries for new DBs | count | `0` ⚠️ VERIFY | `0`, add when reads need it | restart (first start) | Read scale | — | Cost |
| `server.cluster.system_database_mode` | Whether this server hosts `system` as primary or secondary | enum | `PRIMARY` ⚠️ VERIFY | 3 stable servers as `PRIMARY`, rest `SECONDARY` | restart | Cluster metadata HA | Large clusters | — |
| `dbms.routing.reads_on_primaries_enabled` | Allow reads to be routed to primaries | boolean | `true` ⚠️ VERIFY | Default | dynamic ⚠️ VERIFY | Read spread | Keep writer free | Fewer read targets |
| `dbms.routing.reads_on_writers_enabled` | Allow reads on the current writer | boolean | `false` ⚠️ VERIFY | Default | dynamic ⚠️ VERIFY | Writer load | Tiny clusters | Writer contention |

```properties
# Server 1 of a 3-primary cluster
initial.server.mode_constraint=NONE
dbms.cluster.endpoints=graph1.foodrun.internal:6000,graph2.foodrun.internal:6000,graph3.foodrun.internal:6000   # ⚠️ VERIFY port/name
initial.dbms.default_primaries_count=3
server.default_advertised_address=graph1.foodrun.internal
```

### C.9 Timeouts and checkpoints (background jobs)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `db.checkpoint` | Checkpoint policy: `PERIODIC`, `CONTINUOUS`, `VOLUME`, `VOLUMETRIC` | enum | `PERIODIC` | Default | restart | Recovery time vs I/O | Large write workloads (try `VOLUME`) ⚠️ VERIFY Enterprise-only policies | — |
| `db.checkpoint.interval.time` | Time between checkpoints | duration | `15m` | Default | restart | Recovery time | Long recoveries | Shorter = more I/O |
| `db.checkpoint.interval.tx` | Transactions between checkpoints | count | `100000` | Default | restart | Same | — | — |
| `db.checkpoint.interval.volume` | Log volume between checkpoints | bytes | `250.00MiB` | Default | restart | Same | — | — |
| `db.checkpoint.iops.limit` | Max I/O ops per second for checkpointing | IOPS | `600` (Enterprise) | Raise on NVMe (e.g. 2000) or `-1` for unlimited ⚠️ VERIFY | dynamic | Checkpoint length vs foreground I/O | Checkpoints take too long | Higher = more I/O competition |
| `db.transaction.timeout` | See C.7 | | | | | | | |

```properties
db.checkpoint.iops.limit=2000      # NVMe can take it; shortens checkpoints
```

### C.10 Logging

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `db.logs.query.enabled` | Query log level: `OFF`, `INFO` (only above threshold), `VERBOSE` (all) | enum | `VERBOSE` | `INFO` in prod | dynamic | Disk, CPU | Always review in prod | `OFF` hides slow queries |
| `db.logs.query.threshold` | Log queries slower than this (with `INFO`) | duration | `0s` | `1s` OLTP; `100ms` while tuning | dynamic | Log volume | Tuning sessions | Too low = huge logs |
| `db.logs.query.parameter_logging_enabled` | Log query parameters | boolean | `true` | `false` where parameters hold personal data | dynamic | Privacy, debug detail | GDPR / PII | Harder to reproduce queries |
| `db.logs.query.transaction.enabled` | Log transaction start/commit | enum | `OFF` ⚠️ VERIFY | `OFF` | dynamic | Volume | Debugging long transactions | — |
| Log rotation | `conf/server-logs.xml` (Log4j2) | — | Rotates by size, keeps a few files ⚠️ VERIFY | Default | restart | Disk | Disk filling | — |

```properties
db.logs.query.enabled=INFO
db.logs.query.threshold=1s
db.logs.query.parameter_logging_enabled=false     # FoodRun parameters include phone numbers
```

### C.11 Security

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `dbms.security.auth_enabled` | Require login | boolean | `true` | `true` | restart | Security | Never turn off outside a laptop | — |
| `dbms.security.auth_minimum_password_length` | Minimum password length | count | `8` (planned to rise to 16 after the next LTS) | `16` now | restart ⚠️ VERIFY | Security | Now, to get ahead of the change | — |
| `dbms.security.procedures.unrestricted` | Procedures allowed full internal access | list | Unset | Only what you need, e.g. `apoc.*` subsets, `gds.*` | restart | Attack surface | When a plugin asks for it | Over-broad lists are risky |
| `dbms.security.procedures.allowlist` | Which procedures can load at all | list | `*` | Explicit list in prod | restart | Attack surface | Hardening | Must update with new plugins |
| `dbms.security.auth_lock_time` / max failed attempts | Brute-force lockout | duration / count | `5s` / `3` ⚠️ VERIFY | Default | restart | Security | — | — |
| `dbms.ssl.policy.bolt.enabled` | TLS for Bolt | boolean | `false` | `true` in prod | restart | Encryption | Always in prod | Cert management |

```properties
dbms.security.auth_minimum_password_length=16
dbms.security.procedures.allowlist=apoc.coll.*,apoc.load.*,apoc.periodic.*,gds.*
dbms.security.procedures.unrestricted=gds.*
```

### C.12 Metrics (monitoring endpoints)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `server.metrics.enabled` | Collect metrics | boolean | `true` (Enterprise) | `true` | restart | Visibility | — | Tiny overhead |
| `server.metrics.prometheus.enabled` | Expose a Prometheus endpoint | boolean | `false` | `true` | restart | Scraping | Using Prometheus | Open port |
| `server.metrics.prometheus.endpoint` | Endpoint address | host:port | `localhost:2004` | `0.0.0.0:2004` behind firewall | restart | — | Remote scraping | Exposure |
| `server.metrics.csv.enabled` | Write CSV metric files | boolean | `true` | `false` if you use Prometheus | restart | Disk | Prometheus in place | Lose local history |
| `server.metrics.csv.interval` | CSV write interval | duration | `30s` | Default | restart | Disk | — | — |
| `server.metrics.jmx.enabled` | JMX metrics | boolean | `true` | Default | restart | — | — | — |
| `server.metrics.filter` | Which metrics to publish (globs) | list | A built-in list of the most useful metrics | Default; add e.g. `*bolt*` | restart | Volume | Need more detail | More series |

```properties
server.metrics.prometheus.enabled=true
server.metrics.prometheus.endpoint=0.0.0.0:2004
server.metrics.csv.enabled=false
```

Metrics endpoints are an Enterprise feature; Community has only the logs, `SHOW` commands and JMX basics ⚠️ VERIFY.

### C.13 Resource limits (summary)

| Limit | Setting / command | Default | Starting point |
|---|---|---|---|
| Memory per transaction | `db.memory.transaction.max` | unlimited | 1–2 GB |
| Memory per database | `db.memory.transaction.total.max` | unlimited | Share of heap per DB |
| Memory per server | `dbms.memory.transaction.total.max` | 70% of heap | Default |
| Run time per transaction | `db.transaction.timeout` | unlimited | 30–120s |
| Lock wait | `db.lock.acquisition.timeout` | unlimited | 10–30s |
| Concurrent transactions per DB | `db.transaction.concurrent.maximum` | 1000 | Default |
| Busy connections | `server.bolt.thread_pool_max_size` | 400 | 25–50 per core |
| Parallel workers per query | `server.cypher.parallel.worker_limit` | 0 (all) | Half the cores |
| Databases per server (Community) | Fixed | `system` + 1 | — |
| Databases per Aura instance | Tier limit | Free/Professional: 1; Business Critical: up to 100; VDC: up to 250 | — |

**Official docs:** [Configuration settings](https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/) · [Memory configuration](https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/) · [Dynamic settings](https://neo4j.com/docs/operations-manual/current/configuration/dynamic-settings/)

---

## D. Connection Management & Pooling

**The short version.** Neo4j has no separate pooler like PgBouncer. The pool lives **inside the official driver**. You create **one driver object per application process**. It opens and reuses Bolt connections, routes reads and writes in a cluster, and retries failed transactions for you. Sessions are cheap and short-lived. Open one per unit of work and close it.

### D.1 The connection model in plain words

| Piece | What it is | Lifetime | Thread-safe? |
|---|---|---|---|
| **Driver** | Holds the connection pool and the routing table | Whole application (singleton) | Yes |
| **Session** | A short "conversation" that borrows connections from the pool, tracks bookmarks | One request / unit of work | No (one thread at a time) |
| **Transaction** | One atomic unit of work inside a session | Milliseconds to seconds | No |
| **Bolt connection** | One TCP connection to one server | Pooled, reused, closed after `max_connection_lifetime` | Owned by the driver |
| **Bolt worker thread** (server) | Server thread that runs work for a connection while it is busy | Only while a transaction/query is active | — |

A key fact: a Bolt **idle** connection does **not** hold a server thread. Threads are only bound while a connection has active work. So `server.bolt.thread_pool_max_size=400` limits *busy* connections, not total open connections.

### D.2 The 8 pooling questions

| # | Question | Supported? | How | Config | Command / code |
|---|---|---|---|---|---|
| 1 | Is there built-in connection pooling? | Yes (in the driver) | Every official driver pools Bolt connections per server | `max_connection_pool_size` (Python), `withMaxConnectionPoolSize` (Java), `maxConnectionPoolSize` (JS), `MaxConnectionPoolSize` (Go/.NET) | `GraphDatabase.driver(uri, auth=..., max_connection_pool_size=50)` |
| 2 | Is there an external pooler? | No official one; not needed | Drivers already pool and route. For serverless use, keep the driver in a global and reuse it between invocations | — | — |
| 3 | What are the server-side connection limits? | Yes | No hard "max connections" setting. Busy connections are limited by the Bolt thread pool; concurrent transactions by `db.transaction.concurrent.maximum` | `server.bolt.thread_pool_max_size` (400), `db.transaction.concurrent.maximum` (1000) | `SHOW SETTINGS YIELD * WHERE name STARTS WITH 'server.bolt'` |
| 4 | Pool size defaults? | Yes | Python: 100 connections **per server host**; acquire timeout 60s. Other drivers: similar ⚠️ VERIFY exact defaults per language | Driver config | See D.4 |
| 5 | Idle timeout / liveness? | Yes | Driver: `liveness_check_timeout` (off by default; set to test connections idle longer than X before use), `max_connection_lifetime` 1h, TCP `keep_alive` on. Server: `server.bolt.connection_keep_alive` 1m | Driver + server | `liveness_check_timeout=30` |
| 6 | Read/write splitting? | Yes (Enterprise cluster / Aura) | `neo4j://` scheme gets a routing table; `execute_read` → secondaries (or other readers), `execute_write` → the writer (leader) | URI scheme + transaction function type | `session.execute_read(fn)` / `driver.execute_query(q, routing_="r")` |
| 7 | Connection retries and failover? | Yes | Managed transactions (`execute_read` / `execute_write` / `execute_query`) retry transient errors and leader switches automatically, with backoff | `max_transaction_retry_time` (30s default ⚠️ VERIFY) | Use transaction functions; avoid `session.run()` for important writes |
| 8 | How do I see current connections? | Yes | `SHOW TRANSACTIONS` shows active transactions with client address; `CALL dbms.listConnections()` lists Bolt connections (Enterprise) ⚠️ VERIFY deprecation status; metrics `neo4j.dbms.bolt.connections_*` | Metrics enabled | `CALL dbms.listConnections()` |

### D.3 URI schemes

| Scheme | Routing? | Encryption | Use it for |
|---|---|---|---|
| `neo4j://host:7687` | Yes (gets routing table) | None | Clusters on a private network, also fine for single servers |
| `neo4j+s://host:7687` | Yes | TLS, full certificate check | **Aura** and production with real certificates |
| `neo4j+ssc://host:7687` | Yes | TLS, self-signed accepted | Testing TLS with self-signed certs |
| `bolt://host:7687` | No (direct to one server) | None | Local dev, tools that must hit one specific server |
| `bolt+s://`, `bolt+ssc://` | No | TLS | Direct + encrypted |

Prefer `neo4j://` (or `neo4j+s://`) even for a single server. Then moving to a cluster needs no code change.

### D.4 Driver configuration by language

**Python** (`neo4j` package; add `neo4j-rust-ext` for faster encoding)

```python
# foodrun/graph.py — one driver per process
from neo4j import GraphDatabase

driver = GraphDatabase.driver(
    "neo4j+s://graph.foodrun.internal:7687",
    auth=("foodrun_app", "read-from-secret-store"),
    max_connection_pool_size=50,          # default 100 per host
    connection_acquisition_timeout=10.0,  # default 60s; fail fast under overload
    connection_timeout=5.0,               # default 30s (TCP connect)
    max_connection_lifetime=1800,         # default 3600s; below any LB/firewall idle cut-off
    liveness_check_timeout=30,            # default None; test connections idle > 30s
    max_transaction_retry_time=15.0,      # default 30s
)
driver.verify_connectivity()              # fail at startup, not on the first request

def orders_for_customer(customer_id: str):
    records, summary, keys = driver.execute_query(
        """
        MATCH (:Customer {id: $customerId})-[:PLACED]->(o:Order)
        RETURN o.id AS id, o.total AS total
        ORDER BY o.placedAt DESC LIMIT 20
        """,
        customerId=customer_id,
        database_="foodrun",              # always name the database: saves a round trip
        routing_="r",                     # read → may go to a secondary
    )
    return records
```

**Java** (`org.neo4j.driver:neo4j-java-driver`)

```java
Driver driver = GraphDatabase.driver(
    "neo4j+s://graph.foodrun.internal:7687",
    AuthTokens.basic("foodrun_app", secret),
    Config.builder()
        .withMaxConnectionPoolSize(50)
        .withConnectionAcquisitionTimeout(10, TimeUnit.SECONDS)
        .withConnectionTimeout(5, TimeUnit.SECONDS)
        .withMaxConnectionLifetime(30, TimeUnit.MINUTES)
        .withConnectionLivenessCheckTimeout(30, TimeUnit.SECONDS)
        .withMaxTransactionRetryTime(15, TimeUnit.SECONDS)
        .build());

try (Session session = driver.session(SessionConfig.forDatabase("foodrun"))) {
    long count = session.executeRead(tx ->
        tx.run("MATCH (:Zone {id: $zoneId})<-[:IN_ZONE]-(r:Restaurant) RETURN count(r) AS n",
               Map.of("zoneId", "z-12")).single().get("n").asLong());
}
```

**Node.js** (`neo4j-driver`)

```javascript
import neo4j from 'neo4j-driver';

export const driver = neo4j.driver(
  'neo4j+s://graph.foodrun.internal:7687',
  neo4j.auth.basic('foodrun_app', process.env.NEO4J_PASSWORD),
  {
    maxConnectionPoolSize: 50,
    connectionAcquisitionTimeout: 10_000,   // ms
    connectionTimeout: 5_000,               // ms
    maxConnectionLifetime: 30 * 60 * 1000,  // ms
    disableLosslessIntegers: true,          // return JS numbers (safe if values < 2^53)
  }
);

const { records } = await driver.executeQuery(
  'MATCH (r:Restaurant {id: $restaurantId})-[:SERVES]->(m:MenuItem) RETURN m.name AS name',
  { restaurantId: 'r-42' },
  { database: 'foodrun', routing: neo4j.routing.READ }
);
```

**Go** (`github.com/neo4j/neo4j-go-driver/v5`) ⚠️ VERIFY module major version for 2026 drivers

```go
driver, err := neo4j.NewDriverWithContext(
    "neo4j+s://graph.foodrun.internal:7687",
    neo4j.BasicAuth("foodrun_app", secret, ""),
    func(c *config.Config) {
        c.MaxConnectionPoolSize = 50
        c.ConnectionAcquisitionTimeout = 10 * time.Second
        c.SocketConnectTimeout = 5 * time.Second
        c.MaxConnectionLifetime = 30 * time.Minute
    })
defer driver.Close(ctx)

result, err := neo4j.ExecuteQuery(ctx, driver,
    "MATCH (c:Courier {id: $courierId})-[:WORKS_IN]->(z:Zone) RETURN z.name AS zone",
    map[string]any{"courierId": "c-7"},
    neo4j.EagerResultTransformer,
    neo4j.ExecuteQueryWithDatabase("foodrun"),
    neo4j.ExecuteQueryWithReadersRouting())
```

**.NET** (`Neo4j.Driver`)

```csharp
var driver = GraphDatabase.Driver(
    "neo4j+s://graph.foodrun.internal:7687",
    AuthTokens.Basic("foodrun_app", secret),
    o => o.WithMaxConnectionPoolSize(50)
          .WithConnectionAcquisitionTimeout(TimeSpan.FromSeconds(10))
          .WithConnectionTimeout(TimeSpan.FromSeconds(5))
          .WithMaxConnectionLifetime(TimeSpan.FromMinutes(30)));

var result = await driver.ExecutableQuery(
        "MATCH (o:Order {id: $orderId})-[:FROM]->(r:Restaurant) RETURN r.name AS name")
    .WithParameters(new { orderId = "o-1001" })
    .WithConfig(new QueryConfig(database: "foodrun", routing: RoutingControl.Readers))
    .ExecuteAsync();
```

### D.5 Pool sizing rule

Start from the server side, then divide.

1. **Server budget.** Busy connections the server can serve well ≈ 4–8 × CPU cores for short OLTP queries (well under the 400 thread ceiling on small servers).
2. **Per app instance.** `max_connection_pool_size` ≈ server budget ÷ number of app instances (per server in the cluster, because the pool is **per host**).
3. **Check against concurrency.** It should be ≥ the peak number of concurrent requests in one app instance that touch Neo4j.

**FoodRun example:** a primary with 8 cores, budget ≈ 50 busy connections. Six API pods → about 8–10 connections per pod. Set `max_connection_pool_size=10` and `connection_acquisition_timeout=5s`, so overload shows up as fast errors rather than piled-up requests.

> ⚠️ Danger: Creating a new driver per request (common in serverless and in quick scripts) throws away the pool, the routing table and TLS sessions every time. It multiplies connection setup cost and can exhaust server file handles. Create the driver once, at start-up or in a module-level global.

### D.6 Transaction functions: why they matter

| Style | Retries? | Routing? | Use for |
|---|---|---|---|
| `driver.execute_query()` | Yes | `routing_` parameter | Most single queries (simplest) |
| `session.execute_read(fn)` / `execute_write(fn)` | Yes | By function type | Several queries in one transaction |
| `session.begin_transaction()` | No | Session default | When you need manual control |
| `session.run()` (auto-commit) | No | Session default | `CALL { } IN TRANSACTIONS`, `LOAD CSV` with periodic commits, admin commands |

A transaction function may run more than once. Keep it **idempotent** (use `MERGE`, or check before you create) and do not call external services from inside it.

### D.7 Causal consistency with bookmarks

In a cluster, a write goes to the leader and a later read could hit a secondary that has not caught up yet. Bookmarks fix this:

- Inside one session, the driver passes bookmarks automatically. Reads after writes in the same session see your writes.
- `execute_query` uses a shared **bookmark manager** on the driver by default, so successive `execute_query` calls are causally chained ⚠️ VERIFY.
- Across services, pass bookmark strings along with the request.

```python
with driver.session(database="foodrun") as s:
    s.execute_write(lambda tx: tx.run(
        "MATCH (o:Order {id: $orderId}) SET o.status = 'DELIVERED'", orderId="o-1001").consume())
    # This read waits until the server it hits has applied the write above
    status = s.execute_read(lambda tx: tx.run(
        "MATCH (o:Order {id: $orderId}) RETURN o.status AS s", orderId="o-1001").single()["s"])
```

### D.8 Timeouts at a glance

| Timeout | Where | Default | Starting point |
|---|---|---|---|
| TCP connect | Driver `connection_timeout` | 30s | 5s |
| Wait for a pool connection | Driver `connection_acquisition_timeout` | 60s | 5–10s |
| Retry window for managed tx | Driver `max_transaction_retry_time` | 30s ⚠️ VERIFY | 10–15s for APIs |
| Per-transaction run time | Driver tx config `timeout=` **or** server `db.transaction.timeout` | Server 0s (none) | 30–60s server; lower per query |
| Lock wait | Server `db.lock.acquisition.timeout` | 0s (none) | 10–30s |
| Connection max age | Driver `max_connection_lifetime` | 3600s | Below load balancer idle timeout |

```python
from neo4j import unit_of_work

@unit_of_work(timeout=5, metadata={"app": "foodrun-api", "endpoint": "menu"})
def get_menu(tx, restaurant_id):
    return tx.run("MATCH (:Restaurant {id: $rid})-[:SERVES]->(m) RETURN m.name AS name",
                  rid=restaurant_id).data()
```

The `metadata` shows up in `SHOW TRANSACTIONS` and in the query log. Always set it in production. It turns "some query is slow" into "the menu endpoint is slow".

### D.9 Watching connections

```cypher
// Active transactions: who, what, how long, how much memory
SHOW TRANSACTIONS YIELD transactionId, database, currentQuery, clientAddress,
     elapsedTime, status, allocatedBytes, metaData
WHERE elapsedTime > duration('PT2S')
RETURN * ORDER BY elapsedTime DESC;

// Kill one that is stuck
TERMINATE TRANSACTIONS 'foodrun-transaction-1234';
```

Metrics to watch (Enterprise, see J): `neo4j.dbms.bolt.connections_opened`, `connections_closed`, `connections_running`, `connections_idle`, `messages_received`, `accumulated_queue_time` ⚠️ VERIFY exact metric names in your version.

### D.10 Full example: FoodRun order service

```python
# One driver, managed transactions, batching, timeouts and metadata in one place.
import atexit
from neo4j import GraphDatabase, unit_of_work

driver = GraphDatabase.driver(
    "neo4j+s://graph.foodrun.internal:7687",
    auth=("foodrun_app", "read-from-secret-store"),
    max_connection_pool_size=10,
    connection_acquisition_timeout=5.0,
    liveness_check_timeout=30,
)
driver.verify_connectivity()
atexit.register(driver.close)

@unit_of_work(timeout=10, metadata={"app": "order-service", "op": "place_order"})
def _place_order(tx, order):
    tx.run(
        """
        MATCH (c:Customer {id: $customerId}), (r:Restaurant {id: $restaurantId})
        CREATE (o:Order {id: $orderId, placedAt: datetime(), status: 'PLACED'})
        CREATE (c)-[:PLACED]->(o)-[:FROM]->(r)
        WITH o
        UNWIND $items AS item
        MATCH (m:MenuItem {id: item.menuItemId})
        CREATE (o)-[:CONTAINS {qty: item.qty}]->(m)
        """,
        **order,
    ).consume()

def place_order(order: dict):
    with driver.session(database="foodrun") as session:
        session.execute_write(_place_order, order)   # retried on transient errors
```

**Official docs:** [Driver manuals](https://neo4j.com/docs/drivers-apis/) · [Python driver — performance](https://neo4j.com/docs/python-manual/current/performance/) · [Bolt thread pool](https://neo4j.com/docs/operations-manual/current/performance/bolt-thread-pool-configuration/) · [Connection URIs](https://neo4j.com/docs/python-manual/current/connect-advanced/)

---

## E. Caching & Resource Optimization

### E.1 The caches Neo4j has

| Cache | Where | Holds | Sized by | Label |
|---|---|---|---|---|
| **Page cache** | Off-heap (native memory) | Pages of node, relationship, property and native index files | `server.memory.pagecache.size` | Native |
| **Query plan cache** | JVM heap | Compiled plans for query strings | `server.memory.query_cache.per_db_cache_num_entries` | Native |
| **OS file cache** | Kernel | Lucene (full-text) and vector index files, plus anything the page cache does not hold | Whatever RAM is left | External (OS) |
| **Driver-side** | App | Nothing by default; your own app cache (Redis, in-process) | Your code | External |
| **Aura** | Managed | Page cache sizing is done for you by instance size | Instance size | Managed-service only |

There is **no result cache**. Every query runs again. If FoodRun's homepage shows "top 10 restaurants in your zone" to thousands of users, cache that result in the application.

### E.2 How the page cache works

- Store files are split into pages (8 KiB ⚠️ VERIFY for block format). A query that touches a node, relationship or property needs that page in the cache.
- **Hit**: page is in memory → nanoseconds to microseconds.
- **Fault**: page is read from disk → microseconds (NVMe) to milliseconds (network disk).
- When full, Neo4j evicts less-used pages. Writes mark pages dirty; checkpoints flush them.
- **Warmup** (`db.memory.pagecache.warmup.enable=true`) records which pages were hot and reloads them in the background after restart.

The goal for OLTP: **hit ratio ≥ 98–99%** after warm-up. Below about 95% with a busy workload, latency is dominated by disk.

### E.3 Sizing the page cache

```bash
# 1. Measure the store (per database folder)
du -sh /var/lib/neo4j/data/databases/foodrun

# 2. Let Neo4j calculate
bin/neo4j-admin server memory-recommendation --memory=32g
```

```cypher
// 3. In Cypher: store size per database (Enterprise; ⚠️ VERIFY procedure name/output)
CALL dbms.database.size('foodrun');
SHOW DATABASES YIELD name, currentStatus;
```

| Store vs RAM | What to do |
|---|---|
| Store + 20% fits in RAM after heap and OS | Size page cache to store × 1.2; optionally `warmup.preload=true` |
| Hot set fits, cold history does not | Size for hot set; accept faults on old data; consider archiving old orders |
| Hot set does not fit | Bigger RAM, faster disk (NVMe), or reduce data (prune properties, move blobs out) |

### E.4 Heap and GC

- Set `heap.initial_size = heap.max_size`.
- G1 is the default collector and is right for most cases. Do not tune GC flags until logs show a problem.
- Keep heap ≤ 31 GB so the JVM can use compressed pointers.
- Heap is used by: transaction state (uncommitted changes), query execution (sorting, aggregation, `collect()`), the plan cache, GDS projections, and Bolt buffers.
- Enable GC logs if you are investigating pauses:

```properties
server.jvm.additional=-Xlog:gc*,safepoint:file=logs/gc.log::filecount=5,filesize=20m
```

### E.5 Keeping transaction state small

Large writes keep all uncommitted changes on the heap. Break them up:

```cypher
// Backfill a 'cuisine' label for 2 million MenuItems in batches of 10,000.
// Must run as an auto-commit (implicit) transaction: session.run() or ":auto" in Browser.
MATCH (m:MenuItem) WHERE m.cuisine IS NOT NULL
CALL (m) {
  CALL apoc.create.addLabels(m, [m.cuisine]) YIELD node
  RETURN count(*) AS done
} IN TRANSACTIONS OF 10000 ROWS
  ON ERROR CONTINUE
  REPORT STATUS AS s
RETURN count(*) AS rows;
```

`CALL { ... } IN TRANSACTIONS` also supports `IN CONCURRENT TRANSACTIONS` (Neo4j 5.21+) for parallel batches. Be careful with lock contention when batches touch the same nodes.

### E.6 Application-side caching (External)

| Data | Cache it? | Why |
|---|---|---|
| Top restaurants per zone | Yes, 1–5 min TTL | Same answer for many users, expensive aggregation |
| A customer's last orders | Maybe, short TTL | Cheap with an index; cache only if very hot |
| Recommendations ("people who ordered X also ordered Y") | Yes, precompute nightly with GDS, store on nodes or in Redis | Graph algorithms are heavy |
| Courier live location | No | Changes every few seconds; keep it out of Neo4j or write in batches |

### E.7 Resource optimisation checklist

- [ ] Page cache sized from the real store size, not guessed.
- [ ] Heap initial = max, ≤ 31 GB.
- [ ] Per-transaction memory cap set (`db.memory.transaction.max`).
- [ ] Big writes batched with `IN TRANSACTIONS` or UNWIND.
- [ ] Unused indexes dropped (each one costs page cache and write time).
- [ ] Large text / binary values stored outside the graph (object storage), keep only a URL.
- [ ] Query cache big enough (no growing `replan`/miss counts).
- [ ] Swap disabled; `vm.swappiness=1` if you cannot disable.

**Official docs:** [Memory configuration](https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/) · [Page cache warmup](https://neo4j.com/docs/operations-manual/current/performance/page-cache-warmup/) · [GC tuning](https://neo4j.com/docs/operations-manual/current/performance/gc-tuning/) · [CALL subqueries in transactions](https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/)

---

## F. Performance Tuning

### F.1 The tuning order

Work top-down. Each step is usually worth more than all the steps after it.

1. **Model** — relationships that match your questions, no "super nodes" on the hot path.
2. **Indexes and constraints** — every `MATCH` should start from an indexed lookup.
3. **Queries** — parameters, `PROFILE`, fewer rows early, no accidental Cartesian products.
4. **Memory** — page cache holds the hot set; heap fits concurrency.
5. **Writes** — batching, fewer and shorter transactions, no lock hot spots.
6. **Hardware** — NVMe disks, enough RAM, then more cores.

### F.2 Index types

| Index | Label | Use for | FoodRun example |
|---|---|---|---|
| **Range** | Native | Equality, ranges, prefix, `IS NOT NULL`, ordering. The default general index | `CREATE INDEX order_placed FOR (o:Order) ON (o.placedAt)` |
| **Text** | Native | `CONTAINS`, `ENDS WITH` on strings (trigram based) | `CREATE TEXT INDEX restaurant_name_txt FOR (r:Restaurant) ON (r.name)` |
| **Point** | Native | Spatial distance and bounding box | `CREATE POINT INDEX restaurant_loc FOR (r:Restaurant) ON (r.location)` |
| **Token lookup** | Native | Find nodes by label / relationships by type. Two exist by default; do not drop them | (created automatically) |
| **Full-text** | Native (Lucene) | Language-aware search, fuzzy, scoring across several properties | `CREATE FULLTEXT INDEX menu_search FOR (m:MenuItem) ON EACH [m.name, m.description]` |
| **Vector** | Native | Similarity search on embeddings (HNSW) | See F.3 |
| **Composite range** | Native | Several properties together, equality on leading ones | `CREATE INDEX order_status_time FOR (o:Order) ON (o.status, o.placedAt)` |
| **Relationship property** | Native | Filtering on relationship properties | `CREATE INDEX delivered_minutes FOR ()-[d:DELIVERED]-() ON (d.minutes)` |

| Constraint | Edition | Effect |
|---|---|---|
| Property uniqueness | Community + Enterprise | Unique value; creates a backing range index |
| Property existence (`IS NOT NULL`) | Enterprise | Property must be present |
| Property type (`IS :: STRING`) | Enterprise | Property must have this type |
| Node / relationship key | Enterprise | Existence + uniqueness for a set of properties |

```cypher
// FoodRun baseline schema
CREATE CONSTRAINT customer_id IF NOT EXISTS FOR (c:Customer)  REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT order_id    IF NOT EXISTS FOR (o:Order)     REQUIRE o.id IS UNIQUE;
CREATE CONSTRAINT rest_id     IF NOT EXISTS FOR (r:Restaurant) REQUIRE r.id IS UNIQUE;
CREATE CONSTRAINT item_id     IF NOT EXISTS FOR (m:MenuItem)  REQUIRE m.id IS UNIQUE;
CREATE CONSTRAINT courier_id  IF NOT EXISTS FOR (c:Courier)   REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT zone_id     IF NOT EXISTS FOR (z:Zone)      REQUIRE z.id IS UNIQUE;

CREATE INDEX order_status_time IF NOT EXISTS FOR (o:Order) ON (o.status, o.placedAt);

SHOW INDEXES YIELD name, type, entityType, labelsOrTypes, properties, state, populationPercent;
```

> ⚠️ Danger: `MERGE` on a property without a uniqueness constraint (or key) is both slow (full label scan) and unsafe under concurrency: two transactions can each create "the same" node. Always create the constraint before you `MERGE` on that key.

### F.3 Vector indexes (Native)

```cypher
CREATE VECTOR INDEX menu_embedding IF NOT EXISTS
FOR (m:MenuItem) ON (m.embedding)
OPTIONS { indexConfig: {
  `vector.dimensions`: 1536,
  `vector.similarity_function`: 'cosine'
}};

// Cypher 25 SEARCH clause (2026.01+): "dishes similar to this text"
CYPHER 25
MATCH (m:MenuItem)
  SEARCH m IN (VECTOR INDEX menu_embedding FOR $queryVector LIMIT 10)
  SCORE AS score
MATCH (r:Restaurant)-[:SERVES]->(m)
RETURN m.name, r.name, score
ORDER BY score DESC;
```

| Setting | Default | Notes |
|---|---|---|
| `vector.dimensions` | none (required to be set for good plans) | 1–4096 |
| `vector.similarity_function` | `cosine` ⚠️ VERIFY | `cosine` or `euclidean` |
| `vector.quantization.enabled` | `true`, binary by default since 2026.08 | Smaller index, slight recall loss ⚠️ VERIFY option names |
| `vector.hnsw.m` | 16 | More links = better recall, more memory |
| `vector.hnsw.ef_construction` | 100 | Higher = better graph, slower build |

Vector indexes live outside the page cache (OS memory). Leave RAM for them. `db.index.vector.queryNodes()` still works but has been deprecated since 2026.04. Use `SEARCH` for new code.

### F.4 Reading a query plan

`EXPLAIN` shows the plan without running it. `PROFILE` runs it and shows real rows and **db hits** (units of storage work).

```cypher
PROFILE
MATCH (z:Zone {id: $zoneId})<-[:IN_ZONE]-(r:Restaurant)<-[:FROM]-(o:Order)
WHERE o.placedAt >= datetime() - duration('P7D')
RETURN r.name AS restaurant, count(o) AS orders
ORDER BY orders DESC LIMIT 10;
```

An annotated plan (simplified, read bottom-up):

```text
+-------------------+----------------------------------------+------+---------+
| Operator          | Details                                | Rows | DB Hits |
+-------------------+----------------------------------------+------+---------+
| ProduceResults    | restaurant, orders                     |   10 |       0 |
| Top               | orders DESC LIMIT 10                   |   10 |       0 |  <- sort only top N: good
| EagerAggregation  | r.name, count(o)                       |   84 |     168 |
| Filter            | o.placedAt >= ...                      | 9120 |   36480 |  <- filtering late
| Expand(All)       | (r)<-[:FROM]-(o)                       |41200 |   41284 |  <- reads ALL orders ever
| Expand(All)       | (z)<-[:IN_ZONE]-(r)                    |   84 |      85 |
| NodeUniqueIndexSeek| z:Zone(id) = $zoneId                  |    1 |       2 |  <- good start: index seek
+-------------------+----------------------------------------+------+---------+
```

What to look for:

| Sign in the plan | Meaning | Fix |
|---|---|---|
| `AllNodesScan` | No label at the start | Add a label to the starting pattern |
| `NodeByLabelScan` + `Filter` on a property | Missing index | Create the index / constraint |
| `CartesianProduct` | Two unconnected patterns | Connect them, or use `WITH` deliberately |
| `Eager` | Read/write conflict forces full materialisation | Split read and write, or use `CALL { } IN TRANSACTIONS` |
| Rows explode in `Expand` then `Filter` | Filtering after traversal | Filter earlier, use indexed relationship properties, or model a shortcut |
| High db hits on `Expand` from one node | Super node | See F.7 |

Here, the fix is a model change: FoodRun adds a daily bucket, or (simpler) a range index on `Order.placedAt` so the planner can start from recent orders and join to the zone.

### F.5 Query rules that always pay off

1. **Always use parameters** (`$zoneId`), never string concatenation. Parameters let the plan cache work and block Cypher injection.
2. **Start from the most selective indexed node.**
3. **Give every node in the pattern a label** where possible, and give relationships a type and direction.
4. **Return only what you need.** `RETURN o.id, o.total`, not `RETURN o`.
5. **Use `LIMIT` early** with `ORDER BY` on indexed properties, so the planner can use index order.
6. **Bound variable-length paths.** `-[:KNOWS*1..3]->`, never `*` alone. Prefer quantified path patterns in new code: `(a)(()-[:ROAD]->()){1,5}(b)`.
7. **Use `OPTIONAL MATCH` carefully.** It keeps rows with nulls, which can multiply rows.
8. **`COUNT { }` and `EXISTS { }` subqueries** are cheaper than collecting lists just to count them.
9. **Avoid `collect()` of huge lists** — it is all heap.
10. **Batch writes**: one `UNWIND $rows AS row` query with 1k–10k rows, instead of 10k single-row queries.

```cypher
// Bulk upsert of couriers' completed deliveries from the app (one round trip)
UNWIND $deliveries AS d
MATCH (c:Courier {id: d.courierId})
MATCH (o:Order {id: d.orderId})
MERGE (c)-[r:DELIVERED]->(o)
SET r.minutes = d.minutes;
```

### F.6 Writes, locks and deadlocks

- Neo4j takes **write locks on nodes and relationships** it changes. Creating a relationship locks both end nodes.
- Locks are held until commit. Long transactions = long locks.
- **Deadlocks** are detected automatically. One transaction gets `Neo.TransientError.Transaction.DeadlockDetected` and should be retried. Managed transaction functions do this for you.
- **Hot nodes**: every order for a popular restaurant creates a `:FROM` relationship to the same Restaurant node, so those writes serialise on that node's lock.

| Problem | Fix |
|---|---|
| Many writers attach to one hub node | Batch per hub; order operations consistently (sort ids); or attach to a time-bucket node instead (e.g. `(:RestaurantDay)`) |
| Parallel batches deadlock | Partition the input so batches do not share nodes; `IN CONCURRENT TRANSACTIONS` only on independent data |
| Lock waits pile up | Set `db.lock.acquisition.timeout`; shorten transactions |
| Counters (`r.orderCount = r.orderCount + 1`) | Compute counts with `COUNT { }` at read time, or update counters asynchronously in batches |

### F.7 Super nodes (dense nodes)

A node with hundreds of thousands of relationships (for example a `Zone` that every customer, restaurant and courier points to) makes traversals from it expensive.

- Neo4j stores dense nodes' relationships grouped by type and direction, so `(z)<-[:IN_ZONE]-(r:Restaurant)` does not read `:LIVES_IN` relationships. **Use specific types and directions.**
- Do not start queries from a super node if a more selective start exists.
- Split by time or category: `(:Zone)-[:HAS_DAY]->(:ZoneDay {date})`.
- Store "membership" as a property + index when you only filter by it and never traverse it.

### F.8 Bulk loading

| Method | Label | Speed | Notes |
|---|---|---|---|
| `neo4j-admin database import full` | Native | Fastest (millions of rows/s) | Offline, empty database only (initial load) |
| `neo4j-admin database import incremental` | Native (paid edition / license) | Very fast | Adds to an existing DB; needs Enterprise, DB stopped or read-only for parts ⚠️ VERIFY phases |
| `LOAD CSV` + `CALL { } IN TRANSACTIONS` | Native | Medium | Online; good for up to tens of millions of rows |
| Driver + `UNWIND` batches | Native | Medium | From apps and pipelines |
| Kafka / Spark connector | External (official) | Medium–high | Streaming and big-data pipelines |

```bash
# Initial FoodRun load from CSV files (header files define :ID, :LABEL, :TYPE)
bin/neo4j-admin database import full foodrun \
  --nodes=Customer=import/customers_header.csv,import/customers.csv \
  --nodes=Restaurant=import/restaurants_header.csv,import/restaurants.csv \
  --nodes=Order=import/orders_header.csv,import/orders.csv \
  --relationships=PLACED=import/placed_header.csv,import/placed.csv \
  --relationships=FROM=import/from_header.csv,import/from.csv \
  --overwrite-destination=true
# Then: CREATE DATABASE foodrun (or start it) and create constraints/indexes.
```

### F.9 Cypher runtimes

| Runtime | Edition | Best for |
|---|---|---|
| Slotted | Community + Enterprise | Default in Community |
| Pipelined | Enterprise | Default in Enterprise; fast for most OLTP |
| Parallel | Enterprise ⚠️ VERIFY (also on Aura) | Large read-only analytical queries across many cores |

Use `CYPHER runtime=parallel` only for read queries that touch a big part of the graph. It is wasted on queries that start from one indexed node.

### F.10 Hardware

| Resource | Recommendation |
|---|---|
| Disk | Local NVMe SSD. Avoid network disks for the store if you can; if you must (cloud), use provisioned-IOPS volumes |
| RAM | Enough for page cache = store × 1.2, plus heap, plus OS |
| CPU | Fast cores matter more than many cores for OLTP; many cores help the parallel runtime and GDS |
| File system | ext4 or XFS; `noatime` mount option |
| OS | `vm.swappiness=1` or swap off; raise open file limit (`ulimit -n` 60000+) |

**Official docs:** [Performance](https://neo4j.com/docs/operations-manual/current/performance/) · [Cypher query tuning](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/) · [Indexes](https://neo4j.com/docs/cypher-manual/current/indexes/) · [Vector indexes](https://neo4j.com/docs/cypher-manual/current/indexes/semantic-indexes/vector-indexes/) · [neo4j-admin import](https://neo4j.com/docs/operations-manual/current/import/)

---

## G. Scalability & High Availability

### G.1 Options at a glance

| Option | Label | Scales | HA? | Notes |
|---|---|---|---|---|
| Bigger server (vertical) | Native | Reads + writes | No | First step. Most graphs fit one large server |
| Analytics / read secondaries | Native (paid edition / license) | Reads | Partial | Async copies; may lag |
| Primaries (Raft) | Native (paid edition / license) | Fault tolerance (not write throughput) | Yes | All writes go to one leader per database |
| Many databases spread across servers | Native (paid edition / license) | Total throughput across DBs | Yes | Each DB has its own topology; good for multi-tenant |
| Composite databases (Fabric) | Native (paid edition / license) | Query across databases | — | Federation / manual sharding |
| Property sharding / Infinigraph (2025.12+) | Native (separate subscription) | Very large graphs | Yes | Topology on one set of servers, properties sharded ⚠️ VERIFY details |
| AuraDB Business Critical / VDC | Managed-service only | Managed | Yes, 99.95% SLA | Multi-zone, managed |

### G.2 How a cluster works

- **Servers** join a cluster. **Databases** are then placed on servers, each with its own number of primaries and secondaries.
- **Primaries** form a Raft group per database. A write commits when a majority of primaries have it. One primary is the **leader** (writer).
- **Secondaries** pull committed transactions asynchronously. They serve reads and do not vote.
- The **system** database holds users, roles and topology. It needs its own fault tolerance (3 system primaries is the usual start).

| Primaries (M) | Failures tolerated (F) | Notes |
|---|---|---|
| 1 | 0 | No write HA |
| 3 | 1 | Standard production |
| 5 | 2 | Survive maintenance + one failure |
| 7+ | 3+ | Rarely needed; each extra primary adds write latency. Max 11 |

> ⚠️ Danger: Planned maintenance counts as a failure. With 3 primaries, taking one down for patching leaves you unable to survive another failure. If a majority is lost, the database becomes **read-only** until enough primaries return.

### G.3 Creating a highly available FoodRun database

```cypher
// Run against the system database
CREATE DATABASE foodrun TOPOLOGY 3 PRIMARIES 2 SECONDARIES;

SHOW DATABASE foodrun YIELD name, address, role, writer, currentStatus;

// Change topology later (online)
ALTER DATABASE foodrun SET TOPOLOGY 3 PRIMARIES 4 SECONDARIES;

// Servers
SHOW SERVERS;
ENABLE SERVER 'a1b2c3...';
DEALLOCATE DATABASES FROM SERVER 'a1b2c3...';  // before removing it
DROP SERVER 'a1b2c3...';
```

### G.4 Read scaling

- Use `neo4j://` and read transactions (`execute_read` / `routing_="r"`). The driver spreads reads over secondaries (and primaries if allowed).
- Use bookmarks when a read must see a previous write (D.7).
- Secondary lag shows in metrics (`neo4j.database.<db>.cluster.*` ⚠️ VERIFY names) and in `SHOW DATABASES` (`lastCommittedTxn`, `replicationLag` ⚠️ VERIFY columns).
- Put **heavy analytics (GDS, parallel runtime)** on dedicated secondaries using `initial.server.mode_constraint=SECONDARY` and server tags, so they never slow the leader.

### G.5 Write scaling

Write throughput of one database is bounded by its leader. Options, in order:

1. Batch writes (often 10–100× more throughput).
2. Faster disk for transaction logs; bigger page cache.
3. Remove unneeded indexes (each adds write cost).
4. Split independent data into separate databases (one per region/tenant) placed on different servers, with composite databases for cross-DB queries.
5. Property sharding / Infinigraph for very large single graphs (separate subscription).

### G.6 Multi-region and disaster recovery

| Pattern | RPO | RTO | Notes |
|---|---|---|---|
| Single server + nightly dump | Up to 24h | Hours | Community-friendly |
| Single server + online full + differential backups | Minutes–hours | 30–60 min | Enterprise |
| 3-primary cluster in one region (3 AZs) | 0 for a server/AZ loss | Seconds (leader re-election) | Standard HA |
| Cluster + secondaries in a second region | Seconds (async lag) | Minutes (promote/re-seed, manual) | DR read replicas ⚠️ VERIFY promotion procedure |
| Primaries across 3 regions | 0 | Seconds | Every write pays cross-region latency |
| AuraDB Business Critical | Per Aura SLA / backup policy | Managed | See Aura docs; no in-guide numbers beyond the 99.95% SLA |

### G.7 Failover behaviour

- Leader loss → remaining primaries elect a new leader (usually seconds).
- Drivers using `neo4j://` refresh their routing table and managed transactions retry.
- Writes in progress on the old leader fail and are retried by transaction functions (idempotency matters, D.6).
- Check after failover: `SHOW DATABASES` (one `writer` per DB), driver error rate, `neo4j.dbms.cluster.*` metrics.

**Official docs:** [Clustering](https://neo4j.com/docs/operations-manual/current/clustering/) · [Database topology](https://neo4j.com/docs/operations-manual/current/clustering/databases/) · [Composite databases](https://neo4j.com/docs/operations-manual/current/database-administration/composite-databases/) · [Aura SLAs](https://neo4j.com/docs/aura/)

---

## H. Resource Utilization & Cost Optimization

This section has no prices. For current Aura prices see the [Neo4j pricing page](https://neo4j.com/pricing/). Enterprise licences are quoted by Neo4j sales.

### H.1 Where the money goes

| Cost driver | Self-managed | Aura |
|---|---|---|
| Memory (RAM) | Server size: page cache + heap | Instance size (memory) sets the price tier |
| Storage | Disk volumes, backup storage | Included up to an instance limit ⚠️ VERIFY |
| CPU | Server size | Tied to the memory size |
| Licence | Community: free (GPLv3). Enterprise: commercial | Included in the tier |
| People / ops time | Upgrades, backups, monitoring | Mostly managed |
| Network | Cross-zone/region replication, egress | Cloud provider egress may apply |

### H.2 Right-size memory first

Memory is the main cost lever for a graph database.

1. Measure the store size (E.3).
2. Measure the **hot set**: watch page cache hit ratio and faults while running normal traffic with a smaller page cache in staging.
3. Size the page cache for the hot set + growth, not for "all of RAM".
4. Shrink the heap if GC logs show it mostly empty and there is no OOM risk.

### H.3 Shrink the store

| Action | Typical saving |
|---|---|
| Delete properties nobody queries (old debug fields, duplicated JSON) | Store + page cache |
| Move long text / images / raw JSON payloads to object storage | Large |
| Archive old orders (for example older than 2 years) to a data lake; keep aggregates in the graph | Large for transactional graphs |
| Drop unused indexes (`SHOW INDEXES YIELD name, lastRead, readCount`) | Disk, page cache, write CPU |
| Migrate to `block` format | Often smaller and faster for traversal ⚠️ VERIFY size difference for your data |
| After big deletes, **compact** with `neo4j-admin database copy` (offline) | Reclaims space Neo4j would otherwise reuse slowly |

```cypher
// Indexes that have not been read since the server started (check after a full business cycle)
SHOW INDEXES YIELD name, type, lastRead, readCount, owningConstraint
WHERE owningConstraint IS NULL AND (readCount IS NULL OR readCount = 0)
RETURN name, type;
```

### H.4 Aura levers (Managed-service only)

| Lever | What it does |
|---|---|
| **Pause** an instance | Stops compute billing while keeping data (charged at a reduced rate while paused ⚠️ VERIFY current policy). Good for dev and test instances |
| Pick the smallest tier that meets the SLA | Professional (no SLA, 1 DB) vs Business Critical (99.95% SLA) |
| Resize memory | Scale up for launches, down afterwards |
| Use AuraDS / GDS sessions only when running algorithms | Avoid paying for always-on analytics |
| Aura Free for learning | 4 GB limit, pauses when idle ⚠️ VERIFY auto-pause behaviour |

### H.5 Self-managed levers

| Lever | Notes |
|---|---|
| Community Edition where HA is not needed | No clustering, no online backup; plan accordingly |
| Secondaries instead of more primaries for reads | Secondaries do not slow writes |
| Separate analytics secondary | Run GDS there, not on a larger leader |
| ARM instances (Graviton etc.) | Neo4j runs on Java; test performance first ⚠️ VERIFY official support statement |
| Spot / preemptible only for disposable analytics copies | Never for primaries |
| Backup retention policy | Keep fewer full backups, use differential where possible |

### H.6 Reduce CPU per query

- Parameterise queries (plan cache hits mean no re-planning).
- Remove `Eager` and `CartesianProduct` from hot queries.
- Cache repeated results in the app (E.6).
- Precompute heavy graph features nightly with GDS and store results as properties.

### H.7 Reduce write cost

- Batch writes (UNWIND / `IN TRANSACTIONS`).
- Fewer indexes on write-heavy labels.
- Do not store high-frequency telemetry (courier GPS every second) in the graph. Store a summary.

### H.8 Reduce log and backup cost

| Item | Setting / action |
|---|---|
| Query log volume | `db.logs.query.enabled=INFO`, threshold 1s |
| CSV metrics files | Turn off if you use Prometheus |
| Transaction log retention | Match it to the backup interval, no more |
| Backups | Compressed (default ⚠️ VERIFY), lifecycle rules on the backup bucket |

### H.9 Measuring efficiency

| Metric | Healthy |
|---|---|
| Page cache hit ratio | ≥ 98% |
| Page cache usage ratio | Not stuck at 100% with high faults |
| Heap used after GC | 30–70% of max |
| CPU at peak | < 70% |
| Disk usage | < 70%, growth trend known |

### H.10 Multi-tenancy choices

| Model | Cost | Isolation |
|---|---|---|
| One database per tenant (Enterprise) | Medium (per-DB overhead, plan caches) | Strong |
| One graph, tenant id property + label | Low | Logical only (enforce in queries / RBAC property rules) |
| One Aura instance per tenant | High | Strongest |

For many small tenants on one server, enable `server.memory.query_cache.sharing_enabled=true` so plan caches do not multiply.

### H.11 Waste Hunt

Run this list every quarter.

| # | Waste | How to find it | Fix |
|---|---|---|---|
| 1 | Page cache much larger than the store | `du -sh data/databases/*` vs `server.memory.pagecache.size` | Shrink page cache or server |
| 2 | Unused indexes | `SHOW INDEXES ... readCount` (H.3) | Drop them |
| 3 | Duplicate indexes (a range index on a property that already has a uniqueness constraint) | `SHOW INDEXES` / `SHOW CONSTRAINTS` | Drop the extra index |
| 4 | Idle Aura dev instances | Aura console, last activity | Pause or delete |
| 5 | Debug query logging left on (`VERBOSE`, threshold 0s) | `SHOW SETTINGS YIELD * WHERE name STARTS WITH 'db.logs.query'` | `INFO`, 1s |
| 6 | Huge properties (blobs, JSON) | Sample: `MATCH (n:Order) RETURN size(n.rawPayload) ORDER BY ... LIMIT 10` | Move to object storage |
| 7 | Orphan nodes | `MATCH (n:Order) WHERE NOT (n)--() RETURN count(n)` | Delete in batches |
| 8 | Old data never queried | Query log + business rules | Archive |
| 9 | Too many primaries for the SLA | `SHOW DATABASES` topology | Use 3 primaries + secondaries |
| 10 | Analytics on the leader | Query log shows GDS/parallel queries on writer | Dedicated secondary or AuraDS |
| 11 | New driver per request | High `connections_opened` rate | Singleton driver |
| 12 | Non-parameterised queries | Plan cache misses, query log full of literals | Use parameters |
| 13 | Transaction log retention far above backup interval | `db.tx_log.rotation.retention_policy` | Lower it |
| 14 | Old backups kept forever | Backup bucket listing | Lifecycle policy |
| 15 | CSV metrics written and never read | `metrics/` folder size | `server.metrics.csv.enabled=false` |

**Official docs:** [Aura — plans and quotas](https://neo4j.com/docs/aura/) · [Pricing](https://neo4j.com/pricing/) · [Memory configuration](https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/) · [Space reuse and compaction](https://neo4j.com/docs/operations-manual/current/performance/space-reuse/)

---

## I. Security & Access Management

### I.1 Security features by edition

| Feature | Community | Enterprise | Aura |
|---|---|---|---|
| Native users + passwords | Yes | Yes | Yes |
| Roles | Only built-in admin behaviour ⚠️ VERIFY (no custom roles) | Built-in + custom roles | Yes (tier dependent ⚠️ VERIFY) |
| Fine-grained privileges (labels, properties, procedures) | No | Yes | Yes on higher tiers ⚠️ VERIFY |
| LDAP / Active Directory | No | Yes | — |
| SSO (OIDC: Entra ID, Okta, Keycloak...) | No | Yes | Yes (console + database SSO on supported tiers) |
| TLS for Bolt / HTTPS | Yes | Yes | Always on |
| Security / audit log | Basic `security.log` | Detailed `security.log`, query log with user | Managed logs (tier dependent) |
| Customer-managed encryption keys | — | Disk-level (OS/cloud) | Business Critical / VDC ⚠️ VERIFY |
| Private networking (PrivateLink / Private Service Connect) | — | Your network | Business Critical / VDC |

### I.2 First steps on any install

```bash
# Set the initial password before first start (tarball / packages)
bin/neo4j-admin dbms set-initial-password 'a-long-random-passphrase-16+'
```

- Never run with `NEO4J_AUTH=none` outside a laptop.
- Keep `server.default_listen_address=localhost` until a firewall is in place.
- Turn off HTTP (`server.http.enabled=false`) in production; use HTTPS and Bolt with TLS.
- Restrict procedure loading (`dbms.security.procedures.allowlist`).

### I.3 Built-in roles (Enterprise)

| Role | Can do |
|---|---|
| `PUBLIC` | Granted to everyone; access to the default database by default |
| `reader` | Read data in all databases |
| `editor` | Read + write data, cannot create new labels/types/properties |
| `publisher` | Read + write, create new labels/types/properties |
| `architect` | Publisher + manage indexes and constraints |
| `admin` | Everything, including users and databases |

### I.4 Least privilege for FoodRun

```cypher
// Run on the system database (Enterprise)

// 1. Application role: reads and writes FoodRun data, nothing else
CREATE ROLE foodrun_app IF NOT EXISTS;
GRANT ACCESS ON DATABASE foodrun TO foodrun_app;
GRANT MATCH {*} ON GRAPH foodrun TO foodrun_app;
GRANT WRITE ON GRAPH foodrun TO foodrun_app;
GRANT NAME MANAGEMENT ON DATABASE foodrun TO foodrun_app;   // only if the app creates new labels/types
DENY ACCESS ON DATABASE system TO foodrun_app;

// 2. Analyst role: reads, but never sees customer phone numbers or addresses
CREATE ROLE foodrun_analyst IF NOT EXISTS;
GRANT ACCESS ON DATABASE foodrun TO foodrun_analyst;
GRANT MATCH {*} ON GRAPH foodrun TO foodrun_analyst;
DENY READ {phone, address, email} ON GRAPH foodrun NODES Customer TO foodrun_analyst;

// 3. Courier-support role: only couriers, orders and zones
CREATE ROLE courier_support IF NOT EXISTS;
GRANT ACCESS ON DATABASE foodrun TO courier_support;
GRANT TRAVERSE ON GRAPH foodrun NODES Courier, Order, Zone TO courier_support;
GRANT READ {*} ON GRAPH foodrun NODES Courier, Order, Zone TO courier_support;
GRANT TRAVERSE ON GRAPH foodrun RELATIONSHIPS DELIVERED, WORKS_IN TO courier_support;

// 4. Users
CREATE USER foodrun_api SET PASSWORD 'from-secret-manager' CHANGE NOT REQUIRED;
GRANT ROLE foodrun_app TO foodrun_api;

CREATE USER priya SET PASSWORD 'temporary-one' CHANGE REQUIRED;
GRANT ROLE foodrun_analyst TO priya;

// 5. Review
SHOW ROLE foodrun_analyst PRIVILEGES AS COMMANDS;
SHOW USERS;
```

Privilege words in plain English:

| Privilege | Meaning |
|---|---|
| `TRAVERSE` | May walk through these nodes/relationships (can see they exist) |
| `READ {props}` | May read these properties |
| `MATCH {props}` | `TRAVERSE` + `READ` |
| `WRITE` | Create, delete, set on the graph |
| `DENY` | Always wins over `GRANT` |
| Property-based rules | `GRANT READ {*} ON GRAPH foodrun FOR (o:Order) WHERE o.region = 'EU' TO eu_support` (Enterprise, 5.x+) ⚠️ VERIFY syntax |

### I.5 TLS

```properties
# Bolt TLS
dbms.ssl.policy.bolt.enabled=true
dbms.ssl.policy.bolt.base_directory=certificates/bolt
dbms.ssl.policy.bolt.private_key=private.key
dbms.ssl.policy.bolt.public_certificate=public.crt
dbms.ssl.policy.bolt.client_auth=NONE          # REQUIRE for mutual TLS
server.bolt.tls_level=REQUIRED

# HTTPS for Browser / Query API
dbms.ssl.policy.https.enabled=true
dbms.ssl.policy.https.base_directory=certificates/https
server.https.enabled=true
server.http.enabled=false

# Cluster traffic (Enterprise)
dbms.ssl.policy.cluster.enabled=true
dbms.ssl.policy.cluster.base_directory=certificates/cluster
dbms.ssl.policy.cluster.client_auth=REQUIRE
```

Drivers then connect with `neo4j+s://` (trusted CA) or `neo4j+ssc://` (self-signed, testing only).

### I.6 SSO and LDAP (Enterprise)

```properties
# OIDC SSO with an identity provider (sketch) ⚠️ VERIFY keys for your provider
dbms.security.authentication_providers=oidc-foodrun,native
dbms.security.authorization_providers=oidc-foodrun,native
dbms.security.oidc.foodrun.display_name=FoodRun SSO
dbms.security.oidc.foodrun.well_known_discovery_uri=https://login.example.com/.well-known/openid-configuration
dbms.security.oidc.foodrun.audience=neo4j
dbms.security.oidc.foodrun.claims.username=email
dbms.security.oidc.foodrun.claims.groups=groups
dbms.security.oidc.foodrun.authorization.group_to_role_mapping="data-analysts"=foodrun_analyst;"platform"=admin
```

### I.7 Plugins and procedures

- Procedures run inside the database process with database privileges. Only install plugins you trust (official APOC, GDS).
- `dbms.security.procedures.unrestricted` gives a procedure low-level access. Keep it to the specific packages that need it.
- `apoc.load.*` and `apoc.import.*` can read files and URLs. Control them with `apoc.import.file.enabled` and `apoc.import.file.use_neo4j_config` in `apoc.conf`.
- Control `LOAD CSV` file access with `server.directories.import` (default `import/`) and `dbms.security.allow_csv_import_from_file_urls`.

> ⚠️ Danger: Building Cypher by string concatenation (`"MATCH (c {name: '" + name + "'})"`) allows Cypher injection, just like SQL injection. Always pass values as parameters.

### I.8 Audit and compliance

| Need | How |
|---|---|
| Who logged in / failed | `logs/security.log` |
| Who ran which query | `logs/query.log` with `INFO`/`VERBOSE` (includes user, client, metadata) |
| Who changed privileges | `security.log` (admin commands) |
| GDPR erasure | `MATCH (c:Customer {id: $customerId}) DETACH DELETE c` (plus backups policy) |
| Hide PII in logs | `db.logs.query.parameter_logging_enabled=false` or obfuscation settings ⚠️ VERIFY `db.logs.query.obfuscate_literals` |
| Encryption at rest | OS / cloud disk encryption (self-managed); always on in Aura |

### I.9 Security checklist

- [ ] Default `neo4j` password changed (or user disabled after creating an admin).
- [ ] Minimum password length 16.
- [ ] App uses its own least-privilege user, never `admin`.
- [ ] TLS required for Bolt; HTTP off.
- [ ] Listen address limited to private networks; firewall for 7687/7473 and cluster ports.
- [ ] Procedure allowlist set.
- [ ] Query parameter logging decided for PII.
- [ ] Secrets in a secret manager, not in `neo4j.conf` or code.
- [ ] Backups encrypted and access-controlled.

**Official docs:** [Authentication and authorization](https://neo4j.com/docs/operations-manual/current/authentication-authorization/) · [SSL framework](https://neo4j.com/docs/operations-manual/current/security/ssl-framework/) · [Security checklist](https://neo4j.com/docs/operations-manual/current/security/checklist/) · [Cypher manual — role-based access](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-privileges/)

---

## J. Monitoring & Observability

### J.1 Where the signals come from

| Source | What it tells you | Label |
|---|---|---|
| `logs/neo4j.log` | Start-up, shutdown, cluster role changes, warnings | Native |
| `logs/debug.log` | Detailed internals: checkpoints, GC pauses ("VM stop-the-world pause"), page cache warm-up, store files | Native |
| `logs/query.log` | Slow queries, with time, planning time, page hits/faults, allocated bytes, user, client | Native (Community logs fewer details ⚠️ VERIFY which fields) |
| `logs/security.log` | Logins, failed logins, admin commands | Native |
| `logs/gc.log` (if enabled with JVM flags) | Every GC pause | Native (JVM) |
| Metrics (Prometheus / CSV / JMX) | Page cache, heap, transactions, Bolt, checkpoints, cluster | Native (paid edition / license) |
| `SHOW TRANSACTIONS`, `SHOW SERVERS`, `SHOW DATABASES` | Live state, from Cypher | Native (cluster columns: Enterprise) |
| Neo4j Ops Manager (NOM) | Fleet dashboards, alerts, upgrades from one UI | Native (paid edition / license) |
| Aura console metrics and logs, log forwarding | CPU, memory, store size, query log, security log | Managed-service only |
| OpenTelemetry / APM in the app | Driver-side latency and errors | External tool (OSS) |

> Community Edition has no metrics endpoint. On Community, watch the query log, `debug.log`, the OS (CPU, RAM, disk) and the JVM (via `jcmd` / GC logs).

### J.2 Turning on the useful logs

```properties
# Query log: only slow queries, with the detail you need to fix them
db.logs.query.enabled=INFO
db.logs.query.threshold=1s
db.logs.query.parameter_logging_enabled=true      # false if parameters contain PII
db.logs.query.page_logging_enabled=true           # page hits and faults per query
db.logs.query.allocation_logging_enabled=true     # heap bytes per query
db.track_query_cpu_time=true                      # CPU time column. ⚠️ VERIFY setting name in 2026.x

# Log rotation
# Rotation is set in conf/server-logs.xml (Log4j 2), not here. ⚠️ VERIFY for your version
```

Since 5.0, Neo4j logging is configured with Log4j 2 XML files in `conf/` (`server-logs.xml`, `user-logs.xml`). Rotation, JSON format and retention are set there.

```xml
<!-- conf/server-logs.xml (excerpt): write the query log as JSON for a log pipeline -->
<RollingRandomAccessFile name="QueryLog" fileName="${config:server.directories.logs}/query.log"
                         filePattern="${config:server.directories.logs}/query.log.%02i">
    <JsonTemplateLayout eventTemplateUri="classpath:org/neo4j/logging/QueryLogJsonLayout.json"/>
    <Policies><SizeBasedTriggeringPolicy size="20 MB"/></Policies>
    <DefaultRolloverStrategy fileIndex="min" max="7"/>
</RollingRandomAccessFile>
```

⚠️ VERIFY the exact layout URI against the `server-logs.xml` shipped with your version.

### J.3 Live checks from Cypher

```cypher
// What is running right now, longest first
SHOW TRANSACTIONS
YIELD transactionId, username, currentQuery, elapsedTime, status, allocatedBytes, clientAddress
WHERE elapsedTime > duration('PT5S')
RETURN transactionId, username, elapsedTime, allocatedBytes, clientAddress, left(currentQuery, 120) AS query
ORDER BY elapsedTime DESC;

// Stop one runaway transaction
TERMINATE TRANSACTIONS 'foodrun-transaction-1234';

// Cluster health (Enterprise)
SHOW SERVERS;                         // state: Enabled / Cordoned / Deallocating, health: Available
SHOW DATABASES YIELD name, address, role, currentStatus, statusMessage, writer;

// Memory pools: who is using heap and off-heap memory
CALL dbms.listPools();

// Counts the planner uses (cheap)
CALL db.stats.retrieve('GRAPH COUNTS');

// Index population progress after CREATE INDEX
SHOW INDEXES YIELD name, state, populationPercent WHERE state <> 'ONLINE';
```

### J.4 Top 15 metrics to watch

Metric names below use the default prefix `neo4j` (`server.metrics.prefix`). Database-level metrics include the database name, for example `neo4j.database.foodrun.transaction.active`. ⚠️ VERIFY exact names against the metrics reference for your version, because names changed between 4.x and 5.x.

| # | Metric | Name (Prometheus style, approximate) | Healthy | Alert when | Means |
|---|---|---|---|---|---|
| 1 | Page cache hit ratio | `neo4j_dbms_page_cache_hit_ratio` | ≥ 0.98 | < 0.95 for 15 min | Page cache too small or a query scanning the whole store |
| 2 | Page cache faults rate | `neo4j_dbms_page_cache_page_faults_total` (rate) | Low, flat | Sudden steady rise | Working set grew past the cache |
| 3 | Page cache usage ratio | `neo4j_dbms_page_cache_usage_ratio` | < 1.0 or 1.0 with high hit ratio | 1.0 and hit ratio falling | Cache full and evicting hot pages |
| 4 | Heap used | `neo4j_dbms_vm_heap_used` | 30–70% of max after GC | > 85% after GC | Heap too small or big transactions |
| 5 | GC pause time | `neo4j_dbms_vm_gc_time_*` (rate) | Short, rare | Pauses > 1s, or > 5% of wall time | Heap pressure; cluster may see the server as dead |
| 6 | Active transactions | `neo4j_database_<db>_transaction_active` | Matches app concurrency | Climbing without traffic rising | Slow queries or locks piling up |
| 7 | Rolled-back transactions rate | `neo4j_database_<db>_transaction_rollbacks_total` | Near zero | Spike | Errors, deadlocks, timeouts |
| 8 | Transaction terminations / timeouts | `neo4j_database_<db>_transaction_terminated_total` ⚠️ VERIFY | Near zero | Any steady rate | `db.transaction.timeout` or memory limit hit |
| 9 | Bolt connections running | `neo4j_dbms_bolt_connections_running` | Below thread pool max | Near `server.bolt.thread_pool_max_size` | Pool too big on the app side, or slow queries |
| 10 | Bolt connections opened rate | `neo4j_dbms_bolt_connections_opened_total` (rate) | Low | High steady rate | App creates a driver per request |
| 11 | Checkpoint duration | `neo4j_database_<db>_check_point_duration` | Seconds | Growing, or minutes | Slow disk, heavy writes |
| 12 | Store size | `neo4j_database_<db>_store_size_total` | Known growth | Growth faster than plan, disk > 70% | Capacity planning, waste (H.11) |
| 13 | Transaction log size / count | `neo4j_database_<db>_log_*` ⚠️ VERIFY; or `du` on `transactions/` | Within retention | Disk filling | Retention policy too long |
| 14 | Cluster replication lag | Difference of `..._cluster_raft_commit_index` vs `..._applied_index`, or secondary `pull` metrics ⚠️ VERIFY | Small, steady | Growing | Secondary overloaded, network |
| 15 | Leader changes | `neo4j_database_<db>_cluster_raft_is_leader` changes / term metric ⚠️ VERIFY | Rare | Several per hour | GC pauses, network, overloaded leader |

Outside Neo4j, also watch: disk latency (`iostat`), disk free, CPU, memory (the OS must keep RAM for itself), and app-side p95/p99 latency per query name.

### J.5 Prometheus and Grafana setup

```properties
# neo4j.conf (Enterprise)
server.metrics.enabled=true
server.metrics.prometheus.enabled=true
server.metrics.prometheus.endpoint=0.0.0.0:2004     # firewall it to the Prometheus host
server.metrics.csv.enabled=false
server.metrics.filter=*bolt*,*page_cache*,*transaction*,*check_point*,*cluster*,*vm*,*store.size*
```

```yaml
# prometheus.yml
scrape_configs:
  - job_name: neo4j-foodrun
    scrape_interval: 15s
    static_configs:
      - targets: ['neo4j-1:2004', 'neo4j-2:2004', 'neo4j-3:2004']
```

### J.6 Alert rules (example)

```yaml
groups:
- name: neo4j-foodrun
  rules:
  - alert: Neo4jPageCacheHitRatioLow
    expr: neo4j_dbms_page_cache_hit_ratio < 0.95
    for: 15m
    labels: {severity: warning}
    annotations: {summary: "Page cache hit ratio below 95% on {{ $labels.instance }}"}

  - alert: Neo4jHeapHigh
    expr: neo4j_dbms_vm_heap_used / neo4j_dbms_vm_heap_max > 0.85
    for: 10m
    labels: {severity: warning}

  - alert: Neo4jNoWriter
    expr: sum(neo4j_database_foodrun_cluster_raft_is_leader) < 1
    for: 1m
    labels: {severity: critical}
```

⚠️ VERIFY metric names (and that `heap_max` exists) before using these rules.

### J.7 Reading the query log

A typical `INFO` line (simplified):

```text
2026-12-17 09:14:02.118+0000 INFO  id:88231 - 2412 ms: (planning: 3, cpu: 2380, waiting: 0) - 18734 page hits, 9120 page faults - 412 MB - bolt-session bolt foodrun_api neo4j-python/5.x client/10.0.4.12:51022 server/10.0.1.5:7687> foodrun - MATCH (o:Order) WHERE o.status = 'LATE' ... - {zoneId: 'z-7'} - runtime=slotted - {app: 'dispatch'}
```

How to read it:

| Part | What to look at |
|---|---|
| `2412 ms` | Total time. Above threshold, so logged |
| `planning: 3` | Plan came from cache (small). Large planning time on every call means literals instead of parameters |
| `cpu: 2380` | CPU-bound: probably a scan or a big expansion |
| `waiting: 0` | Not waiting on locks. High values point to lock contention |
| `9120 page faults` | Many reads went to disk: page cache too small or cold, or the query touches too much |
| `412 MB` | Heap allocated: candidate for `db.memory.transaction.max` trouble |
| `{app: 'dispatch'}` | Transaction metadata set by the driver. Always set it, so you know which service sent the query |

Quick ranking of the worst queries:

```bash
# Top 10 slowest query texts in the current query log
grep -oE '[0-9]+ ms: .*' logs/query.log \
  | cut -c1-180 \
  | sort -k1,1nr | head -10
```

Set metadata from the driver:

```python
from neo4j import Query

def late_orders(tx, zone_id):
    q = Query("MATCH (o:Order {status: 'LATE'})-[:FROM]->(:Restaurant)-[:IN_ZONE]->(:Zone {id: $zoneId}) RETURN o.id",
              metadata={"app": "dispatch", "endpoint": "late-orders"}, timeout=5.0)
    return [r["o.id"] for r in tx.run(q, zoneId=zone_id)]
```

### J.8 Monitoring checklist

- [ ] Query log on with a threshold, page and allocation logging on.
- [ ] Prometheus scraping every server (Enterprise) or OS + log monitoring (Community).
- [ ] Alerts for page cache hit ratio, heap after GC, GC pauses, disk free, no writer, replication lag.
- [ ] Driver sets transaction metadata (`app`, `endpoint`).
- [ ] Dashboards show p95 latency per query name from the app side.
- [ ] Someone reads the top-10 slow queries every week (K.10).

**Official docs:** [Monitoring](https://neo4j.com/docs/operations-manual/current/monitoring/) · [Metrics reference](https://neo4j.com/docs/operations-manual/current/monitoring/metrics/reference/) · [Logging](https://neo4j.com/docs/operations-manual/current/monitoring/logging/) · [SHOW TRANSACTIONS](https://neo4j.com/docs/operations-manual/current/database-administration/) · [Neo4j Ops Manager](https://neo4j.com/docs/ops-manager/current/)

---

## K. Maintenance & Administration

### K.1 What needs regular care

| Task | Why | Edition |
|---|---|---|
| Backups + restore tests | The only real protection from mistakes and corruption | Dump: Native; online backup: Native (paid edition / license); Aura: Managed-service only |
| Consistency checks | Find store or index corruption early | Native |
| Upgrades (patch, minor, LTS) | Bug and security fixes, new features | Native |
| Index and constraint review | Drop unused, add missing | Native |
| Statistics / plan cache | Mostly automatic; refresh after big loads | Native |
| Space reclaim after large deletes | Store files do not shrink by themselves | Native (offline copy) |
| Log and transaction-log housekeeping | Disk | Native |
| Certificate renewal | TLS expiry causes outages | Native |
| User and role review | Least privilege drifts over time | Native (paid edition / license) for custom roles |

### K.2 Backup options

| Method | Online? | Edition | Output | Use for |
|---|---|---|---|---|
| `neo4j-admin database dump` | **No** (database must be stopped, or `STOP DATABASE` first) | Native | One `.dump` file | Community backups, moving a DB, dev copies |
| `neo4j-admin database backup` (full) | Yes | Native (paid edition / license) | Backup artifact (`.backup`) | Production |
| `neo4j-admin database backup` (differential) | Yes | Native (paid edition / license) | Small artifact with only new transactions | Hourly backups between fulls |
| `neo4j-admin database aggregate-backup` | — | Native (paid edition / license) | Combines a full + differential chain into one artifact | Faster restores ⚠️ VERIFY command name |
| Disk / volume snapshots | Only if crash-consistent and the docs allow it | External | Volume snapshot | Extra layer, never the only one ⚠️ VERIFY official stance |
| Aura snapshots (scheduled + on-demand) | Yes | Managed-service only | Snapshot in Aura | Aura users; export `.backup`/`.dump` for off-platform copies |

```bash
# Community: offline dump (stop the database first)
bin/neo4j stop                                           # or, in Enterprise: STOP DATABASE foodrun;
bin/neo4j-admin database dump foodrun --to-path=/backups/foodrun/
bin/neo4j start

# Community: load into a fresh database
bin/neo4j-admin database load foodrun --from-path=/backups/foodrun/ --overwrite-destination=true

# Enterprise: online full backup from a running server (backup port 6362 ⚠️ VERIFY)
bin/neo4j-admin database backup foodrun \
  --from=neo4j-2.internal:6362 \
  --to-path=/backups/foodrun/ \
  --type=FULL

# Enterprise: differential backup (needs transaction logs still on the server)
bin/neo4j-admin database backup foodrun --from=neo4j-2.internal:6362 --to-path=/backups/foodrun/ --type=DIFF

# Enterprise: restore, optionally to a point in time
bin/neo4j-admin database restore foodrun \
  --from-path=/backups/foodrun/ \
  --restore-until="2026-12-17 08:59:00" \
  --overwrite-destination=true
# then, on the system database:
#   CREATE DATABASE foodrun IF NOT EXISTS;   (or START DATABASE foodrun;)
```

⚠️ VERIFY all flags above (`--to-path`, `--from`, `--type`, `--from-path`, `--restore-until`, `--overwrite-destination`) with `neo4j-admin database backup --help` on your version.

Good habits:

- Take backups from a **secondary** (or a follower) so the leader is not slowed down.
- Keep transaction log retention longer than the gap between backups, so differential backups work.
- Copy backups off the server (object storage, another region) with lifecycle rules.
- Restore into a scratch server every month and run a consistency check and a few FoodRun queries. A backup you have never restored is a hope, not a backup.

> ⚠️ Danger: `neo4j-admin database load ... --overwrite-destination=true` and `restore ... --overwrite-destination=true` replace the existing database without asking. Double-check the target server and database name.

### K.3 Consistency check

```bash
# Check a stopped database, or a backup artifact (preferred: check the backup, not production)
bin/neo4j-admin database check foodrun --verbose
bin/neo4j-admin database check --from-path=/backups/foodrun/ foodrun   # checks a backup. ⚠️ VERIFY flag
```

Run it on restored backups. It is heavy (CPU, memory, disk reads), so do not run it on a busy production server.

### K.4 Upgrades

Neo4j releases a new calendar version (`2026.MM`) roughly every month, plus an LTS line for long support.

| Path | Notes |
|---|---|
| Patch within a line (5.26.x to 5.26.y, 2026.10.0 to 2026.10.1) | Rolling in a cluster, no store change |
| 5.26 LTS to 2025.x / 2026.x | Supported directly; read the upgrade notes ⚠️ VERIFY |
| 4.4 to 5.x | Needs `neo4j-admin database migrate`, Cypher changes; plan as a project |
| Store format change (aligned / standard to block) | Separate, offline step (`migrate --to-format=block`) |
| Cypher 5 to Cypher 25 | Change `db.query.default_language` per database or prefix queries with `CYPHER 25`; test first |

Rolling cluster upgrade (Enterprise), one server at a time:

1. Read the release notes and upgrade guide for the target version.
2. Take a fresh backup.
3. Start with secondaries, then followers, then the leader last.
4. For each server: `ENABLE`/cordon handling if needed, stop, replace binaries, keep `neo4j.conf`, start, wait until `SHOW SERVERS` shows `Available` and `SHOW DATABASES` shows all DBs `online`.
5. After all servers run the new version, upgrade the `system` database if the release notes require it (`dbms.upgrade` happens automatically in recent versions ⚠️ VERIFY).

```bash
# Migrate a database to the block format (offline, Enterprise and Community 2026.11+)
bin/neo4j-admin database migrate foodrun --to-format=block --verbose
```

> ⚠️ Danger: Downgrades are generally not supported once a database has been opened by a newer version. Keep the pre-upgrade backup until the new version has run in production for a while.

### K.5 Schema migrations

Graphs have a schema too: constraints, indexes, and the shape of data. Version it like code.

| Tool | Label | How it works |
|---|---|---|
| neo4j-migrations (Michael Simons, Neo4j Labs) | External tool (OSS) | Versioned `.cypher` files (`V001__Create_constraints.cypher`), CLI, Java API, Spring Boot / Quarkus integration |
| Liquibase-Neo4j | External tool (OSS) | Liquibase changelogs with Cypher change sets |
| Plain scripts in CI | External | `cypher-shell -f migrations/001.cypher`, with `IF NOT EXISTS` everywhere |

```cypher
// migrations/V001__foodrun_constraints.cypher
CREATE CONSTRAINT customer_id IF NOT EXISTS FOR (c:Customer) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT order_id    IF NOT EXISTS FOR (o:Order)    REQUIRE o.id IS UNIQUE;
CREATE CONSTRAINT courier_id  IF NOT EXISTS FOR (c:Courier)  REQUIRE c.id IS UNIQUE;
CREATE INDEX order_status_created IF NOT EXISTS FOR (o:Order) ON (o.status, o.createdAt);
```

Data migrations (for example renaming a property on 20 million orders) should run in batches:

```cypher
MATCH (o:Order) WHERE o.created_at IS NOT NULL
CALL (o) {
  SET o.createdAt = o.created_at
  REMOVE o.created_at
} IN TRANSACTIONS OF 10000 ROWS;
```

### K.6 Index maintenance

- Neo4j keeps indexes up to date on every write. There is no `REINDEX` you need to run on a schedule.
- New indexes populate in the background. Watch `populationPercent` (J.3); queries do not use the index until it is `ONLINE`.
- A `FAILED` index: read `SHOW INDEXES YIELD name, state, failureMessage`, fix the cause, then `DROP INDEX` and `CREATE INDEX` again.
- After a big bulk load, planner statistics refresh on their own once enough data changes (`dbms.index_sampling.*` settings). To force it: `CALL db.resampleOutdatedIndexes();` and clear old plans with `CALL db.clearQueryCaches();`.

### K.7 Reclaiming space

Neo4j reuses freed record IDs, but files do not shrink after large deletes.

```bash
# Offline compaction: copy the database into a new, compact store. ⚠️ VERIFY edition and flags
# 1. In cypher-shell on the system database:  STOP DATABASE foodrun;
bin/neo4j-admin database copy foodrun foodrun_compact --compact-node-store=true
# then create the new database from it, switch the app, drop the old one
```

`neo4j-admin database copy` can also drop unused labels/properties while copying (`--skip-labels`, `--skip-properties` ⚠️ VERIFY), which is a clean way to remove waste found in H.11.

### K.8 Housekeeping commands

```bash
bin/neo4j status
bin/neo4j-admin server report --to-path=/tmp/report      # collects logs, config, metrics for support. ⚠️ VERIFY subcommand
bin/neo4j-admin server memory-recommendation --memory=64g --docker
bin/neo4j-admin dbms set-initial-password '...'
bin/neo4j-admin server validate-config                  # check neo4j.conf before restart. ⚠️ VERIFY subcommand name
```

```cypher
// system database
SHOW DATABASES;
STOP DATABASE foodrun_staging;
START DATABASE foodrun_staging;
ALTER DATABASE foodrun SET ACCESS READ ONLY;     // for maintenance windows
ALTER DATABASE foodrun SET ACCESS READ WRITE;
```

### K.9 Health-check script

```bash
#!/usr/bin/env bash
# foodrun-neo4j-health.sh: quick daily health check (read-only)
set -euo pipefail
NEO4J_URI="${NEO4J_URI:-neo4j+s://neo4j.foodrun.internal:7687}"
USER="${NEO4J_USER:-ops_reader}"
: "${NEO4J_PASSWORD:?set NEO4J_PASSWORD}"

run() { cypher-shell -a "$NEO4J_URI" -u "$USER" -p "$NEO4J_PASSWORD" --format plain "$@"; }

echo "== Databases =="
run -d system "SHOW DATABASES YIELD name, role, currentStatus, writer RETURN name, role, currentStatus, writer;"

echo "== Long transactions (> 30s) =="
run -d foodrun "SHOW TRANSACTIONS YIELD transactionId, elapsedTime, username WHERE elapsedTime > duration('PT30S') RETURN *;"

echo "== Indexes not online =="
run -d foodrun "SHOW INDEXES YIELD name, state WHERE state <> 'ONLINE' RETURN name, state;"

echo "== Disk =="
df -h /var/lib/neo4j | tail -1
```

### K.10 Maintenance schedule

| When | Task |
|---|---|
| **Daily** | Check backups succeeded (full or differential) · Run the health check (K.9) · Glance at alerts: page cache, heap, GC, disk · Check `SHOW DATABASES` for anything not `online` |
| **Weekly** | Review top-10 slow queries from the query log and `PROFILE` the worst · Check disk growth trend · Check failed logins in `security.log` · Apply patch releases in staging |
| **Monthly** | Restore a backup into a scratch server and run `neo4j-admin database check` · Run the unused-index query (H.3) · Review users and roles · Patch production (rolling) · Check certificate expiry dates |
| **Quarterly** | Waste Hunt (H.11) · Capacity review: store size vs page cache, heap usage, CPU at peak · DR drill: fail over a cluster member or restore in another region · Review upgrade path (next calendar release / next LTS) · Re-test pool and timeout settings under load |
| **Yearly** | Plan the LTS upgrade · Review edition / Aura tier against needs · Rotate long-lived credentials |

**Official docs:** [Backup and restore](https://neo4j.com/docs/operations-manual/current/backup-restore/) · [neo4j-admin](https://neo4j.com/docs/operations-manual/current/neo4j-admin-neo4j-cli/) · [Upgrade and migration](https://neo4j.com/docs/upgrade-migration-guide/current/) · [Consistency checker](https://neo4j.com/docs/operations-manual/current/backup-restore/consistency-checker/) · [Store formats](https://neo4j.com/docs/operations-manual/current/database-internals/store-formats/)

---

## L. Extensions, Plugins & Ecosystem

### L.1 The main pieces

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| **APOC Core** | Procedures / functions | ~450 utilities: batching (`apoc.periodic.iterate`), refactoring, path expansion, JSON/maps, date helpers, triggers | Ships in `labs/`; copy to `plugins/`, or Docker `NEO4J_PLUGINS='["apoc"]'` | Apache 2.0 | Same version as Neo4j (APOC 2026.11 for Neo4j 2026.11) | Neo4j |
| **APOC Extended** | Procedures | Extra integrations: load from JDBC, Elasticsearch, MongoDB, S3, export, ML helpers | Separate jar from GitHub releases | Apache 2.0 | Matched to Neo4j version | Community (Neo4j Labs) — fewer guarantees |
| **Graph Data Science (GDS)** | Analytics library | 65+ algorithms: PageRank, Louvain, node similarity, shortest paths, embeddings (FastRP, GraphSAGE), link prediction pipelines | `plugins/` jar or `NEO4J_PLUGINS='["graph-data-science"]'` | Community: GPLv3 · Enterprise: commercial (more threads, model catalog persistence, faster in-memory format) | Check the GDS compatibility matrix per Neo4j version | Neo4j |
| **AuraDS / GDS Sessions** | Managed analytics | GDS without running servers; sessions attach to AuraDB or self-managed DBs | Aura console / Python client | Commercial | Aura | Neo4j |
| **Neo4j Bloom** | Visual exploration | Point-and-click graph exploration for business users, perspectives, search phrases | Built into Aura; server plugin for self-managed | Commercial (free limited version in Desktop ⚠️ VERIFY) | Matched to Neo4j | Neo4j |
| **Neo4j Browser / Query / Workspace** | Developer UI | Run Cypher, see graphs and tables; Workspace in Aura joins Query, Explore (Bloom) and Import | Browser ships with the server (`:7474`); Workspace in Aura | Free with the product | Any supported version | Neo4j |
| **Neo4j Desktop** | Local dev | Manage local DBs, plugins, versions on a laptop | Download app | Free for developers | Local | Neo4j |
| **cypher-shell** | CLI | Scripts, CI, admin | Ships in `bin/` | Same as server | Any | Neo4j |
| **Data Importer** | Load tool | No-code CSV mapping and import (Aura Import, standalone) | Aura / web | Free | Aura and self-managed | Neo4j |
| **Neo4j Connector for Apache Kafka** | Streaming | Source (CDC → Kafka) and sink (Kafka → Cypher) via Kafka Connect | Kafka Connect plugin (Confluent Hub) | Apache 2.0 (connector) ⚠️ VERIFY; CDC needs Enterprise or Aura | Neo4j 5.x / 2025+ | Neo4j |
| **Change Data Capture (CDC)** | Streaming | Read changes with `db.cdc.query` (`db.cdc.mode=FULL` or `DIFF`) | Setting per database | Native (paid edition / license) and Aura | 5.13+ | Neo4j |
| **Neo4j Connector for Apache Spark** | Batch / lakehouse | Read and write DataFrames, works on Databricks | Maven package `org.neo4j:neo4j-connector-apache-spark_2.12...` | Apache 2.0 | Spark 3.x ⚠️ VERIFY Scala/Spark matrix | Neo4j |
| **Neo4j GraphQL Library** | API | Generate a GraphQL API from type definitions | `npm i @neo4j/graphql` | Apache 2.0 | Neo4j 5.x / 2025+ | Neo4j |
| **Official drivers** | Client | Python, Java, JavaScript, .NET, Go; community drivers for Rust and others | Package managers | Apache 2.0 | 5.x drivers work with 5.x and calendar versions | Neo4j |
| **Neo4j Ops Manager (NOM)** | Operations | Monitor, alert, manage upgrades for many servers | Server + agents | Commercial (with Enterprise) | Enterprise 4.4+ / 5.x | Neo4j |
| **Helm charts** | Kubernetes | Standalone and cluster installs on K8s | `helm repo add neo4j https://helm.neo4j.com/neo4j` | Apache 2.0 | Matched to Neo4j version | Neo4j |
| **Neo4j Kubernetes Operator** | Kubernetes | Operator-style management | ⚠️ VERIFY availability and status in 2026 | — | — | — |
| **neo4j-migrations** | Schema migrations | Versioned Cypher migrations (K.5) | CLI / Maven / Spring Boot | Apache 2.0 | 4.4+ / 5.x | Neo4j Labs (community support) |
| **Liquibase-Neo4j** | Schema migrations | Liquibase extension | Liquibase plugin | Apache 2.0 | 4.4+ / 5.x | Liquibase community / Neo4j Labs |
| **GenAI / vector integrations** | AI | LangChain, LlamaIndex, Spring AI, `neo4j-graphrag` Python package, GenAI functions (`genai.vector.encode`) | pip / Maven; GenAI plugin | Apache 2.0 (most) | 5.11+ for vector indexes | Neo4j + community |
| **MCP servers for Neo4j** | AI agents | Let AI assistants run Cypher, read the schema, manage Aura | `mcp-neo4j-cypher` etc. | MIT / Apache 2.0 ⚠️ VERIFY | Any | Neo4j Labs |

### L.2 Installing plugins safely

```bash
# Docker: let the image download matched versions of APOC and GDS
docker run -d --name foodrun-neo4j \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/change-me-to-16-chars-plus \
  -e NEO4J_PLUGINS='["apoc", "graph-data-science"]' \
  -e NEO4J_dbms_security_procedures_unrestricted='apoc.*,gds.*' \
  -e NEO4J_dbms_security_procedures_allowlist='apoc.*,gds.*' \
  neo4j:2026.11.0-enterprise
```

```properties
# Tarball install: put jars in plugins/ and limit what loads
dbms.security.procedures.allowlist=apoc.coll.*,apoc.periodic.*,apoc.path.*,apoc.refactor.*,gds.*
dbms.security.procedures.unrestricted=gds.*
```

Rules:

- The plugin version **must** match the server version (APOC) or be on the compatibility matrix (GDS). A mismatch usually stops the server from starting.
- Upgrade plugins in the same change as the server.
- Allowlist only the procedure packages you use.

### L.3 GDS without hurting the database

```cypher
// 1. Estimate memory first
CALL gds.graph.project.estimate(['Customer','Restaurant'], {ORDERED_FROM: {orientation: 'UNDIRECTED'}})
YIELD requiredMemory, bytesMax;

// 2. Project only what the algorithm needs (projections live in heap)
MATCH (c:Customer)-[:PLACED]->(:Order)-[:FROM]->(r:Restaurant)
WITH gds.graph.project('foodrun_taste', c, r, {}, {undirectedRelationshipTypes: ['*']}) AS g
RETURN g.graphName, g.nodeCount, g.relationshipCount;

// 3. Estimate the algorithm, then run it
CALL gds.louvain.write.estimate('foodrun_taste', {writeProperty: 'tasteCommunity'}) YIELD requiredMemory;
CALL gds.louvain.write('foodrun_taste', {writeProperty: 'tasteCommunity'}) YIELD communityCount;

// 4. Always drop the projection
CALL gds.graph.drop('foodrun_taste');
```

Run GDS on a dedicated secondary or AuraDS / GDS Sessions so the writer keeps its heap.

### L.4 Choosing tools by need

| Need | First choice | Alternative |
|---|---|---|
| Batch updates of millions of nodes | `CALL { } IN TRANSACTIONS` (built in) | `apoc.periodic.iterate` |
| Initial load of a big dataset | `neo4j-admin database import` | Data Importer, Spark connector |
| Stream changes out | CDC + Kafka connector | Polling with timestamps |
| Graph algorithms | GDS | Precompute in Spark (GraphFrames) and load results |
| Business users exploring | Bloom / Aura Explore | Custom app with GraphQL |
| Kubernetes | Official Helm charts | Aura instead of running it yourself |

**Official docs:** [APOC](https://neo4j.com/docs/apoc/current/) · [Graph Data Science](https://neo4j.com/docs/graph-data-science/current/) · [Kafka connector](https://neo4j.com/docs/kafka/current/) · [Spark connector](https://neo4j.com/docs/spark/current/) · [GraphQL Library](https://neo4j.com/docs/graphql/current/) · [CDC](https://neo4j.com/docs/cdc/current/) · [Helm / Kubernetes](https://neo4j.com/docs/operations-manual/current/kubernetes/) · [Bloom](https://neo4j.com/docs/bloom-user-guide/current/)

---

## M. Workload Profiles (Production-Ready Configurations)

Each profile is a **starting point** for load testing. Memory numbers assume the server runs only Neo4j. Leave RAM for the OS (at least 1–2 GB on small servers, more on big ones) and for native memory such as Netty buffers and Lucene.

Formula used in every profile:

```text
RAM = OS reserve + heap + page cache (+ GDS / Lucene / other native memory)
page cache ≈ (store files + native index files) × 1.2   (capped by what is left)
heap: initial = max; 8–31 GB for most production servers
```

### M.1 Local development (laptop, Docker)

**Shape:** 1 developer, small FoodRun sample (< 1 GB), Community or Enterprise developer licence.

```properties
server.memory.heap.initial_size=1g
server.memory.heap.max_size=1g
server.memory.pagecache.size=1g
db.memory.transaction.max=256m
db.transaction.timeout=60s
db.logs.query.enabled=VERBOSE          # see every query while developing
db.logs.query.threshold=0s
server.default_listen_address=localhost
```

Or skip the install: AuraDB Free. Do not tune anything else locally; tune on production-like hardware.

### M.2 Small production (one city, single server)

**Shape:** 16 GB RAM, 4 vCPU, store ~6 GB, 50–200 queries per second, Community or Enterprise single instance. Needs good backups more than HA.

```properties
server.memory.heap.initial_size=4g
server.memory.heap.max_size=4g
server.memory.pagecache.size=8g
dbms.memory.transaction.total.max=2g
db.memory.transaction.max=512m
db.transaction.timeout=30s
server.bolt.thread_pool_max_size=200
db.logs.query.enabled=INFO
db.logs.query.threshold=500ms
db.tx_log.rotation.retention_policy=2 days 2G
```

Backups: nightly dump (Community, short stop) or online full + hourly differential (Enterprise). Drivers: pool 50 per app instance.

### M.3 Medium production (several cities, HA cluster)

**Shape:** 3 primaries, 64 GB RAM / 16 vCPU each, store ~35 GB, Enterprise or AuraDB Business Critical.

```properties
server.memory.heap.initial_size=16g
server.memory.heap.max_size=16g
server.memory.pagecache.size=42g
dbms.memory.transaction.total.max=10g
db.memory.transaction.max=1g
db.transaction.timeout=30s
server.bolt.thread_pool_max_size=400
initial.dbms.default_primaries_count=3
initial.dbms.default_secondaries_count=0
db.logs.query.threshold=500ms
server.metrics.prometheus.enabled=true
db.tx_log.rotation.retention_policy=1 days 4G
```

Backups from a follower. Driver URI `neo4j+s://`, `execute_read` for reads (spreads across followers).

### M.4 High-throughput OLTP (dispatch, live order tracking)

**Shape:** thousands of short reads and writes per second, p99 under 50 ms, 3 primaries + 2 secondaries, 128 GB RAM.

```properties
server.memory.heap.initial_size=24g
server.memory.heap.max_size=24g
server.memory.pagecache.size=90g
db.memory.transaction.max=256m          # OLTP queries should be tiny
db.transaction.timeout=5s
db.lock.acquisition.timeout=2s
server.bolt.thread_pool_min_size=50
server.bolt.thread_pool_max_size=800
db.logs.query.threshold=200ms
server.config.strict_validation.enabled=true
```

Rules: every lookup on a unique constraint, all queries parameterised, `execute_write` with idempotent queries (retries), short transactions, no analytics on these servers. Warm the page cache after restarts (`db.memory.pagecache.warmup.enable=true`, the default).

### M.5 Read-heavy (recommendations, menu browsing)

**Shape:** 95% reads. 3 primaries (small) + 3–5 secondaries (big page cache), or Aura with read replicas where offered ⚠️ VERIFY.

```properties
# On secondaries
server.memory.heap.initial_size=16g
server.memory.heap.max_size=16g
server.memory.pagecache.size=100g     # whole store hot
# ⚠️ VERIFY whether this is needed for user-database secondaries
server.cluster.system_database_mode=SECONDARY
initial.server.mode_constraint=SECONDARY
```

```cypher
// Add read capacity to the FoodRun database
ALTER DATABASE foodrun SET TOPOLOGY 3 PRIMARIES 3 SECONDARIES;
```

App: `execute_read` everywhere it can, bookmarks only where read-your-own-writes matters, results cached for menu data (E.6).

### M.6 Write-heavy (order events, courier status, imports)

**Shape:** sustained writes (thousands of nodes/relationships per second), 3 primaries, fast NVMe disks.

```properties
server.memory.heap.initial_size=24g
server.memory.heap.max_size=24g
server.memory.pagecache.size=64g
db.memory.transaction.max=2g            # batches of 10k rows
db.checkpoint.interval.time=15m
db.checkpoint.iops.limit=-1             # do not throttle checkpoints on fast NVMe ⚠️ VERIFY default (600)
db.tx_log.rotation.size=512M
db.tx_log.rotation.retention_policy=1 days 8G
db.lock.acquisition.timeout=10s
```

Rules: batch writes with `UNWIND $rows AS row` (1k–10k rows per transaction), `MERGE` only on constrained properties, sort input by node id to reduce lock waits, avoid writing to super nodes (F.7), do not store per-second telemetry. Initial loads with `neo4j-admin database import`.

### M.7 Analytics / graph data science

**Shape:** nightly community detection, similarity and fraud rings on FoodRun, not user-facing. Dedicated secondary or AuraDS / GDS Sessions.

```properties
server.memory.heap.initial_size=96g      # GDS projections live in heap
server.memory.heap.max_size=96g
server.memory.pagecache.size=40g         # enough to read the store while projecting
db.memory.transaction.max=0              # no per-transaction limit (0 = unlimited) ⚠️ VERIFY semantics
db.transaction.timeout=0                 # long jobs; protect with GDS estimates instead
dbms.cypher.parallel.worker_limit=0      # parallel runtime uses all cores (Enterprise) ⚠️ VERIFY key
initial.server.mode_constraint=SECONDARY
```

Rules: `estimate` before every algorithm, drop projections afterwards, use `CYPHER runtime=parallel` for big read-only aggregations (Enterprise), write results back as properties for OLTP to read.

### M.8 Profiles side by side

| Setting | M.1 Dev | M.2 Small | M.3 Medium | M.4 OLTP | M.5 Read | M.6 Write | M.7 Analytics |
|---|---|---|---|---|---|---|---|
| RAM | 4–8 GB | 16 GB | 64 GB | 128 GB | 128 GB (secondaries) | 96–128 GB | 160+ GB |
| Heap | 1g | 4g | 16g | 24g | 16g | 24g | 96g |
| Page cache | 1g | 8g | 42g | 90g | 100g | 64g | 40g |
| Tx timeout | 60s | 30s | 30s | 5s | 30s | 60s | none |
| Topology | single | single | 3P | 3P + 2S | 3P + 3–5S | 3P | dedicated S |
| Edition | Any / Aura Free | Community or Enterprise | Enterprise / Aura BC | Enterprise / Aura BC | Enterprise | Enterprise | Enterprise GDS / AuraDS |

**Official docs:** [Memory configuration](https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/) · [Performance](https://neo4j.com/docs/operations-manual/current/performance/) · [Clustering setup](https://neo4j.com/docs/operations-manual/current/clustering/setup/) · [Configuration settings](https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/)

---

## N. Troubleshooting & Anti-Patterns

Format: **Symptom → Diagnose → Root causes → Fix → Prevent.** Commands are Cypher (run in Browser or `cypher-shell`) unless shown as shell.

### N.1 Connection exhaustion
- **Symptom:** the app logs "failed to obtain a connection from the pool within 60s" (Python driver default acquisition timeout); requests queue; server Bolt threads all busy.
- **Diagnose:** metric `neo4j_dbms_bolt_connections_running` vs `server.bolt.thread_pool_max_size`; `SHOW TRANSACTIONS YIELD transactionId, clientAddress, elapsedTime, metaData` grouped by client; count app instances × driver `max_connection_pool_size`.
- **Root causes:** one driver per request instead of a singleton; many app replicas each with the default pool of 100; slow queries holding connections; sessions never closed.
- **Fix:** make the driver a singleton (D.10); lower the per-instance pool; kill runaway transactions with `TERMINATE TRANSACTIONS 'foodrun-transaction-42'`; fix the slow query that holds the connection.
- **Prevent:** a connection budget (D.5); alert at 80% of the Bolt thread pool; `metadata` on every transaction so you know which service holds what.

### N.2 High CPU
- **Symptom:** CPU near 100%, p95 latency climbing, Bolt queue growing.
- **Diagnose:** `SHOW TRANSACTIONS YIELD transactionId, currentQuery, elapsedTime, cpuTime ORDER BY elapsedTime DESC LIMIT 10` (`cpuTime` needs `db.track_query_cpu_time=true` ⚠️ VERIFY name); query log entries over `db.logs.query.threshold`; `PROFILE` the top offender and look for `AllNodesScan`, `NodeByLabelScan`, `CartesianProduct`.
- **Root causes:** missing index on the anchor node; unbounded variable-length paths (`[:KNOWS*]`); literal values instead of parameters (re-planning on every call); GDS algorithms or the parallel runtime sharing CPU with OLTP.
- **Fix:** add the index or constraint; bound paths (`*1..3`); switch to parameters; move analytics to a secondary or a separate GDS server (G, M.7).
- **Prevent:** `PROFILE` key queries in CI; `db.transaction.timeout` as a safety net; separate OLTP and analytics.

### N.3 High memory / heap pressure / OOM kills
- **Symptom:** `MemoryPoolOutOfMemoryError` in queries; long GC pauses; the container killed with exit code 137; in clusters, the server falls out of the Raft group during a pause.
- **Diagnose:** `debug.log` and `gc.log`; metric `neo4j_dbms_vm_heap_used` after GC; `SHOW TRANSACTIONS YIELD transactionId, currentQuery, estimatedUsedHeapMemory` ⚠️ VERIFY column; `dmesg -T | grep -i oom` (shell); compare heap + page cache + off-heap with the container limit.
- **Root causes:** one huge write transaction (millions of rows in one commit); `collect()` over a whole label; heap initial ≠ max; page cache plus heap set to the full container memory, leaving nothing for the OS and off-heap.
- **Fix:** batch writes with `CALL { ... } IN TRANSACTIONS OF 10000 ROWS`; set `db.memory.transaction.max` and `dbms.memory.transaction.total.max`; size from `neo4j-admin server memory-recommendation`; heap initial = max.
- **Prevent:** keep about 1–2 GB plus off-heap headroom for the OS (E); alert on heap after GC > 85%; load-test the biggest import.

> ⚠️ Danger: Do not "fix" GC pauses by giving the heap all the RAM. A bigger heap means longer pauses and a smaller page cache, which makes reads slower. Most graphs want a moderate heap and a page cache sized to the store.

### N.4 Disk saturation (I/O or space)
- **Symptom:** checkpoints take minutes; write latency spikes; disk-full errors; the database may stop accepting writes or panic.
- **Diagnose:** `iostat -x 5` and `df -h` (shell); `du -sh data/transactions/*`; metric `neo4j_database_<db>_check_point_duration`; `debug.log` lines about checkpoints and log pruning.
- **Root causes:** long `db.tx_log.rotation.retention_policy`; backups or dumps written to the data disk; slow network storage; bulk imports at peak time.
- **Fix:** shorten retention (keep enough for your backup interval); move backups to another volume; tune `db.checkpoint.iops.limit`; put transaction logs on their own fast disk (`server.directories.transaction.logs.root`).
- **Prevent:** alert at 70% disk; capacity plan from store growth (J.4 #12); local SSD/NVMe for data and logs.

### N.5 Slow queries
- **Symptom:** a few endpoints slow; query log fills with entries over the threshold.
- **Diagnose:** `query.log` with `db.logs.query.threshold=1s`; `EXPLAIN` / `PROFILE` the query, read rows and db hits per operator; `SHOW INDEXES` to confirm the index is `ONLINE`.
- **Root causes:** no index for the starting node; type mismatch (string id vs integer) so the index is skipped; OPTIONAL MATCH chains multiplying rows; returning whole nodes instead of the few properties needed; stale plan after big data changes.
- **Fix:** add the index; anchor on the most selective node; `WITH ... LIMIT` early; return only needed properties; `CALL db.clearQueryCaches()` after a large load ⚠️ VERIFY procedure name for your version.
- **Prevent:** a "top 20 queries" list with expected db hits; review `PROFILE` plans when the data grows 10×.

### N.6 Lock contention and deadlocks
- **Symptom:** `Neo.TransientError.Transaction.DeadlockDetected`; `LockClient` timeouts; write throughput falls when traffic rises.
- **Diagnose:** `SHOW TRANSACTIONS YIELD transactionId, status, activeLockCount, currentQuery` (status shows "Blocked by" ⚠️ VERIFY wording); rollback rate (J.4 #7).
- **Root causes:** many writers updating the same hot node (for example `Restaurant.orderCount` on a popular restaurant); relationship creation on a super node; batches that lock nodes in different orders; long transactions holding locks.
- **Fix:** use managed transactions (drivers retry transient errors automatically); sort batch rows by id so locks are taken in one order; drop hot counters and compute them with a query or an aggregate node per hour; keep transactions short.
- **Prevent:** set `db.lock.acquisition.timeout`; design to avoid hot nodes (N.13); load-test concurrent writers.

### N.7 Replication lag and leader flapping (cluster, Enterprise)
- **Symptom:** reads from secondaries return old data; `SHOW DATABASES` shows a member not `online`; leader changes several times an hour.
- **Diagnose:** `SHOW DATABASES YIELD name, address, role, currentStatus, lastCommittedTxn, replicationLag` ⚠️ VERIFY columns; `SHOW SERVERS`; `debug.log` election messages; GC pauses on the leader.
- **Root causes:** GC pauses longer than the failure detection window; slow or saturated network; a secondary overloaded by analytics; large transactions that take long to ship.
- **Fix:** fix heap sizing first (N.3); give secondaries their own resources; batch large writes; use bookmarks so a client reads its own writes (D.7).
- **Prevent:** alert on leader changes and lag (J.4 #14–15); keep primaries on similar hardware in low-latency zones; an odd number of primaries (3 or 5).

### N.8 Cache misses (working set does not fit)
- **Symptom:** page cache hit ratio below 0.95; reads slow after a restart or after the store grew.
- **Diagnose:** `neo4j_dbms_page_cache_hit_ratio` and `..._page_faults_total`; compare `SHOW DATABASES YIELD name, store` (or `du` on the store) with `server.memory.pagecache.size`.
- **Root causes:** page cache left at the default heuristic; the store grew past the cache; a reporting query scanning everything evicts hot pages; a cold cache after restart.
- **Fix:** set the page cache to store + native indexes × 1.2 (E); move scans to a secondary; keep page cache warmup enabled (Enterprise) ⚠️ VERIFY setting `db.memory.pagecache.warmup.enable`.
- **Prevent:** recheck sizing monthly (K.10); alert on hit ratio; trim unused properties and indexes (H).

### N.9 Connection leaks
- **Symptom:** pool "in use" count only ever grows; acquisition timeouts after hours of uptime; restarting the app "fixes" it.
- **Diagnose:** driver pool metrics or debug logging; `SHOW TRANSACTIONS` shows idle open transactions from the same client; code review for sessions opened without `with` / `try-finally`.
- **Root causes:** sessions or results never closed; explicit transactions left open on an error path; a result object kept around after the request ended.
- **Fix:** always `with driver.session(database="foodrun") as session:` (Python) or the equivalent close in other drivers; prefer `execute_read` / `execute_write` or `driver.execute_query`, which close for you.
- **Prevent:** a linter rule or code review checklist; `db.transaction.timeout` so a leaked transaction cannot hold locks forever; driver `max_connection_lifetime`.

### N.10 Excessive indexing
- **Symptom:** slow writes and imports; the index folder is a large share of the store; the page cache fills with index pages.
- **Diagnose:** `SHOW INDEXES YIELD name, type, lastRead, readCount, owningConstraint` and look for `readCount` 0 or an old `lastRead`.
- **Root causes:** "index everything" habits from SQL; duplicate range and text indexes on one property; full-text or vector indexes kept after the feature was dropped.
- **Fix:** drop unused indexes (`DROP INDEX menuitem_name_text IF EXISTS`) after checking over a full business cycle; keep constraint-backed indexes.
- **Prevent:** each new index needs a named query that uses it; quarterly index review (K.10).

### N.11 Poor partitioning (composite databases and Infinigraph)
- **Symptom:** queries across composite constituents are slow; one shard or database does all the work.
- **Diagnose:** `SHOW DATABASES` and `SHOW ALIASES FOR DATABASES`; `PROFILE` shows remote calls per constituent; per-database metrics show one hot database.
- **Root causes:** splitting the graph by a key that most queries cross (for example by zone, when most queries follow couriers between zones); using composite databases to fix a problem that a bigger page cache would solve.
- **Fix:** split only along boundaries that queries rarely cross (tenant, region); keep the whole FoodRun graph in one database until it truly outgrows one server.
- **Prevent:** model the top queries before choosing a split; read G on when sharding (Infinigraph, Native (paid edition / license)) is worth it.

### N.12 Unnecessary background jobs
- **Symptom:** CPU or memory busy at quiet times; heap full of things no query is using.
- **Diagnose:** `CALL apoc.periodic.list()` for repeating APOC jobs; `CALL gds.graph.list()` for in-memory GDS projections; `SHOW TRANSACTIONS` at night; check for CSV metrics or `DEBUG` logging left on.
- **Root causes:** forgotten `apoc.periodic.repeat` jobs; GDS graph projections never dropped; backups or consistency checks running on the leader during peak.
- **Fix:** `CALL apoc.periodic.cancel('nightly-recount')`; `CALL gds.graph.drop('foodrun-routes')`; move backups and checks to a secondary or off-peak.
- **Prevent:** every job has an owner and a schedule document; drop GDS projections at the end of each analytics script (L.3).

### N.13 Neo4j-specific: super nodes (dense nodes)
- **Symptom:** any query touching one node (for example a `Zone` with millions of `LIVES_IN` relationships) is slow, and writes to it deadlock.
- **Diagnose:** `MATCH (z:Zone) RETURN z.name, COUNT { (z)<-[:LIVES_IN]-() } AS degree ORDER BY degree DESC LIMIT 10`.
- **Root causes:** modelling a common category as a node that everything connects to; time-less relationships that grow forever.
- **Fix:** filter by relationship type and direction so only the needed group is read; add an intermediate node (for example `(:Zone)-[:HAS_DAY]->(:ZoneDay {date})`); turn low-value links into properties.
- **Prevent:** estimate degree per node type during modelling; alert on max degree in a weekly job.

### N.14 Neo4j-specific: the Eager operator
- **Symptom:** an import or large update uses huge heap or runs out of memory, even though it is batched.
- **Diagnose:** `EXPLAIN` the statement and look for an `Eager` operator in the plan.
- **Root causes:** the query reads and writes the same pattern (for example `MATCH` and `MERGE` on the same label in one statement), so Cypher must load all rows first to keep the result correct.
- **Fix:** split into separate passes (create nodes first, then relationships); use `CALL { ... } IN TRANSACTIONS`; for the first big load use `neo4j-admin database import` (offline, no Eager, no transactions).
- **Prevent:** `EXPLAIN` every import script before running it on full data.

### N.15 Neo4j-specific: MERGE without a constraint (duplicates)
- **Symptom:** two `Customer` nodes with the same email; counts too high.
- **Diagnose:** `MATCH (c:Customer) WITH c.email AS e, count(*) AS n WHERE n > 1 RETURN e, n LIMIT 20`.
- **Root causes:** `MERGE` checks and creates in two steps; without a uniqueness constraint, two concurrent transactions can both create; also slow, because `MERGE` scans without an index.
- **Fix:** deduplicate (`apoc.refactor.mergeNodes`), then `CREATE CONSTRAINT customer_email IF NOT EXISTS FOR (c:Customer) REQUIRE c.email IS UNIQUE`.
- **Prevent:** a constraint for every key you `MERGE` on, created in a migration before data loads (K.5).

### N.16 Neo4j-specific: Cypher 5 vs Cypher 25 surprises
- **Symptom:** a query that worked before an upgrade now errors or warns, or returns a different shape.
- **Diagnose:** check `db.query.default_language` and the database option; run the query with an explicit `CYPHER 5` or `CYPHER 25` prefix; read deprecation notifications returned to the driver.
- **Root causes:** the database or server default changed to Cypher 25; features removed in 25 that were deprecated in 5.
- **Fix:** pin the old language per query (`CYPHER 5 MATCH ...`) or per database while you migrate; then fix the deprecated syntax.
- **Prevent:** log driver notifications in tests; upgrade the language on staging first (K.4).

### N.17 Neo4j-specific: store format migration
- **Symptom:** after an upgrade, the database will not start, or some new feature is missing; or migration is slow and fills the disk.
- **Diagnose:** `SHOW DATABASES YIELD name, store`; `debug.log` messages about format; free disk compared with store size.
- **Root causes:** an old deprecated format (`standard`, `high_limit`) left in place; not enough free disk for the copy; the app stores `elementId()` values that change.
- **Fix:** take a backup; stop the database; `neo4j-admin database migrate --to-format=block foodrun`; restart; let indexes repopulate before traffic.
- **Prevent:** keep your own business keys (`orderId`), never store internal ids; rehearse the migration on a restored copy (A.4 Danger).

### N.18 Anti-patterns summary

| Anti-pattern | Why it hurts | Do instead |
|---|---|---|
| New driver per request | TLS + routing setup each time, connection storms | One driver per process (D) |
| Literal values in Cypher | Re-planning, plan cache churn, injection risk | Named parameters (`$orderId`) |
| One giant transaction | Heap blow-up, long locks, slow replication | Batches of 1k–50k rows |
| `MATCH (n)` with no label | Scans the whole store | Label + indexed property anchor |
| Unbounded `*` paths | Exponential work | `*1..n` with a small n |
| Hot counter properties | Lock contention | Compute or bucket by time |
| Using `id()` / `elementId()` as business keys | Change after migration or delete | Own keys + uniqueness constraint |
| Heap = all RAM | Long GC, no page cache | Sized heap + page cache (E) |
| OLTP and GDS on one server | CPU and memory fights | Secondary or separate GDS server |
| Disabling auth "just for dev" in a shared network | Open database | Auth on, least-privilege roles (I) |

**Official docs:** [Query tuning](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/) · [Execution plan operators](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/operators/) · [Memory configuration](https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/) · [Transaction management](https://neo4j.com/docs/operations-manual/current/database-internals/transaction-management/) · [Locks and deadlocks](https://neo4j.com/docs/operations-manual/current/database-internals/locks-deadlocks/) · [Clustering monitoring](https://neo4j.com/docs/operations-manual/current/clustering/monitoring/)

---

## O. Quick Reference & Checklists

### O.1 Essential admin commands

```bash
# Server and memory (shell)
bin/neo4j status | start | stop | console
bin/neo4j-admin server memory-recommendation --memory=32g
bin/neo4j-admin server validate-config                      # ⚠️ VERIFY subcommand name for your version
bin/neo4j-admin database info foodrun
# Backup and restore (backup/restore: Enterprise; dump/load: all editions, offline)
bin/neo4j-admin database dump foodrun --to-path=/backups
bin/neo4j-admin database load foodrun --from-path=/backups --overwrite-destination=true
bin/neo4j-admin database backup foodrun --to-path=/backups   # online, Enterprise
bin/neo4j-admin database check foodrun                       # consistency check, offline or on a backup
bin/neo4j-admin database migrate --to-format=block foodrun   # offline
bin/neo4j-admin database import full foodrun --nodes=... --relationships=...
```

```cypher
SHOW SERVERS;  SHOW DATABASES;  SHOW INDEXES;  SHOW CONSTRAINTS;
SHOW TRANSACTIONS YIELD transactionId, currentQuery, elapsedTime, clientAddress;
TERMINATE TRANSACTIONS 'foodrun-transaction-42';
SHOW SETTINGS YIELD name, value WHERE name STARTS WITH 'server.memory';
CALL dbms.setConfigValue('db.logs.query.threshold', '500ms');   // dynamic settings only
EXPLAIN MATCH (r:Restaurant {restaurantId: $id}) RETURN r;
PROFILE MATCH (r:Restaurant {restaurantId: $id})<-[:FROM]-(o:Order) RETURN count(o);
SHOW USERS;  SHOW ROLES;  SHOW PRIVILEGES;
```

### O.2 Top 20 parameters

| # | Parameter | Default (2026.11) | Scope | Section |
|---|---|---|---|---|
| 1 | `server.memory.pagecache.size` | Heuristic at startup ⚠️ VERIFY | restart | C, E |
| 2 | `server.memory.heap.initial_size` | JVM heuristic | restart | C, E |
| 3 | `server.memory.heap.max_size` | JVM heuristic | restart | C, E |
| 4 | `dbms.memory.transaction.total.max` | 70% of heap | dynamic | C, F |
| 5 | `db.memory.transaction.max` | `0B` (unlimited) | dynamic | C, F |
| 6 | `db.transaction.timeout` | `0s` (no limit) | dynamic | C, F |
| 7 | `db.lock.acquisition.timeout` | `0s` (wait) | dynamic | C, N.6 |
| 8 | `db.transaction.concurrent.maximum` | `1000` | dynamic | C |
| 9 | `server.bolt.thread_pool_max_size` | `400` | restart | C, D |
| 10 | `server.bolt.thread_pool_min_size` | `5` | restart | C, D |
| 11 | `server.bolt.connection_keep_alive` | `1m` ⚠️ VERIFY | restart | C, D |
| 12 | `db.tx_log.rotation.retention_policy` | `2 days 2G` | dynamic | C, K |
| 13 | `db.checkpoint.iops.limit` | `600` (Enterprise) | dynamic | C, F |
| 14 | `db.logs.query.enabled` | `VERBOSE` | dynamic | J |
| 15 | `db.logs.query.threshold` | `0s` | dynamic | J |
| 16 | `server.memory.query_cache.per_db_cache_num_entries` | `1000` | dynamic | C, E |
| 17 | `db.query.default_language` | `CYPHER_5` if unset ⚠️ VERIFY | restart | C, N.16 |
| 18 | `server.cypher.parallel.worker_limit` | `0` (all cores, Enterprise) | restart | C, M.7 |
| 19 | `dbms.security.procedures.unrestricted` | Unset | restart | I, L |
| 20 | `server.bolt.tls_level` | `DISABLED` ⚠️ VERIFY | restart | I |

### O.3 Performance tuning checklist
- [ ] Page cache sized to store + native indexes × 1.2; hit ratio ≥ 0.98
- [ ] Heap initial = max, sized from `memory-recommendation`; GC pauses short
- [ ] Every `MERGE` key has a uniqueness constraint; every query anchor has an index
- [ ] All queries use named parameters; top 20 queries `PROFILE`d with no `AllNodesScan` or `Eager`
- [ ] Writes batched (`UNWIND` + `CALL { } IN TRANSACTIONS`); first load with `neo4j-admin database import`
- [ ] One driver per process; managed transactions; reads routed to secondaries

### O.4 Production readiness checklist
- [ ] Version is the latest calendar release or 5.26 LTS, with a known upgrade path
- [ ] Memory set explicitly (no heuristics), also in containers
- [ ] Cluster of 3+ primaries (Enterprise) or Aura Business Critical if HA is required
- [ ] Backups scheduled, copied off-server and a restore tested this quarter
- [ ] Transaction timeout and memory limits set
- [ ] Schema migrations versioned (neo4j-migrations or Liquibase-Neo4j)

### O.5 Security checklist
- [ ] Default `neo4j` password changed; auth enabled everywhere
- [ ] TLS on Bolt and HTTPS; HTTP connector off if unused
- [ ] Least-privilege roles per service (Enterprise RBAC); no app runs as admin
- [ ] Only needed procedures allowed (`dbms.security.procedures.allowlist`)
- [ ] `LOAD CSV` limited to the import folder; network access restricted to app subnets
- [ ] Security log reviewed; secrets in a vault, not in `neo4j.conf`

### O.6 Monitoring checklist
- [ ] Prometheus endpoint (Enterprise) or Aura metrics integration scraped
- [ ] Alerts: page cache hit ratio, heap after GC, GC pauses, disk free, leader changes, replication lag
- [ ] Query log on with a threshold; slow queries reviewed weekly
- [ ] Transaction `metadata` set by every service
- [ ] App-side p95/p99 per query name

### O.7 Cost / efficiency checklist
- [ ] Right-sized instance: RAM for page cache first, CPU second
- [ ] Unused indexes and properties dropped; store size reviewed monthly
- [ ] GDS projections dropped after use; analytics on a separate server or AuraDS session
- [ ] Aura: right tier, paused dev instances, see [neo4j.com/pricing](https://neo4j.com/pricing/)
- [ ] Transaction log retention matches the backup interval, no longer

### O.8 Commonly used tools

| Tool | Use | Label |
|---|---|---|
| Neo4j Browser / Workspace / Query | Run Cypher, view plans | Native |
| `cypher-shell` | Scripts, CI, health checks | Native |
| `neo4j-admin` | Memory, backup, import, migrate, check | Native (backup/restore: Native (paid edition / license)) |
| Neo4j Ops Manager | Fleet monitoring and admin | Native (paid edition / license) |
| Aura Console | Managed instances, metrics, backups | Managed-service only |
| APOC | Utility procedures | External tool (OSS) (APOC Core ships with Neo4j) |
| Graph Data Science | Graph algorithms | Native (paid edition / license) for Enterprise features; Community edition of GDS is OSS |
| neo4j-migrations / Liquibase-Neo4j | Schema migrations | External tool (OSS) |
| Prometheus + Grafana | Metrics and dashboards | External tool (OSS) |

**Official docs:** [neo4j-admin reference](https://neo4j.com/docs/operations-manual/current/neo4j-admin-neo4j-cli/) · [Configuration settings](https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/) · [Security checklist](https://neo4j.com/docs/operations-manual/current/security/checklist/) · [Backup and restore](https://neo4j.com/docs/operations-manual/current/backup-restore/) · [Pricing](https://neo4j.com/pricing/)

---

## Sources

- Neo4j Operations Manual (current): https://neo4j.com/docs/operations-manual/current/
- Configuration settings reference: https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/
- Memory configuration: https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/
- Store formats: https://neo4j.com/docs/operations-manual/current/database-internals/store-formats/
- Transaction management: https://neo4j.com/docs/operations-manual/current/database-internals/transaction-management/
- Clustering: https://neo4j.com/docs/operations-manual/current/clustering/
- Backup and restore: https://neo4j.com/docs/operations-manual/current/backup-restore/
- Monitoring and metrics reference: https://neo4j.com/docs/operations-manual/current/monitoring/metrics/reference/
- Logging: https://neo4j.com/docs/operations-manual/current/monitoring/logging/
- Security: https://neo4j.com/docs/operations-manual/current/security/
- Kubernetes (Helm charts): https://neo4j.com/docs/operations-manual/current/kubernetes/
- Docker: https://neo4j.com/docs/operations-manual/current/docker/
- Cypher Manual and version selection: https://neo4j.com/docs/cypher-manual/current/queries/select-version/
- Query tuning and execution plans: https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/
- Indexes: https://neo4j.com/docs/cypher-manual/current/indexes/
- Python driver manual: https://neo4j.com/docs/python-manual/current/
- Java driver manual: https://neo4j.com/docs/java-manual/current/
- APOC: https://neo4j.com/docs/apoc/current/
- Graph Data Science: https://neo4j.com/docs/graph-data-science/current/
- Change Data Capture: https://neo4j.com/docs/cdc/current/
- Kafka connector: https://neo4j.com/docs/kafka/current/
- Spark connector: https://neo4j.com/docs/spark/current/
- Aura documentation: https://neo4j.com/docs/aura/
- Neo4j Ops Manager: https://neo4j.com/docs/ops-manager/current/
- Release notes and supported versions: https://neo4j.com/release-notes/
- Licensing: https://neo4j.com/licensing/
- Pricing (no prices are copied into this guide): https://neo4j.com/pricing/

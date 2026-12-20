# Redis — Architecture, Configuration & Efficiency Guide

> Commands reference: [01-commands.md](01-commands.md)
> Versions covered: Redis Open Source 7.2–8.x (checked against 8.12) · Valkey 7.2–9.x (checked against 9.2)
> Editions / services: Redis Open Source, Redis Stack (7.x), Redis Software (Enterprise, self-managed), Redis Cloud, Valkey; Amazon ElastiCache (Valkey / Redis OSS / Serverless), Amazon MemoryDB, Azure Cache for Redis (retiring), Azure Managed Redis, Google Cloud Memorystore (for Valkey / for Redis Cluster / for Redis)
> Last verified: 2026-12-12

**How to read this guide.** Redis is an in-memory data structure server. Almost every efficiency question for Redis comes down to three things: **how many bytes each key costs**, **how much time the single command thread spends per request**, and **how many sockets and buffers the clients hold open**. The levers below are ordered roughly by how often they pay off in production.

**Defaults in this guide** were read from the `config.c` source tables and the shipped `redis.conf` / `valkey.conf` of the tagged releases (Redis 7.2, 7.4, 8.0, 8.2–8.12; Valkey 8.0, 8.1, 9.2). Where the compiled default and the value in the shipped sample file differ, both are noted.

**Licensing timeline (read this before choosing a build):**

| Date | Event | License |
|---|---|---|
| up to Redis 7.2.x | Redis released under BSD 3-Clause | BSD-3 |
| 2024-03-20 | Redis Ltd. announces dual licensing for 7.4 and later | RSALv2 or SSPLv1 (source-available, not OSI open source) |
| 2024-03/04 | **Valkey** forked from Redis 7.2.4 under the Linux Foundation; first release 7.2.5 (2024-04-16) | BSD-3 |
| 2024-07-29 | Redis 7.4.0 GA, first release under RSALv2/SSPLv1 | RSALv2 / SSPLv1 |
| 2024-09-15 | Valkey 8.0.0 GA (async I/O threading, dual-channel replication) | BSD-3 |
| 2025-05-02 | Redis 8.0.0 GA; adds **AGPLv3** as a third option; Redis Stack modules (JSON, Query Engine, time series, probabilistic) folded into Redis Open Source | RSALv2 / SSPLv1 / AGPLv3 (your choice) |
| 2025-03-31 | Valkey 8.1.0 GA (new hash table, `COMMANDLOG`) | BSD-3 |
| 2025-10-21 | Valkey 9.0.0 GA (atomic slot migration, multiple databases in cluster mode) | BSD-3 |

Practical meaning: RSALv2 forbids offering Redis itself as a managed service to third parties; SSPLv1 requires releasing the service stack's source if you do; AGPLv3 requires releasing modifications you offer over a network. For internal use behind your own application, all three are usually workable, but **ask your legal team** — this guide is not legal advice. Valkey stays BSD-3 and is wire-compatible with Redis 7.2 clients; the two code bases have diverged since (labelled **[Valkey]** / **[Redis 8]** throughout).

---

## ⚡ Efficiency at a Glance

| Lever | What it saves | Type (Native/Paid/Managed/External) | Where configured | Section |
|---|---|---|---|---|
| Set `maxmemory` + an eviction policy (`allkeys-lru` / `allkeys-lfu` for caches) | Stops unbounded RAM growth; turns RAM into a fixed-size cache instead of an OOM crash | Native | `redis.conf` / `CONFIG SET` / managed parameter group | C, E |
| TTL on every cache key (`SET … EX`, `EXPIRE`, hash-field TTL `HEXPIRE` 7.4+) | Memory held by dead data | Native | Application code | E, H |
| Compact encodings (listpack / intset thresholds; small hashes instead of many string keys) | 2–10× memory per object for small collections (measure with `MEMORY USAGE`) | Native | `hash-max-listpack-*`, `zset-max-listpack-*`, `set-max-*` | E, F |
| Pipelining / batching (`MSET`, `MGET`, pipelines) | Round trips and syscalls; often 5–10× throughput for small commands | Native (client-side) | Client library | F |
| Client connection reuse (pool or multiplexer; one per process) | Server sockets, per-client buffers, TLS handshakes, CPU for connect/AUTH | External (client library) | Jedis/Lettuce/redis-py/go-redis/StackExchange.Redis config | D |
| `timeout` + `tcp-keepalive` | Leaked idle connections and their buffers; dead peers | Native | `redis.conf` / `CONFIG SET` | D |
| `maxmemory-clients` (client eviction, 7.0+) | Protects the dataset from runaway client buffers | Native | `redis.conf` / `CONFIG SET` | C, D |
| `client-output-buffer-limit` (pubsub / replica / normal) | Memory blowups from slow consumers | Native | `redis.conf` / `CONFIG SET` | C, N |
| I/O threads (`io-threads`) | Uses spare cores for socket read/write; postpones sharding | Native (Valkey 9.x: changeable at runtime) | `redis.conf` | A, F |
| Lazy freeing (`UNLINK`, `FLUSHALL ASYNC`, `lazyfree-*`) | Main-thread stalls when deleting big keys | Native (defaults to yes in Valkey 8.0+) | `redis.conf` / commands | C, F |
| Persistence mode matched to the job (none / RDB / AOF `everysec`) | Disk I/O, fork memory, EBS/SSD cost | Native | `save`, `appendonly`, `appendfsync` | C, G |
| Active defragmentation (`activedefrag yes`) | RSS wasted by fragmentation (`mem_fragmentation_ratio` > ~1.5) | Native (jemalloc builds) | `redis.conf` / `CONFIG SET` | E, H |
| Read replicas + `READONLY` / replica reads | Read CPU on the primary | Native | `replicaof`, client routing | G |
| Cluster sharding (16,384 hash slots) | Lets you add small nodes instead of one huge one | Native | `cluster-enabled yes` | G |
| RAM + SSD tiering (ElastiCache data tiering, Redis Flex / Auto Tiering, Azure Flash tiers) | RAM cost for large, mostly-cold datasets | Managed-service only / Native (paid edition) | Node type / tier choice | H |
| ElastiCache Serverless / Redis Cloud Essentials | Paying for idle provisioned nodes; capacity planning | Managed-service only | Service console / IaC | H |
| Reserved nodes / committed use | Discount versus on-demand for steady fleets (size depends on provider, term and payment option) | Managed-service only | Billing | H |
| Valkey on managed services (ElastiCache, Memorystore) | Lower list price than the Redis OSS engine on some providers | Managed-service only | Engine choice | H |
| Server-assisted client-side caching (`CLIENT TRACKING`, RESP3) | Network round trips and server CPU for hot, rarely-changed keys | Native + client library | Client config | E |
| `SCAN` instead of `KEYS`; `UNLINK` instead of `DEL` on big keys | Avoids multi-second main-thread blocks | Native | Application / ops scripts | F, N |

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

### A.1 What Redis is (and is not)

Redis keeps the whole dataset in RAM and serves it over TCP using the **RESP** protocol (REdis Serialization Protocol; RESP2 is the default, RESP3 is negotiated with `HELLO 3`). Values are typed data structures: strings, hashes, lists, sets, sorted sets, streams, bitmaps, HyperLogLog, geo indexes, and in Redis 8 also JSON, time series, probabilistic structures and vector sets. Persistence to disk is optional and asynchronous by default.

It is **not** a relational database: there is no query planner, no secondary indexes in the core engine (the Query Engine module adds them), and no multi-statement rollback. Every command has a documented time complexity (`O(1)`, `O(log N)`, `O(N)`), and that complexity *is* the "plan".

### A.2 Process and thread model

| Component | What runs there | Notes |
|---|---|---|
| **Main thread (event loop)** | Accepts connections, reads requests, **executes every command one at a time**, writes replies, runs expiry and eviction, runs Lua scripts and functions | Uses `epoll` (Linux) / `kqueue` (BSD/macOS). One command at a time means every single command is atomic, and one slow command blocks everyone. |
| **I/O threads** (`io-threads` > 1) | Socket reads, protocol parsing, socket writes | Command *execution* still happens on the main thread. Added in Redis 6.0. **[Redis 8]** 8.0 ships a new I/O threading implementation that raises throughput on multi-core machines (still enabled with `io-threads`). **[Valkey]** 8.0 rewrote I/O threading as "async I/O threads" with batch prefetching of keys (`prefetch-batch-max-size`, default 16); 9.0+ lets you change `io-threads` at runtime. `io-threads-do-reads` is gone from the Redis 8 sample config and is documented as having no effect in Valkey. |
| **Background (bio) threads** | Closing files, AOF `fsync`, lazy freeing of big values (`UNLINK`, `FLUSHALL ASYNC`, lazyfree-*) | Keeps slow syscalls and large `free()` calls off the main thread. |
| **Forked child process** | `BGSAVE` (RDB snapshot), `BGREWRITEAOF`, full-sync to a replica when diskless sync is off | Uses copy-on-write (COW). Every page the parent modifies while the child runs gets copied → memory can briefly grow by up to the write working set. This is why `maxmemory` must leave headroom. |
| **jemalloc background thread** | Purges dirty pages back to the OS | `jemalloc-bg-thread yes` by default. |
| **Modules' threads** | E.g. the Query Engine can run queries on worker threads | Module-specific. |

Consequence for capacity planning: **one Redis process uses roughly one core for command execution**. To use a 16-core host you either enable I/O threads (helps when time goes into networking), run several instances, or use Cluster.

### A.3 Storage engine and in-memory encodings

There is one storage engine: an in-memory hash table per logical database (the "keyspace", or per hash slot in cluster mode), mapping key → object. Each object picks an **encoding** depending on size, which is where most memory savings come from:

| Type | Compact encoding (small) | Large encoding | Thresholds (defaults) |
|---|---|---|---|
| String | `int` (integers), `embstr` (≤ 44 bytes) | `raw` | fixed |
| Hash | `listpack` | `hashtable` | `hash-max-listpack-entries 512`, `hash-max-listpack-value 64` bytes |
| List | `listpack` (small) | `quicklist` (linked list of listpacks) | `list-max-listpack-size -2` (8 KB per node), `list-compress-depth 0` |
| Set | `intset` (all integers), `listpack` (7.2+) | `hashtable` | `set-max-intset-entries 512`, `set-max-listpack-entries 128`, `set-max-listpack-value 64` |
| Sorted set | `listpack` | `skiplist` + hash table | `zset-max-listpack-entries 128`, `zset-max-listpack-value 64` bytes |
| Stream | radix tree of listpack nodes | — | `stream-node-max-bytes 4096`, `stream-node-max-entries 100` |

`listpack` replaced `ziplist` in Redis 7.0; the old `*-ziplist-*` directive names are still accepted as aliases. Check an object's encoding with `OBJECT ENCODING <key>` and its cost with `MEMORY USAGE <key>`.

**[Valkey]** 8.1 replaced the main dictionary with a new open-addressing, cache-line-aware hash table to cut per-key overhead and memory-access latency. The Valkey 8.1 release blog quotes roughly 20 bytes saved per key-value pair without a TTL and up to 30 bytes with a TTL, plus ~10% higher throughput for pipelined workloads without I/O threads; the same table also backs Hash, Set and Sorted Set. Measure on your own data before using these figures in capacity plans.

### A.4 Write path

```text
client → socket read (main or I/O thread) → parse RESP → main thread executes command
       → keyspace updated in RAM → reply queued in client output buffer
       → (if AOF on) command appended to AOF buffer → write() before next event-loop sleep
       → fsync per appendfsync (always / everysec in bio thread / no = OS decides)
       → (if replicas) command appended to replication stream + backlog → sent asynchronously
       → socket write (main or I/O thread)
```

The client gets its reply **before** replicas have the write and (with `everysec`) before it is fsynced. `WAIT <numreplicas> <timeout>` and `WAITAOF <numlocal> <numreplicas> <timeout>` (7.2+) let a client block until the write has reached replicas or been fsynced; they do not make Redis strongly consistent.

### A.5 Read path

`GET`, `HGET`, etc. look up the key in the hash table (O(1)), check expiry (**lazy expiration**: an expired key found on access is deleted then), and serialize the reply. There is no buffer pool or page cache layer: data is already in RAM. The read path cost is dominated by network round trips, which is why pipelining and client-side caching matter more than server tuning.

### A.6 "Query lifecycle"

Redis has no parser/planner/optimizer in the SQL sense. Each request goes: **read → parse RESP → command lookup → ACL check → cluster slot check (cluster mode) → `maxmemory` check (may evict) → execute → reply**. Lua scripts (`EVAL`) and Functions (`FCALL`, 7.0+) run atomically on the main thread. The Query Engine (`FT.SEARCH`, Redis 8 / Redis Stack / valkey-search) is the only component with real query planning.

### A.7 Memory areas

| Area | Seen in `INFO memory` as | Controlled by |
|---|---|---|
| Dataset (keys + values + overhead) | `used_memory_dataset`, `used_memory` | `maxmemory`, encodings, TTLs |
| Client query/output buffers | `mem_clients_normal`, `mem_clients_slaves` | `client-output-buffer-limit`, `client-query-buffer-limit`, `maxmemory-clients` |
| Replication backlog | `mem_replication_backlog` | `repl-backlog-size` |
| AOF buffers | `mem_aof_buffer` | AOF settings |
| Lua / functions | `used_memory_vm_eval`, `used_memory_vm_functions` (7.0+ names) | script cache, `SCRIPT FLUSH` |
| Allocator overhead / fragmentation | `mem_fragmentation_ratio`, `allocator_frag_ratio` | `activedefrag` |
| COW during fork | not in `used_memory`; seen as RSS growth / `current_cow_peak` | headroom below physical RAM |

`maxmemory` counts `used_memory` **minus** replica output buffers and AOF buffers; it does **not** count fragmentation or fork COW. Real RSS can be well above `maxmemory`.

### A.8 I/O model

Networking: non-blocking sockets multiplexed by `epoll`/`kqueue`. Disk: only for persistence (RDB files, AOF directory) and replication full syncs. Reads never touch disk (except in RAM+SSD tiering products, which are paid/managed features).

### A.9 Index structures

The core engine's only "index" is the primary hash table (key → value). Secondary access patterns are built from data types: sorted sets as range indexes, sets as inverted indexes, geo sets (geohash in a sorted set). Real secondary, full-text and vector indexes come from the **Query Engine** (`FT.CREATE`, Native in Redis 8; module in Redis Stack 7.x; `valkey-search` for Valkey) and **vector sets** (`VADD`/`VSIM`, Redis 8, beta at 8.0).

### A.10 Replication model

Single-primary, **asynchronous** replication:
- A replica connects with `PSYNC <replid> <offset>`. If the primary's **replication backlog** still holds everything after `<offset>`, a **partial resync** sends only the missing bytes. Otherwise a **full resync**: the primary produces an RDB (to disk or streamed directly with diskless sync — `repl-diskless-sync yes` is the default) and then streams the buffered writes.
- Replicas are read-only by default (`replica-read-only yes`) and can chain (replica of a replica).
- **[Valkey]** 8.0+ adds `dual-channel-replication-enabled` (default `no`): the RDB is sent on a separate connection while the primary streams the backlog in parallel, reducing primary-side buffer growth during full syncs.
- Because replication is asynchronous, **writes acknowledged by the primary can be lost on failover**. `min-replicas-to-write` limits the window but does not close it.

### A.11 Distribution / sharding model (Redis Cluster)

- The keyspace is split into **16,384 hash slots**: `slot = CRC16(key) mod 16384`. Each primary owns a subset of slots; each primary can have replicas.
- **Hash tags**: only the part of the key inside `{…}` is hashed, so `user:{42}:profile` and `user:{42}:cart` land in the same slot and can be used together in multi-key commands, `MULTI` and Lua.
- Nodes gossip over the **cluster bus** (data port + 10000 by default, or `cluster-port`). Failure detection uses `cluster-node-timeout`.
- Clients must be **cluster-aware**: they cache the slot map and follow `MOVED` (slot moved permanently) and `ASK` (slot migrating) redirects.
- Multi-key commands across slots fail with `CROSSSLOT`. Only database 0 is available in cluster mode in Redis; **[Valkey]** 9.0+ supports multiple databases in cluster mode (`cluster-databases`, default 1).
- **Atomic slot migration**: **[Redis 8]** `CLUSTER MIGRATION` (8.4+) and **[Valkey]** `CLUSTER MIGRATESLOTS` (9.0+) move whole slots by replicating them, instead of the key-by-key `MIGRATE` loop that older resharding uses. Redis: run `CLUSTER MIGRATION IMPORT <start-slot> <end-slot> [...]` on the destination master (returns a task ID), then `CLUSTER MIGRATION STATUS [ID <task-id> | ALL]` / `CLUSTER MIGRATION CANCEL <ID <task-id> | ALL>`. Valkey: `CLUSTER MIGRATESLOTS SLOTSRANGE <start> <end> [...] NODE <node-id>` (asynchronous), track with `CLUSTER GETSLOTMIGRATIONS`, stop with `CLUSTER CANCELSLOTMIGRATIONS`.

### A.12 Transactions, consistency and isolation

- Every individual command is atomic and isolated (single execution thread).
- `MULTI`/`EXEC` queues commands and runs them back-to-back with nothing interleaved. There is **no rollback**: if one command fails at runtime, the others still apply.
- `WATCH` gives optimistic concurrency (check-and-set): `EXEC` aborts if a watched key changed.
- Lua scripts and Functions run atomically; a long script blocks the server (see `busy-reply-threshold`).
- Durability: from none (no persistence) to "lose at most ~1 s" (`appendfsync everysec`) to "fsync every write" (`appendfsync always`). Across a failover, see A.10.
- **Amazon MemoryDB** (managed-service only) adds a durable multi-AZ transaction log so acknowledged writes survive failover — a different guarantee from open-source Redis.

### A.13 Deployment models

| Model | What it is | Label |
|---|---|---|
| Standalone | One process, optional persistence | Native |
| Primary + replicas + **Sentinel** | Sentinel processes monitor, vote and promote a replica; clients ask Sentinel for the current primary | Native |
| **Redis Cluster** | Sharded, built-in failover | Native |
| Container / Kubernetes | Official Docker images; Helm charts and operators (see B.6) | External tool (OSS / commercial) |
| Redis Software (Enterprise) | Proxy-based cluster, Active-Active (CRDT) geo-replication, RAM+flash tiering | Native (paid edition / license) |
| Managed: ElastiCache, MemoryDB, Azure Managed Redis, Memorystore, Redis Cloud | Provider runs nodes, patching, failover, backups | Managed-service only |

### A.14 Architecture diagram

```mermaid
flowchart LR
    subgraph Clients
        APP1["App instance 1 (pool or multiplexer)"]
        APP2["App instance 2 (cluster-aware client)"]
    end

    subgraph Node["Redis / Valkey primary process"]
        IO["I/O threads (optional): read, parse, write"]
        MAIN["Main thread: event loop, execute commands, expire, evict"]
        KS[("Keyspace in RAM: hash table per DB or per slot")]
        BIO["Background threads: fsync, close, lazy free"]
        FORK["Forked child: RDB snapshot / AOF rewrite"]
    end

    DISK[("Disk: dump.rdb, appendonlydir/")]
    REP1["Replica 1 (async, read-only)"]
    REP2["Replica 2 (async, read-only)"]
    SENT["Sentinel x3 (or cluster bus gossip)"]

    APP1 -->|"RESP over TCP/TLS"| IO
    APP2 -->|"RESP over TCP/TLS"| IO
    IO --> MAIN
    MAIN --> KS
    MAIN --> BIO
    KS -.->|"copy-on-write"| FORK
    FORK --> DISK
    BIO --> DISK
    MAIN -->|"replication stream + backlog"| REP1
    MAIN -->|"replication stream + backlog"| REP2
    SENT -.->|"monitor / failover"| MAIN
    SENT -.->|"monitor"| REP1
    SENT -.->|"monitor"| REP2
```

**Official docs:** [Redis architecture & persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) · [Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) · [Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) · [Transactions](https://redis.io/docs/latest/develop/interact/transactions/) · [Memory optimization](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/) · [Redis licensing](https://redis.io/legal/licenses/) · [Valkey docs](https://valkey.io/docs/)

---

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Command | Notes |
|---|---|---|
| Debian/Ubuntu (Redis APT repo) | `curl -fsSL https://packages.redis.io/gpg \| sudo gpg --dearmor -o /usr/share/keyrings/redis-archive-keyring.gpg` then add `deb [signed-by=/usr/share/keyrings/redis-archive-keyring.gpg] https://packages.redis.io/deb $(lsb_release -cs) main` to `/etc/apt/sources.list.d/redis.list`, `sudo apt-get update && sudo apt-get install redis` | Gets current Redis 8.x. Distro packages (`apt install redis-server`) lag behind and may still ship 7.x. |
| RHEL/Rocky/Alma | `sudo dnf install redis` (distro) or Redis RPM repo | Check `redis-server --version`; distro versions vary. Fedora ships Valkey as the `valkey` package (plus `valkey-compat-redis`); EPEL 8 has valkey 8.0.x. RHEL 10 base repos ⚠️ VERIFY. |
| macOS (dev) | `brew install redis` or `brew install valkey` | Dev only. |
| From source | `git clone https://github.com/redis/redis.git && cd redis && git checkout <tag> && make && make test && sudo make install` | Redis 8 with all bundled data structures: `make BUILD_WITH_MODULES=yes` (needs extra toolchain; see repo README). |
| Valkey from source | `git clone https://github.com/valkey-io/valkey.git && cd valkey && git checkout <tag> && make && sudo make install` | Binaries are `valkey-server`, `valkey-cli`; `make install` also creates `redis-*` compatibility symlinks unless you build with `USE_REDIS_SYMLINKS=no`. |
| Docker | `docker run -d --name redis -p 6379:6379 redis:<version>` / `docker run -d -p 6379:6379 valkey/valkey:<version>` | Docker Official Image `redis`; `valkey/valkey` for Valkey. For 7.x with modules use `redis/redis-stack-server`. |
| Kubernetes | Helm chart or operator (B.6) | |
| Managed | ElastiCache, MemoryDB, Azure Managed Redis, Memorystore, Redis Cloud | No binaries to manage; config via parameter groups/APIs. |

### B.2 Version management

- Redis tags: `MAJOR.MINOR.PATCH`. Redis 8 has released a new minor roughly every few months (8.0 → 8.12 by late 2026), each with patch lines maintained in parallel. Run a supported minor and patch regularly; check the [release notes](https://github.com/redis/redis/releases).
- Valkey publishes 7.2.x, 8.0.x, 8.1.x, 9.0.x, 9.1.x, 9.2.x patch lines in parallel (all still receiving patches in Dec 2026).
- RDB files are forward compatible (newer server reads older RDB). Older servers generally **cannot** load RDBs written by newer versions; Redis 7.4+/8 and Valkey 8+ RDB versions also diverge, so **an RDB written by Redis 8 is not documented as loadable into Valkey, and vice versa** — test a restore first ⚠️ VERIFY before any Redis↔Valkey migration that relies on RDB files (replication-based migration is the safer path).
- Check versions: `redis-server --version`, `redis-cli INFO server | grep -E 'redis_version|valkey_version|server_name'`.

### B.3 Config file locations

| Platform | Main config | Data dir | Log |
|---|---|---|---|
| Debian/Ubuntu package | `/etc/redis/redis.conf` | `/var/lib/redis` | `/var/log/redis/redis-server.log` |
| RHEL family package | `/etc/redis/redis.conf` (older: `/etc/redis.conf`) | `/var/lib/redis` | `/var/log/redis/redis.log` |
| Valkey packages | `/etc/valkey/valkey.conf` ⚠️ VERIFY per distro | `/var/lib/valkey` | `/var/log/valkey/` |
| Homebrew | `$(brew --prefix)/etc/redis.conf` | `$(brew --prefix)/var/db/redis` | — |
| Docker official image | **No config file by default**; pass one: `redis-server /usr/local/etc/redis/redis.conf` | `/data` | stdout |
| Sentinel | `sentinel.conf` (must be **writable**: Sentinel rewrites it) | — | — |

`CONFIG GET dir` and `INFO server` (`config_file:` field) show what a running instance uses.

### B.4 Environment variables and command-line overrides

Redis does not read its settings from environment variables. Ways to configure:
- Config file path as first argument: `redis-server /etc/redis/redis.conf`.
- Any directive on the command line: `redis-server /etc/redis/redis.conf --port 6380 --maxmemory 2gb`.
- Read from stdin: `echo "maxmemory 2gb" | redis-server -` (or `redis-server /path/redis.conf -` to append stdin to a file).
- `include /path/other.conf` inside the file (last value wins).
- `REDISCLI_AUTH` environment variable is read by **redis-cli** for the password, so it does not appear in `ps` output or shell history.
- Docker images: env vars like `REDIS_PASSWORD` are a feature of third-party images (e.g. Bitnami), not of the official image.

### B.5 Docker Compose example (primary + replica + Sentinel, dev/staging)

```yaml
# docker-compose.yml — dev/staging topology test, not a production HA design
services:
  redis-primary:
    image: redis:<version>            # e.g. 8.x; or valkey/valkey:<version>
    command: ["redis-server", "/usr/local/etc/redis/redis.conf"]
    volumes:
      - ./primary.conf:/usr/local/etc/redis/redis.conf:ro
      - primary-data:/data
    ports: ["6379:6379"]
    ulimits:
      nofile: { soft: 65536, hard: 65536 }
    sysctls:
      net.core.somaxconn: 1024
    healthcheck:
      test: ["CMD", "redis-cli", "-a", "${REDIS_PASSWORD}", "--no-auth-warning", "PING"]
      interval: 5s
      retries: 5

  redis-replica:
    image: redis:<version>
    command: ["redis-server", "/usr/local/etc/redis/redis.conf",
              "--replicaof", "redis-primary", "6379"]
    volumes:
      - ./replica.conf:/usr/local/etc/redis/redis.conf:ro
    depends_on: [redis-primary]

  sentinel:
    image: redis:<version>
    command: ["redis-sentinel", "/etc/sentinel/sentinel.conf"]
    volumes:
      - ./sentinel:/etc/sentinel        # writable: Sentinel rewrites its file
    depends_on: [redis-primary, redis-replica]

volumes:
  primary-data:
```

`primary.conf` minimum:

```conf
bind 0.0.0.0
protected-mode yes
requirepass <strong-password>        # or ACL users (section I)
maxmemory 512mb
maxmemory-policy allkeys-lru
appendonly yes
appendfsync everysec
```

(Replica config also needs `masterauth <strong-password>`.) In Compose, run three Sentinels in real tests — one Sentinel cannot form a quorum safely.

### B.6 Kubernetes

| Option | Label | Notes |
|---|---|---|
| Bitnami Helm charts `bitnami/redis` (primary/replica + Sentinel) and `bitnami/redis-cluster` | External tool (OSS charts) | The most-used charts historically. In 2025 Bitnami moved its previous Debian-based images to the Bitnami Legacy registry (`docker.io/bitnamilegacy`, no further updates); new images are "Bitnami Secure Images" (Photon Linux based). Free tag availability ⚠️ VERIFY before depending on these charts. |
| Redis Enterprise Operator for Kubernetes | External tool (commercial) | Runs Redis Software; needs a license. |
| OT-Container-Kit `redis-operator` | External tool (OSS) | Standalone, replication + Sentinel, and Cluster CRDs. |
| Valkey Helm chart (`valkey-io/valkey-helm`) | External tool (OSS, BSD-3) | Official Valkey project chart, actively maintained; check its README for which topologies (standalone/replication/cluster) your chart version supports. |
| Spotahome `redis-operator` | External tool (OSS) — **archived** (repository archived; last push 2024-07) | Do not adopt for new deployments. |

K8s notes:
- Use a **StatefulSet** with stable network IDs; Redis Cluster nodes announce IPs, so set `cluster-announce-ip`/`cluster-announce-hostname` (7.0+) or use `cluster-preferred-endpoint-type hostname` when pod IPs change.
- Set memory **requests = limits** and `maxmemory` to ~60–75% of the limit (fork COW + buffers + fragmentation need room); an OOM-killed Redis loses everything not persisted.
- Disable Transparent Huge Pages on nodes (Redis disables it for its own process by default, `disable-thp yes`, but node-level policy still matters for latency).
- Raise `net.core.somaxconn` (it is a namespaced sysctl, but may need to be allowed in the kubelet's safe-sysctl list) if you raise `tcp-backlog`.
- Put persistent volumes on SSDs if AOF is on.

### B.7 Dev / staging / prod differences

| Concern | Dev | Staging | Prod |
|---|---|---|---|
| Auth | Optional (localhost only, protected-mode on) | ACL users like prod | ACL users, no `default` user access, TLS |
| Persistence | Off or RDB | Same as prod | Matched to role (see M) |
| `maxmemory` | Small | Same ratio as prod | Set explicitly, with headroom |
| Topology | Standalone | Same topology as prod (Sentinel/Cluster) | Sentinel or Cluster, ≥ 3 failure domains |
| Dangerous commands | Allowed | Blocked by ACL | `KEYS`, `FLUSHALL`, `FLUSHDB`, `DEBUG`, `CONFIG` blocked for app users via ACL |
| Monitoring | None | Exporter + dashboards | Exporter, alerts, slowlog/latency sampling |

### B.8 Config validation commands

Redis has no dry-run "validate config" flag. Use these:

```bash
# 1. Start a throwaway instance on another port with the candidate config.
#    A bad directive makes Redis exit with "*** FATAL CONFIG FILE ERROR ***" and the line number.
redis-server /etc/redis/redis.conf.new --port 7379 --daemonize no --save "" --appendonly no

# 2. Check RAM before deploying on new hardware (runs an interactive memory test, in MB)
redis-server --test-memory 4096

# 3. Check persistence files
redis-check-rdb /var/lib/redis/dump.rdb
redis-check-aof /var/lib/redis/appendonlydir/appendonly.aof.manifest   # 7.0+ multi-part AOF

# 4. Inspect what is actually running
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET '*'                 # every directive (can be long)
redis-cli INFO server | grep -E 'config_file|version|io_threads'

# 5. Sentinel and Cluster sanity
redis-cli -p 26379 SENTINEL CKQUORUM <master-name>
redis-cli --cluster check <host>:<port>

# 6. Measure the host's own latency floor (run on the server, not the client)
redis-cli --intrinsic-latency 100
```

Managed services: ElastiCache/MemoryDB validate parameter groups when you apply them (`aws elasticache describe-cache-parameters --cache-parameter-group-name <name>`); `CONFIG` is restricted or renamed on most managed services.

**Official docs:** [Install Redis](https://redis.io/docs/latest/operate/oss_and_stack/install/) · [Configuration](https://redis.io/docs/latest/operate/oss_and_stack/management/config/) · [Docker official image](https://hub.docker.com/_/redis) · [Valkey installation](https://valkey.io/topics/installation/) · [valkey/valkey image](https://hub.docker.com/r/valkey/valkey) · [Redis Enterprise operator](https://redis.io/docs/latest/operate/kubernetes/) · [redis-cli](https://redis.io/docs/latest/develop/tools/cli/)

---

## C. Configuration Reference

### C.0 How configuration changes take effect

| Scope label used below | Meaning |
|---|---|
| `dynamic` | `CONFIG SET <name> <value>` applies immediately. It is **not** written to the file: run `CONFIG REWRITE` (rewrites the loaded config file, keeps comments) or edit the file, or the change is lost at restart. |
| `dynamic (protected)` | Like `dynamic`, but `CONFIG SET` is refused unless `enable-protected-configs` allows it (7.0+; default `no`). Example: `dir`, `dbfilename`. |
| `restart` | Only read at startup (`IMMUTABLE_CONFIG` in the source). Change the file and restart. |
| `managed: parameter group` | On ElastiCache/MemoryDB you change it through a parameter group (some apply immediately, some need a reboot); `CONFIG SET` is restricted. |
| `not configurable (managed)` | The provider fixes the value (e.g. `dir`, `bind`, `port` on most managed services). |

Size values accept `1k`/`1kb`/`1m`/`1mb`/`1g`/`1gb` suffixes (`k` = 1000, `kb` = 1024). Defaults below are from Redis 8.12 `config.c` and are the same in 7.2–8.12 and Valkey unless the row says otherwise.

```bash
redis-cli CONFIG GET maxmemory*          # read (glob patterns allowed)
redis-cli CONFIG SET maxmemory 6gb       # change at runtime
redis-cli CONFIG SET maxmemory-policy allkeys-lfu maxmemory-samples 10   # 7.0+: several at once, atomically
redis-cli CONFIG REWRITE                 # persist to the config file in use
redis-cli CONFIG RESETSTAT               # reset INFO counters (not config)
```

> ⚠️ Danger: `CONFIG SET` is a powerful command. An attacker with `CONFIG` access can change `dir`/`dbfilename` and write files to disk (a classic Redis compromise path; that is why those two are protected configs since 7.0). Remove `CONFIG` from every application user via ACLs (section I).

### C.1 Memory

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `maxmemory` | Upper bound for dataset memory; triggers eviction or OOM errors | bytes | `0` = no limit on 64-bit (all versions) | Cache: 60–75% of RAM (or container limit). Persistent store with forks: ≤ 50–65% if write rate is high (COW). Leave room for buffers, fragmentation and fork. | dynamic | Memory, eviction rate, OOM risk | Always set in prod | Too high → OS OOM-kill / swap; too low → evictions, wasted RAM |
| `maxmemory-policy` | What to do when `maxmemory` is reached | enum | `noeviction` (all) | Pure cache: `allkeys-lru` or `allkeys-lfu`. Mixed cache + must-keep keys: `volatile-lru`/`volatile-lfu` (only keys with TTL are evicted). Data store / queue: `noeviction`. | dynamic | Hit ratio, write errors | Changing the workload role | `noeviction` returns `OOM command not allowed` on writes; `volatile-*` with no TTL keys behaves like `noeviction` |
| `maxmemory-samples` | Keys sampled per eviction (approximate LRU/LFU) | count | `5` | 5; raise to 10 for closer-to-true LRU if hit ratio matters more than CPU | dynamic | CPU per eviction, eviction accuracy | Hit ratio lower than expected | Higher = more CPU |
| `maxmemory-eviction-tenacity` | How long the eviction loop may run per command before yielding | 0–100 (relative) | `10` (6.2+) | Keep default; raise only if `used_memory` keeps overshooting `maxmemory` under heavy writes | dynamic | Latency vs memory overshoot | Writes outpace eviction | Higher = longer pauses |
| `lfu-log-factor` | LFU counter saturation speed | count factor | `10` | Default; lower (e.g. 5) to distinguish keys with fewer hits | dynamic | LFU accuracy | Using `*-lfu` | — |
| `lfu-decay-time` | How fast LFU counters decay | minutes | `1` | Default; raise for slow-changing popularity | dynamic | LFU behaviour | Using `*-lfu` | — |
| `activedefrag` | Online defragmentation of the jemalloc heap | yes/no | `no` | `yes` when `mem_fragmentation_ratio` stays > ~1.4 and fragmentation bytes > `active-defrag-ignore-bytes` | dynamic | CPU (bounded), RSS | After big deletes, many updates of varying sizes | Uses CPU (see cycle limits); needs jemalloc build (default on Linux) |
| `active-defrag-ignore-bytes` | Minimum fragmentation waste to start defrag | bytes | `100mb` | Default | dynamic | — | Very large instances: raise | — |
| `active-defrag-threshold-lower` / `-upper` | Fragmentation % to start / to apply max effort | % | `10` / `100` | Defaults | dynamic | CPU vs RSS | — | — |
| `active-defrag-cycle-min` / `-max` | CPU effort bounds | % of CPU | `1` / `25` | Defaults; lower `max` on CPU-bound nodes | dynamic | Latency, CPU | Defrag hurts tail latency | Less CPU = slower recovery |
| `active-defrag-cycle-us` | **[Valkey]** base duration of each defrag cycle | µs | `500` (Valkey 8.1+) | Default | dynamic | Latency smoothness | — | — |
| `jemalloc-bg-thread` | Background purge of freed pages | yes/no | `yes` | Default | dynamic | RSS returned to OS | — | — |
| `disable-thp` | Disable Transparent Huge Pages for the process | yes/no | `yes` (6.2+) | Default | restart | Fork latency, COW size | — | THP on = big latency spikes on fork |
| `oom-score-adj` / `oom-score-adj-values` | Tell Linux OOM killer which Redis processes to kill first (e.g. fork child before parent) | enum / three ints | `no` / `0 200 800` | `relative` or `absolute` on hosts where the OOM killer is a risk | dynamic | Which process dies | Containers/hosts near memory limit | — |

```conf
# redis.conf — memory (cache role, 16 GB host dedicated to Redis)
maxmemory 11gb
maxmemory-policy allkeys-lfu
maxmemory-samples 10
activedefrag yes
active-defrag-cycle-max 25
oom-score-adj relative
```

### C.2 CPU / parallelism and threads

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `io-threads` | Number of I/O threads including the main thread | count (1–128) | `1` = off (all) | Only when the main thread is CPU-bound on networking: 4 cores → 2–3, 8 cores → 6–7 (sample-config guidance). Keep ≥ 1 core free for forks/OS. | **Redis: restart**. **[Valkey] 9.0+: dynamic** (restart in 8.x) | Throughput per instance | `used_cpu_sys` + main thread near 100% with many clients | More threads ≠ faster when CPU goes to commands, not I/O |
| `io-threads-do-reads` | Thread reads too (Redis 6.x–7.x) | yes/no | `no` (7.2/7.4) | Set `yes` with `io-threads` on 7.x | restart | — | — | **Removed from Redis 8 sample config; no effect in Valkey 8+** (reads are always threaded when `io-threads` > 1) |
| `prefetch-batch-max-size` | **[Valkey]** keys prefetched per batch by I/O threads | count | `16` (Valkey 8.0+) | Default | dynamic | Memory-access latency | — | — |
| `hz` | Frequency of background tasks (expire cycle, client timeouts, rehash) | times/second | `10` | 10; raise to 20–100 only if you need faster expiry/timeouts and have CPU to spare | dynamic | Idle CPU, expiry promptness | Many expiring keys piling up | Higher = more idle CPU |
| `dynamic-hz` | Scale `hz` with client count | yes/no | `yes` | Default | dynamic | — | — | — |
| `activerehashing` | Spend 1 ms per 100 ms incrementally rehashing tables | yes/no | `yes` | Default; `no` only for extreme latency SLOs | dynamic | Memory vs latency | — | `no` keeps old tables longer |

```conf
# 8 vCPU host, network-bound, Redis 8 or Valkey
io-threads 6
hz 10
dynamic-hz yes
```

### C.3 Connections and network

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `maxclients` | Max simultaneous client connections | count | `10000` (lowered at startup if the fd limit is too low; Redis reserves 32 fds) | Set to expected peak × 1.5–2 with pooling; raise `ulimit -n` to `maxclients + 32` or more | dynamic | Memory (per-client buffers), fd use | Connection errors `ERR max number of clients reached` | Raising it hides connection leaks |
| `bind` | Interfaces to listen on | address list | compiled: `* -::*`; shipped `redis.conf`: `127.0.0.1 -::1` | Private interface(s) only; never `0.0.0.0` on a public network | dynamic (7.0+) | Exposure | Moving off localhost | — |
| `protected-mode` | Refuse non-loopback clients when no password and default bind | yes/no | `yes` | Keep `yes` | dynamic | Security | Never disable without auth | — |
| `port` | TCP port | port | `6379` | Default or per-instance | dynamic | — | Multi-instance hosts | `0` disables TCP |
| `tcp-backlog` | `listen()` backlog | count | `511` | 511–4096 with matching `net.core.somaxconn` | restart | Connect storms | Reconnect storms after failover | Capped by kernel `somaxconn` |
| `tcp-keepalive` | TCP keepalive probes to clients | seconds | `300` (3.2.1+) | 60–300; lower behind NAT/LB that drop idle flows | dynamic | Dead-peer detection | Ghost connections pile up | — |
| `unixsocket` / `unixsocketperm` | Local Unix socket | path / octal | unset | Use for same-host apps | restart | Lower latency, no TCP | Sidecar / same host | — |
| `client-query-buffer-limit` | Max input buffer per client | bytes | `1gb` | Lower to 32–128 MB if clients never send huge requests | dynamic | Memory safety | Abuse/bugs sending huge pipelines | Too low breaks big `MSET`/`RESTORE` |
| `proto-max-bulk-len` | Max size of a single bulk string | bytes | `512mb` | Default or lower | dynamic | Memory safety | — | — |

> ⚠️ Danger: `protected-mode no` together with `bind * -::*` (or `bind 0.0.0.0`) and no password/ACL exposes every key and the `CONFIG` command to anyone who can reach the port. Only change `bind`/`protected-mode` after authentication (ACL users) and network restrictions are in place.

### C.4 Timeouts

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `timeout` | Close client connections idle for N seconds | seconds | `0` = never | 300–3600 for app traffic **if** pools validate/reconnect; keep `0` when pooled clients cannot handle server-side closes | dynamic | Leaked connections | Many idle clients in `CLIENT LIST` (`idle=` large) | Pub/Sub and blocked clients are not affected; pools must handle closed sockets |
| `busy-reply-threshold` (alias `lua-time-limit`, renamed 7.0) | After this, a running script/function makes the server answer `BUSY` to others and allows `SCRIPT KILL`/`FUNCTION KILL` | ms | `5000` | Default; design scripts to finish in < 1–5 ms | dynamic | Availability during long scripts | — | The script is **not** stopped automatically |
| `repl-timeout` | Replication timeout | seconds | `60` | > `repl-ping-replica-period`; raise for very large full syncs | dynamic | Replica disconnects | Full sync timeouts on big datasets | — |
| `cluster-node-timeout` | Time a node can be unreachable before failover | ms | `15000` | 5000–15000; lower = faster failover, more false positives | dynamic | Failover speed | Noisy networks: raise | — |
| `shutdown-timeout` | Wait for replicas to catch up on shutdown | seconds | `10` (7.0+) | Default | dynamic | Data loss on planned restart | — | — |

### C.5 Disk / storage (persistence)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `save` | RDB snapshot rules `<seconds> <changes>` pairs | seconds / count | `3600 1 300 100 60 10000` (6.2+; older releases `900 1 300 10 60 10000`) | Cache: `save ""`. Store: keep defaults or snapshot from a replica only | dynamic | Fork frequency, disk I/O, RPO | Role decision | Each save forks → COW memory + latency |
| `appendonly` | Enable AOF | yes/no | `no` | `yes` for data you cannot rebuild | dynamic (triggers a rewrite) | Durability, disk I/O | Role decision | More disk writes, larger restarts |
| `appendfsync` | AOF fsync policy | enum `always`/`everysec`/`no` | `everysec` | `everysec` | dynamic | RPO vs latency | Never `always` unless you measured it | see danger box |
| `appenddirname` | Directory for multi-part AOF (7.0+) | path | `appendonlydir` | Default | restart | — | — | — |
| `auto-aof-rewrite-percentage` | Rewrite AOF when it grew by this % since last rewrite | % | `100` | 100 | dynamic | Disk use, fork frequency | AOF grows fast: keep; disk-constrained: lower | Rewrites fork |
| `auto-aof-rewrite-min-size` | Minimum AOF size before auto-rewrite | bytes | `64mb` | Raise to ~ dataset size / 4 on big instances to avoid frequent rewrites | dynamic | Fork frequency | — | — |
| `aof-use-rdb-preamble` | AOF base file in RDB format | yes/no | `yes` | Default | dynamic | Restart speed | — | — |
| `aof-timestamp-enabled` | Timestamp annotations in AOF (for PITR-style truncation) | yes/no | `no` (7.0+) | `yes` if you want to cut an AOF at a time point | dynamic | Slightly larger AOF | — | — |
| `no-appendfsync-on-rewrite` | Skip fsync while a rewrite/save runs | yes/no | `no` | `no`; `yes` only if latency spikes during rewrites are unacceptable **and** you accept loss | dynamic | Latency vs RPO | — | Up to ~30 s of writes at risk (Linux default dirty settings) |
| `rdbcompression` | LZF compression of RDB strings | yes/no | `yes` | Default | dynamic | CPU vs file size | — | — |
| `rdbchecksum` | CRC64 checksum on RDB | yes/no | `yes` | Default | restart | Integrity | — | ~10% slower save/load |
| `stop-writes-on-bgsave-error` | Refuse writes when the last BGSAVE failed | yes/no | `yes` | Keep `yes` on stores; on caches with persistence off it does not matter | dynamic | Availability vs silent persistence failure | — | — |
| `dir` / `dbfilename` | Data directory / RDB filename | path | `./` / `dump.rdb` | Dedicated volume | dynamic (protected) | — | — | — |
| `rdb-save-incremental-fsync` / `aof-rewrite-incremental-fsync` | fsync every 4 MB while writing files | yes/no | `yes` / `yes` | Defaults | dynamic | Disk latency smoothing | — | — |

> ⚠️ Danger: `no-appendfsync-on-rewrite yes` stops fsync while a BGSAVE/AOF rewrite runs, so a crash in that window can lose many seconds of acknowledged writes. `stop-writes-on-bgsave-error no` hides failing persistence: Redis keeps accepting writes it can no longer save.

> ⚠️ Danger: `appendfsync no` lets the OS decide when to flush (on Linux typically every ~30 s), so a crash can lose that much acknowledged data. `appendonly no` with `save ""` means **a restart loses everything**. Both are fine for a pure cache and wrong for anything you cannot rebuild.

```conf
# redis.conf — persistence for a "store" role
save 3600 1 300 100 60 10000
appendonly yes
appendfsync everysec
appenddirname "appendonlydir"
auto-aof-rewrite-percentage 100
auto-aof-rewrite-min-size 1gb
aof-use-rdb-preamble yes
dir /var/lib/redis
```

### C.6 Cache behaviour (eviction, expiry, encodings)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `maxmemory-policy` values | `noeviction`, `allkeys-lru`, `allkeys-lfu`, `allkeys-random`, `volatile-lru`, `volatile-lfu`, `volatile-random`, `volatile-ttl`; **[Redis 8]** 8.6+ adds `allkeys-lrm` / `volatile-lrm` (Least Recently *Modified*: only writes refresh the timestamp) | enum | `noeviction` | See C.1 | dynamic | — | LRM: evict data not updated recently even if often read | LRM not available in Valkey (as of 9.2) |
| `lazyfree-lazy-eviction` | Free evicted values in a background thread | yes/no | Redis `no`; **[Valkey] 8.0+ `yes`** | `yes` | dynamic | Main-thread latency | Big values being evicted | Memory freed slightly later |
| `lazyfree-lazy-expire` | Same for expired keys | yes/no | Redis `no`; Valkey `yes` | `yes` | dynamic | Latency | — | — |
| `lazyfree-lazy-server-del` | Same for implicit deletes (e.g. `SET` over a big key, `RENAME`) | yes/no | Redis `no`; Valkey `yes` | `yes` | dynamic | Latency | — | — |
| `lazyfree-lazy-user-del` | Make `DEL` behave like `UNLINK` | yes/no | Redis `no`; Valkey `yes` | `yes` | dynamic | Latency | — | — |
| `lazyfree-lazy-user-flush` | Make `FLUSHALL`/`FLUSHDB` async by default | yes/no | Redis `no`; Valkey `yes` | `yes` | dynamic | Latency | — | — |
| `replica-lazy-flush` | Async flush of old data on replica full sync | yes/no | Redis `no`; Valkey `yes` | `yes` | dynamic | Replica latency | — | — |
| `hash-max-listpack-entries` / `-value` | Small-hash compact encoding thresholds | count / bytes | `512` / `64` | Raise entries to 1024 and measure `MEMORY USAGE` vs latency if hashes are many and small | dynamic (applies to new/converted objects) | Memory vs CPU for `HGET` on large listpacks | Memory-bound with many mid-size hashes | Listpack lookups are O(N) |
| `zset-max-listpack-entries` / `-value` | Same for sorted sets | count / bytes | `128` / `64` | Default | dynamic | — | — | — |
| `set-max-intset-entries` / `set-max-listpack-entries` / `-value` | Same for sets | count / count / bytes | `512` / `128` (7.2+) / `64` (7.2+) | Default | dynamic | — | — | — |
| `list-max-listpack-size` | Size per quicklist node; negative = byte limit (-2 = 8 KB) | count or -1..-5 | `-2` | Default | dynamic | — | — | — |
| `list-compress-depth` | LZF-compress inner list nodes, leaving N nodes uncompressed at each end | count | `0` = off | `1` for long lists only read at the ends (queues, timelines) | dynamic | Memory vs CPU | Long lists | CPU on access to compressed middle |
| `notify-keyspace-events` | Publish keyspace/keyevent notifications | flag string | `""` = off | Only the classes you consume, e.g. `Ex` for expiry events | dynamic | CPU per write | Cache invalidation pipelines | Every matching write publishes |

```conf
# Valkey defaults already have these; on Redis set them explicitly
lazyfree-lazy-eviction yes
lazyfree-lazy-expire yes
lazyfree-lazy-server-del yes
lazyfree-lazy-user-del yes
lazyfree-lazy-user-flush yes
replica-lazy-flush yes
hash-max-listpack-entries 512
hash-max-listpack-value 64
```

### C.7 Query execution, scripting and transactions

Redis has no query optimizer knobs. The relevant settings:

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `busy-reply-threshold` | See C.4 | ms | `5000` | Default | dynamic | — | — | — |
| `databases` | Number of logical DBs (`SELECT n`) | count | `16` | Use `1`-DB designs; separate instances instead of DB numbers for isolation | restart | — | — | Not usable in cluster (Redis) |
| `cluster-databases` | **[Valkey]** DBs in cluster mode | count | `1` (Valkey 9.0+) | 1 unless you need `SELECT` in cluster | restart | — | Migrating multi-DB apps to cluster | — |
| `enable-debug-command` / `enable-module-command` | Allow `DEBUG` / `MODULE` | `no`/`yes`/`local` | `no` (7.0+) | `no` in prod; `local` for admin-from-host only | restart | Security | — | — |

### C.8 Replication

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `replicaof <host> <port>` | Make this node a replica | — | unset | — | dynamic (`REPLICAOF` command) | — | — | — |
| `masterauth` / `masteruser` | Credentials replica uses to auth to primary | string | unset | Dedicated replication ACL user | dynamic | — | Auth enabled | — |
| `repl-backlog-size` | Circular buffer for partial resync | bytes | `1mb` | `write_bytes_per_second × longest expected disconnect (s) × 2`; commonly 64–512 MB on busy primaries | dynamic | Avoids full resyncs | `sync_full` climbing in `INFO stats` | Memory |
| `repl-backlog-ttl` | Free backlog after no replicas for N s | seconds | `3600` | Default; `0` = never free (good for primaries that might become replicas) | dynamic | Memory | — | — |
| `repl-diskless-sync` | Stream RDB to replicas over socket | yes/no | `yes` (7.0+) | `yes` on slow disks / fast network | dynamic | Disk I/O | — | — |
| `repl-diskless-sync-delay` | Wait for more replicas before starting a diskless transfer | seconds | `5` | Default | dynamic | — | — | — |
| `repl-diskless-sync-max-replicas` | Start early once this many replicas wait | count | `0` = no early start | Number of replicas | dynamic | Sync start time | — | — |
| `repl-diskless-load` | Replica loads RDB from socket instead of disk | enum `disabled`/`on-empty-db`/`swapdb` | `disabled` | `swapdb` (keeps old data until load OK; needs RAM for both) or `on-empty-db` | dynamic | Disk I/O on replica | — | `swapdb` doubles memory briefly |
| `repl-ping-replica-period` | Primary pings replicas | seconds | `10` | Default | dynamic | — | — | — |
| `replica-read-only` | Refuse writes on replicas | yes/no | `yes` | Keep `yes` | dynamic | Safety | — | — |
| `replica-serve-stale-data` | Serve reads while disconnected/syncing | yes/no | `yes` | `no` if stale reads are worse than errors | dynamic | Read availability vs staleness | — | — |
| `replica-priority` | Sentinel promotion preference (lower wins; `0` = never) | integer | `100` | `0` on DR/analytics replicas | dynamic | Failover target | — | — |
| `min-replicas-to-write` / `min-replicas-max-lag` | Refuse writes if fewer than N replicas lag ≤ M s | count / seconds | `0` (off) / `10` | `1` / `10` on stores with ≥ 2 replicas | dynamic | Bounds the async-loss window | — | Writes fail when replicas are down |
| `dual-channel-replication-enabled` | **[Valkey]** RDB on a separate channel during full sync | yes/no | `no` (Valkey 8.0+) | `yes` on large datasets with heavy writes (test first) | dynamic | Primary buffer growth during sync | Full syncs blow output buffers | Newer code path |

```conf
# primary.conf
repl-backlog-size 256mb
repl-diskless-sync yes
min-replicas-to-write 1
min-replicas-max-lag 10

# replica.conf
replicaof <primary-host> 6379
masteruser <repl-user>
masterauth <repl-password>
replica-read-only yes
repl-diskless-load swapdb
replica-priority 100
```

### C.9 Cluster

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `cluster-enabled` | Run in cluster mode | yes/no | `no` | — | restart | — | — | — |
| `cluster-config-file` | Node state file managed by Redis | path | `nodes.conf` | Unique per instance | restart | — | — | Never edit by hand |
| `cluster-node-timeout` | See C.4 | ms | `15000` | 5000–15000 | dynamic | — | — | — |
| `cluster-require-full-coverage` | Stop serving if any slot is uncovered | yes/no | `yes` (ElastiCache parameter groups default `no`) | `no` for caches (partial availability is better than none) | dynamic | Availability | — | Partial data visible |
| `cluster-allow-reads-when-down` | Serve reads while cluster is down | yes/no | `no` | `yes` for read-mostly caches | dynamic | — | — | Stale reads |
| `cluster-replica-validity-factor` | Max replica data age to be eligible for failover (× node timeout) | factor | `10` | Default; `0` = always eligible (favours availability) | dynamic | — | — | — |
| `cluster-migration-barrier` | Min replicas a primary keeps before donating one | count | `1` | Default | dynamic | — | — | — |
| `cluster-allow-replica-migration` | Allow automatic replica migration | yes/no | `yes` | Default | dynamic | — | — | — |
| `cluster-port` | Cluster bus port | port | `0` = data port + 10000 | Default | restart | Firewalls | — | — |
| `cluster-preferred-endpoint-type` | What clients receive in redirects | `ip`/`hostname`/`unknown-endpoint` | `ip` | `hostname` with TLS/SNI or K8s | dynamic | — | — | — |
| `cluster-link-sendbuf-limit` | Cap per cluster-bus link send buffer | bytes | `0` = unlimited (7.0+) | e.g. 64–256 MB on large clusters | dynamic | Memory | — | — |
| `cluster-slot-stats-enabled` | Per-slot CPU/network stats for `CLUSTER SLOT-STATS` | yes/no | `no` (**[Valkey]** 8.0+, **[Redis 8]** 8.2+) | `yes` while hunting hot slots | dynamic | Small overhead | — | — |

### C.10 Background jobs and housekeeping

Already covered: `hz`, `dynamic-hz`, `activerehashing`, `activedefrag`, `jemalloc-bg-thread`, lazyfree-*. Expiry runs as an **active expire cycle** inside `hz` ticks (sampling keys with a TTL) plus lazy expiry on access. `active-expire-effort` (1–10, default `1`, dynamic; present in Redis and Valkey) makes the cycle work harder to reclaim expired keys sooner, at the cost of CPU. Raise it (e.g. 3–5) only when `INFO stats` shows `expired_stale_perc` staying high and memory is held by already-expired keys.

### C.11 Logging and diagnostics

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `loglevel` | `debug`/`verbose`/`notice`/`warning`/`nothing` (7.2+) | enum | `notice` | `notice` | dynamic | Log volume | — | — |
| `logfile` | Log destination (`""` = stdout) | path | `""` | File or stdout under systemd/containers | restart | — | — | — |
| `syslog-enabled` | Log to syslog | yes/no | `no` | — | restart | — | — | — |
| `slowlog-log-slower-than` | Log commands slower than N | **microseconds** | `10000` (10 ms) | 1000–10000; `0` logs everything, `-1` disables | dynamic | Memory (small) | Hunting latency | — |
| `slowlog-max-len` | Entries kept | count | `128` | 512–1024 | dynamic | Memory | — | — |
| `commandlog-*` | **[Valkey]** 8.1+ `COMMANDLOG`: slow execution (`commandlog-execution-slower-than`, alias of slowlog), large requests (`commandlog-request-larger-than`, default 1 MB) and large replies (`commandlog-reply-larger-than`, default 1 MB), each with a `*-max-len` of 128 | µs / bytes / count | as stated | Defaults | dynamic | Finds big-key traffic | — | — |
| `latency-monitor-threshold` | Record latency events ≥ N | **milliseconds** | `0` = off | `100` in prod (cheap), lower when investigating | dynamic | — | — | — |
| `latency-tracking` | Per-command latency percentiles in `INFO latencystats` | yes/no | `yes` (7.0+) | Default | dynamic | Tiny CPU | — | — |
| `latency-tracking-info-percentiles` | Percentiles reported | list of % | `50 99 99.9` | Default | dynamic | — | — | — |
| `acllog-max-len` | ACL failure log length | count | `128` | Default | dynamic | — | — | — |
| `hide-user-data-from-log` | **[Valkey]** redact user data in logs | yes/no | `yes` (Valkey 8.0+) | Default | dynamic | Privacy | — | Less debug detail |

### C.12 Security (summary; details in section I)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `requirepass` | Password for the `default` user (legacy) | string | unset | Prefer ACL users; if used, long random | dynamic | — | — | One shared secret |
| `aclfile` | External ACL file | path | `""` | Use an ACL file in prod | restart | — | — | Then `ACL SAVE`/`ACL LOAD`; cannot mix `user` lines in redis.conf |
| `rename-command` | Rename/disable commands | — | — | **Avoid** (sample config says so); use ACLs | restart | — | — | Breaks replication/AOF if inconsistent; not supported in some managed services |
| `tls-port` | TLS listener | port | `0` = off | 6379 TLS-only (`port 0`) in prod | dynamic | CPU (TLS) | — | Extra CPU for encryption and handshakes (measure on your hardware; connection reuse keeps handshakes rare) |
| `tls-auth-clients` | Require client certs | `yes`/`no`/`optional` | `yes` | `no` or `optional` if you authenticate with ACLs | dynamic | — | — | — |
| `tls-replication` / `tls-cluster` | TLS on replication links / cluster bus | yes/no | `no` / `no` | `yes` across untrusted networks | dynamic | — | — | — |
| `enable-protected-configs` | Allow `CONFIG SET` of `dir`, `dbfilename` | `no`/`yes`/`local` | `no` (7.0+) | `no` | restart | Security | — | — |

### C.13 Resource limits (client buffers and client eviction)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `client-output-buffer-limit normal` | Output buffer limit for normal clients `<hard> <soft> <soft-seconds>` | bytes / bytes / seconds | `0 0 0` (unlimited) | Leave unlimited **but** set `maxmemory-clients`; or e.g. `256mb 64mb 60` if clients never fetch huge replies | dynamic | Memory | Huge replies (`HGETALL` on big keys) | Clients get disconnected |
| `client-output-buffer-limit replica` | Same for replicas | as above | `256mb 64mb 60` | ≥ write rate × full-sync duration; e.g. `1gb 512mb 120` on busy primaries | dynamic | Full-sync loops | Replicas reconnect in a loop during full sync | Memory |
| `client-output-buffer-limit pubsub` | Same for Pub/Sub subscribers | as above | `32mb 8mb 60` | Default; raise only for known bursty channels | dynamic | Slow subscribers | — | — |
| `maxmemory-clients` | Total memory for all client buffers before the biggest clients are evicted (7.0+) | bytes or % of `maxmemory` | `0` = off | `5%`–`10%` of `maxmemory` | dynamic | Protects dataset from client memory | Any multi-tenant/untrusted client mix | Evicted clients must reconnect; exempt admin/replica tools with `CLIENT NO-EVICT on` |

```conf
# redis.conf — client limits
maxclients 20000
client-output-buffer-limit normal 0 0 0
client-output-buffer-limit replica 1gb 512mb 120
client-output-buffer-limit pubsub 32mb 8mb 60
maxmemory-clients 5%
client-query-buffer-limit 128mb
```

### C.14 Managed-service configuration notes

| Service | How you change settings | Notable differences |
|---|---|---|
| Amazon ElastiCache (node-based) | Parameter groups (`aws elasticache modify-cache-parameter-group`) | `CONFIG` restricted; `reserved-memory-percent` (ElastiCache-only, default `25`, modifiable, takes effect immediately) holds back memory for non-data use (forks, buffers); `rename-commands` replaces `rename-command`; persistence via snapshots; Multi-AZ auto-failover managed |
| ElastiCache Serverless | Almost nothing to tune; set usage limits (max data storage, max ECPU/s) | No `maxmemory`, no parameter groups for most settings; pay per data stored and ECPU |
| Amazon MemoryDB | Parameter groups | Durable multi-AZ transaction log; AOF/RDB not user-configurable |
| Azure Managed Redis | Portal/ARM/Bicep/Terraform; eviction policy, modules, clustering policy | Based on Redis Software; `CONFIG` not available — see Microsoft's "Redis commands not supported in Azure Managed Redis" list |
| Azure Cache for Redis (legacy) | Portal settings, `maxmemory-reserved`, `maxfragmentationmemory-reserved` | Retiring: Basic/Standard/Premium on 2028-09-30; Enterprise/Enterprise Flash on 2027-03-31 |
| Google Memorystore (for Valkey / for Redis Cluster / for Redis) | `gcloud memorystore instances update … --engine-configs=…` / `gcloud redis instances update --update-redis-config` | Only the documented modifiable parameters (e.g. Memorystore for Valkey: `maxmemory-policy`, `notify-keyspace-events`, `maxmemory-clients`); each product has its own supported-configurations page |
| Redis Cloud | Console/API per database (eviction, persistence, replication, modules) | Proxy-based; no `CONFIG` |

**Official docs:** [redis.conf reference (self-documented, 8.x)](https://raw.githubusercontent.com/redis/redis/unstable/redis.conf) · [Configuration](https://redis.io/docs/latest/operate/oss_and_stack/management/config/) · [CONFIG SET](https://redis.io/docs/latest/commands/config-set/) · [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/) · [Client handling / client eviction](https://redis.io/docs/latest/develop/reference/clients/) · [valkey.conf](https://raw.githubusercontent.com/valkey-io/valkey/unstable/valkey.conf) · [ElastiCache parameters](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/ParameterGroups.Engine.html)

---

## D. Connection Management & Pooling

### D.0 Why connections matter in Redis

Redis does not create a process or thread per connection (unlike PostgreSQL). A connection costs a file descriptor, a client structure, and query/output buffers that grow with request and reply sizes. Thousands of idle connections are cheap compared with a process-per-connection database, but **they are not free**:
- each one shows up in `mem_clients_normal` and counts against `maxclients`;
- every new connection costs a TCP (and maybe TLS) handshake plus `AUTH`/`HELLO`/`SELECT`/`CLIENT SETNAME` round trips;
- reconnect storms after a failover hit the single main thread all at once.

Because commands run on one thread, **more connections do not add server throughput**. Throughput comes from pipelining and multiplexing. The goal is "as few connections as keep the pipe full".

### D.1 Native connection pooling

| | |
|---|---|
| Supported? | **No server-side pooler** in Redis or Valkey. |
| How | Pooling happens in the **client library** (pool of connections) or by **multiplexing** many logical requests over one connection. |
| Config | Client-side (D.6). Server-side only limits/timeouts (D.5, D.7). |
| Command | `INFO clients`, `CLIENT LIST` to see the effect. |

### D.2 External poolers

| Tool | Supported? / Label | How it pools | Config / notes |
|---|---|---|---|
| **twemproxy** (nutcracker, from Twitter) | External tool (OSS), Apache-2.0 | Proxy that keeps a few server connections per backend and shards keys with consistent hashing (pre-dates Redis Cluster) | `nutcracker.yml`: `server_connections`, `distribution: ketama`, `redis: true`. Supports a subset of commands (no Pub/Sub, limited multi-key). Low activity: last repository push March 2024 (checked 2026-12-10) — treat as legacy. |
| **Envoy `redis_proxy` network filter** | External tool (OSS) | Envoy accepts client connections and forwards commands to upstream Redis/Redis Cluster over its own pooled connections; can split multi-key commands, route by prefix, mirror traffic | Envoy listener with `envoy.filters.network.redis_proxy`; `settings.op_timeout` is required. Supports only commands that hash to a single server (plus AUTH, PING, ECHO, INFO, HELLO, QUIT, CLIENT SETNAME/SETINFO); `PUBLISH`, `EVAL`/`EVALSHA` and `SCAN` are in the table, `MULTI`/`EXEC` work only if every key maps to the same hash slot. Check the supported command table for your Envoy version. |
| **Redis Enterprise proxy (DMC proxy)** | Native (paid edition / license); built into Redis Software and Redis Cloud | Every database endpoint is a proxy that multiplexes many client connections onto few shard connections and hides cluster topology | No client config needed; connection limits per database in the admin console. |
| **Redis Cluster Proxy** (RedisLabs/redis-cluster-proxy) | External tool (OSS, AGPL-3.0), **unmaintained** (alpha; no pushes since 2023) | Was an experimental proxy for Cluster | Do not use for new work. |

### D.3 Database proxies (self-hosted and cloud)

| Option | Label | What it gives you |
|---|---|---|
| ElastiCache Serverless endpoint | Managed-service only | A single endpoint backed by a proxy layer; clients do not track cluster topology. Use a cluster-mode client anyway as AWS recommends ⚠️ VERIFY current AWS client guidance. |
| Azure Managed Redis **Enterprise clustering policy** | Managed-service only | Single endpoint through the Redis Enterprise proxy; non-cluster-aware clients work. **OSS clustering policy** instead exposes nodes directly for cluster-aware clients (lower latency, more connections). |
| Redis Cloud database endpoint | Managed-service only | Proxy endpoint; optional "OSS Cluster API" for cluster-aware clients. |
| AWS RDS Proxy | Not applicable | RDS Proxy does **not** support ElastiCache/MemoryDB. |
| Self-hosted | External tool (OSS) | Envoy (above); HAProxy in TCP mode for **routing to the current primary** (with `tcp-check` sending `INFO replication` and expecting `role:master`) — HAProxy does not pool or multiplex Redis commands. |

### D.4 Connection multiplexing

| | |
|---|---|
| Supported? | Yes, **client-side**, by design of the protocol (requests and replies are ordered per connection, so many callers can share one socket). |
| How | The client sends commands from many threads/coroutines on one connection and matches replies in order. Libraries built this way: **Lettuce** (Java), **StackExchange.Redis** (.NET `ConnectionMultiplexer`), **node-redis** and **ioredis** (Node.js), **Valkey GLIDE** (Rust core with Java/Python/Node/Go bindings). |
| Exceptions that need a dedicated connection | Blocking commands (`BLPOP`, `BRPOP`, `BLMOVE`, `XREAD … BLOCK`, `WAIT`), `MULTI`/`EXEC` with `WATCH`, `SUBSCRIBE`/`PSUBSCRIBE` (connection enters Pub/Sub mode in RESP2), `CLIENT TRACKING` redirect connections, and long-running scripts (they block everything anyway). |
| Command | `CLIENT LIST` → look at `qbuf`, `omem`, `cmd`, `multi` per connection. |

### D.5 Idle connection management and timeouts

| Mechanism | Supported? | How / Config | Command |
|---|---|---|---|
| Server idle timeout | Yes, Native | `timeout <seconds>` (default `0` = off). Not applied to Pub/Sub subscribers or clients blocked in `BLPOP`-style calls. | `CONFIG SET timeout 600` |
| Dead peer detection | Yes, Native | `tcp-keepalive <seconds>` (default `300`) | `CONFIG SET tcp-keepalive 60` |
| Kill idle clients by hand | Yes, Native | `CLIENT LIST` then `CLIENT KILL ID <id>` / `CLIENT KILL USER <user>` / `CLIENT KILL ADDR <ip:port>` | see below |
| Client-side idle eviction | Client library | Jedis/Commons Pool `minEvictableIdleDuration` (Jedis `ConnectionPoolConfig` sets 60 s with idle test every 30 s); go-redis `ConnMaxIdleTime` (default 30 min); node-redis pool `cleanupDelay` | D.6 |
| Client eviction under memory pressure | Yes, Native (7.0+) | `maxmemory-clients` evicts the clients using the most buffer memory | `CLIENT NO-EVICT on` for admin sessions |

```bash
# idle > 1 hour, list them
redis-cli CLIENT LIST | awk '{for(i=1;i<=NF;i++) if($i ~ /^idle=/){split($i,a,"="); if(a[2]>3600) print}}'
# kill all connections of a misbehaving app user (not your own)
redis-cli CLIENT KILL USER <app-user> SKIPME yes
```

Rule: set the client pool's idle eviction **shorter** than any server or load-balancer idle timeout (`timeout`, NAT/LB idle limits, e.g. AWS NLB's TCP idle timeout: 350 s default, configurable 60–6000 s), so clients close connections before the network silently drops them.

### D.6 Connection reuse (driver-level settings)

**Rule 1: one client object per process, created at startup and shared.** Creating a client per request is the most common Redis connection bug.

| Language / library | Model | Key settings (defaults) | Notes |
|---|---|---|---|
| **Java – Jedis** (`JedisPooled`, `JedisPool`, `JedisCluster`) | Pool of blocking connections (Apache Commons Pool2) | `maxTotal` (8), `maxIdle` (8), `minIdle` (0), `maxWait` (-1 = block forever; Jedis keeps the Commons Pool default), `testWhileIdle` (Jedis: true), `timeBetweenEvictionRuns` (Jedis: 30 s), `minEvictableIdleTime` (Jedis: 60 s) | Size `maxTotal` to the number of threads that call Redis at the same time. Set `maxWait` to e.g. 1–2 s so exhaustion fails fast. `JedisCluster` keeps a pool **per node**. |
| **Java – Lettuce** (Spring Data Redis default) | One thread-safe, multiplexed connection (Netty) | Usually no pool. Use `ConnectionPoolSupport.createGenericObjectPool(...)` only for transactions/blocking commands. `ClientOptions`: `autoReconnect` (true), `pingBeforeActivateConnection`; `ClusterTopologyRefreshOptions` → enable periodic + adaptive refresh for Cluster | Spring Boot: `spring.data.redis.lettuce.pool.*` turns pooling on (needs commons-pool2). |
| **Python – redis-py** | Pool of connections per `Redis` client | `ConnectionPool(max_connections=…)`: default **100 since redis-py 8.0** (2**31, effectively unbounded, before); `BlockingConnectionPool(max_connections=50, timeout=20)`; `socket_timeout`, `socket_connect_timeout`, `health_check_interval`, `retry` | Prefer `BlockingConnectionPool` so overload waits/raises instead of opening unbounded sockets. Use `RedisCluster` for cluster mode. One pool per process (fork-safe: create after `fork` in pre-fork servers like Gunicorn). |
| **Node.js – node-redis** | One multiplexed connection per client; v5 adds `createClientPool` | Pool: `minimum` (1), `maximum` (100), `acquireTimeout` (3000 ms), `cleanupDelay` | Use the pool only for blocking commands/transactions; otherwise one client. |
| **Node.js – ioredis** | One multiplexed connection | `enableAutoPipelining: true` batches commands issued in the same event-loop tick; `maxRetriesPerRequest`; `Redis.Cluster` for cluster mode | Very effective for many small commands. |
| **Go – go-redis** | Pool per client | `PoolSize` (10 × `GOMAXPROCS`), `MinIdleConns` (0), `MaxIdleConns` (0 = no cap), `MaxActiveConns` (0 = no cap), `PoolTimeout` (ReadTimeout + 1 s), `ConnMaxIdleTime` (30 min), `ConnMaxLifetime` (0) | Default `PoolSize` on a 32-core box = 320 connections **per client per node**: cap it in big fleets. |
| **.NET – StackExchange.Redis** | One `ConnectionMultiplexer` per app, multiplexed | `abortConnect=false` (recommended for cloud), `connectTimeout`, `syncTimeout` (default 5000 ms), `asyncTimeout` (defaults to `syncTimeout`), `keepAlive` (60 s effective default) | Store the multiplexer in a singleton (`Lazy<ConnectionMultiplexer>`). Never create per request. |
| **Valkey GLIDE** (Java, Python, Node, Go) | Multiplexed, Rust core | Request timeout, reconnect strategy, read-from-replica / AZ-affinity routing | Official Valkey client; supports Valkey 7.2–9.2 and Redis OSS 6.2, 7.0, 7.1, 7.2; AZ-affinity routing needs Valkey 8.0+. |

Example (Java, Jedis):

```java
ConnectionPoolConfig pool = new ConnectionPoolConfig();
pool.setMaxTotal(16);            // = max concurrent Redis calls per JVM
pool.setMaxIdle(16);
pool.setMinIdle(4);              // warm connections after deploy
pool.setMaxWait(Duration.ofMillis(1000));   // fail fast on exhaustion
pool.setTestWhileIdle(true);
JedisPooled jedis = new JedisPooled(pool, "<host>", 6379, 2000, "<user>", "<password>");
```

Example (Python, redis-py):

```python
import redis
POOL = redis.BlockingConnectionPool(
    host="<host>", port=6379, username="<user>", password="<password>",
    max_connections=20, timeout=2,            # wait max 2 s for a free connection
    socket_timeout=1.0, socket_connect_timeout=1.0, health_check_interval=30,
)
r = redis.Redis(connection_pool=POOL)         # module-level: one per process
```

Example (Go, go-redis):

```go
rdb := redis.NewClient(&redis.Options{
    Addr:            "<host>:6379",
    Username:        "<user>",
    Password:        "<password>",
    PoolSize:        32,               // cap explicitly instead of 10*GOMAXPROCS
    MinIdleConns:    4,
    PoolTimeout:     2 * time.Second,
    ConnMaxIdleTime: 5 * time.Minute,  // below any LB/NAT idle timeout
    ReadTimeout:     500 * time.Millisecond,
    WriteTimeout:    500 * time.Millisecond,
})
```

### D.7 Connection limits

| Limit | Supported? | How / Config | Command |
|---|---|---|---|
| Server-wide | Yes, Native | `maxclients` (default 10000; capped by `ulimit -n` minus 32 reserved fds) | `CONFIG SET maxclients 20000`; check `ulimit -n` / systemd `LimitNOFILE=` |
| Per user / per role | **No** in Redis OSS/Valkey (ACLs control commands/keys/channels, not connection counts) | Enforce in clients, or with a proxy | — |
| Per database | Native (paid edition) in Redis Software/Cloud; managed services publish per-node limits (e.g. ElastiCache `maxclients` default 65000, not modifiable, for most node types) | Admin console / service quotas | — |
| Memory-based | Yes, Native (7.0+) | `maxmemory-clients`, `client-output-buffer-limit`, `client-query-buffer-limit` | C.13 |

When `maxclients` is hit, new connections get `ERR max number of clients reached` and `rejected_connections` increments.

### D.8 Connection monitoring

```bash
redis-cli INFO clients
#   connected_clients, cluster_connections, maxclients, blocked_clients,
#   tracking_clients, clients_in_timeout_table, client_recent_max_input_buffer,
#   client_recent_max_output_buffer, pubsub_clients, watching_clients (7.4+)
redis-cli INFO stats | grep -E 'total_connections_received|rejected_connections|evicted_clients'
redis-cli CLIENT LIST                       # one line per connection: id, addr, name, age, idle, flags, db, cmd, user, qbuf, omem, tot-mem
redis-cli CLIENT LIST TYPE pubsub           # filter: normal | master | replica | pubsub
redis-cli CLIENT INFO                       # this connection
redis-cli INFO memory | grep mem_clients    # memory held by client buffers
```

Useful aggregation (connections per source IP):

```bash
redis-cli CLIENT LIST | grep -o 'addr=[0-9.]*' | sort | uniq -c | sort -rn | head
```

Name your connections (`CLIENT SETNAME <app>-<host>` or the library's client-name option) so `CLIENT LIST` shows who owns what.

### D.9 Sizing rule of thumb

```text
total_connections ≈ Σ over app processes ( pool_size_per_process × nodes_it_talks_to )
                    + replicas + Sentinels/cluster bus + monitoring + admin
pool_size_per_process ≈ max concurrent in-flight Redis calls in that process
                        (≈ worker threads that touch Redis; 1 for multiplexed clients
                         + dedicated connections for blocking/transaction use)
keep total_connections ≤ ~70% of maxclients (room for reconnect storms)
```

**Reasoning:** the server executes one command at a time, so 10,000 connections cannot do more work than 100 busy ones; they only add memory, fds and reconnect-storm risk. A multiplexed client with pipelining keeps one socket saturated. Example: 200 pods × go-redis default on 8 vCPU (80 conns) × 6 cluster primaries = 96,000 potential connections — far above `maxclients`. Capping `PoolSize` at 10 gives 12,000, still large; pods that need only a few concurrent calls should use 2–4.

**Official docs:** [Client handling](https://redis.io/docs/latest/develop/reference/clients/) · [CLIENT LIST](https://redis.io/docs/latest/commands/client-list/) · [Redis clients](https://redis.io/docs/latest/develop/clients/) · [Jedis connection pools](https://redis.io/docs/latest/develop/clients/jedis/connect/) · [redis-py](https://redis.readthedocs.io/en/stable/connections.html) · [go-redis options](https://pkg.go.dev/github.com/redis/go-redis/v9#Options) · [StackExchange.Redis configuration](https://stackexchange.github.io/StackExchange.Redis/Configuration) · [Envoy redis_proxy](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/other_protocols/redis) · [twemproxy](https://github.com/twitter/twemproxy) · [Valkey GLIDE](https://github.com/valkey-io/valkey-glide)

---

## E. Caching & Resource Optimization

Redis **is** the cache in most architectures, so this section covers (1) the mechanisms inside Redis that decide what stays in RAM, (2) caches that sit in front of Redis, and (3) patterns for using Redis as a cache in front of another database.

### E.1 The dataset in RAM (the "buffer pool" equivalent)

| Aspect | Details |
|---|---|
| How it works | All keys live in RAM. There is no disk-backed buffer pool; RAM is the store. |
| Native / external | Native |
| Config | `maxmemory`, `maxmemory-policy`, `maxmemory-samples` (C.1) |
| Enable/disable | Eviction is enabled by any policy other than `noeviction` once `maxmemory` > 0 |
| Invalidation | `DEL`/`UNLINK`, TTL expiry, eviction |
| TTL | Per key (`EXPIRE`, `SET … EX/PX/EXAT/PXAT`, `GETEX`); per hash field in 7.4+ (`HEXPIRE`, `HPEXPIRE`, `HTTL`), plus `HGETEX`/`HSETEX` in 8.0+ and Valkey 9.0+ |
| Memory cost | Your data + per-key overhead (dictionary entry, object header, expiry entry). Measure with `MEMORY USAGE <key> SAMPLES 0` and `INFO memory` |
| Hit ratio | `keyspace_hits / (keyspace_hits + keyspace_misses)` from `INFO stats`; eviction rate from `evicted_keys` |
| When to use / not | Use for hot data that must answer in < 1 ms. Do not put large cold datasets in RAM (H.6 tiering). |

```bash
redis-cli INFO stats | grep -E 'keyspace_(hits|misses)|evicted_keys|expired_keys'
redis-cli --stat                  # rolling: keys, mem, clients, blocked, requests, connections
```

### E.2 Eviction policy choice

| Data pattern | Policy | Why |
|---|---|---|
| Pure cache, recency matters | `allkeys-lru` | Simple, good default |
| Pure cache, some keys always hot | `allkeys-lfu` | Frequency beats recency for skewed traffic; makes `redis-cli --hotkeys` work |
| Cache where only recently *written* data matters | `allkeys-lrm` (**[Redis 8]** 8.6+) | Reads do not keep stale-but-popular data alive |
| Mixed: TTL'd cache keys + permanent keys | `volatile-lru` / `volatile-lfu` | Only keys with TTL are candidates |
| Evict what expires soonest | `volatile-ttl` | Approximates "least valuable" when TTL encodes value |
| Queue, store, session system of record | `noeviction` | Losing data silently is worse than a write error |

### E.3 Expiry mechanics (lazy + active)

- **Lazy:** a key past its TTL is deleted when accessed.
- **Active:** every `hz` tick, Redis samples keys with a TTL and deletes expired ones; if many are expired it repeats (bounded CPU). Tune with `hz` and `active-expire-effort`.
- **Replicas** do not expire keys themselves; they wait for `DEL` from the primary but hide logically expired keys from reads.
- Expiry spikes: if millions of keys share the same TTL second, deletes pile up. **Add jitter** (`TTL = base ± random(10%)`).

### E.4 Compact encodings (the biggest free memory win)

| Technique | How | Typical effect |
|---|---|---|
| Keep small collections under listpack thresholds | Default thresholds (C.6); check `OBJECT ENCODING` | Listpack hashes/zsets use a fraction of hashtable/skiplist memory — measure with `MEMORY USAGE` |
| Group tiny string keys into hashes ("hash bucketing") | `HSET user:{id/1000} <id%1000> <value>` instead of `SET user:<id> <value>` | Removes per-key overhead (dict entry, object, key string) for each tiny value |
| Integers as integers | Store counters as numbers; values 0–9999 reuse shared integer objects, except when `maxmemory` is set with an LRU/LFU policy (each key then needs its own access metadata) | Fewer allocations |
| Short key names | `u:123:p` vs `user:123:profile` | Matters at hundreds of millions of keys |
| Compress large values client-side | gzip/LZ4/zstd/MessagePack before `SET` | 2–10× for JSON-like blobs; CPU on clients |
| `list-compress-depth 1` | For long lists accessed at the ends | Smaller long lists |
| Probabilistic types | HyperLogLog (`PFADD`, ≤ 12 KB per key), Bloom/Cuckoo filters (Redis 8 / valkey-bloom) | Fixed tiny memory for counting/membership |
| Bitmaps | `SETBIT` for dense integer IDs | 1 bit per user per day |

### E.5 Client-side caching (server-assisted)

| Aspect | Details |
|---|---|
| How it works | The client keeps hot values in its own process memory. With `CLIENT TRACKING on`, Redis remembers which keys that client read and sends an **invalidation message** when they change. **Default mode** tracks exact keys (server memory per tracked key); **broadcasting mode** (`BCAST PREFIX <p>`) sends invalidations for key prefixes with no per-key server memory. |
| Native / external | Native (Redis 6.0+, Valkey) + client library support (Redis docs list redis-py 5.1.0+, Jedis 5.2.0+, node-redis 5.1.0+, go-redis 9.22.0+; all need RESP3) |
| Config | Server: `tracking-table-max-keys` (default `1000000` keys, dynamic), `CLIENT TRACKING on [BCAST] [PREFIX …] [OPTIN|OPTOUT] [NOLOOP]`. Client: max entries / TTL of local cache. |
| Invalidation | Push message on RESP3, or redirect to another connection subscribed to `__redis__:invalidate` on RESP2. Flushes on disconnect. |
| TTL | Client-local; also respects server TTL via invalidation on expiry. |
| Memory cost | Client RAM; server tracking table (default mode). |
| Monitor | `INFO clients` → `tracking_clients`; `INFO stats` → `tracking_total_keys`, `tracking_total_items`, `tracking_total_prefixes`. |
| When to use | Very hot, read-mostly keys (config, feature flags, product catalog) read by many app instances. |
| When not | Write-heavy keys (invalidation churn), or when the app cannot tolerate the brief window between write and invalidation delivery. |

### E.6 Script cache and Functions

| Aspect | Details |
|---|---|
| How it works | `EVAL` scripts are cached by SHA1; `EVALSHA <sha>` avoids resending the body. Functions (7.0+, `FUNCTION LOAD`, `FCALL`) are persisted with the dataset and replicated. |
| Native | Native |
| Invalidation | `SCRIPT FLUSH` (also lost at restart); `FUNCTION DELETE` / `FUNCTION FLUSH` |
| Memory cost | `used_memory_scripts_eval`, `used_memory_vm_eval`, `used_memory_vm_functions` (INFO memory, 7.0+ names) |
| Anti-pattern | Generating a new script text per call (e.g. embedding values in the script body) → the script cache grows without bound. Pass values via `KEYS`/`ARGV`. |

### E.7 Query/result cache, plan cache, prepared statements, materialized views

**Not applicable** in the core engine: commands do not have plans to cache, and Redis has no result cache, prepared statements or materialized views. The equivalents are:
- **Precomputed aggregates** maintained by writers (e.g. `INCRBY`, `ZINCRBY`, `HINCRBY` counters) — the Redis "materialized view".
- **Query Engine** (`FT.*`) indexes are updated synchronously on writes to indexed hashes/JSON (Redis 8 / Redis Stack / valkey-search).

### E.8 OS page cache and disk

Redis does not read data through the page cache. The page cache matters only for persistence: RDB/AOF writes fill it. On a dedicated host, leave RAM for **fork copy-on-write and buffers**, not page cache; do not count page cache as available headroom for Redis.

### E.9 RAM + SSD tiering

| Product | Label | How |
|---|---|---|
| ElastiCache **data tiering** (r6gd / r7gd / r8gd node types; Valkey or Redis OSS) | Managed-service only | Least-recently-used values move to local NVMe SSD; keys and hot values stay in RAM |
| Redis Software / Redis Cloud **Redis Flex** (formerly Auto Tiering / Redis on Flash) | Native (paid edition) / Managed | RAM holds keys + hot values; SSD holds cold values (Speedb storage engine) |
| Azure Managed Redis **Flash Optimized** tier | Managed-service only | Moves less frequently accessed data from RAM to NVMe; some sizes (A2000, A4500) in preview; cannot scale between Flash Optimized and other tiers; Redis 8.2 not supported on this tier |

Use when: dataset ≫ hot working set, values are fairly large (≥ hundreds of bytes), and occasional ~ms latency for cold reads is acceptable.

### E.10 Redis as a cache in front of another database

| Pattern | How | Invalidation | Pitfalls |
|---|---|---|---|
| **Cache-aside** (lazy loading) | App: `GET` → miss → read DB → `SET key val EX ttl` | TTL + `DEL` on DB write | Stale reads between DB write and `DEL`; stampedes on popular misses |
| **Write-through** | App writes DB then `SET` in Redis | Always fresh for keys written through the app | Writes pay two hops; cache fills with never-read data (use TTL) |
| **Write-behind** | App writes Redis; worker flushes to DB (Streams make good buffers) | — | Data loss if Redis loses unflushed writes; needs persistence + idempotent flush |
| **Read-through via CDC** | Debezium/Kafka/DMS stream DB changes into Redis | Event-driven | Ordering and backfill complexity; best for read models |

**Stampede protection** (many clients missing the same hot key at once):
- Short lock: `SET lock:<key> <token> NX PX 3000` → only the winner recomputes; others wait briefly or serve stale.
- Probabilistic early refresh: refresh before expiry with a probability that grows as TTL shrinks.
- Serve-stale: keep `value` plus a `soft_expiry` field; refresh in the background.
- TTL jitter (E.3).

**Official docs:** [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/) · [Client-side caching](https://redis.io/docs/latest/develop/reference/client-side-caching/) · [Memory optimization](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/) · [EXPIRE](https://redis.io/docs/latest/commands/expire/) · [Functions](https://redis.io/docs/latest/develop/interact/programmability/functions-intro/) · [ElastiCache data tiering](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/data-tiering.html) · [Redis Flex](https://redis.io/docs/latest/operate/rs/databases/flash/)

---

## F. Performance Tuning

### F.1 The core rule: time on the main thread

Redis latency = network round trip + time waiting behind other commands + the command's own execution time. On a healthy instance a simple `GET` executes in about a microsecond; nearly all tuning is about **not blocking the main thread** and **cutting round trips**.

Commands and operations that block for a long time on large inputs:

| Operation | Complexity | Safer alternative |
|---|---|---|
| `KEYS <pattern>` | O(N keys) | `SCAN 0 MATCH <pattern> COUNT 1000` (cursor) |
| `HGETALL` / `SMEMBERS` / `LRANGE 0 -1` / `ZRANGE 0 -1` on big keys | O(N elements) | `HSCAN` / `SSCAN` / `ZSCAN`, paginated `LRANGE`/`ZRANGE … LIMIT` |
| `DEL` on a key with millions of elements | O(N) | `UNLINK` (frees in background) or `lazyfree-lazy-user-del yes` |
| `FLUSHALL` / `FLUSHDB` | O(N) | `FLUSHALL ASYNC` |
| `SORT`, `SUNION`/`SINTER`/`ZUNIONSTORE` on big sets | O(N·log N) or more | Precompute, or run on a replica |
| Long Lua scripts / Functions | as written | Keep under ~1 ms; split work |
| `MONITOR` | Adds overhead to every command | Use briefly, never in steady state |
| `DEBUG SLEEP`, `DEBUG RELOAD` | Blocking | Disabled by default (`enable-debug-command no`, 7.0+) |
| `SAVE` (foreground) | Blocks until the RDB is written | `BGSAVE` |

### F.2 Index types and when each fits

The core engine has one index: the **main hash table** (key → value, O(1)). Everything else is a data-structure-based or module-provided index:

| "Index" | Built from | Fits | Notes |
|---|---|---|---|
| Primary key lookup | Key name | Point reads | Design keys so the access path is a key, e.g. `order:<id>` |
| Range / ordered index | Sorted set (score = number, e.g. timestamp or price) | Time windows, leaderboards, "top N", range by score (`ZRANGE … BYSCORE`) | O(log N + M) |
| Lexicographic index | Sorted set with equal scores + `ZRANGE … BYLEX` | Prefix/autocomplete | |
| Inverted index / tags | Sets (`SADD tag:<t> <id>`, `SINTER`) | Small-to-medium tag filtering | Maintained by the app |
| Geo index | Geo set (sorted set of geohashes) | `GEOSEARCH` by radius/box | |
| Secondary, full-text, numeric, tag, geo, vector indexes | **Query Engine** (`FT.CREATE … ON HASH|JSON SCHEMA …` with `TEXT`, `TAG`, `NUMERIC`, `GEO`, `GEOSHAPE`, `VECTOR` fields) | Filtering/aggregation without hand-built indexes | Native in Redis 8 (module in Redis Stack 7.x); **[Valkey]** `valkey-search` supports `NUMERIC`, `TAG`, `TEXT` and `VECTOR` (HNSW/FLAT) fields on Hash and JSON — no `GEO`/`GEOSHAPE`. Vector algorithms: `FLAT`, `HNSW`; Redis 8 also `SVS-VAMANA` (documented in the Redis README from 8.4). |
| Vector similarity on a key | **Vector sets** (`VADD`, `VSIM`) | Simple ANN search without schemas | Redis 8.0+ (beta at 8.0) |

### F.3 Reading "execution plans"

The core engine has no `EXPLAIN`: the plan *is* the command's documented complexity. What you read instead:

**1. SLOWLOG entries** (annotated):

```text
127.0.0.1:6379> SLOWLOG GET 1
1) 1) (integer) 14                 # unique entry id
   2) (integer) 1765358412         # Unix time the command ran
   3) (integer) 48213              # execution time in MICROseconds (48 ms) — excludes network and queueing
   4) 1) "HGETALL"                 # command + arguments (long args truncated)
      2) "cart:{u82731}"
   5) "10.0.3.17:52144"            # client address
   6) "checkout-api-7f9c"          # client name (CLIENT SETNAME) — set it, it saves hours
```

Read it as: *one `HGETALL` on a big hash blocked every other client for 48 ms*. Fix: check its size (`HLEN cart:{u82731}`), page with `HSCAN`, or redesign the key.

**2. Per-command statistics:**

```text
127.0.0.1:6379> INFO commandstats
cmdstat_get:calls=91822310,usec=66711922,usec_per_call=0.73,rejected_calls=0,failed_calls=0
cmdstat_hgetall:calls=1203391,usec=980334212,usec_per_call=814.63,rejected_calls=0,failed_calls=0
```

`hgetall` is 1.3% of calls but ~94% of total command time → the top optimisation target. Also `INFO latencystats` (7.0+) gives p50/p99/p99.9 per command.

**3. Query Engine plans** (Redis 8 / Redis Stack): `FT.EXPLAIN <index> "<query>"` prints the parsed query tree; `FT.PROFILE <index> SEARCH QUERY "<query>"` returns the result plus per-iterator timings — use it to spot full scans versus tag/numeric index use.

### F.4 Slow-command and latency analysis workflow

```bash
redis-cli --latency -h <host>                 # client-observed round-trip latency (run from the app's network)
redis-cli --latency-history -i 15 -h <host>   # same, in 15 s windows
redis-cli --intrinsic-latency 60              # on the server host: VM/kernel latency floor
redis-cli SLOWLOG GET 25
redis-cli INFO commandstats | sort -t= -k4 -rn | head
redis-cli INFO latencystats
redis-cli CONFIG SET latency-monitor-threshold 50
redis-cli LATENCY LATEST                       # recent spikes by event (command, fork, aof-fsync-always, expire-cycle, eviction-cycle …)
redis-cli LATENCY DOCTOR                       # human-readable analysis
redis-cli INFO stats | grep latest_fork_usec  # last fork duration (µs)
redis-cli --bigkeys                            # largest key per type (uses SCAN; safe but adds load)
redis-cli --memkeys                            # largest keys by MEMORY USAGE
redis-cli --hotkeys                            # needs an LFU maxmemory-policy
redis-cli MEMORY USAGE <key> SAMPLES 0         # exact memory for one key
# [Valkey] 8.1+
redis-cli COMMANDLOG GET 10 large-reply
```

### F.5 Batching and pipelining

| Technique | Round trips | Atomic? | Use when |
|---|---|---|---|
| Pipelining | 1 per batch | No | Many independent commands (bulk writes, multi-key reads across slots) |
| Variadic commands (`MSET`, `MGET`, `HSET k f1 v1 f2 v2`, `SADD k m1 m2`, `ZADD`, `DEL k1 k2`) | 1 | Yes (single command) | Same type of operation on many items |
| `MULTI`/`EXEC` | 1 if pipelined | Yes, isolated (no rollback) | Grouped writes that must apply together |
| Lua / Functions | 1 | Yes | Read-modify-write logic server-side |

Rule of thumb: pipelines of **100–1,000 commands** (or a few hundred KB) per batch; larger batches raise memory in the query/output buffers without improving throughput. In Cluster, a client splits pipelines per node.

```python
pipe = r.pipeline(transaction=False)
for i, row in enumerate(rows):
    pipe.hset(f"product:{row.id}", mapping=row.fields)
    if i % 500 == 499:
        pipe.execute()
pipe.execute()
```

### F.6 Bulk load fastest paths

1. **`redis-cli --pipe`** with RESP-formatted input (mass insertion): `cat data.resp | redis-cli --pipe`. Generate RESP (`*3\r\n$3\r\nSET\r\n…`) from your ETL; this is the fastest native path.
2. Pipelined client writes (F.5) with large batches from several parallel loaders (one per core on the loader side; Redis itself stays single-threaded for execution).
3. Load into a fresh instance with persistence off (`appendonly no`, `save ""`), then `BGSAVE` or `CONFIG SET appendonly yes` (triggers an AOF rewrite) once loaded.
4. Copy whole datasets: replicate (`REPLICAOF`) or restore an RDB file (`dump.rdb` into `dir`, start server). Key-level copy: `DUMP`/`RESTORE`, `MIGRATE`, or `redis-cli --cluster import`.
5. Tools: **RIOT** (Redis Input/Output Tools, Apache-2.0) for file/DB ↔ Redis bulk transfer — the `redis/riot` repository was **archived in 2025** and points to its successor **RIOT-X** (distributed from `redis/riotx-dist` under a Business Source License; production use only with Redis CE, Redis Cloud or Redis Software — not Valkey); **RedisShake** (tair-opensource, MIT) for instance-to-instance sync/migration.

### F.7 Sharding and partitioning

- **Redis Cluster** (G.4) is the native sharding. Design keys so multi-key operations share a **hash tag**: `cart:{user42}`, `orders:{user42}`.
- Avoid **hot slots**: a hash tag that groups too much (e.g. `{global}`) puts all traffic on one shard. Check with `CLUSTER SLOT-STATS` (Valkey 8.0+, Redis 8.2+) or `CLUSTER COUNTKEYSINSLOT <slot>`.
- **Big keys** cannot be split across shards — a 5 GB hash lives on one node. Split by sub-key: `feed:{u42}:2026-12`, `events:<bucket 0..63>`.
- Client-side sharding (consistent hashing over independent instances) still exists in older stacks (twemproxy) but loses failover and resharding tooling.

### F.8 Parallelism

| Lever | When | How |
|---|---|---|
| I/O threads | Main thread CPU high, lots of clients/small requests, idle cores available | `io-threads N` (C.2) |
| More shards | Command execution itself is CPU-bound | Redis Cluster; more primaries |
| Several instances per host | Large hosts, standalone mode | One instance per 1–2 cores, CPU-pin with `taskset`/systemd `CPUAffinity=`, separate ports and data dirs |
| Read replicas | Read-heavy, staleness acceptable | G.2 |

### F.9 Locking, contention and "deadlocks"

There are no row locks and no deadlocks inside Redis. Contention shows up as **queueing behind slow commands**. Patterns:
- Optimistic concurrency: `WATCH` + `MULTI`/`EXEC`, retry on nil.
- Atomic read-modify-write: Lua/Functions or single commands (`INCR`, `HINCRBY`, `SET … NX GET`).
- Distributed locks: `SET lock:<res> <unique-token> NX PX <ms>` and release with a Lua compare-and-delete. **Redlock** (multi-instance) has well-known correctness debates; for safety-critical mutual exclusion use fencing tokens or a consensus system (etcd/ZooKeeper).

### F.10 Read/write path and OS tuning (Linux)

| Setting | Recommended | Why |
|---|---|---|
| `vm.overcommit_memory` | `1` | Lets `fork()` succeed for BGSAVE/AOF rewrite even when free memory looks low (Redis logs a warning at startup otherwise) |
| Transparent Huge Pages | `never` (or `madvise`) | THP makes fork COW copy 2 MB pages → latency and memory spikes; Redis also calls `disable-thp yes` for itself |
| Swap | Avoid swapping Redis (`vm.swappiness` low, enough RAM) | A swapped page turns a µs lookup into a ms disk read |
| `net.core.somaxconn` | ≥ `tcp-backlog` | Otherwise the backlog is silently capped |
| `ulimit -n` / `LimitNOFILE` | ≥ `maxclients` + 32 | Otherwise Redis lowers `maxclients` at startup |
| NUMA | Pin Redis and its memory to one node on large boxes | Cross-node memory access adds latency |
| Disk for AOF | Local SSD/NVMe or provisioned-IOPS volume | `fsync` latency stalls writes with `everysec` when the disk falls behind ("Asynchronous AOF fsync is taking too long") |
| Network | Same AZ as clients; enable enhanced networking on cloud VMs | RTT dominates Redis latency |

```bash
sudo sysctl -w vm.overcommit_memory=1
echo never | sudo tee /sys/kernel/mm/transparent_hugepage/enabled
sudo sysctl -w net.core.somaxconn=1024
```

### F.11 Persistence-related latency

- **Fork time** grows with RSS (page-table copy): watch `latest_fork_usec`. Mitigations: smaller instances (shard), disable THP, snapshot only on replicas, fewer `save` points.
- **AOF `everysec`** fsync runs in a background thread; if the disk is saturated the main thread may delay writes. **`appendfsync always`** puts an fsync on every write batch.
- **AOF rewrite and RDB save at the same time** are serialised by Redis; still, both fork. Schedule big `BGSAVE` jobs away from peaks or move them to a replica.

### F.12 Compaction / cleanup equivalents

| Task | Command | Notes |
|---|---|---|
| AOF compaction | `BGREWRITEAOF` (auto via `auto-aof-rewrite-*`) | Forks |
| Memory defragmentation | `CONFIG SET activedefrag yes` | Bounded CPU |
| Return free memory to OS | `MEMORY PURGE` (jemalloc) | Quick, safe |
| Remove expired keys faster | `active-expire-effort`, `hz` | CPU trade-off |
| Trim streams | `XADD … MAXLEN ~ <n>` / `XTRIM <key> MINID ~ <id>` | `~` = approximate, much cheaper |
| Trim lists/zsets | `LTRIM`, `ZREMRANGEBYRANK`, `ZREMRANGEBYSCORE` | Cap collection growth |

**Official docs:** [Latency diagnosis](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/) · [Latency monitor](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/) · [Pipelining](https://redis.io/docs/latest/develop/use/pipelining/) · [Mass insertion](https://redis.io/docs/latest/develop/use/patterns/bulk-loading/) · [SLOWLOG](https://redis.io/docs/latest/commands/slowlog-get/) · [Benchmarks](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/benchmarks/) · [Query Engine](https://redis.io/docs/latest/develop/interact/search-and-query/) · [Valkey COMMANDLOG](https://valkey.io/commands/commandlog-get/)

---

## G. Scalability & High Availability

### G.1 Vertical vs horizontal

| Direction | How | Limits | Label |
|---|---|---|---|
| Vertical (bigger node) | More RAM; more cores only help with `io-threads` or extra instances | Fork time and full-sync time grow with dataset size; one node = one failure domain; RAM per node is finite | built-in |
| Horizontal reads | Read replicas | Async → stale reads; writes still on one primary | built-in |
| Horizontal writes | **Redis Cluster** (more primaries) | Multi-key ops limited to one slot; cluster-aware clients required | built-in |

Practical sizing rule: keep a single shard's dataset in the **~10–25 GB** range so fork, full sync and restarts stay quick. This is an operational heuristic, not a documented limit — measure your own fork and restart times.

### G.2 Read replicas

```bash
redis-cli -h <replica> REPLICAOF <primary-host> 6379
redis-cli -h <replica> CONFIG SET masterauth <password>
redis-cli -h <replica> INFO replication     # role:slave, master_link_status:up, master_last_io_seconds_ago
```

- Route reads in clients: Lettuce `ReadFrom.REPLICA_PREFERRED`; go-redis `ClusterOptions.ReadOnly / RouteByLatency`; redis-py `RedisCluster(read_from_replicas=True)`; GLIDE AZ-affinity. In Cluster mode, a connection must send `READONLY` before reading from a replica.
- Replicas cost full RAM each. One replica per primary is the usual HA minimum; add more only when replica reads really offload CPU.

### G.3 Replication modes

| Mode | Behaviour | Label |
|---|---|---|
| Asynchronous (default) | Primary replies before replicas apply | built-in |
| `WAIT <n> <ms>` | Client blocks until n replicas acked — **reduces, does not eliminate** loss on failover | built-in |
| `WAITAOF <local> <replicas> <ms>` (7.2+) | Waits until fsynced to AOF locally and/or on replicas | built-in |
| `min-replicas-to-write` | Primary refuses writes without enough fresh replicas | built-in |
| Durable multi-AZ log | Writes acknowledged after being durably logged across AZs | **Amazon MemoryDB** (managed only) |
| Active-Active (CRDT, multi-primary) | Conflict-free replicated data types across regions | **Redis Software / Redis Cloud / Azure Managed Redis active geo-replication** (paid / managed) |

### G.4 Redis Cluster

Create a 3-primary, 3-replica cluster:

```bash
# each node: cluster-enabled yes, cluster-config-file nodes-<port>.conf, appendonly as needed
redis-cli --cluster create <h1>:6379 <h2>:6379 <h3>:6379 <h4>:6379 <h5>:6379 <h6>:6379 \
  --cluster-replicas 1 -a <password>
redis-cli -c -h <h1> CLUSTER INFO           # cluster_state:ok, cluster_slots_assigned:16384
redis-cli -c -h <h1> CLUSTER SHARDS         # 7.0+; replaces CLUSTER SLOTS (deprecated 7.0)
redis-cli --cluster check <h1>:6379
redis-cli --cluster add-node <new-host>:6379 <h1>:6379
redis-cli --cluster rebalance <h1>:6379 --cluster-use-empty-masters
redis-cli --cluster reshard <h1>:6379       # interactive or with --cluster-from/--cluster-to/--cluster-slots/--cluster-yes
```

- Minimum: 3 primaries (majority needed for failover votes) and, in production, at least 1 replica each, in different failure domains.
- Automatic failover: replicas of a failed primary start an election after `cluster-node-timeout`; a majority of primaries must vote.
- Manual failover (zero data loss when healthy): on the replica, `CLUSTER FAILOVER`.
- Resharding moves slots; older tooling moves keys one by one with `MIGRATE` (clients see `ASK`). Atomic slot migration: **[Redis 8]** 8.4+ `CLUSTER MIGRATION IMPORT|STATUS|CANCEL`, **[Valkey]** 9.0+ `CLUSTER MIGRATESLOTS … NODE <node-id>` (syntax in A.11).

### G.5 Sentinel (HA without sharding)

```conf
# sentinel.conf (one per host, at least 3 hosts in separate failure domains)
port 26379
sentinel monitor <master-name> <primary-ip> 6379 2       # quorum = 2 of 3
sentinel auth-user <master-name> <sentinel-user>
sentinel auth-pass <master-name> <password>
sentinel down-after-milliseconds <master-name> 5000      # default 30000
sentinel failover-timeout <master-name> 60000            # default 180000
sentinel parallel-syncs <master-name> 1                  # default 1
sentinel resolve-hostnames yes                           # when using DNS names (6.2+)
sentinel announce-hostnames yes
```

```bash
redis-cli -p 26379 SENTINEL get-master-addr-by-name <master-name>
redis-cli -p 26379 SENTINEL replicas <master-name>
redis-cli -p 26379 SENTINEL CKQUORUM <master-name>
redis-cli -p 26379 SENTINEL FAILOVER <master-name>      # forced failover (no agreement needed)
```

Clients connect to Sentinels (`JedisSentinelPool`, Lettuce `RedisURI.Builder.sentinel(...)`, redis-py `Sentinel`, go-redis `NewFailoverClient`) and are told the current primary. Standalone manual failover without Sentinel: `FAILOVER [TO <host> <port>] [TIMEOUT <ms>]` (6.2+).

### G.6 What provides automatic failover

| Setup | Failover provided by | Label |
|---|---|---|
| Primary + replicas | Nothing — manual `REPLICAOF NO ONE` | built-in (manual) |
| + Sentinel | Sentinel quorum | built-in |
| Redis Cluster | Cluster bus election | built-in |
| Kubernetes | Operator/Helm chart running Sentinel or Cluster | requires external infra |
| ElastiCache / MemoryDB Multi-AZ, Memorystore Standard/Cluster, Azure (Standard+ / Managed Redis HA), Redis Cloud | Provider | paid / managed only |
| Redis Software | Cluster manager + proxy | paid |

### G.7 Multi-region

| Option | Model | Label |
|---|---|---|
| Cross-region replica (`REPLICAOF` over VPN/TLS) | Async, one writer | built-in (requires external infra for networking/failover) |
| ElastiCache **Global Datastore** | One primary region plus secondary read regions; manual promote. Secondary-region limit ⚠️ VERIFY | managed only |
| MemoryDB **Multi-Region** | Active-active across regions; async replication typically under a second; automatic conflict resolution. Engine support ⚠️ VERIFY | managed only |
| Redis Software / Redis Cloud **Active-Active** | Multi-primary with CRDT conflict resolution | paid / managed |
| Azure Managed Redis **active geo-replication** | Active-active (Redis Enterprise CRDT) | managed only |
| Memorystore cross-region replication (Cluster / Valkey) | Primary + read-only secondary instances/clusters (documented for Memorystore for Valkey and for Redis Cluster) | managed only |

### G.8 Backup, restore and PITR

```bash
# Snapshot
redis-cli BGSAVE
redis-cli LASTSAVE                         # Unix time of last successful save
redis-cli INFO persistence | grep -E 'rdb_last_bgsave_status|rdb_last_save_time|aof_last_write_status'
cp /var/lib/redis/dump.rdb /backup/dump-$(date +%F-%H%M).rdb   # copy only after BGSAVE finished

# Remote snapshot over the network (streams an RDB from a running instance)
redis-cli -h <host> --rdb /backup/dump-<date>.rdb

# Restore: stop server, place dump.rdb in `dir` (and remove/rename appendonlydir if AOF is on,
# or the AOF will be loaded instead), start server.

# AOF point-in-time truncation (7.0+; needs aof-timestamp-enabled yes when the AOF was written)
redis-check-aof --truncate-to-timestamp <unix-ts> /var/lib/redis/appendonlydir/appendonly.aof.manifest
```

- Native PITR: only via AOF + timestamp truncation as above (coarse; tested restore procedure required).
- Managed: ElastiCache/MemoryDB automatic daily snapshots with retention and manual snapshots exported to S3; Azure Premium/Managed Redis data persistence and export; Memorystore RDB snapshots/exports; Redis Cloud backups to S3/GCS/Azure Blob.
- Backups should be taken on a **replica** where possible (fork cost off the primary).

### G.9 DR patterns and typical RPO/RTO

Achievable ranges under normal conditions, not guarantees; measure with drills.

| Pattern | Typical RPO | Typical RTO | Label |
|---|---|---|---|
| Single node, no persistence | Everything | Rebuild time (cache warm-up) | built-in |
| Single node, RDB every 5–60 min | Minutes to an hour | Restart + load time (seconds to minutes per GB) | built-in |
| Single node, AOF `everysec` | ~1 s | Restart + AOF/RDB load | built-in |
| Primary + replica + Sentinel | Seconds (async lag) | ~`down-after-milliseconds` + election: typically 5–60 s | built-in |
| Redis Cluster with replicas | Seconds (async lag) | ~`cluster-node-timeout` + election: typically 5–30 s | built-in |
| Managed Multi-AZ (ElastiCache, Memorystore, Azure) | Seconds | Tens of seconds to a few minutes | managed only |
| MemoryDB Multi-AZ | ~0 for acknowledged writes | Seconds to tens of seconds | managed only |
| Cross-region async replica / Global Datastore | Seconds to minutes | Minutes (promotion + DNS/app switch) | requires external infra / managed |
| Active-Active (CRDT) | Seconds (conflict-resolved) | Near zero for local writes; app routing decides | paid / managed |
| Restore from off-site RDB | Backup interval | Minutes to hours | built-in + external storage |

**Official docs:** [Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) · [Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/) · [Scaling with Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) · [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) · [WAITAOF](https://redis.io/docs/latest/commands/waitaof/) · [ElastiCache Global Datastore](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Redis-Global-Datastore.html) · [MemoryDB](https://docs.aws.amazon.com/memorydb/latest/devguide/what-is-memorydb.html) · [Redis Active-Active](https://redis.io/docs/latest/operate/rs/databases/active-active/)

---

## H. Resource Utilization & Cost Optimization

RAM is the cost driver. A Redis node is billed for its RAM whether or not you use it, and every replica multiplies the bill. The questions are: *Is every byte earning its keep? Is the node the right size? Do we need this many copies?*

### H.1 Detecting over-provisioned resources

Thresholds are **investigation triggers**, not verdicts. Look at 2–4 weeks of data including peaks.

| Signal | How to measure | Investigation trigger |
|---|---|---|
| Memory far below limit | `INFO memory`: `used_memory` / `maxmemory` (or physical RAM if no `maxmemory`); CloudWatch `DatabaseMemoryUsagePercentage`; Azure "Used Memory Percentage"; Memorystore memory usage ratio | Peak < 40% for weeks |
| Peak never approached | `used_memory_peak`, `used_memory_peak_perc` | Peak < 50% of `maxmemory` |
| CPU idle | `INFO cpu` → `used_cpu_user_main_thread` + `used_cpu_sys_main_thread` (rate per second); CloudWatch `EngineCPUUtilization` | Main thread < 15–20% at peak |
| Large vCPU count unused | Host CPU vs one main thread; `io_threads_active` in `INFO stats` | Many vCPUs, `io-threads 1` |
| Never-read data | Sample with `SCAN` + `OBJECT IDLETIME <key>` (LRU policies) or `OBJECT FREQ <key>` (LFU policies) | A large share of sampled keys idle > 7–30 days |
| Keys without TTL in a cache | `INFO keyspace` → `keys` vs `expires` per DB | `expires` ≪ `keys` on a cache instance |
| Replicas doing nothing | `INFO commandstats` on replicas; client counts on replicas | Read replicas serving ~0 ops (HA replica is still justified, extra read replicas are not) |
| Cluster shards mostly empty | `redis-cli --cluster info <host>:<port>` keys per node; `CLUSTER SLOT-STATS` | Many shards each < 30% memory |
| Network far below instance class | `total_net_input_bytes`, `total_net_output_bytes` (rate); CloudWatch `NetworkBytesIn/Out` | Paying for a network-optimised class with low traffic |

### H.2 Detecting under-provisioned resources

| Signal | How to measure | Investigation trigger |
|---|---|---|
| Evictions with falling hit ratio | `evicted_keys` rate; `keyspace_hits / (hits + misses)` | Hit ratio dropping while `evicted_keys` rises |
| OOM write errors (`noeviction`) | `INFO errorstats` → `errorstat_OOM`; app errors `OOM command not allowed` | Any non-zero in a store |
| Eviction can't keep up | `INFO stats` → `current_eviction_exceeded_time`, `total_eviction_exceeded_time` | Growing |
| RSS near physical RAM | `used_memory_rss` vs host RAM; `mem_fragmentation_ratio` | RSS > ~85% of RAM, or OOM-killer events in `dmesg` |
| Fork struggling | `latest_fork_usec`, `rdb_last_cow_size`, `aof_last_cow_size`; `rdb_last_bgsave_status:err` | `latest_fork_usec` in the hundreds of ms (it stalls every client); COW size > 20–30% of dataset |
| Main thread saturated | Main-thread CPU ≈ 100% of one core; `instantaneous_ops_per_sec` flat while latency rises | > 70–80% sustained |
| Client limits hit | `rejected_connections`; `client_output_buffer_limit_disconnections`, `client_query_buffer_limit_disconnections` (7.4+); `evicted_clients` | Any growth |
| Replicas full-syncing repeatedly | `sync_full` growing, `sync_partial_err`; replica logs | More than after planned events |
| Network saturation | NIC throughput vs instance limit; CloudWatch `NetworkBandwidthInAllowanceExceeded` / `NetworkBandwidthOutAllowanceExceeded` (ElastiCache) | Any allowance-exceeded counts |

### H.3 Right-sizing procedure

1. **Classify the instance**: cache (rebuildable), session/ephemeral state, durable store, queue/stream. The role decides persistence, eviction and replica count.
2. **Measure the dataset**: `used_memory_dataset`, `INFO keyspace`, `redis-cli --memkeys`, `MEMORY STATS`. Note peak, not average.
3. **Shrink the data first** (cheaper than any instance change): TTLs on cache keys, delete orphaned prefixes, compact encodings (E.4), compress large values, trim streams/lists.
4. **Compute required RAM**: `peak_dataset × (1 + fragmentation_allowance ~0.1–0.3) + client/replication buffers + fork COW headroom (0 if no persistence on this node; 10–50% of dataset at high write rates if forking)`. Managed services: add the provider's reserved memory (e.g. ElastiCache `reserved-memory-percent`).
5. **Compute required CPU**: peak ops/s ÷ measured ops/s per core for your command mix (benchmark with `redis-benchmark` or `memtier_benchmark` using real value sizes and pipeline depth). Add `io-threads` before adding shards when networking dominates.
6. **Pick topology**: one shard if dataset and ops fit comfortably (G.1 heuristic), else Cluster with the fewest shards that meet memory and CPU with ~30% headroom.
7. **Replicas**: 1 per primary for HA; more only if replica reads are measured to be needed. Caches that can be rebuilt quickly may run without replicas in non-critical tiers.
8. **Change gradually** (online scaling on managed services; for self-managed, add a replica of the new size, fail over, retire old).
9. **Re-check after 2 weeks** (H.1/H.2 signals).

### H.4 Idle detection, auto-suspend, pause and scale-to-zero

| Option | Supported? | Notes |
|---|---|---|
| Native pause/suspend | **No.** Redis/Valkey have no pause; a stopped instance has no data unless persisted. | Treat "suspend" as stop + persistence, or delete + rebuild for caches. |
| ElastiCache Serverless | Scales capacity with load; **no scale to zero** — a minimum metered data storage is billed (100 MB per cache for Valkey, 1 GB for Redis OSS/Memcached, per AWS pricing docs, as of 2026-12) plus ECPUs used. Optional **minimum** limits (pre-warming) are billed even when unused | Managed-service only |
| Redis Cloud Essentials (fixed small plans, including a free tier) | Low fixed cost for dev/test; free 30 MB Essentials database | Managed-service only |
| Node-based managed services (ElastiCache, MemoryDB, Memorystore, Azure) | No stop/start for most; delete with final snapshot and recreate from it | Managed-service only |
| Kubernetes dev environments | Scale StatefulSet to 0 outside working hours (data kept on the PVC if persistence is on) | External tool (OSS) |
| Idle detection | `INFO stats` `instantaneous_ops_per_sec` ≈ 0 and `total_commands_processed` flat; CloudWatch `GetTypeCmds`/`SetTypeCmds` ≈ 0 for N days | Use for finding forgotten dev/test instances |

### H.5 Autoscaling options and limits

| Service | What scales | How | Limits |
|---|---|---|---|
| ElastiCache Serverless | Memory and throughput automatically | Built in; optional **max data storage** and **max ECPU/s** limits as cost guardrails; optional minimums for pre-warming (billed) | Documented per-cache maximums: 5,000 GiB data, 15,000,000 ECPU/s (as of 2026-12) |
| ElastiCache node-based (cluster mode enabled) | Shards and/or replicas | Application Auto Scaling target tracking on `ElastiCachePrimaryEngineCPUUtilization` / `ElastiCacheReplicaEngineCPUUtilization` or `ElastiCacheDatabaseCapacityUsageCountedForEvictPercentage`; online resharding | Valkey 7.2+ or Redis OSS 6.0+; Large/XLarge/2XLarge node sizes only; not with Global Datastore, Outposts or Local Zones; not for cluster-mode-disabled; scaling takes minutes |
| MemoryDB | Shards/replicas, node type | Online, manual/API | Docs describe online resharding and vertical scaling; no auto scaling |
| Azure Managed Redis | Tier/size | Manual scale up/down via portal/PowerShell/CLI | Docs describe no automatic scaling; cannot move between Flash Optimized and other tiers |
| Memorystore for Valkey / Redis Cluster | Shard count, replica count | Manual, online: change shard count or node type | Docs describe no autoscaling |
| Redis Cloud Pro | Memory/throughput | Manual; plan changes | Autoscaling options ⚠️ VERIFY |
| Self-managed Cluster | Shards | `redis-cli --cluster add-node` + `rebalance`; K8s operators | You build the automation |

### H.6 Workload isolation

- **Separate instances (or clusters) per workload class**: cache vs durable store vs queues. Eviction policy, persistence and failover settings differ, and one noisy workload blocks the single thread for everyone.
- **Logical databases (`SELECT n`) do not isolate** CPU, memory or eviction; they are only namespaces (and unavailable in Redis Cluster).
- ACL key patterns isolate *access*, not resources.
- **Redis Software / Redis Cloud** host many databases on a shared cluster with per-database memory limits and shard placement (paid / managed).
- Client buffer limits and `maxmemory-clients` stop one client from consuming the dataset's memory.

### H.7 Query cost controls

| Control | Effect | Config |
|---|---|---|
| ACLs denying expensive/dangerous commands | Apps cannot run `KEYS`, `FLUSHALL`, `DEBUG`, `CONFIG`, `MONITOR` | `ACL SETUSER <app> -@dangerous` (+ add back specific commands if needed) |
| `busy-reply-threshold` | Lets admins kill runaway scripts | C.4 |
| `client-query-buffer-limit`, `proto-max-bulk-len` | Caps request size | C.3 |
| `client-output-buffer-limit`, `maxmemory-clients` | Caps reply buffering | C.13 |
| ElastiCache Serverless usage limits | Caps spend (max storage, max ECPU/s) | Console/API |
| Stream/list caps | `XADD … MAXLEN ~ n`, `LTRIM` | Application |

### H.8 Storage lifecycle

- **TTL everything that is derived** (cache entries, sessions, rate-limit windows, idempotency keys).
- Hash-field TTL (7.4+ Redis; Valkey 9.0+) for per-field expiry inside one hash (e.g. per-device tokens in `user:<id>:tokens`).
- **Streams**: cap with `MAXLEN`/`MINID` and move older events to Kafka/object storage if needed.
- **Archive cold data** out of RAM into the system of record or object storage; keep only hot keys.
- **RAM+SSD tiering** (E.9) for large mostly-cold datasets.
- Backups: RDB is already compressed (LZF); keep a retention policy (e.g. 7 daily + 4 weekly) and lifecycle old snapshots to cheaper storage classes.

### H.9 Network and egress cost notes

- Cross-AZ traffic between app and Redis is billed by most clouds; at high request rates it can rival the node cost. Co-locate clients with the primary (or with replicas for reads) — Valkey GLIDE and some managed services offer **AZ-affinity routing** for replica reads.
- Cross-region replication (Global Datastore, Active-Active, cross-region replicas) is billed as inter-region transfer.
- Big values multiply transfer cost: compress client-side and avoid fetching whole hashes when you need one field.
- Pipelining reduces packets, not bytes; client-side caching reduces both.

### H.10 Pricing models (no prices quoted)

| Service | Billing model |
|---|---|
| ElastiCache / MemoryDB node-based | Per node-hour by node type; reserved nodes (1/3 years) for discounts; MemoryDB also bills data written; snapshots beyond the free allowance billed per GB-month ⚠️ VERIFY on the current pricing page |
| ElastiCache Serverless | Per GB-hour of data stored + per ECPU consumed; Valkey priced lower than Redis OSS per AWS announcements |
| Azure Managed Redis | Per instance-hour by tier/size; reservations available ⚠️ VERIFY on the current pricing page |
| Memorystore | Per GB-hour (standalone) or per node/shard-hour (Cluster / Valkey); committed use discounts ⚠️ VERIFY on the current pricing page |
| Redis Cloud | Essentials: fixed monthly plans; Pro: per hour by shard/throughput, plus annual commitments |
| Redis Software | Subscription per shard/core ⚠️ VERIFY with Redis sales / current pricing page |
| Self-managed | VM/instance cost + storage + your operations time |

### H.11 Waste Hunt checklist

| # | Check | Command / query |
|---|---|---|
| 1 | Memory utilisation vs size | `redis-cli INFO memory \| grep -E '^(used_memory_human\|used_memory_peak_human\|maxmemory_human\|used_memory_dataset_perc\|mem_fragmentation_ratio):'` |
| 2 | Keys without TTL on cache instances | `redis-cli INFO keyspace` (compare `keys=` and `expires=`) |
| 3 | Biggest keys | `redis-cli --memkeys` / `redis-cli --bigkeys` |
| 4 | Cold keys (sample) | `redis-cli --scan --count 1000 \| head -2000 \| while read k; do echo "$(redis-cli OBJECT IDLETIME "$k") $k"; done \| sort -rn \| head -50` |
| 5 | Key prefixes by memory (sample) | `redis-cli --scan \| head -20000 \| awk -F: '{print $1}' \| sort \| uniq -c \| sort -rn \| head` then `MEMORY USAGE` on samples per prefix |
| 6 | Objects that missed compact encoding | `redis-cli OBJECT ENCODING <key>` on sampled hashes/zsets (`hashtable`/`skiplist` with few elements = thresholds too low or one long value) |
| 7 | Fragmentation | `INFO memory` → `mem_fragmentation_ratio` > 1.5 and `mem_fragmentation_bytes` large → `activedefrag yes` or `MEMORY PURGE` |
| 8 | Unused replicas | On each replica: `redis-cli INFO commandstats` (read calls ≈ 0) and `INFO clients` |
| 9 | Idle / forgotten instances | `redis-cli INFO stats \| grep -E 'instantaneous_ops_per_sec\|total_commands_processed'` twice, a day apart |
| 10 | Connection waste | `redis-cli INFO clients`; `CLIENT LIST` grouped by `addr`/`name` (D.8); huge pools per pod |
| 11 | Persistence doing work nobody needs | `CONFIG GET save`, `CONFIG GET appendonly` on rebuildable caches |
| 12 | Oversized replication backlog | `CONFIG GET repl-backlog-size` vs write rate × typical disconnect time |
| 13 | Unbounded streams/lists | `redis-cli --bigkeys` → stream/list entries; `XINFO STREAM <key>` length |
| 14 | Lua script cache growth | `INFO memory` → `used_memory_scripts_eval`, `number_of_cached_scripts` |
| 15 | Cross-AZ traffic | Cloud billing / flow logs: app subnets ↔ Redis subnets in different AZs |

**Official docs:** [Memory optimization](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/) · [INFO](https://redis.io/docs/latest/commands/info/) · [MEMORY STATS](https://redis.io/docs/latest/commands/memory-stats/) · [ElastiCache Serverless](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/WhatIs.corecomponents.html) · [ElastiCache auto scaling](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/AutoScaling.html) · [ElastiCache pricing](https://aws.amazon.com/elasticache/pricing/) · [Azure Managed Redis](https://learn.microsoft.com/azure/redis/overview) · [Memorystore for Valkey](https://cloud.google.com/memorystore/docs/valkey)

---

## I. Security & Access Management

> ⚠️ Danger: Redis exposed to the internet without authentication is routinely compromised within hours (data theft, ransom notes, cryptominers written via `CONFIG SET dir`/`dbfilename`). Keep `protected-mode yes`, bind to private interfaces only, and require authentication.

### I.1 Authentication methods

| Method | Label | Notes |
|---|---|---|
| `requirepass` (password for the `default` user) | Native | Legacy single-secret model; still common |
| **ACL users** (`ACL SETUSER`, `aclfile`) | Native (6.0+) | Named users with passwords (SHA-256 stored), command/key/channel permissions |
| TLS client certificates (`tls-auth-clients yes`) | Native (6.0+, TLS build) | mTLS; with `tls-auth-clients-user CN` the certificate CN authenticates as the ACL user of that name (**[Redis 8]** 8.6+, **[Valkey]** 9.0+; default `off`) |
| IAM authentication | Managed-service only | ElastiCache/MemoryDB (IAM tokens for ACL users), Memorystore (IAM for Cluster/Valkey), Azure Managed Redis / Azure Cache (Microsoft Entra ID) |
| LDAP / RBAC with external directory | Native (paid edition) in Redis Software (LDAP mapped to RBAC roles); **[Valkey]** `valkey-ldap` module (BSD-3, External tool (OSS); users must also exist as Valkey ACL users, which hold their permissions) | |

### I.2 Authorization (ACL)

ACL rules: `on`/`off`, `>password`, `+@category` / `-@category`, `+command` / `-command`, `~pattern` (keys, read+write), `%R~pattern` / `%W~pattern` (read-only / write-only keys, 7.0+), `&pattern` (Pub/Sub channels), `resetkeys`, `resetchannels`, selectors `(...)` (7.0+). See categories with `ACL CAT`; test with `ACL DRYRUN <user> <command> [args]` (7.0+).

**Least-privilege example (ACL file):**

```text
# /etc/redis/users.acl   (aclfile /etc/redis/users.acl in redis.conf)
user default off
user admin on #<sha256-of-admin-password> ~* &* +@all
user app-checkout on #<sha256-of-password> resetchannels ~cart:* ~session:* +@read +@write +@connection -@dangerous -@admin
user app-reporting on #<sha256-of-password> %R~report:* +@read +@connection -@dangerous
user repl on #<sha256-of-password> +psync +replconf +ping
user sentinel on #<sha256-of-password> allchannels +multi +slaveof +ping +exec +subscribe +config|rewrite +role +publish +info +client|setname +client|kill +script|kill
user exporter on #<sha256-of-password> +client +ping +info +config|get +cluster|info +slowlog +latency +memory +select +get +scan +xinfo +type +pfcount +strlen +llen +scard +zcard +hlen +xlen +eval
```

Generate the hash with `echo -n '<password>' | sha256sum`. Load and verify:

```bash
redis-cli ACL LOAD
redis-cli ACL LIST
redis-cli ACL DRYRUN app-checkout FLUSHALL         # expect: denied
redis-cli ACL LOG 10                               # denied attempts (auth failures, commands, keys)
redis-cli ACL WHOAMI
```

The `sentinel` rule follows the Sentinel docs' minimal-permission ACL example (`sentinel auth-user` / `sentinel auth-pass`; ACLs in Sentinel since 6.2). The `exporter` rule follows `redis_exporter` guidance ⚠️ VERIFY against your exporter version — required commands change between releases.

### I.3 Encryption in transit (TLS)

TLS is built in when compiled with `BUILD_TLS=yes` (official packages and images include it).

```conf
# redis.conf — TLS only
port 0
tls-port 6379
tls-cert-file /etc/redis/tls/redis.crt
tls-key-file  /etc/redis/tls/redis.key
tls-ca-cert-file /etc/redis/tls/ca.crt
tls-auth-clients optional          # 'yes' = require client certs (mTLS)
tls-protocols "TLSv1.2 TLSv1.3"
tls-replication yes
tls-cluster yes                    # cluster bus too, when cluster-enabled yes
tls-prefer-server-ciphers yes
```

```bash
redis-cli --tls --cacert /etc/redis/tls/ca.crt -h <host> -p 6379 --user <user> --askpass PING
```

Certificates can be rotated by `CONFIG SET tls-cert-file …` (the TLS context is reloaded) — test in staging first.

Managed: ElastiCache/MemoryDB in-transit encryption (MemoryDB always on), Azure (TLS port 6380 on Azure Cache; Managed Redis TLS by default, initial connection on port 10000, nodes on ports in the 85XX range — don't hardcode them), Memorystore in-transit encryption option, Redis Cloud TLS per database.

### I.4 Encryption at rest

- **Not native** in Redis OSS/Valkey: RDB/AOF files are plaintext. Use encrypted volumes (LUKS/dm-crypt, cloud disk encryption with KMS).
- Managed: ElastiCache/MemoryDB at-rest encryption with AWS KMS (customer-managed keys supported); Azure Managed Redis CMK on all tiers (Memory Optimized, Balanced, Compute Optimized, Flash Optimized); Memorystore for Redis / Redis Cluster CMEK (Memorystore for Valkey CMEK ⚠️ VERIFY); Redis Cloud encryption at rest by default.

### I.5 Secret management

- Store passwords in a secret manager (HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, GCP Secret Manager) and inject at runtime.
- HashiCorp Vault has a **Redis database secrets engine** that creates short-lived ACL users (`redis-database-plugin`: root credential rotation, dynamic and static roles defined with Redis ACL rules; no username customization).
- Use `--askpass` or `REDISCLI_AUTH` in scripts; never put `-a <password>` in shell history or cron lines.
- Rotate: ACL users can hold **two passwords** at once (`>new` added, later `<old` removed) for zero-downtime rotation.

### I.6 Network restrictions

- `bind` to private IPs; firewall (security groups, NSGs, VPC firewall rules) only from app subnets.
- `protected-mode yes`.
- Managed: ElastiCache/MemoryDB are VPC-only; Azure Private Endpoint / Private Link; Memorystore Private Service Connect / private IP; Redis Cloud VPC peering / AWS PrivateLink (Pro plans only, not Essentials).
- Never expose the cluster bus port (data port + 10000) or Sentinel port (26379) beyond the Redis network.

### I.7 Audit logging

| Capability | Status |
|---|---|
| Full audit log of commands | **Not available** in Redis OSS/Valkey. `MONITOR` is a debug stream, not an audit log (expensive, includes data). |
| Denied auth/command/key attempts | `ACL LOG` (in-memory, `acllog-max-len`) — Native |
| Connection auditing | Redis Software (paid): connection, authentication and command (CRUD) event auditing |
| Cloud control-plane audit | CloudTrail (ElastiCache/MemoryDB API calls), Azure Activity Log, GCP Cloud Audit Logs — Managed-service only |

### I.8 Masking, row- and column-level security

**Not applicable** natively: Redis has no rows/columns. The closest equivalents are ACL key patterns (`~tenant42:*`) for per-tenant isolation and `%R~`/`%W~` for read-only/write-only prefixes. Mask sensitive values in the application before writing, and enable `hide-user-data-from-log` (**[Valkey]**, default yes) so values do not appear in server logs.

### I.9 Backup encryption

RDB/AOF backups are unencrypted files: encrypt them before off-host storage (e.g. `age`/`gpg`, or server-side encryption with KMS on S3/GCS/Azure Blob). Managed snapshots are encrypted when at-rest encryption is enabled.

### I.10 Edition-gated security features

| Feature | OSS Redis / Valkey | Redis Software / Cloud | Managed (AWS/Azure/GCP) |
|---|---|---|---|
| ACLs | Yes | Yes (plus RBAC UI) | Yes (ElastiCache/MemoryDB user groups; Azure Cache for Redis "data access policies" — not on Enterprise/Enterprise Flash or Redis 4; Azure Managed Redis on Redis 8.2 has no custom data access policies) |
| TLS | Yes | Yes | Yes |
| At-rest encryption | Disk-level only | Yes | Yes |
| LDAP / SSO | No (Valkey: `valkey-ldap` module) | Yes | Entra ID / IAM |
| Audit | `ACL LOG` only | Connection, authentication and command auditing | Control-plane audit |

**Official docs:** [Security](https://redis.io/docs/latest/operate/oss_and_stack/management/security/) · [ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/) · [TLS](https://redis.io/docs/latest/operate/oss_and_stack/management/security/encryption/) · [ElastiCache IAM auth](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/auth-iam.html) · [Azure Managed Redis Entra ID](https://learn.microsoft.com/azure/redis/entra-for-authentication) · [Valkey ACL](https://valkey.io/topics/acl/)

---

## J. Monitoring & Observability

### J.1 Built-in sources

| Source | What it gives | Cost |
|---|---|---|
| `INFO [section]` | Sections: `server`, `clients`, `memory`, `persistence`, `stats`, `replication`, `cpu`, `commandstats`, `latencystats` (7.0+), `errorstats` (6.2+), `cluster`, `keyspace`, `modules`; `INFO everything` | Cheap; poll every 10–60 s |
| `SLOWLOG GET/LEN/RESET` | Commands slower than `slowlog-log-slower-than` | Cheap |
| **[Valkey]** `COMMANDLOG GET <n> slow\|large-request\|large-reply` (8.1+) | Slow, large-request and large-reply commands | Cheap |
| `LATENCY LATEST/HISTORY/DOCTOR/GRAPH`, `LATENCY HISTOGRAM` (7.0+) | Latency spikes by event; per-command histograms | Cheap once `latency-monitor-threshold` set |
| `MEMORY STATS/DOCTOR/USAGE` | Memory breakdown and advice | `USAGE` on huge keys can be slower (use `SAMPLES`) |
| `CLIENT LIST/INFO` | Per-connection state | O(clients) |
| `CLUSTER INFO/SHARDS/NODES`, `CLUSTER SLOT-STATS` | Cluster state, slot ownership, per-slot load | Cheap |
| `ROLE`, `INFO replication` | Role, offsets, lag | Cheap |
| `SENTINEL MASTERS/REPLICAS/SENTINELS` | Sentinel view | Cheap |
| `ACL LOG` | Auth/permission failures | Cheap |
| `MONITOR` | Every command in real time | **Expensive** — short debugging sessions only |
| Server log | Startup warnings (overcommit, THP), BGSAVE/AOF failures, replication, failovers | — |

### J.2 Key metrics and what "bad" looks like

| Metric (INFO field) | Meaning | Bad looks like |
|---|---|---|
| `used_memory` vs `maxmemory` | Dataset fill | > 90% on `noeviction`; constant at limit with high `evicted_keys` and falling hit ratio |
| `used_memory_rss` / host RAM | Real RAM use | > 85% of RAM (fork + OOM-kill risk) |
| `mem_fragmentation_ratio` | RSS / used_memory | > 1.5 with large `mem_fragmentation_bytes` (waste); < 1.0 means **swapping** |
| `evicted_keys` (rate) | Evictions | Rising on a store/queue (should be 0); spiking on a cache after deploys |
| `expired_keys`, `expired_stale_perc` | Expiry work | `expired_stale_perc` high and memory not dropping |
| `keyspace_hits` / `keyspace_misses` | Hit ratio | Below your baseline (cache-specific; many good caches run > 80–90%) |
| `connected_clients`, `rejected_connections`, `blocked_clients` | Connections | Near `maxclients`; any rejected; blocked unexpectedly high |
| `client_recent_max_output_buffer`, `mem_clients_normal` | Client buffers | Hundreds of MB (big replies or slow consumers) |
| `instantaneous_ops_per_sec` | Throughput | Sudden drop with steady traffic = blocking |
| `used_cpu_sys_main_thread` + `used_cpu_user_main_thread` (rate) | Main-thread CPU | > 80% of one core sustained |
| `latest_fork_usec` | Last fork duration | Hundreds of ms |
| `rdb_last_bgsave_status`, `aof_last_write_status`, `aof_last_bgrewrite_status` | Persistence health | `err` (with `stop-writes-on-bgsave-error yes` writes will fail) |
| `master_link_status` (replica), `master_last_io_seconds_ago` | Replication link | `down`; > `repl-ping-replica-period` × 2 |
| `master_repl_offset` − replica `offset` (from `INFO replication` `slaveN:` lines) | Replication lag (bytes) | Growing steadily |
| `sync_full`, `sync_partial_err` | Full resyncs | Increasing outside planned events (backlog too small or output buffer limits) |
| `cluster_state` (CLUSTER INFO) | Cluster health | `fail` |
| `errorstat_*` (INFO errorstats) | Error counts by type | `OOM`, `NOAUTH`, `WRONGPASS`, `MOVED` storms |
| `total_active_defrag_time`, `active_defrag_running` | Defrag | Running constantly with high CPU |

### J.3 Slow-command log, connections, replication, memory, cache, CPU

Covered by the tables above; the corresponding commands are in the Top 15 block (J.6).

### J.4 External integrations

| Tool | What | Label |
|---|---|---|
| **Prometheus `redis_exporter`** (oliver006/redis_exporter, MIT) | Exports INFO, commandstats, latency percentiles, slowlog, keyspace, cluster, Sentinel, streams, selected key sizes; metrics prefixed `redis_` (e.g. `redis_up`, `redis_memory_used_bytes`, `redis_memory_max_bytes`, `redis_connected_clients`, `redis_keyspace_hits_total`, `redis_keyspace_misses_total`, `redis_evicted_keys_total`, `redis_rejected_connections_total`, `redis_commands_duration_seconds_total`, `redis_connected_slave_lag_seconds`, `redis_master_link_up`). Works with Valkey. | External tool (OSS) |
| **Grafana dashboard 763** "Redis Dashboard for Prometheus Redis Exporter 1.x" | Official dashboard referenced by the exporter README; also `redis-mixin` alerts/dashboards in the exporter repo | External tool (OSS) |
| **OpenTelemetry Collector `redisreceiver`** (contrib) | Pulls INFO metrics into OTel pipelines | External tool (OSS) |
| Datadog Redis integration (`redisdb` check) | Metrics, slowlog, latency | External tool (commercial) |
| New Relic Redis on-host integration (`nri-redis`) | Metrics, inventory | External tool (commercial) |
| **Redis Insight** (GUI) | Browse keys, profiler, slowlog, memory analysis | External tool, free to use (SSPL-1.0 licence) |
| Amazon CloudWatch (ElastiCache/MemoryDB) | `EngineCPUUtilization`, `CPUUtilization`, `DatabaseMemoryUsagePercentage`, `CurrConnections`, `NewConnections`, `Evictions`, `CacheHits`, `CacheMisses`, `CacheHitRate`, `ReplicationLag`, `IsMaster`, `SwapUsage`, `FreeableMemory` | Managed-service only |
| Azure Monitor (Azure Cache / Azure Managed Redis) | Server load, used memory %, connected clients, cache hits/misses, errors | Managed-service only |
| Google Cloud Monitoring (Memorystore) | Memory usage ratio, CPU, connections, hit ratio, replication | Managed-service only |
| Redis Software / Redis Cloud | Built-in metrics and Prometheus/Grafana integration endpoints | Native (paid) / Managed |

### J.5 Example Prometheus alert rules

```yaml
groups:
- name: redis
  rules:
  - alert: RedisDown
    expr: redis_up == 0
    for: 1m
  - alert: RedisMemoryNearLimit
    expr: redis_memory_max_bytes > 0 and (redis_memory_used_bytes / redis_memory_max_bytes) > 0.90
    for: 10m
  - alert: RedisEvictionsOnStore           # label your non-cache instances role="store"
    expr: rate(redis_evicted_keys_total{role="store"}[5m]) > 0
    for: 5m
  - alert: RedisRejectedConnections
    expr: increase(redis_rejected_connections_total[5m]) > 0
  - alert: RedisReplicaLinkDown
    expr: redis_master_link_up == 0
    for: 2m
  - alert: RedisHitRatioLow
    expr: rate(redis_keyspace_hits_total[10m]) / (rate(redis_keyspace_hits_total[10m]) + rate(redis_keyspace_misses_total[10m])) < 0.8
    for: 30m
```

Thresholds are starting points; tune them to each instance's baseline.

### J.6 Top 15 monitoring commands

```bash
# 1. Overall health snapshot
redis-cli INFO server | grep -E 'redis_version|valkey_version|uptime_in_seconds|io_threads_active'
# 2. Memory picture
redis-cli INFO memory | grep -E '^(used_memory_human|used_memory_rss_human|used_memory_peak_human|maxmemory_human|maxmemory_policy|mem_fragmentation_ratio|mem_clients_normal):'
# 3. Hit ratio, evictions, expiries
redis-cli INFO stats | grep -E 'keyspace_hits|keyspace_misses|evicted_keys|expired_keys|expired_stale_perc'
# 4. Connections
redis-cli INFO clients
# 5. Rejected / evicted clients and buffer disconnects (7.4+ for the last two)
redis-cli INFO stats | grep -E 'rejected_connections|evicted_clients|buffer_limit_disconnections'
# 6. Throughput and main-thread CPU
redis-cli INFO stats | grep instantaneous_ops_per_sec; redis-cli INFO cpu
# 7. Hot commands by total time
redis-cli INFO commandstats | sed 's/cmdstat_//' | sort -t= -k3 -rn | head -15
# 8. Per-command latency percentiles (7.0+)
redis-cli INFO latencystats
# 9. Slow commands
redis-cli SLOWLOG GET 20
# 10. Latency events
redis-cli LATENCY LATEST; redis-cli LATENCY DOCTOR
# 11. Replication state and lag
redis-cli INFO replication
# 12. Persistence health
redis-cli INFO persistence | grep -E 'rdb_last_bgsave_status|aof_last_write_status|aof_last_bgrewrite_status|latest_fork_usec|rdb_changes_since_last_save'
# 13. Errors by type
redis-cli INFO errorstats
# 14. Cluster state
redis-cli CLUSTER INFO | grep -E 'cluster_state|cluster_slots_ok|cluster_known_nodes|cluster_size'
# 15. Biggest keys and memory doctor
redis-cli --bigkeys -i 0.01; redis-cli MEMORY DOCTOR
```

**Official docs:** [INFO](https://redis.io/docs/latest/commands/info/) · [Latency monitor](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/) · [redis_exporter](https://github.com/oliver006/redis_exporter) · [Grafana dashboard 763](https://grafana.com/grafana/dashboards/763-redis-dashboard-for-prometheus-redis-exporter-1-x/) · [OTel redisreceiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/redisreceiver) · [ElastiCache metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.Redis.html) · [Redis Insight](https://redis.io/docs/latest/develop/tools/insight/)

---

## K. Maintenance & Administration

### K.1 Backup and restore

See G.8 for commands. Operational rules:
- Take backups from a **replica** (`BGSAVE` there) to keep forks off the primary.
- Confirm completion before copying: poll `INFO persistence` until `rdb_bgsave_in_progress:0` and `rdb_last_bgsave_status:ok`, and `LASTSAVE` has advanced.
- Validate backups: `redis-check-rdb <file>` and a periodic **test restore** into a scratch instance (compare `DBSIZE` and sample keys).
- With AOF enabled, back up the whole `appendonlydir/` (base + incremental files + manifest) as a unit, or use the RDB.

```bash
#!/usr/bin/env bash
# backup-redis.sh — run against a replica
set -euo pipefail
H=<replica-host>; P=6379; OUT=/backup/redis-$(date +%F-%H%M).rdb
export REDISCLI_AUTH=<password>          # better: read from a secret file
before=$(redis-cli -h "$H" -p "$P" LASTSAVE)
redis-cli -h "$H" -p "$P" BGSAVE
until [ "$(redis-cli -h "$H" -p "$P" LASTSAVE)" != "$before" ]; do sleep 2; done
redis-cli -h "$H" -p "$P" INFO persistence | grep -q 'rdb_last_bgsave_status:ok'
redis-cli -h "$H" -p "$P" --rdb "$OUT"   # or copy dump.rdb from the host's dir
redis-check-rdb "$OUT"
```

### K.2 Migration tools

| Task | Tool / method | Label |
|---|---|---|
| Move to new hosts / bigger nodes | Add new node as replica (`REPLICAOF`), wait for sync, fail over (`FAILOVER` or Sentinel/Cluster failover) | Native |
| Self-managed → managed | ElastiCache **online migration** (replicates from self-managed Valkey or Redis OSS on EC2 into node-based ElastiCache; not for data-tiering nodes); Azure migration guides; RDB import into ElastiCache/Memorystore via S3/GCS | Managed-service only |
| Instance ↔ instance, cluster ↔ standalone, cross-cloud | **RedisShake** (MIT) — sync, scan or RDB-file modes | External tool (OSS) |
| Files/databases ↔ Redis | RIOT (archived) → RIOT-X | External tool |
| Key-level copy | `MIGRATE <host> <port> "" 0 <timeout> KEYS k1 k2 …`, `DUMP`/`RESTORE`, `redis-cli --cluster import <target> --cluster-from <source>` | Native |
| Redis → Valkey | From Redis ≤ 7.2: replicate (Valkey can be a replica of Redis 7.2) or load the RDB. From Redis 7.4+/8.x: RDB and replication formats may differ — use RedisShake scan/sync or application dual-writes; RDB/replication compatibility is not documented — test first ⚠️ VERIFY | Native / External |
| Redis Cluster resharding | `redis-cli --cluster reshard/rebalance`; atomic slot migration (G.4) | Native |

### K.3 "Schema" migration

Redis has no schema; the "schema" is your key naming and value format. Patterns:
- **Versioned keys**: `v2:user:<id>`; read v2, fall back to v1 and rewrite (lazy migration); drop v1 by TTL or a `SCAN`+`UNLINK` job.
- **Versioned values**: a `schema_version` field in hashes/JSON.
- **Query Engine indexes**: create the new index, point an alias at it (`FT.ALIASUPDATE <alias> <new-index>`), drop the old (`FT.DROPINDEX <old>` — without `DD` it keeps the documents). `FT.ALTER` can add fields to an existing index.

### K.4 Cleanup and archival

```bash
# Delete keys by pattern safely (SCAN + UNLINK in batches, never KEYS)
redis-cli --scan --pattern 'tmp:*' --count 1000 | xargs -r -n 500 redis-cli UNLINK

# Find keys without TTL under a prefix (sample)
redis-cli --scan --pattern 'cache:*' | head -10000 | while read -r k; do
  [ "$(redis-cli TTL "$k")" = "-1" ] && echo "$k"; done | head

# Trim a stream to ~7 days (IDs are ms timestamps)
redis-cli XTRIM events:orders MINID '~' $(( ($(date +%s) - 7*86400) * 1000 ))
```

In Cluster mode, run `--scan` per primary node (`redis-cli --cluster call <host>:<port> …` runs a command on all nodes; for scans, loop over `CLUSTER NODES` primaries).

### K.5 Compaction / defrag

- AOF: automatic via `auto-aof-rewrite-*`; manual `BGREWRITEAOF` during quiet periods.
- Memory: `activedefrag yes` (continuous), `MEMORY PURGE` after mass deletions.
- Index/statistics maintenance: **not applicable** for the core engine (no statistics or B-trees to rebuild).

### K.6 Health-check script

```bash
#!/usr/bin/env bash
# redis-health.sh <host> <port> — exit non-zero on problems
H=${1:-127.0.0.1}; P=${2:-6379}; rc=0
r() { redis-cli -h "$H" -p "$P" "$@"; }
[ "$(r PING)" = "PONG" ] || { echo "CRIT: no PONG"; exit 2; }
mem=$(r INFO memory)
used=$(echo "$mem" | awk -F: '/^used_memory:/{print $2}' | tr -d '\r')
max=$(echo "$mem" | awk -F: '/^maxmemory:/{print $2}' | tr -d '\r')
frag=$(echo "$mem" | awk -F: '/^mem_fragmentation_ratio:/{print $2}' | tr -d '\r')
if [ "$max" -gt 0 ] && [ $((used * 100 / max)) -ge 90 ]; then echo "WARN: memory ${used}/${max}"; rc=1; fi
awk -v f="$frag" 'BEGIN{exit !(f>1.5 || f<1.0)}' && { echo "WARN: fragmentation ratio $frag"; rc=1; }
pers=$(r INFO persistence)
echo "$pers" | grep -q 'rdb_last_bgsave_status:ok' || { echo "CRIT: last BGSAVE failed"; rc=2; }
echo "$pers" | grep -q 'aof_last_write_status:ok'  || { echo "CRIT: AOF write failing"; rc=2; }
repl=$(r INFO replication)
if echo "$repl" | grep -q 'role:slave'; then
  echo "$repl" | grep -q 'master_link_status:up' || { echo "CRIT: replica link down"; rc=2; }
fi
rej=$(r INFO stats | awk -F: '/^rejected_connections:/{print $2}' | tr -d '\r')
[ "${rej:-0}" -gt 0 ] && { echo "WARN: rejected_connections=$rej since restart/reset"; rc=1; }
if r INFO cluster | grep -q 'cluster_enabled:1'; then
  r CLUSTER INFO | grep -q 'cluster_state:ok' || { echo "CRIT: cluster_state not ok"; rc=2; }
fi
[ $rc -eq 0 ] && echo "OK"; exit $rc
```

(Set `REDISCLI_AUTH` in the environment; add `--tls --cacert <ca>` if needed.)

### K.7 Upgrades and patching

| Type | Path |
|---|---|
| Patch (8.x.y → 8.x.z) | Rolling: upgrade replicas, fail over, upgrade old primary. Read release notes' "upgrade urgency". |
| Minor/major (7.2 → 8.x; Valkey 8 → 9) | Same rolling approach (new-version replicas of an old-version primary are supported; the reverse is not). Check removed/renamed configs (e.g. `io-threads-do-reads` gone in Redis 8), changed defaults (lazyfree in Valkey 8), module changes (Redis 8 bundles JSON/Search/TS/Bloom — remove `loadmodule` lines for Redis Stack modules), and licence. |
| Sentinel deployments | Upgrade Sentinels one at a time, then replicas, then `SENTINEL FAILOVER <master-name>`, then the old primary. |
| Cluster | Per shard: upgrade replica → `CLUSTER FAILOVER` on it → upgrade old primary. |
| Managed | ElastiCache/MemoryDB engine upgrades (in-place, rolling, including Redis OSS → Valkey); Azure Managed Redis and Memorystore have maintenance windows/upgrade policies. |
| Rollback | Downgrading usually requires restoring from an older-format backup or replicating into old-version nodes — **test before upgrading**. |

### K.8 Replication health checks

```bash
redis-cli -h <primary> INFO replication      # connected_slaves, slaveN:ip,port,state=online,offset,lag
redis-cli -h <replica> INFO replication      # master_link_status:up, master_last_io_seconds_ago, master_sync_in_progress:0
redis-cli -h <primary> ROLE
redis-cli -p 26379 SENTINEL CKQUORUM <master-name>
redis-cli --cluster check <host>:<port>
```

Lag in bytes = primary `master_repl_offset` − replica `slave_repl_offset`.

### K.9 Maintenance schedule (sample)

| Frequency | Tasks |
|---|---|
| Daily | Check alerts/dashboards; backup from replica + `redis-check-rdb`; review `SLOWLOG`/`COMMANDLOG`; check `rejected_connections`, `evicted_keys`, `sync_full`; persistence status |
| Weekly | `--bigkeys`/`--memkeys` sample; fragmentation review; connection review by client name; ACL LOG review; cleanup jobs for orphaned prefixes; check streams/lists length |
| Monthly | Test restore; failover drill in staging (and quarterly in prod); patch to latest patch release; right-sizing review (H.1/H.2); certificate expiry check; review ACL users and rotate secrets |
| Quarterly | Upgrade planning (minor versions, EOL dates, licence check); DR drill; capacity forecast |

**Official docs:** [Persistence / backups](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) · [Upgrading](https://redis.io/docs/latest/operate/oss_and_stack/install/upgrade/) · [MIGRATE](https://redis.io/docs/latest/commands/migrate/) · [Cluster tutorial](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) · [RedisShake](https://github.com/tair-opensource/RedisShake) · [ElastiCache online migration](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/OnlineMigration.html) · [Valkey migration](https://valkey.io/topics/migration/)

---

## L. Extensions, Plugins & Ecosystem

Licences and maintenance status checked against GitHub on 2026-12-10 unless marked.

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| Redis Query Engine (RediSearch) | Module (bundled in Redis 8) | Secondary, full-text, numeric, tag, geo, vector indexes; aggregations | Included in Redis 8 builds with modules / official images; Redis Stack for 7.x | From Redis 8: RSALv2 / SSPLv1 / AGPLv3 (your choice); earlier versions RSALv2 / SSPLv1 | Redis 7.2 (Stack), 8.x | Redis Ltd. |
| RedisJSON | Module (bundled in Redis 8) | JSON documents with JSONPath | as above | as above | Redis 8.x, Stack 7.x | Redis Ltd. |
| RedisTimeSeries | Module (bundled in Redis 8) | Time-series with downsampling rules | as above | as above | Redis 8.x, Stack 7.x | Redis Ltd. |
| RedisBloom (probabilistic) | Module (bundled in Redis 8) | Bloom, Cuckoo, Count-Min, Top-K, t-digest | as above | as above | Redis 8.x, Stack 7.x | Redis Ltd. |
| Vector sets | Native data type (Redis 8.0+, beta at 8.0) | `VADD`/`VSIM` similarity search | Built in | Redis 8 tri-licence | Redis 8.x | Redis Ltd. |
| valkey-json | Module | JSON for Valkey (RedisJSON-compatible API) | `loadmodule <path>/libjson.so` or `valkey/valkey-bundle` image | BSD-3 | Valkey 8.0+ | Valkey project |
| valkey-bloom | Module | Bloom filters (RedisBloom-compatible `BF.*`) | `loadmodule` or bundle image | BSD-3 | Valkey 8.0+ | Valkey project |
| valkey-search | Module | Vector (and expanding) search for Valkey | `loadmodule` or bundle image | BSD-3 | Current releases need Valkey 9.1+; the 1.0.x line ships in the 8.1/9.0 bundles | Valkey project |
| valkey-ldap | Module | LDAP authentication for Valkey | RPM/DEB packages or build; `loadmodule` | BSD-3 | Valkey 7.2+ | Valkey project |
| valkey-bundle | Container image | Valkey + official modules preloaded | `docker run valkey/valkey-bundle:<tag>` | BSD-3 | Tags 8.1, 9.0, 9.1, 9.2, unstable; modules json, bloom, search, ldap | Valkey project |
| Jedis | Driver (Java) | Sync client with pools | Maven `redis.clients:jedis` | MIT | Redis/Valkey | Redis Ltd. |
| Lettuce | Driver (Java) | Async/reactive, multiplexed | Maven `io.lettuce:lettuce-core` | MIT | Redis/Valkey | Redis Ltd. |
| redis-py | Driver (Python) | Sync + asyncio client | `pip install redis` | MIT | Redis/Valkey | Redis Ltd. |
| node-redis | Driver (Node.js) | Promise-based client | `npm i redis` | MIT | Redis/Valkey | Redis Ltd. |
| ioredis | Driver (Node.js) | Client with auto-pipelining, Cluster/Sentinel | `npm i ioredis` | MIT | Redis/Valkey | Redis Ltd. (repo under `redis/`) |
| go-redis | Driver (Go) | Pooled client | `go get github.com/redis/go-redis/v9` | BSD-2 | Redis/Valkey | Redis Ltd. |
| rueidis | Driver (Go) | Auto-pipelining, client-side caching | `go get github.com/redis/rueidis` | Apache-2.0 | Redis/Valkey | Community (repo under `redis/`) |
| StackExchange.Redis | Driver (.NET) | Multiplexed client | NuGet `StackExchange.Redis` | MIT | Redis/Valkey | Stack Exchange / community |
| Valkey GLIDE | Driver (Java, Python, Node, Go) | Multiplexed client, AZ affinity | Package per language (`valkey-glide`) | Apache-2.0 | Valkey, Redis OSS | Valkey project (AWS + GCP contributors) |
| twemproxy | Proxy | Sharding proxy, connection reduction | Build from source / distro packages | Apache-2.0 | Subset of commands | Twitter (low activity since 2024) |
| Envoy `redis_proxy` | Proxy | L7 Redis proxy, routing, pooling | Envoy config | Apache-2.0 | Subset of commands | Envoy project |
| Redis Cluster Proxy | Proxy | Experimental cluster proxy | — | AGPL-3.0 | — | **Unmaintained** (no pushes since 2023) |
| redis_exporter | Monitoring | Prometheus metrics | Binary / Docker `oliver006/redis_exporter` | MIT | Redis 2.x–8.x, Valkey | Community |
| Redis Insight | GUI tool | Data browser, profiler, memory analysis | Desktop app / Docker | SSPL-1.0 | Redis (Valkey support ⚠️ VERIFY) | Redis Ltd. |
| redis-benchmark / valkey-benchmark | Benchmark | Built-in load generator (`--threads`, `-P` pipeline) | Ships with server | Same as server | — | Redis / Valkey |
| memtier_benchmark | Benchmark | Realistic multi-thread load generator | Build / packages / Docker | GPL-2.0 | Redis/Valkey/Memcached | Redis Ltd. |
| RedisShake | Migration | Sync/scan/RDB migration | Binary | MIT | Redis 2.8–8.12.x, Valkey 8.x–9.2.x | Alibaba Tair team |
| RIOT | Migration/ETL | File/DB ↔ Redis | — | Apache-2.0 | — | **Archived** (last release v4.3.0, 2025-04-01; successor RIOT-X, Business Source License) |
| redis-rdb-tools | RDB analysis | Parse RDB to JSON/memory report | `pip install rdbtools` | MIT | Last release 2020; RDB v11+ (Redis 7.x) support not documented | Community, low activity |
| Bitnami Helm charts | K8s | Redis/Sentinel and Cluster charts | `helm install … bitnami/redis` | Apache-2.0 (charts) | — | Broadcom/Bitnami; Debian images moved to `bitnamilegacy`, new images are Bitnami Secure Images (B.6) |
| OT-Container-Kit redis-operator | K8s operator | Standalone/Sentinel/Cluster CRDs | Helm | Apache-2.0 | Redis (Valkey support on the roadmap, not released as of v0.28.0) | Community |
| Redis Enterprise Operator | K8s operator | Redis Software on K8s | Helm/OLM | Commercial | Redis Software | Redis Ltd. |
| valkey-helm | K8s chart | Valkey deployment | Helm | BSD-3 | Valkey | Valkey project |
| **Redis-compatible alternatives** | Server | KeyDB (multithreaded fork, BSD-3; last repository push Oct 2026), Dragonfly (multithreaded; Dragonfly Source-Available License, not OSI open source), Microsoft Garnet (MIT) | — | as noted | Subset/variants of Redis API | Various |

**Official docs:** [Redis 8 data types](https://redis.io/docs/latest/develop/data-types/) · [Redis client libraries](https://redis.io/docs/latest/develop/clients/) · [Valkey modules](https://valkey.io/topics/modules-intro/) · [valkey-bundle](https://hub.docker.com/r/valkey/valkey-bundle) · [Valkey GLIDE](https://github.com/valkey-io/valkey-glide) · [Envoy redis proxy](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/other_protocols/redis) · [memtier_benchmark](https://github.com/redis/memtier_benchmark)

---

## M. Workload Profiles (Production-Ready Configurations)

> These are **starting points to be validated with load testing** (`memtier_benchmark` or `redis-benchmark` with your real key sizes, value sizes, command mix and pipeline depth), not optimal values. Each profile shows only the directives that differ from defaults or matter for the role. Fill every `<placeholder>`.

### M.1 Local development

**Assumptions:** laptop or dev container; 1–2 vCPU for Redis; 16 GB host RAM; local SSD; < 1 GB data; 1–10 connections.

```conf
# redis.conf — local dev
bind 127.0.0.1 -::1
protected-mode yes
port 6379
maxmemory 512mb
maxmemory-policy allkeys-lru        # behave like a cache; change to match prod role when testing behaviour
save ""                             # no persistence: restarts start clean
appendonly no
loglevel notice
slowlog-log-slower-than 1000        # catch slow patterns early (1 ms)
latency-monitor-threshold 10
```

**Why:** fast restarts, no disk writes, small memory cap so memory-hungry code shows up early. Low slowlog threshold teaches developers about O(N) commands before production does.
**Trade-offs:** no durability; behaviour under eviction may differ from prod if prod is `noeviction`.

### M.2 Small production

**Assumptions:** cache + sessions for one application; primary + 1 replica + 3 Sentinels (Sentinels can co-locate with app hosts); each Redis node 2 vCPU, 4 GB RAM, SSD; ~1.5 GB data; ≤ 500 connections.

```conf
# primary (replica identical plus replicaof/masterauth/masteruser)
bind <private-ip>
protected-mode yes
aclfile /etc/redis/users.acl
tls-port 6379
port 0
tls-cert-file /etc/redis/tls/redis.crt
tls-key-file /etc/redis/tls/redis.key
tls-ca-cert-file /etc/redis/tls/ca.crt
tls-auth-clients optional
tls-replication yes

maxmemory 2500mb                    # ~60% of 4 GB: room for fork COW, buffers, fragmentation
maxmemory-policy volatile-lru       # sessions + cache keys all carry TTLs; keys without TTL are never evicted
maxclients 2000
timeout 600
tcp-keepalive 60

save 3600 1 300 100                 # periodic snapshot; sessions survive a restart (minutes of loss acceptable)
appendonly no
stop-writes-on-bgsave-error yes

lazyfree-lazy-eviction yes
lazyfree-lazy-expire yes
lazyfree-lazy-user-del yes
repl-backlog-size 64mb
client-output-buffer-limit replica 256mb 64mb 60
maxmemory-clients 5%
slowlog-log-slower-than 10000
slowlog-max-len 512
latency-monitor-threshold 100
```

**What changed vs dev, and why:** authentication + TLS (production data), explicit memory with headroom, HA via Sentinel, RDB snapshots so sessions survive restarts, lazyfree to avoid big-delete stalls, client buffer guardrails, monitoring thresholds.
**Trade-offs:** `volatile-lru` gives write errors (`OOM`) if keys without TTL fill memory — enforce TTLs in code. RDB-only means a crash loses up to the snapshot interval.

### M.3 Medium production

**Assumptions:** several services; Redis Cluster with 3 primaries + 3 replicas across 3 AZs; each node 4 vCPU, 16 GB RAM, SSD; ~25 GB data total (~8 GB per shard); 2,000–5,000 connections per node; 50–150k ops/s total.

```conf
# every cluster node
cluster-enabled yes
cluster-config-file nodes-6379.conf
cluster-node-timeout 10000
cluster-require-full-coverage no      # serve the healthy slots if one shard is down (cache-like workloads)
cluster-preferred-endpoint-type ip
# (TLS/ACL as in M.2, plus) tls-cluster yes

maxmemory 10gb                        # ~62% of 16 GB
maxmemory-policy allkeys-lfu
maxmemory-samples 10
maxclients 10000
timeout 900
tcp-keepalive 60
tcp-backlog 1024                      # with net.core.somaxconn >= 1024

io-threads 2                          # 4 vCPU: main + 1 extra I/O thread; measure before raising

save ""                               # primaries do not fork for snapshots
appendonly no
# replicas only (CONFIG SET on replicas, or separate file):
# save 3600 1 300 100

lazyfree-lazy-eviction yes
lazyfree-lazy-expire yes
lazyfree-lazy-server-del yes
lazyfree-lazy-user-del yes
lazyfree-lazy-user-flush yes
replica-lazy-flush yes

repl-backlog-size 256mb
repl-diskless-sync yes
client-output-buffer-limit replica 512mb 128mb 60
maxmemory-clients 5%
activedefrag yes
slowlog-max-len 1024
latency-monitor-threshold 50
```

**What changed vs small, and why:** sharding for capacity and write scaling; `allkeys-lfu` for skewed traffic across many services; snapshots moved to replicas so primaries never fork; larger replication backlog and replica buffers because full resyncs on 8 GB shards are expensive; I/O threads start helping at this connection count; active defrag for long-running mixed workloads.
**Trade-offs:** cluster requires cluster-aware clients and hash-tag key design; `cluster-require-full-coverage no` exposes partial data during a shard outage; persistence only on replicas means a simultaneous loss of a primary and its replica loses that shard's recent data.

### M.4 High-throughput

**Assumptions:** latency-sensitive, very high request rate (≥ 500k ops/s total), small values (< 1 KB); 6–12 shards; each node 8–16 vCPU, 32–64 GB RAM, NVMe, enhanced networking; clients use pipelining or auto-pipelining; 10,000+ connections per node.

```conf
cluster-enabled yes
cluster-node-timeout 5000             # faster failover; requires a stable network
maxmemory 20gb                        # keep shards small: fast forks/full syncs, more parallelism
maxmemory-policy allkeys-lfu
maxclients 50000                      # with LimitNOFILE >= 50032
tcp-backlog 4096                      # with net.core.somaxconn >= 4096
tcp-keepalive 60
timeout 0                             # pooled long-lived connections; leaks handled client-side

io-threads 6                          # 8 vCPU guidance from the sample config is 6–7; leave cores for OS/IRQ
# [Valkey] prefetch-batch-max-size 16 (default) — measure if changing

save ""
appendonly no
hz 10
dynamic-hz yes

lazyfree-lazy-eviction yes
lazyfree-lazy-expire yes
lazyfree-lazy-server-del yes
lazyfree-lazy-user-del yes
lazyfree-lazy-user-flush yes
replica-lazy-flush yes

client-output-buffer-limit normal 64mb 16mb 30   # high-throughput apps should never fetch huge replies
client-query-buffer-limit 64mb
maxmemory-clients 10%
repl-backlog-size 512mb
client-output-buffer-limit replica 1gb 256mb 120
latency-tracking yes
latency-monitor-threshold 20
```

**Host:** `vm.overcommit_memory=1`, THP `never`, IRQ affinity / RPS spread across cores not used by Redis, clients in the same AZ.

**What changed vs medium, and why:** more I/O threads because socket work dominates at this rate; tighter output buffers because one slow consumer can eat GBs at high ops; shorter node timeout for faster failover; persistence off everywhere (data is reproducible or durability is handled elsewhere); bigger backlog to survive brief replica disconnects without full syncs.
**Trade-offs:** no persistence → full data loss if a shard and its replicas all fail; aggressive timeouts → more false failovers on noisy networks; `timeout 0` relies on clients to not leak.

### M.5 Read-heavy

**Assumptions:** 90%+ reads (product catalog, feature flags, profile lookups); data changes slowly; 2 replicas per primary; clients read from replicas (staleness of a few ms–seconds acceptable); server-assisted client-side caching for the hottest keys.

```conf
# primary
maxmemory 10gb
maxmemory-policy allkeys-lfu
repl-backlog-size 256mb
repl-diskless-sync yes
repl-diskless-sync-max-replicas 2      # start full sync as soon as both replicas are waiting
tracking-table-max-keys 1000000        # default; size for CLIENT TRACKING default mode
io-threads 4                           # many read clients → socket work dominates

# replicas
replica-read-only yes
replica-serve-stale-data yes           # keep serving reads during resync (prefer 'no' if staleness is dangerous)
repl-diskless-load swapdb              # replica keeps serving old data while loading new
replica-priority 100
```

Client side: route reads to replicas (Lettuce `ReadFrom.REPLICA_PREFERRED`, redis-py `read_from_replicas=True`, go-redis `ReadOnly: true` for ClusterClient, GLIDE AZ affinity); enable client-side caching with `BCAST PREFIX` for flags/config.

**What changed vs medium, and why:** extra replica per shard to spread reads; `swapdb` diskless load so replicas keep answering during resyncs; client-side caching removes network round trips for the hottest keys.
**Trade-offs:** each replica costs full RAM; replica reads are eventually consistent (read-your-writes breaks unless you read from the primary after writing); `swapdb` needs RAM for two copies during load.

### M.6 Write-heavy

**Assumptions:** counters, streams, queues, session writes; 50%+ writes; data must survive restarts; each node 8 vCPU, 32 GB, NVMe; AOF on.

```conf
maxmemory 14gb                         # ~45% of RAM: heavy writes during fork → large COW
maxmemory-policy noeviction            # data store: fail writes rather than silently drop data
appendonly yes
appendfsync everysec
aof-use-rdb-preamble yes
auto-aof-rewrite-percentage 100
auto-aof-rewrite-min-size 4gb          # fewer rewrites (each forks)
no-appendfsync-on-rewrite no           # keep durability during rewrites (accept some latency)
aof-timestamp-enabled yes              # enables redis-check-aof --truncate-to-timestamp
save ""                                # AOF is the durability path; RDB preamble covers fast restarts
min-replicas-to-write 1
min-replicas-max-lag 10
repl-backlog-size 1gb                  # write rate × tolerated disconnect × 2
client-output-buffer-limit replica 2gb 512mb 120
# [Valkey] dual-channel-replication-enabled yes   # test: reduces primary buffer growth during full sync
lazyfree-lazy-server-del yes
lazyfree-lazy-user-del yes
stream-node-max-bytes 4096
io-threads 4
```

Application: batch writes (`pipeline`, variadic commands), cap streams (`XADD … MAXLEN ~ <n>`), avoid read-modify-write round trips (use `INCRBY`, `HINCRBY`, Lua/Functions).

**What changed vs medium, and why:** durability on (AOF `everysec`), `noeviction` because this is a store, lower `maxmemory` ratio to absorb COW during rewrites, `min-replicas-to-write` to limit the async-loss window, very large backlog and replica buffers because the replication stream is big.
**Trade-offs:** AOF costs disk bandwidth and some latency (fsync stalls on slow disks); `noeviction` returns errors at the limit (alert on memory at 80–90%); `min-replicas-to-write` refuses writes if replicas are unhealthy. If acknowledged writes must survive failover, consider **Amazon MemoryDB** or a different system of record.

### M.7 Analytics

**Not a fit as an analytics engine.** Redis keeps everything in RAM, scans are O(N) on a single thread, and there is no columnar storage, vectorised execution or SQL planner. Use a warehouse/OLAP engine (BigQuery, Snowflake, ClickHouse, DuckDB) for analytics.

The **right role for Redis in analytics** is the **serving layer** for precomputed results: a streaming or batch job writes aggregates (counters, top-N leaderboards in sorted sets, HyperLogLog unique counts, time-series with downsampling rules), and dashboards/APIs read them in < 1 ms. For moderate ad-hoc filtering/aggregation over hashes/JSON, the Query Engine (`FT.AGGREGATE`) works, but size it like any other in-memory workload.

```conf
# serving layer for precomputed analytics (rebuildable from the warehouse)
maxmemory 8gb
maxmemory-policy volatile-ttl          # every result key carries a TTL aligned with its refresh cycle
save ""
appendonly no
hash-max-listpack-entries 1024         # many small per-dimension hashes → keep compact (measure MEMORY USAGE)
zset-max-listpack-entries 256
io-threads 2
```

Write path: the batch job writes to new keys (e.g. `agg:v<run-id>:…`) and swaps a pointer key (`SET agg:current v<run-id>`) when complete, so readers never see half-written results; old versions expire by TTL.

**Trade-offs:** if Redis is lost, results are rebuilt from the warehouse (RTO = rebuild time); memory must hold every served aggregate.

**Official docs:** [Benchmarks / redis-benchmark](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/benchmarks/) · [memtier_benchmark](https://github.com/redis/memtier_benchmark) · [Administration tips](https://redis.io/docs/latest/operate/oss_and_stack/management/admin/) · [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) · [Client-side caching](https://redis.io/docs/latest/develop/reference/client-side-caching/)

---

## N. Troubleshooting & Anti-Patterns

Format: **Symptom → Diagnose → Root causes → Fix → Prevent.**

### N.1 Connection exhaustion

- **Symptom:** clients get `ERR max number of clients reached`; connection timeouts; `rejected_connections` rising.
- **Diagnose:** `INFO clients` (`connected_clients` vs `maxclients`); `CLIENT LIST` grouped by `addr`/`name` (D.8); `ulimit -n` of the redis process (`cat /proc/$(pidof redis-server)/limits`); server log line "You requested maxclients of … Redis can't set maximum open files".
- **Root causes:** client created per request; pool sizes × instances × shards too large (go-redis default `10 × GOMAXPROCS`); fd limit lowering `maxclients`; reconnect storm after failover.
- **Fix:** kill the worst offenders (`CLIENT KILL ADDR <ip:port>` / `USER <user>`); raise `maxclients` and `LimitNOFILE` as a stop-gap; fix client reuse.
- **Prevent:** one client per process; explicit pool caps (D.9); alerts at 70% of `maxclients`; jittered reconnect back-off in clients.

### N.2 High CPU

- **Symptom:** main-thread CPU ≈ 100%; latency up; ops/s flat.
- **Diagnose:** `INFO cpu` (main-thread counters), `INFO commandstats` (top `usec`), `SLOWLOG GET`, `LATENCY LATEST`, `INFO stats` (`expired_keys`, `evicted_keys` rates), `top -H -p $(pidof redis-server)` to see which thread is hot.
- **Root causes:** O(N) commands on big keys; Lua doing heavy work; massive eviction or expiry churn; many tiny unpipelined requests (syscall-bound); TLS handshakes from connection churn; `MONITOR` left running; active defrag at max effort.
- **Fix:** replace O(N) commands (F.1); pipeline; enable `io-threads` if the hot part is socket I/O; reduce churn (TTL jitter, more memory if eviction-bound); stop `MONITOR`.
- **Prevent:** ACL-deny `KEYS`/`MONITOR` for apps; slowlog review; load-test with realistic sizes.

### N.3 High memory / OOM

- **Symptom:** `OOM command not allowed when used memory > 'maxmemory'`; or the process is OOM-killed by the OS; or swapping.
- **Diagnose:** `INFO memory` (`used_memory`, `used_memory_rss`, `mem_fragmentation_ratio`, `mem_clients_normal`, `mem_replication_backlog`), `MEMORY DOCTOR`, `MEMORY STATS`, `redis-cli --memkeys`, `INFO keyspace` (`expires` vs `keys`), `dmesg | grep -i -E 'killed process|oom'`.
- **Root causes:** missing TTLs; unbounded lists/streams/sets; big client output buffers (slow Pub/Sub subscribers, huge `HGETALL`/`LRANGE` replies); fork COW during BGSAVE/rewrite; fragmentation; `maxmemory` unset or too close to RAM.
- **Fix:** delete/expire waste (`SCAN`+`UNLINK`); trim collections; set `client-output-buffer-limit`/`maxmemory-clients`; `activedefrag yes`/`MEMORY PURGE`; set `maxmemory` with headroom; move persistence to replicas.
- **Prevent:** TTL policy in code review; caps on collections; memory alerts at 80–90%; capacity reviews (H).

### N.4 Disk saturation

- **Symptom:** "Asynchronous AOF fsync is taking too long (disk is busy?)" in the log; write latency spikes; `aof_delayed_fsync` increasing in `INFO persistence`.
- **Diagnose:** `iostat -x 1` on the data volume; `INFO persistence` (`aof_rewrite_in_progress`, `rdb_bgsave_in_progress`, `aof_delayed_fsync`); `LATENCY LATEST` (`aof-*` events).
- **Root causes:** AOF on slow network disks; BGSAVE and AOF rewrite competing with `fsync`; other processes on the same disk; `appendfsync always`.
- **Fix:** move data dir to local SSD/NVMe or provisioned-IOPS volume; schedule BGSAVE on replicas; raise `auto-aof-rewrite-min-size`; consider `no-appendfsync-on-rewrite yes` only if you accept the loss window.
- **Prevent:** separate volume for Redis; I/O metrics alerts; persistence matched to role.

### N.5 Slow "queries" (slow commands)

- **Symptom:** p99 latency spikes; slowlog filling.
- **Diagnose:** `SLOWLOG GET 50`; `INFO commandstats`; `INFO latencystats`; `--bigkeys`; **[Valkey]** `COMMANDLOG GET 50 large-reply`.
- **Root causes:** big keys + O(N) commands; `KEYS`; `SORT`; big `DEL` (sync free); long scripts; `SMEMBERS` on million-member sets.
- **Fix:** split big keys; paginate with `*SCAN`; `UNLINK`; precompute; move heavy reads to replicas.
- **Prevent:** max collection size limits in code; slowlog alerting; command allow-lists via ACL.

### N.6 Lock contention (blocking)

Redis has no locks; contention appears as **head-of-line blocking** behind a slow command or script.
- **Symptom:** all clients slow at the same moment; `BUSY Redis is busy running a script`.
- **Diagnose:** `SLOWLOG GET`; `LATENCY LATEST` (`command`, `fast-command` events); `INFO stats` → `blocked_clients`; check for `SCRIPT`/`FUNCTION` usage in `commandstats`.
- **Root causes:** long Lua/Functions; big deletes; `FLUSHALL` sync; app-level distributed locks held too long (that is contention in the *app*, visible as many `SET NX` retries).
- **Fix:** `SCRIPT KILL` / `FUNCTION KILL` (works only if the script has not written; otherwise `SHUTDOWN NOSAVE` is the last resort); async deletes; shorter lock TTLs with fencing.
- **Prevent:** script time budgets; `busy-reply-threshold` alerts; code review of scripts.

### N.7 Replication lag / full-sync loop

- **Symptom:** replicas serving stale data; `master_link_status:down`; log shows repeated "Full resync" or "Client … scheduled to be closed ASAP for overcoming of output buffer limits".
- **Diagnose:** `INFO replication` on both sides (offsets, `lag`); `INFO stats` (`sync_full`, `sync_partial_err`); primary log; network throughput between nodes.
- **Root causes:** `repl-backlog-size` too small (partial sync impossible after short disconnects); `client-output-buffer-limit replica` too small for writes during the RDB transfer → disconnect → restart full sync (loop); slow network/disk; huge dataset per shard.
- **Fix:** raise backlog (`write_bytes/s × disconnect_s × 2`); raise replica output buffer limits; enable diskless sync; **[Valkey]** dual-channel replication; reduce shard size.
- **Prevent:** alert on `sync_full` increments; size backlog from measured write rate; keep shards small.

### N.8 Cache misses

- **Symptom:** hit ratio drops; database behind the cache overloaded.
- **Diagnose:** `keyspace_hits/misses`; `evicted_keys` rate; `expired_keys` rate; deploy timeline (key format changes); `INFO keyspace`.
- **Root causes:** memory too small (eviction); TTLs too short or synchronized (mass expiry); key naming changed by a deploy; cold start after failover/restart; wrong eviction policy (LRU vs LFU for skewed traffic).
- **Fix:** more memory or less waste (H.3); TTL jitter; `allkeys-lfu`; warm the cache after deploys; stampede protection (E.10).
- **Prevent:** dashboards for hit ratio per instance; key-version strategy; load tests with eviction.

### N.9 Connection leaks

- **Symptom:** `connected_clients` grows steadily; many clients with large `idle=` in `CLIENT LIST`.
- **Diagnose:** `CLIENT LIST` sorted by `idle`, grouped by `name`/`addr`; compare to deploy history.
- **Root causes:** connections not returned to pool (exceptions skipping `close()`/`returnResource`); clients created per request; Pub/Sub connections never unsubscribed; serverless functions creating clients per invocation.
- **Fix:** fix code paths (try-with-resources / context managers); set `timeout` server-side (with pool validation client-side); kill idle clients.
- **Prevent:** client names; alerts on connection growth; create clients outside function handlers in serverless.

### N.10 Excessive indexing

Applies to **app-maintained index structures** (extra sets/zsets per attribute) and **Query Engine indexes**.
- **Symptom:** memory dominated by index keys; write latency rises; `FT.INFO` shows large index memory.
- **Diagnose:** `--memkeys` by prefix; `FT.INFO <index>` (memory, number of docs, indexing failures); `FT._LIST`.
- **Root causes:** indexing every field "just in case"; `TEXT` fields where `TAG` would do; sortable fields not needed; multiple indexes over the same prefix.
- **Fix:** drop unused indexes (`FT.DROPINDEX <idx>`); use `TAG`/`NUMERIC` instead of `TEXT` when exact-match; remove `SORTABLE` where unused; consolidate app-level indexes.
- **Prevent:** index review in design; measure memory per index in staging.

### N.11 Poor partitioning (hot slots, big keys)

- **Symptom:** one cluster node at 100% CPU or memory while others idle.
- **Diagnose:** per-node `INFO` (`redis-cli --cluster call <host>:<port> INFO stats`), `CLUSTER SLOT-STATS ORDERBY cpu-usec LIMIT 10` (Valkey 8.0+ / Redis 8.2+; metrics `key-count`, `cpu-usec`, `network-bytes-in`, `network-bytes-out`, plus `memory-bytes` in recent Redis 8; non-key-count metrics need `cluster-slot-stats-enabled yes`), `CLUSTER COUNTKEYSINSLOT`, `--bigkeys` per node, `--hotkeys` (LFU).
- **Root causes:** over-broad hash tags (`{tenant}` for a huge tenant); single giant keys; one hot key (global counter).
- **Fix:** split keys (`counter:{n}` shards summed on read); narrower hash tags; move slots (`--cluster reshard`) for uneven but splittable load; client-side caching for a hot read key.
- **Prevent:** key-design review; per-slot metrics; caps on collection sizes.

### N.12 Unnecessary background jobs

- **Symptom:** periodic latency spikes; CPU/disk usage with no traffic change.
- **Diagnose:** `LATENCY LATEST` (`fork`, `aof-rewrite`, `expire-cycle`, `active-defrag-cycle` events), `INFO persistence`, `CONFIG GET save`, `CONFIG GET notify-keyspace-events`, `CLIENT LIST` for `cmd=monitor`.
- **Root causes:** RDB snapshots on a pure cache; frequent AOF rewrites from a low `auto-aof-rewrite-min-size`; keyspace notifications enabled for all classes (`KEA`) with no consumers; `MONITOR` sessions; high `hz` set long ago.
- **Fix:** `CONFIG SET save ""` on caches; raise rewrite min size; narrow `notify-keyspace-events`; kill monitors; return `hz` to 10.
- **Prevent:** config drift checks (`CONFIG GET` vs baseline) in CI or monitoring.

### N.13 Redis-specific: `MISCONF` errors (writes refused)

- **Symptom:** `MISCONF Redis is configured to save RDB snapshots, but it's currently unable to persist to disk`.
- **Diagnose:** `INFO persistence` (`rdb_last_bgsave_status:err`); server log (fork failed: "Cannot allocate memory", or disk full/permissions).
- **Root causes:** `vm.overcommit_memory=0` and fork refused; disk full; `dir` permissions; read-only filesystem.
- **Fix:** `sysctl vm.overcommit_memory=1`; free disk; fix permissions; then `BGSAVE`. Only as a conscious emergency choice: `CONFIG SET stop-writes-on-bgsave-error no`.
- **Prevent:** disk alerts; overcommit set by config management; persistence status alert.

### N.14 Redis-specific: latency spikes from fork / THP / swap

- **Symptom:** periodic 100 ms–seconds pauses aligned with BGSAVE/AOF rewrite or random under memory pressure.
- **Diagnose:** `INFO stats` `latest_fork_usec`; `LATENCY HISTORY fork`; `cat /sys/kernel/mm/transparent_hugepage/enabled`; `grep VmSwap /proc/$(pidof redis-server)/status`; `redis-cli --intrinsic-latency 60`.
- **Root causes:** large RSS (slow page-table copy); THP enabled; swapping; noisy neighbour VMs.
- **Fix:** disable THP, avoid swap, persist from replicas, shard to smaller instances, move to dedicated/bare-metal or better instance types.
- **Prevent:** keep shard size moderate (G.1); host baseline checks at provisioning.

### N.15 Redis-specific: `CROSSSLOT` / `MOVED` storms in Cluster

- **Symptom:** `CROSSSLOT Keys in request don't hash to the same slot`; many `MOVED`/`ASK` errors; client latency high after resharding.
- **Diagnose:** `INFO errorstats` (`errorstat_CROSSSLOT`, `errorstat_MOVED`); client logs; check client is cluster-aware and refreshes topology.
- **Root causes:** multi-key ops without hash tags; non-cluster client against a cluster; client not refreshing slot map (e.g. Lettuce without topology refresh).
- **Fix:** add hash tags; use cluster clients (`JedisCluster`, Lettuce `RedisClusterClient` with adaptive refresh, `RedisCluster` in redis-py, go-redis `ClusterClient`); split multi-key calls per slot.
- **Prevent:** test against a real cluster in CI; lint key patterns.

### N.16 Redis-specific: cache stampede after restart or mass expiry

- **Symptom:** database overloaded right after a Redis failover/restart or at a fixed time each hour.
- **Diagnose:** `expired_keys` spikes; DB query rate spikes aligned with Redis events; TTL distribution sample (`TTL` on sampled keys).
- **Root causes:** identical TTLs; empty cache after failover with no persistence; many clients recomputing the same key.
- **Fix:** TTL jitter; single-flight locks (`SET NX PX`); serve-stale; pre-warm.
- **Prevent:** stampede protection in the shared cache library; replicas so failover keeps a warm copy.

### N.17 Anti-patterns summary

| Anti-pattern | Why it hurts | Instead |
|---|---|---|
| `KEYS *` in production | Blocks the server O(N) | `SCAN` |
| No `maxmemory` | OS OOM-kill, swap | Explicit `maxmemory` + policy |
| Cache keys without TTL | Memory leak | TTL by default in the cache library |
| Client per request | Connection storms, CPU on handshakes | Shared client/pool |
| Redis as the only copy of critical data without AOF/replicas | Data loss | AOF + replicas, or MemoryDB, or a durable DB as source of truth |
| Huge values (> ~1 MB) or huge collections | Blocks, network spikes, uneven shards | Split, compress, or store blobs in object storage |
| Using `SELECT` DBs for isolation | No isolation, not cluster-compatible | Separate instances / key prefixes + ACL |
| Pub/Sub for durable messaging | Messages lost when no subscriber | Streams with consumer groups |
| `rename-command` for security | Fragile; breaks tooling | ACLs |
| `appendfsync always` without measurement | Throughput collapse on many disks | `everysec`, or MemoryDB for durability |

**Official docs:** [Latency troubleshooting](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/) · [Memory optimization](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/) · [Administration](https://redis.io/docs/latest/operate/oss_and_stack/management/admin/) · [Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) · [Eviction](https://redis.io/docs/latest/develop/reference/eviction/)

---

## O. Quick Reference & Checklists

### O.1 Essential admin commands

```bash
redis-cli -h <host> -p <port> --user <user> --askpass        # connect (add --tls --cacert <ca> for TLS)
redis-cli INFO [section]                                      # stats
redis-cli CONFIG GET <pattern> / CONFIG SET <k> <v> / CONFIG REWRITE
redis-cli SLOWLOG GET 20 / SLOWLOG RESET
redis-cli LATENCY DOCTOR / LATENCY LATEST
redis-cli MEMORY DOCTOR / MEMORY USAGE <key> / MEMORY PURGE
redis-cli CLIENT LIST / CLIENT KILL ID <id> / CLIENT NO-EVICT on
redis-cli --scan --pattern '<prefix>:*' --count 1000
redis-cli --bigkeys / --memkeys / --hotkeys / --stat / --latency
redis-cli BGSAVE / LASTSAVE / BGREWRITEAOF
redis-cli REPLICAOF <host> <port> / REPLICAOF NO ONE / FAILOVER / ROLE
redis-cli ACL LIST / ACL SETUSER <user> … / ACL LOG / ACL DRYRUN <user> <cmd>
redis-cli CLUSTER INFO / CLUSTER SHARDS / CLUSTER FAILOVER
redis-cli --cluster check|create|add-node|del-node|reshard|rebalance <host>:<port>
redis-cli -p 26379 SENTINEL get-master-addr-by-name <name> / SENTINEL FAILOVER <name>
redis-cli SHUTDOWN [NOSAVE|SAVE] [ABORT]                     # ABORT (7.0+) cancels a pending shutdown
```

### O.2 Top 20 parameters

| # | Parameter | Default | Starting point (rule) | Scope |
|---|---|---|---|---|
| 1 | `maxmemory` | 0 (no limit) | 60–75% of RAM (cache), ≤ 50–65% with heavy writes + forks | dynamic |
| 2 | `maxmemory-policy` | `noeviction` | `allkeys-lru`/`-lfu` cache; `noeviction` store | dynamic |
| 3 | `maxclients` | 10000 | 1.5–2× expected peak; `LimitNOFILE` ≥ value + 32 | dynamic |
| 4 | `timeout` | 0 | 300–3600 s if pools handle closes | dynamic |
| 5 | `tcp-keepalive` | 300 s | 60–300 s | dynamic |
| 6 | `io-threads` | 1 | cores − 1–2 when network-bound | restart (Valkey 9: dynamic) |
| 7 | `appendonly` | no | yes for non-rebuildable data | dynamic |
| 8 | `appendfsync` | everysec | everysec | dynamic |
| 9 | `save` | `3600 1 300 100 60 10000` | `""` for caches; replicas only for stores | dynamic |
| 10 | `repl-backlog-size` | 1 MB | write B/s × disconnect s × 2 | dynamic |
| 11 | `client-output-buffer-limit replica` | 256mb 64mb 60 | ≥ writes during full sync | dynamic |
| 12 | `client-output-buffer-limit pubsub` | 32mb 8mb 60 | default unless bursty | dynamic |
| 13 | `maxmemory-clients` | 0 (off) | 5–10% of `maxmemory` | dynamic |
| 14 | `lazyfree-lazy-*` | no (Redis) / yes (Valkey) | yes | dynamic |
| 15 | `activedefrag` | no | yes when frag ratio > ~1.4 sustained | dynamic |
| 16 | `slowlog-log-slower-than` | 10000 µs | 1000–10000 µs | dynamic |
| 17 | `latency-monitor-threshold` | 0 (off) | 50–100 ms | dynamic |
| 18 | `cluster-node-timeout` | 15000 ms | 5000–15000 ms | dynamic |
| 19 | `min-replicas-to-write` | 0 | 1 for stores with ≥ 2 replicas | dynamic |
| 20 | `hz` | 10 | 10 (raise only for expiry/timeout precision) | dynamic |

### O.3 Performance tuning checklist

- [ ] `maxmemory` set with headroom; eviction policy matches the role
- [ ] No `KEYS`, `MONITOR`, `FLUSHALL` (sync) in application code; ACLs deny them
- [ ] Big keys found (`--bigkeys`/`--memkeys`) and split or paginated
- [ ] Pipelining/variadic commands used for bulk work
- [ ] One shared client/pool per process; pool caps set explicitly
- [ ] `lazyfree-lazy-*` enabled (Redis) and `UNLINK` used for big deletes
- [ ] `io-threads` evaluated for network-bound nodes
- [ ] Persistence forks moved to replicas where possible
- [ ] THP disabled, `vm.overcommit_memory=1`, no swap, `somaxconn` ≥ `tcp-backlog`
- [ ] Clients in the same AZ as the nodes they use most
- [ ] Load test with real value sizes and pipeline depth (`memtier_benchmark`)

### O.4 Production readiness checklist

- [ ] HA: Sentinel (3+ in separate failure domains) or Cluster with ≥ 1 replica per primary, or managed Multi-AZ
- [ ] Persistence configured to match RPO; backups taken from a replica and test-restored
- [ ] Failover drill performed; clients reconnect correctly (Sentinel/cluster-aware clients)
- [ ] `repl-backlog-size` and replica output buffer limits sized from measured write rate
- [ ] `maxclients`, `LimitNOFILE`, `tcp-backlog`/`somaxconn` aligned
- [ ] Config under version control; `CONFIG REWRITE` or file changes never drift silently
- [ ] Version and licence decision recorded (Redis 7.2 BSD / 7.4 RSALv2-SSPL / 8.x tri-licence / Valkey BSD)
- [ ] Runbooks for N.1–N.16

### O.5 Security checklist

- [ ] `protected-mode yes`; `bind` private IPs only; firewall allows only app subnets
- [ ] `default` user disabled or restricted; named ACL users with least privilege
- [ ] App users denied `@dangerous`, `CONFIG`, `DEBUG`, `MODULE`, `FLUSHALL`, `KEYS`
- [ ] TLS for clients, replication (`tls-replication`) and cluster bus (`tls-cluster`)
- [ ] Encryption at rest via encrypted volumes or managed option; backups encrypted
- [ ] Secrets in a secret manager; rotation via dual ACL passwords
- [ ] `enable-protected-configs no`, `enable-debug-command no`, `enable-module-command no`
- [ ] `ACL LOG` reviewed; cloud control-plane audit enabled
- [ ] Cluster bus and Sentinel ports not exposed

### O.6 Monitoring checklist

- [ ] `redis_exporter` (or managed metrics) on every node, including replicas and Sentinels
- [ ] Alerts: down, memory > 90%, evictions on stores, rejected connections, replica link down, `sync_full` increments, persistence errors, `cluster_state` not ok, latency p99
- [ ] `latency-monitor-threshold` set; slowlog length ≥ 512
- [ ] Client names set by all applications
- [ ] Dashboards: hit ratio, ops/s, main-thread CPU, memory/RSS/fragmentation, connections, replication offset lag

### O.7 Cost / efficiency checklist

- [ ] Waste Hunt (H.11) run quarterly
- [ ] TTLs on all cache/derived keys; collections capped
- [ ] Compact encodings in use (sampled `OBJECT ENCODING`)
- [ ] Peak memory 50–80% of `maxmemory`; main-thread CPU < ~60% at peak (otherwise right-size)
- [ ] Only HA replicas unless read replicas are proven useful
- [ ] Dev/test instances deleted or scaled to zero when idle; serverless considered for spiky/low-traffic workloads
- [ ] Reserved/committed pricing for steady production fleets
- [ ] Engine choice reviewed (Valkey vs Redis OSS on managed services; licence and price)
- [ ] Cross-AZ traffic reviewed; AZ-affinity reads where supported
- [ ] Tiering (RAM + SSD) evaluated for large mostly-cold datasets

### O.8 Commonly used tools

`redis-cli`, `redis-benchmark`/`valkey-benchmark`, `memtier_benchmark`, `redis-check-rdb`, `redis-check-aof`, Redis Insight, `redis_exporter` + Grafana 763, RedisShake, `redis-cli --cluster`, Sentinel, cloud CLIs (`aws elasticache`, `aws memorydb`, `az redisenterprise`, `gcloud memorystore`, `gcloud redis`).

**Official docs:** [Commands reference](https://redis.io/docs/latest/commands/) · [redis-cli](https://redis.io/docs/latest/develop/tools/cli/) · [Valkey commands](https://valkey.io/commands/) · [Security checklist](https://redis.io/docs/latest/operate/oss_and_stack/management/security/)

---

## Sources

Primary (read directly for this guide, 2026-12-10):
- Redis source configuration tables and sample configs: `src/config.c` and `redis.conf` at tags 7.2, 7.4, 8.0.0, 8.2.13, 8.4.10, 8.6.10, 8.8.6, 8.10.5, 8.12.2 — https://github.com/redis/redis
- Redis `sentinel.conf` (8.12.2) — https://github.com/redis/redis/blob/8.12.2/sentinel.conf
- Redis `LICENSE.txt` (7.4.0, 8.12.2) and README (8.12.2) — https://github.com/redis/redis
- Valkey `src/config.c` and `valkey.conf` at tags 8.0.0, 8.1.0, 9.0.0, 9.2.2; `COPYING`; release notes — https://github.com/valkey-io/valkey
- Release dates from GitHub releases: Redis 7.4.0 (2024-07-29), 8.0.0 (2025-05-02); Valkey 7.2.5 (2024-04-16), 8.0.0 (2024-09-15), 8.1.0 (2025-03-31), 9.0.0 (2025-10-21)
- Client defaults from source: go-redis `options.go`, redis-py `connection.py`, node-redis `client/pool.ts`, Jedis `ConnectionPoolConfig.java` (master branches, 2026-12-10)
- redis_exporter source and README — https://github.com/oliver006/redis_exporter

Official documentation:
- Redis docs home — https://redis.io/docs/latest/
- Configuration — https://redis.io/docs/latest/operate/oss_and_stack/management/config/
- Persistence — https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/
- Replication — https://redis.io/docs/latest/operate/oss_and_stack/management/replication/
- Sentinel — https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/
- Cluster scaling / spec — https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/ · https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/
- Eviction — https://redis.io/docs/latest/develop/reference/eviction/
- Client handling — https://redis.io/docs/latest/develop/reference/clients/
- Client-side caching — https://redis.io/docs/latest/develop/reference/client-side-caching/
- Latency — https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/
- Memory optimization — https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/
- Security / ACL / TLS — https://redis.io/docs/latest/operate/oss_and_stack/management/security/
- Licences — https://redis.io/legal/licenses/
- Valkey docs — https://valkey.io/docs/ · https://valkey.io/topics/
- Amazon ElastiCache — https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/ · engine versions https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/engine-versions.html
- Amazon MemoryDB — https://docs.aws.amazon.com/memorydb/latest/devguide/
- Azure Cache for Redis retirement FAQ — https://learn.microsoft.com/azure/azure-cache-for-redis/retirement-faq
- Azure Managed Redis — https://learn.microsoft.com/azure/redis/
- Google Memorystore — https://cloud.google.com/memorystore/docs
- Redis Software / Cloud — https://redis.io/docs/latest/operate/rs/ · https://redis.io/docs/latest/operate/rc/
- Envoy Redis proxy — https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/other_protocols/redis
- Grafana dashboard 763 — https://grafana.com/grafana/dashboards/763-redis-dashboard-for-prometheus-redis-exporter-1-x/

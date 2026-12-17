# Apache Cassandra — Architecture, Configuration & Efficiency Guide

> Commands reference: [../cassandra.md](../cassandra.md)
> Versions covered: Apache Cassandra 5.0 (current GA line, latest 5.0.9) and 4.1 (latest 4.1.12), with notes on 4.0 (latest 4.0.21, still maintained) where behaviour differs. Cassandra 6.0 is at alpha (6.0-alpha1) on this date and appears only as a preview (Accord transactions, Cluster Metadata Service). 3.x and earlier are end-of-life and are mentioned only for history.
> Editions / services: Apache Cassandra (open source, Apache 2.0). DataStax Enterprise (DSE) and DataStax Hyper-Converged Database (HCD), both commercial (DataStax is now part of IBM), where they differ. Managed services: Amazon Keyspaces (for Apache Cassandra), Azure Managed Instance for Apache Cassandra, DataStax Astra DB. ScyllaDB is compatible-but-different and is out of scope (see A.1).
> Last verified: 2026-12-17 (release list, the shipped `cassandra.yaml` and `jvm*-server.options` of 5.0.9 and 4.1.12, and the Apache Java driver 4.x `reference.conf` checked on this date; managed-service limits and prices checked against vendor docs where noted, otherwise marked ⚠️ VERIFY)

**How to read this guide.** Every feature carries one label:
`Native` (in Apache Cassandra) · `Native (paid edition / license)` (DSE / HCD) · `Managed-service only` (Keyspaces, Azure Managed Instance, Astra DB) · `External tool (OSS)` · `External tool (commercial)`.
"Default" always means the documented out-of-the-box value from the shipped `cassandra.yaml` (or from the source code when the yaml line is commented out). "Starting point" is a rule of thumb to begin load testing from, never a promise of the best value.

**What this guide adds to the commands reference.** [../cassandra.md](../cassandra.md) already explains query-first modelling, the ring, primary keys, CQL CRUD, TTL, LWT basics and the most common `nodetool` commands. This guide is about the *server*: how it is built, how to configure it, and how to run it with the fewest resources. It links back instead of repeating those basics.

**Config syntax note.** Cassandra 4.1 introduced new parameter names with units in the value (`commitlog_sync_period: 10000ms`). The old names (`commitlog_sync_period_in_ms: 10000`) still load in 4.1 and 5.0 but are deprecated. This guide uses the new names. On 4.0 use the old `_in_ms` / `_in_mb` / `_in_kb` names.

---

## ⚡ Efficiency at a Glance

The question this guide answers: *how do I make Cassandra do the most work with the fewest resources, with nothing sitting idle or over-provisioned?* These are the levers, roughly in order of impact.

| Lever | What it saves | Type (Native/Paid/Managed/External) | Where configured | Section |
|---|---|---|---|---|
| Query-first data model with bounded partitions (aim for under ~100 MB and ~100k rows per partition) | Heap, GC pauses, compaction I/O, hot nodes | Native | Table design (`PRIMARY KEY`) | F, N |
| Pick the right compaction strategy per table (UCS on 5.0; TWCS for time series with TTL; LCS for read-heavy; STCS for write-heavy) | Disk I/O, disk space (temporary 2x for STCS), read latency | Native | `ALTER TABLE ... WITH compaction = {...}` | F, H |
| Token-aware, DC-aware driver with prepared statements and one long-lived session per app | Coordinator hops, CPU spent parsing CQL, connections | Native (driver) | Driver config (`application.conf`, `Cluster(...)`) | D |
| TTL + TWCS for time-bounded data, and no deletes-as-a-queue | Storage, tombstone scans, compaction | Native | `default_time_to_live`, `USING TTL` | E, H, N |
| SSTable compression (LZ4 default; Zstd for cold data) and `chunk_length_in_kb` tuned to read size | Disk space, I/O, cloud storage cost | Native | Table `compression = {...}` | F, H |
| Heap sized right (G1, about 8–31 GB) and leave the rest of RAM to the OS page cache | RAM, GC pause time | Native | `jvm-server.options`, `jvm11/17-server.options` | B, C |
| Storage-attached indexes (SAI, 5.0) instead of legacy 2i, SASI or materialized views | Write amplification, disk, extra tables to maintain | Native | `CREATE INDEX ... USING 'sai'` | F, L |
| Trie memtables and the BTI SSTable format (5.0) | Heap and GC load, index size, read latency | Native | `memtable:` / `sstable:` in `cassandra.yaml`, per table `memtable` | C, F |
| Repair on a schedule shorter than `gc_grace_seconds` (incremental repair, Reaper or 5.0 auto-repair) | Avoids zombie data and huge one-off full repairs | Native / External tool (OSS) | `nodetool repair`, Reaper, `auto_repair:` | K |
| `LOCAL_QUORUM` / `LOCAL_ONE` instead of `QUORUM` / `ALL` in multi-DC | Cross-DC round trips, latency, egress | Native | Driver consistency settings | A, G, H |
| Internode and client compression (`internode_compression: dc`, driver LZ4) | Cross-AZ / cross-region egress cost | Native | `cassandra.yaml`, driver `protocol.compression` | C, H |
| Separate analytics DC (or Spark on a replica DC) | Keeps scans away from OLTP nodes; smaller OLTP nodes | Native | `NetworkTopologyStrategy` per-DC RF | G, H |
| Keyspaces capacity mode: on-demand for spiky or new tables, provisioned + auto scaling for steady load | Paying for idle throughput | Managed-service only | Keyspaces table `CUSTOM_PROPERTIES` | H |
| Guardrails (partition size, collection size, page size, `ALLOW FILTERING`) | Stops one bad query or model from taking a node down | Native (4.1+) | `*_warn_threshold` / `*_fail_threshold` in `cassandra.yaml` | C, N |
| Keep `concurrent_compactors` and `compaction_throughput` matched to disk (SSD) | Pending compactions, read amplification | Native | `cassandra.yaml`, `nodetool setcompactionthroughput` | C, F |
| Clear old snapshots (`auto_snapshot` copies data on DROP/TRUNCATE) | Disk space that looks "used" but is never read | Native | `nodetool listsnapshots` / `clearsnapshot`, `auto_snapshot_ttl` | H, K |
| Astra DB serverless or Keyspaces for small or bursty apps | A minimum 3-node cluster you would pay for when idle | Managed-service only | Vendor console | H |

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

Cassandra is a **masterless, wide-column, distributed database**. Every node runs the same software and can take any request. Data is spread over the nodes by hashing the partition key, copied to several nodes (replicas), and written using a **log-structured merge (LSM) tree**, which turns random writes into sequential ones. The design target is "always writable, scales out linearly, survives a whole datacenter going away".

### A.1 The pieces

| Piece | What it is | Label |
|---|---|---|
| Node | One Cassandra JVM process (`CassandraDaemon`), usually one per host or pod | Native |
| Rack | A failure group inside a DC (a cloud availability zone is the usual "rack") | Native |
| Datacenter (DC) | A group of racks; the unit of replication settings and of `LOCAL_*` consistency | Native |
| Cluster | All DCs that share one ring and one schema | Native |
| Keyspace | Container for tables; holds the **replication strategy and replication factor (RF)** | Native |
| Table | Rows grouped into partitions by the partition key; has its own compaction, compression, caching and TTL settings | Native |
| Coordinator | Whichever node the client sent the request to; it forwards to replicas and collects answers | Native |
| Snitch | Tells each node which DC and rack every node is in (`GossipingPropertyFileSnitch` in production) | Native |
| Gossip | Peer-to-peer protocol that spreads membership, load and state every second | Native |
| Cassandra Sidecar | A separate process next to each node for bulk import/export, health and live migration (0.3.0 on this date) | External tool (OSS), Apache project |
| DSE / HCD | DataStax builds of Cassandra with extra paid features (DSE Search, DSE Graph, NodeSync, TDE, Mission Control) | Native (paid edition / license) |
| Amazon Keyspaces | Serverless service that speaks CQL. **It is not Apache Cassandra underneath**; storage, compaction, repair and nodes are hidden | Managed-service only |
| Azure Managed Instance for Apache Cassandra | Real Apache Cassandra nodes in your Azure subscription, patched and repaired by Microsoft | Managed-service only |
| Astra DB | DataStax/IBM serverless Cassandra-based service with vector search and a Data API | Managed-service only |

**ScyllaDB (compatible but different).** ScyllaDB is a separate database written in C++ that speaks CQL and the Cassandra drivers' protocol, uses a shard-per-core design with no JVM, and has its own configuration (`scylla.yaml`), compaction defaults and tuning. Most CQL and data modelling advice in [../cassandra.md](../cassandra.md) carries over; almost none of the JVM, cache, thread-pool or `cassandra.yaml` advice in this guide does. Treat it as a different product. Similarly, **Azure Cosmos DB for Apache Cassandra** is a CQL-compatible API on top of Cosmos DB, not Cassandra; it is different from Azure Managed Instance.

### A.2 Process and thread model

One node is one JVM process. Inside it, work is split into **stages**, each a thread pool with its own queue. This design is called SEDA (staged event-driven architecture). When a stage cannot keep up, its queue grows and `nodetool tpstats` shows "Pending" and "Blocked" counts, which is the first thing to look at when a node is slow.

| Stage / pool (as shown by `nodetool tpstats`) | Does what | Sized by |
|---|---|---|
| `Native-Transport-Requests` | Decodes client requests from the CQL port (9042) | `native_transport_max_threads` (default 128) |
| `ReadStage` | Local reads from memtables and SSTables | `concurrent_reads` (default 32) |
| `MutationStage` | Local writes (commitlog + memtable) | `concurrent_writes` (default 32) |
| `CounterMutationStage` | Counter writes (read-before-write) | `concurrent_counter_writes` (default 32) |
| `ViewMutationStage` | Materialized view updates | `concurrent_materialized_view_writes` (default 32) |
| `MemtableFlushWriter` | Writes memtables to SSTables | `memtable_flush_writers` (default 2 for one data directory) |
| `CompactionExecutor` | Merges SSTables | `concurrent_compactors` |
| `ValidationExecutor` | Builds Merkle trees for repair | `concurrent_validations` |
| `GossipStage` | Handles gossip messages | Fixed, single thread |
| `HintsDispatcher` | Replays hints to nodes that were down | `max_hints_delivery_threads` (default 2) |
| `AntiEntropyStage`, `Repair-Task` | Repair coordination | Internal |

Since 4.0, node-to-node messaging is non-blocking (built on Netty), so a node no longer needs one thread per peer connection. Since 4.0 the server can also **zero-copy stream entire SSTables** between nodes (`stream_entire_sstables: true`), which makes bootstrap, decommission and repair streaming much faster and lighter on GC.

### A.3 Storage engine: LSM tree

Cassandra has one storage engine. Its parts:

1. **Commit log** — an append-only file per node. Every write lands here first so it survives a crash. Segments are 32 MiB by default (`commitlog_segment_size`). Once all the data in a segment has been flushed to SSTables, the segment is recycled.
2. **Memtable** — an in-memory, sorted structure per table. Reads see it immediately. In 5.0 you can choose the implementation: `SkipListMemtable` (the classic one, still the default) or `TrieMemtable` (less heap, less GC, higher write throughput; can be slower when writes hit very few partitions).
3. **SSTable** — "sorted string table". An immutable set of files written when a memtable is flushed. Rows are never changed in place. An update or delete simply writes a newer cell (a delete writes a **tombstone**).
4. **Compaction** — merges SSTables in the background, keeps the newest version of each cell, drops expired data and tombstones that are older than `gc_grace_seconds`, and reclaims disk. The **compaction strategy** decides which SSTables are merged together (see F.7).

**On-disk SSTable formats.**

| Format | Versions | Files per SSTable (main ones) | Notes |
|---|---|---|---|
| `big` | All versions; still the default in 5.0 | `Data.db`, `Index.db` (partition index), `Summary.db` (sampled index in memory), `Filter.db` (bloom filter), `CompressionInfo.db`, `Statistics.db`, `Digest.crc32`, `TOC.txt` | Uses the key cache and index summary |
| `bti` (big trie-indexed) | 5.0+ | `Data.db`, `Partitions.db` and `Rows.db` (trie indexes) plus filter, stats, compression info | Faster lookups, no key cache or index summary needed, smaller index. Enable with `sstable: selected_format: bti`. Needs `storage_compatibility_mode: NONE` |

Each SAI index (5.0) adds its own small component files next to each SSTable, which is why it is called "storage-attached".

### A.4 Write path

1. The client (ideally token-aware, see D) sends the write to a **coordinator** that owns a replica.
2. The coordinator sends the mutation to **all** replicas for that partition (RF of them, in every DC), at the same time.
3. Each replica appends to the commit log, then writes to the memtable, and answers. No read happens before a normal write (counters and LWT are the exceptions).
4. The coordinator answers the client as soon as enough replicas have answered to satisfy the **consistency level** (CL), for example 2 of 3 for `LOCAL_QUORUM`.
5. If a replica is down, the coordinator stores a **hint** and replays it when the replica comes back, for up to `max_hint_window` (default 3h). After that window, only repair will fix that replica.
6. When the memtable is full (or the commit log is full), it is flushed to a new SSTable. Compaction later merges SSTables.

**Durability detail.** With the default `commitlog_sync: periodic` and `commitlog_sync_period: 10000ms`, the commit log is fsync'd every 10 seconds, and a write is acknowledged *before* the fsync. A power loss on every replica at once could lose up to about 10 s of acknowledged writes. Replication (RF 3 across racks) is what normally protects you. Use `group` or `batch` mode if you need fsync before the ack (more latency).

### A.5 Read path and query lifecycle

1. The coordinator picks the replicas to ask. With the **dynamic snitch** it prefers the fastest-responding replicas. It sends a full data request to one replica and *digest* requests (hashes) to the others needed for the CL.
2. On each replica, the read merges the memtable and every SSTable that may contain the partition:
   - the **bloom filter** (`Filter.db`, off-heap) says "definitely not here" for most SSTables;
   - for `big` SSTables: **key cache** → if miss, **index summary** → **partition index** on disk; for `bti`: walk the trie index;
   - **compression offsets** map the row position to a compressed chunk; the **chunk cache** (if enabled) or OS page cache may already hold it;
   - the chunk is read and decompressed, and cells from all sources are merged by timestamp (last write wins).
3. If the digests do not match, the coordinator does a **read repair** for that partition (blocking by default since 4.0; the old `read_repair_chance` table options were removed in 4.0).
4. **Speculative retry** (table option, default `99p`) sends an extra request if a replica is slower than the 99th-percentile latency, which hides one slow node.
5. Results come back to the client in **pages** (driver default page size 5000 rows in the Java driver).

Every SSTable touched adds I/O, so **SSTables per read** (`nodetool tablehistograms`) is the key read-efficiency number. Compaction strategy and partition design control it.

### A.6 Memory areas

| Area | On heap / off heap | Sized by | Notes |
|---|---|---|---|
| JVM heap | Heap | `-Xms` / `-Xmx` in `jvm-server.options` or `MAX_HEAP_SIZE` | Holds memtables (with `heap_buffers`), key cache, request objects. Keep it about 8–31 GB with G1. |
| Memtables | Heap or off heap | `memtable_heap_space` / `memtable_offheap_space` (default 1/4 of heap each), `memtable_allocation_type` | `offheap_objects` moves cell data off heap |
| Key cache | Heap | `key_cache_size` (auto = min(5% of heap, 100 MiB)) | Only for `big` format |
| Row cache | Off heap (OHC) | `row_cache_size` (default 0 = off) | Rarely worth it |
| Counter cache | Heap | `counter_cache_size` (auto = min(2.5% of heap, 50 MiB)) | |
| Chunk cache + buffer pool | Off heap | `file_cache_size` (default min(1/4 heap, 512 MiB)) | Uncompressed SSTable chunks |
| Bloom filters | Off heap | Table `bloom_filter_fp_chance` | Grows with partition count |
| Index summaries | Off heap | `index_summary_capacity` (auto = 5% of heap) | `big` format only |
| Compression metadata | Off heap | `chunk_length_in_kb` | Smaller chunks = more metadata |
| Networking buffers | Off heap | `networking_cache_size` (128 MiB) | |
| OS page cache | OS | Whatever RAM is left | Caches SSTable files; very important |

Rule of thumb: on a 64 GB host, a 16–24 GB heap leaves 40+ GB for off-heap structures and the OS page cache. That is usually a better split than a bigger heap.

### A.7 Index structures

| Index | Where it lives | Use for | Label |
|---|---|---|---|
| Primary key (partition + clustering) | The SSTable itself (sorted) | Every efficient query | Native |
| Legacy secondary index (2i) | A hidden local table on each node | Low-cardinality filtering inside a partition; avoid for global lookups | Native (default for `CREATE INDEX` without `USING`) |
| SASI | Attached to SSTables | Text `LIKE` search on 3.x/4.x | Native, **experimental, disabled by default since 4.0** (`sasi_indexes_enabled: false`) |
| **SAI** (storage-attached index) | Attached to each SSTable and memtable | Filtering on non-key columns, ranges, multiple columns, vector ANN search | Native (5.0+); also DSE 6.8.x+/HCD/Astra |
| Materialized view | A separate table kept in sync by the server | Different primary key for the same data | Native, **experimental, disabled by default since 4.0** (`materialized_views_enabled: false`) |

The CQL for these is in [../cassandra.md](../cassandra.md). Section F.3 covers when each one is worth its cost.

### A.8 Replication model

- **Replication strategy** is set per keyspace. Use `NetworkTopologyStrategy` with an RF per DC (for example `{'dc1': 3, 'dc2': 3}`). `SimpleStrategy` ignores racks and DCs and is for single-node dev only.
- With RF 3 and racks set correctly, the three copies land in three different racks (availability zones).
- **Hinted handoff** covers short outages (up to `max_hint_window`, default 3h).
- **Read repair** fixes inconsistencies found during reads.
- **Anti-entropy repair** (`nodetool repair`) compares Merkle trees between replicas and streams differences. It must run at least once every `gc_grace_seconds` (table default 864000 s = 10 days) on every table that receives deletes, or deleted data can come back ("zombie data"). See K.4.
- **Transient replication** (4.0+) lets some replicas keep only unrepaired data. It is **experimental and disabled by default** (`transient_replication_enabled: false`).

### A.9 Distribution model: tokens and vnodes

- The **partitioner** (`Murmur3Partitioner`, default) hashes the partition key into a 64-bit **token** (from -2^63 to 2^63-1). Each node owns ranges of tokens.
- With **virtual nodes (vnodes)**, each node owns many small ranges instead of one big one. `num_tokens` sets how many.
  - Default changed from 256 (3.x) to **16 (4.0+)**. Fewer tokens make repair and streaming cheaper and keep availability better.
  - With few tokens, random token choice can be unbalanced, so 4.0+ ships with `allocate_tokens_for_local_replication_factor: 3`, which tells a new node to pick tokens that balance load for RF 3 in its DC.
- **Changing `num_tokens` on an existing node is not possible.** You add a new DC with the new value, move traffic and remove the old DC. Pick it once. See G.1.
- Data placement is deterministic: any node can compute which replicas own a key, which is why token-aware drivers can send requests straight to a replica.

### A.10 Consistency, transactions and isolation

- **Tunable consistency.** Each request picks a CL: `ONE`, `TWO`, `THREE`, `QUORUM`, `LOCAL_QUORUM`, `EACH_QUORUM`, `ALL`, `LOCAL_ONE`, `ANY` (writes only). Strong consistency for a single key needs R + W > RF, for example `LOCAL_QUORUM` reads and writes with RF 3. The full explanation is in [../cassandra.md](../cassandra.md).
- **Isolation.** A write to a single partition is atomic and isolated (other readers see all of it or none of it). There is no isolation across partitions.
- **Batches.** A logged batch guarantees that *all* statements are eventually applied (through the batchlog), not that they are isolated. It is not a performance tool.
- **Lightweight transactions (LWT)** — `IF NOT EXISTS`, `IF col = x` — use Paxos and give linearizable compare-and-set on one partition. Paxos v1 needs 4 round trips. **Paxos v2** (4.1+, `paxos_variant: v2`, opt-in) cuts this to about 2 round trips for most operations and, with `paxos_state_purging: repaired`, needs regular Paxos repair ⚠️ VERIFY (exact v2 upgrade steps are in the 4.1 NEWS.txt).
- **Accord (Cassandra 6.0, preview).** Leaderless, strict-serializable, multi-partition ACID transactions (CEP-15) using `BEGIN TRANSACTION ... COMMIT TRANSACTION`. It requires the new **Cluster Metadata Service** (CMS, CEP-21), which replaces gossip-based schema and token ownership with a linearizable log. On 2026-12-17 this is in 6.0 alpha only ⚠️ VERIFY before relying on any detail.
- **Managed services.** Amazon Keyspaces supports LWT, but only `LOCAL_QUORUM` for writes and `ONE` / `LOCAL_ONE` / `LOCAL_QUORUM` for reads ⚠️ VERIFY; a `QUORUM` or `ALL` request is rejected.

### A.11 Deployment models

| Model | You manage | Label |
|---|---|---|
| Self-managed on VMs or bare metal | Everything: JVM, OS, disks, repair, backups, upgrades | Native |
| Kubernetes with K8ssandra / cass-operator | Kubernetes cluster and the operator's CRDs; operator handles rolling restarts, scaling, Reaper, Medusa | External tool (OSS) |
| DSE / HCD with OpsCenter or Mission Control | As self-managed, plus vendor tooling and support | Native (paid edition / license) / External tool (commercial) |
| Azure Managed Instance for Apache Cassandra | Data model, node count and SKU; Microsoft runs patching, repair and backups | Managed-service only |
| Amazon Keyspaces | Only tables, capacity mode and IAM; no nodes at all | Managed-service only |
| Astra DB (serverless) | Only databases, keyspaces, tables and tokens | Managed-service only |

### A.12 Architecture diagram

```mermaid
flowchart LR
    App["Application<br/>(token-aware, DC-aware driver)"]
    subgraph DC1["Datacenter dc1"]
        direction TB
        subgraph R1["rack1 / AZ-a"]
            N1["Node 1<br/>coordinator"]
        end
        subgraph R2["rack2 / AZ-b"]
            N2["Node 2<br/>replica"]
        end
        subgraph R3["rack3 / AZ-c"]
            N3["Node 3<br/>replica"]
        end
    end
    subgraph DC2["Datacenter dc2 (DR or analytics)"]
        N4["Node 4"]
        N5["Node 5"]
        N6["Node 6"]
    end
    App -->|"CQL :9042"| N1
    N1 -->|"mutation"| N2
    N1 -->|"mutation"| N3
    N1 -.->|"async to remote DC :7000"| N4

    subgraph Node["Inside one node (write and read path)"]
        direction TB
        CL["Commit log<br/>(append, fsync every 10 s)"]
        MT["Memtable<br/>(SkipList or Trie)"]
        SS["SSTables on disk<br/>(big or bti format)"]
        CMP["Compaction<br/>(STCS / LCS / TWCS / UCS)"]
        BF["Bloom filter / key cache /<br/>chunk cache / page cache"]
        CL --> MT --> SS --> CMP --> SS
        BF -.->|"read path"| SS
    end
    N2 --- Node
```

**Official docs:** [Architecture overview](https://cassandra.apache.org/doc/latest/cassandra/architecture/overview.html) · [Dynamo (ring, replication, consistency)](https://cassandra.apache.org/doc/latest/cassandra/architecture/dynamo.html) · [Storage engine](https://cassandra.apache.org/doc/latest/cassandra/architecture/storage-engine.html) · [Guarantees](https://cassandra.apache.org/doc/latest/cassandra/architecture/guarantees.html)

---

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Good for | Notes | Label |
|---|---|---|---|
| Debian / RPM packages from the Apache repository | Production VMs | Runs as a system service; config in `/etc/cassandra/`, data in `/var/lib/cassandra/` | Native |
| Binary tarball | Labs, custom layouts | Everything under one directory (`conf/`, `data/`, `logs/`); run `bin/cassandra` | Native |
| Docker image `cassandra:5.0` (Docker Official Image) | Dev, CI, local tests | Config through environment variables or a mounted `cassandra.yaml` | Native (community image) |
| K8ssandra (Helm) / cass-operator | Kubernetes production | Adds Reaper (repair), Medusa (backup), metrics; cass-operator is a CRD-based operator | External tool (OSS) |
| DSE / HCD installers, Mission Control | Enterprises on DataStax/IBM support | Different config files and extra services | Native (paid edition / license) |
| Amazon Keyspaces, Azure Managed Instance, Astra DB | No server to install | Create through console, CLI or Terraform | Managed-service only |

**Java requirements.** Cassandra 5.0 runs on Java 11 or Java 17 (17 recommended). Cassandra 4.1 runs on Java 8 or Java 11. Cassandra 4.0 runs on Java 8 or 11 ⚠️ VERIFY (check the "Installing" page for your exact patch release). Python 3 is needed for `cqlsh`.

### B.2 Which version to choose (as of 2026-12-17)

| Release line | Latest patch | Status | Choose it when |
|---|---|---|---|
| 5.0 | 5.0.9 (2026-08-07) | Current GA, maintained until 8.0 is released | New clusters. You get SAI, UCS, trie memtables, BTI format, vector type, dynamic data masking, Java 17 |
| 4.1 | 4.1.12 (2026-08-07) | Maintained until 7.0 is released | Existing 4.x clusters not ready to upgrade |
| 4.0 | 4.0.21 | Maintained until 6.0 is released | Plan the upgrade now; 6.0 GA ends support |
| 6.0 | 6.0-alpha1 | Preview, not for production | Testing Accord and CMS only |
| 3.x and older | — | End of life | Upgrade (3.x → 4.0/4.1 → 5.0) |

### B.3 Config file locations

| File | Package path | Tarball path | What it holds |
|---|---|---|---|
| `cassandra.yaml` | `/etc/cassandra/cassandra.yaml` | `conf/cassandra.yaml` | Almost all server settings |
| `jvm-server.options` | `/etc/cassandra/jvm-server.options` | `conf/` | JVM flags for all Java versions (heap, stack, heap dumps) |
| `jvm11-server.options`, `jvm17-server.options` (5.0) / `jvm8-server.options` (4.x) | same | `conf/` | GC and Java-version-specific flags |
| `cassandra-env.sh` | same | `conf/` | Shell script that builds `JVM_OPTS`, JMX settings, auto-sizes heap if not set |
| `cassandra-rackdc.properties` | same | `conf/` | `dc=` and `rack=` for `GossipingPropertyFileSnitch` |
| `logback.xml` | same | `conf/` | Logging levels and log files (`system.log`, `debug.log`, `gc.log`) |
| `jvm-clients.options` | same | `conf/` | JVM flags for tools like `nodetool` |
| `cqlshrc` | `~/.cassandra/cqlshrc` | | `cqlsh` connection and TLS settings |
| Data | `/var/lib/cassandra/{data,commitlog,saved_caches,hints}` | `data/` | Set by `data_file_directories`, `commitlog_directory`, etc. |
| Logs | `/var/log/cassandra/` | `logs/` | |

### B.4 Environment variables

| Variable | Read by | Purpose |
|---|---|---|
| `MAX_HEAP_SIZE`, `HEAP_NEWSIZE` | `cassandra-env.sh` | Set heap size if `-Xmx` is not in the options files. Set both or neither. `HEAP_NEWSIZE` matters only for CMS (Java 8); G1 sizes the young generation itself |
| `JVM_OPTS`, `JVM_EXTRA_OPTS` | `cassandra-env.sh` / `bin/cassandra` | Extra JVM flags, for example `-Dcassandra.autorepair.enable=true` |
| `CASSANDRA_CONF` | `bin/cassandra` | Directory of the config files |
| `CASSANDRA_LOG_DIR` | `bin/cassandra` | Log directory |
| `JAVA_HOME` | all scripts | Which Java to run |
| `LOCAL_JMX` | `cassandra-env.sh` | `yes` (default) binds JMX (port 7199) to localhost only |
| `CASSANDRA_CLUSTER_NAME`, `CASSANDRA_SEEDS`, `CASSANDRA_DC`, `CASSANDRA_RACK`, `CASSANDRA_ENDPOINT_SNITCH`, `CASSANDRA_NUM_TOKENS` | Docker official image only | The image's entrypoint writes these into `cassandra.yaml` / `cassandra-rackdc.properties` |

**Heap auto-sizing.** If you set nothing, `cassandra-env.sh` picks `max(min(1/2 RAM, 1 GB), min(1/4 RAM, 8 GB))` ⚠️ VERIFY (formula as found in recent `cassandra-env.sh`). That means a 64 GB server gets only an 8 GB heap. That is safe but often too small for big nodes. Set the heap explicitly in production.

**GC defaults (5.0.9, confirmed from the shipped files).** Both `jvm11-server.options` and `jvm17-server.options` enable **G1** with `-XX:MaxGCPauseMillis=300`, `-XX:InitiatingHeapOccupancyPercent=70`, `-XX:G1HeapRegionSize=16m`, `-XX:G1NewSizePercent=50`, `-XX:MaxTenuringThreshold=2` and `-XX:+ParallelRefProcEnabled`. `jvm-server.options` adds `-Xss256k`, `-XX:+AlwaysPreTouch`, `-XX:+UseNUMA` and `-XX:+HeapDumpOnOutOfMemoryError`. ZGC and Shenandoah can be used on Java 17 but are not the shipped default.

### B.5 OS settings (production)

Cassandra's startup checks warn about most of these. Fix them before load testing.

```bash
# /etc/sysctl.d/60-cassandra.conf
vm.max_map_count = 1048575          # many mmap'd SSTable files
vm.swappiness = 1                   # or disable swap entirely (preferred)
net.core.rmem_max = 16777216
net.core.wmem_max = 16777216
net.ipv4.tcp_keepalive_time = 60
net.ipv4.tcp_keepalive_probes = 3
net.ipv4.tcp_keepalive_intvl = 10

# /etc/security/limits.d/cassandra.conf
cassandra - memlock unlimited
cassandra - nofile 1048576
cassandra - nproc 32768
cassandra - as unlimited

# Disable swap and transparent huge pages
sudo swapoff --all                   # and remove swap from /etc/fstab
echo never | sudo tee /sys/kernel/mm/transparent_hugepage/defrag

# SSD read-ahead: small (8 KiB = 16 sectors of 512 bytes) is a common starting point
sudo blockdev --setra 16 /dev/nvme1n1
```

Use **local NVMe or SSD**. Put the commit log on its own device only if the data disks are spinning or very busy. Use XFS or ext4. Keep data directories at under about 50% full when using STCS (it may need as much free space as the largest compaction), and under about 70–80% with LCS/UCS.

### B.6 Docker Compose example (dev, 3 nodes)

```yaml
# docker-compose.yml — 3-node local cluster, one DC, three racks
services:
  cass1:
    image: cassandra:5.0
    environment:
      CASSANDRA_CLUSTER_NAME: dev-cluster
      CASSANDRA_SEEDS: cass1,cass2
      CASSANDRA_DC: dc1
      CASSANDRA_RACK: rack1
      CASSANDRA_ENDPOINT_SNITCH: GossipingPropertyFileSnitch
      MAX_HEAP_SIZE: 1G
      HEAP_NEWSIZE: 200M          # ignored by G1 but required as a pair by cassandra-env.sh
    ports: ["9042:9042"]
    volumes: ["cass1:/var/lib/cassandra"]
    healthcheck:
      test: ["CMD-SHELL", "nodetool status | grep -q '^UN'"]
      interval: 15s
      timeout: 10s
      retries: 20
  cass2:
    image: cassandra:5.0
    environment:
      CASSANDRA_CLUSTER_NAME: dev-cluster
      CASSANDRA_SEEDS: cass1,cass2
      CASSANDRA_DC: dc1
      CASSANDRA_RACK: rack2
      CASSANDRA_ENDPOINT_SNITCH: GossipingPropertyFileSnitch
      MAX_HEAP_SIZE: 1G
      HEAP_NEWSIZE: 200M
    depends_on:
      cass1: {condition: service_healthy}
    volumes: ["cass2:/var/lib/cassandra"]
  cass3:
    image: cassandra:5.0
    environment:
      CASSANDRA_CLUSTER_NAME: dev-cluster
      CASSANDRA_SEEDS: cass1,cass2
      CASSANDRA_DC: dc1
      CASSANDRA_RACK: rack3
      CASSANDRA_ENDPOINT_SNITCH: GossipingPropertyFileSnitch
      MAX_HEAP_SIZE: 1G
      HEAP_NEWSIZE: 200M
    depends_on:
      cass2: {condition: service_healthy}
    volumes: ["cass3:/var/lib/cassandra"]
volumes: {cass1: {}, cass2: {}, cass3: {}}
```

Nodes must join **one at a time** (that is what the `depends_on` health checks do). Starting all three at once can cause token clashes or failed bootstraps.

### B.7 Kubernetes notes

- Use **K8ssandra** (Helm chart, `K8ssandraCluster` CRD) or plain **cass-operator** (`CassandraDatacenter` CRD). Both run nodes as a StatefulSet per rack.
- Map Kubernetes zones to Cassandra racks (`racks:` with `nodeAffinityLabels`) so replicas spread across zones.
- Use local persistent volumes or fast block storage (gp3/io2, Premium SSD v2, pd-ssd). Network-attached disks add latency; size IOPS explicitly.
- Set pod memory **requests = limits** and set the heap explicitly (container RAM ÷ 2 at most), so off-heap memory and page cache fit inside the limit.
- One Cassandra pod per Kubernetes node (anti-affinity); noisy neighbours hurt p99 latency badly.
- Reaper (repair) and Medusa (backup to S3/GCS/Azure Blob) come with K8ssandra. See K.

### B.8 Dev / staging / production differences

| Setting | Dev | Staging | Production |
|---|---|---|---|
| Nodes | 1 (or 3 in Docker) | 3+ (same topology as prod, smaller) | 3+ per DC, multiple of RF per rack |
| Replication | `SimpleStrategy`, RF 1 | NTS, RF 3 | NTS, RF 3 per DC |
| Snitch | `SimpleSnitch` | `GossipingPropertyFileSnitch` | `GossipingPropertyFileSnitch` (or cloud snitch) |
| Auth | Off | On | `PasswordAuthenticator` + `CassandraAuthorizer` + TLS |
| Heap | 512 MB–1 GB | Same as prod | 8–31 GB (see C.1) |
| Repair | None | Scheduled | Scheduled, shorter than `gc_grace_seconds` |
| Backups | None | Snapshots | Snapshots + incremental / Medusa, tested restores |

### B.9 Validate the install

```bash
nodetool status                  # every node "UN" (Up/Normal); Load and Owns roughly even
nodetool info                    # heap use, key/chunk cache stats, uptime, gossip/native transport active
nodetool describecluster         # one schema version; snitch; partitioner
nodetool version
grep -iE "WARN|ERROR" /var/log/cassandra/system.log | tail -50   # startup check warnings
```

```sql
-- Effective settings (virtual table, 4.0+). Values reflect cassandra.yaml after startup.
SELECT name, value FROM system_views.settings WHERE name IN
  ('num_tokens','concurrent_reads','concurrent_writes','compaction_throughput',
   'commitlog_sync','authenticator','endpoint_snitch','storage_compatibility_mode');

-- Which nodes and versions are in the cluster
SELECT peer, data_center, rack, release_version FROM system.peers_v2;
```

**Startup checks** (4.1+ configurable in the `startup_checks:` block): Cassandra warns about swap, low `vm.max_map_count`, THP, wrong file limits, clock skew and filesystem issues. Read the first few hundred lines of `system.log` after every new deployment.

**Official docs:** [Installing Cassandra](https://cassandra.apache.org/doc/latest/cassandra/installing/installing.html) · [Production recommendations](https://cassandra.apache.org/doc/latest/cassandra/getting-started/production.html) · [Configuring](https://cassandra.apache.org/doc/latest/cassandra/getting-started/configuring.html) · [K8ssandra](https://docs.k8ssandra.io/)

---

## C. Configuration Reference

Cassandra has five configuration layers. The layer decides the change scope.

| Layer | How you set it | Change scope |
|---|---|---|
| `cassandra.yaml` | Edit file, restart the node | `restart` (do a rolling restart, one node at a time) |
| JVM options files / `cassandra-env.sh` | Edit file | `restart` |
| `nodetool set*` commands and JMX | `nodetool setcompactionthroughput 128`, etc. | `dynamic`, **per node**, lost on restart unless also put in the yaml |
| Settings virtual table (4.1+) | `UPDATE system_views.settings SET value = ... WHERE name = ...` for the few settings marked updatable ⚠️ VERIFY (only a small set is writable) | `dynamic`, per node, not persisted |
| Table options | `ALTER TABLE ... WITH ...` | `per-table`, cluster-wide (schema change); some take effect only on new SSTables |
| Per query | CL, page size, timeout, `USING TTL`, `USING TIMESTAMP` set in the driver or CQL | `per-query` |

On **Amazon Keyspaces** and **Astra DB** almost nothing in this section is configurable (`not configurable (managed)`). On **Azure Managed Instance** you can supply a subset of `cassandra.yaml` overrides through the data center's configuration settings ⚠️ VERIFY (which keys are allowed).

Version notes: defaults are from the 5.0.9 `cassandra.yaml`. They are the same in 4.1.12 unless the cell says otherwise.

### C.1 Memory

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `-Xms` / `-Xmx` (or `MAX_HEAP_SIZE`) | JVM heap | GB | Auto: `max(min(1/2 RAM, 1 GB), min(1/4 RAM, 8 GB))` ⚠️ VERIFY | 8 GB (small) to 16–24 GB (large); never above 31 GB (compressed pointers) | restart | GC pauses, memtable size, caches | Always set explicitly in prod | Bigger heap = longer full GCs and less page cache |
| `memtable_heap_space` | Max on-heap memtable memory | MiB | 1/4 of heap (all) | Default | restart | Flush frequency, SSTable size | Very write-heavy with big heap | Larger = fewer flushes but more heap pressure |
| `memtable_offheap_space` | Max off-heap memtable memory | MiB | 1/4 of heap (all) | Default; raise with `offheap_objects` | restart | Native memory use | With `offheap_*` allocation | Uses RAM outside the heap |
| `memtable_allocation_type` | Where memtable data lives | enum | `heap_buffers` (4.1, 5.0) | `offheap_objects` for write-heavy clusters on 4.x/5.0 | restart | GC load | GC pressure from writes | Off-heap memory must fit in RAM |
| `memtable:` `configurations` | Memtable implementation per table | block | `default` inherits `skiplist` (5.0; block added 4.1 with SkipList only) | Try `trie` on 5.0 for write-heavy tables: `ALTER TABLE t WITH memtable = 'trie'` | restart (yaml) / per-table | Heap, write throughput | 5.0 write-heavy tables | Trie can be slower when writes hit very few partitions |
| `memtable_cleanup_threshold` | Fraction of memtable space that triggers a flush | ratio | `1 / (memtable_flush_writers + 1)` = 0.33 with 2 writers; **deprecated** | Leave unset | restart | Flush size | Do not | — |
| `file_cache_size` | Chunk cache + buffer pool (off heap) | MiB | min(1/4 heap, 512 MiB) | Default | restart | Read latency for hot data | Large hot set, compressed tables | Off-heap memory |
| `networking_cache_size` | Off-heap networking buffers | MiB | 128 MiB | Default | restart | Large message handling | Rarely | |
| `index_summary_capacity` | Off-heap pool for index summaries (`big` only) | KiB/MiB | 5% of heap | Default | restart | Partition lookup | Very many small partitions | |
| `max_value_size` | Max size of one cell value | MiB | 256 MiB | 256 MiB or less | restart | Protects heap | Reject giant blobs | Too low rejects legit writes |

```yaml
# jvm-server.options (or jvm17-server.options) — 64 GB host
-Xms24G
-Xmx24G

# cassandra.yaml — memory
memtable_allocation_type: offheap_objects
# memtable_heap_space: 6144MiB         # leave unset = 1/4 heap
memtable:
  configurations:
    skiplist:
      class_name: SkipListMemtable
    trie:
      class_name: TrieMemtable
    default:
      inherits: trie                     # 5.0: make trie the default for new tables
```

### C.2 CPU / parallelism and threads / workers

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `concurrent_reads` | ReadStage threads | threads | 32 | 16 × number of data disks; 64+ on fast NVMe with many cores | restart (also `nodetool setconcurrency` 4.0+ ⚠️ VERIFY) | Read throughput | ReadStage pending while disk is idle | More threads = more context switching |
| `concurrent_writes` | MutationStage threads | threads | 32 | 8 × CPU cores | restart | Write throughput | MutationStage pending while CPU is idle | |
| `concurrent_counter_writes` | Counter write threads | threads | 32 | Same as `concurrent_reads` | restart | Counter latency | Heavy counter use | |
| `concurrent_materialized_view_writes` | MV write threads | threads | 32 | Default | restart | | Only with MVs | |
| `native_transport_max_threads` | Max threads for client requests | threads | 128 | Default; raise if `Native-Transport-Requests` is blocked | restart | Client concurrency | Many concurrent clients | |
| `native_transport_max_auth_threads` | Separate pool for auth requests | threads | 4 (4.1+) | Default | restart | Auth storms | Many new connections at once | 0 = use main pool |
| `concurrent_compactors` | Parallel compactions | threads | min(disks, cores), clamped to 2–8 | Number of cores ÷ 4 on SSD; 2–4 is fine for most | restart; `nodetool setconcurrentcompactors` (dynamic) | Pending compactions | Pending compactions keep growing | Competes with reads/writes for CPU and I/O |
| `concurrent_validations` | Parallel repair validations | threads | 0 = same as `concurrent_compactors` | Default | restart | Repair speed | | |
| `memtable_flush_writers` | Flush threads | threads | 2 for one data directory | Default; 4 on many fast disks | restart | Write stalls | `MemtablePool.BlockedOnAllocation` > 0 | More = smaller flushes, more compaction |
| `max_hints_delivery_threads` | Hint replay threads | threads | 2 | 4–8 for multi-DC | restart | Hint replay speed | Large hint backlogs | |

```yaml
# cassandra.yaml — 16 cores, 2 NVMe data disks
concurrent_reads: 64
concurrent_writes: 128
concurrent_counter_writes: 64
concurrent_compactors: 4
memtable_flush_writers: 2
native_transport_max_threads: 128
```

### C.3 Connections and network

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `native_transport_port` | CQL port | port | 9042 | Default | restart | | | |
| `native_transport_port_ssl` | Separate TLS port | port | unset (commented 9142); **deprecated in 5.0** | Use one port with optional TLS instead | restart | | | |
| `storage_port` / `ssl_storage_port` | Internode port | port | 7000 / 7001 (`ssl_storage_port` deprecated since 4.0, internode TLS uses 7000) | Default | restart | | | |
| `native_transport_max_concurrent_connections` | Max client connections per node | count | -1 (unlimited) | Set a ceiling (for example 5000) to protect the node | restart | Protects from connection storms | Many app instances | Rejected connections |
| `native_transport_max_concurrent_connections_per_ip` | Max per client IP | count | -1 (unlimited) | 50–200 | restart | Stops one bad client | Leaking clients | |
| `native_transport_idle_timeout` | Close idle client connections | ms | 0 / disabled (example value 60000ms in yaml) | Leave disabled; drivers heartbeat every 30 s | restart | Leaked connections | Clients that never close | Must be longer than driver heartbeat |
| `native_transport_max_frame_size` | Max request frame | MiB | 16 MiB | Default | restart | Large batches rejected | | |
| `native_transport_rate_limiting_enabled` / `native_transport_max_requests_per_second` | Server-side request rate limit | bool / req/s | false / 1000000 (4.1+) | Enable with a tested ceiling on shared clusters | restart; JMX | Overload protection | Noisy clients | Throttles everyone |
| `native_transport_allow_older_protocols` | Accept protocol v3/v4 | bool | true | `true` during driver upgrades | restart | | | |
| `rpc_keepalive` | TCP keepalive on client connections | bool | true | Default | restart | | | |
| `internode_compression` | Compress node-to-node traffic | enum `all`/`dc`/`none` | `dc` | `dc` (or `all` on cross-AZ in the cloud, which charges per GB) | restart | Egress cost, CPU | Cross-AZ costs high | CPU |
| `inter_dc_tcp_nodelay` | Disable Nagle between DCs | bool | false | Default | restart | Latency vs packets | | |
| `listen_address` / `rpc_address` / `broadcast_*` | Addresses to bind and advertise | IP | localhost | Private IP; `broadcast_address` = public/NAT IP | restart | | Multi-region, NAT | |
| `seed_provider` | Seed list for gossip bootstrap | list | `127.0.0.1:7000` | 2–3 seeds per DC; same list on all nodes | restart | Startup and gossip | | A seed node never bootstraps itself; do not make all nodes seeds |
| `phi_convict_threshold` | Failure detector sensitivity | number | 8 | 10–12 on noisy cloud networks | restart | False "node down" | Flapping nodes | Slower real failure detection |
| `internode_tcp_connect_timeout` / `internode_tcp_user_timeout` | Internode TCP timeouts | ms | 2000ms / 30000ms | Default | restart | | | |

```yaml
# cassandra.yaml — connections and network
listen_address: 10.0.1.11
rpc_address: 10.0.1.11
native_transport_port: 9042
native_transport_max_concurrent_connections: 5000
native_transport_max_concurrent_connections_per_ip: 200
internode_compression: dc
phi_convict_threshold: 10
seed_provider:
  - class_name: org.apache.cassandra.locator.SimpleSeedProvider
    parameters:
      - seeds: "10.0.1.11:7000,10.0.2.11:7000,10.0.3.11:7000"
```

### C.4 Disk / storage and commit log

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `data_file_directories` | Where SSTables live | paths | `$CASSANDRA_HOME/data/data` | One or more fast disks (JBOD) | restart | Capacity, I/O | | JBOD: losing one disk loses that disk's ranges |
| `commitlog_directory` | Commit log location | path | `$CASSANDRA_HOME/data/commitlog` | Same disk on NVMe; separate disk on HDD | restart | Write latency | | |
| `commitlog_sync` | When to fsync the commit log | enum `periodic`/`group`/`batch` | `periodic` | `periodic` | restart | Durability vs latency | Need fsync-before-ack | `group`/`batch` add latency |
| `commitlog_sync_period` | fsync interval in periodic mode | ms | 10000ms | Default (some use 1000–2000ms on fast disks) | restart | Data at risk on full power loss | | Shorter = more fsyncs |
| `commitlog_sync_group_window` | Group mode wait | ms | 1000ms example (commented) | 2–15ms if you choose `group` | restart | | | |
| `commitlog_segment_size` | Commit log segment size | MiB | 32 MiB | Default; must be ≥ 2 × the largest mutation (max mutation = half a segment) | restart | Max mutation size | Rejected large writes | |
| `commitlog_total_space` | Max commit log disk use before forcing flushes | MiB | min(8192 MiB, 1/4 of commit log volume) | Default | restart | Replay time on restart | | Small = more flushes |
| `commitlog_compression` | Compress commit log | class | none | Leave off on fast disks | restart | Disk use | Slow disks | CPU |
| `commitlog_disk_access_mode` | How commit log is written | enum | `legacy` (5.0) | Default ⚠️ VERIFY (direct I/O option exists in 5.0) | restart | | | |
| `disk_access_mode` | mmap use for SSTables | enum | `mmap_index_only` (5.0; `auto` / mmap everything in 4.x ⚠️ VERIFY) | Default | restart | RSS, page cache | High RSS warnings | |
| `disk_optimization_strategy` | `ssd` or `spinning` | enum | `ssd` | Default | restart | Read sizing | HDD | |
| `trickle_fsync` / `trickle_fsync_interval` | fsync in small steps during sequential writes | bool / KiB | false / 10240 KiB | `true` on SSD | restart | Smooths latency spikes from big flushes | | |
| `disk_failure_policy` | What to do on a data disk error | enum | `stop` | `stop` (or `best_effort` with JBOD) | restart | Availability | | `ignore` is dangerous |
| `commit_failure_policy` | What to do on commit log error | enum | `stop` | Default | restart | | | |
| `sstable: selected_format` | SSTable format for new files | `big` / `bti` | `big` (5.0) | `bti` on new 5.0 clusters after `storage_compatibility_mode: NONE` | restart | Index size, read latency | | Not readable by 4.x |
| `column_index_size` | Granularity of the in-partition row index | KiB | Unset = 64 KiB for `big`, 16 KiB for `bti` (5.0); 64 KiB in 4.1 | Default; 4–16 KiB on `bti` for wide partitions | restart | Wide-partition reads | | Smaller = bigger index |
| `cdc_enabled` / `cdc_total_space` | Change data capture logs | bool / MiB | false / min(4096 MiB, 1/8 of disk) | Only if you run a CDC consumer | restart | Disk | | Writes fail if CDC space fills |

```yaml
# cassandra.yaml — disks
data_file_directories:
  - /var/lib/cassandra/data
commitlog_directory: /var/lib/cassandra/commitlog
commitlog_sync: periodic
commitlog_sync_period: 10000ms
commitlog_segment_size: 32MiB
trickle_fsync: true
disk_failure_policy: stop
sstable:
  selected_format: bti          # 5.0 only, after storage_compatibility_mode: NONE
```

> ⚠️ Danger: setting `disk_failure_policy: ignore` keeps a node serving reads with missing data and hides hardware failure. Never use it in production.

### C.5 Caches

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `key_cache_size` | Partition-key → index position cache (`big` only) | MiB | auto = min(5% heap, 100 MiB) | Default; raise if hit rate < 85% and heap allows | restart; `nodetool setcachecapacity` (dynamic) | Read I/O | Low hit rate | Heap |
| `key_cache_save_period` | How often to save keys to disk for warm restart | s | 4h (14400 s) | Default | restart | Restart warm-up | | |
| `row_cache_size` | Whole-row cache (off heap) | MiB | 0 (off) | Keep 0 unless a small, hot, read-mostly table | restart | Read latency for hot rows | Static lookup tables | Invalidated on writes; uses RAM; whole partitions cached |
| `counter_cache_size` | Counter cell cache | MiB | auto = min(2.5% heap, 50 MiB) | Default | restart | Counter write latency | | |
| `prepared_statements_cache_size` | Prepared statement cache | MiB | auto = max(1/256 heap, 10 MiB) | Default | restart | Re-prepare churn | "prepared statements discarded" in logs (usually an app bug) | |
| `file_cache_size` / `file_cache_enabled` | Chunk cache (see C.1) | MiB / bool | 512 MiB / see note | Default | restart | | | |
| Table option `caching` | Per-table cache use | `{'keys': 'ALL', 'rows_per_partition': 'NONE'}` | That value | Default; set `rows_per_partition` only with row cache | per-table | | | |
| `roles_validity`, `permissions_validity`, `credentials_validity` | Auth caches | ms | 2000ms each | 60000ms–600000ms in steady prod | restart (also JMX) | Auth read load on `system_auth` | Many connections, auth latency | Revoked permissions apply later |

```yaml
# cassandra.yaml — caches
key_cache_size: 200MiB
row_cache_size: 0MiB
roles_validity: 60000ms
permissions_validity: 60000ms
credentials_validity: 60000ms
```

The chunk cache flag needs care: in 5.0.9 the yaml shows `# file_cache_enabled: false` (commented). Check `SELECT * FROM system_views.settings WHERE name = 'file_cache_enabled'` on your node to see the effective value ⚠️ VERIFY.

### C.6 Query execution and guardrails

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `tombstone_warn_threshold` | Warn when a read scans this many tombstones | count | 1000 | Default | restart; JMX | | | |
| `tombstone_failure_threshold` | Fail the read | count | 100000 | Default; never raise to hide a model problem | restart; JMX | Protects heap | | |
| `batch_size_warn_threshold` | Warn on large batches | KiB | 5 KiB | Default | restart | | | |
| `batch_size_fail_threshold` | Reject large batches | KiB | 50 KiB | Default | restart | | | |
| `unlogged_batch_across_partitions_warn_threshold` | Warn on multi-partition unlogged batches | partitions | 10 | Default | restart | | | |
| `slow_query_log_timeout` | Log queries slower than this | ms | 500ms | 100–500ms | restart | Visibility | | Log noise |
| `read_thresholds_enabled` + `coordinator_read_size_*`, `local_read_size_*`, `row_index_read_size_*` | Warn/fail on big reads (4.1+) | bool / KiB | false | Enable warn levels in prod | restart | Visibility | | |
| Guardrails (4.1+): `partition_size_warn_threshold`, `partition_size_fail_threshold` (5.0), `collection_size_*`, `items_per_collection_*`, `columns_per_table_*`, `tables_*`, `secondary_indexes_per_table_*`, `page_size_*`, `partition_keys_in_select_*`, `allow_filtering_enabled`, `read_before_write_list_operations_enabled`, `user_timestamps_enabled`, `group_by_enabled`, `drop_truncate_table_enabled`, `simplestrategy_enabled`, `minimum_replication_factor_*`, `data_disk_usage_percentage_*` | Stop risky schema and queries | various | Most are `-1` (off) or `true` (allowed) | See profile M.3 | restart; some via `nodetool`/JMX | Protects the cluster | Before letting many teams use a cluster | Can break existing apps; start with warn thresholds |
| `sai_sstable_indexes_per_query_warn_threshold` (5.0) | Warn when a query touches many SAI SSTable indexes | count | 32 | Default | restart | | | |
| SAI term size thresholds (5.0) | Limit indexed value sizes | KiB | string 1/8 KiB, frozen 1/8 KiB, vector 16/32 KiB (warn/fail) | Default | restart | | | |
| `default_secondary_index` (5.0) | Index type for `CREATE INDEX` without `USING` | enum | `legacy_local_table` | `sai` on new 5.0 clusters | restart | | | |

```yaml
# cassandra.yaml — guardrails starting set (5.0)
partition_size_warn_threshold: 100MiB
partition_size_fail_threshold: 1GiB        # ⚠️ VERIFY: fail threshold behaviour on your version
collection_size_warn_threshold: 1MiB
items_per_collection_warn_threshold: 1000
allow_filtering_enabled: false
simplestrategy_enabled: false
minimum_replication_factor_fail_threshold: 2
page_size_warn_threshold: 10000
read_thresholds_enabled: true
coordinator_read_size_warn_threshold: 10MiB
local_read_size_warn_threshold: 10MiB
default_secondary_index: sai
slow_query_log_timeout: 200ms
```

### C.7 Transactions (LWT / Paxos)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `paxos_variant` | Paxos implementation | `v1` / `v2` | `v1` (4.1, 5.0) | `v2` on 4.1+ clusters that use LWT, after reading NEWS.txt | restart (rolling) or JMX | LWT latency, round trips | Heavy LWT use | Needs Paxos repair setup |
| `paxos_state_purging` | How old Paxos state is cleaned | `legacy` / `gc_grace` / `repaired` | `legacy` ⚠️ VERIFY | `repaired` with v2 | restart | `system.paxos` size | With v2 | Requires regular repairs |
| `cas_contention_timeout` | Max time to retry a contended LWT | ms | 1000ms | Default | restart | LWT failures | | |
| Serial consistency (per query) | `SERIAL` or `LOCAL_SERIAL` | enum | Java driver: `SERIAL` | `LOCAL_SERIAL` in multi-DC | per-query | Cross-DC round trips | Multi-DC | Linearizable only within the DC |

```yaml
# cassandra.yaml — LWT (4.1+)
paxos_variant: v2
paxos_state_purging: repaired
cas_contention_timeout: 1000ms
```

### C.8 Replication, tokens and hints

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `num_tokens` | vnodes per node | count | 16 (4.0+; was 256 in 3.x) | 16 (or 8–16 on large clusters) | **fixed after bootstrap** | Balance, repair cost | Only at new DC creation | Fewer = cheaper repair, more imbalance |
| `allocate_tokens_for_local_replication_factor` | Balanced token allocation | RF | 3 | Your DC's RF | before bootstrap | Even load | RF ≠ 3 | |
| `partitioner` | Token hash function | class | `Murmur3Partitioner` | Default | **fixed for cluster life** | | Never | |
| `endpoint_snitch` | Topology source | class | `SimpleSnitch` | `GossipingPropertyFileSnitch` | restart; changing it on a live cluster is risky | Replica placement | Always in prod | |
| `dynamic_snitch_badness_threshold` | How much worse a replica must be before avoided | ratio | 1.0 | Default | restart | Read routing | | |
| `hinted_handoff_enabled` | Store hints for down nodes | bool | true | Default | restart; `nodetool disablehandoff` | | | |
| `max_hint_window` | How long to store hints | duration | 3h | 3h; longer only if you can repair quickly | restart; `nodetool setmaxhintwindow` | Disk use, repair need | Longer maintenance windows | Large hint replay storms |
| `hinted_handoff_throttle` | Hint replay rate per thread | KiB/s | 1024 KiB | 2048–4096 KiB on fast networks | restart; `nodetool sethintedhandoffthrottlekb` | Replay speed | | |
| `max_hints_file_size` | Hint file size | MiB | 128 MiB | Default | restart | | | |
| `max_hints_size_per_host` | Cap hints per host | MiB | 0 (no limit) ⚠️ VERIFY | Set a cap, for example 10 GiB | restart | Disk safety | | |
| `auto_hints_cleanup_enabled` | Delete hints for removed nodes | bool | false (4.1+) | `true` | restart | | | |
| `default_keyspace_rf` (4.1+) | RF used when not specified | count | 1 | 3 | restart | | | |

### C.9 Timeouts

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `read_request_timeout` | Coordinator wait for single-partition reads | ms | 5000ms | Default; keep **driver timeout ≥ server timeout** | restart; `nodetool setTimeout read` ⚠️ VERIFY syntax | Failed reads | | Long = threads held |
| `range_request_timeout` | Range scans | ms | 10000ms | Default | restart | | | |
| `write_request_timeout` | Writes | ms | 2000ms | Default | restart | Hints, failures | | |
| `counter_write_request_timeout` | Counter writes | ms | 5000ms | Default | restart | | | |
| `cas_contention_timeout` | LWT retries | ms | 1000ms | Default | restart | | | |
| `truncate_request_timeout` | TRUNCATE | ms | 60000ms | Default | restart | | | |
| `request_timeout` | Other requests | ms | 10000ms | Default | restart | | | |

Note: the Java driver default `basic.request.timeout` is **2 seconds**, which is shorter than the server's 5 s read timeout. A slow read can time out on the client while the server is still working on it. See D.

### C.10 Background jobs (compaction, streaming, snapshots)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `compaction_throughput` | Total compaction I/O cap | MiB/s | 64 MiB/s (4.1, 5.0; 0 = no limit) | 128–256 MiB/s on NVMe; about 16–32× your write rate | restart; `nodetool setcompactionthroughput` | Pending compactions vs foreground latency | Pending compactions grow | Faster = more I/O competition |
| `default_compaction` (5.0) | Strategy for tables that do not set one (also system tables) | block | STCS (if unset) | UCS on new 5.0 clusters (see F.7) | restart | | | |
| `sstable_preemptive_open_interval` | Open partially written SSTables early | MiB | 50 MiB | Default | restart | Page cache churn | | |
| `snapshot_before_compaction` | Snapshot before each compaction | bool | false | **false** | restart | Disk | Never in prod | Fills disk |
| `auto_snapshot` | Snapshot on DROP/TRUNCATE | bool | true | `true` | restart | Safety | | Disk use until cleared |
| `auto_snapshot_ttl` | Auto-expire those snapshots | duration | unset (4.1+) | `30d` | restart | Disk | | |
| `incremental_backups` | Hard-link every new flushed SSTable to `backups/` | bool | false | `true` only if a tool ships and clears them | restart; `nodetool enablebackup` | Disk | With Medusa/backup tool | Fills disk if never cleared |
| `stream_entire_sstables` | Zero-copy streaming | bool | true (4.0+) | Default | restart | Bootstrap speed | | |
| `stream_throughput_outbound` / `entire_sstable_stream_throughput_outbound` / `inter_dc_stream_throughput_outbound` | Streaming caps | MiB/s | 24 MiB/s each (4.1, 5.0) | 100–200 MiB/s for faster bootstraps on good networks | restart; `nodetool setstreamthroughput` | Bootstrap/repair time | Adding nodes | Network saturation |
| `concurrent_merkle_tree_requests` | Limit concurrent repair Merkle trees | count | 0 (no limit) | Default | restart | Repair memory | | |
| `reject_repair_compaction_threshold` | Refuse repair when pending compactions too high | count | disabled (example 1024) | 1024 | restart | Protects node | | |
| `auto_repair:` (block) | Built-in repair scheduler (CEP-37) | block | Disabled; present (commented) in 5.0.9 yaml, needs `-Dcassandra.autorepair.enable=true` ⚠️ VERIFY (backport status and docs per release) | Use Reaper unless you have tested auto-repair | restart | Repair automation | | New feature |

```yaml
# cassandra.yaml — background work on NVMe
compaction_throughput: 128MiB/s
concurrent_compactors: 4
auto_snapshot: true
auto_snapshot_ttl: 30d
snapshot_before_compaction: false
stream_throughput_outbound: 100MiB/s
entire_sstable_stream_throughput_outbound: 200MiB/s
default_compaction:
  class_name: UnifiedCompactionStrategy
  parameters:
    scaling_parameters: T4
```

### C.11 Logging, tracing and auditing

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `logback.xml` levels | Log verbosity | level | INFO for `system.log`, DEBUG for `debug.log` | Default; drop `debug.log` if disk is tight | dynamic via `nodetool setlogginglevel` | Disk I/O | | |
| `gc_log_threshold` / `gc_warn_threshold` | Log GC pauses longer than these | ms | 200ms / 1000ms | Default | restart | | | |
| `trace_type_query_ttl` / `trace_type_repair_ttl` | TTL of trace rows | duration | 1d / 7d | Default | restart | | | |
| `audit_logging_options` | Audit log (4.0+) | block | `enabled: false` | Enable with `included_categories` filter | restart; `nodetool enableauditlog` | Disk, CPU | Compliance | Big logs if not filtered |
| `full_query_logging_options` | Binary log of all queries (4.0+) | block | off | Only for capture/replay tests | `nodetool enablefullquerylog` | Disk, CPU | Workload replay | Heavy |

### C.12 Security

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `authenticator` | Who can log in | class | `AllowAllAuthenticator` (no auth) | `PasswordAuthenticator` (or 5.0 `MutualTlsAuthenticator`) | restart (rolling) | | Always in prod | |
| `authorizer` | What they can do | class | `AllowAllAuthorizer` | `CassandraAuthorizer` | restart | | Always in prod | |
| `role_manager` | Role storage | class | `CassandraRoleManager` | Default | restart | | | |
| `network_authorizer` | Limit roles to DCs | class | `AllowAllNetworkAuthorizer` | `CassandraNetworkAuthorizer` in multi-DC | restart | | | |
| `cidr_authorizer` (5.0) | Limit roles to client CIDR ranges | block | `AllowAllCIDRAuthorizer` ⚠️ VERIFY | Enable for sensitive roles | restart | | | |
| `client_encryption_options` | TLS for clients | block | `enabled: false` | `enabled: true`, `optional: false` | restart; certificates hot-reload (4.0+) | | Always in prod | Small CPU cost |
| `server_encryption_options` | TLS between nodes | block | `internode_encryption: none` | `all` | restart (rolling with `optional: true` first) | | | |
| `dynamic_data_masking_enabled` (5.0) | Column masking | bool | false | `true` where needed | restart | | PII columns | |
| `user_defined_functions_enabled` | UDFs | bool | false | `false` | restart | Security | | Code runs inside the server |
| `transparent_data_encryption_options` | Commit log encryption hooks | block | `enabled: false` | Not a full TDE in OSS; use disk encryption | restart | | | |

Full examples are in section I.

### C.13 Feature flags (experimental and deprecated)

| Parameter | Default | Status | Advice |
|---|---|---|---|
| `materialized_views_enabled` | false | Experimental (since 3.x, disabled by default since 4.0) | Keep off; use app-maintained tables or SAI |
| `sasi_indexes_enabled` | false | Experimental, deprecated in favour of SAI (5.0) | Keep off; migrate to SAI |
| `transient_replication_enabled` | false | Experimental (4.0+) | Keep off |
| `drop_compact_storage_enabled` | false | Only for migrating from COMPACT STORAGE | On only during migration |
| `uuid_sstable_identifiers_enabled` | false (4.1, 5.0) | Cannot be turned back off | Turn on only after reading upgrade notes |
| `storage_compatibility_mode` | `CASSANDRA_4` (5.0) | Gates 5.0 on-disk/messaging features | Move `CASSANDRA_4` → `UPGRADING` → `NONE` after all nodes are on 5.0 (K.7) |
| `automatic_sstable_upgrade` | false | — | Run `nodetool upgradesstables` yourself |

### C.14 Resource limits summary

There is no CPU or memory quota per user or per keyspace in Apache Cassandra. You limit work with: guardrails (C.6), `native_transport_max_concurrent_connections*` (C.3), `native_transport_rate_limiting_enabled` (C.3), timeouts (C.9), and the partition denylist (`partition_denylist_enabled`, 4.1+, default false) which can block reads or writes to known bad partitions. For real isolation, put workloads in separate DCs (G.6) or separate clusters.

**Official docs:** [cassandra.yaml reference](https://cassandra.apache.org/doc/latest/cassandra/managing/configuration/cass_yaml_file.html) · [JVM options](https://cassandra.apache.org/doc/latest/cassandra/managing/configuration/cass_jvm_options_file.html) · [Rack/DC properties](https://cassandra.apache.org/doc/latest/cassandra/managing/configuration/cass_rackdc_file.html) · [Guardrails](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/guardrails.html)

---

## D. Connection Management & Pooling

**The short version.** In Cassandra the **driver is the pooler and the load balancer**. There is no server-side pooler and you should not put a TCP load balancer in front of the nodes. One CQL connection can carry thousands of requests at once (each request gets a *stream id*), so you need very few connections. What you do need is: one long-lived `Session` per application process, a **token-aware, DC-aware** load-balancing policy so each request goes straight to a replica in the local DC, **prepared statements**, and timeouts and retries that match the server.

### D.1 Native connection pooling

| Question | Answer |
|---|---|
| Supported? | **Yes, in every driver** (Native, driver side). The server does not pool client connections. |
| How | The driver discovers every node from `system.peers` / `system.peers_v2`, opens a small pool to each node it may use (nodes in the local DC by default), and sends many concurrent requests over each connection. A separate *control connection* watches schema and topology events. |
| Config | Java: `advanced.connection.pool.local.size`, `pool.remote.size`, `max-requests-per-connection`. Python: `Cluster(...)` executor and connection options. Go: `ClusterConfig.NumConns`. Node.js: `pooling.coreConnectionsPerHost`. |
| Command | Server side: `nodetool clientstats --all`, `SELECT * FROM system_views.clients;` (4.0+) to see who is connected. |

Java driver 4.x defaults (from the Apache Cassandra Java driver 4.19.x `reference.conf`, checked 2026-12-17):

| Option (`datastax-java-driver.` prefix) | Meaning | Unit | Default |
|---|---|---|---|
| `advanced.connection.pool.local.size` | Connections per node in the local DC | count | 1 |
| `advanced.connection.pool.remote.size` | Connections per node in remote DCs (only used if remote nodes are allowed) | count | 1 |
| `advanced.connection.max-requests-per-connection` | In-flight requests per connection | count | 1024 (must be < 32768) |
| `advanced.connection.max-orphan-requests` | Timed-out requests still holding a stream id before the connection is recycled | count | 256 |
| `advanced.connection.connect-timeout` | TCP connect timeout | duration | 5 seconds |
| `advanced.connection.init-query-timeout` | Timeout for handshake queries (`STARTUP`, auth, `USE`) | duration | 5 seconds |
| `advanced.heartbeat.interval` | Idle-connection heartbeat (`OPTIONS` message) | duration | 30 seconds |
| `basic.request.timeout` | Client-side timeout per request (all retries included) | duration | 2 seconds |
| `basic.request.consistency` | Default consistency level | enum | `LOCAL_ONE` |
| `basic.request.serial-consistency` | Serial CL for LWT | enum | `SERIAL` |
| `basic.request.page-size` | Rows per page | rows | 5000 |
| `basic.request.default-idempotence` | Are statements idempotent unless marked? | bool | false |
| `basic.load-balancing-policy.class` | Load balancing | class | `DefaultLoadBalancingPolicy` (token-aware, DC-aware; `slow-replica-avoidance = true`) |
| `advanced.load-balancing-policy.dc-failover.max-nodes-per-remote-dc` | Remote nodes the driver may fail over to | count | 0 (no cross-DC failover) |
| `advanced.reconnection-policy` | Reconnect back-off | class / durations | `ExponentialReconnectionPolicy`, base 1 s, max 60 s |
| `advanced.retry-policy.class` | Retry decisions | class | `DefaultRetryPolicy` |
| `advanced.speculative-execution-policy.class` | Hedged requests | class | `NoSpeculativeExecutionPolicy` |
| `advanced.throttler.class` | Client-side request limit | class | `PassThroughRequestThrottler` (no limit) |
| `advanced.timestamp-generator.class` | Client-side write timestamps | class | `AtomicTimestampGenerator` |
| `advanced.prepared-statements.prepare-on-all-nodes` | Prepare on every node at once | bool | true |

The Java driver 4.x requires `basic.load-balancing-policy.local-datacenter` (or `withLocalDatacenter(...)`) when you give explicit contact points; it refuses to guess the local DC. This is a deliberate safety feature.

### D.2 External poolers

| Question | Answer |
|---|---|
| Supported? | **Not needed and not used.** There is no PgBouncer-style pooler for CQL. |
| How | Pool in the driver. Because one connection multiplexes up to 1024 (Java default) requests, a pool of 1–2 connections per node per process is normally enough. For many short-lived processes (serverless functions, CGI), reuse the session across invocations; for AWS Lambda, create the session outside the handler. |
| Config | n/a |
| Command | n/a |

### D.3 Database proxies and load balancers

| Question | Answer |
|---|---|
| Supported? | **Avoid a generic TCP/HTTP load balancer** in front of Cassandra: it hides the topology, breaks token-aware routing, and adds a hop. A few CQL-aware proxies exist for special cases. |
| How | `cql-proxy` (External tool (OSS), DataStax): lets legacy drivers connect to Astra DB without a secure connect bundle. **ZDM Proxy** (External tool (OSS)): dual-writes to an origin and a target cluster during a zero-downtime migration (K.2). **Stargate** (External tool (OSS)): REST/GraphQL/Document API gateway in front of Cassandra (v2 is in maintenance; Astra's *Data API* is the managed successor) ⚠️ VERIFY (current Stargate status). |
| Config | Proxy-specific YAML or env vars. |
| Command | `docker run datastax/cql-proxy:<tag> --bundle /bundle.zip --username token --password <AstraCS:...>` ⚠️ VERIFY (image tag and flags) |

### D.4 Connection multiplexing (stream ids)

The CQL native protocol is **asynchronous and multiplexed**. Each request frame carries a stream id; the server can answer out of order.

- Protocol v3, v4 and v5 allow **32,768 stream ids per connection** (v1/v2 allowed only 128, which is why old drivers opened many connections).
- Protocol **v5** (Cassandra 4.0+) adds frame checksums and *framing* that lets small messages be batched into one frame; drivers negotiate the highest version both sides support.
- The practical limit per connection is the driver setting (Java: 1024), not the protocol. Raising it rarely helps; if requests queue, the node is busy, not the connection.

So the usual numbers are small: **N app instances × 1–2 connections × nodes in the local DC**. Twenty pods talking to a 12-node DC with `local.size = 1` is 240 connections cluster-wide, about 20 per node, plus one control connection per pod.

### D.5 Idle connection management and timeouts

| Setting | Where | Default | Advice |
|---|---|---|---|
| Driver heartbeat | Java `advanced.heartbeat.interval` | 30 s | Keep. It stops NAT gateways and firewalls from silently dropping idle connections. |
| Server idle timeout | `native_transport_idle_timeout` | disabled | Leave disabled, or set well above the driver heartbeat (for example 120000ms). |
| TCP keepalive | `rpc_keepalive` | true | Keep; also set OS `net.ipv4.tcp_keepalive_time` to 60–300 s (B.5). |
| Client request timeout | Java `basic.request.timeout` | 2 s | Set it **a little above** the server timeout for the operation (`read_request_timeout` 5 s, `write_request_timeout` 2 s) or lower both together. A client timeout shorter than the server's means the server keeps working on requests nobody waits for. |
| Orphaned requests | Java `max-orphan-requests` | 256 | Default; many orphans means timeouts are too tight or nodes overloaded. |

### D.6 Connection reuse in the main drivers

All of these are **Native (driver)** and maintained under the Apache Cassandra project unless stated (DataStax donated the Java, Python, Go-related and Node.js drivers to the ASF in 2023–2025).

| Driver | Latest checked (2026-12-17) | Reuse pattern | Defaults that matter |
|---|---|---|---|
| Java (`org.apache.cassandra:java-driver-core`) | 4.19.4 (3.x is end of life) | One `CqlSession` per app, thread-safe, close on shutdown | Table in D.1 |
| Python (`cassandra-driver`) | 3.30.1 | One `Cluster` + one `Session` per process; create after `fork()` in pre-fork servers (gunicorn, uWSGI) | Load balancing `TokenAwarePolicy(DCAwareRoundRobinPolicy())`, CL `LOCAL_ONE`, `default_timeout` 10 s ⚠️ VERIFY (Python defaults not checked against source) |
| Go (`github.com/apache/cassandra-gocql-driver/v2`) | 2.1.2 | One `*gocql.Session` per app | `NumConns` 2 per host, CL `QUORUM`, `Timeout` 11 s ⚠️ VERIFY (Go defaults; note QUORUM is cluster-wide, set `LOCAL_QUORUM` in multi-DC) |
| Node.js (`cassandra-driver`) | 4.10.0 | One `Client` per app | CL `LOCAL_ONE`, `readTimeout` 12000 ms, 1 core connection per local host ⚠️ VERIFY |
| C# (`CassandraCSharpDriver`), C++, Rust (`scylla` crate works with Cassandra) | — | One `ISession` / session per app | Check each driver's docs ⚠️ VERIFY |

```java
// Java 4.x — one session for the whole app (Spring: make it a singleton bean)
CqlSession session = CqlSession.builder()
    .addContactPoint(new InetSocketAddress("10.0.1.11", 9042))
    .addContactPoint(new InetSocketAddress("10.0.2.11", 9042))
    .withLocalDatacenter("dc1")
    .withAuthCredentials("app_orders", System.getenv("CASS_PASSWORD"))
    .withKeyspace("orders")
    .build();

PreparedStatement ps = session.prepare(
    "SELECT * FROM orders_by_customer WHERE customer_id = ? LIMIT 50");   // prepare ONCE
ResultSet rs = session.execute(ps.bind(customerId).setIdempotent(true)); // bind many times
```

```python
# Python — one Cluster/Session per process
from cassandra.cluster import Cluster, ExecutionProfile, EXEC_PROFILE_DEFAULT
from cassandra.policies import TokenAwarePolicy, DCAwareRoundRobinPolicy
from cassandra import ConsistencyLevel
from cassandra.auth import PlainTextAuthProvider

profile = ExecutionProfile(
    load_balancing_policy=TokenAwarePolicy(DCAwareRoundRobinPolicy(local_dc="dc1")),
    consistency_level=ConsistencyLevel.LOCAL_QUORUM,
    request_timeout=5.0,
)
cluster = Cluster(["10.0.1.11", "10.0.2.11"], port=9042,
                  auth_provider=PlainTextAuthProvider("app_orders", os.environ["CASS_PASSWORD"]),
                  execution_profiles={EXEC_PROFILE_DEFAULT: profile})
session = cluster.connect("orders")
stmt = session.prepare("SELECT * FROM orders_by_customer WHERE customer_id = ? LIMIT 50")
rows = session.execute(stmt, [customer_id])
```

```go
// Go (gocql v2)
cluster := gocql.NewCluster("10.0.1.11", "10.0.2.11")
cluster.Keyspace = "orders"
cluster.Consistency = gocql.LocalQuorum
cluster.PoolConfig.HostSelectionPolicy = gocql.TokenAwareHostPolicy(gocql.DCAwareRoundRobinPolicy("dc1"))
cluster.Timeout = 5 * time.Second
session, err := cluster.CreateSession() // keep for the life of the app; gocql prepares statements automatically
```

**Prepared statements** are the biggest per-request CPU saving: the server parses and plans the query once, the driver sends only the statement id and bound values, and the driver can compute the token from the bound partition key (needed for token-aware routing). Never build CQL strings with values inside them; that fills the prepared-statement cache (`prepared_statements_cache_size`, C.5) and causes "prepared statements discarded" warnings.

**Idempotence, retries and speculative execution.** The Java driver retries only requests marked idempotent (`setIdempotent(true)`, or `default-idempotence = true` if *all* your writes are idempotent). Plain `INSERT`/`UPDATE` of fixed values is idempotent; counter updates, list appends and `now()` are not. Speculative execution (`ConstantSpeculativeExecutionPolicy`) sends a second copy of a slow idempotent read to another replica; it cuts tail latency but adds load, so use a delay near your p99 and `max-executions` of 2–3.

**Client-side throttling.** `ConcurrencyLimitingRequestThrottler` (max concurrent requests + queue) or `RateLimitingRequestThrottler` (requests per second + queue) protect the cluster from a runaway batch job. They are off by default (`PassThroughRequestThrottler`).

### D.7 Connection limits

| Limit | Where | Default | Starting point |
|---|---|---|---|
| Max client connections per node | `native_transport_max_concurrent_connections` | -1 (unlimited) | A ceiling such as 5000, about 2× the expected peak |
| Max per client IP | `native_transport_max_concurrent_connections_per_ip` | -1 | 50–200 |
| Request threads | `native_transport_max_threads` | 128 | Default |
| Bytes in flight (back-pressure) | `native_transport_max_request_data_in_flight` / `_per_ip` | 1/10 of heap / 1/40 of heap ⚠️ VERIFY | Default |
| Server request rate | `native_transport_rate_limiting_enabled`, `native_transport_max_requests_per_second` | false / 1000000 (4.1+) | Enable on shared clusters after testing |
| Amazon Keyspaces | Per connection request rate | About 3,000 CQL requests/s per TCP connection ⚠️ VERIFY | Raise `pool.local.size` (for example 3–9) for high-throughput apps; Keyspaces exposes several endpoints through `system.peers` ⚠️ VERIFY |

### D.8 Connection monitoring

```sql
-- Who is connected, from where, with which driver and protocol (4.0+)
SELECT address, port, username, driver_name, driver_version, protocol_version, request_count, ssl_enabled
FROM system_views.clients;
```

```bash
nodetool clientstats --all          # connections per client, with driver and protocol (4.0+)
nodetool clientstats --by-protocol  # which protocol versions are in use (spot v3/v4 before upgrades)
nodetool tpstats | grep -E "Native-Transport|Pool Name"   # pending/blocked request threads
```

Metrics to watch (JMX `org.apache.cassandra.metrics:type=Client,name=...`): `ConnectedNativeClients`, `connectedNativeClientsByUser`, `RequestsSizeByIpDistribution` ⚠️ VERIFY (exact metric names per version). Driver side (Java, Micrometer or Dropwizard): `pool.open-connections`, `pool.in-flight`, `cql-requests` p99, `throttling.delay`, `errors.request.unsent`.

### D.8a Managed services: how clients connect

| Service | Label | Endpoint and auth | Pooling notes |
|---|---|---|---|
| Amazon Keyspaces | Managed-service only | `cassandra.<region>.amazonaws.com:9142`, **TLS required**; auth with the SigV4 plugin (`aws-sigv4-auth-cassandra-java-driver-plugin` and equivalents for Python/Node/Go) or service-specific credentials ⚠️ VERIFY (plugin names) | Not token-aware in the usual sense; raise connections per endpoint for throughput (D.7). Default CL `LOCAL_ONE` reads are eventually consistent; writes are always stored durably across 3 AZs. |
| Azure Managed Instance for Apache Cassandra | Managed-service only | Real Apache Cassandra nodes in your VNet; normal drivers on 9042 with TLS ⚠️ VERIFY (TLS default) | Same as self-managed. |
| Astra DB | Managed-service only | **Secure connect bundle** (zip with certificates and endpoint) plus an application token (`token` / `AstraCS:...`); newer drivers can download the bundle themselves | Same driver rules; Astra limits per-database request rates on serverless ⚠️ VERIFY (limits). |
| DSE / HCD | Native (paid edition / license) | Same protocol; DSE drivers were merged into the Apache drivers (Java 4.4+) | Same rules. |

### D.9 Sizing rule of thumb (with reasoning)

1. **Start with `pool.local.size = 1`** per node per process. By Little's law, in-flight requests = throughput × latency. A process doing 20,000 req/s at 2 ms has about 40 in flight, spread over all local nodes, far below 1024 per connection.
2. **Raise to 2–4 connections only when** a single connection is CPU-bound in the driver's I/O thread (very high per-process throughput, large payloads), or on Keyspaces where the per-connection request rate is limited.
3. **Server budget.** Total connections per node ≈ app processes × `local.size` + one control connection per process on one node. Keep it well under `native_transport_max_concurrent_connections`, with room for a rolling restart of all apps at once (every client reconnects).
4. **Throttle instead of adding connections.** If a batch job overloads the cluster, set `ConcurrencyLimitingRequestThrottler` (for example `max-concurrent-requests = 256`, `max-queue-size = 10000`). More connections only move the queue into the server.
5. **Timeout ordering:** driver request timeout ≥ server operation timeout; speculative delay < driver timeout; retries only on idempotent statements.

### D.10 Full example: Java driver `application.conf` for a multi-DC cluster

```hocon
# src/main/resources/application.conf — Java driver 4.x, app runs in dc1
datastax-java-driver {
  basic {
    contact-points = [ "10.0.1.11:9042", "10.0.2.11:9042", "10.0.3.11:9042" ]
    session-name = orders-api
    session-keyspace = orders
    load-balancing-policy.local-datacenter = dc1
    request {
      timeout = 5 seconds            # >= server read_request_timeout (5000ms)
      consistency = LOCAL_QUORUM
      serial-consistency = LOCAL_SERIAL
      page-size = 1000               # smaller pages = less heap per request on the coordinator
      default-idempotence = false    # mark idempotent statements explicitly
    }
  }
  advanced {
    auth-provider {
      class = PlainTextAuthProvider
      username = app_orders
      password = ${?CASS_PASSWORD}
    }
    ssl-engine-factory {
      class = DefaultSslEngineFactory
      truststore-path = /etc/orders/truststore.p12
      truststore-password = ${?TRUSTSTORE_PASSWORD}
    }
    connection {
      pool.local.size = 1
      pool.remote.size = 0
      max-requests-per-connection = 1024
      connect-timeout = 5 seconds
    }
    heartbeat.interval = 30 seconds
    reconnection-policy {
      class = ExponentialReconnectionPolicy
      base-delay = 1 second
      max-delay = 60 seconds
    }
    speculative-execution-policy {
      class = ConstantSpeculativeExecutionPolicy
      max-executions = 2
      delay = 50 milliseconds        # about p99 of reads; only idempotent statements
    }
    throttler {
      class = ConcurrencyLimitingRequestThrottler
      max-concurrent-requests = 512
      max-queue-size = 10000
    }
    protocol.compression = lz4       # needs lz4-java on the classpath; saves cross-AZ bytes
    metrics.session.enabled = [ cql-requests, throttling.delay ]
    metrics.node.enabled = [ pool.open-connections, pool.in-flight ]
  }
}
```

**Official docs:** [Java driver configuration reference](https://apache.github.io/cassandra-java-driver/4.19.0/core/configuration/reference/) ⚠️ VERIFY (exact docs URL for 4.19.x) · [Java driver pooling](https://apache.github.io/cassandra-java-driver/4.19.0/core/pooling/) · [Python driver docs](https://docs.datastax.com/en/developer/python-driver/latest/) · [Native protocol spec](https://github.com/apache/cassandra/tree/trunk/doc) · [Keyspaces: connecting](https://docs.aws.amazon.com/keyspaces/latest/devguide/connections.html)

---

## E. Caching & Resource Optimization

**How Cassandra uses memory.** A node has two big memory pools. The **JVM heap** (typically 8–31 GB) holds memtables (by default), the key cache, the counter cache, the prepared-statement cache and per-request objects. **Off-heap memory** holds bloom filters, compression metadata, partition index summaries, the chunk cache (`file_cache_size`) and, optionally, memtables and the row cache. Everything else on the machine is the **OS page cache**, which caches SSTable data files. Cassandra relies heavily on the page cache, which is why the production guide says not to give more than about half of RAM to the heap.

### E.1 Key cache

| Question | Answer |
|---|---|
| Supported? | **Native.** On by default. |
| What it caches | Partition key → position of that partition in the SSTable data file (for the classic `BIG` format). It saves one index lookup per SSTable per read. |
| Config | `key_cache_size` (C.5; default empty = min(5% of heap, 100 MiB)), `key_cache_save_period` (default 4h), per-table `caching = {'keys': 'ALL'}` (default). Reload: restart, or `nodetool setcachecapacity <key> <row> <counter>` (MiB, runtime only). |
| Command | `nodetool info` (lines "Key Cache: entries, size, capacity, hits, requests, recent hit rate"). |

A hit rate above 0.85–0.90 is normal for skewed workloads. A low hit rate with a uniform-random key pattern is expected and not worth fixing with more heap. With the newer **BTI** SSTable format (5.0, `sstable: selected_format: bti`), the trie index makes the key cache much less important; BTI does not use the key cache ⚠️ VERIFY (exact BTI/key-cache interaction).

### E.2 Row cache

| Question | Answer |
|---|---|
| Supported? | **Native**, **off by default** (`row_cache_size: 0MiB`). |
| What it caches | Whole partitions (or the first N rows of them) off-heap. |
| Config | `row_cache_size` (MiB, restart), `row_cache_class_name` (default `org.apache.cassandra.cache.OHCProvider`), per-table `caching = {'keys':'ALL','rows_per_partition':'100'}` (per-table, `ALTER TABLE`). |
| When it helps | Small, very hot, read-mostly partitions that are rarely updated (reference data, feature flags). |
| When it hurts | Anything write-heavy: each write invalidates the cached partition. Large partitions waste memory. |

Most teams leave the row cache off and rely on the page cache plus an application cache (Redis, Caffeine) for truly hot items.

### E.3 Chunk cache (`file_cache_size`)

The chunk cache holds **decompressed** chunks of SSTable data off-heap, so repeated reads of the same chunk skip decompression. Default: min(1/4 of heap, 512 MiB) (C.5). Raising it to 1–2 GiB can help read-heavy, compressed tables with a hot working set; it competes with the page cache for RAM. Watch `org.apache.cassandra.metrics:type=Cache,scope=ChunkCache,name=HitRate`.

### E.4 Counter cache

Caches counter values to make counter updates cheaper (a counter update is a read-before-write on the leader replica). Default min(2.5% of heap, 50 MiB). Only matters if you use counters; `counter_cache_save_period` 7200s.

### E.5 OS page cache

Cassandra does not have its own block buffer pool like PostgreSQL's `shared_buffers`. Leave plenty of RAM for the kernel page cache:

- Heap ≤ 31 GB (compressed oops) and roughly ≤ 50% of RAM; the rest is page cache and off-heap structures.
- Disable swap (`swapoff -a`) or set `vm.swappiness = 1`; a swapping JVM pauses badly.
- Set read-ahead low on SSD/NVMe (`blockdev --setra 8 /dev/nvme0n1` = 4 KiB) so random reads don't pull in useless data ⚠️ VERIFY (the production guide's current recommended value).
- `disk_access_mode` (4.1: `auto`/`mmap`/`mmap_index_only`/`standard`; 5.0 default `mmap_index_only` ⚠️ VERIFY) controls whether data and index files are memory-mapped.

### E.6 Prepared statement and auth caches

| Cache | Default | Notes |
|---|---|---|
| Prepared statements | `prepared_statements_cache_size` = max(1/256 of heap, 10 MiB) | Evictions (`PreparedStatementsEvicted` metric) mean apps are preparing statements with values inlined. Fix the app, don't grow the cache. |
| Roles / permissions / credentials | `roles_validity`, `permissions_validity`, `credentials_validity` = 2000ms; `*_update_interval` and `*_cache_max_entries` | Raise validity (for example 60000–300000ms) on busy clusters with authentication on, so each request does not read `system_auth` at QUORUM-like cost. Trade-off: revoked access takes up to that long to apply. Clear with `nodetool invalidaterolescache`, `invalidatepermissionscache`, `invalidatecredentialscache` (4.1+). |

### E.7 Bloom filters

Each SSTable has a bloom filter that answers "is this partition *possibly* here?" so reads skip SSTables that definitely don't have the key.

- Per-table `bloom_filter_fp_chance`: default **0.01** (STCS/UCS) and **0.1** for LCS tables ⚠️ VERIFY (LCS default). Lower = fewer wasted disk reads but more off-heap memory.
- Check `nodetool tablestats <ks>.<table>`: "Bloom filter false ratio" and "Bloom filter off heap memory used".
- For write-only / rarely read tables (logs, audit), raising it to 0.1 saves memory.
- A change applies to new SSTables only; run `nodetool upgradesstables -a <ks> <table>` to rebuild old ones.

### E.8 Compression

| Setting | Default | Choice |
|---|---|---|
| Table `compression` class | `LZ4Compressor` | LZ4 for most tables (fast). `ZstdCompressor` (4.0+) for cold or large tables where disk costs more than CPU (often 20–40% smaller than LZ4 ⚠️ VERIFY for your data). `DeflateCompressor` is older and slow. `{'enabled': false}` only for already-compressed blobs. |
| `chunk_length_in_kb` | 16 KiB (4.0+; was 64 in 3.x) | Small (4–16 KiB) for random reads of small rows; larger (64 KiB) for scans and better ratio. |
| Commitlog compression | off (`commitlog_compression` commented out) | Enable LZ4 if the commitlog disk is the bottleneck. |
| Inter-node | `internode_compression: dc` | Keep `dc` (compress only cross-DC traffic) or `all` if cross-AZ bytes cost money. |
| Client protocol | Driver option (Java `advanced.protocol.compression = lz4`) | Saves network for large result sets; costs some CPU. |

```sql
ALTER TABLE events.raw WITH compression = {'class': 'ZstdCompressor', 'compression_level': 3, 'chunk_length_in_kb': 64};
-- existing SSTables keep the old codec until rewritten:
-- nodetool upgradesstables -a events raw
```

### E.9 Memtables

- `memtable_heap_space` / `memtable_offheap_space`: default 1/4 of heap each (C.4).
- `memtable_allocation_type`: default `heap_buffers` ⚠️ VERIFY (5.0 yaml default); `offheap_objects` moves cell data off-heap and reduces GC pressure on write-heavy nodes.
- 5.0 adds pluggable memtables: `memtable: configurations: trie: class_name: TrieMemtable` and per-table `WITH memtable = 'trie'`. The trie memtable is much denser and reduces GC; it is the recommended choice for new 5.0 tables ⚠️ VERIFY (whether it is default in 5.0 vs 6.0).
- `memtable_flush_writers`: default 2 per data directory on SSD ⚠️ VERIFY; raise if `nodetool tpstats` shows `MemtableFlushWriter` pending.

### E.10 TTL as a resource tool

`default_time_to_live` (per table, seconds) or `USING TTL` (per write) expires data automatically. Expired cells become tombstones and are removed by compaction after `gc_grace_seconds`. Pair TTL with **TWCS** (F.7) so whole SSTables expire and are dropped without a rewrite. Don't mix TTL and non-TTL data, or different TTLs, in one TWCS table: old SSTables can't be dropped while they hold one long-lived row.

### E.11 Other resource optimizations

- **Heap and GC.** 4.1 ships G1 as the default on Java 11; 5.0 supports Java 11 and 17 and its `jvm17-server.options` uses G1 ⚠️ VERIFY. Typical starting point: `-Xms`=`-Xmx` = 16–24 GB, `-XX:MaxGCPauseMillis=300` (G1) — or try **ZGC/Shenandoah** on Java 17 for low pause times with larger heaps. Measure with GC logs (`-Xlog:gc*`) and `nodetool gcstats`.
- **Off-heap index summary** (`index_summary_capacity`, default 5% of heap) and `index_summary_resize_interval` (60m) for the BIG format.
- **Concurrency pools:** `concurrent_reads` (32), `concurrent_writes` (32), `concurrent_counter_writes` (32) ⚠️ VERIFY defaults; production guide formulas: reads ≈ 16 × number of data drives, writes ≈ 8 × CPU cores.
- **Trickle fsync** (`trickle_fsync: true` on SSD) smooths I/O during flushes.

**Official docs:** [cassandra.yaml reference](https://cassandra.apache.org/doc/latest/cassandra/managing/configuration/cass_yaml_file.html) · [Compression](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compression.html) · [Bloom filters](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/bloom_filters.html) · [Production recommendations](https://cassandra.apache.org/doc/latest/cassandra/getting-started/production.html)

---

## F. Performance Tuning

### F.1 Order of attack

1. **Data model first.** Most Cassandra performance problems are model problems: a query that is not served by one partition, an unbounded partition, a secondary index on a high-cardinality column, or queue-like delete patterns. No `cassandra.yaml` setting fixes these.
2. **Driver second.** Token-aware, DC-aware routing; prepared statements; sane page size; async calls; one session (D).
3. **Compaction strategy third.** Match it to the workload (F.7). Wrong compaction = high read latency or 2× disk.
4. **Consistency level and replication.** `LOCAL_QUORUM` vs `QUORUM` changes cross-DC latency on every request (G.2).
5. **JVM/GC and caches.** Heap size, G1 vs ZGC, memtable type (E.9, E.11).
6. **Hardware and OS.** NVMe, `noop`/`none` I/O scheduler, read-ahead, no swap, THP off (B.5).

### F.2 Query optimization basics (query-first modelling)

- **One query → one table.** Design a table for each read pattern, keyed so that the read hits **one partition**. Duplicate data across tables (denormalise) and write to all of them (logged batch if they must stay in sync, F.9).
- **Partition key** decides placement; **clustering columns** decide sort order inside the partition. Reads should give the full partition key and a range/prefix of clustering columns.
- **Bound partitions.** Aim for partitions under about 100 MB and under about 100,000 rows (guardrail `partition_size_warn_threshold` can alert, C.12). Add a time bucket (`day`, `month`) or a hash bucket to the partition key when one entity can grow forever.
- **Avoid `ALLOW FILTERING`** in production queries: it scans and filters. Guardrail `allow_filtering_enabled: false` blocks it.
- **Avoid `IN` on partition keys with many values**: the coordinator fans out; issue parallel async queries from the client instead. Guardrail `partition_keys_in_select_fail_threshold`.
- **Avoid read-before-write.** Use upserts; Cassandra writes are blind. Use LWT (`IF NOT EXISTS`) only when you truly need compare-and-set (F.12).
- **Select only the columns you need** and use `LIMIT` / `PER PARTITION LIMIT`.
- **Page large results** (`page-size`), never fetch everything at once.

```sql
-- Bad: unbounded partition (all orders for a busy merchant forever)
CREATE TABLE orders_by_merchant (merchant_id uuid, order_ts timestamp, order_id uuid, total decimal,
  PRIMARY KEY ((merchant_id), order_ts, order_id)) WITH CLUSTERING ORDER BY (order_ts DESC, order_id ASC);

-- Better: bucket by day; one partition = one merchant-day
CREATE TABLE orders_by_merchant_day (merchant_id uuid, day date, order_ts timestamp, order_id uuid, total decimal,
  PRIMARY KEY ((merchant_id, day), order_ts, order_id)) WITH CLUSTERING ORDER BY (order_ts DESC, order_id ASC);
```

### F.3 Index types

| Index | Label | Since | Use when | Avoid when |
|---|---|---|---|---|
| Primary key (partition + clustering) | Native | always | Always the first choice | — |
| Legacy secondary index (2i, `CREATE INDEX`) | Native | 0.7 | Low-cardinality column **and** the query also restricts the partition key | Cluster-wide queries on large tables; high- or very-low-cardinality columns |
| SASI (`USING 'org.apache.cassandra.index.sasi.SASIIndex'`) | Native, **experimental, disabled by default** (`sasi_indexes_enabled: false`) | 3.4 | Don't start new work on it | Always; deprecated in favour of SAI in 5.0 ⚠️ VERIFY (formal deprecation) |
| **Storage-Attached Index (SAI)** (`USING 'sai'`) | Native | **5.0** (DSE 6.8.3+/Astra earlier) | Filtering on non-key columns, numeric ranges, combining several indexed columns with `AND`, vector search | Very high write rates where index cost matters; queries without partition key on huge tables still touch every node |
| Vector index (SAI on `vector<float, n>`) | Native | 5.0 | ANN similarity search (`ORDER BY v ANN OF [...] LIMIT k`) | Exact-match lookups |
| Materialized views | Native, **experimental, disabled by default** (`materialized_views_enabled: false`) | 3.0 | Avoid in production; maintain your own denormalised tables | Production: known consistency issues between base and view |

```sql
-- 5.0: SAI index on a non-key column
CREATE INDEX orders_status_sai ON shop.orders_by_customer (status) USING 'sai';
SELECT * FROM shop.orders_by_customer WHERE customer_id = ? AND status = 'SHIPPED';   -- good: partition + index

-- 5.0: make SAI the default for CREATE INDEX without USING (yaml, restart)
-- default_secondary_index: sai
-- default_secondary_index_enabled: true

-- Vector search (5.0)
CREATE TABLE docs (id uuid PRIMARY KEY, body text, emb vector<float, 768>);
CREATE INDEX docs_emb ON docs (emb) USING 'sai' WITH OPTIONS = {'similarity_function': 'COSINE'};
SELECT id, body FROM docs ORDER BY emb ANN OF ? LIMIT 10;
```

SAI shares one index per SSTable (attached to its lifecycle) so it costs far less disk and write work than legacy 2i. Its guardrails (`sai_sstable_indexes_per_query_warn_threshold`, string term size limits, C.12) stop runaway queries.

### F.4 Reading an execution plan (TRACING, annotated)

Cassandra has no `EXPLAIN`. Use **request tracing**: it records every step on every node into `system_traces`.

```text
cqlsh:shop> TRACING ON;
cqlsh:shop> SELECT * FROM orders_by_customer WHERE customer_id = 6a0b... LIMIT 50;

 activity                                                          | source    | source_elapsed
-------------------------------------------------------------------+-----------+---------------
 Execute CQL3 query                                                | 10.0.1.11 |      0
 Parsing SELECT ... [Native-Transport-Requests-1]                  | 10.0.1.11 |    180   <- not prepared? parsing each time
 Read-repair DC_LOCAL / speculative retry ...                      | 10.0.1.11 |    260
 reading data from /10.0.1.12                                      | 10.0.1.11 |    300   <- coordinator is NOT a replica (driver not token-aware)
 Executing single-partition query on orders_by_customer            | 10.0.1.12 |     70
 Acquiring sstable references                                      | 10.0.1.12 |     90
 Skipped 3/9 non-slice-intersecting sstables, included 1 due to tombstones | 10.0.1.12 | 150
 Merged data from memtables and 6 sstables                         | 10.0.1.12 |   2400   <- 6 SSTables per read: compaction behind or wrong strategy
 Read 50 live rows and 4812 tombstone cells                        | 10.0.1.12 |   2600   <- tombstones! see N.1
 Enqueuing response to /10.0.1.11                                  | 10.0.1.12 |   2650
 Request complete                                                  | 10.0.1.11 |   3100
```

What to look for: (1) coordinator not a replica → fix driver routing; (2) "Merged data from … N sstables" with N > 4 → compaction (F.7, `nodetool tablehistograms` "SSTables" column); (3) "tombstone cells" → data model or TTL/delete pattern; (4) a remote DC in the source column → wrong CL or LB policy.

Tracing costs extra writes; use `TRACING ON` in cqlsh, or the driver's `setTracing(true)` on a sample, or probabilistic tracing `nodetool settraceprobability 0.001` for a short time.

> ⚠️ Danger: `nodetool settraceprobability` above about 0.01 on a busy cluster adds a lot of write load to `system_traces`. Set it back to `0` when finished.

### F.5 Slow query analysis

| Tool | Version | How |
|---|---|---|
| Slow query log | 3.10+ | `slow_query_log_timeout` (default 500ms) logs "operations were slow" to `debug.log` with the CQL text |
| Virtual tables | 4.0+ | `system_views.queries` (running now), `system_views.thread_pools`, `system_views.clients`, `system_views.settings` |
| Partition and latency histograms | all | `nodetool tablehistograms ks.table` (p50–max latency, partition size, cell count, SSTables per read); `nodetool proxyhistograms` (coordinator view) |
| Top partitions | 4.0+ | `nodetool toppartitions ks table 10000` samples hot partitions for 10 s; 4.1+ also records large/tombstone-heavy partitions in `system.top_partitions` ⚠️ VERIFY |
| Full query log (FQL) | 4.0+ | `nodetool enablefullquerylog --path /var/log/cassandra/fql`; replay with `fqltool`; heavy, use briefly |
| Audit log | 4.0+ | Also records queries (I.7) |

### F.6 Partitioning (data distribution)

- **Partitioner:** `Murmur3Partitioner` (default; don't change after data is loaded). `ByteOrderedPartitioner` leads to hot spots, avoid it.
- **vnodes:** `num_tokens: 16` (4.0+ default) plus `allocate_tokens_for_local_replication_factor: 3` gives an even spread with fewer tokens than the old default of 256, which makes repair and streaming faster. Changing `num_tokens` on an existing node is not possible; build a new DC with the new value and migrate (G.1).
- **Hot partitions** (one celebrity key) cannot be fixed by adding nodes; split the key with a bucket suffix and read buckets in parallel.
- **Check balance:** `nodetool status <keyspace>` "Owns (effective)" should be within a few percent across nodes.

### F.7 Compaction strategies (STCS, LCS, TWCS, UCS)

Compaction merges SSTables to remove overwritten and deleted data and to keep reads touching few files. Strategy is **per table** (`ALTER TABLE ... WITH compaction = {...}`, online; a strategy change rewrites data in the background).

| Strategy | Label / since | Best for | Read cost | Write amplification | Disk headroom needed | Watch out for |
|---|---|---|---|---|---|---|
| **STCS** SizeTieredCompactionStrategy | Native, default in 4.x | Write-heavy, insert-mostly, rarely read | Higher: a partition can be spread over many SSTables | Low | Up to 50% free disk for big merges | Large overlapping SSTables, slow tombstone purge |
| **LCS** LeveledCompactionStrategy | Native | Read-heavy, update-heavy, need predictable reads | Low: ~90% of reads touch 1 SSTable | High (about 10× data rewritten) | ~10% | Can fall behind on heavy writes ("L0 pile-up") |
| **TWCS** TimeWindowCompactionStrategy | Native, 3.0.8+ | Time series with TTL, append-only, written in time order | Good when queries hit recent windows | Low | Size of one window | Out-of-order writes, deletes, mixed TTLs, read repair copying old data into new windows |
| **UCS** UnifiedCompactionStrategy | Native, **5.0** | Almost everything; can behave like STCS (tiered) or LCS (levelled) via one `scaling_parameters` knob; parallel sharded compactions | Tunable | Tunable | Lower than STCS (sharding) | New: test before migrating large tables |
| DTCS DateTieredCompactionStrategy | **Removed in 4.0** (deprecated 3.x) | — | — | — | — | Migrate to TWCS |

```sql
-- LCS for a read-heavy lookup table
ALTER TABLE shop.customers WITH compaction = {'class': 'LeveledCompactionStrategy', 'sstable_size_in_mb': 160};

-- TWCS for a 30-day-TTL time series, one window per day
ALTER TABLE iot.readings WITH compaction = {
  'class': 'TimeWindowCompactionStrategy',
  'compaction_window_unit': 'DAYS', 'compaction_window_size': 1 }
  AND default_time_to_live = 2592000           -- 30 days, seconds
  AND gc_grace_seconds = 10800;                -- 3 h: only if you never delete explicitly and repair within that window

-- UCS (5.0): 'T4' = tiered (STCS-like, fan-out 4); 'L10' = levelled (LCS-like); 'N' = in between
ALTER TABLE shop.orders WITH compaction = {'class': 'UnifiedCompactionStrategy', 'scaling_parameters': 'T4'};
ALTER TABLE shop.customers WITH compaction = {'class': 'UnifiedCompactionStrategy', 'scaling_parameters': 'L10'};
```

5.0 can make UCS the default for new tables in `cassandra.yaml` (`default_compaction: class_name: UnifiedCompactionStrategy`) ⚠️ VERIFY (yaml key spelling). Other UCS options: `target_sstable_size` (default 1 GiB), `base_shard_count` (default 4), `min_sstable_size` ⚠️ VERIFY defaults.

Node-level compaction knobs (C.7): `compaction_throughput` (64 MiB/s default; `nodetool setcompactionthroughput 0` = unthrottled, runtime), `concurrent_compactors` (default min(disks, cores) capped 2–8 ⚠️ VERIFY), `nodetool compactionstats -H` to see pending work.

> ⚠️ Danger: switching a large STCS table to LCS rewrites the whole table through L0 and can saturate disk I/O for hours. Do it one node at a time with `nodetool disableautocompaction`/`enableautocompaction` planning, or on a replica DC first, and keep `compaction_throughput` throttled.

### F.8 Parallelism

- Cassandra parallelises across nodes, not within a query. Scale reads by issuing **many async single-partition queries** in parallel from the client (bounded by a throttler).
- Full-table scans: split the token range into sub-ranges (`WHERE token(pk) > ? AND token(pk) <= ?`) and run them in parallel against the owning replicas, as Spark Cassandra Connector and DSBulk do.
- Server pools: `concurrent_reads`, `concurrent_writes`, `concurrent_compactors`, `native_transport_max_threads` (E.11, C.3).

### F.9 Batching and bulk loading

| Pattern | Good? | Why |
|---|---|---|
| **Unlogged batch, same partition** | Yes | One mutation to one replica set; atomic and isolated within the partition |
| **Logged batch, several tables for the same entity** (denormalised copies) | Yes, small ones | Guarantees all-or-eventually-all; costs a batchlog write on 2 extra nodes |
| **Batch of many unrelated partitions "for speed"** | **No** | The coordinator has to fan out to many replicas; it is slower than async single writes and can overload the coordinator. Guardrails warn at `batch_size_warn_threshold` 5 KiB and fail at `batch_size_fail_threshold` 50 KiB; `unlogged_batch_across_partitions_warn_threshold` 10 |

Bulk loading options:

- **DSBulk** (External tool (OSS), Apache-licensed): CSV/JSON load/unload/count at high speed; the usual choice. `dsbulk load -url data.csv -k shop -t orders -h 10.0.1.11 -maxConcurrentQueries 32`.
- **`sstableloader`** / **`CQLSSTableWriter`** (Native): build SSTables offline and stream them in; fastest for very large loads. `nodetool import` (4.0+) loads SSTables placed on a node's disk.
- **Cassandra Analytics** (Native-adjacent, Apache Cassandra subproject, Spark bulk reader/writer through **Sidecar** 0.3.0) for Spark jobs that write SSTables directly.
- **Spark Cassandra Connector** (External tool (OSS)) for ETL.
- `COPY FROM` in cqlsh: fine for small files (< a few million rows).

### F.10 Cleanup and compaction maintenance

- `nodetool cleanup` after adding nodes (removes data the node no longer owns) — see K.5.
- `nodetool garbagecollect` (single-SSTable tombstone purge) and `nodetool compact` (major compaction) are emergency tools.

> ⚠️ Danger: `nodetool compact` on an STCS table makes one huge SSTable that will not be compacted again for a long time, and needs free disk equal to the table size. Prefer `nodetool compact --split-output` (STCS) or targeted `nodetool garbagecollect`, or fix the strategy.

### F.11 Statistics

Cassandra does not keep optimizer statistics (there is no cost-based optimizer for CQL). What exists is **SSTable metadata** (min/max timestamps, tombstone drop-time histograms, partition size estimates) used by compaction and reads. Inspect with `sstablemetadata <file>-Data.db` and `nodetool tablestats`. `system.size_estimates` / `system.table_estimates` (4.0+) feed Spark split sizing; they refresh every `size_estimates_update_interval` (5m ⚠️ VERIFY).

### F.12 Conflicts and lightweight transactions (LWT)

- **Normal writes:** last-write-wins by cell timestamp. Clocks must be synced (chrony/NTP); the driver's `AtomicTimestampGenerator` sets timestamps client-side.
- **LWT** (`INSERT ... IF NOT EXISTS`, `UPDATE ... IF col = ?`): Paxos consensus; about 4 round trips with `paxos_variant: v1` (default in 4.1 and 5.0). **Paxos v2** (4.1+, `paxos_variant: v2`) halves round trips for many cases and needs `paxos_state_purging: repaired` plus regular Paxos repair ⚠️ VERIFY (exact migration steps). Use `LOCAL_SERIAL` in multi-DC.
- **Accord** (general-purpose ACID transactions, `BEGIN TRANSACTION ... COMMIT TRANSACTION`, CEP-15) is in **6.0-alpha1 only**; not for production as of 2026-12-17.
- **Counters:** not idempotent; retries can over-count. Keep them in separate tables.

### F.13 Read/write path tuning

| Lever | Setting | Notes |
|---|---|---|
| Speculative retry (server) | per-table `speculative_retry` default `'99p'` | Coordinator asks another replica if the first is slower than p99. `'50ms'`, `'NONE'`, `'MIN(99p,50ms)'` (4.0+) also valid. |
| Read repair | per-table `read_repair` default `'BLOCKING'` (4.0+); `'NONE'` allowed for TWCS/append-only tables | `read_repair_chance` and `dclocal_read_repair_chance` were **removed in 4.0** |
| Commit log | `commitlog_sync: periodic` (10000ms), `commitlog_segment_size` 32 MiB | `group` / `batch` modes trade latency for durability |
| Hinted handoff | `max_hint_window` 3h, `hinted_handoff_throttle` 1024 KiB | Outages longer than the window need repair |
| Timeouts | C.9 | Lower timeouts fail fast but raise error rates |

### F.14 Storage layout and compression

- **Separate the commitlog** onto its own disk only on spinning disks; on NVMe one device is fine.
- **Several data directories** (`data_file_directories`) spread I/O; JBOD failure policy `disk_failure_policy: stop` (default) ⚠️ VERIFY vs `best_effort`.
- **SSTable format:** 5.0 adds **BTI** (`sstable: selected_format: bti`), a trie-based format with smaller, faster indexes; `big` remains default for compatibility. Switching is per node (new SSTables only) and needs `storage_compatibility_mode: NONE` (K.7) ⚠️ VERIFY.
- Keep **≤ 2–4 TB of data per node** (production guide wording varies); bigger nodes make streaming, repair and replacement slow.
- Compression: E.8.

**Official docs:** [Data modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html) · [Compaction overview](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/overview.html) · [UCS](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/ucs.html) · [SAI overview](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/indexing/sai/sai-overview.html) · [Vector search](https://cassandra.apache.org/doc/latest/cassandra/vector-search/overview.html) · [nodetool](https://cassandra.apache.org/doc/latest/cassandra/managing/tools/nodetool/nodetool.html)

---

## G. Scalability & High Availability

### G.1 Scaling options

| Option | Label | How | Notes |
|---|---|---|---|
| **Add nodes (scale out)** | Native | Start a new node with the same `cluster_name`, seeds and snitch; it bootstraps (streams its token ranges). Then `nodetool cleanup` on the old nodes. | Add one node at a time (or several with `-Dcassandra.consistent.rangemovement=true` defaults). With 16 vnodes and token allocation, each new node takes an even share. |
| **Remove nodes** | Native | `nodetool decommission` on the leaving node (streams its data away) | Needs enough free disk on the remaining nodes. |
| **Replace a dead node** | Native | Start the new node with `-Dcassandra.replace_address_first_boot=<dead_ip>` | Faster than remove + add. |
| **Scale up** | Native | Bigger instances, rolling restart | Limited by heap ≤ 31 GB and data-per-node guidance (F.14). |
| **Add a data center** | Native | New DC nodes with `auto_bootstrap: false`, `ALTER KEYSPACE` to add the DC, then `nodetool rebuild -- <source_dc>` on each new node | Also the way to change `num_tokens`, instance type, or move clouds without downtime. |
| **Amazon Keyspaces** | Managed-service only | Serverless; partitions scale automatically. Limits per partition: about 3,000 RCU/s and 1,000 WCU/s ⚠️ VERIFY | No nodes to manage; hot partitions still throttle. |
| **Azure Managed Instance** | Managed-service only | Change node count / SKU per data center in the portal or `az managed-cassandra datacenter update --node-count` ⚠️ VERIFY | Real Cassandra underneath. |
| **Astra DB serverless** | Managed-service only | Automatic | Per-database guardrails and rate limits apply. |

> ⚠️ Danger: `nodetool removenode <host-id>` (for a dead node you cannot replace) re-streams from the remaining replicas, and `nodetool assassinate <ip>` forcibly removes a node from gossip **without** streaming. Assassinate can lose the only copies of data written at CL ONE. Use it only when `removenode` is stuck, and run a full repair afterwards.

### G.2 Replication and consistency levels

```sql
-- Production: NetworkTopologyStrategy, RF 3 per DC (with 3 racks/AZs per DC)
CREATE KEYSPACE shop WITH replication = {'class': 'NetworkTopologyStrategy', 'dc1': 3, 'dc2': 3};
-- SimpleStrategy is only for single-DC test clusters.
```

| CL | Replicas that must answer (RF 3 per DC, 2 DCs) | Typical use |
|---|---|---|
| `ONE` / `LOCAL_ONE` | 1 (any / local DC) | Logs, metrics, caches; reads may be stale |
| `QUORUM` | 4 of 6 across all DCs | Rarely right in multi-DC: adds WAN latency |
| **`LOCAL_QUORUM`** | 2 of 3 in the local DC | **Default choice** for both reads and writes: strong in-DC consistency (R + W > RF) |
| `EACH_QUORUM` | 2 of 3 in **every** DC (writes only) | Writes that must be in every region before ack |
| `ALL` | 6 of 6 | Almost never; any node down = failure |
| `SERIAL` / `LOCAL_SERIAL` | Paxos quorum | Lightweight transactions |
| `ANY` | Even a hint counts (writes) | Avoid |

The **rule**: if read CL + write CL > RF (within the scope you care about), reads see the latest acknowledged write. `LOCAL_QUORUM` + `LOCAL_QUORUM` with RF 3 gives 2 + 2 > 3.

Guardrails can block risky CLs: `read_consistency_levels_disallowed`, `write_consistency_levels_disallowed` (4.1+), and `minimum_replication_factor_fail_threshold` (5.0) ⚠️ VERIFY.

> ⚠️ Danger: lowering RF (`ALTER KEYSPACE ... 'dc1': 2`) or changing `endpoint_snitch` / rack names on a live cluster changes which nodes own which data. Reads can miss data until you repair (RF increase) or clean up (RF decrease). Change the snitch only to one that yields the same DC/rack names, and run `nodetool repair -full` after RF increases.

**Keyspaces:** always 3 copies across 3 AZs; reads support `LOCAL_ONE`, `LOCAL_QUORUM`, `ONE`; writes are always `LOCAL_QUORUM` ⚠️ VERIFY. **Astra:** fixed RF 3; CL `ONE` / `LOCAL_QUORUM` etc. supported, `ALL`/`EACH_QUORUM` behaviours limited ⚠️ VERIFY.

### G.3 Failover

There is no primary to fail over: every replica accepts reads and writes. When a node dies:

1. The driver marks it down and stops routing to it (reconnects with back-off, D.1).
2. Coordinators store **hints** for it up to `max_hint_window` (3h).
3. Requests keep succeeding as long as enough replicas answer for the CL (with RF 3 and `LOCAL_QUORUM`, one node per replica set can be down).
4. When it comes back, hints replay; if it was down longer than the hint window, run `nodetool repair` on it.

**DC failover** is an application decision: the Java driver's default `max-nodes-per-remote-dc = 0` means no automatic cross-DC failover (so `LOCAL_*` guarantees stay meaningful). Fail over by re-pointing the app (DNS, config) to the other DC's `local-datacenter`, or enable `dc-failover` with `allow-for-local-consistency-levels` if you accept the trade-off.

### G.4 Load balancing

Done by the driver (D): token-aware routing to a replica, DC-aware to stay local, slow-replica avoidance. On the server, `dynamic_snitch` (default true) steers coordinator reads away from slow replicas. No external load balancer is needed (D.3).

### G.5 Write scaling

Writes scale linearly with nodes because every node owns a slice of the token ring. Limits are per partition (one partition lives on RF nodes) and per node (commitlog + memtable flush + compaction throughput). For very high write rates: TWCS or UCS tiered, `memtable_allocation_type: offheap_objects` or trie memtables (5.0), faster disks, and spread writes across partitions.

### G.6 Multi-region and workload isolation (analytics DC)

- **Active-active multi-region:** one DC per region, `NetworkTopologyStrategy`, `LOCAL_QUORUM`, each app talks to its local DC. Conflict resolution is last-write-wins, so design keys so that one entity is normally written in one region.
- **Analytics DC:** add a separate logical DC (for example `analytics`) with its own nodes and RF; point Spark or Cassandra Analytics jobs at it with `LOCAL_ONE`/`LOCAL_QUORUM` there. Heavy scans then never touch the OLTP nodes. The same pattern isolates search (DSE Search, paid) or backup reads.
- **Keyspaces multi-Region replication** (Managed-service only, 2023+): active-active tables across AWS Regions, last-writer-wins ⚠️ VERIFY (supported Regions and limits).
- **Astra multi-region** (Managed-service only): add regions to a database in the console.
- **Azure MI**: hybrid clusters that span on-premises Cassandra and Azure-managed DCs (common migration path).

### G.7 Backup, restore and PITR

| Method | Label | What you get | RPO |
|---|---|---|---|
| `nodetool snapshot` | Native | Hard links to current SSTables on each node (instant, no extra space until compaction removes the originals) | Time of the snapshot |
| `incremental_backups: true` | Native | Hard link to every newly flushed SSTable in `backups/` | Last flush |
| Commit log archiving (`commitlog_archiving.properties`) | Native | Archived commitlog segments; replay to a timestamp with `restore_point_in_time` | Seconds to minutes (**PITR**) |
| **Medusa** (cassandra-medusa) | External tool (OSS) | Cluster-wide snapshots uploaded to S3/GCS/Azure, differential, restore to same or different cluster; used by K8ssandra | Backup interval |
| DataStax OpsCenter backup | External tool (commercial, DSE) | GUI-driven backups | Backup interval |
| **Amazon Keyspaces PITR** | Managed-service only | Continuous backups, restore any second in the last 35 days to a new table ⚠️ VERIFY | Seconds |
| **Azure MI backups** | Managed-service only | Automatic periodic backups with configurable interval and retention ⚠️ VERIFY | Interval |
| **Astra backups** | Managed-service only | Automatic; restore through support or console ⚠️ VERIFY | Provider-defined |

```bash
# Native snapshot of one keyspace on every node (run via pssh/ansible), tagged
nodetool snapshot -t daily-2026-12-17 shop
nodetool listsnapshots
# Copy data/<ks>/<table>-<id>/snapshots/daily-2026-12-17/ to object storage, plus the schema:
cqlsh -e "DESCRIBE KEYSPACE shop" > shop-schema.cql
```

Restore options (K.1): copy SSTables back and `nodetool refresh` / `nodetool import`, or stream them in with `sstableloader` (works across different topologies), or `medusa restore-cluster`.

### G.8 DR patterns (RPO/RTO)

| Pattern | RPO | RTO | Cost | Notes |
|---|---|---|---|---|
| Single DC, RF 3 across 3 AZs/racks | 0 for node/AZ loss | Seconds (no failover) | 1× | Survives one AZ |
| Snapshots + Medusa to object storage | Backup interval (hours) | Hours (restore + repair) | Low | Protects from bad deletes/drops; region loss |
| Snapshots + commitlog archiving | Minutes | Hours | Low–medium | PITR; restore is manual and slow |
| **Second DC in another region (active-passive or active-active)** | Near 0 (async replication; hints/repair close gaps) | Minutes (app re-point) | 2× | Standard production DR |
| Keyspaces + PITR + multi-Region | Seconds | Minutes | Pay-per-use | Managed-service only |

Replication is **not** a backup: a `DROP TABLE` or a bad `UPDATE` replicates everywhere. Keep snapshots too (`auto_snapshot: true` takes one on DROP/TRUNCATE, default true).

**Official docs:** [Adding, replacing, moving and removing nodes](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/topo_changes.html) · [Dynamo architecture (replication, CL)](https://cassandra.apache.org/doc/latest/cassandra/architecture/dynamo.html) · [Backups](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/backups.html) · [Hints](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/hints.html) · [Medusa](https://github.com/thelastpickle/cassandra-medusa)

---

## H. Resource Utilization & Cost Optimization

### H.1 Signs of over-provisioning

| Resource | Signals | How to measure | Investigate when |
|---|---|---|---|
| CPU | Under 20% at peak on every node | `top`, `nodetool tpstats` (no pending), cloud metrics | Steady for 2+ weeks |
| Heap | Old gen stays low; GC pauses tiny | `nodetool info` "Heap Memory", GC logs | Heap used < 30% after GC |
| Disk | Data uses < 30% of disk with STCS/UCS headroom considered | `nodetool status` "Load", `df -h` | Projected 12-month growth still fits in half |
| Node count | RF 3 but cluster has many more nodes than data/throughput need | Load per node, ops per node | Each node < 200 GB and low ops |
| Keyspaces provisioned | Consumed capacity far below provisioned | CloudWatch `ConsumedReadCapacityUnits` vs `ProvisionedReadCapacityUnits` | Utilisation < 30% |
| Extra DCs | Analytics/DR DC idle | Client connections per DC (`system_views.clients`) | No clients for weeks |

### H.2 Signs of under-provisioning

| Resource | Signals | How to measure | Investigate when |
|---|---|---|---|
| CPU | > 70% sustained; native transport requests pending | `nodetool tpstats` "Pending", "Blocked" | p99 latency rising with load |
| Heap/GC | Long or frequent GC pauses (> 500 ms), `GCInspector` warnings | `system.log`, `nodetool gcstats` | Any pause > 1 s |
| Disk space | > 50% used on STCS, > 70% on LCS/UCS | `df -h`, `nodetool tablestats` | Before it gets there |
| Disk I/O | `iowait` high, compaction pending growing | `iostat -x 5`, `nodetool compactionstats` | Pending compactions keep rising |
| Network | Dropped mutations, hints growing | `nodetool tpstats` "Dropped", `nodetool netstats` | Any dropped mutations |
| Keyspaces | `ThrottledRequests`, `ReadThrottleEvents`, `WriteThrottleEvents`, `StoragePartitionThroughputCapacityExceeded` ⚠️ VERIFY (metric names) | CloudWatch | Any sustained throttling |

### H.3 Right-sizing steps

1. Collect 2–4 weeks of metrics: ops/s per node, p99 latency, CPU, heap after GC, disk used, pending compactions.
2. Fix the model and driver first (F.1); they often cut load by half.
3. Pick the node size: enough RAM for heap (16–24 GB) + page cache; NVMe; data per node ≤ 1–2 TB for fast repair/replace.
4. Node count = max(data ÷ data-per-node × RF ÷ RF-per-node-share, throughput ÷ ops-per-node), with 30–50% headroom; keep a multiple of the rack count (3).
5. Change size with a rolling replace (new instance type, `replace_address_first_boot`) or a new DC (G.1). Load test before and after.

### H.4 Idle resources and scale-to-zero

- Self-managed and Azure MI clusters do **not** scale to zero; stop dev/test clusters on a schedule (Azure MI supports deallocating a cluster ⚠️ VERIFY).
- **Keyspaces on-demand** and **Astra serverless** charge per request plus storage, so idle tables cost only storage.
- Delete unused tables, old snapshots (`nodetool clearsnapshot`), and unused DCs.

> ⚠️ Danger: `nodetool clearsnapshot --all` deletes every snapshot on the node, including ones you may need for restore. Name the tag (`-t <tag>`) and make sure the snapshot is already copied off the node.

### H.5 Autoscaling

| Platform | Label | How |
|---|---|---|
| Self-managed / Kubernetes (K8ssandra, cass-operator) | External tool (OSS) | Change `size` in the CassandraDatacenter resource; the operator adds/decommissions nodes one at a time. Not reactive autoscaling — adding nodes streams data and takes hours. |
| **Amazon Keyspaces provisioned + Application Auto Scaling** | Managed-service only | Target utilisation (for example 70%) with min/max capacity per table; scales up quickly, scales down a limited number of times per day ⚠️ VERIFY (decrease limits) |
| **Amazon Keyspaces on-demand** | Managed-service only | No capacity planning; pay per request; good for spiky or unknown traffic |
| Azure MI | Managed-service only | Manual node count changes (no autoscaling) ⚠️ VERIFY |
| Astra serverless | Managed-service only | Automatic |

Keyspaces capacity mode can be switched between on-demand and provisioned, but only once per 24 hours per table ⚠️ VERIFY.

### H.6 Workload isolation

- Separate DCs for analytics, search or backups (G.6).
- Separate clusters for unrelated applications with different SLAs; one noisy tenant's compaction or GC hurts everyone on a shared node.
- Client-side throttlers (D.6) and server `native_transport_rate_limiting_enabled` (4.1+) for batch jobs.
- Guardrails (C.12) for per-query limits.

### H.7 Query cost controls

| Control | Where | Effect |
|---|---|---|
| Guardrails `allow_filtering_enabled`, `partition_keys_in_select_*`, `page_size_*`, `collection_size_*`, `items_per_collection_*`, `tables_*`, `secondary_indexes_per_table_*` | `cassandra.yaml` (most also via `nodetool` or JMX at runtime ⚠️ VERIFY) | Block expensive queries and schema sprawl |
| `tombstone_warn_threshold` (1000) / `tombstone_failure_threshold` (100000) | yaml | Abort scans that read too many tombstones |
| Driver throttler, page size | D | Bound in-flight work |
| Keyspaces capacity per table | AWS console / CQL `ALTER TABLE ... WITH CUSTOM_PROPERTIES` | Caps spend in provisioned mode |

### H.8 Storage lifecycle

- **TTL** (`default_time_to_live`) + **TWCS** = data deletes itself, whole SSTables dropped at zero rewrite cost (E.10, F.7).
- **ZstdCompressor** for cold tables (E.8).
- **Tiered storage:** OSS Cassandra stores everything on local disks; move cold data to another table/cluster on cheaper disks or export to Parquet in object storage (Cassandra Analytics, Spark). Keyspaces has no cold tier; TTL is the main lever there (TTL deletes are not charged as writes in Keyspaces ⚠️ VERIFY).
- Clean old snapshots and incremental backups on nodes; they silently fill disks.

### H.9 Network and egress

- Cross-AZ traffic is usually billed in public clouds: every write goes to RF replicas (often in other AZs), and repair/streaming moves a lot. Use `internode_compression: all` if cross-AZ costs matter, and driver LZ4 compression for large results.
- Cross-region replication bytes ≈ write volume × number of remote DCs × RF in each.
- Token-aware routing avoids an extra coordinator → replica hop (and often a cross-AZ hop).
- Repair and Medusa backups generate traffic; schedule them off-peak.

### H.10 Pricing model (no prices — check the pricing pages)

| Platform | What you pay for |
|---|---|
| Self-managed OSS (VMs/bare metal/K8s) | Compute, local/attached disks (sized for compaction headroom), cross-AZ/region network, backup storage, people |
| DSE / HCD | Above + per-node or per-core subscription (Native (paid edition / license)) ⚠️ VERIFY (current IBM licensing) |
| **Amazon Keyspaces on-demand** | Read request units (RRU) and write request units (WRU): 1 WRU per write up to 1 KB; 1 RRU per `LOCAL_QUORUM` read up to 4 KB, half for `LOCAL_ONE`; storage per GB-month; PITR; TTL deletes; multi-Region replicated writes; backups; data transfer ⚠️ VERIFY (units and items) |
| **Amazon Keyspaces provisioned** | Read/write capacity units per hour (RCU/WCU), same size rules; auto scaling; reserved capacity not offered ⚠️ VERIFY |
| **Azure Managed Instance** | VM SKU hours per node, managed disks, backup storage, network; plus a management fee ⚠️ VERIFY |
| **Astra DB** | Serverless: read/write request units, storage, data transfer; dedicated/provisioned capacity options ⚠️ VERIFY (current plan names after IBM) |

Pricing pages: Keyspaces https://aws.amazon.com/keyspaces/pricing/ · Azure https://azure.microsoft.com/pricing/details/managed-instance-apache-cassandra/ ⚠️ VERIFY (URL) · Astra https://www.datastax.com/pricing ⚠️ VERIFY (URL).

### H.11 Waste Hunt checklist

- [ ] **Old snapshots on disk**
  ```bash
  nodetool listsnapshots       # look at "True size"
  du -sh /var/lib/cassandra/data/*/*/snapshots
  ```
- [ ] **Tables nobody reads or writes**
  ```bash
  nodetool tablestats | grep -E "Table:|Local read count|Local write count"
  ```
- [ ] **Wrong compaction strategy (too many SSTables per read, or 2× disk)**
  ```bash
  nodetool tablehistograms shop orders   # "SSTables" column p95 > 4 = look at F.7
  ```
- [ ] **Uncompressed or LZ4 on cold data**
  ```sql
  SELECT keyspace_name, table_name, compression FROM system_schema.tables WHERE keyspace_name = 'shop';
  ```
- [ ] **Data without TTL that should expire**
  ```sql
  SELECT keyspace_name, table_name, default_time_to_live FROM system_schema.tables WHERE keyspace_name = 'iot';
  ```
- [ ] **Idle DC or idle clients**
  ```sql
  SELECT address, username, request_count FROM system_views.clients;
  ```
- [ ] **Keyspaces provisioned tables far below capacity**
  ```bash
  aws cloudwatch get-metric-statistics --namespace AWS/Cassandra --metric-name ConsumedWriteCapacityUnits \
    --dimensions Name=Keyspace,Value=shop Name=TableName,Value=orders \
    --start-time 2026-12-01T00:00:00Z --end-time 2026-12-17T00:00:00Z --period 3600 --statistics Sum
  ```
- [ ] **Bloom filter memory on write-only tables**
  ```bash
  nodetool tablestats shop.audit | grep -i "bloom filter"
  ```
- [ ] **Cross-AZ traffic uncompressed**
  ```bash
  grep -E "^internode_compression" /etc/cassandra/cassandra.yaml
  ```

**Official docs:** [Production recommendations](https://cassandra.apache.org/doc/latest/cassandra/getting-started/production.html) · [Guardrails](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/guardrails.html) · [Keyspaces capacity modes](https://docs.aws.amazon.com/keyspaces/latest/devguide/ReadWriteCapacityMode.html) · [Keyspaces pricing](https://aws.amazon.com/keyspaces/pricing/)

---

## I. Security & Access Management

Out of the box, Apache Cassandra has **no authentication, no authorization and no encryption** (`authenticator: AllowAllAuthenticator`, `authorizer: AllowAllAuthorizer`, TLS off). Turn these on before any real data arrives.

### I.1 Authentication

| Method | Label | Config |
|---|---|---|
| Internal passwords | Native | `authenticator: PasswordAuthenticator` (4.1+ also `authenticator: class_name: PasswordAuthenticator`) — restart, rolling |
| mTLS client certificates | Native, **5.0** | `authenticator: MutualTlsAuthenticator` (with `MutualTlsWithPasswordFallbackAuthenticator` for migrations) and `client_encryption_options.require_client_auth: true` ⚠️ VERIFY (class names) |
| LDAP / Kerberos | Native (paid edition) in DSE (`DseAuthenticator`); External tool (OSS) plugins for OSS (for example Instaclustr `cassandra-ldap`, `cassandra-kerberos`) | Plugin jar + `authenticator` class |
| AWS IAM (SigV4) | Managed-service only (Keyspaces) | IAM policies on `cassandra:*` actions; or service-specific credentials |
| Entra ID / LDAP | Managed-service only (Azure MI supports LDAP ⚠️ VERIFY) | Portal configuration |
| Astra tokens | Managed-service only | Role-scoped application tokens |

```sql
-- After enabling PasswordAuthenticator (rolling restart), raise system_auth RF FIRST, then repair it
ALTER KEYSPACE system_auth WITH replication = {'class': 'NetworkTopologyStrategy', 'dc1': 3, 'dc2': 3};
-- nodetool repair -full system_auth   (on each node)
-- Log in as cassandra/cassandra once, create a real superuser, then disable the default:
CREATE ROLE dba WITH SUPERUSER = true AND LOGIN = true AND PASSWORD = '<strong-password>';
ALTER ROLE cassandra WITH SUPERUSER = false AND LOGIN = false;
```

> ⚠️ Danger: leaving `system_auth` at RF 1 means one node down = nobody can log in for roles stored on it. Also, the default `cassandra` superuser authenticates at `QUORUM`, so keep it disabled.

### I.2 Roles and permissions (RBAC)

`authorizer: CassandraAuthorizer` + `role_manager: CassandraRoleManager`. Permissions: `CREATE`, `ALTER`, `DROP`, `SELECT`, `MODIFY`, `AUTHORIZE`, `DESCRIBE`, `EXECUTE`, plus `UNMASK` and `SELECT_MASKED` (5.0, I.8). Resources: `ALL KEYSPACES`, `KEYSPACE`, `TABLE`, `ROLE`, `FUNCTION`, `MBEAN`.

```sql
CREATE ROLE app_orders WITH LOGIN = true AND PASSWORD = '<from-secret-manager>';
GRANT SELECT ON KEYSPACE shop TO app_orders;
GRANT MODIFY ON TABLE shop.orders_by_customer TO app_orders;
CREATE ROLE readonly;                         -- group role
GRANT SELECT ON ALL KEYSPACES TO readonly;
GRANT readonly TO analyst_jane;
LIST ALL PERMISSIONS OF app_orders;
```

4.0+ adds **network authorization** (`network_authorizer: CassandraNetworkAuthorizer`, `ALTER ROLE x WITH ACCESS TO DATACENTERS {'dc1'}`), and 5.0 adds **CIDR authorization** (`cidr_authorizer`, `ACCESS FROM CIDRS {'region1'}`) ⚠️ VERIFY (5.0 CIDR syntax).

### I.3 Encryption in transit (TLS)

```yaml
# cassandra.yaml — client-to-node (restart; certs hot-reload since 4.0)
client_encryption_options:
  enabled: true
  optional: false                    # true only during migration (accept both)
  keystore: /etc/cassandra/tls/node.p12
  keystore_password: ${KEYSTORE_PASSWORD}   # or via a secrets file/provider, see I.5
  require_client_auth: false         # true for mTLS
  protocol: TLS
  accepted_protocols: [TLSv1.2, TLSv1.3]
# node-to-node
server_encryption_options:
  internode_encryption: all          # none | dc | rack | all
  keystore: /etc/cassandra/tls/node.p12
  truststore: /etc/cassandra/tls/truststore.p12
  require_client_auth: true
  require_endpoint_verification: true
```

Rolling migration: set `optional: true` (4.0+), roll all nodes, move clients to TLS, then `optional: false`. 5.0 supports PEM files directly (`ssl_context_factory: PEMBasedSslContextFactory`) ⚠️ VERIFY. Keyspaces and Astra require TLS always (Managed-service only).

### I.4 Encryption at rest

| Option | Label |
|---|---|
| Disk/volume encryption (LUKS, EBS/Azure disk encryption) | External (OS/cloud) — the usual OSS choice |
| Transparent Data Encryption (per-table SSTable + commitlog encryption) | **Native (paid edition)**: DSE/HCD ⚠️ VERIFY (HCD support); not in OSS Cassandra 5.0 |
| Keyspaces | Managed-service only: always encrypted; AWS-owned key or customer-managed KMS key |
| Azure MI / Astra | Managed-service only: encrypted by default; customer-managed keys available ⚠️ VERIFY |

### I.5 Secrets management

- Keep passwords out of `cassandra.yaml` where possible; 4.1+ can read some passwords from files/env, and the JMX password file lives at `jmxremote.password` with mode `0400`.
- Apps: Vault/AWS Secrets Manager/Azure Key Vault, injected as env vars; HashiCorp Vault has a Cassandra secrets engine that creates short-lived roles (External tool (OSS/commercial)).
- Rotate with two roles (old and new) and switch apps over.

### I.6 Network restrictions

- Ports: 9042 (CQL), 7000 (internode, TLS on same port since 4.0), 7199 (JMX, localhost only by default), 9142 (separate TLS CQL port, optional `native_transport_port_ssl` — deprecated in 5.0 ⚠️ VERIFY).
- Firewall 7000/7199 to cluster nodes only; 9042 to app subnets only.
- JMX: keep `LOCAL_JMX=yes` (default) or enable JMX auth + TLS before exposing it; JMX can run any operation.
- Keyspaces: VPC endpoints (PrivateLink); Azure MI: VNet injection; Astra: private endpoints and IP access lists.

### I.7 Audit logging

```yaml
# cassandra.yaml (4.0+), or at runtime: nodetool enableauditlog --included-categories AUTH,DDL,DCL
audit_logging_options:
  enabled: true
  logger:
    - class_name: BinAuditLogger       # binary chronicle queue; read with auditlogviewer
  included_categories: AUTH,DDL,DCL
  excluded_keyspaces: system,system_schema,system_virtual_schema
  audit_logs_dir: /var/log/cassandra/audit
  roll_cycle: HOURLY
  max_log_size: 17179869184             # 16 GiB, bytes
```

Categories: QUERY, DML, DDL, DCL, OTHER, AUTH, ERROR, PREPARE. Logging all QUERY/DML costs throughput; start with AUTH, DDL, DCL. Keyspaces: AWS CloudTrail for DDL and data-plane events ⚠️ VERIFY.

### I.8 Data masking (5.0)

Native **Dynamic Data Masking** (5.0, `dynamic_data_masking_enabled: true`):

```sql
ALTER TABLE shop.customers ALTER email MASKED WITH mask_inner(1, 4);
ALTER TABLE shop.customers ALTER phone MASKED WITH mask_default();
GRANT UNMASK ON TABLE shop.customers TO support_lead;     -- sees real values
```

Functions: `mask_null`, `mask_default`, `mask_replace`, `mask_inner`, `mask_outer`, `mask_hash`. Masking is applied at read time; it is not encryption.

### I.9 Backup encryption

Snapshots are plain SSTables on disk. Encrypt them in transit and at rest in the backup target: Medusa uses the object store's server-side encryption (SSE-KMS etc.); for copies with `rsync`/`aws s3 cp`, use TLS and bucket encryption. Keyspaces/Astra/Azure MI backups are encrypted by the provider.

**Official docs:** [Security](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/security.html) · [Audit logging](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/audit_logging.html) · [Dynamic data masking](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dynamic_data_masking.html) · [Keyspaces security](https://docs.aws.amazon.com/keyspaces/latest/devguide/security.html)

---

## J. Monitoring & Observability

### J.1 Built-in sources

| Source | Label | What |
|---|---|---|
| `nodetool` | Native | CLI over JMX: status, tpstats, tablestats, compactionstats, gcstats, netstats |
| JMX metrics (Dropwizard) | Native | Thousands of metrics under `org.apache.cassandra.metrics` |
| Virtual tables (`system_views`) | Native, 4.0+ | CQL access to settings, clients, thread pools, caches, SSTable tasks, queries, streaming, `local_read_latency` etc.; more in 4.1/5.0 |
| Logs | Native | `system.log` (INFO+), `debug.log`, `gc.log` |
| Diagnostic events | Native, 4.0+ | `diagnostic_events_enabled` (off by default) for internal event subscribers |
| Sidecar | Native (Apache subproject), 0.3.0 | HTTP API for health, schema, snapshots, restore ⚠️ VERIFY (feature set) |

```sql
SELECT * FROM system_views.thread_pools;
SELECT * FROM system_views.settings WHERE name = 'compaction_throughput';
SELECT * FROM system_views.disk_usage;             -- 4.1+ ⚠️ VERIFY
SELECT * FROM system_views.sstable_tasks;          -- running compactions
```

### J.2 Key metrics and what "bad" looks like

| Metric | Source | Bad when |
|---|---|---|
| Coordinator read/write p99 latency | `ClientRequest` Latency; `nodetool proxyhistograms` | Over your SLO; reads > 10–50 ms on SSD is a smell |
| Table read latency, SSTables per read | `nodetool tablehistograms` | p95 SSTables > 4 (wrong/behind compaction) |
| Pending compactions | `Compaction.PendingTasks` | Grows for hours |
| Pending / blocked thread pools | `nodetool tpstats` | Any "All time blocked" growing on Native-Transport or MutationStage |
| Dropped messages | `nodetool tpstats` "Dropped" (MUTATION, READ) | Any non-zero growth |
| Hints | `Storage.TotalHintsInProgress`, hints dir size | Growing: a node is down or slow |
| Timeouts/unavailables | `ClientRequest.Timeouts`, `Unavailables` | Any |
| GC | `gc.log`, `GCInspector` in `system.log` | Pauses > 500 ms or GC > 5% of time |
| Tombstones scanned | `TombstoneScannedHistogram`, log warnings | Warnings from `tombstone_warn_threshold` |
| Disk used | `Storage.Load`, `df` | > 50% (STCS) / > 70% (LCS/UCS) |
| Repair status | Reaper / `system_distributed.repair_history` | Any table not repaired within `gc_grace_seconds` |
| Large partitions | `system.log` "Writing large partition", `PartitionSize` max | > 100 MB |

### J.3 Integrations

| Tool | Label | Notes |
|---|---|---|
| Prometheus JMX exporter (javaagent) | External tool (OSS) | Most common; scrape every 30–60 s with a filtered rule set (Cassandra has many metrics) |
| MCAC (Metric Collector for Apache Cassandra) + dashboards | External tool (OSS, DataStax) | Prometheus/Grafana dashboards; little active development ⚠️ VERIFY |
| K8ssandra metrics (Vector + Prometheus) | External tool (OSS) | Built into K8ssandra |
| Datadog / New Relic / Dynatrace Cassandra integrations | External tool (commercial) | JMX-based agents |
| AxonOps | External tool (commercial, free tier) | Monitoring + repair + backup for Cassandra |
| DataStax OpsCenter / Mission Control | External tool (commercial) | DSE/HCD management ⚠️ VERIFY (product names under IBM) |
| Amazon CloudWatch | Managed-service only (Keyspaces) | `AWS/Cassandra` namespace; per-table consumed capacity, throttling, latency, errors |
| Azure Monitor | Managed-service only (Azure MI) | Metrics + diagnostic logs (CassandraAudit, CassandraLogs) ⚠️ VERIFY |
| Astra metrics | Managed-service only | Console dashboards and Prometheus export endpoint ⚠️ VERIFY |

### J.4 Top 15 monitoring commands

```bash
nodetool status                          # 1. UN/DN per node, load, ownership
nodetool describecluster                 # 2. schema agreement, snitch, partitioner
nodetool info                            # 3. heap, uptime, caches, gossip/native state
nodetool tpstats                         # 4. thread pools: pending, blocked, dropped
nodetool compactionstats -H              # 5. running/pending compactions
nodetool tablestats shop.orders          # 6. per-table counts, tombstones, bloom filter, partition sizes
nodetool tablehistograms shop orders     # 7. latency, partition size, SSTables per read
nodetool proxyhistograms                 # 8. coordinator latency
nodetool gcstats                         # 9. GC since last call
nodetool netstats                        # 10. streaming and hints
nodetool toppartitions shop orders 10000 # 11. hot partitions (sample 10 s)
nodetool clientstats --all               # 12. connected clients and drivers
nodetool listsnapshots                   # 13. snapshot space
nodetool repair_admin list               # 14. incremental repair sessions (4.0+)
grep -E "WARN|ERROR" /var/log/cassandra/system.log | tail -50   # 15. recent warnings (tombstones, large partitions, GC)
```

**Official docs:** [Metrics](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/metrics.html) · [Virtual tables](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/virtualtables.html) · [nodetool](https://cassandra.apache.org/doc/latest/cassandra/managing/tools/nodetool/nodetool.html) · [Keyspaces CloudWatch metrics](https://docs.aws.amazon.com/keyspaces/latest/devguide/metrics-dimensions.html)

---

## K. Maintenance & Administration

### K.1 Backup and restore commands

```bash
# Backup: flush + snapshot on every node (same tag cluster-wide)
nodetool flush shop && nodetool snapshot -t nightly-20261217 shop
cqlsh -e "DESCRIBE SCHEMA" > schema-20261217.cql

# Medusa (External tool (OSS)): cluster-wide backup to object storage
medusa backup-cluster --backup-name=nightly-20261217 --mode=differential
medusa list-backups
medusa restore-cluster --backup-name=nightly-20261217

# Restore one table on the SAME topology: copy snapshot SSTables into the table dir, then
nodetool import shop orders /restore/shop/orders     # 4.0+ (or nodetool refresh shop orders)

# Restore to a DIFFERENT topology: stream SSTables to the right owners
sstableloader -d 10.0.1.11,10.0.2.11 -u dba -pw '***' /restore/shop/orders/
```

> ⚠️ Danger: `TRUNCATE` and `DROP TABLE` / `DROP KEYSPACE` remove data on every node immediately. `auto_snapshot: true` (default) keeps a snapshot, but only on local disk; copy it off before cleaning snapshots. Never set `auto_snapshot: false` on production clusters.

### K.2 Migration tools

| Tool | Label | Use |
|---|---|---|
| **ZDM Proxy** + ZDM Utility/Automation | External tool (OSS) | Zero-downtime migration: dual writes to origin and target, reads from origin, then switch |
| **Cassandra Data Migrator (CDM)** | External tool (OSS, Spark) | Copy and validate data between clusters (Cassandra ↔ Astra/HCD/Keyspaces) ⚠️ VERIFY (Keyspaces support) |
| DSBulk | External tool (OSS) | Unload/load CSV/JSON |
| `sstableloader` | Native | Stream SSTables to a new cluster |
| New DC + rebuild | Native | Live migration to new hardware/cloud (G.1) |
| AWS Glue / Spark for Keyspaces | Managed-service only (AWS) | Offline migration into Keyspaces |
| Azure MI hybrid cluster | Managed-service only | Add an Azure DC to an existing cluster, then decommission the old DC |

### K.3 Schema migration tooling

CQL DDL is applied through gossip/schema propagation; run DDL from one client at a time and wait for agreement (`nodetool describecluster`). Tools: **cassandra-migration** (Cognitor) and **Cassandra Migration Tool** libraries, **Liquibase Cassandra extension** (External tool (OSS)), or plain versioned `.cql` files in CI. 5.0+/6.0: transactional cluster metadata (CMS, 6.0) makes schema changes linearizable ⚠️ VERIFY.

> ⚠️ Danger: running `CREATE TABLE` or `ALTER TABLE` concurrently from several app instances can cause schema disagreement (different table ids on different nodes). Apply DDL from one place, wait for `Schema versions` to show a single version.

### K.4 Repair, gc_grace_seconds and zombie data

Why repair matters: when you delete, Cassandra writes a **tombstone**. After `gc_grace_seconds` (per table, default **864000 s = 10 days** ⚠️ VERIFY) compaction can purge it. If a replica missed the delete and the tombstone is purged elsewhere before repair copies it over, the old value comes back to life (**zombie data**). So: **every table must be fully repaired at least once every `gc_grace_seconds`.**

| Repair type | Label | Command | Notes |
|---|---|---|---|
| Full repair | Native | `nodetool repair -full -pr shop` | `-pr` = only this node's primary ranges; run on every node in turn |
| Incremental repair | Native (stable from 4.0) | `nodetool repair shop` (default since 4.0 is incremental) | Repairs only unrepaired SSTables; run often (daily); still run a full repair periodically ⚠️ VERIFY (recommended cadence) |
| Subrange repair | Native | `nodetool repair -st <tok> -et <tok>` | What Reaper uses to break work into small pieces |
| Preview repair | Native, 4.0+ | `nodetool repair --preview` / `--validate` | Measures inconsistency without streaming |
| Paxos repair | Native, 4.1+ | `nodetool repair --paxos-only` | Required for Paxos v2 state purging |
| **Cassandra Reaper** | External tool (OSS) | Web UI/API scheduling of subrange or incremental repairs, with pauses and intensity | The de facto standard for OSS clusters |
| **Auto repair** (CEP-37) | Native in **6.0** (`auto_repair` in cassandra.yaml); backported to some 5.0.x builds ⚠️ VERIFY | Built-in scheduler for full, incremental and preview repair | Replaces Reaper for many users once stable |
| Keyspaces / Astra | Managed-service only | Provider handles it | — |
| Azure MI | Managed-service only | Reaper runs as part of the service ⚠️ VERIFY | — |

> ⚠️ Danger: lowering `gc_grace_seconds` (for example to 0 or a few hours) on a table that receives deletes or nulls, without repair inside that window, will resurrect deleted data. Lower it only on TTL-only, never-deleted tables (TWCS) or when repair reliably completes faster.

### K.5 Cleanup and compaction

```bash
nodetool cleanup shop                      # after adding nodes: drop data this node no longer owns (one node at a time)
nodetool upgradesstables -a shop orders    # rewrite SSTables after format/compression changes
nodetool garbagecollect shop orders        # purge droppable tombstones per SSTable
nodetool setcompactionthroughput 128       # MiB/s, runtime only
nodetool stop COMPACTION                   # stop running compactions (emergency)
```

> ⚠️ Danger: `nodetool cleanup` needs free disk to rewrite each SSTable and costs I/O; never run it on all nodes at once. Running it *before* a bootstrap finishes deletes ranges you may still need.

### K.6 Health-check script

```bash
#!/usr/bin/env bash
# cassandra-health.sh — quick daily health check on one node
set -euo pipefail
echo "== Ring ==";              nodetool status | grep -E "^(UN|DN|UJ|UL|UM|DJ)" || true
echo "== Down nodes ==";        nodetool status | grep -c "^DN" || true
echo "== Schema versions ==";   nodetool describecluster | sed -n '/Schema versions/,/^$/p'
echo "== Dropped ==";           nodetool tpstats | sed -n '/Message type/,$p'
echo "== Blocked pools ==";     nodetool tpstats | awk 'NR>1 && $4>0 {print}'
echo "== Pending compactions =="; nodetool compactionstats | head -1
echo "== Heap ==";              nodetool info | grep -E "Heap Memory|Off Heap"
echo "== Disk ==";              df -h /var/lib/cassandra
echo "== Snapshots ==";         nodetool listsnapshots | tail -2
echo "== Recent warnings ==";   grep -E "WARN|ERROR" /var/log/cassandra/system.log | tail -20
```

### K.7 Upgrade paths

- **Supported path:** 3.x → 4.0 → 4.1 → 5.0 (upgrade from 3.0/3.11 directly to 4.0/4.1; to 5.0 from 4.0 or 4.1). Always to the latest patch of each line first.
- **Rolling upgrade per node:** `nodetool drain` → stop → install new version → merge config changes (5.0 renamed many keys with units in 4.1; old names still accepted with warnings) → start → check logs. Do **not** run repairs, bootstraps or schema changes while versions are mixed.
- **5.0 `storage_compatibility_mode`:** start 5.0 in `CASSANDRA_4` (default; writes 4.x-compatible SSTables and messaging), roll all nodes, then switch every node to `UPGRADING`, roll again, then `NONE` and roll again. Only `NONE` enables new formats such as BTI and the new TTL range (to 2106) ⚠️ VERIFY (exact list).
- After the last node: `nodetool upgradesstables` (only if the SSTable format changed).
- **Java:** 4.1 runs on Java 8 or 11; 5.0 on Java 11 or 17 (not 8).
- **Managed:** Keyspaces is versionless (CQL 3.11-compatible API); Azure MI offers version upgrades in the portal; Astra is managed.

> ⚠️ Danger: downgrades are not supported once new-format SSTables exist (after `NONE` in 5.0). Take a snapshot on every node before each upgrade step.

### K.8 Patching

Patch releases (for example 5.0.x, 4.1.x) are drop-in rolling upgrades. Read `NEWS.txt` for each release. Keep the OS and JDK patched; restart one node at a time and wait for `UN` + no pending hints before the next. 4.0.x is near end of life once 5.1/6.0 ships ⚠️ VERIFY (support dates on the downloads page).

### K.9 Replication health

```bash
nodetool status shop                       # effective ownership per node
nodetool describecluster                   # one schema version
nodetool repair --preview -pr shop         # how much is out of sync
nodetool listpendinghints                  # 4.0+: hints waiting per endpoint
cqlsh -e "SELECT * FROM system_distributed.repair_history LIMIT 20;"
```

### K.10 Schedule

| Frequency | Task |
|---|---|
| Continuous | Metrics/alerts (J.2); Reaper or auto repair running |
| Daily | Health check (K.6); incremental repair; snapshot + Medusa backup; review WARN logs (tombstones, large partitions) |
| Weekly | Confirm every table was repaired within `gc_grace_seconds`; review `tablehistograms` for SSTables-per-read and partition size; clear old snapshots |
| Monthly | Full repair cycle (if using incremental); test a restore; review capacity (H.1/H.2); patch releases |
| Quarterly | DR drill (lose a node, lose a DC); review guardrails, roles and permissions; rotate certificates/passwords |
| Yearly | Major version plan (K.7); hardware/instance review |

**Official docs:** [Repair](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/repair.html) · [Backups](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/backups.html) · [Bulk loading](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/bulk_loading.html) · [Upgrading](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/upgrading.html) ⚠️ VERIFY (URL) · [Reaper](https://cassandra-reaper.io/)

---

## L. Extensions, Plugins & Ecosystem

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| Cassandra Sidecar | Management API | HTTP API for health, snapshots, restore, bulk analytics | Package/jar next to each node | Apache 2.0 | 4.0+ | Apache Cassandra project |
| Cassandra Analytics | Bulk read/write | Spark bulk reader/writer via Sidecar | Spark package | Apache 2.0 | 4.0+ | Apache Cassandra project |
| Spark Cassandra Connector | ETL/analytics | Spark DataFrames on Cassandra | Maven/`--packages` | Apache 2.0 | 3.x–5.0 | DataStax/IBM ⚠️ VERIFY |
| DSBulk | Bulk load/unload | CSV/JSON | Tarball | Apache 2.0 | 2.1+ / DSE / Astra | DataStax/IBM |
| Cassandra Reaper | Repair scheduling | Subrange/incremental repair UI | Jar/Docker | Apache 2.0 | 2.x–5.0 | The Last Pickle/DataStax community |
| Medusa | Backup/restore | Snapshots to object storage | `pip install cassandra-medusa` | Apache 2.0 | 2.x–5.0 | The Last Pickle/DataStax community |
| K8ssandra / cass-operator | Kubernetes | Operator, Reaper, Medusa, metrics | Helm | Apache 2.0 | 4.0, 4.1, 5.0 ⚠️ VERIFY | K8ssandra community (DataStax/IBM) |
| ZDM Proxy | Migration | Dual-write proxy | Docker/Ansible | Apache 2.0 | Cassandra/DSE/Astra | DataStax/IBM |
| Cassandra Data Migrator | Migration | Spark copy + validation | Jar | Apache 2.0 | Cassandra/DSE/Astra | DataStax/IBM |
| cql-proxy | Proxy | Legacy drivers → Astra | Docker | Apache 2.0 | Astra | DataStax/IBM |
| Stargate | API gateway | REST/GraphQL/Document APIs | Docker | Apache 2.0 | 4.0 ⚠️ VERIFY | DataStax/IBM (maintenance) |
| Prometheus JMX exporter | Metrics | JMX → Prometheus | javaagent | Apache 2.0 | all | Prometheus community |
| AxonOps | Ops platform | Monitoring, repair, backup | Agent + SaaS/on-prem | Commercial (free tier) | 3.x–5.0 | AxonOps |
| Instaclustr LDAP/Kerberos plugins | Auth | LDAP/Kerberos authenticators for OSS | Jar | Apache 2.0 | 3.x–4.1 ⚠️ VERIFY (5.0) | NetApp Instaclustr |
| DataStax Studio / OpsCenter / Mission Control | Tools | IDE, management | Installer / K8s | Commercial | DSE/HCD | IBM (DataStax) |
| ScyllaDB | Compatible database | CQL-compatible C++ reimplementation | Separate product | Source-available/commercial ⚠️ VERIFY | CQL + drivers | ScyllaDB |

**Removed or retired.** Thrift and `cassandra-cli` (removed in 4.0), DTCS (removed in 4.0), `read_repair_chance`/`dclocal_read_repair_chance` (removed in 4.0), Java 8 support (removed in 5.0), old DataStax 3.x Java driver (end of life), Priam/Netflix tooling (archived for most users ⚠️ VERIFY), MCAC (little development ⚠️ VERIFY). SASI and materialized views remain *experimental*. 5.0 deprecates `native_transport_port_ssl` ⚠️ VERIFY.

**Official docs:** [Apache Cassandra ecosystem](https://cassandra.apache.org/_/ecosystem.html) · [Sidecar](https://github.com/apache/cassandra-sidecar) · [Analytics](https://github.com/apache/cassandra-analytics) · [K8ssandra](https://docs.k8ssandra.io/)

---

## M. Workload Profiles (Production-Ready Configurations)

> These are **starting points to validate with load testing**, not final answers. Test them with `cassandra-stress` or `nosqlbench` (External tool (OSS)) using your real data model and request mix before production. Each profile lists only the settings that differ from the defaults in section C. Self-managed Apache Cassandra 5.0.9 is assumed unless the profile says otherwise. Every setting in these profiles is Native unless it is labelled.

### M.1 Local development

**Assumptions:** one laptop, Docker, 4–8 GB RAM to spare, throwaway data, one developer.

```yaml
# docker run -d --name cass -p 9042:9042 -e MAX_HEAP_SIZE=1G -e HEAP_NEWSIZE=200M cassandra:5.0
# cassandra.yaml overrides (mount or use env vars)
num_tokens: 4                       # fewer vnodes = faster startup on one node
authenticator: PasswordAuthenticator  # practise with auth on, like prod
authorizer: CassandraAuthorizer
default_keyspace_rf: 1
default_secondary_index: sai
default_secondary_index_enabled: true
storage_compatibility_mode: NONE    # fresh 5.0 cluster, no 4.x nodes ever
```

```sql
CREATE KEYSPACE dev WITH replication = {'class':'SimpleStrategy','replication_factor':1};
```

**What changed vs defaults:** small heap, auth turned on so local code matches prod, SAI as the default index, RF 1.
**Trade-offs:** RF 1 hides consistency bugs. Before staging, test with a 3-node Docker Compose or `ccm` (External tool (OSS)) cluster at RF 3 and `LOCAL_QUORUM`.

### M.2 Small production / OLTP

**Assumptions:** 3 nodes in one region across 3 racks/AZs. 8 vCPU, 32–64 GB RAM and 1–2 TB NVMe each. Under 20k ops/s. Data under 1 TB per node.

```text
# jvm17-server.options
-Xms16G
-Xmx16G
-XX:+UseG1GC
-XX:MaxGCPauseMillis=300
```

```yaml
# cassandra.yaml
cluster_name: 'prod-oltp'
num_tokens: 16
allocate_tokens_for_local_replication_factor: 3
endpoint_snitch: GossipingPropertyFileSnitch
authenticator: PasswordAuthenticator
authorizer: CassandraAuthorizer
client_encryption_options: { enabled: true, optional: false, keystore: /etc/cassandra/keystore.jks, keystore_password: ${KS_PASS} }  # ⚠️ VERIFY env-var substitution; most teams template this file
server_encryption_options: { internode_encryption: all, keystore: /etc/cassandra/keystore.jks, truststore: /etc/cassandra/truststore.jks }
concurrent_reads: 32
concurrent_writes: 64
compaction_throughput: 128MiB/s
native_transport_max_concurrent_connections_per_ip: 200
auto_snapshot_ttl: 30d
slow_query_log_timeout: 300ms
default_compaction:
  class_name: UnifiedCompactionStrategy
  parameters:
    scaling_parameters: T4          # ⚠️ VERIFY key name and default in 5.0 docs
```

```sql
CREATE KEYSPACE app WITH replication = {'class':'NetworkTopologyStrategy','dc1':3};
ALTER KEYSPACE system_auth WITH replication = {'class':'NetworkTopologyStrategy','dc1':3};
```

Driver: `LOCAL_QUORUM`, token-aware, one `CqlSession` per app, prepared statements (D.10).
Operations: Reaper (External tool (OSS)) runs repair every 5–7 days, well inside `gc_grace_seconds`. Medusa (External tool (OSS)) takes nightly backups to object storage.

**What changed vs defaults:** heap fixed at 16 GB with G1, NTS with RF 3, auth and TLS on, UCS as the default compaction, a per-IP connection cap, and auto-snapshot expiry.
**Trade-offs:** 3 nodes at RF 3 means every node holds 100% of the data. Losing one node keeps `LOCAL_QUORUM` working. Losing two does not.

### M.3 High concurrency (many clients, many requests)

**Assumptions:** 6–12+ nodes, 16+ vCPU each, hundreds of app pods, 50k–300k ops/s, mostly single-partition reads and writes.

```yaml
# cassandra.yaml — guardrails first, then throughput
native_transport_max_concurrent_connections: 10000
native_transport_max_concurrent_connections_per_ip: 100
native_transport_max_threads: 256
native_transport_rate_limiting_enabled: true       # 4.1+
native_transport_max_requests_per_second: 150000   # measure your node's safe ceiling first
concurrent_reads: 64
concurrent_writes: 128
memtable_allocation_type: offheap_objects
memtable:
  configurations:
    trie: { class_name: TrieMemtable }
    default: { inherits: trie }
roles_validity: 60000ms
permissions_validity: 60000ms
credentials_validity: 60000ms
# Guardrails (4.1+ / 5.0) — fail bad queries instead of hurting the cluster
allow_filtering_enabled: false                     # ⚠️ VERIFY guardrail name per version
partition_size_warn_threshold: 100MiB              # ⚠️ VERIFY (5.0 guardrail)
read_thresholds_enabled: true
```

```hocon
# Java driver application.conf (pool sizing, see D.9)
datastax-java-driver {
  advanced.connection.pool.local.size = 1          # one connection handles up to 32768 streams (protocol v4+)
  advanced.connection.max-requests-per-connection = 1024
  advanced.throttler {
    class = ConcurrencyLimitingRequestThrottler
    max-concurrent-requests = 2000
    max-queue-size = 10000
  }
  advanced.speculative-execution-policy {          # only for idempotent queries
    class = ConstantSpeculativeExecutionPolicy
    max-executions = 2
    delay = 50 milliseconds
  }
}
```

**What changed vs M.2:** connection and rate caps protect nodes from client storms. Longer auth caches cut `system_auth` reads. The trie memtable and off-heap objects reduce GC. The driver throttler and speculative execution trim tail latency.
**Trade-offs:** the rate limit rejects requests above the ceiling, so clients must retry with backoff. Speculative execution adds extra load, so use it only for idempotent queries and keep the delay above p95.

### M.4 Read-heavy

**Assumptions:** 90%+ reads, a fairly stable data set, p99 target under 10 ms, rows updated many times.

```sql
-- Table-level choices
ALTER TABLE app.user_profile WITH
  compaction = {'class':'LeveledCompactionStrategy','sstable_size_in_mb':160}   -- or UCS with an L-type scaling parameter (5.0)
  AND compression = {'class':'LZ4Compressor','chunk_length_in_kb':16}           -- smaller chunks = less read amplification
  AND bloom_filter_fp_chance = 0.01
  AND caching = {'keys':'ALL','rows_per_partition':'NONE'};
```

```yaml
# cassandra.yaml
key_cache_size: 512MiB          # big format only; check hit rate first (nodetool info)
file_cache_size: 2048MiB        # chunk cache, off heap
concurrent_reads: 128           # NVMe
sstable:
  selected_format: bti          # 5.0, after storage_compatibility_mode: NONE
```

Driver: `LOCAL_ONE` where slightly stale reads are fine, `LOCAL_QUORUM` where they are not. Keep the token-aware policy so reads skip one network hop.

**What changed vs M.2:** LCS (or UCS in L mode) keeps reads to about 1–2 SSTables. Smaller compression chunks, a bigger key/chunk cache and BTI give faster partition lookups.
**Trade-offs:** LCS uses much more compaction I/O on writes. If writes grow, watch pending compactions. Row cache stays off: it only pays for small, hot, rarely-updated tables.

### M.5 Write-heavy / time series

**Assumptions:** IoT or event data, 80%+ writes, data is never updated, read by time range, deleted only by TTL.

```sql
CREATE TABLE metrics.readings (
  sensor_id  text,
  day        date,                 -- bucket keeps partitions bounded
  ts         timestamp,
  value      double,
  PRIMARY KEY ((sensor_id, day), ts)
) WITH CLUSTERING ORDER BY (ts DESC)
  AND compaction = {'class':'TimeWindowCompactionStrategy',
                    'compaction_window_unit':'DAYS','compaction_window_size':1}
  AND default_time_to_live = 7776000      -- 90 days, in seconds
  AND gc_grace_seconds = 10800            -- 3 h: safe ONLY because rows are never deleted explicitly and TTL is the same on every row
  AND compression = {'class':'ZstdCompressor','compression_level':3};
```

```yaml
# cassandra.yaml
concurrent_writes: 128
memtable_allocation_type: offheap_objects
memtable_flush_writers: 4
commitlog_segment_size: 64MiB
compaction_throughput: 256MiB/s
trickle_fsync: true
```

Writes: async single-row inserts with a bounded number of in-flight requests (D.7). Do not use multi-partition batches. Use `LOCAL_ONE` or `LOCAL_QUORUM` according to your durability needs.

**What changed vs M.2:** TWCS lets whole SSTables expire and be dropped without compaction. Day buckets keep partitions bounded. Zstd cuts disk use. The memtable and flush settings absorb bursts.
**Trade-offs:** TWCS breaks down if you update old rows, mix TTLs, or deliver data far out of order, because old windows then never become fully expired. A short `gc_grace_seconds` is unsafe if any explicit deletes happen.

> ⚠️ Danger: lowering `gc_grace_seconds` below your real repair interval can bring deleted data back (zombie data, K.4). Only do it on TTL-only, insert-only tables.

### M.6 Multi-region / high availability

**Assumptions:** 2–3 regions, one Cassandra DC per region with 3 racks/AZs each. Apps stay pinned to their local DC. Losing a region must not cause downtime.

```yaml
# cassandra-rackdc.properties (per node)
dc=us-east
rack=use1-az1
prefer_local=true
```

```yaml
# cassandra.yaml
endpoint_snitch: GossipingPropertyFileSnitch
network_authorizer: CassandraNetworkAuthorizer
internode_compression: all          # cross-region traffic is billed per GB
inter_dc_stream_throughput_outbound: 100MiB/s
max_hints_delivery_threads: 8
max_hint_window: 3h
phi_convict_threshold: 12
```

```sql
CREATE KEYSPACE app WITH replication =
  {'class':'NetworkTopologyStrategy','us-east':3,'eu-west':3,'ap-south':3};
ALTER KEYSPACE system_auth WITH replication =
  {'class':'NetworkTopologyStrategy','us-east':3,'eu-west':3,'ap-south':3};
```

Driver: `basic.load-balancing-policy.local-datacenter = us-east`, `LOCAL_QUORUM`, and no automatic DC failover inside the driver. Fail over by routing traffic (DNS or global LB) to another region's app tier.
Repair: Reaper with DC-aware or parallel repair, so cross-DC streaming stays bounded.
Managed alternatives: **Amazon Keyspaces multi-Region replication** (Managed-service only, active-active, `LOCAL_QUORUM`-style writes ⚠️ VERIFY consistency details). **Azure Managed Instance** with several data centers (Managed-service only). **Astra DB** multi-region databases (Managed-service only).

**What changed vs M.2:** NTS with RF 3 per DC, a network authorizer, compressed cross-DC traffic, more hint threads and a more tolerant failure detector.
**Trade-offs:** cross-region traffic costs money, and `EACH_QUORUM` or `QUORUM` would add cross-region latency to every request. Concurrent writes to the same row in two regions resolve by last-write-wins, with no merge.

### M.7 Analytics (separate analytics DC)

**Assumptions:** Spark jobs read large ranges. OLTP latency must not suffer, so analytics runs against its own DC.

```sql
ALTER KEYSPACE app WITH replication =
  {'class':'NetworkTopologyStrategy','us-east':3,'analytics':2};
-- then on each new analytics node: nodetool rebuild -- us-east
```

```properties
# Spark Cassandra Connector (External tool (OSS))
spark.cassandra.connection.host=10.9.0.11
spark.cassandra.connection.localDC=analytics
spark.cassandra.input.consistency.level=LOCAL_ONE
spark.cassandra.output.consistency.level=LOCAL_QUORUM
spark.cassandra.input.split.sizeInMB=512
spark.cassandra.output.concurrent.writes=5
```

For bulk reads and writes that skip CQL, consider **Cassandra Analytics** (Apache, External tool (OSS), 0.x, reads and writes SSTables through Sidecar). **DSE Analytics** is Native (paid edition / license) in DSE 6.9.
OLTP DC apps keep `local-datacenter = us-east`, so Spark scans never reach OLTP nodes.

**What changed vs M.2:** a dedicated DC with its own RF, `LOCAL_ONE` reads for scans, and bigger splits.
**Trade-offs:** the extra DC needs extra hardware and repair work. Analytics reads may be slightly stale, and heavy Spark writes still replicate back to the OLTP DC.

**Official docs:** [Production recommendations](https://cassandra.apache.org/doc/latest/cassandra/getting-started/production.html) · [Compaction overview](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/overview.html) · [cassandra.yaml](https://cassandra.apache.org/doc/latest/cassandra/managing/configuration/cass_yaml_file.html) · [Keyspaces multi-Region](https://docs.aws.amazon.com/keyspaces/latest/devguide/multiRegion-replication.html)

---

## N. Troubleshooting & Anti-Patterns

Start with `nodetool status`, `nodetool tpstats`, `nodetool tablestats <ks.table>`, `nodetool tablehistograms <ks> <table>` and `system.log`. Most Cassandra incidents come from the data model, not from the server.

### N.1 Connection exhaustion / `NoHostAvailableException`

- **Symptom:** clients log `NoHostAvailable`, `AllNodesFailedException` or `BusyConnectionException`. `nodetool clientstats` shows thousands of connections.
- **Diagnose:** `nodetool clientstats --by-protocol`, `SELECT * FROM system_views.clients;` (4.0+), and driver metrics (`pool.in-flight`, `pool.available-streams`).
- **Root causes:** a new `CqlSession` per request, too many app pods × large pool sizes, unbounded async requests, or the wrong `local-datacenter`.
- **Fix:** use one session per app, keep pool size 1–2 (D.9), add a driver throttler, and set `native_transport_max_concurrent_connections_per_ip`.
- **Prevent:** alert on connection count per node, and review driver config in code review.

### N.2 Slow queries / timeouts

- **Symptom:** `ReadTimeoutException` or `WriteTimeoutException`, and high p99 in `nodetool proxyhistograms`.
- **Diagnose:** the slow query log (`slow_query_log_timeout`), `TRACING ON` in cqlsh for one query (F.4), `nodetool tablehistograms` (SSTables per read, partition size) and `nodetool tpstats` for pending/blocked stages.
- **Root causes:** reads across partitions or `ALLOW FILTERING`, large partitions, many SSTables per read, tombstones, `IN` clauses with many keys, or overloaded nodes.
- **Fix:** model one table per query (F.2), bucket partitions, use the right compaction strategy (F.7), and replace big `IN` lists with parallel async single-key queries.
- **Prevent:** guardrails (`allow_filtering_enabled: false`), a slow-query dashboard, and load tests before release.

### N.3 Memory pressure / long GC pauses / OOM

- **Symptom:** `GCInspector` warnings over 1 s in `system.log`, nodes marked down during pauses, or `OutOfMemoryError`.
- **Diagnose:** `nodetool gcstats`, GC logs, `nodetool info` (heap use) and `nodetool tablestats` (memtable sizes, bloom filter off-heap use).
- **Root causes:** a heap that is too small or too big, large partitions read in full, tombstone scans, huge batches, a row cache that is too big, or too many tables (each table uses about 1 MiB of heap ⚠️ VERIFY).
- **Fix:** fixed heap of 16–24 GB with G1 (or ZGC on JDK 17 in 5.0 ⚠️ VERIFY support level), `offheap_objects` memtables, fix the large partitions, and smaller page sizes.
- **Prevent:** keep tables under about 200 per cluster (guardrail `tables_warn_threshold` ⚠️ VERIFY name) and alert on GC pause time.

### N.4 Disk full

- **Symptom:** writes fail, compaction cannot run ("Not enough space for compaction"), and the node stops if the commit log disk fills.
- **Diagnose:** `df -h`, `nodetool listsnapshots`, `nodetool tablestats` (space used live vs total), and `du -sh data/*/*/backups`.
- **Root causes:** old snapshots (including auto-snapshots from DROP/TRUNCATE), `incremental_backups` never cleared, STCS needing up to 50% free space for big compactions, hints piling up, or no cleanup after adding nodes.
- **Fix:** `nodetool clearsnapshot -t <name>` for snapshots you have confirmed you do not need, clear old `backups/` files, run `nodetool cleanup` after scale-out, and add disk or nodes.
- **Prevent:** alert at 50% (STCS) or 70% (LCS/UCS) disk use, set `auto_snapshot_ttl`, and cap `max_hints_size_per_host`.

> ⚠️ Danger: `nodetool clearsnapshot` with no tag deletes **all** snapshots on that node, including any you need for restores. Always pass `-t <tag>` and check `nodetool listsnapshots` first.

### N.5 Replicas out of sync / "replication lag"

- **Symptom:** different results at `ONE` vs `QUORUM`, growing hint files, and read-repair metrics rising.
- **Diagnose:** `nodetool netstats`, the hints directory size, `nodetool tpstats` (`HintsDispatcher`), Reaper history, and `nodetool getendpoints <ks> <table> <key>` to compare replicas.
- **Root causes:** a node was down longer than `max_hint_window`, dropped mutations under load, or repair has not run.
- **Fix:** run repair on the affected ranges (Reaper or `nodetool repair -pr`), and fix the overload that drops mutations.
- **Prevent:** schedule repair inside `gc_grace_seconds`, and read and write at `LOCAL_QUORUM` where it matters.

### N.6 Contention (LWT)

- **Symptom:** `CasWriteTimeoutException` or `WriteTimeoutException` with `writeType=CAS`, and LWT latency in seconds.
- **Diagnose:** `nodetool proxyhistograms` (CAS rows), and the `ClientRequest` CAS metrics `ContentionHistogram` and `UnfinishedCommit`.
- **Root causes:** many clients doing `IF` conditions on the same partition, or LWT used for every write.
- **Fix:** use LWT only where you really need compare-and-set, spread hot keys, and use Paxos v2 on 4.1+ (F.12).
- **Prevent:** design so that most writes are idempotent upserts.

### N.7 Low cache hit rate

- **Symptom:** high disk read IOPS while the hot set is small, and a key cache hit rate under 85% in `nodetool info`.
- **Diagnose:** `nodetool info` (Key Cache and Chunk Cache lines) and OS page cache stats (`free -g`, `cachestat` ⚠️ VERIFY tool availability).
- **Root causes:** the heap takes too much RAM and starves the page cache, or a random access pattern over a huge data set.
- **Fix:** keep the heap at or below 1/4–1/2 of RAM, use BTI (5.0, which removes the need for the key cache), and size `file_cache_size`.
- **Prevent:** monitor hit rates after each schema or traffic change.

### N.8 Hot partitions

- **Symptom:** one or a few nodes with much higher load or latency, with an even token spread in `nodetool status`.
- **Diagnose:** `nodetool toppartitions <ks> <table> 10000` (sample 10 s), `nodetool tablehistograms`, and per-node metrics.
- **Root causes:** a low-cardinality partition key (status, country, date only), celebrity users, or counters on one row.
- **Fix:** add a bucket to the partition key (for example `(user_id, bucket)` with `bucket = hash % N`), and cache hot reads in the app.
- **Prevent:** model reviews that estimate the largest partition before launch.

### N.9 Bad config / node will not start

- **Symptom:** the node exits at startup, with `ConfigurationException` in `system.log`.
- **Diagnose:** read the first `ERROR` in `system.log`, run `cassandra -f` in the foreground, and diff against the shipped yaml.
- **Root causes:** old 4.0-style names (`_in_ms`, `_in_kb`) mixed wrongly with new duration/size values, a changed `num_tokens` or `cluster_name` on an existing node, or a wrong `seeds` format.
- **Fix:** use the new names with units (`2000ms`, `64MiB`). Old names still work in 4.1/5.0 but not both at once ⚠️ VERIFY. Restore `cluster_name` and `num_tokens` to their original values.
- **Prevent:** keep configs in Git with templates, and roll changes to one node first.

### N.10 Backup failure / restore does not work

- **Symptom:** Medusa or snapshot jobs fail, or a test restore is missing data.
- **Diagnose:** Medusa logs, `nodetool listsnapshots`, and check that the schema was backed up with the data.
- **Root causes:** snapshots taken on some nodes only, no schema export, a token mismatch on restore, or expired cloud credentials.
- **Fix:** take cluster-wide snapshots with one tag, save `DESCRIBE SCHEMA` output, and restore with matching tokens (`initial_token`) or `sstableloader`.
- **Prevent:** a monthly restore drill into a scratch cluster (K.1).

### N.11 Upgrade failure

- **Symptom:** a node will not start on the new version, schema versions disagree, or clients fail after the upgrade.
- **Diagnose:** `nodetool describecluster` (schema versions), `nodetool version`, `system.log`, and the NEWS.txt items for your version jump.
- **Root causes:** skipping a major version (3.x → 5.0 directly is not supported), DDL during a mixed-version window, an old driver protocol, or setting `storage_compatibility_mode: NONE` too early.
- **Fix:** roll back the binary on that node while still in `CASSANDRA_4` mode. Run `nodetool upgradesstables` only after every node runs the new version.
- **Prevent:** follow K.7. Test in staging, upgrade drivers first, freeze DDL and repairs during the roll, and use one node at a time.

### N.12 Background jobs that are not needed

- **Symptom:** constant compaction or repair I/O, and disk use spikes.
- **Diagnose:** `nodetool compactionstats`, `nodetool compactionhistory`, and Reaper's schedule.
- **Root causes:** `snapshot_before_compaction: true`, overlapping repair schedules (Reaper plus cron `nodetool repair`), repeated major compactions, or `incremental_backups` with no shipper.
- **Fix:** keep one repair scheduler, turn off unused features, and remove cron jobs that run `nodetool compact`.
- **Prevent:** a written schedule (K.10) and config reviews.

### N.13 Tombstone overload (Cassandra-specific)

- **Symptom:** `Read N live rows and M tombstone cells` warnings, or `TombstoneOverwhelmingException` once the scan passes 100,000 tombstones.
- **Diagnose:** `system.log` warnings (which show the table and key), `nodetool tablestats` (`Average tombstones per slice`), and `sstablemetadata` (estimated droppable tombstones).
- **Root causes:** queue-like tables (insert then delete), deleting many rows in a wide partition, writing `null` values (each one is a tombstone), collection overwrites, or mixed TTLs under STCS.
- **Fix:** redesign queues (time-bucketed partitions, TWCS), use `UNSET` instead of `null` in prepared statements, use range deletes, and repair so tombstones can be purged after `gc_grace_seconds`.
- **Prevent:** review delete patterns at design time, and alert on tombstone warnings.

> ⚠️ Danger: raising `tombstone_failure_threshold` to make the error go away hides the problem and lets single queries pull huge amounts of data onto the heap, which can crash nodes with OOM. Fix the data model instead.

### N.14 Large partitions (Cassandra-specific)

- **Symptom:** `Writing large partition` warnings during compaction, heap spikes, slow reads on certain keys, and repair or streaming of those keys being slow.
- **Diagnose:** `nodetool tablehistograms` (partition size p99 and max), `nodetool tablestats` (`Compacted partition maximum bytes`), and the `system.large_partitions` table (DSE) ⚠️ VERIFY OSS equivalent; 5.0 has `partition_size_warn_threshold` guardrails.
- **Root causes:** unbounded partitions (all events for one user forever) or a missing time bucket.
- **Fix:** add a time or hash bucket to the partition key and migrate data with Spark or DSBulk. Aim for under about 100 MB and under about 100k rows per partition.
- **Prevent:** set the size guardrails to warn, and estimate partition growth in design reviews.

### N.15 Repair failures and zombie data (Cassandra-specific)

- **Symptom:** repairs hang or fail ("Repair session failed", validation errors), or deleted rows come back.
- **Diagnose:** Reaper UI, `nodetool repair_admin list` (incremental, 4.0+), `system.log` on all replicas, and `nodetool netstats`.
- **Root causes:** repair not completed within `gc_grace_seconds`, overloaded nodes, mixing incremental and full repair wrongly on old versions, or a node down for longer than `gc_grace_seconds` that then rejoined.
- **Fix:** run segment repairs with Reaper. A node that was down longer than `gc_grace_seconds` must be wiped and replaced, not restarted. For stuck incremental sessions use `nodetool repair_admin cancel`.
- **Prevent:** an alert when "time since last successful repair" passes 70% of `gc_grace_seconds`.

### N.16 Dropped mutations / overload (Cassandra-specific)

- **Symptom:** `MUTATION messages were dropped in last 5000 ms` in the log, and `Dropped` counts in `nodetool tpstats`.
- **Diagnose:** `nodetool tpstats` (Pending, Blocked, Dropped per stage), disk latency (`iostat -x`), and GC logs.
- **Root causes:** write bursts beyond capacity, slow disks, GC pauses, or large batches.
- **Fix:** add a driver throttler, add nodes, fix GC, and split batches. Run repair afterwards so missed writes are restored.
- **Prevent:** capacity headroom (CPU under 60%, disk under 50–70%) and alerts on dropped messages.

### N.17 Schema disagreement (Cassandra-specific)

- **Symptom:** `nodetool describecluster` shows more than one schema version, DDL hangs, or errors like "unconfigured table".
- **Diagnose:** `nodetool describecluster`, and `system.log` around the DDL time.
- **Root causes:** concurrent DDL from several clients, a node down during DDL, or DDL during an upgrade.
- **Fix:** wait for agreement (the driver waits up to `advanced.control-connection.schema-agreement.timeout`). If one node stays different, `nodetool resetlocalschema` on that node ⚠️ VERIFY behaviour in 5.0, or restart it.
- **Prevent:** run DDL from one migration tool (K.3) and never from app startup code. 6.0 (alpha) adds Cluster Metadata Service (CMS) to fix this class of problem.

### N.18 Anti-patterns at a glance

| Anti-pattern | Why it hurts | Do instead |
|---|---|---|
| `ALLOW FILTERING` in app queries | Full scans of every node | A new table or SAI index (5.0) |
| Multi-partition logged batches for "speed" | Coordinator load, batchlog writes | Async single writes |
| Queue tables (insert, read, delete) | Tombstones | A real queue (Kafka) or time-bucketed TWCS tables |
| `SELECT *` without a partition key | Range scan | Query by key |
| Secondary 2i index on a high-cardinality column | Scatter-gather reads | SAI (5.0) or a lookup table |
| Very wide unbounded partitions | GC, slow repair | Bucketing |
| RF 1 or `SimpleStrategy` in prod | Data loss and no DC awareness | NTS with RF 3 |
| Read-before-write in app code | Double latency, races | Upserts or LWT only where needed |
| Writing `null`s | Tombstones | `UNSET` / omit columns |
| Materialized views in prod | Experimental, can go out of sync | App-maintained tables |

**Official docs:** [Troubleshooting](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/troubleshooting.html) ⚠️ VERIFY URL · [nodetool](https://cassandra.apache.org/doc/latest/cassandra/managing/tools/nodetool/nodetool.html) · [Repair](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/repair.html) · [Guardrails](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/guardrails.html) ⚠️ VERIFY URL

---

## O. Quick Reference & Checklists

### O.1 Essential commands

```bash
nodetool status                          # ring, load, ownership, UN/DN per node
nodetool describecluster                 # schema versions, snitch, partitioner
nodetool tpstats                         # thread pools: pending / blocked / dropped
nodetool tablestats ks.table             # per-table size, SSTables, tombstones, latencies
nodetool tablehistograms ks table        # partition size, SSTables per read, latency percentiles
nodetool proxyhistograms                 # coordinator read/write/CAS latency
nodetool compactionstats -H              # running and pending compactions
nodetool info                            # heap, caches, uptime, load
nodetool toppartitions ks table 10000    # hot keys over 10 s
nodetool snapshot -t pre_change ks       # snapshot before risky work
nodetool repair -pr ks                   # primary-range repair (prefer Reaper)
nodetool cleanup ks                      # after adding nodes
nodetool drain && sudo systemctl stop cassandra   # clean shutdown before restart/upgrade
cqlsh --ssl -u app -e "DESCRIBE KEYSPACE ks" > ks_schema.cql
```

```sql
CONSISTENCY LOCAL_QUORUM;
TRACING ON;
SELECT * FROM system_views.settings WHERE name = 'compaction_throughput';
SELECT * FROM system_views.clients;
SELECT * FROM system_views.thread_pools;
```

### O.2 Top 20 parameters

| # | Parameter | Unit | Default (5.0.9) | Starting point | Change scope |
|---|---|---|---|---|---|
| 1 | `-Xms`/`-Xmx` | GB | Auto-calculated ⚠️ VERIFY | 16 GB (8–31 GB) | restart |
| 2 | `num_tokens` | count | 16 | 16 | fixed after bootstrap |
| 3 | `endpoint_snitch` | class | `SimpleSnitch` | `GossipingPropertyFileSnitch` | restart (risky to change live) |
| 4 | Keyspace replication | RF | none (set per keyspace) | NTS, RF 3 per DC | per-keyspace + repair |
| 5 | `concurrent_reads` | threads | 32 | 16 × disks / 64+ on NVMe | restart |
| 6 | `concurrent_writes` | threads | 32 | 8 × cores | restart |
| 7 | `concurrent_compactors` | threads | min(disks, cores), 2–8 | 2–4 | restart / `nodetool setconcurrentcompactors` |
| 8 | `compaction_throughput` | MiB/s | 64 MiB/s | 128–256 MiB/s on NVMe | restart / `nodetool setcompactionthroughput` |
| 9 | Table `compaction` | class | STCS | UCS (5.0), LCS read-heavy, TWCS time series | per-table |
| 10 | `memtable_allocation_type` | enum | `heap_buffers` | `offheap_objects` | restart |
| 11 | `key_cache_size` | MiB | min(5% heap, 100 MiB) | Default; raise if hit rate < 85% | restart / nodetool |
| 12 | `file_cache_size` | MiB | min(1/4 heap, 512 MiB) | Default to 2 GiB | restart |
| 13 | `read_request_timeout` | ms | 5000ms | Default | restart |
| 14 | `write_request_timeout` | ms | 2000ms | Default | restart |
| 15 | `max_hint_window` | duration | 3h | 3h | restart / nodetool |
| 16 | `gc_grace_seconds` (table) | s | 864000 (10 days) ⚠️ VERIFY | Keep; repair more often than this | per-table |
| 17 | `default_time_to_live` (table) | s | 0 (no TTL) | Set for time series | per-table (new writes only) |
| 18 | `authenticator` / `authorizer` | class | AllowAll | `PasswordAuthenticator` / `CassandraAuthorizer` | restart (rolling) |
| 19 | `client_encryption_options.enabled` | bool | false | true | restart |
| 20 | Driver consistency level | enum | `LOCAL_ONE` (Java driver) | `LOCAL_QUORUM` | per-query / per profile |

### O.3 Performance checklist

- [ ] Every query is served by one partition (no `ALLOW FILTERING`, no unbounded `IN`)
- [ ] Largest partition is under about 100 MB (`nodetool tablehistograms`)
- [ ] Compaction strategy matches the workload (UCS / LCS / TWCS)
- [ ] SSTables per read p99 is 1–3 for latency-critical tables
- [ ] Driver is token-aware and DC-aware, with prepared statements and one session
- [ ] Heap fixed and sized; GC pauses under 500 ms p99
- [ ] No pending/blocked stages in `nodetool tpstats` during peak
- [ ] Compression chunk size tuned for read-heavy tables
- [ ] Load test run with `cassandra-stress` or `nosqlbench` on the real data model

### O.4 Production readiness checklist

- [ ] At least 3 nodes per DC across 3 racks/AZs, NTS with RF 3
- [ ] `system_auth` (and `system_distributed`, `system_traces`) replicated with NTS ⚠️ VERIFY which system keyspaces need manual RF in 5.0
- [ ] `GossipingPropertyFileSnitch` and a correct `cassandra-rackdc.properties` on every node
- [ ] Repair scheduled (Reaper) and finishing inside `gc_grace_seconds`
- [ ] Backups (Medusa or snapshots + shipping) and a tested restore
- [ ] Disk alerts at 50–70%; `auto_snapshot_ttl` set
- [ ] Configs in Git; rolling restart runbook; upgrade runbook (K.7)
- [ ] Driver versions current; `local-datacenter` set in every app
- [ ] Guardrails turned on at warn level at least

### O.5 Security checklist

- [ ] `PasswordAuthenticator` (or mTLS in 5.0) and `CassandraAuthorizer` enabled
- [ ] Default `cassandra` superuser replaced and disabled
- [ ] Least-privilege roles per app; no app uses a superuser
- [ ] Client TLS and internode TLS (`internode_encryption: all`)
- [ ] Ports 7000/9042/7199 limited to known networks; JMX needs authentication or is bound to localhost
- [ ] Disk encryption (cloud volume or LUKS) for data, commit logs and backups
- [ ] Audit logging on for DDL, DCL and auth events where compliance needs it
- [ ] UDFs disabled unless reviewed
- [ ] Dynamic data masking (5.0) on PII columns where useful
- [ ] Secrets in a vault, not in `cassandra.yaml` in Git

### O.6 Monitoring checklist

- [ ] Node up/down and `nodetool status` load balance
- [ ] Client read/write p99 latency and timeouts/unavailables
- [ ] Pending compactions and SSTables per read
- [ ] Dropped messages per stage
- [ ] GC pause time and heap use
- [ ] Disk use and disk latency
- [ ] Hints stored / replayed
- [ ] Time since last successful repair per table
- [ ] Tombstone and large-partition warnings in logs
- [ ] Keyspaces: throttling events and consumed capacity in CloudWatch ⚠️ VERIFY metric names

### O.7 Cost checklist

- [ ] RF matches real needs (RF 3 per DC; analytics DC with RF 2 if acceptable)
- [ ] TTLs on data that expires; TWCS for time series
- [ ] Compression on (LZ4, or Zstd for cold data)
- [ ] Old snapshots and incremental backups cleared
- [ ] `internode_compression` on for cross-AZ / cross-region traffic
- [ ] Right-sized nodes (CPU under 60% at peak is enough headroom)
- [ ] Keyspaces: on-demand for spiky or new tables, provisioned + auto scaling for steady load (H)
- [ ] Keyspaces/Astra: no full scans; reads sized to minimize capacity units
- [ ] Unused tables and keyspaces dropped (after a snapshot)

### O.8 Tools

| Tool | Use | Label |
|---|---|---|
| `nodetool`, `cqlsh`, `sstable*` tools | Admin, queries, offline SSTable work | Native |
| `cassandra-stress` | Load testing | Native |
| Cassandra Reaper | Repair scheduling | External tool (OSS) |
| Cassandra Medusa | Backup and restore | External tool (OSS) |
| K8ssandra / cass-operator | Kubernetes operator | External tool (OSS) |
| DSBulk | Bulk load / unload CSV and JSON | External tool (OSS) |
| ZDM proxy | Zero-downtime migration | External tool (OSS) |
| nosqlbench | Advanced load testing | External tool (OSS) |
| Cassandra Sidecar / Analytics | Side-car ops API; Spark bulk SSTable I/O | External tool (OSS) |
| Spark Cassandra Connector | Spark reads/writes | External tool (OSS) |
| Prometheus JMX exporter + Grafana | Metrics | External tool (OSS) |
| DataStax OpsCenter / Mission Control | Cluster management for DSE/HCD | External tool (commercial) |
| AxonOps | Monitoring, repair, backup | External tool (commercial) |
| Amazon Keyspaces / Azure MI / Astra DB | Hosted Cassandra-compatible service | Managed-service only |

**Official docs:** [nodetool](https://cassandra.apache.org/doc/latest/cassandra/managing/tools/nodetool/nodetool.html) · [cqlsh](https://cassandra.apache.org/doc/latest/cassandra/managing/tools/cqlsh.html) · [cassandra-stress](https://cassandra.apache.org/doc/latest/cassandra/managing/tools/cassandra_stress.html) · [Security](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/security.html)

---

## Sources

All accessed 2026-12-17.

- Apache Cassandra — downloads and supported releases: https://cassandra.apache.org/_/download.html
- Apache Cassandra — documentation home (5.0): https://cassandra.apache.org/doc/latest/
- Apache Cassandra — cassandra.yaml reference: https://cassandra.apache.org/doc/latest/cassandra/managing/configuration/cass_yaml_file.html
- Apache Cassandra — 5.0 cassandra.yaml source: https://github.com/apache/cassandra/blob/cassandra-5.0/conf/cassandra.yaml
- Apache Cassandra — 4.1 cassandra.yaml source: https://github.com/apache/cassandra/blob/cassandra-4.1/conf/cassandra.yaml
- Apache Cassandra — NEWS.txt (upgrade notes): https://github.com/apache/cassandra/blob/cassandra-5.0/NEWS.txt
- Apache Cassandra — compaction (STCS, LCS, TWCS, UCS): https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/overview.html
- Apache Cassandra — repair: https://cassandra.apache.org/doc/latest/cassandra/managing/operating/repair.html
- Apache Cassandra — Storage-Attached Indexing (SAI): https://cassandra.apache.org/doc/latest/cassandra/developing/cql/indexing/sai/sai-overview.html
- Apache Cassandra — security: https://cassandra.apache.org/doc/latest/cassandra/managing/operating/security.html
- Apache Cassandra — nodetool: https://cassandra.apache.org/doc/latest/cassandra/managing/tools/nodetool/nodetool.html
- Apache Cassandra — production recommendations: https://cassandra.apache.org/doc/latest/cassandra/getting-started/production.html
- Apache Cassandra — ecosystem: https://cassandra.apache.org/_/ecosystem.html
- Apache Cassandra Java driver — reference.conf (4.x): https://github.com/apache/cassandra-java-driver/blob/4.x/core/src/main/resources/reference.conf
- Apache Cassandra Python / Go / Node drivers: https://github.com/apache/cassandra-python-driver · https://github.com/apache/cassandra-gocql-driver · https://github.com/apache/cassandra-nodejs-driver
- Apache Cassandra Sidecar: https://github.com/apache/cassandra-sidecar
- Apache Cassandra Analytics: https://github.com/apache/cassandra-analytics
- Amazon Keyspaces — developer guide: https://docs.aws.amazon.com/keyspaces/latest/devguide/what-is-keyspaces.html
- Amazon Keyspaces — read/write capacity modes: https://docs.aws.amazon.com/keyspaces/latest/devguide/ReadWriteCapacityMode.html
- Amazon Keyspaces — functional differences from Apache Cassandra: https://docs.aws.amazon.com/keyspaces/latest/devguide/functional-differences.html
- Amazon Keyspaces — quotas: https://docs.aws.amazon.com/keyspaces/latest/devguide/quotas.html
- Amazon Keyspaces — pricing: https://aws.amazon.com/keyspaces/pricing/
- Azure Managed Instance for Apache Cassandra — overview: https://learn.microsoft.com/azure/managed-instance-apache-cassandra/introduction
- DataStax Astra DB — documentation: https://docs.datastax.com/en/astra-db-serverless/index.html
- DataStax HCD / DSE 6.9 — documentation: https://docs.datastax.com/en/hyper-converged-database/ · https://docs.datastax.com/en/dse/6.9/
- Cassandra Reaper: https://cassandra-reaper.io/
- Cassandra Medusa: https://github.com/thelastpickle/cassandra-medusa
- K8ssandra: https://docs.k8ssandra.io/
- DSBulk: https://github.com/datastax/dsbulk
- ZDM proxy: https://github.com/datastax/zdm-proxy
- ScyllaDB — documentation (compatible-but-different mention): https://docs.scylladb.com/

# Apache HBase — Architecture, Configuration & Efficiency Guide

> Commands reference: [01-commands.md](01-commands.md) (data model, shell CRUD, filters, row key patterns, Phoenix, Hive/Spark, HBase vs Cassandra, interview questions). This guide does not repeat those; it covers how HBase runs, how to configure and size it, and how to keep it efficient.
> Versions covered: Apache HBase 2.5.x (2.5.16, labelled "stable release" on the downloads page), 2.6.x (2.6.7) and 3.0.x (3.0.0, released 2026-08-05). 2.4 and earlier are end-of-life and are mentioned only for history.
> Editions / services: Apache HBase (Apache License 2.0, the only "edition"). Amazon EMR HBase incl. S3 storage mode and read replicas (Managed-service only), Azure HDInsight HBase (Managed-service only), Google Cloud Bigtable with the HBase-compatible client (Managed-service only, API-compatible, not HBase), Cloudera Data Platform / Cloudera Operational Database (External tool (commercial)).
> Last verified: 2026-12-17 (defaults checked against the hbase-default.xml section of the Apache HBase Reference Guide, release/download pages, and the Amazon EMR HBase docs on this date)

**How to read this guide.** Every feature carries one label:
`Native` (in Apache HBase) · `Native (paid edition / license)` (not used: Apache HBase has no paid edition) · `Managed-service only` (EMR, HDInsight, Bigtable) · `External tool (OSS)` · `External tool (commercial)` (Cloudera and other vendor tooling).
"Default" always means the documented out-of-the-box value from `hbase-default.xml` for the version named. "Starting point" is a rule of thumb to begin load testing from, never a promise of the best value. Confirm any default on your own build with `hbase org.apache.hadoop.hbase.util.HBaseConfTool <key>`.

---

## ⚡ Efficiency at a Glance

The question this guide answers: *how do I make HBase do the most work with the fewest resources, with nothing sitting idle or over-provisioned?* These are the levers, roughly in order of impact.

| Lever | What it saves | Type (Native/Paid/Managed/External) | Where configured | Section |
|---|---|---|---|---|
| Row key design (salting/hashing/reversing) + pre-splitting new tables | Hot RegionServers, idle RegionServers, split storms | Native | Schema; `create ... SPLITS` | F, N |
| Off-heap BucketCache (`CombinedBlockCache`) with a modest heap + G1 | Heap size, GC pauses, disk reads | Native | `hbase.bucketcache.ioengine/size`, `HBASE_OFFHEAPSIZE` | C, E |
| Compression (ZSTD/Snappy/LZ4) + data block encoding (`FAST_DIFF`/`ROW_INDEX_V1`) | Disk, HDFS/S3 storage, network, cache footprint | Native | Column family `COMPRESSION`, `DATA_BLOCK_ENCODING` | E, H |
| Bloom filters (`ROW`, `ROWCOL`) | Disk seeks on point gets | Native | Column family `BLOOMFILTER` | E, F |
| Compaction tuning (ratio, off-peak hours, throughput limits, date-tiered for time series) | Disk I/O, write amplification, latency spikes | Native | `hbase.hstore.compaction.*`, `hbase.offpeak.*` | C, F, K |
| One shared `Connection` per process; light `Table`/`BufferedMutator` per thread | RPC sockets, ZK sessions, meta lookups, client threads | Native (client) | Application code | D |
| Handler counts + split read/write/scan call queues | Server threads, queueing latency, one slow scan blocking everything | Native | `hbase.regionserver.handler.count`, `hbase.ipc.server.callqueue.*` | C, F |
| HDFS short-circuit reads + data locality | Network hops, DataNode CPU, read latency | Native (HDFS) | `dfs.client.read.shortcircuit`, `dfs.domain.socket.path` | C, F |
| TTL / `MAX_VERSIONS` / `MIN_VERSIONS` on column families | Storage; removes purge jobs | Native | Column family attributes | H |
| Region size + region count per RS (normalizer, merges) | Heap per region, MemStore flush storms, Master work | Native | `hbase.hregion.max.filesize`, `normalizer_switch` | G, H |
| Quotas (throttle + space) and RSGroups | Noisy-neighbour waste; over-provisioning for peaks | Native | `hbase.quota.enabled`, `set_quota`, rsgroup commands | H, I |
| Durability per table/mutation (`ASYNC_WAL`, `SKIP_WAL` only for rebuildable data) | WAL sync I/O, write latency | Native | Table `DURABILITY`, `Mutation.setDurability` | F |
| S3 storage mode (compute decoupled from storage; shut clusters down without losing data) | Idle compute, HDFS replication (3x) storage | Managed-service only (EMR) | `hbase.emr.storageMode=s3`, `hbase.rootdir=s3://...` | B, H |
| EMR read-replica clusters on the same S3 root | Separate full copy for read/analytics | Managed-service only (EMR) | `hbase.emr.readreplica.enabled(.v2)` | G, H |
| Bulk load (HFiles via MapReduce/Spark) instead of `put` for large backfills | WAL, MemStore, flush and compaction work | Native | `ImportTsv`, `completebulkload`, Spark bulk load | F, L |
| Snapshot-based backup/copy instead of `CopyTable`/`Export` | Cluster CPU and RPC load during backups | Native | `snapshot`, `ExportSnapshot` | G, K |
| MOB for 100 KB–10 MB cells | Compaction rewrite of large values | Native | Column family `IS_MOB`, `MOB_THRESHOLD` | E, F |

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

HBase is a distributed, sorted, sparse, multi-versioned key-value store modelled on Google's Bigtable paper. It runs on top of a distributed file system (HDFS in classic deployments, Amazon S3 in EMR S3 storage mode) and uses ZooKeeper for coordination. The data model and the "who does what" summary are in [01-commands.md](01-commands.md); this section goes one level deeper, into the parts you configure and size.

### A.1 Process model

| Process | Count in production | Role | Default ports (RPC / web UI) |
|---|---|---|---|
| **HMaster** (active) | 1 active | DDL (create/alter/drop), region assignment, load balancing, normalizer, catalog janitor, cleaner chores, procedure execution (Procedure v2) | 16000 / 16010 |
| **HMaster** (backup) | 1–2 standby | Waits on a ZooKeeper lock; takes over if the active Master dies | 16000 / 16010 |
| **RegionServer** | 3 to thousands | Serves reads and writes for the regions it hosts; owns MemStores, BlockCache, WAL; runs flushes, compactions and splits | 16020 / 16030 |
| **ZooKeeper** ensemble | 3 or 5 | Master election, RegionServer liveness (ephemeral znodes), location of `hbase:meta` (in 2.x ZK registry), some replication state | 2181 (client), 2888 / 3888 (quorum) |
| **HDFS NameNode / DataNodes** | 2 NN (HA) + 1 DN per RS host | Stores HFiles and WALs; HBase relies on HDFS for durability (3x replication by default) | Hadoop defaults |
| **REST server** (optional) | 0–n | HTTP/JSON gateway (Stargate) | 8080 |
| **Thrift server** (optional) | 0–n | Thrift gateway for non-Java clients | 9090 |

Key point: **the Master is not on the data path.** Clients find region locations through the connection registry and `hbase:meta`, then talk to RegionServers directly. A Master outage blocks DDL, assignment and balancing, but reads and writes to already-assigned regions continue.

Since 2.0 all Master operations run as **procedures** (Procedure v2 / AssignmentManager v2) whose state is persisted so they survive Master failover. Since 2.3 the procedure store lives in a local "master region" rather than a separate procedure WAL ⚠️ VERIFY.

### A.2 Storage layout

```text
hbase.rootdir (e.g. hdfs://<nn>/hbase or s3://<bucket>/<path>/)
├── data/
│   ├── hbase/meta/...            # hbase:meta catalog table
│   ├── hbase/namespace/...       # namespace table (folded into meta in 3.0 ⚠️ VERIFY)
│   └── <namespace>/<table>/<encoded-region>/<column-family>/<hfile>
├── archive/                      # HFiles kept for snapshots / replication / cleaner TTL
├── .hbase-snapshot/              # snapshot manifests
├── MasterData/                   # master local region (procedures) 2.3+
├── WALs/<regionserver>/          # live WALs  (may live under hbase.wal.dir instead)
├── oldWALs/                      # rolled WALs waiting for replication / cleaner TTL
└── corrupt/                      # WALs that failed to split
```

- **Table → regions.** A table is split by row key range into **regions**. Each region is served by exactly one RegionServer at a time (plus optional read-only region replicas).
- **Region → stores.** Each region has one **Store** per column family. Each Store has one **MemStore** (in memory) and zero or more **HFiles** (StoreFiles) on disk.
- **HFile v3** (`hfile.format.version=3`, default) holds sorted KeyValues in data blocks (default `BLOCKSIZE` 64 KB per column family), plus index blocks, bloom filter blocks, and tags (needed for cell ACLs, visibility labels, MOB references).
- **Why column family count matters:** every family is a separate set of files and a separate MemStore, flushed together per region by default policy. Keep it to 1–3 families.

### A.3 Write path

1. Client looks up the region location (cached after the first lookup) and sends a `Put`/`Delete`/`Increment` batch to the RegionServer.
2. RegionServer appends the edit to the **WAL** (write-ahead log), one WAL per RegionServer by default (or several with `multiwal`).
3. The WAL is synced to HDFS according to the **durability** setting (`SYNC_WAL` default; `ASYNC_WAL`, `SKIP_WAL`, `FSYNC_WAL` available).
4. The edit is applied to the region's **MemStore** (a sorted in-memory structure, by default with MSLAB chunk allocation to reduce heap fragmentation).
5. The client gets an ack. Data is now durable (in the WAL) and readable (from the MemStore).
6. When a MemStore reaches `hbase.hregion.memstore.flush.size` (default 128 MB), or global MemStore pressure hits its limit, the MemStore is **flushed** to a new HFile.
7. When enough HFiles accumulate, **compaction** merges them (minor: some files; major: all files, dropping deletes and expired versions).
8. When a region grows past the split policy threshold, it **splits** into two daughter regions.

Write blocking happens when a region's MemStore reaches `flush.size × hbase.hregion.memstore.block.multiplier` (default 4 → 512 MB), when a store has more than `hbase.hstore.blockingStoreFiles` HFiles (default 16), or when global MemStore usage reaches the upper limit. These are the source of most "writes stall" incidents (see N.4, N.15).

### A.4 Read path

1. Client locates the region and sends a `Get` (internally a one-row `Scan`) or `Scan`.
2. The RegionServer builds a **StoreScanner** per store that merges, in sort order: the MemStore (and any in-memory-compaction segments) plus all HFiles that may contain the row.
3. Per HFile, **bloom filters** and time-range metadata let it skip files that cannot contain the row/column.
4. Block reads go first to the **BlockCache** (on-heap LRU and/or off-heap BucketCache). On a miss the block is read from HDFS: ideally through **short-circuit local reads** if the HFile block is on the local DataNode.
5. The merged cells are filtered (versions, TTL, deletes, user filters) and returned in batches controlled by `hbase.client.scanner.caching` and `hbase.client.scanner.max.result.size` (default 2 MB).

Read cost grows with the **number of HFiles per store** (more files = more seeks), which is why compaction is a read-performance feature, not just housekeeping.

### A.5 Memory architecture

| Region of RegionServer memory | Default share | Controlled by |
|---|---|---|
| Global MemStore (all regions) | 0.4 of heap (effective default; key ships empty in `hbase-default.xml`) | `hbase.regionserver.global.memstore.size` |
| Flush starts forcing at | 0.95 of the global MemStore limit | `hbase.regionserver.global.memstore.size.lower.limit` |
| On-heap BlockCache (L1, LRU) | 0.4 of heap | `hfile.block.cache.size` |
| Off-heap MemStore | 0 (disabled) | `hbase.regionserver.offheap.global.memstore.size` (MB) |
| Off-heap BucketCache (L2) | not configured | `hbase.bucketcache.ioengine`, `hbase.bucketcache.size` |
| Everything else (RPC buffers, scanners, indexes, JVM overhead) | ≥ 0.2 of heap | Implicit |

HBase refuses to start if `global.memstore.size + hfile.block.cache.size > 0.8` of heap, leaving at least 20% of heap for everything else ⚠️ VERIFY (the check exists; confirm exact error text for your version).

Off-heap memory (BucketCache `offheap`, off-heap MemStore, Netty RPC buffers in 2.x via the ByteBuffAllocator pool) is capped by `-XX:MaxDirectMemorySize`, which `hbase-env.sh` sets from `HBASE_OFFHEAPSIZE`.

### A.6 I/O model

- **WAL:** sequential appends, synced per batch. Since 2.0 the default WAL provider is **asyncfs** (`AsyncFSWAL`, fan-out to DataNodes over Netty) ⚠️ VERIFY default per release. `filesystem` (`FSHLog`) remains available. `multiwal` gives several WAL pipelines per RS for write-heavy hosts.
- **Flushes:** large sequential writes of new HFiles.
- **Compactions:** read many HFiles + write one; the biggest I/O consumer in most clusters. Throttled by `PressureAwareCompactionThroughputController` (lower/higher bound 50 MB/s / 100 MB/s per RS by default).
- **Reads:** random block reads; served from BlockCache, OS page cache, or disk.
- **Checksums:** HBase writes its own block checksums (`hbase.regionserver.checksum.verify=true`, CRC32C, 16 KB per checksum) so HDFS checksum reads can be skipped, halving read I/O.

### A.7 Replication (cross-cluster)

HBase **cluster replication** ships WAL edits asynchronously from a source cluster to one or more peer clusters (master-slave, master-master, cyclic). It is per-column-family opt-in (`REPLICATION_SCOPE => 1`). Since 2.1 there are also **serial replication** (preserves per-region order) and **synchronous replication** (DA/standby state model) ⚠️ VERIFY maturity of sync replication for your version.

Within one cluster, **region replicas** (`REGION_REPLICATION => N`) give read-only secondary copies of a region on other RegionServers with **timeline consistency** (reads may be stale; the client opts in with `Consistency.TIMELINE`).

### A.8 Distribution: regions, splitting, balancing

- **Auto-split:** default policy `SteppingSplitPolicy`: split at 2 × flush size while the table has 1 region on this RS, then at `hbase.hregion.max.filesize` (default 10 GB).
- **Pre-split:** create tables with explicit split points (see [01-commands.md](01-commands.md) §6) to avoid all writes hitting one region on day one.
- **Balancer:** `StochasticLoadBalancer` runs every `hbase.balancer.period` (default 300000 ms) and weighs region count, table skew, locality, read/write load and MemStore size.
- **Normalizer:** `SimpleRegionNormalizer` (default period 300000 ms) splits too-large and merges too-small regions when enabled per table (`NORMALIZATION_ENABLED`) and globally (`normalizer_switch true`).

### A.9 Consistency model

- **Strong consistency per row:** all mutations to one row are atomic; a read after an acknowledged write sees it (from the primary region). This is why HBase is classed CP.
- **Row-level ACID only.** No multi-row transactions natively (Apache Phoenix, Apache Omid and Apache Tephra (retired) add them on top). `checkAndMutate` and `mutateRow` give conditional/atomic single-row operations; `MultiRowMutationEndpoint` coprocessor allows multi-row atomic mutations within one region.
- **Availability cost:** when a RegionServer dies, its regions are unavailable until the Master detects the failure (ZK session timeout, default `zookeeper.session.timeout` 90000 ms), splits its WALs, and reassigns regions. Region replicas reduce read unavailability.

### A.10 Deployment models

| Model | What it is | Label |
|---|---|---|
| Standalone | One JVM runs Master, RS and an embedded ZK; local filesystem. Dev only. | Native |
| Pseudo-distributed | Separate daemons on one host, usually over a local HDFS. Testing. | Native |
| Fully distributed on HDFS | Classic on-prem/IaaS: RS co-located with DataNodes for locality. | Native |
| Amazon EMR on HDFS | EMR manages install/config; cluster storage is local HDFS. | Managed-service only |
| Amazon EMR with S3 storage mode | HFiles on S3; WALs on HDFS (or EMR WAL); cluster can be terminated and recreated against the same root. | Managed-service only |
| Azure HDInsight HBase | Managed cluster with storage on Azure Storage / ADLS Gen2; optional "accelerated writes" on managed disks for WAL. HDInsight 5.1 is current (GA 2023-11-01, retirement not announced); 4.0 retired 2025-03-31. | Managed-service only |
| Google Cloud Bigtable + HBase client | Not HBase: a separate managed service exposing the HBase 1.x/2.x client API; no server config, no coprocessors, subset of filters, microsecond timestamps. | Managed-service only |
| Cloudera Data Platform / Cloudera Operational Database | Vendor distribution and DBaaS built on Apache HBase. | External tool (commercial) |
| Kubernetes | No official Apache operator; community charts / vendor operators only. | External tool (OSS) / (commercial) ⚠️ VERIFY |

### A.11 What changed recently

| Version | Change |
|---|---|
| 2.3.0 | `MasterRegistry` (clients bootstrap from Masters instead of ZK). Deprecated in 2.5.0. |
| 2.4.0 | Region server groups (RSGroup) moved into core ⚠️ VERIFY; slow/large log recording (`get_slowlog_responses`). |
| 2.5.0 | `RpcConnectionRegistry` (bootstrap from any RegionServer/Master via `hbase.client.bootstrap.servers`); pure-Java compression codecs ⚠️ VERIFY; JDK 17 preliminary. |
| 2.6.0 | JDK 17 supported; Netty-based TLS for RPC (`hbase.server.netty.tls.enabled`) ⚠️ VERIFY; continuous backup/restore improvements ⚠️ VERIFY. |
| 3.0.0 | Requires JDK 17+; drops Hadoop 2; `RpcConnectionRegistry` is the default; removed deprecated APIs (old `HTable`-era classes, `MasterRegistry` path ⚠️ VERIFY). |

### A.12 Architecture diagram

```mermaid
flowchart LR
    subgraph Client["Client process"]
        APP["Application"] --> CONN["Connection (shared, thread-safe)"]
        CONN --> CACHE["Region location cache"]
    end

    subgraph Coord["Coordination"]
        ZK["ZooKeeper ensemble (3/5 nodes)"]
    end

    subgraph Masters["HMaster (active + backup)"]
        M["Active HMaster\nassignment, balancer, normalizer,\nprocedures, cleaners"]
        MB["Backup HMaster"]
    end

    subgraph RS1["RegionServer (one of N)"]
        H["RPC handlers + call queues"]
        WAL["WAL (asyncfs / multiwal)"]
        subgraph Region["Region (row-key range)"]
            MS["MemStore per column family"]
            ST["Store -> HFiles"]
        end
        BC["BlockCache\nL1 on-heap LRU (index/bloom)\nL2 off-heap BucketCache (data)"]
    end

    subgraph FS["Storage: HDFS (or S3 on EMR)"]
        HF["HFiles"]
        WF["WAL files"]
    end

    CONN -- "1. bootstrap (ZK or RPC registry)" --> ZK
    CONN -- "2. locate region in hbase:meta" --> RS1
    CONN -- "3. Get / Put / Scan" --> H
    H --> WAL --> WF
    H --> MS -- "flush" --> HF
    H --> BC
    BC -- "miss" --> HF
    ST --- HF
    M -. "assign / balance" .-> RS1
    M --- ZK
    MB --- ZK
    RS1 -- "ephemeral znode heartbeat" --> ZK
```

**Official docs:** [Apache HBase Reference Guide — Architecture](https://hbase.apache.org/book.html#_architecture) · [Regions](https://hbase.apache.org/book.html#regions.arch) · [Write Ahead Log](https://hbase.apache.org/book.html#wal) · [Region replicas](https://hbase.apache.org/book.html#arch.timelineconsistent.reads) · [Amazon EMR HBase on S3](https://docs.aws.amazon.com/emr/latest/ReleaseGuide/emr-hbase-s3.html) · [Bigtable and the HBase API](https://cloud.google.com/bigtable/docs/hbase-bigtable)

---

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Use for | Notes | Label |
|---|---|---|---|
| Binary tarball from hbase.apache.org/downloads | Any self-managed install | 2.6.x ships a default artifact (built against Hadoop 2) and a `hadoop3-bin` artifact; use the Hadoop 3 one for new installs. 3.0.0 ships `bin`, `client-bin` and `byo-hadoop-bin` (bring your own Hadoop). | Native |
| Apache Bigtop packages (RPM/DEB) | Distribution-style installs on VMs | Bigtop's HBase version lags upstream ⚠️ VERIFY current Bigtop HBase version | External tool (OSS) |
| Build from source (`mvn -DskipTests package assembly:single`) | Custom patches, specific Hadoop profile | Use `-Dhadoop.profile=3.0` on 2.x ⚠️ VERIFY flag per branch | Native |
| Amazon EMR | AWS, managed install/config | Pick HBase at cluster creation; storage HDFS or S3 (S3 storage mode since EMR 5.2.0). emr-7.14.0 ships HBase 2.6.4-amzn-2. | Managed-service only |
| Azure HDInsight (cluster type HBase) | Azure | HDInsight 5.1 is current; check the component versions page for the bundled HBase version ⚠️ VERIFY (believed 2.4.x) | Managed-service only |
| Cloudera CDP Private Cloud Base / Cloudera Operational Database | Enterprise distribution / DBaaS | Commercial subscription | External tool (commercial) |
| Container images | Dev/test | No official Apache HBase image on Docker Hub ⚠️ VERIFY; use community images or build your own from the tarball | External tool (OSS) |

Prerequisites (from the Reference Guide support matrices):

| Release line | Java | Hadoop | ZooKeeper |
|---|---|---|---|
| 2.5.x | JDK 8, 11 (17 preliminary) | 2.10.2+, 3.2.3+, 3.3.2–3.3.4, 3.3.5+, 3.4.0+ (3.4 from 2.5.11) | 3.4.x minimum |
| 2.6.x | JDK 8, 11, 17 | 2.10.2+, 3.3.5+, 3.4.0+ (3.4 from 2.6.2) | 3.4.x minimum |
| 3.0.x | JDK 17+ (JDK 21 ⚠️ VERIFY) | Hadoop 3 only (exact minimum ⚠️ VERIFY) | ⚠️ VERIFY |

Also required: NTP/chrony time sync on every node (clock skew breaks Kerberos and region server reporting), `ulimit -n` raised (the guide suggests at least 10,000; many sites use 32,768+), `ulimit -u` raised, and on HDFS `dfs.datanode.max.transfer.threads` raised (Reference Guide recommends 4096 as a minimum ⚠️ VERIFY).

### B.2 Configuration files and locations

All under `$HBASE_HOME/conf` (or `$HBASE_CONF_DIR`; `/etc/hbase/conf` on EMR and most distributions).

| File | Purpose |
|---|---|
| `hbase-site.xml` | All site overrides. Anything not here falls back to `hbase-default.xml` inside the HBase jar. |
| `hbase-env.sh` | JVM, heap, off-heap, GC, log/pid dirs, `HBASE_MANAGES_ZK`. |
| `regionservers` | Hostnames for `start-hbase.sh` / rolling scripts (one per line). |
| `backup-masters` | Hostnames to start backup Masters on. |
| `log4j2.properties` | Logging (HBase 2.5.0+ uses Log4j2; earlier releases used `log4j.properties`) ⚠️ VERIFY exact release of the switch. |
| `hadoop-metrics2-hbase.properties` | Metrics sinks (file, Ganglia, etc.). |
| `hbase-policy.xml` | RPC service-level authorization ACLs (when `hadoop.security.authorization=true`). |
| `jaas.conf` (you create it) | ZooKeeper/SASL client config for Kerberos. |
| `core-site.xml`, `hdfs-site.xml` | Must be visible to HBase (copy, symlink, or put `HADOOP_CONF_DIR` on the classpath) so HDFS client settings (HA nameservice, short-circuit) apply. |

Configuration must be identical across the cluster: HBase does not distribute config. Use your config-management tool (Ansible, Puppet, EMR configurations, Cloudera Manager) as the single source.

### B.3 Environment variables (`hbase-env.sh`)

| Variable | Default | Purpose |
|---|---|---|
| `JAVA_HOME` | none | JDK to use (required). |
| `HBASE_HEAPSIZE` | JVM default (1 GB ⚠️ VERIFY) | Max heap for all daemons, e.g. `16G`. Override per daemon in `HBASE_MASTER_OPTS` / `HBASE_REGIONSERVER_OPTS` with `-Xmx`. |
| `HBASE_OFFHEAPSIZE` | not set | Sets `-XX:MaxDirectMemorySize`. Must cover BucketCache (`offheap`) + off-heap MemStore + RPC buffer pool + headroom. |
| `HBASE_OPTS` | `-XX:+UseConcMarkSweepGC` in older templates ⚠️ VERIFY | JVM flags for all daemons; set G1 here for modern JDKs. |
| `HBASE_MASTER_OPTS` / `HBASE_REGIONSERVER_OPTS` | empty | Daemon-specific JVM flags (heap, GC logging, JMX). |
| `HBASE_MANAGES_ZK` | `true` in the template | Whether `start-hbase.sh` starts its own ZooKeeper. Set `false` in production and run a separate ensemble. |
| `HBASE_LOG_DIR` | `$HBASE_HOME/logs` | Log directory. |
| `HBASE_PID_DIR` | `/tmp` | Put on a non-tmp path; tmp cleaners delete pid files and break stop scripts. |
| `HBASE_CLASSPATH` | empty | Extra jars/conf dirs (e.g. `HADOOP_CONF_DIR`). |
| `HBASE_DISABLE_HADOOP_CLASSPATH_LOOKUP` | `false` | Set `true` to stop HBase pulling the whole Hadoop classpath (avoids jar conflicts). |
| `HBASE_SHELL_OPTS` | empty | JVM flags for `hbase shell`. |

```bash
# hbase-env.sh — RegionServer on a 128 GB host (starting point, validate under load)
export JAVA_HOME=/usr/lib/jvm/java-17
export HBASE_MANAGES_ZK=false
export HBASE_PID_DIR=/var/run/hbase
export HBASE_LOG_DIR=/var/log/hbase
export HBASE_OFFHEAPSIZE=40G            # BucketCache 32G + RPC pool + headroom
export HBASE_REGIONSERVER_OPTS="-Xms24g -Xmx24g -XX:+UseG1GC -XX:MaxGCPauseMillis=100 \
  -XX:+ParallelRefProcEnabled -XX:InitiatingHeapOccupancyPercent=65 \
  -Xlog:gc*:file=${HBASE_LOG_DIR}/gc-rs.log:time,uptime:filecount=10,filesize=100M"
export HBASE_MASTER_OPTS="-Xms4g -Xmx4g -XX:+UseG1GC"
```

### B.4 Docker Compose (dev only)

There is no official image, so this builds a standalone (single JVM, embedded ZooKeeper, local filesystem) container from the Apache tarball. Standalone mode loses data on container removal unless the volume is kept, and is not durable (no HDFS).

```dockerfile
# Dockerfile
FROM eclipse-temurin:17-jre
ARG HBASE_VERSION=<2.6.x>
RUN apt-get update && apt-get install -y curl && \
    curl -fsSL https://dlcdn.apache.org/hbase/${HBASE_VERSION}/hbase-${HBASE_VERSION}-hadoop3-bin.tar.gz \
      | tar -xz -C /opt && ln -s /opt/hbase-${HBASE_VERSION}-hadoop3 /opt/hbase
ENV HBASE_HOME=/opt/hbase PATH=/opt/hbase/bin:$PATH
COPY hbase-site.xml /opt/hbase/conf/hbase-site.xml
EXPOSE 16010 16020 16030 2181 8080
CMD ["bash", "-c", "start-hbase.sh && tail -F /opt/hbase/logs/*"]
```

```yaml
# docker-compose.yml
services:
  hbase:
    build: .
    hostname: hbase            # clients must resolve this hostname (RS advertises it)
    ports: ["16010:16010", "16020:16020", "16030:16030", "2181:2181"]
    volumes: ["hbase-data:/data"]
    mem_limit: 4g
    environment:
      HBASE_HEAPSIZE: 2G
volumes:
  hbase-data:
```

```xml
<!-- hbase-site.xml for the container -->
<configuration>
  <property><name>hbase.cluster.distributed</name><value>false</value></property>
  <property><name>hbase.rootdir</name><value>file:///data/hbase</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>/data/zookeeper</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
</configuration>
```

`hbase.unsafe.stream.capability.enforce=false` is needed only on a local filesystem that does not support hflush/hsync; never set it on HDFS in production ⚠️ VERIFY default (`true` in 2.x).

### B.5 Kubernetes

There is no official Apache HBase operator. Options: write StatefulSets yourself, use a vendor operator (Cloudera on Kubernetes, commercial), or community Helm charts (quality varies) ⚠️ VERIFY current community operator status. Things that matter on Kubernetes:

- Run ZooKeeper as its own StatefulSet (3 replicas, PodDisruptionBudget `maxUnavailable: 1`).
- RegionServers as a StatefulSet with stable hostnames (`hbase.regionserver.hostname` must match what clients can resolve). Clients outside the cluster need a routable address per RegionServer, not just a Service VIP.
- Storage: HBase still needs HDFS (or an S3A-compatible object store, which upstream does not officially support for the WAL). Running HDFS on Kubernetes doubles the operational surface.
- Set container memory limit ≥ heap + `HBASE_OFFHEAPSIZE` + ~10–15% JVM/native overhead, otherwise the kernel OOM-kills the RegionServer.
- Use `terminationGracePeriodSeconds` long enough for `graceful_stop.sh`-style region draining.

```yaml
# Fragment: RegionServer StatefulSet (sketch, not a full manifest)
apiVersion: apps/v1
kind: StatefulSet
metadata: { name: hbase-rs }
spec:
  serviceName: hbase-rs
  replicas: 3
  podManagementPolicy: Parallel
  template:
    spec:
      terminationGracePeriodSeconds: 600
      containers:
      - name: regionserver
        image: <your-registry>/hbase:<2.6.x>
        command: ["hbase", "regionserver", "start"]
        resources:
          requests: { cpu: "4", memory: "28Gi" }
          limits:   { memory: "28Gi" }      # heap 16G + offheap 8G + overhead
        env:
        - { name: HBASE_HEAPSIZE, value: "16G" }
        - { name: HBASE_OFFHEAPSIZE, value: "8G" }
        ports:
        - { containerPort: 16020, name: rpc }
        - { containerPort: 16030, name: info }
```

### B.6 Amazon EMR with S3 storage mode (Managed-service only)

```json
[
  { "Classification": "hbase-site",
    "Properties": { "hbase.rootdir": "s3://<bucket>/<path>/" } },
  { "Classification": "hbase",
    "Properties": { "hbase.emr.storageMode": "s3" } }
]
```

- The trailing slash on `hbase.rootdir` is required.
- Only one active (writer) cluster per root directory. Additional clusters on the same root must be read replicas (`hbase.emr.readreplica.enabled=true`; on 7.12.0+ `hbase.emr.readreplica.enabled.v2=true`).
- WALs stay on cluster HDFS by default (EMR WAL is an option ⚠️ VERIFY availability per release), so terminating without a clean shutdown can lose recent edits. Clean shutdown sequence: `bash /usr/lib/hbase/bin/disable_all_tables.sh`, then `flush 'hbase:meta'` in the shell, then terminate.
- From EMR 7.10 HBase uses the S3A client; on 7.10–7.13 set `fs.s3a.experimental.input.fadvise=sequential` to avoid slow compactions and `RegionTooBusyException`.

### B.7 Dev vs staging vs production

| Aspect | Dev | Staging | Production |
|---|---|---|---|
| Mode | Standalone (`hbase.cluster.distributed=false`) | Fully distributed, small | Fully distributed |
| ZooKeeper | Embedded (`HBASE_MANAGES_ZK=true`) | Separate, 3 nodes | Separate, 3 or 5 nodes on their own disks |
| Storage | Local filesystem | HDFS (replication 3) or EMR S3 | HDFS HA (replication 3) or EMR S3 storage mode |
| Masters | 1 | 1 + 1 backup | 1 + 1–2 backups |
| RegionServers | 1 (in-process) | 3 | Sized by data and throughput (G, M) |
| RS heap | 1–2 GB | 8–16 GB | 16–31 GB heap + off-heap BucketCache |
| Security | simple | Kerberos (mirror prod) | Kerberos + authorization + TLS/SASL privacy |
| Snapshots/replication | none | Snapshot tests | Scheduled snapshots + ExportSnapshot; replication to DR |
| Monitoring | Web UI | Prometheus/JMX | Prometheus/JMX + alerting + log shipping |

### B.8 Validation commands

```bash
hbase version                                         # build, Hadoop version, revision
hbase org.apache.hadoop.hbase.util.HBaseConfTool hbase.rootdir   # effective value of any key
echo "status 'simple'" | hbase shell -n                # live/dead RS, regions, load
echo "status 'detailed'" | hbase shell -n | head -50
hbase canary                                           # read one row from every region
hbase canary -t 60000 <table>                          # per-table, with timeout
hbase hbck                                             # 2.x: read-only report; fixes use HBCK2
curl -s http://<master>:16010/jmx | head                # JMX is reachable
curl -s http://<rs>:16030/prometheus | head             # Prometheus endpoint
hdfs dfs -ls /hbase                                     # rootdir exists and is owned by hbase
hbase zkcli ls /hbase                                   # znodes present (2.x)
```

**Official docs:** [Getting Started](https://hbase.apache.org/book.html#getting_started) · [Configuration — Basic prerequisites](https://hbase.apache.org/book.html#basic.prerequisites) · [Downloads](https://hbase.apache.org/downloads.html) · [Amazon EMR HBase](https://docs.aws.amazon.com/emr/latest/ReleaseGuide/emr-hbase.html) · [Azure HDInsight component versions](https://learn.microsoft.com/azure/hdinsight/hdinsight-component-versioning)

---

## C. Configuration Reference

Configuration layers in HBase:

| Layer | How you set it | Change scope |
|---|---|---|
| `hbase-default.xml` (inside the jar) | Never edit; read for defaults | n/a |
| `hbase-site.xml` (cluster) | Edit file on every node | restart (most keys); a subset is reloadable with `update_config` / `update_all_config` |
| `hbase-env.sh` | Edit file on every node | restart |
| Table / column family descriptor | `create`, `alter` in the shell or `Admin` API | dynamic (region reopen happens online in 2.x) |
| Table-level config overrides | `alter '<t>', CONFIGURATION => {'<key>' => '<value>'}` | dynamic (per table/family; works for many store/compaction keys) |
| Client `Configuration` | Client-side `hbase-site.xml` or `conf.set(...)` before `ConnectionFactory.createConnection` | per connection |
| Per-operation | `Scan.setCaching`, `Mutation.setDurability`, `setTimeout`, etc. | per call |
| EMR configuration classifications | `hbase-site`, `hbase`, `hbase-env` | managed-service only (applied at cluster create or via reconfiguration) |

**Online reload.** `update_config '<server>'` and `update_all_config` (shell) make RegionServers/Masters re-read `hbase-site.xml` for keys whose classes implement `ConfigurationObserver`. Documented reloadable keys include compaction settings (`hbase.hstore.compaction.*`, `hbase.regionserver.thread.compaction.*`, offpeak hours), the call-queue/handler factors, and some balancer settings ⚠️ VERIFY the exact list for your version in the "Dynamic Configuration" section of the Reference Guide. In the tables below, "reload" means reloadable via `update_config`.

### C.1 Memory

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `HBASE_HEAPSIZE` / `-Xmx` | JVM heap | bytes (`G`) | JVM default (2.x/3.0) ⚠️ VERIFY | RS: 16–31 GB; Master: 4–8 GB | restart | GC pause length, MemStore + L1 cache capacity | Always set explicitly | Heaps above ~31 GB lose compressed oops; very large heaps mean longer GC |
| `HBASE_OFFHEAPSIZE` | `MaxDirectMemorySize` | bytes | not set | BucketCache size + 1–2 GB + RPC buffer pool | restart | Off-heap cache and buffer capacity | When enabling off-heap BucketCache/MemStore | Too low → `OutOfMemoryError: Direct buffer memory` |
| `hbase.regionserver.global.memstore.size` | Fraction of heap for all MemStores | fraction | 0.4 effective (2.5/2.6/3.0; empty in xml) | 0.4 general; 0.45–0.5 write-heavy | restart | Write buffering, flush frequency | Write-heavy (raise) or read-heavy (lower, give to cache) | MemStore + block cache must stay ≤ 0.8 |
| `hbase.regionserver.global.memstore.size.lower.limit` | Point where forced flushes start, as fraction of the global limit | fraction | 0.95 effective | 0.95 | restart | Flush aggressiveness | Rarely | Lower = earlier, smaller flushes |
| `hbase.regionserver.offheap.global.memstore.size` | Off-heap MemStore | MB | 0 (disabled) | 0, or a few GB with `hbase.hregion.memstore.mslab.enabled` | restart | Moves MemStore data off-heap, smaller heap | Large write buffers with GC trouble | More moving parts; needs `HBASE_OFFHEAPSIZE` |
| `hbase.hregion.memstore.flush.size` | Per-region MemStore flush threshold | bytes | 134217728 (128 MB) | 128–256 MB | dynamic (table `MEMSTORE_FLUSHSIZE`) / restart (site) | HFile size per flush, flush count | Few regions + high write rate (raise) | Larger = more recovery replay, more heap |
| `hbase.hregion.memstore.block.multiplier` | Block writes when MemStore = multiplier × flush size | multiplier | 4 | 4–8 | restart | Write stalls | Bursty writes hitting `RegionTooBusyException` | Higher = more heap at risk |
| `hbase.hregion.memstore.mslab.enabled` | MemStore-local allocation buffers (anti-fragmentation) | boolean | true | true | restart | GC fragmentation | Keep on | Small per-region memory overhead (chunk per store) |
| `hbase.hregion.memstore.mslab.chunksize` | MSLAB chunk size | bytes | 2097152 (2 MB) | default | restart | Heap per active store | Thousands of regions per RS (heap pressure) | Smaller chunks = more allocations |
| `hbase.hregion.compacting.memstore.type` | In-memory compaction (NONE/BASIC/EAGER/ADAPTIVE) | enum | BASIC (2.0+) ⚠️ VERIFY; system tables NONE | BASIC; EAGER for heavy update/delete churn | dynamic (family `IN_MEMORY_COMPACTION`) | Flush count, write amplification | Hot keys updated repeatedly | EAGER costs CPU |
| `hfile.block.cache.size` | On-heap L1 cache fraction | fraction | 0.4 | 0.4 (on-heap only); 0.1–0.2 when BucketCache holds data | restart | Read hit ratio | Read-heavy (raise) or with BucketCache (lower) | Steals from MemStore/headroom |

```xml
<!-- hbase-site.xml: memory (RegionServer with 24 GB heap, off-heap cache in C.6) -->
<property><name>hbase.regionserver.global.memstore.size</name><value>0.4</value></property>
<property><name>hbase.regionserver.global.memstore.size.lower.limit</name><value>0.95</value></property>
<property><name>hfile.block.cache.size</name><value>0.2</value></property>
<property><name>hbase.hregion.memstore.flush.size</name><value>134217728</value></property>
<property><name>hbase.hregion.memstore.block.multiplier</name><value>4</value></property>
```

### C.2 CPU / Parallelism

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hbase.regionserver.thread.compaction.small` | Small-compaction threads | threads | 1 ⚠️ VERIFY | 1–4 | reload | Compaction backlog | `compactionQueueLength` keeps growing | More disk/CPU contention with foreground I/O |
| `hbase.regionserver.thread.compaction.large` | Large-compaction threads | threads | 1 ⚠️ VERIFY | 1–2 | reload | Major/large compaction time | Large regions, slow majors | Same |
| `hbase.regionserver.thread.compaction.throttle` | Size boundary between small and large compaction queues | bytes | 2684354560 (2.5 GB) | default | reload | Queue routing | Small queue clogged by big jobs | — |
| `hbase.hstore.flusher.count` | MemStore flush threads | threads | 2 | 2–4 | restart (reload ⚠️ VERIFY) | Flush backlog | `flushQueueLength` > 0 sustained | Bursty disk writes |
| `hbase.storescanner.parallel.seek.enable` | Parallel seek across HFiles in one store | boolean | false | false; true for many-file stores on fast disks | restart | Get latency | Read latency with many HFiles you cannot compact away | Extra threads per request |
| `hbase.storescanner.parallel.seek.threads` | Threads for parallel seek | threads | 10 | default | restart | — | With the above | — |
| `hbase.regionserver.executor.openregion.threads` | Region open threads | threads | 3 ⚠️ VERIFY | 3–20 | restart | Failover/startup time | Many regions per RS, slow recovery | Bursts of I/O on recovery |
| `hbase.regionserver.executor.closeregion.threads` | Region close threads | threads | 3 ⚠️ VERIFY | 3–10 | restart | Drain/shutdown time | Slow graceful stops | — |

```xml
<property><name>hbase.regionserver.thread.compaction.small</name><value>2</value></property>
<property><name>hbase.regionserver.thread.compaction.large</name><value>1</value></property>
<property><name>hbase.hstore.flusher.count</name><value>2</value></property>
```

### C.3 Connections (server side)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hbase.zookeeper.property.maxClientCnxns` | ZK max connections per client IP (when HBase manages ZK) | connections | 300 | 300–1000 | restart (ZK) | ZK connection refusals | Many client JVMs behind NAT, or leaked connections | Masks leaks |
| `hbase.ipc.server.max.callqueue.size` | Max bytes of queued calls | bytes | 1073741824 (1 GB) ⚠️ VERIFY | default | restart | `CallQueueTooBigException` | Large mutation batches rejected | Higher = more heap at risk |
| `hbase.ipc.server.max.callqueue.length` | Max queued calls per queue | calls | 10 × handler count ⚠️ VERIFY | default | restart | Queue overflow | Bursts rejected | Same |
| `hbase.client.registry.impl` | How clients bootstrap (ZK vs RPC registry) | class | ZK registry (2.x); `RpcConnectionRegistry` (3.0) | `RpcConnectionRegistry` on 2.5+ to keep clients off ZK | per client | ZK load, firewall rules | Many clients; ZK isolation | Requires `hbase.client.bootstrap.servers` |
| `hbase.client.bootstrap.servers` | RS/Master host:port list for RPC registry | list | none | 3+ stable hosts, port 16020 | per client | Bootstrap availability | With RPC registry | Keep list current |
| `hbase.ipc.client.connection.maxidletime` | Client closes idle RPC connections after | ms | 10000 ⚠️ VERIFY | default | per client | Socket count | Firewalls with short idle timeouts | Lower = more reconnects |

```xml
<!-- client-side hbase-site.xml: bootstrap via RPC instead of ZooKeeper (2.5+) -->
<property><name>hbase.client.registry.impl</name>
  <value>org.apache.hadoop.hbase.client.RpcConnectionRegistry</value></property>
<property><name>hbase.client.bootstrap.servers</name>
  <value><rs1>:16020,<rs2>:16020,<rs3>:16020</value></property>
```

### C.4 Threads (RPC handlers and queues)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hbase.regionserver.handler.count` | RPC handler threads per RS | threads | 30 | Reference Guide: start with 2 × CPU count; raise for many small requests, lower for large payloads | restart | Concurrency, heap (each in-flight call holds its request) | Handlers all busy + low CPU | Too many with big payloads → OOM |
| `hbase.master.handler.count` | RPC handlers on the Master | threads | 25 ⚠️ VERIFY | default | restart | DDL/meta RPC capacity | Large clusters with many RS reports | — |
| `hbase.ipc.server.callqueue.handler.factor` | Number of call queues = factor × handlers | fraction | 0.1 | 0.1–0.5 | reload | Contention vs isolation | High contention on one queue | 1.0 = one queue per handler (no work stealing) |
| `hbase.ipc.server.callqueue.read.ratio` | Share of queues (and handlers) for reads vs writes | fraction | 0 (shared) | 0.5–0.7 read-heavy; 0.3 write-heavy | reload | Reads cannot starve writes and vice versa | Mixed workloads with interference | Idle handlers in the quiet class |
| `hbase.ipc.server.callqueue.scan.ratio` | Share of read queues for long scans vs gets | fraction | 0 | 0.2–0.5 when scans and gets mix | reload | Gets not stuck behind scans | Analytics scans on an OLTP cluster | Fewer handlers for gets |
| `hbase.ipc.server.callqueue.type` | Queue discipline (`fifo`, `deadline`, `codel`) | enum | `fifo` ⚠️ VERIFY | fifo; codel under overload | reload ⚠️ VERIFY | Latency under overload | Tail latency collapse when overloaded | codel drops/rejects calls |
| `hbase.regionserver.handler.abort.on.error.percent` | Abort RS if this share of handlers die | fraction | 0.5 | default | restart | Fail-fast on bad state | Rarely | — |
| `hbase.regionserver.replication.handler.count` | Handlers for replication sink | threads | 3 ⚠️ VERIFY | 3–10 on DR sinks | restart | Replication apply rate | Sink is the bottleneck | — |

```xml
<property><name>hbase.regionserver.handler.count</name><value>64</value></property>
<property><name>hbase.ipc.server.callqueue.handler.factor</name><value>0.2</value></property>
<property><name>hbase.ipc.server.callqueue.read.ratio</name><value>0.6</value></property>
<property><name>hbase.ipc.server.callqueue.scan.ratio</name><value>0.3</value></property>
```

### C.5 Disk (store files, regions, WAL)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hbase.hregion.max.filesize` | Region split size | bytes | 10737418240 (10 GB) | 10–30 GB (larger on big clusters) | dynamic (table `MAX_FILESIZE`) / restart | Region count | Too many regions (raise) or too few for parallelism (lower) | Larger regions = longer compactions and recovery |
| `hbase.regionserver.region.split.policy` | Split policy | class | `SteppingSplitPolicy` | default; `DisabledRegionSplitPolicy` only with manual splitting | dynamic (table `SPLIT_POLICY`) | Split timing | Pre-split tables with controlled growth | Disabled = you must split/normalize |
| `hbase.regionserver.regionSplitLimit` | Stop auto-split beyond this many regions per RS | regions | 1000 | default | restart | Region count cap | Rarely | — |
| `hbase.hstore.blockingStoreFiles` | Block flushes (thus writes) when a store has this many HFiles | files | 16 (EMR uses 10 in its tuning guidance) | 16–50 for write-heavy with good compaction capacity | dynamic (table CONFIGURATION) / reload | Write stalls vs read amplification | Writes block on "too many store files" | Higher = more files to read |
| `hbase.hstore.blockingWaitTime` | Max time a region blocks waiting for compaction | ms | 90000 | default | reload | Stall duration | — | — |
| `hbase.wal.provider` | WAL implementation | enum | `asyncfs` (2.x) ⚠️ VERIFY | asyncfs; `multiwal` for write-heavy | restart | WAL throughput | WAL sync is the write bottleneck | multiwal = more files, more recovery work |
| `hbase.wal.regiongrouping.numgroups` | WAL pipelines with multiwal | count | 2 ⚠️ VERIFY | 2–4 | restart | Parallel WAL writes | With multiwal | — |
| `hbase.wal.dir` | Separate filesystem/path for WALs | URI | under `hbase.rootdir` | SSD-backed HDFS path / storage policy | restart | WAL latency | Put WALs on faster storage | Extra filesystem to manage |
| `hbase.regionserver.maxlogs` | WAL files before forced flushes | files | computed from heap and MemStore size in 2.x ⚠️ VERIFY | default | restart | Recovery time vs flush frequency | Too many small flushes "due to too many WALs" | — |
| `hbase.regionserver.logroll.period` | WAL roll interval | ms | 3600000 | default | restart | WAL file size/age | — | — |

```xml
<property><name>hbase.hregion.max.filesize</name><value>21474836480</value></property> <!-- 20 GB -->
<property><name>hbase.hstore.blockingStoreFiles</name><value>20</value></property>
<property><name>hbase.wal.provider</name><value>multiwal</value></property>
<property><name>hbase.wal.regiongrouping.numgroups</name><value>2</value></property>
```

### C.6 Cache (BlockCache)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hbase.bucketcache.ioengine` | L2 cache engine: `offheap`, `file:/path`, `files:...`, `mmap:/path`, `pmem:/path` | enum | none (no L2) | `offheap` when RAM allows; `file:` on local NVMe for very large hot sets | restart | Read hit ratio, heap/GC | Working set > on-heap cache | Off-heap needs `HBASE_OFFHEAPSIZE`; file engine adds disk I/O |
| `hbase.bucketcache.size` | L2 capacity | MB (values ≥ 1.0) ⚠️ VERIFY fraction semantics for values < 1.0 | none (EMR sets 8192 MB) | 50–70% of off-heap budget | restart | Cache capacity | Low hit ratio, high disk reads | — |
| `hbase.bucketcache.bucket.sizes` | Bucket size classes | bytes list | built-in list | default; add a class if `BLOCKSIZE` is non-standard | restart | Fragmentation | Custom block sizes | — |
| `hfile.block.cache.policy` | L1 policy | enum | LRU | LRU; `TinyLfu` where available ⚠️ VERIFY | restart | L1 hit ratio | Scan-heavy pollution | — |
| `hbase.rs.cacheblocksonwrite` | Cache data blocks as HFiles are written | boolean | false | true only for "read what you just wrote" workloads | restart / family `CACHE_DATA_ON_WRITE` | Cache warmth after flush/compaction | Recent-data-hot reads | Evicts other hot blocks |
| `hbase.rs.prefetchblocksonopen` | Prefetch all blocks on region open | boolean | false ⚠️ VERIFY | per family `PREFETCH_BLOCKS_ON_OPEN => true` for small hot tables | dynamic (family) | Warm cache after restart/move | Latency spikes after restarts | Load on open |
| `hfile.block.index.cacheonwrite` / `hfile.block.bloom.cacheonwrite` | Cache index/bloom blocks on write | boolean | false / false | true for latency-sensitive tables | restart | First-read latency | — | Small cache cost |
| Family `BLOCKCACHE` | Whether a family's data blocks are cached | boolean | true | false for scan-once / archive families | dynamic | Cache pollution | Big sequential scans | — |
| Family `IN_MEMORY` | Higher LRU priority | boolean | false | true for small lookup tables | dynamic | Hot table stickiness | Dimension-style tables | Can crowd out other data |

```xml
<!-- Off-heap BucketCache: CombinedBlockCache puts DATA blocks in L2, INDEX/BLOOM in on-heap L1 -->
<property><name>hbase.bucketcache.ioengine</name><value>offheap</value></property>
<property><name>hbase.bucketcache.size</name><value>32768</value></property>   <!-- MB -->
<property><name>hfile.block.cache.size</name><value>0.2</value></property>
<!-- hbase-env.sh: export HBASE_OFFHEAPSIZE=36G -->
```

Removed: `hbase.bucketcache.combinedcache.enabled` (removed in 2.0; combined mode is always on when BucketCache is configured) and the `heap` ioengine (removed in 2.0).

### C.7 Query (scans, results, client batching)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hbase.client.scanner.caching` | Rows per scanner RPC | rows | 2147483647 (bounded by max.result.size) | default; set per `Scan` for very wide rows | per client / per scan | RPC count | Huge rows → timeouts | — |
| `hbase.client.scanner.max.result.size` | Max bytes per scanner RPC (client) | bytes | 2097152 (2 MB) | 2–8 MB for analytics scans | per client | Throughput vs memory | Long scans over fast networks | Bigger buffers per scanner |
| `hbase.server.scanner.max.result.size` | Server-side cap per scanner RPC | bytes | 104857600 (100 MB) | default | restart | Protects RS heap | — | — |
| `hbase.client.keyvalue.maxsize` | Max single cell size accepted | bytes | 10485760 (10 MB) | default; use MOB above ~10 MB | per client | Rejects huge cells | Large blobs | Large cells hurt compaction |
| `hbase.table.max.rowsize` | Max row size for a get/scan without batching | bytes | 1073741824 (1 GB) | default | restart | `RowTooBigException` | Very wide rows | Fix the schema instead |
| `hbase.rpc.rows.warning.threshold` | Log a warning when a batch exceeds N rows | rows | 5000 | default | restart | Visibility of huge batches | — | — |
| `hbase.client.write.buffer` | `BufferedMutator` buffer | bytes | 2097152 (2 MB) | 2–8 MB for bulk writers | per client | RPC count for writes | High-volume ingest | Data in buffer lost if client crashes |
| `hbase.client.max.total.tasks` / `max.perserver.tasks` / `max.perregion.tasks` | Concurrent client batch tasks | tasks | 100 / 2 / 1 | default; raise perserver for big batch writers | per client | Client parallelism | Writer cannot saturate cluster | Can overload RS |

```xml
<!-- client-side, for an analytics scanner process -->
<property><name>hbase.client.scanner.max.result.size</name><value>8388608</value></property>
<property><name>hbase.client.write.buffer</name><value>8388608</value></property>
```

### C.8 Transactions / durability

HBase has row-level atomicity only; the "transaction" knobs are about durability and atomic single-row operations.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Table `DURABILITY` | `USE_DEFAULT`, `SKIP_WAL`, `ASYNC_WAL`, `SYNC_WAL`, `FSYNC_WAL` | enum | `USE_DEFAULT` (= `SYNC_WAL`) | SYNC_WAL; ASYNC_WAL for re-playable streams | dynamic | Write latency vs loss window | Ingest where a small loss on RS crash is acceptable | ASYNC/SKIP lose acked writes on crash |
| `hbase.regionserver.optionallogflushinterval` | Sync interval for ASYNC_WAL | ms | 1000 ⚠️ VERIFY | default | restart | ASYNC_WAL loss window | — | — |
| `hbase.hregion.memstore.flush.size` | (see C.1) recovery replay size | bytes | 128 MB | — | — | WAL replay time | — | — |
| `hbase.rowlock.wait.duration` | Max wait for a row lock | ms | 30000 ⚠️ VERIFY | default; lower to fail fast | restart | Hot-row contention behaviour | Hot counters, checkAndMutate storms | Lower = more client retries |
| `hbase.coprocessor.region.classes` (`MultiRowMutationEndpoint`) | Multi-row atomic mutations within one region | class | none | only if needed | restart | Atomicity scope | Need multi-row atomicity in one region | Coprocessor risk |

```ruby
# hbase shell
alter '<table>', DURABILITY => 'ASYNC_WAL'      # re-playable ingest only
alter '<table>', DURABILITY => 'SYNC_WAL'       # back to default behaviour
```

### C.9 Replication

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hbase.replication` | Cluster replication enabled | boolean | true (2.x; removed as a toggle ⚠️ VERIFY) | true | restart | — | — | — |
| Family `REPLICATION_SCOPE` | 0 = local, 1 = global (replicate) | int | 0 | 1 on families to replicate | dynamic | What ships to peers | Enabling DR | WAL retention until shipped |
| `replication.source.size.capacity` | Max bytes per shipped batch | bytes | 67108864 (64 MB) ⚠️ VERIFY | default | restart | Ship efficiency | High lag on fat pipes | Memory |
| `replication.source.nb.capacity` | Max edits per batch | edits | 25000 ⚠️ VERIFY | default | restart | — | — | — |
| `hbase.replication.source.maxthreads` | Threads per source for shipping | threads | 10 | default | restart | Ship parallelism | Lag with many peers | — |
| `replication.source.ratio` | Share of sink RS used | fraction | 0.5 ⚠️ VERIFY | default | restart | Sink spread | Hot sink RS | — |
| `hbase.region.replica.replication.enabled` | Async WAL replication to region replicas (fresh secondaries) | boolean | false | true when using `REGION_REPLICATION > 1` for freshness | restart | Replica staleness | Read replicas too stale | Extra WAL reads |
| `hbase.regionserver.storefile.refresh.period` | Secondary replicas refresh store file list | ms | 0 (disabled) | 30000–60000 with region replicas | restart | Replica freshness | Region replicas without WAL replication | Extra NameNode calls |
| Peer config (`add_peer ... SERIAL => true`) | Serial replication | boolean | false | true when order matters | dynamic | Ordering guarantee | CDC consumers need ordering | Slower shipping |

```ruby
add_peer '1', CLUSTER_KEY => "<zk1>,<zk2>,<zk3>:2181:/hbase", TABLE_CFS => { "<ns>:<table>" => ["cf"] }
alter '<ns>:<table>', { NAME => 'cf', REPLICATION_SCOPE => 1 }
```

### C.10 Network

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hbase.ipc.client.tcpnodelay` | Disable Nagle on client sockets | boolean | true | true | per client | Small-RPC latency | Never turn off | — |
| `hbase.regionserver.hostname` / `hbase.unsafe.regionserver.hostname` | Hostname the RS advertises | string | auto (reverse DNS) | set explicitly in containers / multi-NIC | restart | Clients find RS | NAT, Kubernetes, multi-homed hosts | Wrong value = unreachable regions |
| `hbase.regionserver.dns.interface` / `.nameserver` | Interface/DNS used to resolve own name | string | `default` | set on multi-homed hosts | restart | — | — | — |
| `hbase.client.ipc.pool.size` / `.pool.type` | RPC connections per server per `Connection` | count / enum | 1 / RoundRobin ⚠️ VERIFY | 1; 2–4 for very high-throughput single clients | per client | Socket parallelism | One client saturating one socket | More sockets per server |
| `hbase.rpc.compressor` / `hbase.client.rpc.codec` | RPC cell block compression/codec | class | none / `KeyValueCodec` ⚠️ VERIFY | none on LAN; compression across WAN | per client | Bandwidth vs CPU | Cross-region clients | CPU |
| `dfs.client.read.shortcircuit` (hdfs-site, also in HBase conf) | Local reads bypass DataNode | boolean | not set | true | restart | Read latency, DN CPU | Always on co-located RS/DN | Needs `dfs.domain.socket.path` |
| `dfs.domain.socket.path` | Unix socket for short-circuit | path | not set | `/var/lib/hadoop-hdfs/dn_socket` | restart | — | — | Same path on DN and RS |
| `hbase.dfs.client.read.shortcircuit.buffer.size` | Short-circuit read buffer | bytes | 131072 | default | restart | Direct memory per open file | — | — |

```xml
<!-- hbase-site.xml AND hdfs-site.xml on RS/DN hosts -->
<property><name>dfs.client.read.shortcircuit</name><value>true</value></property>
<property><name>dfs.domain.socket.path</name><value>/var/lib/hadoop-hdfs/dn_socket</value></property>
<property><name>hbase.regionserver.checksum.verify</name><value>true</value></property>
```

### C.11 Timeouts

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `zookeeper.session.timeout` | RS/Master ZK session; RS declared dead after this | ms | 90000 | 30000–60000 with tuned GC | restart | Failure detection time (MTTR) | Faster failover needed | Too low + GC pause = false "dead" and RS abort |
| `hbase.rpc.timeout` | Single RPC timeout | ms | 60000 | 5000–30000 for OLTP clients | per client | Client wait on a slow RS | Latency-sensitive apps | Too low = spurious retries |
| `hbase.rpc.read.timeout` / `hbase.rpc.write.timeout` | Separate read/write RPC timeouts | ms | fall back to `hbase.rpc.timeout` ⚠️ VERIFY | set read lower than write | per client | — | Mixed apps | — |
| `hbase.client.operation.timeout` | Whole operation incl. retries | ms | 1200000 (20 min) | 10000–60000 for OLTP | per client | Max time a call can hang | Almost always lower it for online apps | Too low = failures during region moves |
| `hbase.client.meta.operation.timeout` | Meta lookup timeout | ms | 1200000 ⚠️ VERIFY | 10000–60000 | per client | Bootstrap hangs | — | — |
| `hbase.rpc.shortoperation.timeout` | Short ops (e.g. RS reports) | ms | 10000 | default | restart | — | — | — |
| `hbase.client.scanner.timeout.period` | Scanner lease on RS | ms | 60000 | 60000–300000 for slow consumers | restart (server) + client | `ScannerTimeoutException` / `UnknownScannerException` | Slow per-row processing between `next()` calls | Leases hold resources |
| `hbase.client.retries.number` | Client retries | count | 15 | 3–10 for OLTP | per client | Total wait (with pause backoff) | Fail fast | Fewer retries = failures during splits/moves |
| `hbase.client.pause` | Base retry backoff | ms | 100 | default | per client | Retry spacing | — | — |
| `hbase.lease.recovery.timeout` | WAL lease recovery during RS failure | ms | 900000 | default | restart | MTTR on HDFS lease issues | — | — |

```xml
<!-- client-side: OLTP service that should fail fast -->
<property><name>hbase.rpc.timeout</name><value>10000</value></property>
<property><name>hbase.client.operation.timeout</name><value>30000</value></property>
<property><name>hbase.client.retries.number</name><value>5</value></property>
```

### C.12 Background jobs

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hbase.hregion.majorcompaction` | Time-based major compaction interval | ms | 604800000 (7 days) | 0 (disable) and schedule off-peak via `major_compact`, or keep 7 days with jitter | dynamic (table CONFIGURATION) / reload | Big periodic I/O spikes | Latency SLOs hit by surprise majors | Disabled = must schedule yourself or deletes/TTL'd data linger |
| `hbase.hregion.majorcompaction.jitter` | Spread of major start times | fraction | 0.50 | default | reload | Avoid all regions compacting at once | — | — |
| `hbase.hstore.compactionThreshold` (`hbase.hstore.compaction.min`) | Min files to trigger minor compaction | files | 3 | 3–5 | reload | Read amp vs write amp | Write-heavy: raise | More files per read |
| `hbase.hstore.compaction.max` | Max files per minor compaction | files | 10 | default | reload | Compaction size | — | — |
| `hbase.hstore.compaction.ratio` / `.ratio.offpeak` | File selection ratio (peak/off-peak) | ratio | 1.2 / 5.0 | default | reload | Aggressiveness | — | Higher = bigger compactions |
| `hbase.offpeak.start.hour` / `end.hour` | Off-peak window (0–23) | hour | -1 / -1 (disabled) | your quiet window, e.g. 1 and 5 | reload | Cheap compactions when quiet | Clear daily trough | — |
| `hbase.hstore.compaction.throughput.lower.bound` / `higher.bound` | Compaction write throttle per RS | bytes/s | 52428800 / 104857600 | raise on NVMe | reload | Compaction vs foreground I/O | Backlog grows (raise) or latency suffers (lower) | — |
| `hbase.regionserver.optionalcacheflushinterval` | Flush MemStores idle this long | ms | 3600000 | default | restart | Small-file creation | Many tiny flushes from idle regions | — |
| `hbase.balancer.period` | Balancer run interval | ms | 300000 | default | restart | Region moves | — | — |
| `hbase.normalizer.period` | Normalizer interval | ms | 300000 | default; enable per table | restart | Region size evenness | Many tiny/huge regions | Moves/merges cost I/O |
| `hbase.master.logcleaner.ttl` | Keep old WALs this long | ms | 600000 | default | restart | `oldWALs` growth | — | — |
| `hbase.master.hfilecleaner.ttl` | Keep archived HFiles this long | ms | 300000 ⚠️ VERIFY | default | restart | `archive/` growth | — | — |
| `hbase.master.cleaner.snapshot.interval` / `hbase.master.snapshot.ttl` | Snapshot TTL cleanup | ms / s | 1800000 / 0 (never) | set TTL per snapshot | restart | Snapshot sprawl | — | — |

```xml
<property><name>hbase.hregion.majorcompaction</name><value>0</value></property>  <!-- schedule yourself -->
<property><name>hbase.offpeak.start.hour</name><value>1</value></property>
<property><name>hbase.offpeak.end.hour</name><value>5</value></property>
<property><name>hbase.hstore.compaction.throughput.higher.bound</name><value>209715200</value></property>
```

### C.13 Logging

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `log4j2.properties` root level | Daemon log verbosity | level | INFO | INFO | restart; or set at runtime via the `/logLevel` servlet on the web UI | Disk, noise | Debugging a component | DEBUG on RS is very chatty |
| `hbase.regionserver.slowlog.buffer.enabled` | Keep slow/large RPC records in a ring buffer | boolean | false | true in production | reload ⚠️ VERIFY | Slow query visibility (`get_slowlog_responses`) | Always | Small memory |
| `hbase.regionserver.slowlog.ringbuffer.size` | Ring buffer entries | entries | 256 | 256–1024 | restart | History depth | — | — |
| `hbase.regionserver.slowlog.systable.enabled` | Persist slow logs to `hbase:slowlog` | boolean | false | true if you need history | restart | Durable slow-op history | Post-mortems | Table writes |
| `hbase.ipc.warn.response.time` / `hbase.ipc.warn.response.size` | Thresholds for "slow"/"large" RPC logging | ms / bytes | 10000 / 104857600 ⚠️ VERIFY | 1000 ms for OLTP | restart | What counts as slow | Tighter SLOs | More log lines |
| `hbase.master.balancer.decision.buffer.enabled` | Record balancer decisions | boolean | false | true when tuning the balancer | restart | `get_balancer_decisions` | Balancer investigations | — |

```xml
<property><name>hbase.regionserver.slowlog.buffer.enabled</name><value>true</value></property>
<property><name>hbase.ipc.warn.response.time</name><value>1000</value></property>
```

### C.14 Security

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hbase.security.authentication` | `simple` or `kerberos` | enum | simple | kerberos in any shared environment | restart (all nodes + clients) | Who can connect | Production | Kerberos ops overhead |
| `hbase.security.authorization` | Enforce ACLs | boolean | false ⚠️ VERIFY | true | restart | Access control | Production | — |
| `hbase.coprocessor.master.classes` / `region.classes` / `regionserver.classes` | Load `AccessController`, `VisibilityController`, `TokenProvider` | class list | none | `AccessController` (+ `TokenProvider` for MapReduce/Spark) | restart | ACL enforcement | With authorization | — |
| `hbase.rpc.protection` | SASL QoP: `authentication`, `integrity`, `privacy` | enum | authentication | privacy (encrypts RPC) | restart | Wire confidentiality | Sensitive data on shared networks | CPU for encryption |
| `hbase.server.netty.tls.enabled` / `hbase.client.netty.tls.enabled` | TLS for RPC (2.6+) | boolean | false ⚠️ VERIFY | true where SASL privacy is not used | restart | Wire encryption without Kerberos | Non-Kerberos environments | Cert management |
| `hbase.ssl.enabled` | HTTPS for web UIs | boolean | false | true | restart | UI/JMX confidentiality | Always in prod | Certs |
| `hbase.security.exec.permission.checks` | Check EXEC permission for coprocessor endpoints | boolean | false | true with authorization | restart | Endpoint abuse | — | — |
| `hbase.ipc.server.fallback-to-simple-auth-allowed` | Allow non-Kerberos clients to fall back | boolean | false | false (true only during migration) | restart | Security hole if left on | Kerberos migration window | — |
| `hbase.superuser` | Superusers/groups (`@group`) | list | none | hbase service user + admin group | restart | Admin access | — | — |
| `hbase.crypto.keyprovider` / `hbase.crypto.master.key.name` | Transparent encryption at rest (per family `ENCRYPTION => 'AES'`) | class / alias | none | keystore provider | restart | Data at rest protection | Compliance | Key management, CPU |

```xml
<property><name>hbase.security.authentication</name><value>kerberos</value></property>
<property><name>hbase.security.authorization</name><value>true</value></property>
<property><name>hbase.coprocessor.master.classes</name><value>org.apache.hadoop.hbase.security.access.AccessController</value></property>
<property><name>hbase.coprocessor.region.classes</name>
  <value>org.apache.hadoop.hbase.security.token.TokenProvider,org.apache.hadoop.hbase.security.access.AccessController</value></property>
<property><name>hbase.rpc.protection</name><value>privacy</value></property>
<property><name>hbase.master.kerberos.principal</name><value>hbase/_HOST@<REALM></value></property>
<property><name>hbase.master.keytab.file</name><value>/etc/security/keytabs/hbase.service.keytab</value></property>
<property><name>hbase.regionserver.kerberos.principal</name><value>hbase/_HOST@<REALM></value></property>
<property><name>hbase.regionserver.keytab.file</name><value>/etc/security/keytabs/hbase.service.keytab</value></property>
```

### C.15 Resource limits (quotas, rsgroups, sizes)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hbase.quota.enabled` | Enable RPC throttling and space quotas | boolean | false ⚠️ VERIFY | true on multi-tenant clusters | restart | Noisy-neighbour control | Shared clusters | Quota cache refresh overhead |
| `hbase.quota.refresh.period` | Quota cache refresh | ms | 300000 ⚠️ VERIFY | default | restart | How fast quota changes apply | — | — |
| `set_quota TYPE => THROTTLE` | Request/size/CU limits per user/table/namespace/RS | req/time, size/time | none | per tenant | dynamic | Throughput caps | Tenants exceed fair share | Throttled clients see `RpcThrottlingException` |
| `set_quota TYPE => SPACE` | Space limit per table/namespace with violation policy | bytes | none | per tenant | dynamic | Storage caps | Storage chargeback | Policies can disable writes/tables |
| Namespace `hbase.namespace.quota.maxtables` / `maxregions` | Table/region caps per namespace | count | none | per tenant | dynamic | Region sprawl | Self-service tenants | — |
| `hbase.balancer.rsgroup.enabled` | RSGroup-aware balancing (2.4+/3.0) ⚠️ VERIFY key and versions | boolean | false ⚠️ VERIFY | true when isolating tenants | restart | Physical isolation | Tenant/workload isolation | Less flexible packing |
| `hbase.master.balancer.maxRitPercent` | Max share of regions in transition during balancing | fraction | 1.0 | 0.05–0.2 on latency-sensitive clusters | restart | Availability during balancing | Balancer causing latency dips | Slower balancing |

```ruby
# hbase shell (quotas must be enabled in hbase-site.xml first)
set_quota TYPE => THROTTLE, USER => '<user>', LIMIT => '1000req/sec'
set_quota TYPE => THROTTLE, TABLE => '<ns>:<table>', THROTTLE_TYPE => WRITE, LIMIT => '50M/sec'
set_quota TYPE => SPACE, NAMESPACE => '<ns>', LIMIT => '2T', POLICY => NO_INSERTS
list_quotas
```

**Official docs:** [hbase-default.xml](https://hbase.apache.org/book.html#hbase_default_configurations) · [Recommended configurations](https://hbase.apache.org/book.html#recommended_configurations) · [Dynamic configuration](https://hbase.apache.org/book.html#dyn_config) · [Quotas](https://hbase.apache.org/book.html#quota) · [Amazon EMR HBase configuration](https://docs.aws.amazon.com/emr/latest/ReleaseGuide/emr-hbase-configure.html)

---

## D. Connection Management & Pooling

**The short version.** HBase has no server-side session to pool. A client creates one heavyweight `Connection` per process (it holds the ZooKeeper/registry link, the region location cache, the RPC client and a thread pool), shares it across all threads, and gets cheap, short-lived `Table` / `BufferedMutator` / `AsyncTable` objects from it per request. There is no PgBouncer-style external pooler, because clients talk directly to whichever RegionServer hosts each row. The things you actually tune are: one `Connection` per JVM, the client thread pool and in-flight task limits, RPC handler and call-queue counts on the server, ZooKeeper connection limits (or moving clients to the RPC registry), and timeouts/retries.

### D.1 Native pooling

| Question | Answer |
|---|---|
| Supported? | Yes, inside the client: `Connection` multiplexes all RPCs to each RegionServer over a small number of TCP connections and caches region locations. |
| How | `Connection conn = ConnectionFactory.createConnection(conf);` once at startup; `conn.getTable(TableName.valueOf("<t>"))` per unit of work, close the `Table` after use (cheap). `AsyncConnection` via `ConnectionFactory.createAsyncConnection(conf).get()` for non-blocking clients. |
| Config | `hbase.client.ipc.pool.size` (sockets per RS per connection) ⚠️ VERIFY default 1; `hbase.htable.threads.max` (batch pool) ⚠️ VERIFY; `hbase.client.max.total.tasks` 100, `max.perserver.tasks` 2, `max.perregion.tasks` 1. |
| Command | No server command. Inspect via client JMX/metrics (`hbase.client.metrics.enable=true` ⚠️ VERIFY key) and the RS UI "Requests" counters. |

Removed: `HTablePool` (deprecated 0.94, removed in 1.0/2.0) and `HConnectionManager` (removed in 2.0). Use `ConnectionFactory`.

### D.2 External poolers

| Question | Answer |
|---|---|
| Supported? | Not applicable. There is no external pooler for the native RPC protocol. |
| How | For non-JVM or many-short-lived clients, put a long-lived gateway in front that itself holds a pooled `Connection`: HBase REST server (`hbase rest start`) or Thrift server (`hbase thrift start` / `thrift2`). Apache Phoenix Query Server (PQS, Avatica) does the same for JDBC/SQL clients. |
| Config | REST: `hbase.rest.port` (8080), `hbase.rest.threads.min` 2 / `max` 100. Thrift: `hbase.thrift.minWorkerThreads` 16, `maxWorkerThreads` 1000, `hbase.thrift.maxQueuedRequests` 1000, port 9090 ⚠️ VERIFY. |
| Command | `hbase-daemon.sh start rest -p <port>`; `hbase-daemon.sh start thrift2 -p <port>` |

### D.3 Proxies / load balancers

| Question | Answer |
|---|---|
| Supported? | Only in front of REST/Thrift/PQS gateways. Native clients must reach every RegionServer directly (smart client routing); a TCP load balancer in front of RegionServers breaks routing. |
| How | Run several stateless REST/Thrift/PQS instances behind an HTTP/TCP load balancer. Thrift with `framed` transport is stateless per call; REST scanners are stateful (scanner ID lives on one gateway), so use sticky sessions for REST scans. |
| Config | Load balancer health check against REST `/version/cluster` or the gateway's `/jmx`. |
| Command | `curl -s http://<rest-host>:8080/version/cluster` |

### D.4 Multiplexing

| Question | Answer |
|---|---|
| Supported? | Yes. All threads using one `Connection` share its TCP connections; RPCs carry call IDs and responses return out of order (Netty-based RPC client in 2.x). |
| How | Share one `Connection` (thread-safe). `Table` is not thread-safe: one per thread or per request. `BufferedMutator` is thread-safe. `AsyncTable` is thread-safe and returns `CompletableFuture`. |
| Config | `hbase.client.ipc.pool.size` / `pool.type` to add sockets per server for very high-throughput single processes. `hbase.rpc.client.impl` selects the RPC client (Netty default in 2.x ⚠️ VERIFY). |
| Command | `ss -tnp \| grep 16020 \| wc -l` on a client host shows sockets to RegionServers. |

### D.5 Idle connections and timeouts

| Question | Answer |
|---|---|
| Supported? | Yes, client-side idle close and server-side idle reaping. |
| How | Client closes RPC connections idle longer than `hbase.ipc.client.connection.maxidletime`. Server closes idle client connections (`hbase.ipc.client.idlethreshold`, `hbase.ipc.client.kill.max` ⚠️ VERIFY). Scanners have a lease (`hbase.client.scanner.timeout.period`, 60000 ms) and are closed if the client does not call `next()` in time. |
| Config | `hbase.ipc.client.connection.maxidletime` (10000 ms ⚠️ VERIFY), `hbase.client.scanner.timeout.period` 60000, `hbase.rpc.timeout` 60000, `hbase.client.operation.timeout` 1200000, `zookeeper.session.timeout` 90000. |
| Command | Look for `UnknownScannerException` / `ScannerTimeoutException` in client logs; `LeaseException` in RS logs. |

### D.6 Reuse in drivers and frameworks

| Question | Answer |
|---|---|
| Supported? | Yes; the rule is "one `Connection` per JVM, created at startup, closed at shutdown". |
| How | Java/Spring: a singleton bean holding the `Connection`, `@PreDestroy` closes it. Spark: `hbase-spark` connector (`HBaseContext`) caches a connection per executor; do not create one per record or per partition in a loop. MapReduce: `TableInputFormat` / `TableOutputFormat` manage it. Python (`happybase`) and other languages use Thrift, with a client-side Thrift connection pool (`happybase.ConnectionPool(size=<n>, host=...)`). Phoenix JDBC: the Phoenix driver caches the underlying HBase connection per JDBC URL; JDBC connections are cheap and do not need pooling ⚠️ VERIFY per Phoenix version. |
| Config | Spark: `spark.hbase.host` / passing `hbase-site.xml` on the classpath ⚠️ VERIFY connector option names. |
| Command | Thread dump a client JVM (`jstack <pid> \| grep -c 'hconnection'`) — one pool per Connection; dozens means leaked or per-request connections. |

```java
// One Connection per JVM, shared; Table per request.
public final class HBaseClient implements AutoCloseable {
  private final Connection conn;
  public HBaseClient(Configuration conf) throws IOException {
    this.conn = ConnectionFactory.createConnection(conf);   // expensive, do once
  }
  public Result get(String table, byte[] row) throws IOException {
    try (Table t = conn.getTable(TableName.valueOf(table))) { // cheap, per call
      return t.get(new Get(row));
    }
  }
  @Override public void close() throws IOException { conn.close(); }
}
```

### D.7 Limits

| Question | Answer |
|---|---|
| Supported? | Yes, at several layers. |
| How | ZooKeeper per-IP connection cap; RegionServer RPC handler count and call-queue length/size; per-user/table/namespace RPC throttles (quotas); REST/Thrift worker thread caps; OS file descriptors. |
| Config | `hbase.zookeeper.property.maxClientCnxns` 300 (or `maxClientCnxns` in an external `zoo.cfg`), `hbase.regionserver.handler.count` 30, `hbase.ipc.server.max.callqueue.length` / `.size`, `hbase.quota.enabled`, `ulimit -n`. |
| Command | `echo cons \| nc <zk> 2181` (needs `4lw.commands.whitelist`), `list_quotas`, RS UI "Queues" tab. |

### D.8 Monitoring connections

| Question | Answer |
|---|---|
| Supported? | Yes, through JMX/Prometheus metrics and the web UIs. |
| How | RegionServer `IPC` metrics: `numOpenConnections`, `numActiveHandler`, `numCallsInGeneralQueue`, `numCallsInReadQueue`, `numCallsInWriteQueue`, `numCallsInScanQueue`, `queueSize`, `exceptions.CallQueueTooBigException`, `TotalCallTime`, `QueueCallTime`. ZooKeeper: `num_alive_connections`. |
| Config | Metrics servlets `/jmx`, `/metrics`, `/prometheus` are on by default (`hbase.http.metrics.servlets` = jmx,metrics,prometheus). |
| Command | `curl -s 'http://<rs>:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'` |

### D.9 Sizing rule

| Question | Answer |
|---|---|
| Supported? | Rule of thumb, validate under load. |
| How | Clients: 1 `Connection` per JVM; size the application's own executor for concurrency, not more `Connection`s. Server: start `hbase.regionserver.handler.count` at 2 × cores per RegionServer (Reference Guide guidance), raise while CPU is low and `numCallsInGeneralQueue` stays high, lower if heap pressure appears with large requests. ZooKeeper: `maxClientCnxns` ≥ (client JVMs per host × 1) + headroom; with the RPC registry (2.5+) clients do not hold ZK sessions at all. Gateways: REST/Thrift max threads ≈ expected concurrent requests per instance; add instances rather than threads past a few hundred. |
| Config | Little's law: handlers needed ≈ request rate × average service time (seconds). 20,000 req/s × 2 ms = 40 busy handlers; 64 gives headroom. |
| Command | `numActiveHandler` vs `handler.count` over a peak hour from Prometheus. |

### D.10 Full example configuration

```xml
<!-- Server (RegionServer) hbase-site.xml: 16-core RS, mixed OLTP + scans -->
<property><name>hbase.regionserver.handler.count</name><value>64</value></property>
<property><name>hbase.ipc.server.callqueue.handler.factor</name><value>0.2</value></property>
<property><name>hbase.ipc.server.callqueue.read.ratio</name><value>0.6</value></property>
<property><name>hbase.ipc.server.callqueue.scan.ratio</name><value>0.3</value></property>
<property><name>hbase.zookeeper.property.maxClientCnxns</name><value>1000</value></property>
<property><name>hbase.quota.enabled</name><value>true</value></property>
<property><name>hbase.client.scanner.timeout.period</name><value>120000</value></property>
```

```xml
<!-- Client hbase-site.xml: OLTP microservice -->
<property><name>hbase.client.registry.impl</name><value>org.apache.hadoop.hbase.client.RpcConnectionRegistry</value></property>
<property><name>hbase.client.bootstrap.servers</name><value><rs1>:16020,<rs2>:16020,<rs3>:16020</value></property>
<property><name>hbase.rpc.timeout</name><value>5000</value></property>
<property><name>hbase.client.operation.timeout</name><value>20000</value></property>
<property><name>hbase.client.retries.number</name><value>5</value></property>
<property><name>hbase.client.pause</name><value>100</value></property>
<property><name>hbase.client.max.perserver.tasks</name><value>4</value></property>
```

**Official docs:** [Client — Connection](https://hbase.apache.org/book.html#client) · [Client request filters / timeouts](https://hbase.apache.org/book.html#client.config) · [REST](https://hbase.apache.org/book.html#rest) · [Thrift](https://hbase.apache.org/book.html#thrift) · [Connection registry](https://hbase.apache.org/book.html#client.connectionregistry)

---

## E. Caching & Resource Optimization

HBase has no query or result cache. Its caches work on HFile blocks (reads), MemStore (writes), and client-side region locations. The table below lists every mechanism. The subsections then give, for each one: how it works, label, config, how to turn it on and off, invalidation, TTL, memory cost, how to monitor it, and when to use it.

| Mechanism | Label | Caches | On by default? |
|---|---|---|---|
| On-heap LRU BlockCache (L1) | Native | Data, index, bloom blocks | Yes (`hfile.block.cache.size` 0.4) |
| BucketCache (L2: off-heap / file / mmap / pmem) | Native | Data blocks (index/bloom stay in L1 when combined) | No (`hbase.bucketcache.ioengine` unset) |
| MemStore (+ in-memory compaction) | Native | Recent writes | Yes (0.4 of heap global) |
| Block index + bloom filters | Native | Metadata that avoids disk reads | Yes (bloom `ROW` per family) |
| OS page cache + HDFS short-circuit reads | Native (OS/HDFS) | Raw HFile bytes | Page cache yes; short-circuit no |
| Cache-on-write / prefetch-on-open / evict-on-close | Native | Controls when blocks enter/leave cache | No |
| Per-family / per-request cache flags | Native | `BLOCKCACHE`, `IN_MEMORY`, `Scan.setCacheBlocks` | Families cache by default |
| Client region-location (meta) cache | Native (client) | Region → server map | Yes |
| Result caching (Redis, app-level) | External tool (OSS) | Whole query results | n/a |
| Phoenix server-side hash-join cache, stats | External tool (OSS) (Apache Phoenix) | Join build side, guideposts | When Phoenix is installed |

### E.1 On-heap LRU BlockCache (L1)

- **How it works:** a heap-resident cache of HFile blocks with three priority bands: single-access (25%), multi-access (50%) and in-memory (25%). Blocks start in single and move to multi on a second access. Families marked `IN_MEMORY => true` go to the in-memory band. Eviction runs when the cache passes its acceptable size.
- **Label:** Native.
- **Config:** `hfile.block.cache.size` (fraction of heap, default 0.4). `hfile.block.cache.policy` (default `LRU`; `TinyLFU` and `AdaptiveLRU` exist in 2.x ⚠️ VERIFY availability per release). `hbase.lru.blockcache.single.percentage` / `multi.percentage` / `memory.percentage` (0.25/0.50/0.25 ⚠️ VERIFY).
- **Enable/disable:** it is always present. Setting `hfile.block.cache.size` to 0 disables it, which is not recommended because index and bloom blocks then come from disk on every read.
- **Invalidation:** blocks are evicted by LRU, and also when their HFile is compacted away (the file is gone, so its blocks are dropped) and when a region closes if `hbase.rs.evictblocksonclose=true`.
- **TTL:** none, eviction is by size only.
- **Memory cost:** exactly the fraction of heap you set. It is part of the 0.8 rule (MemStore + L1 ≤ 80% of heap) that HBase checks at startup.
- **Monitor:** `blockCacheHitRatio`, `blockCacheEvictionCount`, `blockCacheSize`, `l1CacheHitRatio` on the RegionServer UI `/rs-status#memoryStats` and in JMX `Hadoop:service=HBase,name=RegionServer,sub=Server`.
- **Use when:** always. With BucketCache, shrink L1 to cover index + bloom blocks (often 0.1–0.2) and give the heap back to MemStore or a smaller -Xmx.

### E.2 BucketCache (L2) and CombinedBlockCache

- **How it works:** a large block cache outside the Java heap, split into size-class buckets. With BucketCache configured, HBase runs a `CombinedBlockCache`: index and bloom blocks in L1, data blocks in L2. Reads from off-heap memory avoid GC entirely. Since 2.0 the read path can serve off-heap blocks without copying them onto the heap.
- **Label:** Native.
- **Config:** `hbase.bucketcache.ioengine` = `offheap` | `file:/path` | `files:/p1,/p2` | `mmap:/path` | `pmem:/path`. `hbase.bucketcache.size` (> 1.0 is MB, < 1.0 a fraction of max direct memory). `hbase.bucketcache.bucket.sizes` (comma list of bucket sizes; tune when you use non-64 KB blocks). `HBASE_OFFHEAPSIZE` in `hbase-env.sh` must cover BucketCache plus the off-heap RPC buffers. `hbase.bucketcache.persistent.path` keeps the cache index across restarts for file engines ⚠️ VERIFY.
- **Enable/disable:** set or unset `hbase.bucketcache.ioengine` and restart the RegionServer (rolling).
- **Invalidation:** same as L1 (compaction removes stale blocks, eviction by priority). With `hbase.bucketcache.persistent.path`, blocks survive restarts if the files are unchanged.
- **TTL:** none.
- **Memory cost:** off-heap RAM (offheap/pmem) or local SSD (file/mmap). Leave RAM for the OS page cache and DataNode.
- **Monitor:** `bucketCacheHitRatio` / L2 hit ratio, `bucketCacheSize`, `bucketCacheFreeSize`, the RS UI Block Cache tab, and `hbase.bucketcache.*` metrics.
- **Use when:** heap would otherwise grow past ~31 GB, the working set is larger than heap, or the storage is remote (EMR S3 mode, where every miss is an object-store GET). Avoid `file:` on HDD: it is slower than a page cache hit.

```xml
<!-- hbase-site.xml: 32 GB off-heap BucketCache, L1 for index/bloom -->
<property><name>hbase.bucketcache.ioengine</name><value>offheap</value></property>
<property><name>hbase.bucketcache.size</name><value>32768</value></property>
<property><name>hfile.block.cache.size</name><value>0.2</value></property>
```

```bash
# hbase-env.sh: off-heap memory must cover BucketCache plus RPC buffers (leave headroom)
export HBASE_OFFHEAPSIZE=36G
```

### E.3 MemStore as the write cache

- **How it works:** each Store buffers writes in a sorted MemStore. Recent writes are served from it, then flushed to an HFile at `hbase.hregion.memstore.flush.size` (134217728 bytes). With in-memory compaction (`IN_MEMORY_COMPACTION => BASIC | EAGER | ADAPTIVE | NONE`), segments are flattened and merged in memory before the flush. EAGER also removes duplicate versions in memory.
- **Label:** Native.
- **Config:** `hbase.regionserver.global.memstore.size` (fraction of heap, effectively 0.4 when unset), `.lower.limit` (effectively 0.95 of that ⚠️ VERIFY), `hbase.hregion.memstore.mslab.enabled` (true), `hbase.regionserver.offheap.global.memstore.size` (0 = on-heap), `hbase.hregion.compacting.memstore.type` (2.x default `NONE`? ⚠️ VERIFY; `BASIC` was the default in 2.0).
- **Enable/disable:** in-memory compaction per family `alter '<t>', {NAME => 'd', IN_MEMORY_COMPACTION => 'BASIC'}`, or cluster-wide.
- **Invalidation:** flushes (size, periodic `hbase.regionserver.optionalcacheflushinterval` 3600000 ms, WAL count pressure, global pressure).
- **TTL:** periodic flush after 1 hour of edits.
- **Memory cost:** up to the global limit. Each region with recent writes also holds 2 MB MSLAB chunks.
- **Monitor:** `memStoreSize`, `flushQueueLength`, `updatesBlockedTime`, and "Blocking updates" / "Over memstore limit" in RS logs.
- **Use EAGER when** the same rows are overwritten often (counters, state tables). Use **NONE/BASIC** for append-only ingest.

### E.4 Block index and bloom filters

- **How it works:** every HFile has a multi-level block index and, per family, an optional bloom filter. The index finds the block that may hold a key. The bloom tells HBase whether a file definitely does not hold a row (`ROW`), a row+column (`ROWCOL`), or a fixed-length prefix (`ROWPREFIX_FIXED_LENGTH`). Both are cached in L1 with high priority.
- **Label:** Native.
- **Config:** family `BLOOMFILTER` (default `ROW`), `io.storefile.bloom.block.size` (131072 bytes), `hfile.index.block.max.size` (131072 bytes), `hfile.block.index.cacheonwrite` / `hfile.block.bloom.cacheonwrite` (false).
- **Enable/disable:** `alter '<t>', {NAME => 'd', BLOOMFILTER => 'NONE'}`. The change applies to new HFiles; run a major compaction to rewrite the old ones.
- **Invalidation:** rewritten with each HFile.
- **TTL:** none.
- **Memory cost:** roughly 1 byte per key per HFile for a ~1% false-positive rate. `ROWCOL` costs more (one entry per cell).
- **Monitor:** `staticBloomSize`, `staticIndexSize` (RS metrics), and `hbase hfile -m -f <hfile>` for per-file meta.
- **Use `ROW`** for Get-heavy tables. Use **`ROWCOL`** only when Gets target specific columns in wide rows. Use **`NONE`** only for scan-only tables, where blooms are never consulted.

### E.5 OS page cache and HDFS short-circuit reads

- **How it works:** HFiles sit on HDFS DataNodes. A BlockCache miss reads through the DataNode, or directly from the local disk when short-circuit reads are on (`dfs.client.read.shortcircuit=true` + `dfs.domain.socket.path`). Both paths benefit from the Linux page cache. Compactions drop the page cache for the files they write (`hbase.regionserver.majorcompaction.pagecache.drop` / `minorcompaction.pagecache.drop`, both true) so they do not evict hot data.
- **Label:** Native (OS/HDFS).
- **Config:** set the HDFS client keys in `hbase-site.xml` and on the DataNodes. `hbase.dfs.client.read.shortcircuit.buffer.size` is 131072 bytes.
- **Enable/disable:** set `dfs.client.read.shortcircuit` and restart the RS and DataNode.
- **Invalidation:** handled by the kernel.
- **TTL:** none.
- **Memory cost:** whatever RAM the heap, off-heap and DataNode leave free. Plan 10–25% of node RAM for page cache ⚠️ VERIFY (no official figure).
- **Monitor:** `percentFilesLocal` / `percentFilesLocalSecondaryRegions`, and `free -g` / `vmstat` on the host.
- **Use always** on HDFS deployments. Locality drops after RS failure or balancing; a major compaction restores it.

### E.6 Cache-on-write, prefetch-on-open, evict-on-close, compressed caching

| Key | Default | What it does | Turn on when |
|---|---|---|---|
| `hbase.rs.cacheblocksonwrite` | false | Data blocks of newly flushed/compacted files go into cache | Reads target recently written data (time-series "latest" queries) |
| `hfile.block.index.cacheonwrite` / `hfile.block.bloom.cacheonwrite` | false / false | Same for index/bloom blocks | Large write rate plus Gets on new data |
| `hbase.rs.prefetchblocksonopen` / family `PREFETCH_BLOCKS_ON_OPEN` | false ⚠️ VERIFY | Background-loads a file's blocks when it opens | Small, hot tables that must be warm after restarts or moves |
| `hbase.rs.evictblocksonclose` | false ⚠️ VERIFY | Drops blocks when a region closes | Rarely; leave off so a moved region's peers are unaffected |
| `hbase.block.data.cachecompressed` | false ⚠️ VERIFY | Keeps data blocks compressed in cache (decompress on read) | Working set slightly larger than cache, CPU to spare |

```ruby
alter '<ns>:<hot_table>', { NAME => 'd', PREFETCH_BLOCKS_ON_OPEN => 'true', IN_MEMORY => 'true' }
```

### E.7 Per-family and per-request cache controls

- `BLOCKCACHE => false` on a family that is only scanned in bulk (analytics, exports), so it never pollutes the cache.
- `IN_MEMORY => true` gives a family the in-memory priority band. Use it for small reference families only; it is not a pin.
- `Scan.setCacheBlocks(false)` for one-off full scans, MapReduce/Spark `TableInputFormat` jobs (the default for MR jobs is `hbase.mapreduce.scan.cacheblocks=false` ⚠️ VERIFY).
- `Get`/`Scan` with `setFilter` still loads the blocks; filtering does not save cache.

### E.8 Client-side region location cache

- **How it works:** the client caches region → RegionServer locations read from `hbase:meta`. On `NotServingRegionException` or `RegionMovedException` it drops the stale entry and looks the region up again.
- **Label:** Native (client).
- **Config:** `hbase.client.connection.metacache.invalidate-interval.ms` (0 = no periodic invalidation). Meta replicas (`hbase.meta.replica.count`) with `hbase.locator.meta.replicas.mode=LoadBalance` (2.4+ ⚠️ VERIFY) spread meta lookups.
- **Memory cost:** small, one entry per region the client has touched.
- **Monitor:** client metrics (`hbase.client.metrics.enable=true`): `metaCacheHits`, `metaCacheMisses`, `metaCacheNumClearServer`.
- **Use when:** this cache is why one shared `Connection` matters (D). A new Connection per request starts with an empty cache, so every first call goes to meta.

### E.9 Result caches (external) and Phoenix caches

- No native query/result cache. For hot keys that are read far more often than written, put a cache in front of HBase: Redis/Valkey or an in-process cache such as Caffeine. Both are External tool (OSS). Invalidate on write from the application, or set a short TTL.
- Apache Phoenix (External tool (OSS)) adds server-side caches. The hash-join cache (`phoenix.query.maxServerCacheBytes`) holds the build side of joins on each RS, and statistics guideposts improve scan parallelism. These use RS heap, so size them in that budget.
- Do not cache scans whose freshness matters more than latency. Region replicas (G) give read scaling without a separate cache.

### E.10 Monitoring cache effectiveness

```bash
# Per-RS cache stats via JMX JSON
curl -s http://<rs-host>:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server \
  | grep -E '"(blockCacheHitRatio|blockCacheExpressHitPercent|blockCacheEvictionCount|blockCacheSize|blockCacheFreeSize|l1CacheHitRatio|l2CacheHitRatio)"'
# Human view: http://<rs-host>:16030/rs-status#blockCache
```

Read the numbers as investigation triggers, not targets. A falling `blockCacheExpressHitPercent` (hit percent for requests that asked to cache) with rising evictions means the working set outgrew the cache. A low ratio with few evictions usually means scan traffic that should use `setCacheBlocks(false)`.

**Resource efficiency by resource.** E.11–E.17 cover the efficiency levers beyond caching, one resource at a time.

### E.11 Storage efficiency

- Compression + data block encoding on every family (F.4). Check per-table on-disk size: `hdfs dfs -du -s -h /hbase/data/<ns>/<table>`.
- `VERSIONS => 1` unless you need history; default is 1 in 2.x (it was 3 in 0.9x/1.x).
- `TTL` on families that hold expiring data; expired cells are dropped at compaction.
- Short family/qualifier names, or encoding to absorb them.
- MOB for medium blobs; store large blobs (> 10 MB) in object storage and keep a pointer.
- HDFS erasure coding (Hadoop 3) on a cold-data directory via `hbase.rootdir` storage policy for archive tables ⚠️ VERIFY HBase support for EC on HFiles (WALs must not use EC).
- HDFS replication factor: keep 3 for HFiles; do not lower it to save space on production data.

### E.12 Compute efficiency

- Right-size handlers (D.9); idle handlers cost heap, too many cost context switches.
- Separate read/write/scan queues so one class does not burn CPU waiting.
- Filters that skip early (`PrefixFilter`, `FuzzyRowFilter`, `MultiRowRangeFilter`) instead of scanning and discarding in the client.
- Coprocessors only where they replace a large data transfer; a slow coprocessor blocks the region.
- Compaction throughput bounds tuned to hardware so compaction does not idle while backlogged, or starve requests.

### E.13 Memory efficiency

- Off-heap BucketCache, small heap, G1 (E.2, F.5, F.6).
- Avoid thousands of regions per RS: every region has MemStores, MSLAB chunks and store metadata. Aim for tens to low hundreds of regions per RS (Reference Guide suggests ~20–200 ⚠️ VERIFY current wording), sized 10–30 GB.
- `BLOCKCACHE => false` for scan-once families to protect the cache.

### E.14 I/O efficiency

- Short-circuit local reads with HDFS locality near 1.0 (`percentFilesLocal`). Major compaction restores locality after moves.
- Bloom filters to avoid reading HFiles that cannot hold the row.
- Compaction scheduling off-peak; `hbase.regionserver.compaction.pagecache.drop` (true) keeps compaction I/O from evicting the OS page cache ⚠️ VERIFY semantics.
- WAL on SSD via storage policy (`hbase.wal.storage.policy` = `ONE_SSD` / `ALL_SSD`).

```xml
<property><name>hbase.wal.storage.policy</name><value>ONE_SSD</value></property>
```

### E.15 Network efficiency

- Locality (above) avoids cross-node HDFS reads.
- Scanner `caching` / `max.result.size` sized so each RPC carries enough rows.
- Projection (`addColumn`) instead of fetching whole rows.
- RPC compression only across WAN links.
- Replication: replicate only required families (`REPLICATION_SCOPE => 1`) and use `TABLE_CFS` on the peer.

### E.16 Operational efficiency

- Automate rolling restarts (`bin/rolling-restart.sh` / `graceful_stop.sh`), with balancer off during the roll and back on after.
- Use the normalizer (per-table `NORMALIZATION_ENABLED => true`) instead of manual merges.
- Snapshots instead of `Export`/copy for backups (no data copy until export).
- HBCK2 + `hbase hbck` report in routine checks, not only during incidents.

### E.17 Managed-service efficiency (EMR S3 storage mode — Managed-service only)

- Separating storage from compute: the cluster can be resized or replaced without copying data; read-replica clusters can serve reads from the same S3 root.
- Bucket cache on local instance storage (EMR configures `hbase.bucketcache.size` 8192 MB by default in S3 mode) is critical because every miss is an S3 GET.
- Persistent store file tracking (6.2.0–7.3.0) / `FileBasedStoreFileTracker` (7.4.0+) removes rename-heavy commits on S3.
- Managed scaling is not recommended for HBase on EMR; size task/core nodes deliberately.

**Official docs:** [Block cache](https://hbase.apache.org/book.html#block.cache) · [Off-heap read/write path](https://hbase.apache.org/book.html#offheap_read_write) · [In-memory compaction](https://hbase.apache.org/book.html#inmemory_compaction) · [Bloom filters](https://hbase.apache.org/book.html#perf.schema.cf.bloom) · [Schema design — on the number of column families](https://hbase.apache.org/book.html#number.of.cfs) · [Regions — sizing](https://hbase.apache.org/book.html#ops.capacity.regions) · [HDFS short-circuit reads](https://hbase.apache.org/book.html#perf.hdfs.configs.localread) · [EMR HBase on S3](https://docs.aws.amazon.com/emr/latest/ReleaseGuide/emr-hbase-s3.html)

---

## F. Performance Tuning

### F.1 Row key design (the biggest lever)

Everything in HBase is sorted by row key and served by the one region that owns that key range. The commands file ([01-commands.md §6](01-commands.md)) covers patterns; here is the performance view.

| Access pattern | Key shape | Why |
|---|---|---|
| Point lookups by ID | `<hash prefix(2–4 bytes)><id>` or reversed ID | Spreads writes; Get still exact |
| Time-series per entity | `<entity_id><reverse_ts>` (`Long.MAX_VALUE - ts`) | Latest-first scans per entity; entities spread load |
| Global time-ordered ingest | `<salt = hash(id) % N><ts><id>` with N ≈ RegionServers × 2–4 | Avoids the "last region takes every write" hotspot; range scans fan out to N prefixes |
| Multi-tenant | `<tenant_id><...>` | Tenant scans are contiguous; big tenants need a salt inside the tenant |

Keep keys short: the row key is stored in every cell (with family, qualifier and timestamp). Use 1–2 character family and qualifier names on large tables, or rely on `DATA_BLOCK_ENCODING => 'FAST_DIFF'` / `ROW_INDEX_V1` to reduce the cost.

### F.2 Pre-splitting

```ruby
# hbase shell: 16 salt buckets -> 16 regions from day one
create '<ns>:<table>', { NAME => 'd', COMPRESSION => 'ZSTD', DATA_BLOCK_ENCODING => 'FAST_DIFF', BLOOMFILTER => 'ROW' },
  { NUMREGIONS => 16, SPLITALGO => 'HexStringSplit' }
# or explicit points
create '<ns>:<table>', 'd', SPLITS => ['10', '20', '30', '40', '50', '60', '70', '80', '90']
```

Start with 1–4 regions per RegionServer per busy table and let splitting/normalizer take over, or set `MAX_FILESIZE` high and split manually if you need predictable layouts.

### F.3 Column family design

- Keep 1–3 families. Each family is a separate Store with its own MemStore and HFiles; flushes are per region (all families flush together unless `hbase.regionserver.flush.policy` = `FlushLargeStoresPolicy`, the 2.x default ⚠️ VERIFY), so a small family next to a huge one creates many tiny files.
- Put data with different access patterns, TTLs or compression needs in different families.
- Per-family settings to tune: `COMPRESSION`, `DATA_BLOCK_ENCODING`, `BLOOMFILTER`, `BLOCKSIZE`, `TTL`, `VERSIONS`, `MIN_VERSIONS`, `BLOCKCACHE`, `IN_MEMORY`, `IN_MEMORY_COMPACTION`, `MOB_THRESHOLD`.

### F.4 Compression, encoding and block size

| Setting | Options | Starting point | Effect |
|---|---|---|---|
| `COMPRESSION` | NONE, GZ, SNAPPY, LZ4, ZSTD, LZO (external), BROTLI/XZ (2.5+ via `hbase-compression-*` modules ⚠️ VERIFY) | ZSTD or LZ4 for hot data; ZSTD (higher level) for cold | 2–5× less disk and cache footprint for typical data |
| `DATA_BLOCK_ENCODING` | NONE, PREFIX, DIFF, FAST_DIFF, ROW_INDEX_V1 | FAST_DIFF for scan-heavy; ROW_INDEX_V1 for Get-heavy wide rows | Smaller blocks in cache; ROW_INDEX_V1 speeds seeks within a block |
| `BLOCKSIZE` | bytes, default 65536 | 64 KB general; 8–16 KB random Gets; 128–256 KB scans | Smaller = more index, better random reads |
| `BLOOMFILTER` | NONE, ROW, ROWCOL, ROWPREFIX_FIXED_LENGTH, ROWPREFIX_DELIMITED | ROW (default in 2.x) | Skips HFiles that cannot contain the row |

Since 2.5 the pure-Java/native codecs come from `hbase-compression-aircompressor`, `-brotli`, `-lz4`, `-snappy`, `-xz`, `-zstd` modules and the codec class per algorithm is selectable (`hbase.io.compress.<alg>.codec`) ⚠️ VERIFY exact keys. Check codec availability before altering a table:

```bash
hbase org.apache.hadoop.hbase.util.CompressionTest hdfs://<nn>/tmp/ctest zstd
```

> ⚠️ Danger: altering a family to a codec that is missing on any RegionServer makes regions fail to open on that server. Run `CompressionTest` on every host first.

### F.5 Memory and cache sizing

- Keep heap ≤ ~31 GB (compressed oops) and move data blocks off-heap with BucketCache (C.6). Rule: MemStore fraction + L1 fraction ≤ 0.8 of heap.
- Read-heavy: MemStore 0.25–0.3, L1 0.2 (index/bloom), BucketCache large.
- Write-heavy: MemStore 0.45–0.5, L1 0.2–0.25, BucketCache moderate.
- Watch `blockCacheHitRatio`, `blockCacheExpressHitPercent` (caching-requested only) and eviction counts; a ratio that does not improve after adding cache means the working set is larger than any reasonable cache, so fix the access pattern.

### F.6 GC tuning

- JDK 11/17: G1 with `-XX:MaxGCPauseMillis=50–200`, `-XX:+ParallelRefProcEnabled`, `-XX:InitiatingHeapOccupancyPercent=50–70`, heap Xms = Xmx.
- ZGC (generational, JDK 21) is used by some operators for large heaps on 3.0 ⚠️ VERIFY official guidance.
- Keep MSLAB on. Use off-heap BucketCache and, if needed, off-heap MemStore to shrink the heap.
- Target: no pause near `zookeeper.session.timeout`. Log GC (`-Xlog:gc*`) and alert on pauses > 5 s; HBase's `JvmPauseMonitor` logs "Detected pause in JVM or host machine".

### F.7 Write path tuning

- Use `BufferedMutator` (or `Table.put(List<Put>)`) for throughput; tune `hbase.client.write.buffer`.
- `DURABILITY => ASYNC_WAL` only where re-play is possible.
- `multiwal` with 2–4 groups when WAL sync latency dominates (`SyncTime` metrics).
- Raise `hbase.hstore.blockingStoreFiles` and compaction throughput together; raising one alone just moves the stall.
- Bulk load (F.10) for large backfills instead of millions of Puts.

### F.8 Read path tuning

- Gets: bloom filters ROW, small `BLOCKSIZE`, `ROW_INDEX_V1`, blocks in cache, few HFiles per store (compaction keeps up).
- Scans: set start/stop rows (never full-table scans in OLTP), `Scan.addFamily/addColumn` to limit data, `setCaching` + `setMaxResultSize`, `setCacheBlocks(false)` for one-off big scans, `setLimit` for top-N, `ReadType.STREAM` for long scans (pread vs stream switch is automatic in 2.x via `hbase.storescanner.pread.max.bytes` ⚠️ VERIFY).
- Filters run on the server but still read the data; a filter is not an index. Prefer key design or Phoenix secondary indexes.
- Region replicas (`REGION_REPLICATION => 2`, `Consistency.TIMELINE`) cut tail latency for reads that can be slightly stale.

### F.9 Compaction tuning

- Default exploring compaction policy suits most tables. Use `DateTieredCompactionPolicy` for time-series with TTL and mostly-recent reads; `StripeCompactionPolicy` for very large regions ⚠️ VERIFY current recommendation.
- Disable time-based majors on latency-sensitive clusters and schedule `major_compact` off-peak table by table (K).
- Set off-peak hours so minor compactions are more aggressive when traffic is low.
- Watch `compactionQueueLength`, `storeFileCount` per region, and `majorCompactionTime`.

```ruby
alter '<t>', CONFIGURATION => { 'hbase.hstore.engine.class' => 'org.apache.hadoop.hbase.regionserver.DateTieredStoreEngine',
  'hbase.hstore.compaction.date.tiered.max.storefile.age.millis' => '2592000000' }   # 30 days
```

### F.10 Bulk load

```bash
# 1) Generate HFiles with MapReduce / Spark (partitioned to match regions)
hbase org.apache.hadoop.hbase.mapreduce.ImportTsv \
  -Dimporttsv.columns=HBASE_ROW_KEY,d:c1,d:c2 \
  -Dimporttsv.bulk.output=hdfs:///tmp/<staging> <ns>:<table> hdfs:///input/<data>
# 2) Atomically move them into regions (2.x tool name; 3.0 ⚠️ VERIFY)
hbase completebulkload hdfs:///tmp/<staging> <ns>:<table>
```

Bulk load bypasses the WAL and MemStore: no write stalls, no flush storms. It also bypasses replication unless `hbase.replication.bulkload.enabled=true` ⚠️ VERIFY key.

### F.11 MOB (medium objects)

For cells of roughly 100 KB–10 MB, enable MOB per family (`IS_MOB => true, MOB_THRESHOLD => 102400`). MOB values live in separate files and are not rewritten by normal compactions, which cuts write amplification. MOB compaction (`hbase.mob.compaction.chore.period` 604800 s) and cleaner (`hbase.master.mob.cleaner.period` 86400 s) run on the Master. MOB was reworked in 2.3 (distributed MOB compaction) ⚠️ VERIFY.

### F.12 Benchmarking

```bash
hbase pe --nomapred --rows=1000000 --presplit=16 --compress=ZSTD randomWrite 8
hbase pe --nomapred --rows=1000000 randomRead 8
hbase ltt -tn <test_table> -write 3:1024:10 -num_keys 1000000      # LoadTestTool
```

YCSB (External tool (OSS)) with the `hbase2` binding gives cross-database comparisons.

### F.13 "Indexes" and execution plans

Native HBase has no query planner and one index: the row key, plus per-file block indexes and bloom filters (E.4). Each access is either a Get (one row), a bounded Scan (start/stop row), or a full scan. Your client code is the plan.

| Index type | Label | When it fits |
|---|---|---|
| Row key (sorted, unique) | Native | Every primary access path; design it first (F.1) |
| Bloom filter per family | Native | Point Gets that would otherwise check many HFiles |
| Manually maintained index table (`<value><rowkey>` → empty) | Native (pattern) | One or two extra access paths you can keep in sync |
| Phoenix global / local / covered / uncovered indexes | External tool (OSS) | SQL access with several predicates; consistent global indexes since Phoenix 4.16/5.1 ⚠️ VERIFY |
| Search index (Solr/Elasticsearch via replication, e.g. Lily HBase Indexer, archived) | External tool (OSS) | Full-text; prefer a modern CDC pipeline since Lily is archived |

When you use Phoenix, read the plan with `EXPLAIN`:

```sql
EXPLAIN SELECT * FROM ORDERS WHERE CUSTOMER_ID = 'c42' AND ORDER_TS > TO_DATE('2026-12-01');
-- CLIENT 4-CHUNK 1200 ROWS 520000 BYTES PARALLEL 4-WAY ROUND ROBIN RANGE SCAN OVER ORDERS ['c42','2026-12-01'] - ['c42',*]
--   ^ 4 parallel chunks from stats guideposts; RANGE SCAN = uses the leading PK columns (good)
-- SERVER FILTER BY FIRST KEY ONLY
--   ^ filter pushed to RegionServers
-- versus a bad plan:
-- CLIENT 64-CHUNK PARALLEL 64-WAY FULL SCAN OVER ORDERS
--   ^ FULL SCAN: predicate does not match the PK prefix -> add an index or change the key
```

### F.14 Slow request analysis

- RegionServers log requests slower than `hbase.ipc.warn.response.time` (10000 ms) or larger than `hbase.ipc.warn.response.size` (100 MB ⚠️ VERIFY) as `(responseTooSlow)` / `(responseTooLarge)`.
- Online slow log ring buffer (2.3+): enable it with `hbase.regionserver.slowlog.buffer.enabled=true`. Its size is set by `hbase.regionserver.slowlog.ringbuffer.size` (256; buffer and systable both default false). To persist the entries, also set `hbase.regionserver.slowlog.systable.enabled`, which writes them to `hbase:slowlog`.

```ruby
get_slowlog_responses '*', {'LIMIT' => 20}                            # all RS
get_slowlog_responses ['<rs-host>,16020,<startcode>'], {'TABLE_NAME' => '<ns>:<t>'}
get_largelog_responses '*', {'LIMIT' => 10}
clear_slowlog_responses
```

- Correlate the entries with `blockCacheHitRatio`, `storeFileCount` and GC pauses on the same RS and time window.

### F.15 Locking, atomicity and contention

- Every mutation of a single row is atomic, across all its families. HBase takes a row lock per mutation. Multi-row atomicity exists only inside one region, via `mutateRowsWithLocks` from a coprocessor or `MultiRowMutationEndpoint`.
- Many writers hitting the same row (counters, "global sequence" rows) serialise on that row lock. Signs are rising `hbase.rowlock.wait.duration` waits (default 30000 ms ⚠️ VERIFY) and "Timed out waiting for lock" errors.
- Use `Increment` / `Append` instead of read-modify-write. Shard hot counters (`<counter>#<n>`) and sum them on read. Use `checkAndMutate` for optimistic updates.
- Native HBase has no deadlocks across rows because there are no multi-row transactions. Phoenix transactions (Tephra/Omid) are External tool (OSS), and Tephra is retired.

### F.16 Statistics, parallelism and partitioning

- Partitioning means regions, and the regions are your parallelism. A Spark/MapReduce job gets one task per region by default, so 3 large regions give you 3 tasks. Split points (F.2) and `hbase.hregion.max.filesize` (10737418240 bytes) decide how far a job can fan out.
- Native HBase keeps no optimizer statistics. Phoenix collects guideposts (`UPDATE STATISTICS <table>`, `phoenix.stats.guidepost.width`) to split scans below the region level.
- Client-side parallelism: `hbase.client.max.total.tasks` (100), `hbase.client.max.perserver.tasks` (2), `hbase.client.max.perregion.tasks` (1). Raise them carefully, because they multiply load on hot servers.

**Official docs:** [Performance tuning](https://hbase.apache.org/book.html#performance) · [Schema design](https://hbase.apache.org/book.html#schema) · [Compression](https://hbase.apache.org/book.html#compression) · [Bulk loading](https://hbase.apache.org/book.html#arch.bulk.load) · [Off-heap read/write path](https://hbase.apache.org/book.html#offheap_read_write) · [Slow log responses](https://hbase.apache.org/book.html#slow_log_responses) · [Apache Phoenix — Explain plan](https://phoenix.apache.org/explainplan.html)

---

## G. Scalability & High Availability

HBase scales **horizontally**. A table is split into regions, regions spread across RegionServers, and HDFS (or S3 on EMR) gives the storage durability. HA is built from three parts: standby Masters, recovery of RegionServers through the WAL, and HDFS block replication.

### G.1 Scaling options at a glance

| Option | What it scales | Label | Notes |
|---|---|---|---|
| Bigger RegionServers (vertical) | Cache size, handler count, compaction threads per node | built-in | Heap above ~31 GB loses compressed oops and lengthens GC. Grow off-heap BucketCache instead (E.2). |
| More RegionServers (horizontal) | Reads, writes, storage | built-in | The balancer moves regions to new nodes. Throughput grows roughly linearly only if row keys spread well (F.1). |
| More regions (pre-split / split) | Write and read parallelism | built-in | Too many regions per RS hurts flush and recovery time (N.17). |
| Region replicas (`REGION_REPLICATION`) | Read availability, lower read tail latency | built-in | Reads from replicas use timeline consistency, so they can be stale (G.2). |
| Inter-cluster replication | Geo-distribution, DR, read offload | built-in (requires external infra: a second cluster) | Async by default; serial and sync modes exist (G.4). |
| RegionServer groups (rsgroups) | Isolation, which helps predictable scaling | built-in | See H.6. |
| EMR read-replica clusters on S3 | Read scaling and DR on shared S3 data | Managed-service only (Amazon EMR) | Several read-only clusters point at one S3 root (G.2). |
| Bigtable node autoscaling | Throughput | Managed-service only (Google Cloud Bigtable) | HBase client compatible; no coprocessors (L). |

### G.2 Read replicas

**Region replicas (built-in, 1.0+).** Each region can have one primary and N secondary replicas on different RegionServers. Only the primary takes writes. Secondaries serve reads when the client asks for `Consistency.TIMELINE`.

```ruby
# hbase shell: 3 replicas of each region (1 primary + 2 secondaries)
create '<ns>:<table>', 'd', {REGION_REPLICATION => 3}
# or on an existing table (it is reopened)
alter '<ns>:<table>', {REGION_REPLICATION => 3}
# Timeline-consistent read from the shell
get '<ns>:<table>', '<rowkey>', {CONSISTENCY => 'TIMELINE'}
```

```java
Get get = new Get(Bytes.toBytes("<rowkey>"));
get.setConsistency(Consistency.TIMELINE);
Result r = table.get(get);
boolean stale = r.isStale();   // true if a secondary answered
```

| Parameter | Default | Unit | Scope | Starting point |
|---|---|---|---|---|
| `hbase.region.replica.replication.enabled` | `false` | boolean | Cluster restart (all nodes) | `true` if you want secondaries to follow the primary's WAL (async WAL replication) instead of only seeing flushed files |
| `hbase.regionserver.storefile.refresh.period` | `0` (off) | ms | RegionServer restart | `30000` if you rely only on store-file refresh ⚠️ VERIFY for your staleness target |
| `hbase.master.hfilecleaner.ttl` | `300000` ⚠️ VERIFY | ms | Master restart | `3600000` (1 h) with replicas, as the book advises, so files are not deleted while secondaries still use them |
| `hbase.region.replica.storefile.refresh.memstore.multiplier` | `4` | ratio | RegionServer restart | Keep the default |
| `hbase.region.replica.replication.catalog.enabled` | `false` | boolean | Cluster restart | `true` only with `hbase:meta` replicas (2.4+) |

- **`hbase:meta` replicas.** Up to 2.4 you set `hbase.meta.replica.count`. From 2.4 you alter the meta table like a user table: `alter 'hbase:meta', {REGION_REPLICATION => 3}`. Meta replicas take read load for region lookups off one server. 3.0 reimplemented region replication (HBASE-26233), so it no longer depends on the general replication framework.
- **Cost:** each replica uses block cache, MemStore (with async WAL replication) and handler time on its host. A replica count of 3 roughly triples the read-side memory for that table.
- **EMR read replicas (Managed-service only, EMR 5.7.0+).** With S3 storage mode, you can start extra clusters that open the same S3 root read-only (`hbase.emr.readreplica.enabled=true`). After the primary flushes, run `refresh_meta` and `refresh_hfiles '<table>'` on the replica. EMR 7.12+ adds a newer read-replica design; check the EMR release guide for your release.

### G.3 Write scaling

Writes scale by spreading them across more regions on more servers. Every write goes to exactly one region, the one whose key range holds the row key.

1. **Spread the row keys.** Use salting, hashing or field reordering (F.1). One hot region caps the write rate of the whole table at what one RegionServer can do.
2. **Pre-split** new tables (F.2) so writes spread from the first minute, instead of waiting for natural splits.
3. **Raise MemStore headroom** per server (F.5) and use enough WAL throughput (fast disks or `AsyncFSWAL`, which is the default WAL provider in 2.x ⚠️ VERIFY).
4. **Bulk load** large batches (F.10), which bypasses the WAL and MemStore completely.
5. **Add RegionServers**, then let the balancer or the normalizer move regions to them.

There is no multi-primary for a single region inside one cluster. Multi-primary across clusters is possible with cyclic (master-master) replication, where conflicts resolve by "last timestamp wins" per cell.

### G.4 Replication modes

| Mode | Since | Guarantees | Label | How |
|---|---|---|---|---|
| Async WAL replication (default) | 0.90+ | Eventual. Order across regions not guaranteed. Lag usually seconds. | built-in | `add_peer` + `REPLICATION_SCOPE => 1` per column family |
| Serial replication | 2.1+ | Changes for a region arrive at the peer in the order they were written, even across region moves and splits | built-in | `add_peer '<id>', CLUSTER_KEY => '...', SERIAL => true` |
| Synchronous replication | 2.1+ ⚠️ VERIFY maturity | Writes are acknowledged only after the remote WAL is written, so RPO is 0 | built-in (requires external infra: a standby cluster that can write to its WAL dir) | `add_peer ... REMOTE_WAL_DIR => '...'`, then `transit_peer_sync_replication_state` |
| Cyclic / master-master | 0.92+ | Eventual on both sides; loops are prevented with cluster IDs | built-in | Add each cluster as a peer of the other |
| Region-replica replication | 1.1+ | Within one cluster, to secondaries | built-in | `hbase.region.replica.replication.enabled` (G.2) |

```ruby
# hbase shell on the SOURCE cluster
add_peer '1', CLUSTER_KEY => '<zk1>,<zk2>,<zk3>:2181:/hbase'
# Only column families with REPLICATION_SCOPE 1 are shipped
alter '<ns>:<table>', {NAME => 'd', REPLICATION_SCOPE => 1}
# or in one step: create the table on the peer if missing and set scope on all families
enable_table_replication '<ns>:<table>'
list_peers
status 'replication'
# Cap the bandwidth one peer may use, in bytes per second
set_peer_bandwidth '1', 52428800
# Pause shipping without losing the queue
disable_peer '1'
enable_peer '1'
```

> ⚠️ Danger: `remove_peer` drops the replication queue for that peer. Data that has not shipped yet will not reach the peer. If you only need a pause, use `disable_peer`. Also, WALs are kept until every enabled peer has consumed them, so a peer that is disabled for a long time fills the `oldWALs` directory (N.7).

| Parameter | Default | Unit | Scope | Notes |
|---|---|---|---|---|
| `hbase.replication.source.maxthreads` | `10` | threads | RegionServer restart | Threads that ship to one peer |
| `replication.source.size.capacity` | `67108864` ⚠️ VERIFY | bytes | RegionServer restart | Max size of one shipped batch |
| `replication.source.nb.capacity` | `25000` ⚠️ VERIFY | entries | RegionServer restart | Max entries in one batch |
| `hbase.replication.rpc.codec` | `KeyValueCodecWithTags` | class | Restart | Keep it, so tags such as visibility labels and cell ACLs replicate |

Check replication correctness with `VerifyReplication` (K.3).

### G.5 Automatic failover

| Component | How failover works | Typical time | Label |
|---|---|---|---|
| **HMaster** | Run 2 or more Masters (list them in `conf/backup-masters`). They race for an ephemeral ZooKeeper node. The winner becomes active, the others wait. | Tens of seconds: ZK session expiry plus master initialization | built-in |
| **RegionServer** | The RS's ZooKeeper session expires (`zookeeper.session.timeout`, default `90000` ms). The Master runs a **ServerCrashProcedure (SCP)**: it splits the dead server's WALs, reassigns its regions, and the new hosts replay the edits. | Session timeout plus WAL split plus region open. Often 1–3 minutes on large clusters | built-in |
| **Region reads during an RS failure** | With region replicas, timeline reads continue on secondaries while the primary recovers | Near zero for reads that tolerate staleness | built-in |
| **HDFS data** | NameNode HA (active/standby with JournalNodes) and DataNode block replication (3 copies by default) | NameNode failover is seconds to tens of seconds | requires external infra (HDFS HA) |
| **ZooKeeper** | Run an ensemble of 3 or 5. It keeps working while a majority is up. | Seconds | requires external infra |
| **S3 storage (EMR)** | S3 holds the data, so a lost RegionServer loses no HFiles. The WAL is on HDFS on the cluster, or on EMR WAL (managed) where supported ⚠️ VERIFY | Same as RS recovery | Managed-service only |

Tuning notes:

- A shorter `zookeeper.session.timeout` finds dead servers faster, but long GC pauses then cause false deaths (N.14). Fix GC first (F.6). Then you can bring the timeout down, for example to `30000`–`60000` ms.
- The ZooKeeper server caps the session timeout at 20 × `tickTime`. If you ask for more than that, you silently get less.
- Use `graceful_stop.sh <host>` or `RegionMover` for planned restarts. They move regions off first, so clients see a short move instead of a crash recovery.

### G.6 Load balancing

| Item | Default | Unit / scope | Notes |
|---|---|---|---|
| `hbase.master.loadbalancer.class` | `StochasticLoadBalancer` | class / Master restart | Weighs region count, locality, read/write load, memstore size, table skew and more |
| `hbase.balancer.period` | `300000` | ms / Master restart | How often the balancer runs |
| `hbase.regions.slop` | `0.2` | ratio / Master restart | Tolerated imbalance before the simple balancer acts |
| `hbase.master.balancer.maxRitPercent` | `1.0` | ratio / Master restart | Max share of regions in transition at once while balancing. Lower it (for example `0.1`) to limit how much moves at once on busy clusters ⚠️ VERIFY |
| `hbase.master.balancer.decision.buffer.enabled` | `false` | boolean / Master restart | Record balancer decisions; read them with `get_balancer_decisions` |

```ruby
balance_switch true        # returns the previous state
balancer                   # run once now; returns true if it ran
balancer_enabled
get_balancer_decisions     # needs the decision buffer enabled
# Region normalizer: merges small regions and splits large ones
normalizer_switch true
alter '<ns>:<table>', {NORMALIZATION_ENABLED => 'true'}
normalize
```

Turn the balancer **off** during big maintenance (bulk moves, upgrades, HBCK2 repairs), and turn it back on afterwards. Forgetting to turn it back on is a common cause of slow skew (N.16).

### G.7 Multi-region and multi-datacenter

HBase has no single cluster that stretches across regions. ZooKeeper and HDFS latency make a stretched cluster a bad idea. The standard pattern is **one cluster per region, linked by replication**:

- **Active / passive:** async or serial replication to a DR cluster. Clients switch on failure (DNS or config). RPO is the replication lag.
- **Active / active:** cyclic replication, with each region writing its own key ranges (for example, a region prefix in the row key) to avoid conflicts. Conflicting writes to the same cell resolve by timestamp, which can silently drop data.
- **Sync replication (2.1+):** active / standby with RPO 0, at the cost of cross-region write latency on every write.
- **Bigtable replication** (Managed-service only): multi-cluster routing with app profiles; eventual consistency across clusters.
- **HDInsight** (Managed-service only): HBase replication between two HDInsight clusters, set up with Microsoft's script actions ⚠️ VERIFY.

### G.8 Backup and restore options

| Method | Consistency | Impact | Label | Command |
|---|---|---|---|---|
| **Snapshot** | Per-table consistent, at the snapshot time (flush type) | Very low: metadata plus links to HFiles; no data copy | built-in | `snapshot '<table>', '<snap>'` |
| **ExportSnapshot** | Copy of a snapshot to another filesystem or cluster | MapReduce job; throttle with `-bandwidth` | built-in | `hbase org.apache.hadoop.hbase.snapshot.ExportSnapshot ...` |
| **Backup tool** (`hbase backup`) | Full plus incremental (WAL-based) backup sets | MapReduce; incremental reads WALs | built-in in 3.0 ⚠️ VERIFY for 2.x availability; `hbase.backup.enable` default `false` | `hbase backup create full <path> -t <t1>,<t2>` |
| **Export / Import** | Not a point-in-time copy (rows are read over time) | Full scan through RegionServers | built-in | `hbase org.apache.hadoop.hbase.mapreduce.Export ...` |
| **CopyTable** | Same as Export | Full scan; can target a remote cluster | built-in | `hbase org.apache.hadoop.hbase.mapreduce.CopyTable ...` |
| **Replication to a DR cluster** | Lags by seconds | WAL shipping | built-in | G.4 |
| **HDFS snapshots / distcp of the root dir** | Unsafe unless HBase is stopped or the table is disabled | — | requires external infra | Avoid; use HBase snapshots |
| **EMR snapshots to S3** | Same as snapshots | — | Managed-service only | EMR console or `hbase snapshot export` to S3 |
| **Bigtable backups** | Table-level managed backups | — | Managed-service only | `gcloud bigtable backups create` |

```bash
# Snapshot and export to another cluster or to object storage
hbase shell -n <<'HB'
snapshot '<ns>:<table>', '<table>-2026-12-17'
list_snapshots
HB

hbase org.apache.hadoop.hbase.snapshot.ExportSnapshot \
  -snapshot <table>-2026-12-17 \
  -copy-to hdfs://<dr-namenode>:8020/hbase \
  -mappers 16 -bandwidth 100        # bandwidth is in MB/s

# Restore: clone into a NEW table (safe), or restore in place (table must be disabled)
hbase shell -n <<'HB'
clone_snapshot '<table>-2026-12-17', '<ns>:<table>_restored'
HB
```

```bash
# Backup tool (3.0; needs hbase.backup.enable=true plus the cleaner/procedure classes in the book)
hbase backup create full hdfs://<backup-nn>:8020/backups -t <ns>:<t1>,<ns>:<t2> -w 3
hbase backup create incremental hdfs://<backup-nn>:8020/backups -t <ns>:<t1>
hbase backup history
hbase backup restore hdfs://<backup-nn>:8020/backups <backup_id> -t <ns>:<t1> -m <ns>:<t1>_restored
```

> ⚠️ Danger: `restore_snapshot` replaces the live table's contents with the snapshot. Rows written after the snapshot are lost. HBase takes a failsafe snapshot first (`hbase.snapshot.restore.take.failsafe.snapshot`, default `true`), but prefer `clone_snapshot` into a new table, check it, then switch.

**Snapshot TTL.** `hbase.master.snapshot.ttl` is `0` (never expire) by default. The cleaner chore runs every `hbase.master.cleaner.snapshot.interval` (`1800000` ms). Set a TTL per snapshot with `snapshot '<t>', '<snap>', {TTL => 604800}` (seconds), so old snapshots do not pin HFiles forever (H.8).

### G.9 Point-in-time recovery

HBase has **no built-in continuous PITR** in 2.x. What you can do:

| Approach | Granularity | Label |
|---|---|---|
| Snapshots on a schedule | The snapshot interval (for example hourly) | built-in |
| Backup tool full + incremental | The incremental interval | built-in (3.0) |
| `KEEP_DELETED_CELLS => true` + `VERSIONS` + time-range reads | Recover overwritten or deleted cells within TTL by reading `TIMERANGE` before the change | built-in (costs storage) |
| Export with a time range (`Export <table> <dir> <versions> <starttime> <endtime>`) | Rebuild data written in a window | built-in |
| Continuous backup to a standby via replication, plus snapshots on the standby | Seconds (replication lag) | built-in + second cluster |
| Bigtable / managed PITR features | Per the service | Managed-service only ⚠️ VERIFY |

Continuous backup and WAL-based PITR for the backup tool were in progress upstream at the time of writing ⚠️ VERIFY status for 3.x releases.

### G.10 Disaster recovery

**Runbook outline (region or cluster loss):**

1. Declare the incident. Freeze schema changes and big jobs.
2. Check DR cluster health: `hbase hbck` report, `status 'detailed'`, Master UI dead servers and RIT.
3. Check replication lag at the time of loss (`status 'replication'` metrics `ageOfLastShippedOp`, `sizeOfLogQueue`) to estimate lost writes.
4. Switch clients: update `hbase.zookeeper.quorum` (or the connection registry endpoints in 3.0) in client config, or flip DNS.
5. If the DR cluster had peers disabled, turn writes on and set up reverse replication once the old site returns.
6. Afterwards: re-seed the old primary with snapshots + ExportSnapshot, check with `VerifyReplication`, then fail back in a planned window.

**Typical RPO / RTO.** These are achievable ranges with good operations, **not guarantees**. Measure yours with drills.

| Pattern | Typical RPO | Typical RTO | Label |
|---|---|---|---|
| Single cluster, HDFS 3x replication, RS failure | 0 (WAL is synced to HDFS before the ack) | 1–3 min for affected regions | built-in |
| Single cluster + region replicas, RS failure | 0 | Near zero for timeline reads; writes wait for recovery | built-in |
| Master failure with a standby Master | 0 | Tens of seconds (data path keeps working; admin ops wait) | built-in |
| Async replication to a DR cluster | Seconds to minutes (replication lag) | Minutes (client switch) | built-in (requires external infra) |
| Sync replication to a standby cluster | 0 for acknowledged writes | Minutes (state transition + client switch) | built-in (2.1+) |
| Daily snapshots exported off-cluster | Up to 24 h | Hours (proportional to data size) | built-in |
| Backup tool full weekly + incremental hourly | Up to 1 h | Hours | built-in (3.0) |
| EMR on S3, cluster terminated or lost | 0 for flushed data; unflushed MemStore and WAL on the lost cluster may be lost unless EMR WAL is used ⚠️ VERIFY | Tens of minutes (start a new cluster on the same S3 root) | Managed-service only |
| Bigtable multi-cluster replication | Seconds | Seconds to minutes (automatic with multi-cluster routing) | Managed-service only |

**Official docs:** [Region replicas (timeline consistency)](https://hbase.apache.org/book.html#arch.timelineconsistent.reads) · [Cluster replication](https://hbase.apache.org/book.html#_cluster_replication) · [Serial replication](https://hbase.apache.org/book.html#_serial_replication) · [Synchronous replication](https://hbase.apache.org/book.html#syncreplication) · [Snapshots](https://hbase.apache.org/book.html#ops.snapshots) · [Backup and restore](https://hbase.apache.org/book.html#backuprestore) · [Load balancer](https://hbase.apache.org/book.html#master.processes.loadbalancer) · [Amazon EMR — HBase on S3 and read replicas](https://docs.aws.amazon.com/emr/latest/ReleaseGuide/emr-hbase-s3.html) · [Bigtable replication](https://cloud.google.com/bigtable/docs/replication-overview)

---

## H. Resource Utilization & Cost Optimization

The aim: block cache holds the hot blocks, every handler does useful work, storage holds only data someone will read, and nothing runs (or is billed) when no one needs it. In HBase the biggest costs are usually **RegionServer memory**, **storage replicated 3x on HDFS**, and **compaction I/O**.

### H.1 Detect over-provisioned resources

Thresholds are **investigation triggers**, not rules. Look at 2–4 weeks of data, including peaks and batch windows.

| Signal | Metric / where | Investigate when | What it may mean |
|---|---|---|---|
| CPU mostly idle | Host CPU; RS `/jmx` `ProcessCpuLoad` (JVM) | Peak under ~30% for weeks | Fewer or smaller RegionServers |
| Block cache much bigger than the working set | `blockCacheSize` vs `blockCacheFreeSize`; hit ratio stays high with a smaller cache in tests | Free cache above ~40% at peak | Smaller BucketCache or fewer nodes |
| Few regions per server | Master UI region count per RS | Well under ~20 regions per RS with low load | Too many servers for the data |
| Handlers idle | IPC `numActiveHandler` vs `hbase.regionserver.handler.count` | Active handlers under ~10% of the pool at peak | Smaller handler pool, smaller nodes |
| Low request rate per server | `totalRequestCount` rate per RS | Very uneven or very low compared to similar clusters | Consolidate tables onto fewer RS (rsgroups) |
| Disk mostly empty | HDFS `dfsadmin -report` used % | Under ~40% used with flat growth | Smaller disks or fewer DataNodes |
| Region replicas nobody reads | Replica read counts; `isStale()` reads in the app | Replicas exist but timeline reads are rare | Drop `REGION_REPLICATION` to 1 |

### H.2 Detect under-provisioned resources

| Signal | Metric / where | Investigate when | What it may mean |
|---|---|---|---|
| Call queue filling | IPC `queueSize`, `numCallsInGeneralQueue`, `exceptions.CallQueueTooBigException` | Queue rarely empty at peak; any `CallQueueTooBigException` | Too few handlers, slow disks, or hotspot (N.1, N.16) |
| Low cache hit ratio | `blockCacheExpressHitPercent` | Under ~80–90% on a read-heavy table | Cache too small for the working set (N.8) |
| Writes blocked | `updatesBlockedTime` rising; log lines "Blocking updates" | Any sustained blocking | MemStore or compaction can't keep up (N.15) |
| Compaction backlog | `compactionQueueLength` | Growing over hours | Not enough compaction threads, throughput limit too low, or slow disks |
| Flush backlog | `flushQueueLength` | Stays above 0 for minutes | Slow HDFS writes, too many regions (N.17) |
| Many store files | `storeFileCount` per region | Near `hbase.hstore.blockingStoreFiles` (16) | Compaction behind (N.15) |
| GC pauses | `JvmPauseMonitor` log lines; `GcTimeMillis` | Pauses over ~1 s; any pause near the ZK session timeout | Heap too big or too small, or GC not tuned (N.14) |
| Low data locality | `percentFilesLocal` | Under ~70–80% after a major compaction window | Region moves without compaction; use major compact or locality-aware balancing |
| Disk latency | `iostat -x` `await`, `%util` | `%util` near 100% for long periods | Disk-bound; compaction and flush compete with reads (N.4) |

### H.3 Right-sizing step by step

1. **Measure the working set.** Data read per day, hot key range, block cache hit ratio, and the size of hot tables (`hdfs dfs -du -h /hbase/data/<ns>`).
2. **Size memory.** Heap 16–31 GB for the MemStore and L1 cache; off-heap BucketCache sized to the hot data (E.2). Keep MemStore + L1 under 80% of heap.
3. **Size regions per server.** Aim for tens to low hundreds of regions per RS, each a few GB to 10–20 GB ⚠️ VERIFY for your write rate. Total MemStore needed ≈ active regions × families × flush size; that must fit under the global MemStore limit.
4. **Size disks.** Logical data × compression ratio × HDFS replication (3) × compaction headroom (temporary space during major compaction, about the size of the largest region set being compacted) + snapshots + `archive/` + `oldWALs/`.
5. **Size handlers** to what the disks and CPUs can serve (D.9), not "as many as possible".
6. **Load test** with production-shaped keys (YCSB or `hbase pe`, F.12), then cut one size step and test again.
7. **Watch for 2–4 weeks**, then repeat. Right-sizing is ongoing.

### H.4 Idle resources

| Situation | Action | Label |
|---|---|---|
| Dev / test clusters idle at night | Stop the cluster (`stop-hbase.sh`) and the VMs; HDFS data stays | built-in |
| EMR cluster on S3 used only part of the day | Shut down cleanly and start again on the same S3 root later. Before termination: `disable_all_tables.sh` (EMR script), or at least `flush` every table and `flush 'hbase:meta'`, so nothing is lost from MemStore | Managed-service only (Amazon EMR) |
| EMR auto-termination | Set an idle timeout for dev clusters. Make sure your shutdown steps (above) run first, or you can lose unflushed writes | Managed-service only |
| Tables nobody reads | Find them (read request counts at 0 for weeks), snapshot + export them, then drop | built-in |
| Old snapshots | Set snapshot TTL (G.8) or delete them; they pin HFiles in `archive/` | built-in |
| Disabled replication peers | `remove_peer` if abandoned; they keep WALs alive forever (N.7) | built-in |
| HDInsight cluster | HDInsight bills while the cluster exists. With Accelerated Writes or storage on ADLS/Blob, you can delete and recreate the cluster on the same storage ⚠️ VERIFY procedure | Managed-service only |

### H.5 Autoscaling

| Option | Fit for HBase | Label |
|---|---|---|
| Manual add/remove of RegionServers | Good. Add servers, let the balancer move regions. To remove: `decommission_regionservers` or `graceful_stop.sh`, then stop | built-in |
| EMR managed scaling | **Not recommended for HBase** core nodes. Scaling in moves regions and can lose locality or trigger recovery. AWS guidance is to keep HBase clusters at a fixed size ⚠️ VERIFY current wording | Managed-service only |
| EMR task nodes for MapReduce/Spark jobs that read HBase | Fine to scale; they do not host regions | Managed-service only |
| Bigtable autoscaling | Native to the service, based on CPU and storage targets | Managed-service only |
| Kubernetes operators (community) | Possible, but stateful RS scaling needs region moves; treat as advanced | External tool (OSS) ⚠️ VERIFY maturity |

Scale **before** the peak. Moving regions during peak load adds RIT and cache misses right when you can least afford them.

### H.6 Workload isolation

**RegionServer groups (rsgroups).** Pin tables or namespaces to a set of servers, so a batch job can't starve a latency-critical table.

```xml
<!-- 2.x with the reimplemented feature and 3.0: one switch, Master restart -->
<property><name>hbase.balancer.rsgroup.enabled</name><value>true</value></property>
```

```ruby
add_rsgroup 'online'
move_servers_rsgroup 'online', ['<rs1>:16020', '<rs2>:16020', '<rs3>:16020']
move_tables_rsgroup 'online', ['<ns>:orders', '<ns>:sessions']
# Or pin a whole namespace
alter_namespace '<ns>', {METHOD => 'set', 'hbase.rsgroup.name' => 'online'}
list_rsgroups
get_rsgroup 'online'
```

Older 2.x releases used the `RSGroupAdminEndpoint` coprocessor and `RSGroupBasedLoadBalancer`. 3.0 reimplemented the feature, and the book has a migration section. Check which form your version uses ⚠️ VERIFY exact 2.x release that switched.

Other isolation tools:

- **Quotas** (H.7): per user, table or namespace throttles.
- **Call queue split** (D.9): `hbase.ipc.server.callqueue.read.ratio` and `scan.ratio` (both default `0`) split handlers into read, write and scan queues, so long scans can't block point gets.
- **Separate clusters** for very different SLOs (OLTP vs analytics). Snapshots + ExportSnapshot or replication feed the analytics copy.
- **Namespace limits:** `create_namespace '<ns>', {'hbase.namespace.quota.maxtables' => '20', 'hbase.namespace.quota.maxregions' => '2000'}`.

### H.7 Query cost controls

| Control | Default | Unit / scope | Use |
|---|---|---|---|
| `hbase.quota.enabled` | `false` | boolean / cluster restart | Must be `true` before any quota works |
| Request throttle | none | req/sec, req/min, ... | `set_quota TYPE => THROTTLE, USER => '<u>', LIMIT => '1000req/sec'` |
| Size throttle | none | B, K, M, G per time unit | `set_quota TYPE => THROTTLE, TABLE => '<ns>:<t>', LIMIT => '50M/sec'` |
| Read/write split throttle | none | — | `THROTTLE_TYPE => READ` or `WRITE` |
| RegionServer-wide throttle | none | — | `set_quota TYPE => THROTTLE, REGIONSERVER => 'all', LIMIT => '30000req/sec'` |
| Space quota | none | bytes | `set_quota TYPE => SPACE, TABLE => '<t>', LIMIT => '2T', POLICY => NO_INSERTS` (policies: `NO_INSERTS`, `NO_WRITES`, `NO_WRITES_COMPACTIONS`, `DISABLE`) |
| `hbase.rpc.timeout` | `60000` | ms / client | One RPC |
| `hbase.client.operation.timeout` | `1200000` | ms / client | Whole operation including retries (20 min is long for online apps; see D.6) |
| `hbase.client.scanner.timeout.period` | `60000` | ms / client + server | Scanner lease; a slow consumer gets `ScannerTimeoutException` |
| `hbase.server.scanner.max.result.size` | `104857600` | bytes / RS restart | Server cap per scan RPC response |
| `hbase.client.scanner.max.result.size` | `2097152` | bytes / client | Client batch size per scan RPC |
| `Scan.setLimit()`, `setCaching()`, `setMaxResultSize()` | — | per request | Stop scans early; avoid full table scans from apps |

```ruby
set_quota TYPE => THROTTLE, USER => 'batch_etl', THROTTLE_TYPE => READ, LIMIT => '200M/sec'
set_quota TYPE => THROTTLE, NAMESPACE => 'reporting', LIMIT => '5000req/sec'
list_quotas
list_quota_snapshots          # space quota state
set_quota TYPE => THROTTLE, USER => 'batch_etl', LIMIT => NONE    # remove
```

Throttled calls get `RpcThrottlingException`, which tells the client how long to wait. Make sure clients back off and do not just retry in a tight loop.

### H.8 Storage lifecycle

| Lever | How | Effect |
|---|---|---|
| **TTL** | `alter '<t>', {NAME => 'd', TTL => 7776000}` (seconds; 90 days) | Expired cells are dropped at compaction. Whole expired files are dropped without rewrite when all cells are expired |
| **VERSIONS** | `{NAME => 'd', VERSIONS => 1}` (default `1` in 2.x+) | Fewer old versions stored |
| **MIN_VERSIONS** | Keep N versions even after TTL | Use with TTL for "keep last value" patterns |
| **Compression** | `COMPRESSION => 'ZSTD'` or `'SNAPPY'` (F.4) | 2–5x less storage for typical text-like data; measure yours |
| **Data block encoding** | `DATA_BLOCK_ENCODING => 'ROW_INDEX_V1'` or `'FAST_DIFF'` | Smaller blocks in cache and on disk for similar keys |
| **Snapshot TTL** | `hbase.master.snapshot.ttl` (default `0`) or per-snapshot `TTL` | Old snapshots stop pinning `archive/` |
| **`archive/` and `oldWALs/` cleanup** | `hbase.master.logcleaner.ttl` (`600000` ms), HFile cleaner TTL | Check both dirs are not growing forever (N.4) |
| **Date-tiered compaction** | `hbase.hstore.engine.class` = `DefaultStoreEngine` with `DateTieredCompactionPolicy` per table ⚠️ VERIFY exact keys | Time-series data compacts by age window; old windows stop being rewritten |
| **HDFS storage policies** | `hdfs storagepolicies -setStoragePolicy -path /hbase/data/<ns>/<t> -policy COLD` and HBase `BLOCK_STORAGE_POLICY` per family | Cold families on cheap disks; WAL on SSD (`hbase.wal.storage.policy` ⚠️ VERIFY) |
| **HDFS erasure coding** | For cold tables on Hadoop 3 | About 1.5x overhead instead of 3x; slower small reads ⚠️ VERIFY HBase support for your Hadoop version |
| **MOB for large cells** | `IS_MOB => true, MOB_THRESHOLD => 102400` (F.11) | Large values skip normal compaction rewrites |
| **Move cold data out** | Export to Parquet on object storage via Spark (hbase-connectors), drop from HBase | Pay object-storage prices for history |

### H.9 Network and egress

- **Replication traffic:** cap with `set_peer_bandwidth`; enable WAL compression (`hbase.regionserver.wal.enablecompression`) to shrink shipped edits ⚠️ VERIFY effect on replication payload.
- **ExportSnapshot:** use `-bandwidth` (MB/s) and run off-peak. Cross-region copies are billed as egress in all clouds.
- **Client traffic:** use `Scan.addColumn` / `addFamily` to fetch only needed columns; filters run on the server and cut the bytes sent. Compress RPC cell blocks with `hbase.client.rpc.compressor` (a Hadoop codec class on both client and server classpath).
- **Short-circuit reads** (E.5) keep reads off the DataNode network stack.
- **Locality:** low `percentFilesLocal` means reads cross the network to remote DataNodes. Major compaction restores locality.
- **Same-AZ clients:** in the cloud, cross-AZ traffic costs money. Put heavy clients in the same AZ as most RegionServers where the HA design allows.

### H.10 Pricing model

No prices are given here. They change often; use the vendor's calculator.

| Deployment | You pay for | Biggest levers |
|---|---|---|
| Self-managed on VMs or bare metal | Servers, disks (x3 for HDFS replication), network, staff time | Right-size memory and disks; compression; TTL; fewer, bigger nodes |
| Amazon EMR with HDFS | EC2 instances + EMR per-instance charge + EBS | Instance families sized for memory; EBS type; Reserved/Savings plans |
| Amazon EMR with S3 storage mode | EC2 + EMR charge for running time; S3 storage and requests | Stop clusters when idle; smaller clusters since storage is decoupled; S3 request counts from compaction |
| Azure HDInsight HBase | Cluster nodes per hour while the cluster exists; storage (Blob/ADLS); Accelerated Writes managed disks | Delete idle clusters; size worker count; storage tier |
| Google Cloud Bigtable | Nodes (or autoscaling capacity), storage (SSD or HDD), network, backups, replication | Autoscaling targets; HDD for cold large tables; fewer clusters |
| Cloudera (CDP) | Commercial subscription + infrastructure | Licence tier and node count |

All of these labels follow the legend: EMR, HDInsight and Bigtable are **Managed-service only**; Cloudera is **External tool (commercial)**.

### H.11 Waste Hunt

- [ ] Tables with no reads or writes for 30 days: `echo "status 'detailed'" | hbase shell -n` and compare request counts over time, or check per-table metrics `readRequestCount` / `writeRequestCount` in `/jmx`.
- [ ] Snapshots older than policy: `echo "list_snapshots" | hbase shell -n` then `delete_snapshot '<snap>'` (or `delete_all_snapshot '<regex>'`).
- [ ] Growing `archive/`: `hdfs dfs -du -s -h /hbase/archive` (should shrink once snapshots and replicas stop referencing files).
- [ ] Growing `oldWALs/`: `hdfs dfs -du -s -h /hbase/oldWALs` then `echo "list_peers" | hbase shell -n` to find disabled or dead peers.
- [ ] Column families without compression: `echo "describe '<t>'" | hbase shell -n | grep -i "COMPRESSION => 'NONE'"`.
- [ ] Families keeping versions nobody reads: `describe '<t>'` and look for `VERSIONS` > 1 without a use case.
- [ ] Data with no TTL that has a retention policy: `describe '<t>'` shows `TTL => 'FOREVER'`.
- [ ] Too many small regions: Master UI table regions page, or `hbase hbck` report, then `normalizer_switch true` + `NORMALIZATION_ENABLED`.
- [ ] Unused region replicas: `describe '<t>'` shows `REGION_REPLICATION` > 1, but the app never sets `Consistency.TIMELINE`.
- [ ] Over-sized block cache: `curl -s http://<rs>:16030/jmx | grep -E '"blockCache(Size|FreeSize|ExpressHitPercent)"'`.
- [ ] Idle handlers: `curl -s http://<rs>:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC | grep numActiveHandler`.
- [ ] Idle dev/test EMR clusters: `aws emr list-clusters --active` and check auto-termination is set.
- [ ] Leftover failsafe snapshots from restores: `list_snapshots 'hbase-failsafe-.*'`.
- [ ] Leftover tables from migrations or tests: `list '.*_(old|bak|tmp|test).*'`.
- [ ] Unused quotas or rsgroups that pin servers: `list_quotas`, `list_rsgroups`.

**Official docs:** [Quotas](https://hbase.apache.org/book.html#quota) · [RegionServer grouping](https://hbase.apache.org/book.html#rsgroup) · [Space quotas](https://hbase.apache.org/book.html#hbase.quota.space) · [Snapshots](https://hbase.apache.org/book.html#ops.snapshots) · [Amazon EMR — HBase on S3](https://docs.aws.amazon.com/emr/latest/ReleaseGuide/emr-hbase-s3.html) · [Amazon EMR managed scaling](https://docs.aws.amazon.com/emr/latest/ManagementGuide/emr-managed-scaling.html) · [Bigtable pricing](https://cloud.google.com/bigtable/pricing) · [HDInsight pricing](https://azure.microsoft.com/pricing/details/hdinsight/)

---

## I. Security & Access Management

Out of the box HBase trusts every caller. `hbase.security.authentication` defaults to `simple`, and no coprocessors are loaded, so **nothing checks permissions**. A production cluster needs four layers: authentication (Kerberos), authorization (AccessController), encryption in transit (SASL or TLS), and encryption at rest.

### I.1 Authentication

| Method | Where | Label | Notes |
|---|---|---|---|
| Simple (default) | Client sends a user name; server believes it | built-in | Dev only. Anyone can claim to be `hbase` |
| Kerberos (SASL GSSAPI) | Clients, Master, RS, ZooKeeper, HDFS | Native | The standard for production self-managed clusters |
| Delegation tokens | MapReduce / Spark jobs | Native | `TokenProvider` coprocessor issues tokens so tasks don't need keytabs |
| SPNEGO | Web UIs, REST gateway | Native | `hbase.security.authentication.ui` = `kerberos` (needs Kerberos RPC auth too) |
| Thrift / REST with Kerberos + impersonation | Gateways | Native | Gateway authenticates, then acts as the end user (`hbase.thrift.support.proxyuser`, `hbase.rest.support.proxyuser`) |
| IAM / Kerberos on EMR | EMR security configuration | Managed-service only | EMR can set up a cluster KDC or use an external one |
| Entra ID + ESP | HDInsight Enterprise Security Package | Managed-service only | Domain-joined clusters with Ranger |
| Google IAM | Bigtable | Managed-service only | No Kerberos; IAM roles per project, instance or table |

**Server side (all Masters and RegionServers):**

```xml
<property><name>hbase.security.authentication</name><value>kerberos</value></property>
<property><name>hbase.security.authorization</name><value>true</value></property>
<!-- The book's examples also set hbase.rpc.engine = org.apache.hadoop.hbase.ipc.SecureRpcEngine; check whether your release still reads it ⚠️ VERIFY -->
<property><name>hbase.master.kerberos.principal</name><value>hbase/_HOST@<REALM></value></property>
<property><name>hbase.master.keytab.file</name><value>/etc/security/keytabs/hbase.service.keytab</value></property>
<property><name>hbase.regionserver.kerberos.principal</name><value>hbase/_HOST@<REALM></value></property>
<property><name>hbase.regionserver.keytab.file</name><value>/etc/security/keytabs/hbase.service.keytab</value></property>
<property><name>hbase.coprocessor.region.classes</name>
  <value>org.apache.hadoop.hbase.security.token.TokenProvider,org.apache.hadoop.hbase.security.access.AccessController</value></property>
<property><name>hbase.coprocessor.master.classes</name>
  <value>org.apache.hadoop.hbase.security.access.AccessController</value></property>
<property><name>hbase.coprocessor.regionserver.classes</name>
  <value>org.apache.hadoop.hbase.security.access.AccessController</value></property>
```

**Client side:**

```xml
<property><name>hbase.security.authentication</name><value>kerberos</value></property>
```

```bash
kinit -kt /etc/security/keytabs/<app>.keytab <app>/<host>@<REALM>
hbase shell
```

ZooKeeper must also be secured (SASL with a JAAS file), or anyone can change `/hbase` znodes. Set `hbase.zookeeper.client.keytab.file` / principal, and ZooKeeper ACLs are then applied to HBase znodes automatically ⚠️ VERIFY property names for your version.

> ⚠️ Danger: Switching a live cluster from `simple` to `kerberos` is a full-cluster restart with every client changed at the same time. Plan it as a maintenance window, and test in staging first.

### I.2 Authorization (ACLs)

The `AccessController` coprocessor stores grants in the `hbase:acl` table. Permissions:

| Letter | Name | Allows |
|---|---|---|
| R | Read | Get, Scan, Exists |
| W | Write | Put, Delete, Append, Increment |
| X | Execute | Run coprocessor endpoints |
| C | Create | Create, alter, drop tables in the scope |
| A | Admin | Balance, assign, split, flush, compact, grant in the scope |

Scopes go from widest to narrowest: **global → namespace → table → column family → column qualifier → cell**.

```ruby
# Global admin (use sparingly)
grant 'ops_admin', 'RWXCA'
# Namespace owner for an app team
grant '@app_team', 'RWC', '@<ns>'
# Read-only analysts on one table
grant '@analysts', 'R', '<ns>:orders'
# Write-only ingest on one family
grant 'ingest_svc', 'W', '<ns>:events', 'raw'
# Show grants
user_permission '<ns>:orders'
user_permission '@<ns>'
# Remove
revoke 'ingest_svc', '<ns>:events', 'raw'
```

`@name` as a user means a group; `@ns` as a scope means a namespace.

| Parameter | Default | Unit / scope | Notes |
|---|---|---|---|
| `hbase.security.authorization` | `false` (since 2.0) | boolean / restart | Must be `true` with AccessController |
| `hbase.superuser` | none | comma list of users and `@groups` / restart | The user running the HBase daemons is always a superuser |
| `hbase.security.exec.permission.checks` | `false` | boolean / restart | Turn on to require X for endpoint calls |
| `hbase.security.access.early_out` | `true` | boolean / restart | Table-level grant short-circuits cell checks. Set `false` when you use cell ACLs (also needs `hfile.format.version` >= 3) |

**Cell ACLs** set permissions per mutation, for multi-tenant data in one table:

```java
Put p = new Put(row);
p.addColumn(CF, Q, value);
p.setACL("partner_a", new Permission(Permission.Action.READ));
table.put(p);
```

Cell ACLs cost extra storage and CPU per cell. Prefer table or family grants and use cell ACLs only where needed.

**Least-privilege example for one application:**

```ruby
create_namespace 'shop'
grant '@shop_owners', 'RWXCA', '@shop'      # team admins for their namespace
grant 'shop_api', 'RW', 'shop:orders'       # service account: data only
grant 'shop_api', 'RW', 'shop:sessions'
grant '@shop_readers', 'R', '@shop'         # analysts, read only
# No global grants; ops_admin is in hbase.superuser and uses a separate keytab
```

### I.3 Visibility labels (row-level / cell-level masking)

Visibility labels attach a boolean expression to each cell. Only users whose authorizations satisfy the expression see the cell. Cells you can't see are simply missing from your result, which is how HBase does masking.

```xml
<property><name>hbase.coprocessor.region.classes</name>
  <value>...,org.apache.hadoop.hbase.security.visibility.VisibilityController</value></property>
<property><name>hbase.coprocessor.master.classes</name>
  <value>...,org.apache.hadoop.hbase.security.visibility.VisibilityController</value></property>
<!-- Labels are stored in cell tags; HFile v3 is the default in 2.x+ -->
```

```ruby
add_labels ['PII', 'FINANCE', 'PUBLIC']
set_auths 'support_team', ['PUBLIC']
set_auths 'fraud_svc', ['PII', 'FINANCE', 'PUBLIC']
get_auths 'fraud_svc'
list_labels
# Write with a label expression
put 'shop:customers', 'c1', 'p:ssn', '123-45-6789', {VISIBILITY => 'PII & FINANCE'}
# Read with your authorizations
scan 'shop:customers', {AUTHORIZATIONS => ['PUBLIC']}
clear_auths 'support_team', ['PUBLIC']
```

Replication of label-tagged cells needs the tag-aware codec on both clusters; `hbase.replication.rpc.codec` is `KeyValueCodecWithTags` by default (G.4).

### I.4 Encryption in transit

**Option 1: SASL quality of protection (Kerberos clusters).**

| Parameter | Default | Values | Scope |
|---|---|---|---|
| `hbase.rpc.protection` | `authentication` | `authentication` (auth only), `integrity` (auth + checksums), `privacy` (auth + encryption) | Server and client; must match. Restart |

`privacy` encrypts all RPC payloads with SASL. It costs CPU and is slower than TLS on modern hardware ⚠️ VERIFY.

**Option 2: TLS on the Netty RPC (2.6.0+ and 3.0).**

```xml
<!-- Master and RegionServers -->
<property><name>hbase.server.netty.tls.enabled</name><value>true</value></property>
<property><name>hbase.rpc.tls.keystore.location</name><value>/etc/hbase/tls/keystore.jks</value></property>
<property><name>hbase.rpc.tls.keystore.password</name><value><keystore-password></value></property>
<property><name>hbase.rpc.tls.keystore.type</name><value>JKS</value></property>
<property><name>hbase.rpc.tls.truststore.location</name><value>/etc/hbase/tls/truststore.jks</value></property>
<property><name>hbase.rpc.tls.truststore.password</name><value><truststore-password></value></property>
<!-- Accept TLS and plaintext during a rolling enablement; set back to false afterwards -->
<property><name>hbase.server.netty.tls.supportplaintext</name><value>true</value></property>
<!-- Clients (and servers, since RS talk to Master as clients) -->
<property><name>hbase.client.netty.tls.enabled</name><value>true</value></property>
```

Rolling enablement order: (1) servers with `tls.enabled=true` + `supportplaintext=true`, rolling restart; (2) switch all clients to TLS; (3) set `supportplaintext=false`, rolling restart. Certificate reload without restart and mTLS (`hbase.server.netty.tls.client.auth` ⚠️ VERIFY property name) are described in the book's TLS section.

Other channels to encrypt:

| Channel | How |
|---|---|
| Web UIs (16010, 16030) | `hbase.ssl.enabled` = `true` plus the Hadoop SSL config file; the port stays the same |
| REST gateway | `hbase.rest.ssl.enabled` = `true` + `hbase.rest.ssl.keystore.store` |
| Thrift gateway | `hbase.thrift.ssl.enabled` = `true` (HTTP mode) |
| ZooKeeper | ZooKeeper 3.5+ TLS (`zookeeper.client.secure`, client cnxn socket = Netty) ⚠️ VERIFY HBase support |
| HDFS data transfer | `dfs.encrypt.data.transfer` = `true` and `hadoop.rpc.protection` = `privacy` |
| Replication | Uses the normal RPC path, so it follows the source cluster's RPC/TLS settings |

### I.5 Encryption at rest

| Layer | How | Label |
|---|---|---|
| HBase transparent encryption (per column family) | `ENCRYPTION => 'AES'`; HFiles and WAL encrypted with data keys wrapped by a master key | Native |
| HDFS encryption zones | Put `/hbase` in an encryption zone with Hadoop KMS | built-in (Hadoop) |
| Disk / volume encryption | LUKS, EBS encryption, Azure disk encryption | requires external infra |
| Amazon S3 (EMR S3 mode) | SSE-S3 or SSE-KMS via EMR security configuration | Managed-service only |
| Bigtable | Encrypted by default; CMEK optional | Managed-service only |

**HBase transparent encryption:**

```bash
# Create the master key in a Java keystore on every Master and RS host
keytool -keystore /etc/hbase/conf/hbase.jks -storetype jceks -storepass <store-password> \
  -genseckey -keyalg AES -keysize 128 -alias <hbase-user>
chmod 600 /etc/hbase/conf/hbase.jks
```

```xml
<property><name>hbase.crypto.keyprovider</name><value>org.apache.hadoop.hbase.io.crypto.KeyStoreKeyProvider</value></property>
<property><name>hbase.crypto.keyprovider.parameters</name><value>jceks:///etc/hbase/conf/hbase.jks?password=<store-password></value></property>
<property><name>hbase.crypto.master.key.name</name><value><hbase-user></value></property>
<!-- HFile v3 is needed (default in 2.x+) -->
<!-- WAL encryption. From 2.6.0 this one switch is enough; the old hlog.reader.impl / hlog.writer.impl settings were removed -->
<property><name>hbase.regionserver.wal.encryption</name><value>true</value></property>
```

```ruby
create 'shop:customers', {NAME => 'p', ENCRYPTION => 'AES'}
alter 'shop:customers', {NAME => 'p', ENCRYPTION => 'AES'}
major_compact 'shop:customers'      # rewrite existing files encrypted
```

**Master key rotation:** add the new key, set `hbase.crypto.master.key.name` to it and `hbase.crypto.master.alternate.key.name` to the old one, rolling restart, then major compact the encrypted families so every data key is re-wrapped. The default key hash is MD5; FIPS clusters can choose another algorithm (HBASE-25181) ⚠️ VERIFY property name.

> ⚠️ Danger: If you lose the master key, every encrypted HFile and WAL is unreadable. Back up the keystore separately from the data, and test a restore on a different cluster.

### I.6 Secret management

- **Never put passwords in plain `hbase-site.xml`** where you can avoid it. Use the Hadoop credential provider:
  ```bash
  hadoop credential create hbase.rpc.tls.keystore.password -provider jceks://file/etc/hbase/conf/creds.jceks
  ```
  ```xml
  <property><name>hadoop.security.credential.provider.path</name><value>jceks://file/etc/hbase/conf/creds.jceks</value></property>
  ```
  ⚠️ VERIFY which HBase properties are resolved through `Configuration.getPassword()`.
- Keytabs: `chmod 400`, owned by the service user, one per service per host.
- On EMR, use security configurations with keys in AWS KMS and certificates in S3 / Secrets Manager (Managed-service only). On HDInsight, use Key Vault (Managed-service only).
- Rotate keytabs and TLS certificates on a schedule (K.6).

### I.7 Network restrictions

| Port | Default | Who needs it |
|---|---|---|
| Master RPC | 16000 | Clients (for admin), RegionServers |
| Master Web UI | 16010 | Operators only |
| RegionServer RPC | 16020 | All clients, other RS, Master |
| RegionServer Web UI | 16030 | Operators, metrics scrapers |
| ZooKeeper | 2181 | HBase daemons; clients only when using the ZK connection registry (2.x default) |
| REST | 8080 | REST clients |
| Thrift | 9090 | Thrift clients |
| HDFS NameNode / DataNodes | 8020 / 9866 (Hadoop 3) | HBase daemons only |

- Put the cluster in a private network; clients reach it through a security group or firewall allowing only 16020 (+16000, +2181 when needed).
- Web UIs expose `/logLevel`, `/dump`, `/jmx` and `/prof`; never expose them to the internet. Use SPNEGO and limit the admin pages with `hbase.security.authentication.spnego.admin.users` / `.admin.groups`.
- With `RpcConnectionRegistry` (default in 3.0, optional in 2.5+) clients no longer need ZooKeeper access, so you can close 2181 to clients.

### I.8 Audit logging

HBase writes access decisions from AccessController to the `SecurityLogger` logger names ⚠️ VERIFY exact logger names in your `log4j2.properties` (for example `SecurityLogger.org.apache.hadoop.hbase.security.access.AccessController`). Turn them on at `TRACE` to record allowed and denied calls, and send them to a separate file:

```properties
# log4j2.properties (2.5+ / 3.0 use log4j2); appender names vary by distribution
logger.SecurityLogger.name = SecurityLogger
logger.SecurityLogger.level = INFO
logger.SecurityLogger.additivity = false
logger.SecurityLogger.appenderRef.RFAS.ref = RFAS
```

For central audit with policy management, use **Apache Ranger** with its HBase plugin (External tool (OSS)), which is standard in Cloudera (commercial) and HDInsight ESP (Managed-service only). On Bigtable, use Cloud Audit Logs (Managed-service only).

### I.9 Backup security

- Snapshots and exports copy HFiles as they are. HBase-encrypted families stay encrypted, so the **master key must travel with the backup** (kept separately).
- ExportSnapshot to S3/ADLS/GCS: use bucket encryption (SSE-KMS etc.) and private buckets.
- Restrict who can run `snapshot`, `clone_snapshot`, `restore_snapshot`: these need Admin (A) at global or table scope.
- `clone_snapshot` to a new table copies data but **ACLs are only restored if you ask** (`RESTORE_ACL => true`) ⚠️ VERIFY option name.

### I.10 Security hardening checklist (short)

1. Kerberos on, `hbase.security.authorization=true`, AccessController on Master, RS and region.
2. `hbase.superuser` lists only the ops group.
3. No global grants for applications; namespace or table scopes only.
4. TLS (2.6+) or `hbase.rpc.protection=privacy`; HDFS data transfer encryption.
5. Encryption at rest (HBase CF or HDFS zones or disk).
6. ZooKeeper SASL; close 2181 to clients when using `RpcConnectionRegistry`.
7. Web UIs behind SPNEGO and private network.
8. Audit logs shipped off the cluster.
9. Credential provider for passwords; keytabs `chmod 400`.

**Official docs:** [Securing Apache HBase](https://hbase.apache.org/book.html#security) · [Secure client access](https://hbase.apache.org/book.html#hbase.secure.configuration) · [Access control](https://hbase.apache.org/book.html#hbase.accesscontrol.configuration) · [Visibility labels](https://hbase.apache.org/book.html#hbase.visibility.labels) · [Transparent encryption](https://hbase.apache.org/book.html#hbase.encryption.server) · [TLS](https://hbase.apache.org/book.html#hbase.tls) · [EMR security configurations](https://docs.aws.amazon.com/emr/latest/ManagementGuide/emr-security-configurations.html)

---

## J. Monitoring & Observability

Every Master and RegionServer exposes its metrics over HTTP at three servlets: `/jmx` (JSON), `/metrics` and `/prometheus` (Prometheus text format). They are controlled by `hbase.http.metrics.servlets` (default `jmx,metrics,prometheus`). Master serves them on 16010 and RegionServers on 16030. Scrape them every 15–60 s.

### J.1 Key metrics

Thresholds are **investigation triggers**. Set a baseline from 2–4 weeks of normal traffic first.

**RPC / connections (RegionServer `sub=IPC`)**

| Metric | Meaning | Alert when |
|---|---|---|
| `numOpenConnections` | Open client connections | Sudden jump (leak, N.9) or well above the baseline |
| `numActiveHandler` | Handlers busy now | Near `hbase.regionserver.handler.count` for minutes |
| `queueSize` | Bytes of calls waiting | Rising for more than a few minutes |
| `numCallsInGeneralQueue`, `numCallsInReplicationQueue`, `numCallsInPriorityQueue` | Calls waiting per queue | Priority queue not empty (meta/admin work is waiting) |
| `exceptions.CallQueueTooBigException` | Calls rejected because the queue was full | Any increase |
| `exceptions.RegionTooBusyException` | Writes rejected by a busy region | Any sustained increase (N.15) |
| `exceptions.multiResponseTooLarge` | Batches too large | Increase; fix client batch sizes |
| `ProcessCallTime_99th_percentile`, `QueueCallTime_99th_percentile` | Time running vs waiting | Queue time larger than process time: too few handlers or a hotspot |

**RegionServer server (`sub=Server`)**

| Metric | Meaning | Alert when |
|---|---|---|
| `Get_99th_percentile`, `Mutate_99th_percentile`, `ScanTime_99th_percentile` | Operation latency (ms) | Above SLO for 5+ min |
| `blockCacheExpressHitPercent` | Cache hit % for reads that use the cache | Below the baseline by 10+ points |
| `blockCacheEvictionCount` | Evictions | Steep rise with a falling hit ratio (N.8) |
| `memStoreSize` | Total MemStore bytes | Near the global MemStore limit |
| `updatesBlockedTime` | Time writes were blocked | Any increase (N.15) |
| `flushQueueLength` | Flushes waiting | Above 0 for minutes |
| `compactionQueueLength` | Compactions waiting | Growing for hours |
| `storeFileCount`, `maxStoreFileAge` ⚠️ VERIFY name | Files per server | Store files per store near `hbase.hstore.blockingStoreFiles` (16) |
| `regionCount` | Regions on this RS | Much more than other servers, or above your sizing limit (N.17) |
| `percentFilesLocal` | % of file data on the local DataNode (0–100) | Below ~70–80% after compactions |
| `slowGetCount`, `slowPutCount` ⚠️ VERIFY names | Calls over the slow threshold | Rising |
| `totalRequestCount` | Requests | Large imbalance between servers (hotspot, N.16) |

**Master (`sub=AssignmentManager`, `sub=Server`, `sub=Balancer`)**

| Metric | Meaning | Alert when |
|---|---|---|
| `numRegionServers`, `numDeadRegionServers` | Live / dead servers | Any dead RS |
| `ritCount` | Regions in transition | Above 0 for more than a few minutes |
| `ritCountOverThreshold` | RIT longer than the threshold (default 60 s) | Any (N.13) |
| `ritOldestAge` | Age of the oldest RIT (ms) | Over a few minutes |
| `averageLoad` | Average regions per RS | Track for sizing |
| `BalancerCluster_*` / balancer decisions | What the balancer did | Balancer not running for long periods |

**Replication (source side, `sub=Replication`)**

| Metric | Meaning | Alert when |
|---|---|---|
| `source.ageOfLastShippedOp` | Lag in ms | Above your RPO (N.7) |
| `source.sizeOfLogQueue` | WAL files waiting to ship | Growing |
| `source.shippedBytes`, `source.failedBatches` ⚠️ VERIFY names | Throughput and errors | Failed batches rising |

**JVM and host**

| Metric | Source | Alert when |
|---|---|---|
| GC pause time | `JvmPauseMonitor` log lines ("Detected pause in JVM or host machine"); `GcTimeMillis` | Any pause above ~1 s; any pause near `zookeeper.session.timeout` (90000 ms) (N.14) |
| Heap used after GC | `MemHeapUsedM` | Stays above ~80% |
| Disk `%util`, `await` | `iostat -x` / node exporter | Busy near 100% for long periods |
| HDFS | NameNode / DataNode metrics, `hdfs dfsadmin -report` | DataNodes dead, low space, slow syncs |
| ZooKeeper | `mntr` four-letter word or ZK metrics | Latency high, outstanding requests growing |

### J.2 Slow query and large response logging

| Parameter | Default | Unit / scope | Meaning |
|---|---|---|---|
| `hbase.ipc.warn.response.time` | `10000` (`-1` disables) | ms / RS | Calls slower than this are "slow" |
| `hbase.ipc.warn.response.size` | `104857600` (100 MB; `-1` disables) | bytes / RS | Responses larger than this are "large" |
| `hbase.regionserver.slowlog.ringbuffer.size` | `256` | entries / RS restart | In-memory slow log size per RS |
| `hbase.regionserver.slowlog.buffer.enabled` | `false` | boolean / RS | Turn on the in-memory ring buffer |
| `hbase.regionserver.slowlog.systable.enabled` | `false` | boolean / RS | Also store slow logs in `hbase:slowlog` for history |

```ruby
get_slowlog_responses '*', {'LIMIT' => 50}
get_slowlog_responses '*', {'TABLE_NAME' => '<ns>:orders', 'LIMIT' => 20}
get_largelog_responses '*', {'LIMIT' => 20}
clear_slowlog_responses
```

Without the ring buffer, slow calls are still written as `(responseTooSlow)` / `(responseTooLarge)` warnings in the RegionServer log.

### J.3 Built-in debug endpoints

| Endpoint | Port | What it shows |
|---|---|---|
| `/jmx`, `/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server` | 16010 / 16030 | All metrics as JSON, filterable |
| `/prometheus` | 16010 / 16030 | Metrics in Prometheus format |
| `/dump` | 16010 / 16030 | Thread dump, config, recent tasks |
| `/stacks` | 16010 / 16030 | Thread stacks |
| `/logLevel` | 16010 / 16030 | Read or change a logger level at runtime |
| `/conf` | 16010 / 16030 | Effective configuration |
| `/prof` | 16010 / 16030 | async-profiler flame graphs (needs `ASYNC_PROFILER_HOME`) |
| `/rits.jsp` ⚠️ VERIFY path | 16010 | Regions in transition |
| Master UI "Procedures & Locks" | 16010 | Stuck procedures (N.13) |

```bash
curl -s "http://<rs>:16030/prof?duration=60&output=tree" > cpu-profile.html
curl -s "http://<rs>:16030/prof?event=alloc" > alloc.svg
hbase org.apache.hadoop.hbase.http.log.LogLevel -setlevel <rs>:16030 org.apache.hadoop.hbase.regionserver DEBUG ⚠️ VERIFY class path in 3.0
```

### J.4 Tracing

HBase replaced HTrace (retired) with **OpenTelemetry** (HBASE-22120). Tracing covers the async client, RPC, region read/write/scan and the WAL. The code uses the OpenTelemetry API, but you **must attach the OpenTelemetry Java agent** to export traces. The book marks this as shipping in 3.0.0; what is in 2.5/2.6 ⚠️ VERIFY.

```bash
# hbase-env.sh (example; check the book's Tracing section for the exact variables)
export HBASE_TRACE_OPTS="-javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=hbase-regionserver -Dotel.traces.exporter=otlp \
  -Dotel.exporter.otlp.endpoint=http://<collector>:4317"   # ⚠️ VERIFY variable name
```

### J.5 Monitoring integrations

| Tool | How | Label |
|---|---|---|
| Prometheus | Scrape `/prometheus`, or the Prometheus JMX exporter java agent for more control over names | External tool (OSS) |
| Grafana | Dashboards over Prometheus | External tool (OSS) |
| OpenTelemetry Collector | Receives traces from the OTel agent | External tool (OSS) |
| Datadog | HBase Master / RegionServer integrations via JMX | External tool (commercial) |
| New Relic | JMX-based HBase integration | External tool (commercial) |
| Amazon CloudWatch | EMR publishes cluster metrics; add the CloudWatch agent for JMX | Managed-service only |
| Azure Monitor | HDInsight HBase workbooks and Log Analytics | Managed-service only |
| Google Cloud Monitoring | Bigtable metrics (CPU, latency, storage, replication) and Key Visualizer for hotspots | Managed-service only |
| Cloudera Manager | Charts, health tests and alerts | External tool (commercial) |

### J.6 Dashboard: what to put on one screen

1. Request rate per RS (stacked) — shows hotspots.
2. p99 Get / Mutate / Scan latency.
3. Call queue size and active handlers per RS.
4. Block cache hit % and evictions.
5. MemStore size, `updatesBlockedTime`, flush queue.
6. Compaction queue and store files per RS.
7. Regions per RS and `ritCount` / `ritOldestAge`.
8. Replication `ageOfLastShippedOp` per peer.
9. GC pause time and heap after GC.
10. Disk `%util`, HDFS free space, `percentFilesLocal`.

### J.7 Top 15 monitoring commands

```bash
# 1. Cluster summary: live/dead servers, average load
echo "status" | hbase shell -n
# 2. Per-server detail: regions, requests, memstore, store files
echo "status 'detailed'" | hbase shell -n
# 3. Replication status per peer
echo "status 'replication'" | hbase shell -n
# 4. Slow calls across all RegionServers
echo "get_slowlog_responses '*', {'LIMIT' => 50}" | hbase shell -n
# 5. Large responses
echo "get_largelog_responses '*', {'LIMIT' => 20}" | hbase shell -n
# 6. Consistency and RIT report (read-only)
hbase hbck
# 7. Is the balancer on? Is the normalizer on?
echo -e "balancer_enabled\nnormalizer_enabled\ncatalogjanitor_enabled" | hbase shell -n
# 8. Recent balancer decisions (needs hbase.master.balancer.decision.buffer.enabled=true)
echo "get_balancer_decisions" | hbase shell -n
# 9. Canary: read one row from every region, report slow or failed regions
hbase canary -t 600000
# 10. RPC metrics from one RegionServer
curl -s "http://<rs>:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC"
# 11. Server metrics: cache, queues, store files, locality
curl -s "http://<rs>:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server" \
  | grep -E 'blockCacheExpressHitPercent|compactionQueueLength|flushQueueLength|storeFileCount|percentFilesLocal|updatesBlockedTime'
# 12. Regions in transition from the Master
curl -s "http://<master>:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=AssignmentManager"
# 13. Running and stuck procedures
echo -e "list_procedures\nlist_locks" | hbase shell -n
# 14. GC pauses in the RegionServer log
grep -E "Detected pause in JVM|JvmPauseMonitor" /var/log/hbase/hbase-*-regionserver-*.log | tail
# 15. Region size and file count for one table
echo "list_regions '<ns>:<table>'" | hbase shell -n
```

**Official docs:** [Metrics](https://hbase.apache.org/book.html#hbase_metrics) · [Most important RegionServer metrics](https://hbase.apache.org/book.html#rs_metrics) · [Slow log](https://hbase.apache.org/book.html#slow_log_responses) · [Profiler servlet](https://hbase.apache.org/book.html#profiler) · [Tracing](https://hbase.apache.org/book.html#tracing) · [Canary](https://hbase.apache.org/book.html#hbase.tools.canary) · [Bigtable monitoring](https://cloud.google.com/bigtable/docs/monitoring-instance)

---

## K. Maintenance & Administration

### K.1 Backup and restore

| Method | What it copies | Consistency | Impact on the cluster | When to use |
|---|---|---|---|---|
| **Snapshot** (`snapshot`, `clone_snapshot`, `restore_snapshot`) | HFile references plus metadata; no data copy at first | Flush-based snapshot, consistent per region (not a cross-region point in time) | Very low; a short flush per region | Before every risky change; daily backups |
| **ExportSnapshot** | Copies the snapshot files to another HDFS / S3 / ADLS / GCS path or cluster | Same as the snapshot | MapReduce job; reads HDFS directly, not through RegionServers | Off-cluster backups, migrations |
| **Backup/restore tool** (`hbase backup`) | Full and incremental (WAL-based) backups to a backup root | Full backup uses snapshots; incremental copies WALs | MapReduce/DistCp; needs `hbase.backup.enable=true` (default `false`) | Scheduled full + incremental backups without external tools |
| **Replication** | Live copy of edits to a peer cluster | Asynchronous (seconds behind) | Low CPU per edit | DR, not a backup: deletes replicate too |
| **Export / Import** | Rows as SequenceFiles, optional time range and versions | Not a point in time; reads through RegionServers | Scans the table through RS (load) | Small tables, partial copies, version-filtered copies |
| **CopyTable** | Rows to another table or cluster | Not a point in time | Scans through RS | One-off copies, renames, start/stop row ranges |
| **HashTable / SyncTable** | Compares two tables in batches and fixes only the differences | Eventually equal | Two MapReduce jobs | Re-syncing a DR copy after replication breaks |
| **VerifyReplication** | Compares source vs peer row by row | Report only | MapReduce scan | Checking replication is correct |

**Snapshot-based routine (the default choice):**

```ruby
# hbase shell
snapshot '<ns>:orders', 'orders-2026-12-17', {TTL => 604800}   # TTL in seconds (7 days)
list_snapshots 'orders-.*'
# restore in place (table must be disabled) — overwrites current data
disable '<ns>:orders'
restore_snapshot 'orders-2026-12-16'
enable '<ns>:orders'
# safer: restore into a new table and compare first
clone_snapshot 'orders-2026-12-16', '<ns>:orders_restore_check'
delete_snapshot 'orders-2026-12-01'
```

```bash
# copy a snapshot to object storage or another cluster
hbase org.apache.hadoop.hbase.snapshot.ExportSnapshot \
  -snapshot orders-2026-12-17 \
  -copy-to s3a://<backup-bucket>/hbase-backup \
  -mappers 16 -bandwidth 200          # bandwidth in MB/s per mapper

# backup tool (needs hbase.backup.enable=true plus the extra settings in the book)
hbase backup create full s3a://<backup-bucket>/hbase-br -t <ns>:orders,<ns>:customers
hbase backup create incremental s3a://<backup-bucket>/hbase-br -t <ns>:orders
hbase backup history
hbase restore s3a://<backup-bucket>/hbase-br <backup_id> -t <ns>:orders -m <ns>:orders_restored
```

> ⚠️ Danger: `restore_snapshot` replaces the table's current data. Take a fresh snapshot first and prefer `clone_snapshot` into a new table when you are not sure.

> ⚠️ Danger: replication is not a backup. A `deleteall` or `truncate` on the source reaches the peer within seconds. Keep snapshots too.

| Parameter | Default | Unit / scope | Notes |
|---|---|---|---|
| `hbase.snapshot.enabled` | `true` | boolean / cluster | Leave on |
| `hbase.master.snapshot.ttl` | `0` (never expires) | seconds / cluster default | Default TTL for new snapshots; per-snapshot `TTL` overrides |
| `hbase.master.cleaner.snapshot.interval` | `1800000` (30 min) | ms / Master | How often expired snapshots are deleted |
| `hbase.backup.enable` | `false` | boolean / cluster | Turns on the backup tool (also add its coprocessor/hfile cleaner settings per the book) |

**Restore drill (quarterly):** clone the newest snapshot into a scratch namespace, run `rowcounter` on both, compare a sample with `HashTable`, time the full restore, and write the result in the runbook. A backup you never restored is unknown.

### K.2 Compaction management

| Parameter | Default | Unit / scope | Starting point | Notes |
|---|---|---|---|---|
| `hbase.hregion.majorcompaction` | `604800000` (7 days) | ms / cluster or per table | `0` (off) on large clusters, run manually off-peak | Time-based major compaction |
| `hbase.hregion.majorcompaction.jitter` | `0.50` | fraction / cluster | Keep | Spreads major compactions across time |
| `hbase.regionserver.compaction.enabled` | `true` | boolean / RS (changed at runtime with `compaction_switch`) | Keep | Turn off briefly during incidents only |
| `hbase.hstore.compaction.ratio` / `.offpeak` | `1.2` / `5.0` | ratio / cluster or CF | Keep; set off-peak hours | Larger ratio = bigger, fewer compactions |
| `hbase.offpeak.start.hour` / `.end.hour` | `-1` (off) | hour 0–23 / cluster | e.g. `1` and `5` | Enables the off-peak ratio |
| `hbase.hstore.compaction.throughput.lower.bound` / `.higher.bound` | `52428800` / `104857600` | bytes/s / RS | Raise on fast disks | Compaction speed limit |

```ruby
major_compact '<ns>:orders'                # whole table
major_compact '<ns>:orders', 'd'           # one column family
major_compact '<encoded_region_name>'      # one region
compact '<ns>:orders'                      # minor
compaction_state '<ns>:orders'             # NONE / MINOR / MAJOR / MAJOR_AND_MINOR
compaction_switch false, ['<rs1>,16020,<startcode>']   # pause on one RS
compaction_switch true                     # resume on all
```

```bash
# cron: major compact one table per night, off-peak, one at a time
0 2 * * * echo "major_compact '<ns>:orders'" | hbase shell -n >> /var/log/hbase/mc.log 2>&1
```

> ⚠️ Danger: a cluster-wide major compaction rewrites every byte and can saturate disks and the network. Run it per table, off-peak, and watch `compactionQueueLength`.

### K.3 Health checks and repair

| Tool | What it does | Safe on production? |
|---|---|---|
| `hbase hbck` | HBCK1 in report-only mode on 2.x/3.x: shows inconsistencies | Yes (read-only). Its old `-fix*` options are disabled on 2.x+ |
| **HBCK2** (`hbase hbck -j hbase-hbck2-1.3.0.jar <command>`) | Repairs procedures, meta and region states | Yes, with care; run one command at a time |
| Master UI → HBCK Report (`/hbck.jsp`) | Last CatalogJanitor + HBCK chore findings | Yes |
| `hbase canary` | Reads a row from each region / RS; reports slow or failed | Yes |
| `hbase rowcounter <table>` | MapReduce row count | Scans; run off-peak |
| `hbase pe` (PerformanceEvaluation) / `hbase ltt` (LoadTestTool) | Synthetic load | Test clusters only |
| `hbase hfile -v -m -f <hfile>` | Inspects one HFile | Yes |
| `hbase wal <wal file>` (`WALPrettyPrinter`) | Reads WAL entries | Yes |

**HBCK2 commands you will actually use** (HBCK2 is part of `hbase-operator-tools` 1.3.0, a separate download):

```bash
HBCK2="hbase hbck -j /opt/hbase-operator-tools/hbase-hbck2-1.3.0.jar"
$HBCK2 assigns <encoded_region_name> ...        # assign stuck regions
$HBCK2 unassigns <encoded_region_name> ...
$HBCK2 bypass -o <pid>                          # release a stuck procedure (-o = override, -r = recursive)
$HBCK2 setTableState <ns>:<table> ENABLED
$HBCK2 setRegionState <encoded_region_name> CLOSED
$HBCK2 scheduleRecoveries <server_name>         # re-run ServerCrashProcedure for a dead server
$HBCK2 fixMeta                                  # repair holes/overlaps reported by CatalogJanitor
$HBCK2 addFsRegionsMissingInMeta <ns>:<table>   # ⚠️ VERIFY (documented in the HBCK2 README, not the book)
$HBCK2 reportMissingRegionsInMeta <ns>:<table>  # ⚠️ VERIFY
$HBCK2 filesystem --fix <table>                 # fix bad references / hfilelinks ⚠️ VERIFY options
```

> ⚠️ Danger: `bypass` and `setRegionState` change state without doing the work. Use them only when you understand why a procedure is stuck (N.13), and take a snapshot or a meta backup first when possible.

### K.4 RegionServer rolling restart and decommission

```bash
# Graceful restart of one RS: move regions off, restart, move them back
$HBASE_HOME/bin/graceful_stop.sh --restart --reload --debug <rs-hostname>

# RegionMover directly (more control)
hbase org.apache.hadoop.hbase.util.RegionMover -m 6 -r <rs-hostname>:16020 -o unload \
  --filename /tmp/<rs>.regions --noack        # -m = max threads
# ...patch / restart...
hbase org.apache.hadoop.hbase.util.RegionMover -m 6 -r <rs-hostname>:16020 -o load \
  --filename /tmp/<rs>.regions

# Rolling restart of all RS (script ships with HBase)
$HBASE_HOME/bin/rolling-restart.sh --rs-only --graceful
```

| Option | Default | Meaning |
|---|---|---|
| `--maxthreads` / `-m` | `1` | Regions moved in parallel |
| `--movetimeout` | `2147483647` ⚠️ VERIFY | Seconds before the move gives up |
| `--noack` | off | Do not wait to confirm each region opened (faster, less safe) |
| `--designatedfile` | none | Move regions only to listed servers |

**Before a rolling restart:** `balance_switch false`, check `ritCount = 0`, and note the regions per RS. **After:** `balance_switch true`, check locality recovers after the next major compaction.

```ruby
# Decommission (drain) a server: no new regions assigned to it
decommission_regionservers ['<rs-hostname>'], true   # true = also move regions off ⚠️ VERIFY shell syntax
list_decommissioned_regionservers
recommission_regionserver '<rs-hostname>'
```

### K.5 Upgrades

| From → to | Rolling? | Key steps |
|---|---|---|
| Patch / minor (2.5.x → 2.5.y, 2.6.x → 2.6.y) | Yes | Master(s) first, then RS one by one with `graceful_stop.sh` |
| 2.5 → 2.6 | Yes ⚠️ VERIFY in the book's upgrade notes | Read the 2.6 release notes (WAL encryption properties removed in 2.6.0; TLS added) |
| 2.x → 3.0 | Read the "Upgrading from 2.x to 3.x" section; plan for downtime ⚠️ VERIFY whether rolling is supported | JDK 17 required; rsgroup reimplemented (migration); `hbase:namespace` merged into `hbase:meta`; coprocessors must be rebuilt against 3.0; client connection registry defaults to RPC |
| 1.x → 2.x | No (needs downtime) | Stop on 1.x with no RIT and no stuck procedures; upgrade HFiles format first; coprocessors must be rewritten |

**Java support (from the book's table):** HBase 2.6 supports JDK 8, 11 and 17. JDK 17 support was first marked preliminary in 2.5.x. HBase 3.0 requires JDK 17. Hadoop: use the Hadoop version listed in the book's support matrix for your release; 3.x lines need Hadoop 3.

**Upgrade checklist:**
1. Read the release notes and the "Upgrading" chapter for every version you skip.
2. Test on a copy of production (restore a snapshot into a staging cluster).
3. Rebuild custom coprocessors, filters and Phoenix against the new version.
4. Snapshot every important table; back up `hbase:meta` through a snapshot ⚠️ VERIFY that system tables can be snapshotted on your version.
5. `balance_switch false`, `normalizer_switch false`, `catalogjanitor_switch false`.
6. Upgrade Masters (standby first), then RegionServers one at a time.
7. Turn the switches back on; watch RIT, latency and error metrics for 24 h.
8. Upgrade clients last (newer servers accept older clients within a major line).

### K.6 Routine maintenance schedule

| Frequency | Task | Command / where |
|---|---|---|
| Daily | Check dead RS, RIT, stuck procedures | `status`, Master UI, `list_procedures` |
| Daily | Snapshot critical tables (with TTL) | `snapshot ... {TTL => ...}` |
| Daily | Review slow log and p99 latency | `get_slowlog_responses`, dashboard |
| Daily | Check replication lag | `status 'replication'` |
| Weekly | Major compact large tables off-peak (if time-based compaction is off) | `major_compact` per table |
| Weekly | Check regions per RS and region sizes; merge small regions | `list_regions`, `merge_region`, normalizer |
| Weekly | Export snapshots off-cluster | `ExportSnapshot` |
| Weekly | Review HBCK report | `hbase hbck`, `/hbck.jsp` |
| Monthly | Review quotas, unused tables, old snapshots | `list_quotas`, `list_snapshots`, H.11 |
| Monthly | Patch OS and JDK with rolling restarts | `rolling-restart.sh --graceful` |
| Monthly | Check disk/HDFS capacity trend | `hdfs dfs -du -h /hbase/data` |
| Quarterly | Restore drill | K.1 |
| Quarterly | Rotate keytabs and TLS certificates; review ACLs and superusers | I.1, I.4, `user_permission` |
| Quarterly | Review upgrade path (new 2.6.x / 3.0.x releases) | Release notes |
| Yearly | Rotate the encryption master key (I.5) | `hbase.crypto.master.alternate.key.name` |

**Official docs:** [Backup and restore](https://hbase.apache.org/book.html#backuprestore) · [Snapshots](https://hbase.apache.org/book.html#ops.snapshots) · [HBCK2](https://github.com/apache/hbase-operator-tools/tree/master/hbase-hbck2) · [Rolling restart](https://hbase.apache.org/book.html#rolling) · [Upgrading](https://hbase.apache.org/book.html#upgrading) · [Java support](https://hbase.apache.org/book.html#java)

---

## L. Extensions, Plugins & Ecosystem

HBase is extended in three ways: **coprocessors** (code that runs inside Master/RS, B.6), **gateways** (Thrift and REST servers for non-Java clients), and **external projects** that use the client API or read HFiles directly.

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| Apache Phoenix | SQL layer | SQL, secondary indexes, JDBC driver over HBase | Server jar on every RS + client JDBC jar | Apache 2.0 | Phoenix 5.2.x targets HBase 2.4–2.6 ⚠️ VERIFY 3.0 support | Apache Phoenix project |
| HBCK2 (`hbase-operator-tools`) | Repair tool | Fix RIT, meta, stuck procedures (K.3) | Download jar; run with `hbase hbck -j` | Apache 2.0 | 1.3.0 for HBase 2.x ⚠️ VERIFY 3.0 | Apache HBase project |
| `hbase-connectors` – Spark | Connector | Spark DataSource for HBase (bulk read/write, pushdown) | Build/ship `hbase-spark` jar with the job | Apache 2.0 | 1.0.1; check Spark/Scala versions in its README | Apache HBase project |
| `hbase-connectors` – Kafka proxy | Connector | Turns HBase replication into a Kafka stream | Run the proxy as a replication peer | Apache 2.0 | 1.0.1 | Apache HBase project |
| Thrift server (`hbase thrift`) | Gateway (built-in) | Non-Java clients (Python, Go, C++) | Ships with HBase; port 9090 | Apache 2.0 | Same as server | Apache HBase project |
| REST server (`hbase rest`) | Gateway (built-in) | HTTP/JSON access | Ships with HBase; port 8080 | Apache 2.0 | Same as server | Apache HBase project |
| happybase | Client library | Pythonic client over Thrift 1 | `pip install happybase` | MIT | Thrift 1 server | Community (low activity ⚠️ VERIFY) |
| YCSB | Benchmark | Standard key-value benchmark (`hbase2` binding) | Download, run against a test table | Apache 2.0 | `hbase2` binding | Community |
| Prometheus JMX exporter | Monitoring | Exposes JMX as Prometheus metrics with renaming rules | `-javaagent` in `hbase-env.sh` | Apache 2.0 | Any JVM | Prometheus project |
| Apache Ranger (HBase plugin) | Security | Central policies, audit (I.8) | Install plugin on Master/RS; replaces `AccessController` | Apache 2.0 | Check Ranger release matrix | Apache Ranger project |
| Apache Atlas (HBase hook) | Governance | Lineage and metadata catalog | Hook on Master | Apache 2.0 | Check Atlas matrix | Apache Atlas project |
| Apache Hive HBase storage handler | SQL-on-HBase | Query HBase tables from Hive | Hive config | Apache 2.0 | Check Hive matrix | Apache Hive project |
| Trino HBase via Phoenix connector | SQL federation | Query Phoenix/HBase from Trino | Trino catalog file | Apache 2.0 | Phoenix 5 | Trino project |
| Apache Kylin / OpenTSDB | Applications on HBase | OLAP cubes / time series stored in HBase | Separate install | Apache 2.0 / LGPL | Check each project | Their projects (OpenTSDB low activity ⚠️ VERIFY) |
| Cloud Bigtable HBase client (`bigtable-hbase-2.x`) | Compatibility client | Use the HBase API against Bigtable | Maven dependency | Apache 2.0 | HBase 2.x client API; no coprocessors, no custom filters | Google — Managed-service only |
| Amazon EMR HBase (S3 storage mode, read replicas) | Managed distribution | HBase with HFiles on S3 | EMR cluster config | Managed | emr-7.14.0 → HBase 2.6.4-amzn-2 | AWS — Managed-service only |
| Azure HDInsight HBase | Managed distribution | HBase on Azure Storage / ADLS | HDInsight cluster | Managed | HDInsight 5.1 | Microsoft — Managed-service only |
| Cloudera (CDP) Operational Database | Commercial distribution | HBase + Phoenix + Ranger + Cloudera Manager | Cloudera install / cloud | Commercial subscription | Cloudera's own HBase build | Cloudera — External tool (commercial) |

### L.1 Coprocessor management

```ruby
# Table-level coprocessor (jar on HDFS), priority 1001, with arguments
alter '<ns>:orders', METHOD => 'table_att',
  'coprocessor' => 'hdfs:///hbase/cp/<cp>.jar|com.example.OrderObserver|1001|arg1=v1'
describe '<ns>:orders'
alter '<ns>:orders', METHOD => 'table_att_unset', NAME => 'coprocessor$1'
```

| Parameter | Default | Scope | Notes |
|---|---|---|---|
| `hbase.coprocessor.region.classes` | none | RS, restart | System-wide region coprocessors (e.g. `AccessController`) |
| `hbase.coprocessor.master.classes` | none | Master, restart | Master coprocessors |
| `hbase.coprocessor.abortonerror` | `true` ⚠️ VERIFY | RS | A failing coprocessor aborts the server; safer than silently skipping security checks |
| `hbase.coprocessor.user.enabled` | `true` | cluster | Set `false` to block table-level (user) coprocessors |

> ⚠️ Danger: a coprocessor runs inside the RegionServer JVM. A bug or slow code can crash or stall every region on that server. Load test it, and restrict who can `alter` tables (ADMIN permission).

### L.2 Removed or retired projects

- **HTrace**: retired; HBase tracing now uses OpenTelemetry (J.4).
- **HBCK1 fix modes** (`hbase hbck -fix...`): do not work against 2.x+ clusters; use HBCK2.
- **Apache Tephra** and **Apache Omid** (transaction managers used with Phoenix): Tephra retired to the Apache Attic; Omid status ⚠️ VERIFY. Neither is part of HBase itself.
- **Lily HBase Indexer** (HBase → Solr): no longer maintained ⚠️ VERIFY; use replication to Kafka (`hbase-connectors`) and index from there.
- **Thrift 1 vs Thrift 2**: both still ship; prefer Thrift 2 (`hbase thrift2`) for new code because it maps to the modern client API.

**Official docs:** [Coprocessors](https://hbase.apache.org/book.html#cp) · [Thrift](https://hbase.apache.org/book.html#thrift) · [REST](https://hbase.apache.org/book.html#_rest) · [hbase-connectors](https://github.com/apache/hbase-connectors) · [Phoenix](https://phoenix.apache.org/) · [Bigtable HBase client](https://cloud.google.com/bigtable/docs/hbase-bigtable) · [EMR HBase](https://docs.aws.amazon.com/emr/latest/ReleaseGuide/emr-hbase.html)

---

## M. Workload Profiles (Production-Ready Configurations)

> These are **starting points**, not final answers. Validate each one with a load test (YCSB or `hbase pe`) on your own data, row key design and hardware before going to production. Values not shown stay at their defaults. Sizes assume RegionServers with local disks on HDFS unless stated.

### M.1 Local development

**Assumptions:** one laptop or container, standalone mode (Master, RS and ZooKeeper in one JVM), local filesystem, test data only.

```xml
<!-- hbase-site.xml -->
<property><name>hbase.cluster.distributed</name><value>false</value></property>
<property><name>hbase.rootdir</name><value>file:///<path>/hbase-data</value></property>
<property><name>hbase.zookeeper.property.dataDir</name><value>/<path>/zk-data</value></property>
<property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
```

```bash
# hbase-env.sh
export HBASE_HEAPSIZE=2G
```

**What changed:** standalone mode, local paths outside `/tmp` (which is cleaned on reboot), small heap, stream-capability check off because the local filesystem has no `hflush/hsync`.
**Trade-offs:** no durability guarantees, no HA, performance numbers mean nothing. Never copy this config to a shared environment.

### M.2 Small production (3–5 RegionServers)

**Assumptions:** 3 ZooKeeper nodes, 2 Masters (active + backup), 3–5 RS with 64 GB RAM, 8–16 cores, 4–8 data disks each; HDFS replication 3; mixed read/write; under ~200 regions per RS.

```bash
# hbase-env.sh (RegionServer)
export HBASE_REGIONSERVER_OPTS="-Xms16g -Xmx16g -XX:+UseG1GC -XX:MaxGCPauseMillis=100"
export HBASE_OFFHEAPSIZE=18G
```

```xml
<property><name>hbase.bucketcache.ioengine</name><value>offheap</value></property>
<property><name>hbase.bucketcache.size</name><value>16384</value></property>          <!-- MB -->
<property><name>hfile.block.cache.size</name><value>0.2</value></property>
<property><name>hbase.regionserver.global.memstore.size</name><value>0.4</value></property>
<property><name>hbase.regionserver.handler.count</name><value>60</value></property>
<property><name>hbase.hregion.max.filesize</name><value>10737418240</value></property>
<property><name>zookeeper.session.timeout</name><value>90000</value></property>
<property><name>hbase.security.authentication</name><value>kerberos</value></property>
<property><name>hbase.security.authorization</name><value>true</value></property>
```

**What changed:** fixed 16 GB heap with G1; 16 GB off-heap BucketCache; on-heap L1 cut to 0.2 (index and bloom blocks); handlers doubled; security on.
**Trade-offs:** 3 RS means losing one moves a third of the regions; keep headroom of ~30% CPU and disk. Off-heap memory adds to the container/host limit (C.4).

### M.3 Medium production (10–30 RegionServers)

**Assumptions:** 128–256 GB RAM per RS, NVMe or many HDDs, 100–300 regions per RS, rsgroups for isolation, replication to a DR cluster.

```bash
export HBASE_REGIONSERVER_OPTS="-Xms31g -Xmx31g -XX:+UseG1GC -XX:MaxGCPauseMillis=100 \
  -XX:+ParallelRefProcEnabled -XX:InitiatingHeapOccupancyPercent=65"
export HBASE_OFFHEAPSIZE=70G
```

```xml
<property><name>hbase.bucketcache.ioengine</name><value>offheap</value></property>
<property><name>hbase.bucketcache.size</name><value>65536</value></property>          <!-- MB -->
<property><name>hfile.block.cache.size</name><value>0.15</value></property>
<property><name>hbase.regionserver.handler.count</name><value>100</value></property>
<property><name>hbase.ipc.server.callqueue.handler.factor</name><value>0.1</value></property>
<property><name>hbase.ipc.server.callqueue.read.ratio</name><value>0.5</value></property>
<property><name>hbase.hregion.max.filesize</name><value>21474836480</value></property>   <!-- 20 GB -->
<property><name>hbase.hregion.majorcompaction</name><value>0</value></property>          <!-- manual, off-peak -->
<property><name>hbase.offpeak.start.hour</name><value>1</value></property>
<property><name>hbase.offpeak.end.hour</name><value>5</value></property>
<property><name>hbase.balancer.rsgroup.enabled</name><value>true</value></property>
<property><name>hbase.regionserver.slowlog.buffer.enabled</name><value>true</value></property>
```

**What changed:** heap kept under 32 GB (compressed object pointers); large off-heap cache; separate read and write call queues; bigger regions to keep region count down; time-based major compaction off and scheduled (K.2); rsgroups and slow log on.
**Trade-offs:** you must run major compactions yourself (deletes and TTL-expired data stay on disk until you do). Larger regions take longer to compact and to recover.

### M.4 High-throughput (mixed, many clients)

**Assumptions:** tens of thousands of requests per second per RS, many short Gets and Puts, latency SLO of tens of ms at p99.

```xml
<property><name>hbase.regionserver.handler.count</name><value>150</value></property>
<property><name>hbase.ipc.server.callqueue.handler.factor</name><value>0.2</value></property>
<property><name>hbase.ipc.server.callqueue.read.ratio</name><value>0.6</value></property>
<property><name>hbase.ipc.server.callqueue.scan.ratio</name><value>0.2</value></property>
<property><name>hbase.ipc.server.max.callqueue.size</name><value>1073741824</value></property>
<property><name>hbase.regionserver.thread.compaction.small</name><value>2</value></property>
<property><name>hbase.regionserver.thread.compaction.large</name><value>2</value></property>
<property><name>hbase.wal.provider</name><value>multiwal</value></property>
<property><name>hbase.wal.regiongrouping.numgroups</name><value>2</value></property>
```

**What changed:** more handlers and more queues to cut lock contention; scans separated from Gets so long scans do not starve short reads; more compaction threads; `multiwal` to spread WAL writes across disks.
**Trade-offs:** more handlers use more heap per in-flight request; `multiwal` makes WAL count and recovery more complex. Client side: one shared `Connection`, `BufferedMutator` for writes, small `setCaching` on scans (D).

### M.5 Read-heavy (serving, low latency)

**Assumptions:** 90%+ reads, hot set fits in a large cache, point lookups by row key.

```xml
<property><name>hbase.bucketcache.ioengine</name><value>offheap</value></property>
<property><name>hbase.bucketcache.size</name><value>98304</value></property>           <!-- MB -->
<property><name>hbase.regionserver.global.memstore.size</name><value>0.25</value></property>
<property><name>hfile.block.cache.size</name><value>0.25</value></property>
<property><name>hbase.ipc.server.callqueue.read.ratio</name><value>0.8</value></property>
<property><name>hbase.rs.cacheblocksonwrite</name><value>true</value></property>
<property><name>hbase.region.replica.replication.enabled</name><value>true</value></property>
```

```ruby
create '<ns>:profile', {NAME => 'd', BLOOMFILTER => 'ROW', DATA_BLOCK_ENCODING => 'FAST_DIFF',
  COMPRESSION => 'ZSTD', BLOCKSIZE => '16384', IN_MEMORY => 'true'},
  {REGION_REPLICATION => 2, SPLITS => ['1','2','3','4','5','6','7','8','9']}
```

**What changed:** most memory goes to cache; MemStore share lowered; read queues get 80% of handlers; ROW bloom filter and smaller blocks (16 KB) for point lookups; read replicas (TIMELINE consistency) for availability.
**Trade-offs:** fewer writes fit before flushing; replicas double the cache and storage for that table and may return slightly stale data; `IN_MEMORY` only raises cache priority.

### M.6 Write-heavy (ingest, time series, events)

**Assumptions:** 70%+ writes, rows written once and read later in ranges, salted or hashed row keys.

```xml
<property><name>hbase.regionserver.global.memstore.size</name><value>0.5</value></property>
<property><name>hfile.block.cache.size</name><value>0.1</value></property>
<property><name>hbase.hregion.memstore.flush.size</name><value>268435456</value></property>   <!-- 256 MB -->
<property><name>hbase.hregion.memstore.block.multiplier</name><value>6</value></property>
<property><name>hbase.hstore.blockingStoreFiles</name><value>32</value></property>
<property><name>hbase.hstore.compaction.max</name><value>15</value></property>
<property><name>hbase.hstore.compaction.throughput.higher.bound</name><value>209715200</value></property>
<property><name>hbase.wal.provider</name><value>multiwal</value></property>
```

```ruby
create '<ns>:events', {NAME => 'e', COMPRESSION => 'ZSTD', DATA_BLOCK_ENCODING => 'FAST_DIFF',
  BLOOMFILTER => 'NONE', TTL => 2592000, IN_MEMORY_COMPACTION => 'BASIC'},
  {NUMREGIONS => 64, SPLITALGO => 'HexStringSplit'}
```

**What changed:** more heap for MemStores, less for cache; bigger flushes and a higher blocking multiplier to absorb bursts; more store files allowed before blocking, with faster compaction; table pre-split into 64 regions with hashed keys; TTL (30 days) to age data out; in-memory compaction reduces flushes. For bulk history loads, use **bulk load** (HFiles via `LoadIncrementalHFiles` / `completebulkload`) instead of Puts.
**Trade-offs:** `memstore + block cache` must stay ≤ 0.8 of heap (0.5 + 0.1 = 0.6 is fine). More store files means slower reads until compactions catch up. Bigger MemStores mean longer WAL replay after a crash. Using `Durability.ASYNC_WAL` or `SKIP_WAL` speeds writes but risks data loss (F).

### M.7 Analytics (scans, Spark/MapReduce, snapshots)

**Assumptions:** large range scans and full-table jobs; online latency is secondary or served from another rsgroup / cluster.

```xml
<property><name>hbase.ipc.server.callqueue.scan.ratio</name><value>0.5</value></property>
<property><name>hbase.client.scanner.max.result.size</name><value>8388608</value></property>   <!-- 8 MB -->
<property><name>hbase.client.scanner.timeout.period</name><value>300000</value></property>
<property><name>hbase.hregion.max.filesize</name><value>32212254720</value></property>         <!-- 30 GB -->
```

```java
Scan scan = new Scan()
    .withStartRow(Bytes.toBytes("<start>")).withStopRow(Bytes.toBytes("<stop>"))
    .addFamily(Bytes.toBytes("d"))
    .setCaching(500)
    .setCacheBlocks(false)          // do not flood the block cache
    .setReadType(Scan.ReadType.STREAM);
```

```bash
# Best isolation: scan a snapshot directly from HDFS/S3, bypassing RegionServers
# (TableSnapshotInputFormat / Spark hbase-connectors with snapshot input)
hbase snapshot create -n events-analytics -t <ns>:events  # or the shell 'snapshot' command
```

**What changed:** half the read handlers reserved for scans; larger scanner batches and longer scanner timeout; `setCacheBlocks(false)` on full scans; larger regions for fewer, bigger tasks; snapshot-based jobs avoid RegionServer load entirely.
**Trade-offs:** long scans hold handlers and resources; a scan timeout too high hides stuck clients. Snapshot-based reads see data as of the snapshot only. For heavy SQL analytics, export to Parquet/Iceberg instead of scanning HBase repeatedly.

| Profile | Heap / off-heap focus | Key knobs | Main risk |
|---|---|---|---|
| Local dev | 2 GB heap | standalone, local paths | Data loss (acceptable) |
| Small prod | 16 GB heap + 16 GB BucketCache | handlers 60, security on | Losing 1 of 3 RS |
| Medium prod | 31 GB heap + 64 GB BucketCache | read/write queues, manual majors, rsgroups | Forgetting manual majors |
| High-throughput | as medium | handlers 150, scan queue, multiwal | Heap per in-flight call |
| Read-heavy | large BucketCache, MemStore 0.25 | ROW bloom, 16 KB blocks, replicas | Write stalls on bursts |
| Write-heavy | MemStore 0.5, cache 0.1 | flush 256 MB, blocking files 32, pre-split | Slow reads while compactions catch up |
| Analytics | scan queue 0.5 | `setCacheBlocks(false)`, snapshot input | Scans starving online traffic |

**Official docs:** [Recommended configurations](https://hbase.apache.org/book.html#recommended_configurations) · [Performance tuning](https://hbase.apache.org/book.html#performance) · [Off-heap read/write path](https://hbase.apache.org/book.html#offheap_read_write) · [Bulk loading](https://hbase.apache.org/book.html#arch.bulk.load) · [Timeline-consistent replicas](https://hbase.apache.org/book.html#arch.timelineconsistent.reads)

---

## N. Troubleshooting & Anti-Patterns

Format: **Symptom → Diagnose → Root causes → Fix → Prevent.** First steps for any incident: `status 'detailed'`, Master UI (dead servers, RIT, procedures), the RegionServer log around the start time, and the J.6 dashboard.

### N.1 Connection exhaustion / handler saturation

- **Symptom:** clients see `CallQueueTooBigException`, `CallTimeoutException` or `RetriesExhaustedException`; latency rises on one or all RegionServers.
- **Diagnose:**
  ```bash
  curl -s "http://<rs>:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC" \
    | grep -E 'numOpenConnections|numActiveHandler|queueSize|numCallsInGeneralQueue|CallQueueTooBig'
  curl -s "http://<rs>:16030/dump" | grep -A3 "RpcServer.default"   # what handlers are doing
  ```
- **Root causes:** all handlers busy with slow calls (disk, GC, hotspot); huge multi-row batches; one client opening a new `Connection` per request; too few handlers for the request rate.
- **Fix:** find the slow calls (`get_slowlog_responses`); split large batches; raise `hbase.regionserver.handler.count` gradually (e.g. 30 → 60 → 100) and use separate read/write/scan queues (F); move hot regions (N.16).
- **Prevent:** one shared `Connection` per client process (D); quotas per user/namespace (H.7); alert on `queueSize` and `numActiveHandler` near the handler count.

### N.2 High CPU on a RegionServer

- **Symptom:** a RegionServer at high CPU; latency up for regions on it.
- **Diagnose:**
  ```bash
  top -H -p $(pgrep -f HRegionServer)                   # hot threads
  curl -s "http://<rs>:16030/prof?duration=60&output=tree" > cpu.html   # flame graph
  echo "get_slowlog_responses '*', {'REGION_NAME' => '<region>', 'LIMIT' => 20}" | hbase shell -n
  ```
- **Root causes:** scans with server-side filters reading many rows to return few; compaction of large regions with heavy compression (ZSTD/GZ at high levels); GC threads; coprocessor code; many small RPCs.
- **Fix:** add start/stop rows to scans; change row key so filters are not needed; lower compaction threads or throughput limits during peak; tune GC (N.14); profile and fix coprocessors.
- **Prevent:** review scan patterns in code review; load test new access patterns; schedule major compactions off-peak.

### N.3 High memory / OutOfMemoryError

- **Symptom:** `java.lang.OutOfMemoryError: Java heap space` or `Direct buffer memory`; the kernel OOM killer stops the RS; container restarts.
- **Diagnose:**
  ```bash
  grep -E "OutOfMemoryError|Direct buffer memory" /var/log/hbase/*regionserver*.log* | tail
  dmesg -T | grep -i "killed process"                   # kernel OOM killer
  jcmd $(pgrep -f HRegionServer) GC.heap_info
  ```
- **Root causes:** heap fractions too high (`memstore + L1 cache` near 0.8); very large rows or cells returned in one call; huge scanner caching with wide rows; `HBASE_OFFHEAPSIZE` smaller than BucketCache + RPC buffers; container limit below heap + off-heap + overhead.
- **Fix:** lower `hfile.block.cache.size` or MemStore share; set `hbase.client.scanner.max.result.size` and use `setBatch` for wide rows; size `HBASE_OFFHEAPSIZE` = BucketCache + 1–2 GB; raise the container limit (C.4).
- **Prevent:** cap cell size with `hbase.client.keyvalue.maxsize` (default 10485760 bytes, client and server); keep wide rows bounded; alert on heap after GC.

### N.4 Disk saturation (I/O and space)

- **Symptom:** high `await` and `%util` on data disks; flushes and compactions slow; HDFS near full; `/hbase/oldWALs` or `/hbase/archive` growing.
- **Diagnose:**
  ```bash
  iostat -x 5 3
  hdfs dfs -du -h /hbase /hbase/oldWALs /hbase/archive /hbase/data/<ns>
  hdfs dfsadmin -report | grep -E "DFS Used%|DFS Remaining"
  echo "list_peers" | hbase shell -n           # disabled peers keep oldWALs
  echo "list_snapshots" | hbase shell -n       # snapshots keep archive files
  ```
- **Root causes:** compactions competing with reads; write amplification from small flushes; disabled or slow replication peers holding WALs; many old snapshots holding HFiles in archive; no compression; locality lost after moves (remote reads).
- **Fix:** throttle compactions (`hbase.hstore.compaction.throughput.*`); remove dead peers; delete old snapshots or set TTLs; enable compression and run a major compaction off-peak; major compact to restore locality.
- **Prevent:** alert on HDFS used above 70%; snapshot TTLs; monthly H.11 waste hunt; size disks for 3× replication plus compaction headroom (a major compaction temporarily needs extra space up to the store's size).

### N.5 Slow reads and scans

- **Symptom:** p99 Get or Scan latency above SLO; scanner timeout errors (`ScannerTimeoutException`, `UnknownScannerException`).
- **Diagnose:**
  ```ruby
  get_slowlog_responses '*', {'TABLE_NAME' => '<ns>:<table>', 'LIMIT' => 50}
  ```
  ```bash
  echo "scan '<ns>:<table>', {LIMIT => 10}" | hbase shell -n   # timing shown at the end
  hbase hfile -m -f <hfile path>                              # block size, bloom, encoding
  ```
- **Root causes:** full table scans without start/stop row; filters that skip most rows; many store files per store (compaction behind); no bloom filter for point gets; block cache misses; too many versions or deleted cells not yet compacted; slow client processing between `next()` calls.
- **Fix:** redesign row key for the main query; add `ROW` bloom; reduce `VERSIONS`; major compact; smaller scanner caching for slow clients or longer `hbase.client.scanner.timeout.period`; use `setCacheBlocks(false)` for one-off full scans.
- **Prevent:** design row keys from queries first (B); review every new scan pattern; secondary index via Phoenix or a second table instead of filters.

### N.6 Lock contention and slow increments / check-and-mutate

- **Symptom:** high latency on `increment`, `append` or `checkAndMutate`; `RegionTooBusyException` or row lock wait timeouts on one row.
- **Diagnose:** thread dump (`/dump`) shows handlers waiting in `getRowLock`; slow log shows the same row key repeatedly.
- **Root causes:** many writers on the same row (counters, global sequence numbers); long-running batches holding row locks.
- **Fix:** shard counters (`<counter>#<0..N>` and sum on read); batch increments in the client; avoid read-modify-write on hot rows.
- **Prevent:** avoid single "global" rows in the data model; load test counters at peak rate. `hbase.rowlock.wait.duration` (default 30000 ms ⚠️ VERIFY) controls how long a call waits.

### N.7 Replication lag

- **Symptom:** `ageOfLastShippedOp` grows; `sizeOfLogQueue` grows; `/hbase/oldWALs` grows.
- **Diagnose:**
  ```ruby
  status 'replication'
  list_peers
  ```
  ```bash
  hbase org.apache.hadoop.hbase.mapreduce.replication.VerifyReplication <peer_id> <ns>:<table>
  ```
- **Root causes:** peer cluster down or slow; network bandwidth; a disabled peer; too few `replication.source` threads; very large edits; RS restarts causing queue handover.
- **Fix:** fix the peer; raise `replication.source.maxthreads` (default 10) or source bandwidth limits; remove abandoned peers (`remove_peer`); re-sync with `HashTable`/`SyncTable` when data diverged.
- **Prevent:** alert on lag above RPO; monitor peer cluster health; capacity plan the WAN link for peak write rates.

### N.8 Block cache misses

- **Symptom:** `blockCacheExpressHitPercent` drops; disk reads rise; read latency up.
- **Diagnose:** compare hit ratio and evictions per RS; check which tables are read (`Request count` per table in the RS UI); check BucketCache usage in the RS UI "Block Cache" tab.
- **Root causes:** working set larger than cache; full scans flooding the cache; cache too small or on-heap only; `cacheblocksonwrite` evicting older hot blocks; regions just moved (cold cache).
- **Fix:** add off-heap BucketCache (E); use `setCacheBlocks(false)` on big scans; `IN_MEMORY => true` or `BLOCKCACHE => false` per family as needed; prefetch (`PREFETCH_BLOCKS_ON_OPEN`) for small hot tables.
- **Prevent:** keep analytics scans in another rsgroup or on snapshots (M.7); track hit ratio per RS; resize cache when data grows.

### N.9 Connection leaks (client side)

- **Symptom:** `numOpenConnections` rises steadily; client threads and ZooKeeper/RPC connections pile up; eventually `Too many open files`.
- **Diagnose:**
  ```bash
  ss -tnp | grep -E ':16020|:2181' | awk '{print $5}' | cut -d: -f1 | sort | uniq -c | sort -rn | head
  jstack <client_pid> | grep -c "hconnection"     # threads per Connection
  ```
- **Root causes:** creating `ConnectionFactory.createConnection()` per request and never closing it; not closing `Table`, `ResultScanner` or `BufferedMutator`.
- **Fix:** one `Connection` per process, closed at shutdown; try-with-resources for `Table`, `ResultScanner`, `BufferedMutator`.
- **Prevent:** code review rule; static analysis for unclosed `ResultScanner`; alert on connection growth per client host.

### N.10 Too many column families / poor schema

- **Symptom:** many small flushes; high store file counts across all families; slow region opens.
- **Diagnose:** `describe '<ns>:<table>'` shows many families; RS UI shows many small store files.
- **Root causes:** column families used like columns (HBase flushes all families of a region together when one fills). Too many versions kept. (The NoSQL equivalent of "excessive indexing" is extra index tables or Phoenix indexes on every column.)
- **Fix:** keep 1–3 families; move rarely-read data to its own family only when access patterns differ; drop unused Phoenix indexes.
- **Prevent:** schema review: families by access pattern, versions = 1 unless needed, TTL set.

### N.11 Poor partitioning (unbalanced regions)

- **Symptom:** a few huge regions next to many tiny ones; one RS holds the busiest regions.
- **Diagnose:**
  ```ruby
  list_regions '<ns>:<table>'          # size, requests per region
  balancer_enabled
  normalizer_enabled
  ```
- **Root causes:** no pre-splitting; monotonic keys (all writes to the last region); balancer off; normalizer off; very large `MAX_FILESIZE`.
- **Fix:** split large regions (`split '<region>'`), merge small ones (`merge_region`), enable the normalizer per table (`NORMALIZATION_ENABLED => true`), run `balancer`.
- **Prevent:** pre-split at create time with known key distribution; salted or hashed keys (N.16).

### N.12 Unnecessary background jobs

- **Symptom:** periodic latency spikes at the same time each day or week; disks busy at night when nothing should run.
- **Diagnose:** correlate spikes with `compaction_state`, Master logs (balancer, normalizer, CatalogJanitor, cleaner chores), cron jobs and MapReduce/Spark job times.
- **Root causes:** time-based major compaction on every table at once; `ExportSnapshot` or `rowcounter` jobs during peak; balancer moving many regions; old cron jobs nobody owns.
- **Fix:** turn off time-based majors on big tables and schedule per table (K.2); set `-bandwidth` on `ExportSnapshot`; throttle the balancer (`hbase.master.balancer.maxRitPercent`, default 1.0 = no throttling; e.g. 0.01 = at most 1% of regions in transition); remove orphaned cron jobs.
- **Prevent:** one documented maintenance schedule (K.6); owner for every job.

### N.13 Regions stuck in transition (RIT) / stuck procedures

- **Symptom:** `ritCountOverThreshold > 0`; table regions show `OPENING`/`CLOSING` for a long time; clients get `NotServingRegionException` forever.
- **Diagnose:**
  ```ruby
  list_procedures
  list_locks
  ```
  ```bash
  hbase hbck                                           # report
  curl -s "http://<master>:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=AssignmentManager"
  grep -E "FAILED_OPEN|Failed open|CorruptHFile|FileNotFound" /var/log/hbase/*regionserver*.log | tail
  ```
- **Root causes:** region fails to open (corrupt or missing HFile, missing coprocessor jar, bad codec/compression library); RS crashed mid-transition; stuck procedure holding a lock; meta inconsistency after manual HDFS changes.
- **Fix:** fix the underlying cause first (restore the jar, install the native library, move a corrupt HFile aside after taking a copy); then HBCK2 `assigns <region>`; for a stuck procedure, `bypass -o <pid>` then `assigns`; `fixMeta` for holes/overlaps; `scheduleRecoveries` for a dead server whose crash procedure never ran.
- **Prevent:** never delete files under `/hbase` by hand; test coprocessor and compression changes on staging; keep HBCK2 ready (K.3).

### N.14 Long GC pauses → ZooKeeper session expiry → RegionServer abort

- **Symptom:** log shows `Detected pause in JVM or host machine ... approximately <N> ms` followed by `ZooKeeper session expired` and `ABORTING region server`; regions reassigned; WAL split and replay.
- **Diagnose:**
  ```bash
  grep -E "Detected pause|session expired|ABORTING" /var/log/hbase/*regionserver*.log | tail -20
  grep -E "Pause Young|Pause Full|to-space exhausted" /var/log/hbase/gc-regionserver*.log | tail
  ```
- **Root causes:** large on-heap block cache and MemStore with G1 not tuned; heap above ~32 GB; host swapping; huge single requests; noisy neighbors on shared hosts.
- **Fix:** move the cache off-heap (BucketCache) and keep heap at 16–31 GB; G1 with `MaxGCPauseMillis` 100–200 and `InitiatingHeapOccupancyPercent` tuned; `vm.swappiness=1`; cap request sizes. Raising `zookeeper.session.timeout` (default 90000 ms) only delays failure detection; do it only together with fixing GC.
- **Prevent:** GC logs on with rotation; alert on pauses above 1 s; host memory reserved for HBase (no other heavy JVMs).

### N.15 Write blocking / `RegionTooBusyException` / too many store files

- **Symptom:** writes stall; `updatesBlockedTime` grows; log says `Blocking updates`, `Over memstore limit`, or `too many store files; delaying flush`; clients get `RegionTooBusyException`.
- **Diagnose:**
  ```bash
  grep -E "Blocking updates|Over memstore limit|too many store files|delaying flush" \
    /var/log/hbase/*regionserver*.log | tail -20
  curl -s "http://<rs>:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server" \
    | grep -E 'compactionQueueLength|flushQueueLength|updatesBlockedTime|memStoreSize|storeFileCount'
  ```
- **Root causes:** compactions cannot keep up (`blockingStoreFiles` = 16 reached); a region's MemStore reached `flush.size × block.multiplier` (128 MB × 4); global MemStore limit hit; slow HDFS writes; one hot region taking all writes.
- **Fix:** raise compaction throughput and threads; raise `hbase.hstore.blockingStoreFiles` (e.g. 32) and `block.multiplier` (e.g. 6–8) for bursts; spread writes across regions (N.16); use bulk load for backfills instead of Puts; check HDFS DataNode health.
- **Prevent:** pre-split; write-heavy profile (M.6); alert on `compactionQueueLength` trend and `updatesBlockedTime > 0`.

### N.16 Hotspotting

- **Symptom:** one RS at high load while others are idle; one region gets most requests; writes slow even though the cluster has spare capacity.
- **Diagnose:** `status 'detailed'` or RS UI "Requests per second" per region; `list_regions '<ns>:<table>'` request counts; on Bigtable, Key Visualizer (Managed-service only).
- **Root causes:** monotonically increasing row keys (timestamps, sequence IDs) so all writes go to the last region; a few very popular keys; table with one region (not pre-split); balancer off.
- **Fix:** salt (`<hash(id) % N>|<id>`), hash, or reverse the key; field-promote a high-cardinality value to the front; pre-split and re-split hot regions; for hot reads, region replicas or a cache in front.
- **Prevent:** design and test row key distribution before launch (YCSB with your key generator); keep the balancer on (or check why it is off).

### N.17 Too many regions per RegionServer

- **Symptom:** slow RS startup and failover; many small flushes; high heap use for MemStore and indexes; Master slow to assign; long `hbase:meta` scans.
- **Diagnose:**
  ```ruby
  status 'simple'          # regions per server
  ```
  ```bash
  curl -s "http://<rs>:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server" | grep regionCount
  ```
- **Root causes:** small `MAX_FILESIZE`; aggressive pre-splitting with too many regions; many small tables; normalizer off with lots of empty regions after TTL expiry.
- **Fix:** merge regions (`merge_region`, normalizer with merge enabled); raise `hbase.hregion.max.filesize` (20–30 GB); drop unused tables.
- **Prevent:** a rough guide is that each region's MemStores need heap; the book's formula is `(RS memory × memstore fraction) / (flush size × number of column families)` for a sensible upper bound (often around 100–200 active regions per RS with default settings). Track `regionCount` per RS.

### N.18 Anti-patterns

| Anti-pattern | Why it hurts | Do instead |
|---|---|---|
| Sequential or timestamp-first row keys | All writes to one region (N.16) | Salt, hash or reverse; put the entity ID first |
| One `Connection` per request | Leaks, slow (N.9) | One shared `Connection` per process |
| Many column families | Flush and compaction storms (N.10) | 1–3 families by access pattern |
| Using HBase for ad-hoc SQL analytics | Full scans hurt online traffic | Export to Parquet/Iceberg; Phoenix for simple SQL; snapshot input for jobs |
| Huge cells (multi-MB blobs) in normal families | Heap pressure, slow compactions | MOB family (`IS_MOB => true`) or store blobs in object storage with a pointer |
| Heap above 32 GB with on-heap cache | Long GC pauses (N.14) | Heap ≤ 31 GB + off-heap BucketCache |
| Deleting files under `/hbase` by hand | Meta inconsistency, RIT (N.13) | Use shell commands, snapshots, HBCK2 |
| Replication as the only backup | Deletes replicate too | Snapshots + ExportSnapshot (K.1) |
| Time-based major compaction on all tables at once | Nightly I/O storms (N.12) | Per-table scheduled majors off-peak |
| `SKIP_WAL` for "speed" on important data | Data loss on crash | `ASYNC_WAL` only where small loss is acceptable; bulk load for backfills |
| Filters instead of row key design | Full scans | Row key built for the main query; index tables |
| Security left at defaults (`simple`, no authorization) | Anyone on the network can read or drop tables | Kerberos + `AccessController` (I) |

**Official docs:** [Troubleshooting and debugging](https://hbase.apache.org/book.html#trouble) · [Region count and size](https://hbase.apache.org/book.html#ops.capacity.regions) · [Row key design](https://hbase.apache.org/book.html#rowkey.design) · [HBCK2](https://github.com/apache/hbase-operator-tools/tree/master/hbase-hbck2) · [Long GC pauses](https://hbase.apache.org/book.html#gcpause) · [Bigtable Key Visualizer](https://cloud.google.com/bigtable/docs/keyvis-overview)

---

## O. Quick Reference & Checklists

### O.1 Admin commands (most used)

| Task | Command |
|---|---|
| Open shell / run a script | `hbase shell` · `hbase shell -n <file.rb>` |
| Cluster status | `status 'simple'` · `status 'detailed'` · `status 'replication'` |
| Version / who am I | `version` · `whoami` |
| List / describe tables | `list '<ns>:.*'` · `describe '<ns>:<table>'` |
| Create pre-split table | `create '<ns>:<table>', {NAME => 'd', COMPRESSION => 'ZSTD', BLOOMFILTER => 'ROW', DATA_BLOCK_ENCODING => 'ROW_INDEX_V1'}, {SPLITS => ['1','2','3']}` |
| Change a family | `alter '<ns>:<table>', {NAME => 'd', TTL => 2592000}` |
| Disable / drop | `disable '<ns>:<table>'` · `drop '<ns>:<table>'` |
| Count rows (large table) | `hbase org.apache.hadoop.hbase.mapreduce.RowCounter <ns>:<table>` |
| Regions of a table | `list_regions '<ns>:<table>'` |
| Split / merge | `split '<region_or_table>'` · `merge_region '<enc1>', '<enc2>'` |
| Flush / compact | `flush '<table>'` · `compact '<table>'` · `major_compact '<table>'` · `compaction_state '<table>'` |
| Balancer | `balance_switch true` · `balancer` · `balancer_enabled` |
| Normalizer | `normalizer_switch true` · `normalize` |
| Move a region | `move '<encoded_region>', '<host>,16020,<startcode>'` |
| Snapshots | `snapshot '<table>', '<snap>'` · `list_snapshots` · `clone_snapshot '<snap>', '<new_table>'` · `restore_snapshot '<snap>'` · `delete_snapshot '<snap>'` |
| Export a snapshot | `hbase org.apache.hadoop.hbase.snapshot.ExportSnapshot -snapshot <snap> -copy-to <uri> -mappers 16 -bandwidth 100` |
| Replication | `add_peer '<id>', CLUSTER_KEY => '<zk>:2181:/hbase'` · `list_peers` · `disable_peer '<id>'` · `remove_peer '<id>'` |
| Permissions | `grant '<user>', 'RW', '<ns>:<table>'` · `revoke '<user>', '<ns>:<table>'` · `user_permission '<ns>:<table>'` |
| Quotas | `set_quota TYPE => THROTTLE, USER => '<user>', LIMIT => '1000req/sec'` · `list_quotas` |
| Slow log | `get_slowlog_responses '*', {'LIMIT' => 20}` · `get_largelog_responses '*'` · `clear_slowlog_responses` |
| Procedures and locks | `list_procedures` · `list_locks` |
| Consistency check | `hbase hbck` (report) · `hbase hbck -j <hbck2.jar> <command>` |
| Graceful stop / rolling restart | `bin/graceful_stop.sh <host>` · `bin/rolling-restart.sh` |
| Daemons | `bin/hbase-daemon.sh start <daemon>` · `bin/hbase-daemon.sh stop <daemon>` (daemon = master, regionserver, rest, thrift2) |

### O.2 Top 20 parameters

| # | Parameter | Default | Unit / scope | Typical production change |
|---|---|---|---|---|
| 1 | `HBASE_HEAPSIZE` (hbase-env.sh) | ⚠️ VERIFY (JVM default if unset) | GB, per daemon | RS 16–31 GB; Master 4–8 GB |
| 2 | `HBASE_OFFHEAPSIZE` (hbase-env.sh) | unset | GB, per RS | BucketCache size + 1–2 GB |
| 3 | `hbase.bucketcache.ioengine` | unset (no L2) | string, RS | `offheap` or `file:/<ssd path>` |
| 4 | `hbase.bucketcache.size` | unset | MB when value > 1 (fraction of heap when < 1), RS | Most of the off-heap budget |
| 5 | `hfile.block.cache.size` | 0.4 | fraction of heap, RS | 0.2–0.4 (lower with BucketCache) |
| 6 | `hbase.regionserver.global.memstore.size` | 0.4 | fraction of heap, RS | 0.3–0.5 by read/write mix |
| 7 | `hbase.hregion.memstore.flush.size` | 134217728 | bytes, per region (table override) | 128–256 MB |
| 8 | `hbase.hregion.memstore.block.multiplier` | 4 | multiplier, per region | 4–8 for bursty writes |
| 9 | `hbase.hregion.max.filesize` | 10737418240 | bytes, per region (table override) | 10–30 GB |
| 10 | `hbase.hstore.blockingStoreFiles` | 16 | count, per store | 16–32 |
| 11 | `hbase.hstore.compactionThreshold` | 3 | count, per store | 3–5 |
| 12 | `hbase.hregion.majorcompaction` | 604800000 | ms, cluster / table | 0 on big tables + scheduled majors |
| 13 | `hbase.hstore.compaction.throughput.higher.bound` / `lower.bound` | 104857600 / 52428800 | bytes/s, RS | Raise for write-heavy, lower for latency |
| 14 | `hbase.regionserver.handler.count` | 30 | threads, RS | 30–100 |
| 15 | `hbase.ipc.server.callqueue.read.ratio` / `scan.ratio` | 0 / 0 | fraction, RS | 0.5–0.7 / 0.3–0.5 for mixed loads |
| 16 | `zookeeper.session.timeout` | 90000 | ms, cluster | Keep; fix GC instead |
| 17 | `hbase.client.operation.timeout` | 1200000 | ms, client | 10–60 s for online apps |
| 18 | `hbase.rpc.timeout` | 60000 | ms, client and server | 2–10 s for online apps |
| 19 | `hbase.client.scanner.caching` | 2147483647 | rows, client (bounded by max.result.size) | Leave; set `max.result.size` and `setBatch` |
| 20 | `hbase.security.authentication` / `hbase.security.authorization` | simple / false | cluster | `kerberos` / `true` |

### O.3 Performance checklist

- [ ] Row key designed from the main queries; no sequential prefix; tested for even distribution
- [ ] Tables pre-split; normalizer and balancer enabled (or a documented reason why not)
- [ ] 1–3 column families; `VERSIONS` and `TTL` set on purpose
- [ ] `COMPRESSION` (ZSTD/LZ4/Snappy), `DATA_BLOCK_ENCODING` and `BLOOMFILTER` set per family
- [ ] RS heap ≤ 31 GB with G1; off-heap BucketCache sized to the hot set
- [ ] Read/write/scan call queues split for mixed workloads
- [ ] Big scans use `setCacheBlocks(false)`, start/stop rows, `max.result.size`
- [ ] Time-based majors off for big tables; majors scheduled off-peak per table
- [ ] Short-circuit local reads on HDFS; locality checked after moves
- [ ] Client uses one shared `Connection`, `BufferedMutator` for bulk writes, timeouts set

### O.4 Production readiness checklist

- [ ] At least 2 Masters (active + backup) and a 3- or 5-node ZooKeeper ensemble on dedicated disks
- [ ] HDFS NameNode HA (or EMR multi-master; Managed-service only)
- [ ] JDK supported for the HBase line (2.6: 8/11/17; 3.0: 17)
- [ ] OS: `vm.swappiness=1`, THP off, `nofile` and `nproc` limits raised, NTP/chrony in sync
- [ ] Snapshot schedule + ExportSnapshot off-cluster; restore drill done and timed
- [ ] Replication (if used) monitored for lag; peers documented
- [ ] HBCK2 jar matching the version available on the operator host
- [ ] Rolling restart and upgrade runbooks tested on staging
- [ ] Capacity plan: regions per RS, disk with 3× replication + compaction headroom
- [ ] Load test (YCSB or app replay) at 2× expected peak

### O.5 Security checklist

- [ ] `hbase.security.authentication=kerberos` and `hbase.security.authorization=true`
- [ ] `AccessController` coprocessor on Master and RS (plus `VisibilityController` if cell labels needed)
- [ ] ZooKeeper SASL; znodes protected
- [ ] RPC protection `privacy` or TLS (2.6+/3.0) for data in transit
- [ ] HDFS transparent encryption or HBase encryption at rest for sensitive tables
- [ ] Least-privilege grants per namespace; no global `ADMIN` for apps
- [ ] Web UIs and REST/Thrift behind authentication (SPNEGO) and network rules
- [ ] Audit logging enabled and shipped off-host
- [ ] `hbase.coprocessor.user.enabled` reviewed (disable if users should not load coprocessors)
- [ ] Ports 16000/16010/16020/16030/2181/8080/9090 open only to needed networks

### O.6 Monitoring checklist

- [ ] JMX metrics scraped (Prometheus JMX exporter or vendor agent)
- [ ] Alerts: RS dead, RIT over threshold, `updatesBlockedTime > 0`, `compactionQueueLength` growth
- [ ] Alerts: p99 Get/Put latency, call queue length, block cache hit ratio drop
- [ ] Alerts: GC pause > 1 s, heap after GC > 80%, ZK session expiries
- [ ] Alerts: HDFS used > 70%, `oldWALs` and `archive` size growth
- [ ] Alerts: replication `ageOfLastShippedOp` above RPO
- [ ] Slow log ring buffer on; reviewed weekly
- [ ] GC logs and RS logs retained and searchable

### O.7 Cost & efficiency checklist

- [ ] Compression and block encoding on every large family
- [ ] TTLs on time-series and log data; old snapshots expired (snapshot TTL)
- [ ] Unused tables, peers and snapshots removed (H.11 waste hunt)
- [ ] Right number of RS for the region count and throughput (not "one per team")
- [ ] Analytics jobs read snapshots, not the live cluster
- [ ] Cold data exported to Parquet/Iceberg on object storage
- [ ] On EMR, S3 storage mode for clusters that can scale compute down (Managed-service only)
- [ ] On Bigtable, autoscaling and SSD vs HDD chosen by access pattern (Managed-service only)
- [ ] Off-peak compaction window used so peak capacity is not oversized

### O.8 Tools

| Tool | Use | Label |
|---|---|---|
| `hbase shell` | Admin and data commands | built-in |
| Web UIs (16010 Master, 16030 RS) | Status, regions, tasks, debug dumps | built-in |
| `hbase hbck` / HBCK2 | Consistency report / repair | built-in / External tool (OSS) |
| `RegionMover`, `graceful_stop.sh` | Drain and move regions | built-in |
| `ExportSnapshot`, `CopyTable`, `HashTable`/`SyncTable`, `VerifyReplication` | Copy, sync, verify | built-in |
| `hbase pe` (PerformanceEvaluation), `ltt` (LoadTestTool) | Benchmarks | built-in |
| `hbase hfile` | Inspect HFiles | built-in |
| `hbase wal` | Inspect WALs | built-in |
| YCSB | Workload benchmark | External tool (OSS) |
| Apache Phoenix | SQL + secondary indexes | External tool (OSS) |
| Prometheus JMX exporter + Grafana | Metrics and dashboards | External tool (OSS) |
| Cloudera Manager | Cluster management | External tool (commercial) |
| Amazon CloudWatch (EMR), Azure Monitor (HDInsight), Cloud Monitoring (Bigtable) | Metrics | Managed-service only |

**Official docs:** [HBase shell](https://hbase.apache.org/book.html#shell) · [Default configuration](https://hbase.apache.org/book.html#hbase_default_configurations) · [Recommended configurations](https://hbase.apache.org/book.html#recommended_configurations) · [Security](https://hbase.apache.org/book.html#security) · [HBase tools and utilities](https://hbase.apache.org/book.html#tools)

---

## Sources

All accessed 2026-12-17.

- Apache HBase — Reference Guide (the book): https://hbase.apache.org/book.html
- Apache HBase — Downloads: https://hbase.apache.org/downloads.html
- Apache HBase — hbase-default.xml (source): https://github.com/apache/hbase/blob/master/hbase-common/src/main/resources/hbase-default.xml
- Apache HBase — Release notes and changes (dist): https://downloads.apache.org/hbase/
- Apache HBase — JIRA: https://issues.apache.org/jira/projects/HBASE
- Apache HBase — Operator tools / HBCK2 README: https://github.com/apache/hbase-operator-tools/tree/master/hbase-hbck2
- Apache HBase — hbase-connectors (Spark, Kafka): https://github.com/apache/hbase-connectors
- Apache Phoenix — Home and docs: https://phoenix.apache.org/
- Apache ZooKeeper — Administrator's Guide: https://zookeeper.apache.org/doc/current/zookeeperAdmin.html
- Apache Hadoop — HDFS Short-Circuit Local Reads: https://hadoop.apache.org/docs/stable/hadoop-project-dist/hadoop-hdfs/ShortCircuitLocalReads.html
- AWS — Amazon EMR Release Guide, Apache HBase: https://docs.aws.amazon.com/emr/latest/ReleaseGuide/emr-hbase.html
- AWS — Amazon EMR, HBase on Amazon S3: https://docs.aws.amazon.com/emr/latest/ReleaseGuide/emr-hbase-s3.html
- Microsoft — Azure HDInsight, What is Apache HBase: https://learn.microsoft.com/azure/hdinsight/hbase/apache-hbase-overview
- Microsoft — Azure HDInsight 5.1 component versions: https://learn.microsoft.com/azure/hdinsight/hdinsight-5x-component-versioning
- Google Cloud — Bigtable HBase client for Java: https://cloud.google.com/bigtable/docs/hbase-bigtable
- Google Cloud — Bigtable differences from HBase: https://cloud.google.com/bigtable/docs/hbase-differences
- Google Cloud — Bigtable Key Visualizer: https://cloud.google.com/bigtable/docs/keyvis-overview
- Cloudera — Cloudera Operational Database / HBase docs: https://docs.cloudera.com/
- Prometheus — JMX exporter: https://github.com/prometheus/jmx_exporter
- OpenTelemetry — Java agent: https://opentelemetry.io/docs/zero-code/java/agent/
- YCSB — Yahoo! Cloud Serving Benchmark: https://github.com/brianfrankcooper/YCSB

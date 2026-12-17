# Qdrant — Architecture, Configuration & Efficiency Guide

> Commands reference: [../qdrant.md](../qdrant.md)
> Versions covered: Qdrant 1.20.x (current 1.20.4, released 2026-12-15). 1.19.x and 1.18.x are noted where behaviour changed (memory tiers, quotas, internal auth, audit logs). Older features carry the version that introduced them (for example scalar quantization 1.1, JWT RBAC 1.9, Query API 1.10, `is_tenant` 1.11).
> Editions / services: Qdrant open source (Apache-2.0) self-hosted as a binary, Docker image or Helm chart; Qdrant Cloud managed clusters on AWS, GCP and Azure (Free, Standard and Premium tiers); Qdrant Hybrid Cloud (your Kubernetes, managed through the Qdrant Cloud control plane); Qdrant Private Cloud (your Kubernetes, no link to Qdrant Cloud); Qdrant Edge (embedded, on-device).
> Last verified: 2026-12-17 (versions, the full `config/config.yaml` at tag v1.20.4, HNSW and sparse indexing, quantization, memory tiers, capacity-planning formulas, distributed deployment, consistency, multitenancy, snapshots, security, monitoring metrics and Qdrant Cloud features checked against qdrant.tech/documentation and github.com/qdrant/qdrant on this date)

**How to read this guide.** Every feature carries one label:
`Native` (in the open-source Qdrant server) · `Native (paid edition / license)` (needs a paid Qdrant Cloud tier, Hybrid Cloud or Private Cloud contract) · `Managed-service only` (Qdrant Cloud only, not available when you self-host) · `External tool (OSS)` · `External tool (commercial)`.
"Default" always means the documented out-of-the-box value. "Starting point" is a rule of thumb to begin load testing from, never a promise of the best value.

**Where this guide fits.** [../qdrant.md](../qdrant.md) teaches the commands: creating collections, upserting points, the Query API, filters, payload indexes, the Python client and hybrid search (its §1–§12). This guide does not repeat them. It explains how Qdrant works inside, which settings change cost and speed, how to run it in production, and how to find waste. When a command is needed here it is shown once, in the FoodRun context, and the command file is linked for the basics.

**The FoodRun running example.** FoodRun is a made-up food-delivery app. Two collections are used throughout:

| Collection | One point is | Vectors | Payload fields (indexed) |
|---|---|---|---|
| `menu_items` | One dish on a restaurant's menu | `dish` (dense, 768 dims, cosine, from the dish name + description) and `bm25` (sparse, keyword weights) | `city` (keyword, tenant-like), `cuisine` (keyword), `price_band` (integer 1–4), `is_veg` (bool), `restaurant_id` (keyword or uuid), `rating` (float), `location` (geo) |
| `restaurant_reviews` | One customer review of a restaurant | `review` (dense, 384 dims, cosine) | `restaurant_id`, `city`, `rating` (integer 1–5), `created_at` (datetime) |

The flagship query is the customer typing **"spicy vegan noodles near me"**: dense search for meaning ("spicy" ≈ "chilli", "noodles" ≈ "ramen"), sparse search for exact words, a filter on `city` and `is_veg`, then a boost for highly rated dishes close to the customer.

---

## ⚡ Efficiency at a Glance

The question this guide answers: *how do I make Qdrant answer semantic and hybrid searches fast enough, on the least RAM, the fewest nodes and the least disk, with nothing idle or over-provisioned?* In a vector database RAM is the bill, so most levers below are about keeping less in RAM without hurting recall. These are the levers, roughly in order of impact.

| Lever | What it saves | Type (Native/Paid/Managed/External) | Where configured | Section |
|---|---|---|---|---|
| Quantize vectors (TurboQuant `bits4`/`bits8`, scalar int8, binary) with the quantized copy `pinned` in RAM and the full vectors `cold` on disk, plus rescoring | RAM: 4× (int8) to 8× (turbo4) to 32× (binary) less vector memory; a 1M × 768 collection at RF 2 drops from ~5.7 GB to ~0.7 GB of vector RAM | Native | Collection `quantization_config`; vector `memory` tier | E, F, H |
| Memory tiers (`pinned` / `cached` / `cold`) per component (1.19+) instead of "everything in RAM" | RAM for payload, original vectors and indexes you rarely read | Native | Collection `vectors`, `hnsw_config`, `payload`, sparse index `memory` | A, E |
| Create payload indexes for every filtered field **before** bulk ingest | Full scans on filtered search; an HNSW rebuild later | Native | `PUT /collections/<c>/index` | F, N |
| One collection with a tenant field (`is_tenant: true`) and `payload_m` instead of a collection per tenant | Per-collection overhead (segments, WAL, threads, files); avoids the 1,000-collection limit | Native | Payload index schema; `hnsw_config {m: 0, payload_m: 16}` | F, G, H |
| Bulk load with indexing deferred (`indexing_threshold: 0` or high `m: 0`), then re-enable | Repeated HNSW rebuilds during ingest; CPU and disk I/O | Native | Collection `optimizers_config` / `hnsw_config` | F, M |
| Batch upserts (for example 256–1,000 points per request) over gRPC with parallel workers | Network round trips, WAL fsyncs, request overhead | Native | Client `upload_points` / `upsert`; port 6334 | D, F |
| Right-size `m` and `ef_construct` (or `indexing_effort`) and set `hnsw_ef` per query | Index RAM (`m` drives graph size) and build CPU; query latency | Native | `hnsw_config`; search `params.hnsw_ef` | C, F |
| Local NVMe SSD (≥50k IOPS) when vectors or payload are `cold` / on disk | Latency; avoids buying RAM to hide a slow network disk | Native (choice of infra) | Node / storage class | B, H |
| Fewer, bigger segments for read-heavy collections (`default_segment_number`, `max_segment_size_kb`) | Search fan-out per shard; CPU per query | Native | `optimizers_config` | F, M |
| `shard_number` sized for growth at creation (resharding is Cloud-only) | Recreating the collection later; idle shards now | Native (resharding: Managed-service only) | Collection `shard_number` | G |
| Replication factor 2 only where an outage costs money; RF 1 + snapshots for rebuildable collections | Half the RAM and disk for collections you can re-embed | Native | Collection `replication_factor` | G, H |
| Strict mode (`unindexed_filtering_retrieve: false`, `max_query_limit`, `max_timeout`) | Runaway queries that scan everything; noisy neighbours | Native (on by default in Qdrant Cloud) | Collection `strict_mode_config` | C, I, N |
| Global memory and disk quotas (1.19+) | OOM kills; full disks that stop writes | Native | `storage.quotas`, `PUT /quotas` | C, H |
| Snapshots to S3 / GCS / Azure object storage instead of extra replicas as "backup" | Disk spent on replicas used as backups | Native (S3 1.10, GCS/Azure 1.20) | `storage.snapshots_config` | G, K |
| Qdrant Cloud scaling, scheduled backups and suspension of idle free clusters | Manual resizing; paying for idle capacity | Managed-service only | Cloud console / API / Terraform | G, H |
| Long-lived client per process (HTTP keep-alive or one gRPC channel) | TCP/TLS handshakes; server worker threads | Native (official clients) | Client constructor | D |

---

## Table of Contents

- [⚡ Efficiency at a Glance](#-efficiency-at-a-glance)
- [Table of Contents](#table-of-contents)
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

Qdrant is a single Rust binary. There is no separate coordinator, no JVM and no external metadata store. Each node stores some shards of each collection, serves the REST API (port 6333) and the gRPC API (port 6334), and, in a cluster, talks to its peers over an internal gRPC port (6335) and agrees on cluster metadata with the Raft consensus protocol.

### A.1 The building blocks, from big to small

| Level | What it is | FoodRun example | Notes |
|---|---|---|---|
| Cluster | One or more peers (nodes) sharing Raft metadata | `foodrun-search` cluster, 3 nodes | Single-node mode needs no cluster config |
| Collection | A named set of points with the same vector config | `menu_items`, `restaurant_reviews` | Aliases point to collections (see [../qdrant.md](../qdrant.md) §4) |
| Shard | A slice of a collection's points; the unit of distribution and replication | `menu_items` has 6 shards over 3 nodes | Number fixed at creation unless you reshard (Cloud) |
| Replica | A copy of a shard on another peer | RF 2 → each shard lives on 2 nodes | Replicas are states: `Active`, `Dead`, `Partial`, `Initializing`, `Listener`, … |
| Segment | An independent mini-index inside a shard: its own vectors, payload, ID tracker and HNSW graph | 2–8 segments per shard | Appendable segments take new writes; optimized ones are read-only |
| Point | id + one or more named vectors + JSON payload | One dish | Ids are unsigned integers or UUIDs |

### A.2 Process and threads

Qdrant runs as one process per node. Inside it, work is split across separate thread pools so that indexing does not starve searches:

| Pool / runtime | What runs on it | Controlled by | Default |
|---|---|---|---|
| HTTP (actix) workers | REST request handling | `service.max_workers` | `0` = available cores minus one, minimum 1 |
| gRPC (tonic / tokio) runtime | gRPC request handling | Shares the async runtime ⚠️ VERIFY exact sizing knob | Number of cores |
| Search runtime | Executing searches across segments | `storage.performance.max_search_threads` | `0` = auto selection |
| Optimizer threads | Merging, vacuuming and indexing segments | `storage.performance.optimizer_cpu_budget`, `storage.optimizers.max_optimization_threads` | budget `0` = auto (keeps 1+ CPUs unallocated; negative = subtract that many CPUs); threads `null` = no limit per shard, `0` = optimizations disabled |
| HNSW build threads | Building one HNSW graph in parallel | `storage.hnsw_index.max_indexing_threads` | `0` = auto (the config file recommends 8–16 max) |
| Updates to replicas | Applying writes to shard replicas | `storage.update_concurrency`, `storage.performance.update_rate_limit` | `null` = maximum concurrency / auto rate limit |
| Consensus | Raft ticks and metadata log | `cluster.consensus.tick_period_ms` | `100` ms |

The practical rule: on a node that serves searches, keep indexing from taking every core. `optimizer_cpu_budget` (0 means "auto, leave some for search") and `max_indexing_threads` are the two knobs.

### A.3 Storage engine and on-disk format

Each shard is a directory under `storage/collections/<collection>/<shard_id>/` holding a **WAL** and a set of **segments**.

| Component | On-disk structure | Default memory tier (1.19+) | Notes |
|---|---|---|---|
| Write-ahead log (WAL) | Append-only segments of `wal_capacity_mb` (32 MB) | n/a (disk) | Every update is written here first; replayed after a crash |
| Dense vectors (original) | Memory-mapped files (mmap) per segment | `cached` (page cache, preloaded) ⚠️ VERIFY: the server default is `memory: null`, meaning "decided by Qdrant" | Vector storage accepts `cold` (mmap, not preloaded) or `cached` |
| Quantized vectors | Separate mmap file | follows the vector config; set `pinned` for speed ⚠️ VERIFY default tier | Used for the first pass of search, then rescored |
| HNSW graph | Graph links file | `cached` | `inline_storage` (1.20) stores quantized vectors inside the graph for fewer random reads on disk |
| Payload | Gridstore (Qdrant's own key-value store) | `cold` (accepts `cold` or `cached`) | Read only for filters without an index and for results |
| Payload indexes | Per-field index files (keyword, integer, float, bool, geo, datetime, uuid, text) | `pinned` | Roughly 2× the field data size in RAM |
| ID tracker | Maps external ids to internal offsets, plus versions | `pinned` | ~52 bytes per point per replica |
| Sparse vector index | Inverted index | `pinned` | `cached` or `cold` for large sparse data |

**Appendable vs non-appendable segments.** New points go to an appendable segment that has no HNSW graph yet (search there is brute force). When a segment grows past `indexing_threshold_kb` (default 10,000 KB) the optimizer builds an HNSW graph into a new, non-appendable segment and swaps it in. Deletes only mark points as deleted; the **vacuum optimizer** rewrites a segment once more than `deleted_threshold` (20%) of its points are deleted. The **merge optimizer** keeps the number of segments near `default_segment_number`.

### A.4 Write path

1. A client sends `PUT /collections/menu_items/points` (or gRPC `Upsert`).
2. The receiving node routes each point to its shard (hash of the id, or the `shard_key` with custom sharding).
3. On the shard's replicas, the update is appended to the **WAL**. With `wait=true` the call returns after the update is applied; with `wait=false` it returns after the WAL write is acknowledged.
4. The update queue applies it to the appendable segment (vectors, payload, payload indexes, ID tracker).
5. In the background, optimizers index, merge and vacuum segments. Data is flushed from memory to disk every `flush_interval_sec` (5 s).
6. In a cluster, the leader replica forwards the write to the other replicas. `write_consistency_factor` (default 1) says how many replicas must confirm before the client gets success. The `ordering` parameter (`weak` default, `medium`, `strong`) controls whether concurrent writes to the same point are serialized through a leader.

### A.5 Read (query) path and lifecycle

1. The client sends a Query API request (for example a hybrid `prefetch` + `fusion` query, see [../qdrant.md](../qdrant.md) §6 and §10).
2. The receiving node fans the request out to one replica of every shard (or to the shard keys named in the request). The `consistency` read parameter (default `1`) says how many replicas must answer.
3. Inside a shard, every segment is searched in parallel on the search runtime:
   - The **query planner** estimates how many points match the filter (using payload index cardinality). If very few match, it skips HNSW and scores those points directly (exact, using the payload index). If many match, it walks the **filterable HNSW** graph and checks the filter as it goes.
   - With quantization, the first pass scores compressed vectors, takes `limit × oversampling` candidates, then **rescores** them with the original vectors (from page cache or disk).
4. Each segment returns its top `limit`; the shard merges them; the receiving node merges shard results, applies fusion (RRF / DBSF) and formula scoring, then fetches payload for the final points (only the fields requested by `with_payload`).

### A.6 Memory model

Qdrant has no single "buffer pool" setting. Memory is:

- **Pinned data** (ID tracker, payload indexes, `pinned` vectors / quantized vectors / sparse indexes). This must fit in RAM.
- **Page cache** for mmap files (`cached` and `cold` tiers). The OS manages it. Under pressure the kernel evicts pages, which turns into disk reads (major page faults), not crashes.
- **Working memory** for queries, optimizations (building a new segment needs room for the old and new copy) and the update queue.

Because so much lives in the page cache, the `memory_resident_bytes` metric understates the real working set. Container memory limits count page cache too, which is why Qdrant pods are often OOM-killed when the limit is set to "just the pinned data". See E and N.3.

### A.7 Indexes

| Index | Purpose | Default | Introduced |
|---|---|---|---|
| HNSW (dense) | Approximate nearest neighbour graph | `m: 16`, `ef_construct: 100`, `full_scan_threshold_kb: 10000` | 1.0 |
| Filterable HNSW | Extra graph links per value of indexed payload fields so filtered search stays connected | Built for indexed payload fields when `payload_m` / `m` allow | 1.0 |
| ACORN | Search algorithm for strict filters that explores neighbours-of-neighbours | Off; per query `params.acorn` | 1.16 |
| Sparse inverted index | Exact search on sparse vectors (dot product) | `pinned` tier; optional `modifier: idf` | 1.7 (IDF 1.10) |
| Payload indexes | keyword, integer, float, bool, geo, datetime (1.8), uuid (1.11), full-text (BM25 scoring 1.20) | None until you create them | various |
| Multivector (late interaction, e.g. ColBERT) | MaxSim over many vectors per point | Off; `multivector_config` | 1.10 ⚠️ VERIFY |

### A.8 Replication and sharding

- **Automatic sharding:** points are hashed by id across `shard_number` shards. Default `shard_number` is the number of nodes when the collection is created (from 1.20 the auto choice is 2 shards per node on clusters of 3+ nodes).
- **Custom sharding** (1.7): you create shards per `shard_key` (for example per FoodRun city or per large tenant) and every write and query names a key.
- **Replication:** `replication_factor` (default 1) copies of each shard on different peers. Writes go to all active replicas; a replica that misses writes is marked `Dead`, stops receiving queries and is recovered automatically by a shard transfer (`wal_delta` by default for automatic recovery since 1.9).
- **Raft** only manages metadata (collections, shard placement, replica states). Point data is not replicated through Raft.

### A.9 Consistency model

| Knob | Where | Values | Default | Effect |
|---|---|---|---|---|
| `write_consistency_factor` | Collection | integer ≤ RF | 1 | Replicas that must confirm a write |
| `ordering` | Per write request | `weak`, `medium`, `strong` | `weak` | `strong` routes through a leader for total order per point |
| `consistency` | Per read request | integer, `majority`, `quorum`, `all` | `1` | Replicas that must answer a read; differences are resolved by taking the newest |
| `wait` | Per write request | `true` / `false` | `false` in REST ⚠️ VERIFY per client | Whether the call waits until the update is applied |

Qdrant is not transactional. There are no multi-point transactions, no locks visible to clients and no read-your-writes guarantee across replicas unless you use `wait=true` plus a stronger read `consistency`.

### A.10 Deployment shapes

| Shape | Who runs it | Label |
|---|---|---|
| Single node (binary or Docker) | You | Native |
| Self-hosted cluster (Docker / VMs / Helm chart) | You | Native |
| Qdrant Kubernetes Operator in your cluster, managed from Qdrant Cloud (Hybrid Cloud) | Shared | Native (paid edition / license) |
| Qdrant Private Cloud (Operator, fully disconnected) | You, with a commercial licence | Native (paid edition / license) |
| Qdrant Cloud managed cluster (AWS / GCP / Azure) | Qdrant | Managed-service only |
| Qdrant Edge (embedded in an app or device) | You | ⚠️ VERIFY licence and GA status |
| In-memory / local mode in the Python client (`:memory:` or a path) | You, for tests | Native (client feature, no server) |

### A.11 Architecture diagram

```mermaid
flowchart LR
    subgraph Client["FoodRun services"]
        API["search-api (gRPC client, one channel)"]
        ETL["menu-embedder job (batch upserts)"]
    end
    subgraph Node1["Qdrant node 1"]
        R1["REST :6333 / gRPC :6334"]
        S1["Shard 1 (primary)\nWAL → segments\nHNSW + payload indexes"]
        S2r["Shard 2 (replica)"]
    end
    subgraph Node2["Qdrant node 2"]
        R2["REST :6333 / gRPC :6334"]
        S2["Shard 2 (primary)"]
        S1r["Shard 1 (replica)"]
    end
    API -->|query| R1
    ETL -->|upsert| R2
    R1 --> S1
    R1 -->|fan-out over :6335| S2
    R2 --> S2
    S1 -. replicate writes .-> S1r
    S2 -. replicate writes .-> S2r
    Node1 <-->|Raft metadata :6335| Node2
    S1 -->|snapshots| OBJ[("S3 / GCS / Azure Blob")]
```

**Official docs:** https://qdrant.tech/documentation/concepts/storage/ · https://qdrant.tech/documentation/concepts/indexing/ · https://qdrant.tech/documentation/concepts/optimizer/ · https://qdrant.tech/documentation/guides/distributed_deployment/

---

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Use it for | Label | Notes |
|---|---|---|---|
| Docker image `qdrant/qdrant:<version>` | Local dev, single-node prod, Compose | Native | Pin a version tag; never `latest` in prod. The `-unprivileged` image variant runs as a non-root user |
| Pre-built binary (GitHub releases) | VMs, bare metal | Native | Linux x86_64 / aarch64, macOS, Windows ⚠️ VERIFY current target list |
| Build from source (`cargo build --release`) | Custom CPU flags, debugging | Native | Needs Rust toolchain, protobuf compiler |
| Helm chart `qdrant/qdrant` (repo `https://qdrant.github.io/qdrant-helm`) | Self-hosted Kubernetes | External tool (OSS) | StatefulSet + headless service; one pod per node |
| Qdrant Kubernetes Operator | Hybrid Cloud / Private Cloud | Native (paid edition / license) | Handles rolling restarts, scaling, backups |
| Qdrant Cloud | No ops | Managed-service only | Free tier for testing; Standard / Premium for prod |
| Python client local mode (`QdrantClient(":memory:")` or `path=`) | Unit tests | Native (client) | Not the real engine; no HNSW, no clustering. See [../qdrant.md](../qdrant.md) §3 |

### B.2 Supported versions and upgrade path

- Qdrant ships a minor release roughly every 1–3 months and patch releases in between. Only the latest minor gets regular fixes ⚠️ VERIFY official support window (there is no published LTS policy for the open-source server).
- **Upgrade one minor version at a time** (1.18 → 1.19 → 1.20). Storage is migrated on startup and snapshots restore only on the same or the next minor version.
- 1.20.2 added support for downgrading from 1.21; in general, downgrades are not supported unless the release notes say so.
- Qdrant Cloud upgrades clusters for you (rolling, no downtime when RF ≥ 2). Managed-service only.

### B.3 Config file locations and load order

Qdrant reads configuration from several layers. Later layers override earlier ones:

| Order | Source | Typical path / form |
|---|---|---|
| 1 | Built-in defaults | compiled into the binary |
| 2 | `config/config.yaml` | Shipped in the image at `/qdrant/config/config.yaml` |
| 3 | `config/{RUN_MODE}.yaml` | `RUN_MODE=production` in the Docker image → `config/production.yaml` |
| 4 | `config/local.yaml` | Your local overrides |
| 5 | `--config-path <file>` | Explicit file passed on the command line |
| 6 | Environment variables `QDRANT__<SECTION>__<KEY>` | Highest priority. Double underscore between levels |

The config is validated at startup; an unknown or invalid value stops the server with an error in the log. Most settings need a **restart**. Collection-level settings (HNSW, optimizers, quantization, replication, strict mode) are changed live through the API instead (see C.0).

### B.4 Environment variables you will actually use

| Variable | Equivalent YAML | FoodRun use |
|---|---|---|
| `QDRANT__SERVICE__API_KEY` | `service.api_key` | Read-write key for the embedder job |
| `QDRANT__SERVICE__READ_ONLY_API_KEY` | `service.read_only_api_key` | Key for the search API |
| `QDRANT__SERVICE__ENABLE_TLS` | `service.enable_tls` | `true` in prod |
| `QDRANT__CLUSTER__ENABLED` | `cluster.enabled` | `true` for the 3-node cluster |
| `QDRANT__STORAGE__STORAGE_PATH` | `storage.storage_path` | `/qdrant/storage` (mounted volume) |
| `QDRANT__STORAGE__SNAPSHOTS_PATH` | `storage.snapshots_path` | `/qdrant/snapshots` |
| `QDRANT__LOG_LEVEL` | `log_level` | `INFO` (use `DEBUG` only briefly) |
| `QDRANT__TELEMETRY_DISABLED` | `telemetry_disabled` | `true` if policy forbids anonymous usage stats |
| `RUN_MODE` | selects `config/{RUN_MODE}.yaml` | `production` |

> ⚠️ Danger: a self-hosted Qdrant with no `api_key` accepts any request from anyone who can reach port 6333, including `DELETE /collections/menu_items`. The default bind address is `0.0.0.0`. Never publish 6333/6334 to the internet without a key and TLS.

### B.5 Docker Compose (single node, prod-like)

```yaml
# docker-compose.yml — FoodRun single-node Qdrant
services:
  qdrant:
    image: qdrant/qdrant:v1.20.4-unprivileged   # pin the version
    restart: unless-stopped
    ports:
      - "127.0.0.1:6333:6333"   # REST, bound to localhost only
      - "127.0.0.1:6334:6334"   # gRPC
    environment:
      QDRANT__SERVICE__API_KEY: ${QDRANT_API_KEY}            # from .env / secret store
      QDRANT__SERVICE__READ_ONLY_API_KEY: ${QDRANT_RO_KEY}
      QDRANT__STORAGE__SNAPSHOTS_PATH: /qdrant/snapshots
      QDRANT__LOG_LEVEL: INFO
    volumes:
      - qdrant_storage:/qdrant/storage
      - qdrant_snapshots:/qdrant/snapshots
      - ./config/production.yaml:/qdrant/config/production.yaml:ro
    ulimits:
      nofile: { soft: 65535, hard: 65535 }   # many segment files are open at once
    deploy:
      resources:
        limits:
          memory: 8g     # leave room for page cache, see E.1
volumes:
  qdrant_storage:
  qdrant_snapshots:
```

### B.6 Kubernetes (Helm) essentials

```bash
helm repo add qdrant https://qdrant.github.io/qdrant-helm
helm repo update
helm upgrade --install qdrant qdrant/qdrant \
  --namespace <namespace> --create-namespace \
  --set replicaCount=3 \
  --set image.tag=v1.20.4 \
  --set persistence.size=<disk-size>Gi \
  --set persistence.storageClassName=<fast-local-ssd-class> \
  --set apiKey=true \
  -f values-foodrun.yaml
```

```yaml
# values-foodrun.yaml (excerpt — check key names against the chart's values.yaml)
config:
  cluster:
    enabled: true
  service:
    enable_tls: false        # terminate TLS at the ingress OR enable here; see I.3
  storage:
    performance:
      optimizer_cpu_budget: -1   # keep one more CPU free for search
resources:
  requests: { cpu: "4", memory: "16Gi" }
  limits:   { memory: "16Gi" }   # set requests = limits for memory; no CPU limit avoids throttling
podDisruptionBudget:
  enabled: true
  maxUnavailable: 1
```

Kubernetes rules that matter for Qdrant:

- Use a **StatefulSet** with one PersistentVolume per pod. Shards are bound to peers; a pod that comes back with an empty disk is a new peer.
- Prefer local NVMe or a high-IOPS storage class. A network disk with a few thousand IOPS makes `cold` / on-disk storage very slow (see H.8).
- Spread pods across zones with anti-affinity; with RF 2 a whole-zone failure then leaves one copy of every shard.
- Set `vm.max_map_count` high enough on nodes (Qdrant maps many files) ⚠️ VERIFY Qdrant's recommended value; watch `process_open_mmaps` vs `system_max_mmaps` (J.2).

### B.7 Dev, staging and prod differences

| Setting | Local dev | Staging | Prod |
|---|---|---|---|
| Deployment | Docker, single node | Same topology as prod, smaller nodes | 3+ nodes, RF 2, zone spread |
| `api_key` / TLS | Optional (bind 127.0.0.1) | Required | Required + read-only key + JWT for tenants |
| Data | 10k sample dishes | Full copy or 10% sample | Full |
| Quantization | Off (simpler) | Same as prod | On (turbo4 / int8) |
| Snapshots | None | Daily | Scheduled + object storage + restore drill |
| Strict mode | Off | On | On |
| Log level | `DEBUG` when needed | `INFO` | `INFO`, JSON format |

### B.8 Validate the install

```bash
# 1. Liveness / readiness (no auth needed, 1.5+)
curl -s http://<host>:6333/healthz
curl -s http://<host>:6333/readyz

# 2. Version and build
curl -s -H "api-key: <api-key>" http://<host>:6333/ | jq

# 3. Cluster status (peers, leader, consensus state)
curl -s -H "api-key: <api-key>" http://<host>:6333/cluster | jq '.result'

# 4. The key is really enforced (should return 401/403)
curl -s -o /dev/null -w '%{http_code}\n' http://<host>:6333/collections

# 5. Metrics endpoint answers
curl -s -H "api-key: <api-key>" http://<host>:6333/metrics | head -20
```

**Official docs:** https://qdrant.tech/documentation/guides/installation/ · https://qdrant.tech/documentation/guides/configuration/ · https://github.com/qdrant/qdrant-helm

---

## C. Configuration Reference

All values below come from `config/config.yaml` at tag v1.20.4 unless marked otherwise. Sizes in the optimizer and HNSW sections are in **kilobytes of vector data**, where the config notes that 1 KB ≈ one 256-dimension float vector.

### C.0 Where settings live

| Layer | How you set it | Change scope |
|---|---|---|
| Node config (`config.yaml`, `production.yaml`, `local.yaml`) | Edit file, mount into the container | `restart` |
| Environment variables `QDRANT__…` | Container / systemd env | `restart` |
| Collection defaults (`storage.collection`, `storage.hnsw_index`, `storage.optimizers`) | Node config | `restart`; only affect collections created afterwards |
| `storage.optimizers_overwrite` | Node config | `restart`; overrides the optimizer config of **all** collections on that node |
| Collection config (HNSW, optimizers, quantization, vectors' memory tier, replication, strict mode) | `PUT /collections/<c>` / `PATCH /collections/<c>` | `dynamic` (may trigger re-optimization / re-index in the background) |
| Collection shape (`shard_number`, vector size, distance, sharding method) | Only at creation | `not configurable` after creation (recreate, or reshard on Cloud) |
| Payload indexes | `PUT /collections/<c>/index` | `dynamic` (index built in the background) |
| Query parameters (`hnsw_ef`, `exact`, `quantization.rescore`, `oversampling`, `acorn`, `consistency`, `timeout`) | Per request | `session-level` (per request) |
| Cluster-wide quotas | `PUT /quotas` (1.19+), seeded from `storage.quotas` on first start | `dynamic` |
| Qdrant Cloud cluster config (node size, count, some DB settings) | Cloud console / API | `managed-service only` |
| Qdrant Cloud internals (storage paths, ports, TLS) | — | `not configurable (managed)` |

### C.1 Memory

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Collection `vectors.<name>.memory` | Memory tier of original dense vectors | `cold` / `cached` | `null` = Qdrant decides (1.19+); deprecated `on_disk` maps to it | `cold` when quantization is pinned; `cached` without quantization | dynamic | RAM vs latency of rescoring | Vectors don't fit in RAM | `cold` makes rescoring read from disk |
| `quantization_config.<type>.memory` (formerly `always_ram`) | Tier of quantized vectors | `cold` / `cached` / `pinned` | ⚠️ VERIFY default tier | `pinned` | dynamic | First-pass search speed | Always set explicitly | Pinned RAM ∝ points × compressed size |
| `hnsw_config.memory` | Tier of HNSW graph | `cold` / `cached` / `pinned` | `cached` (1.19+); deprecated `on_disk: false` | `cached` | dynamic | Graph traversal speed | Graph bigger than spare RAM → `cold` | `cold` = many random reads per query |
| `storage.payload.memory` / collection payload `memory` | Tier of payload storage | `cold` / `cached` | `cold` (1.19+); deprecated `on_disk_payload: true` | `cold` | restart (node default) / dynamic (collection) | Payload fetch for results, unindexed filters | Big result sets with full payload | `cached` ≈ 3× the payload size in RAM |
| Payload index `on_disk` / memory tier | Payload index tier | bool / tier | in RAM (`pinned`) | in RAM for filter fields | dynamic (recreate index) | Filter speed | Very large keyword/text indexes | On-disk index slows filters |
| Sparse index `memory` | Sparse inverted index tier | `cold` / `cached` / `pinned` | `pinned` | `pinned` until it is big | dynamic | BM25 / SPLADE speed | Large text corpora | `cold` adds disk reads |
| `storage.low_memory_mode` | Load-time recovery from OOM crash loops | `disabled` / `no_resident` / `no_populate` | `disabled` (1.20) | `disabled` | restart | Startup memory | Node crash-loops on OOM | Slower until you fix sizing and turn it off |
| `storage.quotas.max_resident_memory_percent` | Reject writes when RSS is above % of RAM / cgroup limit | % | `null` (quotas off) (1.19+) | 80–85 ⚠️ VERIFY guidance | restart to seed, then `PUT /quotas` (dynamic) | Prevents OOM from ingest | Any node near its memory limit | Writes fail with quota errors |
| Strict mode `max_resident_memory_percent` | Old per-collection memory cap | % | — | Don't use | dynamic | — | — | Deprecated in 1.19; use quotas |

```yaml
# FoodRun: menu_items memory layout (collection create / update body)
# turbo4 quantized copy pinned in RAM, originals on disk, graph in page cache
vectors:
  dish: { size: 768, distance: Cosine, memory: cold }
quantization_config:
  turbo: { bits: bits4, memory: pinned }     # ⚠️ VERIFY exact field names for turbo in your client version
hnsw_config: { m: 16, memory: cached }
sparse_vectors:
  bm25: { modifier: idf, index: { memory: pinned } }
```

### C.2 CPU / Parallelism

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `storage.performance.max_search_threads` | Threads for search | threads | `0` = auto | `0` | restart | Search throughput | Rarely; to reserve CPU for something else | Too low = queued searches |
| `storage.performance.optimizer_cpu_budget` | CPUs per optimization job | CPUs (negative = "all but N") | `0` = auto, keeps 1+ CPUs free | `0`; `-2` on search-heavy nodes | restart | Indexing speed vs search latency | Search p99 spikes during indexing | Less budget = slower indexing |
| `storage.optimizers.max_optimization_threads` | Concurrent optimization jobs per shard | jobs | `null` = no limit (`0` disables optimizations) | `null`; `1` on small nodes | restart (node) / dynamic (collection) | CPU, disk I/O | Small nodes overloaded by merges | `0` leaves segments un-indexed |
| `storage.hnsw_index.max_indexing_threads` | Threads building one HNSW graph | threads | `0` = auto | 8–16 (config advice) | restart / dynamic per collection | Build speed and graph quality | Large machines (>16 cores) | Too many threads can build worse graphs |
| `storage.performance.async_scorer` | io_uring-based rescoring (Linux) | bool | `false` | `false`; test `true` with `cold` vectors on NVMe | restart | Rescoring latency from disk | Vectors on disk | Kernel support needed |
| `storage.performance.io_uring` | Use io_uring for components read from disk | unset / `disabled` / `auto` | unset (immutable vector storages follow `async_scorer`) (1.19+) | `auto` with cold components on NVMe ⚠️ VERIFY | restart | Disk read latency | Cold payload / vectors | Linux only |

```yaml
# production.yaml — search-heavy FoodRun node (16 vCPU)
storage:
  performance:
    max_search_threads: 0
    optimizer_cpu_budget: -2      # always leave 2 CPUs (plus the auto reserve) for search
  hnsw_index:
    max_indexing_threads: 8
```

### C.3 Connections

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `service.host` | Bind address for REST and gRPC | IP | `0.0.0.0` | Private IP / `127.0.0.1` | restart | Exposure | Always in prod | — |
| `service.http_port` | REST port | port | `6333` | `6333` | restart | — | Port clash | — |
| `service.grpc_port` | gRPC port (`null` disables) | port | `6334` | `6334` | restart | — | Disable if unused | — |
| `service.max_request_size_mb` | Max REST request body | MB | `32` | `32`; raise for large batches | restart | Memory per request | Batch upserts rejected as too large | Big requests = memory spikes |
| `service.http_keep_alive_timeout_sec` | Idle keep-alive on server side | s | `5` | `5`–`30` | restart | Reconnect rate | Clients behind LB see resets | More idle sockets |
| `service.enable_cors` | CORS headers on REST | bool | `true` | `false` unless a browser calls Qdrant | restart | Browser access | Prod | — |
| `cluster.p2p.port` / `cluster.p2p.host` | Internal peer port / bind host | port / IP | `6335` / `service.host` (host 1.19.2+) | Private interface | restart | Peer traffic | Separate networks | — |

```yaml
service:
  host: 10.0.1.12          # private interface only
  http_port: 6333
  grpc_port: 6334
  max_request_size_mb: 64  # FoodRun embedder sends 1,000-point batches with payload
  enable_cors: false
cluster:
  p2p: { host: 10.0.2.12, port: 6335 }
```

### C.4 Threads / Workers

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `service.max_workers` | HTTP API worker threads | threads | `0` = cores − 1, min 1 | `0` | restart | Concurrent REST requests | Very high REST concurrency with tiny requests | More threads compete with search |
| `storage.update_concurrency` | Max concurrent updates to shard replicas | count | `null` = maximum | `null` | restart | Write throughput vs CPU | Writes starve searches | Lower = slower ingest |
| `storage.performance.update_rate_limit` | Limit internal update rate in distributed mode | ops | `null` = auto | `null` | restart | Protects consensus timing | Heavy ingest breaks health checks | Slower ingest |
| `storage.performance.max_concurrent_collection_loads` / `_shard_loads` / `_segment_loads` | Startup loading parallelism | count | `1` / `1` / `8` | defaults | restart | Startup time and memory | Slow restarts on big nodes | Higher = more memory at startup |

```yaml
service:
  max_workers: 0
storage:
  update_concurrency: null
  performance:
    max_concurrent_segment_loads: 8
```

### C.5 Disk / Storage

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `storage.storage_path` | Data directory | path | `./storage` | Dedicated SSD volume | restart | Everything | Always set in prod | — |
| `storage.snapshots_path` | Local snapshot directory | path | `./snapshots` | Separate volume | restart | Disk usage | Snapshots fill data disk | — |
| `storage.temp_path` | Temp files (e.g. snapshot creation) | path | `null` = inside storage (1.3+) | Fast local scratch | restart | Disk usage | Data disk nearly full | — |
| `storage.wal.wal_capacity_mb` | Size of one WAL segment | MB | `32` | `32`; up to `128` for heavy ingest ⚠️ VERIFY | restart (node) / dynamic (collection `wal_config`) | Disk, recovery time | Very heavy writes | Bigger = more disk, longer replay |
| `storage.wal.wal_segments_ahead` | Pre-allocated WAL segments | count | `0` | `0` | restart | Write latency spikes | Rarely | Disk |
| `storage.wal.wal_retain_closed` | Closed WAL segments kept | count | `1` | `1`; more helps `wal_delta` transfers | restart | Disk; replica recovery | Frequent short node outages | More disk |
| `storage.quotas.max_disk_usage_percent` | Reject writes above this disk fill % | % | `null` | `85` | restart to seed / `PUT /quotas` | Prevents disk-full corruption | Always in prod | Writes rejected near the limit |
| `storage.quotas.release_margin_percent` | Hysteresis before accepting writes again | % points | `5` | `5` | dynamic | Flapping | Volatile usage | — |

```yaml
storage:
  storage_path: /qdrant/storage
  snapshots_path: /qdrant/snapshots
  temp_path: /scratch/qdrant-tmp
  wal: { wal_capacity_mb: 32, wal_segments_ahead: 0, wal_retain_closed: 1 }
  quotas:
    enabled: true
    max_resident_memory_percent: 85
    max_disk_usage_percent: 85
    release_margin_percent: 5
```

### C.6 Cache

Qdrant has no query-result cache and no buffer-pool size setting. "Cache" means the OS page cache over mmap files, controlled through memory tiers (C.1). See E for details.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| Memory tier `cached` on any component | Preload into page cache on load | tier | per component (C.1) | `cached` for hot data | dynamic | Warm-up time, RAM | Hot data | Competes for page cache |
| Container / VM memory headroom | Space for the page cache | GB | n/a | pinned size + hot working set + 20% | infra | Latency | Major page faults rising | Cost |
| On-disk vector prefetch (1.20) | Prefetch vectors read from disk during search | — | ⚠️ VERIFY whether configurable | — | — | Cold-read latency | — | — |

```yaml
# Nothing to set in config.yaml; tiers live in the collection config:
hnsw_config: { memory: cached }
vectors: { dish: { size: 768, distance: Cosine, memory: cached } }
```

### C.7 Query execution

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hnsw_config.m` | Graph edges per node | edges | `16` | `16`; `32` for >1,000 dims or high recall; `0` with `payload_m` for multitenancy | dynamic (rebuilds index) | Recall, graph RAM (`m × 2 × 4 B` per point) | Recall too low at acceptable `ef` | More RAM, slower build |
| `hnsw_config.ef_construct` | Build-time candidate list | count | derived from `indexing_effort`: low 64 / **medium 100** / high 200 / xhigh 400 (1.20); classic build is default again from 1.20.2 | `100`; `200` for quality | dynamic (rebuild) | Recall, build time | Recall plateau | Slower indexing |
| `hnsw_config.full_scan_threshold_kb` | Below this estimated filtered size, use exact scan instead of graph | KB | `10000` | `10000` | dynamic | Filtered query plan | Strict filters slow | Higher = more brute force |
| `hnsw_config.payload_m` | Payload-aware links per node | edges | `null` = same as `m` | `16` with `m: 0` for tenant-only search | dynamic (rebuild) | Filtered recall, RAM | Multitenancy, heavy filters | RAM |
| Search `params.hnsw_ef` | Query-time candidate list | count | = `ef_construct` ⚠️ VERIFY exact default | 64–256 | session-level | Recall vs latency | Tune per endpoint | Higher = slower |
| Search `params.exact` | Brute force | bool | `false` | `false`; `true` only for recall tests | session-level | CPU | Measuring recall | Very slow at scale |
| Search `params.quantization.rescore` / `oversampling` / `ignore` | Re-rank with originals | bool / factor | rescore on (default for binary and low-bit turbo); oversampling 1.0 ⚠️ VERIFY | `rescore: true`, `oversampling: 2.0`–`3.0` | session-level | Recall, disk reads | Recall drop after quantizing | More oversampling = more reads |
| Search `params.acorn` | ACORN for strict filters | object | off (1.16+) | Enable only on endpoints with very selective filters | session-level | Filtered recall | Recall drops with filters | Slower queries |
| `timeout` (query parameter) | Server-side query timeout | s | none ⚠️ VERIFY | `2`–`10` for user-facing search | session-level | Runaway queries | Always for public endpoints | Partial failures |

```yaml
# Collection: menu_items (PATCH /collections/menu_items)
hnsw_config: { m: 16, ef_construct: 128, full_scan_threshold_kb: 10000 }
# Request: per query
params: { hnsw_ef: 128, quantization: { rescore: true, oversampling: 2.0 } }
```

### C.8 Transactions

Qdrant has **no transactions**. Each point update is atomic; a batch is not. The nearest controls are:

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `wait` (write parameter) | Return only after update is applied | bool | `false` (REST) ⚠️ VERIFY client defaults | `true` for single-user writes; `false` for bulk loads | session-level | Read-after-write visibility | Tests, user-facing edits | Slower writes |
| `ordering` (write parameter) | Ordering guarantee across replicas | `weak` / `medium` / `strong` | `weak` | `weak`; `strong` when concurrent writers update the same point | session-level | Correctness of concurrent updates | Several writers per point | Leader round trip |
| Update by version / conditional update | Optimistic concurrency | — | ⚠️ VERIFY whether a conditional upsert exists in 1.20 | Use deterministic ids and idempotent upserts instead | — | — | — | — |

```python
# Idempotent upsert: the same dish always gets the same id, so retries are safe
import uuid
point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"foodrun:menu_item:{menu_item_id}"))
client.upsert("menu_items", points=[...], wait=True, ordering="weak")
```

### C.9 Replication

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `replication_factor` | Copies per shard | count | `1` | `2` for prod (3+ nodes) | dynamic in Cloud; self-hosted: setting changes the target but you add replicas manually | RAM and disk ×RF; HA | Prod | Cost ×RF |
| `write_consistency_factor` | Replicas that must ack | count | `1` | `1`; `2` if losing a just-acked write is unacceptable | dynamic | Write latency, durability | Strict durability | Writes fail if fewer replicas are up |
| `storage.shard_transfer_method` | Default transfer method | `stream_records` / `snapshot` / `wal_delta` | `null` = automatic | `null` | restart | Recovery speed, disk | Large shards recover slowly | `snapshot` needs extra disk |
| `incoming_shard_transfers_limit` / `outgoing_shard_transfers_limit` | Concurrent automatic transfers per node | count | `1` / `1` | `1`; `2` on fast networks | restart (same on all nodes) | Recovery speed vs load | Slow rebalancing | More I/O during recovery |
| `storage.node_type` | `Normal` or `Listener` (receives updates, no reads) | enum | `Normal` | `Normal` | restart | Backup node | Dedicated backup peer | Experimental |

```yaml
storage:
  collection: { replication_factor: 2, write_consistency_factor: 1 }
  shard_transfer_method: null
  performance:
    incoming_shard_transfers_limit: 1
    outgoing_shard_transfers_limit: 1
```

### C.10 Network

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `cluster.enabled` | Distributed mode | bool | `false` | `true` for multi-node | restart | — | Clustering | — |
| `cluster.p2p.enable_tls` | TLS between peers | bool | `false` | `true` across untrusted networks | restart | Peer security | Always across zones | CPU; not compatible with remote `indexing_service` |
| `cluster.consensus.tick_period_ms` | Raft heartbeat | ms | `100` | `100` (docs say don't change) | restart | Failure detection | Almost never | CPU / network |
| `cluster.consensus.compact_wal_entries` | Compact consensus log every N ops | count | `128` | `128` | restart | Peer join speed | — | — |

```yaml
cluster:
  enabled: true
  p2p: { port: 6335, enable_tls: true }
  consensus: { tick_period_ms: 100, compact_wal_entries: 128 }
```

### C.11 Timeouts

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `service.http_client_request_timeout_sec` | Time to read a request body | s | `5` | `5`; raise for huge uploads on slow links | restart | Slow uploads | Big snapshot uploads fail | Slowloris exposure |
| `service.http_client_disconnect_timeout_sec` | Disconnect handling | s | `5` | `5` | restart | — | — | — |
| Request `timeout` | Max time for a search / update | s | ⚠️ VERIFY default | 2–10 (search), 60+ (bulk) | session-level | Runaway work | Always | — |
| Strict mode `max_timeout` | Upper bound on client `timeout` | s | `null` | `30` | dynamic | Abuse | Shared clusters | — |
| `s3_config.timeout_sec` / `connect_timeout_sec` / `max_retries` / `retry_timeout_sec` | Snapshot uploads to S3 | s / count | `30` / `5` / `10` / `180` (1.20) | defaults | restart | Snapshot reliability | Flaky object storage | — |
| Client timeout (Python `timeout=`) | Client-side deadline | s | ⚠️ VERIFY per client | 10 | client | — | Always set explicitly | — |

```yaml
service:
  http_client_request_timeout_sec: 30   # FoodRun uploads snapshots over a slow VPN
```

### C.12 Background jobs (optimizers)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `deleted_threshold` | Vacuum a segment above this deleted fraction | fraction | `0.2` | `0.2`; `0.1` for churny catalogs | dynamic | Disk, search waste | Many deletes (menu churn) | More rewrites |
| `vacuum_min_vector_number` | Min vectors before vacuum | count | `1000` | `1000` | dynamic | — | Tiny collections | — |
| `default_segment_number` | Target segments per shard | count | `0` = auto from CPUs | `0`; `2` for read-heavy, latency-focused; ≥ CPUs for throughput | dynamic | Search parallelism | Profile change (M.5) | Fewer = bigger rebuilds |
| `max_segment_size_kb` | Cap segment size | KB | `null` = auto | `null`; larger for read-heavy | dynamic | Build time vs search speed | Huge collections | Big segments take long to rebuild |
| `indexing_threshold_kb` | Build HNSW once a segment's vectors exceed this | KB | `10000` (`0` disables indexing) | `10000`; `0` during bulk load then back | dynamic | Ingest CPU vs search speed | Bulk loads | Unindexed = brute force |
| `flush_interval_sec` | Forced flush interval | s | `5` | `5` | dynamic | Durability of applied data (WAL protects anyway) | Rarely | — |
| `max_optimization_threads` | Optimization jobs per shard | count | `null` | `null` | dynamic | CPU | Small nodes | `0` = off |
| `storage.optimizers_overwrite` | Force optimizer values for all collections on the node | object | unset | unset | restart | All collections | Emergency throttle | Overrides collection config |

```yaml
# PATCH /collections/menu_items  (body)
optimizers_config:
  deleted_threshold: 0.1
  default_segment_number: 4
  indexing_threshold_kb: 10000
```

### C.13 Logging

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `log_level` | Log verbosity (also per module, e.g. `INFO,qdrant::collection=DEBUG`) ⚠️ VERIFY module syntax | level | `INFO` | `INFO` | restart | Log volume | Debugging | `DEBUG`/`TRACE` is very noisy |
| `logger.format` | `text` or `json` | enum | `text` | `json` in prod | restart | Parseability | Shipping logs to a pipeline | — |
| `logger.on_disk.*` | Also write logs to a file (`enabled`, `log_file`, `log_level`, `format`, `buffer_size_bytes` 1024) | — | disabled | disabled in containers | restart | Disk | VMs without a log agent | Disk usage |
| `telemetry_disabled` | Anonymous usage stats to Qdrant | bool | `false` | `true` if policy requires | restart | Privacy | Regulated environments | — |
| `audit.*` | Audit log (see I.6) | — | disabled (1.17+) | enabled in prod | restart | Compliance | Always for shared clusters | Disk |

```yaml
log_level: INFO
logger:
  format: json
telemetry_disabled: true
```

### C.14 Security

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `service.api_key` | Read-write (admin) key | string | unset | Set (≥32 random chars) | restart | Authn | Always | Must be rotated with `alt_api_key` |
| `service.read_only_api_key` | Read-only key | string | unset (1.7+) | Set for query services | restart | Least privilege | Always | — |
| `service.alt_api_key` | Second key for rotation | string | unset (1.17+) | Set during rotation | restart | Zero-downtime rotation | Key rotation | — |
| `service.jwt_rbac` | Accept JWTs signed with `api_key` | bool | `false` (1.9+) | `true` for per-tenant / per-collection access | restart | Authz | Multi-tenant access | Token issuance service needed |
| `service.enforce_internal_auth` | Require `api_key` on internal p2p gRPC | bool | `true` when an API key is set (1.20; opt-in in 1.18–1.19) | `true` | restart | Cluster security | Upgrades (see I.1) | Breaks clusters with only a read-only key |
| `service.enable_tls` / `verify_https_client_certificate` | HTTPS + mTLS | bool | `false` / `false` | `true` / as needed | restart | Encryption | Prod | Cert management |
| `tls.cert` / `tls.key` / `tls.ca_cert` / `tls.cert_ttl` | Cert files and reload | paths / s | `./tls/*.pem`, `3600` | Mounted secrets | restart (certs reload by TTL for REST only) | — | — | gRPC certs need a restart |
| `service.enable_snapshot_url_recovery` | Allow restore from remote URLs | bool | `true` | `false` (SSRF risk) | restart | Security | Prod | Restore by upload instead |
| `audit.trust_forwarded_headers` | Use `X-Forwarded-For` | bool | `false` | `false` unless behind a trusted proxy | restart | Audit accuracy | Behind LB | Spoofing risk |

```yaml
service:
  api_key: ${QDRANT_API_KEY}            # inject from a secret, never commit
  read_only_api_key: ${QDRANT_RO_KEY}
  jwt_rbac: true
  enable_tls: true
  enable_snapshot_url_recovery: false
tls: { cert: /tls/tls.crt, key: /tls/tls.key, ca_cert: /tls/ca.crt, cert_ttl: 3600 }
```

### C.15 Resource limits

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `storage.max_collections` | Max collections on the cluster | count | `null` = unlimited (Cloud default 1000) | `100` | restart | Prevents collection-per-tenant sprawl | Shared clusters | — |
| Strict mode `enabled` | Turn on per-collection guardrails | bool | `false` self-hosted; on by default in Cloud | `true` | dynamic | Query safety | Prod | Clients must respect limits |
| Strict mode `max_query_limit` | Max `limit` | count | `null` | `100` for FoodRun search | dynamic | Result size | — | — |
| Strict mode `unindexed_filtering_retrieve` / `_update` | Allow filters on unindexed fields | bool | `null` (allowed) | `false` | dynamic | Prevents full scans | Prod | Must index all filter fields first |
| Strict mode `require_tenant_filter` | Reads must filter on the `is_tenant` field | bool | `null` | `true` for tenant collections | dynamic | Data isolation, speed | Multitenancy | — |
| Strict mode `search_max_hnsw_ef` / `search_allow_exact` / `search_max_oversampling` | Cap expensive search params | count / bool / factor | `null` | `256` / `false` / `4` | dynamic | CPU | Shared clusters | — |
| Payload nesting depth | Max nested JSON depth | levels | `100` (1.20.3) | — | not configurable | — | — | — |

```json
// PATCH /collections/menu_items
{ "strict_mode_config": {
    "enabled": true,
    "max_query_limit": 100,
    "max_timeout": 10,
    "unindexed_filtering_retrieve": false,
    "unindexed_filtering_update": false,
    "search_max_hnsw_ef": 256,
    "search_allow_exact": false,
    "search_max_oversampling": 4
} }
```

**Official docs:** https://qdrant.tech/documentation/guides/configuration/ · https://github.com/qdrant/qdrant/blob/v1.20.4/config/config.yaml · https://qdrant.tech/documentation/concepts/collections/ · https://qdrant.tech/documentation/guides/administration/

---

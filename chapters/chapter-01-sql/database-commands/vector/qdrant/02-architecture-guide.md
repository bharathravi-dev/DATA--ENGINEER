# Qdrant — Architecture, Configuration & Efficiency Guide

> Commands reference: [01-commands.md](01-commands.md)
> Versions covered: Qdrant 1.20.x (current 1.20.4, released 2026-12-15). 1.19.x and 1.18.x are noted where behaviour changed (memory tiers, quotas, internal auth, audit logs). Older features carry the version that introduced them (for example scalar quantization 1.1, JWT RBAC 1.9, Query API 1.10, `is_tenant` 1.11).
> Editions / services: Qdrant open source (Apache-2.0) self-hosted as a binary, Docker image or Helm chart; Qdrant Cloud managed clusters on AWS, GCP and Azure (Free, Standard and Premium tiers); Qdrant Hybrid Cloud (your Kubernetes, managed through the Qdrant Cloud control plane); Qdrant Private Cloud (your Kubernetes, no link to Qdrant Cloud); Qdrant Edge (embedded, on-device).
> Last verified: 2026-12-17 (versions, the full `config/config.yaml` at tag v1.20.4, HNSW and sparse indexing, quantization, memory tiers, capacity-planning formulas, distributed deployment, consistency, multitenancy, snapshots, security, monitoring metrics and Qdrant Cloud features checked against qdrant.tech/documentation and github.com/qdrant/qdrant on this date)

**How to read this guide.** Every feature carries one label:
`Native` (in the open-source Qdrant server) · `Native (paid edition / license)` (needs a paid Qdrant Cloud tier, Hybrid Cloud or Private Cloud contract) · `Managed-service only` (Qdrant Cloud only, not available when you self-host) · `External tool (OSS)` · `External tool (commercial)`.
"Default" always means the documented out-of-the-box value. "Starting point" is a rule of thumb to begin load testing from, never a promise of the best value.

**Where this guide fits.** [01-commands.md](01-commands.md) teaches the commands: creating collections, upserting points, the Query API, filters, payload indexes, the Python client and hybrid search (its §1–§12). This guide does not repeat them. It explains how Qdrant works inside, which settings change cost and speed, how to run it in production, and how to find waste. When a command is needed here it is shown once, in the FoodRun context, and the command file is linked for the basics.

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
| Collection | A named set of points with the same vector config | `menu_items`, `restaurant_reviews` | Aliases point to collections (see [01-commands.md](01-commands.md) §4) |
| Shard | A slice of a collection's points; the unit of distribution and replication | `menu_items` has 6 shards over 3 nodes | Number fixed at creation unless you reshard (Cloud) |
| Replica | A copy of a shard on another peer | RF 2 → each shard lives on 2 nodes | Replicas are states: `Active`, `Dead`, `Partial`, `Initializing`, `Listener`, … |
| Segment | An independent mini-index inside a shard: its own vectors, payload, ID tracker and HNSW graph | 2–8 segments per shard | Appendable segments take new writes; optimized ones are read-only |
| Point | id + one or more named vectors + JSON payload | One dish | Ids are unsigned integers or UUIDs |

### A.2 Process and threads

Qdrant runs as one process per node. Inside it, work is split across separate thread pools so that indexing does not starve searches:

| Pool / runtime | What runs on it | Controlled by | Default |
|---|---|---|---|
| HTTP (actix) workers | REST request handling | `service.max_workers` | `0` = available cores minus one, minimum 1 |
| gRPC (tonic / tokio) runtime | gRPC request handling | `service.max_workers`; `0` = cores minus one (at least 1); if unset, same as `storage.max_search_threads` | Number of cores |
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
| Dense vectors (original) | Memory-mapped files (mmap) per segment | `cached` (page cache, preloaded) by default; the old `on_disk` flags are deprecated | Vector storage accepts `cold` (mmap, not preloaded) or `cached` |
| Quantized vectors | Separate mmap file | `pinned` if the originals are `cached`, `cold` if the originals are `cold` | Used for the first pass of search, then rescored |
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

1. The client sends a Query API request (for example a hybrid `prefetch` + `fusion` query, see [01-commands.md](01-commands.md) §6 and §10).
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
| Multivector (late interaction, e.g. ColBERT) | MaxSim over many vectors per point | Off; `multivector_config` | 1.10 |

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
| `wait` | Per write request | `true` / `false` | Server: not waiting unless `?wait=true` (⚠️ VERIFY your client's default) | Whether the call waits until the update is applied |

Qdrant is not transactional. There are no multi-point transactions, no locks visible to clients and no read-your-writes guarantee across replicas unless you use `wait=true` plus a stronger read `consistency`.

### A.10 Deployment shapes

| Shape | Who runs it | Label |
|---|---|---|
| Single node (binary or Docker) | You | Native |
| Self-hosted cluster (Docker / VMs / Helm chart) | You | Native |
| Qdrant Kubernetes Operator in your cluster, managed from Qdrant Cloud (Hybrid Cloud) | Shared | Native (paid edition / license) |
| Qdrant Private Cloud (Operator, fully disconnected) | You, with a commercial licence | Native (paid edition / license) |
| Qdrant Cloud managed cluster (AWS / GCP / Azure) | Qdrant | Managed-service only |
| Qdrant Edge (embedded in an app or device) | You | Beta (API may change); ⚠️ VERIFY licence before shipping it |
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
| Pre-built binary (GitHub releases) | VMs, bare metal | Native | Linux x86_64 (gnu, musl, AppImage, .deb) and aarch64 (musl); macOS x86_64 and Apple Silicon; Windows x86_64 (as of 1.20.4) |
| Build from source (`cargo build --release`) | Custom CPU flags, debugging | Native | Needs Rust toolchain, protobuf compiler |
| Helm chart `qdrant/qdrant` (repo `https://qdrant.github.io/qdrant-helm`) | Self-hosted Kubernetes | External tool (OSS) | StatefulSet + headless service; one pod per node |
| Qdrant Kubernetes Operator | Hybrid Cloud / Private Cloud | Native (paid edition / license) | Handles rolling restarts, scaling, backups |
| Qdrant Cloud | No ops | Managed-service only | Free tier for testing; Standard / Premium for prod |
| Python client local mode (`QdrantClient(":memory:")` or `path=`) | Unit tests | Native (client) | Not the real engine; no HNSW, no clustering. See [01-commands.md](01-commands.md) §3 |

### B.2 Supported versions and upgrade path

- Qdrant ships a minor release roughly every 1–3 months and patch releases in between. In practice, fixes land on the latest minor. ⚠️ VERIFY: we found no published support window or LTS policy for the open-source server.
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
- Set `vm.max_map_count` high enough on nodes (Qdrant maps many files) ⚠️ VERIFY: the docs give no recommended value, so size it from your segment count; watch `process_open_mmaps` vs `system_max_mmaps` (J.2).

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
| `quantization_config.<type>.memory` (formerly `always_ram`) | Tier of quantized vectors | `cold` / `cached` / `pinned` | `pinned` if originals are `cached`; `cold` if originals are `cold` | `pinned` | dynamic | First-pass search speed | Always set explicitly | Pinned RAM ∝ points × compressed size |
| `hnsw_config.memory` | Tier of HNSW graph | `cold` / `cached` / `pinned` | `cached` (1.19+); deprecated `on_disk: false` | `cached` | dynamic | Graph traversal speed | Graph bigger than spare RAM → `cold` | `cold` = many random reads per query |
| `storage.payload.memory` / collection payload `memory` | Tier of payload storage | `cold` / `cached` | `cold` (1.19+); deprecated `on_disk_payload: true` | `cold` | restart (node default) / dynamic (collection) | Payload fetch for results, unindexed filters | Big result sets with full payload | `cached` ≈ 3× the payload size in RAM |
| Payload index `on_disk` / memory tier | Payload index tier | bool / tier | in RAM (`pinned`) | in RAM for filter fields | dynamic (recreate index) | Filter speed | Very large keyword/text indexes | On-disk index slows filters |
| Sparse index `memory` | Sparse inverted index tier | `cold` / `cached` / `pinned` | `pinned` | `pinned` until it is big | dynamic | BM25 / SPLADE speed | Large text corpora | `cold` adds disk reads |
| `storage.low_memory_mode` | Load-time recovery from OOM crash loops | `disabled` / `no_resident` / `no_populate` | `disabled` (1.20) | `disabled` | restart | Startup memory | Node crash-loops on OOM | Slower until you fix sizing and turn it off |
| `storage.quotas.max_resident_memory_percent` | Reject writes when RSS is above % of RAM / cgroup limit | % | `null` (quotas off) (1.19+) | 80–85 (our guidance, not a Qdrant default) | restart to seed, then `PUT /quotas` (dynamic) | Prevents OOM from ingest | Any node near its memory limit | Writes fail with quota errors |
| Strict mode `max_resident_memory_percent` | Old per-collection memory cap | % | — | Don't use | dynamic | — | — | Deprecated in 1.19; use quotas |

```yaml
# FoodRun: menu_items memory layout (collection create / update body)
# turbo4 quantized copy pinned in RAM, originals on disk, graph in page cache
vectors:
  dish: { size: 768, distance: Cosine, memory: cold }
quantization_config:
  turbo: { bits: bits4, memory: pinned }     # bits: bits8 / bits4 (default) / bits2 / bits1_5 / bits1 (1.18+)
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
| `storage.performance.io_uring` | Use io_uring for components read from disk | unset / `disabled` / `auto` | unset (immutable vector storages follow `async_scorer`) (1.19+) | `auto` with cold components on NVMe (our guidance) | restart | Disk read latency | Cold payload / vectors | Linux only |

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
| `storage.wal.wal_capacity_mb` | Size of one WAL segment | MB | `32` | `32`; up to `128` for heavy ingest (our guidance) | restart (node) / dynamic (collection `wal_config`) | Disk, recovery time | Very heavy writes | Bigger = more disk, longer replay |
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
| On-disk vector prefetch (1.20) | Prefetch vectors read from disk during search | — | ⚠️ VERIFY: no setting for it found in the docs or config | — | — | Cold-read latency | — | — |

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
| Search `params.hnsw_ef` | Query-time candidate list | count | = `ef_construct` | 64–256 | session-level | Recall vs latency | Tune per endpoint | Higher = slower |
| Search `params.exact` | Brute force | bool | `false` | `false`; `true` only for recall tests | session-level | CPU | Measuring recall | Very slow at scale |
| Search `params.quantization.rescore` / `oversampling` / `ignore` | Re-rank with originals | bool / factor | `rescore` on by default only for binary and TurboQuant 1 / 1.5 / 2-bit (off for scalar, bits4, bits8); `ignore: false`; oversampling: no documented default (⚠️ VERIFY) | `rescore: true`, `oversampling: 2.0`–`3.0` | session-level | Recall, disk reads | Recall drop after quantizing | More oversampling = more reads |
| Search `params.acorn` | ACORN for strict filters | object | off (1.16+) | Enable only on endpoints with very selective filters | session-level | Filtered recall | Recall drops with filters | Slower queries |
| `timeout` (query parameter) | Server-side query timeout | s | none per request; the server's global timeout applies (⚠️ VERIFY its value) | `2`–`10` for user-facing search | session-level | Runaway queries | Always for public endpoints | Partial failures |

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
| `wait` (write parameter) | Return only after update is applied | bool | Server: not waiting unless `wait=true` (⚠️ VERIFY your client's default) | `true` for single-user writes; `false` for bulk loads | session-level | Read-after-write visibility | Tests, user-facing edits | Slower writes |
| `ordering` (write parameter) | Ordering guarantee across replicas | `weak` / `medium` / `strong` | `weak` | `weak`; `strong` when concurrent writers update the same point | session-level | Correctness of concurrent updates | Several writers per point | Leader round trip |
| Conditional update (`update_filter`, 1.16+) with `update_mode` (1.17+) | Optimistic concurrency | filter / `upsert` · `insert_only` · `update_only` | No condition; `update_mode: upsert` | Keep a `version` field in the payload; write with `update_filter` on the old version and `update_mode: update_only` | session-level | Lost updates | Several writers on one point | A failed condition means nothing is written |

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
| Request `timeout` | Max time for a search / update | s | Global server timeout (⚠️ VERIFY its value); strict mode `max_timeout` caps it (default `null`) | 2–10 (search), 60+ (bulk) | session-level | Runaway work | Always | — |
| Strict mode `max_timeout` | Upper bound on client `timeout` | s | `null` | `30` | dynamic | Abuse | Shared clusters | — |
| `s3_config.timeout_sec` / `connect_timeout_sec` / `max_retries` / `retry_timeout_sec` | Snapshot uploads to S3 | s / count | `30` / `5` / `10` / `180` (1.20) | defaults | restart | Snapshot reliability | Flaky object storage | — |
| Client timeout (Python `timeout=`) | Client-side deadline | s | ⚠️ VERIFY: differs per client library and version | 10 | client | — | Always set explicitly | — |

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
| `log_level` | Log verbosity (per-module form such as `INFO,qdrant::collection=DEBUG` ⚠️ VERIFY: not in the docs; the `logger` block also sets format and a log file) | level | `INFO` | `INFO` | restart | Log volume | Debugging | `DEBUG`/`TRACE` is very noisy |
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

## D. Connection Management & Pooling

Qdrant has no SQL session and nothing like PgBouncer. A client talks plain HTTP/1.1 (REST, port 6333) or HTTP/2 (gRPC, port 6334). "Pooling" therefore means **reusing HTTP keep-alive connections and gRPC channels inside your app**, plus sizing the server's worker pool.

### D.1 The eight questions

| # | Question | Supported? | How | Config | Command / check |
|---|---|---|---|---|---|
| 1 | Native pooling | **No server-side pooler.** The server handles each request on an actix-web (REST) or tonic (gRPC) worker. `Native` | Server workers are a thread pool, not a connection pool | `service.max_workers` (`0` = one per CPU) | `curl -s localhost:6333/telemetry \| jq '.result.requests'` |
| 2 | External poolers | Not needed: HTTP/2 already multiplexes | — | — | — |
| 3 | Proxies / load balancers | Yes: any L7 proxy (Envoy, NGINX, HAProxy, cloud LB). `External tool (OSS)` | Put a proxy in front of the nodes. Any node can take any request and forwards to the shard owner internally | Health check `GET /readyz` | `curl -s localhost:6333/readyz` |
| 4 | Multiplexing | **Yes, over gRPC** (HTTP/2 streams). `Native` | One gRPC channel carries many concurrent calls | Client option `prefer_grpc=True` | — |
| 5 | Idle / timeouts | Yes | Per-request timeout from the client. A server-side query cap comes from strict mode `max_timeout` (C.15) | `timeout=` in client; `service.max_request_size_mb` | — |
| 6 | Driver reuse | Yes: **create one client per process and share it**. Every official client is thread-safe and pools connections internally | See D.2 | — | — |
| 7 | Limits | Request size `service.max_request_size_mb` (default 32). Rate limit on updates: `update_rate_limit`. Collection count: `max_collections`. `Native` | See C.10, C.15 | — | 413 / 429 responses in logs |
| 8 | Monitoring | REST and gRPC response counts and latency per endpoint in `/metrics` | Prometheus scrape | `/metrics` is on by default; `service.metrics_prefix` (default `qdrant_`) renames the metrics | `curl -s localhost:6333/metrics \| grep -E 'rest_responses\|grpc_responses'` |

### D.2 Client reuse in each language

Create the client **once** at start-up. Creating it per request costs a TCP + TLS handshake every time and can exhaust ephemeral ports.

```python
# Python (qdrant-client) - one shared client per process
from qdrant_client import QdrantClient
client = QdrantClient(url="https://<host>:6333", api_key="<api_key>",
                      prefer_grpc=True, timeout=10)   # reuse everywhere
```

```javascript
// Node (@qdrant/js-client-rest) - module-level singleton
import { QdrantClient } from "@qdrant/js-client-rest";
export const qdrant = new QdrantClient({ url: "https://<host>:6333", apiKey: process.env.QDRANT_API_KEY });
```

```go
// Go (github.com/qdrant/go-client) - gRPC client, share the *Client
client, err := qdrant.NewClient(&qdrant.Config{Host: "<host>", Port: 6334, APIKey: "<api_key>", UseTLS: true})
defer client.Close()
```

```java
// Java (io.qdrant:client) - QdrantClient wraps a gRPC ManagedChannel; keep one instance
QdrantClient client = new QdrantClient(
    QdrantGrpcClient.newBuilder("<host>", 6334, true).withApiKey("<api_key>").build());
```

```csharp
// .NET (Qdrant.Client) - register as a singleton in DI
builder.Services.AddSingleton(_ => new QdrantClient("<host>", https: true, apiKey: "<api_key>"));
```

### D.3 Sizing rule

- **Server workers:** keep `max_workers: 0` (one per vCPU). Search work runs on its own pool (`max_search_threads`), so extra HTTP workers rarely help.
- **Client concurrency:** in-flight requests per node ≈ `vCPU × 2` for searches. Above that, latency rises and throughput stays flat, because every search is CPU-bound on HNSW traversal.
- **Uploads:** 2–4 parallel upload workers per node, each sending batches of 256–1,000 points. More workers only fight with the optimizer for CPU.

**Why:** Qdrant is CPU- and memory-bound, not connection-bound. One HTTP/2 connection can carry hundreds of streams, so the limit is cores, not sockets.

### D.4 Proxy example (Envoy-style idea, NGINX shown)

```nginx
upstream qdrant_grpc { server qdrant-0:6334; server qdrant-1:6334; server qdrant-2:6334; keepalive 64; }
server {
  listen 443 ssl http2;
  ssl_certificate     /etc/nginx/tls/server.crt;
  ssl_certificate_key /etc/nginx/tls/server.key;
  location / { grpc_pass grpc://qdrant_grpc; grpc_read_timeout 30s; }
}
```

> Qdrant Cloud gives each cluster a single endpoint with load balancing built in. `Managed-service only`.

**Official docs:** https://qdrant.tech/documentation/interfaces/ · https://qdrant.tech/documentation/guides/configuration/ · https://qdrant.tech/documentation/guides/monitoring/

---

## E. Caching & Resource Optimization

Qdrant has **no query-result cache**. Speed comes from keeping vectors, HNSW graphs and payload indexes in RAM or the OS page cache.

| Mechanism | How it works | Native / external | Config | Enable / disable | Invalidation | TTL | Memory cost | Hit-ratio monitoring | When to use |
|---|---|---|---|---|---|---|---|---|---|
| In-RAM vectors | Vectors live in process memory | `Native` | `on_disk: false` per vector | Per collection / vector name | On update | None | `points × dims × 4 B` (float32) | `memory_*` metrics in `/metrics` | Small collections, lowest latency |
| Memmap vectors + page cache | Vectors on disk; the OS caches hot pages | `Native` | `on_disk: true` | Per vector | OS evicts by LRU | None | Only what is hot | `node_exporter` page-cache / major faults | Collections bigger than RAM |
| Quantized vectors in RAM | Compressed copy (int8 / binary / TurboQuant) stays in RAM; originals on disk for rescoring | `Native` | `quantization_config.*.always_ram: true` | Per collection | Rebuilt by optimizer | None | int8 = ¼, binary = 1/32 of float32 | Compare p95 latency with `rescore` on/off | Default for prod above a few million points |
| HNSW graph in RAM | Graph links for search | `Native` | `hnsw_config.on_disk: false` | Per collection | Rebuilt on optimize | None | ≈ `points × replicas × m × 2 × 4 B × 1.2` (capacity-planning docs) | `/metrics` RSS | Keep in RAM unless very memory-tight |
| Payload index in RAM / on disk | Filter lookups | `Native` | `on_disk: true` in index params (1.11+) | Per field | On update | None | Depends on cardinality | — | Large keyword indexes |
| Memory tiers (1.19+) | `pinned` / `cached` / `cold` | `Native` | See A / C | Per collection | — | — | — | — | Mixed hot/cold tenants |
| App-side cache | Cache final results (e.g. Redis) keyed by query + filter | `External tool (OSS)` | Your app | Your app | On menu update | Your choice (e.g. 300 s) | Small | App metrics | Repeated identical queries ("veg pizza Bangalore") |

> Rule of thumb for FoodRun `menu_items` (2 M points × 768 d): float32 = ~6.1 GB. int8 in RAM = ~1.5 GB, originals on disk. Binary = ~190 MB, but recall drops without rescoring.

**Official docs:** https://qdrant.tech/documentation/guides/optimize/ · https://qdrant.tech/documentation/guides/quantization/ · https://qdrant.tech/documentation/concepts/storage/

---

## F. Performance Tuning

### F.1 Query optimization

- **Filter on indexed payload fields only.** Create indexes **before** bulk load, so HNSW can build filter-aware links.
- **Use the Query API** (`/points/query`, 1.10+) for hybrid search: dense + sparse with `prefetch` and fusion (`rrf` / `dbsf`).
- **Return less data:** `with_payload` set to the fields you need, and `with_vectors: false`.
- **Raise recall per request** with `params.hnsw_ef` (default = `ef_construct`). Cap it with strict mode `search_max_hnsw_ef`.

```python
from qdrant_client import models
hits = client.query_points(
    "menu_items",
    prefetch=[
        models.Prefetch(query=dense_vec, using="dish", limit=50),
        models.Prefetch(query=models.SparseVector(indices=idx, values=val), using="bm25", limit=50),
    ],
    query=models.FusionQuery(fusion=models.Fusion.RRF),
    query_filter=models.Filter(must=[
        models.FieldCondition(key="city", match=models.MatchValue(value="Bangalore")),
        models.FieldCondition(key="is_veg", match=models.MatchValue(value=True)),
    ]),
    with_payload=["name", "restaurant_id", "price_band"], limit=10)
```

### F.2 Index types

| Index | Purpose | Notes |
|---|---|---|
| HNSW (dense) | ANN search | `m` 16, `ef_construct` 100, `full_scan_threshold` 10000 KB |
| Sparse inverted index | BM25 / SPLADE | `sparse_vectors.<name>.index.on_disk` |
| Multivector (1.10+) | ColBERT late interaction | `multivector_config.comparator: max_sim` |
| Payload `keyword` | Exact match | Add `is_tenant: true` for tenant fields (1.11+) |
| `integer` / `float` | Range + match | `integer` has `lookup` / `range` flags |
| `bool`, `datetime`, `uuid`, `geo` | Typed filters | `geo` for "near me" |
| `text` | Full-text match | Tokenizer: `word`, `whitespace`, `prefix`, `multilingual` |

```bash
curl -X PUT "localhost:6333/collections/menu_items/index" -H "api-key: <api_key>" \
  -H 'Content-Type: application/json' \
  -d '{"field_name":"city","field_schema":{"type":"keyword","is_tenant":true}}'
```

### F.3 Reading a search "plan"

Qdrant has no `EXPLAIN`. Instead:

1. Turn on `"timing"` in telemetry, or check the `time` field in each response.
2. Compare HNSW with exact search (`params.exact: true`) on a sample. This gives recall@k.
3. Check whether the planner used the payload index or full scan. Unindexed filters show up as slow requests and, with strict mode, are rejected.

```python
# Recall check: ANN vs exact on 100 sample queries
ann   = client.query_points("menu_items", query=q, using="dish", limit=10).points
exact = client.query_points("menu_items", query=q, using="dish", limit=10,
                            search_params=models.SearchParams(exact=True)).points
recall = len({p.id for p in ann} & {p.id for p in exact}) / 10   # aim ≥ 0.95
```

### F.4 Slow queries

- Set `log_level: INFO`. Slow REST requests appear with their duration in the actix access log.
- Use `/metrics` histograms `rest_responses_duration_seconds` and `grpc_responses_duration_seconds` (1.8+).
- Common causes: unindexed filter, `hnsw_ef` too high, `with_vectors: true`, huge `limit` / `offset` (use `scroll` with `offset` id instead).

### F.5 Partitioning and sharding

- `shard_number` at create time. Aim for **2–4 shards per node** so you can add nodes later.
- **Custom sharding** (`sharding_method: custom`, 1.7+): one shard key per large tenant, e.g. `city`.
- Small tenants: **one collection, payload partitioning** with `is_tenant` keyword. Do not create one collection per tenant.

### F.6 Parallelism

`max_search_threads`, `max_optimization_threads`, `optimizer_cpu_budget` (C.6). `default_segment_number` = CPUs for throughput; 2 for latency.

### F.7 Bulk load

1. Create collection with `hnsw_config.m: 0` (or `optimizers_config.indexing_threshold: 0`) to skip indexing during load.
2. Create payload indexes.
3. Upload with `client.upload_points(..., batch_size=512, parallel=4)` over gRPC.
4. Set `m` back to 16 (or `indexing_threshold` to 10000). The optimizer builds HNSW once.
5. Wait until `GET /collections/menu_items` shows `status: green`.

### F.8 Vacuum / compaction

The optimizer vacuums segments when deleted points exceed `deleted_threshold` (0.2) and `vacuum_min_vector_number` (1000). Merge optimizer keeps segment count near `default_segment_number`. No manual `VACUUM` command exists.

### F.9 Statistics

Not applicable: no cost-based optimizer statistics to collect. The query planner uses payload index cardinality estimates automatically.

### F.10 Locking

Writes to one segment are serialized. Use `ordering: weak` (default) for throughput, `medium`/`strong` only when you need read-your-write across replicas. `wait=true` blocks until applied (not until indexed).

### F.11 Storage and compression

Quantization (E), `on_disk` vectors, `float16` / `uint8` datatypes for vectors (1.9+), `inline_storage` (1.20), payload on disk (`on_disk_payload: true`).

**Official docs:** https://qdrant.tech/documentation/guides/optimize/ · https://qdrant.tech/documentation/concepts/indexing/ · https://qdrant.tech/documentation/concepts/hybrid-queries/ · https://qdrant.tech/documentation/database-tutorials/bulk-upload/

---

## G. Scalability & High Availability

| Topic | How | Built-in / external / paid |
|---|---|---|
| Replicas | `replication_factor` ≥ 2 per collection; reads go to any active replica | Built-in (OSS, needs distributed mode) |
| Write safety | `write_consistency_factor` = how many replicas must ack | Built-in |
| Sharding | `shard_number`, custom shard keys | Built-in |
| Resharding (change shard count online) | Qdrant Cloud | Paid / managed |
| Add node | Start with `--bootstrap <peer>`, then move shards (`POST /collections/<c>/cluster` `move_shard`) | Built-in |
| Failover | Raft keeps cluster metadata; a dead replica is marked `Dead`, and requests go to live ones | Built-in |
| Multi-region | No built-in cross-region replication. Run separate clusters and dual-write, or restore snapshots | External infra |
| Backup | Collection snapshots and full-storage snapshots; S3 / GCS / Azure targets | Built-in |
| PITR | **Not supported.** Recovery is to the latest snapshot | — |
| Cloud backups | Scheduled backups in Qdrant Cloud console | Paid / managed |

```bash
# Snapshot a collection, then download it
curl -X POST "localhost:6333/collections/menu_items/snapshots" -H "api-key: <api_key>"
curl -o menu_items.snapshot "localhost:6333/collections/menu_items/snapshots/<snapshot_name>" -H "api-key: <api_key>"
# Restore onto a node (same or new cluster)
curl -X PUT "localhost:6333/collections/menu_items/snapshots/upload?priority=snapshot" \
  -H "api-key: <api_key>" -F "snapshot=@menu_items.snapshot"
```

| Strategy | RPO | RTO | Notes |
|---|---|---|---|
| Replicas only (RF 2–3) | ~0 for node loss | Seconds (automatic) | No protection from bad deletes |
| Hourly snapshots to object storage | Up to 1 h | Minutes to hours (size-dependent) | Re-embedding not needed |
| Daily snapshots | Up to 24 h | Minutes to hours | Cheapest |
| Rebuild from source of truth (Postgres + embedding job) | ~0 data loss | Hours (re-embedding cost) | Always keep this path |
| Second cluster, dual-write | Seconds | Minutes (DNS switch) | Double cost |

> ⚠️ Danger: `write_consistency_factor: 1` with `replication_factor: 2` acks after one replica. If that node dies before syncing, the write is lost until the other replica catches up through shard transfer.

**Official docs:** https://qdrant.tech/documentation/guides/distributed_deployment/ · https://qdrant.tech/documentation/concepts/snapshots/ · https://qdrant.tech/documentation/cloud/backups/

---

## H. Resource Utilization & Cost Optimization

### H.1 Signals

| Signal | Over-provisioned | Under-provisioned | How to check |
|---|---|---|---|
| CPU | < 15 % average at peak | > 80 % sustained; optimizer never finishes | `node_exporter` / container CPU |
| RAM (RSS) | < 40 % used with everything in RAM | OOM kills; > 90 % | `/metrics` memory gauges, `kubectl top pod` |
| Page-cache faults | — | Major faults climbing while latency rises | `node_exporter` `node_vmstat_pgmajfault` |
| Disk IOPS | < 10 % used | Queue depth > 4, latency > 5 ms on NVMe | `iostat -x 5` |
| Collection status | — | `yellow` for hours (optimizer backlog) | `GET /collections/<c>` |
| p95 search latency | Far under SLO | Above SLO at normal load | App metrics or `/metrics` histograms |

### H.2 Right-sizing procedure

1. Measure points, dims and datatype per collection (`GET /collections/<c>` → `points_count`, `config`).
2. Estimate memory part by part, as the Qdrant capacity-planning docs do: vectors `points × replicas × dims × bytes`, HNSW `points × replicas × m × 2 × 4 B × 1.2`, plus payload and indexes. Then add about 20 % headroom to RAM and disk.
3. Decide which parts stay in RAM (quantized vectors, HNSW) and which go to disk (originals, payload).
4. Load-test with real FoodRun queries at 2× peak QPS.
5. Shrink until p95 is near SLO, then add 30 % headroom.

### H.3 Idle detection and auto-suspend

- Self-hosted: no auto-suspend. Find idle collections from `/metrics?per_collection=true` request counts (adds a `collection` label) or from app logs, then snapshot and delete them.
- Qdrant Cloud: **free clusters are suspended when idle** and later deleted if not resumed. `Managed-service only`. Paid clusters keep running.

### H.4 Autoscaling

- Vertical: Qdrant Cloud lets you resize nodes from the console. `Managed-service only`.
- Horizontal: add nodes, then move shards. Only works well when you created extra shards up front (F.5).
- Kubernetes HPA on CPU is a poor fit: new pods hold no shards until you move them.

### H.5 Workload isolation

- Separate collections for separate SLOs (`menu_items` search vs `restaurant_reviews` analytics).
- Custom shard keys put a big tenant on its own shard.
- Strict mode per collection caps `limit`, `hnsw_ef`, timeouts.
- `update_rate_limit` (C.6) protects search from heavy writers.

### H.6 Query cost controls

Strict mode (C.15): `max_query_limit`, `max_timeout`, `search_max_hnsw_ef`, `search_allow_exact: false`, `unindexed_filtering_retrieve: false`, `search_max_oversampling`.

### H.7 Storage lifecycle and egress

- Delete old reviews by filter: `POST /collections/restaurant_reviews/points/delete` with a `created_at` range.
- Snapshots: keep the last N in object storage; delete local snapshots after upload.
- Egress: Cloud charges for traffic out of the region. Keep the app in the same region, return fewer payload fields, and never return vectors.

### H.8 Waste Hunt

| # | Check | Command |
|---|---|---|
| 1 | Collections with zero points | `curl -s localhost:6333/collections \| jq -r '.result.collections[].name' \| xargs -I{} sh -c 'echo {} $(curl -s localhost:6333/collections/{} \| jq .result.points_count)'` |
| 2 | Float32 vectors kept in RAM on big collections | `curl -s localhost:6333/collections/menu_items \| jq '.result.config.params.vectors'` |
| 3 | No quantization on > 1 M points | `jq '.result.config.quantization_config'` on the same call |
| 4 | Vectors returned to the app | grep app code for `with_vectors=True` |
| 5 | Unused payload indexes | `jq '.result.payload_schema'` vs filters used in code |
| 6 | Old local snapshots | `curl -s localhost:6333/collections/menu_items/snapshots` |
| 7 | One collection per tenant | Count collections; > 100 small ones = wasteful |
| 8 | Replication factor 3 on dev | `jq '.result.config.params.replication_factor'` |
| 9 | Too many segments (yellow status) | `jq '.result.segments_count, .result.status'` |
| 10 | Deleted points not vacuumed | Compare `points_count` with `indexed_vectors_count` |
| 11 | Idle free Cloud clusters | Cloud console → Clusters |
| 12 | Oversized `limit` in requests | Strict mode `max_query_limit` rejections in logs |
| 13 | Duplicate embeddings of same text | App-side: dedupe by content hash before upsert |
| 14 | Wrong datatype (float32 where uint8/float16 fits) | `jq '.result.config.params.vectors.dish.datatype'` |

**Official docs:** https://qdrant.tech/documentation/guides/capacity-planning/ · https://qdrant.tech/documentation/guides/optimize/ · https://qdrant.tech/documentation/cloud/

---

## I. Security & Access Management

### I.1 Authentication

| Method | Since | Label | Notes |
|---|---|---|---|
| Static API key (`service.api_key`) | 1.2 | `Native` | Full access. Sent as `api-key` header or `Authorization: Bearer` |
| Read-only key (`read_only_api_key`) | 1.7 | `Native` | Search and read only |
| Alternate key (`alt_api_key`) | 1.17 | `Native` | Lets you rotate keys without downtime |
| JWT RBAC (`jwt_rbac: true`) | 1.9 | `Native` | Tokens signed with the API key; global or per-collection access, expiry, revocation via `value_exists` |
| Internal auth (`enforce_internal_auth`) | 1.18 opt-in, default on in 1.20 | `Native` | Peers must present the API key on port 6335 |
| Cloud IAM / SSO | — | `Managed-service only` | Console users, roles, database API keys per cluster |

> When upgrading to 1.20 with an API key set, every peer needs the same `api_key`, or the cluster splits. Upgrade all nodes' config first.

### I.2 RBAC with JWT — least-privilege example

FoodRun's search service may only read `menu_items`, and we want to be able to switch its token off.

```python
import jwt, time
token = jwt.encode({
    "exp": int(time.time()) + 3600,                        # 30 s leeway for clock skew
    "access": [{"collection": "menu_items", "access": "r"}],  # r = read-only, rw = read-write
    "value_exists": {                                      # token works only while this point exists
        "collection": "service_tokens",
        "matches": [{"key": "service", "value": "search"},
                    {"key": "status", "value": "active"}]
    }
}, "<api_key>", algorithm="HS256")
client = QdrantClient(url="https://<host>:6333", api_key=token)
```

The documented claims are `exp`, `access` and `value_exists`. A token cannot force a payload filter, such as one city only. Do that in the app, or keep each city in its own collection. Without an `access` claim, the token gets **manage** access, so always set it. To revoke the token, change `status` in `service_tokens`.

### I.3 Encryption

- In transit: TLS on REST, gRPC and p2p.

```yaml
service:
  enable_tls: true
cluster:
  p2p:
    enable_tls: true
tls:
  cert: ./tls/cert.pem
  key: ./tls/key.pem
  ca_cert: ./tls/cacert.pem
  cert_ttl: 3600   # reload certs from disk every hour
```

- At rest: **no native encryption at rest** in OSS. Use encrypted volumes (LUKS, EBS/PD encryption). Qdrant Cloud encrypts disks. `External tool` / `Managed-service only`.

### I.4 Secrets

Pass keys via environment variables `QDRANT__SERVICE__API_KEY` and `QDRANT__SERVICE__READ_ONLY_API_KEY`, sourced from Vault, AWS Secrets Manager or Kubernetes Secrets. Never put them in `config.yaml` in git.

### I.5 Network restrictions

- Bind to a private interface (`service.host`). Expose only 6333/6334 to apps; 6335 only between nodes.
- Kubernetes NetworkPolicy, security groups, or Cloud IP allow-lists (`Managed-service only`).
- Set `enable_snapshot_url_recovery: false` so nobody can make the server fetch arbitrary URLs.

### I.6 Audit

Audit log (1.17+): records authenticated API calls with the caller and the collection.

```yaml
audit:
  enabled: true                    # default false
  dir: ./storage/audit             # default
  rotation: daily                  # default
  max_log_files: 7                 # default
  output: file                     # file / stdout / stderr / file_and_stdout / file_and_stderr
  trust_forwarded_headers: false   # true only behind a trusted proxy
```

Each entry is one JSON line with `"kind": "audit"`.

### I.7 Masking, RLS, CLS, backup encryption

- Masking / column-level security: not native. Return only needed `with_payload` fields; enforce in the app.
- Row-level security: JWT `payload` claim (I.2) or a mandatory tenant filter (`require_tenant_filter` strict mode).
- Backup encryption: snapshots are **not encrypted**. Use server-side encryption on the bucket (S3 SSE-KMS etc.).

**Official docs:** https://qdrant.tech/documentation/guides/security/ · https://qdrant.tech/documentation/cloud/authentication/

---

## J. Monitoring & Observability

### J.1 Endpoints

| Endpoint | What |
|---|---|
| `GET /metrics` | Prometheus metrics (collections, points, requests, memory, cluster) |
| `GET /telemetry?details_level=2` | JSON: per-collection, optimizer, request stats |
| `GET /healthz`, `/livez`, `/readyz` | Kubernetes probes (`readyz` waits for shards to load) |
| `GET /cluster`, `GET /collections/<c>/cluster` | Raft state, peers, shard states |
| `GET /issues` | Report of performance issues and configuration suggestions, e.g. filtering on a field with no payload index; `DELETE /issues` clears it |
| Web UI `/dashboard` | Browse points, run queries |

### J.2 Metrics and what bad looks like

| Metric | Bad |
|---|---|
| Collection `status` | `yellow` > 1 h or `red` |
| `collections_vector_total` vs expected | Unexpected drop |
| REST / gRPC p95 duration | Above SLO |
| 5xx response count | Any sustained rate |
| Memory RSS | > 85 % of limit |
| Shard state | Any `Dead`, `Partial` for long |
| Optimizer running | Always on (backlog) |
| `cluster_pending_operations_total` | Growing |

### J.3 Tools

- **Prometheus + Grafana:** Qdrant publishes a Grafana dashboard in the docs / GitHub. ⚠️ VERIFY: we did not check the grafana.com dashboard ID, so confirm it before importing.
- **Datadog:** official Qdrant integration (OpenMetrics-based). `External tool (commercial)`.
- **OpenTelemetry:** scrape `/metrics` with the OTel Collector `prometheus` receiver.
- **Qdrant Cloud:** built-in metrics tab and a Prometheus-compatible endpoint. `Managed-service only`.

### J.4 Top 15 monitoring commands

```bash
H=localhost:6333; K="-H api-key:<api_key>"
curl -s $K $H/readyz                                                     # 1 ready?
curl -s $K $H/cluster | jq '.result.peers | length'                      # 2 peer count
curl -s $K $H/cluster | jq '.result.raft_info'                           # 3 raft leader / term
curl -s $K $H/collections | jq -r '.result.collections[].name'           # 4 collections
curl -s $K $H/collections/menu_items | jq '.result.status'              # 5 green/yellow/red
curl -s $K $H/collections/menu_items | jq '.result.points_count, .result.indexed_vectors_count'  # 6 indexing progress
curl -s $K $H/collections/menu_items | jq '.result.segments_count'      # 7 segments
curl -s $K $H/collections/menu_items/cluster | jq '.result.local_shards[] | {shard_id, state}'   # 8 shard states
curl -s $K $H/collections/menu_items/cluster | jq '.result.shard_transfers'                       # 9 transfers
curl -s $K $H/metrics | grep -E '^rest_responses_fail_total|^grpc_responses_fail_total'          # 10 errors
curl -s $K $H/metrics | grep -i memory                                   # 11 memory
curl -s $K "$H/telemetry?details_level=2" | jq '.result.collections'    # 12 per-collection stats
curl -s $K $H/issues | jq                                                 # 13 detected issues
curl -s $K $H/collections/menu_items/snapshots | jq '.result[-1]'       # 14 latest snapshot
curl -s $K $H/ | jq '.version'                                            # 15 version
```

**Official docs:** https://qdrant.tech/documentation/guides/monitoring/ · https://qdrant.tech/documentation/guides/telemetry/

---

## K. Maintenance & Administration

### K.1 Backup and restore

- Collection snapshot: `POST /collections/<c>/snapshots` (G).
- Full storage snapshot (all collections + aliases, single node): `POST /snapshots`.
- Cluster: snapshot **each collection on each node that holds shards**, or use shard snapshots `POST /collections/<c>/shards/<id>/snapshots`.
- Remote storage: set `storage.snapshots_config.snapshots_storage: s3` (1.10+; GCS/Azure 1.20).

```yaml
storage:
  snapshots_config:
    snapshots_storage: s3
    s3_config:
      bucket: foodrun-qdrant-snapshots
      region: ap-south-1
      access_key: <access_key>   # better: env var QDRANT__STORAGE__SNAPSHOTS_CONFIG__S3_CONFIG__ACCESS_KEY
      secret_key: <secret_key>
```

### K.2 Migration

- **Qdrant Migration tool** (`qdrant/migration`; Docker image, Homebrew `qdrant/tap/qdrant-migration`, or a binary from GitHub Releases): copies from Pinecone, Weaviate, Milvus, Elasticsearch, OpenSearch, Azure AI Search, pgvector, S3 Vectors, DynamoDB, Turbopuffer, Chroma, Redis, MongoDB, FAISS, Apache Solr, or another Qdrant. For Weaviate, Redis, MongoDB and Solr, create the target collection first. `External tool (OSS)`
- Re-embedding is often simpler: stream rows from Postgres → embed → upsert.

### K.3 Schema changes (blue/green with aliases)

Changing vector size, distance or model needs a new collection. Use aliases so the app never notices:

```bash
curl -X POST "localhost:6333/collections/aliases" -H "api-key: <api_key>" -H 'Content-Type: application/json' -d '{
  "actions": [
    {"delete_alias": {"alias_name": "menu_items_live"}},
    {"create_alias": {"collection_name": "menu_items_v2", "alias_name": "menu_items_live"}}
  ]}'
```

Store the collection config as JSON in git and apply it from a deploy script. There is no Flyway/Liquibase equivalent.

### K.4 Index maintenance and compaction

Automatic (optimizer). To force a rebuild after changing HNSW params: `PATCH /collections/<c>` with new `hnsw_config`; the optimizer rebuilds segments in the background.

### K.5 Health-check script

```bash
#!/usr/bin/env bash
# qdrant-health.sh - exit 1 if anything is wrong
set -euo pipefail
H=${QDRANT_URL:-http://localhost:6333}; K="api-key: ${QDRANT_API_KEY:-}"
curl -fsS -H "$K" "$H/readyz" >/dev/null || { echo "NOT READY"; exit 1; }
bad=0
for c in $(curl -fsS -H "$K" "$H/collections" | jq -r '.result.collections[].name'); do
  s=$(curl -fsS -H "$K" "$H/collections/$c" | jq -r '.result.status')
  [ "$s" = "green" ] || { echo "$c status=$s"; bad=1; }
  dead=$(curl -fsS -H "$K" "$H/collections/$c/cluster" | jq '[.result.local_shards[]?, .result.remote_shards[]? | select(.state!="Active")] | length')
  [ "$dead" = "0" ] || { echo "$c non-active shards=$dead"; bad=1; }
done
exit $bad
```

### K.6 Upgrades

- Upgrade **one minor version at a time** (e.g. 1.18 → 1.19 → 1.20). Skipping minors is not supported for storage migration.
- Rolling upgrade: one node at a time, wait for `readyz` and all shards `Active` before the next.
- Take snapshots first. Read release notes for changed defaults (e.g. `enforce_internal_auth` in 1.20).

### K.7 Schedule

| Frequency | Task |
|---|---|
| Daily | Health script; check snapshots succeeded; review 5xx and latency |
| Weekly | Recall check (F.3) on 100 sample queries; review `/issues`; prune old snapshots |
| Monthly | Restore a snapshot into a test cluster; capacity review (H.2); check for new releases |
| Quarterly | Rotate API keys using `alt_api_key`; DR drill |

**Official docs:** https://qdrant.tech/documentation/concepts/snapshots/ · https://qdrant.tech/documentation/guides/administration/ · https://qdrant.tech/documentation/concepts/collections/#collection-aliases · https://github.com/qdrant/migration

---

## L. Extensions, Plugins & Ecosystem

Qdrant has no plugin system. The ecosystem is clients and integrations.

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| qdrant-client (Python) | Client | REST + gRPC client, local mode | `pip install qdrant-client` | Apache-2.0 | Matches server minor | Qdrant |
| @qdrant/js-client-rest | Client | Node / browser REST | `npm i @qdrant/js-client-rest` | Apache-2.0 | Same | Qdrant |
| go-client | Client | gRPC | `go get github.com/qdrant/go-client` | Apache-2.0 | Same | Qdrant |
| io.qdrant:client | Client | Java gRPC | Maven | Apache-2.0 | Same | Qdrant |
| Qdrant.Client | Client | .NET gRPC | `dotnet add package Qdrant.Client` | Apache-2.0 | Same | Qdrant |
| qdrant-client (Rust) | Client | Rust gRPC | `cargo add qdrant-client` | Apache-2.0 | Same | Qdrant |
| FastEmbed | Embeddings | Local ONNX embeddings, BM25 / SPLADE sparse | `pip install fastembed` | Apache-2.0 | Any | Qdrant |
| Qdrant Web UI | UI | Browse and query (`/dashboard`) | Bundled | Apache-2.0 | Bundled | Qdrant |
| Helm chart | Deploy | Kubernetes install | `helm repo add qdrant https://qdrant.github.io/qdrant-helm` | Apache-2.0 | K8s 1.2x | Qdrant |
| Qdrant Migration | Tooling | Copy data between vector DBs | Docker `registry.cloud.qdrant.io/library/qdrant-migration`, Homebrew, GitHub Releases | Apache-2.0 | — | Qdrant |
| LangChain `langchain-qdrant` | Framework | Vector store for RAG | `pip install langchain-qdrant` | MIT | — | LangChain + Qdrant |
| LlamaIndex Qdrant | Framework | Vector store | `pip install llama-index-vector-stores-qdrant` | MIT | — | LlamaIndex |
| Haystack `qdrant-haystack` | Framework | Document store | `pip install qdrant-haystack` | Apache-2.0 | — | deepset / community |
| Spark connector | ETL | Write DataFrames to Qdrant | Maven `io.qdrant:spark` | Apache-2.0 | Spark 3.x | Qdrant |
| Kafka sink | Streaming | Kafka Connect sink (`qdrant/qdrant-kafka`) | Confluent Hub | Apache-2.0 | — | Qdrant |
| Airflow provider | Orchestration | `QdrantIngestOperator` | `pip install apache-airflow-providers-qdrant` | Apache-2.0 | Airflow 2.x | Apache Airflow |

**Official docs:** https://qdrant.tech/documentation/interfaces/ · https://qdrant.tech/documentation/frameworks/ · https://qdrant.github.io/fastembed/

---

## M. Workload Profiles (Production-Ready Configurations)

> These are **starting points**. Validate each with a load test on your own data and queries.

### M.1 Local dev

- **Assumptions:** laptop, < 100 k points, one developer.
- **Config:** `docker run -p 6333:6333 -p 6334:6334 -v $PWD/qdrant_storage:/qdrant/storage qdrant/qdrant:v1.20.4`. Or `QdrantClient(":memory:")` local mode for unit tests.
- **Changed:** nothing; defaults are fine. `telemetry_disabled: true` if you prefer.
- **Trade-offs:** no auth, no TLS. Never expose the port.

### M.2 Small prod

- **Assumptions:** 1–5 M points, < 50 QPS, single node is acceptable, 4 vCPU / 16 GB.
```yaml
service: { api_key: ${QDRANT__SERVICE__API_KEY}, enable_tls: true }
storage:
  on_disk_payload: true
  snapshots_config: { snapshots_storage: s3 }
```
Collection: int8 scalar quantization `always_ram: true`, originals `on_disk: true`.
- **Changed:** auth, TLS, quantization, daily snapshots.
- **Trade-offs:** no HA. Node loss = downtime until restore.

### M.3 Medium prod

- **Assumptions:** 10–50 M points, 100–500 QPS, 3 nodes × 8 vCPU / 32 GB.
- **Config:** `cluster.enabled: true`; collections `shard_number: 6`, `replication_factor: 2`, `write_consistency_factor: 1`; JWT RBAC; strict mode on.
- **Changed:** distributed mode, replicas, more shards than nodes for growth.
- **Trade-offs:** 2× storage. Raft needs ≥ 3 nodes to survive one failure.

### M.4 High-throughput

- **Assumptions:** > 1,000 QPS search.
- **Config:** `default_segment_number` = vCPUs, binary or TurboQuant quantization in RAM with `rescore: true` and `oversampling: 2.0`, `hnsw_ef` 64–128, gRPC clients, `replication_factor: 3` so reads spread.
- **Changed:** more replicas (reads scale with replicas), compressed vectors.
- **Trade-offs:** recall must be measured; more RAM for replicas.

### M.5 Read-heavy, latency-focused

- **Assumptions:** p95 < 20 ms, rare writes (menus change nightly).
- **Config:** `default_segment_number: 2`, `max_segment_size_kb` large, HNSW and quantized vectors in RAM, payload index `city` with `is_tenant`.
- **Changed:** fewer, bigger segments → fewer graphs per query.
- **Trade-offs:** slower optimizer rebuilds after bulk updates.

### M.6 Write-heavy

- **Assumptions:** constant stream of new reviews (`restaurant_reviews`), 5k points/s.
- **Config:** `indexing_threshold_kb` higher (e.g. 50000), `wal_capacity_mb: 128`, `ordering: weak`, `wait=False` on upserts, `update_rate_limit` to protect search, `max_optimization_threads` = ½ vCPU.
- **Changed:** batch indexing instead of per-point.
- **Trade-offs:** new points are found by plain (slower) search until indexed.

### M.7 Analytics

- **Does not fit well.** Qdrant is a serving store, not an analytics engine: no GROUP BY or joins. Use `scroll` to export to Parquet and analyse in DuckDB/Spark. The Facet API (1.12+) counts payload values for simple dashboards.

**Official docs:** https://qdrant.tech/documentation/guides/optimize/ · https://qdrant.tech/documentation/guides/distributed_deployment/ · https://qdrant.tech/documentation/guides/multiple-partitions/

---

## N. Troubleshooting & Anti-Patterns

Each issue: **Symptom → Diagnose → Root causes → Fix → Prevent.**

### N.1 Connection exhaustion
- **Symptom:** clients time out connecting; `too many open files` in logs.
- **Diagnose:** `ss -tan | grep -c 6333`; `ulimit -n` inside the container.
- **Root causes:** a new client per request; low file-descriptor limit.
- **Fix:** reuse one client (D); raise `nofile` to 65536.
- **Prevent:** connection reuse in code review; alert on open sockets.

### N.2 High CPU
- **Symptom:** CPU 90 %+, search latency rises.
- **Diagnose:** `/metrics` → `collection_running_optimizations`; `/collections/<c>` → `optimizer_status`.
- **Root causes:** optimizer rebuilding HNSW after a bulk load; `exact: true` searches; large `hnsw_ef`.
- **Fix:** bulk-load with indexing off (F.6); cap `max_optimization_threads`; lower `hnsw_ef`.
- **Prevent:** strict mode `search_max_hnsw_ef`, `search_allow_exact: false`.

### N.3 High memory / OOM
- **Symptom:** container restarts, exit 137.
- **Diagnose:** `/telemetry?details_level=2` RAM per collection; `dmesg | grep -i oom`.
- **Root causes:** all vectors in RAM at float32; HNSW build peaks; payload in RAM.
- **Fix:** quantization + `on_disk: true` originals; `on_disk_payload: true`; `hnsw_config.on_disk: true`.
- **Prevent:** size with E.2 formula; leave 30 % headroom.

### N.4 Disk saturation
- **Symptom:** high iowait; latency spikes; write errors.
- **Diagnose:** `iostat -x 1`; `du -sh /qdrant/storage/*` ; `/qdrant/snapshots` size.
- **Root causes:** memmap vectors on slow disk; old snapshots kept locally; deleted points not vacuumed.
- **Fix:** NVMe/SSD; move snapshots to S3; let the vacuum optimizer run.
- **Prevent:** disk alert at 75 %; snapshot retention.

### N.5 Slow queries
- **Symptom:** p95 search > target.
- **Diagnose:** run the same query with `exact: true` vs ANN and compare time; check `indexed_vectors_count` vs `points_count`.
- **Root causes:** filter on a field without a payload index; points not yet indexed; `limit` very large; `with_vectors: true`.
- **Fix:** create payload index; wait for green; return only needed payload fields.
- **Prevent:** strict mode `unindexed_filtering_retrieve: false`.

### N.6 Lock contention (write vs search)
- **Symptom:** search slows during heavy upserts.
- **Diagnose:** correlate `rest_responses_duration_seconds` with upsert rate.
- **Root causes:** optimizer and updates compete for CPU; `wait=true` with `ordering: strong`.
- **Fix:** `update_rate_limit`; separate write window; `ordering: weak`.
- **Prevent:** write-heavy profile (M.6).

### N.7 Replication lag / inconsistency
- **Symptom:** a point written is not found on some reads.
- **Diagnose:** `/collections/<c>/cluster` shard states (`Partial`, `Recovery`).
- **Root causes:** `write_consistency_factor: 1` with a slow replica; network partition.
- **Fix:** read with `consistency: "majority"` for critical reads; raise write consistency.
- **Prevent:** monitor shard states; healthy network between nodes.

### N.8 Cache misses (page cache)
- **Symptom:** first queries after restart are slow; steady disk reads.
- **Diagnose:** `vmstat 1` (bi column); RAM vs `on_disk` data size.
- **Root causes:** memmapped data larger than free RAM.
- **Fix:** keep quantized vectors `always_ram: true`; add RAM; warm up with sample queries.
- **Prevent:** capacity plan using E.2.

### N.9 Connection leaks
- **Symptom:** open sockets grow over days.
- **Diagnose:** `ss -tanp | grep 6334 | wc -l` on the app host over time.
- **Root causes:** gRPC channels created per request and never closed.
- **Fix:** single shared client, closed on shutdown.
- **Prevent:** lint rule / code review; dashboard for socket count.

### N.10 Excessive indexing
- **Symptom:** slow upserts, high RAM, many payload indexes.
- **Diagnose:** `/collections/<c>` → `payload_schema`.
- **Root causes:** indexing every payload field "just in case"; full-text index on long text.
- **Fix:** drop unused indexes `DELETE /collections/<c>/index/<field>`.
- **Prevent:** index only fields used in filters.

### N.11 Poor partitioning
- **Symptom:** one node hot, others idle; one tenant slows everyone.
- **Diagnose:** `/collections/<c>/cluster` points per shard.
- **Root causes:** custom shard key with skewed tenants; `shard_number` = 1 in a cluster.
- **Fix:** more shards + rebalance (move shards); `is_tenant` payload index for many small tenants.
- **Prevent:** model tenant sizes before choosing shard keys (F.5).

### N.12 Unnecessary background jobs
- **Symptom:** CPU busy with no traffic.
- **Diagnose:** optimizer status; snapshot schedules; telemetry.
- **Root causes:** frequent full re-uploads trigger rebuilds; snapshot cron too often.
- **Fix:** upsert only changed points; snapshot daily, not hourly.
- **Prevent:** change-data-capture feed instead of full reloads.

### N.13 Collection status yellow / grey for long (Qdrant-specific)
- **Symptom:** status stays `yellow` or `grey`.
- **Diagnose:** `GET /collections/<c>` → `optimizer_status`; `/issues`.
- **Root causes:** optimizer still running (yellow); optimizations paused after a restart until the next update (grey, 1.9+). Any update operation restarts them.
- **Fix:** wait; for grey, trigger with an empty `PATCH /collections/<c>` `{"optimizers_config": {}}`.
- **Prevent:** alert if yellow > 1 h.

### N.14 Shard `Dead` after node loss (Qdrant-specific)
- **Symptom:** `/cluster` shows shard state `Dead`.
- **Diagnose:** `GET /collections/<c>/cluster`.
- **Root causes:** node down with `replication_factor: 1`; disk lost.
- **Fix:** with replicas, Qdrant recovers the shard from a healthy peer; without, restore from snapshot.
- **Prevent:** `replication_factor` ≥ 2 in prod.

### N.15 Wrong vector size or distance (Qdrant-specific)
- **Symptom:** `Wrong input: Vector dimension error`; or results look random.
- **Diagnose:** compare model output size with `GET /collections/<c>` config.
- **Root causes:** model changed (768 → 1024) without new collection; dot product used on non-normalized vectors.
- **Fix:** new collection + alias switch (K.3).
- **Prevent:** store model name and version in collection metadata (1.16+) or in a config file.

### Anti-patterns

- One collection per tenant (thousands of collections) → use one collection + `is_tenant` index.
- Storing full documents in payload → store IDs and short fields; keep text in Postgres/S3.
- `exact: true` in production paths.
- Public port 6333 without API key.

**Official docs:** https://qdrant.tech/documentation/guides/common-errors/ · https://qdrant.tech/documentation/guides/optimize/ · https://qdrant.tech/documentation/guides/distributed_deployment/

---

## O. Quick Reference & Checklists

### O.1 Admin commands

| Task | Command |
|---|---|
| List collections | `curl -H "api-key: $K" $H/collections` |
| Collection info | `curl -H "api-key: $K" $H/collections/menu_items` |
| Create payload index | `curl -X PUT -H "api-key: $K" $H/collections/menu_items/index -d '{"field_name":"city","field_schema":"keyword"}'` |
| Count points | `curl -X POST -H "api-key: $K" $H/collections/menu_items/points/count -d '{"exact":true}'` |
| Snapshot | `curl -X POST -H "api-key: $K" $H/collections/menu_items/snapshots` |
| Cluster status | `curl -H "api-key: $K" $H/cluster` |
| Shard placement | `curl -H "api-key: $K" $H/collections/menu_items/cluster` |
| Switch alias | see K.3 |
| Delete by filter | `curl -X POST -H "api-key: $K" $H/collections/menu_items/points/delete -d '{"filter":{"must":[{"key":"restaurant_id","match":{"value":<id>}}]}}'` |
| Metrics | `curl -H "api-key: $K" $H/metrics` |

### O.2 Top 20 parameters

| # | Parameter | Where | Why it matters |
|---|---|---|---|
| 1 | `hnsw_config.m` | collection | Graph links; recall vs RAM |
| 2 | `hnsw_config.ef_construct` | collection | Build quality vs time |
| 3 | `params.hnsw_ef` | query | Recall vs latency per query |
| 4 | `quantization_config` | collection | RAM 4–32× smaller |
| 5 | `quantization.always_ram` | collection | Keep compressed vectors in RAM |
| 6 | `vectors.on_disk` | collection | Originals on disk |
| 7 | `on_disk_payload` | config/collection | Payload RAM |
| 8 | `hnsw_config.on_disk` | collection | Graph RAM |
| 9 | `shard_number` | collection | Parallelism, growth |
| 10 | `replication_factor` | collection | HA, read scale |
| 11 | `write_consistency_factor` | collection | Durability vs speed |
| 12 | `optimizers_config.indexing_threshold_kb` | collection | When HNSW is built |
| 13 | `optimizers_config.default_segment_number` | collection | Latency vs throughput |
| 14 | `optimizers_config.max_segment_size_kb` | collection | Segment size |
| 15 | `optimizers_config.deleted_threshold` | collection | Vacuum trigger |
| 16 | `max_optimization_threads` | config | CPU for background work |
| 17 | `wal_config.wal_capacity_mb` | collection | Write buffering |
| 18 | `service.api_key` / `jwt_rbac` | config | Security |
| 19 | `strict_mode_config` | collection | Cost and abuse limits |
| 20 | `storage.performance.max_search_threads` | config | Search CPU |

### O.3 Checklists

**Performance**
- [ ] Payload index on every filtered field
- [ ] Quantization on for > 1 M points, recall measured
- [ ] Clients reused; gRPC for high QPS
- [ ] Bulk loads with indexing deferred
- [ ] `hnsw_ef` tuned against a recall target

**Production readiness**
- [ ] Version pinned (`qdrant/qdrant:v1.20.4`)
- [ ] ≥ 3 nodes, `replication_factor` ≥ 2
- [ ] Snapshots to S3, restore tested
- [ ] Aliases used by the app
- [ ] Load test done on a profile from M

**Security**
- [ ] API key or JWT RBAC on
- [ ] TLS for clients and between nodes
- [ ] Port 6333/6334/6335 not public
- [ ] Keys in a secret manager, rotated
- [ ] Encrypted volumes and snapshot bucket

**Monitoring**
- [ ] `/metrics` scraped by Prometheus
- [ ] Alerts: status not green, shard not Active, p95 latency, RAM > 85 %, disk > 75 %
- [ ] `/readyz` in load balancer health checks
- [ ] Weekly recall check

**Cost**
- [ ] Quantization and on-disk originals reviewed
- [ ] Unused collections and indexes removed
- [ ] Snapshot retention set
- [ ] Waste Hunt (H.8) run quarterly

**Official docs:** https://qdrant.tech/documentation/guides/configuration/ · https://qdrant.tech/documentation/concepts/

---

## Sources

- Qdrant documentation home — https://qdrant.tech/documentation/
- Collections — https://qdrant.tech/documentation/concepts/collections/
- Points — https://qdrant.tech/documentation/concepts/points/
- Search and Query API — https://qdrant.tech/documentation/concepts/search/ · https://qdrant.tech/documentation/concepts/hybrid-queries/
- Filtering — https://qdrant.tech/documentation/concepts/filtering/
- Payload / indexing — https://qdrant.tech/documentation/concepts/payload/ · https://qdrant.tech/documentation/concepts/indexing/
- Storage — https://qdrant.tech/documentation/concepts/storage/
- Optimizer — https://qdrant.tech/documentation/concepts/optimizer/
- Snapshots — https://qdrant.tech/documentation/concepts/snapshots/
- Quantization — https://qdrant.tech/documentation/guides/quantization/
- Optimize — https://qdrant.tech/documentation/guides/optimize/
- Distributed deployment — https://qdrant.tech/documentation/guides/distributed_deployment/
- Multitenancy — https://qdrant.tech/documentation/guides/multiple-partitions/
- Security — https://qdrant.tech/documentation/guides/security/
- Monitoring — https://qdrant.tech/documentation/guides/monitoring/
- Configuration — https://qdrant.tech/documentation/guides/configuration/
- Administration — https://qdrant.tech/documentation/guides/administration/
- Common errors — https://qdrant.tech/documentation/guides/common-errors/
- Qdrant Cloud — https://qdrant.tech/documentation/cloud/
- Release notes — https://github.com/qdrant/qdrant/releases

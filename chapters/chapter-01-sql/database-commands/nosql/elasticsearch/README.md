# Elasticsearch (and OpenSearch) — Architecture, Configuration & Efficiency Guide

> Commands reference: [../elasticsearch.md](../elasticsearch.md)
> Versions covered: Elasticsearch 9.6 (current, released 2026-12-07), 9.5 and 9.4 (still patched), and 8.19 (the last 8.x minor, still patched). 8.18 and earlier 8.x minors, plus all of 7.x, are out of scope except for history. OpenSearch 3.10 (current) and 2.19 (maintained 2.x line) are noted wherever they differ.
> Editions / services: Elasticsearch self-managed under the free licence ("Free and open" / Basic), Platinum (existing customers only, no new sales) and Enterprise subscriptions; Elastic Cloud Hosted (formerly Elasticsearch Service / ESS), Elastic Cloud Serverless, Elastic Cloud Enterprise (ECE) and Elastic Cloud on Kubernetes (ECK). OpenSearch (Apache 2.0) self-managed, plus Amazon OpenSearch Service (managed domains) and Amazon OpenSearch Serverless (collections).
> Last verified: 2026-12-17 (versions, JVM heap rules, shard sizing, circuit breakers, thread pools, translog, disk watermarks, node caches, subscription tiers and Amazon OpenSearch Service storage options checked against elastic.co/docs, docs.opensearch.org, docs.aws.amazon.com and GitHub releases on this date)

**How to read this guide.** Every feature carries one label:
`Native` (in the free Elasticsearch distribution or in OpenSearch) · `Native (paid edition / license)` (needs a Platinum or Enterprise subscription, or an Elastic Cloud deployment at that level) · `Managed-service only` (Elastic Cloud Hosted / Serverless, or Amazon OpenSearch Service / Serverless) · `External tool (OSS)` · `External tool (commercial)`.
"Default" always means the documented out-of-the-box value. "Starting point" is a rule of thumb to begin load testing from, never a promise of the best value.

**Elasticsearch vs OpenSearch in one paragraph.** OpenSearch forked from Elasticsearch 7.10.2 in 2021, when Elastic moved off Apache 2.0. The two still share the core ideas in this guide (Lucene segments, shards, replicas, translog, refresh, the same family of caches and thread pools). They differ in the details: setting names for security and lifecycle (`_plugins/_security`, ISM instead of ILM), the absence of the Elastic-licensed features in OpenSearch, OpenSearch-only features (segment replication, remote-backed storage, searchable snapshots without a paid tier), and the managed services. Where this guide says "OpenSearch:" it is pointing out such a difference. Anything not marked applies to both, but always confirm against your engine's docs.

---

## ⚡ Efficiency at a Glance

The question this guide answers: *how do I make an Elasticsearch cluster index and search the most data with the fewest nodes, the least heap and the least disk, with nothing idle or over-provisioned?* These are the levers, roughly in order of impact.

| Lever | What it saves | Type (Native/Paid/Managed/External) | Where configured | Section |
|---|---|---|---|---|
| Right-size shards (10–50 GB, under 200M docs each) and stop oversharding | Heap (per-shard and per-field overhead), master load, search threads | Native | Index template `number_of_shards`, ILM/ISM rollover `max_primary_shard_size` | F, G, H |
| Leave heap auto-sized, or set `-Xms` = `-Xmx` at no more than 50% of RAM and below the compressed-oops threshold (~26–30 GB) | RAM; gives the OS page cache the other half for Lucene files | Native | `jvm.options.d/*.options` | C, E |
| Explicit mappings: `keyword` vs `text` on purpose, `index: false` / `doc_values: false` / `enabled: false` on fields you never search or aggregate | Disk, heap, indexing CPU; prevents mapping explosion | Native | Index template / component template mappings | F, H |
| Data tiers (hot / warm / cold / frozen) driven by ILM (OpenSearch: ISM) | Fast-disk cost for old data | Native (tiers, ILM); cold/frozen searchable snapshots are Native (paid edition / license) | ILM policy + node roles `data_hot`, `data_warm`, ... | G, H |
| Searchable snapshots (frozen tier) / UltraWarm + cold storage (Amazon) / remote-backed storage (OpenSearch) | Most of the disk for rarely searched data; replicas not needed | Native (paid edition / license) in Elasticsearch; Managed-service only on Amazon; Native in OpenSearch (remote store) | ILM `searchable_snapshot` action; ISM `warm_migration` / `cold_migration` | E, H |
| Bulk indexing with 5–15 MB requests and several parallel clients | Indexing CPU, network round trips, merge churn | Native | Client bulk helpers | D, F |
| Longer `refresh_interval` (for example `30s`, or `-1` during backfills) | Segment creation, merge CPU, refresh threads | Native | Index setting `index.refresh_interval` | F |
| Replicas `0` during a one-off initial load, then back to `1` | Half the indexing work and disk during the load | Native | Index setting `index.number_of_replicas` | F, M |
| Filter context (`bool.filter`) instead of scoring queries for yes/no conditions | Scoring CPU; makes results cacheable in the node query cache | Native | Query DSL | E, F |
| Shard request cache for repeated `size: 0` aggregation dashboards | Re-computation of aggregations on unchanged shards | Native | `indices.requests.cache.size`, `?request_cache=true` | E |
| Index sorting on the field most queries sort or filter by | Query time via early termination; better compression | Native | Index setting `index.sort.*` (creation only) | F |
| Force merge read-only indices to 1 segment (off-peak) | Heap per segment, disk (purges deleted docs), search latency | Native | `POST <index>/_forcemerge?max_num_segments=1`, ILM `forcemerge` action | F, K |
| `best_compression` codec (and synthetic `_source` / `logsdb` mode where licensed) | Disk, typically 15–30% or more for logs ⚠️ VERIFY ratio for your data | Native; synthetic `_source` is Native (paid edition / license) from 8.17 | `index.codec`, `index.mode: logsdb`, `_source.mode` | H |
| Dedicated master nodes (3) and coordinating-only nodes for heavy fan-out | Keeps the cluster state stable under data-node load; avoids over-sizing data nodes | Native | `node.roles` | A, G |
| Long-lived HTTP client with keep-alive and a bounded connection pool per process | TCP/TLS handshakes, HTTP worker threads | Native (official clients) | Client constructor | D |
| Elastic Cloud autoscaling / Serverless; Amazon OpenSearch Auto-Tune and OpenSearch Optimized instances (OR1/OR2/OM2/OI2) | Over-provisioned capacity; manual resizing | Managed-service only | Cloud console / API / Terraform | H |
| Snapshot lifecycle (SLM / OpenSearch snapshot management) to object storage instead of keeping extra replicas for "backup" | Disk spent on replicas used as backups | Native | `_slm/policy`, `_plugins/_sm` | G, K |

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

The command file ([../elasticsearch.md](../elasticsearch.md)) explains *what* an inverted index, an analyzer and `text` vs `keyword` are. This section explains *how the server runs*: which process does what, where bytes go on disk, and why some settings cost heap while others cost disk.

### A.1 The pieces

| Component | What it is | Label |
|---|---|---|
| Node | One `elasticsearch` (or `opensearch`) JVM process. A node has one or more **roles** set in `node.roles`. | Native |
| Cluster | A set of nodes with the same `cluster.name` that share one **cluster state** (index metadata, mappings, shard routing table). | Native |
| Master-eligible node (`master`) | Can be elected master. The elected master is the only node that changes the cluster state (create index, allocate shard, update mapping). Run **3** dedicated ones in production. | Native |
| Voting-only master node (`master` + `voting_only`) | Votes in elections but is never elected; a cheap tie-breaker. | Native |
| Data nodes (`data`, or tiered `data_content`, `data_hot`, `data_warm`, `data_cold`, `data_frozen`) | Hold shards; do the indexing, searching and aggregating. Tier roles drive ILM data movement. | Native (frozen tier needs a paid licence, see H) |
| Ingest node (`ingest`) | Runs ingest pipelines (grok, date parse, enrich, inference) before a document is indexed. | Native |
| Coordinating-only node (`node.roles: []`) | Receives client requests, fans them out to shards, merges results. Holds no data. Useful in front of heavy aggregations. | Native |
| ML node (`ml`), transform node (`transform`), remote client (`remote_cluster_client`) | Machine learning jobs, transforms, cross-cluster search/replication client. ML is mostly paid. | Native / Native (paid edition / license) |
| Index | A logical namespace (like a table). Physically it is split into **primary shards**, each copied into **replica shards**. | Native |
| Shard | One Lucene index. Every search on an index runs once per shard, on one search thread per shard. | Native |
| Segment | An immutable mini-index inside a shard. New documents create new segments; background **merges** combine them. | Native |
| Translog | A per-shard write-ahead log that makes acknowledged writes durable before they reach a Lucene commit. | Native |
| Data stream | An append-only alias over hidden, time-based backing indices (`.ds-<name>-<date>-<gen>`). The usual container for logs and metrics. | Native |
| Kibana / OpenSearch Dashboards | UI and management app. Not part of the cluster, but stores its state in system indices. | Native |

OpenSearch: node role `cluster_manager` replaces `master` (the old name still works with a deprecation warning ⚠️ VERIFY current status in 3.x), and there is a `search` role for nodes that only serve searchable snapshot / remote-store searches.

### A.2 Process and thread model

- One JVM per node. All work happens on **named thread pools** (`search`, `write`, `get`, `refresh`, `merge`, `snapshot`, `management`, ...). Each pool has a fixed size or a scaling size and, for fixed pools, a bounded queue. When a queue is full, the request is **rejected** with HTTP 429 (`es_rejected_execution_exception`). Rejections are back-pressure, not a bug: the client should retry with backoff. See C.4.
- Pool sizes are derived from `node.processors` (defaults to the number of available processors; accepts fractions, so it can match a container CPU limit).
- Networking uses Netty event loops for both the HTTP layer (port 9200) and the transport layer (node-to-node, port 9300).
- **Heap vs off-heap**: the JVM heap holds cluster state, mappings, per-segment field metadata, caches (query cache, request cache, fielddata), in-flight requests and aggregation buckets. Lucene index files are read through **memory-mapped files** (`mmapfs`/`hybridfs`), so they live in the **OS page cache**, outside the heap. This is why the rule is "heap ≤ 50% of RAM": the other half is the real read cache. Vector (HNSW) graphs also want page cache (or off-heap memory) to be fast.

### A.3 Storage: segments, translog, on-disk format

```text
<path.data>/
  indices/<index-uuid>/<shard-id>/
    index/        Lucene segment files (_0.cfs, _0.si, .tim/.tip terms, .doc/.pos postings,
                  .dvd/.dvm doc values, .kdd/.kdi BKD points, .vec/.vem/.vex vectors, segments_N)
    translog/     translog-N.tlog + translog.ckp (write-ahead log)
    _state/       shard state metadata
  _state/         node metadata (node id, cluster UUID)
```

⚠️ VERIFY the exact Lucene file extensions for your Lucene version (Elasticsearch 9.x ships Lucene 10.x); the layout above is illustrative.

- **Segments are immutable.** An update is "mark old doc deleted + index a new doc". A delete just sets a bit in a `.liv` file. Space is reclaimed only when segments merge.
- **Merges** run on the `merge` thread pool using the tiered merge policy. They cost CPU and I/O, and need free disk (a merge can temporarily need roughly the size of the segments being merged).
- **Translog**: every indexing operation is written to the translog. By default (`index.translog.durability: request`) the translog is fsynced before the request returns success, so an acknowledged write survives a crash. A **flush** performs a Lucene commit (fsync of segments) and trims the translog.
- **Compression**: stored fields (`_source`) use LZ4 by default, or a stronger codec with `index.codec: best_compression`. Doc values and postings use their own encodings.

### A.4 Index structures (which structure answers which query)

| Structure | Built for | Lives in | Turn off with |
|---|---|---|---|
| Inverted index (terms → postings) | Full-text `match`, `term`, `prefix`, `wildcard` on `text`/`keyword` | Disk + page cache | `"index": false` |
| Doc values (columnar, per field) | Sorting, aggregations, scripting on `keyword`, numeric, date, `ip`, `geo_point` | Disk + page cache | `"doc_values": false` |
| BKD tree (points) | Numeric, date, `ip`, `geo` range queries | Disk + page cache | `"index": false` (doc values can still serve slow ranges) |
| Fielddata | Aggregating/sorting on a `text` field (off by default) | **JVM heap** | Leave `fielddata: false` (default) and aggregate on a `keyword` sub-field |
| Global ordinals | Fast `terms` aggregations on `keyword` fields | JVM heap (built per shard, rebuilt after refresh) | `eager_global_ordinals: true` moves the cost to refresh time |
| HNSW graph (`dense_vector` with `index: true`) | Approximate kNN vector search | Disk + page cache / off-heap | `"index": false` (brute-force only); quantization (`int8_hnsw`, `int4_hnsw`, `bbq_hnsw`) shrinks it ⚠️ VERIFY default `index_options.type` for your version |
| Stored fields / `_source` | Returning the original document, reindex, update | Disk | `_source.enabled: false` (breaks reindex/update), or synthetic `_source` (paid) |

### A.5 Write path

1. Client sends a document (or a `_bulk` batch) to any node; that node becomes the **coordinating node**.
2. If the request needs an ingest pipeline, it runs on an ingest node first.
3. The coordinating node routes each doc to its primary shard: `shard = hash(_routing or _id) % number_of_primary_shards`. (This is why the primary count cannot change in place; use split/shrink or reindex.)
4. The primary validates the doc against the mapping (may trigger a dynamic **mapping update** through the master), writes it to the in-memory indexing buffer and the translog.
5. The primary forwards the operation to all **in-sync** replica copies in parallel. Each replica does the same work (document replication).
6. Once the in-sync copies acknowledge, the primary acknowledges the client. `wait_for_active_shards` (default `1`, the primary) only controls how many copies must be *active* before the write starts; it is not a quorum write.
7. Every `refresh_interval` (default 1 s, only for indices searched in the last 30 s), the buffer becomes a new searchable segment. **This is near-real-time (NRT) search**: a successful write is durable immediately but visible to search only after the next refresh. `GET <index>/_doc/<id>` is real-time (it can read from the translog).

OpenSearch difference: **segment replication** (`index.replication.type: SEGMENT`) makes only the primary index documents; replicas copy finished segments. It cuts replica CPU at the cost of slightly stale replicas. It is the required mode for remote-backed storage and for Amazon's OpenSearch Optimized (OR1/OR2/OM2/OI2) instances.

### A.6 Read path (query then fetch)

1. The coordinating node resolves the target indices/aliases and picks **one copy** (primary or replica) of each shard, using adaptive replica selection (based on queue size and response time of each node).
2. **Query phase**: each selected shard runs the query locally on one thread of the `search` pool, scores, and returns only the top `from + size` doc IDs and sort values (and partial aggregation results).
3. The coordinating node merges the per-shard lists into the global top N, and reduces aggregations (in batches controlled by `batched_reduce_size`, default 512 shard results ⚠️ VERIFY).
4. **Fetch phase**: it asks only the shards that own the winning docs for `_source` / fields / highlights.
5. It returns the response. With `search_type=dfs_query_then_fetch` an extra round first gathers global term statistics for more accurate scoring (rarely worth the cost).

The cost model that follows from this: **search cost grows with the number of shards hit**, not just with data size. Ten 5 GB shards cost more coordination, more threads and more heap than one 50 GB shard holding the same docs.

### A.7 Memory areas

| Area | What uses it | Bounded by |
|---|---|---|
| JVM heap: cluster state, mappings | Every node keeps the full cluster state | Number of indices, fields and shards (master needs ~1 GB heap per 3,000 indices) |
| JVM heap: per-shard and per-segment overhead | Field metadata per segment per mapped field | Number of shards × segments × fields |
| JVM heap: indexing buffer | Docs not yet refreshed | `indices.memory.index_buffer_size` (default 10% of heap, shared by active shards) |
| JVM heap: node query cache | Filter bitsets | `indices.queries.cache.size` (10%) |
| JVM heap: shard request cache | Whole shard-level responses (`size: 0`) | `indices.requests.cache.size` (1%) |
| JVM heap: fielddata, global ordinals | `text` field aggregations, `terms` aggs | `indices.fielddata.cache.size` (unbounded) + fielddata breaker (40%) |
| JVM heap: in-flight requests, aggregation buckets | Search/bulk requests | Request breaker (60%), in-flight breaker (100%), parent breaker (95% real memory), `search.max_buckets` |
| OS page cache | Lucene segment files, HNSW vectors | Whatever RAM the heap does not take |
| Off-heap direct memory | Netty buffers | JVM `MaxDirectMemorySize` (set automatically ⚠️ VERIFY) |

### A.8 Replication, consistency and sequence numbers

- Each operation on a primary gets a **sequence number** and the primary's **primary term**. Replicas track a **local checkpoint**; the primary computes the **global checkpoint** (the highest seq no that every in-sync copy has). These drive fast peer recovery (replay ops after the global checkpoint instead of copying files) and safe primary promotion.
- **In-sync allocation IDs** (stored in the cluster state) record which copies are up to date. Only an in-sync copy can be promoted to primary, so acknowledged writes are not lost when a primary fails.
- Consistency: writes are linearizable per document through `if_seq_no` + `if_primary_term` (optimistic concurrency). Searches are eventually consistent (refresh), and two searches may hit different copies, so use `preference=<session-id>` for a stable view in pagination.
- Cluster coordination (7.0+) uses a Raft-like quorum of master-eligible nodes; `discovery.seed_hosts` and `cluster.initial_master_nodes` (first bootstrap only) replace the old `minimum_master_nodes`.

### A.9 Sharding

- **Primary count** is fixed at creation (default `1` since 7.0). Change it with `_split` (multiply), `_shrink` (divide) or `_reindex`.
- **Replica count** is dynamic (default `1`).
- Routing: default by `_id`; custom `routing` puts related docs on one shard (faster targeted queries, risk of hot shards). `index.routing_partition_size` spreads a routing value over several shards.
- Time-based data: let **rollover** create a new backing index when a primary shard reaches `max_primary_shard_size` (50 GB in Elastic's default policies) or an age limit, so each shard is born the right size.

### A.10 Deployment models

| Model | Who runs nodes | Notes | Label |
|---|---|---|---|
| Self-managed (tar, deb/rpm, Docker) | You | Full control; you own upgrades, snapshots, TLS. | Native |
| ECK (Elastic Cloud on Kubernetes) | You, on Kubernetes, with Elastic's operator | Basic features free; enterprise features need an Enterprise licence. | Native / Native (paid edition / license) |
| ECE (Elastic Cloud Enterprise) | You, on your hardware, with Elastic's orchestration | Requires an Enterprise subscription. | Native (paid edition / license) |
| Elastic Cloud Hosted | Elastic, on AWS/GCP/Azure | Deployment templates, autoscaling, tiers, snapshots to Elastic's repo. | Managed-service only |
| Elastic Cloud Serverless | Elastic | No nodes or shards to size; compute and storage separated (object store as source of truth); billed by usage. Search, Observability and Security project types. Many cluster/node settings are not exposed. | Managed-service only |
| OpenSearch self-managed / OpenSearch Kubernetes Operator | You | Apache 2.0; security plugin bundled. | Native / External tool (OSS) |
| Amazon OpenSearch Service | AWS | "Domains" with instance types, UltraWarm, cold storage, OR1/OR2/OM2/OI2 optimized instances, Auto-Tune, Multi-AZ with Standby. | Managed-service only |
| Amazon OpenSearch Serverless | AWS | "Collections" (search, time series, vector search) billed by OpenSearch Compute Units (OCUs); no shards or nodes; subset of APIs. | Managed-service only |

### A.11 Architecture diagram

```mermaid
flowchart LR
    C[Client app<br/>HTTP + keep-alive] -->|REST :9200| CO[Coordinating node]
    CO -->|ingest pipeline| IN[Ingest node]
    IN --> P1
    CO -->|route by _id hash| P1[(Primary shard 0<br/>buffer + translog)]
    P1 -->|replicate op| R1[(Replica shard 0)]
    P1 -->|refresh 1s| SEG[Lucene segments<br/>page cache]
    SEG -->|merge| SEG
    P1 -->|flush| DISK[(Disk: segments + translog)]
    CO -->|query phase| R1
    CO -->|query phase| P2[(Primary shard 1)]
    M[3 master-eligible nodes<br/>cluster state] -.publishes state.-> CO
    M -.-> P1
    M -.-> R1
    ILM[ILM / ISM] -->|rollover, move tier,<br/>snapshot| FROZEN[(Object store:<br/>snapshots / frozen tier)]
```

**Official docs:** [Elasticsearch architecture: clusters, nodes, shards](https://www.elastic.co/docs/deploy-manage/distributed-architecture) · [Node roles](https://www.elastic.co/docs/deploy-manage/distributed-architecture/clusters-nodes-shards/node-roles) · [Reading and writing documents](https://www.elastic.co/docs/deploy-manage/distributed-architecture/reading-and-writing-documents) · [Near real-time search](https://www.elastic.co/docs/manage-data/data-store/near-real-time-search) · [OpenSearch segment replication](https://docs.opensearch.org/latest/tuning-your-cluster/availability-and-recovery/segment-replication/index/)

---

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Command (example) | Good for | Label |
|---|---|---|---|
| Archive (tar.gz / zip) | `curl -O https://artifacts.elastic.co/downloads/elasticsearch/elasticsearch-<version>-linux-x86_64.tar.gz && tar -xzf elasticsearch-<version>-linux-x86_64.tar.gz` | Laptops, quick tests, custom layouts | Native |
| Debian / RPM package | `sudo apt-get install elasticsearch` (after adding Elastic's APT repo and GPG key) / `sudo dnf install elasticsearch` | VMs and bare metal with systemd | Native |
| Docker | `docker run -p 9200:9200 -e discovery.type=single-node docker.elastic.co/elasticsearch/elasticsearch:<version>` | Dev, CI, containers | Native |
| ECK on Kubernetes | `kubectl create -f https://download.elastic.co/downloads/eck/<eck-version>/crds.yaml` then `operator.yaml`, then apply an `Elasticsearch` resource | Production on Kubernetes | Native (basic) / Native (paid edition / license) |
| Helm (Elastic's `eck-stack` / `eck-elasticsearch` charts) | `helm install es-quickstart elastic/eck-elasticsearch` | GitOps on Kubernetes | Native |
| `start-local` script | `curl -fsSL https://elastic.co/start-local \| sh` | One-command local ES + Kibana in Docker (dev only) | Native ⚠️ VERIFY current URL |
| Elastic Cloud Hosted / Serverless | Cloud console, `ecctl`, Terraform `elastic/ec` provider | Managed | Managed-service only |
| OpenSearch tar / deb / rpm / Docker | `docker run -p 9200:9200 -e discovery.type=single-node -e OPENSEARCH_INITIAL_ADMIN_PASSWORD=<strong-password> opensearchproject/opensearch:<version>` | OpenSearch self-managed | Native |
| OpenSearch Kubernetes Operator | `helm repo add opensearch-operator https://opensearch-project.github.io/opensearch-k8s-operator/` then `helm install opensearch-operator opensearch-operator/opensearch-operator` | OpenSearch on Kubernetes | External tool (OSS) |
| Amazon OpenSearch Service | `aws opensearch create-domain ...` | Managed OpenSearch | Managed-service only |

The command file already shows a single-node Docker run with security turned off. Do not copy that into anything reachable from a network: since 8.0, security (TLS + passwords) is on by default, and a fresh node prints an `elastic` password and an enrollment token on first start.

### B.2 Version policy

- Elasticsearch publishes a new minor roughly every couple of months. Elastic supports the latest minors of the current major plus the last minor of the previous major (8.19 for the 9.x era) ⚠️ VERIFY end-of-life dates on the Elastic product end-of-life page.
- **Upgrade path to 9.x**: you must be on **8.19** first (run the Upgrade Assistant in Kibana; it flags deprecated settings and indices created before 8.0 that must be reindexed or marked read-only) ⚠️ VERIFY whether 8.18 is still accepted as a starting point.
- OpenSearch 3.x requires Java 21 and is based on Lucene 10; indices created in OpenSearch 1.x must be reindexed before an upgrade to 3.x ⚠️ VERIFY.
- The bundled JDK is the supported JVM. Use it unless you have a specific reason not to.

### B.3 Config file locations

| File | Purpose | tar.gz | deb / rpm | Docker image |
|---|---|---|---|---|
| `elasticsearch.yml` | Node and cluster settings | `$ES_HOME/config/` | `/etc/elasticsearch/` | `/usr/share/elasticsearch/config/` |
| `jvm.options.d/*.options` | Heap size and JVM flags (your overrides) | `$ES_HOME/config/jvm.options.d/` | `/etc/elasticsearch/jvm.options.d/` | `/usr/share/elasticsearch/config/jvm.options.d/` |
| `jvm.options` | Shipped JVM defaults (do not edit) | `$ES_HOME/config/` | `/etc/elasticsearch/` | `/usr/share/elasticsearch/config/` |
| `log4j2.properties` | Logging | `$ES_HOME/config/` | `/etc/elasticsearch/` | `/usr/share/elasticsearch/config/` |
| `elasticsearch.keystore` | Secure settings (passwords, cloud credentials) | `$ES_HOME/config/` | `/etc/elasticsearch/` | `/usr/share/elasticsearch/config/` |
| Data (`path.data`) | Shards | `$ES_HOME/data` | `/var/lib/elasticsearch` | `/usr/share/elasticsearch/data` |
| Logs (`path.logs`) | Server, slow, deprecation, audit, GC logs | `$ES_HOME/logs` | `/var/log/elasticsearch` | stdout (JSON) + `/usr/share/elasticsearch/logs` |
| systemd env file | `ES_JAVA_OPTS`, `ES_PATH_CONF` | n/a | `/etc/default/elasticsearch` (deb) / `/etc/sysconfig/elasticsearch` (rpm) | n/a |

OpenSearch uses the same layout with `opensearch` in every name: `opensearch.yml`, `/etc/opensearch/`, `/usr/share/opensearch/config/`, `OPENSEARCH_JAVA_OPTS`, `opensearch-keystore`.

Multiple data paths (`path.data` as a list) are deprecated since 7.13; use one path per node (RAID or one node per disk) ⚠️ VERIFY whether 9.x has removed it.

### B.4 Environment variables

| Variable | Effect | Note |
|---|---|---|
| `ES_JAVA_OPTS` | Extra JVM flags; **overrides** all `jvm.options` files | Convenient in Docker; Elastic recommends `jvm.options.d` files for production |
| `ES_PATH_CONF` | Directory that holds `elasticsearch.yml` | Set by the packages |
| `ES_TMPDIR` | JVM temp dir | Must not be on a `noexec` mount |
| `ELASTIC_PASSWORD` (Docker) | Sets the `elastic` user password at first start | Prefer `ELASTIC_PASSWORD_FILE` with a Docker secret |
| Any setting as env var (Docker) | `-e cluster.name=prod` or `-e indices.memory.index_buffer_size=20%` | Docker image maps dotted env names to settings |
| `${VAR}` in `elasticsearch.yml` | `node.name: ${HOSTNAME}` | Variable substitution at startup |
| `OPENSEARCH_INITIAL_ADMIN_PASSWORD` | Required admin password for OpenSearch 2.12+ demo security setup | OpenSearch only |

### B.5 OS prerequisites (these are bootstrap checks in production mode)

When a node binds to a non-loopback address (`network.host` not localhost) it enters **production mode** and runs **bootstrap checks**. A failed check stops the node from starting.

```bash
# Virtual memory map areas for mmap (Lucene)
sudo sysctl -w vm.max_map_count=1048576       # ⚠️ VERIFY: older docs say 262144 minimum
echo 'vm.max_map_count=1048576' | sudo tee /etc/sysctl.d/99-elasticsearch.conf

# File descriptors and threads (systemd unit already sets these for packages)
ulimit -n 65535            # LimitNOFILE=65535
ulimit -u 4096             # LimitNPROC=4096

# Lock the heap in RAM, or disable swap entirely
sudo swapoff -a            # preferred
# or: bootstrap.memory_lock: true in elasticsearch.yml + LimitMEMLOCK=infinity in systemd

# Keep swappiness low if swap must stay
sudo sysctl -w vm.swappiness=1

# TCP retransmission timeout so a dead node is detected in ~13 s instead of ~15 min
sudo sysctl -w net.ipv4.tcp_retries2=5
```

Checks include heap size (min = max), file descriptors, memory lock (if requested), max threads, max file size, max virtual memory, `vm.max_map_count`, client JVM, serial collector, system call filter, OnError/OnOutOfMemoryError, early-access JDK, and discovery configuration ⚠️ VERIFY the list for 9.x.

### B.6 Docker Compose (3 nodes, security on, dev/staging)

```yaml
# docker-compose.yml  -- staging-like, NOT a production layout (all nodes on one host)
services:
  es01:
    image: docker.elastic.co/elasticsearch/elasticsearch:${ES_VERSION:-9.6.0}
    environment:
      - node.name=es01
      - cluster.name=<cluster-name>
      - discovery.seed_hosts=es02,es03
      - cluster.initial_master_nodes=es01,es02,es03
      - ELASTIC_PASSWORD=${ELASTIC_PASSWORD}
      - xpack.security.enabled=true
      - xpack.security.http.ssl.enabled=true
      - xpack.security.http.ssl.key=certs/es01/es01.key
      - xpack.security.http.ssl.certificate=certs/es01/es01.crt
      - xpack.security.http.ssl.certificate_authorities=certs/ca/ca.crt
      - xpack.security.transport.ssl.enabled=true
      - xpack.security.transport.ssl.key=certs/es01/es01.key
      - xpack.security.transport.ssl.certificate=certs/es01/es01.crt
      - xpack.security.transport.ssl.certificate_authorities=certs/ca/ca.crt
      - xpack.security.transport.ssl.verification_mode=certificate
      - bootstrap.memory_lock=true
    ulimits:
      memlock: { soft: -1, hard: -1 }
      nofile: { soft: 65535, hard: 65535 }
    mem_limit: 4g                 # heap is auto-sized to about half of this
    volumes:
      - certs:/usr/share/elasticsearch/config/certs
      - es01data:/usr/share/elasticsearch/data
    ports: ["9200:9200"]
  # es02 and es03: same block with node.name, certs paths and volume changed, no ports
volumes:
  certs: {}
  es01data: {}
```

Elastic's documentation has a complete version with a `setup` container that generates the CA and node certificates with `elasticsearch-certutil`.

### B.7 Dev / staging / prod differences

| Concern | Dev | Staging | Prod |
|---|---|---|---|
| Topology | 1 node, `discovery.type: single-node` | 3 nodes (mixed roles) | 3 dedicated masters + N data nodes (by tier) ± coordinating nodes, spread over 3 zones |
| Security | On (default); off only on an isolated laptop | On, self-signed CA | On, CA-signed certs, SSO/API keys, audit logging (paid) |
| Heap | Auto (or `-Xms1g -Xmx1g`) | Auto | Auto, or explicit `Xms=Xmx` ≤ 50% RAM, ≤ ~26–30 GB |
| Replicas | 0 | 1 | 1 (2 for critical read-heavy indices) |
| Bootstrap checks | Skipped (loopback) | Enforced | Enforced |
| Snapshots | None | Repo + SLM | SLM to object storage, tested restores |
| Monitoring | `_cat` APIs | Metricbeat/Agent or exporter | Separate monitoring cluster or Elastic Cloud / Prometheus |

### B.8 Validate the configuration

```bash
# Node started? Which version and build?
curl -s -u elastic:<password> --cacert <ca.crt> https://<host>:9200/

# Effective settings of every node (includes defaults with include_defaults=true)
curl -s -u elastic:<password> --cacert <ca.crt> "https://<host>:9200/_nodes/settings?pretty&filter_path=nodes.*.settings"
curl -s -u elastic:<password> --cacert <ca.crt> "https://<host>:9200/_cluster/settings?include_defaults=true&flat_settings=true&pretty"

# Heap actually in use and compressed oops
curl -s -u elastic:<password> --cacert <ca.crt> "https://<host>:9200/_nodes/_all/jvm?filter_path=nodes.*.jvm.mem.heap_max_in_bytes,nodes.*.jvm.using_compressed_ordinary_object_pointers&pretty"

# OS limits the node sees (file descriptors, mlockall)
curl -s -u elastic:<password> --cacert <ca.crt> "https://<host>:9200/_nodes/stats/process?filter_path=**.max_file_descriptors&pretty"
curl -s -u elastic:<password> --cacert <ca.crt> "https://<host>:9200/_nodes?filter_path=**.mlockall&pretty"

# Deprecation warnings before an upgrade
curl -s -u elastic:<password> --cacert <ca.crt> "https://<host>:9200/_migration/deprecations?pretty"

# Check the startup log for bootstrap check failures
sudo journalctl -u elasticsearch --since "10 min ago" | grep -i -E "bootstrap|ERROR"
```

**Official docs:** [Install Elasticsearch](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/installing-elasticsearch) · [Important system configuration](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/important-system-configuration) · [Bootstrap checks](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/bootstrap-checks) · [Install with Docker](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/install-elasticsearch-with-docker) · [ECK](https://www.elastic.co/docs/deploy-manage/deploy/cloud-on-k8s) · [Install OpenSearch](https://docs.opensearch.org/latest/install-and-configure/)

---

## C. Configuration Reference

### C.0 Where settings live and how they change

| Layer | How you set it | Change scope |
|---|---|---|
| Static node settings | `elasticsearch.yml` on each node | `restart` (rolling restart) |
| JVM options | `jvm.options.d/*.options` or `ES_JAVA_OPTS` | `restart` |
| Secure settings | `bin/elasticsearch-keystore add <setting>`; some are reloadable with `POST _nodes/reload_secure_settings` | `restart` or `reload` |
| Dynamic cluster settings | `PUT _cluster/settings { "persistent": {...} }` (use `persistent`; `transient` is deprecated) | `dynamic` |
| Dynamic index settings | `PUT <index>/_settings` | `dynamic` |
| Static index settings | At index creation (template) or on a closed index | Index creation / close-reopen |
| Request parameters | Query string or body (`timeout`, `request_cache`, `preference`) | `session-level` (per request) |
| Elastic Cloud user settings | Deployment "Edit user settings" (subset allowed) | `managed-service only` |
| Elastic Cloud Serverless | Most node/cluster settings hidden | `not configurable (managed)` |
| Amazon OpenSearch Service | "Advanced cluster settings" in console/API (small allow-list) + `_cluster/settings` for an allowed subset | `managed-service only` |

**Precedence for dynamic settings**: transient (deprecated) > persistent > `elasticsearch.yml` > default. To reset a dynamic setting, set it to `null`.

**Version notes:** thread-pool `search` queue changed from a flat 1000 (8.x) to `1000 × pool size` in 9.x. Synthetic `_source` became a paid (Enterprise) feature in 8.17. `transient` cluster settings are deprecated. OpenSearch renamed many `master` settings to `cluster_manager`.

### C.1 Memory

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `-Xms` / `-Xmx` (JVM heap) | Heap size | bytes (`g`, `m`) | Auto-sized from node roles and total/container memory (7.11+, all 8.x/9.x) | Keep auto; if explicit: equal values, ≤ 50% of RAM, ≤ ~26 GB (check compressed oops, up to ~30 GB on some systems) | `restart` | Everything on heap: caches, breakers, GC | Several nodes per host; you need a fixed number for capacity planning | More heap = less page cache; above the oops threshold heap gets *less* efficient |
| `indices.memory.index_buffer_size` | Shared buffer for not-yet-refreshed docs | % of heap or bytes | `10%` | Default; `15–20%` on write-heavy dedicated hot nodes | `restart` (static) | Indexing throughput, refresh size | Heavy indexing with many active shards | Less heap for caches |
| `indices.memory.min_index_buffer_size` | Floor for the buffer | bytes | `48mb` | Default | `restart` | Small-heap nodes | Rarely | — |
| `indices.breaker.total.use_real_memory` | Parent breaker uses real heap usage instead of tracked estimates | boolean | `true` | Default | `restart` (static) | OOM protection | Almost never | `false` lowers the parent default to 70% |
| `indices.breaker.total.limit` | Parent circuit breaker | % of heap | `95%` (`70%` if real memory off) | Default | `dynamic` | Rejects requests (429) before OOM | Only with evidence; lower if you still OOM | Too low = spurious `circuit_breaking_exception` |
| `indices.breaker.fielddata.limit` | Max heap for fielddata | % of heap | `40%` | Default | `dynamic` | Protects heap from `text` aggs | If you must use fielddata | Higher risks OOM |
| `indices.breaker.request.limit` | Per-request structures (agg buckets) | % of heap | `60%` | Default | `dynamic` | Big aggregations | Huge aggregations that legitimately need more | OOM risk |
| `network.breaker.inflight_requests.limit` | Bytes of in-flight HTTP/transport requests | % of heap | `100%` (overhead 2) | Default | `dynamic` | Big bulk requests | Rarely | — |
| `indices.breaker.accounting.limit` | Memory held by finished requests (e.g. Lucene segment memory) | % of heap | `100%` ⚠️ VERIFY | Default | `dynamic` | — | Rarely | — |
| `bootstrap.memory_lock` | `mlockall` the heap so it cannot swap | boolean | `false` | `true` if swap cannot be disabled | `restart` | Latency, GC pauses | Hosts with swap enabled | Needs `LimitMEMLOCK=infinity`; node fails to start if lock fails |

```text
# /etc/elasticsearch/jvm.options.d/heap.options  (only if you override auto-sizing)
-Xms16g
-Xmx16g
```

```yaml
# elasticsearch.yml
bootstrap.memory_lock: true
indices.memory.index_buffer_size: 15%
```

### C.2 CPU / Parallelism

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `node.processors` | Number of processors ES assumes; drives every thread-pool size | count (float allowed) | Detected available processors | Set to the container CPU limit (e.g. `4` or `2.5`) when the JVM sees more cores than you pay for | `restart` | All pool sizes | Containers, shared hosts | Too high = oversubscription, too low = idle CPU |
| `search.max_concurrent_shard_requests` (request param `max_concurrent_shard_requests`) | Shard requests per node a single search sends concurrently | count | `5` per node ⚠️ VERIFY | Default | `session-level` | Fan-out pressure | Very wide searches overload nodes | Lower = slower wide searches |
| `pre_filter_shard_size` (request param) | Run a cheap "can match" pre-filter round before searching | shard count | Auto (when > 128 shards or read-only/time-range conditions) ⚠️ VERIFY | Default | `session-level` | Skips shards that cannot match (time-based data) | — | Extra round trip |
| `index.merge.scheduler.max_thread_count` | Concurrent merges per shard | count | `max(1, min(4, processors/2))` | Default on SSD; `1` on spinning disks | `dynamic` (index) | Merge throughput vs indexing | HDD, or merges falling behind | More threads compete with search |
| `search.worker_threads` / intra-segment concurrency | Parallel search inside one shard (concurrent segment search) | — | On by default in 8.12+ via the `search_worker` pool ⚠️ VERIFY name and controls | Default | — | Lower single-query latency on idle CPU | — | Uses more CPU per query |

OpenSearch: concurrent segment search is controlled by `search.concurrent_segment_search.mode` (`auto` default in 3.x, `none`/`all`) ⚠️ VERIFY.

```yaml
# elasticsearch.yml (container limited to 4 vCPU)
node.processors: 4
```

### C.3 Connections (HTTP layer)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `http.port` | REST port | port or range | `9200-9300` (first free) | Pin `9200` | `restart` | — | Always pin in prod | — |
| `http.max_content_length` | Max HTTP request body | bytes | `100mb` | Default; keep bulk requests far below (5–15 MB) | `restart` | Bulk size ceiling | Huge single docs (rare) | Larger = more heap per request |
| `http.max_initial_line_length` / `http.max_header_size` | URL and header size limits | bytes | `4kb` / `16kb` ⚠️ VERIFY | Default; raise header size for long JWTs | `restart` | — | Very long index lists in URLs / big auth headers | — |
| `http.compression` | gzip HTTP responses | boolean | `true` (not applied over TLS unless set? ⚠️ VERIFY) | Default | `restart` | Egress bytes | Large responses over slow links | CPU |
| `http.max_warning_header_count` | Deprecation warning headers | count | unbounded (`-1`) | Default | `restart` | — | — | — |
| `http.cors.enabled` | CORS for browser clients | boolean | `false` | Keep `false`; use a backend | `restart` | Security | Browser apps calling ES directly (avoid) | Exposes the cluster |
| `http.tcp.keep_alive` | TCP keep-alive on HTTP sockets | boolean | `true` | Default | `restart` | Dead-connection detection | — | — |

There is **no server-side "max connections" setting** for HTTP in Elasticsearch: each connection costs a socket and a little memory, and the work is limited by thread pools and breakers. Connection hygiene is the client's job (section D).

```yaml
http.port: 9200
http.max_content_length: 100mb
```

### C.4 Threads / Workers

All `thread_pool.*` settings are **static** (`restart`). Sizes below use `p` = `node.processors`.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `thread_pool.search.size` | Shard-level search/count/suggest | threads | `int(p × 3 / 2) + 1` | Default | `restart` | Search concurrency | Almost never; add nodes/replicas instead | More threads = more heap and context switching |
| `thread_pool.search.queue_size` | Pending shard searches | count | `1000 × size` (9.x); `1000` (8.x and earlier) | Default | `restart` | 429 rejections under bursts | Brief bursts rejected while CPU is idle | Bigger queue hides overload and raises latency |
| `thread_pool.write.size` | Index/bulk/delete/update | threads | `p` (max `1 + p`) | Default | `restart` | Indexing throughput | Never above `1 + p` | — |
| `thread_pool.write.queue_size` | Pending writes | count | `max(10000, p × 750)` | Default | `restart` | 429 on bulk | If rejections with idle CPU | Heap held by queued bulk requests |
| `thread_pool.get.size` / `queue_size` | Real-time GET/mget | threads / count | `int(p × 3 / 2) + 1` / `1000` | Default | `restart` | Key-value style reads | — | — |
| `thread_pool.search_coordination.size` | Lightweight search coordination | threads | `p / 2` (queue 1000) | Default | `restart` | — | — | — |
| `thread_pool.analyze.size` | `_analyze` API | threads | `1` (queue 16) | Default | `restart` | — | — | — |
| `thread_pool.snapshot.max` | Snapshot/restore | threads | `10` if heap ≥ 750 MB, else `min(5, p / 2)` | Default | `restart` | Snapshot speed | — | Competes with I/O |
| `thread_pool.refresh.max` / `flush.max` / `warmer.max` | Background index work | threads | `min(10, p / 2)` / `min(5, p / 2)` / `min(5, p / 2)` | Default | `restart` | — | — | — |
| `thread_pool.force_merge.size` | Force merges | threads | `max(1, p / 8)` | Default | `restart` | Force merge speed | — | I/O load |
| `thread_pool.management.max` | Stats, cluster APIs | threads | `5` | Default | `restart` | Monitoring responsiveness | — | — |
| `thread_pool.esql_worker.size` | ES\|QL execution | threads | `int(p × 3 / 2) + 1` (queue 1000) | Default | `restart` | ES\|QL concurrency | — | — |

```bash
# Look before you touch: rejections and queues per node and pool
curl -s -u elastic:<password> "https://<host>:9200/_cat/thread_pool/search,write,get?v&h=node_name,name,active,queue,rejected,completed"
```

> ⚠️ Danger: raising `queue_size` to "fix" 429s usually turns fast failures into slow timeouts and heap pressure. Fix the cause (oversharding, huge bulk requests, expensive queries, too few nodes) and make clients retry with backoff.

### C.5 Disk / Storage

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `path.data` | Data directory | path | `$ES_HOME/data` / `/var/lib/elasticsearch` | Dedicated fast local SSD/NVMe | `restart` | All I/O | Always set in prod | Network disks add latency |
| `cluster.routing.allocation.disk.watermark.low` | Stop allocating *new* shards to the node | % or bytes | `85%` (max headroom `200GB` when not set explicitly) | Default | `dynamic` | Allocation | Very large disks (headroom already handles) | — |
| `cluster.routing.allocation.disk.watermark.high` | Move shards away | % or bytes | `90%` (max headroom `150GB`) | Default | `dynamic` | Rebalancing I/O | — | — |
| `cluster.routing.allocation.disk.watermark.flood_stage` | Make every index with a shard on that node read-only (`index.blocks.read_only_allow_delete`) | % or bytes | `95%` (max headroom `100GB`); auto-released below high watermark | Default | `dynamic` | **Writes fail** | Never raise as a "fix" | — |
| `cluster.routing.allocation.disk.watermark.flood_stage.frozen` | Same for dedicated frozen nodes | % or bytes | `95%` (headroom `20GB`) | Default | `dynamic` | — | — | — |
| `cluster.info.update.interval` | How often disk usage is checked | time | `30s` | Default | `dynamic` | Reaction time | — | — |
| `index.store.type` | Lucene directory implementation | enum | `hybridfs` (Linux 64-bit) ⚠️ VERIFY | Default | Index creation | mmap vs NIO | Rarely | `niofs` avoids mmap limits but is slower |
| `index.codec` | Stored field compression | enum | `default` (LZ4) | `best_compression` for logs/cold data | Index creation / closed index | Disk vs CPU on fetch | Log/metrics indices | Slightly slower `_source` fetch |

```bash
curl -s -u elastic:<password> -X PUT "https://<host>:9200/_cluster/settings" -H 'Content-Type: application/json' -d '{
  "persistent": {
    "cluster.routing.allocation.disk.watermark.low": "85%",
    "cluster.routing.allocation.disk.watermark.high": "90%",
    "cluster.routing.allocation.disk.watermark.flood_stage": "95%"
  }
}'
```

> ⚠️ Danger: setting `cluster.routing.allocation.disk.threshold_enabled: false` disables all watermark protection. A full disk can corrupt the translog flow and stop the node. Use only for a few minutes during an emergency with someone watching.

### C.6 Cache

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `indices.queries.cache.size` | Node query (filter) cache size | % of heap or bytes | `10%` | Default | `restart` (static) | Repeated filters | High eviction + high hit potential | Takes heap from others |
| `index.queries.cache.enabled` | Per-index switch for the query cache | boolean | `true` | Default | Index creation / closed index | — | Index with unique filters every time | — |
| `indices.requests.cache.size` | Shard request cache | % of heap | `1%` | `2–5%` for dashboard-heavy clusters | `restart` (static) | Repeated `size: 0` aggs | Evictions on dashboard clusters | Heap |
| `indices.requests.cache.expire` | TTL for request cache entries | time | none (invalidated on refresh) | Leave unset | `restart` | — | Almost never | — |
| `index.requests.cache.enable` | Per-index switch | boolean | `true` | Default | `dynamic` | — | Turn off on indices refreshed every second with no repeat queries | — |
| `indices.fielddata.cache.size` | Fielddata cache cap | % of heap or bytes | unbounded (capped only by breaker) | Set e.g. `20%` if fielddata is used at all | `restart` (static) | Heap | You enabled fielddata on a `text` field | Evictions → slow aggs |

See section E for how each cache works and how to watch it.

```yaml
indices.queries.cache.size: 10%
indices.requests.cache.size: 2%
indices.fielddata.cache.size: 20%
```

### C.7 Query execution

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `search.max_buckets` | Max aggregation buckets per response | count | `65536` (OpenSearch with UltraWarm on Amazon: `10000`) | Default | `dynamic` | Protects heap | Legit high-cardinality aggs (use `composite` paging instead) | OOM risk |
| `index.max_result_window` | Max `from + size` | count | `10000` | Default; use PIT + `search_after` | `dynamic` (index) | Deep paging heap | Never raise much | Heap per deep page |
| `index.max_inner_result_window` | Inner hits / top_hits size | count | `100` | Default | `dynamic` | — | — | — |
| `indices.query.bool.max_clause_count` | Max clauses | count | Auto-scaled from heap and thread pool since 8.0 (setting deprecated) ⚠️ VERIFY | Default | `restart` | — | Huge `terms`/wildcard expansions | — |
| `index.max_terms_count` | Max values in a `terms` query | count | `65536` | Default | `dynamic` | — | Big ID lists (use `terms` lookup) | — |
| `search.allow_expensive_queries` | Allow script, fuzzy/regexp/wildcard/prefix on text, joining queries | boolean | `true` | `false` on shared clusters | `dynamic` | Protects CPU | Multi-tenant clusters | Breaks apps using them |
| `index.max_regex_length` | Regex length | chars | `1000` | Default | `dynamic` | — | — | — |
| `script.max_compilations_rate` | Script compilations per window | `count/time` | `150/5m` | Default; use stored/parameterised scripts | `dynamic` | Compile storms | — | — |
| `script.painless.regex.enabled` | Regex in Painless | `limited`/`true`/`false` | `limited` | Default | `restart` | ReDoS risk | — | — |
| `search.default_allow_partial_results` | Return results if some shards fail | boolean | `true` | `false` when correctness matters more than availability | `dynamic` | Silent partial answers | Financial/analytics use | More failed requests |

```bash
curl -s -u elastic:<password> -X PUT "https://<host>:9200/_cluster/settings" -H 'Content-Type: application/json' -d '{
  "persistent": { "search.allow_expensive_queries": false, "search.default_allow_partial_results": false }
}'
```

### C.8 Transactions (durability and write semantics)

Elasticsearch has **no multi-document transactions**. Each document write is atomic; consistency across documents is the application's job. The settings that matter are about durability:

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `index.translog.durability` | fsync the translog per request (`request`) or every `sync_interval` (`async`) | enum | `request` | Default | `dynamic` | Durability vs indexing speed | Re-creatable data (logs you can replay) | `async` can lose up to `sync_interval` of acknowledged writes on a crash |
| `index.translog.sync_interval` | fsync interval for `async` (and background) | time | `5s` (min `100ms`) | Default | `dynamic` | Loss window | With `async` | — |
| `index.translog.flush_threshold_size` | Flush (Lucene commit) when translog reaches this size | bytes | `10gb` | Default | `dynamic` | Recovery time, fsync frequency | — | Larger = longer recovery replay |
| `wait_for_active_shards` (index setting `index.write.wait_for_active_shards` or request param) | Copies that must be active before a write starts | `1`..`all` | `1` | `1`; `all` only for critical data with replicas | `dynamic` / `session-level` | Write availability | — | Writes block when a copy is missing |
| `refresh` (request param) | `true`, `wait_for`, `false` | enum | `false` | `wait_for` when a user must see their own write | `session-level` | Read-your-write | UI that needs immediate visibility | `true` per request creates tiny segments |
| `if_seq_no` / `if_primary_term` | Optimistic concurrency control | numbers | — | Use on read-modify-write | `session-level` | Lost updates | Concurrent updaters | 409 conflicts to retry |

```bash
# Replayable log index: trade a few seconds of durability for throughput
curl -s -u elastic:<password> -X PUT "https://<host>:9200/<log-index>/_settings" -H 'Content-Type: application/json' -d '{
  "index.translog.durability": "async", "index.translog.sync_interval": "5s"
}'
```

### C.9 Replication

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `index.number_of_replicas` | Replica copies per primary | count | `1` | `1`; `0` during initial bulk load; `2` for critical read-heavy | `dynamic` | Availability, read throughput, disk ×(1+r) | Load phase, read scaling | Each replica doubles indexing work (document replication) |
| `index.auto_expand_replicas` | Replicas = number of data nodes − 1 (range like `0-1`, `0-all`) | range | `false` | Small lookup/enrich indices: `0-all` | `dynamic` | — | Tiny indices joined to everything | Disk on every node |
| `index.unassigned.node_left.delayed_timeout` | Wait before re-creating replicas after a node leaves | time | `1m` | `5m` if nodes restart routinely | `dynamic` | Avoids needless recovery | Rolling restarts, flaky VMs | Longer reduced redundancy |
| `cluster.routing.allocation.node_concurrent_recoveries` | Concurrent recoveries per node | count | `2` | Default | `dynamic` | Recovery speed vs load | Faster recovery on big nodes | I/O contention |
| `indices.recovery.max_bytes_per_sec` | Recovery bandwidth per node | bytes/s | `40mb`, auto-raised on dedicated cold/frozen nodes and by node size ⚠️ VERIFY current auto values | `100mb–250mb` on fast networks | `dynamic` | Recovery time | Slow recoveries with idle network | Saturates network/disk |
| `cluster.routing.allocation.awareness.attributes` | Spread copies across zones/racks | list | none | `zone` with `node.attr.zone` set per node | `dynamic` | Survives zone loss | Multi-AZ | Needs balanced zones |
| `index.replication.type` (OpenSearch only) | `DOCUMENT` or `SEGMENT` replication | enum | `DOCUMENT` (cluster default configurable via `cluster.indices.replication.strategy`) ⚠️ VERIFY | `SEGMENT` for write-heavy | Index creation | Replica CPU | Write-heavy | Replica lag |

```yaml
# elasticsearch.yml on each data node
node.attr.zone: <zone-a>
cluster.routing.allocation.awareness.attributes: zone
```

### C.10 Network

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `network.host` | Bind + publish address for HTTP and transport | address / special (`_local_`, `_site_`) | `_local_` (loopback) | Private interface (`_site_` or an IP) | `restart` | Production mode / bootstrap checks | Always for multi-node | Binding public interfaces is dangerous |
| `http.host` / `transport.host` | Separate bind for each layer | address | inherit `network.host` | HTTP on app network, transport on cluster network | `restart` | Isolation | Split networks | — |
| `transport.port` | Node-to-node port | port | `9300-9400` | Pin `9300` | `restart` | Firewalls | Always | — |
| `discovery.seed_hosts` | Where to find master-eligible nodes | list | `127.0.0.1, [::1]` | List the 3 masters | `restart` | Cluster formation | Always multi-node | — |
| `cluster.initial_master_nodes` | Bootstrap the first election | list of node names | none | Set only on first start of a new cluster, then remove | `restart` | Split-brain risk if misused | New cluster only | Leaving it set can form a second cluster after a wipe |
| `discovery.type` | `single-node` skips discovery | enum | multi-node | `single-node` for dev | `restart` | — | Dev | — |
| `transport.compress` | Compress transport traffic | `true`/`indexing_data`/`false` | `indexing_data` | Default; `true` across zones/regions | `dynamic` ⚠️ VERIFY scope | Cross-AZ bytes | Expensive cross-zone traffic | CPU |
| `transport.compression_scheme` | Algorithm | `lz4`/`deflate` | `lz4` | Default | `dynamic` ⚠️ VERIFY | — | — | — |

```yaml
cluster.name: <cluster-name>
node.name: ${HOSTNAME}
network.host: _site_
http.port: 9200
transport.port: 9300
discovery.seed_hosts: ["<master-1>", "<master-2>", "<master-3>"]
# cluster.initial_master_nodes: ["<master-1>", "<master-2>", "<master-3>"]   # first boot only
```

### C.11 Timeouts

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `search.default_search_timeout` | Per-shard search timeout when the request sets none | time | `-1` (none) | `30s` on shared clusters | `dynamic` | Runaway queries | Multi-tenant | Partial results returned (`timed_out: true`) |
| `timeout` (search request) | Best-effort per-shard time budget | time | none | Set per query class | `session-level` | — | — | Partial results, not a hard kill |
| `search.default_keep_alive` / `search.max_keep_alive` | Scroll/PIT keep-alive | time | `5m` / `24h` | Default; keep PIT keep-alives short (`1m`) | `dynamic` | Held segments (disk/heap) | — | Open PITs block segment deletion |
| `search.low_level_cancellation` | Check cancellation inside query execution | boolean | `true` | Default | `dynamic` | Cancel responsiveness | — | — |
| `cluster.publish.timeout` | Time for master to publish a cluster state | time | `30s` | Default | `restart` ⚠️ VERIFY | Cluster state lag | — | — |
| `cluster.fault_detection.follower_check.timeout` / `.interval` / `.retry_count` | Master checks followers | time / count | `10s` / `1s` / `3` | Default | `restart` | Node-left detection | Flaky networks (prefer fixing network) | Slower failure detection |
| `transport.ping_schedule` | Transport keep-alive ping | time | `-1` (OS TCP keep-alives used) | Default | `restart` | Idle connection drops by firewalls | Firewalls that cut idle TCP | — |

Client-side request timeouts (section D) matter more than server timeouts: always set them.

```bash
curl -s -u elastic:<password> -X PUT "https://<host>:9200/_cluster/settings" -H 'Content-Type: application/json' -d '{
  "persistent": { "search.default_search_timeout": "30s" }
}'
```

### C.12 Background jobs

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `index.refresh_interval` | How often new docs become searchable | time | `1s` (only for indices searched within `index.search.idle.after`) | `1s` interactive, `30s` logs, `-1` during backfill | `dynamic` | Segment count, merge CPU | Write-heavy | Data visible later |
| `index.search.idle.after` | Shard is "search idle" after this long without searches; refreshes skipped | time | `30s` | Default | `dynamic` | Saves refreshes on write-only indices | — | First search after idle waits for a refresh |
| `index.merge.policy.segments_per_tier`, `max_merged_segment` | Tiered merge policy shape | count / bytes | `10` / `5gb` ⚠️ VERIFY | Default | `dynamic` | Segment count vs merge I/O | Rarely | — |
| `indices.lifecycle.poll_interval` | How often ILM checks conditions | time | `10m` | Default | `dynamic` | Rollover precision | Tests | More master work |
| `cluster.routing.allocation.cluster_concurrent_rebalance` | Concurrent rebalance moves | count | `2` | Default | `dynamic` | Rebalance speed | — | — |
| `cluster.routing.rebalance.enable` / `allocation.enable` | Pause rebalancing / allocation | enum | `all` | `primaries` during rolling restarts | `dynamic` | Shard movement | Maintenance | Forgetting to reset |
| `slm.retention_schedule` | When SLM deletes old snapshots | cron | `0 30 1 * * ?` ⚠️ VERIFY | Default | `dynamic` | — | — | — |

```bash
# During a one-off backfill
curl -s -u elastic:<password> -X PUT "https://<host>:9200/<index>/_settings" -H 'Content-Type: application/json' -d '{
  "index": { "refresh_interval": "-1", "number_of_replicas": 0 }
}'
```

### C.13 Logging

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `logger.<package>` (e.g. `logger.org.elasticsearch.discovery`) | Log level per package | level | `INFO` | `DEBUG` briefly while diagnosing | `dynamic` (via `_cluster/settings`) or `log4j2.properties` | Log volume | Troubleshooting | Disk fill, noise |
| `index.search.slowlog.threshold.query.warn` / `.info` / `.debug` / `.trace` | Slow query log thresholds | time | `-1` (off) | `warn: 5s`, `info: 2s` | `dynamic` (index) | Finds slow queries | Always set on important indices | Log volume if too low |
| `index.search.slowlog.threshold.fetch.*` | Slow fetch phase | time | `-1` | `warn: 1s` | `dynamic` | — | — | — |
| `index.indexing.slowlog.threshold.index.*` | Slow indexing | time | `-1` | `warn: 10s` | `dynamic` | — | — | — |
| `index.search.slowlog.include.user` | Log the user who ran the slow query | boolean | `false` | `true` | `dynamic` | Attribution | Multi-tenant | Personal data in logs |
| `index.indexing.slowlog.source` | Chars of `_source` logged | count / boolean | `1000` | `0`/`false` if docs hold personal data | `dynamic` | Privacy | — | Less context |
| Deprecation log | Calls using deprecated features | — | `logs/<cluster>_deprecation.json` at `WARN` | Review before upgrades | `log4j2.properties` | — | — | — |

```bash
curl -s -u elastic:<password> -X PUT "https://<host>:9200/<index>/_settings" -H 'Content-Type: application/json' -d '{
  "index.search.slowlog.threshold.query.warn": "5s",
  "index.search.slowlog.threshold.query.info": "2s",
  "index.search.slowlog.threshold.fetch.warn": "1s",
  "index.indexing.slowlog.threshold.index.warn": "10s",
  "index.search.slowlog.include.user": true
}'
```

### C.14 Security

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `xpack.security.enabled` | Authentication + authorization | boolean | `true` (8.0+; auto-configured on first start) | `true` | `restart` | Everything | Never turn off outside an isolated laptop | — |
| `xpack.security.http.ssl.enabled` | TLS on 9200 | boolean | `true` when auto-configured | `true` | `restart` | Data in transit | — | Small CPU cost |
| `xpack.security.transport.ssl.enabled` | TLS between nodes (required for multi-node with security) | boolean | `true` when auto-configured | `true` | `restart` | — | — | — |
| `xpack.security.authc.api_key.enabled` | API keys | boolean | `true` | `true` | `restart` | Service auth | — | — |
| `xpack.security.audit.enabled` | Audit log | boolean | `false` | `true` in regulated prod | `restart` | Compliance | — | Paid feature ⚠️ VERIFY tier; log volume |
| `xpack.security.authc.password_hashing.algorithm` | Password hash | enum | `bcrypt` (`pbkdf2_stretch` in FIPS) ⚠️ VERIFY | Default | `restart` | — | FIPS | — |
| `action.destructive_requires_name` | Block `DELETE /*` and `_all` | boolean | `true` (8.0+) | `true` | `dynamic` | Accidental mass delete | Never set `false` in prod | — |
| OpenSearch `plugins.security.*` | Security plugin config (`config.yml`, `roles.yml`, `securityadmin.sh`) | — | Demo config if installed with demo script | Replace demo certs and users | `reload` via `securityadmin.sh` / REST | — | — | — |

Snippets are in section I.

### C.15 Resource limits

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `cluster.max_shards_per_node` | Max open non-frozen shards per data node (cluster-wide check = this × data nodes) | count | `1000` | Default; treat hitting it as a design smell | `dynamic` | Index creation fails when exceeded | Temporarily during cleanup (e.g. `1200`, then reset to `null`) | Heap and master load |
| `cluster.max_shards_per_node.frozen` | Same for frozen nodes | count | `3000` | Default | `dynamic` | — | — | — |
| `index.mapping.total_fields.limit` | Max fields per index (incl. objects, multi-fields, aliases) | count | `1000` | Default; design `flattened` fields instead of raising | `dynamic` | Mapping explosion | Wide but legit schemas (raise gradually) | Heap on every node (cluster state) |
| `index.mapping.total_fields.ignore_dynamic_beyond_limit` | Ignore new dynamic fields past the limit instead of rejecting docs | boolean | `false` (8.13+) ⚠️ VERIFY | `true` for log data with unpredictable keys | `dynamic` | Docs no longer rejected | Logs | Silently unindexed fields |
| `index.mapping.depth.limit` | Max object depth | count | `20` | Default | `dynamic` | — | — | — |
| `index.mapping.nested_fields.limit` / `nested_objects.limit` | Nested field types / nested docs per doc | count | `50` / `10000` | Default | `dynamic` | Heap, doc count | — | — |
| `index.mapping.field_name_length.limit` | Field name length | chars | unbounded (`Long.MAX_VALUE`) | `255` for untrusted input | `dynamic` | — | — | — |
| `action.auto_create_index` | Auto-create indices on first write | boolean / pattern list | `true` | Pattern allow-list, e.g. `+logs-*,+metrics-*,-*` | `dynamic` | Typos creating junk indices | Always in prod | Some Elastic features need auto-create on their patterns |
| `indices.id_field_data.enabled` | Allow fielddata on `_id` | boolean | `false` | Default | `dynamic` | Heap | Never | — |

```bash
curl -s -u elastic:<password> -X PUT "https://<host>:9200/_cluster/settings" -H 'Content-Type: application/json' -d '{
  "persistent": {
    "action.auto_create_index": "+logs-*,+metrics-*,+traces-*,+.*,-*",
    "cluster.max_shards_per_node": 1000
  }
}'
```

**Official docs:** [Elasticsearch configuration reference](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference) · [JVM settings](https://www.elastic.co/docs/reference/elasticsearch/jvm-settings) · [Circuit breaker settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings) · [Thread pool settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/thread-pool-settings) · [Disk-based shard allocation](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings) · [Translog](https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog) · [OpenSearch configuration](https://docs.opensearch.org/latest/install-and-configure/configuring-opensearch/index/)

---

## D. Connection Management & Pooling

**The short version.** Elasticsearch is reached over plain HTTP/1.1, so there is no database session to keep alive. Each official client keeps a small pool of persistent keep-alive HTTP connections to every node it knows, and spreads requests across those nodes round-robin. There is no PgBouncer-style proxy, and none is needed. Your three real jobs are:

1. Create **one client per process** and reuse it.
2. Point the client at the right nodes: coordinating-only nodes or a load balancer, or Cloud ID for Elastic Cloud.
3. Set timeouts and retries, and size bulk requests sensibly.

Most "connection" problems in Elasticsearch are really queue rejections (429), slow queries, or a new client created for every request.

### D.1 The 8 pooling questions

| Question | Answer |
|---|---|
| 1. Is pooling supported? | **Yes, client-side.** Every official client (Java, Python, Node.js, Go, .NET, Ruby, PHP, Rust) keeps persistent HTTP connections per node. Label: Native (in the client). The server does not pool and has no session state to pool. |
| 2. How does it work? | Client → *transport* → *node pool* → per-node HTTP connection pool (Apache HttpAsyncClient for Java, `urllib3` for Python, `undici` for Node.js) → node. Dead nodes are marked and retried with backoff (resurrection). |
| 3. Built-in or external? | Built into the clients. There is no external pooler. The usual extras are a load balancer (L4/L7) or **coordinating-only nodes** (`node.roles: []`) in front of the data nodes. |
| 4. Config: where? | In client constructor options: `hosts`/`nodes`, `cloud_id`, `connections_per_node`, `request_timeout`, `max_retries`, `retry_on_timeout`, sniffing options. |
| 5. Pool size? | Python: `connections_per_node=10` by default. Node.js (undici): `connections` per node ⚠️ VERIFY default (unlimited/`null` in recent undici). Java low-level REST client: 10 per route / 30 total by default. Size it to match the *concurrency of the process*, not the node count. |
| 6. Timeouts? | Python `request_timeout=10` s. Node.js `requestTimeout` = 30 s (v8+) ⚠️ VERIFY. Java: connect 1 s, socket 30 s. Server-side `timeout` on searches is separate (C.11). |
| 7. Health checks / failover? | Failed node → marked dead → retried after a backoff (Python `dead_node_backoff_factor`, Node.js resurrect strategy `ping`). **Sniffing** (`sniff_on_start`, `sniff_on_node_failure`, `sniff_interval`) discovers nodes from `GET _nodes/_all/http`. |
| 8. Monitoring the pool? | Client side: enable client logging/OpenTelemetry (the Java, Node.js, Python and .NET clients have native OTel instrumentation ⚠️ VERIFY per client). Server side: `GET _nodes/stats/http` (`current_open`, `total_opened`, per-client stats with `GET _nodes/stats/http?filter_path=**.clients`). |

| Option (Python `elasticsearch` 8.x/9.x) | Meaning | Unit | Default |
|---|---|---|---|
| `connections_per_node` | Pooled HTTP connections per node | count | `10` |
| `request_timeout` | Per-request timeout | seconds | `10` |
| `max_retries` | Retries on connection errors / retryable status | count | `3` |
| `retry_on_status` | HTTP statuses to retry | list | `(429, 502, 503, 504)` |
| `retry_on_timeout` | Retry when a request times out | boolean | `False` |
| `sniff_on_start` | Discover nodes at startup | boolean | `False` |
| `sniff_on_node_failure` | Re-sniff after a node failure | boolean | `False` |
| `min_delay_between_sniffing` | Minimum gap between sniffs | seconds | `10` |
| `dead_node_backoff_factor` / `max_dead_node_backoff` | Backoff for retrying dead nodes | seconds | `1.0` / `30.0` |
| `http_compress` | gzip request bodies | boolean | `False` |

⚠️ VERIFY: confirm these defaults against the elastic-transport-python docs for your exact client version.

### D.2 Clients to know

| Client | Package | Pool implementation | Notes | Label |
|---|---|---|---|---|
| Java API client | `co.elastic.clients:elasticsearch-java` | Apache HttpAsyncClient (via `Rest5Client` in 9.x, `RestClient` in 8.x) ⚠️ VERIFY | Thread-safe. Make one `ElasticsearchClient` per app. Closing the transport closes the pool | Native |
| Python | `elasticsearch` (sync) + `AsyncElasticsearch` (needs `aiohttp`) | `elastic-transport` over `urllib3` (or `requests`/`httpx` node classes) | Also has the `helpers.bulk`, `streaming_bulk` and `parallel_bulk` helpers | Native |
| Node.js | `@elastic/elasticsearch` | `undici` | `client.helpers.bulk()` handles flushing and retries for you | Native |
| Go | `github.com/elastic/go-elasticsearch/v9` | `net/http` Transport (`MaxIdleConnsPerHost`) | Includes the `esutil.BulkIndexer` helper | Native |
| OpenSearch clients | `opensearch-py`, `@opensearch-project/opensearch`, `opensearch-java` | Similar designs (forked from the Elastic 7.x clients) | Use SigV4 auth for Amazon OpenSearch Service | External tool (OSS) |
| Spark | `elasticsearch-spark` / `opensearch-hadoop` | One connection per task | Throttle with `es.batch.size.bytes` and the number of partitions (see the command file) | Native / External tool (OSS) |

Client compatibility: a 9.x client works with a 9.x server, and 8.x clients are forward-compatible with 9.x ⚠️ VERIFY exact matrix. Elastic's rule is to match the client's major version to the server's.

### D.3 Load balancers, coordinating nodes and sniffing

| Topology | When | How |
|---|---|---|
| List all data nodes in the client | Small self-managed cluster | `hosts=["https://n1:9200","https://n2:9200","https://n3:9200"]` |
| Coordinating-only nodes | Heavy aggregations or big fan-out searches that would hurt data-node heap | `node.roles: []`; point clients only at these nodes |
| Load balancer (HAProxy, NGINX, cloud LB) | Kubernetes, or clients you cannot reconfigure | Turn off client sniffing; set an LB idle timeout **longer** than the client keep-alive |
| Cloud ID | Elastic Cloud Hosted / Serverless | `cloud_id="<deployment>:<base64>"` with an API key. **Do not sniff.** The proxy hides the nodes |
| Amazon OpenSearch Service endpoint | Managed | Single HTTPS endpoint behind an AWS load balancer; **do not sniff**; SigV4 or basic auth (fine-grained access control) |

> ⚠️ Danger: sniffing behind a load balancer, in Kubernetes with pod IPs not reachable from the client, or on Elastic Cloud makes the client try to reach internal addresses. You will see timeouts and dead nodes. Sniff only when clients can reach every node's `publish_address` directly.

### D.4 Sizing rule

```text
connections_per_node  ≈  peak concurrent in-flight requests from this process / number of nodes the client talks to   (round up; minimum 2)

concurrent bulk writers (all processes) ≈ number of data nodes holding primaries × 1–2
bulk request size                      ≈ 5–15 MB (or 1,000–5,000 docs), tuned by measuring
total in-flight search requests        ≲ sum of search pool sizes across data nodes
```

Write throughput grows as you add bulk writers until **either** the `write` thread pool starts rejecting (429) **or** CPU/disk saturates. Stop at the knee and back off when you see 429s.

### D.5 Full example: Python, production

```python
# app/es_client.py  -- import `es` everywhere; never create a client per request
import os
from elasticsearch import Elasticsearch

es = Elasticsearch(
    hosts=os.environ["ES_HOSTS"].split(","),          # e.g. "https://coord-1:9200,https://coord-2:9200"
    api_key=os.environ["ES_API_KEY"],                 # least-privilege API key (section I)
    ca_certs=os.environ.get("ES_CA_CERT", "/etc/ssl/es/ca.crt"),
    connections_per_node=25,                          # sized from peak concurrency
    request_timeout=30,                               # seconds; per-call override with es.options(request_timeout=...)
    max_retries=3,
    retry_on_status=(429, 502, 503, 504),
    retry_on_timeout=True,                            # only safe for idempotent calls (search, index with explicit _id)
    sniff_on_start=False,                             # behind LB / coordinating nodes: no sniffing
    http_compress=True,                               # smaller bulk bodies over the network
)

# Bulk with backoff on 429
from elasticsearch import helpers

def load(docs):
    for ok, item in helpers.streaming_bulk(
        es, docs, chunk_size=2000, max_chunk_bytes=10 * 1024 * 1024,
        max_retries=5, initial_backoff=2, max_backoff=60, raise_on_error=False,
    ):
        if not ok:
            print("failed:", item)
```

### D.6 Full example: Node.js and Java

```javascript
// es.js
const { Client } = require('@elastic/elasticsearch')
module.exports = new Client({
  cloud: { id: process.env.ES_CLOUD_ID },     // or: node: ['https://coord-1:9200', 'https://coord-2:9200']
  auth: { apiKey: process.env.ES_API_KEY },
  requestTimeout: 30000,                      // ms
  maxRetries: 3,
  compression: true,
  sniffOnStart: false,
})
```

```java
// One client for the whole app (Java API client)
RestClient restClient = RestClient.builder(HttpHost.create("https://<coord-host>:9200"))
    .setDefaultHeaders(new Header[]{ new BasicHeader("Authorization", "ApiKey " + apiKey) })
    .setRequestConfigCallback(rc -> rc.setConnectTimeout(5_000).setSocketTimeout(30_000))
    .setHttpClientConfigCallback(hc -> hc.setMaxConnPerRoute(25).setMaxConnTotal(100))
    .build();
ElasticsearchClient es = new ElasticsearchClient(new RestClientTransport(restClient, new JacksonJsonpMapper()));
// 9.x also offers Rest5Client (Apache HttpClient 5) ⚠️ VERIFY builder method names
```

### D.7 Watch connections on the server

```bash
# Open HTTP connections per node, and total opened (a fast-growing total = clients not reusing connections)
curl -s -u elastic:<password> "https://<host>:9200/_nodes/stats/http?filter_path=nodes.*.name,nodes.*.http.current_open,nodes.*.http.total_opened&pretty"

# Per-client detail (user agent, opened time, requests)
curl -s -u elastic:<password> "https://<host>:9200/_nodes/stats/http?filter_path=nodes.*.http.clients&pretty"
```

A `total_opened` count that keeps climbing while `current_open` stays flat means clients open a new connection for each request. This usually comes from creating a new client per request, or from a load balancer closing idle connections before the client's keep-alive ends.

**Official docs:** [Elasticsearch clients](https://www.elastic.co/docs/reference/elasticsearch-clients) · [Python client connecting](https://www.elastic.co/docs/reference/elasticsearch/clients/python/connecting) · [elastic-transport-python](https://elastic-transport-python.readthedocs.io/) · [Node.js client configuration](https://www.elastic.co/docs/reference/elasticsearch/clients/javascript/basic-config) · [Java API client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) · [Node roles (coordinating only)](https://www.elastic.co/docs/deploy-manage/distributed-architecture/clusters-nodes-shards/node-roles) · [OpenSearch clients](https://docs.opensearch.org/latest/clients/)

---

## E. Caching & Resource Optimization

Elasticsearch has five layers of cache. The biggest one belongs to the **operating system**, not the JVM, so the main rule is to leave half the RAM for the page cache.

### E.1 Cache layers

| Cache | Where | Holds | Size control | Invalidated by | Label |
|---|---|---|---|---|---|
| **OS page cache** | Off-heap (kernel) | Lucene segment files (mmap'd) | Whatever RAM the heap doesn't use | Eviction (LRU-ish) | Native (OS) |
| **Node query cache** | Heap, per node, shared by shards | Bitsets of docs matching **filter-context** clauses | `indices.queries.cache.size` = 10% (static); max 10,000 queries | Segment merges (per-segment caching) | Native |
| **Shard request cache** | Heap, per node | Full shard-level results of `size: 0` requests (aggregations, hits.total, suggestions) | `indices.requests.cache.size` = 1% (static) | Every refresh that changes the shard | Native |
| **Fielddata** | Heap | Un-inverted `text` field values for aggregations/sorting (off by default) | `indices.fielddata.cache.size` (unbounded), breaker 40% | Segment merges | Native |
| **Global ordinals** | Heap (part of fielddata accounting) | Ordinal mapping across segments for `keyword` terms aggs | Built lazily, or eagerly with `eager_global_ordinals: true` | Each refresh on changed shards | Native |
| **Shared cache for searchable snapshots** (frozen tier) | Local disk on frozen nodes | Parts of snapshot files fetched from object storage | `xpack.searchable.snapshot.shared_cache.size` (default 90% of disk on dedicated frozen nodes ⚠️ VERIFY) | LRU | Native (paid edition / license) |
| OpenSearch file cache (searchable snapshots / remote-backed storage) | Local disk on `search` role nodes | Remote segment blocks | `node.search.cache.size` ⚠️ VERIFY | LRU | Native |

### E.2 How each cache behaves (and the trap in each)

- **Query cache.** It caches only filters that run often, on segments with at least 10,000 docs and at least 3% of the shard's docs. Queries in `must`/`should` (scoring context) are **never** cached, so move exact matches into `filter`. Date filters using `now` without rounding produce a new filter every millisecond. Write `now/m` or `now/h` so many requests share one cache entry.
- **Request cache.** It caches `size: 0` requests by default. Requests with `size > 0` are cached only with `?request_cache=true`. Requests that use `now` (unrounded) are never cached. The cache key is the full request body, so clients that reorder JSON keys get cache misses. It is wiped on every refresh, so it pays off most on **read-only or slow-refresh indices** such as yesterday's logs or historical rollups.
- **Fielddata.** If someone enables `fielddata: true` on a `text` field, heap can explode. Use a `keyword` sub-field (doc values on disk) instead. Doc values are column-oriented files read through the page cache, not the heap.
- **Global ordinals.** The first terms aggregation after a refresh pays the build cost. On high-cardinality `keyword` fields that are aggregated constantly, `eager_global_ordinals: true` moves the cost into the refresh. That slows indexing, so combine it with a longer `refresh_interval`.
- **Page cache.** This is why heap should stay at or below 50% of RAM. Leaving the other half to the OS lets hot segment files be served from memory. For a hot node, aim for roughly the hot data's doc values plus the index files of the busiest indices to fit in page cache. Elastic's sizing guidance uses data-to-memory ratios per tier ⚠️ VERIFY current numbers (on the order of 1:30 hot, 1:160 warm).

### E.3 Commands

```bash
# Cache sizes, hits, misses, evictions per node
curl -s -u elastic:<password> "https://<host>:9200/_nodes/stats/indices/query_cache,request_cache,fielddata?pretty&filter_path=nodes.*.name,nodes.*.indices"

# Compact view
curl -s -u elastic:<password> "https://<host>:9200/_cat/nodes?v&h=name,heap.percent,ram.percent,qcm,qce,rcm,rce,rchc,rcmc,fielddataMemory,fielddataEvictions"
#   qcm/qce = query cache memory/evictions, rcm/rce = request cache memory/evictions, rchc/rcmc = request cache hits/misses

# Which fields use fielddata (should be empty or tiny)
curl -s -u elastic:<password> "https://<host>:9200/_cat/fielddata?v&s=size:desc"

# Opt a request into the request cache
curl -s -u elastic:<password> -X POST "https://<host>:9200/<index>/_search?request_cache=true" -H 'Content-Type: application/json' -d '{
  "size": 0,
  "query": { "bool": { "filter": [ { "range": { "@timestamp": { "gte": "now-1d/d", "lt": "now/d" } } } ] } },
  "aggs": { "by_status": { "terms": { "field": "status" } } }
}'

# Clear caches (diagnosis only; costs performance)
curl -s -u elastic:<password> -X POST "https://<host>:9200/<index>/_cache/clear?query=true&request=true&fielddata=true"
```

### E.4 Heap pressure: what fills the heap besides caches

| Consumer | Visible in | Lower it by |
|---|---|---|
| Shard overhead (mappings, segment metadata, per-field structures) | `GET _nodes/stats/indices/segments` (`memory_in_bytes`, mostly near-zero since 8.x) and `_cat/shards` count | Fewer, larger shards; fewer fields per index |
| Cluster state (mappings × indices) on every node | `GET _cluster/state?filter_path=metadata.indices.*.mappings` size; `_cluster/stats` | Fewer indices and fields, data streams with shared templates |
| Indexing buffer | `index_buffer_size` | Fewer actively written shards per node |
| In-flight requests and aggregations | Breakers `request` and `in_flight_requests` | Smaller bulks, `composite` aggs, lower `size` in `terms` |
| Search contexts (scroll / PIT) | `GET _nodes/stats/indices/search` (`open_contexts`) | Short keep-alives, close PITs |

> ⚠️ Danger: `JVM heap used` swings up and down all the time (sawtooth). Alert on **old-generation usage after GC** staying above about 75–85%, or on `breakers.parent.tripped` increasing. Do not alert on instant heap %.

**Official docs:** [Node query cache](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/node-query-cache-settings) · [Shard request cache](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/shard-request-cache-settings) · [Fielddata cache](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/field-data-cache-settings) · [eager_global_ordinals](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/eager-global-ordinals) · [Searchable snapshots](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/searchable-snapshots) · [OpenSearch caching](https://docs.opensearch.org/latest/search-plugins/caching/index/)

---

## F. Performance Tuning

The command file covers the Query DSL, aggregations, PIT + `search_after`, and the "reindex through an alias" pattern. This section is about making those operations **cheap**.

### F.1 See what a query costs

| Tool | What it shows | Command | Label |
|---|---|---|---|
| Profile API | Time per query component, per shard, per segment (rewrite, collectors, aggs) | `"profile": true` in the search body | Native |
| Kibana Search Profiler | Visual view of the profile output | Kibana → Dev Tools → Search Profiler | Native |
| Explain API | Why a document scored as it did | `GET <index>/_explain/<id>` | Native |
| `_validate/query?explain` | Rewritten Lucene query (catches unintended expansions) | `GET <index>/_validate/query?explain=true` | Native |
| Search slow log | Real slow queries in production | C.13 thresholds | Native |
| Tasks API | Running searches, their age, cancel | `GET _tasks?actions=*search*&detailed`, `POST _tasks/<id>/_cancel` | Native |
| ES\|QL `profile` | Per-driver/operator timings | `"profile": true` in `POST _query` | Native |
| Query Insights (OpenSearch) | Top N queries by latency/CPU/memory | `GET _insights/top_queries?type=latency` | Native (OpenSearch 2.12+) ⚠️ VERIFY |

```bash
curl -s -u elastic:<password> -X POST "https://<host>:9200/<index>/_search?human" -H 'Content-Type: application/json' -d '{
  "profile": true,
  "size": 10,
  "query": { "bool": {
    "filter": [ { "term": { "status": "delivered" } }, { "range": { "created_at": { "gte": "now-7d/d" } } } ],
    "must":   [ { "match": { "notes": "late" } } ]
  } }
}' | jq '.profile.shards[] | {id: .id, query: [.searches[].query[] | {type, time_in_nanos}]}'
```

### F.2 Query rules that pay off

| Rule | Why | Instead of |
|---|---|---|
| Put exact matches, ranges and booleans in `filter` | No scoring, and the result is cacheable (query cache) | `must` with `term` |
| Round dates: `now-1h/m` | Makes the query and request caches work | `now-1h` |
| Use `keyword` for IDs, enums and codes; `term` queries | Exact, cheap | `match` on `text` |
| Map numeric IDs you never range-query as `keyword` | `term` on `keyword` is faster than on numeric point fields | `long` |
| Avoid leading wildcards / `regexp` / `script` queries | They scan every term or every doc | Use `wildcard` field type, n-grams, or ingest-time computed fields |
| `"track_total_hits": false` (or a number) when exact totals are not needed | Allows early termination (block-max WAND) | Default exact count up to 10,000 |
| Request only needed fields: `_source: ["a","b"]` or `fields` / `docvalue_fields` | Less I/O and network | Full `_source` |
| Paginate with PIT + `search_after` (already in command file) | Constant cost per page | `from`/`size` deep paging |
| `terms` aggs: keep `size` small, use `composite` to page through everything | Bounded memory | `size: 100000` |
| Pre-compute at ingest (ingest pipelines, runtime → indexed field) | Query-time scripts run on every hit | Painless in `script_score` everywhere |
| `routing` by tenant/customer for tenant-scoped queries | Search hits 1 shard instead of all | Unrouted fan-out |
| Time-based indices / data streams with a time filter | Whole indices and shards skipped (can-match phase) | One giant index |

### F.3 Mapping design (the biggest long-term lever)

| Choice | Effect | Command / setting |
|---|---|---|
| `dynamic: strict` (or `false`) on application indices | No surprise fields, no mapping explosion | `"mappings": { "dynamic": "strict", ... }` |
| `index: false` on fields you only display | No inverted index (doc values still there for aggs if the type supports it) | `"field": { "type": "keyword", "index": false }` |
| `doc_values: false` on fields you never sort/aggregate/script | Disk savings | `"doc_values": false` |
| `norms: false` on `text` fields you don't score by length | Smaller index | `"norms": false` |
| `match_only_text` for logs messages | No positions/frequencies, much smaller | `"type": "match_only_text"` |
| `flattened` for unpredictable key-value objects (labels, tags) | One field in the mapping instead of N | `"type": "flattened"` |
| `wildcard` type for grep-like searches on long strings | Fast `*foo*` | `"type": "wildcard"` |
| Drop or slim `_source` | Large disk savings | Synthetic `_source` (`"index.mapping.source.mode": "synthetic"`, Native (paid edition / license), Enterprise from 8.17) or `logsdb` index mode ⚠️ VERIFY licensing of logsdb |
| `index.mode: logsdb` / `time_series` (TSDS) | Sorted, compressed storage for logs/metrics (often 50–70% less disk) | Index template setting ⚠️ VERIFY savings range |
| `dense_vector` quantization (`int8_hnsw`, `bbq_hnsw`) | 4×–32× less vector memory | `"index_options": { "type": "bbq_hnsw" }` |

### F.4 Indexing throughput

| Lever | Setting / action | Typical gain | Cost |
|---|---|---|---|
| Use `_bulk` | 5–15 MB per request, test 1k→5k docs | 10×+ vs single-doc | Bigger retry units |
| Parallel bulk clients | Up to the 429 knee | Linear until saturation | 429s if overdone |
| `refresh_interval: 30s` (or `-1` during backfill) | `PUT <index>/_settings` | Large on heavy ingest | Data visible later |
| `number_of_replicas: 0` during initial load, then `1` | Restore replicas after | ~2× indexing during load | No redundancy during load |
| Auto-generated IDs | Omit `_id` | Skips the "does this ID exist?" lookup | Can't upsert by business key |
| Avoid `update` / scripted updates in hot loops | Batch and send full docs | Updates = get + reindex | — |
| `index.translog.durability: async` for replayable data | C.8 | Moderate | Small loss window |
| Fast local SSD / NVMe | Infrastructure | Huge for merges | — |
| Index sorting on the field you filter/sort most (`index.sort.field`) | At creation | Faster sorted/early-terminating queries, better compression | 10–20% slower indexing ⚠️ VERIFY |
| Bigger `indices.memory.index_buffer_size` on write nodes | C.1 | Fewer small segments | Heap |

```bash
# Backfill recipe: speed up, load, restore
curl -s -u elastic:<password> -X PUT "https://<host>:9200/<index>/_settings" -H 'Content-Type: application/json' -d '{"index":{"refresh_interval":"-1","number_of_replicas":0}}'
# ... run parallel bulk loaders ...
curl -s -u elastic:<password> -X PUT "https://<host>:9200/<index>/_settings" -H 'Content-Type: application/json' -d '{"index":{"refresh_interval":"30s","number_of_replicas":1}}'
curl -s -u elastic:<password> -X POST "https://<host>:9200/<index>/_refresh"
```

### F.5 Shard sizing and force merge

| Rule | Detail |
|---|---|
| Aim for 10–50 GB per shard and fewer than 200M docs | Lucene's hard cap is 2,147,483,519 docs per shard |
| Primary count for a time-based index | Expected rollover size / ~40 GB, rounded up; use ILM `max_primary_shard_size: 50gb` |
| Primary count for a search index | Total size / 30–40 GB, and a multiple of the hot data-node count for even spread |
| Too many small shards | Each shard costs heap, file handles and cluster-state work. Masters need about 1 GB heap per 3,000 indices |
| Change shard count | `_split` (more, by factor), `_shrink` (fewer, by factor), or reindex |
| Force merge | Only on indices that **no longer receive writes** (ILM warm phase `forcemerge: max_num_segments: 1`). Never on active indices: merged segments over 5 GB are not merged again, and deleted docs stay in them |

```bash
# Biggest and smallest shards
curl -s -u elastic:<password> "https://<host>:9200/_cat/shards?v&h=index,shard,prirep,docs,store,node&s=store:desc" | head -20
curl -s -u elastic:<password> "https://<host>:9200/_cat/shards?v&h=index,shard,prirep,store&s=store:asc" | head -20

# Shrink a read-only index from 6 to 1 primary
curl -s -u elastic:<password> -X PUT "https://<host>:9200/<index>/_settings" -H 'Content-Type: application/json' -d '{
  "index.routing.allocation.require._name": "<one-node>", "index.blocks.write": true }'
curl -s -u elastic:<password> -X POST "https://<host>:9200/<index>/_shrink/<index>-shrunk" -H 'Content-Type: application/json' -d '{
  "settings": { "index.number_of_shards": 1, "index.routing.allocation.require._name": null, "index.blocks.write": null } }'

# Force merge a rolled-over, read-only index
curl -s -u elastic:<password> -X POST "https://<host>:9200/<index>/_forcemerge?max_num_segments=1&wait_for_completion=false"
```

### F.6 Index sorting

```bash
curl -s -u elastic:<password> -X PUT "https://<host>:9200/<index>" -H 'Content-Type: application/json' -d '{
  "settings": { "index.sort.field": ["created_at"], "index.sort.order": ["desc"] },
  "mappings": { "properties": { "created_at": { "type": "date" } } }
}'
```

With index sorting, a query sorted on the same field with `"track_total_hits": false` can stop after the first `size` hits in each segment. TSDS and logsdb indices are sorted automatically.

**Official docs:** [Tune for search speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/search-speed) · [Tune for indexing speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed) · [Tune for disk usage](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/disk-usage) · [Size your shards](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/size-shards) · [Profile API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile) · [Index sorting](https://www.elastic.co/docs/reference/elasticsearch/index-settings/sorting) · [OpenSearch tuning for indexing speed](https://docs.opensearch.org/latest/tuning-your-cluster/performance/)

---

## G. Scalability & High Availability

### G.1 HA building blocks

| Block | Rule | Label |
|---|---|---|
| Master-eligible nodes | **3** (or 5) dedicated, small, spread over 3 zones. Quorum = majority of voting nodes. 2 masters cannot survive the loss of 1 | Native |
| Voting-only node | A cheap tie-breaker master-eligible node that can never become master (`node.roles: [master, voting_only]`) | Native |
| Replicas | `number_of_replicas ≥ 1`; with zone awareness a primary and its replica never share a zone | Native |
| Shard allocation awareness | `node.attr.zone` + `cluster.routing.allocation.awareness.attributes: zone`; forced awareness (`.force.zone.values`) avoids overloading the survivors when a zone fails | Native |
| Snapshots + SLM | Incremental, segment-level snapshots to S3/GCS/Azure/HDFS/shared FS; scheduled by **SLM** (OpenSearch: snapshot management in ISM / `_plugins/_sm`) | Native |
| Cross-cluster replication (CCR) | Follower indices in another cluster/region (pull-based, active-passive) | Native (paid edition / license) ⚠️ VERIFY tier |
| OpenSearch cross-cluster replication | `_plugins/_replication` follower indices | Native (OpenSearch plugin) |
| Remote-backed storage (OpenSearch) | Segments + translog synchronously uploaded to object storage; RPO ≈ 0 for acknowledged writes | Native (OpenSearch 2.10+) ⚠️ VERIFY |
| Elastic Cloud HA | 1, 2 or 3 availability zones per tier; snapshots every 30 min by default to the `found-snapshots` repo ⚠️ VERIFY frequency | Managed-service only |
| Amazon OpenSearch Multi-AZ with Standby | 3 AZs, one is standby; 99.99% SLA | Managed-service only |

### G.2 RPO / RTO options

| Strategy | RPO | RTO | Cost | Notes |
|---|---|---|---|---|
| Replicas only (1 replica, 3 zones) | 0 for node/zone loss | Seconds (replica promoted) | 2× storage | Does **not** protect against bad deletes, mapping mistakes or cluster-wide corruption |
| SLM snapshots every 30 min | ≤ 30 min | Minutes to hours (restore speed ≈ repository throughput) | Object storage (incremental) | The baseline everyone needs |
| SLM snapshots + replayable source (Kafka with retention) | ≈ 0 (replay the gap) | Restore + replay time | Kafka retention | Common pattern for log/event pipelines |
| CCR to a second region | Seconds (follower lag) | Minutes (promote follower, switch clients) | 2× cluster | Paid feature; active-passive |
| Dual-write to two clusters from the pipeline | ≈ 0 | Seconds (DNS/client switch) | 2× cluster + pipeline complexity | Consistency is your problem |
| Searchable snapshots (cold/frozen) | Data *lives* in the repo | Data mounts in minutes | Cheap object storage | Snapshot repo becomes production storage; protect it |
| OpenSearch remote-backed storage | ≈ 0 for acked writes | Restore from remote store | Object storage + extra latency on writes | ⚠️ VERIFY GA status per version |
| Amazon OpenSearch OR1/OR2 instances | ≈ 0 (synchronous S3 copy) | Automatic red-shard recovery from S3 | Instance pricing | Managed-service only |

### G.3 Snapshots: setup, schedule, restore

```bash
# 1. Register an S3 repository (credentials go in the keystore: s3.client.default.access_key/secret_key, or use an IAM role)
curl -s -u elastic:<password> -X PUT "https://<host>:9200/_snapshot/<repo>" -H 'Content-Type: application/json' -d '{
  "type": "s3",
  "settings": { "bucket": "<bucket>", "base_path": "<cluster-name>", "server_side_encryption": true }
}'
curl -s -u elastic:<password> -X POST "https://<host>:9200/_snapshot/<repo>/_verify"

# 2. SLM policy: every 30 minutes, keep 7 days (min 5, max 500)
curl -s -u elastic:<password> -X PUT "https://<host>:9200/_slm/policy/every-30m" -H 'Content-Type: application/json' -d '{
  "schedule": "0 0/30 * * * ?",
  "name": "<snap-{now/d}>",
  "repository": "<repo>",
  "config": { "indices": ["*"], "include_global_state": true },
  "retention": { "expire_after": "7d", "min_count": 5, "max_count": 500 }
}'
curl -s -u elastic:<password> -X POST "https://<host>:9200/_slm/policy/every-30m/_execute"
curl -s -u elastic:<password> "https://<host>:9200/_slm/stats?pretty"

# 3. Restore one index under a new name (safe test restore)
curl -s -u elastic:<password> -X POST "https://<host>:9200/_snapshot/<repo>/<snapshot>/_restore" -H 'Content-Type: application/json' -d '{
  "indices": "<index>",
  "rename_pattern": "(.+)", "rename_replacement": "restored-$1",
  "include_global_state": false
}'
curl -s -u elastic:<password> "https://<host>:9200/_cat/recovery/restored-*?v&active_only=true"

# 4. Repository analysis (checks the storage really behaves correctly under load)
curl -s -u elastic:<password> -X POST "https://<host>:9200/_snapshot/<repo>/_analyze?blob_count=100&max_blob_size=10mb&timeout=120s"
```

OpenSearch: the snapshot API is the same (`_snapshot`). Snapshot Management is configured with `POST _plugins/_sm/policies/<name>`. On Amazon OpenSearch Service, automated hourly snapshots go to the `cs-automated` repository (managed by AWS, retained 14 days ⚠️ VERIFY). Manual snapshots need an S3 repository registered with a signed request and an IAM role.

> ⚠️ Danger: copying the `data` directory is **not** a backup. Only the snapshot API produces consistent, restorable copies. Never let two clusters write to the same repository. Register it `readonly: true` on every cluster except one.

### G.4 Failure scenarios

| Failure | What happens | Your action |
|---|---|---|
| One data node dies | Replicas promoted to primary; after `delayed_timeout` (1 min) new replicas rebuilt | Nothing; watch `_cluster/health` go yellow → green |
| One master dies (of 3) | Remaining 2 elect a new master in seconds | Replace the node |
| Two masters die (of 3) | No quorum: cluster unavailable for writes and cluster changes | Bring one back. Last resort: `elasticsearch-node unsafe-bootstrap` ⚠️ Danger: data loss possible |
| Zone loss (3-zone layout) | Same as a node loss but bigger; with forced awareness, missing replicas wait | Add capacity or accept yellow |
| Accidental index delete | Gone from all replicas instantly | Restore from snapshot. Keep `action.destructive_requires_name: true` |
| Bad mapping / bad data | Replicated everywhere | Reindex from source or restore |
| Region loss | Cluster gone | Promote CCR follower, or restore snapshots in another region |

**Official docs:** [Resilience in larger clusters](https://www.elastic.co/docs/deploy-manage/production-guidance/availability-and-resilience) · [Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore) · [SLM](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/create-snapshots) · [Cross-cluster replication](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication) · [Shard allocation awareness](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery/shard-allocation-awareness) · [OpenSearch snapshots](https://docs.opensearch.org/latest/tuning-your-cluster/availability-and-recovery/snapshots/index/) · [OpenSearch remote-backed storage](https://docs.opensearch.org/latest/tuning-your-cluster/availability-and-recovery/remote-store/index/)

---

## H. Resource Utilization & Cost Optimization

The aim: every GB of heap holds useful structures, every GB of fast disk holds data people actually search, every core does indexing or query work, and nothing runs (or is billed) when no one needs it. In Elasticsearch the biggest wastes are almost always **too many small shards**, **too many replicas on cold data**, **old data on hot hardware** and **bloated mappings**.

### H.1 Detect over-provisioned resources

Thresholds are **investigation triggers**, not rules. Look at 2–4 weeks of data including peaks and month-end jobs.

| Resource | Signals | How to measure | Investigate when |
|---|---|---|---|
| CPU | Data nodes idle at peak | `GET _cat/nodes?v&h=name,node.role,cpu,load_1m,load_5m`; `GET _nodes/stats/os` | Peak CPU < ~30% for weeks on all data nodes |
| Heap | Heap never climbs; old GC rare | `GET _cat/nodes?v&h=name,heap.percent,heap.max`; `GET _nodes/stats/jvm` (`gc.collectors.old`) | Heap after GC stays < ~40% and there is no fielddata/aggregation growth planned |
| RAM (page cache) | Data set much smaller than RAM | Total `store.size` of hot indices on a node (`GET _cat/allocation?v`) vs RAM minus heap | Hot data per node < ~25% of off-heap RAM and search latency is already low |
| Disk space | Lots of free disk; no growth | `GET _cat/allocation?v&h=node,disk.percent,disk.used,disk.avail` | Disk < ~40% used on every node with a flat growth forecast |
| Shards | Many tiny shards | `GET _cat/shards?v&h=index,shard,prirep,store&s=store:asc` | Median shard < ~1 GB, or > ~20 shards per GB of heap ⚠️ VERIFY (older Elastic guidance; 8.x+ advice is per-field heap instead) |
| Replicas | Replicas on data that is rebuildable or rarely read | `GET _cat/indices?v&h=index,rep,store.size,search.query_total&s=rep:desc` | `rep ≥ 2` with no read-scaling need, or replicas on frozen/searchable-snapshot data |
| Nodes | Dedicated roles doing nothing | `GET _cat/nodes?v&h=name,node.role,cpu,heap.percent` | Coordinating-only or ingest nodes at < ~10% CPU constantly |
| Managed capacity | Elastic Cloud autoscaling max far above use; OpenSearch Serverless OCUs at the minimum all day | Cloud console metrics; CloudWatch `SearchOCU` / `IndexingOCU` | Capacity at the floor > 90% of the time |

### H.2 Detect under-provisioned resources

| Resource | Signals | How to measure | Investigate when |
|---|---|---|---|
| Heap | Frequent old GC, breakers tripping | `GET _nodes/stats/jvm,breaker`; logs `[gc][...] overhead` | Heap after GC > ~75% sustained; `tripped` counts rising |
| Thread pools | Queues fill, rejections | `GET _cat/thread_pool/search,write?v&h=node_name,name,active,queue,rejected` | `rejected` grows during normal load (not just spikes) |
| Disk space | Watermarks hit | `GET _cat/allocation?v`; `GET _cluster/allocation/explain` | Any node > 85% (low watermark) — shards stop being allocated there |
| Disk I/O | Merges throttled, high await | `iostat -x 1`; `GET _nodes/stats/indices/merges` (`total_throttled_time_in_millis`) | Device `%util` > ~80% or merge throttle time growing |
| CPU | Search latency rising with CPU | `GET _nodes/hot_threads`; `GET _cat/nodes?v&h=name,cpu,load_1m` | CPU > ~80% sustained at peak |
| Page cache | Searches hit disk | `iostat` read IOPS on data volumes; slow logs | Hot data per node ≫ off-heap RAM with read IOPS climbing |
| Indexing | Bulk 429s, indexing pressure rejections | `GET _nodes/stats/indexing_pressure`; client 429 counts | `memory.total.*_rejections` > 0 |
| Masters | Slow cluster-state updates | Master logs `took [..] to compute cluster state update`; `GET _cluster/pending_tasks` | Pending tasks queue persistently > 0 |

### H.3 Right-sizing procedure (step by step)

1. **Fix the data model first.** Mapping explosion, `text`+`keyword` on every string and 1-second refresh on bulk indices make every node look too small (section F).
2. **Fix shard counts.** Target 10–50 GB per shard (under 200M docs). Use rollover by `max_primary_shard_size` instead of daily indices with fixed shard counts. Shrink or reindex old over-sharded indices.
3. **Move old data down a tier** with ILM/ISM (warm → cold/frozen or UltraWarm/cold storage). This usually removes more hot nodes than any other change.
4. **Record peak metrics** for 2–4 weeks: CPU, heap after GC, page cache vs hot data, disk %, thread-pool rejections, search and indexing latency p95/p99.
5. **Pick the target**: the smallest node count/size where peak CPU < ~60–70%, heap after GC < ~70%, disk stays below the low watermark with room for one node to fail (N+1), and no steady rejections.
6. **Change one dimension at a time** (node size *or* node count *or* replicas), with a rolling change, then re-measure for a full business cycle.
7. **Load test** with production-like queries (Rally for Elasticsearch, OpenSearch Benchmark for OpenSearch) before and after.

### H.4 Idle detection, pause and scale-to-zero

| Platform | Pause / scale-to-zero? | Notes | Label |
|---|---|---|---|
| Self-managed Elasticsearch / OpenSearch | No | Close or delete idle indices; stop non-prod clusters on a schedule (VM/K8s level) | Native |
| ECK (Kubernetes) | No pause; scale node sets down, or delete non-prod clusters and restore from snapshot | ECK autoscaling needs an Enterprise licence | Native (paid edition / license) |
| Elastic Cloud Hosted | No pause; autoscaling adjusts data tiers and ML nodes between min and max | Delete idle deployments; restore from snapshot later | Managed-service only |
| Elastic Cloud Serverless | Compute scales with load; you pay for usage ⚠️ VERIFY minimum billed compute per project | Tune the project's search power / boost window to cap cost | Managed-service only |
| Amazon OpenSearch Service (domains) | No pause | Use smaller instance types or fewer nodes for dev; turn off Multi-AZ with Standby in non-prod | Managed-service only |
| Amazon OpenSearch Serverless | Scales OCUs; never to zero. Redundancy (standby replicas) can be turned off for dev/test collections ⚠️ VERIFY minimum OCU counts | Set a maximum OCU limit per account/Region to cap spend | Managed-service only |

Idle indices are the cheap win everywhere: find indices with no searches (Waste Hunt #4) and close them (`POST <index>/_close`) or move them to frozen/cold. A closed index uses no heap but still uses disk (and replicas are still kept since 7.2).

### H.5 Autoscaling options and limits

- **Elastic Cloud Hosted autoscaling** — `Managed-service only`. Scales data tiers on storage and ML nodes on job memory. It does **not** scale hot-tier CPU for search load; you still size for peak query load.
- **ECK autoscaling** (`ElasticsearchAutoscaler` resource) — `Native (paid edition / license)`. Uses the same Elasticsearch autoscaling decider API (`GET _autoscaling/capacity`).
- **Elastic Cloud Serverless** — `Managed-service only`. Separate indexing and search compute that scale on their own.
- **Amazon OpenSearch Service** — no automatic node scaling. **Auto-Tune** changes JVM and queue settings (not node counts) and may need blue/green deployments for some changes. Scale with a config change (blue/green or in-place, depending on the change).
- **Amazon OpenSearch Serverless** — OCUs scale automatically up to the configured maximum.
- **Self-managed** — no built-in autoscaling. Build it with K8s (HPA does **not** fit stateful data nodes well; scale coordinating-only nodes with HPA, and data nodes by hand or with an operator).

### H.6 Workload isolation

| Technique | What it isolates | Label |
|---|---|---|
| Dedicated master nodes (3) | Cluster state from data-node load | Native |
| Coordinating-only nodes (`node.roles: []`) | Reduce/merge work of heavy aggregations away from data nodes | Native |
| Dedicated ingest nodes | Ingest pipeline CPU | Native |
| Shard allocation filtering (`index.routing.allocation.require._name` / custom `node.attr.*`) | Noisy tenants onto their own nodes | Native |
| Separate clusters + cross-cluster search | Hard isolation of teams or workloads | Native (CCS); CCR is Native (paid edition / license) |
| Thread-pool sizes and queues | Bounds per node (not per tenant) | Native |
| OpenSearch search backpressure | Cancels resource-hungry search tasks under duress | Native (OpenSearch) |
| OpenSearch workload management (workload groups) | Per-group CPU/memory limits for search ⚠️ VERIFY version and setting names | Native (OpenSearch plugin) |
| Elastic Cloud Serverless search power | Search compute per project | Managed-service only |

Elasticsearch has no per-user resource groups. If one team's dashboards can hurt another team's SLA, give them separate clusters (or separate nodes via allocation filtering) instead of trying to tune thread pools.

### H.7 Query cost controls

| Control | Default | Starting point | Label |
|---|---|---|---|
| `search.default_search_timeout` (cluster) | `-1` (none) | `30s` for user-facing clusters | Native |
| Per-request `timeout` + `terminate_after` | none | Set in the application for interactive queries | Native |
| `search.max_buckets` | 65,536 | Keep; lower if dashboards cause breaker trips | Native |
| `index.max_result_window` | 10,000 | Keep; use PIT + `search_after` for deep paging | Native |
| `search.allow_expensive_queries` | `true` | `false` on shared clusters (blocks leading wildcards, script queries, joins on unprepared fields and so on) | Native |
| `action.search.shard_count.limit` | unlimited | Set (for example `1000`) to block `GET */_search` fan-out | Native |
| Circuit breakers (`indices.breaker.*`) | See C.1 | Keep defaults; they are the last line of defence | Native |
| `indices.query.bool.max_clause_count` | auto-sized from heap/thread pool (8.x+) | Keep | Native |
| `action.destructive_requires_name` | `true` (8.0+) | Keep `true` | Native |
| Kibana / application rate limits | none | Cap dashboard auto-refresh intervals | External tool (OSS) |

### H.8 Storage lifecycle: retention, tiers, compression

**Tiers.** `data_hot` (fast SSD, replicas, all writes) → `data_warm` (cheaper disks, read-only, fewer replicas) → `data_cold` (fully mounted searchable snapshots, no replica needed) → `data_frozen` (partially mounted searchable snapshots, only a local cache) → delete. `data_content` is for non-time-series data.

```bash
# ILM policy: rollover at 50 GB/primary or 1 day; warm at 7d; frozen at 30d; delete at 365d
curl -s -u elastic:<password> -X PUT "https://<host>:9200/_ilm/policy/<policy>" -H 'Content-Type: application/json' -d '{
  "policy": { "phases": {
    "hot":    { "actions": { "rollover": { "max_primary_shard_size": "50gb", "max_age": "1d" }, "set_priority": { "priority": 100 } } },
    "warm":   { "min_age": "7d",   "actions": { "forcemerge": { "max_num_segments": 1 }, "allocate": { "number_of_replicas": 1 }, "set_priority": { "priority": 50 } } },
    "frozen": { "min_age": "30d",  "actions": { "searchable_snapshot": { "snapshot_repository": "<repo>" } } },
    "delete": { "min_age": "365d", "actions": { "delete": { "delete_searchable_snapshot": true } } }
  } }
}'
```

> ⚠️ Danger: once data is in the cold or frozen tier, **the snapshot repository is its only durable copy**. Deleting snapshots by hand, changing bucket lifecycle rules, or letting an S3 lifecycle rule move objects to Glacier will break those indices. Protect the bucket (versioning, deny deletes) like production storage.

**OpenSearch equivalents.** ISM policies (`_plugins/_ism/policies/<policy>`) with `rollover`, `force_merge`, `replica_count`, `snapshot`, `delete`. Self-managed OpenSearch also has searchable snapshots (`search` node role) and remote-backed storage, both free. On Amazon OpenSearch Service: **UltraWarm** (S3-backed warm nodes, read-only; ISM `warm_migration`) and **cold storage** (detached from compute, re-attach to search; ISM `cold_migration`). OR1/OR2/OM2/OI2 instances keep a synchronous copy in S3, so replicas are for availability and read scale rather than durability.

**Compression and source trade-offs.**

| Option | Effect | Cost | Label |
|---|---|---|---|
| `index.codec: best_compression` | Smaller stored fields (`_source`) | More CPU on indexing/merging and on fetching `_source` ⚠️ VERIFY which algorithm (DEFLATE or zstd) your version uses | Native |
| OpenSearch `index.codec: zstd` / `zstd_no_dict` (2.9+, custom-codecs plugin) | Better ratio than LZ4 at similar speed | Plugin must be on every node | Native (OpenSearch) |
| `index.mode: logsdb` (default for `logs-*-*` data streams in 9.x) | Index sorting + synthetic `_source` + codec tuning; large disk savings for logs ⚠️ VERIFY savings for your data | Synthetic source needs an Enterprise licence; without it logsdb falls back to stored `_source` | Native; full savings Native (paid edition / license) |
| `index.mode: time_series` (TSDS) | Metrics stored compactly, dimension-routed, downsampling possible | Requires dimension and metric field mapping | Native |
| Downsampling (TSDS) | Rolls fine-grained metrics into 5m/1h buckets | Loses raw resolution | Native |
| `_source.enabled: false` | Saves the most disk | **No reindex, update or update_by_query, no highlighting from source** — almost never worth it | Native |
| `index: false`, `doc_values: false`, `norms: false`, `match_only_text` | Drop index structures you never use | Field can no longer be searched/sorted/scored | Native |

### H.9 Network and egress cost notes

- **Cross-AZ traffic** for replica copies, recoveries and coordinating fan-out is billed by clouds when you self-manage on VMs. Zone awareness keeps a primary and its replica in different zones, so every indexed byte crosses a zone at least once. Amazon OpenSearch Service does not bill data transfer between AZs inside a domain ⚠️ VERIFY on the current pricing page.
- **Cross-region** CCR, CCS and snapshot copies pay inter-region egress. Enable `transport.compress` for remote cluster connections (C.10) and keep CCS result sizes small.
- **Clients** across a NAT gateway or a region boundary pay per GB. Send `Accept-Encoding: gzip` (official clients support compression) and use `filter_path` and `_source` filtering to return less JSON.
- **Snapshots** to a bucket in the same region avoid egress; cross-region replication of the bucket is a separate cost.

### H.10 Waste Hunt checklist

Run these quarterly. Each has a command (`$ES` = `https://<host>:9200`, `-u elastic:<password>` omitted for brevity).

- [ ] **Empty or tiny indices** (tiny shards still cost heap and cluster-state space):
  ```bash
  curl -s "$ES/_cat/indices?v&h=index,docs.count,store.size,pri,rep&s=store.size:asc" | head -40
  ```
- [ ] **Oversharding** (median shard far below 10 GB; too many shards per node):
  ```bash
  curl -s "$ES/_cat/allocation?v&h=node,shards,disk.indices,disk.percent"
  curl -s "$ES/_cat/shards?v&h=index,shard,prirep,store&s=store:asc" | head -40
  ```
- [ ] **Replicas that buy nothing** (rebuildable data, dev indices, searchable snapshots):
  ```bash
  curl -s "$ES/_cat/indices?v&h=index,rep,store.size&s=rep:desc" | head -30
  ```
- [ ] **Indices nobody searches** (run twice a week apart and compare `query_total`):
  ```bash
  curl -s "$ES/_cat/indices?v&h=index,search.query_total,store.size&s=search.query_total:asc" | head -40
  ```
- [ ] **Indices not managed by ILM/ISM** (they grow forever):
  ```bash
  curl -s "$ES/*/_ilm/explain?only_managed=false&filter_path=indices.*.managed,indices.*.index" | grep -B1 '"managed":false'
  # OpenSearch: curl -s "$ES/_plugins/_ism/explain/*"
  ```
- [ ] **ILM errors** (stuck indices that never move to cheaper tiers):
  ```bash
  curl -s "$ES/*/_ilm/explain?only_errors=true&pretty"
  ```
- [ ] **Mapping bloat** (field counts near `index.mapping.total_fields.limit`):
  ```bash
  curl -s "$ES/<index>/_mapping" | grep -o '"type"' | wc -l
  ```
- [ ] **Fields that are never queried** (technical preview API ⚠️ VERIFY status):
  ```bash
  curl -s "$ES/<index>/_field_usage_stats?pretty" | head -80
  ```
- [ ] **Disk spent per field** (find the fields to drop or downgrade; expensive, run off-peak):
  ```bash
  curl -s -X POST "$ES/<index>/_disk_usage?run_expensive_tasks=true&pretty" | head -80
  ```
- [ ] **Default codec on old, read-only data**:
  ```bash
  curl -s "$ES/*/_settings/index.codec?include_defaults=true&flat_settings=true" | head -40
  ```
- [ ] **1-second refresh on bulk/backfill indices** (only matters where the value is set explicitly; unset indices get search-idle skipping):
  ```bash
  curl -s "$ES/*/_settings/index.refresh_interval?flat_settings=true"
  ```
- [ ] **Many segments on read-only indices** (force merge candidates):
  ```bash
  curl -s "$ES/_cat/indices?v&h=index,segments.count,docs.deleted,store.size&s=segments.count:desc" | head -20
  ```
- [ ] **Heap above the compressed-oops threshold** (more heap that holds less):
  ```bash
  curl -s "$ES/_nodes/jvm?filter_path=nodes.*.name,nodes.*.jvm.mem.heap_max_in_bytes,nodes.*.jvm.using_compressed_ordinary_object_pointers&pretty"
  ```
- [ ] **Closed indices still on disk**:
  ```bash
  curl -s "$ES/_cat/indices?v&expand_wildcards=closed&h=index,status,store.size"
  ```
- [ ] **Idle node roles** (coordinating or ingest nodes doing nothing):
  ```bash
  curl -s "$ES/_cat/nodes?v&h=name,node.role,cpu,heap.percent,load_5m&s=cpu"
  ```

**Official docs:** [Size your shards](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/size-shards) · [Data tiers](https://www.elastic.co/docs/manage-data/lifecycle/data-tiers) · [Index lifecycle management](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management) · [Searchable snapshots](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/searchable-snapshots) · [Autoscaling](https://www.elastic.co/docs/deploy-manage/autoscaling) · [Tune for disk usage](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/disk-usage) · [OpenSearch ISM](https://docs.opensearch.org/latest/im-plugin/ism/index/) · [Amazon UltraWarm](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/ultrawarm.html) · [Amazon cold storage](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/cold-storage.html) · [OpenSearch Serverless capacity](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/serverless-scaling.html)

---

## I. Security & Access Management

Since **Elasticsearch 8.0, security is on by default**: the first start generates TLS certificates for HTTP and transport, sets a password for the `elastic` superuser and prints an enrollment token for Kibana. Do not turn it off, even in "internal" networks. OpenSearch ships the **Security plugin** (Apache 2.0) with demo certificates that must be replaced before production.

### I.1 Feature map

| Feature | Elasticsearch | OpenSearch / Amazon |
|---|---|---|
| TLS on HTTP and transport | Native (auto-configured in 8.0+) | Native (Security plugin); Amazon: node-to-node encryption + HTTPS enforced |
| Native users, roles, API keys | Native | Native (internal user database); Amazon: fine-grained access control (FGAC) |
| File realm | Native | `internal_users.yml` |
| LDAP / Active Directory / SAML / OIDC / PKI / Kerberos / JWT realms | Native (paid edition / license) ⚠️ VERIFY exact tier per realm | Native (Security plugin); Amazon: SAML, Cognito, IAM |
| Document-level and field-level security | Native (paid edition / license) | Native (Security plugin) |
| Field masking (anonymisation) | Not built in (use ingest pipelines or separate indices) | Native (Security plugin) |
| Audit logging | Native (paid edition / license) ⚠️ VERIFY tier | Native (Security plugin) |
| IP filtering | Native ⚠️ VERIFY whether licence-gated | Use network controls / Amazon VPC + access policies |
| Encryption at rest | Not built in for self-managed (use disk/volume encryption); Elastic Cloud encrypts at rest | Self-managed: disk encryption; Amazon: KMS encryption at rest |
| Private connectivity | Elastic Cloud traffic filters, AWS PrivateLink, Azure Private Link, GCP Private Service Connect | Amazon: VPC domains, VPC endpoints (Serverless network policies) |
| Secure settings store | `elasticsearch-keystore` | `opensearch-keystore` |

### I.2 Least-privilege role example (FoodRun read-only analytics)

```bash
# Role: read the orders data streams, see only some fields, and only one region's documents
curl -s -u elastic:<password> -X PUT "https://<host>:9200/_security/role/foodrun_orders_reader" -H 'Content-Type: application/json' -d '{
  "cluster": ["monitor"],
  "indices": [{
    "names": ["logs-foodrun.orders-*"],
    "privileges": ["read", "view_index_metadata"],
    "field_security": { "grant": ["@timestamp", "order_id", "restaurant_id", "status", "total", "region"] },
    "query": { "term": { "region": "<region>" } }
  }]
}'

# User with that role (prefer SSO in production)
curl -s -u elastic:<password> -X POST "https://<host>:9200/_security/user/<username>" -H 'Content-Type: application/json' -d '{
  "password": "<strong-password>", "roles": ["foodrun_orders_reader"], "full_name": "<full name>"
}'

# API key for a service: scoped below the creator's privileges, with an expiry
curl -s -u elastic:<password> -X POST "https://<host>:9200/_security/api_key" -H 'Content-Type: application/json' -d '{
  "name": "orders-ingest", "expiration": "90d",
  "role_descriptors": { "ingest": {
    "cluster": ["monitor"],
    "indices": [{ "names": ["logs-foodrun.orders-*"], "privileges": ["create_doc", "auto_configure"] }]
  } }
}'
# Use it: -H "Authorization: ApiKey <base64 id:api_key>"   (the response's "encoded" field)

# Check what a user can do
curl -s -u <username>:<password> "https://<host>:9200/_security/user/_has_privileges" -H 'Content-Type: application/json' -d '{
  "index": [{ "names": ["logs-foodrun.orders-*"], "privileges": ["read", "write"] }]
}'
```

`field_security` and `query` (DLS) need a paid licence on Elasticsearch. Ingest services should get `create_doc` (append only) instead of `write` or `all`.

**OpenSearch equivalent** (Security plugin REST API):

```bash
curl -s -u admin:<password> -X PUT "https://<host>:9200/_plugins/_security/api/roles/foodrun_orders_reader" -H 'Content-Type: application/json' -d '{
  "cluster_permissions": ["cluster_monitor"],
  "index_permissions": [{
    "index_patterns": ["logs-foodrun.orders-*"],
    "allowed_actions": ["read"],
    "fls": ["@timestamp", "order_id", "restaurant_id", "status", "total", "region"],
    "masked_fields": ["customer_email"],
    "dls": "{\"term\": {\"region\": \"<region>\"}}"
  }]
}'
curl -s -u admin:<password> -X PUT "https://<host>:9200/_plugins/_security/api/rolesmapping/foodrun_orders_reader" -H 'Content-Type: application/json' -d '{ "users": ["<username>"], "backend_roles": ["<idp-group>"] }'
```

> ⚠️ Danger: do not give applications the `elastic` superuser (or OpenSearch `admin`). Create a role per service. Rotate the `elastic` password after setup (`bin/elasticsearch-reset-password -u elastic`) and keep it for break-glass use only.

### I.3 TLS configuration

```yaml
# elasticsearch.yml — what 8.x auto-configuration writes (paths relative to the config dir)
xpack.security.enabled: true
xpack.security.enrollment.enabled: true
xpack.security.http.ssl:
  enabled: true
  keystore.path: certs/http.p12
xpack.security.transport.ssl:
  enabled: true
  verification_mode: certificate        # 'full' also checks hostnames; use it when certs carry node DNS names
  keystore.path: certs/transport.p12
  truststore.path: certs/transport.p12
```

```bash
# Build your own CA and certs instead of the auto-generated ones
bin/elasticsearch-certutil ca --out config/certs/elastic-stack-ca.p12
bin/elasticsearch-certutil cert --ca config/certs/elastic-stack-ca.p12 --out config/certs/transport.p12
bin/elasticsearch-certutil http        # interactive: HTTP certs, optionally signed by your corporate CA
# Store the keystore passwords as secure settings
bin/elasticsearch-keystore add xpack.security.transport.ssl.keystore.secure_password
bin/elasticsearch-keystore add xpack.security.http.ssl.keystore.secure_password
# Check certificate expiry
curl -s -u elastic:<password> "https://<host>:9200/_ssl/certificates?pretty"
```

```yaml
# opensearch.yml — Security plugin TLS (PEM files)
plugins.security.ssl.transport.pemcert_filepath: node.pem
plugins.security.ssl.transport.pemkey_filepath: node-key.pem
plugins.security.ssl.transport.pemtrustedcas_filepath: root-ca.pem
plugins.security.ssl.transport.enforce_hostname_verification: true
plugins.security.ssl.http.enabled: true
plugins.security.ssl.http.pemcert_filepath: node.pem
plugins.security.ssl.http.pemkey_filepath: node-key.pem
plugins.security.ssl.http.pemtrustedcas_filepath: root-ca.pem
plugins.security.nodes_dn:
  - "CN=<node-cn>,OU=<ou>,O=<org>"
plugins.security.authcz.admin_dn:
  - "CN=<admin-cn>,OU=<ou>,O=<org>"
plugins.security.allow_default_init_securityindex: false   # never true in production
```

### I.4 Secret management

- **Keystore** (`elasticsearch-keystore` / `opensearch-keystore`) holds secure settings: repository credentials, TLS passwords, realm secrets. Some are reloadable without restart: `POST _nodes/reload_secure_settings` (works for settings marked *reloadable*, such as S3 client credentials).
- **Kubernetes (ECK)**: pass secure settings via `spec.secureSettings` (Kubernetes Secrets). ECK manages the `elastic` user secret (`<cluster>-es-elastic-user`). Label: Native.
- **Vault**: HashiCorp Vault's Elasticsearch database secrets engine creates short-lived users. Label: External tool (OSS / commercial editions).
- **Cloud**: prefer IAM roles (EC2 instance profile, IRSA, GKE Workload Identity) for snapshot repositories instead of static keys.
- Rotate API keys with `expiration` and invalidate old ones: `DELETE _security/api_key` with `{"name": "<key-name>"}`.

### I.5 Network restrictions

```yaml
# elasticsearch.yml — bind only to private interfaces
network.host: _site_            # or a specific private IP; never 0.0.0.0 on a public host
http.port: 9200
transport.port: 9300
# IP filtering (Elasticsearch) ⚠️ VERIFY licence requirement for your version
xpack.security.transport.filter.allow: ["10.0.0.0/8"]
xpack.security.http.filter.allow: ["10.20.0.0/16"]
xpack.security.http.filter.deny: _all
```

- Put Kibana / OpenSearch Dashboards and clients in the same private network; expose nothing on 9200/9300 to the internet.
- Elastic Cloud: **traffic filters** (IP and private-link rules) per deployment. Amazon OpenSearch Service: create the domain **inside a VPC** with security groups; OpenSearch Serverless uses **network policies** (VPC endpoint or public) plus **data access policies** and **encryption policies**.

### I.6 Audit logging

```yaml
# elasticsearch.yml (paid licence ⚠️ VERIFY tier)
xpack.security.audit.enabled: true
xpack.security.audit.logfile.events.include: ["authentication_failed", "access_denied", "connection_denied", "security_config_change", "anonymous_access_denied"]
xpack.security.audit.logfile.events.emit_request_body: false     # true can log sensitive data
```

```yaml
# opensearch.yml
plugins.security.audit.type: internal_opensearch    # or log4j / webhook / external_opensearch
plugins.security.audit.config.disabled_rest_categories: ["AUTHENTICATED", "GRANTED_PRIVILEGES"]
plugins.security.audit.config.disabled_transport_categories: ["AUTHENTICATED", "GRANTED_PRIVILEGES"]
```

Audit logs can be very noisy. Start with failures and security changes; add read auditing only for indices with regulated data. Ship them off-cluster (Filebeat / Elastic Agent / Fluent Bit) so an attacker with cluster admin cannot erase them. Amazon OpenSearch Service: enable audit logs (FGAC required) to CloudWatch Logs.

### I.7 Data masking, row- and column-level security, backup encryption

| Need | Elasticsearch | OpenSearch |
|---|---|---|
| Row-level | Role `query` (document-level security) — Native (paid edition / license) | Role `dls` — Native |
| Column-level | Role `field_security` — Native (paid edition / license) | Role `fls` — Native |
| Masking | Ingest pipeline (`fingerprint`, `redact`, `remove` processors) at write time | Role `masked_fields` (hash) — Native |
| Backup encryption | Repository-side: S3 `server_side_encryption`, bucket default encryption with KMS, GCS/Azure encryption at rest | Same; Amazon automated snapshots are encrypted when the domain uses encryption at rest |
| Kibana spaces / tenants | Kibana spaces (Native) | OpenSearch Dashboards multi-tenancy (Native) |

> ⚠️ Danger: document- and field-level security filter what a user *reads*, but users with `write`/`index` privileges can still overwrite documents they cannot see. Separate read and write roles for DLS-protected indices.

**Official docs:** [Secure the Elastic Stack](https://www.elastic.co/docs/deploy-manage/security) · [Automatic security setup](https://www.elastic.co/docs/deploy-manage/security/self-auto-setup) · [User roles and privileges](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/defining-roles) · [API keys](https://www.elastic.co/docs/deploy-manage/api-keys/elasticsearch-api-keys) · [Audit logging](https://www.elastic.co/docs/deploy-manage/security/logging-configuration/enabling-audit-logs) · [Secure settings](https://www.elastic.co/docs/deploy-manage/security/secure-settings) · [OpenSearch Security plugin](https://docs.opensearch.org/latest/security/index/) · [Amazon fine-grained access control](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/fgac.html) · [OpenSearch Serverless security](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/serverless-security.html)

---

## J. Monitoring & Observability

Everything is exposed through REST: the `_cat` APIs for humans, `_nodes/stats`, `_cluster/stats` and `_stats` for machines, and `_health_report` for a diagnosis with suggested fixes.

### J.1 Built-in sources

| Source | What it tells you | Label |
|---|---|---|
| `GET _cluster/health` | green / yellow / red, unassigned and initializing shards | Native |
| `GET _health_report` (8.7+) | Indicator-based diagnosis (shards availability, disk, ILM, SLM, master stability, repository integrity) with impacts and fix suggestions | Native (Elasticsearch only) |
| `GET _cat/*` | Nodes, indices, shards, allocation, thread pools, recovery, segments, pending tasks | Native |
| `GET _nodes/stats` | JVM, GC, breakers, thread pools, OS, FS, transport/HTTP, caches, indexing pressure | Native |
| `GET _nodes/hot_threads` | Busiest Java threads per node (text) | Native |
| `GET _tasks` | Running searches, bulks, reindexes; cancellable | Native |
| Search / indexing slow logs | Slow queries and slow index operations per shard | Native |
| Deprecation log | Calls that will break on the next major | Native |
| Stack Monitoring (Kibana) via Elastic Agent or Metricbeat | Dashboards and alerts for cluster, nodes, indices | Native (basic monitoring); some alert rules and multi-cluster views need a paid licence ⚠️ VERIFY |
| AutoOps | Automated root-cause analysis and recommendations | Managed-service only (Elastic Cloud; also offered to self-managed clusters connected to Elastic Cloud ⚠️ VERIFY availability) |
| OpenSearch Performance Analyzer + Root Cause Analyzer | Per-node fine-grained metrics REST API (port 9600) | Native (OpenSearch plugin) |
| OpenSearch Query Insights | Top N queries by latency/CPU/memory | Native (OpenSearch 2.12+) ⚠️ VERIFY |
| Amazon CloudWatch metrics + logs | Domain metrics (`ClusterStatus.red`, `FreeStorageSpace`, `JVMMemoryPressure`, `CPUUtilization`, `ThreadpoolWriteRejected`…), slow logs, error logs, audit logs | Managed-service only |

### J.2 Key metrics and what "bad" looks like

| Metric | Where | Healthy | Investigate when |
|---|---|---|---|
| Cluster status | `_cluster/health` | green | yellow for more than a few minutes; red at all |
| Unassigned shards | `_cluster/health` `unassigned_shards` | 0 | > 0 outside a planned restart |
| Heap used after GC | `_nodes/stats/jvm` | < ~70% | > ~75% sustained, or sawtooth floor rising |
| Old-gen GC time | `jvm.gc.collectors.old.collection_time_in_millis` rate | Near 0 | Seconds per minute; log `[gc][...] overhead, spent [...]` |
| Breaker trips | `_nodes/stats/breaker` `tripped` | 0 | Any growth (especially `parent`) |
| Thread-pool rejections | `_cat/thread_pool` `rejected` | 0 or flat | Growing for `write` or `search` |
| Disk used | `_cat/allocation` `disk.percent` | < 75% | ≥ 85% (low watermark), ≥ 90% (high), ≥ 95% (flood stage → indices read-only) |
| Search latency | `indices.search.query_time_in_millis / query_total` delta | Stable p95 | p95 up > ~50% vs baseline |
| Indexing latency | `indices.indexing.index_time_in_millis / index_total` delta | Stable | Rising with merges throttled |
| Indexing pressure rejections | `_nodes/stats/indexing_pressure` | 0 | > 0 |
| Pending cluster tasks | `_cat/pending_tasks` | 0 | Persistently > 0 (master overloaded or mapping churn) |
| Shards per node | `_cat/allocation` `shards` | Well below `cluster.max_shards_per_node` (1000 non-frozen) | > ~70% of the limit |
| Segment count / memory | `_cat/segments`, `_nodes/stats/indices/segments` | Stable | Steady growth on read-only indices (force merge) |
| Query / request cache hit ratio | `_nodes/stats/indices/query_cache,request_cache` | High on dashboards | Evictions high with low hit counts |
| Replication / CCR lag | `_ccr/stats` (`follower_global_checkpoint` vs leader); OpenSearch `_plugins/_replication/<index>/_status` | Seconds | Minutes and growing |

### J.3 Top 15 monitoring commands

```bash
ES="https://<host>:9200"; AUTH="-u elastic:<password>"
# 1. Cluster status and shard counts
curl -s $AUTH "$ES/_cluster/health?pretty"
# 2. Diagnosis with fix suggestions (Elasticsearch 8.7+)
curl -s $AUTH "$ES/_health_report?pretty"
# 3. Nodes: roles, CPU, heap, RAM, disk, load
curl -s $AUTH "$ES/_cat/nodes?v&h=name,node.role,master,cpu,heap.percent,ram.percent,disk.used_percent,load_1m&s=name"
# 4. Disk and shard count per node
curl -s $AUTH "$ES/_cat/allocation?v&s=disk.percent:desc"
# 5. Shards that are not STARTED, with the reason
curl -s $AUTH "$ES/_cat/shards?v&h=index,shard,prirep,state,unassigned.reason,node" | grep -v STARTED
# 6. Why a shard is unassigned (first unassigned shard if no body)
curl -s $AUTH "$ES/_cluster/allocation/explain?pretty"
# 7. Thread-pool queues and rejections
curl -s $AUTH "$ES/_cat/thread_pool/write,search,get?v&h=node_name,name,active,queue,rejected,completed"
# 8. Circuit breakers
curl -s $AUTH "$ES/_nodes/stats/breaker?filter_path=nodes.*.name,nodes.*.breakers.*.estimated_size,nodes.*.breakers.*.tripped&pretty"
# 9. Heap and GC
curl -s $AUTH "$ES/_nodes/stats/jvm?filter_path=nodes.*.name,nodes.*.jvm.mem.heap_used_percent,nodes.*.jvm.gc.collectors&pretty"
# 10. Pending cluster-state tasks
curl -s $AUTH "$ES/_cat/pending_tasks?v"
# 11. Long-running searches (cancel with POST _tasks/<task_id>/_cancel)
curl -s $AUTH "$ES/_tasks?actions=*search*&detailed=true&group_by=parents&pretty"
# 12. Hot threads on busy nodes
curl -s $AUTH "$ES/_nodes/hot_threads?threads=3&interval=1s"
# 13. Cache sizes, hits, evictions
curl -s $AUTH "$ES/_nodes/stats/indices/query_cache,request_cache,fielddata?pretty"
# 14. Active recoveries / relocations
curl -s $AUTH "$ES/_cat/recovery?v&active_only=true&h=index,shard,type,stage,source_node,target_node,bytes_percent,time"
# 15. Indexing pressure (bulk back-pressure)
curl -s $AUTH "$ES/_nodes/stats/indexing_pressure?filter_path=nodes.*.name,nodes.*.indexing_pressure.memory.total&pretty"
```

### J.4 Slow logs

```bash
curl -s -u elastic:<password> -X PUT "https://<host>:9200/<index>/_settings" -H 'Content-Type: application/json' -d '{
  "index.search.slowlog.threshold.query.warn": "5s",
  "index.search.slowlog.threshold.query.info": "1s",
  "index.search.slowlog.threshold.fetch.warn": "1s",
  "index.indexing.slowlog.threshold.index.warn": "5s",
  "index.indexing.slowlog.threshold.index.info": "1s",
  "index.indexing.slowlog.source": "1000",
  "index.search.slowlog.include.user": true
}'
```

Slow logs are off by default (`-1`). They are per shard, so one slow query appears once per shard it hit. Put them in component templates so new backing indices inherit them. `include.user` is Elasticsearch 8.x+ ⚠️ VERIFY. OpenSearch uses the same `index.search.slowlog.*` settings; Amazon OpenSearch Service also needs log publishing to CloudWatch turned on for the domain.

### J.5 Integrations

| Tool | How | Label |
|---|---|---|
| Elastic Stack Monitoring | Elastic Agent (Elasticsearch integration) or Metricbeat `elasticsearch-xpack` module shipping to a **separate monitoring cluster** | Native |
| Prometheus | `prometheus-community/elasticsearch_exporter` (default port 9114; flags such as `--es.all`, `--es.indices`, `--es.shards`) | External tool (OSS) |
| Prometheus (OpenSearch) | `prometheus-exporter-plugin-for-opensearch` (endpoint `/_prometheus/metrics`) | External tool (OSS) |
| Grafana | Community dashboards for elasticsearch_exporter on grafana.com ⚠️ VERIFY dashboard ID before importing | External tool (OSS) |
| OpenTelemetry | Collector contrib `elasticsearchreceiver` (cluster/node/index metrics) | External tool (OSS) |
| Datadog | Elastic integration in the Agent (`elastic.d/conf.yaml`) | External tool (commercial) |
| New Relic | Elasticsearch on-host integration | External tool (commercial) |
| Amazon CloudWatch | Built in for Amazon OpenSearch Service; set alarms on `ClusterStatus.red`, `FreeStorageSpace`, `JVMMemoryPressure`, `ClusterIndexWritesBlocked` | Managed-service only |
| Elastic Cloud | Deployment metrics, logs and AutoOps | Managed-service only |

> ⚠️ Danger: do not send monitoring data to the cluster you are monitoring. When it is in trouble, its monitoring disappears with it. Use a small separate monitoring cluster or an external system.

**Official docs:** [Monitor a cluster](https://www.elastic.co/docs/deploy-manage/monitor) · [Health API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-health-report) · [cat APIs](https://www.elastic.co/docs/api/doc/elasticsearch/group/endpoint-cat) · [Slow logs](https://www.elastic.co/docs/reference/elasticsearch/index-settings/slow-log) · [AutoOps](https://www.elastic.co/docs/deploy-manage/monitor/autoops) · [elasticsearch_exporter](https://github.com/prometheus-community/elasticsearch_exporter) · [OpenSearch Performance Analyzer](https://docs.opensearch.org/latest/monitoring-your-cluster/pa/index/) · [Amazon OpenSearch CloudWatch metrics](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/managedomains-cloudwatchmetrics.html)

---

## K. Maintenance & Administration

### K.1 Backup and restore

See G.3 for repositories, SLM and restore commands. Maintenance rules:
- Test a restore **every month** into a scratch index name (`rename_pattern`) and check document counts.
- Run `POST _snapshot/<repo>/_verify` after any credential or bucket change, and repository analysis (`POST _snapshot/<repo>/_analyze`) after storage migrations.
- Snapshots are compatible **one major forward**: a 9.x cluster can restore 8.x snapshots, but 7.x indices must be reindexed first (or mounted as read-only archive indices, Native (paid edition / license) ⚠️ VERIFY).
- File-system copies of the data directory are **not** a supported backup.

### K.2 Migration tools

| Tool | Use | Label |
|---|---|---|
| Reindex API (`POST _reindex`) | Change mappings, shard counts, analyzers; `slices: auto` for parallelism | Native |
| Reindex from remote | Pull from an old cluster (needs `reindex.remote.whitelist` in `elasticsearch.yml`) | Native |
| Snapshot / restore | Move indices between clusters of compatible versions | Native |
| Kibana Upgrade Assistant | Find deprecated settings/indices before a major upgrade | Native |
| Logstash (`elasticsearch` input → output) | Cross-version or ES ↔ OpenSearch copies with transforms | External tool (OSS) |
| Migration Assistant for Amazon OpenSearch Service | Elasticsearch/OpenSearch → OpenSearch with traffic capture and replay | External tool (OSS) |
| elasticdump | Small ad-hoc exports to JSON | External tool (OSS) |

### K.3 Schema (mapping) migrations

- Keep **index templates, component templates, ILM policies and ingest pipelines in Git** and apply them with the `elastic/elasticstack` Terraform provider, ECK manifests or a simple script that `PUT`s them idempotently. OpenSearch: `opensearch-project/opensearch` Terraform provider.
- Mapping changes that are not additive (type change, analyzer change) need a **new index + reindex + alias swap** (see `../elasticsearch.md` gotchas). For data streams, change the template and `POST <data-stream>/_rollover` so the next backing index picks it up.
- Use `PUT _index_template/_simulate_index/<name>` (Elasticsearch) to preview the final settings/mappings before creating an index.

### K.4 Index maintenance

```bash
# Roll a data stream now (picks up template changes)
curl -s -u elastic:<password> -X POST "https://<host>:9200/<data-stream>/_rollover"
# Force merge a read-only index (off-peak; never on an index still being written)
curl -s -u elastic:<password> -X POST "https://<host>:9200/<index>/_forcemerge?max_num_segments=1&wait_for_completion=false"
# Shrink an over-sharded read-only index (block writes, move a copy of every shard to one node, then shrink)
curl -s -u elastic:<password> -X PUT "https://<host>:9200/<index>/_settings" -H 'Content-Type: application/json' -d '{ "index.blocks.write": true, "index.routing.allocation.require._name": "<node-name>" }'
curl -s -u elastic:<password> -X POST "https://<host>:9200/<index>/_shrink/<index>-shrunk" -H 'Content-Type: application/json' -d '{ "settings": { "index.number_of_shards": 1, "index.routing.allocation.require._name": null, "index.blocks.write": null } }'
# Delete old indices by pattern (requires explicit names when action.destructive_requires_name=true)
curl -s -u elastic:<password> -X DELETE "https://<host>:9200/<index-name>"
```

There is no `VACUUM` or statistics job: Lucene merges clean up deleted documents in the background, and query planning uses per-segment statistics automatically. Your maintenance is shard hygiene, lifecycle and upgrades.

### K.5 Health-check script

```bash
#!/usr/bin/env bash
# es-health.sh — exits non-zero when something needs attention. Usage: ES=https://<host>:9200 ES_AUTH=elastic:<password> ./es-health.sh
set -euo pipefail
ES="${ES:?set ES}"; AUTH="${ES_AUTH:?set ES_AUTH}"
c() { curl -sf -u "$AUTH" "$ES/$1"; }
rc=0
status=$(c "_cluster/health" | python3 -c 'import sys,json; print(json.load(sys.stdin)["status"])')
echo "cluster status: $status"; [ "$status" = "green" ] || rc=1
echo "--- unassigned shards";   c "_cat/shards?h=index,shard,prirep,state,unassigned.reason" | grep -v STARTED || true
echo "--- disk";                c "_cat/allocation?v&h=node,disk.percent,disk.avail&s=disk.percent:desc"
c "_cat/allocation?h=disk.percent" | awk '$1!="" && $1+0>=85 {exit 1}' || { echo "WARN: a node is at/over 85% disk"; rc=1; }
echo "--- heap";                c "_cat/nodes?v&h=name,heap.percent,cpu,load_1m&s=heap.percent:desc"
echo "--- rejections";          c "_cat/thread_pool/write,search?v&h=node_name,name,queue,rejected" | awk 'NR==1 || $4>0'
echo "--- pending tasks";       c "_cat/pending_tasks?v"
echo "--- read-only indices";   c "_all/_settings/index.blocks.read_only_allow_delete?flat_settings=true" | grep -o '"[^"]*":{"settings":{"index.blocks.read_only_allow_delete":"true"' && rc=1 || true
echo "--- ILM errors";          c "*/_ilm/explain?only_errors=true&filter_path=indices.*.step" || true
echo "--- SLM";                 c "_slm/stats?filter_path=total_snapshots_failed,policy_stats" || true
exit $rc
```

### K.6 Upgrades

| Path | Method | Notes |
|---|---|---|
| Patch / minor within 9.x (for example 9.5.x → 9.6.x) | Rolling upgrade | One node at a time; no downtime with replicas ≥ 1 |
| 8.x → 9.x | Rolling upgrade from the latest 8.19 patch ⚠️ VERIFY minimum source version for your target 9.x minor | Run the Upgrade Assistant first; reindex or delete 7.x-created indices; upgrade Kibana after Elasticsearch |
| OpenSearch 2.19 → 3.x | Rolling upgrade from 2.19 ⚠️ VERIFY; 3.x needs Java 21 and Lucene 10 | Check plugins for 3.x builds first |
| Elastic Cloud Hosted / ECK | Change the version in the console/API or the `spec.version`; the platform rolls nodes | ECK keeps the order (non-masters before masters) |
| Amazon OpenSearch Service | Console/API upgrade (blue/green); runs an upgrade eligibility check first | Take a manual snapshot before |

**Rolling upgrade steps (self-managed):**

```bash
# 1. Before you start: green cluster, recent snapshot, Upgrade Assistant clean, client libraries compatible
# 2. Stop replica allocation so a stopped node does not trigger shard copies
curl -s -u elastic:<password> -X PUT "https://<host>:9200/_cluster/settings" -H 'Content-Type: application/json' -d '{ "persistent": { "cluster.routing.allocation.enable": "primaries" } }'
# 3. Flush (speeds up recovery), then stop the node
curl -s -u elastic:<password> -X POST "https://<host>:9200/_flush"
sudo systemctl stop elasticsearch
# 4. Upgrade the package (and plugins: bin/elasticsearch-plugin remove/install), start it
sudo apt-get install elasticsearch=<version> && sudo systemctl start elasticsearch
curl -s -u elastic:<password> "https://<host>:9200/_cat/nodes?v&h=name,version"
# 5. Re-enable allocation and wait for green before the next node
curl -s -u elastic:<password> -X PUT "https://<host>:9200/_cluster/settings" -H 'Content-Type: application/json' -d '{ "persistent": { "cluster.routing.allocation.enable": null } }'
curl -s -u elastic:<password> "https://<host>:9200/_cluster/health?wait_for_status=green&timeout=30m"
# Order: data nodes tier by tier (frozen → cold → warm → hot), then coordinating/ingest, then master-eligible nodes last
```

> ⚠️ Danger: a mixed-version cluster can move shards only **from older to newer** nodes. Once a primary lives on an upgraded node, its replica cannot be allocated to a not-yet-upgraded node. Do not stop halfway through a rolling upgrade for long, and never roll back by downgrading nodes; restore from snapshot instead.

### K.7 Maintenance schedule

| Cadence | Tasks |
|---|---|
| Daily | `_cluster/health` and `_health_report`; unassigned shards; disk % per node; thread-pool rejections; breaker trips; SLM last success; ILM errors; review slow-log top queries. |
| Weekly | Shard counts per node vs limit; heap-after-GC trend; snapshot repository size growth; failed Kibana/alerting rules; certificate expiry (`_ssl/certificates`); deprecation log. |
| Monthly | Test restore (K.1); Waste Hunt (H.10); mapping/field-count review; force merge and shrink candidates; API-key and user audit (expired/unused keys); patch release review. |
| Quarterly | DR drill (lose a zone / restore in another region); minor upgrade; capacity forecast and right-sizing review (H.3); load test with Rally / OpenSearch Benchmark on the current version. |

**Official docs:** [Upgrade Elasticsearch](https://www.elastic.co/docs/deploy-manage/upgrade/deployment-or-cluster) · [Reindex API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex) · [Shrink API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-shrink) · [Force merge](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-forcemerge) · [Snapshot compatibility](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore) · [Terraform elasticstack provider](https://registry.terraform.io/providers/elastic/elasticstack/latest/docs) · [OpenSearch rolling upgrade](https://docs.opensearch.org/latest/install-and-configure/upgrade-opensearch/rolling-upgrade/) · [Amazon OpenSearch version upgrades](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/version-migration.html)

---

## L. Extensions, Plugins & Ecosystem

Plugins are installed per node with `bin/elasticsearch-plugin install <name>` (OpenSearch: `bin/opensearch-plugin install <name>`). The plugin version must match the server version **exactly**, so every upgrade means reinstalling plugins. Elastic Cloud Hosted offers only a curated list plus custom bundles. Amazon OpenSearch Service offers a fixed list plus "custom packages" (dictionaries, and custom plugins on newer versions ⚠️ VERIFY).

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| analysis-icu | Analysis plugin | Unicode normalisation, ICU tokenizer/collation for non-Latin languages | `elasticsearch-plugin install analysis-icu` | Same as Elasticsearch (AGPL / ELv2 / SSPL) | Every ES version (exact match) | Elastic |
| analysis-kuromoji / nori / smartcn / phonetic | Analysis plugins | Japanese, Korean, Chinese tokenizers; phonetic matching | `elasticsearch-plugin install <name>` | Same as Elasticsearch | Exact version match | Elastic (OpenSearch ships equivalents) |
| repository-s3 / gcs / azure | Snapshot repositories | Snapshots to object storage | **Built in** to the default distribution since 8.0 ⚠️ VERIFY; OpenSearch still installs `repository-s3` as a plugin | Same as server | ES 8.0+ built in | Elastic / OpenSearch project |
| mapper-size, mapper-murmur3 | Mapping plugins | `_size` field, murmur3 hashes for cardinality | `elasticsearch-plugin install <name>` | Same as server | Exact version match | Elastic |
| ECK (Elastic Cloud on Kubernetes) | Kubernetes operator | Deploy/upgrade/scale Elasticsearch, Kibana, Agent, Logstash on Kubernetes | Helm `elastic/eck-operator` or manifests | Elastic License (basic features free; enterprise features need a licence) | Kubernetes 1.2x+ ⚠️ VERIFY per ECK release | Elastic |
| OpenSearch Kubernetes Operator | Kubernetes operator | Same idea for OpenSearch | Helm `opensearch-operator` | Apache 2.0 | OpenSearch 1.x–3.x ⚠️ VERIFY | OpenSearch project |
| Official clients (Java, Python, JS, Go, .NET, PHP, Ruby, Rust) | Client libraries | Typed APIs, connection pooling, sniffing, retries | Package manager (`pip install elasticsearch`, …) | Apache 2.0 | Client major must match server major (9.x client → 9.x server; compatibility headers allow 8→9 during upgrade) | Elastic |
| opensearch-py / opensearch-java / opensearch-js… | Client libraries | OpenSearch clients (and AWS SigV4 auth) | Package manager | Apache 2.0 | OpenSearch 1.x–3.x | OpenSearch project |
| Kibana | UI | Discover, dashboards, Dev Tools, Stack Management, alerting, ML UI | Package / Docker / Cloud | AGPL / ELv2 / SSPL | Same version as ES | Elastic |
| OpenSearch Dashboards | UI | Kibana fork for OpenSearch | Package / Docker | Apache 2.0 | Same version as OpenSearch | OpenSearch project |
| Elastic Agent + Fleet | Ingest / shipper | One agent for logs, metrics, security; managed centrally | Package / Docker / K8s | Elastic License | Same major as ES | Elastic |
| Beats (Filebeat, Metricbeat, …) | Ingest / shipper | Lightweight shippers (older model; still supported) | Package | Elastic License / Apache 2.0 for OSS builds ⚠️ VERIFY | Same major as ES | Elastic |
| Logstash | Ingest / ETL | Pipelines with 200+ plugins; ES ↔ OpenSearch copies | Package / Docker | Elastic License / Apache 2.0 parts ⚠️ VERIFY | ES 8.x/9.x; OpenSearch via `logstash-output-opensearch` | Elastic (+ OpenSearch project for its output plugin) |
| Data Prepper | Ingest / ETL | OpenSearch-native pipelines (logs, traces, OTel) | Docker / package | Apache 2.0 | OpenSearch 1.x+ | OpenSearch project |
| Fluent Bit / Fluentd | Ingest / shipper | CNCF log shippers with ES and OpenSearch outputs | Package / Helm | Apache 2.0 | ES 7–9, OpenSearch | CNCF / Fluent community |
| Vector | Ingest / shipper | Rust-based observability pipeline | Package / Helm | MPL 2.0 | ES / OpenSearch sinks | Datadog (OSS project) |
| Elasticsearch-Hadoop / Spark connector | Big-data connector | Read/write ES from Spark, Hive (see `../elasticsearch.md`) | Maven `org.elasticsearch:elasticsearch-spark-30_2.12` ⚠️ VERIFY artifact for Spark 3.5/4 | Apache 2.0 | Same major as ES | Elastic |
| opensearch-hadoop | Big-data connector | Spark connector for OpenSearch | Maven | Apache 2.0 | OpenSearch 1.x–2.x ⚠️ VERIFY 3.x | OpenSearch project |
| Kafka Connect Elasticsearch sink | Streaming connector | Kafka topics → ES indices | Confluent Hub | Confluent Community License ⚠️ VERIFY | ES 7/8 ⚠️ VERIFY 9.x | Confluent |
| Rally | Benchmarking | Official load-testing tool with standard tracks | `pip install esrally` | Apache 2.0 | ES (and OpenSearch with limits) | Elastic |
| OpenSearch Benchmark | Benchmarking | Rally fork for OpenSearch | `pip install opensearch-benchmark` | Apache 2.0 | OpenSearch, ES 7.x | OpenSearch project |
| elasticsearch_exporter | Monitoring | Prometheus metrics | Docker / binary / Helm | Apache 2.0 | ES 5–9 ⚠️ VERIFY 9.x, OpenSearch partially | prometheus-community |
| elasticdump | Migration | Export/import indices, mappings to JSON | `npm install -g elasticdump` | Apache 2.0 | ES / OpenSearch | Community |
| Cerebro | Admin UI | Shard map and cluster admin web UI | Docker / zip | MIT | **Unmaintained** (no release in years) ⚠️ VERIFY; may break on 8.x+ security | Community (archived/stale) |
| elasticsearch-head | Admin UI | Old browser UI | Chrome extension | Apache 2.0 | **Archived / unmaintained**; do not use with 8.x+ | Community |
| Curator | Index management | Scheduled delete/rollover/snapshot | `pip install elasticsearch-curator` | Apache 2.0 | **Superseded by ILM / data stream lifecycle**; latest 8.x only ⚠️ VERIFY | Elastic (maintenance mode) |
| Terraform `elastic/elasticstack` / `elastic/ec` | IaC | Manage templates, ILM, roles, Cloud deployments as code | Terraform registry | MPL 2.0 / Apache 2.0 | ES 7.x–9.x; Elastic Cloud | Elastic |
| OpenSearch ML Commons, k-NN, Neural Search, SQL/PPL, Security Analytics, Anomaly Detection | Bundled OpenSearch plugins | Vector search, ML models, SQL, SIEM, AD | Bundled in the full distribution | Apache 2.0 | Same version as OpenSearch | OpenSearch project |

> ⚠️ Danger: a node with a plugin missing or at the wrong version will not start. In a rolling upgrade, install the new plugin version **before** starting the upgraded node, and keep the plugin list identical on every node.

**Official docs:** [Elasticsearch plugins](https://www.elastic.co/docs/reference/elasticsearch/plugins) · [ECK](https://www.elastic.co/docs/deploy-manage/deploy/cloud-on-k8s) · [Elasticsearch clients](https://www.elastic.co/docs/reference/elasticsearch-clients) · [Rally](https://esrally.readthedocs.io/) · [OpenSearch plugins](https://docs.opensearch.org/latest/install-and-configure/plugins/) · [OpenSearch Kubernetes Operator](https://github.com/opensearch-project/opensearch-k8s-operator) · [Data Prepper](https://docs.opensearch.org/latest/data-prepper/) · [Amazon OpenSearch Service plugins](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/supported-plugins.html)

---

## M. Workload Profiles (Production-Ready Configurations)

> These are **starting points to validate with load testing** (Rally / OpenSearch Benchmark with your own documents and queries), not optimal values. Elasticsearch auto-sizes heap (since 7.11) and thread pools from the node's RAM and CPU, so most profiles change **topology, shard layout and index settings**, not dozens of knobs. Settings shown in `elasticsearch.yml` are static (restart); index settings are dynamic and best placed in an index template.

Common rules in every profile: heap at most 50% of RAM and below the compressed-oops threshold (about 26–31 GB) ⚠️ VERIFY exact cutoff per JVM; leave the rest for the OS file-system cache; SSD/NVMe for hot data; `bootstrap.memory_lock: true` or swap off; `vm.max_map_count=1048576` ⚠️ VERIFY current recommended value (older docs say 262144).

### M.1 Local development

**Assumptions:** laptop, 2–4 vCPU and 2–4 GB for Docker, local SSD, under 5 GB data, 1–5 clients.

```yaml
# docker-compose.yml (single node; security on, self-signed TLS created at first start)
services:
  es:
    image: docker.elastic.co/elasticsearch/elasticsearch:9.6.0
    environment:
      - discovery.type=single-node
      - ES_JAVA_OPTS=-Xms1g -Xmx1g
      - ELASTIC_PASSWORD=<password>
      - xpack.security.http.ssl.enabled=false   # dev only: plain HTTP on localhost
      - xpack.ml.enabled=false                   # save memory if you do not need ML
    ports: ["127.0.0.1:9200:9200"]
    mem_limit: 2g
    volumes: ["esdata:/usr/share/elasticsearch/data"]
volumes: { esdata: {} }
```

```json
// index template defaults for dev
{ "index.number_of_shards": 1, "index.number_of_replicas": 0, "index.refresh_interval": "1s" }
```

- **Why:** single node, replicas 0 (a replica can never be placed on the same node, so replicas 1 would keep the cluster yellow forever).
- **Trade-offs:** no HA, plain HTTP. Never copy `discovery.type=single-node` or `ssl.enabled=false` to anything shared. OpenSearch: image `opensearchproject/opensearch:3.10.1`, set `OPENSEARCH_INITIAL_ADMIN_PASSWORD`, or `DISABLE_SECURITY_PLUGIN=true` for local-only use.

### M.2 Small production

**Assumptions:** 3 nodes, each 4 vCPU / 16 GB RAM / 500 GB SSD; all nodes master-eligible and data; 50–300 GB primary data; 20–100 concurrent searches; 1–5k docs/s.

```yaml
# elasticsearch.yml (each node)
cluster.name: prod-search
node.name: es-1
node.roles: [ master, data, ingest ]
network.host: _site_
discovery.seed_hosts: [ "es-1", "es-2", "es-3" ]
cluster.initial_master_nodes: [ "es-1", "es-2", "es-3" ]   # first start only, then remove
path.data: /var/lib/elasticsearch
bootstrap.memory_lock: true
xpack.security.enabled: true
xpack.security.transport.ssl.enabled: true
xpack.security.http.ssl.enabled: true
action.destructive_requires_name: true
cluster.routing.allocation.awareness.attributes: zone
node.attr.zone: zone-a
```

```text
# jvm.options.d/heap.options
-Xms8g
-Xmx8g
```

```json
// index template
{ "index.number_of_shards": 1, "index.number_of_replicas": 1, "index.refresh_interval": "1s",
  "index.codec": "default", "index.mapping.total_fields.limit": 1000 }
```

- **Changed vs M.1:** three master-eligible nodes (quorum survives one loss), replicas 1, TLS on, zone awareness, destructive-name guard, explicit 8 GB heap (50% of 16 GB; auto-sizing would pick similar).
- **Why:** smallest layout that tolerates a node loss without data loss or a red cluster.
- **Trade-offs:** masters share the data nodes' heap and CPU, so a heavy query or GC pause can slow cluster-state updates. Acceptable below roughly 10 nodes and a few thousand shards. Managed equivalent: an Elastic Cloud Hosted deployment with 2–3 zones, or Amazon OpenSearch with 3 AZs plus 3 dedicated master nodes.

### M.3 Medium production

**Assumptions:** 3 dedicated masters (2 vCPU / 4–8 GB); 6 hot data nodes (16 vCPU / 64 GB / 2 TB NVMe); optional 2 coordinating nodes; 2–10 TB primary data; 200–1000 concurrent searches; 20–50k docs/s.

```yaml
# master nodes
node.roles: [ master ]
# hot data nodes
node.roles: [ data_hot, data_content, ingest ]
# coordinating-only nodes (empty roles list)
node.roles: [ ]
# all nodes
cluster.routing.allocation.awareness.attributes: zone
cluster.routing.allocation.awareness.force.zone.values: [ "zone-a", "zone-b", "zone-c" ]
indices.memory.index_buffer_size: 10%
search.max_buckets: 65536
indices.breaker.total.use_real_memory: true
```

```text
# hot data nodes: jvm.options.d/heap.options
-Xms30g
-Xmx30g
```

```json
// index template for a 300 GB/day log or event stream: data stream + ILM rollover at 50 GB per primary
{ "index.number_of_shards": 3, "index.number_of_replicas": 1,
  "index.lifecycle.name": "events-hot-warm-delete",
  "index.routing.allocation.total_shards_per_node": 2 }
```

- **Changed vs M.2:** dedicated masters (stable cluster state), separate hot data role, forced zone awareness (replicas never pile up in a surviving zone after a zone loss), coordinating nodes to absorb heavy aggregation reduce phases, a heap just under the compressed-oops limit, and `total_shards_per_node` to spread a hot index.
- **Why:** removes the noisy-neighbour effect of masters on data nodes and lets you scale data nodes alone.
- **Trade-offs:** more nodes to patch. Forced awareness keeps the cluster yellow (not overloaded) when a zone is lost. Measure whether coordinating nodes help; they often add a hop without benefit for simple queries.

### M.4 High-throughput (hot/warm/cold tiers)

**Assumptions:** 3 masters; 9+ hot nodes (32 vCPU / 64 GB / NVMe); 6 warm nodes (8 vCPU / 64 GB / large HDD or cheaper SSD); a frozen tier on object storage; 50–500 TB total; 100k+ docs/s ingest.

```yaml
# hot
node.roles: [ data_hot, data_content, ingest ]
# warm
node.roles: [ data_warm ]
# cold / frozen (frozen uses a local cache in front of searchable snapshots)
node.roles: [ data_frozen ]
xpack.searchable.snapshot.shared_cache.size: 90%      # frozen nodes only
cluster.routing.allocation.cluster_concurrent_rebalance: 4
indices.recovery.max_bytes_per_sec: 200mb
```

```json
// ILM policy (abridged)
{ "policy": { "phases": {
  "hot":    { "actions": { "rollover": { "max_primary_shard_size": "50gb", "max_age": "1d" } } },
  "warm":   { "min_age": "2d",  "actions": { "forcemerge": { "max_num_segments": 1 }, "shrink": { "number_of_shards": 1 } } },
  "frozen": { "min_age": "14d", "actions": { "searchable_snapshot": { "snapshot_repository": "s3-archive" } } },
  "delete": { "min_age": "365d", "actions": { "delete": {} } } } } }
```

```json
// index template for the logs data stream
{ "index.mode": "logsdb", "index.number_of_shards": 6, "index.number_of_replicas": 1,
  "index.refresh_interval": "30s", "index.translog.durability": "async", "index.translog.sync_interval": "5s" }
```

- **Changed vs M.3:** data tiers with ILM, frozen tier through searchable snapshots, logsdb index mode (smaller storage), 30 s refresh and async translog for indexing throughput, faster recovery throttles.
- **Why:** most of the data is old and rarely queried; keeping it on hot NVMe is the biggest waste (see H.8).
- **Trade-offs:** `translog.durability: async` can lose up to `sync_interval` of acknowledged writes if a node crashes; use only when the source can replay (Kafka, files). Frozen-tier searches are slower (seconds). Searchable snapshots and logsdb synthetic `_source` are **Native (paid edition / license)** (Enterprise) ⚠️ VERIFY; OpenSearch alternatives are UltraWarm/cold storage (Amazon, Managed-service only) or remote-backed storage and searchable snapshots (Native in OpenSearch).

### M.5 Read-heavy (search / e-commerce)

**Assumptions:** catalogue of 10–100 M docs (50–500 GB), 2k–20k searches/s, p99 under 100 ms, a few hundred updates/s; 6–12 data nodes (16 vCPU / 64 GB / NVMe).

```json
// index settings
{ "index.number_of_shards": 3, "index.number_of_replicas": 3,
  "index.refresh_interval": "5s",
  "index.queries.cache.enabled": true,
  "index.requests.cache.enable": true,
  "index.search.idle.after": "30s",
  "index.sort.field": ["popularity"], "index.sort.order": ["desc"] }
```

```yaml
# elasticsearch.yml
indices.queries.cache.size: 15%
indices.requests.cache.size: 2%
thread_pool.search.queue_size: 1000
```

- **Changed vs M.3:** more replicas (each replica adds search capacity, not write capacity), small shard count (fewer shards per query = less fan-out), index sorting for early termination on the main sort, larger query cache, keyword `filter` clauses instead of `must` so results are cacheable.
- **Why:** search throughput scales with copies; latency scales with shard size and fan-out.
- **Trade-offs:** every write is applied on 4 copies; reindexing the catalogue takes longer. Bigger caches take heap from other uses. Use `preference=<session-id>` for consistent paging, and blue/green reindex + alias swap for mapping changes.

### M.6 Write-heavy (logs, metrics, events)

**Assumptions:** 200k–1M docs/s, append-only, queries mostly on the last 24 h; hot nodes 32 vCPU / 64 GB / local NVMe; bulk requests from Elastic Agent, Logstash or Kafka consumers.

```json
// index template for time-series metrics (TSDS)
{ "index.mode": "time_series", "index.routing_path": ["host.name", "metric.name"],
  "index.number_of_shards": 8, "index.number_of_replicas": 1,
  "index.refresh_interval": "30s",
  "index.codec": "best_compression",
  "index.translog.flush_threshold_size": "2gb",
  "index.merge.scheduler.max_thread_count": 4 }
```

```yaml
# elasticsearch.yml (hot nodes)
indices.memory.index_buffer_size: 20%
indexing_pressure.memory.limit: 15%
thread_pool.write.queue_size: 10000
```

Client side: bulk requests of about 5–15 MB, several concurrent bulk workers per node, retry 429s with exponential back-off, auto-generated `_id` (no version lookup on write).

- **Changed vs M.5:** fewer replicas, more primaries to spread writes, long refresh, bigger index buffer and indexing pressure limit, TSDS mode (dimension-based routing, compressed doc values; `best_compression` mostly affects stored fields).
- **Why:** writes cost refresh, merge and replication work; reducing refresh frequency and avoiding `_id` lookups gives the most throughput.
- **Trade-offs:** data becomes searchable up to 30 s later. Queues of 10000 hide overload rather than fix it; watch `rejected` and indexing pressure (J.2). For the initial bulk load only: `number_of_replicas: 0` and `refresh_interval: -1`, then restore both.

### M.7 Analytics (aggregations / dashboards)

**Assumptions:** 1–20 TB, dashboards with date histograms, terms and percentiles over weeks of data; 20–200 concurrent dashboard users; data nodes 16–32 vCPU / 64–128 GB RAM (heap 30 GB, the rest for page cache).

```json
// index template
{ "index.number_of_shards": 4, "index.number_of_replicas": 1,
  "index.refresh_interval": "30s",
  "index.requests.cache.enable": true,
  "index.sort.field": ["@timestamp"], "index.sort.order": ["desc"] }
```

```yaml
# elasticsearch.yml
search.max_buckets: 65536
indices.requests.cache.size: 5%
indices.breaker.request.limit: 60%
search.default_search_timeout: 60s
```

- **Changed vs M.6:** larger request cache (it caches `size: 0` aggregation results per shard until the next refresh), long refresh so cache entries live longer, index sort on time, guard rails on buckets and timeouts. Pre-aggregate with **transforms** or **downsampling** (TSDS) so long-range dashboards read hourly or daily rollups.
- **Why:** dashboards re-run the same aggregations; caching plus rollups beat raw horsepower.
- **Trade-offs:** Elasticsearch is not a columnar warehouse: joins are absent, high-cardinality `terms` aggregations are approximate and costly, and wide scans over months are slower and costlier than in ClickHouse, BigQuery or Snowflake. Use ES|QL for ad hoc work, and move heavy BI to a warehouse fed from the same source. OpenSearch: same settings; Amazon OpenSearch adds direct query on S3 via OpenSearch Integrations ⚠️ VERIFY name.

**Official docs:** [Size your shards](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/size-shards) · [Tune for indexing speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed) · [Tune for search speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/search-speed) · [Data tiers](https://www.elastic.co/docs/manage-data/lifecycle/data-tiers) · [TSDS](https://www.elastic.co/docs/manage-data/data-store/data-streams/time-series-data-stream-tsds) · [logsdb](https://www.elastic.co/docs/manage-data/data-store/data-streams/logs-data-stream) · [Heap size](https://www.elastic.co/docs/reference/elasticsearch/jvm-settings) · [OpenSearch tuning](https://docs.opensearch.org/latest/tuning-your-cluster/) · [Amazon OpenSearch sizing](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/sizing-domains.html)

---

## N. Troubleshooting & Anti-Patterns

Commands below assume `ES=https://<host>:9200` and `-u elastic:<password>` (omitted for brevity). OpenSearch uses the same core APIs.

### N.1 Connection exhaustion

- **Symptom:** clients time out connecting; `Connection refused` / `too many open files`; HTTP 429 or 503 from a load balancer.
- **Diagnose:** `curl "$ES/_nodes/stats/http?filter_path=nodes.*.name,nodes.*.http"` (`current_open`, `total_opened`); `curl "$ES/_nodes/stats/process?filter_path=nodes.*.process.open_file_descriptors,nodes.*.process.max_file_descriptors"`; `ss -s` on the node.
- **Root causes:** a new client (and connection pool) per request; serverless functions opening connections per invocation; file-descriptor limit below 65535; a proxy not reusing keep-alive connections.
- **Fix:** one long-lived client per process; raise `ulimit -n` / `LimitNOFILE=65535`; enable HTTP keep-alive in the proxy; route through coordinating nodes or the cloud endpoint.
- **Prevent:** alert on `current_open` trend and file descriptors > 80%; follow D (pooling) for every service.

### N.2 High CPU

- **Symptom:** `cpu` near 100% in `_cat/nodes`; search latency up; search queue growing.
- **Diagnose:** `curl "$ES/_nodes/hot_threads?threads=5"`; `curl "$ES/_tasks?actions=*search*&detailed=true"`; slow logs; `_cat/thread_pool/search,write?v`.
- **Root causes:** leading-wildcard / regexp queries; scripts in queries or sorting; huge `terms` aggregations; merges after a massive bulk; one hot shard (skewed routing).
- **Fix:** cancel runaway tasks (`POST _tasks/<id>/_cancel`); replace `*foo` with an `ngram`/`wildcard` field type; move scripts to ingest time (runtime field → indexed field); spread hot shards with `total_shards_per_node`.
- **Prevent:** `search.allow_expensive_queries: false` where possible; query reviews; load tests before releases.

### N.3 High memory (heap pressure)

- **Symptom:** `heap.percent` > 85% for long periods; `CircuitBreakingException` (`[parent] Data too large`); long GC pauses; nodes leaving the cluster.
- **Diagnose:** `curl "$ES/_nodes/stats/breaker,jvm?pretty"`; `curl "$ES/_cat/fielddata?v"`; `curl "$ES/_nodes/stats/indices/segments?pretty"`; GC log lines `[gc][...] overhead`.
- **Root causes:** too many shards per node; `fielddata: true` on `text` fields; very large `size` / deep pagination; huge aggregations; oversized bulk requests; heap bigger than about 31 GB (lost compressed oops).
- **Fix:** reduce shard count (shrink, merge daily indices into rollover); remove fielddata and aggregate on `keyword`; use `search_after` + PIT instead of `from`; cap bulk size to 5–15 MB; fix heap at ≤ 50% RAM and below the oops threshold.
- **Prevent:** keep heap-after-GC < 70%; alert on breaker `tripped`; templates that forbid `fielddata`.

### N.4 Disk saturation

- **Symptom:** shards not allocated (`low disk watermark exceeded`); shards moving off a node (high watermark); `index read-only / allow delete (api)` errors (flood stage); I/O wait high.
- **Diagnose:** `curl "$ES/_cat/allocation?v"`; `curl "$ES/_cat/indices?v&s=store.size:desc&h=index,pri,rep,docs.count,store.size" | head -20`; `iostat -x 5`.
- **Root causes:** no ILM delete phase; replicas on too-small disks; force merge needing temporary extra space; snapshots stored on local disk; merges on network-attached disks with low IOPS.
- **Fix:** delete or snapshot-and-delete old indices; add nodes or disk; move old data to warm/frozen; after freeing space the flood-stage block is **removed automatically** (since 7.4), or clear it with `PUT _all/_settings {"index.blocks.read_only_allow_delete": null}`.
- **Prevent:** ILM with delete phase; alert at 75% (before the 85% watermark); local NVMe for hot data; capacity forecast (H.3).

### N.5 Slow queries

- **Symptom:** p95/p99 search latency up; dashboards time out.
- **Diagnose:** slow logs (J.4); `"profile": true` in the search body (or Kibana Search Profiler); `GET <index>/_search?explain=true` for scoring; `_cat/shards` to check shard sizes.
- **Root causes:** query in `must` that should be `filter` (no caching, scoring wasted); `from`+`size` deep paging; `nested`/`has_child` joins over many docs; querying `*` across hundreds of indices; shards > 50 GB or thousands of tiny shards.
- **Fix:** move non-scoring clauses into `filter`; `search_after` + PIT; denormalise instead of `nested` where possible; target data streams/aliases with date filters; resize shards; enable `index.sort` for the main sort.
- **Prevent:** query review checklist (F); slow-log alerts; Rally tracks in CI for critical queries.

### N.6 Lock contention (version conflicts)

Elasticsearch has no row locks; the equivalent is **optimistic concurrency** failures and mapping-update contention on the master.
- **Symptom:** `version_conflict_engine_exception` (HTTP 409); `update_by_query` with many conflicts; `_cat/pending_tasks` full of `put-mapping`.
- **Diagnose:** count 409s in client logs; `curl "$ES/_cat/pending_tasks?v"`; `curl "$ES/_tasks?actions=*byquery*&detailed=true"`.
- **Root causes:** many writers updating the same document (counters); `update_by_query` running while ingest updates the same docs; dynamic mapping adding fields on every bulk.
- **Fix:** use `if_seq_no`/`if_primary_term` with retry, or `retry_on_conflict` for updates; aggregate counters upstream; `conflicts=proceed` for `update_by_query`; define mappings up front (`dynamic: strict` or `false`).
- **Prevent:** append-only event modelling; explicit mappings in templates.

### N.7 Replication lag

- **Symptom:** CCR follower indices behind the leader; replicas slow to recover after a restart; yellow for a long time.
- **Diagnose:** `curl "$ES/_ccr/stats?pretty"` (Elasticsearch) or `curl "$ES/_plugins/_replication/<index>/_status"` (OpenSearch); `curl "$ES/_cat/recovery?v&active_only=true"`.
- **Root causes:** cross-region bandwidth limits; follower cluster under-sized; `indices.recovery.max_bytes_per_sec` too low (40 MB/s default); leader soft-deletes retention expired (follower must re-bootstrap).
- **Fix:** size the follower like the leader; raise recovery throttle temporarily; tune CCR `max_read_request_size`/`max_outstanding_read_requests`; re-create followers that fell outside retention.
- **Prevent:** alert on CCR lag and failed read tasks; keep `index.soft_deletes.retention_lease.period` (default 12 h) longer than expected outages.

### N.8 Cache misses

- **Symptom:** low query/request cache hit ratio; dashboards slow on every refresh; heavy disk reads.
- **Diagnose:** `curl "$ES/_nodes/stats/indices/query_cache,request_cache?pretty"` (`hit_count`, `miss_count`, `evictions`); `free -g` and `vmstat` for page-cache pressure.
- **Root causes:** `now` in date ranges (uncacheable; round with `now/m`); refresh every 1 s invalidating request cache; heap too large leaving no RAM for page cache; data set far bigger than RAM on hot nodes.
- **Fix:** round dates (`"gte": "now-1h/m"`); raise `refresh_interval` on dashboard indices; keep heap at ≤ 50% RAM; add RAM or nodes for the hot working set.
- **Prevent:** dashboard query conventions; watch the hit ratio after each release.

### N.9 Connection leaks

- **Symptom:** open HTTP connections climb steadily until restart; client-side `Max connections reached`.
- **Diagnose:** `_nodes/stats/http` `current_open` trend; client pool metrics; `ss -tanp | grep 9200 | wc -l` on app hosts.
- **Root causes:** scroll contexts never cleared; PITs never closed; client objects created per request and not closed; streaming responses not consumed.
- **Fix:** close clients on shutdown; `DELETE _search/scroll` and `DELETE _pit` after use; prefer PIT with a short `keep_alive`.
- **Prevent:** check `curl "$ES/_nodes/stats/indices/search?filter_path=nodes.*.indices.search.open_contexts"` daily; code review for client lifecycle.

### N.10 Excessive indexing (too many fields / indexed everything)

- **Symptom:** high indexing CPU and disk use; large indices for little data; slow merges.
- **Diagnose:** `curl "$ES/<index>/_mapping" | python3 -c 'import sys,json; print(len(json.dumps(json.load(sys.stdin))))'`; `POST <index>/_disk_usage?run_expensive_tasks=true` (per-field storage); `GET <index>/_field_usage_stats`.
- **Root causes:** dynamic mapping indexing every field as `text` + `keyword` multi-field; `_source` and doc values on fields never used; storing large blobs.
- **Fix:** explicit mappings; `index: false` / `doc_values: false` on fields you only display or only filter; `dynamic: false` for payload objects; `flattened` for arbitrary key/value data; logsdb/synthetic `_source` where licensed.
- **Prevent:** a mapping review gate for new data sources; templates with `dynamic_templates` that map strings to `keyword` only.

### N.11 Poor partitioning (shard and index layout)

- **Symptom:** a few nodes hot and others idle; uneven shard sizes; one index per customer or per day with thousands of tiny shards.
- **Diagnose:** `curl "$ES/_cat/shards?v&s=store:desc" | head`; `curl "$ES/_cat/allocation?v"`; `curl "$ES/_cat/indices?v&s=pri.store.size"` for tiny indices.
- **Root causes:** fixed daily indices with variable volume; custom `_routing` on a skewed key; one index per tenant; shard count picked once and never revisited.
- **Fix:** data streams + rollover by `max_primary_shard_size: 50gb`; group small tenants into shared indices with a tenant field (and DLS or filtered aliases); `index.routing_partition_size` for skewed routing; shrink/merge small indices.
- **Prevent:** target 10–50 GB per shard; review shard count quarterly.

### N.12 Unnecessary background jobs

- **Symptom:** CPU or I/O busy with no user traffic; master busy; repeated snapshot or ML job load.
- **Diagnose:** `curl "$ES/_tasks?detailed=true&pretty"`; `GET _ml/anomaly_detectors/_stats`; `GET _transform/_stats`; `GET _watcher/stats`; `GET _slm/policy`.
- **Root causes:** ML jobs and transforms left running from experiments; watchers polling every few seconds; SLM every 15 minutes with long retention; force merge scheduled on hot indices; legacy Curator cron jobs duplicating ILM.
- **Fix:** stop/delete unused ML jobs, transforms, watchers and Kibana alert rules; relax SLM schedules to match RPO; remove Curator once ILM covers it.
- **Prevent:** owners and expiry labels on jobs; monthly Waste Hunt (H.10).

### N.13 Red cluster / unassigned shards (Elasticsearch-specific)

- **Symptom:** `status: red` (a primary is missing; searches return partial results and writes to that shard fail) or yellow (replicas missing).
- **Diagnose:** `curl "$ES/_cluster/allocation/explain?pretty"` (or with body `{"index":"<idx>","shard":0,"primary":true}`); `curl "$ES/_cat/shards?v&h=index,shard,prirep,state,unassigned.reason" | grep UNASSIGNED`; `curl "$ES/_health_report/shards_availability?pretty"`.
- **Root causes:** node lost with no replica; disk watermark reached; allocation filters/awareness that cannot be satisfied; `index.routing.allocation.total_shards_per_node` too low; corrupted shard; max retries (5) reached after failures.
- **Fix:** bring the node back if possible; free disk; correct filters; after fixing the cause run `POST _cluster/reroute?retry_failed=true`. As a last resort, restore the index from a snapshot.
- **Prevent:** replicas ≥ 1 on all production indices; zone awareness; disk alerts; tested snapshots.

> ⚠️ Danger: `POST _cluster/reroute` with `allocate_empty_primary` or `allocate_stale_primary` (`accept_data_loss: true`) **permanently drops data** in that shard. Restore from a snapshot first if you have one.

### N.14 Mapping explosion

- **Symptom:** `Limit of total fields [1000] has been exceeded`; cluster-state updates slow; master CPU high; heap grows on all nodes.
- **Diagnose:** `curl "$ES/<index>/_mapping?pretty" | grep -c '"type"'`; `_cat/pending_tasks` with many `put-mapping`; `curl "$ES/_cluster/stats?filter_path=indices.mappings"`.
- **Root causes:** dynamic mapping on user-controlled keys (IDs, timestamps or URLs as field names); one JSON blob per log line with arbitrary keys.
- **Fix:** `dynamic: false` or `"runtime"` for the offending object; `flattened` type; `index.mapping.total_fields.ignore_dynamic_beyond_limit: true` (8.15+ ⚠️ VERIFY) to drop extra fields instead of failing; reindex into a clean mapping.
- **Prevent:** do not raise `total_fields.limit` as a "fix"; schema review per data source; `dynamic: strict` on business indices.

### N.15 Flood-stage read-only indices

- **Symptom:** writes fail with `cluster_block_exception ... index read-only / allow delete (api)` / `TOO_MANY_REQUESTS/12`.
- **Diagnose:** `curl "$ES/_cat/allocation?v"` (a node ≥ 95%); `curl "$ES/_all/_settings/index.blocks*?flat_settings=true"`.
- **Root causes:** disk filled past `cluster.routing.allocation.disk.watermark.flood_stage`; often a burst of ingest or a force merge.
- **Fix:** free space (delete old indices, add disk/nodes, reduce replicas on old data temporarily); the block lifts automatically once usage falls below the high watermark.
- **Prevent:** alert at 75–80%; ILM delete; never raise watermarks to 99% as a fix.

> ⚠️ Danger: raising `flood_stage` to 99% or disabling the disk threshold (`cluster.routing.allocation.disk.threshold_enabled: false`) lets a node fill to 100%, which can corrupt shards and stop the node. Fix the space problem instead.

### N.16 Oversharding

- **Symptom:** thousands of shards per node; slow cluster-state updates; high heap with little data; `this action would add [x] shards, but this cluster currently has [y]/[1000] maximum normal shards open`.
- **Diagnose:** `curl "$ES/_cluster/health?filter_path=active_shards,active_primary_shards"`; `curl "$ES/_cat/indices?v&s=pri.store.size&h=index,pri,rep,pri.store.size" | head -30`.
- **Root causes:** daily indices × 5 primaries × small volume; one index per tenant; default of older versions (5 primaries before 7.0).
- **Fix:** move to data streams with size-based rollover; shrink small indices to 1 primary; reindex daily indices into monthly; delete empty indices.
- **Prevent:** keep shards 10–50 GB; never raise `cluster.max_shards_per_node` without reducing shards later.

### N.17 GC pressure and long pauses

- **Symptom:** `[gc][old][...] duration [10s]` in logs; nodes drop out (`node-left ... followers check retry count exceeded`); latency spikes every few minutes.
- **Diagnose:** `curl "$ES/_nodes/stats/jvm?pretty"` (old-gen collection time); GC logs under `logs/gc.log`; heap-after-GC floor in monitoring.
- **Root causes:** heap too small for the shard count; swap enabled; heap > 31 GB; big aggregations or fielddata; custom JVM flags copied from old blogs (CMS, huge young gen).
- **Fix:** use the bundled JDK and default G1GC settings; disable swap / `bootstrap.memory_lock: true`; reduce shards and fielddata; add nodes instead of bigger heaps.
- **Prevent:** do not edit `jvm.options` beyond heap size; alert on GC time per minute.

**Official docs:** [Troubleshoot Elasticsearch](https://www.elastic.co/docs/troubleshoot/elasticsearch) · [Cluster allocation explain](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-allocation-explain) · [Fix watermark errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/fix-watermark-errors) · [Mapping explosion](https://www.elastic.co/docs/troubleshoot/elasticsearch/mapping-explosion) · [High CPU](https://www.elastic.co/docs/troubleshoot/elasticsearch/high-cpu-usage) · [High JVM memory pressure](https://www.elastic.co/docs/troubleshoot/elasticsearch/high-jvm-memory-pressure) · [Circuit breaker errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/circuit-breaker-errors) · [OpenSearch troubleshooting](https://docs.opensearch.org/latest/troubleshoot/index/) · [Amazon OpenSearch troubleshooting](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/handling-errors.html)

---

## O. Quick Reference & Checklists

For day-to-day query syntax (CRUD, Query DSL, aggregations, ES|QL, SQL API, templates, data streams), use the companion command file [`../elasticsearch.md`](../elasticsearch.md). This section covers admin work only.

### O.1 Essential admin commands

```bash
ES="https://<host>:9200"; A="-u elastic:<password>"; J="-H Content-Type:application/json"
curl -s $A "$ES/"                                                   # version, cluster name, build
curl -s $A "$ES/_cluster/health?pretty"                             # status
curl -s $A "$ES/_health_report?pretty"                              # diagnosis (ES 8.7+)
curl -s $A "$ES/_cat/nodes?v&h=name,node.role,master,heap.percent,cpu,disk.used_percent"
curl -s $A "$ES/_cat/indices?v&s=store.size:desc&h=index,health,pri,rep,docs.count,store.size" | head -20
curl -s $A "$ES/_cat/shards?v&s=store:desc" | head -20
curl -s $A "$ES/_cluster/allocation/explain?pretty"                 # why unassigned
curl -s $A "$ES/_cluster/settings?include_defaults=true&flat_settings=true" | python3 -m json.tool | grep watermark
curl -s $A -X PUT "$ES/_cluster/settings" $J -d '{"persistent":{"cluster.routing.allocation.enable":"primaries"}}'   # before node restart
curl -s $A -X PUT "$ES/_cluster/settings" $J -d '{"persistent":{"cluster.routing.allocation.enable":null}}'         # after
curl -s $A -X POST "$ES/_cluster/reroute?retry_failed=true"         # retry failed allocations
curl -s $A -X PUT "$ES/<index>/_settings" $J -d '{"index":{"refresh_interval":"30s","number_of_replicas":1}}'
curl -s $A -X POST "$ES/<data-stream>/_rollover"
curl -s $A "$ES/<index>/_ilm/explain?pretty"
curl -s $A -X PUT "$ES/_snapshot/<repo>/snap-$(date +%F)?wait_for_completion=false"
curl -s $A "$ES/_snapshot/<repo>/_all?verbose=false"
curl -s $A -X POST "$ES/_tasks/<task_id>/_cancel"
curl -s $A "$ES/_license"                                           # tier and expiry
curl -s $A "$ES/_security/_authenticate?pretty"                     # who am I
curl -s $A "$ES/_migration/deprecations?pretty"                     # before an upgrade
# OpenSearch equivalents differ for: _plugins/_ism/explain/<index>, _plugins/_security/api/..., _plugins/_replication/...
```

### O.2 Top 20 parameters

| # | Parameter | Default | Scope |
|---|---|---|---|
| 1 | `-Xms` / `-Xmx` (heap, `jvm.options.d/*.options`) | Auto-sized from RAM and roles (7.11+) | Node, static |
| 2 | `node.roles` | All roles | Node, static |
| 3 | `discovery.seed_hosts` / `cluster.initial_master_nodes` | Localhost / unset | Node, static |
| 4 | `bootstrap.memory_lock` | `false` | Node, static |
| 5 | `cluster.routing.allocation.disk.watermark.low` / `.high` / `.flood_stage` | `85%` / `90%` / `95%` | Cluster, dynamic |
| 6 | `cluster.max_shards_per_node` | `1000` (non-frozen) | Cluster, dynamic |
| 7 | `cluster.routing.allocation.awareness.attributes` | Unset | Cluster, dynamic |
| 8 | `cluster.routing.allocation.enable` | `all` | Cluster, dynamic |
| 9 | `index.number_of_shards` | `1` | Index, static (set at creation) |
| 10 | `index.number_of_replicas` | `1` | Index, dynamic |
| 11 | `index.refresh_interval` | `1s` (skipped on search-idle shards) | Index, dynamic |
| 12 | `index.translog.durability` | `request` | Index, dynamic |
| 13 | `index.codec` | `default` (LZ4; `best_compression` uses DEFLATE/zstd ⚠️ VERIFY per version) | Index, static |
| 14 | `index.mapping.total_fields.limit` | `1000` | Index, dynamic |
| 15 | `indices.memory.index_buffer_size` | `10%` of heap | Node, static |
| 16 | `indices.queries.cache.size` | `10%` of heap | Node, static |
| 17 | `indices.requests.cache.size` | `1%` of heap | Node, static |
| 18 | `indices.breaker.total.limit` | `95%` of heap (real memory) | Cluster, dynamic |
| 19 | `search.max_buckets` | `65536` | Cluster, dynamic |
| 20 | `action.destructive_requires_name` | `true` (8.0+) | Cluster, dynamic |

### O.3 Performance tuning checklist

- [ ] Heap ≤ 50% of RAM and below the compressed-oops threshold; the rest left for the page cache
- [ ] Swap off or `bootstrap.memory_lock: true`; `vm.max_map_count` set; file descriptors ≥ 65535
- [ ] Local SSD/NVMe for hot data; no NFS for data paths
- [ ] Shards 10–50 GB and under 200M docs; shard count per node well below the limit
- [ ] Explicit mappings; `keyword` for filters and aggregations; no fielddata on `text`
- [ ] Non-scoring clauses in `filter`; `search_after` + PIT instead of deep `from`
- [ ] Bulk requests of about 5–15 MB with several workers; 429s retried with back-off
- [ ] `refresh_interval` raised (30 s or more) on write-heavy indices; replicas 0 and refresh -1 during initial loads only
- [ ] Index sorting on the dominant sort or filter field
- [ ] Rally / OpenSearch Benchmark run with production-like data before major changes

### O.4 Production readiness checklist

- [ ] Three master-eligible nodes (dedicated above roughly 10 nodes or heavy load)
- [ ] Replicas ≥ 1; zone awareness across 2–3 zones
- [ ] SLM snapshots to object storage; a restore tested in the last month
- [ ] ILM or data stream lifecycle on every time-based index, with a delete phase
- [ ] Index templates, ILM policies and roles kept in Git and applied by automation
- [ ] Bootstrap checks pass (production mode, non-loopback bind)
- [ ] Client libraries match the server major version
- [ ] Rolling upgrade runbook written and rehearsed in staging
- [ ] Capacity headroom: disk < 75%, heap-after-GC < 70%, CPU < 70% at peak

### O.5 Security checklist

- [ ] Security on (default since 8.0); TLS on transport and HTTP layers
- [ ] `elastic` superuser not used by apps; least-privilege roles and API keys per service
- [ ] API keys with expiry; rotation process in place
- [ ] Nodes in private subnets; port 9200/9300 never exposed to the internet
- [ ] Secrets in the keystore (`elasticsearch-keystore`), not in `elasticsearch.yml`
- [ ] Audit logging enabled where licensed (Elasticsearch paid tier; OpenSearch Security plugin)
- [ ] DLS/FLS or separate indices for sensitive data; snapshot repository bucket encrypted and access-restricted
- [ ] Kibana / OpenSearch Dashboards behind SSO; anonymous access off
- [ ] Patch releases applied within the agreed window (security advisories reviewed)

### O.6 Monitoring checklist

- [ ] Monitoring data shipped to a separate cluster or external system
- [ ] Alerts: cluster red/yellow, unassigned shards, disk ≥ 75/85%, heap-after-GC, GC time, breaker trips, thread-pool rejections
- [ ] Alerts: SLM failures, ILM errors, CCR lag, certificate expiry
- [ ] Search and indexing slow logs enabled through templates
- [ ] Dashboards for indexing rate, search rate and latency per tier
- [ ] Deprecation log reviewed before each upgrade

### O.7 Cost / efficiency checklist

- [ ] Waste Hunt (H.10) run monthly; unused indices, ML jobs, transforms, watchers removed
- [ ] Hot/warm/cold/frozen tiers in use; old data on searchable snapshots or UltraWarm/cold storage
- [ ] `best_compression`, logsdb or TSDS used where the licence allows
- [ ] Replicas reduced on warm/cold data where snapshots give enough protection
- [ ] Oversharding fixed (shrink, rollover by size)
- [ ] Fields that are never searched set to `index: false` / `doc_values: false`
- [ ] Right-sizing review (H.3) each quarter; reserved capacity or committed spend for stable baseline
- [ ] Cross-zone and egress traffic reviewed (H.9)

### O.8 Commonly used tools

| Tool | Use |
|---|---|
| Kibana Dev Tools / OpenSearch Dashboards Dev Tools | Run REST requests, Search Profiler, Grok debugger |
| `curl` + `jq` | Scripting and health checks |
| Rally / OpenSearch Benchmark | Load testing |
| elasticsearch_exporter + Prometheus + Grafana | Metrics outside the Elastic Stack |
| Elastic Agent / Metricbeat Stack Monitoring | Native monitoring |
| ECK / OpenSearch Kubernetes Operator | Kubernetes deployments |
| Terraform `elastic/elasticstack` / `opensearch-project/opensearch` | Configuration as code |
| Logstash / Data Prepper / Fluent Bit | Ingest and migration |
| elasticsearch-diagnostics (support-diagnostics) | Collects a full diagnostic bundle for support ⚠️ VERIFY current name |

**Official docs:** [cat APIs](https://www.elastic.co/docs/api/doc/elasticsearch/group/endpoint-cat) · [Cluster settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference) · [Production guidance](https://www.elastic.co/docs/deploy-manage/production-guidance) · [Security checklist](https://www.elastic.co/docs/deploy-manage/security) · [OpenSearch API reference](https://docs.opensearch.org/latest/api-reference/) · [Amazon OpenSearch best practices](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/bp.html)

---

## Sources

All accessed 2026-12-17 (Elasticsearch 9.6.0 docs, OpenSearch 3.10 docs, Amazon OpenSearch Service developer guide).

- Elasticsearch release notes: https://www.elastic.co/docs/release-notes/elasticsearch
- Elastic product end-of-life dates: https://www.elastic.co/support/eol
- Elastic subscriptions (feature tiers): https://www.elastic.co/subscriptions
- Elastic licensing FAQ (AGPL / ELv2 / SSPL): https://www.elastic.co/pricing/faq/licensing
- OpenSearch releases: https://opensearch.org/releases/
- OpenSearch Software Foundation (Linux Foundation): https://foundation.opensearch.org/
- Elasticsearch architecture (clusters, nodes, shards): https://www.elastic.co/docs/deploy-manage/distributed-architecture
- Reading and writing documents: https://www.elastic.co/docs/deploy-manage/distributed-architecture/reading-and-writing-documents
- Node roles: https://www.elastic.co/docs/deploy-manage/distributed-architecture/clusters-nodes-shards/node-roles
- Near real-time search: https://www.elastic.co/docs/manage-data/data-store/near-real-time-search
- Install Elasticsearch: https://www.elastic.co/docs/deploy-manage/deploy/self-managed/installing-elasticsearch
- Install with Docker: https://www.elastic.co/docs/deploy-manage/deploy/self-managed/install-elasticsearch-with-docker
- Important system configuration: https://www.elastic.co/docs/deploy-manage/deploy/self-managed/important-system-configuration
- Bootstrap checks: https://www.elastic.co/docs/deploy-manage/deploy/self-managed/bootstrap-checks
- Elasticsearch configuration reference: https://www.elastic.co/docs/reference/elasticsearch/configuration-reference
- JVM settings and heap size: https://www.elastic.co/docs/reference/elasticsearch/jvm-settings
- Thread pool settings: https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/thread-pool-settings
- Circuit breaker settings: https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings
- Disk-based shard allocation: https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings
- Node query cache: https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/node-query-cache-settings
- Shard request cache: https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/shard-request-cache-settings
- Fielddata cache: https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/field-data-cache-settings
- Translog: https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog
- Slow logs: https://www.elastic.co/docs/reference/elasticsearch/index-settings/slow-log
- Index sorting: https://www.elastic.co/docs/reference/elasticsearch/index-settings/sorting
- eager_global_ordinals: https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/eager-global-ordinals
- Size your shards: https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/size-shards
- Tune for indexing speed: https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed
- Tune for search speed: https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/search-speed
- Tune for disk usage: https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/disk-usage
- Availability and resilience: https://www.elastic.co/docs/deploy-manage/production-guidance/availability-and-resilience
- Shard allocation awareness: https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery/shard-allocation-awareness
- Profile API: https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile
- Data tiers: https://www.elastic.co/docs/manage-data/lifecycle/data-tiers
- Index lifecycle management: https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management
- Time series data streams (TSDS): https://www.elastic.co/docs/manage-data/data-store/data-streams/time-series-data-stream-tsds
- logsdb index mode: https://www.elastic.co/docs/manage-data/data-store/data-streams/logs-data-stream
- Snapshot and restore: https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore
- Create snapshots / SLM: https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/create-snapshots
- Searchable snapshots: https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/searchable-snapshots
- Cross-cluster replication: https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication
- Autoscaling: https://www.elastic.co/docs/deploy-manage/autoscaling
- Upgrade Elasticsearch: https://www.elastic.co/docs/deploy-manage/upgrade/deployment-or-cluster
- Reindex API: https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex
- Shrink API: https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-shrink
- Force merge API: https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-forcemerge
- Health report API: https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-health-report
- Cluster allocation explain API: https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-allocation-explain
- cat APIs: https://www.elastic.co/docs/api/doc/elasticsearch/group/endpoint-cat
- Monitor a cluster: https://www.elastic.co/docs/deploy-manage/monitor
- AutoOps: https://www.elastic.co/docs/deploy-manage/monitor/autoops
- Secure the Elastic Stack: https://www.elastic.co/docs/deploy-manage/security
- Automatic security setup: https://www.elastic.co/docs/deploy-manage/security/self-auto-setup
- Secure settings (keystore): https://www.elastic.co/docs/deploy-manage/security/secure-settings
- Audit logging: https://www.elastic.co/docs/deploy-manage/security/logging-configuration/enabling-audit-logs
- User roles and privileges: https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/defining-roles
- API keys: https://www.elastic.co/docs/deploy-manage/api-keys/elasticsearch-api-keys
- Troubleshoot Elasticsearch: https://www.elastic.co/docs/troubleshoot/elasticsearch
- Fix watermark errors: https://www.elastic.co/docs/troubleshoot/elasticsearch/fix-watermark-errors
- Mapping explosion: https://www.elastic.co/docs/troubleshoot/elasticsearch/mapping-explosion
- High CPU usage: https://www.elastic.co/docs/troubleshoot/elasticsearch/high-cpu-usage
- High JVM memory pressure: https://www.elastic.co/docs/troubleshoot/elasticsearch/high-jvm-memory-pressure
- Circuit breaker errors: https://www.elastic.co/docs/troubleshoot/elasticsearch/circuit-breaker-errors
- Elasticsearch plugins: https://www.elastic.co/docs/reference/elasticsearch/plugins
- Elasticsearch clients: https://www.elastic.co/docs/reference/elasticsearch-clients
- Java API client: https://www.elastic.co/docs/reference/elasticsearch/clients/java
- Python client connecting: https://www.elastic.co/docs/reference/elasticsearch/clients/python/connecting
- Node.js client configuration: https://www.elastic.co/docs/reference/elasticsearch/clients/javascript/basic-config
- elastic-transport-python: https://elastic-transport-python.readthedocs.io/
- ECK (Elastic Cloud on Kubernetes): https://www.elastic.co/docs/deploy-manage/deploy/cloud-on-k8s
- Terraform elasticstack provider: https://registry.terraform.io/providers/elastic/elasticstack/latest/docs
- Rally: https://esrally.readthedocs.io/
- Install OpenSearch: https://docs.opensearch.org/latest/install-and-configure/
- OpenSearch configuration: https://docs.opensearch.org/latest/install-and-configure/configuring-opensearch/index/
- OpenSearch plugins: https://docs.opensearch.org/latest/install-and-configure/plugins/
- OpenSearch rolling upgrade: https://docs.opensearch.org/latest/install-and-configure/upgrade-opensearch/rolling-upgrade/
- OpenSearch tuning: https://docs.opensearch.org/latest/tuning-your-cluster/
- OpenSearch performance tuning: https://docs.opensearch.org/latest/tuning-your-cluster/performance/
- OpenSearch segment replication: https://docs.opensearch.org/latest/tuning-your-cluster/availability-and-recovery/segment-replication/index/
- OpenSearch remote-backed storage: https://docs.opensearch.org/latest/tuning-your-cluster/availability-and-recovery/remote-store/index/
- OpenSearch snapshots: https://docs.opensearch.org/latest/tuning-your-cluster/availability-and-recovery/snapshots/index/
- OpenSearch ISM: https://docs.opensearch.org/latest/im-plugin/ism/index/
- OpenSearch caching: https://docs.opensearch.org/latest/search-plugins/caching/index/
- OpenSearch Security plugin: https://docs.opensearch.org/latest/security/index/
- OpenSearch Performance Analyzer: https://docs.opensearch.org/latest/monitoring-your-cluster/pa/index/
- OpenSearch clients: https://docs.opensearch.org/latest/clients/
- OpenSearch API reference: https://docs.opensearch.org/latest/api-reference/
- OpenSearch troubleshooting: https://docs.opensearch.org/latest/troubleshoot/index/
- Data Prepper: https://docs.opensearch.org/latest/data-prepper/
- OpenSearch Kubernetes Operator: https://github.com/opensearch-project/opensearch-k8s-operator
- Amazon OpenSearch Service sizing: https://docs.aws.amazon.com/opensearch-service/latest/developerguide/sizing-domains.html
- Amazon OpenSearch Service best practices: https://docs.aws.amazon.com/opensearch-service/latest/developerguide/bp.html
- Amazon OpenSearch UltraWarm: https://docs.aws.amazon.com/opensearch-service/latest/developerguide/ultrawarm.html
- Amazon OpenSearch cold storage: https://docs.aws.amazon.com/opensearch-service/latest/developerguide/cold-storage.html
- Amazon OpenSearch fine-grained access control: https://docs.aws.amazon.com/opensearch-service/latest/developerguide/fgac.html
- Amazon OpenSearch CloudWatch metrics: https://docs.aws.amazon.com/opensearch-service/latest/developerguide/managedomains-cloudwatchmetrics.html
- Amazon OpenSearch supported plugins: https://docs.aws.amazon.com/opensearch-service/latest/developerguide/supported-plugins.html
- Amazon OpenSearch version upgrades: https://docs.aws.amazon.com/opensearch-service/latest/developerguide/version-migration.html
- Amazon OpenSearch troubleshooting: https://docs.aws.amazon.com/opensearch-service/latest/developerguide/handling-errors.html
- Amazon OpenSearch Serverless capacity: https://docs.aws.amazon.com/opensearch-service/latest/developerguide/serverless-scaling.html
- Amazon OpenSearch Serverless security: https://docs.aws.amazon.com/opensearch-service/latest/developerguide/serverless-security.html
- prometheus-community elasticsearch_exporter: https://github.com/prometheus-community/elasticsearch_exporter

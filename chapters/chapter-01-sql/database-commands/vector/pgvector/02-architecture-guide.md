# pgvector — Architecture, Configuration & Efficiency Guide

> Commands reference: [01-commands.md](01-commands.md)
> Versions covered: pgvector 1.0.0 (released 2026-12-08) and the 0.8.x line (0.8.4 or later recommended; 0.8.7 is the last 0.8 release as of this date), on PostgreSQL 15–19. pgvector 1.0 needs PostgreSQL 15 or later; 0.8.x also ran on 13–14, which are end-of-life. Older lines (0.5–0.7) appear only to explain when a feature arrived.
> Editions / services: the open-source extension (PostgreSQL License) on self-managed PostgreSQL, plus the managed services that ship it: Amazon RDS for PostgreSQL and Aurora PostgreSQL, Azure Database for PostgreSQL Flexible Server, Google Cloud SQL for PostgreSQL, AlloyDB for PostgreSQL, Supabase, Neon and others (list: [pgvector issue #54](https://github.com/pgvector/pgvector/issues/54)).
> Last verified: 2026-12-19 (pgvector README, CHANGELOG and source GUC defaults at v1.0.0; client-library package files; GitHub licence data. Provider versions only where marked. Anything not confirmed by those sources carries `⚠️ VERIFY`.)

**How to read this guide.** Every feature carries one label:
`Native` (in pgvector or core PostgreSQL) · `Native (paid edition / license)` · `Managed-service only` (exists only in a cloud service, e.g. AlloyDB ScaNN) · `External tool (OSS)` · `External tool (commercial)`.
"Default" always means the documented out-of-the-box value. "Starting point" is a rule of thumb to begin load testing from, never a promise of the best value.

pgvector is an extension, not a separate database. Everything about the PostgreSQL server itself — process model, WAL, autovacuum, `pg_hba.conf`, PgBouncer, backups, upgrades — is covered in depth in the [PostgreSQL guide](../../sql/postgresql/02-architecture-guide.md). This guide only summarises those topics and then focuses on what changes when a table holds embeddings: big rows that live in TOAST, approximate-nearest-neighbour (ANN) indexes that are memory-hungry to build and expensive to vacuum, and queries whose speed and accuracy are both tunable.

The running example is **FoodRun**, the made-up food-delivery app used throughout this handbook. The [commands file](01-commands.md) uses tiny 3-number vectors so you can see the maths. This guide assumes real ones: 1,536-dimension text embeddings on these tables.

| Table | Vector column | Used for |
|---|---|---|
| `restaurants (restaurant_id, name, city, cuisine, rating, profile_embedding)` | `profile_embedding` = average of the restaurant's dish embeddings | "Similar restaurants" recommendations |
| `menu_items (item_id, restaurant_id, item_name, category, price, is_veg, description, embedding)` | `embedding` of the dish description | Semantic dish search ("something spicy and crispy for breakfast") |
| `reviews (review_id, restaurant_id, customer_id, rating, review_text, embedding)` | `embedding` of the review text | "Find reviews that complain about cold food" |
| `support_tickets (ticket_id, restaurant_id, customer_id, body, created_at, embedding)` | `embedding` of the ticket body | Deduplicating tickets, suggesting answers (RAG) |

---

## ⚡ Efficiency at a Glance

The question this guide answers: *how do I serve vector search from PostgreSQL with the fewest resources, while still knowing how accurate the answers are?* These are the levers, roughly in order of impact.

| Lever | What it saves | Type (Native/Paid/Managed/External) | Where configured | Section |
|---|---|---|---|---|
| Keep the HNSW index (or at least its upper layers and hot pages) in RAM: size `shared_buffers` + OS cache to the index | Disk I/O, query latency, bigger instance "just in case" | Native | `shared_buffers`, `effective_cache_size`, instance size | [E](#e-caching--resource-optimization), [H](#h-resource-utilization--cost-optimization) |
| `halfvec` storage or a `halfvec` expression index (half the bytes, up to 4,000 dims indexable) | ~50% of vector heap/TOAST and index size, RAM, backup size | Native (0.7.0+) | Column type / `CREATE INDEX ... ((embedding::halfvec(n)))` | [F](#f-performance-tuning), [H](#h-resource-utilization--cost-optimization) |
| Binary quantization index + exact re-rank | Index is ~1/32 of the `vector` index's vector bytes; faster builds | Native (0.7.0+) | `binary_quantize(embedding)::bit(n)` expression index | [F](#f-performance-tuning) |
| Fewer dimensions (Matryoshka-style models, `subvector` index + re-rank) | Storage, RAM, CPU per distance | Native (`subvector` 0.7.0+) + model choice | Embedding pipeline / expression index | [H](#h-resource-utilization--cost-optimization) |
| Build indexes after bulk load, with enough `maintenance_work_mem` and parallel workers | Build time from hours to minutes; avoids the "graph no longer fits" slow path | Native | Session `SET` before `CREATE INDEX` | [C](#c-configuration-reference), [F](#f-performance-tuning) |
| Tune `hnsw.ef_search` / `ivfflat.probes` per query with `SET LOCAL` instead of globally high values | CPU per query, while keeping recall where it matters | Native | `SET LOCAL` in a transaction | [F](#f-performance-tuning) |
| Iterative index scans for filtered search (on by default for HNSW in 1.0) | Wasted "over-fetch" queries; empty result pages | Native (0.8.0+) | `hnsw.iterative_scan`, `ivfflat.iterative_scan` | [F](#f-performance-tuning) |
| Partial indexes / list partitioning for high-selectivity filters (city, tenant, model version) | Smaller indexes, faster scans, cheaper vacuum | Native | DDL | [F](#f-performance-tuning), [G](#g-scalability--high-availability) |
| `COPY ... (FORMAT BINARY)` for embedding loads | Client CPU, network bytes, load time | Native | Driver (`psycopg` 3 + `pgvector-python`) | [F](#f-performance-tuning) |
| Re-embed only changed rows (content hash) and delete stale model versions | Embedding API spend, WAL, vacuum and index churn | Native (design) | ETL pipeline | [H](#h-resource-utilization--cost-optimization) |
| Plan HNSW vacuum: `REINDEX INDEX CONCURRENTLY` before big `VACUUM`s; avoid needless updates of the vector column | Vacuum hours, I/O spikes, bloat | Native | Maintenance jobs | [K](#k-maintenance--administration) |
| Transaction-mode pooling (PgBouncer) with `SET LOCAL` only | Backend processes and RAM per connection | External tool (OSS) | `pgbouncer.ini` | [D](#d-connection-management--pooling) |
| Read replicas for search traffic | Primary CPU; isolates heavy ANN reads from writes | Native / managed | Streaming replication / provider replicas | [G](#g-scalability--high-availability) |
| Recall measurement against exact search | Stops you overpaying for accuracy you don't need (or shipping bad search) | Native | `SET LOCAL enable_indexscan = off` comparison | [J](#j-monitoring--observability) |
| Drop unused vector indexes and duplicate opclass indexes | RAM, disk, write amplification, vacuum time | Native | `pg_stat_user_indexes` | [H](#h-resource-utilization--cost-optimization) |
| Managed scale-to-zero / pause for dev and staging (Neon, Aurora Serverless v2 min capacity) | Idle compute | Managed-service only | Provider console | [H](#h-resource-utilization--cost-optimization) |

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

### A.1 The big picture

pgvector adds four data types, a set of distance operators and two index access methods (`hnsw`, `ivfflat`) to PostgreSQL. It does **not** add a server, a process or a storage engine. Every embedding lives in an ordinary heap table, is written through the ordinary WAL, is protected by ordinary MVCC, and is replicated and backed up like any other column. That is the main reason to choose it: one database, one backup, one security model, and SQL joins between vectors and business data.

```mermaid
flowchart LR
    App["FoodRun API<br/>(search, recommendations, RAG)"] --> Pool["PgBouncer<br/>(transaction mode)"]
    Pool --> PG["PostgreSQL backend process<br/>(one per connection)"]
    Embed["Embedding pipeline<br/>(batch COPY BINARY)"] --> PG
    PG --> Planner["Planner: ORDER BY embedding &lt;=&gt; :q LIMIT k<br/>→ hnsw / ivfflat index scan or exact scan"]
    Planner --> HNSW["HNSW index pages<br/>(graph + copy of each vector)"]
    Planner --> Heap["Heap: menu_items rows<br/>(TOAST pointer for big vectors)"]
    Heap --> TOAST["TOAST table<br/>(vector bytes, uncompressed: STORAGE EXTERNAL)"]
    HNSW --> SB["shared_buffers + OS page cache"]
    Heap --> SB
    PG --> WAL["WAL"]
    WAL --> Replica["Streaming replicas<br/>(serve read-only search)"]
    WAL --> Archive["WAL archive / PITR"]
```

### A.2 Process model (summary)

Each client connection is a PostgreSQL backend process. A vector query runs inside that one process, optionally helped by parallel workers for an exact (sequential) scan. HNSW and IVFFlat index **scans** are not parallel; index **builds** are (0.6.0+ for HNSW). Details: [PostgreSQL guide A.2](../../sql/postgresql/02-architecture-guide.md#a2-process-model-process-per-connection).

What this means for vector workloads:

- One slow ANN query ties up one backend. Pooling (section D) matters more than usual because embedding queries can run for tens of milliseconds each.
- Index builds can use `max_parallel_maintenance_workers` plus the leader process. They share the build's `maintenance_work_mem` budget.

### A.3 Storage: heap, TOAST and why vector rows are "big"

| Type | Bytes per value | Type limit | Example: 1,536 dims |
|---|---|---|---|
| `vector(n)` (4-byte float) | `4 * n + 8` | 16,000 dims | 6,152 bytes |
| `halfvec(n)` (2-byte float, 0.7.0+) | `2 * n + 8` | 16,000 dims | 3,080 bytes |
| `bit(n)` (core PostgreSQL type, pgvector adds operators) | `n / 8 + 8` | — | 200 bytes |
| `sparsevec(n)` (0.7.0+) | `8 * non_zero + 16` | 16,000 non-zero elements | depends on non-zeros |

How PostgreSQL stores these:

- A heap page is 8 KB. Any row bigger than about 2 KB (the TOAST threshold) has its largest columns moved **out of line** into the table's TOAST relation, and the heap keeps an 18-byte pointer.
- Since 0.6.0 the `vector` type uses storage `EXTERNAL`: out of line but **not compressed**. Floating-point embeddings compress badly, so trying would waste CPU.
- A 1,536-dim `vector` (6 KB) is therefore always TOASTed. Reading it costs an extra index lookup into the TOAST table and extra pages.
- A `halfvec(1536)` (3 KB) is also over the threshold by default. You can force it inline with `STORAGE PLAIN`. The pgvector README recommends `PLAIN` for best performance, as long as the row still fits in a page.

> ⚠️ Danger: `ALTER TABLE ... ALTER COLUMN embedding SET STORAGE PLAIN` only affects **new** rows, and any row that does not fit in an 8 KB page will then fail to insert. Check `vector_dims` × bytes plus the other columns before you switch. Test on a copy.

Why it matters: the PostgreSQL planner does **not** count TOAST size when it costs a sequential scan. It therefore underestimates exact scans and may skip a parallel scan that would help. The fixes (`SET LOCAL min_parallel_table_scan_size = 1`, `parallel_setup_cost = 1`, or `STORAGE PLAIN`) are in section F.

### A.4 Write path

1. `INSERT`/`COPY` writes the heap row (and its TOAST chunks) and WAL-logs it.
2. Every index on the table gets an entry. For **HNSW** this means a graph insert: find the neighbours of the new vector (a search with `ef_construction` candidates), link it in, and update the neighbours' lists. That is far more work than a B-tree insert. Expect inserts into a table with an HNSW index to be several times slower than without one. ⚠️ VERIFY: the official docs give no ratio, so measure it on your own hardware and data.
3. For **IVFFlat**, the new vector is appended to the list whose centroid is nearest. Centroids are **never** updated after the build, so heavy data drift slowly hurts recall until you `REINDEX`.
4. An `UPDATE` of any column creates a new row version. If the vector column did not change and no indexed column changed, PostgreSQL can do a HOT update with no new index entries. But if `embedding` itself is updated, a new HNSW element is inserted and the old one becomes dead and waits for vacuum.

Practical rule: keep frequently-updated columns (`price`, `is_available`, `rating`) in a narrower table than the embedding when updates are frequent, or make sure no indexed column changes so updates stay HOT.

### A.5 Read path: the query shape that uses the index

An ANN index is used only for this shape:

```sql
SELECT item_id, item_name
FROM   menu_items
ORDER  BY embedding <=> :query_embedding   -- distance operator, ascending
LIMIT  10;
```

- `ORDER BY <distance operator> ASC` plus `LIMIT`. `ORDER BY 1 - (embedding <=> q) DESC` does **not** use the index, even though it means the same thing.
- The operator must match the index's operator class: an index built with `vector_cosine_ops` serves `<=>` only.
- `WHERE` filters are applied **after** the index returns candidates. Before 0.8.0 that could mean fewer than `LIMIT` rows came back. 0.8.0 added iterative scans, and 1.0.0 turns them on by default for HNSW (section F.6).

How HNSW answers the query:

1. Enter the graph at the top (sparse) layer and walk greedily toward the query.
2. Drop a layer, repeat, until layer 0.
3. On layer 0, keep a candidate list of size `hnsw.ef_search` (default 40) and expand neighbours until it can't improve.
4. Return the nearest candidates in order; the executor fetches heap rows (and TOAST), applies filters, and stops at `LIMIT`.

How IVFFlat answers it:

1. Compare the query to all `lists` centroids.
2. Scan the `ivfflat.probes` nearest lists in full, computing every distance.
3. Return the best matches.

### A.6 Memory areas that matter for vectors

| Area | What uses it | Notes |
|---|---|---|
| `shared_buffers` | Index pages, heap and TOAST pages | Cache shared by all backends. HNSW search touches random pages, so a cold cache means random I/O |
| OS page cache (`effective_cache_size` tells the planner how big it is) | Second-level cache | Most of the index usually lives here on self-managed servers |
| `maintenance_work_mem` | HNSW graph during build; IVFFlat k-means sample and centroids | When the HNSW graph no longer fits, the build switches to a much slower on-disk path and logs a notice |
| `work_mem` × `hnsw.scan_mem_multiplier` | Memory for an HNSW iterative scan's visited-set and candidates | When exceeded, the scan stops early (fewer rows) |
| `/dev/shm` (containers) | Parallel build shared memory | In Docker, `--shm-size` must be at least `maintenance_work_mem` |

### A.7 I/O model

- HNSW scans are random-read heavy: each hop can land on a different page. On network storage (EBS, Persistent Disk, Azure managed disks) uncached HNSW search is latency-bound.
- IVFFlat scans read whole lists, which is more sequential but reads more data per query.
- pgvector 1.0.0: "Indexes now support asynchronous I/O". The upgrade notes say to make sure `effective_io_concurrency` is set correctly. ⚠️ VERIFY: the release notes don't say which PostgreSQL versions or scan types benefit (PostgreSQL's AIO subsystem arrived in PG18).
- Exact (no index) search is a sequential scan of heap and TOAST; it parallelises well.

### A.8 Index structures

| Index | Label | Structure | Build needs data? | Supports | Index dimension limits |
|---|---|---|---|---|---|
| HNSW | Native (0.5.0+) | Multi-layer proximity graph; every element stores a copy of the vector plus neighbour lists (`m` per layer, `2*m` on layer 0) | No — can be created on an empty table | `vector`, `halfvec`, `bit`, `sparsevec` | vector 2,000 · halfvec 4,000 · bit 64,000 · sparsevec 1,000 non-zero |
| IVFFlat | Native | k-means centroids + one inverted list per centroid holding full vectors | **Yes** — centroids are trained on existing rows | `vector`, `halfvec`, `bit` (Hamming) | vector 2,000 · halfvec 4,000 · bit 64,000 |
| B-tree / GIN / BRIN | Native (core) | For filter columns (`restaurant_id`, `city`, `created_at`) and full-text (`tsvector`) | — | — | — |
| ScaNN (`alloydb_scann`) | Managed-service only (AlloyDB, AlloyDB Omni) | Tree + quantization | Yes | `vector` | ⚠️ VERIFY in Google's AlloyDB docs (not a pgvector feature) |
| StreamingDiskANN (`pgvectorscale`) | External tool (OSS) | Disk-resident Vamana graph + statistical binary quantization | No | `vector` | PostgreSQL License, actively maintained; ⚠️ VERIFY supported PG versions in its README |

The dimension limits come from the 8 KB page: an index tuple (vector copy plus links) must fit on one page.

### A.9 Transactions, MVCC and vacuum

Vector rows follow normal MVCC: readers never block writers, and a search sees a consistent snapshot. Two consequences are specific to ANN indexes:

- An index scan can return tuples that are invisible to your snapshot (deleted or not yet committed). The executor discards them after the heap check, which is another way to get fewer than `LIMIT` rows.
- `VACUUM` on an HNSW index must **repair the graph**: for every deleted element, find the elements that pointed to it and give them new neighbours. That is expensive. The pgvector README suggests `REINDEX INDEX CONCURRENTLY` first, then `VACUUM`, when a large share of rows is dead. 0.8.3 fixed a possible HNSW index corruption during vacuum, and 0.8.4 fixed more vacuum/insert issues — a strong reason to run 0.8.4+ if you are on 0.8.x.
- pgvector 1.0.0 reports vacuum progress for its indexes (`SET client_min_messages = DEBUG` then `VACUUM`).

Postgres-wide vacuum, freezing and wraparound: [PostgreSQL guide F.10](../../sql/postgresql/02-architecture-guide.md#f10-vacuum-bloat-and-freezing).

### A.10 Replication and distribution

- pgvector indexes are WAL-logged, so physical (streaming) replicas carry the same indexes and can serve search. Point-in-time recovery works as usual.
- Logical replication copies row data; each subscriber builds its **own** indexes and must have the extension installed (same or compatible version).
- There is no built-in sharding. Options are list/hash partitioning on one node, read replicas, Citus (External tool (OSS)), or PgDog (External tool (OSS)) — see section G.

### A.11 Releases and supported PostgreSQL versions

| pgvector | Released | Highlights | PostgreSQL |
|---|---|---|---|
| 1.0.0 | 2026-12-08 | HNSW iterative scans **on by default**; IVFFlat default probes becomes `sqrt(lists)`; asynchronous I/O for indexes; vacuum progress for indexes; `vector_dims` for `sparsevec`; pgvector GUCs shown in `EXPLAIN (SETTINGS)` | 15+ (dropped 13 and 14) |
| 0.8.7 | 2026-10-01 | Fixed an IVFFlat build buffer overflow and `avg` with no matching rows | 13–18 |
| 0.8.5–0.8.6 | 2026-07-08 / 2026-07-29 | 0.8.5: lower IVFFlat build memory for small tables. 0.8.6: fixed a 32-bit overflow, a `sparsevec` cast and IVFFlat scan memory with nested loops | 13–18 |
| 0.8.4 | 2026-06-30 | Fixed the HNSW vacuum "graph not repaired" error and inserts during vacuum; fixed IVFFlat builds exceeding `maintenance_work_mem` | 13–18 |
| 0.8.3 | 2026-06-17 | Fixed possible **HNSW index corruption with vacuuming**; fixed a PG18 performance regression for Hamming and Jaccard distance | 13–18 |
| 0.8.1 | 2025-09-04 | PostgreSQL 18 support; faster `binary_quantize` | 13–18 |
| 0.8.0 | 2024-10-30 | Iterative index scans; better cost estimates for filtered queries | 13–17 (dropped 12) |
| 0.7.0 | 2024-04-29 | `halfvec`, `sparsevec`, `bit` indexing, `binary_quantize`, Hamming/Jaccard, `l2_normalize`, `subvector`, HNSW L1 | 12–16 |
| 0.6.0 | 2024-01-29 | Parallel HNSW builds; `vector` storage changed to `EXTERNAL` | 12–16 (dropped 11) |
| 0.5.0 | 2023-08-28 | HNSW index; parallel IVFFlat builds | 11+ (historical) |

> ⚠️ Danger: if you are on 0.8.0–0.8.2 and run HNSW indexes with deletes, upgrade to 0.8.4 or later (or 1.0.0) before your next big vacuum. Run `ALTER EXTENSION vector UPDATE;` after installing the new binaries, then consider `REINDEX INDEX CONCURRENTLY` on HNSW indexes that were vacuumed under the old version. ⚠️ VERIFY: the changelog says nothing about a reindex. The reindex is a cautious extra step, not an official requirement.

### A.12 Deployment models

| Model | Label | pgvector version control | Notes |
|---|---|---|---|
| Self-managed VM / bare metal | Native | You choose (packages or source) | Full control of `maintenance_work_mem`, `shared_buffers`, parallel workers |
| Kubernetes (CloudNativePG, other operators) | External tool (OSS) | Image you build or pick | See B.6 |
| Amazon RDS / Aurora PostgreSQL | Managed-service only | Provider picks per minor engine version | 0.8.0 available since Nov 2024 (RDS) / Apr 2025 (Aurora); ⚠️ VERIFY newer versions in the AWS release notes or [issue #54](https://github.com/pgvector/pgvector/issues/54) |
| Azure Database for PostgreSQL Flexible Server | Managed-service only | Provider | Must allow-list `vector` in `azure.extensions` |
| Google Cloud SQL | Managed-service only | Provider | ⚠️ VERIFY the current version in Google's extension list or [issue #54](https://github.com/pgvector/pgvector/issues/54) |
| AlloyDB / AlloyDB Omni | Managed-service only / downloadable | Provider | Adds ScaNN index (`alloydb_scann`) |
| Supabase, Neon, other Postgres platforms | Managed-service only | Provider | Neon adds scale-to-zero; check build memory limits |

**Official docs:** [pgvector README](https://github.com/pgvector/pgvector) · [pgvector CHANGELOG](https://github.com/pgvector/pgvector/blob/master/CHANGELOG.md) · [PostgreSQL: TOAST](https://www.postgresql.org/docs/current/storage-toast.html) · [PostgreSQL: Index access methods](https://www.postgresql.org/docs/current/indexam.html)

---

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Command | Label |
|---|---|---|
| Source (Linux/macOS) | `cd /tmp && git clone --branch v1.0.0 https://github.com/pgvector/pgvector.git && cd pgvector && make && sudo make install` | Native |
| Source (Windows) | From the x64 Native Tools Command Prompt, set `PGROOT`, then `nmake /F Makefile.win` and `nmake /F Makefile.win install` | Native |
| APT (PGDG repo) | `sudo apt install postgresql-<major>-pgvector` (e.g. `postgresql-19-pgvector`) | Native |
| Yum/DNF (PGDG repo) | `sudo dnf install pgvector_<major>` (e.g. `pgvector_19`) | Native |
| Homebrew | `brew install pgvector` | Native |
| PGXN | `pgxn install vector` | Native |
| conda-forge | `conda install -c conda-forge pgvector` | Native |
| Docker | `docker pull pgvector/pgvector:pg19` (also `1.0.0-pg19`, `pg19-bookworm`, pg15–pg18) | Native |
| Managed services | `CREATE EXTENSION vector;` (after allow-listing where required) | Managed-service only |

Then, in **each database** that needs it:

```sql
CREATE EXTENSION IF NOT EXISTS vector;          -- the extension is called "vector", not "pgvector"
SELECT extversion FROM pg_extension WHERE extname = 'vector';
```

Build notes:

- `make` uses `pg_config` from your `PATH`. With several PostgreSQL versions installed, set it explicitly: `make PG_CONFIG=/usr/lib/postgresql/<major>/bin/pg_config`.
- Since 1.0.0 the build compiles for portability by default (the Makefile's `OPTFLAGS` is empty), so a binary built on one CPU runs on another. Older versions used `-march=native` and needed `make OPTFLAGS=""` for portable builds. To tune for the build machine's CPU on 1.0, you can pass your own flags, for example `make OPTFLAGS="-march=native"`. Only do that if the binary will run on the same kind of CPU.
- Install the matching PostgreSQL server dev package (`postgresql-server-dev-<major>`) first.

### B.2 Version management

- `ALTER EXTENSION vector UPDATE;` moves the SQL objects to the version of the installed binaries. Do it in every database where the extension exists.
- `SELECT * FROM pg_available_extension_versions WHERE name = 'vector';` shows what the server can upgrade to.
- Upgrading pgvector does not rewrite tables. Index format changes are rare; read the CHANGELOG before upgrading across a minor version.
- On managed services, the pgvector version is tied to the engine minor version. You usually upgrade PostgreSQL first, then run `ALTER EXTENSION vector UPDATE;`.

### B.3 Config file locations

pgvector has no config file of its own. Its settings (`hnsw.*`, `ivfflat.*`) are custom GUCs that you set:

| Scope | How | Example |
|---|---|---|
| Server | `postgresql.conf` / `ALTER SYSTEM` | `hnsw.ef_search = 60` |
| Database | `ALTER DATABASE foodrun SET ...` | `ALTER DATABASE foodrun SET hnsw.iterative_scan = relaxed_order;` |
| Role | `ALTER ROLE ... SET ...` | `ALTER ROLE search_api SET hnsw.ef_search = 80;` |
| Session | `SET ...` | `SET hnsw.ef_search = 100;` |
| Transaction | `SET LOCAL ...` (pooler-safe) | `SET LOCAL ivfflat.probes = 10;` |
| Managed service | Parameter group / server parameters | Not every provider exposes `hnsw.*` as a server parameter; use database/role/session scope instead. ⚠️ VERIFY in your provider's parameter list |

Server files: `SHOW config_file;` and `SHOW hba_file;`. Full list of locations: [PostgreSQL guide B.3](../../sql/postgresql/02-architecture-guide.md#b3-config-file-locations).

### B.4 Environment variables

pgvector itself reads none. The ones that matter around it:

| Variable | Used by | Purpose |
|---|---|---|
| `PG_CONFIG` | `make` | Pick the PostgreSQL install to build against |
| `PGROOT` | Windows build | Path to PostgreSQL |
| `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGSSLMODE` | libpq clients | Connection defaults |
| `PGOPTIONS` | libpq clients | Per-connection GUCs, e.g. `PGOPTIONS="-c hnsw.ef_search=80"` (don't rely on it through transaction poolers) |
| `POSTGRES_PASSWORD`, `POSTGRES_DB` | Docker image | First-start initialisation |

### B.5 Docker Compose example (dev / CI)

```yaml
# docker-compose.yml — FoodRun local vector search
services:
  db:
    image: pgvector/pgvector:pg18          # or pg19 / 1.0.0-pg18 to pin the extension version
    shm_size: 2gb                          # >= maintenance_work_mem used for parallel index builds
    environment:
      POSTGRES_DB: foodrun
      POSTGRES_USER: foodrun
      POSTGRES_PASSWORD: <dev-password>
    command:
      - postgres
      - -c
      - shared_buffers=1GB
      - -c
      - maintenance_work_mem=1GB
      - -c
      - max_parallel_maintenance_workers=3
      - -c
      - shared_preload_libraries=pg_stat_statements
    ports: ["5432:5432"]
    volumes:
      - pgdata:/var/lib/postgresql/data
      - ./init:/docker-entrypoint-initdb.d   # 01-extensions.sql: CREATE EXTENSION vector; CREATE EXTENSION pg_stat_statements;
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U foodrun -d foodrun"]
      interval: 5s
      retries: 10
    deploy:
      resources:
        limits:
          memory: 4g
volumes:
  pgdata:
```

> ⚠️ Danger: Docker's default `/dev/shm` is 64 MB. A parallel HNSW build with a larger `maintenance_work_mem` can fail with "could not resize shared memory segment" unless you raise `shm_size`.

Note: the PostgreSQL 18+ official images changed the default data directory layout (`/var/lib/postgresql/<major>/docker`). ⚠️ VERIFY the volume path in the `postgres` image docs for your tag (the pgvector README doesn't cover it). pgvector image tags: `pg15`–`pg19`, Debian trixie by default with `-bookworm` variants (e.g. `pgvector/pgvector:pg19-trixie`), and version-pinned tags such as `1.0.0-pg18`.

### B.6 Kubernetes notes

- **CloudNativePG** (External tool (OSS), Apache 2.0) runs PostgreSQL clusters; pgvector must be in the image. Options: build an image `FROM ghcr.io/cloudnative-pg/postgresql:<major>` and `apt install postgresql-<major>-pgvector`, or, on PostgreSQL 18+, mount the extension as an image volume using `extension_control_path` (CloudNativePG "extensions" support). ⚠️ VERIFY in the CloudNativePG docs which of its images already bundle pgvector.
- Declare the extension in the operator's `Database` resource (`spec.extensions`) or in a post-init SQL file. ⚠️ VERIFY the field names in the CloudNativePG API reference for your operator version.
- Set `resources.limits.memory` with room for `shared_buffers` + `maintenance_work_mem` × concurrent builds + `work_mem` × active queries.
- Mount a memory-backed `emptyDir` on `/dev/shm` with a `sizeLimit` ≥ `maintenance_work_mem` for parallel builds.
- Use a fast storage class (SSD, provisioned IOPS). HNSW cache misses are random reads.

### B.7 Dev / staging / prod differences

| Setting | Dev | Staging | Prod |
|---|---|---|---|
| Data | 10k–100k rows, maybe no index (exact search is fine) | Production-sized copy or a sample ≥ 10% | Full |
| Index | Build HNSW to test plans | Same index DDL as prod | Built `CONCURRENTLY`, sized to RAM |
| `maintenance_work_mem` | 256 MB–1 GB | As prod for build timing | Raised per session for builds only |
| Recall test | Optional | Required (fixed query set) | Scheduled (section J) |
| pgvector version | Same as prod | Same as prod | Pinned (`1.0.0-pgNN` tag / package version) |

### B.8 Config validation commands

```sql
-- Extension present and version
SELECT extname, extversion FROM pg_extension WHERE extname = 'vector';

-- All pgvector settings (custom GUCs show up once the library is loaded in the session,
-- e.g. after any vector operation or LOAD 'vector')
LOAD 'vector';
SELECT name, setting, unit, context, short_desc
FROM   pg_settings
WHERE  name LIKE 'hnsw.%' OR name LIKE 'ivfflat.%'
ORDER  BY name;

-- Postgres settings that matter for vectors
SELECT name, setting, unit, context
FROM   pg_settings
WHERE  name IN ('shared_buffers','effective_cache_size','work_mem','maintenance_work_mem',
                'max_parallel_maintenance_workers','max_parallel_workers',
                'max_parallel_workers_per_gather','min_parallel_table_scan_size',
                'parallel_setup_cost','random_page_cost','jit','io_method');

-- Vector indexes and their opclasses
SELECT c.relname AS index, am.amname, pg_get_indexdef(c.oid)
FROM   pg_index i JOIN pg_class c ON c.oid = i.indexrelid
JOIN   pg_am am ON am.oid = c.relam
WHERE  am.amname IN ('hnsw','ivfflat');
```

`context` meanings: `postmaster` = restart, `sighup` = reload, `user`/`superuser` = can be set per session.

**Official docs:** [pgvector installation](https://github.com/pgvector/pgvector#installation) · [pgvector Docker image](https://hub.docker.com/r/pgvector/pgvector) · [PostgreSQL: CREATE EXTENSION](https://www.postgresql.org/docs/current/sql-createextension.html) · [CloudNativePG docs](https://cloudnative-pg.io/documentation/)

---


## C. Configuration Reference

pgvector settings come in two kinds: **index build options** (`WITH (...)` on `CREATE INDEX`, fixed until you rebuild) and **query-time GUCs** (`hnsw.*`, `ivfflat.*`, changeable per transaction). Core PostgreSQL settings that matter most for vectors follow. Server-wide tuning is in the [PostgreSQL guide C](../../sql/postgresql/02-architecture-guide.md#c-configuration-reference).

**Change scope** words: *rebuild* = only takes effect after `REINDEX`/new index · *session* = `SET` / `SET LOCAL` · *reload* = `SELECT pg_reload_conf();` · *restart* = server restart.

### C.1 Index build options

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `m` (HNSW) | Max links per node per layer | count (2–100) | 16 (0.5.0+) | 16; 24–32 for > 1,000 dims or recall < 0.95 | rebuild | Recall, index size, build time | Recall too low at reasonable `ef_search` | Size and build time grow roughly linearly |
| `ef_construction` (HNSW) | Candidate list size while building | count (4–1000, ≥ 2×`m`) | 64 (0.5.0+) | 64; 128 for higher recall | rebuild | Graph quality, build time | Recall low even with high `ef_search` | Build 1.5–2× slower per doubling |
| `lists` (IVFFlat) | Number of k-means clusters | count (1–32768) | 100 (0.4.0+) | `rows/1000` up to 1 M rows; `sqrt(rows)` above | rebuild | Probe cost, recall | Table grew 10×; recall dropped | Too many lists → slower builds, more probes needed |

### C.2 Query-time GUCs

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hnsw.ef_search` | Candidate list size during HNSW search | count (1–1000) | 40 (0.5.0+) | 40–100; must be ≥ `LIMIT` | session | Recall, latency | Recall below target | Higher = slower |
| `hnsw.iterative_scan` | Keep scanning when filters remove rows | enum `off` / `relaxed_order` / `strict_order` | `strict_order` (1.0.0); `off` (0.8.x). To keep the old behaviour after upgrading: `ALTER DATABASE dbname SET hnsw.iterative_scan = off;` | `relaxed_order` for filtered search | session | Filtered result completeness | Filtered queries return < `LIMIT` rows | `relaxed_order` may return slightly out-of-order rows (re-sort in SQL) |
| `hnsw.max_scan_tuples` | Stop iterative scan after this many tuples | tuples | 20000 (0.8.0+) | 20000 | session | Worst-case latency | Very selective filters still return too few rows | Higher = slower worst case |
| `hnsw.scan_mem_multiplier` | Memory for iterative scan as multiple of `work_mem` | multiplier | 1 (0.8.0+) | 1–2 | session | Memory per query | Iterative scan hits memory cap | More RAM per backend |
| `ivfflat.probes` | Lists searched per query | count | 1 (0.4.0+) | `sqrt(lists)` | session | Recall, latency | Recall too low | More probes = slower; `probes = lists` = exact |
| `ivfflat.iterative_scan` | Iterative scan for IVFFlat | enum `off` / `relaxed_order` | `off` (0.8.0+) | `relaxed_order` with filters | session | Filtered completeness | Same as HNSW | Same |
| `ivfflat.max_probes` | Cap for iterative probes | count | all lists (0.8.0+) | 4×`probes` | session | Worst-case latency | Iterative scans too slow | Lower = fewer results with strict filters |

### C.3 Core PostgreSQL settings that matter for vectors

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `shared_buffers` | PostgreSQL page cache | memory | 128MB (PG 15–19) | 25 % of RAM; more if HNSW index must stay hot | restart | Index hit ratio | Index reads hit disk | Too high starves OS cache and `work_mem` |
| `effective_cache_size` | Planner hint of total cache | memory | 4GB | 50–75 % of RAM | reload | Index vs seq-scan choice | Planner skips vector index | Hint only |
| `maintenance_work_mem` | Memory for index builds | memory | 64MB | 2–8GB for the build session (`SET`) | session | HNSW build speed | NOTICE "hnsw graph no longer fits into maintenance_work_mem" | Allocated per build worker; watch total RAM |
| `max_parallel_maintenance_workers` | Workers for `CREATE INDEX` | count | 2 | 4–7 for big builds (`SET`) | session | Build time | Build takes hours | CPU contention during build |
| `max_parallel_workers_per_gather` | Workers for exact scans | count | 2 | 2–4 | session | Exact search / re-rank speed | Exact scans slow | More CPU per query |
| `work_mem` | Sort/hash memory per node | memory | 4MB | 16–64MB for search role | session | Re-rank sorts, iterative scan memory | Temp files in `pg_stat_database` | Multiplied by connections |
| `random_page_cost` | Planner cost of random I/O | float | 4.0 | 1.1 on SSD | reload | Index use | Index ignored on SSD | — |
| `jit` | JIT compilation | bool | on | off for short OLTP-style vector queries | session | Planning latency | Short queries pay JIT cost | Long analytics lose JIT gains |
| `shm_size` (Docker) | `/dev/shm` for parallel builds | memory | 64MB (Docker) | ≥ `maintenance_work_mem` | container restart | Parallel builds | "could not resize shared memory segment" | — |

### C.4 Size limits

| Type | Max dims stored | Max dims in an index | Bytes per value |
|---|---|---|---|
| `vector` | 16,000 | 2,000 | 4 × dims + 8 |
| `halfvec` | 16,000 | 4,000 | 2 × dims + 8 |
| `bit` | 83 M (core type) | 64,000 | dims / 8 + 8 |
| `sparsevec` | 1,000,000,000 dims, 16,000 non-zero | 1,000 non-zero | 8 × non-zero + 16 |

> ⚠️ Danger: `SET hnsw.ef_search` or `ivfflat.probes` with plain `SET` through a transaction-mode pooler leaks the value into other clients' sessions. Always use `SET LOCAL` inside a transaction.

**Official docs:** [pgvector README: HNSW](https://github.com/pgvector/pgvector#hnsw) · [IVFFlat](https://github.com/pgvector/pgvector#ivfflat) · [Iterative index scans](https://github.com/pgvector/pgvector#iterative-index-scans) · [PostgreSQL: Resource consumption](https://www.postgresql.org/docs/current/runtime-config-resource.html)

---

## D. Connection Management & Pooling

pgvector does not change PostgreSQL's connection model: one backend process per connection (~5–10 MB each, more with large `work_mem`). Full detail: [PostgreSQL guide D](../../sql/postgresql/02-architecture-guide.md#d-connection-management--pooling).

| # | Question | Answer for pgvector |
|---|---|---|
| 1 | Native pooling? | No. PostgreSQL has none built in. |
| 2 | External poolers? | PgBouncer, Pgpool-II, PgCat, Supavisor (Supabase), Odyssey. `External tool (OSS)` |
| 3 | Proxies? | RDS Proxy, Azure built-in PgBouncer, Cloud SQL Managed Connection Pooling ⚠️ VERIFY in each provider's docs whether it is generally available in your region. `Managed-service only` |
| 4 | Multiplexing? | PgBouncer transaction mode multiplexes many clients onto few backends. |
| 5 | Idle / timeouts? | `idle_in_transaction_session_timeout`, `idle_session_timeout` (PG 14+), `statement_timeout`; PgBouncer `server_idle_timeout`. |
| 6 | Driver reuse? | Use the driver's pool and register the vector type once per connection (snippets below). |
| 7 | Limits? | `max_connections` (default 100); managed services derive it from instance RAM. |
| 8 | Monitoring? | `pg_stat_activity`; PgBouncer `SHOW POOLS;` `SHOW STATS;`. |

### D.1 Pooler pitfalls specific to vector search

- `SET hnsw.ef_search` is session state. In transaction mode use `SET LOCAL` inside `BEGIN ... COMMIT`.
- Or set it per role once: `ALTER ROLE search_api SET hnsw.ef_search = 80;` — applied at backend start, safe with poolers.
- Type registration (`register_vector`) runs a catalog lookup; do it in the pool's `configure`/`init` hook, not per query.
- Index builds and `REINDEX CONCURRENTLY` must not go through a transaction pooler with short `query_timeout`. Connect directly to port 5432.

### D.2 Driver reuse snippets

Python (psycopg 3 + pgvector-python):

```python
from psycopg_pool import ConnectionPool
from pgvector.psycopg import register_vector

pool = ConnectionPool("postgresql://search_api@pgbouncer:6432/foodrun",
                      min_size=2, max_size=10, configure=register_vector)

def similar_dishes(q_vec, city):
    with pool.connection() as conn, conn.transaction():
        conn.execute("SET LOCAL hnsw.ef_search = 80")
        return conn.execute("""
            SELECT m.item_id, m.item_name
            FROM menu_items m JOIN restaurants r USING (restaurant_id)
            WHERE r.city = %s
            ORDER BY m.embedding <=> %s LIMIT 10""", (city, q_vec)).fetchall()
```

Node (`pg` + `pgvector`):

```javascript
import pg from 'pg';
import pgvector from 'pgvector/pg';
const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 10 });
pool.on('connect', async (client) => { await pgvector.registerTypes(client); });
```

Go (`pgx` + `pgvector-go`):

```go
cfg, _ := pgxpool.ParseConfig(os.Getenv("DATABASE_URL"))
cfg.AfterConnect = func(ctx context.Context, c *pgx.Conn) error { return pgxvec.RegisterTypes(ctx, c) }
pool, _ := pgxpool.NewWithConfig(ctx, cfg)
```

Java (HikariCP + `com.pgvector:pgvector`):

```java
HikariConfig cfg = new HikariConfig();
cfg.setJdbcUrl("jdbc:postgresql://pgbouncer:6432/foodrun");
cfg.setMaximumPoolSize(10);
HikariDataSource ds = new HikariDataSource(cfg);
// per statement: stmt.setObject(1, new PGvector(floats));  (PGvector.registerTypes(conn) for reads)
```

.NET (Npgsql + `Pgvector`):

```csharp
var dsb = new NpgsqlDataSourceBuilder(connString);
dsb.UseVector();
await using var dataSource = dsb.Build();   // one per app; pooled
```

### D.3 Sizing rule

- Vector queries are CPU-bound once the index is cached. Active backends doing ANN search ≈ **vCPU × 1–2**. More only queues.
- PgBouncer: `default_pool_size` = vCPU × 2 for the search pool; separate small pool (2–4) for the embedding loader.
- Example: 8 vCPU → `default_pool_size = 16`, `max_client_conn = 1000`.

```ini
; pgbouncer.ini
[databases]
foodrun = host=10.0.0.5 port=5432 dbname=foodrun
[pgbouncer]
listen_port = 6432
pool_mode = transaction
default_pool_size = 16
max_client_conn = 1000
server_idle_timeout = 300
query_wait_timeout = 30
auth_type = scram-sha-256
auth_file = /etc/pgbouncer/userlist.txt
```

**Official docs:** [PgBouncer config](https://www.pgbouncer.org/config.html) · [pgvector-python](https://github.com/pgvector/pgvector-python) · [pgvector-node](https://github.com/pgvector/pgvector-node) · [pgvector-go](https://github.com/pgvector/pgvector-go) · [pgvector-java](https://github.com/pgvector/pgvector-java) · [pgvector-dotnet](https://github.com/pgvector/pgvector-dotnet)

---

## E. Caching & Resource Optimization

| Mechanism | How it works | Native / External | Config | Enable / disable | Invalidation | TTL | Memory cost | Hit-ratio monitoring | When to use |
|---|---|---|---|---|---|---|---|---|---|
| `shared_buffers` | PostgreSQL buffer pool caches heap, TOAST and index pages | Native | `shared_buffers` | Always on | LRU-like clock sweep; dirty pages written by checkpointer | None | As configured | `pg_statio_user_indexes` (`idx_blks_hit / (idx_blks_hit+idx_blks_read)`) | Always; size so the HNSW index fits |
| OS page cache | Kernel caches files PostgreSQL reads | Native (OS) | Free RAM | Always on | Kernel LRU | None | Remaining RAM | `free -m`, `vmstat` | Second level behind `shared_buffers` |
| `pg_prewarm` | Loads an index into cache after restart | Native (contrib) | `CREATE EXTENSION pg_prewarm;` `shared_preload_libraries='pg_prewarm'` for autoprewarm | Extension | Manual | None | Index size | Same as above | After restart / failover so first queries are fast |
| `halfvec` / binary quantization indexes | Smaller indexes fit in cache | Native (0.7.0+) | Expression index | DDL | Rebuild on change | — | 50 % / ~3 % of `vector` index | Index size: `pg_relation_size` | When the index does not fit in RAM |
| Query result cache | Cache top-k results for popular queries | External (Redis / app) | App code | App | On menu update (delete key) | 5–60 min | Small | Redis `INFO stats` | Repeated searches ("biryani" in a city) |
| Embedding cache | Cache query embeddings by text hash | External (Redis / app) | App code | App | Model version change | Hours–days | ~6 KB per 1,536-d vector | App metrics | Saves embedding API calls |

### E.1 Sizing note: will the index fit?

HNSW index size ≈ `rows × (4 × dims + 8 + m × 2 × 8 × ~1.1)` bytes. ⚠️ VERIFY: this is a rough rule of thumb, not an official formula, so build on a sample and scale it up. Official per-row column storage: `vector` 4 × dims + 8 bytes, `halfvec` 2 × dims + 8, `bit` dims / 8 + 8, `sparsevec` 8 × non-zero elements + 16.

FoodRun `menu_items`, 2 M rows × 1,536 dims:
- `vector` HNSW ≈ 2 M × (6,152 + ~280) ≈ **~12–13 GB**.
- `halfvec` expression HNSW ≈ **~6–7 GB**.
- `binary_quantize` HNSW ≈ **~0.8 GB** + exact re-rank from heap.

Check real size:

```sql
SELECT indexrelid::regclass AS index, pg_size_pretty(pg_relation_size(indexrelid)) AS size
FROM pg_index WHERE indrelid = 'menu_items'::regclass;
```

Prewarm after restart:

```sql
CREATE EXTENSION IF NOT EXISTS pg_prewarm;
SELECT pg_prewarm('menu_items_embedding_hnsw_idx');
```

**Official docs:** [PostgreSQL: pg_prewarm](https://www.postgresql.org/docs/current/pgprewarm.html) · [pg_statio views](https://www.postgresql.org/docs/current/monitoring-stats.html#MONITORING-PG-STATIO-ALL-INDEXES-VIEW) · [pgvector: half-precision indexing](https://github.com/pgvector/pgvector#half-precision-indexing)

---

## F. Performance Tuning

### F.1 Query shape the index can use

The planner uses a vector index only when the query is `ORDER BY <column> <op> <constant> LIMIT k` and the operator matches the index opclass.

| Distance | Operator | Opclass (`vector`) | Opclass (`halfvec`) |
|---|---|---|---|
| L2 | `<->` | `vector_l2_ops` | `halfvec_l2_ops` |
| Inner product | `<#>` (returns negative) | `vector_ip_ops` | `halfvec_ip_ops` |
| Cosine | `<=>` | `vector_cosine_ops` | `halfvec_cosine_ops` |
| L1 | `<+>` (0.7.0+) | `vector_l1_ops` (HNSW only) | `halfvec_l1_ops` |
| Hamming / Jaccard (`bit`) | `<~>` / `<%>` | `bit_hamming_ops` / `bit_jaccard_ops` | — |

Common reasons the index is skipped:
- `ORDER BY 1 - (embedding <=> $1)` (expression around the operator) — order by the raw distance instead.
- No `LIMIT`, or `LIMIT` larger than `hnsw.ef_search`.
- Index on `vector_l2_ops` but query uses `<=>`.
- Expression index on `(embedding::halfvec(1536))` but query does not cast the same way.

### F.2 Index types

| Index | Build speed | Memory | Query speed / recall | Can build on empty table | Best for |
|---|---|---|---|---|---|
| HNSW | Slow | High | Best speed-recall trade-off | Yes | Default choice; tables that change |
| IVFFlat | Fast | Low | Good after tuning `probes`; drifts as data changes | No (needs data for k-means) | Static or bulk-reloaded data; limited RAM |
| None (exact) | — | — | 100 % recall; linear time | — | < ~50 k rows, or after strong filters |
| B-tree / GIN on filter columns | Fast | Low | Narrows rows before exact distance | Yes | Selective filters (one restaurant, one city) |

FoodRun indexes:

```sql
-- HNSW, cosine, full precision
CREATE INDEX CONCURRENTLY menu_items_embedding_hnsw_idx
  ON menu_items USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);

-- Half-precision expression index (halves size)
CREATE INDEX CONCURRENTLY reviews_embedding_half_idx
  ON reviews USING hnsw ((embedding::halfvec(1536)) halfvec_cosine_ops);

-- IVFFlat for a bulk-reloaded table (support_tickets, 500 k rows → lists = 500)
CREATE INDEX support_tickets_embedding_ivf_idx
  ON support_tickets USING ivfflat (embedding vector_cosine_ops) WITH (lists = 500);
```

### F.3 Annotated plan

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 80;
EXPLAIN (ANALYZE, BUFFERS)
SELECT item_id, item_name FROM menu_items
ORDER BY embedding <=> '[0.012, -0.034, ...]'::vector LIMIT 10;
COMMIT;
```

```text
Limit  (cost=134.20..140.88 rows=10) (actual time=2.105..2.398 rows=10 loops=1)
  Buffers: shared hit=1874                      <- all from cache: good
  ->  Index Scan using menu_items_embedding_hnsw_idx on menu_items
        (actual time=2.103..2.394 rows=10 loops=1)
        Order By: (embedding <=> '[...]'::vector)   <- index used for ordering
        Buffers: shared hit=1874
Planning Time: 0.140 ms
Execution Time: 2.430 ms
```

Read it like this:
- `Index Scan using ..._hnsw_idx` + `Order By:` = ANN search is happening.
- `Seq Scan` + `Sort` = exact search; the index was not used (see F.1).
- `shared read=` large = index not cached (see E.1).
- With a `WHERE`, look for `Rows Removed by Filter` — high numbers plus fewer than 10 rows returned means turn on iterative scan (F.5).

### F.4 Recall check

Compare ANN results with exact results for a sample of queries:

```sql
BEGIN;
SET LOCAL enable_indexscan = off;            -- force exact search
CREATE TEMP TABLE exact ON COMMIT DROP AS
  SELECT item_id FROM menu_items ORDER BY embedding <=> :'q' LIMIT 10;
SET LOCAL enable_indexscan = on;
SET LOCAL hnsw.ef_search = 40;
SELECT count(*) / 10.0 AS recall_at_10
FROM (SELECT item_id FROM menu_items ORDER BY embedding <=> :'q' LIMIT 10) ann
JOIN exact USING (item_id);
COMMIT;
```

Target recall@10 ≥ 0.95 for search, ≥ 0.90 for recommendations. Raise `ef_search` first; rebuild with larger `m` / `ef_construction` only if `ef_search` 200+ is still short.

### F.5 Filtered search

Problem: HNSW returns `ef_search` candidates, then `WHERE` removes most of them.

| Filter selectivity | Approach |
|---|---|
| Keeps > 10 % of rows | HNSW + `SET LOCAL hnsw.iterative_scan = relaxed_order` |
| Keeps 1–10 % | Partial index per hot value, or partition by the filter column |
| Keeps < 1 % (one restaurant's menu) | B-tree on the filter + exact distance; no vector index needed |

```sql
-- Iterative scan, then re-sort for strict order
BEGIN;
SET LOCAL hnsw.iterative_scan = relaxed_order;
WITH ann AS MATERIALIZED (
  SELECT m.item_id, m.item_name, m.embedding <=> :'q' AS dist
  FROM menu_items m WHERE m.is_vegetarian AND m.city = 'Bengaluru'
  ORDER BY dist LIMIT 20)
SELECT * FROM ann ORDER BY dist LIMIT 10;
COMMIT;

-- Partial index for a hot filter
CREATE INDEX CONCURRENTLY menu_items_veg_hnsw_idx ON menu_items
  USING hnsw (embedding vector_cosine_ops) WHERE is_vegetarian;
```

### F.6 Quantization and re-ranking

Binary quantization: small index, fast first pass, exact re-rank.

```sql
CREATE INDEX CONCURRENTLY menu_items_bq_idx ON menu_items
  USING hnsw ((binary_quantize(embedding)::bit(1536)) bit_hamming_ops);

SELECT item_id, item_name FROM (
  SELECT item_id, item_name, embedding FROM menu_items
  ORDER BY binary_quantize(embedding)::bit(1536) <~> binary_quantize(:'q'::vector)
  LIMIT 100) candidates
ORDER BY embedding <=> :'q'::vector LIMIT 10;
```

`subvector(embedding, 1, 512)` works the same way for Matryoshka-style models that keep meaning in the first dims.

### F.7 Slow queries

```sql
SELECT calls, round(mean_exec_time::numeric, 1) AS mean_ms, round(total_exec_time::numeric) AS total_ms,
       left(query, 80) AS query
FROM pg_stat_statements
WHERE query ~ '<->|<=>|<#>|<\+>'
ORDER BY total_exec_time DESC LIMIT 10;
```

Use `auto_explain` with `auto_explain.log_min_duration = '200ms'` to capture plans. Full setup in the [PostgreSQL guide F](../../sql/postgresql/02-architecture-guide.md#f-performance-tuning).

### F.8 Partitioning

- Each partition gets its own HNSW index; queries that hit one partition search one small graph.
- Partition by tenant / city / time when queries always filter on it.
- A query that spans all partitions runs ANN on each, then merges — slower than one big index. Avoid for global search.

```sql
CREATE TABLE reviews_p (LIKE reviews INCLUDING DEFAULTS) PARTITION BY LIST (city);
CREATE TABLE reviews_blr PARTITION OF reviews_p FOR VALUES IN ('Bengaluru');
CREATE INDEX ON reviews_p USING hnsw (embedding vector_cosine_ops);   -- cascades to partitions
```

### F.9 Parallelism and index builds

```sql
SET maintenance_work_mem = '8GB';
SET max_parallel_maintenance_workers = 7;    -- plus leader
CREATE INDEX CONCURRENTLY ... USING hnsw ...;
```

- Parallel HNSW builds since 0.6.0; parallel IVFFlat builds since 0.5.0.
- Build progress: `SELECT phase, round(100.0 * blocks_done / nullif(blocks_total, 0), 1) AS pct FROM pg_stat_progress_create_index;`
- If the graph exceeds `maintenance_work_mem`, the build continues but much slower (NOTICE in logs).

### F.10 Bulk load

1. Create the table without the vector index.
2. Load with `COPY ... FROM STDIN WITH (FORMAT BINARY)` (pgvector-python: `copy.write_row` with `register_vector`).
3. `ANALYZE` the table.
4. Build the index with high `maintenance_work_mem` and parallel workers.

Loading rows into an existing HNSW index is much slower than building the index after the load; the pgvector README recommends loading first. ⚠️ VERIFY: the often-quoted 5–20× is not an official figure, so time it on your own data.

### F.11 Vacuum, statistics, locking, storage

| Topic | pgvector behaviour | Action |
|---|---|---|
| Vacuum | Vacuuming tables with HNSW indexes is slow because dead tuples are removed from the graph | Run `REINDEX INDEX CONCURRENTLY` first if many rows changed, then `VACUUM` |
| Statistics | `ANALYZE` does not model vector distances; planner estimates ANN rows from `LIMIT` | Keep stats fresh on filter columns |
| Locking | `CREATE INDEX` blocks writes; `CONCURRENTLY` does not but takes ~2× longer | Always `CONCURRENTLY` in production |
| Storage | 1,536-d `vector` = 6 KB, stored inline or TOASTed (no compression: floats compress poorly) | `ALTER TABLE ... ALTER COLUMN embedding SET STORAGE PLAIN`: the README suggests this when the planner skips the index, because it doesn't count out-of-line storage in its cost estimates. Since 0.6.0 the default storage is `external` |

**Official docs:** [pgvector: Querying](https://github.com/pgvector/pgvector#querying) · [Indexing](https://github.com/pgvector/pgvector#indexing) · [Filtering](https://github.com/pgvector/pgvector#filtering) · [Performance](https://github.com/pgvector/pgvector#performance) · [PostgreSQL: EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html)

---

## G. Scalability & High Availability

pgvector inherits PostgreSQL's HA and scale-out options. Vector indexes are ordinary PostgreSQL indexes: WAL-logged, replicated, backed up. Details in the [PostgreSQL guide G](../../sql/postgresql/02-architecture-guide.md#g-scalability--high-availability).

| Need | Option | Label | Notes for vectors |
|---|---|---|---|
| Read scale | Streaming replicas | Native | HNSW indexes replicate; route search traffic to replicas |
| Read scale (managed) | Aurora replicas, Cloud SQL read replicas, Azure read replicas, AlloyDB read pools | Managed-service only | Same |
| Write / size scale | Citus (distributed tables) | External tool (OSS) / Native (paid edition) on Azure Cosmos DB for PostgreSQL | ANN runs per shard then merges. The pgvector README suggests Citus or PgDog for sharding. ⚠️ VERIFY which Citus versions support your PG major |
| Sharding by tenant | App-level: one DB/schema per tenant group | — | Small per-tenant indexes |
| Failover | Patroni, pg_auto_failover, repmgr | External tool (OSS) | Standby must have pgvector installed, same version |
| Failover (managed) | Multi-AZ RDS/Aurora, Azure zone-redundant HA, Cloud SQL HA | Managed-service only | — |
| Multi-region | Aurora Global Database, cross-region replicas, logical replication | Managed-service only / Native | Logical replication copies rows; indexes built on subscriber |
| Backup / PITR | `pg_basebackup` + WAL archive; pgBackRest, Barman, WAL-G | Native / External tool (OSS) | Index pages are in backups; restore needs pgvector binaries |
| Upgrades | `pg_upgrade`, then `ALTER EXTENSION vector UPDATE` | Native | Rebuild indexes only if release notes say so |

### G.1 RPO / RTO

| Setup | RPO | RTO |
|---|---|---|
| Nightly `pg_dump` only | up to 24 h | hours (rebuild HNSW after restore) |
| Base backup + WAL archiving (pgBackRest) | seconds–minutes | 30 min–hours (size dependent) |
| Async streaming replica + Patroni | seconds | 30 s–2 min |
| Sync replica | 0 | 30 s–2 min |
| Aurora / Multi-AZ managed | ~0 (storage-level) | 30 s–2 min |

> ⚠️ Danger: `pg_dump` restores rebuild every HNSW index from scratch. A 2 M-row, 1,536-d table can take 30+ min per index. Test restore time, not just backup success.

### G.2 Routing searches to replicas

```python
writer = ConnectionPool("postgresql://app@primary:5432/foodrun", configure=register_vector)
reader = ConnectionPool("postgresql://search_api@replica:5432/foodrun", configure=register_vector)
# embeddings written via writer; similarity search via reader (accept seconds of lag)
```

Replica settings that matter: `hot_standby_feedback = on` (avoid query cancels during long re-rank queries), `max_standby_streaming_delay = 30s`.

**Official docs:** [PostgreSQL: High availability](https://www.postgresql.org/docs/current/high-availability.html) · [pgvector + Citus example](https://github.com/pgvector/pgvector-python/blob/master/examples/citus/example.py) · [pgBackRest](https://pgbackrest.org/user-guide.html)

---

## H. Resource Utilization & Cost Optimization

### H.1 Provisioning signals

| Signal | Over-provisioned | Under-provisioned |
|---|---|---|
| CPU | < 20 % at peak | > 80 % sustained; search latency rises with QPS |
| Memory | Index + hot heap ≪ RAM | `idx_blks_read` growing; p99 latency spikes |
| Disk I/O | Near-zero reads | High read IOPS during search = index not cached |
| Connections | Few active | Pool wait time > 0 |

### H.2 Right-sizing steps

1. Measure index size (E.1) and hot heap size.
2. Choose RAM ≥ 1.3 × (vector indexes + hot table pages).
3. If that is too costly: move to `halfvec` (½) or binary quantization + re-rank (~1/30 index).
4. Reduce dimensions: many embedding models (e.g. OpenAI `text-embedding-3-*`) accept a `dimensions` parameter; 1,536 → 512 cuts size 3×. The pgvector FAQ also suggests dimensionality reduction or indexing subvectors. ⚠️ VERIFY: recall loss depends on the model, so measure it on your data.
5. vCPU ≈ peak QPS × mean query ms / 1000 × 1.5 headroom.

### H.3 Idle, auto-suspend, autoscaling

| Option | Label | Notes |
|---|---|---|
| Neon scale-to-zero | Managed-service only | Cold start drops cache; first queries read index from storage |
| Aurora Serverless v2 (min 0 ACU) | Managed-service only | Scale-to-zero supported ⚠️ VERIFY in the AWS docs which regions and engine versions support it |
| Azure Flexible Server stop/start | Managed-service only | Manual; up to 7 days stopped |
| Cloud SQL stop | Managed-service only | Storage still billed |

Run `pg_prewarm` after a resume if latency matters.

### H.4 Isolation and query cost controls

- Separate roles: `search_api` (read), `embed_loader` (write), `reindex_job` (maintenance).
- `ALTER ROLE search_api SET statement_timeout = '2s';`
- `ALTER ROLE search_api SET hnsw.ef_search = 80;` caps per-query work.
- Put index builds on a schedule outside peak; they use all `max_parallel_maintenance_workers`.

### H.5 Storage lifecycle and egress

- Store only embeddings you query. Drop embeddings for deleted menu items (`DELETE` + `REINDEX`).
- Keep raw text in object storage; recompute embeddings rather than archive old model versions.
- Egress: return IDs and scores, not the 6 KB vectors, to the app.

### H.6 Waste Hunt

| # | Check | Command | Waste if |
|---|---|---|---|
| 1 | Unused vector indexes | `SELECT indexrelid::regclass, idx_scan FROM pg_stat_user_indexes WHERE indexrelid::regclass::text LIKE '%embedding%';` | `idx_scan = 0` for weeks |
| 2 | Duplicate indexes on same column | `SELECT indrelid::regclass, array_agg(indexrelid::regclass) FROM pg_index GROUP BY indrelid, indkey HAVING count(*) > 1;` | Both `vector` and `halfvec` index used by none |
| 3 | Index size vs RAM | `SELECT pg_size_pretty(sum(pg_relation_size(indexrelid))) FROM pg_index i JOIN pg_class c ON c.oid=i.indexrelid JOIN pg_am a ON a.oid=c.relam WHERE a.amname IN ('hnsw','ivfflat');` | Much smaller than RAM (over-provisioned) |
| 4 | Full-precision where half would do | Recall test (F.4) on `halfvec` index | Recall equal |
| 5 | Dimensions larger than needed | Recall test with `subvector(..., 1, 512)` | Recall within 1 % |
| 6 | Dead tuples bloating index | `SELECT relname, n_dead_tup FROM pg_stat_user_tables ORDER BY n_dead_tup DESC LIMIT 5;` | Dead > 20 % of live |
| 7 | Old model embeddings kept | `SELECT model_version, count(*) FROM menu_items GROUP BY 1;` | Unused versions |
| 8 | Vectors returned to app | `pg_stat_statements` queries selecting `embedding` | Search queries `SELECT *` |
| 9 | Idle connections | `SELECT state, count(*) FROM pg_stat_activity GROUP BY 1;` | Many `idle` without pooler |
| 10 | `ef_search` higher than needed | Recall test at lower values | Same recall at half |
| 11 | Replicas unused | `SELECT client_addr, state FROM pg_stat_replication;` + replica `pg_stat_database.xact_commit` | Replica gets no queries |
| 12 | Dev DBs always on | Cloud console / billing | Non-prod running 24×7 |
| 13 | Unlogged staging left behind | `SELECT relname FROM pg_class WHERE relpersistence = 'u';` | Old staging tables |

**Official docs:** [PostgreSQL: Statistics views](https://www.postgresql.org/docs/current/monitoring-stats.html) · [Neon: scale to zero](https://neon.tech/docs/introduction/scale-to-zero) · [Aurora Serverless v2](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2.html)

---

## I. Security & Access Management

pgvector adds no authentication or encryption of its own. Everything comes from PostgreSQL. Full detail: [PostgreSQL guide I](../../sql/postgresql/02-architecture-guide.md#i-security--access-management). Vector-specific points below.

| Area | How for pgvector | Label |
|---|---|---|
| Authn | `scram-sha-256` in `pg_hba.conf`; IAM auth on RDS/Aurora/Cloud SQL/AlloyDB; Entra ID on Azure | Native / Managed-service only |
| Who can install | `vector` is **not** a trusted extension (its control file has no `trusted = true`), so on self-managed PostgreSQL a superuser must run `CREATE EXTENSION vector`. Managed services let their admin role install it | Native |
| RBAC | Normal `GRANT` on tables; no per-column vector privileges beyond column `GRANT` | Native |
| Encryption at rest | Disk/volume encryption; managed services encrypt by default; TDE in some forks (EDB, Percona) | Native (OS) / Managed-service only / Native (paid edition / license) |
| Encryption in transit | `ssl = on`, `sslmode=verify-full` in clients | Native |
| Secrets | Embedding API keys and DB passwords in a secret manager, never in SQL or table rows | External tool |
| Network | Private subnet / Private Link; `listen_addresses`; security groups | Native / Managed-service only |
| Audit | `pgaudit` for DDL and access to embedding tables | External tool (OSS) |
| Masking | `postgresql_anonymizer` for text columns; embeddings themselves can leak meaning | External tool (OSS) |
| RLS | Row-level security works with vector `ORDER BY`; the index is still used and the RLS filter is applied after the scan. ⚠️ VERIFY by test: the docs don't cover how RLS interacts with iterative scans | Native |
| Backup encryption | pgBackRest `repo1-cipher-type=aes-256-cbc`; managed snapshots encrypted with KMS | External tool (OSS) / Managed-service only |

### I.1 Embeddings are sensitive data

- Embedding inversion research shows text can be partly reconstructed from embeddings. Treat `reviews.embedding` and `support_tickets.embedding` with the same classification as the source text.
- Do not expose raw vectors through APIs.
- When a customer asks for deletion, delete the row (embedding goes with it) and `REINDEX` within your retention window.

### I.2 Least-privilege example

```sql
CREATE ROLE search_api LOGIN PASSWORD '<strong-password>';
GRANT CONNECT ON DATABASE foodrun TO search_api;
GRANT USAGE ON SCHEMA public TO search_api;
GRANT SELECT (item_id, item_name, restaurant_id, embedding, is_vegetarian, city) ON menu_items TO search_api;
ALTER ROLE search_api SET statement_timeout = '2s';
ALTER ROLE search_api SET hnsw.ef_search = 80;

CREATE ROLE embed_loader LOGIN PASSWORD '<strong-password>';
GRANT SELECT, UPDATE (embedding, model_version) ON menu_items TO embed_loader;

-- Tenant isolation with RLS (multi-brand FoodRun deployment)
ALTER TABLE support_tickets ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_only ON support_tickets
  USING (brand_id = current_setting('app.brand_id')::int);
```

### I.3 TLS snippet

```ini
# postgresql.conf
ssl = on
ssl_cert_file = '/etc/postgresql/tls/server.crt'
ssl_key_file  = '/etc/postgresql/tls/server.key'
ssl_min_protocol_version = 'TLSv1.2'
```

```text
# pg_hba.conf
hostssl foodrun search_api 10.0.0.0/16 scram-sha-256
```

Client: `postgresql://search_api@db.internal:5432/foodrun?sslmode=verify-full&sslrootcert=/etc/ssl/foodrun-ca.pem`

**Official docs:** [PostgreSQL: Client authentication](https://www.postgresql.org/docs/current/client-authentication.html) · [Row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) · [SSL](https://www.postgresql.org/docs/current/ssl-tcp.html) · [pgaudit](https://github.com/pgaudit/pgaudit)

---

## J. Monitoring & Observability

pgvector has no metrics of its own; use PostgreSQL views filtered to vector indexes and queries. Server-wide monitoring: [PostgreSQL guide J](../../sql/postgresql/02-architecture-guide.md#j-monitoring--observability).

### J.1 Views and metrics

| Metric | Where | Bad looks like |
|---|---|---|
| Vector index scans | `pg_stat_user_indexes.idx_scan` | 0 while search traffic runs (index skipped) |
| Index cache hit ratio | `pg_statio_user_indexes` | < 99 % for HNSW indexes |
| Search latency p95/p99 | `pg_stat_statements` (mean/stddev) + app histograms | p99 > 5× p50 |
| Recall@k | Scheduled job (F.4) writing to a table | Below target (0.95) |
| Index size | `pg_relation_size` | Growing faster than rows (bloat) |
| Dead tuples | `pg_stat_user_tables.n_dead_tup` | > 20 % of live on embedding tables |
| Build progress | `pg_stat_progress_create_index` | Stuck phase for hours |
| Temp files | `pg_stat_database.temp_bytes` | Rising during re-rank queries (raise `work_mem`) |
| Replica lag | `pg_stat_replication.replay_lag` | > 30 s for search replicas |
| Extension version | `pg_extension.extversion` | Differs between primary and replicas |

### J.2 Exporters and dashboards

| Tool | Label | Notes |
|---|---|---|
| `postgres_exporter` (Prometheus) | External tool (OSS) | Add custom queries for vector index stats |
| Grafana dashboard 9628 (PostgreSQL Database) | External tool (OSS) | General; add a panel for vector indexes. ⚠️ VERIFY on grafana.com that dashboard 9628 is still maintained |
| OpenTelemetry Collector `postgresqlreceiver` | External tool (OSS) | Table/index metrics |
| Datadog Postgres integration | External tool (commercial) | Query samples show vector queries |
| CloudWatch / Performance Insights, Azure Monitor, Cloud SQL Insights | Managed-service only | Top SQL by load |

Custom exporter query (`postgres_exporter` `queries.yaml`):

```yaml
pg_vector_index:
  query: |
    SELECT s.indexrelname AS index, s.idx_scan, io.idx_blks_hit, io.idx_blks_read,
           pg_relation_size(s.indexrelid) AS bytes
    FROM pg_stat_user_indexes s
    JOIN pg_statio_user_indexes io USING (indexrelid)
    JOIN pg_class c ON c.oid = s.indexrelid JOIN pg_am a ON a.oid = c.relam
    WHERE a.amname IN ('hnsw', 'ivfflat')
  metrics:
    - index: {usage: LABEL}
    - idx_scan: {usage: COUNTER}
    - idx_blks_hit: {usage: COUNTER}
    - idx_blks_read: {usage: COUNTER}
    - bytes: {usage: GAUGE}
```

### J.3 Top 15 monitoring queries

```sql
-- 1. Installed pgvector version
SELECT extversion FROM pg_extension WHERE extname = 'vector';

-- 2. All vector indexes with size and options
SELECT c.relname AS index, a.amname, pg_size_pretty(pg_relation_size(c.oid)) AS size, c.reloptions
FROM pg_class c JOIN pg_am a ON a.oid = c.relam WHERE a.amname IN ('hnsw','ivfflat');

-- 3. Vector index usage
SELECT indexrelname, idx_scan, idx_tup_read FROM pg_stat_user_indexes
WHERE indexrelname ~ 'embedding|hnsw|ivf' ORDER BY idx_scan;

-- 4. Vector index cache hit ratio
SELECT indexrelname, round(100.0 * idx_blks_hit / nullif(idx_blks_hit + idx_blks_read, 0), 2) AS hit_pct
FROM pg_statio_user_indexes WHERE indexrelname ~ 'embedding|hnsw|ivf';

-- 5. Slowest vector queries
SELECT calls, round(mean_exec_time::numeric,1) mean_ms, left(query,80) FROM pg_stat_statements
WHERE query ~ '<->|<=>|<#>|<\+>' ORDER BY mean_exec_time DESC LIMIT 10;

-- 6. Running vector queries now
SELECT pid, now() - query_start AS runtime, left(query,80) FROM pg_stat_activity
WHERE state = 'active' AND query ~ '<->|<=>|<#>';

-- 7. Index build progress
SELECT pid, relid::regclass, phase, blocks_done, blocks_total, tuples_done, tuples_total
FROM pg_stat_progress_create_index;

-- 8. Dead tuples on embedding tables
SELECT relname, n_live_tup, n_dead_tup, last_autovacuum FROM pg_stat_user_tables
WHERE relname IN ('menu_items','reviews','restaurants','support_tickets');

-- 9. Vacuum progress (slow on HNSW)
SELECT pid, relid::regclass, phase, index_vacuum_count FROM pg_stat_progress_vacuum;

-- 10. Rows missing embeddings
SELECT count(*) FILTER (WHERE embedding IS NULL) AS missing, count(*) FROM menu_items;

-- 11. Embedding model versions in use
SELECT model_version, count(*) FROM menu_items GROUP BY 1 ORDER BY 2 DESC;

-- 12. Temp file usage
SELECT datname, temp_files, pg_size_pretty(temp_bytes) FROM pg_stat_database WHERE datname = current_database();

-- 13. Replica lag
SELECT application_name, state, replay_lag FROM pg_stat_replication;

-- 14. Current search GUCs for this session/role
SELECT name, setting, source FROM pg_settings WHERE name LIKE 'hnsw.%' OR name LIKE 'ivfflat.%';

-- 15. Invalid indexes left by failed CONCURRENTLY builds
SELECT indexrelid::regclass FROM pg_index WHERE NOT indisvalid;
```

**Official docs:** [PostgreSQL: Monitoring stats](https://www.postgresql.org/docs/current/monitoring-stats.html) · [Progress reporting](https://www.postgresql.org/docs/current/progress-reporting.html) · [postgres_exporter](https://github.com/prometheus-community/postgres_exporter) · [pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html)

---

## K. Maintenance & Administration

### K.1 Backup and restore

| Method | Vector notes |
|---|---|
| `pg_dump -Fc` / `pg_restore -j 8` | Vectors dump as text; restore rebuilds indexes (slow for HNSW). Set `maintenance_work_mem` high for the restore session via `PGOPTIONS='-c maintenance_work_mem=4GB'` |
| `pg_basebackup` / pgBackRest / WAL-G | Physical copy includes index pages; no rebuild |
| Managed snapshots | Same as physical |

```bash
pg_dump -Fc -d foodrun -f foodrun.dump
PGOPTIONS='-c maintenance_work_mem=4GB -c max_parallel_maintenance_workers=4' \
  pg_restore -j 4 -d foodrun_restore foodrun.dump
```

The target server must have pgvector installed at the same or newer version.

### K.2 Migration tools

| From | Tool |
|---|---|
| Another PostgreSQL | `pg_dump`, logical replication, AWS DMS, Azure DMS, Google Database Migration Service ⚠️ VERIFY in each service's docs that it copies the `vector` type (`pg_dump` and logical replication do) |
| Pinecone / Qdrant / Weaviate / Milvus | Export via their APIs to Parquet/CSV, `COPY` in; tools: `vector-io` (OSS, Apache-2.0, active as of Dec 2026) |
| pgvector 0.x → 1.0 | `ALTER EXTENSION vector UPDATE;` |

### K.3 Schema migration

- Changing dimensions needs a new column: `ALTER TABLE menu_items ADD COLUMN embedding_v2 vector(1024);` backfill, build index, switch app, drop old column.
- `ALTER TABLE ... ALTER COLUMN embedding TYPE halfvec(1536)` rewrites the table and takes an `ACCESS EXCLUSIVE` lock — prefer an expression index instead.
- Flyway / Liquibase / Alembic / Sqitch: put `CREATE EXTENSION IF NOT EXISTS vector;` in the first migration; run `CREATE INDEX CONCURRENTLY` outside a transaction (Alembic: `with op.get_context().autocommit_block():`).

### K.4 Index maintenance

```sql
-- Rebuild after many updates/deletes (do before VACUUM)
REINDEX INDEX CONCURRENTLY menu_items_embedding_hnsw_idx;

-- IVFFlat: rebuild when rows grow > 2× since build (centroids drift)
REINDEX INDEX CONCURRENTLY support_tickets_embedding_ivf_idx;

-- Drop invalid leftovers from failed builds
DROP INDEX CONCURRENTLY IF EXISTS menu_items_embedding_hnsw_idx_ccnew;
```

### K.5 Health-check script

```bash
#!/usr/bin/env bash
# pgvector health check for FoodRun. Usage: ./pgvector_health.sh "postgresql://admin@db:5432/foodrun"
set -euo pipefail
DB="$1"
q() { psql "$DB" -Atqc "$1"; }
echo "pgvector version: $(q "SELECT extversion FROM pg_extension WHERE extname='vector'")"
echo "invalid indexes:  $(q "SELECT count(*) FROM pg_index WHERE NOT indisvalid")"
echo "vector indexes:"
q "SELECT c.relname||' '||pg_size_pretty(pg_relation_size(c.oid)) FROM pg_class c JOIN pg_am a ON a.oid=c.relam WHERE a.amname IN ('hnsw','ivfflat')"
echo "index hit pct:"
q "SELECT indexrelname||' '||round(100.0*idx_blks_hit/nullif(idx_blks_hit+idx_blks_read,0),2) FROM pg_statio_user_indexes WHERE indexrelname ~ 'embedding|hnsw|ivf'"
echo "missing embeddings: $(q "SELECT count(*) FROM menu_items WHERE embedding IS NULL")"
echo "dead tuples menu_items: $(q "SELECT n_dead_tup FROM pg_stat_user_tables WHERE relname='menu_items'")"
```

### K.6 Upgrades

1. Read the [CHANGELOG](https://github.com/pgvector/pgvector/blob/master/CHANGELOG.md) for index-format notes.
2. Install new binaries on every node (replicas first).
3. `ALTER EXTENSION vector UPDATE;` on the primary (replicates).
4. Managed services: version is tied to the engine minor version; check the provider's extension matrix.
5. Re-run the recall test (F.4) after upgrading.

### K.7 Schedule

| When | Task |
|---|---|
| Daily | Health check (K.5); slow vector queries (J.3 #5); missing embeddings (#10) |
| Weekly | Recall test on 100 sampled queries; dead tuples; unused indexes |
| Monthly | `REINDEX CONCURRENTLY` on high-churn tables; restore test; review `lists` for IVFFlat vs row count; check pgvector releases |

**Official docs:** [pgvector: Upgrading](https://github.com/pgvector/pgvector#upgrading) · [PostgreSQL: REINDEX](https://www.postgresql.org/docs/current/sql-reindex.html) · [pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html)

---

## L. Extensions, Plugins & Ecosystem

pgvector is itself an extension, so its "ecosystem" is (1) other PostgreSQL extensions that sit next to it, (2) client libraries that map the `vector` type into your language, and (3) frameworks that use Postgres as a vector store.

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| **pgvector** | Core extension | `vector`, `halfvec`, `bit`, `sparsevec` types; HNSW + IVFFlat indexes | `CREATE EXTENSION vector;` (package `postgresql-<ver>-pgvector`) | PostgreSQL License | PG 15+ (1.0.x); PG 13+ (0.8.x) | pgvector project (Andrew Kane) |
| **pgvectorscale** | External tool (OSS) | StreamingDiskANN index + statistical binary quantization for very large sets | Build from source / Timescale packages; `CREATE EXTENSION vectorscale CASCADE;` | PostgreSQL License | Needs pgvector; Linux or macOS (no Intel-Mac builds); ⚠️ VERIFY supported PG versions in its README | Timescale |
| **pgai** | External tool (OSS), **no longer maintained** (archived Feb 2026) | Generate and sync embeddings from inside Postgres (vectorizer workers) | Python package + extension; avoid for new projects | PostgreSQL License | Needs pgvector | Timescale (archived) |
| **pg_vectorize** | External tool (OSS) | Auto-embed rows and keep vectors in sync via background jobs | `CREATE EXTENSION vectorize CASCADE;` (self-hosted, superuser) or a standalone HTTP server for managed DBs | PostgreSQL License | Needs pgvector, pgmq, pg_cron | Community repo (ChuckHend/pg_vectorize), originally Tembo |
| **pg_stat_statements** | Native (contrib) | Find slow / frequent vector queries | `shared_preload_libraries = 'pg_stat_statements'` + `CREATE EXTENSION` | PostgreSQL License | All supported PG | PostgreSQL Global Development Group |
| **pg_prewarm** | Native (contrib) | Load HNSW index pages into `shared_buffers` after restart | `CREATE EXTENSION pg_prewarm;` | PostgreSQL License | All supported PG | PostgreSQL Global Development Group |
| **pg_trgm / built-in FTS** | Native (contrib / core) | Keyword side of hybrid search (combine with vector rank via RRF) | `CREATE EXTENSION pg_trgm;` / `tsvector` is core | PostgreSQL License | All supported PG | PostgreSQL Global Development Group |
| **pgaudit** | External tool (OSS) | Audit who read/changed embedding tables | Package + `shared_preload_libraries` | PostgreSQL License | Per-PG-major builds | pgaudit project |
| **pg_partman** | External tool (OSS) | Automate time/brand partitions of embedding tables | `CREATE EXTENSION pg_partman;` | PostgreSQL License | PG 14+ (5.x) ⚠️ VERIFY in its README | pgpartman project |
| **Citus** | External tool (OSS) | Shard embedding tables across nodes (each shard has its own HNSW) | Package + `shared_preload_libraries` | AGPL-3.0 | Per-PG-major builds ⚠️ VERIFY in the Citus release notes | Microsoft |
| **PgBouncer** | External tool (OSS) | Connection pooling for many short search requests | OS package | ISC | Any PG | PgBouncer project |
| **pgBackRest** | External tool (OSS) | Physical backups/PITR (avoids rebuilding HNSW on restore) | OS package | MIT | PG 10+ ⚠️ VERIFY in its user guide | pgBackRest project |
| **pgvector-python** | Client library | Register `vector` with psycopg/asyncpg/SQLAlchemy/Django | `pip install pgvector` | MIT | Python 3.11+ | pgvector project |
| **pgvector-node** | Client library | node-postgres, Prisma, Drizzle, Knex, Sequelize helpers (also Deno and Bun) | `npm install pgvector` | MIT | Node 22+ | pgvector project |
| **pgvector-go** | Client library | pgx / database/sql / GORM / Bun support | `go get github.com/pgvector/pgvector-go` | MIT | Go modules | pgvector project |
| **pgvector-java** | Client library | JDBC / Spring / Hibernate types | Maven `com.pgvector:pgvector` | MIT | Java 8+ | pgvector project |
| **pgvector-dotnet** | Client library | Npgsql / EF Core types | NuGet `Pgvector`, `Pgvector.EntityFrameworkCore` | MIT | .NET 6+, .NET Standard 2.0, .NET Framework 4.6.2 | pgvector project |
| **LangChain PGVector** | External tool (OSS) | Vector store adapter for RAG apps | `pip install langchain-postgres` | MIT | Needs pgvector | LangChain |
| **LlamaIndex PGVectorStore** | External tool (OSS) | Vector store adapter for RAG apps | `pip install llama-index-vector-stores-postgres` | MIT | Needs pgvector | LlamaIndex |
| **Managed Postgres with pgvector** (RDS/Aurora, Cloud SQL/AlloyDB, Azure Flexible Server, Supabase, Neon) | Managed-service only | Hosted Postgres where `CREATE EXTENSION vector` is allow-listed | Console / `CREATE EXTENSION vector;` | Commercial service | pgvector version varies by provider ⚠️ VERIFY in [issue #54](https://github.com/pgvector/pgvector/issues/54) or the provider's docs | Each cloud provider |

> **Beginner tip:** start with only **pgvector + pg_stat_statements + PgBouncer**. Add pgvectorscale or Citus only when you have measured that one node with HNSW is not enough.

**Official docs:** [pgvector README](https://github.com/pgvector/pgvector) · [pgvectorscale](https://github.com/timescale/pgvectorscale) · [PostgreSQL contrib modules](https://www.postgresql.org/docs/current/contrib.html)

---

## M. Production Configuration Profiles

Every profile below is a **starting point to validate with load tests** (recall@10 and p95 latency on your own data), not a final answer. FoodRun's example workload: menu-item and support-ticket embeddings, 1,536 dimensions unless stated.

### M.1 Local development

**Assumptions:** laptop, Docker, < 100k vectors, one developer.

```conf
# postgresql.conf (or docker -c flags)
shared_buffers = 512MB
maintenance_work_mem = 512MB
max_parallel_maintenance_workers = 2
```
```sql
CREATE INDEX ON menu_items USING hnsw (embedding vector_cosine_ops);  -- defaults m=16, ef_construction=64
```

**What changed:** almost nothing; default index options. **Trade-offs:** fast to set up; numbers here say nothing about production latency.

### M.2 Small production

**Assumptions:** 4 vCPU / 16 GB RAM, ≤ 1 M vectors, ≤ 50 QPS search, managed Postgres.

```conf
shared_buffers = 4GB                 # ~25% RAM
effective_cache_size = 12GB
maintenance_work_mem = 2GB           # session-level for index builds is fine too
max_parallel_maintenance_workers = 3
work_mem = 32MB
```
```sql
ALTER DATABASE foodrun SET hnsw.ef_search = 60;
```

**What changed:** memory sized so the whole HNSW index (~6–8 GB for 1 M × 1,536 `vector`) mostly lives in cache. **Trade-offs:** if the index outgrows RAM, latency jumps; switch to `halfvec` (M.6/M.7 ideas) before buying hardware.

### M.3 Medium production

**Assumptions:** 8–16 vCPU / 64 GB, 1–10 M vectors, 100–300 QPS, PgBouncer in front, 1 replica.

```conf
shared_buffers = 16GB
effective_cache_size = 48GB
maintenance_work_mem = 8GB
max_parallel_maintenance_workers = 7
max_connections = 200                # app talks to PgBouncer, not Postgres directly
```
```sql
-- halfvec index to halve memory; keep full vector column for re-rank if needed
CREATE INDEX CONCURRENTLY menu_items_emb_hnsw
  ON menu_items USING hnsw ((embedding::halfvec(1536)) halfvec_cosine_ops)
  WITH (m = 16, ef_construction = 100);
ALTER ROLE search_api SET hnsw.ef_search = 80;
```

**What changed:** halfvec index, higher `ef_construction`, per-role `ef_search` (pooler-safe). **Trade-offs:** queries must use the same `::halfvec(1536)` expression or the index is ignored.

### M.4 High-throughput search

**Assumptions:** 500+ QPS, latency SLO p95 < 50 ms, read replicas.

```conf
# on replicas
shared_buffers = 25% RAM
hot_standby_feedback = on            # avoid query cancels; watch primary bloat
max_standby_streaming_delay = 30s
```
```sql
ALTER ROLE search_api SET hnsw.ef_search = 40;   -- lower = faster, lower recall
SELECT pg_prewarm('menu_items_emb_hnsw');         -- after every restart
```

**What changed:** fan search out to replicas, prewarm, keep `ef_search` as low as recall allows. **Trade-offs:** replicas lag the primary (new menu items appear seconds later); `hot_standby_feedback` can bloat the primary.

### M.5 Read-heavy

**Assumptions:** embeddings updated nightly, searched all day; 90%+ reads.

```conf
autovacuum_vacuum_scale_factor = 0.05
random_page_cost = 1.1               # SSD
```
```sql
CREATE INDEX ... USING hnsw (...) WITH (m = 24, ef_construction = 200);  -- slower build, better graph
ALTER ROLE search_api SET hnsw.ef_search = 64;
```

**What changed:** spend build time once at night for a better graph and higher recall at the same `ef_search`. **Trade-offs:** bigger index (m=24 is roughly 1.4× the m=16 size. ⚠️ VERIFY: this is an estimate, so build both on a sample and compare), longer nightly build window.

### M.6 Write-heavy

**Assumptions:** continuous inserts (new tickets, new menu items), thousands of vectors per minute.

```conf
maintenance_work_mem = 4GB
autovacuum_vacuum_cost_limit = 2000
autovacuum_naptime = 15s
max_wal_size = 16GB
checkpoint_timeout = 15min
```
```sql
-- batch inserts with COPY; keep m modest so each insert touches fewer neighbours
CREATE INDEX ... USING hnsw ((embedding::halfvec(1536)) halfvec_cosine_ops) WITH (m = 12, ef_construction = 64);
```

**What changed:** cheaper inserts (smaller `m`), aggressive autovacuum so dead tuples don't slow HNSW scans, bigger WAL budget. **Trade-offs:** lower recall per `ef_search`; partition by time so old partitions stop changing.

### M.7 Analytics / batch similarity

**Assumptions:** nightly "find similar items for every item" jobs, exact answers preferred, few concurrent users.

```sql
SET max_parallel_workers_per_gather = 8;
SET work_mem = '256MB';
SET enable_indexscan = off;          -- force exact (sequential) scan for exact kNN in this session only
SELECT a.item_id, b.item_id, a.embedding <=> b.embedding AS dist
FROM menu_items a
CROSS JOIN LATERAL (
  SELECT item_id, embedding FROM menu_items b
  WHERE b.brand_id = a.brand_id AND b.item_id <> a.item_id
  ORDER BY a.embedding <=> b.embedding LIMIT 5) b;
```

**What changed:** exact scans with parallel workers, run on a replica or off-peak. **Trade-offs:** O(n²) per partition; restrict by `brand_id` or use the index (approximate) for big sets.

**Official docs:** [pgvector: HNSW](https://github.com/pgvector/pgvector#hnsw) · [pgvector: Performance](https://github.com/pgvector/pgvector#performance) · [PostgreSQL: Resource Consumption](https://www.postgresql.org/docs/current/runtime-config-resource.html)

---

## N. Troubleshooting & Common Issues

Each issue follows **Symptom → Diagnose → Root causes → Fix → Prevent**. Generic PostgreSQL detail lives in the [PostgreSQL guide](../../sql/postgresql/02-architecture-guide.md); here we focus on what changes when vectors are involved.

### N.1 Connection exhaustion
- **Symptom:** `FATAL: sorry, too many clients already` / `remaining connection slots are reserved`.
- **Diagnose:** `SELECT state, count(*) FROM pg_stat_activity GROUP BY state;`
- **Root causes:** each search request opens its own connection; RAG workers hold connections while waiting on the embedding API.
- **Fix:** put PgBouncer (transaction mode) in front; get the embedding **before** taking a DB connection.
- **Prevent:** pool size per app = small fixed number; alert at 80% of `max_connections`.

### N.2 High CPU
- **Symptom:** CPU near 100% during search peaks.
- **Diagnose:** `pg_stat_statements` ordered by `total_exec_time`; `EXPLAIN (ANALYZE, BUFFERS)` on the top vector query.
- **Root causes:** sequential scan (index not used), `ef_search` too high, exact distance on millions of rows, parallel index build during peak.
- **Fix:** make the query use the index (N.13), lower `ef_search`, move builds off-peak.
- **Prevent:** load test with recall + latency targets before raising `ef_search`.

### N.3 High memory
- **Symptom:** OOM kills, swap, index build fails.
- **Diagnose:** `SELECT pg_size_pretty(pg_relation_size('menu_items_emb_hnsw'));` vs RAM; check `maintenance_work_mem` × parallel workers.
- **Root causes:** HNSW bigger than RAM; huge `maintenance_work_mem` on several sessions at once; high `work_mem` × many connections.
- **Fix:** halfvec or binary-quantised index; set big `maintenance_work_mem` only in the build session.
- **Prevent:** capacity rule from E.1; one index build at a time.

### N.4 Disk saturation
- **Symptom:** high IO wait, latency spikes after restart.
- **Diagnose:** `pg_statio_user_indexes` (`idx_blks_read` vs `idx_blks_hit`); OS `iostat`.
- **Root causes:** index not in cache, random reads of graph pages, WAL bursts during bulk load.
- **Fix:** `pg_prewarm`, more RAM, halfvec, faster disks; spread bulk loads.
- **Prevent:** monitor index cache hit ratio (target > 99% for hot search indexes).

### N.5 Slow queries
- **Symptom:** p95 search latency over SLO.
- **Diagnose:** `EXPLAIN (ANALYZE, BUFFERS)`; look for `Seq Scan`, `Sort`, huge `Buffers: shared read`.
- **Root causes:** missing/unused index, filters that remove most index results, cold cache, too-high `ef_search`.
- **Fix:** see F.5–F.7; add B-tree index on filter column; partial index per hot brand; iterative scans for filtered queries.
- **Prevent:** keep a benchmark query set in CI and track latency per release.

### N.6 Lock contention
- **Symptom:** inserts wait; `CREATE INDEX` blocks writes.
- **Diagnose:** `SELECT * FROM pg_locks l JOIN pg_stat_activity a USING (pid) WHERE NOT granted;`
- **Root causes:** plain `CREATE INDEX` / `REINDEX` takes a lock that blocks writes.
- **Fix:** use `CREATE INDEX CONCURRENTLY` / `REINDEX INDEX CONCURRENTLY`.
- **Prevent:** run DDL through a migration tool with `lock_timeout` set (e.g. `SET lock_timeout = '5s'`).

### N.7 Replication lag
- **Symptom:** new menu items not found on replicas; lag alerts.
- **Diagnose:** `SELECT client_addr, replay_lag FROM pg_stat_replication;`
- **Root causes:** big bulk loads and index builds create lots of WAL; replica busy with long queries.
- **Fix:** throttle bulk loads; build indexes in off-peak windows; scale replica.
- **Prevent:** alert on `replay_lag`; route "just written" reads to primary.

### N.8 Cache misses
- **Symptom:** first queries after restart/failover are slow.
- **Diagnose:** low `idx_blks_hit / (idx_blks_hit + idx_blks_read)` for the HNSW index.
- **Root causes:** cold `shared_buffers` and OS cache.
- **Fix:** `SELECT pg_prewarm('<index_name>');` after start; `pg_prewarm.autoprewarm = on`.
- **Prevent:** warm replicas before putting them in the load balancer.

### N.9 Connection leaks
- **Symptom:** connection count grows until N.1 happens; many `idle in transaction`.
- **Diagnose:** `SELECT pid, state, now()-state_change FROM pg_stat_activity WHERE state LIKE 'idle in%';`
- **Root causes:** app code forgets to close/return connections, especially on embedding-API errors.
- **Fix:** `idle_in_transaction_session_timeout = '60s'`; use context managers / `try ... finally`.
- **Prevent:** pool metrics (checked-out vs idle) in dashboards.

### N.10 Excessive indexing
- **Symptom:** slow inserts, large disk use, long vacuums.
- **Diagnose:** `SELECT indexrelname, idx_scan, pg_size_pretty(pg_relation_size(indexrelid)) FROM pg_stat_user_indexes WHERE relname='menu_items';`
- **Root causes:** HNSW for every distance function "just in case"; both HNSW and IVFFlat on same column.
- **Fix:** keep one vector index per column + operator actually used; drop indexes with `idx_scan = 0`.
- **Prevent:** review index list in every schema migration.

### N.11 Poor partitioning
- **Symptom:** every search touches all partitions; huge single HNSW index.
- **Diagnose:** `EXPLAIN` shows all partitions scanned (no pruning).
- **Root causes:** partition key not in `WHERE`; too many tiny partitions each with its own graph.
- **Fix:** partition by a key the queries always filter on (e.g. `brand_id` list or hash); include it in queries.
- **Prevent:** design partitions from the query pattern, not from the table size alone.

### N.12 Unnecessary background jobs
- **Symptom:** CPU/IO busy at night or all day without user traffic.
- **Diagnose:** `pg_stat_activity` where `backend_type` is autovacuum worker or app jobs; `pg_cron.job_run_details` if used.
- **Root causes:** re-embedding unchanged rows; nightly full `REINDEX` that isn't needed; vectorizer jobs polling too often.
- **Fix:** re-embed only rows whose text hash changed; `REINDEX` only when recall drops.
- **Prevent:** store `content_hash` next to each embedding (see H.6).

### N.13 pgvector: index not used (wrong operator or opclass)
- **Symptom:** `EXPLAIN` shows `Seq Scan` + `Sort` for `ORDER BY embedding <-> $1 LIMIT 10`.
- **Diagnose:** compare operator in query vs opclass in `\d menu_items` (`vector_cosine_ops` needs `<=>`; `vector_l2_ops` needs `<->`; `vector_ip_ops` needs `<#>`).
- **Root causes:** operator/opclass mismatch; missing `LIMIT`; `ORDER BY` on an expression (e.g. `1 - (a <=> b)`) instead of the raw operator; expression index on `::halfvec` but query uses plain column.
- **Fix:** `ORDER BY embedding <=> $1 LIMIT 10` exactly matching the index; compute `1 - distance` in the `SELECT` list only.
- **Prevent:** add an `EXPLAIN` assertion test for the main search query.

### N.14 pgvector: filtered search returns too few rows
- **Symptom:** asked for 10 results with `WHERE brand_id = 42`, got 3 (or 0).
- **Diagnose:** run without filter and count how many of the top `ef_search` rows match the filter.
- **Root causes:** HNSW returns `ef_search` candidates first, then the filter removes most of them.
- **Fix:** `SET hnsw.iterative_scan = relaxed_order;` (0.8.0+), raise `hnsw.ef_search`, partial index per hot brand, or partition by brand.
- **Prevent:** test filtered queries with your most selective filters, not just the common case.

### N.15 pgvector: slow HNSW build
- **Symptom:** `CREATE INDEX` runs for hours; NOTICE `hnsw graph no longer fits into maintenance_work_mem`.
- **Diagnose:** `SELECT phase, blocks_done, blocks_total FROM pg_stat_progress_create_index;`
- **Root causes:** `maintenance_work_mem` too small, no parallel workers, building before bulk load instead of after.
- **Fix:** load data first, then `SET maintenance_work_mem = '8GB'; SET max_parallel_maintenance_workers = 7;` and build.
- **Prevent:** document build time per million rows; schedule builds.

### N.16 pgvector: IVFFlat recall drift
- **Symptom:** recall gets worse months after creating an IVFFlat index.
- **Diagnose:** recall check from F.4 against exact results.
- **Root causes:** lists were trained on early data; new data has a different distribution; `lists` too small for current row count.
- **Fix:** `REINDEX INDEX CONCURRENTLY` (retrains centroids); set `lists ≈ rows/1000` (≤ 1 M rows) or `√rows` (> 1 M); raise `ivfflat.probes`.
- **Prevent:** prefer HNSW for changing data; schedule recall checks.

### N.17 pgvector: vacuum slow on HNSW tables
- **Symptom:** autovacuum runs for a long time on the embeddings table; dead tuples pile up.
- **Diagnose:** `SELECT relname, n_dead_tup, last_autovacuum FROM pg_stat_user_tables WHERE relname='menu_items';`
- **Root causes:** vacuuming HNSW has to repair the graph around deleted nodes; frequent `UPDATE` of embedding rows.
- **Fix:** `REINDEX INDEX CONCURRENTLY` then `VACUUM` (the pgvector README: "Vacuuming can take a while for HNSW indexes. Speed it up by reindexing first"); store embeddings in a separate table so non-vector updates don't create dead vector tuples.
- **Prevent:** avoid updating embeddings that didn't change; partition by time and drop old partitions instead of deleting rows.

### N.18 Anti-patterns

| Anti-pattern | Why it hurts | Do instead |
|---|---|---|
| Mixing embedding models in one column | Distances between different models are meaningless | One column/table per model + `model_version` column |
| Not normalising and using `<#>` expecting cosine | Wrong ranking | Use `<=>` with `vector_cosine_ops`, or normalise then use `<#>` |
| `SELECT *` with the vector in every search | Moves KBs per row to the app | Select only IDs/text; fetch vectors only when needed |
| `SET hnsw.ef_search` through a transaction pooler | Leaks to other clients or is lost | `SET LOCAL` inside a transaction, or `ALTER ROLE ... SET` |
| Building the index before the bulk load | Much slower overall | Load, then build |
| Storing 3,072-dim `vector` and indexing directly | Above HNSW limit of 2,000 dims for `vector` | `halfvec` (≤ 4,000) index, or reduce dimensions |
| Treating ANN results as exact | Missing a correct answer silently | Measure recall; re-rank or exact scan when it matters |

**Official docs:** [pgvector: Troubleshooting](https://github.com/pgvector/pgvector#troubleshooting) · [pgvector: Filtering](https://github.com/pgvector/pgvector#filtering) · [PostgreSQL: Monitoring Stats](https://www.postgresql.org/docs/current/monitoring-stats.html)

---

## O. Quick Reference

### O.1 Admin commands

```sql
-- Extension
CREATE EXTENSION IF NOT EXISTS vector;
SELECT extversion FROM pg_extension WHERE extname = 'vector';
ALTER EXTENSION vector UPDATE;

-- Indexes
CREATE INDEX CONCURRENTLY <index_name> ON <table> USING hnsw (<column> vector_cosine_ops) WITH (m = 16, ef_construction = 64);
CREATE INDEX CONCURRENTLY <index_name> ON <table> USING ivfflat (<column> vector_l2_ops) WITH (lists = 100);
REINDEX INDEX CONCURRENTLY <index_name>;
SELECT phase, round(100.0 * blocks_done / nullif(blocks_total, 0), 1) AS pct FROM pg_stat_progress_create_index;

-- Sizes
SELECT pg_size_pretty(pg_relation_size('<index_name>'));
SELECT pg_size_pretty(pg_total_relation_size('<table>'));

-- Search knobs (session / transaction / role)
SET hnsw.ef_search = 80;
SET LOCAL hnsw.iterative_scan = relaxed_order;
ALTER ROLE <role> SET ivfflat.probes = 10;

-- Cache
SELECT pg_prewarm('<index_name>');

-- Index usage
SELECT indexrelname, idx_scan FROM pg_stat_user_indexes WHERE relname = '<table>';
```

### O.2 Top 20 parameters

| # | Parameter | Level | Starting point | Why it matters |
|---|---|---|---|---|
| 1 | `m` (HNSW) | Index option | 16 | Graph links per node: recall vs size/build time |
| 2 | `ef_construction` (HNSW) | Index option | 64–200 | Build quality vs build time |
| 3 | `hnsw.ef_search` | GUC | 40–100 | Query recall vs latency |
| 4 | `hnsw.iterative_scan` | GUC | `relaxed_order` for filtered queries | Keeps scanning until enough rows pass filters |
| 5 | `hnsw.max_scan_tuples` | GUC | 20000 (default) | Upper bound for iterative scans |
| 6 | `lists` (IVFFlat) | Index option | rows/1000 (≤1 M), √rows (>1 M) | Cluster count |
| 7 | `ivfflat.probes` | GUC | √lists | Query recall vs latency |
| 8 | `ivfflat.iterative_scan` | GUC | `relaxed_order` when filtering | Same idea as HNSW |
| 9 | `maintenance_work_mem` | PG | As large as fits for build session | Fast HNSW builds |
| 10 | `max_parallel_maintenance_workers` | PG | cores − 1 for build session | Parallel index build |
| 11 | `shared_buffers` | PG | ~25% RAM | Keeps index pages hot |
| 12 | `effective_cache_size` | PG | ~75% RAM | Planner chooses index scans |
| 13 | `work_mem` | PG | 16–64 MB | Sorts in exact/re-rank queries |
| 14 | `max_parallel_workers_per_gather` | PG | 2–8 | Exact scans & analytics |
| 15 | `random_page_cost` | PG | 1.1 on SSD | Planner cost of index access |
| 16 | `max_connections` | PG | Small; pool in front | Memory per backend |
| 17 | `autovacuum_vacuum_scale_factor` | PG | 0.05 for busy tables | Dead tuples in HNSW tables |
| 18 | `max_wal_size` | PG | 4–16 GB for bulk loads | Fewer checkpoints during loads |
| 19 | `idle_in_transaction_session_timeout` | PG | 60s | Stops leaked transactions |
| 20 | Column type (`vector`/`halfvec`/`bit`) | Schema | `halfvec` for large sets | Halves memory; dimension limits |

### O.3 Checklists

**Performance**
- [ ] Query uses `ORDER BY <col> <op> $1 LIMIT k` with operator matching the opclass
- [ ] `EXPLAIN` shows the HNSW/IVFFlat index
- [ ] Recall@10 measured against exact search (target agreed, e.g. ≥ 0.95)
- [ ] `ef_search` / `probes` chosen from a latency–recall curve
- [ ] Filtered queries tested with iterative scan or partial indexes
- [ ] HNSW index fits in RAM (or halfvec/BQ used)

**Production readiness**
- [ ] Index built after bulk load, with `CONCURRENTLY` for live tables
- [ ] PgBouncer (or equivalent) in front; pool sizes documented
- [ ] Replica(s) and failover tested; prewarm after failover
- [ ] Physical backups (pgBackRest / managed snapshots) + restore tested
- [ ] `model_version` stored with each embedding; re-embed plan documented

**Security**
- [ ] Search role has `SELECT` only on needed columns
- [ ] Loader role separate from search role
- [ ] RLS for multi-tenant data (e.g. `brand_id`)
- [ ] TLS enforced (`hostssl` in `pg_hba.conf` / provider setting)
- [ ] Embeddings treated as sensitive (they can leak source text)

**Monitoring**
- [ ] p50/p95/p99 search latency per query type
- [ ] Index cache hit ratio for vector indexes
- [ ] `pg_stat_statements` top vector queries reviewed weekly
- [ ] Replication lag, connections, dead tuples alerts
- [ ] Scheduled recall check job

**Cost**
- [ ] Unused vector indexes dropped (`idx_scan = 0`)
- [ ] halfvec / reduced dimensions evaluated
- [ ] Re-embedding only changed rows (`content_hash`)
- [ ] Replicas sized to actual QPS
- [ ] Old partitions dropped / archived

**Official docs:** [pgvector README](https://github.com/pgvector/pgvector) · [PostgreSQL: Server Configuration](https://www.postgresql.org/docs/current/runtime-config.html)

---

## Sources

- pgvector README and CHANGELOG — https://github.com/pgvector/pgvector
- pgvector client libraries — https://github.com/pgvector (pgvector-python, pgvector-node, pgvector-go, pgvector-java, pgvector-dotnet)
- PostgreSQL documentation (current) — https://www.postgresql.org/docs/current/
  - Resource consumption — https://www.postgresql.org/docs/current/runtime-config-resource.html
  - CREATE INDEX / REINDEX — https://www.postgresql.org/docs/current/sql-createindex.html · https://www.postgresql.org/docs/current/sql-reindex.html
  - Monitoring statistics — https://www.postgresql.org/docs/current/monitoring-stats.html
  - pg_prewarm — https://www.postgresql.org/docs/current/pgprewarm.html
  - pg_stat_statements — https://www.postgresql.org/docs/current/pgstatstatements.html
  - Row security policies — https://www.postgresql.org/docs/current/ddl-rowsecurity.html
- PgBouncer documentation — https://www.pgbouncer.org/config.html
- pgBackRest user guide — https://pgbackrest.org/user-guide.html
- pgvectorscale — https://github.com/timescale/pgvectorscale
- postgres_exporter — https://github.com/prometheus-community/postgres_exporter

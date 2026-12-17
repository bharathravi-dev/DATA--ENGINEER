# pgvector — Architecture, Configuration & Efficiency Guide

> Commands reference: [../pgvector.md](../pgvector.md)
> Versions covered: pgvector 1.0.0 (released 2026-12-08) and the 0.8.x line (0.8.4 or later recommended; 0.8.7 is the last 0.8 release as of this date), on PostgreSQL 15–19. pgvector 1.0 needs PostgreSQL 15 or later; 0.8.x also ran on 13–14, which are end-of-life. Older lines (0.5–0.7) appear only to explain when a feature arrived.
> Editions / services: the open-source extension (PostgreSQL License) on self-managed PostgreSQL, plus the managed services that ship it: Amazon RDS for PostgreSQL and Aurora PostgreSQL, Azure Database for PostgreSQL Flexible Server, Google Cloud SQL for PostgreSQL, AlloyDB for PostgreSQL, Supabase, Neon and others (list: [pgvector issue #54](https://github.com/pgvector/pgvector/issues/54)).
> Last verified: 2026-12-17 (pgvector README and CHANGELOG at v1.0.0; provider versions only where marked — everything else carries `⚠️ VERIFY`)

**How to read this guide.** Every feature carries one label:
`Native` (in pgvector or core PostgreSQL) · `Native (paid edition / license)` · `Managed-service only` (exists only in a cloud service, e.g. AlloyDB ScaNN) · `External tool (OSS)` · `External tool (commercial)`.
"Default" always means the documented out-of-the-box value. "Starting point" is a rule of thumb to begin load testing from, never a promise of the best value.

pgvector is an extension, not a separate database. Everything about the PostgreSQL server itself — process model, WAL, autovacuum, `pg_hba.conf`, PgBouncer, backups, upgrades — is covered in depth in the [PostgreSQL guide](../../sql/postgresql/README.md). This guide only summarises those topics and then focuses on what changes when a table holds embeddings: big rows that live in TOAST, approximate-nearest-neighbour (ANN) indexes that are memory-hungry to build and expensive to vacuum, and queries whose speed and accuracy are both tunable.

The running example is **FoodRun**, the made-up food-delivery app used throughout this handbook. The [commands file](../pgvector.md) uses tiny 3-number vectors so you can see the maths. This guide assumes real ones: 1,536-dimension text embeddings on these tables.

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

Each client connection is a PostgreSQL backend process. A vector query runs inside that one process, optionally helped by parallel workers for an exact (sequential) scan. HNSW and IVFFlat index **scans** are not parallel; index **builds** are (0.6.0+ for HNSW). Details: [PostgreSQL guide A.2](../../sql/postgresql/README.md#a2-process-model-process-per-connection).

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
2. Every index on the table gets an entry. For **HNSW** this means a graph insert: find the neighbours of the new vector (a search with `ef_construction` candidates), link it in, and update the neighbours' lists. That is far more work than a B-tree insert. Expect inserts into a table with an HNSW index to be several times slower than without one. ⚠️ VERIFY the exact ratio on your hardware.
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
- pgvector 1.0.0 added asynchronous I/O for index scans, using PostgreSQL 18's AIO subsystem (`io_method`). ⚠️ VERIFY which scan types benefit and whether it needs PG18+.
- Exact (no index) search is a sequential scan of heap and TOAST; it parallelises well.

### A.8 Index structures

| Index | Label | Structure | Build needs data? | Supports | Index dimension limits |
|---|---|---|---|---|---|
| HNSW | Native (0.5.0+) | Multi-layer proximity graph; every element stores a copy of the vector plus neighbour lists (`m` per layer, `2*m` on layer 0) | No — can be created on an empty table | `vector`, `halfvec`, `bit`, `sparsevec` | vector 2,000 · halfvec 4,000 · bit 64,000 · sparsevec 1,000 non-zero |
| IVFFlat | Native | k-means centroids + one inverted list per centroid holding full vectors | **Yes** — centroids are trained on existing rows | `vector`, `halfvec`, `bit` (Hamming) | vector 2,000 · halfvec 4,000 · bit 64,000 |
| B-tree / GIN / BRIN | Native (core) | For filter columns (`restaurant_id`, `city`, `created_at`) and full-text (`tsvector`) | — | — | — |
| ScaNN (`alloydb_scann`) | Managed-service only (AlloyDB, AlloyDB Omni) | Tree + quantization | Yes | `vector` | ⚠️ VERIFY |
| StreamingDiskANN (`pgvectorscale`) | External tool (OSS) | Disk-resident Vamana graph + statistical binary quantization | No | `vector` | ⚠️ VERIFY |

The dimension limits come from the 8 KB page: an index tuple (vector copy plus links) must fit on one page.

### A.9 Transactions, MVCC and vacuum

Vector rows follow normal MVCC: readers never block writers, and a search sees a consistent snapshot. Two consequences are specific to ANN indexes:

- An index scan can return tuples that are invisible to your snapshot (deleted or not yet committed). The executor discards them after the heap check, which is another way to get fewer than `LIMIT` rows.
- `VACUUM` on an HNSW index must **repair the graph**: for every deleted element, find the elements that pointed to it and give them new neighbours. That is expensive. The pgvector README suggests `REINDEX INDEX CONCURRENTLY` first, then `VACUUM`, when a large share of rows is dead. 0.8.3 fixed a possible HNSW index corruption during vacuum, and 0.8.4 fixed more vacuum/insert issues — a strong reason to run 0.8.4+ if you are on 0.8.x.
- pgvector 1.0.0 reports vacuum progress for its indexes (`SET client_min_messages = DEBUG` then `VACUUM`).

Postgres-wide vacuum, freezing and wraparound: [PostgreSQL guide F.10](../../sql/postgresql/README.md#f10-vacuum-bloat-and-freezing).

### A.10 Replication and distribution

- pgvector indexes are WAL-logged, so physical (streaming) replicas carry the same indexes and can serve search. Point-in-time recovery works as usual.
- Logical replication copies row data; each subscriber builds its **own** indexes and must have the extension installed (same or compatible version).
- There is no built-in sharding. Options are list/hash partitioning on one node, read replicas, Citus (External tool (OSS)), or PgDog (External tool (OSS)) — see section G.

### A.11 Releases and supported PostgreSQL versions

| pgvector | Released | Highlights | PostgreSQL |
|---|---|---|---|
| 1.0.0 | 2026-12-08 | HNSW iterative scans **on by default**; IVFFlat default probes becomes `sqrt(lists)`; asynchronous I/O for indexes; vacuum progress for indexes; `vector_dims` for `sparsevec`; pgvector GUCs shown in `EXPLAIN (SETTINGS)` | 15+ (dropped 13 and 14) |
| 0.8.7 | 2026-10-01 | Fixed an IVFFlat build buffer overflow and an `avg` issue | ⚠️ VERIFY (13–18 at least) |
| 0.8.5–0.8.6 | 2026-07 | Lower IVFFlat build memory for small tables; fixes | ⚠️ VERIFY |
| 0.8.4 | 2026-06-30 | HNSW vacuum/insert fixes; IVFFlat build could exceed `maintenance_work_mem` | ⚠️ VERIFY |
| 0.8.3 | 2026-06-17 | Fixed possible **HNSW index corruption during vacuum**; fixed a PG18 performance regression | ⚠️ VERIFY |
| 0.8.1 | 2025-09-04 | PostgreSQL 18 support; faster `binary_quantize` | 13–18 |
| 0.8.0 | 2024-10-30 | Iterative index scans; better cost estimates for filtered queries | 13–17 (dropped 12) |
| 0.7.0 | 2024-04-29 | `halfvec`, `sparsevec`, `bit` indexing, `binary_quantize`, Hamming/Jaccard, `l2_normalize`, `subvector`, HNSW L1 | 12–16 |
| 0.6.0 | 2024-01-29 | Parallel HNSW builds; `vector` storage changed to `EXTERNAL` | 12–16 (dropped 11) |
| 0.5.0 | 2023-08 | HNSW index | ⚠️ VERIFY |

> ⚠️ Danger: if you are on 0.8.0–0.8.2 and run HNSW indexes with deletes, upgrade to 0.8.4 or later (or 1.0.0) before your next big vacuum. Run `ALTER EXTENSION vector UPDATE;` after installing the new binaries, then consider `REINDEX INDEX CONCURRENTLY` on HNSW indexes that were vacuumed under the old version. ⚠️ VERIFY whether the release notes require a reindex for your case.

### A.12 Deployment models

| Model | Label | pgvector version control | Notes |
|---|---|---|---|
| Self-managed VM / bare metal | Native | You choose (packages or source) | Full control of `maintenance_work_mem`, `shared_buffers`, parallel workers |
| Kubernetes (CloudNativePG, other operators) | External tool (OSS) | Image you build or pick | See B.6 |
| Amazon RDS / Aurora PostgreSQL | Managed-service only | Provider picks per minor engine version | 0.8.0 available since Nov 2024 (RDS) / Apr 2025 (Aurora); newer ⚠️ VERIFY |
| Azure Database for PostgreSQL Flexible Server | Managed-service only | Provider | Must allow-list `vector` in `azure.extensions` |
| Google Cloud SQL | Managed-service only | Provider | ⚠️ VERIFY current version |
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
- The build uses `-march=native` by default for speed. For portable binaries (an image built on one CPU and run on another), build with `make OPTFLAGS=""`. ⚠️ VERIFY the exact flag name in the current README "Installation notes".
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
| Managed service | Parameter group / server parameters | Not every provider exposes `hnsw.*` as a server parameter; use database/role/session scope instead. ⚠️ VERIFY per provider |

Server files: `SHOW config_file;` and `SHOW hba_file;`. Full list of locations: [PostgreSQL guide B.3](../../sql/postgresql/README.md#b3-config-file-locations).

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

Note: the PostgreSQL 18+ official images changed the default data directory layout (`/var/lib/postgresql/<major>/docker`). ⚠️ VERIFY the volume path for the tag you use.

### B.6 Kubernetes notes

- **CloudNativePG** (External tool (OSS), Apache 2.0) runs PostgreSQL clusters; pgvector must be in the image. Options: build an image `FROM ghcr.io/cloudnative-pg/postgresql:<major>` and `apt install postgresql-<major>-pgvector`, or, on PostgreSQL 18+, mount the extension as an image volume using `extension_control_path` (CloudNativePG "extensions" support). ⚠️ VERIFY which CloudNativePG images already bundle pgvector.
- Declare the extension in the operator's `Database` resource (`spec.extensions`) or in a post-init SQL file. ⚠️ VERIFY field names for your operator version.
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


# PostgreSQL — Architecture, Configuration & Efficiency Guide

> Commands reference: [01-commands.md](01-commands.md)
> Versions covered: PostgreSQL 15–18 in depth; PostgreSQL 19 (19.0 released 2026-11-19) covered for the changes that affect operations · Editions / services: open-source PostgreSQL (one edition, PostgreSQL License), Amazon RDS for PostgreSQL, Amazon Aurora PostgreSQL (incl. Serverless v2), Azure Database for PostgreSQL – Flexible Server, Google Cloud SQL for PostgreSQL, Google AlloyDB, plus notes on Neon and Supabase
> Last verified: 2026-12-12

**How to read this guide.** The command file ([01-commands.md](01-commands.md)) shows *how to use* PostgreSQL (psql, SQL features, basic admin). This guide shows *how to run it well*: how it is built, what to configure, and how to get the most work from the least hardware. Defaults below were checked against the PostgreSQL 18 and 19 documentation on postgresql.org. The live server is always the final source of truth:

```sql
SELECT name, setting, unit, context, boot_val, reset_val, source, pending_restart
FROM pg_settings
WHERE name = '<parameter_name>';
```

`context` tells you how a change takes effect: `postmaster` = restart required · `sighup` = reload (`SELECT pg_reload_conf();`) · `superuser` / `user` = can be set per session or per role/database with `SET` / `ALTER ROLE ... SET` (dynamic) · `backend` / `superuser-backend` = fixed at connection start · `internal` = read-only.

**Version note.** PostgreSQL 19.0 is three weeks old at the time of writing. For new production clusters, PostgreSQL 18 is the conservative choice until 19 has had one or two minor releases; plan 19 for the next upgrade cycle. PostgreSQL 14 reached end of life on 2026-11-12, and PostgreSQL 15 is supported until November 2027.

---

## ⚡ Efficiency at a Glance

| Lever | What it saves | Type | Where configured | Section |
|---|---|---|---|---|
| PgBouncer in **transaction** pooling mode | Backend processes and their RAM (each connection is a full OS process); lets 5,000 clients share ~50 server connections | External tool (OSS) | `pgbouncer.ini` | [D](#d-connection-management--pooling) |
| Keep `max_connections` low (behind a pooler) | Per-backend memory, lock-table and snapshot overhead; CPU context switching | Native | `postgresql.conf` (restart) | [C](#c-configuration-reference), [D](#d-connection-management--pooling) |
| `idle_in_transaction_session_timeout` | Stops idle-in-transaction sessions that hold locks and block vacuum (which causes bloat and wasted disk) | Native | `postgresql.conf` / `ALTER ROLE` | [D](#d-connection-management--pooling) |
| `shared_buffers` + OS page cache sized together | RAM double-buffering; disk reads | Native | `postgresql.conf` (restart) | [E](#e-caching--resource-optimization) |
| Per-table autovacuum tuning | Table/index bloat (disk, cache and I/O wasted on dead rows); emergency anti-wraparound vacuums | Native | `postgresql.conf`, `ALTER TABLE ... SET (autovacuum_*)` | [F](#f-performance-tuning), [K](#k-maintenance--administration) |
| `pg_stat_statements` + fix the top 10 queries | CPU and I/O: usually a few queries use most of the server | Native (contrib extension) | `shared_preload_libraries` | [J](#j-monitoring--observability) |
| Drop unused / duplicate indexes | Disk, write amplification (WAL), buffer cache space, vacuum time | Native | SQL (`pg_stat_user_indexes`) | [H](#h-resource-utilization--cost-optimization) |
| Declarative partitioning + drop old partitions | Replaces huge `DELETE`s (WAL, bloat, vacuum) with instant `DROP`/`DETACH`; partition pruning cuts scans | Native (+ pg_partman, OSS) | DDL | [F](#f-performance-tuning) |
| Checkpoint & WAL tuning (`max_wal_size`, `checkpoint_timeout`, `wal_compression`) | Write I/O (fewer full-page images), WAL volume, replica/archive bandwidth and storage | Native | `postgresql.conf` (reload) | [C](#c-configuration-reference) |
| Asynchronous I/O (`io_method`, PG 18+) | Faster sequential/bitmap scans and vacuum on the same hardware | Native (18+) | `postgresql.conf` (restart) | [C](#c-configuration-reference) |
| Read replicas for read-only traffic | Moves reads off the primary so the primary can be smaller | Native (streaming replication) | `primary_conninfo`, `standby.signal` | [G](#g-scalability--high-availability) |
| `max_slot_wal_keep_size` / `idle_replication_slot_timeout` (18+) | Stops abandoned replication slots from filling the disk with WAL | Native | `postgresql.conf` (reload) | [G](#g-scalability--high-availability), [N](#n-troubleshooting--anti-patterns) |
| `statement_timeout` / `transaction_timeout` (17+) / `temp_file_limit` per role | Caps runaway queries (CPU, temp disk) | Native | `ALTER ROLE ... SET` | [H](#h-resource-utilization--cost-optimization) |
| LZ4/ZSTD compression (`default_toast_compression`, `wal_compression`) | Disk and WAL bytes for large values; CPU cost is small with LZ4 | Native (build option) | `postgresql.conf` / column DDL | [H](#h-resource-utilization--cost-optimization) |
| Incremental backups (`summarize_wal`, `pg_basebackup --incremental`, PG 17+) or pgBackRest | Backup storage and backup window | Native (17+) / External tool (OSS) | `postgresql.conf`, backup tool | [K](#k-maintenance--administration) |
| Stop / pause idle managed instances (RDS/Azure stop, Aurora Serverless v2 min capacity, Neon scale-to-zero) | Compute cost of dev/test databases that sit idle | Managed-service only | Cloud console / CLI | [H](#h-resource-utilization--cost-optimization) |
| Right-size with `pg_stat_io`, `pg_stat_database`, `pg_stat_bgwriter`/`pg_stat_checkpointer` | Over-provisioned vCPU/RAM/IOPS | Native | SQL | [H](#h-resource-utilization--cost-optimization) |
| `huge_pages` on Linux | Page-table memory and TLB misses for large `shared_buffers` | Native (OS setting needed) | `postgresql.conf` + `vm.nr_hugepages` | [B](#b-installation--environment-configuration), [C](#c-configuration-reference) |
| Built-in PgBouncer / managed proxies (Azure Flexible Server PgBouncer, RDS Proxy, Supabase Supavisor) | Same as PgBouncer, without running it yourself | Managed-service only | Cloud server parameters | [D](#d-connection-management--pooling) |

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

A PostgreSQL **cluster** (also called an *instance*) is one server process tree that manages one data directory (`PGDATA`). A cluster holds many **databases**; each database holds **schemas**; schemas hold tables, indexes, views and functions. A client connects to exactly one database at a time.

```mermaid
flowchart TB
    subgraph Clients
        APP["App servers / drivers"]
        POOL["PgBouncer (optional, external)"]
    end
    APP --> POOL
    APP -. "direct (no pooler)" .-> PM
    POOL --> PM

    subgraph Server["PostgreSQL instance (one OS process per connection)"]
        PM["postmaster (listens on port 5432)"]
        PM -- "fork()" --> B1["backend process (1 per connection)"]
        PM -- "fork()" --> B2["backend process"]
        PM --> BG["background workers: checkpointer, background writer, WAL writer, autovacuum launcher + workers, stats, I/O workers (18+), logical replication launcher, archiver"]
        PM --> WS["walsender (1 per replica / CDC slot)"]

        subgraph SHM["Shared memory"]
            SB["shared_buffers (8 kB pages)"]
            WB["WAL buffers"]
            LT["lock table, proc array, CLOG / SLRU caches"]
        end
        B1 <--> SHM
        B2 <--> SHM
        BG <--> SHM
        B1 -. "private: work_mem, maintenance_work_mem, temp_buffers, plan cache" .-> B1
    end

    SB <-->|"read / write pages via OS page cache"| DATA[("Data files: base/, global/ (heap + index files, 1 GB segments)")]
    WB -->|"sequential write + fsync at commit"| WAL[("pg_wal/ (16 MB WAL segments)")]
    WAL -->|"archive_command / archive_library"| ARCH[("WAL archive (S3, NFS, pgBackRest repo)")]
    WS -->|"streaming replication"| REP["Standby / read replica"]
    WS -->|"logical decoding"| CDC["Logical subscriber / Debezium"]
```

### A.2 Process model (process-per-connection)

- **postmaster**: the parent process. It listens for connections, and for each one it `fork()`s a new **backend** process. If a backend crashes, the postmaster resets all backends and runs crash recovery, because shared memory may be corrupt.
- **One backend per connection.** Each backend is a full OS process with its own private memory (typically a few MB idle, much more while sorting or hashing). This is the single most important architectural fact for capacity planning: **connections are expensive**. Thousands of mostly idle connections waste RAM, make snapshot creation slower (each new snapshot scans the process array), and increase context switching. This is why an external pooler such as PgBouncer is standard practice ([section D](#d-connection-management--pooling)).
- **Background processes** (visible in `pg_stat_activity.backend_type`):

| Process | Job |
|---|---|
| checkpointer | Writes all dirty buffers to disk at each checkpoint so old WAL can be recycled |
| background writer | Trickles dirty buffers to disk ahead of demand so backends rarely write themselves |
| walwriter | Flushes WAL buffers periodically (matters for `synchronous_commit = off`) |
| autovacuum launcher / workers | Removes dead row versions, freezes old transaction IDs, refreshes statistics |
| startup (standby / recovery) | Replays WAL during crash recovery and continuously on a standby |
| walsender / walreceiver | Streaming and logical replication |
| archiver | Copies completed WAL segments to the archive |
| logical replication launcher / apply workers | Logical replication subscribers |
| io worker (PG 18+) | Performs asynchronous reads when `io_method = worker` (the default) |
| parallel workers | Helpers for parallel query, parallel index build and parallel vacuum |

### A.3 Storage engine and on-disk format

PostgreSQL has **one built-in storage engine**: the **heap** (an unordered table file) plus separate index files. (The Table Access Method API lets extensions add others, e.g. columnar storage from Citus or Hydra; these are external.)

- **Pages.** All data files are arrays of 8 kB pages (block size is fixed at compile time; 8 kB in all standard builds). Each table and index is stored as files of up to 1 GB ("segments") under `PGDATA/base/<database_oid>/`.
- **Forks.** Each relation has a main fork, a **free space map** (`_fsm`, where free space is) and a **visibility map** (`_vm`, which pages contain only rows visible to everyone; this lets vacuum skip pages and lets index-only scans skip heap visits).
- **TOAST** (The Oversized-Attribute Storage Technique). Values larger than about 2 kB are compressed (`pglz`, or `lz4` if built with it) and/or moved to a side table. Large JSONB or text columns live mostly in TOAST.
- **Data checksums** detect silent storage corruption. `initdb` enables them **by default from PostgreSQL 18**; before 18 you had to pass `--data-checksums`. They can be enabled offline on an existing cluster with `pg_checksums --enable` (cluster must be shut down).

### A.4 MVCC, the write path and why vacuum exists

PostgreSQL uses **MVCC** (multi-version concurrency control): readers never block writers and writers never block readers.

1. An `UPDATE` does **not** overwrite the row. It writes a **new row version** (tuple) and marks the old one as expired by the updating transaction ID (XID). A `DELETE` only marks the row as expired.
2. Every change is first written to the **WAL** (write-ahead log) in WAL buffers. At `COMMIT`, the WAL up to the commit record is flushed (`fsync`) to `pg_wal/` (unless `synchronous_commit = off`). Only then is the commit acknowledged. This makes commits fast (sequential WAL writes) and durable.
3. The changed data page stays **dirty in `shared_buffers`**. The background writer and the checkpointer write it to the data file later.
4. A **checkpoint** guarantees all changes up to a point are in the data files. After a checkpoint, the first change to any page writes a **full-page image** into WAL (`full_page_writes`) to protect against torn pages. Frequent checkpoints therefore inflate WAL volume.
5. Old row versions ("dead tuples") stay until **VACUUM** removes them and records the space in the FSM. Vacuum also **freezes** old XIDs: XIDs are 32-bit and wrap around after ~2 billion transactions, so old rows must be marked frozen before that. If vacuum cannot keep up, you get **bloat** (wasted space) and, in the worst case, a forced shutdown to prevent wraparound.
6. **HOT updates** (heap-only tuples): if no indexed column changes and the new version fits on the same page, PostgreSQL skips index updates entirely. A lower table `fillfactor` (e.g. 80–90) leaves room for HOT updates on update-heavy tables.

### A.5 Read path and query lifecycle

1. **Parse**: SQL text → parse tree (syntax check).
2. **Analyze / rewrite**: resolve names, apply views and rules, row-level security policies.
3. **Plan / optimize**: the cost-based planner enumerates join orders, join methods (nested loop, hash, merge), scan methods (sequential, index, index-only, bitmap) and parallelism, using **statistics** from `ANALYZE` (`pg_statistic`, viewable as `pg_stats`). With more than `geqo_threshold` (default 12) FROM items it switches to the genetic optimizer.
4. **Execute**: the executor pulls rows through the plan tree. Pages are read from `shared_buffers`; on a miss, from the OS page cache; on a miss there, from disk. From PG 18, reads for sequential scans, bitmap heap scans and vacuum can be issued **asynchronously** (`io_method`).
5. **JIT**: for expensive queries (`jit_above_cost`), expressions can be compiled with LLVM. JIT is **on by default in 15–18 and off by default from 19**.

Prepared statements skip steps 1–2 on re-execution and may reuse a **generic plan** after 5 executions if it is not much worse than custom plans (`plan_cache_mode = auto`).

### A.6 Memory areas

| Area | Scope | Sized by | Notes |
|---|---|---|---|
| Shared buffers | Shared | `shared_buffers` | Main data page cache. Allocated at start. |
| WAL buffers | Shared | `wal_buffers` | Default auto = 1/32 of shared_buffers, capped at 16 MB (one segment) |
| Lock table | Shared | `max_locks_per_transaction` × (`max_connections` + `max_prepared_transactions`) | Raise for many partitions/tables per transaction |
| Work memory | Per operation, per backend | `work_mem` (× `hash_mem_multiplier` for hashes) | A query can use several multiples (each sort/hash node, each parallel worker) |
| Maintenance memory | Per maintenance operation | `maintenance_work_mem`, `autovacuum_work_mem` | VACUUM, CREATE INDEX, ALTER TABLE ADD FOREIGN KEY |
| Temp buffers | Per session | `temp_buffers` | Only for temporary tables |
| Catalog / plan caches | Per backend | Not directly configurable | Grows with the number of objects touched; large for many-partition schemas |
| OS page cache | Kernel | Whatever RAM is left | PostgreSQL relies on it heavily ("double buffering") |

### A.7 I/O model

- PostgreSQL uses **buffered I/O** through the OS page cache (no `O_DIRECT` for data files in production builds; `debug_io_direct` exists for development only).
- **PG 15–17:** synchronous reads, with `posix_fadvise` prefetch hints for bitmap heap scans (`effective_io_concurrency`). PG 17 added streaming read APIs internally.
- **PG 18+:** **asynchronous I/O (AIO)**. `io_method = worker` (default; a pool of I/O worker processes), `io_uring` (Linux, needs a build with liburing), or `sync` (old behaviour). PG 19 makes the worker pool self-sizing (`io_min_workers` / `io_max_workers`).
- WAL is written sequentially and flushed with `wal_sync_method` (default `fdatasync` on Linux).

### A.8 Index structures

B-tree (default; equality, range, sorting, uniqueness; deduplication since PG 13; **skip scan** on multicolumn indexes from PG 18), Hash, GiST (geometry, ranges, nearest-neighbour), SP-GiST (partitioned search trees, e.g. IP ranges, quadtrees), GIN (JSONB, arrays, full-text search, trigram), BRIN (block-range summaries for huge, naturally ordered tables). Extensions add more (pgvector HNSW / IVFFlat, bloom). Details and when to use each: [section F](#f-performance-tuning).

### A.9 Transactions, isolation and consistency

- Isolation levels: `READ COMMITTED` (default), `REPEATABLE READ` (snapshot isolation), `SERIALIZABLE` (Serializable Snapshot Isolation, SSI: may abort transactions with SQLSTATE `40001`, so clients must retry). `READ UNCOMMITTED` behaves as READ COMMITTED.
- Fully ACID on a single node. Durability depends on `fsync`, `synchronous_commit`, `full_page_writes` and storage honesty about flushes.
- Two-phase commit (`PREPARE TRANSACTION`) exists but is off by default (`max_prepared_transactions = 0`); leftover prepared transactions block vacuum.

### A.10 Replication and distribution model

- **Physical (streaming) replication**: standbys replay the primary's WAL byte-for-byte. Whole-cluster, same major version, read-only standbys (hot standby). Asynchronous by default; synchronous via `synchronous_standby_names`.
- **Logical replication**: publish/subscribe of row changes per table, across major versions and platforms. Used for zero-downtime upgrades, CDC (Debezium) and partial replication.
- **Sharding**: **not built in**. Options: application-level sharding, Citus (extension; also Azure Database for PostgreSQL Elastic Clusters), or foreign tables with `postgres_fdw` + partitioning (limited).
- **Failover**: not built in. PostgreSQL provides `pg_promote()` / `pg_ctl promote`; orchestration comes from Patroni, CloudNativePG, repmgr, pg_auto_failover or the managed service.

### A.11 Deployment models

| Model | Examples | Notes |
|---|---|---|
| Self-managed VM / bare metal | PGDG packages + Patroni + PgBouncer + pgBackRest | Full control; you own HA, backups, upgrades |
| Container | Official `postgres` Docker image | Fine for dev/CI; production needs persistent volumes and an operator |
| Kubernetes operator | CloudNativePG, Crunchy PGO, Zalando postgres-operator, StackGres, Percona Operator | Operator handles failover, backups, rolling updates |
| Managed cloud | Amazon RDS for PostgreSQL, Aurora PostgreSQL, Azure Database for PostgreSQL – Flexible Server, Cloud SQL for PostgreSQL, AlloyDB | No superuser; some parameters locked; HA/backups/patching provided |
| Serverless / branching | Aurora Serverless v2, Neon, Supabase | Compute scales with load (some to zero); storage billed separately |

**Official docs:** [Architectural fundamentals](https://www.postgresql.org/docs/current/tutorial-arch.html) · [Database physical storage](https://www.postgresql.org/docs/current/storage.html) · [MVCC](https://www.postgresql.org/docs/current/mvcc.html) · [WAL internals](https://www.postgresql.org/docs/current/wal-intro.html) · [Index types](https://www.postgresql.org/docs/current/indexes-types.html) · [High availability](https://www.postgresql.org/docs/current/high-availability.html) · [Versioning policy](https://www.postgresql.org/support/versioning/)

---

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Command / where | Notes |
|---|---|---|
| PGDG APT repo (Debian/Ubuntu) | see below | Recommended over distro packages: every supported major version, prompt minor releases |
| PGDG YUM/DNF repo (RHEL, Rocky, Alma, Fedora) | see below | Disable the distro's built-in `postgresql` module first on RHEL 8/9 |
| Homebrew (macOS, dev) | `brew install postgresql@18` | Dev only |
| Postgres.app / EDB installer (macOS/Windows) | GUI installers | Dev/desktop |
| Docker | `docker run postgres:18` | Official image on Docker Hub |
| Kubernetes | CloudNativePG (`kubectl apply` of the operator manifest or Helm chart) | See B.6 |
| Managed | RDS / Aurora / Azure Flexible Server / Cloud SQL / AlloyDB | Console, CLI or Terraform |
| Source | `./configure` or Meson, then `make`/`ninja` | Needed for custom build flags (e.g. `--with-liburing`) |

**Debian / Ubuntu (PGDG):**

```bash
sudo apt install -y postgresql-common
sudo /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh   # adds the PGDG repo
sudo apt install -y postgresql-18                               # contrib modules (pg_stat_statements etc.) ship in this package
# Debian wrappers: one config dir per version+cluster
pg_lsclusters
sudo pg_ctlcluster 18 main restart
```

**RHEL / Rocky / Alma 9 (PGDG):**

```bash
sudo dnf install -y https://download.postgresql.org/pub/repos/yum/reporpms/EL-9-x86_64/pgdg-redhat-repo-latest.noarch.rpm
sudo dnf -qy module disable postgresql
sudo dnf install -y postgresql18-server postgresql18-contrib
sudo /usr/pgsql-18/bin/postgresql-18-setup initdb
sudo systemctl enable --now postgresql-18
```

### B.2 Version management

- **Minor releases** (e.g. 18.6 → 18.7) are bug/security fixes only, released at least quarterly. Apply them promptly: install the new binaries and restart. No dump/restore needed. Always read the release notes: some minors ask you to reindex certain indexes.
- **Major releases** (yearly, around September–November) change the on-disk format and need `pg_upgrade`, dump/restore, or logical replication ([section K](#k-maintenance--administration)).
- Each major is supported for **5 years**. Current: 19 (to 2031), 18 (to Nov 2030), 17 (to Nov 2029), 16 (to Nov 2028), 15 (to Nov 2027).
- Debian/Ubuntu run several majors side by side (`pg_lsclusters`, `pg_upgradecluster`). RHEL packages install into `/usr/pgsql-<major>/`.

### B.3 Config file locations

| Platform | `postgresql.conf` / `pg_hba.conf` | Data directory (`PGDATA`) |
|---|---|---|
| Debian/Ubuntu (PGDG) | `/etc/postgresql/<major>/<cluster>/` | `/var/lib/postgresql/<major>/<cluster>/` |
| RHEL family (PGDG) | `/var/lib/pgsql/<major>/data/` | `/var/lib/pgsql/<major>/data/` |
| Homebrew (Apple Silicon) | `/opt/homebrew/var/postgresql@<major>/` | same |
| Docker official image | `/var/lib/postgresql/data/` for 17 and older images; for 18+ images `PGDATA` is `/var/lib/postgresql/<major>/docker` (e.g. `/var/lib/postgresql/18/docker`) and the declared volume is `/var/lib/postgresql` | same |
| Managed services | Not accessible: use parameter groups / server parameters / flags | — |

Find them on any server:

```sql
SHOW config_file;        -- postgresql.conf
SHOW hba_file;           -- pg_hba.conf (client authentication)
SHOW ident_file;         -- pg_ident.conf (OS user to DB role maps)
SHOW data_directory;
SELECT * FROM pg_file_settings WHERE error IS NOT NULL;   -- syntax errors in config files
```

`ALTER SYSTEM SET ...` writes to `postgresql.auto.conf` in `PGDATA`, which is read **after** `postgresql.conf` and wins. Pick one method per team; mixing both is a common source of "my change did nothing". `ALTER SYSTEM` can be disabled with `allow_alter_system = off` (PG 17+), useful when configuration is managed by Patroni/Ansible.

### B.4 Environment variables

| Variable | Used by | Purpose |
|---|---|---|
| `PGDATA` | server, `pg_ctl` | Data directory |
| `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER` | libpq clients (psql, pg_dump…) | Default connection target |
| `PGPASSWORD` | libpq | Password (avoid; visible to `ps` on some systems; prefer `~/.pgpass` with mode 0600) |
| `PGPASSFILE` | libpq | Alternative path to the password file |
| `PGSSLMODE`, `PGSSLROOTCERT` | libpq | TLS mode (`verify-full` in production) and CA file |
| `PGAPPNAME` | libpq | Sets `application_name` (shows in `pg_stat_activity`) |
| `PGOPTIONS` | libpq | Per-session GUCs, e.g. `PGOPTIONS='-c statement_timeout=5min'` |
| `PGSERVICE` / `PGSERVICEFILE` | libpq | Named connection profiles in `pg_service.conf` |
| `POSTGRES_PASSWORD`, `POSTGRES_USER`, `POSTGRES_DB`, `POSTGRES_INITDB_ARGS` | Docker image only | Bootstrap the container on first start |

### B.5 Docker Compose example (dev / CI)

```yaml
# docker-compose.yml: PostgreSQL 18 + PgBouncer for local development
services:
  db:
    image: postgres:18
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: <dev_password>
      POSTGRES_DB: appdb
      POSTGRES_INITDB_ARGS: "--auth-host=scram-sha-256"
    command:
      - "postgres"
      - "-c"
      - "shared_buffers=512MB"
      - "-c"
      - "shared_preload_libraries=pg_stat_statements"
      - "-c"
      - "log_min_duration_statement=250ms"
    shm_size: "1g"            # Docker's 64 MB /dev/shm default is too small for parallel query
    ports: ["5432:5432"]
    volumes:
      - pgdata:/var/lib/postgresql    # 18+ images. For 17 and older use pgdata:/var/lib/postgresql/data (a mount at /var/lib/postgresql does NOT persist data on those images)
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      retries: 10

  pgbouncer:
    image: <pgbouncer_image>   # e.g. a maintained community image; the PgBouncer project publishes no official image (pgbouncer.org/install.html covers source builds only)
    depends_on: [db]
    ports: ["6432:6432"]
    volumes:
      - ./pgbouncer.ini:/etc/pgbouncer/pgbouncer.ini:ro
      - ./userlist.txt:/etc/pgbouncer/userlist.txt:ro

volumes:
  pgdata:
```

### B.6 Kubernetes notes

- **CloudNativePG** (CNCF project, Apache 2.0) is the most widely used open-source operator today. It manages PostgreSQL with its own instance manager (no Patroni), streaming replication, automated failover, backups to object storage (via the Barman Cloud plugin), declarative `Pooler` resources (PgBouncer), rolling minor updates, and three documented major-upgrade paths: logical dump/restore into a new cluster (offline), native logical replication into a new cluster (online, blue/green), and in-place offline upgrades with `pg_upgrade` (check the docs for the operator version you run).
- **Crunchy Postgres for Kubernetes (PGO)**: Patroni + pgBackRest + PgBouncer.
- **Zalando postgres-operator**: Patroni-based (Spilo image).
- **StackGres**, **Percona Operator for PostgreSQL**: also available.
- K8s-specific rules: use a `StatefulSet`-style volume per instance with a storage class that honours `fsync`; set memory **requests = limits** to avoid OOM kills; size `/dev/shm` (an `emptyDir` with `medium: Memory`) for parallel query; keep the pooler as a separate Deployment close to the app; use `PodDisruptionBudget`s and anti-affinity across zones.

### B.7 Kernel and OS settings (Linux)

```bash
# /etc/sysctl.d/30-postgresql.conf  (starting points; validate per host)
vm.swappiness = 1                      # prefer dropping cache over swapping
vm.overcommit_memory = 2               # avoid the OOM killer hitting the postmaster
vm.overcommit_ratio = 80               # with 2: tune so CommitLimit ≈ RAM - safety margin
vm.dirty_background_bytes = 67108864   # 64 MB: start writeback early, avoid write bursts
vm.dirty_bytes = 536870912             # 512 MB
vm.nr_hugepages = <pages>              # see huge pages below
```

- **Huge pages.** With `shared_buffers` of several GB, huge pages cut page-table memory and TLB misses. Calculate the need with the server stopped:
  ```bash
  postgres -D "$PGDATA" -C shared_memory_size_in_huge_pages   # PG 15+
  ```
  Set `vm.nr_hugepages` to that number (plus a margin), then `huge_pages = on` (fail if unavailable) or `try` (default). **Disable Transparent Huge Pages** (`never`) for PostgreSQL hosts.
- **OOM killer.** If you cannot use `vm.overcommit_memory = 2`, protect the postmaster with `OOMScoreAdjust=-1000` in the systemd unit and set `PG_OOM_ADJUST_FILE=/proc/self/oom_score_adj` so children reset to 0.
- **Filesystem:** XFS or ext4 with `noatime`. Put `pg_wal` on a separate volume when WAL write latency matters.
- **Limits:** raise `nofile` for the postgres user if `max_connections` × `max_files_per_process` could approach the limit.

### B.8 Dev / staging / prod differences

| Topic | Dev | Staging | Prod |
|---|---|---|---|
| Durability | `fsync` may be off in throwaway CI only | Same as prod | `fsync = on`, `full_page_writes = on`, checksums on |
| Logging | Log everything (`log_statement = all`) | `log_min_duration_statement` low (e.g. 100ms) | Threshold-based + `pg_stat_statements` + `auto_explain` sampling |
| Connections | Direct | Through the same pooler as prod | Pooler, low `max_connections` |
| Data | Synthetic | Masked production-like volume | Real |
| Backups | None | Restore tests run here | PITR + verified restores |
| Config | Small memory | **Same parameters as prod** scaled by RAM | Change-controlled (Patroni DCS / Ansible / Terraform) |

> ⚠️ Danger: `fsync = off` (and `full_page_writes = off`) can make the whole cluster unrecoverable after an OS crash or power loss, not just lose recent commits. Use only for disposable test databases you can rebuild from scratch. If you only want faster commits with bounded loss, use `synchronous_commit = off` instead (section C).

### B.9 Config validation commands

```bash
# Print the effective value of a parameter without starting the server (server must be stopped,
# or use it on a copy; for runtime-computed values like shared_memory_size it must be stopped)
postgres -D "$PGDATA" -C shared_buffers
postgres -D "$PGDATA" -C shared_memory_size            # PG 15+: total shared memory needed
postgres -D "$PGDATA" -C shared_memory_size_in_huge_pages

# Check the server is accepting connections
pg_isready -h <host> -p 5432

# Show the control file (checkpoint location, checksums on/off, WAL level, timeline)
pg_controldata "$PGDATA"
```

```sql
-- After editing postgresql.conf / pg_hba.conf, check for errors BEFORE reloading
SELECT sourcefile, sourceline, name, setting, applied, error
FROM pg_file_settings WHERE error IS NOT NULL OR NOT applied;

SELECT * FROM pg_hba_file_rules WHERE error IS NOT NULL;   -- pg_hba.conf errors
SELECT * FROM pg_ident_file_mappings WHERE error IS NOT NULL; -- PG 15+

SELECT pg_reload_conf();                                     -- apply sighup-level changes

-- Which changed parameters still need a restart?
SELECT name, setting FROM pg_settings WHERE pending_restart;

-- Everything not at its default, and where it came from
SELECT name, setting, unit, source, sourcefile
FROM pg_settings WHERE source NOT IN ('default', 'override') ORDER BY name;
```

**Official docs:** [Installation](https://www.postgresql.org/download/) · [PGDG APT](https://wiki.postgresql.org/wiki/Apt) · [PGDG YUM](https://yum.postgresql.org/) · [Server setup and kernel resources](https://www.postgresql.org/docs/current/kernel-resources.html) · [Setting parameters](https://www.postgresql.org/docs/current/config-setting.html) · [pg_settings](https://www.postgresql.org/docs/current/view-pg-settings.html) · [Docker official image](https://hub.docker.com/_/postgres) · [CloudNativePG](https://cloudnative-pg.io/documentation/current/)

---

## C. Configuration Reference

**How to read the tables.** *Default* is what PostgreSQL ships with (checked against the 18 and 19 docs; earlier values noted). *Starting point* is a rule to begin load testing from, not a guaranteed best value. *Change scope* uses the `pg_settings.context` values: **restart** (`postmaster`), **reload** (`sighup`), **session** (`user`: any role can `SET` it, and it can be set per role/database), **session (superuser)** (`superuser`: superuser or a role granted `SET` on that parameter). Sizes without a unit are interpreted in the parameter's base unit (shown in `pg_settings.unit`), so always write units explicitly (`'256MB'`, `'5min'`).

Managed services: most parameters below are exposed through a **parameter group** (RDS/Aurora), **server parameters** (Azure) or **database flags** (Cloud SQL/AlloyDB). Some are `not configurable (managed)` (e.g. `fsync`, `wal_level` on some services, `data_directory`, `archive_command`), and some defaults differ from community defaults (RDS, for example, sets `shared_buffers` from a formula on instance memory).

```sql
-- Three ways to change a parameter (pick one per team)
ALTER SYSTEM SET work_mem = '32MB';             -- writes postgresql.auto.conf; then reload or restart
SELECT pg_reload_conf();
ALTER ROLE reporting SET work_mem = '256MB';    -- per role (applies at next login)
ALTER DATABASE analytics SET jit = on;          -- per database
SET work_mem = '512MB';                         -- this session only
SET LOCAL statement_timeout = '30s';            -- this transaction only
```

### C.1 Memory

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `shared_buffers` | PostgreSQL's own page cache | 8 kB blocks | `128MB` (15–19; initdb may pick lower) | ~25% of RAM on a dedicated host; rarely above ~40% | restart | Cache hit ratio, checkpoint write volume | Always on a production server | Too large → less OS cache, longer checkpoints, slower `DROP TABLE` scans on very large values |
| `huge_pages` | Use huge pages for shared memory | enum `try`/`on`/`off` | `try` | `on` once `vm.nr_hugepages` is set (fail fast if missing) | restart | Page-table RAM, TLB misses | `shared_buffers` ≥ ~8 GB | `on` refuses to start if pages are not available |
| `work_mem` | Memory per sort / hash / bitmap operation before spilling to temp files | kB | `4MB` | `(RAM − shared_buffers) × 0.5 ÷ (expected active queries × ~3)`; then raise per role for reporting | session | Sort/hash speed, temp file I/O | `log_temp_files` shows spills | Multiplies per node and per parallel worker: too high → OOM |
| `hash_mem_multiplier` | Extra multiple of `work_mem` allowed for hash tables | multiplier | `2.0` (15+) | 2.0; 4.0 if hash aggregates/joins spill but sorts do not | session | Hash join/agg spills | Hash-heavy analytics | More RAM per hash node |
| `maintenance_work_mem` | Memory for VACUUM, CREATE INDEX, ADD FOREIGN KEY | kB | `64MB` | ~5% of RAM, typically 512 MB–2 GB | session | Index build and vacuum speed | Large tables | Up to one allocation per maintenance worker; before PG 17, VACUUM used at most 1 GB of it |
| `autovacuum_work_mem` | Same as above, for autovacuum workers | kB | `-1` (use `maintenance_work_mem`) | 256 MB–1 GB; total = value × `autovacuum_max_workers` | reload | Vacuum passes over indexes | Big tables vacuum slowly | RAM × workers |
| `effective_cache_size` | Planner's estimate of total cache (shared_buffers + OS cache). Not an allocation | 8 kB blocks | `4GB` | 50–75% of RAM | session | Index vs seq scan choice | Always set to match the host | Too high → over-optimistic index plans |
| `temp_buffers` | Per-session cache for temporary tables | 8 kB blocks | `8MB` | Default; raise only for temp-table-heavy ETL | session (before first temp table use) | Temp table speed | ETL using temp tables | Per session |
| `logical_decoding_work_mem` | Memory for decoding before spilling to disk (CDC) | kB | `64MB` | 64–256 MB; check `pg_stat_replication_slots.spill_bytes` | session | CDC throughput | Debezium/logical slots spill | Per walsender |
| `max_locks_per_transaction` | Size of the shared lock table | count | `64` (15–18); `128` in 19 with changed accounting (double old values to keep the same capacity) | Raise when queries touch hundreds of partitions or `pg_dump` fails with "out of shared memory" | restart | Shared memory | Many partitions / big schemas | Small shared memory cost |

```ini
# postgresql.conf: memory for a dedicated 64 GB host (starting point, validate with load tests)
shared_buffers = 16GB                 # ~25% of RAM
huge_pages = on                       # after setting vm.nr_hugepages
effective_cache_size = 44GB           # ~70% of RAM
work_mem = 32MB                       # OLTP; raise per role for reporting
hash_mem_multiplier = 2.0
maintenance_work_mem = 2GB
autovacuum_work_mem = 1GB             # × autovacuum_max_workers
```

### C.2 CPU and parallelism

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `max_worker_processes` | Pool of background worker slots (parallel query, logical replication, extensions) | count | `8` | ≥ `max_parallel_workers` + logical replication workers + extension workers (e.g. TimescaleDB, pg_cron) | restart | Upper bound for all workers | More vCPUs or extensions that need workers | Slots only; little cost |
| `max_parallel_workers` | Max parallel workers active at once | count | `8` | ≈ number of vCPUs (OLTP: vCPUs ÷ 2) | session | CPU share used by parallelism | Analytics on large hosts | Parallel queries can starve OLTP |
| `max_parallel_workers_per_gather` | Workers per parallel plan node | count | `2` | OLTP: 2 (or 0 for pure short-query OLTP); analytics: vCPUs ÷ 4 to vCPUs ÷ 2 | session | Single-query speed | Large scans/aggregations | Each worker also gets its own `work_mem` |
| `max_parallel_maintenance_workers` | Workers for CREATE INDEX (B-tree, BRIN; GIN from 18) and VACUUM index phase | count | `2` | 2–8 for large index builds, set per session | session | Index build time | Big index builds in maintenance windows | CPU and I/O spike |
| `parallel_setup_cost` / `parallel_tuple_cost` | Planner cost of starting workers / passing rows | planner cost units | `1000` / `0.1` | Defaults | session | When parallelism is chosen | Rarely | — |
| `min_parallel_table_scan_size` | Smallest table considered for parallel scan | 8 kB blocks | `8MB` | Default | session | Parallel plan threshold | Rarely | — |
| `jit` | Allow LLVM JIT compilation | boolean | `on` (15–18); **`off` (19)** | OLTP: `off`; analytics: `on` per database/role | session | Planning + compile time vs execution time | JIT time shows up in `EXPLAIN ANALYZE` on short queries | Compilation overhead (tens–hundreds of ms) |
| `jit_above_cost` | Cost above which JIT is used | planner cost units | `100000` | Raise (e.g. 500000+) if JIT fires on medium queries | session | Same | Same | — |

```ini
# postgresql.conf: 16 vCPU OLTP host
max_worker_processes = 16
max_parallel_workers = 8
max_parallel_workers_per_gather = 2
max_parallel_maintenance_workers = 4
jit = off                    # OLTP; enable per analytics role/database
```

### C.3 Connections

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `max_connections` | Max concurrent client connections (each = one process) | count | `100` (initdb may lower) | Behind a pooler: ~2–4 × vCPUs + headroom for admin/replication tools; without a pooler, budget RAM per connection | restart | RAM, lock table size, snapshot cost | Almost always (usually *down* if a pooler is used) | Too high → memory pressure and contention; too low → "too many clients" |
| `superuser_reserved_connections` | Slots kept for superusers | count | `3` | 3–5 | restart | Emergency access | Always keep >0 | Reduces app slots |
| `reserved_connections` | Slots kept for roles with `pg_use_reserved_connections` (16+) | count | `0` (16+) | 2–5 for monitoring/ops roles | restart | Monitoring can still connect when full | PG 16+ | Reduces app slots |
| `listen_addresses` | Interfaces to listen on | list | `localhost` | Specific private IPs; `'*'` only behind a firewall | restart | Network exposure | Any remote access | — |
| `port` | TCP port | — | `5432` | 5432 | restart | — | Multiple clusters per host | — |

On a standby, `max_connections` (and `max_worker_processes`, `max_wal_senders`, `max_prepared_transactions`, `max_locks_per_transaction`) must be **≥ the primary's value** or the standby will not accept queries.

### C.4 Workers and asynchronous I/O

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `io_method` | How async I/O is performed | enum `worker`/`io_uring`/`sync` | `worker` (18+); n/a before 18 | `worker`; try `io_uring` on Linux builds with liburing after testing | restart | Scan and vacuum throughput | I/O-bound scans | `io_uring` needs kernel and build support; `sync` = pre-18 behaviour |
| `io_workers` | Number of I/O worker processes | count | `3` (18 only; removed in 19) | ~¼ of vCPUs for I/O-heavy hosts; watch `pg_aios` | reload | Read parallelism | Many concurrent scans | Extra processes |
| `io_min_workers` / `io_max_workers` | Self-sizing I/O worker pool | count | `2` / `8` (19+) | Defaults; raise max on large I/O-bound hosts | reload | Same | PG 19 | — |
| `io_combine_limit` | Max size of one combined read | 8 kB blocks | `128kB` (17+) | Default | session | Read efficiency | Rarely | Capped by `io_max_combine_limit` (18+, restart) |
| `effective_io_concurrency` | Concurrent read-ahead per scan | count | `16` (18+); `1` (15–17) | SSD/NVMe: 100–256 (15–17); 18+: default then test higher; per-tablespace override possible | session | Bitmap heap scan and (18+) other async reads | Fast storage | Too high on HDD wastes I/O |
| `maintenance_io_concurrency` | Same, for maintenance work | count | `16` (18+); `10` (15–17) | As above | session | Vacuum / recovery prefetch | Fast storage | — |
| `random_page_cost` | Planner cost of a random page read (vs 1.0 sequential) | planner cost units | `4.0` | SSD/NVMe: 1.1–1.5; cloud network disks: 1.1–2.0 | session (also per tablespace) | Index vs seq-scan decisions | Any SSD-based host | Too low → index scans where seq scans would win |

### C.5 Disk, WAL and checkpoints

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `wal_level` | How much information WAL carries | enum `minimal`/`replica`/`logical` | `replica` | `replica`; `logical` if you use logical replication / CDC (PG 19 can enable logical decoding automatically when needed) | restart | WAL volume | Replication/CDC | `logical` adds some WAL |
| `max_wal_size` | Soft WAL size that triggers a checkpoint | MB | `1GB` | Size so ≥90% of checkpoints are time-triggered: ≈ WAL generated per `checkpoint_timeout` × 1.5 (commonly 4–64 GB) | reload | Checkpoint frequency, WAL FPI volume | `checkpoints_req` high in `pg_stat_checkpointer` (17+) / `pg_stat_bgwriter` (≤16) | Longer crash recovery, more disk for `pg_wal` |
| `min_wal_size` | WAL kept for recycling | MB | `80MB` | ~25% of `max_wal_size` on busy systems | reload | Segment reuse | Bursty writes | Disk |
| `checkpoint_timeout` | Max time between checkpoints | seconds | `5min` | 15–30 min | reload | Write volume, recovery time | Write-heavy | Longer crash recovery |
| `checkpoint_completion_target` | Spread checkpoint writes over this fraction of the interval | fraction | `0.9` | Default | reload | I/O smoothness | Rarely | — |
| `wal_buffers` | Shared WAL buffer | 8 kB blocks | `-1` (auto: 1/32 of shared_buffers, max 16 MB) | Auto; 64 MB on very high-concurrency write loads | restart | Commit throughput | `wal_buffers_full` rising in `pg_stat_wal` | Small RAM |
| `wal_compression` | Compress full-page images in WAL | enum `off`/`pglz`/`lz4`/`zstd` (`on` = pglz) | `off` | `lz4` (low CPU) or `zstd` (better ratio) | session (superuser) | WAL volume, replica/archive bandwidth | Write-heavy, network-bound replicas | Some CPU |
| `synchronous_commit` | Wait for WAL flush (and standbys) at commit | enum `off`/`local`/`remote_write`/`on`/`remote_apply` | `on` | `on`; `off` per session for loss-tolerant bulk writes | session | Commit latency vs durability | Per workload | `off` can lose the last ~3 × `wal_writer_delay` of commits on crash (no corruption) |
| `fsync` | Force writes to stable storage | boolean | `on` | **Always `on` in production** | reload | Durability | Never in prod | See danger box |
| `full_page_writes` | Torn-page protection | boolean | `on` | `on` (only off on storage that guarantees atomic 8 kB writes, e.g. some ZFS setups, after careful testing) | reload | WAL volume vs safety | Rarely | Off risks unrecoverable corruption |
| `commit_delay` | Group-commit delay | microseconds | `0` | 0; test 10–1000 µs only with many concurrent tiny commits | session (superuser) | Commit throughput | Very high commit rates on slow fsync | Adds latency |
| `archive_mode` / `archive_command` / `archive_library` | Copy completed WAL segments for PITR | enum / string | `off` / `''` / `''` | `on` + pgBackRest/WAL-G/Barman command or library | restart (mode) / reload (command, library) | PITR ability | Every production cluster | Failing archive keeps WAL in `pg_wal` until disk fills |
| `archive_timeout` | Force a segment switch after this time | seconds | `0` | 60 s if low write volume and you need a bounded RPO | reload | RPO on quiet systems | Low-traffic DBs | Each switch archives a (compressible) 16 MB file |
| `summarize_wal` | Keep WAL summaries for incremental backup (17+) | boolean | `off` | `on` if using `pg_basebackup --incremental` | reload | Enables incremental backup | PG 17+ | Small CPU/disk |

> ⚠️ Danger: `fsync = off` or `full_page_writes = off` risks **unrecoverable corruption** after a crash or power loss. `synchronous_commit = off` only risks losing the most recent commits, which is why it is the safe lever for speed.

```ini
# postgresql.conf: WAL and checkpoints for a write-heavy OLTP host
wal_level = replica
max_wal_size = 16GB
min_wal_size = 4GB
checkpoint_timeout = 15min
checkpoint_completion_target = 0.9
wal_compression = lz4
wal_buffers = -1
archive_mode = on
archive_command = 'pgbackrest --stanza=<stanza> archive-push %p'
```

### C.6 Query planning and the plan cache

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `default_statistics_target` | Histogram / MCV list size collected by ANALYZE | count (1–10000) | `100` | 100; raise per column (`ALTER TABLE ... ALTER COLUMN ... SET STATISTICS 500`) for skewed columns | session | Estimate accuracy | Bad row estimates in plans | Slower ANALYZE, bigger `pg_statistic` |
| `plan_cache_mode` | Custom vs generic plans for prepared statements | enum `auto`/`force_custom_plan`/`force_generic_plan` | `auto` | `auto`; `force_custom_plan` per role if a generic plan is bad for skewed data | session | Planning CPU vs plan quality | Prepared statements with skewed parameters | Custom plans re-plan every call |
| `enable_partitionwise_join` / `enable_partitionwise_aggregate` | Join/aggregate partition by partition | boolean | `off` / `off` | `on` for analytics on co-partitioned tables | session | Big partitioned joins | Analytics | More planning time and memory |
| `enable_partition_pruning` | Skip partitions at plan and run time | boolean | `on` | `on` | session | Partition scans | Never turn off | — |
| `from_collapse_limit` / `join_collapse_limit` | Max FROM items the planner reorders exhaustively | count | `8` / `8` | Default; raise to ~12 for generated multi-join queries if planning time is acceptable | session | Plan quality vs planning time | ORMs/BI tools with many joins | Exponential planning time |
| `constraint_exclusion` | Use CHECK constraints to skip tables (legacy inheritance) | enum | `partition` | Default | session | Inheritance partitioning | Legacy only | — |

### C.7 Transactions, locks and timeouts

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `statement_timeout` | Abort any statement running longer | ms | `0` (off) | Per role: OLTP 5–30 s; reporting minutes; leave 0 globally for maintenance roles | session | Runaway queries | Always set per app role | Kills legitimate long queries if too low |
| `transaction_timeout` | Abort any transaction (idle or not) longer than this (17+) | ms | `0` (off) | Per role, e.g. 5–15 min for apps | session | Long transactions holding back vacuum | PG 17+ | Prepared transactions are not covered |
| `lock_timeout` | Max wait to acquire a lock | ms | `0` (off) | 2–10 s for migrations/DDL (`SET lock_timeout`) | session | Lock queues behind DDL | Every schema migration | Statement fails and must be retried |
| `idle_in_transaction_session_timeout` | Kill sessions idle inside an open transaction | ms | `0` (off) | 30 s–10 min per app role | session | Locks, vacuum horizon, bloat | Always for app roles | Buggy clients get disconnected (which is the point) |
| `idle_session_timeout` | Kill sessions idle outside a transaction (14+) | ms | `0` (off) | Only for interactive/human roles | session | Idle connection RAM | Humans leaving psql open | **Do not apply to pooler connections** (the docs warn poolers may not handle it well) |
| `deadlock_timeout` | Wait before running deadlock detection; also threshold for `log_lock_waits` | ms | `1s` | 1 s; 100–500 ms if you want lock-wait logging earlier | session (superuser) | Deadlock detection CPU | High-contention apps | Lower = more detection runs |
| `default_transaction_isolation` | Default isolation level | enum | `read committed` | Default; use SERIALIZABLE per transaction where needed | session | Correctness vs retries | Business rules needing serializability | Serialization failures need retries |
| `max_prepared_transactions` | Slots for two-phase commit | count | `0` | 0 unless you use XA/2PC; then ≥ `max_connections` | restart | Shared memory | XA transaction managers | Orphaned prepared transactions block vacuum |

### C.8 Replication

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `max_wal_senders` | Concurrent replication connections | count | `10` | replicas + CDC slots + backup streams + 2 | restart | Replication capacity | More replicas | Process slots |
| `max_replication_slots` | Replication slots | count | `10` | Same as above | restart | — | — | — |
| `max_slot_wal_keep_size` | Max WAL a slot may retain before it is invalidated | MB | `-1` (unlimited) | Set to what the disk can afford, e.g. 20–50% of the `pg_wal` volume | reload | Protects disk from dead slots | **Always** when using slots | Lagging consumer loses its slot and must resync |
| `idle_replication_slot_timeout` | Invalidate slots inactive this long (18+) | seconds | `0` (off) | e.g. 1–2 days for CDC slots | reload | Same | PG 18+ | Same |
| `wal_keep_size` | WAL kept for standbys without slots | MB | `0` | 0 with slots; a few GB as a safety net otherwise | reload | Disk | Replicas without slots | Disk |
| `synchronous_standby_names` | Which standbys must confirm commits | string | `''` (async) | `'ANY 1 (replica_a, replica_b)'` for zero-loss with two candidates | reload | RPO = 0 vs latency/availability | Zero data-loss requirement | Commits stall if no sync standby available |
| `hot_standby` | Allow queries on standby | boolean | `on` | `on` | restart | Read replicas | — | — |
| `hot_standby_feedback` | Standby tells primary which rows it still needs | boolean | `off` | `on` for replicas serving long reports | reload | Fewer query cancellations on replica | "canceling statement due to conflict with recovery" | Bloat on primary |
| `max_standby_streaming_delay` | How long replay waits for conflicting standby queries | ms | `30s` | 30 s for HA standbys; minutes (or `-1`) for dedicated report replicas | reload | Query cancels vs replica lag | Report replicas | Replica lag grows while waiting |
| `wal_sender_timeout` | Drop replication connections that stop responding | ms | `60s` | Default | `0` disables the timeout; check `context` in `pg_settings` for where it can be set | Failure detection | Flaky networks | — |
| `max_logical_replication_workers` | Apply + table-sync workers on subscriber | count | `4` | subscriptions × (1 + `max_sync_workers_per_subscription`) | restart | Logical apply throughput | Many subscriptions | Uses `max_worker_processes` |
| `sync_replication_slots` | Sync logical failover slots to standby (17+) | boolean | `off` | `on` on physical standbys that may be promoted while CDC runs | reload | CDC survives failover | PG 17+ with Debezium | Needs `hot_standby_feedback` and a physical slot |

### C.9 Network

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `tcp_keepalives_idle` | Idle time before TCP keepalive probes | seconds | `0` (OS default, often 2 h on Linux) | 60–300 s (cloud load balancers drop idle flows after a few minutes) | session | Detection of dead clients | Clients behind NAT/LB | Small packet overhead |
| `tcp_keepalives_interval` | Time between probes | seconds | `0` (OS default) | 10–30 s | session | Same | Same | — |
| `tcp_keepalives_count` | Probes before giving up | count | `0` (OS default) | 3–6 | session | Same | Same | — |
| `tcp_user_timeout` | Max time unacknowledged data may remain | ms | `0` (OS default) | 30–60 s | session | Faster dead-peer detection | HA with VIP moves | False positives on congested links |
| `client_connection_check_interval` | Check whether the client went away during long queries (Linux) | ms | `0` (off) | 10–30 s | session | Stops work for vanished clients | Long queries from flaky clients | Tiny overhead |
| `authentication_timeout` | Max time to finish authentication | seconds | `1min` | 10–30 s | reload | Slow-auth attacks | Public endpoints | — |

### C.10 Autovacuum and background writing

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `autovacuum` | Run autovacuum | boolean | `on` | **Always on** | reload | Bloat, wraparound | Never off globally | — |
| `autovacuum_max_workers` | Concurrent autovacuum workers | count | `3` | 3–6; more for many hot tables (cost limit is shared, raise it too) | restart (≤17); **reload (18+)**, up to `autovacuum_worker_slots` | Vacuum parallelism across tables | Many tables need vacuum at once | I/O and RAM per worker |
| `autovacuum_worker_slots` | Max autovacuum worker slots (18+) | count | typically `16` | Default | restart | Ceiling for runtime changes | PG 18+ | — |
| `autovacuum_naptime` | Delay between autovacuum runs per database | seconds | `1min` | Default; 15–30 s with many databases or very hot tables | reload | Responsiveness | Many DBs | More launcher work |
| `autovacuum_vacuum_scale_factor` | Fraction of table that must be dead before vacuum | fraction | `0.2` | Large tables: 0.01–0.05 per table (`ALTER TABLE`) | reload / per table | Bloat on big tables | Tables > ~10 M rows | More frequent vacuum |
| `autovacuum_vacuum_threshold` | Minimum dead tuples before vacuum | tuples | `50` | Default | reload / per table | Small tables | — | — |
| `autovacuum_vacuum_max_threshold` | Cap on the dead-tuple trigger regardless of scale factor (18+) | tuples | `100000000` | Default (it already fixes the "huge table rarely vacuumed" problem); lower for very large hot tables | reload / per table | Big tables | PG 18+ | — |
| `autovacuum_vacuum_insert_threshold` / `_insert_scale_factor` | Vacuum insert-only tables (visibility map, freezing) (13+) | tuples / fraction | `1000` / `0.2` | Default; lower scale factor on append-only tables queried with index-only scans | reload / per table | Index-only scans, freezing | Append-only tables | — |
| `autovacuum_analyze_scale_factor` | Fraction changed before auto-ANALYZE | fraction | `0.1` | 0.01–0.05 for large tables with skewed/time-based data | reload / per table | Plan quality | Bad estimates on recent data | More ANALYZE runs |
| `autovacuum_vacuum_cost_limit` | I/O "budget" per round, shared across workers | cost units | `-1` (uses `vacuum_cost_limit` = `200`) | 1000–4000 on SSD/NVMe | reload / per table | Vacuum speed vs foreground I/O | Vacuum cannot keep up | More I/O |
| `autovacuum_vacuum_cost_delay` | Sleep after each budget is spent | ms | `2ms` | Default (0 on very fast storage, carefully) | reload / per table | Same | Same | — |
| `autovacuum_freeze_max_age` | XID age that forces an anti-wraparound vacuum | transactions | `200000000` | Default; up to ~500 M–1 B on very high-XID systems with good monitoring | restart (lower per table) | Freeze vacuum frequency | Frequent aggressive vacuums | Less wraparound headroom |
| `vacuum_buffer_usage_limit` | Ring buffer size used by VACUUM/ANALYZE (16+) | kB | `256kB` (16); `2MB` (17+) | Default; larger (e.g. 16–256 MB) for manual VACUUM in maintenance windows | session | Vacuum speed vs cache pollution | Manual big vacuums | Evicts more cache |
| `bgwriter_delay` / `bgwriter_lru_maxpages` / `bgwriter_lru_multiplier` | Background writer pacing | ms / buffers / multiplier | `200ms` / `100` / `2.0` | Raise `lru_maxpages` (e.g. 500–1000) if backends do many writes themselves | reload | Backend write stalls | `pg_stat_io` shows backend writes high | More background I/O |

```sql
-- Per-table autovacuum for a large, hot table
ALTER TABLE orders SET (
  autovacuum_vacuum_scale_factor = 0.01,
  autovacuum_analyze_scale_factor = 0.02,
  autovacuum_vacuum_cost_limit = 2000,
  fillfactor = 90                    -- leaves room for HOT updates (affects new pages only)
);
```

### C.11 Logging and statistics

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `logging_collector` | Capture stderr into log files | boolean | `off` | `on` on VMs; `off` in containers (log to stdout) | restart | Log handling | VMs | — |
| `log_destination` | Format(s) | list `stderr`/`csvlog`/`jsonlog`/`syslog` | `stderr` | `jsonlog` (15+) for log pipelines | reload | Parsability | Central logging | — |
| `log_min_duration_statement` | Log statements slower than this | ms | `-1` (off) | 250 ms–1 s for OLTP; or use sampling below | session (superuser) | Slow query visibility | Always | Log volume |
| `log_min_duration_sample` / `log_statement_sample_rate` | Log a sample of statements above a lower threshold | ms / fraction | `-1` / `1.0` | e.g. 50 ms at rate 0.01 | session (superuser) | Visibility with low volume | Busy systems | — |
| `log_autovacuum_min_duration` | Log slow autovacuum runs | ms | `10min` (15+) | 1–10 s | reload / per table | Vacuum visibility | Always | Log volume |
| `log_checkpoints` | Log each checkpoint | boolean | `on` (15+) | `on` | reload | Checkpoint diagnosis | — | — |
| `log_lock_waits` | Log waits longer than `deadlock_timeout` | boolean | `off` (15–18); `on` (19) | `on` | session (superuser) | Lock contention visibility | Always | Some log volume |
| `log_temp_files` | Log temp files above a size | kB | `-1` (off) | `0` briefly to find spills, then e.g. 10 MB | session (superuser) | `work_mem` tuning | Tuning | Log volume at 0 |
| `log_connections` / `log_disconnections` | Log session start/end | 18+: list (`receipt`, `authentication`, `authorization`, `setup_durations`, `all`); ≤17: boolean | off / `off` | On for audit needs or when diagnosing connection churn | fixed at session start (superuser-backend) | Connection churn visibility | Audit, pooler debugging | Log volume |
| `log_line_prefix` | Prefix for each log line | string | `'%m [%p] '` | `'%m [%p] %q%u@%d app=%a client=%h '` | reload | Debuggability | Always | — |
| `log_statement` | Log statements by type | enum `none`/`ddl`/`mod`/`all` | `none` | `ddl` | session (superuser) | DDL audit trail | Always `ddl` in prod | `all` is very heavy and may log secrets |
| `track_io_timing` | Time I/O calls | boolean | `off` | `on` (check overhead with `pg_test_timing`) | session (superuser) | I/O time in plans, `pg_stat_statements`, `pg_stat_io` | Always on modern hardware | Small overhead on slow clock sources |
| `track_activity_query_size` | Bytes of query text kept in `pg_stat_activity` | bytes | `1024` | 4096–16384 for long ORM queries | restart | Visibility | Truncated queries | RAM per slot |
| `compute_query_id` | Compute query IDs | enum `auto`/`on`/`off`/`regress` | `auto` | `auto` (pg_stat_statements turns it on) or `on` to show IDs in logs (`%Q`) | session (superuser) | Correlating logs with stats | — | — |

### C.12 Security parameters

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `password_encryption` | Hash used when setting passwords | enum `scram-sha-256`/`md5` | `scram-sha-256` (14+) | `scram-sha-256` | session | Password security | Never back to md5 | Very old drivers may not support SCRAM |
| `md5_password_warnings` | Warn when MD5 passwords are set (18) / used (19) | boolean | `on` (18+) | `on` | Warns when MD5 auth is used or `CREATE/ALTER ROLE` sets an MD5 password | Migration visibility | — | — |
| `ssl` | Enable TLS | boolean | `off` | `on` | reload | Encryption in transit | Always for network clients | Small CPU |
| `ssl_min_protocol_version` | Lowest TLS version | enum | `TLSv1.2` | `TLSv1.2` or `TLSv1.3` | reload | — | Compliance | Old clients |
| `row_security` | Whether RLS policies apply or error | boolean | `on` | `on` | session | RLS | `pg_dump` sets it off | — |

### C.13 Resource limits

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `temp_file_limit` | Max temp-file space per process | kB | `-1` (unlimited) | Per role, e.g. 10–50 GB for analysts | session (superuser) | Protects disk from runaway sorts | Shared clusters | Query fails when exceeded |
| `max_files_per_process` | Open files per backend | count | `1000` | Default; raise with `ulimit -n` for many-partition workloads | restart | File descriptor use | "Too many open files" | OS limits |
| `max_stack_depth` | Max recursion stack | kB | `2MB` | Default; must stay below `ulimit -s` minus a margin | session (superuser) | Deep recursion | Rare | Crash risk if above OS limit |

### C.14 Deprecated and removed settings / features (15–19)

| Item | Status | Replacement |
|---|---|---|
| `stats_temp_directory` | Removed in 15 (statistics moved to shared memory) | None needed |
| Exclusive backup mode; `pg_start_backup()` / `pg_stop_backup()` | Removed / renamed in 15 | `pg_backup_start()` / `pg_backup_stop()` (non-exclusive) or `pg_basebackup` |
| `promote_trigger_file`, `vacuum_defer_cleanup_age` | Removed in 16 | `pg_promote()` / `pg_ctl promote`; `hot_standby_feedback` or slots |
| `old_snapshot_threshold`, `db_user_namespace` | Removed in 17 | `transaction_timeout`, timeouts per role |
| Checkpoint columns in `pg_stat_bgwriter` | Moved in 17 | `pg_stat_checkpointer` |
| MD5 password authentication | Deprecated in 18 (warnings); 19 warns on MD5 logins | `scram-sha-256` |
| `ssl_ecdh_curve` | Renamed in 18 (old name still accepted) | `ssl_groups` |
| `pg_stat_wal` write/sync timing columns | Removed in 18 | `pg_stat_io` rows with `object = 'wal'` |
| `io_workers` | Removed in 19 | `io_min_workers`, `io_max_workers`, `io_worker_idle_timeout`, `io_worker_launch_interval` |
| RADIUS authentication | Removed in 19 | LDAP, cert, OAuth (18+), SCRAM |
| `escape_string_warning`; `standard_conforming_strings = off` | Removed / always on in 19 | Standard string literals (`E'...'` for escapes) |

PostgreSQL has **no built-in per-query CPU or memory governor**. The levers are timeouts, `temp_file_limit`, `work_mem` per role, connection limits per role/database, and pooler limits. Hard isolation needs separate instances or OS cgroups.

**Official docs:** [Server configuration](https://www.postgresql.org/docs/current/runtime-config.html) · [Resource consumption](https://www.postgresql.org/docs/current/runtime-config-resource.html) · [WAL settings](https://www.postgresql.org/docs/current/runtime-config-wal.html) · [Query planning](https://www.postgresql.org/docs/current/runtime-config-query.html) · [Replication](https://www.postgresql.org/docs/current/runtime-config-replication.html) · [Autovacuum](https://www.postgresql.org/docs/current/runtime-config-autovacuum.html) · [Logging](https://www.postgresql.org/docs/current/runtime-config-logging.html) · [Client defaults](https://www.postgresql.org/docs/current/runtime-config-client.html) · [Connections and authentication](https://www.postgresql.org/docs/current/runtime-config-connection.html)

---

## D. Connection Management & Pooling

**Why this matters more in PostgreSQL than in most databases.** Every connection is a separate OS process ([A.2](#a2-process-model-process-per-connection)). An idle backend still costs memory (a few MB, more once its catalog and plan caches warm up), a slot in the process array that every new snapshot scans, and lock-table capacity. Throughput usually peaks when the number of *actively running* queries is a small multiple of the CPU core count; beyond that, more connections add contention, not work. The efficient design is therefore: **many client connections → a pooler → few server connections**.

### D.1 Native connection pooling

- **Supported?** No. PostgreSQL has no built-in server-side pool or multiplexer (as of 19).
- **How:** use a driver-side pool (D.6) and/or an external pooler (D.2).
- **Config / Command:** not applicable. Built-in helpers that complement pooling: `max_connections`, per-role/database `CONNECTION LIMIT`, `reserved_connections` (16+), idle timeouts (D.5).

### D.2 External poolers

| Pooler | Label | Modes / model | Best for | Notes |
|---|---|---|---|---|
| **PgBouncer** | External tool (OSS, ISC license) | session / transaction / statement | The default choice: lightweight, very stable | Single-threaded per process; latest release 1.26.1 (2026-10-14) |
| **Pgpool-II** | External tool (OSS) | Session-level pooling per child process, plus read/write load balancing, watchdog, query cache | When you also want read load-balancing in one component | Heavier and more complex; pooling is per child process, so efficiency is lower than PgBouncer transaction mode |
| **Odyssey** (Yandex) | External tool (OSS) | Multi-threaded, session/transaction | Very high connection counts on one host | Smaller community |
| **PgCat** | External tool (OSS) | Multi-threaded, transaction pooling, sharding, read load balancing | Experiments | Last release 0.2.5 (Nov 2024); no release since, as of 2026-12-12. Check activity before adopting |
| **Supavisor** | External tool (OSS) / Managed (Supabase) | Cloud-native multi-tenant pooler | Supabase users; many tenants | — |

**PgBouncer pool modes:**

| Mode | Server connection is returned to the pool… | Efficiency | What breaks |
|---|---|---|---|
| `session` (default) | When the client disconnects | Low (1:1 while connected) | Nothing; same semantics as direct |
| `transaction` | At the end of each transaction | **High** (the usual production mode) | Anything that relies on session state across transactions: session-level `SET` (except parameters PgBouncer tracks), session advisory locks (`pg_advisory_lock`; use `pg_advisory_xact_lock` instead), `LISTEN`, `WITH HOLD` cursors, temp tables that outlive a transaction, SQL-level `PREPARE`/`EXECUTE`, `LOAD` |
| `statement` | After each statement | Highest | Multi-statement transactions are refused; only for autocommit workloads |

**Prepared statements in transaction mode.** Since PgBouncer **1.21**, protocol-level (extended-protocol) prepared statements are supported in transaction mode via `max_prepared_statements`; its default became **200 in 1.24** (it was 0 = disabled before). SQL-level `PREPARE` is still not tracked. On PgBouncer < 1.21, disable server-side prepares in drivers (pgJDBC `prepareThreshold=0`, Npgsql `Max Auto Prepare=0`, asyncpg `statement_cache_size=0`).

**Session parameters.** PgBouncer tracks a fixed set of parameters that PostgreSQL reports to the client (e.g. `application_name`, `TimeZone`, `DateStyle`, and `search_path` with PostgreSQL 18+), configurable via `track_extra_parameters`. Untracked `SET`s leak between clients in transaction mode: set such values per role (`ALTER ROLE ... SET`) instead.

**Full PgBouncer example (transaction pooling):**

```ini
; /etc/pgbouncer/pgbouncer.ini
[databases]
; route by database name; host/port of the primary (or a Patroni/K8s service name)
appdb      = host=<primary_host> port=5432 dbname=appdb
appdb_ro   = host=<replica_host> port=5432 dbname=appdb pool_size=40
; fallback for any other database name
* = host=<primary_host> port=5432

[pgbouncer]
listen_addr = 0.0.0.0
listen_port = 6432
unix_socket_dir = /var/run/postgresql

pool_mode = transaction
max_client_conn = 5000          ; client sockets are cheap (~kB each)
default_pool_size = 20          ; server connections per (database, user) pair
min_pool_size = 5               ; keep a few warm to avoid connect latency after idle periods
reserve_pool_size = 5           ; extra connections when clients wait longer than reserve_pool_timeout
reserve_pool_timeout = 3        ; seconds
max_db_connections = 60         ; hard cap per database across all users (0 = unlimited)
max_user_connections = 0

server_idle_timeout = 600       ; seconds: close server connections idle this long
server_lifetime = 3600          ; seconds: recycle server connections (spreads reconnects, picks up DNS changes)
query_wait_timeout = 120        ; seconds a client may wait for a server connection
client_idle_timeout = 0         ; 0 = never close idle clients (let app pools manage this)
idle_transaction_timeout = 60   ; seconds: drop clients idle inside a transaction

max_prepared_statements = 200   ; protocol-level prepared statements in transaction mode (1.21+)

auth_type = scram-sha-256
auth_file = /etc/pgbouncer/userlist.txt
auth_user = pgbouncer_auth      ; looks up other users' secrets via auth_query
; auth_query default reads pg_authid; better: a SECURITY DEFINER function owned by a superuser
auth_query = SELECT usename, passwd FROM pgbouncer.get_auth($1)

admin_users = pgbouncer_admin
stats_users = pgbouncer_stats, monitoring

ignore_startup_parameters = extra_float_digits   ; JDBC sends this; avoids "unsupported startup parameter"

client_tls_sslmode = require
client_tls_key_file = /etc/pgbouncer/tls/server.key
client_tls_cert_file = /etc/pgbouncer/tls/server.crt
server_tls_sslmode = verify-full
server_tls_ca_file = /etc/pgbouncer/tls/ca.crt

log_connections = 0             ; very noisy at high churn
log_disconnections = 0
stats_period = 60
```

```sql
-- Function used by auth_query (create in each target database, as a superuser)
CREATE SCHEMA pgbouncer;
CREATE ROLE pgbouncer_auth LOGIN PASSWORD '<secret>';
CREATE FUNCTION pgbouncer.get_auth(p_usename text)
RETURNS TABLE(usename name, passwd text) LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog AS
$$ SELECT rolname, rolpassword FROM pg_authid WHERE rolname = p_usename AND rolcanlogin $$;
REVOKE ALL ON FUNCTION pgbouncer.get_auth(text) FROM PUBLIC;
GRANT USAGE ON SCHEMA pgbouncer TO pgbouncer_auth;
GRANT EXECUTE ON FUNCTION pgbouncer.get_auth(text) TO pgbouncer_auth;
```

**Scaling PgBouncer itself.** One PgBouncer process uses one CPU core. When it saturates (typically tens of thousands of transactions per second, depending on query size), run several processes on the same port with `so_reuseport = 1` (1.12+) and configure `peer_id` / `[peers]` (1.19+) so cancel requests reach the right process. Placement: on the app hosts (sidecar; fewer network hops, but pools multiply: total server connections = pods × pool size) or as a central tier (better consolidation; needs its own HA). On Kubernetes, CloudNativePG's `Pooler` resource and Crunchy PGO both deploy PgBouncer for you.

### D.3 Database proxies

| Proxy | Label | What it does |
|---|---|---|
| **Amazon RDS Proxy** | Managed-service only | Pooling and multiplexing for RDS/Aurora PostgreSQL; IAM auth and Secrets Manager integration; faster failover handling. Sessions get **pinned** (no multiplexing) when they use session state (e.g. `SET`, temp tables, SQL `PREPARE`); watch the pinning metrics. Billed per vCPU/ACU of the target. |
| **Azure Database for PostgreSQL – Flexible Server built-in PgBouncer** | Managed-service only | Enable with server parameter `pgbouncer.enabled = true`; listens on port 6432 on the same server; available on General Purpose and Memory Optimized tiers, not Burstable |
| **Google Cloud SQL Managed Connection Pooling** | Managed-service only | Server-side pooling; requires Cloud SQL Enterprise Plus edition, and enabling it on an existing instance restarts the instance. The **Cloud SQL Auth Proxy** / connectors handle IAM auth and TLS, not pooling. |
| **AlloyDB** | Managed-service only | AlloyDB managed connection pooling (documented feature) |
| **Supabase Supavisor**, **Neon** built-in PgBouncer | Managed-service only | Pooled connection strings provided by the platform |
| **HAProxy** | External tool (OSS) | TCP load balancing and health-check-based routing (often with Patroni's REST API `/primary`, `/replica`). Not a pooler. |
| **Pgpool-II** | External tool (OSS) | Proxy + pooling + read balancing (see D.2) |

### D.4 Connection multiplexing

- **Supported?** Not natively. **How:** PgBouncer transaction/statement mode, RDS Proxy (when not pinned), Pgpool-II (limited), Supavisor, Odyssey.
- **Rule:** multiplexing only works if the application does not keep state on the server across transactions. Audit for session `SET`, advisory locks, `LISTEN/NOTIFY` and temp tables before switching to transaction mode. Route the few sessions that need them (e.g. migration tools, `LISTEN` consumers) through a separate session-mode pool or directly.

### D.5 Idle connection management and timeouts

| Layer | Setting | Purpose |
|---|---|---|
| PostgreSQL | `idle_in_transaction_session_timeout` (per role) | Kill sessions stuck in `idle in transaction` (they hold locks and block vacuum cleanup) |
| PostgreSQL | `transaction_timeout` (17+) | Upper bound on total transaction duration |
| PostgreSQL | `idle_session_timeout` (14+) | Kill idle sessions; **only for human/interactive roles**, never for pooler or app-pool connections |
| PostgreSQL | `tcp_keepalives_*`, `tcp_user_timeout`, `client_connection_check_interval` | Detect dead peers and abandoned queries |
| PgBouncer | `server_idle_timeout`, `server_lifetime`, `idle_transaction_timeout`, `client_idle_timeout`, `query_wait_timeout` | Shrink idle server pools; recycle; bound waits |
| Driver pool | idle timeout / max lifetime (D.6) | Keep the app pool lifetime **shorter** than any proxy/LB idle timeout |

```sql
-- Apply timeouts per application role (dynamic: takes effect at next login)
ALTER ROLE app_rw SET idle_in_transaction_session_timeout = '60s';
ALTER ROLE app_rw SET statement_timeout = '15s';
ALTER ROLE app_rw SET transaction_timeout = '5min';          -- PG 17+
ALTER ROLE analyst SET idle_session_timeout = '30min';       -- humans only
```

### D.6 Connection reuse in drivers

Driver pools and PgBouncer are complementary: the driver pool avoids TCP + TLS + auth per request; PgBouncer caps what reaches the server. When both are used, keep driver pools **small** (they no longer need to hold many server connections).

| Driver / pool | Key settings (defaults per their docs) | Production starting point |
|---|---|---|
| Java — **HikariCP** + pgJDBC | `maximumPoolSize` 10, `minimumIdle` = max, `idleTimeout` 600000 ms, `maxLifetime` 1800000 ms, `connectionTimeout` 30000 ms; pgJDBC `prepareThreshold` 5 | `maximumPoolSize` 5–20 per instance; `maxLifetime` a little below any LB/pooler lifetime; `socketTimeout` set; `reWriteBatchedInserts=true` for batch inserts |
| Node.js — **node-postgres** `Pool` | `max` 10, `idleTimeoutMillis` 10000, `connectionTimeoutMillis` 0 (wait forever) | `max` 5–20; set `connectionTimeoutMillis` (e.g. 5000); `statement_timeout` / `query_timeout` options |
| Python — **psycopg 3** `psycopg_pool.ConnectionPool` | `min_size` 4, `max_size` = `min_size`, `max_idle` 600 s, `max_lifetime` 3600 s | `min_size` 2–4, `max_size` 10–20; with PgBouncer txn mode on old PgBouncer use `prepare_threshold=None` |
| Python — **SQLAlchemy** `QueuePool` | `pool_size` 5, `max_overflow` 10, `pool_recycle` -1, `pool_pre_ping` False | `pool_pre_ping=True`, `pool_recycle` < LB idle timeout; with an external pooler consider `NullPool` |
| Python — **asyncpg** | `create_pool(min_size=10, max_size=10)`; `statement_cache_size` 100 | `statement_cache_size=0` only behind PgBouncer < 1.21 |
| Go — **pgx** `pgxpool` | `MaxConns` = max(4, NumCPU), `MaxConnLifetime` 1 h, `MaxConnIdleTime` 30 min | Set `MaxConns` explicitly; `HealthCheckPeriod` 1 min |
| .NET — **Npgsql** | `Maximum Pool Size` 100, `Minimum Pool Size` 0, `Connection Idle Lifetime` 300 s, `Connection Lifetime` 0 | `Maximum Pool Size` 10–30 per instance; `Max Auto Prepare` for hot statements |

**libpq** (used by psql, psycopg, many tools) also supports multi-host connection strings with `target_session_attrs=read-write|primary|standby|prefer-standby` and (16+) `load_balance_hosts=random` for simple client-side failover and read distribution:

```text
postgresql://app@<host1>:5432,<host2>:5432/appdb?target_session_attrs=read-write&sslmode=verify-full&connect_timeout=5
```

### D.7 Connection limits

```sql
-- Server-wide: max_connections (restart). Per role and per database (dynamic):
ALTER ROLE app_rw   CONNECTION LIMIT 200;
ALTER ROLE reporting CONNECTION LIMIT 20;
ALTER DATABASE appdb CONNECTION LIMIT 300;

-- PG 16+: reserve slots for operations roles
-- postgresql.conf: reserved_connections = 3   (restart)
GRANT pg_use_reserved_connections TO monitoring;
```

PgBouncer adds `max_client_conn`, `default_pool_size` / per-database `pool_size`, `max_db_connections`, `max_user_connections`.

### D.8 Connection monitoring

```sql
-- Connections by state, user, application
SELECT usename, application_name, state, count(*)
FROM pg_stat_activity
WHERE backend_type = 'client backend'
GROUP BY 1, 2, 3 ORDER BY 4 DESC;

-- How close are we to max_connections?
SELECT count(*) AS used,
       current_setting('max_connections')::int AS max,
       round(100.0 * count(*) / current_setting('max_connections')::int, 1) AS pct
FROM pg_stat_activity WHERE backend_type = 'client backend';

-- Long idle-in-transaction sessions (the dangerous kind of idle)
SELECT pid, usename, application_name, client_addr,
       now() - xact_start AS xact_age, now() - state_change AS idle_for, left(query, 80) AS last_query
FROM pg_stat_activity
WHERE state LIKE 'idle in transaction%'
ORDER BY xact_start;

-- Sessions waiting, and on what
SELECT pid, wait_event_type, wait_event, state, now() - query_start AS running_for, left(query, 80)
FROM pg_stat_activity
WHERE wait_event IS NOT NULL AND backend_type = 'client backend';

-- Connection churn: sessions created per database (PG 14+)
SELECT datname, sessions, sessions_abandoned, sessions_fatal, sessions_killed
FROM pg_stat_database WHERE datname IS NOT NULL;
```

```bash
# PgBouncer admin console
psql -h <pgbouncer_host> -p 6432 -U pgbouncer_admin pgbouncer -c "SHOW POOLS;"    # cl_waiting > 0 means clients queueing
psql -h <pgbouncer_host> -p 6432 -U pgbouncer_admin pgbouncer -c "SHOW STATS;"    # avg_xact_time, avg_wait_time
psql -h <pgbouncer_host> -p 6432 -U pgbouncer_admin pgbouncer -c "SHOW CLIENTS;"
psql -h <pgbouncer_host> -p 6432 -U pgbouncer_admin pgbouncer -c "SHOW SERVERS;"
psql -h <pgbouncer_host> -p 6432 -U pgbouncer_admin pgbouncer -c "RELOAD;"        # re-read pgbouncer.ini
# PAUSE <db>; / RESUME <db>;  drain connections around a switchover
```

### D.9 Sizing rule of thumb (and why)

1. **Server-side active connections:** start near `vCPU × 2` (the HikariCP project's widely quoted formula is `(core_count × 2) + effective_spindle_count`). Reasoning: a query is either on CPU or waiting for I/O; with ~2 runnable queries per core the CPUs stay busy, and more just queue inside the kernel and PostgreSQL's lock manager instead of queueing cheaply in the pooler.
2. **PgBouncer `default_pool_size`** per (db, user) pair ≈ that number divided across the pairs that are busy at the same time. Add `reserve_pool_size` for bursts.
3. **`max_connections`** = total PgBouncer server connections (all pools, all PgBouncer instances) + replication/CDC connections + admin/monitoring + `superuser_reserved_connections` + ~10–20% headroom. On a 16-vCPU host this is often 100–300, not thousands.
4. **Driver pools behind PgBouncer:** small (5–20 per app instance); `max_client_conn` ≥ sum of all driver pool maxima.
5. **Without a pooler** (not recommended above a few hundred connections): `sum(app instances × pool max) ≤ max_connections − reserved`, and budget memory as `max_connections × (~5–10 MB idle + work_mem × expected nodes for active queries)`.
6. Validate with `SHOW POOLS` (`cl_waiting`, `maxwait`) and CPU utilisation: raise pool size only while throughput still rises and CPU is not saturated.

**Official docs:** [Connections and authentication settings](https://www.postgresql.org/docs/current/runtime-config-connection.html) · [libpq connection strings](https://www.postgresql.org/docs/current/libpq-connect.html) · [pg_stat_activity](https://www.postgresql.org/docs/current/monitoring-stats.html#MONITORING-PG-STAT-ACTIVITY-VIEW) · [PgBouncer config](https://www.pgbouncer.org/config.html) · [PgBouncer features by pool mode](https://www.pgbouncer.org/features.html) · [PgBouncer usage / admin console](https://www.pgbouncer.org/usage.html) · [Pgpool-II](https://www.pgpool.net/docs/latest/en/html/) · [Amazon RDS Proxy](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.html) · [Azure built-in PgBouncer](https://learn.microsoft.com/en-us/azure/postgresql/flexible-server/concepts-pgbouncer) · [HikariCP pool sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing)

---

## E. Caching & Resource Optimization

PostgreSQL caches **data pages** and **plans**. It has **no built-in query result cache**: repeated identical queries are re-executed every time (cheaply, if their pages are cached). Result caching belongs in the application, in a materialized view, or in an external cache.

### E.1 Mechanisms at a glance

| Mechanism | Native / external | How it works | Config | Invalidation / TTL | Memory cost | Monitor | Use when / avoid when |
|---|---|---|---|---|---|---|---|
| **Shared buffers** | Native | Clock-sweep cache of 8 kB pages shared by all backends | `shared_buffers` (restart) | Pages evicted by usage count; always consistent (no TTL) | Exactly `shared_buffers` | `pg_stat_database.blks_hit / (blks_hit + blks_read)`, `pg_stat_io`, `pg_buffercache` | Always. Avoid oversizing at the expense of OS cache |
| **OS page cache** | Native (kernel) | Caches file pages not in shared buffers ("double buffering") | Free RAM; `effective_cache_size` tells the planner about it | Kernel LRU | Remaining RAM | `free -m`, `vmstat`, `pg_stat_io` reads that are fast | Always; why `shared_buffers` stays ~25% |
| **Plan cache (prepared statements)** | Native, per session | Prepared statements keep parse/rewrite results; after 5 executions may switch to a generic plan | `plan_cache_mode`; driver prepare thresholds | Invalidated by DDL on referenced objects, `ANALYZE` changes, `DISCARD PLANS` | Per backend; grows with distinct statements | `pg_prepared_statements` (own session), `pg_stat_statements.plans` | Hot OLTP statements. Avoid generic plans on skewed columns |
| **Materialized views** | Native | Stored query result, refreshed explicitly | `CREATE MATERIALIZED VIEW`; `REFRESH MATERIALIZED VIEW [CONCURRENTLY]` | Manual / scheduled refresh (pg_cron) | Disk + cache | `pg_matviews`, refresh duration in logs | Expensive aggregates read often, tolerate staleness. Avoid for data that must be current |
| **pg_prewarm / autoprewarm** | Native (contrib) | Loads relations into cache on demand; autoprewarm restores the buffer list after restart | `shared_preload_libraries = 'pg_prewarm'`, `pg_prewarm.autoprewarm = on` (default once loaded) | n/a | None extra | Cache hit ratio after restart | After restarts/failovers to avoid a cold cache |
| **Visibility map / index-only scans** | Native | Index-only scans skip heap reads for all-visible pages | Keep vacuum current; covering indexes (`INCLUDE`) | Updated by vacuum | Tiny | `EXPLAIN` "Heap Fetches" | Read-heavy lookups on mostly static rows |
| **Memoize** (14+) | Native | Caches inner-side results of parameterized nested loops within one query | `enable_memoize` (on) | Per query | `work_mem` × `hash_mem_multiplier` | `EXPLAIN ANALYZE` "Memoize" hits/misses | Automatic |
| **Query result cache** | **Not native** | — | — | — | — | — | Use app caching (Redis/Valkey/Memcached), Pgpool-II's in-memory query cache (External OSS), or materialized views |
| **External cache (Redis/Valkey)** | External tool (OSS) | Application caches results or objects | App code; invalidate on write or by TTL | App-defined TTL | Separate servers | Cache hit rate in the cache tier | Very hot reads; session data. Avoid if staleness is unacceptable and invalidation is complex |
| **Local SSD / tiered caches in managed services** | Managed-service only | e.g. Aurora PostgreSQL Optimized Reads (tiered cache on local NVMe), AlloyDB columnar engine and its cache | Instance class / flags | Service-managed | Included in instance price | Service metrics | Working sets larger than RAM. Aurora Optimized Reads needs R6gd/R8gd/R6id instances (14.9+/15.4+/16.1+; R8gd 14.12+/15.7+/16.3+/17.4+); the tiered cache is only on I/O-Optimized clusters |

### E.2 Sizing shared buffers and checking the hit ratio

```sql
-- Database-level hit ratio (since last stats reset). For OLTP, sustained < ~99% is worth investigating;
-- for analytics on data larger than RAM, low ratios are normal.
SELECT datname,
       blks_hit, blks_read,
       round(100.0 * blks_hit / nullif(blks_hit + blks_read, 0), 2) AS hit_pct
FROM pg_stat_database WHERE datname IS NOT NULL ORDER BY blks_read DESC;

-- Per-table heap and index hit ratio
SELECT relname,
       round(100.0 * heap_blks_hit / nullif(heap_blks_hit + heap_blks_read, 0), 2) AS heap_hit_pct,
       round(100.0 * idx_blks_hit  / nullif(idx_blks_hit  + idx_blks_read, 0), 2)  AS idx_hit_pct,
       heap_blks_read + idx_blks_read AS disk_reads
FROM pg_statio_user_tables ORDER BY disk_reads DESC LIMIT 20;

-- What is in shared_buffers right now? (CREATE EXTENSION pg_buffercache;)
SELECT c.relname,
       count(*) * 8 / 1024 AS cached_mb,
       round(100.0 * count(*) / (SELECT setting::int FROM pg_settings WHERE name = 'shared_buffers'), 1) AS pct_of_cache
FROM pg_buffercache b
JOIN pg_class c ON b.relfilenode = pg_relation_filenode(c.oid)
WHERE b.reldatabase = (SELECT oid FROM pg_database WHERE datname = current_database())
GROUP BY c.relname ORDER BY cached_mb DESC LIMIT 20;

-- PG 16+: buffer usage summary without scanning every buffer row
SELECT * FROM pg_buffercache_summary();      -- used / unused / dirty buffers, average usage count
```

Note: "blks_read" counts reads that missed shared buffers; many are served from the OS page cache, so a lower shared-buffer hit ratio is not automatically a disk problem. Use `track_io_timing` (read time) or `pg_stat_io` to see whether reads are actually slow.

**Rule of thumb:** if the hot working set (frequently touched tables + indexes) fits comfortably in `shared_buffers`, increasing it further rarely helps. If the average usage count from `pg_buffercache_summary()` is high and buffers are full, the cache is under pressure: consider more RAM or reducing the working set (dropping unused indexes, partitioning, archiving).

### E.3 Prepared statements and plan caching

```sql
PREPARE get_order(bigint) AS SELECT * FROM orders WHERE order_id = $1;
EXECUTE get_order(42);
SELECT name, statement, generic_plans, custom_plans FROM pg_prepared_statements;   -- PG 14+ counters
DEALLOCATE get_order;

-- If a generic plan is bad for skewed values (e.g. status = 'rare' vs 'common'):
ALTER ROLE app_rw SET plan_cache_mode = force_custom_plan;
```

Behind PgBouncer transaction mode, prefer **protocol-level** prepared statements (what drivers do automatically) and PgBouncer ≥ 1.21 with `max_prepared_statements > 0`.

### E.4 Materialized views

```sql
CREATE MATERIALIZED VIEW daily_sales AS
SELECT order_date::date AS day, sum(amount) AS revenue, count(*) AS orders
FROM orders GROUP BY 1
WITH DATA;

CREATE UNIQUE INDEX ON daily_sales (day);          -- required for CONCURRENTLY
REFRESH MATERIALIZED VIEW CONCURRENTLY daily_sales; -- readers are not blocked; slower than a plain refresh

-- Schedule with pg_cron (extension; see section L)
SELECT cron.schedule('refresh-daily-sales', '*/15 * * * *', 'REFRESH MATERIALIZED VIEW CONCURRENTLY daily_sales');
```

PostgreSQL has no incremental/auto-refreshing materialized views in core (the `pg_ivm` extension provides incremental maintenance; External OSS). TimescaleDB continuous aggregates are another option for time series.

### E.5 Warming the cache after a restart or failover

```ini
# postgresql.conf
shared_preload_libraries = 'pg_stat_statements,pg_prewarm'
pg_prewarm.autoprewarm = on            # dumps the buffer list periodically and reloads it at startup
pg_prewarm.autoprewarm_interval = 300s
```

```sql
CREATE EXTENSION pg_prewarm;
SELECT pg_prewarm('orders');            -- load a table into shared_buffers on demand
SELECT pg_prewarm('orders_pkey');
```

### E.6 Memory budget check

Before raising any memory parameter, check the total:

```text
shared_buffers
+ (max_connections × ~5–10 MB baseline per backend)
+ (active queries × work_mem × nodes per query × (1 + parallel workers))
+ (autovacuum_max_workers × autovacuum_work_mem)
+ (maintenance jobs × maintenance_work_mem)
+ OS, PgBouncer, agents
must stay well below RAM, leaving the rest for the OS page cache.
```

```sql
-- PG 14+: memory contexts of a backend (logged to the server log)
SELECT pg_log_backend_memory_contexts(<pid>);
-- Own session's memory contexts
SELECT name, type, total_bytes, used_bytes FROM pg_backend_memory_contexts ORDER BY total_bytes DESC LIMIT 10;
-- Shared memory allocations
SELECT name, size FROM pg_shmem_allocations ORDER BY size DESC LIMIT 10;
```

**Official docs:** [Resource consumption (memory)](https://www.postgresql.org/docs/current/runtime-config-resource.html) · [pg_buffercache](https://www.postgresql.org/docs/current/pgbuffercache.html) · [pg_prewarm](https://www.postgresql.org/docs/current/pgprewarm.html) · [PREPARE](https://www.postgresql.org/docs/current/sql-prepare.html) · [Materialized views](https://www.postgresql.org/docs/current/rules-materializedviews.html) · [Index-only scans](https://www.postgresql.org/docs/current/indexes-index-only-scans.html) · [pg_stat_io](https://www.postgresql.org/docs/current/monitoring-stats.html#MONITORING-PG-STAT-IO-VIEW)

---

## F. Performance Tuning

### F.1 The tuning loop

1. Find the statements that cost the most **in total** (`pg_stat_statements`, ordered by `total_exec_time`), not just the slowest single runs.
2. `EXPLAIN (ANALYZE, BUFFERS)` each one (in PG 18+, `BUFFERS` is included automatically with `ANALYZE`).
3. Fix the biggest gap between estimated and actual rows (statistics), then access paths (indexes), then the query shape, then memory (`work_mem`), then configuration.
4. Re-measure. Reset stats only when you deliberately start a new measurement window.

```sql
-- Top 15 statements by total time (CREATE EXTENSION pg_stat_statements; after preloading it)
SELECT queryid,
       calls,
       round(total_exec_time::numeric, 0)       AS total_ms,
       round(mean_exec_time::numeric, 2)        AS mean_ms,
       rows,
       round(100.0 * shared_blks_hit / nullif(shared_blks_hit + shared_blks_read, 0), 1) AS hit_pct,
       temp_blks_written,
       left(query, 100) AS query
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 15;
```

### F.2 Index types and when each fits

| Index | Fits | Avoid when | Example |
|---|---|---|---|
| **B-tree** (default) | `=`, `<`, `>`, `BETWEEN`, `IN`, `ORDER BY`, `LIKE 'abc%'` (with `text_pattern_ops` or C collation), uniqueness | Very low-selectivity columns on their own | `CREATE INDEX ON orders (customer_id, order_date DESC);` |
| B-tree **covering** (`INCLUDE`, 11+) | Index-only scans without widening the key | Wide included columns on write-heavy tables | `CREATE INDEX ON orders (customer_id) INCLUDE (status, amount);` |
| **Partial** | Queries that always filter on the same predicate (e.g. open orders) | Predicate not in queries | `CREATE INDEX ON orders (created_at) WHERE status = 'OPEN';` |
| **Expression** | Queries on `lower(email)`, `date_trunc(...)`, JSON fields | Expression differs from the query text | `CREATE INDEX ON users (lower(email));` |
| **Hash** | Equality only, large keys | Range queries, ordering, uniqueness | `CREATE INDEX ON sessions USING hash (token);` |
| **GIN** | JSONB containment (`@>`), arrays, full-text (`tsvector`), trigram (`pg_trgm`) for `LIKE '%x%'` | Write-heavy tables without tuning `fastupdate`/`gin_pending_list_limit` | `CREATE INDEX ON events USING gin (payload jsonb_path_ops);` |
| **GiST** | Geometry (PostGIS), ranges, exclusion constraints, nearest-neighbour (`<->`) | Plain scalar equality | `CREATE INDEX ON bookings USING gist (during);` |
| **SP-GiST** | Non-balanced partitioning: IP addresses (`inet`), points, prefixes | General purpose | `CREATE INDEX ON hosts USING spgist (ip inet_ops);` |
| **BRIN** | Huge append-only tables where a column correlates with physical order (timestamps, IDs). Tiny index | Randomly ordered data; frequent updates | `CREATE INDEX ON logs USING brin (logged_at) WITH (pages_per_range = 32);` |
| **pgvector HNSW / IVFFlat** | Vector similarity search | Exact search needs (approximate results) | `CREATE INDEX ON items USING hnsw (embedding vector_cosine_ops);` (External OSS extension) |
| **bloom** (contrib) | Equality on many column combinations | Range queries | `CREATE INDEX ON t USING bloom (a, b, c);` |

Multicolumn B-tree order matters: equality columns first, then range/sort columns. From PG 18, **skip scan** lets a B-tree on `(a, b)` serve `WHERE b = ?` when `a` has few distinct values, but a dedicated index is still faster when the leading column has many values.

Build indexes on live production tables with `CREATE INDEX CONCURRENTLY` (no long write lock; cannot run inside a transaction; leaves an `INVALID` index on failure that you must drop). Rebuild with `REINDEX INDEX CONCURRENTLY` (12+).

### F.3 Reading an execution plan (annotated)

```sql
EXPLAIN (ANALYZE, BUFFERS, SETTINGS)
SELECT c.customer_name, sum(o.amount)
FROM orders o JOIN customers c USING (customer_id)
WHERE o.order_date >= date '2026-11-01'
GROUP BY c.customer_name
ORDER BY 2 DESC LIMIT 10;
```

```text
Limit  (cost=48211.2..48211.3 rows=10 width=40) (actual time=412.5..412.6 rows=10 loops=1)
  Buffers: shared hit=1832 read=20411                       <-- (1) 20k pages from outside shared_buffers
  ->  Sort  (cost=48211.2..48236.1 rows=9960 width=40) (actual time=412.5..412.5 rows=10 loops=1)
        Sort Key: (sum(o.amount)) DESC
        Sort Method: top-N heapsort  Memory: 26kB           <-- (2) fits in work_mem; "external merge Disk:" would mean a spill
        ->  HashAggregate  (cost=47800.0..47899.6 rows=9960 width=40) (actual time=405.1..409.8 rows=9874 loops=1)
              Group Key: c.customer_name
              Batches: 1  Memory Usage: 2065kB              <-- (3) Batches > 1 means hash spilled; raise work_mem/hash_mem_multiplier
              ->  Hash Join  (cost=310.0..45210.0 rows=518000 width=18) (actual time=3.2..318.0 rows=12500 loops=1)
                    Hash Cond: (o.customer_id = c.customer_id)
                    ->  Seq Scan on orders o  (cost=0.00..43500.0 rows=518000 width=14) (actual time=0.02..301.4 rows=12500 loops=1)
                          Filter: (order_date >= '2026-11-01'::date)
                          Rows Removed by Filter: 1987500   <-- (4) read 2M rows to keep 12.5k: missing index
                                                             <-- (5) estimate 518000 vs actual 12500: stale stats (run ANALYZE)
                    ->  Hash  (cost=185.0..185.0 rows=10000 width=20) (actual time=3.1..3.1 rows=10000 loops=1)
                          ->  Seq Scan on customers c  (actual time=0.01..1.4 rows=10000 loops=1)
Planning Time: 0.4 ms
Execution Time: 412.9 ms
```

How to read it: plans execute bottom-up; `cost` is in planner units, `actual time` in ms per loop (multiply by `loops`). Look first for (a) large estimate-vs-actual row gaps, (b) "Rows Removed by Filter" much larger than rows returned, (c) spills ("Disk:", "Batches > 1", `temp` buffers), (d) nested loops with huge `loops`, (e) high `read` counts. Fix here: `ANALYZE orders;` then `CREATE INDEX CONCURRENTLY ON orders (order_date) INCLUDE (customer_id, amount);`. Use [explain.depesz.com](https://explain.depesz.com/) or [explain.dalibo.com](https://explain.dalibo.com/) to visualise large plans.

> ⚠️ `EXPLAIN ANALYZE` **executes** the statement. Wrap data-changing statements: `BEGIN; EXPLAIN ANALYZE UPDATE ...; ROLLBACK;`

### F.4 Slow-query analysis

- **Aggregate view:** `pg_stat_statements` (always on in production).
- **Individual slow statements:** `log_min_duration_statement` (or sampled with `log_min_duration_sample`).
- **Plans of slow statements, automatically:** `auto_explain` (contrib):

```ini
shared_preload_libraries = 'pg_stat_statements,auto_explain'
auto_explain.log_min_duration = '1s'
auto_explain.log_analyze = on          # adds timing overhead to every statement (sampled below)
auto_explain.log_buffers = on
auto_explain.log_timing = off          # reduce overhead; row counts still shown
auto_explain.sample_rate = 0.05
```

- **Log analysis:** pgBadger (External OSS) turns logs into reports. Set `log_line_prefix`, `log_checkpoints`, `log_lock_waits`, `log_temp_files`, `log_autovacuum_min_duration` first.

### F.5 Statistics

```sql
ANALYZE orders;                                               -- refresh stats now
ALTER TABLE orders ALTER COLUMN status SET STATISTICS 1000;   -- finer histogram for a skewed column

-- Extended statistics for correlated columns (e.g. city and zip code)
CREATE STATISTICS orders_city_zip (dependencies, ndistinct, mcv) ON city, zip FROM orders;
ANALYZE orders;

-- When were tables last analyzed / vacuumed?
SELECT relname, n_live_tup, n_dead_tup, n_mod_since_analyze,
       last_analyze, last_autoanalyze, last_vacuum, last_autovacuum
FROM pg_stat_user_tables ORDER BY n_mod_since_analyze DESC LIMIT 20;
```

Partitioned **parent** tables are not analyzed by autovacuum; run `ANALYZE <parent>` after large loads if queries use parent-level statistics. After `pg_upgrade` from PG 18 onward, optimizer statistics are carried over (extended statistics are not; run `vacuumdb --all --analyze-only --missing-stats-only`).

### F.6 Partitioning

Declarative partitioning (RANGE, LIST, HASH) is native. Benefits: partition pruning, cheap retention (`DROP`/`DETACH` instead of `DELETE`), smaller per-partition indexes and vacuum.

```sql
CREATE TABLE events (
  event_id   bigint GENERATED ALWAYS AS IDENTITY,
  created_at timestamptz NOT NULL,
  tenant_id  int NOT NULL,
  payload    jsonb,
  PRIMARY KEY (event_id, created_at)          -- the partition key must be part of PK/unique constraints
) PARTITION BY RANGE (created_at);

CREATE TABLE events_2026_12 PARTITION OF events
  FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');
CREATE TABLE events_default PARTITION OF events DEFAULT;   -- optional catch-all

CREATE INDEX ON events (tenant_id, created_at);             -- created on every partition

-- Retention without DELETE (14+: CONCURRENTLY avoids blocking queries on the parent)
ALTER TABLE events DETACH PARTITION events_2025_11 CONCURRENTLY;
DROP TABLE events_2025_11;
```

Guidelines: partition when a table is large enough that maintenance or retention hurts (often > ~100 GB or when you need time-based retention), not by habit. Keep partition counts in the hundreds to low thousands; every partition costs planning time and lock-table entries (`max_locks_per_transaction`). Queries must filter on the partition key to benefit. Automate creation/retention with **pg_partman** (External OSS) or pg_cron jobs.

### F.7 Sharding

Not native. Options: **Citus** (extension, AGPL; distributes tables across worker nodes; also offered as elastic clusters in Azure Database for PostgreSQL flexible server), application-level sharding (tenant → database mapping), or `postgres_fdw` with partitions pointing at remote servers (limited: no parallel cross-shard execution, no global transactions guarantees beyond 2PC you manage).

### F.8 Parallelism

Parallel sequential/index/bitmap scans, joins, aggregates, `CREATE INDEX` (B-tree, BRIN, GIN 18+), `VACUUM` index cleanup (manual `VACUUM (PARALLEL n)`; autovacuum parallel index workers arrive in 19). Check whether workers actually launched:

```sql
EXPLAIN (ANALYZE) SELECT count(*) FROM big_table;     -- look for "Workers Planned: 4  Workers Launched: 4"
SELECT datname, parallel_workers_to_launch, parallel_workers_launched FROM pg_stat_database;  -- PG 18+
```

"Launched < Planned" means `max_parallel_workers` / `max_worker_processes` are exhausted.

### F.9 Batching and bulk load (fastest paths)

| Path | Speed | Notes |
|---|---|---|
| `COPY ... FROM` / `\copy` | Fastest | Text, CSV or binary. PG 17+: `ON_ERROR ignore` skips bad rows |
| `COPY` into a new / truncated table in the same transaction with `wal_level = minimal` | Fastest possible (skips WAL) | Only when no replication/archiving: not for normal production |
| Multi-row `INSERT ... VALUES (...), (...)` | Good | 100–1000 rows per statement; pgJDBC `reWriteBatchedInserts=true` |
| `INSERT ... SELECT` / `MERGE` (15+) | Good for set-based transforms | — |
| `UNLOGGED` staging table | Fast, no WAL | **Contents are lost (truncated) after a crash and not replicated** |
| Single-row inserts with autocommit | Slowest | One fsync per row unless `synchronous_commit = off` |

Bulk-load recipe for a large initial load: create the table without secondary indexes and foreign keys → `COPY` → `CREATE INDEX` (with high `maintenance_work_mem` and `max_parallel_maintenance_workers`) → add constraints → `ANALYZE` → `VACUUM (FREEZE)` if the table is mostly static (avoids a later anti-wraparound rewrite of every page). Temporarily raise `max_wal_size` during the load.

Large `UPDATE`/`DELETE`: do them in batches (e.g. 10k–50k rows per transaction, keyed by primary key range) so locks are short, autovacuum can keep up and replicas do not lag.

### F.10 Vacuum, bloat and freezing

```sql
-- Dead tuples and last vacuum per table
SELECT relname, n_live_tup, n_dead_tup,
       round(100.0 * n_dead_tup / nullif(n_live_tup + n_dead_tup, 0), 1) AS dead_pct,
       last_autovacuum, autovacuum_count
FROM pg_stat_user_tables ORDER BY n_dead_tup DESC LIMIT 20;

-- Transaction ID age per database (wraparound risk). Alert well before ~1.5 billion.
SELECT datname, age(datfrozenxid) AS xid_age, mxid_age(datminmxid) AS mxid_age
FROM pg_database ORDER BY xid_age DESC;

-- Oldest table freeze ages
SELECT c.oid::regclass AS table_name, age(c.relfrozenxid) AS xid_age,
       pg_size_pretty(pg_total_relation_size(c.oid)) AS size
FROM pg_class c WHERE c.relkind IN ('r','m','t') ORDER BY xid_age DESC LIMIT 20;

-- What is vacuum doing right now?
SELECT p.pid, p.relid::regclass, p.phase, p.heap_blks_scanned, p.heap_blks_total, p.index_vacuum_count
FROM pg_stat_progress_vacuum p;

-- What prevents dead rows from being removed? (the "xmin horizon")
SELECT 'session' AS source, pid::text, backend_xmin, now() - xact_start AS age FROM pg_stat_activity WHERE backend_xmin IS NOT NULL
UNION ALL
SELECT 'slot', slot_name, xmin, NULL FROM pg_replication_slots WHERE xmin IS NOT NULL
UNION ALL
SELECT 'prepared xact', gid, transaction, now() - prepared FROM pg_prepared_xacts
ORDER BY 4 DESC NULLS LAST;
```

Exact bloat measurement: `pgstattuple` (contrib) — `SELECT * FROM pgstattuple('orders');` reads the whole table; `pgstattuple_approx()` is cheaper. Reclaiming space from a bloated table:

| Tool | Locks | Notes |
|---|---|---|
| `VACUUM` | None blocking DML | Makes space reusable; returns space to the OS only from the end of the file |
| `VACUUM FULL` / `CLUSTER` | `ACCESS EXCLUSIVE` for the whole run | Rewrites the table; needs 2× space |
| **pg_repack** (External OSS) | Brief exclusive locks at start/end | Online rewrite; needs a PK or unique index |
| **pg_squeeze** (External OSS) | Brief locks | Online, uses logical decoding |
| `REPACK [CONCURRENTLY]` (**19+**) | Concurrent mode avoids blocking reads/writes | New core command replacing `VACUUM FULL`/`CLUSTER`; syntax `REPACK [ ( VERBOSE | ANALYZE | CONCURRENTLY ) ] [ table [ USING INDEX [ index ] ] ]`; takes an ACCESS EXCLUSIVE lock unless `CONCURRENTLY` (not allowed for a whole-database repack); concurrent mode uses replication slots (`max_repack_replication_slots`, default 5, server start) |

### F.11 Locking and deadlock prevention

- Row locks (`FOR UPDATE`, `FOR NO KEY UPDATE`, `FOR SHARE`, `FOR KEY SHARE`) and table locks (8 modes). Most DDL takes `ACCESS EXCLUSIVE`, which waits behind running queries **and blocks every new query queued behind it**.
- **Always** run migrations with `SET lock_timeout = '5s'` and retry, so a blocked `ALTER TABLE` does not stall the application.
- Deadlocks: acquire locks in a consistent order (e.g. sort IDs before updating), keep transactions short, use `SELECT ... FOR UPDATE SKIP LOCKED` for job queues.
- Safe DDL patterns: `ADD COLUMN` with a constant or volatile-free default is instant (11+); add `NOT NULL`/FK/CHECK as `NOT VALID` then `VALIDATE CONSTRAINT` (weaker lock); `CREATE INDEX CONCURRENTLY`; `ALTER TABLE ... DETACH PARTITION CONCURRENTLY`.

```sql
-- Who blocks whom
SELECT a.pid AS blocked_pid, left(a.query, 60) AS blocked_query,
       b.pid AS blocking_pid, left(b.query, 60) AS blocking_query, b.state AS blocking_state,
       now() - b.xact_start AS blocking_xact_age
FROM pg_stat_activity a
JOIN LATERAL unnest(pg_blocking_pids(a.pid)) AS bp(pid) ON true
JOIN pg_stat_activity b ON b.pid = bp.pid;
```

### F.12 Read/write path tuning summary

| Goal | Levers |
|---|---|
| Faster commits | Fast WAL device (low fsync latency), `synchronous_commit = off` for loss-tolerant sessions, `commit_delay` for many tiny concurrent commits, batching |
| Less WAL | Longer checkpoints (`max_wal_size`, `checkpoint_timeout`), `wal_compression`, fewer indexes, HOT updates (fillfactor), avoid updating unchanged columns |
| Faster reads | Right indexes, current statistics, enough cache, `random_page_cost` matching storage, `effective_io_concurrency`, AIO (18+), partition pruning |
| Smaller data | Correct types (`int` vs `bigint`, `timestamptz`, `numeric` only when needed), column order to reduce alignment padding, LZ4 TOAST compression, dropping unused indexes |

### F.13 Storage layout and compression

- **TOAST compression:** `pglz` default through 18, **`lz4` default from 19** (if built with LZ4). Set per column: `ALTER TABLE t ALTER COLUMN payload SET COMPRESSION lz4;` (applies to newly written values).
- **No native table-level columnar compression** in core. Options: TimescaleDB compression/hypercore (External; some features under the Timescale License), Citus columnar access method (External OSS), Hydra columnar (External OSS), or offloading cold data to Parquet via FDWs/lakehouse.
- **Tablespaces** place objects on different volumes (e.g. fast NVMe for hot indexes). Avoid on managed services, where they are mostly not useful or not supported.
- **Column order:** put fixed-width, 8-byte-aligned columns first to reduce padding on very large tables.

**Official docs:** [Performance tips](https://www.postgresql.org/docs/current/performance-tips.html) · [Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html) · [Index types](https://www.postgresql.org/docs/current/indexes-types.html) · [Partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html) · [Populating a database](https://www.postgresql.org/docs/current/populate.html) · [Routine vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html) · [Explicit locking](https://www.postgresql.org/docs/current/explicit-locking.html) · [Parallel query](https://www.postgresql.org/docs/current/parallel-query.html) · [Extended statistics](https://www.postgresql.org/docs/current/planner-stats.html) · [pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html) · [auto_explain](https://www.postgresql.org/docs/current/auto-explain.html) · [pgstattuple](https://www.postgresql.org/docs/current/pgstattuple.html)

---

## G. Scalability & High Availability

### G.1 Scaling options

| Option | What it scales | Label | Notes |
|---|---|---|---|
| Vertical scaling (bigger host) | Everything | built-in | Simplest and often cheapest up to large sizes; needs a restart/failover to change memory parameters |
| Read replicas (streaming / hot standby) | Reads | built-in | Asynchronous by default: replicas lag; route only reads that tolerate staleness |
| Connection pooling | Concurrency | requires external infra (PgBouncer) | Usually the first fix before adding hardware |
| Partitioning | Large-table maintenance, pruning | built-in | Not horizontal scaling (one node) |
| Logical replication | Selective/cross-version copies, upgrades, CDC | built-in | Not a write-scaling mechanism; no automatic conflict resolution between two writable nodes |
| Sharding (Citus, app-level) | Writes + storage across nodes | requires external infra (extension) / managed | Data model must be designed around a distribution key |
| Aurora PostgreSQL, AlloyDB | Storage separated from compute; up to 15 Aurora replicas sharing storage | paid / managed only | Different storage engine underneath; check feature differences |
| Aurora Limitless Database | Managed horizontal write scaling | paid / managed only | Engine versions `16.X-limitless`; I/O-Optimized storage, Enhanced Monitoring and Performance Insights (≥31 days) required; check the AWS region list |

**Write scaling** in core PostgreSQL is vertical: one primary accepts writes. Before sharding, reduce write amplification (fewer indexes, HOT updates, batching, `wal_compression`, partition-based retention) and scale up.

### G.2 Replication modes

| Mode | Data loss on primary failure (RPO) | Commit latency | Config |
|---|---|---|---|
| Asynchronous streaming | Up to the replication lag (usually < 1 s on healthy networks) | None added | default |
| `synchronous_commit = remote_write` with sync standby | Only if the standby OS crashes at the same time | + network RTT | `synchronous_standby_names` |
| `synchronous_commit = on` with sync standby | Zero (WAL flushed on standby) | + RTT + standby fsync | same |
| `synchronous_commit = remote_apply` | Zero, and reads on that standby see the commit | Highest | same |
| Quorum: `ANY 1 (a, b)` | Zero if one of two confirms | Lowest of the two | `synchronous_standby_names = 'ANY 1 (a, b)'` |
| Logical replication | Up to apply lag | None added | `CREATE PUBLICATION` / `CREATE SUBSCRIPTION` |

Synchronous commit can also be set **per transaction**: keep the cluster async and use `SET LOCAL synchronous_commit = on` only for money-moving transactions (if a sync standby is configured), or the reverse.

**Physical replica setup (self-managed):**

```bash
# On the primary: role and pg_hba.conf entry
psql -c "CREATE ROLE replicator WITH REPLICATION LOGIN PASSWORD '<secret>';"
# pg_hba.conf:  hostssl replication replicator <replica_ip>/32 scram-sha-256

# On the replica host (empty data directory): clone, create slot, write standby config
pg_basebackup -h <primary_host> -U replicator -D "$PGDATA" \
  --wal-method=stream --checkpoint=fast --progress \
  --create-slot --slot=<replica_slot_name> --write-recovery-conf
# --write-recovery-conf writes primary_conninfo + primary_slot_name to postgresql.auto.conf and creates standby.signal
pg_ctl -D "$PGDATA" start
```

```sql
-- On the primary: replica status and lag
SELECT application_name, client_addr, state, sync_state,
       pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn)) AS replay_lag_bytes,
       write_lag, flush_lag, replay_lag
FROM pg_stat_replication;

-- On the replica
SELECT pg_is_in_recovery(), now() - pg_last_xact_replay_timestamp() AS replay_delay;   -- delay misleading when primary is idle
SELECT status, sender_host, latest_end_lsn, latest_end_time FROM pg_stat_wal_receiver;
```

**Logical replication:**

```sql
-- Publisher (wal_level = logical; restart required before PG 19)
CREATE PUBLICATION app_pub FOR TABLE orders, customers;     -- or FOR ALL TABLES / FOR TABLES IN SCHEMA s (15+)
-- Subscriber (schema must already exist: pg_dump --schema-only | psql)
CREATE SUBSCRIPTION app_sub
  CONNECTION 'host=<publisher> dbname=appdb user=<repl_user> password=<secret> sslmode=verify-full'
  PUBLICATION app_pub;
SELECT * FROM pg_stat_subscription;
SELECT * FROM pg_stat_subscription_stats;   -- errors, conflicts (conflict columns 18+)
```

Logical replication limits: DDL is not replicated; sequences are not replicated before 19 (19 adds sequence synchronisation); large objects are not replicated; tables need a primary key or `REPLICA IDENTITY` for UPDATE/DELETE. PG 17 added `pg_createsubscriber` (convert a physical standby into a logical subscriber) and failover slots (`sync_replication_slots`).

### G.3 Automatic failover

PostgreSQL itself does **not** fail over automatically. Tools:

| Tool | Label | How it decides | Notes |
|---|---|---|---|
| **Patroni** | External tool (OSS, MIT) | Leader lock in a DCS (etcd, Consul, ZooKeeper, or Kubernetes API) | The most common self-managed choice; REST API for health checks; manages config centrally |
| **CloudNativePG** | External tool (OSS, Apache 2.0) | Kubernetes API (no external DCS) | Kubernetes-native |
| **repmgr** | External tool (OSS) | repmgrd daemons + witness | Older approach; still maintained (5.5.2, Nov 2026), supports PG 13–18, not 19 yet |
| **pg_auto_failover** | External tool (OSS) | Monitor node | v2.2 (Apr 2025); supports PG 13–18, not 19 yet |
| Managed HA (RDS Multi-AZ, Aurora, Azure zone-redundant HA, Cloud SQL regional HA, AlloyDB) | Managed-service only | Provider-managed | Typical failover 30–120 s for instance-based, often faster for Aurora/AlloyDB ⚠️ VERIFY: these failover times are rough estimates; check each provider's documented figures |

**Patroni starting config (excerpt):**

```yaml
# /etc/patroni/patroni.yml
scope: pg-prod                      # cluster name
name: <node_name>
restapi:
  listen: 0.0.0.0:8008
  connect_address: <node_ip>:8008
etcd3:
  hosts: <etcd1>:2379,<etcd2>:2379,<etcd3>:2379
bootstrap:
  dcs:
    ttl: 30                          # seconds (default 30): leader lock lifetime
    loop_wait: 10                    # seconds (default 10)
    retry_timeout: 10                # seconds (default 10)
    maximum_lag_on_failover: 1048576 # bytes (Patroni default); replicas lagging more are not promoted
    synchronous_mode: false          # 'on' or 'quorum' for zero data loss (with synchronous_node_count)
    postgresql:
      use_pg_rewind: true            # requires wal_log_hints=on or data checksums
      use_slots: true
      parameters:
        max_connections: 300
        shared_buffers: 16GB
        wal_level: replica
        hot_standby: on
        max_wal_senders: 10
        max_replication_slots: 10
        wal_log_hints: on
        max_slot_wal_keep_size: 50GB
postgresql:
  listen: 0.0.0.0:5432
  connect_address: <node_ip>:5432
  data_dir: /var/lib/postgresql/18/main
  bin_dir: /usr/lib/postgresql/18/bin
  authentication:
    replication: { username: replicator, password: <secret> }
    superuser:   { username: postgres,   password: <secret> }
```

```bash
patronictl -c /etc/patroni/patroni.yml list                 # members, roles, lag, timeline
patronictl -c /etc/patroni/patroni.yml switchover pg-prod   # planned, zero-loss role change
patronictl -c /etc/patroni/patroni.yml edit-config          # change DCS-managed parameters cluster-wide
patronictl -c /etc/patroni/patroni.yml restart pg-prod      # rolling restart for postmaster-level params
```

With Patroni, change parameters through `patronictl edit-config` (not `ALTER SYSTEM`), or Patroni will overwrite them.

### G.4 Load balancing and routing

- **HAProxy + Patroni REST API**: health checks on `GET /primary` (or `/leader`) for the write port and `GET /replica` (optionally `?lag=<max_bytes>`) for the read port.
- **libpq multi-host**: `target_session_attrs=read-write` for writers, `prefer-standby` + `load_balance_hosts=random` (16+) for readers.
- **Kubernetes**: CloudNativePG creates `-rw`, `-ro` and `-r` Services.
- **Managed**: RDS/Aurora cluster endpoints (writer, reader), Azure read replicas with virtual endpoints (read-write and read-only endpoints that survive role changes), Cloud SQL read pools (Enterprise Plus only).
- Read-your-writes: route a user's reads to the primary for a short time after their writes, or (19+) use the new `WAIT FOR LSN 'lsn' [ WITH ( MODE 'standby_replay', TIMEOUT '5s', NO_THROW ) ]` command to wait for an LSN (modes: `standby_replay`, `standby_write`, `standby_flush`, `primary_flush`).

### G.5 Backup, restore and PITR

| Method | Type | Label | Use |
|---|---|---|---|
| `pg_dump` / `pg_dumpall` / `pg_restore` | Logical | built-in | Single databases, migrations, small DBs; not for PITR |
| `pg_basebackup` | Physical full | built-in | Base backup for replicas and PITR |
| `pg_basebackup --incremental` + `pg_combinebackup` | Physical incremental (17+) | built-in | Needs `summarize_wal = on` |
| **pgBackRest** | Physical full/diff/incr, parallel, compression, encryption, S3/Azure/GCS, async WAL archive | requires external infra (OSS) | The standard for self-managed production; actively maintained (2.60.1, Nov 2026) |
| **WAL-G**, **Barman** | Same category | requires external infra (OSS) | Alternatives; Barman Cloud is used by CloudNativePG |
| Managed snapshots + PITR | Physical | paid / managed only | RDS/Aurora (retention up to 35 days), Azure, Cloud SQL, AlloyDB |

**PITR restore outline (core tools):**

```bash
# 1. Restore the base backup into an empty data dir (or pgbackrest restore --type=time ...)
# 2. Tell recovery where WAL is and where to stop:
cat >> "$PGDATA/postgresql.auto.conf" <<'EOF'
restore_command = 'pgbackrest --stanza=<stanza> archive-get %f "%p"'
recovery_target_time = '<YYYY-MM-DD HH:MM:SS+00>'
recovery_target_action = 'promote'
EOF
touch "$PGDATA/recovery.signal"
pg_ctl -D "$PGDATA" start
```

### G.6 DR patterns and typical RPO/RTO

The ranges below are **achievable ranges on well-run systems**, not guarantees. Measure your own with regular restore and failover drills.

| Pattern | Typical RPO | Typical RTO | Label |
|---|---|---|---|
| Nightly `pg_dump` only | Up to 24 h | Hours (restore + index rebuild) | built-in |
| Base backup + continuous WAL archiving (PITR) | Seconds to `archive_timeout` (e.g. ≤ 1 min) | Minutes to hours (depends on size and WAL to replay) | built-in + storage |
| Async streaming replica, manual promote | Seconds (lag) | Minutes (human in the loop) | built-in |
| Async replica + Patroni/CloudNativePG | Seconds; bounded by `maximum_lag_on_failover` | ~30 s–2 min | requires external infra |
| Sync/quorum replica + Patroni (`synchronous_mode`) | 0 | ~30 s–2 min | requires external infra |
| Managed Multi-AZ / zone-redundant HA | 0 (synchronous storage or replica) | ~1–2 min (Aurora / AlloyDB often less) | paid / managed only |
| Cross-region async replica (self-managed or managed) | Seconds to minutes | Minutes to an hour (promote + DNS/app reconfig) | built-in / managed |
| Delayed replica (`recovery_min_apply_delay = '4h'`) | Protects against human error within the delay window | Minutes (replay to just before the mistake) | built-in |

Multi-region active-active writes are not supported natively. Bi-directional logical replication is possible from PG 16 (`origin = none`) but needs conflict-free partitioning of writes; commercial multi-master products (External tool (commercial), e.g. EDB Postgres Distributed 6.x, an extension for community PostgreSQL, EDB Postgres Extended or EDB Postgres Advanced Server) exist for this. ⚠️ VERIFY licensing terms with EDB if you consider it.

**Official docs:** [High availability, load balancing and replication](https://www.postgresql.org/docs/current/high-availability.html) · [Streaming replication](https://www.postgresql.org/docs/current/warm-standby.html) · [Hot standby](https://www.postgresql.org/docs/current/hot-standby.html) · [Logical replication](https://www.postgresql.org/docs/current/logical-replication.html) · [Continuous archiving and PITR](https://www.postgresql.org/docs/current/continuous-archiving.html) · [pg_basebackup](https://www.postgresql.org/docs/current/app-pgbasebackup.html) · [pg_combinebackup](https://www.postgresql.org/docs/current/app-pgcombinebackup.html) · [Patroni](https://patroni.readthedocs.io/en/latest/) · [pgBackRest](https://pgbackrest.org/) · [CloudNativePG](https://cloudnative-pg.io/documentation/current/)

---

## H. Resource Utilization & Cost Optimization

The aim: every vCPU, GB of RAM, IOPS and stored byte is doing useful work. PostgreSQL waste usually hides in four places: **too many idle connections**, **bloat and unused indexes**, **abandoned replication slots / WAL**, and **instances sized for a peak that never comes** (or databases nobody uses).

### H.1 Detecting over-provisioned resources

Thresholds are **investigation triggers**, not verdicts. Look at at least 2–4 weeks including month-end peaks.

| Resource | Signal | How to measure | Investigate when |
|---|---|---|---|
| CPU | Low sustained utilisation | OS / cloud metrics (p95 over weeks); `pg_stat_activity` active count | p95 CPU < ~30% and active sessions ≪ vCPUs |
| RAM | Working set much smaller than `shared_buffers` + OS cache | `pg_buffercache_summary()` (many unused buffers), OS cache hit, total DB size | DB size (hot part) < ~30% of RAM and near-100% hit ratio |
| Connections | Most connections idle | `pg_stat_activity` grouped by state | > ~80% `idle` at peak |
| IOPS / throughput | Provisioned far above use | Cloud metrics; `pg_stat_io` | p95 < ~30% of provisioned IOPS (io1/io2/premium tiers) |
| Storage | Allocated ≫ used | `pg_database_size`, filesystem usage | < ~40% used and growth flat |
| Replicas | Replicas with almost no queries | `pg_stat_database` (xact_commit) on each replica | Near-zero reads on a replica that is not an HA standby |
| Parallel workers | Workers configured but never launched | `pg_stat_database.parallel_workers_launched` (18+) | Zero for weeks on an analytics-sized config |

```sql
-- Active vs idle connections right now (sample this every minute into a table for trends)
SELECT state, count(*) FROM pg_stat_activity WHERE backend_type = 'client backend' GROUP BY state;

-- Transactions per second since stats reset, per database
SELECT datname, xact_commit + xact_rollback AS xacts,
       round((xact_commit + xact_rollback) / extract(epoch FROM now() - stats_reset)::numeric, 1) AS tps
FROM pg_stat_database WHERE datname IS NOT NULL;
```

### H.2 Detecting under-provisioned resources

| Resource | Signal | How to measure | Investigate when |
|---|---|---|---|
| CPU | Run queue, high CPU with many `active` sessions | OS load vs vCPUs; `pg_stat_activity` active count | Active sessions consistently > ~2 × vCPUs or CPU p95 > ~80% |
| RAM | Reads from disk, temp spills, swap | `pg_stat_io` reads with high `read_time`, `temp_bytes` in `pg_stat_database`, OS swap | Swapping at all; temp bytes growing daily |
| Disk I/O | Wait events `IO:DataFileRead`, `IO:WALSync`; high read/fsync latency | `pg_stat_activity.wait_event`, `pg_stat_io` timings (with `track_io_timing`) | Many sessions waiting on IO; WAL sync > ~5–10 ms |
| WAL / checkpoints | Requested (not timed) checkpoints | `pg_stat_checkpointer` (17+) `num_requested` vs `num_timed`; `pg_stat_bgwriter` before 17 | Requested > ~10% |
| Autovacuum | Workers always busy; dead tuples growing | `pg_stat_progress_vacuum` always has `autovacuum_max_workers` rows; `n_dead_tup` trend | Workers saturated for hours |
| Connections | Pool waits | PgBouncer `SHOW POOLS` `cl_waiting`, `maxwait` | `maxwait` > ~100 ms regularly |
| Lock contention | Lock wait events | `wait_event_type = 'Lock'`; `log_lock_waits` | Lock waits frequent at peak |

```sql
-- Wait-event sampling: what are active sessions waiting on? (run repeatedly)
SELECT wait_event_type, wait_event, count(*)
FROM pg_stat_activity
WHERE state = 'active' AND backend_type = 'client backend'
GROUP BY 1, 2 ORDER BY 3 DESC;

-- Checkpoints: timed vs requested (PG 17+)
SELECT num_timed, num_requested, write_time, sync_time, buffers_written FROM pg_stat_checkpointer;
-- PG 15–16: SELECT checkpoints_timed, checkpoints_req, buffers_backend FROM pg_stat_bgwriter;

-- Temp spills per database
SELECT datname, temp_files, pg_size_pretty(temp_bytes) AS temp_bytes FROM pg_stat_database WHERE datname IS NOT NULL;

-- I/O by backend type and context (PG 16+); bytes columns from 18
SELECT backend_type, object, context, reads, read_time, writes, write_time, fsyncs, fsync_time
FROM pg_stat_io WHERE reads > 0 OR writes > 0 ORDER BY reads + writes DESC LIMIT 20;
```

### H.3 Right-sizing procedure

1. **Baseline** 2–4 weeks: CPU, RAM, IOPS, throughput, connections (active vs idle), TPS, p95/p99 latency, cache hit, temp bytes, WAL rate (`pg_current_wal_lsn()` deltas).
2. **Remove waste first** (H.8 checklist): pooler, unused indexes, bloat, dead slots, idle databases. These change the baseline.
3. **Compute the target:** CPU so that p95 peak ≈ 60–70%; RAM so the hot working set fits in `shared_buffers` + OS cache; IOPS = p99 observed × 1.3–1.5.
4. **Test** the new size with a replay (pgbench custom scripts, pgreplay, or a shadow replica).
5. **Change** via failover to a resized replica (self-managed/Patroni) or the managed service's modify operation in a maintenance window. Re-derive memory parameters from the new RAM.
6. **Watch** for two weeks; keep a rollback plan (old size still available).
7. Consider **ARM instances** (e.g. AWS Graviton) and **reserved / committed-use pricing** for steady-state production.

### H.4 Idle detection, auto-suspend, pause and scale-to-zero

Core PostgreSQL has no auto-suspend; an idle server still costs its full instance price. Options:

| Option | Label | Behaviour |
|---|---|---|
| Amazon RDS / Aurora provisioned: **stop instance/cluster** | Managed-service only | Stops compute billing (storage still billed); **automatically restarts after 7 days** |
| **Aurora Serverless v2** | Managed-service only | Scales in ACUs (Aurora capacity units) between a min and max; supports a minimum of 0 ACU with automatic pause after an idle period on supported engine versions (listed on AWS's "Aurora Serverless v2 capacity" page); no instance charge while paused; resume typically takes about 15 s, so set client timeouts above that |
| Azure Database for PostgreSQL – Flexible Server: **stop/start** | Managed-service only | Stop for up to 7 days, then it starts automatically; storage still billed |
| Google Cloud SQL: stop instance (activation policy `NEVER`) | Managed-service only | Compute not billed while stopped; storage and IPs still billed; not supported for read replicas |
| **Neon**: scale to zero (autosuspend) | Managed-service only | Compute suspends after an idle period; suspends after 5 min idle and wakes in a few hundred ms; paid plans can disable it; only for computes up to 16 CU |
| Self-managed: schedule stop/start of dev/test VMs (cron, cloud schedulers) | External | Use for non-prod |
| Kubernetes: CloudNativePG hibernation | External tool (OSS) | Declaratively shuts down instances while keeping volumes: `kubectl annotate cluster <name> --overwrite cnpg.io/hibernation=on` removes Pods, keeps PVCs |

```sql
-- Idle database detection: databases with no new transactions since the last check
-- (snapshot this daily into a table and compare)
SELECT datname, xact_commit, xact_rollback, tup_returned, numbackends, stats_reset
FROM pg_stat_database WHERE datname NOT IN ('template0', 'template1');

-- Tables never read since stats reset (candidates for archival)
SELECT schemaname, relname, seq_scan, idx_scan, n_tup_ins, n_tup_upd, n_tup_del,
       pg_size_pretty(pg_total_relation_size(relid)) AS size
FROM pg_stat_user_tables
WHERE coalesce(seq_scan, 0) + coalesce(idx_scan, 0) = 0
ORDER BY pg_total_relation_size(relid) DESC LIMIT 20;
```

```bash
# Examples (managed services)
aws rds stop-db-instance --db-instance-identifier <instance_id>
aws rds stop-db-cluster  --db-cluster-identifier  <aurora_cluster_id>
az postgres flexible-server stop --resource-group <rg> --name <server_name>
gcloud sql instances patch <instance_name> --activation-policy=NEVER
```

### H.5 Autoscaling options and limits

| Option | Label | Limits |
|---|---|---|
| Aurora Serverless v2 (ACU range) | Managed-service only | Scales compute and memory; `max_connections` derived from max ACU; scaling is not instantaneous for big jumps |
| Aurora replica auto scaling | Managed-service only | Adds/removes reader instances on CPU or connection targets |
| RDS / Azure / Cloud SQL **storage autogrow** | Managed-service only | Storage only grows; it cannot shrink without a migration |
| Neon autoscaling | Managed-service only | Compute range per endpoint |
| Kubernetes HPA on replicas | External | Read replicas only; a new replica needs a full base copy (slow for big DBs) |
| Self-managed CPU/RAM | — | No live autoscaling; resize via failover |

### H.6 Workload isolation and query cost controls

PostgreSQL has **no resource groups / WLM**. Use:

```sql
-- Separate roles per workload, with their own limits
CREATE ROLE reporting LOGIN CONNECTION LIMIT 20;
ALTER ROLE reporting SET statement_timeout = '10min';
ALTER ROLE reporting SET work_mem = '256MB';
ALTER ROLE reporting SET temp_file_limit = '20GB';
ALTER ROLE reporting SET max_parallel_workers_per_gather = 4;
ALTER ROLE reporting SET default_transaction_read_only = on;

ALTER ROLE app_rw SET statement_timeout = '15s';
ALTER ROLE app_rw SET idle_in_transaction_session_timeout = '60s';
ALTER ROLE app_rw SET max_parallel_workers_per_gather = 0;    -- keep OLTP predictable
```

- Route reporting to a **replica** (with `hot_standby_feedback` and larger `max_standby_streaming_delay`), or to a logical replica / warehouse.
- Separate PgBouncer pools per workload with their own `pool_size`.
- Hard CPU/IO isolation needs separate instances or OS cgroups (systemd slices per instance on shared hosts).

### H.7 Storage lifecycle

| Technique | Effect | How |
|---|---|---|
| Time-partitioning + `DROP`/`DETACH` | Instant retention, no bloat | F.6, pg_partman `retention` |
| Archive cold partitions | Move to cheaper storage | Export with `COPY` to Parquet/CSV in object storage, or keep detached partitions on a slower tablespace |
| TOAST compression `lz4` | Smaller large values, faster than pglz | `default_toast_compression = lz4` (default in 19) |
| `wal_compression = lz4/zstd` | Less WAL to store, archive, replicate | C.5 |
| Backup retention + compression | Backup storage cost | pgBackRest `repo1-retention-full`, compression type `zst`/`lz4` |
| Drop unused indexes | Often 20–50% of DB size on older schemas | H.8 |
| Fix bloat | Reclaims wasted space | pg_repack / `REPACK` (19) |
| Managed storage tiers | Price per GB/IOPS | e.g. gp3 vs io2 on RDS; Aurora Standard vs I/O-Optimized (AWS: if I/O spend is above 25% of total Aurora spend, I/O-Optimized can save up to 40%; no per-request I/O charges) |

### H.8 Network and egress cost notes (cloud)

- Cross-AZ traffic (app ↔ DB, primary ↔ replica, PgBouncer placement) can be billed per GB on some clouds; keep app, pooler and the DB endpoint in the same zone where HA design allows. ⚠️ VERIFY: check each provider's pricing page for whether managed replication traffic between zones is billed.
- Cross-region replicas and backups copy every WAL byte: `wal_compression` and fewer full-page writes (longer checkpoints) reduce this.
- Logical replication/CDC to other clouds is egress; filter publications to needed tables (and row filters / column lists, 15+).
- Large result sets to clients are egress: paginate and select only needed columns.

### H.9 Waste Hunt checklist

- [ ] **Idle connections** — `SELECT state, count(*) FROM pg_stat_activity GROUP BY 1;` → many `idle`: add/fix pooler, shrink app pools.
- [ ] **Idle in transaction** — `SELECT count(*) FROM pg_stat_activity WHERE state LIKE 'idle in transaction%' AND now() - state_change > interval '1 min';` → set `idle_in_transaction_session_timeout`.
- [ ] **Unused indexes** — `SELECT s.relname, s.indexrelname, pg_size_pretty(pg_relation_size(s.indexrelid)) FROM pg_stat_user_indexes s JOIN pg_index i USING (indexrelid) WHERE s.idx_scan = 0 AND NOT i.indisunique AND NOT i.indisprimary ORDER BY pg_relation_size(s.indexrelid) DESC;` → check replicas too (stats are per node) before dropping.
- [ ] **Duplicate indexes** — `SELECT indrelid::regclass AS tbl, array_agg(indexrelid::regclass) AS dup_indexes FROM pg_index GROUP BY indrelid, indkey::text, indclass::text, coalesce(indexprs::text, ''), coalesce(indpred::text, '') HAVING count(*) > 1;`
- [ ] **Table bloat** — `SELECT * FROM pgstattuple_approx('<table>');` on the largest tables; dead/free space > ~30% → tune autovacuum, then pg_repack.
- [ ] **Abandoned replication slots** — `SELECT slot_name, active, pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) AS retained FROM pg_replication_slots;` → drop inactive ones (`SELECT pg_drop_replication_slot('<slot>');`).
- [ ] **Failing WAL archive** — `SELECT failed_count, last_failed_wal, last_failed_time FROM pg_stat_archiver;` → WAL piles up in `pg_wal`.
- [ ] **Never-used tables** — query in H.4 → archive or drop after confirming with owners.
- [ ] **Idle databases** — compare `pg_stat_database.xact_commit` day over day → consolidate or stop.
- [ ] **Temp spills** — `SELECT datname, temp_files, pg_size_pretty(temp_bytes) FROM pg_stat_database;` → tune queries/`work_mem` per role.
- [ ] **Oversized `max_connections`** — `SHOW max_connections;` vs peak used → lower it behind a pooler (frees shared memory and lock table).
- [ ] **Requested checkpoints** — `pg_stat_checkpointer` (17+) → raise `max_wal_size` to cut write I/O.
- [ ] **Orphaned prepared transactions** — `SELECT * FROM pg_prepared_xacts;` → commit/rollback (they block vacuum).
- [ ] **Large unlogged/temp leftovers and orphaned files** — `SELECT relname, relpersistence, pg_size_pretty(pg_total_relation_size(oid)) FROM pg_class WHERE relpersistence IN ('u','t') ORDER BY pg_total_relation_size(oid) DESC LIMIT 10;`
- [ ] **Idle non-prod managed instances** — cloud CLI listing + stop schedules (H.4).

**Official docs:** [Monitoring statistics (pg_stat_io, pg_stat_checkpointer)](https://www.postgresql.org/docs/current/monitoring-stats.html) · [Routine vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html) · [Replication slots](https://www.postgresql.org/docs/current/warm-standby.html#STREAMING-REPLICATION-SLOTS) · [Amazon RDS stop instance](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_StopInstance.html) · [Aurora Serverless v2](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2.html) · [Azure Flexible Server stop/start](https://learn.microsoft.com/en-us/azure/postgresql/flexible-server/how-to-stop-start-server-portal) · [Cloud SQL start/stop](https://cloud.google.com/sql/docs/postgres/start-stop-restart-instance) · [Neon scale to zero](https://neon.com/docs/introduction/scale-to-zero)

---

## I. Security & Access Management

Community PostgreSQL has a single edition: every core security feature below is `Native` unless marked otherwise.

### I.1 Authentication (`pg_hba.conf`)

`pg_hba.conf` rules are matched **top to bottom; first match wins**. Format: `type  database  user  address  method  [options]`.

| Method | Use | Notes |
|---|---|---|
| `scram-sha-256` | Password auth (default for new setups since 14) | Use this for all password logins |
| `md5` | Legacy password auth | **Deprecated in 18**; 19 warns on successful MD5 logins. Migrate: set `password_encryption = scram-sha-256`, then reset each password |
| `password` | Clear-text password | Never use without TLS |
| `cert` | TLS client certificate (CN → role) | Strong for service-to-service |
| `peer` / `ident` | OS user = DB user (local socket / identd) | `peer` is good for local admin access |
| `gss` / `sspi` | Kerberos / Windows SSPI | Enterprise SSO |
| `ldap` | Bind/search against LDAP | Password goes to the server: require TLS |
| `pam`, `bsd` | OS auth modules | — |
| `oauth` (18+) | OAuth 2.0 bearer tokens via a validator library (`oauth_validator_libraries`) | Needs a validator module; libpq built with libcurl |
| `radius` | RADIUS | **Removed in 19** |
| `trust` | No authentication | > ⚠️ Danger: anyone who can reach the socket/port connects as any role, including superuser. Only for local throwaway dev |
| `reject` | Deny | Use to block ranges explicitly |

```conf
# pg_hba.conf  (production pattern)
# TYPE    DATABASE      USER            ADDRESS            METHOD
local     all           postgres                           peer
local     all           all                                scram-sha-256
hostssl   appdb         app_rw          10.20.0.0/16       scram-sha-256
hostssl   appdb         +readonly       10.20.0.0/16       scram-sha-256   # '+' = members of role
hostssl   replication   replicator      10.30.0.0/24       scram-sha-256
hostssl   all           all             0.0.0.0/0          cert clientcert=verify-full
host      all           all             0.0.0.0/0          reject           # no non-TLS TCP at all
```

Reload after edits (`SELECT pg_reload_conf();`) and check `pg_hba_file_rules` for errors first.

**Cloud identity:** RDS/Aurora IAM database authentication (Managed-service only), Azure Database for PostgreSQL Microsoft Entra ID authentication (Managed-service only), Cloud SQL / AlloyDB IAM database authentication (Managed-service only).

### I.2 Authorization and least privilege

- Roles are users and groups. Privileges: `CONNECT`/`CREATE`/`TEMP` on databases; `USAGE`/`CREATE` on schemas; `SELECT`/`INSERT`/`UPDATE`/`DELETE`/`TRUNCATE`/`REFERENCES`/`TRIGGER`/`MAINTAIN` (17+) on tables; column-level `SELECT`/`UPDATE`; `EXECUTE` on functions.
- **PG 15+:** `PUBLIC` no longer has `CREATE` on the `public` schema in new databases (a common security fix for older clusters: `REVOKE CREATE ON SCHEMA public FROM PUBLIC;`).
- **Predefined roles** let you avoid superuser for operations: `pg_monitor`, `pg_read_all_stats`, `pg_read_all_settings`, `pg_stat_scan_tables`, `pg_signal_backend`, `pg_read_all_data` / `pg_write_all_data` (14+), `pg_checkpoint` (15+), `pg_use_reserved_connections` and `pg_create_subscription` (16+), `pg_maintain` (17+). Since 15, `GRANT SET ON PARAMETER <name> TO <role>` delegates individual superuser-only settings.
- Managed services do not give you a real superuser (`rds_superuser`, `azure_pg_admin`, `cloudsqlsuperuser` instead).

**Least-privilege example (owner / app / read-only / migration):**

```sql
-- Ownership role: owns objects, nobody logs in as it
CREATE ROLE app_owner NOLOGIN;
CREATE SCHEMA app AUTHORIZATION app_owner;
REVOKE ALL ON DATABASE appdb FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

-- Group roles
CREATE ROLE app_readwrite NOLOGIN;
CREATE ROLE app_readonly  NOLOGIN;
GRANT CONNECT ON DATABASE appdb TO app_readwrite, app_readonly;
GRANT USAGE ON SCHEMA app TO app_readwrite, app_readonly;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA app TO app_readwrite;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA app TO app_readwrite;
GRANT SELECT ON ALL TABLES IN SCHEMA app TO app_readonly;

-- Future objects created by app_owner get the same grants
ALTER DEFAULT PRIVILEGES FOR ROLE app_owner IN SCHEMA app
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_readwrite;
ALTER DEFAULT PRIVILEGES FOR ROLE app_owner IN SCHEMA app
  GRANT USAGE, SELECT ON SEQUENCES TO app_readwrite;
ALTER DEFAULT PRIVILEGES FOR ROLE app_owner IN SCHEMA app
  GRANT SELECT ON TABLES TO app_readonly;

-- Login roles (secrets from a vault, rotated)
CREATE ROLE svc_orders LOGIN PASSWORD '<from_secret_manager>' IN ROLE app_readwrite CONNECTION LIMIT 100;
CREATE ROLE bi_reader  LOGIN PASSWORD '<from_secret_manager>' IN ROLE app_readonly  CONNECTION LIMIT 20;
CREATE ROLE migrator   LOGIN PASSWORD '<from_secret_manager>';
GRANT app_owner TO migrator;                -- migrations run as: SET ROLE app_owner;

-- Monitoring without superuser
CREATE ROLE monitoring LOGIN PASSWORD '<from_secret_manager>' IN ROLE pg_monitor;
```

### I.3 Row-level and column-level security

```sql
-- Column-level: hide salary from analysts
REVOKE SELECT ON app.employees FROM app_readonly;
GRANT SELECT (emp_id, emp_name, dept_id) ON app.employees TO app_readonly;

-- Row-level security: tenants see only their rows
ALTER TABLE app.orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.orders FORCE ROW LEVEL SECURITY;          -- applies to the table owner too
CREATE POLICY tenant_isolation ON app.orders
  USING (tenant_id = current_setting('app.tenant_id')::int)
  WITH CHECK (tenant_id = current_setting('app.tenant_id')::int);
-- App sets per transaction (works with PgBouncer transaction mode):
--   BEGIN; SET LOCAL app.tenant_id = '42'; ... COMMIT;
```

Superusers and roles with `BYPASSRLS` bypass policies. Index the policy columns (`tenant_id`) or RLS will slow every query.

### I.4 Encryption

| Layer | Option | Label |
|---|---|---|
| In transit | TLS (`ssl = on`), clients with `sslmode=verify-full` | Native |
| At rest (whole disk) | LUKS/dm-crypt, encrypted cloud volumes (EBS/Managed Disks/PD with KMS) | OS / cloud |
| At rest (managed) | Storage encryption with provider or customer-managed keys | Managed-service only |
| Transparent Data Encryption (TDE) | **Not in community PostgreSQL**. Available in vendor distributions (e.g. EDB Postgres Advanced Server: External tool (commercial)) and Percona's `pg_tde` (External tool (OSS); its `tde_heap` access method works only with Percona Server for PostgreSQL 17/18 and does not yet encrypt temp files or statistics) | External |
| Column-level | `pgcrypto` (`pgp_sym_encrypt`, `crypt()` for password hashes); prefer app-side encryption so keys never reach the DB | Native (contrib) |
| Backups | pgBackRest `repo1-cipher-type = aes-256-cbc`, encrypted object storage | External tool (OSS) |

```ini
# postgresql.conf: TLS
ssl = on
ssl_cert_file = '/etc/postgresql/tls/server.crt'
ssl_key_file  = '/etc/postgresql/tls/server.key'     # mode 0600, owned by postgres
ssl_ca_file   = '/etc/postgresql/tls/ca.crt'         # to verify client certificates
ssl_min_protocol_version = 'TLSv1.2'
# ssl_groups (18+) / ssl_tls13_ciphers (18+) for curve and cipher control
```

```bash
# Client side: always verify the server certificate in production
psql "host=<db_host> dbname=appdb user=<user> sslmode=verify-full sslrootcert=/path/ca.crt"
```

```sql
SELECT pid, ssl, version, cipher, client_dn FROM pg_stat_ssl JOIN pg_stat_activity USING (pid);  -- who uses TLS
```

PG 17+ also supports direct TLS negotiation (`sslnegotiation=direct` in libpq) to save a round trip.

### I.5 Secret management

- Store passwords in a secret manager (HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, GCP Secret Manager); never in code or `PGPASSWORD` in CI logs.
- **Vault database secrets engine** issues short-lived PostgreSQL roles on demand (External tool; OSS/commercial editions).
- RDS Proxy + Secrets Manager, or IAM auth tokens, remove static passwords from apps (Managed-service only).
- Rotate with `ALTER ROLE ... PASSWORD`; use `VALID UNTIL` for temporary access. PG 19 adds `password_expiration_warning_threshold` to warn users before expiry.

### I.6 Network restrictions

- `listen_addresses` = private interfaces only; firewall/security groups allow 5432/6432 from app subnets only.
- `pg_hba.conf` with narrow CIDRs, `hostssl` only, and a final `reject`.
- Managed: private endpoints (AWS PrivateLink / VPC, Azure Private Link or VNet integration, GCP Private Service Connect / private IP); disable public access.

### I.7 Audit logging

| Tool | Label | What it logs |
|---|---|---|
| `log_statement = 'ddl'`, `log_connections`, `log_disconnections` | Native | DDL and sessions (no object-level detail) |
| **pgaudit** | External tool (OSS, PostgreSQL License); available on major managed services | Session and object audit (`pgaudit.log = 'ddl, role, write'`) in a structured format |
| `log_line_prefix` with user, db, app, client | Native | Context for every log line |
| Event triggers | Native | Custom DDL audit tables |

```ini
shared_preload_libraries = 'pg_stat_statements,pgaudit'
pgaudit.log = 'ddl, role'          # add 'write' for data changes (high volume)
pgaudit.log_parameter = off        # parameters may contain personal data
```

### I.8 Data masking

No native dynamic data masking. Options: views exposing masked columns + column privileges (Native), **PostgreSQL Anonymizer** extension (External tool (OSS)) for static and dynamic masking, or masking in the ETL path for non-prod copies.

### I.9 Hardening checklist (short)

- [ ] No `trust` rules except local dev; `hostssl` + `scram-sha-256` or `cert` everywhere.
- [ ] `password_encryption = scram-sha-256`; no remaining MD5 hashes: `SELECT rolname FROM pg_authid WHERE rolpassword LIKE 'md5%';`
- [ ] Apps never connect as superuser or object owner.
- [ ] `REVOKE CREATE ON SCHEMA public FROM PUBLIC` on clusters created before 15.
- [ ] Untrusted languages (`plpython3u`, `plperlu`) not installed unless required.
- [ ] `SECURITY DEFINER` functions set `search_path` explicitly.
- [ ] `COPY ... TO/FROM PROGRAM` and file access only for `pg_execute_server_program` / `pg_read_server_files` members you trust.
- [ ] Minor versions current (security fixes ship in minors).

**Official docs:** [Client authentication](https://www.postgresql.org/docs/current/client-authentication.html) · [pg_hba.conf](https://www.postgresql.org/docs/current/auth-pg-hba-conf.html) · [Predefined roles](https://www.postgresql.org/docs/current/predefined-roles.html) · [Row security policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) · [SSL/TLS](https://www.postgresql.org/docs/current/ssl-tcp.html) · [Encryption options](https://www.postgresql.org/docs/current/encryption-options.html) · [pgcrypto](https://www.postgresql.org/docs/current/pgcrypto.html) · [pgaudit](https://github.com/pgaudit/pgaudit) · [Security information](https://www.postgresql.org/support/security/)

---

## J. Monitoring & Observability

### J.1 System views and functions

| View / function | What it shows |
|---|---|
| `pg_stat_activity` | Every session: state, wait event, query, transaction age |
| `pg_stat_statements` (extension) | Cumulative statistics per normalized query |
| `pg_stat_database` | Per-DB commits, rollbacks, hits/reads, temp files, deadlocks, sessions (14+) |
| `pg_stat_user_tables` / `pg_stat_user_indexes` / `pg_statio_*` | Scans, tuples, dead tuples, vacuum/analyze times, I/O per table/index |
| `pg_stat_io` (16+) | I/O by backend type, object and context; bytes columns from 18 |
| `pg_stat_checkpointer` (17+) / `pg_stat_bgwriter` | Checkpoints and background writing (checkpoint columns moved out of `pg_stat_bgwriter` in 17) |
| `pg_stat_wal` (14+) | WAL records, FPIs, bytes, buffers full |
| `pg_stat_replication`, `pg_stat_wal_receiver`, `pg_replication_slots`, `pg_stat_replication_slots` (14+) | Replication and slot state |
| `pg_stat_subscription`, `pg_stat_subscription_stats` | Logical replication |
| `pg_stat_archiver` | WAL archiving success/failure |
| `pg_stat_progress_vacuum` / `_analyze` / `_create_index` / `_cluster` / `_basebackup` / `_copy` | Progress of long operations |
| `pg_locks`, `pg_blocking_pids()` | Locks and blockers |
| `pg_wait_events` (17+) | Descriptions of all wait events |
| `pg_aios` (18+) | In-flight asynchronous I/O |
| `pg_stat_lock`, `pg_stat_recovery`, `pg_stat_autovacuum_scores` (19+) | New in 19; columns in the 19 docs, "Monitoring Database Activity" chapter |

**PG 19 monitoring change:** wait event names changed (`BUFFERPIN` type renamed `BUFFER`, `BufferPin` → `BufferCleanup`, `BufferContent` split into `BufferShared`/`BufferShareExclusive`/`BufferExclusive`). Update dashboards and alerts that match these names before upgrading.

### J.2 Key metrics and what "bad" looks like

| Metric | Source | Bad looks like (investigation trigger) |
|---|---|---|
| Connections used / max | `pg_stat_activity` vs `max_connections` | > ~80% |
| Idle in transaction | `pg_stat_activity` | Any session > a few minutes |
| Longest transaction age | `max(now() - xact_start)` | > ~15 min on OLTP |
| TPS and rollback ratio | `pg_stat_database` | Rollbacks > ~5% (or sudden change) |
| Cache hit ratio | `pg_stat_database` | OLTP < ~99% sustained (with real disk reads) |
| Temp bytes | `pg_stat_database.temp_bytes` | Growing steadily |
| Deadlocks | `pg_stat_database.deadlocks` | Any increase |
| Replication lag | `pg_stat_replication.replay_lag` / bytes | Above your RPO (e.g. > 10 s or > 100 MB) |
| Slot retained WAL | `pg_replication_slots` | Growing; inactive slots |
| XID age | `age(datfrozenxid)` | > ~500 M investigate; > ~1.5 B urgent (hard stop near 2 B) |
| Dead tuples / bloat | `pg_stat_user_tables` | dead > ~20% on large tables |
| Checkpoints requested | `pg_stat_checkpointer` | > ~10% of checkpoints |
| Archive failures | `pg_stat_archiver.failed_count` | Any increase |
| Disk free (`PGDATA`, `pg_wal`) | OS | < ~20% free |
| Lock waits | `wait_event_type = 'Lock'` | Sustained |
| Statement latency | `pg_stat_statements.mean_exec_time` | Regression vs baseline |

### J.3 Integrations

| Tool | Label | Notes |
|---|---|---|
| **postgres_exporter** (`prometheus-community/postgres_exporter`) | External tool (OSS) | Standard Prometheus exporter; run as a `pg_monitor` role |
| **pgbouncer_exporter** (`prometheus-community/pgbouncer_exporter`) | External tool (OSS) | PgBouncer pools and stats |
| Grafana dashboards | External tool (OSS) | Community dashboard "PostgreSQL Database" ID 9628 built for postgres_exporter (now prometheus-community); last updated Dec 2024, so check panels against your exporter's metric names |
| **pgwatch** (CYBERTEC) | External tool (OSS) | Self-contained Postgres monitoring with Grafana dashboards |
| **pgBadger** | External tool (OSS) | Log analyser reports |
| **pganalyze** | External tool (commercial) | Query/plan insights, index advisor |
| **OpenTelemetry Collector** `postgresqlreceiver` | External tool (OSS) | Metrics into any OTel backend |
| **Datadog** Postgres integration / **New Relic** PostgreSQL integration | External tool (commercial) | Agent-based metrics, query samples, DBM features |
| **Amazon CloudWatch Database Insights / Performance Insights** | Managed-service only | Load by wait event and SQL. AWS now calls this CloudWatch Database Insights (Advanced mode adds lock analysis, execution plans and fleet views) |
| **Azure Monitor + Query Store (Azure Database for PostgreSQL)** | Managed-service only | Metrics, query store, intelligent performance |
| **Cloud SQL Query Insights**, AlloyDB query insights | Managed-service only | Query-level metrics in the console |

### J.4 Slow query logging

```ini
log_min_duration_statement = 500ms
log_line_prefix = '%m [%p] %q%u@%d app=%a client=%h qid=%Q '   # %Q = query id (14+), needs compute_query_id
log_lock_waits = on
log_temp_files = 10MB
log_autovacuum_min_duration = 5s
log_checkpoints = on
```

```bash
pgbadger --prefix '%m [%p] %q%u@%d app=%a client=%h qid=%Q ' /var/log/postgresql/postgresql-*.log -o report.html
```

### J.5 Top 15 monitoring queries / commands

```sql
-- 1. Sessions by state
SELECT state, count(*) FROM pg_stat_activity WHERE backend_type = 'client backend' GROUP BY 1;

-- 2. Long-running queries (> 5 min)
SELECT pid, usename, now() - query_start AS runtime, state, left(query, 100)
FROM pg_stat_activity WHERE state <> 'idle' AND now() - query_start > interval '5 minutes' ORDER BY runtime DESC;

-- 3. Oldest open transactions (hold back vacuum)
SELECT pid, usename, state, now() - xact_start AS xact_age, left(query, 80)
FROM pg_stat_activity WHERE xact_start IS NOT NULL ORDER BY xact_start LIMIT 10;

-- 4. Blocking chains
SELECT pid, pg_blocking_pids(pid) AS blocked_by, wait_event_type, wait_event, left(query, 80)
FROM pg_stat_activity WHERE cardinality(pg_blocking_pids(pid)) > 0;

-- 5. Top queries by total time
SELECT queryid, calls, round(total_exec_time) AS total_ms, round(mean_exec_time::numeric, 2) AS mean_ms, left(query, 80)
FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT 10;

-- 6. Cache hit ratio per database
SELECT datname, round(100.0 * blks_hit / nullif(blks_hit + blks_read, 0), 2) AS hit_pct FROM pg_stat_database WHERE datname IS NOT NULL;

-- 7. Replication lag (on primary)
SELECT application_name, state, sync_state, replay_lag,
       pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn)) AS lag_bytes FROM pg_stat_replication;

-- 8. Replication slots and retained WAL
SELECT slot_name, slot_type, active, wal_status,
       pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) AS retained_wal
FROM pg_replication_slots;

-- 9. Wraparound risk
SELECT datname, age(datfrozenxid) AS xid_age, round(100.0 * age(datfrozenxid) / 2000000000, 1) AS pct_to_wrap
FROM pg_database ORDER BY xid_age DESC;

-- 10. Dead tuples and vacuum recency
SELECT relname, n_dead_tup, n_live_tup, last_autovacuum, last_autoanalyze
FROM pg_stat_user_tables ORDER BY n_dead_tup DESC LIMIT 10;

-- 11. Largest relations
SELECT relname, pg_size_pretty(pg_total_relation_size(relid)) AS total, pg_size_pretty(pg_indexes_size(relid)) AS indexes
FROM pg_stat_user_tables ORDER BY pg_total_relation_size(relid) DESC LIMIT 10;

-- 12. Unused indexes
SELECT relname, indexrelname, idx_scan, pg_size_pretty(pg_relation_size(indexrelid)) AS size
FROM pg_stat_user_indexes WHERE idx_scan = 0 ORDER BY pg_relation_size(indexrelid) DESC LIMIT 10;

-- 13. Checkpoints (17+)
SELECT num_timed, num_requested, round(write_time / 1000) AS write_s, round(sync_time / 1000) AS sync_s FROM pg_stat_checkpointer;

-- 14. WAL generation rate: run twice, N seconds apart, and diff
SELECT pg_current_wal_lsn(), now();
-- then: SELECT pg_size_pretty(pg_wal_lsn_diff('<lsn_2>', '<lsn_1>'));

-- 15. Archiver health
SELECT archived_count, last_archived_wal, last_archived_time, failed_count, last_failed_wal, last_failed_time FROM pg_stat_archiver;
```

```bash
# Bonus: PgBouncer pool saturation
psql -h <pgbouncer_host> -p 6432 -U pgbouncer_stats pgbouncer -c "SHOW POOLS;"
```

**Official docs:** [Monitoring database activity](https://www.postgresql.org/docs/current/monitoring.html) · [Cumulative statistics system](https://www.postgresql.org/docs/current/monitoring-stats.html) · [Progress reporting](https://www.postgresql.org/docs/current/progress-reporting.html) · [Viewing locks](https://www.postgresql.org/docs/current/monitoring-locks.html) · [Error reporting and logging](https://www.postgresql.org/docs/current/runtime-config-logging.html) · [postgres_exporter](https://github.com/prometheus-community/postgres_exporter) · [pgBadger](https://github.com/darold/pgbadger) · [pgwatch](https://github.com/cybertec-postgresql/pgwatch)

---

## K. Maintenance & Administration

### K.1 Backup and restore commands

```bash
# Logical: one database, directory format, parallel (fastest pg_dump format for large DBs)
pg_dump -h <host> -U <user> -d appdb -Fd -j 8 -f /backups/appdb_$(date +%F)
pg_restore -h <host> -U <user> -d appdb_restore -j 8 /backups/appdb_<date>
pg_dumpall -h <host> -U postgres --globals-only > globals.sql     # roles and tablespaces (not in pg_dump)

# Physical full backup (tar, compressed, with WAL)
pg_basebackup -h <host> -U replicator -D /backups/base_$(date +%F) -Ft -z -Xs -P --checkpoint=fast

# PG 17+: incremental (requires summarize_wal = on)
pg_basebackup -h <host> -U replicator -D /backups/incr_1 --incremental=/backups/base_<date>/backup_manifest
pg_combinebackup /backups/base_<date> /backups/incr_1 -o /restore/full       # synthesize a full backup
pg_verifybackup /backups/base_<date>                                          # check against the manifest
```

```bash
# pgBackRest (self-managed production)
pgbackrest --stanza=<stanza> stanza-create
pgbackrest --stanza=<stanza> check                      # verifies archiving works end-to-end
pgbackrest --stanza=<stanza> --type=full backup
pgbackrest --stanza=<stanza> --type=diff backup
pgbackrest --stanza=<stanza> info
pgbackrest --stanza=<stanza> --delta --type=time --target='<YYYY-MM-DD HH:MM:SS+00>' --target-action=promote restore
```

A backup is only real once a **restore** has been tested. Automate a weekly restore into a scratch host and run `pg_amcheck` plus a row-count smoke test.

### K.2 Upgrades

**Minor (e.g. 18.6 → 18.7):** install packages, restart (or rolling: replicas first, then switchover, then old primary). Read the release notes for "reindex required" items.

**Major (e.g. 16 → 18):**

| Method | Downtime | Notes |
|---|---|---|
| `pg_upgrade --link` | Minutes (independent of size) | Hard links: old cluster unusable after start of new one; keep a backup |
| `pg_upgrade --clone` | Minutes | Reflink-capable filesystems (XFS reflink, Btrfs, APFS) |
| `pg_upgrade --swap` (18+) | Minutes | Swaps directories; potentially fastest |
| `pg_upgrade` (copy) | Proportional to size | Safest, needs 2× disk |
| Logical replication (blue/green) | Seconds (switchover) | New cluster on new version subscribes to old; cut over; works across hosts/OS. Sequences need manual sync before 19 |
| `pg_dump` / `pg_restore` | Proportional to size | Simplest; small DBs |
| Managed: RDS/Aurora Blue/Green Deployments, Azure in-place major upgrade, Cloud SQL in-place major upgrade | Varies | Managed-service only |

```bash
# pg_upgrade dry run, then real run (both clusters stopped; run as postgres)
/usr/lib/postgresql/18/bin/pg_upgrade \
  -b /usr/lib/postgresql/16/bin -B /usr/lib/postgresql/18/bin \
  -d /var/lib/postgresql/16/main -D /var/lib/postgresql/18/main \
  -o '-c config_file=/etc/postgresql/16/main/postgresql.conf' \
  -O '-c config_file=/etc/postgresql/18/main/postgresql.conf' \
  --link --jobs=8 --check
# drop --check to run. Then:
vacuumdb --all --analyze-in-stages --missing-stats-only   # PG 18+ keeps optimizer stats; this fills the gaps
# (upgrading INTO 15–17: run vacuumdb --all --analyze-in-stages, since stats are not carried over)
```

Upgrade gotchas: PG 18 `initdb` enables checksums by default, so `pg_upgrade` from a non-checksum cluster needs `initdb --no-data-checksums` (or enable checksums on the old cluster first). PG 19 refuses clusters with `btree_gist` indexes on `inet`/`cidr` and requires re-dumping older dumps made with `standard_conforming_strings = off`. Extensions must be installed in the new version's binaries first. Logical replication slots survive `pg_upgrade` only from 17+ sources.

### K.3 Migration and schema-migration tools

| Tool | Category | Notes |
|---|---|---|
| `pg_upgrade`, `pg_dump`, logical replication, `pg_createsubscriber` (17+) | Native | See above |
| **pgcopydb** | External tool (OSS) | Fast parallel copy between PostgreSQL servers, with CDC follow mode |
| **AWS DMS**, **Azure Database Migration Service**, **Google Database Migration Service** | Managed-service only | Heterogeneous and homogeneous migrations |
| **Flyway**, **Liquibase** | External tool (OSS core + commercial editions) | Versioned SQL migrations (JVM) |
| **Sqitch**, **golang-migrate**, **Atlas**, **Alembic** (SQLAlchemy), framework migrations (Rails, Django, Prisma) | External tool (OSS) | Pick one per service |

Migration safety rules: `SET lock_timeout`, create indexes `CONCURRENTLY`, add constraints `NOT VALID` then `VALIDATE`, backfill in batches, never rewrite a big table in one transaction during business hours.

### K.4 Index and statistics maintenance

```sql
-- Rebuild a bloated or corrupted index without blocking writes (12+)
REINDEX INDEX CONCURRENTLY orders_customer_id_idx;

-- Find invalid indexes left by a failed CREATE/REINDEX CONCURRENTLY
SELECT indexrelid::regclass FROM pg_index WHERE NOT indisvalid;

-- Verify B-tree (and heap, 14+) integrity
CREATE EXTENSION amcheck;
SELECT bt_index_check('orders_pkey'::regclass, heapallindexed => true);
```

```bash
pg_amcheck -d appdb --heapallindexed --jobs=4          # 14+: CLI wrapper for amcheck
vacuumdb -d appdb --analyze-only --jobs=4              # refresh statistics
```

Collation changes: after an OS/glibc upgrade, text index order can change. Check `SELECT * FROM pg_database WHERE datcollversion <> pg_database_collation_actual_version(oid);` (15+) and reindex affected indexes, then `ALTER DATABASE ... REFRESH COLLATION VERSION`. The `builtin` locale provider (17+) avoids glibc dependency for `C.UTF-8`-style collation.

### K.5 Cleanup and archival

- Retention by partition drop (F.6) or batched deletes.
- Purge old rows from audit/log tables to object storage: `COPY (SELECT ... WHERE created_at < ...) TO PROGRAM 'gzip > /archive/x.csv.gz'` (requires `pg_execute_server_program`) or `\copy` from a client.
- Remove old WAL only through the archive tool's retention (never delete files from `pg_wal` by hand).
- Rotate server logs (`log_rotation_age`, `log_rotation_size`, or logrotate).

### K.6 Health-check script

```bash
#!/usr/bin/env bash
# pg_health.sh: quick daily health check. Usage: PGHOST=<host> PGUSER=<monitoring_role> ./pg_health.sh <dbname>
set -euo pipefail
DB="${1:-postgres}"
q() { psql -X -At -d "$DB" -c "$1"; }

echo "== Server";        q "SELECT version();"
echo "== Uptime";        q "SELECT now() - pg_postmaster_start_time();"
echo "== In recovery";   q "SELECT pg_is_in_recovery();"
echo "== Connections";   q "SELECT count(*) || ' / ' || current_setting('max_connections') FROM pg_stat_activity;"
echo "== Idle in xact > 5 min"; q "SELECT count(*) FROM pg_stat_activity WHERE state LIKE 'idle in transaction%' AND now() - state_change > interval '5 min';"
echo "== Oldest xact";   q "SELECT coalesce(max(now() - xact_start)::text, 'none') FROM pg_stat_activity;"
echo "== XID age (max)"; q "SELECT max(age(datfrozenxid)) FROM pg_database;"
echo "== Replication";   q "SELECT application_name || ' ' || state || ' lag=' || coalesce(replay_lag::text, '0') FROM pg_stat_replication;"
echo "== Slots";         q "SELECT slot_name || ' active=' || active || ' retained=' || pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) FROM pg_replication_slots;" || true
echo "== Archiver";      q "SELECT 'failed=' || failed_count || ' last_failed=' || coalesce(last_failed_time::text, 'never') FROM pg_stat_archiver;"
echo "== Invalid indexes"; q "SELECT count(*) FROM pg_index WHERE NOT indisvalid;"
echo "== Deadlocks / temp"; q "SELECT sum(deadlocks) || ' deadlocks, ' || pg_size_pretty(sum(temp_bytes)) || ' temp' FROM pg_stat_database;"
```

(`pg_current_wal_lsn()` errors on a standby; the `|| true` keeps the script going there.)

### K.7 Replication health checks

- Primary: `pg_stat_replication` (state `streaming`, lag within RPO), `pg_replication_slots` (`active`, `wal_status` not `lost`/`unreserved`).
- Standby: `pg_stat_wal_receiver.status = 'streaming'`, `pg_last_wal_replay_lsn()` advancing.
- Patroni: `patronictl list` (all members `running`/`streaming`, lag in MB small); `curl -s http://<node>:8008/health`.
- Logical: `pg_stat_subscription_stats` error counters; `pg_replication_slots.confirmed_flush_lsn` advancing.

### K.8 Maintenance schedule (sample)

| Frequency | Task |
|---|---|
| Continuous | Autovacuum; WAL archiving; metrics/alerts; log shipping |
| Daily | Health-check script; backup success check (`pgbackrest info`); review slow-query log / top `pg_stat_statements`; check slots, XID age, archive failures; disk growth |
| Weekly | Restore test to scratch host; review bloat on top 20 tables; check unused/invalid indexes; `pg_amcheck` on a replica or restored copy; diff backups |
| Monthly | Apply minor release (if out); full backups; review parameter drift (`pg_settings` vs config repo); capacity trend and right-sizing review; failover drill (switchover) |
| Quarterly / yearly | DR drill (restore in another region); access review of roles; plan next major upgrade (stay within the 5-year support window) |

**Official docs:** [Backup and restore](https://www.postgresql.org/docs/current/backup.html) · [pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html) · [pg_upgrade](https://www.postgresql.org/docs/current/pgupgrade.html) · [Upgrading a cluster](https://www.postgresql.org/docs/current/upgrading.html) · [REINDEX](https://www.postgresql.org/docs/current/sql-reindex.html) · [amcheck](https://www.postgresql.org/docs/current/amcheck.html) · [pg_amcheck](https://www.postgresql.org/docs/current/app-pgamcheck.html) · [pg_combinebackup](https://www.postgresql.org/docs/current/app-pgcombinebackup.html) · [pgBackRest user guide](https://pgbackrest.org/user-guide.html) · [Release notes](https://www.postgresql.org/docs/release/)

---

## L. Extensions, Plugins & Ecosystem

Install contrib/core extensions with `CREATE EXTENSION <name>;` (those needing shared memory also require `shared_preload_libraries` + restart). On managed services only an allow-listed set is available (`SHOW rds.extensions;` on RDS, `azure.extensions` server parameter on Azure, Cloud SQL "supported extensions" page). Always check an extension supports your **major version** before upgrading PostgreSQL.

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| pg_stat_statements | extension (contrib) | Query statistics | preload + `CREATE EXTENSION` | PostgreSQL | All supported | PGDG |
| auto_explain | module (contrib) | Log plans of slow queries | `shared_preload_libraries` or `LOAD` | PostgreSQL | All | PGDG |
| pg_buffercache, pg_prewarm, pgstattuple, amcheck, pg_visibility, pg_walinspect (15+) | extension (contrib) | Cache, bloat, integrity, WAL inspection | `CREATE EXTENSION` | PostgreSQL | All | PGDG |
| postgres_fdw / dblink | extension (contrib) | Query remote PostgreSQL | `CREATE EXTENSION` | PostgreSQL | All | PGDG |
| pg_trgm, btree_gin, btree_gist, hstore, citext, pgcrypto, uuid-ossp, bloom | extension (contrib) | Indexing/data types/crypto helpers | `CREATE EXTENSION` | PostgreSQL | All (19: `btree_gist` inet/cidr change) | PGDG |
| **pg_partman** | extension | Automated time/ID partition creation and retention | package + `CREATE EXTENSION` (+ background worker optional) | PostgreSQL | 14+ for v5 | Community (Keith Fiske et al.) |
| **pg_repack** | extension + CLI | Online table/index rebuild to remove bloat | package + `CREATE EXTENSION`; `pg_repack` CLI | BSD-3-Clause | Broad | Community (reorg) |
| **pg_squeeze** | extension | Online bloat removal via logical decoding | preload + `CREATE EXTENSION` | PostgreSQL License (BSD-style) | Broad | CYBERTEC |
| **pg_cron** | extension | Cron-style scheduling inside the DB | preload + `CREATE EXTENSION` | PostgreSQL | Broad; on most managed services | Citus Data / Microsoft |
| **pgaudit** | extension | Audit logging | preload + `CREATE EXTENSION` | PostgreSQL | One release line per major version | pgaudit community |
| **PostGIS** | extension | Geospatial types, functions, indexes | package + `CREATE EXTENSION postgis` | GPL-2.0 | Broad | PostGIS PSC (OSGeo) |
| **pgvector** | extension | Vector type, HNSW/IVFFlat ANN indexes | package + `CREATE EXTENSION vector` | PostgreSQL | 15+ for v1.0 | pgvector community (Andrew Kane) |
| **TimescaleDB** | extension | Hypertables, compression/columnstore, continuous aggregates | preload + `CREATE EXTENSION` | Apache-2.0 (core) + Timescale License (TSL) for advanced features | 2.32.x supports PG 15–18; no released PG 19 support as of 2026-12-12 | Timescale (TigerData) |
| **Citus** | extension | Distributed tables (sharding), columnar AM | preload + `CREATE EXTENSION` | AGPL-3.0 | 14.x supports PG 16–18; no released PG 19 support as of 2026-12-12 | Microsoft / Citus Data |
| **pg_hint_plan** | extension | Planner hints in comments | preload or `LOAD` | BSD-3-Clause | One branch per major | OSSC (NTT) |
| **HypoPG** | extension | Hypothetical indexes for "what if" EXPLAIN | `CREATE EXTENSION` | PostgreSQL | Broad | Community |
| **pg_ivm** | extension | Incrementally maintained materialized views | package + `CREATE EXTENSION` | PostgreSQL | 13–19 (v1.17) | SRA OSS |
| **PostgreSQL Anonymizer** | extension | Data masking | package + `CREATE EXTENSION anon` | PostgreSQL | 14–18 (3.x); 15–19 planned for 4.x | Dalibo |
| PgBouncer | proxy / pooler | Connection pooling | package | ISC | All PG versions | PgBouncer project |
| Pgpool-II | proxy | Pooling, load balancing, watchdog | package | BSD-style | Broad | Pgpool Global Development Group |
| Patroni | HA tool | Automatic failover with DCS | `pip install patroni[etcd3]` / packages | MIT | Broad | Community (originally Zalando) |
| CloudNativePG | K8s operator | Postgres on Kubernetes | Helm / manifest | Apache-2.0 | Recent PG majors | CNCF project |
| pgBackRest | backup tool | Physical backup/restore, archive | package | MIT | Broad | pgBackRest project (active) |
| WAL-G, Barman | backup tool | Physical backup/archive | binary / package | Apache-2.0 / GPL-3.0 | Broad | Community / EDB |
| pgBadger | tool | Log reports | package | PostgreSQL | All | Community (Darold) |
| postgres_exporter | tool | Prometheus metrics | binary / container | Apache-2.0 | All | prometheus-community |
| pgJDBC, psycopg, node-postgres, pgx, Npgsql, asyncpg | drivers | Client libraries | language package managers | Various OSS | Current majors | Respective projects |

Archived / avoid for new work: `pg_pathman` (superseded by native declarative partitioning; no longer developed). Adopt `repmgr` or `pg_auto_failover` only after checking their current maintenance status (G.3).

**Official docs:** [Additional supplied modules (contrib)](https://www.postgresql.org/docs/current/contrib.html) · [CREATE EXTENSION](https://www.postgresql.org/docs/current/sql-createextension.html) · [PGXN (extension network)](https://pgxn.org/) · [pg_partman](https://github.com/pgpartman/pg_partman) · [pg_repack](https://github.com/reorg/pg_repack) · [pg_cron](https://github.com/citusdata/pg_cron) · [PostGIS](https://postgis.net/) · [pgvector](https://github.com/pgvector/pgvector) · [TimescaleDB](https://github.com/timescale/timescaledb) · [Citus](https://github.com/citusdata/citus) · [Amazon RDS supported extensions](https://docs.aws.amazon.com/AmazonRDS/latest/PostgreSQLReleaseNotes/postgresql-extensions.html)

---

## M. Workload Profiles (Production-Ready Configurations)

> These are **starting points to be validated with load testing** (pgbench custom scripts, a replay of production traffic, or a shadow replica). They are not optimal values. Each profile assumes PostgreSQL 18 on Linux with SSD/NVMe storage; notes say what differs on 15–17 and 19. On managed services, apply the same values through the parameter group / server parameters where allowed.

### M.1 Local development

**Assumptions:** laptop or Docker; 2–4 vCPU and 2–4 GB given to Postgres; < 10 GB data; 1–20 connections.

```ini
# postgresql.conf (or docker -c flags)
listen_addresses = 'localhost'
max_connections = 50
shared_buffers = 512MB
effective_cache_size = 1536MB
work_mem = 16MB
maintenance_work_mem = 256MB
random_page_cost = 1.1
shared_preload_libraries = 'pg_stat_statements,auto_explain'
auto_explain.log_min_duration = '200ms'
log_min_duration_statement = 100ms     # see slow queries early
log_statement = 'ddl'
log_lock_waits = on
jit = off                              # faster small queries; match prod setting
```

**Why:** surface slow queries and locks while developing; keep memory small. **Trade-offs:** not representative of prod performance; never use `fsync = off` unless the data is disposable (CI only).

### M.2 Small production

**Assumptions:** 4 vCPU, 16 GB RAM, 200–500 GB SSD; DB 50–200 GB; ≤ 500 TPS; app pools total 200 clients via PgBouncer; one async standby.

```ini
listen_addresses = '<private_ip>'
max_connections = 100
superuser_reserved_connections = 3
reserved_connections = 3                 # 16+
shared_buffers = 4GB                     # 25% of RAM
effective_cache_size = 11GB
work_mem = 16MB
maintenance_work_mem = 1GB
autovacuum_work_mem = 512MB
random_page_cost = 1.1
effective_io_concurrency = 16            # 18 default; 15–17: try 100–200 on SSD
max_worker_processes = 8
max_parallel_workers = 4
max_parallel_workers_per_gather = 2
jit = off
wal_level = replica
max_wal_size = 4GB
min_wal_size = 1GB
checkpoint_timeout = 15min
wal_compression = lz4
archive_mode = on
archive_command = 'pgbackrest --stanza=<stanza> archive-push %p'
max_slot_wal_keep_size = 20GB
idle_replication_slot_timeout = 2d       # 18+
autovacuum_max_workers = 3
autovacuum_vacuum_cost_limit = 1000
shared_preload_libraries = 'pg_stat_statements'
track_io_timing = on
log_min_duration_statement = 500ms
log_autovacuum_min_duration = 5s
log_lock_waits = on
log_temp_files = 10MB
log_line_prefix = '%m [%p] %q%u@%d app=%a '
ssl = on
password_encryption = scram-sha-256
```

```ini
; pgbouncer.ini (key lines)
pool_mode = transaction
max_client_conn = 1000
default_pool_size = 10
reserve_pool_size = 3
max_db_connections = 40
```

**What changed vs dev:** real durability and archiving, a pooler, TLS, bounded slot WAL, sensible logging thresholds. **Trade-offs:** one standby without automated failover means a manual promote (minutes of RTO); add Patroni when RTO matters.

### M.3 Medium production

**Assumptions:** 16 vCPU, 64 GB RAM, 1–2 TB NVMe/premium SSD; DB 0.5–1 TB; 1–5k TPS; Patroni with 1 sync + 1 async replica; PgBouncer tier (2 instances).

```ini
max_connections = 200
shared_buffers = 16GB
huge_pages = on                          # vm.nr_hugepages sized via postgres -C shared_memory_size_in_huge_pages
effective_cache_size = 44GB
work_mem = 32MB
hash_mem_multiplier = 2.0
maintenance_work_mem = 2GB
autovacuum_work_mem = 1GB
max_worker_processes = 16
max_parallel_workers = 8
max_parallel_workers_per_gather = 2
max_parallel_maintenance_workers = 4
io_method = worker                       # 18+ (default)
io_workers = 4                           # 18 only; on 19 use io_min_workers/io_max_workers
max_wal_size = 16GB
min_wal_size = 4GB
checkpoint_timeout = 15min
wal_compression = lz4
wal_log_hints = on                       # pg_rewind (checksums also allow it)
synchronous_standby_names = 'ANY 1 (<replica_a>, <replica_b>)'   # managed by Patroni synchronous_mode instead, if used
max_slot_wal_keep_size = 50GB
autovacuum_max_workers = 5
autovacuum_naptime = 30s
autovacuum_vacuum_cost_limit = 2000
track_activity_query_size = 4096
shared_preload_libraries = 'pg_stat_statements,auto_explain,pg_prewarm'
auto_explain.log_min_duration = '2s'
auto_explain.sample_rate = 0.1
```

Per-role settings: `app_rw` with `statement_timeout = '15s'`, `idle_in_transaction_session_timeout = '60s'`, `transaction_timeout = '5min'`; `reporting` routed to the async replica.

**What changed:** huge pages, more autovacuum capacity, sync quorum for zero data loss, cache warm-up after failover. **Trade-offs:** synchronous commit adds one network round trip per commit; with `ANY 1` of two standbys, losing both stalls writes (Patroni `synchronous_mode` without `strict` can fall back to async instead).

### M.4 High-throughput OLTP

**Assumptions:** 64 vCPU, 256–512 GB RAM, local NVMe RAID10 or very high-IOPS volumes; DB 2–5 TB; 10k–50k+ TPS of short transactions; thousands of client connections via multiple PgBouncer processes (`so_reuseport`).

```ini
max_connections = 300                    # ~2–4 × vCPU of *active* work; pooler absorbs the rest
shared_buffers = 64GB
huge_pages = on
effective_cache_size = 180GB
work_mem = 16MB                          # many concurrent sessions: keep per-op memory modest
maintenance_work_mem = 4GB
autovacuum_work_mem = 2GB
max_worker_processes = 32
max_parallel_workers = 16
max_parallel_workers_per_gather = 0      # predictable latency for short queries; enable per role where needed
jit = off
wal_buffers = 64MB
max_wal_size = 64GB
min_wal_size = 16GB
checkpoint_timeout = 30min
wal_compression = lz4
commit_delay = 0                         # test 10–200 µs only if fsync latency is the bottleneck
autovacuum_max_workers = 8               # 18+: changeable at reload up to autovacuum_worker_slots
autovacuum_naptime = 15s
autovacuum_vacuum_cost_limit = 4000
autovacuum_vacuum_cost_delay = 1ms
bgwriter_lru_maxpages = 1000
bgwriter_delay = 50ms
max_locks_per_transaction = 128          # on 19 the default is already 128 with new accounting
track_io_timing = on
```

**What changed:** larger WAL/checkpoint spacing to cut full-page writes, aggressive autovacuum, parallel query off by default, bigger background writer. **Trade-offs:** crash recovery can take longer (more WAL to replay after a crash; a failover to a replica avoids waiting for it); 64 GB shared buffers means longer shutdown checkpoints — run `CHECKPOINT;` before planned restarts.

### M.5 Read-heavy

**Assumptions:** medium primary (M.3) plus 2–5 read replicas; 90%+ reads; reporting queries of seconds to minutes on dedicated replicas.

Primary: as M.3. HA replica (promotion candidate): same as primary, `hot_standby_feedback = off`, `max_standby_streaming_delay = 30s`. Reporting replica:

```ini
# reporting replica only (not a failover candidate)
hot_standby = on
hot_standby_feedback = on                # fewer query cancellations; causes some bloat on primary
max_standby_streaming_delay = 15min      # let long reports finish; replica lag grows meanwhile
work_mem = 128MB
max_parallel_workers_per_gather = 4
jit = on                                 # long analytic queries may benefit
effective_cache_size = 48GB
```

Plus: covering indexes for top read queries, `pg_prewarm` on replicas, libpq `load_balance_hosts=random` (16+) or HAProxy `/replica?lag=<bytes>` checks, PgBouncer read pool. **Trade-offs:** replicas are eventually consistent; `hot_standby_feedback` on a long report can hold back vacuum on the primary — combine with `statement_timeout` for the reporting role.

### M.6 Write-heavy (ingest / event data)

**Assumptions:** 32 vCPU, 128 GB RAM, NVMe with separate WAL volume; append-mostly time-series or events, 50k–200k rows/s via `COPY` or multi-row inserts; time-based retention.

```ini
shared_buffers = 32GB
huge_pages = on
effective_cache_size = 90GB
maintenance_work_mem = 4GB
autovacuum_work_mem = 2GB
max_wal_size = 64GB
min_wal_size = 16GB
checkpoint_timeout = 30min
wal_compression = zstd                   # best WAL reduction if CPU headroom exists
wal_buffers = 64MB
synchronous_commit = on                  # set off per ingest session if losing the last few hundred ms is acceptable
autovacuum_vacuum_insert_scale_factor = 0.05   # keep visibility map current on append-only partitions
autovacuum_max_workers = 6
autovacuum_vacuum_cost_limit = 4000
default_toast_compression = lz4          # 19 default
max_parallel_maintenance_workers = 8
```

Plus: daily or hourly range partitions managed by pg_partman; minimal secondary indexes (BRIN on timestamp instead of B-tree where queries are range-based); `COPY` in batches; drop old partitions instead of deleting; consider TimescaleDB for compression and continuous aggregates. **Trade-offs:** fewer indexes slow some reads; `synchronous_commit = off` (per session) trades a small loss window for throughput, never corruption.

> ⚠️ Danger: do **not** reach for `fsync = off` or `full_page_writes = off` for ingest speed; use `synchronous_commit = off` per session, `COPY`, batching and unlogged staging tables (accepting their crash truncation) instead.

### M.7 Analytics

**Assumptions:** 32 vCPU, 256 GB RAM; DB 1–10 TB; tens of concurrent analysts; large scans and aggregations; tolerant of seconds-to-minutes latency.

```ini
max_connections = 100
shared_buffers = 64GB
effective_cache_size = 190GB
work_mem = 256MB                         # few concurrent queries; still multiplies per node/worker
hash_mem_multiplier = 3.0
maintenance_work_mem = 8GB
max_worker_processes = 32
max_parallel_workers = 24
max_parallel_workers_per_gather = 8
parallel_setup_cost = 500
jit = on                                 # explicitly on (19 default is off)
enable_partitionwise_join = on
enable_partitionwise_aggregate = on
effective_io_concurrency = 64
default_statistics_target = 250
temp_file_limit = 200GB                  # per process cap (set per role for analysts)
random_page_cost = 1.1
```

**Fit note:** PostgreSQL is a row store. It handles analytics well up to a few TB with partitioning, BRIN, parallel query and materialized views, but for multi-TB scans with high concurrency a columnar system is usually far cheaper per query: Citus columnar / TimescaleDB columnstore (extensions), DuckDB reading exports or the `pg_duckdb` extension (MIT, v1.2.x, supports PG 14–19), or a warehouse (see the [ClickHouse](../../warehouses/clickhouse/01-commands.md), [Snowflake](../../warehouses/snowflake/01-commands.md) and [BigQuery](../../warehouses/bigquery/01-commands.md) command files; full guides planned) fed by logical replication/CDC. Do not run heavy analytics on the OLTP primary: use a replica or a separate cluster. **Trade-offs:** large `work_mem` + parallel workers can exhaust RAM under concurrency; cap with per-role settings and connection limits.

**Official docs:** [Resource consumption](https://www.postgresql.org/docs/current/runtime-config-resource.html) · [WAL configuration](https://www.postgresql.org/docs/current/wal-configuration.html) · [pgbench](https://www.postgresql.org/docs/current/pgbench.html) · [Parallel query](https://www.postgresql.org/docs/current/parallel-query.html) · [Hot standby](https://www.postgresql.org/docs/current/hot-standby.html)

---

## N. Troubleshooting & Anti-Patterns

Format: **Symptom → Diagnose → Root causes → Fix → Prevent.**

### N.1 Connection exhaustion
- **Symptom:** `FATAL: sorry, too many clients already` or `remaining connection slots are reserved`.
- **Diagnose:** `SELECT usename, application_name, state, count(*) FROM pg_stat_activity GROUP BY 1,2,3 ORDER BY 4 DESC;` · PgBouncer `SHOW POOLS;`
- **Root causes:** no pooler; app pools × instances > `max_connections`; connection leaks; autoscaled app pods.
- **Fix:** terminate idle sessions of the offender (`SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE usename = '<role>' AND state = 'idle' AND now() - state_change > interval '10 min';`); put PgBouncer in front; shrink app pools.
- **Prevent:** pooler + per-role `CONNECTION LIMIT`; `reserved_connections` for ops (16+); alert at 80%.

### N.2 High CPU
- **Diagnose:** `pg_stat_statements` ordered by `total_exec_time`; `pg_stat_activity` active count; `top -c` shows which backends (PID → `pg_stat_activity.pid`).
- **Root causes:** missing indexes (seq scans in loops), bad plans after stale stats, too many active connections, JIT on short queries, spinning retries.
- **Fix:** index/rewrite top queries; `ANALYZE`; `jit = off` for OLTP; limit active connections via pool size.
- **Prevent:** query review with `EXPLAIN` in CI for critical paths; `pg_stat_statements` dashboards with regressions alerts.

### N.3 High memory / OOM kills
- **Symptom:** kernel OOM killer messages; postmaster restarts all backends ("terminated by signal 9").
- **Diagnose:** `dmesg -T | grep -i oom`; `pg_log_backend_memory_contexts(<pid>)` on a growing backend; count of active connections × `work_mem`.
- **Root causes:** high `work_mem` × many nodes × parallel workers × many sessions; huge numbers of partitions per query (catalog caches); too many connections; memory leaks in extensions.
- **Fix:** lower `work_mem` globally, raise per role; cut connections via pooler; set `vm.overcommit_memory = 2`.
- **Prevent:** memory budget formula (E.6); container memory requests = limits; alerts on RSS.

### N.4 Disk saturation (I/O)
- **Diagnose:** `iostat -x 1`; wait events `IO:DataFileRead`, `IO:WALSync`, `IO:DataFileWrite`; `pg_stat_io` timings; requested checkpoints.
- **Root causes:** cache too small for working set; checkpoints too frequent (FPI storms); vacuum cost limit too high on weak disks; temp spills; seq scans from missing indexes.
- **Fix:** raise `max_wal_size`/`checkpoint_timeout`; fix spills; add indexes; move WAL to its own volume; provision IOPS.
- **Prevent:** track `pg_stat_checkpointer`, temp bytes and read latency trends.

### N.5 Disk full
- **Diagnose:** `du -sh $PGDATA/* | sort -h`; is it `pg_wal`? then `pg_replication_slots`, `pg_stat_archiver`; else largest relations.
- **Root causes:** inactive replication slot; failing `archive_command`; bloat; runaway temp files; logs.
- **Fix:** drop dead slot / fix archiving (WAL then recycles on next checkpoint); `temp_file_limit`; never delete files from `pg_wal` manually.
- **Prevent:** `max_slot_wal_keep_size`, `idle_replication_slot_timeout` (18+), disk alerts at 80%.

> ⚠️ Danger: manually deleting files in `pg_wal` (or `pg_xact`) can make the cluster unstartable and lose committed data. Fix the cause (slot/archiver) and let PostgreSQL recycle WAL.

### N.6 Slow queries
- **Diagnose:** `pg_stat_statements` (mean and total), `auto_explain` output, `EXPLAIN (ANALYZE, BUFFERS)`.
- **Root causes:** estimate errors (stale or insufficient stats, correlated columns), missing/unused indexes, functions on indexed columns, implicit casts, generic plans on skewed data, `OFFSET` pagination, ORMs fetching N+1.
- **Fix:** `ANALYZE`, extended statistics, expression/partial indexes, keyset pagination, `plan_cache_mode`.
- **Prevent:** `log_min_duration_statement`, plan regression checks after upgrades.

### N.7 Lock contention
- **Diagnose:** blocking query (F.11); `log_lock_waits = on`; `SELECT locktype, mode, count(*) FROM pg_locks WHERE NOT granted GROUP BY 1,2;`
- **Root causes:** DDL taking `ACCESS EXCLUSIVE` behind a long query; hot rows (counters); long transactions; foreign keys without indexes on the referencing column.
- **Fix:** cancel the blocker (`pg_cancel_backend`, then `pg_terminate_backend`); retry DDL with `lock_timeout`.
- **Prevent:** `lock_timeout` in migrations; index FK columns; avoid single-row counters (use sharded counters or aggregation); `SKIP LOCKED` queues.

### N.8 Replication lag
- **Diagnose:** `pg_stat_replication` (`write_lag`, `flush_lag`, `replay_lag`); on replica `pg_stat_wal_receiver`, `pg_stat_database_conflicts`.
- **Root causes:** network bandwidth; replica I/O too slow; long queries on replica blocking replay (`max_standby_streaming_delay`); huge transactions (bulk updates, index builds) on primary.
- **Fix:** batch big writes; `wal_compression`; faster replica storage; separate reporting replica.
- **Prevent:** same instance class for HA replicas; alert on bytes and seconds lag.

### N.9 Cache misses
- **Diagnose:** hit ratio (E.2), `pg_statio_user_tables`, `pg_buffercache` contents.
- **Root causes:** working set > RAM; bloat inflating pages; large seq scans evicting hot data (they use a ring buffer, but many concurrent ones still pressure the OS cache); unused indexes occupying cache.
- **Fix:** remove bloat and unused indexes; add RAM; partition; `pg_prewarm` after restarts.
- **Prevent:** track hit ratio and read latency per table over time.

### N.10 Connection leaks
- **Symptom:** connection count grows until exhaustion; many `idle` or `idle in transaction` sessions from one app.
- **Diagnose:** group by `application_name`, `client_addr`, `backend_start` age.
- **Root causes:** connections not returned to the pool (exceptions skip `close()`), transactions not committed on error paths.
- **Fix:** fix code paths (try-with-resources / context managers); HikariCP `leakDetectionThreshold` to find them.
- **Prevent:** `idle_in_transaction_session_timeout`; PgBouncer `idle_transaction_timeout`; pool max lifetime.

### N.11 Excessive indexing
- **Symptom:** slow writes, high WAL volume, large DB, few HOT updates.
- **Diagnose:** unused/duplicate index queries (H.9); `SELECT relname, n_tup_upd, n_tup_hot_upd FROM pg_stat_user_tables ORDER BY n_tup_upd DESC;`
- **Fix:** drop unused (check all replicas first: `idx_scan` is per node), merge overlapping indexes (`(a)` is redundant with `(a, b)` for most queries).
- **Prevent:** index review in code review; periodic unused-index report.

### N.12 Poor partitioning
- **Symptom:** planning time high; queries scan all partitions; "out of shared memory" (lock table).
- **Diagnose:** `EXPLAIN` shows many partitions (no pruning); count partitions; `Planning Time` large.
- **Root causes:** partition key not in WHERE clauses; thousands of tiny partitions; using functions on the key that defeat pruning.
- **Fix:** coarser partitions (daily → monthly); queries filtering on the key; raise `max_locks_per_transaction`.
- **Prevent:** design partition key around the dominant filter and retention unit.

### N.13 Unnecessary background jobs
- **Symptom:** periodic CPU/I/O spikes unrelated to traffic.
- **Diagnose:** `pg_stat_activity` by `backend_type`; `SELECT * FROM cron.job;` (pg_cron); `pg_stat_progress_*` views; external schedulers.
- **Root causes:** frequent full `REFRESH MATERIALIZED VIEW`; nightly `VACUUM FULL` jobs; overlapping backups; manual `ANALYZE` of everything every hour.
- **Fix:** refresh `CONCURRENTLY` and less often; remove `VACUUM FULL` cron jobs (use autovacuum tuning / pg_repack when needed); stagger jobs.
- **Prevent:** inventory of scheduled jobs with owners.

### N.14 PostgreSQL-specific: transaction ID wraparound
- **Symptom:** `WARNING: database "x" must be vacuumed within N transactions`; ultimately the server refuses new XIDs.
- **Diagnose:** `SELECT datname, age(datfrozenxid) FROM pg_database;` and oldest tables (F.10); find the xmin holder (F.10 query).
- **Root causes:** long-running transactions, forgotten prepared transactions, stale replication slots (`xmin`), autovacuum too slow or cancelled repeatedly.
- **Fix:** remove the xmin holder, then `VACUUM (FREEZE, VERBOSE) <table>;` on the oldest tables (failsafe mode kicks in automatically at `vacuum_failsafe_age`). If the server already stopped assigning XIDs, follow the docs for single-user mode / the specific error hint for your version.
- **Prevent:** alert on XID age > ~500 M; keep `transaction_timeout`/`idle_in_transaction_session_timeout`; monitor slots and `pg_prepared_xacts`.

### N.15 PostgreSQL-specific: bloat from long transactions / `hot_standby_feedback`
- **Symptom:** dead tuples rise across all tables even though autovacuum runs; vacuum logs say "N dead row versions cannot be removed yet".
- **Diagnose:** xmin horizon query (F.10); replicas with `hot_standby_feedback = on` and long queries (`pg_stat_replication.backend_xmin`).
- **Fix:** end the old transaction / query; then vacuum; pg_repack badly bloated tables.
- **Prevent:** timeouts per role; reporting on a replica with `hot_standby_feedback = off` (accepting cancellations) or on a logical copy.

### N.16 PostgreSQL-specific: queries cancelled on standby
- **Symptom:** `ERROR: canceling statement due to conflict with recovery`.
- **Diagnose:** `SELECT * FROM pg_stat_database_conflicts;` (snapshot, lock, bufferpin columns).
- **Fix / Prevent:** raise `max_standby_streaming_delay` on reporting replicas; `hot_standby_feedback = on` (with bloat trade-off); keep HA replicas strict.

### N.17 PostgreSQL-specific: "out of shared memory" / too many locks
- **Symptom:** `ERROR: out of shared memory HINT: You might need to increase max_locks_per_transaction`.
- **Root causes:** queries or `pg_dump` touching thousands of partitions/tables in one transaction.
- **Fix:** raise `max_locks_per_transaction` (restart; on 19 the default and accounting changed: re-check values when upgrading); reduce partitions touched (pruning).

### N.18 Anti-patterns (quick list)

| Anti-pattern | Why it hurts | Instead |
|---|---|---|
| `max_connections = 5000` without a pooler | RAM, snapshot and lock overhead; worse throughput | PgBouncer + low `max_connections` |
| Disabling autovacuum "for performance" | Bloat, then wraparound shutdown | Tune it per table |
| Nightly `VACUUM FULL` | Exclusive locks, rewrites, no long-term gain | Autovacuum tuning; pg_repack / `REPACK CONCURRENTLY` (19) only for real bloat |
| `SELECT count(*)` for UI pagination on huge tables | Full scans (MVCC visibility) | Estimates (`pg_class.reltuples`) or keyset pagination |
| UUIDv4 primary keys on very large, write-heavy tables | Random index inserts, poor cache locality | `bigint` identity or `uuidv7()` (18+) |
| `OFFSET 100000 LIMIT 50` | Reads and discards 100k rows | Keyset (`WHERE id > $last ORDER BY id LIMIT 50`) |
| EAV / everything in one JSONB column | Poor stats, big TOAST rewrites on small changes | Real columns for filtered fields; JSONB for sparse extras |
| `ALTER SYSTEM` and config management both editing settings | Drift, surprises | One source of truth |
| Unmonitored logical replication slots (CDC) | Disk fills with WAL | `max_slot_wal_keep_size`, alerts |
| `idle_session_timeout` on pooler connections | Pooler sees random disconnects | Only for human roles |

**Official docs:** [Preventing XID wraparound](https://www.postgresql.org/docs/current/routine-vacuuming.html#VACUUM-FOR-WRAPAROUND) · [Hot standby conflicts](https://www.postgresql.org/docs/current/hot-standby.html#HOT-STANDBY-CONFLICT) · [Lock monitoring](https://www.postgresql.org/docs/current/monitoring-locks.html) · [Managing kernel resources (OOM)](https://www.postgresql.org/docs/current/kernel-resources.html#LINUX-MEMORY-OVERCOMMIT) · [Wiki: Lock monitoring](https://wiki.postgresql.org/wiki/Lock_Monitoring) · [Wiki: Don't do this](https://wiki.postgresql.org/wiki/Don%27t_Do_This)

---

## O. Quick Reference & Checklists

### O.1 Essential admin commands

```bash
pg_ctl -D "$PGDATA" status | start | stop -m fast | reload | promote
pg_lsclusters; sudo pg_ctlcluster 18 main reload               # Debian/Ubuntu
sudo systemctl reload postgresql-18                            # RHEL family
pg_isready -h <host> -p 5432
postgres -D "$PGDATA" -C <parameter>                           # effective value (server stopped for computed values)
pg_controldata "$PGDATA"
pg_basebackup -h <host> -U replicator -D <dir> -Xs -P --checkpoint=fast
pg_dump -Fd -j 8 -d <db> -f <dir>; pg_restore -j 8 -d <db> <dir>
vacuumdb --all --analyze-in-stages
pg_amcheck -d <db> --heapallindexed
patronictl -c /etc/patroni/patroni.yml list | switchover | edit-config
```

```sql
SELECT pg_reload_conf();
SELECT name, setting, unit, context FROM pg_settings WHERE name = '<param>';
SELECT name FROM pg_settings WHERE pending_restart;
SELECT pg_cancel_backend(<pid>);  SELECT pg_terminate_backend(<pid>);
SELECT pg_size_pretty(pg_database_size(current_database()));
CHECKPOINT;                                     -- before planned restarts (shorter shutdown)
SELECT pg_switch_wal();                         -- force WAL segment switch (archive test)
SELECT pg_drop_replication_slot('<slot>');
SELECT pg_stat_statements_reset();
SELECT pg_stat_reset();                         -- per-database counters (reset deliberately)
```

### O.2 Top 20 parameters

| # | Parameter | Default (18) | Scope | Starting point |
|---|---|---|---|---|
| 1 | `max_connections` | 100 | restart | Low, behind a pooler (D.9) |
| 2 | `shared_buffers` | 128MB | restart | ~25% RAM |
| 3 | `effective_cache_size` | 4GB | session | 50–75% RAM |
| 4 | `work_mem` | 4MB | session | Formula in C.1; per role |
| 5 | `maintenance_work_mem` | 64MB | session | 512MB–2GB |
| 6 | `autovacuum_work_mem` | -1 | reload | 256MB–1GB |
| 7 | `huge_pages` | try | restart | on (large shared_buffers) |
| 8 | `max_wal_size` | 1GB | reload | ≥90% timed checkpoints |
| 9 | `checkpoint_timeout` | 5min | reload | 15–30min |
| 10 | `wal_compression` | off | session (superuser) | lz4 / zstd |
| 11 | `random_page_cost` | 4.0 | session | 1.1–1.5 on SSD |
| 12 | `effective_io_concurrency` | 16 (1 on ≤17) | session | Test higher on NVMe |
| 13 | `max_parallel_workers_per_gather` | 2 | session | 0–2 OLTP; more for analytics |
| 14 | `jit` | on (off in 19) | session | off OLTP, on analytics |
| 15 | `autovacuum_max_workers` | 3 | reload (18+) / restart (≤17) | 3–8 |
| 16 | `autovacuum_vacuum_cost_limit` | -1 (→200) | reload | 1000–4000 on SSD |
| 17 | `autovacuum_vacuum_scale_factor` | 0.2 | reload / per table | 0.01–0.05 for big tables |
| 18 | `idle_in_transaction_session_timeout` | 0 | session | 30s–10min per app role |
| 19 | `max_slot_wal_keep_size` | -1 | reload | Bounded by disk |
| 20 | `log_min_duration_statement` | -1 | session (superuser) | 250ms–1s |

### O.3 Performance tuning checklist
- [ ] `pg_stat_statements` and `track_io_timing` enabled
- [ ] Memory parameters derived from RAM (C.1) and the memory budget checked (E.6)
- [ ] `random_page_cost` / `effective_io_concurrency` match the storage
- [ ] Checkpoints mostly timed; `wal_compression` on
- [ ] Top 10 queries by total time reviewed with `EXPLAIN (ANALYZE, BUFFERS)`
- [ ] Large tables have per-table autovacuum/analyze settings
- [ ] No unused/duplicate indexes; FK columns indexed
- [ ] Partitioning only where retention/size justify it
- [ ] JIT/parallelism set per workload (role/database)

### O.4 Production readiness checklist
- [ ] Supported major version; latest minor
- [ ] Data checksums enabled (default from 18)
- [ ] `fsync`, `full_page_writes` on; no `trust` in `pg_hba.conf`
- [ ] PgBouncer (or managed pooler) in front; `max_connections` sized (D.9)
- [ ] HA: replica + automated failover (Patroni/CloudNativePG/managed) tested by switchover
- [ ] PITR backups (pgBackRest/WAL-G/managed) with a tested restore and documented RPO/RTO
- [ ] `max_slot_wal_keep_size` set; slot and archiver alerts
- [ ] Timeouts per role (`statement_timeout`, `idle_in_transaction_session_timeout`, `transaction_timeout`)
- [ ] Kernel: huge pages, THP off, overcommit, swappiness
- [ ] Monitoring and alerting (J) live before go-live
- [ ] Runbooks: failover, restore, disk full, wraparound

### O.5 Security checklist
- [ ] TLS on; clients use `sslmode=verify-full`
- [ ] `scram-sha-256` everywhere; no MD5 hashes left (MD5 deprecated in 18)
- [ ] Least-privilege roles; apps not owners/superusers; `public` schema locked down
- [ ] Network: private addresses only; narrow `pg_hba.conf`; final `reject`
- [ ] pgaudit (or equivalent) for DDL/role changes
- [ ] Secrets in a vault; rotation process
- [ ] Encrypted disks/backups; RLS where multi-tenant

### O.6 Monitoring checklist
- [ ] Connections (used/max, idle in transaction)
- [ ] Longest transaction and XID age
- [ ] Replication lag (bytes + seconds) and slot retained WAL
- [ ] Archiver failures and backup age
- [ ] Disk free on data and WAL volumes
- [ ] Cache hit ratio, temp bytes, checkpoints requested vs timed
- [ ] Dead tuples / autovacuum activity on top tables
- [ ] Deadlocks, lock waits, query latency regressions
- [ ] PgBouncer `cl_waiting` / `maxwait`

### O.7 Cost / efficiency checklist
- [ ] Waste Hunt (H.9) run quarterly
- [ ] p95 CPU and memory reviewed; instance right-sized (H.3)
- [ ] Non-prod instances stopped/paused outside working hours (H.4)
- [ ] Reserved / committed-use pricing for steady production
- [ ] Storage: retention by partition drop; LZ4/ZSTD compression; backup retention policy
- [ ] Read replicas justified by real read traffic
- [ ] Cross-AZ/region traffic understood and minimised

### O.8 Commonly used tools
psql · pgAdmin · DBeaver · PgBouncer · Patroni · CloudNativePG · pgBackRest / WAL-G / Barman · pg_repack · pg_partman · pg_cron · pgBadger · postgres_exporter + Grafana · pgwatch · pganalyze · explain.depesz.com / explain.dalibo.com · pgbench · HypoPG

**Official docs:** [PostgreSQL documentation](https://www.postgresql.org/docs/current/) · [Server applications](https://www.postgresql.org/docs/current/reference-server.html) · [Client applications](https://www.postgresql.org/docs/current/reference-client.html) · [PgBouncer usage](https://www.pgbouncer.org/usage.html) · [Patroni CLI](https://patroni.readthedocs.io/en/latest/patronictl.html)

---

## Sources

PostgreSQL (postgresql.org)
- Versioning policy and release dates: https://www.postgresql.org/support/versioning/
- PostgreSQL 18 release notes: https://www.postgresql.org/docs/18/release-18.html
- PostgreSQL 19 release notes: https://www.postgresql.org/docs/19/release-19.html
- Resource consumption (18): https://www.postgresql.org/docs/18/runtime-config-resource.html · (19): https://www.postgresql.org/docs/19/runtime-config-resource.html
- WAL settings: https://www.postgresql.org/docs/18/runtime-config-wal.html
- Autovacuum / vacuuming settings: https://www.postgresql.org/docs/18/runtime-config-autovacuum.html
- Connections and authentication: https://www.postgresql.org/docs/18/runtime-config-connection.html
- Client connection defaults: https://www.postgresql.org/docs/18/runtime-config-client.html
- Replication settings: https://www.postgresql.org/docs/18/runtime-config-replication.html
- Query planning (18): https://www.postgresql.org/docs/18/runtime-config-query.html · (19): https://www.postgresql.org/docs/19/runtime-config-query.html
- Logging: https://www.postgresql.org/docs/18/runtime-config-logging.html
- Run-time statistics: https://www.postgresql.org/docs/18/runtime-config-statistics.html
- pg_stat_statements: https://www.postgresql.org/docs/18/pgstatstatements.html
- pg_settings view: https://www.postgresql.org/docs/current/view-pg-settings.html
- Monitoring statistics: https://www.postgresql.org/docs/current/monitoring-stats.html
- Routine vacuuming: https://www.postgresql.org/docs/current/routine-vacuuming.html
- High availability and replication: https://www.postgresql.org/docs/current/high-availability.html
- Logical replication: https://www.postgresql.org/docs/current/logical-replication.html
- Continuous archiving and PITR: https://www.postgresql.org/docs/current/continuous-archiving.html
- pg_upgrade: https://www.postgresql.org/docs/current/pgupgrade.html
- Partitioning: https://www.postgresql.org/docs/current/ddl-partitioning.html
- Index types: https://www.postgresql.org/docs/current/indexes-types.html
- Client authentication: https://www.postgresql.org/docs/current/client-authentication.html
- Predefined roles: https://www.postgresql.org/docs/current/predefined-roles.html
- Kernel resources: https://www.postgresql.org/docs/current/kernel-resources.html

Ecosystem
- PgBouncer configuration: https://www.pgbouncer.org/config.html
- PgBouncer changelog (1.21 prepared statements, 1.24 default 200, 1.26.1 latest): https://www.pgbouncer.org/changelog.html
- PgBouncer features by pool mode: https://www.pgbouncer.org/features.html
- Patroni dynamic configuration: https://patroni.readthedocs.io/en/latest/dynamic_configuration.html
- CloudNativePG: https://cloudnative-pg.io/documentation/current/
- Pgpool-II: https://www.pgpool.net/docs/latest/en/html/
- pgBackRest: https://pgbackrest.org/
- postgres_exporter: https://github.com/prometheus-community/postgres_exporter
- HikariCP pool sizing: https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing

Managed services
- Amazon RDS for PostgreSQL: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_PostgreSQL.html
- Amazon RDS Proxy: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.html
- Aurora Serverless v2: https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2.html
- Azure Database for PostgreSQL – Flexible Server PgBouncer: https://learn.microsoft.com/en-us/azure/postgresql/flexible-server/concepts-pgbouncer
- Google Cloud SQL for PostgreSQL: https://cloud.google.com/sql/docs/postgres
- AlloyDB for PostgreSQL: https://cloud.google.com/alloydb/docs

Related guides in this handbook: [MySQL](../mysql/02-architecture-guide.md) · [SQLite](../sqlite/02-architecture-guide.md) · [DuckDB](../duckdb/02-architecture-guide.md) · [Redis](../../nosql/redis/02-architecture-guide.md)

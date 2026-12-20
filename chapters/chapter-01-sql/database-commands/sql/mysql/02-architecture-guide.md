# MySQL — Architecture, Configuration & Efficiency Guide

> Commands reference: [01-commands.md](01-commands.md)
> Versions covered: **MySQL 8.4 LTS** (primary; all defaults below are 8.4 unless stated) · **MySQL 9.7 LTS** (GA April 2026) · notes for **8.0** (end of life April 2026, last release 8.0.46) and the calendar-versioned Innovation line (**26.7**, **26.10**)
> Editions / services: MySQL Community (GPL) · MySQL Enterprise Edition (commercial) · Percona Server for MySQL (OSS fork, noted where it differs) · MariaDB (divergent fork, noted only where relevant) · Amazon RDS for MySQL · Amazon Aurora MySQL · Azure Database for MySQL – Flexible Server · Google Cloud SQL for MySQL · OCI MySQL HeatWave
> Last verified: 2026-12-12

**How to read this guide.** The command file ([01-commands.md](01-commands.md)) covers SQL syntax, client usage, users, import/export and CDC basics. This guide covers how MySQL works inside, how to configure it, and above all how to get the most work out of the fewest resources: fewer server threads, less RAM, fewer fsyncs, fewer idle instances, smaller disks.

**Version notes you need up front**

| Line | Status (as of 2026-12-10) | Notes |
|---|---|---|
| 8.0 | End of life (Oracle: 8.0.46, April 2026) | Self-managed 8.0 no longer gets security fixes. Cloud providers run their own extended-support programmes (some charge for it). Plan the move to 8.4. |
| 8.4 LTS | Supported | Many InnoDB defaults changed from 8.0 (see [C](#c-configuration-reference)). `mysql_native_password` is disabled by default. Old `MASTER`/`SLAVE` replication syntax was removed. |
| 9.7 LTS | Supported (GA April 2026) | Second LTS line. This guide does not assume any Enterprise-only feature is in Community; check the 9.7 "What Is New" page and the edition list for any feature you need. |
| Innovation 26.x | Supported until the next Innovation release | Calendar versioning (YY.M.P) began with 26.7 in July 2026. Innovation releases are short-lived: use LTS for production unless you need a specific new feature. |

> Unless a row says otherwise, **9.7 defaults are assumed to match 8.4**. This guide did not compare every variable between 9.7 and 8.4, so check any default you depend on with `SELECT @@<variable>` on your own build.

---

## ⚡ Efficiency at a Glance

| Lever | What it saves | Type | Where configured | Section |
|---|---|---|---|---|
| ProxySQL connection multiplexing | Server threads, per-connection RAM, connection churn. Thousands of client connections run on a few dozen backend connections. | External tool (OSS) | `proxysql.cnf` / ProxySQL admin SQL | [D](#d-connection-management--pooling) |
| MySQL Router connection sharing + `[connection_pool]` | Backend connections from InnoDB Cluster clients. Idle server connections are reused. | Native (MySQL Router, GPL) | `mysqlrouter.conf` | [D](#d-connection-management--pooling) |
| Thread pool | Thread count and context switching when concurrency is high. Throughput stays flat instead of collapsing. | Native (paid: Enterprise) · Native in Percona Server and MariaDB (OSS) | `my.cnf` (`plugin-load-add=thread_pool.so` / `thread_handling=pool-of-threads`) | [D](#d-connection-management--pooling) |
| `wait_timeout` / `interactive_timeout` trimmed from 8 h | Idle connections and threads that hold memory | Native | `my.cnf` / `SET PERSIST` | [D](#d-connection-management--pooling) |
| Right-sized InnoDB buffer pool (`innodb_dedicated_server` or a formula) | RAM, or disk reads if it is too small | Native | `my.cnf` | [C](#c-configuration-reference), [E](#e-caching--resource-optimization) |
| Online buffer pool resize | Right-size RAM without a restart | Native | `SET PERSIST innodb_buffer_pool_size` | [H](#h-resource-utilization--cost-optimization) |
| Buffer pool dump/load at restart | Hours of cold-cache disk reads after a restart or failover | Native (on by default) | `innodb_buffer_pool_dump_at_shutdown` / `_load_at_startup` | [E](#e-caching--resource-optimization) |
| Redo log capacity sizing (dynamic since 8.0.30) | Checkpoint stalls and extra page flushing | Native | `innodb_redo_log_capacity` | [C](#c-configuration-reference), [F](#f-performance-tuning) |
| Binlog group commit (`binlog_group_commit_sync_delay`) | fsyncs per second on write-heavy hosts | Native | `my.cnf` | [F](#f-performance-tuning) |
| `connection_memory_limit` / `global_connection_memory_limit` | Memory blow-ups from one runaway session | Native (8.0.28+) | `my.cnf` / `SET PERSIST` | [C](#c-configuration-reference), [H](#h-resource-utilization--cost-optimization) |
| `max_execution_time` | CPU and I/O from runaway read-only `SELECT`s | Native | `SET PERSIST`, `/*+ MAX_EXECUTION_TIME(n) */` | [H](#h-resource-utilization--cost-optimization) |
| Read replicas + read/write split (ProxySQL query rules or Router RO port) | Primary CPU. Reads scale out instead of up. | Native replication + External/Native proxy | `CHANGE REPLICATION SOURCE TO`, proxy config | [G](#g-scalability--high-availability) |
| Drop unused and redundant indexes (`sys` schema) | Write amplification, buffer pool space, disk | Native | `sys.schema_unused_indexes`, `sys.schema_redundant_indexes` | [H](#h-resource-utilization--cost-optimization) |
| Binlog compression (`binlog_transaction_compression`) | Binlog disk, replication network, cross-AZ egress | Native (8.0.20+) | `my.cnf` | [H](#h-resource-utilization--cost-optimization) |
| Binlog retention (`binlog_expire_logs_seconds`) | Disk (default keeps 30 days) | Native | `my.cnf` / `SET PERSIST` | [H](#h-resource-utilization--cost-optimization) |
| InnoDB table/page compression | Storage and I/O on cold or wide tables, at a CPU cost | Native | `ROW_FORMAT=COMPRESSED` or `COMPRESSION='zlib'` or `'lz4'` table option | [H](#h-resource-utilization--cost-optimization) |
| Resource groups (CPU affinity per thread) | CPU contention between OLTP and batch work on one host | Native (8.0+, Linux needs `CAP_SYS_NICE` for priority) | `CREATE RESOURCE GROUP` | [H](#h-resource-utilization--cost-optimization) |
| Instant / in-place online DDL | Hours of table rebuild I/O and replica lag | Native | `ALTER TABLE ... ALGORITHM=INSTANT` | [F](#f-performance-tuning) |
| Clone plugin for new replicas | Time and network to build a replica (no dump/reload) | Native (8.0.17+) | `CLONE INSTANCE FROM ...` | [K](#k-maintenance--administration) |
| Stop / pause idle managed instances (RDS stop, Aurora Serverless v2 at 0 ACU, Cloud SQL activation policy, Azure stop) | Compute billing while idle | Managed-service only | Cloud console / CLI | [H](#h-resource-utilization--cost-optimization) |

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

**Feature labels used in this guide:** `Native` (in MySQL Community) · `Native (paid edition / license)` (MySQL Enterprise Edition or another commercial licence) · `Managed-service only` · `External tool (OSS)` · `External tool (commercial)`.

---

## A. Architecture

### A.1 The big picture

MySQL is split into two layers:

1. **The server layer** (`mysqld`): connection handling, authentication, the SQL parser, the optimizer, the executor, the binary log, replication, and shared caches such as the table open cache.
2. **Pluggable storage engines** that store and fetch rows through the *handler API*. **InnoDB** is the default and the only engine you should use for application data. It is transactional, uses row-level locking and MVCC, and recovers after a crash. Other engines exist for niche uses: `MEMORY`, `CSV`, `ARCHIVE`, `BLACKHOLE`, `FEDERATED`, `MyISAM` (legacy, no transactions, table locks) and `NDB` (MySQL NDB Cluster, a separate product).

Since 8.0 the **data dictionary** (table definitions, users, privileges) lives in InnoDB tables in `mysql.ibd`. There are no more `.frm` files, and DDL is crash-safe (atomic DDL).

```mermaid
flowchart TB
    subgraph Clients
        APP["App pools (HikariCP, SQLAlchemy, mysql2, Go database/sql)"]
        PX["Proxy (ProxySQL / MySQL Router)"]
    end
    APP --> PX
    PX -->|"classic protocol :3306 / X protocol :33060"| CONN
    subgraph Server["mysqld server layer"]
        CONN["Connection manager: one thread per connection (or thread pool)"]
        PARSE["Parser and preprocessor"]
        OPT["Optimizer: cost model, histograms, hints"]
        EXEC["Executor: iterator model, hash join"]
        BINLOG["Binary log (binlog) + group commit"]
        CONN --> PARSE --> OPT --> EXEC
        EXEC --> BINLOG
    end
    subgraph InnoDB["InnoDB storage engine"]
        BP["Buffer pool (data + index pages, LRU)"]
        LB["Log buffer"]
        UNDO["Undo tablespaces (MVCC versions)"]
        REDO["Redo log files (#innodb_redo)"]
        DW["Doublewrite files (.dblwr)"]
        IBD["Tablespaces (.ibd, mysql.ibd, ibdata1)"]
        BP --> DW --> IBD
        LB --> REDO
        BP --> UNDO
    end
    EXEC -->|"handler API"| BP
    EXEC --> LB
    BINLOG -->|"binlog dump thread"| REP["Replicas: I/O (receiver) thread to relay log, then SQL (applier) workers"]
```

### A.2 Process and thread model

- **One process, many threads.** `mysqld` is a single multi-threaded process. This differs from PostgreSQL, which runs one OS process per connection.
- **Thread per connection (default).** `thread_handling=one-thread-per-connection`. Each client connection gets a dedicated OS thread that authenticates the client and runs every statement it sends. When the client disconnects, the thread can be parked in the **thread cache** (`thread_cache_size`) for reuse.
- **Cost of a connection.** Each thread reserves a stack (`thread_stack`, 1 MiB default in 8.4) and allocates session buffers *on demand* (`sort_buffer_size`, `join_buffer_size`, `read_buffer_size`, `read_rnd_buffer_size`, internal temp tables). An idle connection is cheap in CPU but still holds a thread, its stack, metadata locks if a transaction is open, and a slot in `max_connections`. Thousands of *active* threads cause heavy context switching and InnoDB mutex contention, so throughput falls as concurrency rises.
- **Thread pool (alternative).** A thread pool runs many connections on a small, fixed number of worker threads organised in groups. In MySQL it is **Enterprise-only** (`thread_pool` plugin, confirmed still described as Enterprise in the 9.7 manual). **Percona Server** and **MariaDB** ship their own open-source thread pools (`thread_handling=pool-of-threads`). See [D](#d-connection-management--pooling).
- **Background threads (InnoDB):** master thread, page cleaner threads (`innodb_page_cleaners`), purge threads (`innodb_purge_threads`), I/O threads (`innodb_read_io_threads`, `innodb_write_io_threads`), log writer, log flusher, log checkpointer, buffer pool dump/load thread, and the DDL threads used for parallel index builds (`innodb_ddl_threads`).
- **Replication threads:** on the source, one *binlog dump* thread per connected replica. On a replica, a *receiver* (I/O) thread writes the relay log, and *applier* (SQL) coordinator and worker threads (`replica_parallel_workers`) apply it.
- **Administrative interface:** an optional separate listener (`admin_address`, `admin_port` default 33062) for accounts with `SERVICE_CONNECTION_ADMIN`. It lets you get in when `max_connections` is exhausted. MySQL also always allows `max_connections + 1` connections; the extra slot is for an account with `CONNECTION_ADMIN` (or the deprecated `SUPER`).

### A.3 Storage engine: InnoDB on disk

| File / directory (in `datadir`) | What it holds |
|---|---|
| `mysql.ibd` | Data dictionary and system tables (8.0+) |
| `ibdata1` | System tablespace. Holds the change buffer. In older versions it also held undo logs and the doublewrite buffer. Keep it small: tables go in their own files. |
| `<db>/<table>.ibd` | File-per-table tablespace (`innodb_file_per_table=ON` default). The clustered index and secondary indexes of one table. |
| `undo_001`, `undo_002` (or `*.ibu`) | Undo tablespaces. They hold old row versions for MVCC and rollback. They can be truncated automatically (`innodb_undo_log_truncate`). |
| `#innodb_redo/#ib_redoN` | Redo log files (8.0.30+). Their total size is `innodb_redo_log_capacity`. Before 8.0.30 they were `ib_logfile0/1`. |
| `#ib_16384_0.dblwr` etc. | Doublewrite files (8.0.20+). They protect against torn (partially written) pages. |
| `ibtmp1`, `#innodb_temp/` | Global and session temporary tablespaces |
| `binlog.000NNN`, `binlog.index` | Binary log (on by default since 8.0) |
| `*-relay-bin.NNNNNN` | Relay logs on replicas |
| `mysqld-auto.cnf` | Settings written by `SET PERSIST` (JSON) |

- **Pages.** InnoDB stores everything in pages of `innodb_page_size` (16 KiB default; set only when the data directory is initialised). Pages are grouped into extents (1 MiB) and segments.
- **Clustered index.** Each InnoDB table *is* a B+tree ordered by its primary key. The leaf pages hold full rows. Secondary index leaves hold the indexed columns **plus the primary key**, so a secondary lookup is two B-tree searches (unless the index *covers* the query) and **a wide primary key makes every secondary index bigger**. With no primary key, InnoDB uses the first `NOT NULL` unique key, or else creates a hidden 6-byte row ID. Since 8.0.30, `sql_generate_invisible_primary_key=ON` adds an invisible `my_row_id` primary key automatically.
- **Row formats:** `DYNAMIC` (default), `COMPACT`, `REDUNDANT`, `COMPRESSED`.

### A.4 Write path (one committed transaction)

1. The statement is parsed, optimised and executed. Rows are located through the buffer pool (pages are read from disk if missing).
2. InnoDB takes row locks, writes the **undo record** (the old version), modifies the page in the buffer pool (it is now a *dirty page*), and writes a **redo record** into the log buffer.
3. **At COMMIT, with the binlog enabled, MySQL uses an internal two-phase commit (2PC)** between InnoDB and the binlog:
   - *Prepare:* InnoDB marks the transaction prepared, and the redo is made durable according to `innodb_flush_log_at_trx_commit`.
   - *Binlog write:* the transaction's events are written to the binlog and fsynced according to `sync_binlog`.
   - *Commit:* InnoDB commits.
   - **Group commit** batches many sessions' commits into one fsync. `binlog_group_commit_sync_delay` (µs) can make batches deliberately bigger.
4. Dirty pages are flushed later by **page cleaner** threads. They are first written to the doublewrite file, then to their real place in the `.ibd` file. A **checkpoint** advances so that redo space can be reused. If the redo log fills up before pages are flushed, writes stall: this is why redo capacity matters.
5. **Purge** threads later remove undo records that no open read view still needs. A long transaction blocks purge, and the *history list length* grows.

Durability depends on two settings. `innodb_flush_log_at_trx_commit=1` + `sync_binlog=1` (the defaults) is the only combination that keeps every committed transaction after an OS crash or power loss.

### A.5 Read path

1. The optimizer picks an access path using index statistics and, if present, histograms.
2. InnoDB looks the page up in the **buffer pool**. A hit costs no I/O. On a miss, the page is read from disk and inserted at the LRU *midpoint* (the "old" sublist, `innodb_old_blocks_pct` 37 %). It moves to the "young" sublist only if it is touched again after `innodb_old_blocks_time` (1000 ms). This stops one big scan from flushing out the hot working set.
3. **Read-ahead** (linear by default, random optional) prefetches extents for sequential scans.
4. The **adaptive hash index** (AHI) can turn hot B-tree lookups into hash lookups. It is **OFF by default in 8.4** (ON in 8.0) because it caused contention on many workloads.
5. **MVCC:** a consistent read builds an older row version from undo if the current one is too new for its read view. Plain `SELECT`s take no row locks.

### A.6 Query lifecycle

`connection thread` → **parse** (syntax tree) → **prepare/resolve** (name resolution, privilege checks, view merging) → **optimize** (transformations such as subquery to semijoin, condition pushdown, join ordering using the cost model and histograms, index selection, optimizer hints) → **execute** (iterator-based executor since 8.0.18, with *hash join* for equi-joins and non-equi-joins) → send results.

There is **no shared plan cache** in MySQL. Each statement is optimised every time it runs. Server-side prepared statements skip parsing but are still re-optimised on each execution, and they are per-session. The **query cache was removed in 8.0** (deprecated in 5.7.20, removed in 8.0.3): do not look for `query_cache_size`. Caching results is a job for the application, ProxySQL's query cache, or Redis.

### A.7 Memory areas

| Area | Scope | Controlled by |
|---|---|---|
| InnoDB buffer pool | Global, the biggest consumer | `innodb_buffer_pool_size`, `_instances`, `_chunk_size` |
| Log buffer | Global | `innodb_log_buffer_size` (64 MiB default in 8.4) |
| Table open cache / table definition cache | Global | `table_open_cache`, `table_definition_cache` |
| TempTable engine (in-memory internal temp tables) | Global pool | `temptable_max_ram`, `temptable_max_mmap` |
| Performance Schema | Global, auto-sized, grows as needed | `performance_schema_*` sizing variables |
| Per-thread stack | Per connection | `thread_stack` |
| Sort, join, read buffers | Per connection, **per operation**, allocated on demand | `sort_buffer_size`, `join_buffer_size`, `read_buffer_size`, `read_rnd_buffer_size` |
| Binlog cache | Per connection with a transaction | `binlog_cache_size`, `max_binlog_cache_size` |
| Network buffer | Per connection; grows up to `max_allowed_packet` | `net_buffer_length`, `max_allowed_packet` |

The per-connection areas are why a "safe" global setting can still exhaust RAM: 2,000 connections × a 4 MiB `join_buffer_size` used by two joins each is 16 GiB. Since 8.0.28 you can cap this with `connection_memory_limit` and `global_connection_memory_limit` (see C).

### A.8 I/O model

- On Linux, InnoDB uses **native asynchronous I/O** (`innodb_use_native_aio=ON`, libaio). On Windows it uses native Windows AIO.
- `innodb_flush_method` defaults to **`O_DIRECT` in 8.4** on Linux when supported (it was `fsync` in 8.0). This bypasses the OS page cache for data files so pages are not cached twice.
- `innodb_use_fdatasync=ON` in 8.4 skips unneeded metadata flushes.
- `innodb_io_capacity` (10000 in 8.4, was 200) tells background flushing how many IOPS it may use.

### A.9 Index structures

B+tree (clustered and secondary, including descending, functional, invisible and multi-valued), FULLTEXT (inverted index), SPATIAL (R-tree), the adaptive hash index (internal) and, for the `MEMORY` engine only, HASH indexes. Details in [F](#f-performance-tuning).

### A.10 Transactions, isolation and consistency

- ACID on InnoDB. The default isolation is **REPEATABLE READ**. It uses consistent snapshots for plain reads and **next-key locks** (a row lock plus a gap lock) for locking reads and writes, which prevents phantoms but can cause gap-lock waits and deadlocks.
- **READ COMMITTED** takes a new snapshot per statement and mostly drops gap locking. It is a common choice for high-concurrency OLTP. It requires row-based binlogging, which is the default.
- `SERIALIZABLE` turns plain `SELECT`s into `SELECT ... FOR SHARE` (when autocommit is off).
- Deadlocks are detected immediately (`innodb_deadlock_detect=ON`), and the transaction with the least undo is rolled back. Lock waits time out after `innodb_lock_wait_timeout` (50 s).

### A.11 Replication model

- **Asynchronous replication** (built-in): the source writes the binlog; replicas pull it, store it as relay logs, and apply it. Use **GTIDs** (`gtid_mode=ON`, `enforce_gtid_consistency=ON`) for position-free failover. Row-based binlog (`binlog_format=ROW`) is the default; `binlog_format` itself is **deprecated** in 8.4 (row will be the only format).
- **Semi-synchronous replication** (built-in plugins `rpl_semi_sync_source` / `rpl_semi_sync_replica`): a commit waits until at least one replica has *received* the transaction (not applied it).
- **Group Replication** (built-in plugin): a Paxos-based group of up to 9 members. Single-primary mode is the default; multi-primary is optional. A transaction commits only after the group agrees on it, conflicts are detected, and failover is automatic. **InnoDB Cluster** = Group Replication + MySQL Shell (AdminAPI) + MySQL Router. **InnoDB ClusterSet** links clusters across regions with async replication. **InnoDB ReplicaSet** = async replication managed by Shell and Router.
- **Galera-based clusters** are not MySQL features: they come from Percona XtraDB Cluster or MariaDB Galera Cluster (external).

### A.12 Distribution and sharding model

MySQL has **no native sharding**. One instance or group owns the full dataset. Options:
- **Vitess** (External tool, OSS, CNCF graduated): a sharding middleware that adds online resharding and connection pooling (`vttablet`).
- **PlanetScale** (managed Vitess, commercial).
- Application-level sharding, or ProxySQL query rules that route by schema or user.
- **MySQL NDB Cluster**: a separate product with auto-sharded, in-memory or disk data nodes. Not covered here.
- **MySQL HeatWave** (OCI, also on AWS and Azure via Oracle): an in-memory analytics engine attached to MySQL (Managed-service only).

### A.13 Deployment models

| Model | Notes |
|---|---|
| Self-managed VM / bare metal | Full control. You run backups, HA and patching. |
| Containers (Docker) | Fine for dev. In production, pin the image tag, use a persistent volume, set memory limits, and size the buffer pool from the container limit, not the host RAM. |
| Kubernetes operators | Oracle **MySQL Operator for Kubernetes** (InnoDB Cluster), **Percona Operator for MySQL** (Percona XtraDB Cluster, or Percona Server with group replication), **Vitess Operator**, **MOCO** (cybozu-go). See [B](#b-installation--environment-configuration). |
| Managed cloud | Amazon RDS for MySQL, Amazon Aurora MySQL (MySQL-compatible engine on a distributed storage layer, so InnoDB redo/flush settings differ or are not configurable), Azure Database for MySQL – Flexible Server, Google Cloud SQL for MySQL, OCI MySQL HeatWave. You cannot set every variable; use parameter groups / server parameters / database flags. |

**Official docs:** [InnoDB architecture](https://dev.mysql.com/doc/refman/8.4/en/innodb-architecture.html) · [Connection interfaces](https://dev.mysql.com/doc/refman/8.4/en/connection-interfaces.html) · [InnoDB on-disk structures](https://dev.mysql.com/doc/refman/8.4/en/innodb-on-disk-structures.html) · [Group Replication](https://dev.mysql.com/doc/refman/8.4/en/group-replication.html) · [What is new in 8.4](https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html) · [MySQL releases / versioning](https://dev.mysql.com/doc/refman/8.4/en/mysql-releases.html)

---

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Command / where | Notes |
|---|---|---|
| MySQL APT repo (Debian/Ubuntu) | Install `mysql-apt-config` from dev.mysql.com, choose the **8.4 LTS** track, then `sudo apt-get install mysql-server` | Distribution repos often ship older builds or MariaDB under the `mysql` name. |
| MySQL Yum repo (RHEL/Oracle Linux/Fedora) | Install the repo package (name pattern `mysqlNN-community-release-elN-<n>.noarch.rpm`, e.g. `mysql84-community-release-el9-<n>.noarch.rpm`). It enables the 9.7 LTS series by default; for 8.4 run `sudo dnf config-manager --disable mysql-9.7-lts-community mysql-tools-9.7-lts-community` and `sudo dnf config-manager --enable mysql84-community mysql-tools-community` (keep only one series enabled). On EL8 run `sudo yum module disable mysql` first. Then `sudo dnf install mysql-community-server`. | **Pin the LTS track.** Bug #120315 reported that a `mysql-community.repo` update silently switched the enabled repository from 8.4 to 9.7, so a routine `dnf update` could upgrade the major version. |
| Generic binary tarball | `tar xf mysql-<ver>-linux-glibc<ver>-x86_64.tar.xz` then `bin/mysqld --initialize` | Useful for side-by-side versions |
| Homebrew (macOS, dev) | `brew install mysql@8.4` | Dev only |
| Docker official image | `docker run -d --name mysql -e MYSQL_ROOT_PASSWORD=<pw> -p 3306:3306 mysql:8.4` | Also `container-registry.oracle.com/mysql/community-server:8.4` |
| Kubernetes | Oracle MySQL Operator, Percona Operator (see B.6) | |
| Managed | RDS / Aurora / Azure Flexible Server / Cloud SQL / HeatWave | Choose the engine version at create time and plan for forced upgrades at end of support. |

Initialise a data directory by hand (tarball installs):

```bash
# Creates the system tables and a random temporary root password (written to the error log)
bin/mysqld --initialize --user=mysql --datadir=/var/lib/mysql
# Or with no root password (dev only)
bin/mysqld --initialize-insecure --user=mysql --datadir=/var/lib/mysql
```

> Note: binary logging is **ON** by default, *except* when you initialise the data directory manually with `--initialize`/`--initialize-insecure`, in which case it is off unless you set `log_bin` explicitly. Always set `log_bin` and `server_id` explicitly in production.

### B.2 Version management

- Production: pick an **LTS** line (8.4 or 9.7). LTS lines get fixes without changes in behaviour. Innovation releases (9.0–9.6, then 26.x) add features every quarter and are supported only until the next one.
- **In-place upgrades** are supported LTS → next LTS (8.4 → 9.7) and from 8.0 → 8.4. Skipping an LTS is not supported. ⚠️ VERIFY the supported upgrade paths for 26.x on the "Upgrade Paths" page before planning.
- The server upgrades the data dictionary and system tables itself on first start (`mysql_upgrade` was deprecated in 8.0.16 and is **removed in 8.4**). Run `util.checkForServerUpgrade()` from MySQL Shell **before** the upgrade.
- Downgrades: within an LTS line you can move between patch releases. Between major lines, restore a logical dump. ⚠️ VERIFY the downgrade rules for your exact versions.

### B.3 Config file locations

`mysqld` reads option files in order; **later files win**, and `mysqld-auto.cnf` (from `SET PERSIST`) is read last of all.

| Platform | Files read (in order) |
|---|---|
| Linux / Unix | `/etc/my.cnf` → `/etc/mysql/my.cnf` → `SYSCONFDIR/my.cnf` → `$MYSQL_HOME/my.cnf` → `--defaults-extra-file` → `~/.my.cnf` → `~/.mylogin.cnf` (clients only) → `<datadir>/mysqld-auto.cnf` |
| Debian/Ubuntu packages | `/etc/mysql/my.cnf` includes `/etc/mysql/conf.d/` and `/etc/mysql/mysql.conf.d/` (`!includedir`) |
| Windows | `%WINDIR%\my.ini`, `%WINDIR%\my.cnf`, `C:\my.ini`, `C:\my.cnf`, `BASEDIR\my.ini`, `BASEDIR\my.cnf`, `--defaults-extra-file`, `%APPDATA%\MySQL\.mylogin.cnf` |
| Docker official image | `/etc/my.cnf` plus `/etc/mysql/conf.d/*.cnf` (mount your file there) |

Useful flags: `--defaults-file=<path>` (read only this file), `--no-defaults`, `--print-defaults`.

### B.4 Environment variables

| Variable | Used by | Notes |
|---|---|---|
| `MYSQL_HOME` | server | Directory holding a server-specific `my.cnf` |
| `MYSQL_HOST`, `MYSQL_TCP_PORT`, `MYSQL_UNIX_PORT` | clients | Defaults for host, port and socket |
| `MYSQL_PWD` | clients | ⚠️ Insecure: other users can see it in the process environment. It is deprecated. Use `mysql_config_editor` login paths (`~/.mylogin.cnf`) instead. |
| `MYSQL_TEST_LOGIN_FILE` | clients | Path to the login-path file |
| `TZ`, `UMASK`, `UMASK_DIR` | server | Time zone and file-creation masks |
| `MYSQL_ROOT_PASSWORD`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_RANDOM_ROOT_PASSWORD`, `MYSQL_ROOT_HOST` | Docker official image only | Read only at first initialisation. Prefer the `*_FILE` variants with Docker secrets. |

```bash
# Store credentials once (obfuscated file, not plain text)
mysql_config_editor set --login-path=prod --host=<host> --user=<user> --password
mysql --login-path=prod
```

### B.5 Docker Compose example (dev / CI)

```yaml
# docker-compose.yml
services:
  mysql:
    image: mysql:8.4
    container_name: mysql84
    restart: unless-stopped
    environment:
      MYSQL_ROOT_PASSWORD_FILE: /run/secrets/mysql_root_pw
      MYSQL_DATABASE: app
    secrets: [mysql_root_pw]
    ports: ["3306:3306"]
    volumes:
      - mysql-data:/var/lib/mysql
      - ./conf.d:/etc/mysql/conf.d:ro          # put a my.cnf fragment here
    command:
      - --innodb-buffer-pool-size=512M        # size from the container limit, not host RAM
      - --max-connections=200
      - --slow-query-log=ON
      - --long-query-time=0.5
    deploy:
      resources:
        limits: { memory: 1g }
    healthcheck:
      test: ["CMD", "mysqladmin", "ping", "-h", "127.0.0.1", "--silent"]
      interval: 10s
      retries: 10

  proxysql:
    image: proxysql/proxysql:<tag>
    ports: ["6033:6033"]                       # 6032 (admin) intentionally not published
    volumes: ["./proxysql.cnf:/etc/proxysql.cnf:ro"]
    depends_on: [mysql]

volumes:
  mysql-data:
secrets:
  mysql_root_pw:
    file: ./secrets/mysql_root_pw.txt
```

### B.6 Kubernetes notes

| Operator | Maintainer | Topology | Notes |
|---|---|---|---|
| **MySQL Operator for Kubernetes** (`mysql/mysql-operator`) | Oracle | InnoDB Cluster (Group Replication) + MySQL Router pods | Helm charts `mysql-operator` and `mysql-innodbcluster` |
| **Percona Operator for MySQL based on Percona XtraDB Cluster** | Percona | Galera (synchronous) + HAProxy or ProxySQL | Mature, OSS |
| **Percona Operator for MySQL based on Percona Server** | Percona | Group replication or async + Orchestrator | ⚠️ VERIFY GA status per topology |
| **Vitess Operator** | PlanetScale / Vitess community | Sharded Vitess | For horizontal scale |
| **MOCO** (`cybozu-go/moco`) | Cybozu | Semi-sync replication | OSS |

Kubernetes rules of thumb:
- Set `innodb_buffer_pool_size` from the **pod memory limit** (roughly 50–75 % of the limit, leaving room for per-connection memory). `innodb_dedicated_server` sizes from detected memory. In 8.4 that is the host's total RAM, not the pod limit, so set the buffer pool explicitly in containers. 9.7 adds a read-only `--container_aware` startup option (default OFF) that makes the server follow the container's cgroup limits ⚠️ VERIFY in the 9.7 manual how it affects `innodb_dedicated_server` before relying on it.
- Use a `StorageClass` with guaranteed IOPS. Avoid network filesystems (NFS) for the data directory.
- Put a `PodDisruptionBudget` on cluster members and spread them across zones with anti-affinity.
- Pool connections in Router or ProxySQL: 200 app pods × a pool of 10 = 2,000 server connections without one.

### B.7 Dev / staging / prod differences

| Concern | Dev | Staging | Prod |
|---|---|---|---|
| Durability | `innodb_flush_log_at_trx_commit=2` acceptable | Same as prod | `1` and `sync_binlog=1` |
| Binlog | Can be off | On (test CDC/replication) | On, GTID, row format |
| Buffer pool | Small (256 MiB–1 GiB) | Proportional to prod data | Sized to the working set |
| Slow log | `long_query_time=0` to see everything | 0.1–0.5 s | 0.5–1 s plus `log_slow_extra` |
| TLS | Optional | Required | Required (`require_secure_transport=ON`) |
| Monitoring | Performance Schema on (default) | Full stack | Full stack plus alerting |

### B.8 Config validation commands

```bash
# Validate option files without starting the server (8.0.16+). Exits non-zero on errors.
mysqld --validate-config
mysqld --defaults-file=/etc/mysql/my.cnf --validate-config --log-error-verbosity=2

# Show the options mysqld WOULD use from option files
mysqld --print-defaults
my_print_defaults mysqld

# All options with their effective defaults for this build
mysqld --verbose --help | less
```

```sql
-- Runtime: effective value and WHERE it came from (COMPILED, GLOBAL, PERSISTED, EXPLICIT, DYNAMIC, COMMAND_LINE)
SELECT v.variable_name, v.variable_value, i.variable_source, i.variable_path, i.set_time
FROM performance_schema.global_variables v
JOIN performance_schema.variables_info i USING (variable_name)
WHERE v.variable_name IN ('innodb_buffer_pool_size','max_connections','innodb_redo_log_capacity');

-- Everything changed via SET PERSIST / PERSIST_ONLY
SELECT * FROM performance_schema.persisted_variables;

-- Non-default values only
SELECT variable_name, variable_source FROM performance_schema.variables_info
WHERE variable_source <> 'COMPILED';
```

**Official docs:** [Installing MySQL](https://dev.mysql.com/doc/refman/8.4/en/installing.html) · [Option files](https://dev.mysql.com/doc/refman/8.4/en/option-files.html) · [Environment variables](https://dev.mysql.com/doc/refman/8.4/en/environment-variables.html) · [Server config validation](https://dev.mysql.com/doc/refman/8.4/en/server-configuration-validation.html) · [Docker deployment](https://dev.mysql.com/doc/refman/8.4/en/docker-mysql-getting-started.html) · [MySQL Operator for Kubernetes](https://dev.mysql.com/doc/mysql-operator/en/) · [Percona Operator for MySQL](https://docs.percona.com/percona-operator-for-mysql/pxc/index.html)

---

## C. Configuration Reference

**How to change settings.**

| Method | Effect | Use for |
|---|---|---|
| `my.cnf` `[mysqld]` section | Read at startup | Everything, especially restart-only variables. The source of truth if you use config management. |
| `SET GLOBAL v = x` | Runtime only; lost at restart | Experiments |
| `SET PERSIST v = x` | Runtime **and** written to `<datadir>/mysqld-auto.cnf` | Dynamic variables you want kept |
| `SET PERSIST_ONLY v = x` | Written to `mysqld-auto.cnf` only, applied at next start | **Read-only (restart) variables** |
| `RESET PERSIST [IF EXISTS] v` | Removes the persisted entry (does not change the running value) | Undoing `PERSIST` |
| `SET SESSION v = x` / `/*+ SET_VAR(v=x) */` | Current session / one statement | Per-query overrides (only for variables that allow a `SET_VAR` hint) |

> `mysqld-auto.cnf` is read **after** every `my.cnf`, so a persisted value silently overrides your config-management file. Check `performance_schema.persisted_variables` during audits. Starting with `persisted_globals_load=OFF` makes the server ignore the file.

**Change scope legend:** `dynamic` = `SET GLOBAL`/`SET PERSIST`, takes effect immediately (new sessions for session variables) · `dynamic + session` = also settable per session · `restart` = startup only (`my.cnf` or `SET PERSIST_ONLY`) · `managed` = set via parameter group / server parameters / flags on RDS, Aurora, Azure, Cloud SQL; some are `not configurable (managed)`.

**Default column:** values are for **MySQL 8.4** unless another version is named. The **Starting point** column is a rule of thumb to validate with load tests, **not** a default and not a universal optimum.

### C.1 Memory

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `innodb_buffer_pool_size` | Cache for InnoDB data and index pages | bytes | 134217728 (128 MiB), 8.4; auto-sized if `innodb_dedicated_server=ON` | Dedicated host: 50–75 % of RAM (lower end on small hosts or with many connections). Container: 50–75 % of the memory limit. | dynamic (online resize in chunks) | Read I/O, write merging, everything | Always, in production | Too big: swapping or the OOM killer. Too small: disk-bound reads. |
| `innodb_dedicated_server` | Auto-sizes buffer pool and redo capacity from detected RAM/CPUs | boolean | OFF | ON for a dedicated VM where you do not want to hand-tune. 8.4 sizing: <1 GB RAM → 128 MiB; 1–4 GB → 50 %; >4 GB → 75 %. Redo = (logical CPUs / 2) GB, max 16 GB. | restart | Buffer pool, redo | Simple dedicated hosts | Ignored for any variable you set explicitly. Not for shared hosts. 8.4 no longer sets `innodb_flush_method`. |
| `innodb_buffer_pool_instances` | Splits the buffer pool to reduce mutex contention | count | 8.4: 1 if pool ≤ 1 GiB; otherwise min(½ × pool/chunk, ¼ × logical CPUs), range 1–64 (8.0: 8) | Keep the 8.4 auto value. Ensure each instance is ≥ 1 GiB. | restart | Concurrency on the pool | Rarely, after profiling mutex waits | More instances = smaller LRU lists each |
| `innodb_buffer_pool_chunk_size` | Unit of online resize | bytes | 134217728 (128 MiB) | Keep (pool / chunk) ≤ 1000 chunks: for a pool > 128 GiB, raise the chunk size | restart | Resize granularity | Very large pools | Pool size is rounded up to a multiple of chunk × instances |
| `innodb_log_buffer_size` | Buffer for redo before it is written | bytes | 67108864 (64 MiB), 8.4 (8.0: 16 MiB) | Keep. Raise if `Innodb_log_waits` > 0 (large transactions or big BLOBs). | dynamic | Commit latency for big transactions | `Innodb_log_waits` rising | Memory |
| `temptable_max_ram` | RAM pool for in-memory internal temp tables (TempTable engine) | bytes | 8.4: 3 % of total memory, clamped 1–4 GiB (8.0: 1 GiB) | Keep. Raise if `Created_tmp_disk_tables` is high and RAM is spare. | dynamic | GROUP BY, UNION, derived-table speed | Many temp tables spill to disk | Global RAM |
| `temptable_max_mmap` | Memory-mapped file space TempTable may use after RAM | bytes | 0 = off (8.4; 8.0: 1 GiB) | Keep 0 (spill goes to InnoDB on-disk temp tables) | dynamic | Temp table spill path | Rarely | mmap files can fill `tmpdir` |
| `tmp_table_size` | Max size of one in-memory internal temp table | bytes | 16777216 (16 MiB) | 32–64 MiB for reporting queries; keep the default for OLTP | dynamic + session | Spills to disk | `Created_tmp_disk_tables` / `Created_tmp_tables` > ~5–10 % | Per-query memory × concurrency |
| `max_heap_table_size` | Max size of user `MEMORY` tables (also caps in-memory temp tables when the MEMORY engine is used) | bytes | 16777216 (16 MiB) | Set equal to `tmp_table_size` if you raise it | dynamic + session | `MEMORY` tables | Using `MEMORY` tables | Memory |
| `sort_buffer_size` | Per-sort buffer, allocated per operation | bytes | 262144 (256 KiB) | Keep globally. Raise **per session** or with `SET_VAR` for a known big sort. | dynamic + session | ORDER BY / GROUP BY without index | `Sort_merge_passes` high | Allocated per sort × connections |
| `join_buffer_size` | Buffer for joins without usable index (block nested loop / hash join) | bytes | 262144 (256 KiB) | Keep globally. Fix indexes first; raise per session for analytics. | dynamic + session | Hash join build side | `Select_full_join` > 0 on purpose (reporting) | Per join per connection |
| `read_buffer_size` / `read_rnd_buffer_size` | Sequential scan buffer / sorted-row read buffer | bytes | 131072 (128 KiB) / 262144 (256 KiB) | Keep | dynamic + session | Mostly MyISAM and some MRR reads | Rarely | Per connection |
| `connection_memory_limit` | Max memory one user connection may use; above it all its queries fail with `ER_CONN_LIMIT` | bytes | 18446744073709551615 (no limit), 8.0.28+ | e.g. 256 MiB–1 GiB for app users after measuring real peaks | dynamic + session | Protects the host from one bad query | Multi-tenant or ad-hoc SQL users | Not applied to system users or `root`. Buffer pool is not counted. |
| `global_connection_memory_limit` | Cap on total memory across all user connections | bytes | 18446744073709551615 (no limit), 8.0.28+ | ~(RAM − buffer pool − 20 % headroom) | dynamic | OOM protection | Hosts that have been OOM-killed | Needs `global_connection_memory_tracking=ON` (default FALSE), which has a small CPU cost |
| `performance_schema` | Instrumentation engine | boolean | ON | Keep ON (overhead is usually a few %; memory is auto-sized) | restart | Observability | Never turn off in prod | Memory (hundreds of MiB on big hosts) |

```ini
# my.cnf: memory block for a dedicated 64 GiB host (starting point)
[mysqld]
innodb_buffer_pool_size        = 44G     # ~70% of RAM
innodb_log_buffer_size         = 64M     # 8.4 default, stated for clarity
tmp_table_size                 = 64M
max_heap_table_size            = 64M
global_connection_memory_tracking = ON
global_connection_memory_limit = 12G     # leave headroom for OS + temp tables
connection_memory_limit        = 1G      # per app connection; not enforced for root
```

```sql
-- Online resize (8.0+): grows/shrinks in chunks in a background thread
SET PERSIST innodb_buffer_pool_size = 48 * 1024 * 1024 * 1024;
SELECT variable_name, variable_value FROM performance_schema.global_status
WHERE variable_name LIKE 'Innodb_buffer_pool_resize%';
```

**Worst-case memory estimate** (use it to sanity-check, not as an exact budget):
`buffer_pool + log_buffer + temptable_max_ram + performance_schema + (max_connections × (thread_stack + typical per-query buffers)) + OS/page cache for binlogs and relay logs`. Most sessions never use all per-thread buffers at once, but a few concurrent reporting queries can.

### C.2 CPU / parallelism

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `innodb_thread_concurrency` | Caps threads running inside InnoDB at once | count | 0 (unlimited) | Keep 0. Try 2 × vCPU only if you see severe contention and have no thread pool. | dynamic | CPU contention | High concurrency without pooling | Queueing latency |
| `innodb_parallel_read_threads` | Threads for parallel clustered-index reads (`CHECK TABLE`, `SELECT COUNT(*)`) | count | 8.4: logical CPUs / 8, min 4 (8.0: 4) | Keep | dynamic + session | Some full scans | Large `COUNT(*)` jobs | CPU |
| `innodb_ddl_threads` | Threads for parallel index builds in online DDL | count | 4 | 4–8 for big `ALTER TABLE ... ADD INDEX` on idle hosts | dynamic (session) | DDL duration | Maintenance windows | CPU and I/O during DDL |
| `innodb_ddl_buffer_size` | Sort buffer per DDL thread | bytes | 1048576 (1 MiB) | 64–256 MiB for big index builds (memory = threads × buffer) | dynamic (session) | DDL speed | Same | Memory |
| `replica_parallel_workers` | Applier threads on a replica | count | 4 (8.0.27+) | 4–16; measure lag | dynamic (applier must be restarted: `STOP/START REPLICA SQL_THREAD`) | Replica lag | Lagging replicas | Applier coordination overhead |

> MySQL does **not** parallelise ordinary single queries across cores (apart from the cases above and HeatWave). One heavy query uses one core. Concurrency comes from many sessions.

### C.3 Connections

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `max_connections` | Max concurrent client connections (+1 reserved for `CONNECTION_ADMIN`) | count | 151 | Sum of all app pool maxima + replicas + admin/monitoring + ~10 % headroom. Behind a pooler: a few hundred is usually enough. | dynamic | Threads, memory | `Max_used_connections` near the limit | Each connection = thread + memory. High values hide leaks. |
| `max_user_connections` | Global per-account connection cap (0 = none) | count | 0 | Prefer per-account `MAX_USER_CONNECTIONS` in `CREATE/ALTER USER` | dynamic + session (read-only in session) | Noisy-neighbour protection | Multi-tenant | Rejected logins |
| `back_log` | Pending TCP connection queue | count | -1 (auto = `max_connections`) | Keep auto; raise with `net.core.somaxconn` if connect storms are refused | restart | Connection storms | Burst reconnects after failover | Kernel limit caps it |
| `max_connect_errors` | Interrupted-connection count before a host is blocked | count | 100 | 10000+ behind load balancers whose health checks open half connections | dynamic | Host blocking | "Host is blocked because of many connection errors" | Weaker brute-force protection. Unblock with `TRUNCATE performance_schema.host_cache` (`FLUSH HOSTS` was removed in 8.4). |
| `admin_address` / `admin_port` | Dedicated admin listener | string / port | none / 33062 | Set `admin_address` to a private IP | restart | Admin access when full | Always in prod | Needs firewalling |
| `skip_name_resolve` | Skip DNS lookups for client hosts | boolean | OFF | ON (then grant by IP or `%`) | restart | Connect latency, DNS outages | Always in prod | Host-name grants stop matching |

### C.4 Threads / workers

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `thread_cache_size` | Idle threads kept for reuse | count | -1 (auto = 8 + `max_connections`/100, capped at 100) | Keep auto. Raise if `Threads_created` keeps climbing (connection churn). | dynamic | Connect cost | High connect rate without pooling | Small memory |
| `thread_handling` | Threading model | enum | `one-thread-per-connection` (valid: `no-threads`, `one-thread-per-connection`, `loaded-dynamically`) | Enterprise thread pool sets `loaded-dynamically`. Percona/MariaDB: `pool-of-threads`. | restart | Concurrency model | > a few hundred active connections | See D |
| `thread_stack` | Stack per thread | bytes | 1048576 (1 MiB) | Keep | restart | Memory per connection | Deep recursion errors | Memory |
| `innodb_read_io_threads` / `innodb_write_io_threads` | Background AIO threads | count | read: 8.4 logical CPUs / 2, min 4 (8.0: 4) · write: 4 | Keep read. Write: 4–16 on fast NVMe with heavy flushing. | restart | Flushing / read-ahead | Pending I/O counters high | Threads |
| `innodb_purge_threads` | Undo purge threads | count | 8.4: 1 if ≤ 16 logical CPUs, else 4 (8.0: 4) | Raise to 4–8 if history list length keeps growing under write load | restart | Undo growth | HLL climbing | CPU |
| `innodb_page_cleaners` | Dirty-page flushing threads | count | 8.4: = `innodb_buffer_pool_instances` (8.0: 4) | Keep | restart | Flush throughput | Rarely | Threads |

### C.5 Disk / storage (InnoDB I/O and durability)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `innodb_redo_log_capacity` | Total redo log space | bytes | 104857600 (100 MiB), 8.0.30+; dedicated server: (logical CPUs / 2) GB up to 16 GB | Enough for ~1 hour of peak redo writes (measure `Innodb_redo_log_current_lsn` growth). Typical: 2–16 GiB for busy OLTP. | dynamic (8.0.30+) | Checkpoint pressure, write stalls | `Innodb_redo_log_*` shows checkpoint age near capacity, or "async flush" stalls | Longer crash recovery |
| `innodb_log_file_size` / `innodb_log_files_in_group` | Pre-8.0.30 redo sizing | bytes / count | 50331648 / 2 | Do not use; use `innodb_redo_log_capacity` | restart | — | Migration only | **Deprecated** (8.0.30); ignored when `innodb_redo_log_capacity` is set |
| `innodb_flush_log_at_trx_commit` | When redo is flushed to disk | enum 0/1/2 | 1 | Keep 1 for primaries. 2 is acceptable on replicas you can rebuild and for dev. | dynamic | Commit latency vs durability | Bulk loads, replicas | See danger note below |
| `innodb_flush_method` | How data/log files are opened and flushed | enum | 8.4 Linux: `O_DIRECT` if supported, else `fsync` (8.0: `fsync`); Windows: `unbuffered` | Keep `O_DIRECT` on local/SAN storage. `O_DIRECT_NO_FSYNC` only if your filesystem docs say it is safe. | restart | Double caching, fsync count | Filesystem-specific advice | — |
| `innodb_io_capacity` | IOPS budget for background flushing | IOPS | 10000, 8.4 (8.0: 200) | ~50–75 % of the IOPS the volume can sustain. On cloud volumes with provisioned IOPS, match the provisioned figure; on small burstable volumes, lower it. | dynamic | Flushing smoothness | Flushing too bursty or too aggressive | Too high wastes IOPS (and money on metered volumes) |
| `innodb_io_capacity_max` | Max IOPS when flushing falls behind | IOPS | 2 × `innodb_io_capacity` | Keep relative | dynamic | Emergency flushing | — | — |
| `innodb_flush_neighbors` | Also flush adjacent dirty pages | enum 0/1/2 | 0 | 0 on SSD/NVMe. 1 only on spinning disks. | dynamic | I/O pattern | HDD | — |
| `innodb_doublewrite` | Torn-page protection | enum ON/OFF/DETECT_AND_RECOVER/DETECT_ONLY | ON | Keep ON unless the storage guarantees atomic 16 KiB writes (some ZFS setups, Aurora manages its own) | dynamic between ON/DETECT_*; ON↔OFF needs restart | Write volume (~2× page writes) | Filesystem with atomic writes | ⚠️ Danger if turned off on ordinary storage: a torn page can make the table unrecoverable |
| `innodb_use_fdatasync` | Use `fdatasync()` instead of `fsync()` | boolean | ON, 8.4 (8.0: OFF) | Keep | dynamic | Fewer metadata flushes | — | — |
| `innodb_file_per_table` | One `.ibd` per table | boolean | ON | Keep ON (lets `TRUNCATE`/`DROP` free disk) | dynamic (affects new tables) | Disk reclaim | Never | — |
| `innodb_max_dirty_pages_pct` | Target max % of dirty pages | % | 90 | Keep; lower (e.g. 50–75) to shorten shutdown/crash recovery | dynamic | Flushing | Long shutdowns | More write I/O |
| `innodb_undo_log_truncate` / `innodb_max_undo_log_size` | Shrink undo tablespaces above a size | boolean / bytes | ON / 1073741824 (1 GiB) | Keep | dynamic | Disk | Undo grows after long transactions | — |
| `innodb_temp_data_file_path` | Global temp tablespace (`ibtmp1`) | string | `ibtmp1:12M:autoextend` | Add a cap, e.g. `ibtmp1:12M:autoextend:max:20G` | restart | Runaway temp usage | `ibtmp1` grew huge | Queries fail when the cap is hit |

> ⚠️ Danger: `innodb_flush_log_at_trx_commit=0` or `2`, or `sync_binlog=0`, on a **primary** means an OS crash or power loss can lose the last ~1 second (or more) of committed transactions. With `sync_binlog≠1`, the binlog and InnoDB can also disagree after a crash, so replicas and CDC consumers (Debezium) can see transactions the primary lost, or miss ones it kept. Use relaxed values only on rebuildable replicas, during one-off bulk loads, or in dev.

> ⚠️ Danger: `innodb_flush_method=nosync` and `littlesync` are documented for internal testing only. Never use them on data you care about.

```ini
[mysqld]
innodb_redo_log_capacity     = 8G
innodb_flush_log_at_trx_commit = 1
sync_binlog                  = 1
innodb_flush_method          = O_DIRECT
innodb_io_capacity           = 3000      # e.g. a volume provisioned for ~4-6k IOPS
innodb_io_capacity_max       = 6000
innodb_temp_data_file_path   = ibtmp1:12M:autoextend:max:20G
```

```sql
SET PERSIST innodb_redo_log_capacity = 8 * 1024 * 1024 * 1024;   -- dynamic since 8.0.30
SET PERSIST_ONLY innodb_flush_method = 'O_DIRECT';                -- restart-only
```

### C.6 Cache-related

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `table_open_cache` | Open table handles (all threads) | count | 4000 | ≥ (number of tables used concurrently × typical concurrent sessions), bounded by `open_files_limit` | dynamic | `Opened_tables` rate | `Opened_tables` keeps rising quickly | File descriptors |
| `table_open_cache_instances` | Partitions of the open table cache | count | 16 | Keep | restart | Mutex contention | — | — |
| `table_definition_cache` | Cached table definitions | count | -1 (auto: MIN(400 + `table_open_cache`/2, 2000)) | ≥ total number of tables if you have many schemas | dynamic | `Opened_table_definitions` | Many-tenant schemas | Memory |
| `innodb_adaptive_hash_index` | Hash index on hot B-tree pages | boolean | OFF, 8.4 (8.0: ON) | Keep OFF; benchmark ON for read-mostly point-lookup workloads | dynamic | CPU per lookup | Read-heavy, stable working set | Contention on writes / DDL |
| `innodb_change_buffering` | Buffer secondary-index changes for pages not in memory | enum | `none`, 8.4 (8.0: `all`) | Keep `none` on SSD | dynamic | Secondary index write I/O | HDD with big non-unique indexes | Slower crash recovery, change-buffer merges |
| `innodb_old_blocks_pct` / `innodb_old_blocks_time` | LRU midpoint split and promotion delay | % / ms | 37 / 1000 | Keep | dynamic | Scan resistance | Large scans evicting hot pages | — |
| `innodb_buffer_pool_dump_at_shutdown` / `_load_at_startup` / `innodb_buffer_pool_dump_pct` | Save/restore the hot page list | boolean / % | ON / ON / 25 | Keep ON; raise `_dump_pct` to 50–100 if warm-up is slow | dynamic / restart (load) / dynamic | Warm-up after restart | Slow ramp-up after restarts | Small file write at shutdown |
| `information_schema_stats_expiry` | How long cached `I_S.TABLES` statistics live | seconds | 86400 | Set 0 per session when you need fresh row counts | dynamic + session | Accuracy of `TABLE_ROWS` etc. | Monitoring tools that read I_S | 0 = slower I_S queries |

### C.7 Query execution

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `sql_mode` | SQL strictness | set | `ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION` | Keep the default | dynamic + session | Data quality | Legacy apps only (fix the app instead) | Non-strict modes silently corrupt data |
| `max_execution_time` | Timeout for read-only `SELECT` statements | ms | 0 (none) | 30000–120000 for app accounts; per-query hint for reports | dynamic + session | Runaway queries | Always for user-facing pools | Does not apply to writes or stored-program SELECTs |
| `max_allowed_packet` | Max size of one packet / row / BLOB transfer | bytes | 67108864 (64 MiB) | Largest BLOB/row you send × 2; must match on clients and replicas | dynamic + session (session read-only) | Big inserts, replication | "Packet too large" errors | Memory per connection |
| `max_prepared_stmt_count` | Global cap on server-side prepared statements | count | 16382 | Raise if pools × statements per connection exceed it | dynamic | Prepared statement leaks | `Prepared_stmt_count` near cap | Memory |
| `cte_max_recursion_depth` | Recursion limit for recursive CTEs | count | 1000 | Raise per session for deep hierarchies | dynamic + session | Runaway recursion | Hierarchy queries | — |
| `optimizer_switch` | Turn optimizer features on/off | flags | most flags ON; `batched_key_access`, `use_invisible_indexes`, `subquery_to_derived` OFF. `hypergraph_optimizer` only exists in builds compiled with the hypergraph optimizer; check `SELECT @@optimizer_switch` | Keep; prefer per-query optimizer hints | dynamic + session | Plans | Regression after upgrade | Global changes affect every query |

### C.8 Transactions and locking

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `transaction_isolation` | Default isolation level | enum | `REPEATABLE-READ` | `READ-COMMITTED` for high-concurrency OLTP after testing | dynamic + session | Gap locks, deadlocks, snapshot lifetime | Many gap-lock deadlocks | App must tolerate non-repeatable reads |
| `innodb_lock_wait_timeout` | Wait for a row lock before error 1205 | seconds | 50 | 5–10 for interactive OLTP; longer for batch | dynamic + session | Pile-ups | Lock-wait storms | Too low = more retries |
| `lock_wait_timeout` | Wait for **metadata locks** (DDL, `LOCK TABLES`) | seconds | 31536000 (1 year) | 10–60 s in sessions that run DDL, so an `ALTER` gives up instead of blocking everything behind it | dynamic + session | DDL safety | Always for migrations | DDL may need retries |
| `innodb_rollback_on_timeout` | Roll back the whole transaction on lock wait timeout | boolean | OFF (only the statement rolls back) | ON if your app assumes all-or-nothing | restart | Consistency of error handling | — | — |
| `innodb_deadlock_detect` | Immediate deadlock detection | boolean | ON | Keep ON; only very high-concurrency single-row hot spots benefit from OFF + short `innodb_lock_wait_timeout` | dynamic | CPU under heavy contention | Measured detection overhead | OFF = deadlocks wait for timeout |
| `innodb_print_all_deadlocks` | Log every deadlock to the error log | boolean | OFF | ON | dynamic | Diagnostics | Always | Log volume |
| `innodb_autoinc_lock_mode` | AUTO_INCREMENT locking | enum 0/1/2 | 2 (interleaved) | Keep 2 with row-based binlog | restart | Insert concurrency | Statement-based replication (legacy) | Gaps in ID sequences |
| `autocommit` | Each statement is its own transaction | boolean | ON | Keep ON; drivers that disable it must commit promptly | dynamic + session | Long open transactions | — | — |

### C.9 Replication and binary log

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `server_id` | Unique ID per server in a topology | integer | 1 | Unique per server (e.g. derived from IP) | dynamic (set in `my.cnf`) | Replication | Always | Duplicates break replication |
| `log_bin` | Enable binary log | boolean | ON (8.0+), except data dirs initialised manually | ON with an explicit base name | restart | PITR, replication, CDC | Always in prod | Disk, fsyncs |
| `sync_binlog` | fsync binlog every N commit groups | count | 1 | Keep 1 on primaries | dynamic | Durability vs latency | Only rebuildable replicas | See danger note in C.5 |
| `binlog_format` | Event format | enum | `ROW` | Keep ROW. **Deprecated** in 8.4 (row-only in future). | dynamic + session | CDC, safety | Never | — |
| `binlog_row_image` | Columns logged per row change | enum | `full` | `full` for CDC (Debezium needs it). `minimal` saves binlog volume when no CDC reads it. | dynamic + session | Binlog size | Large wide tables without CDC | CDC tools lose before-images |
| `binlog_expire_logs_seconds` | Auto-purge binlogs older than this | seconds | 2592000 (30 days) | Longest of: PITR window, slowest CDC/replica catch-up, backup interval + margin. Often 3–7 days. | dynamic | Disk | Disk pressure | Shorter PITR window. `expire_logs_days` was **removed** in 8.4. |
| `max_binlog_size` | Rotate binlog at this size | bytes | 1073741824 (1 GiB; also the max) | Keep | dynamic | File count | — | — |
| `binlog_cache_size` | Per-session buffer for a transaction's events | bytes | 32768 | Raise if `Binlog_cache_disk_use` / `Binlog_cache_use` is high | dynamic | Temp file writes | Large transactions | Per connection |
| `binlog_transaction_compression` | zstd-compress transaction payloads in the binlog | boolean | OFF (8.0.20+) | ON when binlogs are large or replicas are cross-AZ/region | dynamic + session | Binlog disk and network | Network/storage costs | CPU on source; replicas decompress |
| `binlog_group_commit_sync_delay` | Wait before binlog fsync to group more commits | µs | 0 | 100–1000 µs only when fsync rate is the bottleneck | dynamic | fsyncs/sec vs latency | Many small commits, slow fsync | Adds latency to every commit |
| `gtid_mode` / `enforce_gtid_consistency` | Global transaction IDs | enum / enum | OFF / OFF | ON / ON for all new topologies | dynamic, stepwise (`OFF`→`OFF_PERMISSIVE`→`ON_PERMISSIVE`→`ON`) | Failover, tooling | Always for new builds | Some statements disallowed (e.g. `CREATE TABLE ... SELECT` before 8.0.21) |
| `replica_preserve_commit_order` | Parallel applier commits in source order | boolean | ON (8.0.27+) | Keep ON | dynamic (applier restart) | Consistency on replicas | — | Slight throughput cost |
| `rpl_semi_sync_source_timeout` | Wait for a semi-sync ACK before falling back to async | ms | 10000 | Lower than the app's commit timeout | dynamic | Commit latency on replica loss | Semi-sync users | Fallback silently drops the guarantee |
| `group_replication_consistency` | Read/write consistency guarantee in Group Replication | enum | `BEFORE_ON_PRIMARY_FAILOVER`, 8.4 (8.0: `EVENTUAL`) | Keep; `AFTER` or `BEFORE_AND_AFTER` only for specific sessions | dynamic + session | Stale reads vs latency | Read-your-writes needs | Higher latency |
| `group_replication_exit_state_action` | What a member does after leaving the group involuntarily | enum | `OFFLINE_MODE`, 8.4 (8.0: `READ_ONLY`) | Keep | dynamic | Split-brain safety | — | — |

```ini
[mysqld]
server_id                      = 101
log_bin                        = /var/lib/mysql-binlog/binlog
binlog_format                  = ROW
binlog_row_image               = FULL
binlog_expire_logs_seconds     = 604800          # 7 days
gtid_mode                      = ON
enforce_gtid_consistency       = ON
binlog_transaction_compression = ON
replica_parallel_workers       = 8
replica_preserve_commit_order  = ON
relay_log_recovery             = ON
```

### C.10 Network

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `bind_address` | Listen addresses | string | `*` (all) | Private interface IPs only | restart | Exposure | Always | — |
| `port` / `mysqlx_port` | Classic protocol / X Protocol ports | port | 3306 / 33060 | Keep; disable X Plugin (`mysqlx=OFF`) if unused | restart | Attack surface | Not using X DevAPI or Shell document store | — |
| `net_read_timeout` / `net_write_timeout` | Wait for data from / to the client mid-statement | seconds | 30 / 60 | Raise for slow bulk streams (e.g. dumps over WAN) | dynamic + session | Aborted transfers | `Aborted_clients` during large transfers | — |
| `connect_timeout` | Handshake timeout | seconds | 10 | Keep | dynamic | Connect storms | — | — |

### C.11 Timeouts (idle)

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `wait_timeout` | Close idle **non-interactive** connections | seconds | 28800 (8 h) | 300–1800 for app connections. Pool `maxLifetime` must be shorter than this. | dynamic + session (session value is taken from global or `interactive_timeout` at connect) | Idle threads | Idle connection pile-ups | Too low: "MySQL server has gone away" in apps that do not validate connections |
| `interactive_timeout` | Same, for clients that set `CLIENT_INTERACTIVE` (e.g. `mysql` CLI) | seconds | 28800 | 900–3600 | dynamic + session | Forgotten CLI sessions | Always | — |

### C.12 Background jobs

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `event_scheduler` | Runs `CREATE EVENT` jobs | enum ON/OFF/DISABLED | ON | OFF if you schedule jobs elsewhere (cron, Airflow); events then do not run unexpectedly on promoted replicas | dynamic (DISABLED = restart) | Hidden background load | Audit found unknown events | — |
| `innodb_stats_persistent` / `innodb_stats_auto_recalc` | Persist stats; auto-recalc after ~10 % of rows change | boolean | ON / ON | Keep | dynamic | Plan stability | — | — |
| `innodb_stats_persistent_sample_pages` | Pages sampled for index stats | count | 20 | 64–256 for large or skewed tables (per table via `STATS_SAMPLE_PAGES`) | dynamic | Estimate quality | Bad cardinality estimates | Longer `ANALYZE TABLE` |

### C.13 Logging

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `slow_query_log` | Enable slow log | boolean | OFF | ON in all environments | dynamic | Diagnostics | Always | Disk |
| `long_query_time` | Slow threshold | seconds (fractional) | 10 | 0.5–1 s in prod; 0 temporarily to capture everything | dynamic + session | Volume | Always | Volume at low thresholds |
| `log_slow_extra` | Extra fields (rows/bytes/temp tables) in the slow log file | boolean | OFF | ON | dynamic | Diagnostics | Always | Slightly bigger log |
| `log_queries_not_using_indexes` | Log index-less queries | boolean | OFF | Only briefly, with `log_throttle_queries_not_using_indexes` | dynamic | Noise | Index audits | Log floods |
| `log_error_verbosity` | 1 = errors, 2 = +warnings, 3 = +notes | level | 2 | 2; 3 during upgrades | dynamic | Error log | Troubleshooting | Volume |
| `general_log` | Log every statement | boolean | OFF | Keep OFF in prod (use Performance Schema or audit instead) | dynamic | I/O, disk | Short debugging only | Heavy overhead, may log secrets |

### C.14 Security

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `require_secure_transport` | Reject non-TLS TCP connections | boolean | OFF | ON | dynamic | Encryption in transit | Always in prod | Old clients may fail |
| `tls_version` | Allowed TLS versions | list | `TLSv1.2,TLSv1.3` | Keep (TLSv1.3 only if all clients support it) | dynamic (applies after `ALTER INSTANCE RELOAD TLS`) | Handshake | Compliance | — |
| `authentication_policy` | Required auth factors and default plugin | string | `*,,` (factor 1 any plugin, default `caching_sha2_password`) | Keep; e.g. `caching_sha2_password,,` to force the plugin | dynamic | Auth | MFA rollout | — |
| `mysql_native_password` (option) | Load the legacy plugin | boolean | OFF in 8.4 (disabled by default); plugin **removed in 9.0** | Leave OFF; migrate accounts to `caching_sha2_password` | restart | Old clients | Legacy drivers during migration only | Weak SHA-1 hashing |
| `local_infile` | Allow `LOAD DATA LOCAL` | boolean | OFF | OFF; enable only for loader accounts/hosts that need it | dynamic | Data exfiltration risk | ETL hosts | — |
| `secure_file_priv` | Directory for `LOAD DATA`/`SELECT ... INTO OUTFILE` | path | Platform-specific (e.g. `/var/lib/mysql-files` for RPM/DEB) | A dedicated directory, never empty string | restart | File access | — | ⚠️ Danger: an empty value lets any `FILE` user read/write anywhere `mysqld` can |
| `sql_require_primary_key` | Reject tables without a PK | boolean | OFF | ON (needed for Group Replication and good for replication generally) | dynamic + session | Replication efficiency | New builds | Legacy DDL fails |
| `default_password_lifetime` | Password expiry | days | 0 (never) | Per policy; prefer per-account `PASSWORD EXPIRE` | dynamic | Rotation | Compliance | Service account outages |

### C.15 Resource limits

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `open_files_limit` | File descriptors requested from the OS | count | 5000, with possible adjustment upward based on `max_connections` and `table_open_cache` | ≥ `table_open_cache` × 2 + `max_connections` + tablespace count; set `LimitNOFILE` in systemd too | restart | "Too many open files" | Many tables | — |
| Per-account limits | `MAX_QUERIES_PER_HOUR`, `MAX_UPDATES_PER_HOUR`, `MAX_CONNECTIONS_PER_HOUR`, `MAX_USER_CONNECTIONS` | count | 0 (unlimited) | Set `MAX_USER_CONNECTIONS` for each app/ETL account | `ALTER USER` (dynamic) | Noisy neighbours | Shared servers | Rejected work |
| Resource groups | Bind threads to CPUs and set priority | vCPU list / priority | `USR_default`, `SYS_default` | See H | dynamic (`CREATE RESOURCE GROUP`) | CPU isolation | Mixed OLTP + batch | Linux needs `CAP_SYS_NICE` for thread priority |

```sql
ALTER USER 'report_ro'@'10.%' WITH MAX_USER_CONNECTIONS 20 MAX_QUERIES_PER_HOUR 100000;
```

**Official docs:** [Server system variables (8.4)](https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html) · [InnoDB startup options and system variables](https://dev.mysql.com/doc/refman/8.4/en/innodb-parameters.html) · [Binary log options](https://dev.mysql.com/doc/refman/8.4/en/replication-options-binary-log.html) · [Persisted system variables](https://dev.mysql.com/doc/refman/8.4/en/persisted-system-variables.html) · [Automatic configuration for a dedicated server](https://dev.mysql.com/doc/refman/8.4/en/innodb-dedicated-server.html) · [Redo log](https://dev.mysql.com/doc/refman/8.4/en/innodb-redo-log.html)

---

## D. Connection Management & Pooling

**Why this matters for MySQL.** A MySQL connection is a thread, not a process, so it is cheaper than in PostgreSQL. But "cheaper" is not free. Every connection holds a thread, a 1 MiB stack, session buffers, a `max_connections` slot and possibly open transactions with locks. Throughput peaks when the number of **actively running** threads (`Threads_running`) is around a small multiple of CPU cores. Past that, context switching and InnoDB latch contention make everything slower. The goal is **many client connections → few busy server threads**.

### D.1 Native connection pooling

| | |
|---|---|
| Supported? | **Partly.** Community has only the **thread cache** (reuses OS threads, not sessions). A real **thread pool** is in **MySQL Enterprise Edition** (`thread_pool` plugin, Native (paid)). **Percona Server** (`thread_handling=pool-of-threads`) and **MariaDB** ship OSS thread pools. |
| How | Thread cache: on disconnect, the thread is parked and reused for the next connection. Thread pool: connections are split into thread groups; each group runs a small number of active statements at once and queues the rest, so CPU stays busy without overload. |
| Config | Thread cache: `thread_cache_size` (auto by default). Enterprise: `plugin-load-add=thread_pool.so`, `thread_pool_size` (thread groups; ⚠️ VERIFY default and whether it is 16), `thread_pool_max_transactions_limit`, `thread_pool_max_active_query_threads`, `thread_pool_stall_limit`. Percona/MariaDB: `thread_handling=pool-of-threads`, `thread_pool_size` (defaults to the number of CPUs). |
| Command | `SHOW GLOBAL STATUS LIKE 'Threads_%';` · Enterprise: `SELECT * FROM performance_schema.tp_thread_group_state;` |

```ini
# MySQL Enterprise Edition thread pool (Native, paid)
[mysqld]
plugin-load-add   = thread_pool.so
thread_pool_size  = 16          # roughly the number of CPU cores; tune with load tests

# Percona Server for MySQL / MariaDB (Native in those forks, OSS)
[mysqld]
thread_handling   = pool-of-threads
thread_pool_size  = 16
```

> A thread pool does **not** remove the need for app-side pools. It protects the server when connection counts are high; it does not cut connection setup cost or the `max_connections` count.

### D.2 External poolers

| | |
|---|---|
| Supported? | Yes. **ProxySQL** (External tool, OSS, GPL v3) is the standard MySQL-aware pooler and router. **Vitess `vttablet`** pools connections inside Vitess. MariaDB **MaxScale** works with MySQL too, but check its Business Source License terms (External tool; BSL 1.1: production-use limits are set per release in its licence file, and each release becomes GPL v2+ on its Change Date, at most 4 years after release). |
| How | ProxySQL speaks the MySQL protocol on port 6033, authenticates clients itself, keeps a pool of backend connections per hostgroup, and with **multiplexing** sends each statement or transaction from any client over any free backend connection. |
| Config | `proxysql.cnf` (read on first boot only) or the admin SQL interface on port 6032 (`LOAD ... TO RUNTIME`, `SAVE ... TO DISK`). |
| Command | `mysql -h127.0.0.1 -P6032 -uadmin -p` → `SELECT * FROM stats_mysql_connection_pool;` |

### D.3 Database proxies (self-hosted and cloud)

| Proxy | Type | Pooling / multiplexing | HA awareness | Notes |
|---|---|---|---|---|
| **ProxySQL** 2.x / 3.x | External tool (OSS) | Yes / yes (rules below) | Async replicas (`mysql_replication_hostgroups`), Group Replication (`mysql_group_replication_hostgroups`), Galera, Aurora (`mysql_aws_aurora_hostgroups`) | Query routing, rewrite, firewall, mirroring, query cache. ProxySQL 3.0.x is the current stable line and adds PostgreSQL support (`pgsql_servers`, admin port 6132); 3.1.x and 4.0.x are still pre-releases (December 2026). |
| **MySQL Router** 8.4 / 9.7 | Native (part of InnoDB Cluster, GPL) | Connection **sharing** + `[connection_pool]` reuse (classic protocol only) | InnoDB Cluster / ClusterSet / ReplicaSet metadata | Read/write split on separate ports (6446 RW, 6447 RO by default after bootstrap; 6448/6449 for X Protocol) or a single port with `access_mode=auto` ⚠️ VERIFY that your Router version supports `access_mode=auto`. |
| **HAProxy** | External tool (OSS) | No (TCP only) | Health checks only | Simple TCP load balancing; no multiplexing |
| **Amazon RDS Proxy** | Managed-service only | Yes / yes (multiplexing with "pinning" rules) | RDS and Aurora failover | Billed per vCPU-hour of the target instances (2 vCPU minimum), or per ACU-hour for Aurora Serverless v2 (8 ACU minimum). Pins sessions on similar conditions to ProxySQL (session variables, temp tables, etc.). |
| **Google Cloud SQL Auth Proxy / connectors** | Managed-service helper | **No pooling** (secure tunnel + IAM auth) | — | Still need an app pool or ProxySQL |
| **Azure Database for MySQL** | Managed | No built-in pooler documented ⚠️ VERIFY | — | Use ProxySQL (Microsoft documents ProxySQL with Flexible Server) |
| **Vitess vtgate / vttablet** | External tool (OSS) | Yes | Vitess-managed | Also does sharding |

### D.4 Connection multiplexing

| | |
|---|---|
| Supported? | Not in the server. **Yes in ProxySQL** (`mysql-multiplexing=true` default), **MySQL Router** (connection sharing, 8.4 docs), **RDS Proxy**. |
| How | Between transactions, a backend connection returns to the pool and another client can use it. |
| What disables it (ProxySQL) | An open transaction (until COMMIT/ROLLBACK); `LOCK TABLES` / `FLUSH TABLES WITH READ LOCK` (until `UNLOCK TABLES`); `GET_LOCK()` (permanently for that session); any query containing `@` user variables (permanently); `SQL_CALC_FOUND_ROWS` (permanently); `CREATE TEMPORARY TABLE` (permanently); text-protocol `PREPARE` (permanently); `SET SQL_LOG_BIN=0` (until reset); several `SET` statements (e.g. `FOREIGN_KEY_CHECKS`, `UNIQUE_CHECKS`, `SQL_SELECT_LIMIT`, `GROUP_CONCAT_MAX_LEN`). |
| What disables it (Router) | Transactions and `LOCK TABLES` (until they end); temporary tables, user variables, prepared statements, `GET_LOCK()`, `SQL_CALC_FOUND_ROWS` (until the client resets or closes the connection). Not supported in `PASSTHROUGH` SSL mode, or with `server_ssl_mode=AS_CLIENT` + `client_ssl_mode=PREFERRED`. |
| Config | ProxySQL: `mysql-multiplexing`, `mysql-connection_delay_multiplex_ms` (0), `mysql-auto_increment_delay_multiplex` (5). Router: `connection_sharing=1`, `connection_sharing_delay` (1 s). |
| Command | ProxySQL: `SELECT hostgroup, srv_host, ConnUsed, ConnFree, Queries FROM stats_mysql_connection_pool;` (high `Queries` per `ConnUsed` = multiplexing works) |

**Practical advice:** avoid `@user_variables`, `SQL_CALC_FOUND_ROWS` (deprecated anyway, use `COUNT(*)`), temporary tables and `GET_LOCK()` in pooled app code. If a framework sets session variables on every connect (e.g. `SET NAMES`, `SET time_zone`), configure them on the server or in ProxySQL (it tracks `SET NAMES` and some variables) so sessions stay shareable.

### D.5 Idle connection management and timeouts

| | |
|---|---|
| Supported? | Yes, natively. |
| How | The server closes connections idle longer than `wait_timeout` (non-interactive) or `interactive_timeout` (CLI). Pools must retire connections **before** that, or apps get "MySQL server has gone away" / "Communications link failure". |
| Config | Server: `wait_timeout=600`, `interactive_timeout=1800` (starting points). ProxySQL: `mysql-wait_timeout` (client idle; 28800000 ms = 8 h), `mysql-max_transaction_time` (14400000 ms = 4 h), `mysql-default_query_timeout` (86400000 ms = 24 h), `mysql-connection_max_age_ms` (0 = never recycle backend connections), `mysql-free_connections_pct` (10 %, idle backends kept). Router: `[connection_pool] idle_timeout` (5 s), `max_idle_server_connections` (0 = pooling off). |
| Command | See the idle-session query below. |

```sql
-- Connections idle more than 10 minutes, oldest first
SELECT id, user, host, db, command, time AS idle_s
FROM information_schema.processlist
WHERE command = 'Sleep' AND time > 600
ORDER BY time DESC;

-- Generate KILL statements for idle sessions of one account (review before running)
SELECT CONCAT('KILL ', id, ';') FROM information_schema.processlist
WHERE command = 'Sleep' AND time > 1800 AND user = '<app_user>';

-- Open transactions that are idle (the dangerous kind: they hold locks and block purge)
SELECT p.id, p.user, p.host, trx.trx_started, TIMESTAMPDIFF(SECOND, trx.trx_started, NOW()) AS trx_age_s, p.command, p.time
FROM information_schema.innodb_trx trx
JOIN information_schema.processlist p ON p.id = trx.trx_mysql_thread_id
WHERE p.command = 'Sleep'
ORDER BY trx.trx_started;
```

> MySQL has no direct equivalent of PostgreSQL's `idle_in_transaction_session_timeout`. An idle-in-transaction session is closed only by `wait_timeout`. Use a short `wait_timeout` for app accounts (set it per session in the pool's init SQL if needed), a ProxySQL `mysql-max_transaction_time`, or a watchdog query like the one above.

### D.6 Connection reuse (driver-level pools)

**Rule for every driver:** pool `maxLifetime` (or equivalent) < server `wait_timeout` minus a margin, and < any proxy or load-balancer idle timeout (e.g. AWS NLB: 350 s by default, configurable 60–6000 s).

| Driver / pool | Key settings (defaults) | MySQL-specific tuning |
|---|---|---|
| **Java – HikariCP + Connector/J** | `maximumPoolSize` (10), `minimumIdle` (= max), `idleTimeout` (600000 ms), `maxLifetime` (1800000 ms), `connectionTimeout` (30000 ms), `keepaliveTime` (120000 ms; minimum 30000 ms) | `cachePrepStmts=true`, `prepStmtCacheSize=250`, `prepStmtCacheSqlLimit=2048`, `useServerPrepStmts=true`, `rewriteBatchedStatements=true` (multi-row INSERTs), `useLocalSessionState=true`, `elideSetAutoCommits=true`, `cacheServerConfiguration=true` |
| **Node – mysql2** | `connectionLimit` (10), `maxIdle` (= connectionLimit), `idleTimeout` (60000 ms), `queueLimit` (0 = unlimited), `waitForConnections` (true), `enableKeepAlive` | Set `queueLimit` to fail fast instead of queueing forever |
| **Python – SQLAlchemy (PyMySQL / mysqlclient / mysql-connector)** | `pool_size` (5), `max_overflow` (10), `pool_timeout` (30 s), `pool_recycle` (-1 = never), `pool_pre_ping` (False) | Set `pool_recycle` < `wait_timeout` and `pool_pre_ping=True` |
| **Go – database/sql + go-sql-driver/mysql** | `SetMaxOpenConns` (0 = unlimited), `SetMaxIdleConns` (2), `SetConnMaxLifetime` (0 = forever), `SetConnMaxIdleTime` (0) | **Always** set MaxOpenConns and ConnMaxLifetime; DSN `interpolateParams=true` avoids server-side prepare round trips (safe only with known charsets) |
| **.NET – MySqlConnector** | `Pooling=true`, `Maximum Pool Size` (100), `Minimum Pool Size` (0), `Connection Lifetime` (0 = unlimited), `Connection Idle Timeout` (180 s) | Set `Connection Lifetime` < `wait_timeout` |

```java
// HikariCP for MySQL (Java)
HikariConfig c = new HikariConfig();
c.setJdbcUrl("jdbc:mysql://<host>:3306/<db>?sslMode=REQUIRED");
c.setUsername("<user>"); c.setPassword("<password>");
c.setMaximumPoolSize(16);          // see sizing rule below
c.setMinimumIdle(4);               // let idle connections shrink
c.setIdleTimeout(300_000);         // 5 min
c.setMaxLifetime(540_000);         // 9 min < wait_timeout (600 s)
c.setConnectionTimeout(5_000);     // fail fast
c.addDataSourceProperty("cachePrepStmts", "true");
c.addDataSourceProperty("prepStmtCacheSize", "250");
c.addDataSourceProperty("prepStmtCacheSqlLimit", "2048");
c.addDataSourceProperty("useServerPrepStmts", "true");
c.addDataSourceProperty("rewriteBatchedStatements", "true");
```

```python
# SQLAlchemy
engine = create_engine(
    "mysql+pymysql://<user>:<password>@<host>:3306/<db>",
    pool_size=8, max_overflow=4, pool_timeout=5,
    pool_recycle=540, pool_pre_ping=True,
)
```

### D.7 Connection limits

| Level | Mechanism | Command |
|---|---|---|
| Server | `max_connections` (+1 for `CONNECTION_ADMIN`), admin port | `SET PERSIST max_connections = 500;` |
| Per account | `MAX_USER_CONNECTIONS`, `MAX_CONNECTIONS_PER_HOUR` | `ALTER USER '<u>'@'<h>' WITH MAX_USER_CONNECTIONS 50;` |
| Global per-account default | `max_user_connections` | `SET PERSIST max_user_connections = 200;` |
| Per database | Not native (no per-schema limit). Use separate accounts per app, or ProxySQL `mysql_users.max_connections`. | — |
| Proxy | ProxySQL `mysql-max_connections` (2048, client side), `mysql_users.max_connections`, `mysql_servers.max_connections` (backend side). Router `max_total_connections` (512) and per-route `max_connections` (512). | See config below |
| OS | `ulimit -n` / systemd `LimitNOFILE`, `net.core.somaxconn` | — |

### D.8 Connection monitoring

```sql
-- Totals and peaks
SHOW GLOBAL STATUS WHERE variable_name IN
 ('Threads_connected','Threads_running','Threads_cached','Threads_created',
  'Max_used_connections','Max_used_connections_time','Aborted_connects','Aborted_clients',
  'Connection_errors_max_connections','Connections');

-- Who is connected, grouped (sys schema)
SELECT user, db, command, state, COUNT(*) AS n, MAX(time) AS max_s
FROM information_schema.processlist GROUP BY user, db, command, state ORDER BY n DESC;

-- Per-account current and total connections (Performance Schema)
SELECT user, host, current_connections, total_connections
FROM performance_schema.accounts ORDER BY current_connections DESC;

-- Rich session view: current statement, latency, open trx, memory
SELECT thd_id, conn_id, user, db, command, state, time, current_statement,
       trx_state, trx_latency, current_memory
FROM sys.session WHERE command <> 'Sleep' ORDER BY time DESC;

-- Sessions waiting on locks
SELECT * FROM sys.innodb_lock_waits\G
```

`Threads_created` divided by `Connections` should be close to 0. If it is high, connection churn is creating threads: use a pool. `Connection_errors_max_connections` > 0 means clients were refused.

### D.9 Sizing rule of thumb (with reasoning)

1. **Active work is bounded by CPU and I/O, not by connection count.** For CPU-bound OLTP on SSD, throughput usually peaks when `Threads_running` is around **2–4 × vCPU**. Beyond that, extra concurrency only adds queueing *inside* MySQL (latch waits), which is worse than queueing in a pool.
2. **Size app pools from that target.** If 20 app instances share a 16-vCPU primary and you want ≤ ~48 concurrently active queries, each instance gets a pool of ~3–5, not the framework default of 10–100. Measure, then adjust.
3. **Set `max_connections` = sum of all pool maxima + replicas + monitoring + admin + ~10 % headroom.** Keep it as low as that sum allows. A huge `max_connections` (e.g. 10,000) does not add capacity; it turns a traffic spike into memory exhaustion and lock pile-ups.
4. **Behind ProxySQL**, the server sees only `mysql_servers.max_connections` per host (e.g. 100–300), while ProxySQL accepts thousands of client connections. That is the main efficiency win: the backend thread count no longer grows with the number of app pods.
5. **Serverless / FaaS clients** (Lambda, Cloud Functions) open a connection per instance: always put RDS Proxy, ProxySQL or Router in front.

### D.10 Full ProxySQL example (read/write split, multiplexing)

```ini
# /etc/proxysql.cnf -- read ONLY on first start (when proxysql.db does not exist)
# or with `proxysql --initial` (wipes runtime config) / `--reload`.
datadir="/var/lib/proxysql"

admin_variables=
{
    admin_credentials="admin:<admin_password>"      # change the default admin:admin
    mysql_ifaces="127.0.0.1:6032"                   # never expose the admin port
}

mysql_variables=
{
    threads=4                                        # ~ number of cores given to ProxySQL; restart to change
    max_connections=8192                             # client-side connections
    interfaces="0.0.0.0:6033"
    server_version="8.4.0"
    multiplexing=true
    free_connections_pct=10
    connection_max_age_ms=500000                     # recycle backends before the server wait_timeout (600 s in C.11)
    max_transaction_time=600000                      # 10 min
    default_query_timeout=300000                     # 5 min
    monitor_username="monitor"
    monitor_password="<monitor_password>"
    monitor_read_only_interval=1500
}

mysql_servers=
(
    { address="10.0.1.10", port=3306, hostgroup=10, max_connections=200, comment="primary" },
    { address="10.0.1.11", port=3306, hostgroup=20, max_connections=200, max_replication_lag=10, comment="replica1" },
    { address="10.0.1.12", port=3306, hostgroup=20, max_connections=200, max_replication_lag=10, comment="replica2" }
)

mysql_replication_hostgroups=
(
    { writer_hostgroup=10, reader_hostgroup=20, check_type="read_only", comment="async cluster" }
)

mysql_users=
(
    { username="app", password="<app_password>", default_hostgroup=10, max_connections=4000, transaction_persistent=1 }
)

mysql_query_rules=
(
    { rule_id=100, active=1, match_digest="^SELECT .* FOR (UPDATE|SHARE)", destination_hostgroup=10, apply=1 },
    { rule_id=200, active=1, match_digest="^SELECT ", destination_hostgroup=20, apply=1 }
)
```

```sql
-- On every MySQL backend: the monitor account
CREATE USER 'monitor'@'10.0.%' IDENTIFIED BY '<monitor_password>';
GRANT USAGE, REPLICATION CLIENT ON *.* TO 'monitor'@'10.0.%';

-- On ProxySQL admin (6032): runtime changes, then persist
UPDATE global_variables SET variable_value='2000' WHERE variable_name='mysql-max_connections';
LOAD MYSQL VARIABLES TO RUNTIME; SAVE MYSQL VARIABLES TO DISK;
LOAD MYSQL SERVERS TO RUNTIME;   SAVE MYSQL SERVERS TO DISK;
LOAD MYSQL QUERY RULES TO RUNTIME; SAVE MYSQL QUERY RULES TO DISK;

-- Health of the pool
SELECT hostgroup, srv_host, status, ConnUsed, ConnFree, ConnOK, ConnERR, Queries, Latency_us
FROM stats_mysql_connection_pool;
-- Top query digests (a free, always-on workload profile)
SELECT hostgroup, digest_text, count_star, sum_time/1000 AS total_ms
FROM stats_mysql_query_digest ORDER BY sum_time DESC LIMIT 20;
```

> Read/write split by regex sends a `SELECT` to a replica, which may be behind. Use `max_replication_lag`, keep transactions on the writer (`transaction_persistent=1`), and route read-your-own-write paths to the writer explicitly. Also check that your ProxySQL version supports the authentication plugin your accounts use (`caching_sha2_password` support arrived in ProxySQL 2.6.0).

### D.11 MySQL Router connection sharing example

```ini
# mysqlrouter.conf (after `mysqlrouter --bootstrap <user>@<primary>:3306 --directory /opt/router`)
[DEFAULT]
max_total_connections = 4096

[connection_pool]
max_idle_server_connections = 64     # default 0 = pooling off
idle_timeout = 5                     # seconds (default 5)

[routing:bootstrap_rw]
bind_address = 0.0.0.0
bind_port = 6446
destinations = metadata-cache://<cluster_name>/?role=PRIMARY
routing_strategy = first-available
protocol = classic
connection_sharing = 1               # default 0
connection_sharing_delay = 1         # seconds idle before a server connection is shared

[routing:bootstrap_ro]
bind_address = 0.0.0.0
bind_port = 6447
destinations = metadata-cache://<cluster_name>/?role=SECONDARY
routing_strategy = round-robin-with-fallback
protocol = classic
connection_sharing = 1
```

Connection sharing is documented for MySQL Router 8.4 and 9.x (classic protocol only; for example bootstrap with `--conf-set-option=routing:bootstrap_rw.connection_sharing=1`). ⚠️ VERIFY which release first added it (8.0.29 is often quoted).

**Official docs:** [Connection interfaces / thread handling](https://dev.mysql.com/doc/refman/8.4/en/connection-interfaces.html) · [MySQL Enterprise Thread Pool](https://dev.mysql.com/doc/refman/8.4/en/thread-pool.html) · [ProxySQL MySQL variables](https://proxysql.com/documentation/global-variables/mysql-variables/) · [ProxySQL multiplexing](https://proxysql.com/documentation/multiplexing/) · [MySQL Router connection sharing](https://dev.mysql.com/doc/mysql-router/8.4/en/mysql-router-general-features-connection-sharing.html) · [MySQL Router configuration options](https://dev.mysql.com/doc/mysql-router/8.4/en/mysql-router-conf-options.html) · [Amazon RDS Proxy](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.html) · [HikariCP](https://github.com/brettwooldridge/HikariCP) · [Percona Server thread pool](https://docs.percona.com/percona-server/8.4/threadpool.html)

---

## E. Caching & Resource Optimization

### E.1 InnoDB buffer pool (the main cache)

| Aspect | Detail |
|---|---|
| How it works | Caches 16 KiB data and index pages. LRU with a young/old split (midpoint insertion) so scans do not flush hot pages. Writes modify pages in memory, and they are flushed later. |
| Native / external | Native |
| Config | `innodb_buffer_pool_size`, `_instances`, `_chunk_size`, `innodb_old_blocks_pct`, `innodb_old_blocks_time` |
| Enable / disable | Always on. Resize online: `SET PERSIST innodb_buffer_pool_size = <bytes>;` |
| Invalidation | LRU eviction; pages of dropped tables freed |
| TTL | None |
| Memory cost | The whole configured size, plus some extra memory for control structures (measure it in `performance_schema.memory_summary_global_by_event_name`) |
| Hit ratio | `1 − Innodb_buffer_pool_reads / Innodb_buffer_pool_read_requests` (reads = from disk). Healthy OLTP: > 99 %. Better signal: disk reads per second and `Innodb_buffer_pool_wait_free` (should be 0). |
| When to use / not | Always the first lever. Do not grow it past the working set: extra RAM buys nothing (see H). |

```sql
SELECT
  (SELECT variable_value FROM performance_schema.global_status WHERE variable_name='Innodb_buffer_pool_read_requests') AS logical_reads,
  (SELECT variable_value FROM performance_schema.global_status WHERE variable_name='Innodb_buffer_pool_reads')         AS disk_reads,
  (SELECT variable_value FROM performance_schema.global_status WHERE variable_name='Innodb_buffer_pool_pages_free')    AS free_pages,
  (SELECT variable_value FROM performance_schema.global_status WHERE variable_name='Innodb_buffer_pool_wait_free')     AS wait_free;

-- Which tables occupy the buffer pool (expensive on large pools: run off-peak)
SELECT object_schema, object_name, allocated, data, pages
FROM sys.innodb_buffer_stats_by_table ORDER BY pages DESC LIMIT 20;
```

### E.2 Buffer pool dump / load (warm restarts)

| Aspect | Detail |
|---|---|
| How it works | At shutdown, InnoDB writes the IDs of the hottest pages (`innodb_buffer_pool_dump_pct`, 25 %) to `ib_buffer_pool`. At startup, it reads those pages back in the background. |
| Native / external | Native, ON by default |
| Config / commands | `innodb_buffer_pool_dump_at_shutdown=ON`, `innodb_buffer_pool_load_at_startup=ON`; on demand: `SET GLOBAL innodb_buffer_pool_dump_now=ON;` / `SET GLOBAL innodb_buffer_pool_load_now=ON;` |
| Monitor | `SHOW STATUS LIKE 'Innodb_buffer_pool_load_status';` |
| When to use | Always. Dump on a schedule on replicas too, so a promoted replica warms up quickly. |

### E.3 OS page cache

With `innodb_flush_method=O_DIRECT` (8.4 default on Linux), InnoDB data files bypass the page cache, so RAM is not spent caching pages twice. **Binlogs, relay logs, the slow log and dump files still go through the page cache.** Leave RAM for them (a few GiB on busy primaries). This is one reason not to give 90 % of RAM to the buffer pool.

### E.4 Adaptive hash index (AHI)

| Aspect | Detail |
|---|---|
| How it works | Builds in-memory hash entries for hot B-tree search prefixes, so a lookup skips the tree descent. |
| Native | Native; **OFF by default in 8.4** (ON in 8.0) |
| Config | `innodb_adaptive_hash_index` (dynamic), `innodb_adaptive_hash_index_parts` (restart) |
| Memory | Taken from the buffer pool |
| Monitor | `SHOW ENGINE INNODB STATUS` → "INSERT BUFFER AND ADAPTIVE HASH INDEX" (hash searches/s vs non-hash searches/s) |
| When to use / not | Try ON for read-mostly equality lookups with a stable working set. Leave OFF for mixed or write-heavy loads, frequent `DROP TABLE`/`TRUNCATE`, or heavy `LIKE '%x%'` scans. |

### E.5 Change buffer

Buffers changes to non-unique secondary index pages that are not in memory, merging them later. **Default `none` in 8.4** (was `all`). It helps mainly on HDD-backed hosts with large secondary indexes that do not fit in memory. On SSD, keep it off. Config: `innodb_change_buffering`, `innodb_change_buffer_max_size` (% of buffer pool).

### E.6 Query cache: removed

The MySQL query cache was **deprecated in 5.7.20 and removed in 8.0.3**. Its global mutex made it a bottleneck, and any write to a table invalidated every cached result for that table. `query_cache_*` variables do not exist in 8.0+. MariaDB and Percona Server 5.7 still have one (MariaDB: off by default). Alternatives below.

### E.7 ProxySQL query cache

| Aspect | Detail |
|---|---|
| How it works | Caches result sets for queries matching a `mysql_query_rules` row with `cache_ttl` (ms). |
| Native / external | External tool (OSS) |
| Config | `mysql-query_cache_size_MB` (256 MiB default), per rule `cache_ttl` |
| Invalidation | **TTL only.** Writes do not invalidate it, so results can be stale for up to the TTL. |
| Monitor | `SELECT * FROM stats_mysql_global WHERE variable_name LIKE 'Query_Cache%';` |
| When to use / not | Hot, slow-changing reads (catalogue pages, config tables) where staleness for N seconds is acceptable. Not for anything read-after-write. |

```sql
-- ProxySQL admin: cache this digest for 5 seconds
INSERT INTO mysql_query_rules (rule_id, active, digest, cache_ttl, apply)
VALUES (50, 1, '<digest_hex>', 5000, 1);
LOAD MYSQL QUERY RULES TO RUNTIME; SAVE MYSQL QUERY RULES TO DISK;
```

### E.8 Prepared statements and the (absent) plan cache

- MySQL **does not cache execution plans** across executions or sessions. Server-side prepared statements (`PREPARE` or the binary protocol) save parsing and network bytes, but are re-optimised each time and live only in the session.
- Each prepared statement uses server memory, and `max_prepared_stmt_count` caps the total. Leaks show up as `Prepared_stmt_count` growing.
- Client-side: Connector/J `cachePrepStmts` caches statement handles per connection, which saves round trips.
- Monitor: `SELECT * FROM performance_schema.prepared_statements_instances ORDER BY count_execute DESC LIMIT 20;`

### E.9 Table open cache and table definition cache

Open tables are kept in `table_open_cache` so each query does not reopen files. Monitor `Opened_tables` (rate) and `Table_open_cache_misses` / `Table_open_cache_hits`. Raise the cache if the miss rate is steadily above a few per second on a stable workload. Memory cost is small, but each entry uses a file descriptor.

### E.10 Internal temporary tables (TempTable)

GROUP BY, DISTINCT, UNION, derived tables and window functions may materialise in memory (TempTable engine, `temptable_max_ram` pool, per-table cap `tmp_table_size`) and spill to InnoDB on-disk temp tables. Monitor `Created_tmp_tables` vs `Created_tmp_disk_tables`, and `memory/temptable/%` in `sys.memory_global_by_current_bytes`. Fix with indexes that remove the temp table (`EXPLAIN` shows "Using temporary") before adding RAM.

### E.11 Materialized views: not native

MySQL has **no materialized views**. Equivalents:
- **Summary tables** refreshed by a scheduler (cron/Airflow or `CREATE EVENT`), with `INSERT ... ON DUPLICATE KEY UPDATE` for incremental refresh.
- **Generated columns** (`STORED` or `VIRTUAL`) plus indexes, for derived values.
- **MySQL HeatWave** (Managed-service only) for analytics on live data.
- Push analytics to a warehouse via CDC (see [01-commands.md](01-commands.md) section 8).

### E.12 External caches

| Cache | Type | Use | Invalidation |
|---|---|---|---|
| Redis / Valkey / Memcached | External tool (OSS) | Cache-aside for hot objects, sessions, counters | App-driven (delete on write) or TTL. CDC-driven invalidation (Debezium → consumer deletes keys) removes stale-read windows. |
| Amazon ElastiCache / Memorystore / Azure Cache for Redis | Managed-service only | Same, managed | Same |
| CDN / HTTP cache | External | Public, cacheable API responses | Cache headers |

Rule: cache in front of MySQL when the same rows are read far more often than they change, *after* indexing is right. A cache hides bad queries rather than fixing them.

**Official docs:** [Buffer pool](https://dev.mysql.com/doc/refman/8.4/en/innodb-buffer-pool.html) · [Configuring buffer pool size / online resize](https://dev.mysql.com/doc/refman/8.4/en/innodb-buffer-pool-resize.html) · [Saving and restoring buffer pool state](https://dev.mysql.com/doc/refman/8.4/en/innodb-preload-buffer-pool.html) · [Adaptive hash index](https://dev.mysql.com/doc/refman/8.4/en/innodb-adaptive-hash.html) · [Internal temporary tables](https://dev.mysql.com/doc/refman/8.4/en/internal-temporary-tables.html) · [ProxySQL query cache](https://proxysql.com/documentation/query-cache/)

---

## F. Performance Tuning

### F.1 Workflow: find what to fix first

1. **Rank statements by total time**, not by single slowest run. A 2 ms query run 5 million times a day costs more than one 30 s report.
2. `EXPLAIN` / `EXPLAIN ANALYZE` the top few.
3. Fix with an index or a query rewrite; re-measure.
4. Only then touch server settings.

```sql
-- Top 15 statement digests by total latency (Performance Schema, always on)
SELECT schema_name, LEFT(digest_text, 120) AS query, count_star AS calls,
       ROUND(sum_timer_wait/1e12, 1)                AS total_s,
       ROUND(avg_timer_wait/1e9, 2)                 AS avg_ms,
       sum_rows_examined, sum_rows_sent,
       ROUND(sum_rows_examined / NULLIF(sum_rows_sent,0)) AS examined_per_sent,
       sum_no_index_used, sum_created_tmp_disk_tables, sum_sort_merge_passes
FROM performance_schema.events_statements_summary_by_digest
ORDER BY sum_timer_wait DESC LIMIT 15;

-- sys shortcuts
SELECT * FROM sys.statement_analysis LIMIT 15;                         -- formatted version of the above
SELECT * FROM sys.statements_with_full_table_scans LIMIT 15;
SELECT * FROM sys.statements_with_temp_tables LIMIT 15;
SELECT * FROM sys.statements_with_runtimes_in_95th_percentile LIMIT 15;
```

A high `examined_per_sent` (e.g. > 100) usually means a missing or wrong index.

### F.2 Index types and when each fits

| Index type | Syntax | Use when | Avoid / notes |
|---|---|---|---|
| Clustered (PRIMARY KEY) | `PRIMARY KEY (id)` | Always define one. Prefer short, monotonically increasing keys (`BIGINT AUTO_INCREMENT`, or time-ordered UUIDs stored as `BINARY(16)` with `UUID_TO_BIN(uuid, 1)`). | Random UUIDv4 as `CHAR(36)` PK: page splits, bigger secondaries, poor buffer pool locality |
| Secondary B-tree | `CREATE INDEX ix ON t (a)` | Filters, joins, sorting | Each one adds write cost and buffer pool use |
| Composite | `(a, b, c)` | Leftmost-prefix rule: serves `a`, `a,b`, `a,b,c`. Put equality columns first, then the range or sort column. | Columns after the first range condition cannot be used for seeking |
| Covering | Composite including all selected columns | `EXPLAIN` shows `Using index`: no clustered-index lookup | Wide indexes cost RAM |
| Prefix | `(name(20))` | Long strings where the first N chars are selective | Cannot cover; not usable for `ORDER BY` fully |
| Unique | `UNIQUE (email)` | Constraint plus lookup | Unique checks cannot use the change buffer |
| Descending | `(created_at DESC)` (8.0+) | Mixed-direction `ORDER BY a ASC, b DESC` | — |
| Functional | `((LOWER(email)))`, `((CAST(j->>'$.sku' AS CHAR(32))))` (8.0.13+) | Filtering on an expression or a JSON path | The query must use the same expression |
| Multi-valued | `((CAST(tags->'$' AS UNSIGNED ARRAY)))` (8.0.17+) | `MEMBER OF`, `JSON_CONTAINS`, `JSON_OVERLAPS` on JSON arrays | Only for those predicates |
| Invisible | `ALTER TABLE t ALTER INDEX ix INVISIBLE` (8.0+) | Test dropping an index safely: the optimizer ignores it, but it is still maintained | Remember to drop it afterwards |
| FULLTEXT | `FULLTEXT (title, body)`, `WITH PARSER ngram` for CJK | `MATCH ... AGAINST` word search | Not a search engine (no relevance tuning like Elasticsearch); large rebuild costs |
| SPATIAL | `SPATIAL (geom)` with an SRID | R-tree for `ST_Contains`, `ST_Within` | Column must be `NOT NULL` with an SRID |
| HASH | `USING HASH` | `MEMORY` engine only | InnoDB silently builds a B-tree instead |
| Histograms (not an index) | `ANALYZE TABLE t UPDATE HISTOGRAM ON col WITH 64 BUCKETS` | Skewed non-indexed columns used in filters and joins: better row estimates without index write cost | Not kept current unless rebuilt (8.4 adds an `AUTO UPDATE` option) |

### F.3 Reading execution plans

```sql
EXPLAIN FORMAT=TREE  SELECT ...;   -- plan as an iterator tree (8.0.16+)
EXPLAIN ANALYZE      SELECT ...;   -- runs the query; real times and row counts (8.0.18+)
EXPLAIN FORMAT=JSON  SELECT ...;   -- costs, used key parts
-- Why did the optimizer choose this? (session-level, verbose)
SET optimizer_trace = 'enabled=on';
SELECT ...;
SELECT trace FROM information_schema.optimizer_trace\G
SET optimizer_trace = 'enabled=off';
```

**Annotated example.** The tables and the numbers below are illustrative, but the output format is the 8.x `EXPLAIN ANALYZE` format.

```sql
EXPLAIN ANALYZE
SELECT o.order_id, o.total, c.name
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
WHERE o.status = 'PAID' AND o.created_at >= '2026-11-01'
ORDER BY o.created_at DESC LIMIT 20;
```

```text
-> Limit: 20 row(s)  (cost=4512 rows=20) (actual time=210..210 rows=20 loops=1)
    -> Nested loop inner join  (cost=4512 rows=11210) (actual time=210..210 rows=20 loops=1)
        -> Sort: o.created_at DESC  (cost=1150 rows=11210) (actual time=209..209 rows=20 loops=1)      <-- (3)
            -> Filter: (o.status = 'PAID' and o.created_at >= '2026-11-01')  (cost=1150 rows=11210)
                                                    (actual time=0.1..180 rows=98310 loops=1)          <-- (2)
                -> Table scan on o  (cost=1150 rows=1.1e6) (actual time=0.08..150 rows=1.1e6 loops=1)  <-- (1)
        -> Single-row index lookup on c using PRIMARY (customer_id=o.customer_id)
                                                    (cost=0.25 rows=1) (actual time=0.004..0.004 rows=1 loops=20)
```

1. **Table scan on o**: 1.1 million rows read to return 20. There is no usable index on `(status, created_at)`.
2. **Filter estimate is off by ~9×** (`rows=11210` estimated vs `rows=98310` actual): statistics or a histogram on `status` would help, but the index is the real fix.
3. **Sort** of ~98k rows to keep 20 ("Using filesort" in classic `EXPLAIN`).
4. The join to `customers` is fine: a primary-key lookup, 20 loops.

Fix: `CREATE INDEX ix_orders_status_created ON orders (status, created_at);` The new plan becomes an *index range scan* read in reverse order (no sort) that stops after 20 rows. Expect microseconds-to-milliseconds instead of ~200 ms.

**Classic `EXPLAIN` columns worth knowing:** `type` (best to worst: `system`/`const` → `eq_ref` → `ref` → `range` → `index` → `ALL`), `key`, `key_len` (how many index bytes, so how many columns, are used), `rows` × `filtered` (estimated rows passed on), and `Extra`: `Using index` (covering, good), `Using index condition` (index condition pushdown), `Using where`, `Using temporary`, `Using filesort`, `Using join buffer (hash join)`.

### F.4 Slow query analysis

```ini
[mysqld]
slow_query_log      = ON
slow_query_log_file = /var/log/mysql/slow.log
long_query_time     = 0.5
log_slow_extra      = ON
log_slow_admin_statements = ON
```

```bash
# Aggregate the slow log (Percona Toolkit, External OSS)
pt-query-digest /var/log/mysql/slow.log > /tmp/slow-report.txt
# Bundled, simpler summariser
mysqldumpslow -s t -t 20 /var/log/mysql/slow.log
```

On managed services, export the slow log to the provider's log service (CloudWatch Logs, Azure Monitor, Cloud Logging) and use their query insights tools.

### F.5 Partitioning

- Types: `RANGE`, `LIST`, `HASH`, `KEY`, `RANGE COLUMNS`, `LIST COLUMNS`, plus subpartitioning. Native for InnoDB (8.0+; the generic partition handler was removed).
- **Rules:** every unique key (including the primary key) must contain all partitioning columns. Partitioned InnoDB tables **cannot have foreign keys**. Up to 8192 partitions per table. Index prefixes are not allowed in partition keys (8.4).
- **Main benefit is lifecycle, not speed.** Dropping a month with `ALTER TABLE ... DROP PARTITION` is instant compared with a huge `DELETE` that bloats undo and lags replicas. Queries gain only when the WHERE clause allows **pruning**.
- Too many partitions slow down opening tables and some DDL. Monthly or weekly for time series is typical.

```sql
CREATE TABLE events (
  id BIGINT NOT NULL AUTO_INCREMENT,
  created_at DATETIME NOT NULL,
  payload JSON,
  PRIMARY KEY (id, created_at)
) PARTITION BY RANGE COLUMNS (created_at) (
  PARTITION p2026_11 VALUES LESS THAN ('2026-12-01'),
  PARTITION p2026_12 VALUES LESS THAN ('2027-01-01'),
  PARTITION pmax     VALUES LESS THAN (MAXVALUE)
);
-- Monthly rotation
ALTER TABLE events REORGANIZE PARTITION pmax INTO (
  PARTITION p2027_01 VALUES LESS THAN ('2027-02-01'),
  PARTITION pmax     VALUES LESS THAN (MAXVALUE));
ALTER TABLE events DROP PARTITION p2026_11;          -- instant purge
-- Check pruning
EXPLAIN SELECT * FROM events WHERE created_at >= '2026-12-05';   -- "partitions" column
```

### F.6 Sharding and parallelism

- No native sharding (see A.12). Use **Vitess** or app-level routing when one primary cannot take the write load even after vertical scaling and query fixes.
- A single query runs on one thread. Parallel work exists only for: parallel index builds (`innodb_ddl_threads`), parallel clustered-index reads (`innodb_parallel_read_threads`), the multi-threaded replica applier, the Clone plugin, and MySQL Shell's parallel dump/load (`util.dumpInstance`, `util.loadDump`, `util.importTable`).
- For analytics on MySQL data, use HeatWave (managed) or replicate to a columnar store (ClickHouse, a warehouse) via CDC.

### F.7 Batching and bulk loads (fastest paths)

| Technique | How | Notes |
|---|---|---|
| Multi-row `INSERT` | `INSERT INTO t VALUES (...),(...),...` 500–5,000 rows per statement | Connector/J: `rewriteBatchedStatements=true` does this for you |
| Transactions of reasonable size | Commit every 1k–50k rows | Huge transactions: binlog cache spills, replica lag, Group Replication rejects transactions above `group_replication_transaction_size_limit` |
| `LOAD DATA [LOCAL] INFILE` | See [01-commands.md](01-commands.md) section 7 | Usually much faster than single-row INSERTs; measure the gain on your own data |
| MySQL Shell parallel import | `util.importTable('/data/orders.csv', {schema:'app', table:'orders', threads:8, dialect:'csv-unix'})` | Splits the file into chunks loaded in parallel |
| Load in PK order, add secondary indexes afterwards | `ALTER TABLE t ADD INDEX ...` after the load (uses sorted index builds, `innodb_ddl_threads`) | Much less random I/O |
| Session relaxations | `SET unique_checks=0, foreign_key_checks=0;` | Only for trusted, pre-validated data |
| Disable redo logging (initial load only, 8.0.21+) | `ALTER INSTANCE DISABLE INNODB REDO_LOG;` ... `ALTER INSTANCE ENABLE INNODB REDO_LOG;` | See danger note |

> ⚠️ Danger: `ALTER INSTANCE DISABLE INNODB REDO_LOG` makes the **whole instance** non-crash-safe until you re-enable it. A crash during that window can leave the data directory unusable, and you must re-initialise and reload. Use it only for loading a brand-new instance that you can rebuild, never on a server holding live data or with replicas attached.

**Bulk UPDATE / DELETE:** do it in chunks by primary key range so each transaction is short and replicas keep up:

```sql
-- Repeat until 0 rows affected (driven by a script); sleep between chunks if replicas lag
DELETE FROM audit_log WHERE created_at < '2026-01-01' ORDER BY id LIMIT 5000;
```

Or use `pt-archiver` (Percona Toolkit), which also copies rows to an archive table or file.

### F.8 Cleanup: purge, rebuilds, no VACUUM

- InnoDB has no VACUUM. **Purge** threads remove old row versions once no read view needs them. Watch the **history list length** (`trx_rseg_history_len` in `information_schema.innodb_metrics`, or `SHOW ENGINE INNODB STATUS`). A steadily climbing HLL means a long-running transaction or snapshot (often an idle open transaction, a long `mysqldump --single-transaction`, or a BI query).
- `OPTIMIZE TABLE t` on InnoDB = `ALTER TABLE t FORCE` (an online rebuild). It reclaims space after big deletes. Use it only when `DATA_FREE` is a large share of the table, and preferably with `pt-online-schema-change` or `gh-ost` on very large tables.

```sql
SELECT table_schema, table_name,
       ROUND(data_length/1024/1024) AS data_mb, ROUND(data_free/1024/1024) AS free_mb
FROM information_schema.tables
WHERE engine='InnoDB' AND data_free > 1024*1024*1024
ORDER BY data_free DESC;
```

### F.9 Statistics

- Persistent stats (`innodb_stats_persistent=ON`) are recalculated automatically after about 10 % of rows change. Run `ANALYZE TABLE t;` after bulk loads.
- Raise sampling on big or skewed tables: `ALTER TABLE t STATS_SAMPLE_PAGES = 256;`
- Histograms for skewed, unindexed filter columns (F.2). List them: `SELECT * FROM information_schema.column_statistics;`

### F.10 Locking and deadlock prevention

| Practice | Why |
|---|---|
| Keep transactions short; never wait for user input or HTTP calls inside one | Locks and undo pin resources |
| Index the columns in `UPDATE`/`DELETE ... WHERE` and foreign keys | InnoDB locks **every row it scans**, not just the rows it changes. Without an index that can be the whole table. |
| Access rows in a consistent order (e.g. by PK) | Prevents lock-order deadlocks |
| Consider `READ COMMITTED` | Fewer gap locks, fewer deadlocks on inserts into ranges |
| Queues: `SELECT ... FOR UPDATE SKIP LOCKED` (8.0+) | Workers do not block each other |
| `NOWAIT` for fail-fast locking (8.0+) | No lock-wait pile-ups |
| Set `lock_wait_timeout` low in sessions running DDL | A blocked `ALTER` holding a pending metadata lock blocks **every** later query on that table |
| Retry on errors 1213 (deadlock) and 1205 (lock wait timeout) | Deadlocks are normal under concurrency; the app must retry |

```sql
-- Who blocks whom (row locks)
SELECT * FROM sys.innodb_lock_waits\G
-- Raw lock data
SELECT * FROM performance_schema.data_lock_waits;
-- Metadata lock waits (e.g. an ALTER stuck behind an open transaction)
SELECT * FROM sys.schema_table_lock_waits\G
-- Last deadlock
SHOW ENGINE INNODB STATUS\G      -- section "LATEST DETECTED DEADLOCK"
```

### F.11 Online schema changes

| Method | Use |
|---|---|
| `ALGORITHM=INSTANT` | Add a column (any position since 8.0.29), drop a column (8.0.29+), rename a column, change defaults, extend some `ENUM`/`SET` values. Metadata only; seconds. Only a limited number of instant row versions are allowed before a rebuild is needed (64). |
| `ALGORITHM=INPLACE, LOCK=NONE` | Add/drop secondary indexes, many other changes. Concurrent DML allowed; I/O-heavy; replicas apply it **single-threaded after it finishes on the source**, which causes lag. |
| `ALGORITHM=COPY` | Changing a column type, character set, etc. Blocks writes. |
| `gh-ost` (External OSS, GitHub) | Triggerless, binlog-based online migration with throttling on replica lag. Needs row-based binlog. |
| `pt-online-schema-change` (External OSS, Percona) | Trigger-based online migration with throttling |

```sql
ALTER TABLE orders ADD COLUMN channel VARCHAR(16) NULL, ALGORITHM=INSTANT;   -- fails fast if not instant-capable
ALTER TABLE orders ADD INDEX ix_status_created (status, created_at), ALGORITHM=INPLACE, LOCK=NONE;
```

### F.12 Read/write path tuning summary

- **Writes:** right-size the redo log; leave `innodb_io_capacity` at what the disk can sustain; group commit; batch commits; keep the primary key monotonic; drop unused indexes; parallel replica applier with `WRITESET` dependency tracking (always used in 8.4 when replicas are multi-threaded).
- **Reads:** buffer pool ≥ working set; covering indexes; avoid `SELECT *` on wide rows; keyset pagination (`WHERE id > ? ORDER BY id LIMIT n`) instead of large `OFFSET`; replicas for read scale.
- **Storage layout:** smallest correct data types (`INT` vs `BIGINT`, `DATETIME` vs strings), `utf8mb4` everywhere, JSON only for genuinely schemaless parts, compression for cold tables (H.7).

**Official docs:** [Optimization](https://dev.mysql.com/doc/refman/8.4/en/optimization.html) · [EXPLAIN](https://dev.mysql.com/doc/refman/8.4/en/explain.html) · [Optimizer hints](https://dev.mysql.com/doc/refman/8.4/en/optimizer-hints.html) · [Histograms](https://dev.mysql.com/doc/refman/8.4/en/optimizer-statistics.html) · [Partitioning](https://dev.mysql.com/doc/refman/8.4/en/partitioning.html) · [Online DDL](https://dev.mysql.com/doc/refman/8.4/en/innodb-online-ddl-operations.html) · [InnoDB locking](https://dev.mysql.com/doc/refman/8.4/en/innodb-locking.html) · [Disabling redo logging](https://dev.mysql.com/doc/refman/8.4/en/innodb-redo-log.html#innodb-disable-redo-logging) · [sys schema](https://dev.mysql.com/doc/refman/8.4/en/sys-schema.html)

---

## G. Scalability & High Availability

### G.1 Options at a glance

| Capability | Mechanism | Label |
|---|---|---|
| Vertical scaling | Bigger VM/instance; online buffer pool resize | built-in |
| Read scaling | Async replicas + read routing (ProxySQL, Router RO port, app) | built-in (replication) + requires external infra (routing) or Native Router |
| Write scaling | Single primary per dataset. Scale writes by sharding (Vitess, app) or by reducing write amplification. Group Replication multi-primary does **not** add write capacity (every member applies every write). | requires external infra |
| Semi-synchronous replication | `rpl_semi_sync_source` / `_replica` plugins | built-in |
| Group Replication / InnoDB Cluster | Paxos group (≤ 9 members), automatic primary election, Router for routing | built-in (MySQL Shell + Router are free, GPL) |
| InnoDB ClusterSet | Primary cluster + async replica clusters in other regions; controlled switchover/failover via Shell | built-in |
| InnoDB ReplicaSet | Async replication managed by Shell; **manual** failover | built-in |
| Automatic failover for plain async | Orchestrator (Percona fork; the original openark repo was archived in 2025), MHA (unmaintained) | requires external infra |
| Galera synchronous multi-master | Percona XtraDB Cluster, MariaDB Galera | External (OSS forks), not MySQL |
| Managed HA | RDS Multi-AZ (instance or cluster), Aurora (6 copies across 3 AZs, fast failover), Azure Flexible Server zone-redundant HA, Cloud SQL regional HA, HeatWave HA | paid / managed only |
| Multi-region | ClusterSet, cross-region async replicas, Aurora Global Database, Cloud SQL cross-region replicas, Azure geo-replication | built-in / managed |
| Backup / PITR | Physical (XtraBackup, MySQL Enterprise Backup, Clone, snapshots) or logical (MySQL Shell, mysqldump, mydumper) + binlogs | built-in (binlog, Clone, Shell) · External OSS (XtraBackup) · paid (MEB) |

### G.2 Async replica with GTIDs (built-in)

```sql
-- On the source
CREATE USER 'repl'@'10.0.%' IDENTIFIED BY '<password>' REQUIRE SSL;
GRANT REPLICATION SLAVE ON *.* TO 'repl'@'10.0.%';   -- privilege name is still REPLICATION SLAVE

-- On the replica (after restoring a backup or cloning)
CHANGE REPLICATION SOURCE TO
  SOURCE_HOST = '<source_host>', SOURCE_PORT = 3306,
  SOURCE_USER = 'repl', SOURCE_PASSWORD = '<password>',
  SOURCE_AUTO_POSITION = 1, SOURCE_SSL = 1;
START REPLICA;
SHOW REPLICA STATUS\G     -- Replica_IO_Running, Replica_SQL_Running = Yes; Seconds_Behind_Source
SET PERSIST super_read_only = ON;   -- stop accidental writes on replicas
```

`CHANGE MASTER TO`, `START SLAVE`, `SHOW SLAVE STATUS` and the `MASTER_*` options were **removed in 8.4**. Use the `SOURCE`/`REPLICA` forms. The replication account uses `caching_sha2_password`, so use TLS (`SOURCE_SSL=1`) or `GET_SOURCE_PUBLIC_KEY=1`.

### G.3 Semi-synchronous replication

```sql
-- Source
INSTALL PLUGIN rpl_semi_sync_source SONAME 'semisync_source.so';
SET PERSIST rpl_semi_sync_source_enabled = ON;
SET PERSIST rpl_semi_sync_source_timeout = 1000;          -- ms before falling back to async
SET PERSIST rpl_semi_sync_source_wait_for_replica_count = 1;
-- Replica
INSTALL PLUGIN rpl_semi_sync_replica SONAME 'semisync_replica.so';
SET PERSIST rpl_semi_sync_replica_enabled = ON;
STOP REPLICA IO_THREAD; START REPLICA IO_THREAD;
-- Check: is it actually semi-sync right now?
SHOW STATUS LIKE 'Rpl_semi_sync_source_status';
```

`rpl_semi_sync_source_wait_point=AFTER_SYNC` (the default, "lossless") waits for the replica ACK before the commit becomes visible to other sessions. If the timeout fires, replication silently degrades to async. Alert on `Rpl_semi_sync_source_status = OFF`.

### G.4 InnoDB Cluster (Group Replication + Shell + Router)

```js
// mysqlsh --uri clusteradmin@node1:3306   (JavaScript mode)
dba.configureInstance('clusteradmin@node1:3306');      // repeat for node2, node3
var cluster = dba.createCluster('prod');
cluster.addInstance('clusteradmin@node2:3306', {recoveryMethod: 'clone'});
cluster.addInstance('clusteradmin@node3:3306', {recoveryMethod: 'clone'});
cluster.status();
// Multi-region: create a ClusterSet and a replica cluster in the DR region
var cs = cluster.createClusterSet('global');
cs.createReplicaCluster('clusteradmin@dr-node1:3306', 'dr', {recoveryMethod: 'clone'});
cs.status({extended: 1});
```

```bash
# Router on each app host (or as a sidecar)
mysqlrouter --bootstrap clusteradmin@node1:3306 --directory /opt/router --user=mysqlrouter
/opt/router/start.sh
```

Group Replication requirements and limits: InnoDB tables with a primary key, GTIDs on, odd member count (3 or 5) for majority, low-latency links (same region, multiple AZs). Large transactions slow down the whole group. Flow control throttles fast members when others fall behind.

### G.5 Backup, restore and PITR

| Tool | Type | Label | Speed / notes |
|---|---|---|---|
| MySQL Shell `util.dumpInstance` / `dumpSchemas` / `loadDump` | Logical, parallel, zstd-compressed, chunked | Native (MySQL Shell, GPL) | Much faster than mysqldump; can dump to OCI Object Storage or S3-compatible storage (`s3BucketName`, `s3Profile`, `s3Region`, `s3EndpointOverride`, …) |
| `mysqldump --single-transaction` | Logical, single-threaded | Native | Fine for smaller databases; time a dump and a restore on your own hardware to see where it becomes too slow. `mysqlpump` was **removed in 8.4**. |
| mydumper / myloader | Logical, parallel | External tool (OSS) | Popular alternative |
| Percona XtraBackup 8.4 | Physical, hot, incremental | External tool (OSS) | Version must match the server major (8.0 ↔ XB 8.0, 8.4 ↔ XB 8.4). For 9.7 use XtraBackup 9.7 (9.7.2 releases are published). |
| MySQL Enterprise Backup | Physical, hot, incremental, encrypted | Native (paid) | Enterprise subscription |
| Clone plugin | Physical copy over the network to a new instance | Native (8.0.17+) | Great for provisioning replicas; not a backup catalogue |
| Storage / cloud snapshots | Block-level | Managed / infra | Crash-consistent; combine with binlogs for PITR |

**PITR recipe (self-managed):** restore the latest full backup, then replay binlogs up to just before the incident.

```bash
# 1. Find the bad event (e.g. an accidental DROP)
mysqlbinlog --base64-output=DECODE-ROWS -vv /var/lib/mysql/binlog.000412 | grep -n -i "DROP TABLE" | head
# 2. Replay from the backup's binlog position up to just before it
mysqlbinlog --start-position=<pos_from_backup> --stop-datetime="2026-12-01 10:59:00" \
  /var/lib/mysql/binlog.000410 /var/lib/mysql/binlog.000411 /var/lib/mysql/binlog.000412 \
  | mysql -u root -p
# With GTIDs you can exclude the bad transaction instead:
#   mysqlbinlog --exclude-gtids='<uuid>:<n>' ...
```

Managed services: PITR is built in (RDS/Aurora up to 35 days retention, Azure 1–35 days with a default of 7, Cloud SQL configurable ⚠️ VERIFY Cloud SQL's retention limits).

### G.6 Typical RPO / RTO per pattern

These are **achievable ranges in well-run setups**, not guarantees. They depend on network latency, transaction size, detection time and the runbook.

| Pattern | Typical RPO | Typical RTO | Notes |
|---|---|---|---|
| Nightly logical dump only | Up to 24 h | Hours (reload time grows with data size) | Dev/small only |
| Physical backup + binlog archiving (PITR) | Seconds to minutes (last archived binlog) | 30 min to several hours (restore + replay) | Baseline for every production system |
| Async replica + manual failover | Seconds (replication lag at failure time) | 5–30 min (human) | Lost transactions possible |
| Async replica + Orchestrator | Seconds | ~10–60 s | Lost transactions possible; fencing matters |
| Semi-sync (AFTER_SYNC) + automated failover | ~0 while semi-sync is active | ~10–60 s | Degrades to async on timeout |
| InnoDB Cluster (Group Replication, single primary) | 0 for committed transactions (majority certified) | Seconds (election) + Router reconnect | Same-region, low-latency links |
| InnoDB ClusterSet (cross-region) | Seconds (async between clusters) | Minutes (Shell-driven failover) | Region loss |
| RDS Multi-AZ instance | ~0 (synchronous storage replication) | ~1–2 min ⚠️ VERIFY | Managed |
| Aurora MySQL (in-region) | ~0 | Typically < 60 s, often < 30 s | Managed |
| Aurora Global Database / cross-region replicas | Typically under 1 s lag | Minutes | Managed |

### G.7 Load balancing and multi-region notes

- Writes always go to one primary per dataset. Route by port (Router RW/RO), by rule (ProxySQL), or by DNS endpoint (managed services: writer and reader endpoints).
- Cross-region **synchronous** writes (Group Replication across regions) add the inter-region round trip to every commit. Prefer ClusterSet or async replicas for DR regions.
- Cross-region replicas cost **egress bandwidth**. Enable `binlog_transaction_compression` to cut it (H.8).

**Official docs:** [Replication](https://dev.mysql.com/doc/refman/8.4/en/replication.html) · [Semisynchronous replication](https://dev.mysql.com/doc/refman/8.4/en/replication-semisync.html) · [Group Replication](https://dev.mysql.com/doc/refman/8.4/en/group-replication.html) · [MySQL Shell AdminAPI (InnoDB Cluster, ClusterSet, ReplicaSet)](https://dev.mysql.com/doc/mysql-shell/8.4/en/mysql-innodb-cluster.html) · [Backup and recovery](https://dev.mysql.com/doc/refman/8.4/en/backup-and-recovery.html) · [Point-in-time recovery](https://dev.mysql.com/doc/refman/8.4/en/point-in-time-recovery.html) · [Clone plugin](https://dev.mysql.com/doc/refman/8.4/en/clone-plugin.html) · [Percona XtraBackup](https://docs.percona.com/percona-xtrabackup/8.4/)

---

## H. Resource Utilization & Cost Optimization

All thresholds below are **investigation triggers**, not verdicts. Look at at least 2–4 weeks of data that includes month-end and peak events before resizing.

### H.1 Detecting over-provisioned resources

| Resource | Signal | Query / metric | Investigate when |
|---|---|---|---|
| Buffer pool too big | Many free pages long after warm-up; pool far larger than data + indexes | `Innodb_buffer_pool_pages_free / Innodb_buffer_pool_pages_total`; compare with total InnoDB size (query below) | > 25–30 % free after days of uptime, or pool > 1.5 × (data + index) |
| CPU too big | Low utilisation, few running threads | Host/cloud CPU p95; `Threads_running` sampled every 10 s | CPU p95 < 20–30 % and `Threads_running` p99 < vCPU / 4 |
| `max_connections` too high | Peak far below limit | `Max_used_connections` vs `max_connections` | Peak < 25 % of limit (lower the limit; it also lowers memory risk) |
| Provisioned IOPS too high | Disk barely used | Cloud volume IOPS metrics; `Innodb_data_reads`/`Innodb_data_writes` rates | p95 IOPS < 30 % of provisioned |
| Idle replicas | Replica gets almost no reads | `Com_select` rate on the replica; ProxySQL `stats_mysql_connection_pool.Queries` per host | < a few queries/s outside backups |
| Idle databases / schemas | No reads or writes for weeks | `sys.schema_table_statistics` (rows fetched/changed since restart) | Zero activity for 30+ days |
| Unused indexes | Never read, still written | `sys.schema_unused_indexes` (since last restart) | Uptime covers all business cycles |
| Oversized storage | Allocated disk far above used | `df -h`, cloud storage metrics; table sizes | < 40 % used and growth is flat |
| Non-prod running 24×7 | Dev/test instances idle nights and weekends | Connection counts by hour | Idle > 50 % of hours |

```sql
-- Total InnoDB data + index size vs buffer pool size
SELECT ROUND(SUM(data_length + index_length)/1024/1024/1024, 1) AS innodb_gb,
       ROUND(@@innodb_buffer_pool_size/1024/1024/1024, 1)       AS buffer_pool_gb
FROM information_schema.tables WHERE engine = 'InnoDB';

-- Free page ratio
SELECT ROUND(100 * f.v / t.v, 1) AS pct_free FROM
 (SELECT variable_value v FROM performance_schema.global_status WHERE variable_name='Innodb_buffer_pool_pages_free') f,
 (SELECT variable_value v FROM performance_schema.global_status WHERE variable_name='Innodb_buffer_pool_pages_total') t;

-- Peak connections and when it happened
SHOW GLOBAL STATUS WHERE variable_name IN ('Max_used_connections','Max_used_connections_time');
```

### H.2 Detecting under-provisioned resources

| Resource | Signal | Query / metric | Investigate when |
|---|---|---|---|
| Buffer pool too small | Disk reads high; waits for free pages | `Innodb_buffer_pool_reads` rate; `Innodb_buffer_pool_wait_free` | `wait_free` > 0 and rising; disk reads/s rising with stable traffic |
| CPU saturated | Run queue, high `Threads_running` | Host CPU; `Threads_running` | CPU > 80 % sustained, `Threads_running` > 2–4 × vCPU |
| Redo too small | Checkpoint age near capacity, sync flushing | `SELECT * FROM performance_schema.innodb_redo_log_files;`, `Innodb_redo_log_*` status; `Innodb_log_waits` | Write stalls every few minutes; `Innodb_log_waits` > 0 |
| Disk too slow | High latency, pending I/O | `iostat -x` await; `Innodb_data_pending_reads/writes`; `sys.io_global_by_wait_by_latency` | Read latency > ~5 ms on SSD; pending I/O non-zero for long |
| Temp space / memory | Temp tables spill to disk | `Created_tmp_disk_tables / Created_tmp_tables` | > 10 % with query fixes exhausted |
| Connections | Refusals | `Connection_errors_max_connections`, `Aborted_connects` | Any non-zero growth |
| Replica too small | Growing lag | `SHOW REPLICA STATUS` `Seconds_Behind_Source`; `performance_schema.replication_applier_status_by_worker` | Lag grows during normal load |
| Swap / OOM | Host swapping or OOM kills | `vmstat`, `dmesg`, `sys.memory_global_total` | Any swap-in activity under load |

### H.3 Right-sizing procedure

1. **Fix the workload first:** top digests (F.1), missing indexes, unused indexes, chatty ORMs. This often frees more capacity than any resize.
2. **Measure the working set:** buffer pool reads/s versus pool size. Shrink the pool online in steps (e.g. −10 % per day) while watching `Innodb_buffer_pool_reads` and p95 latency. Stop when disk reads start to climb.
3. **Measure concurrency:** `Threads_running` p99 and CPU p95. Choose vCPU ≈ peak busy threads / 2–4, with headroom for failover traffic (a primary must absorb a lost replica's reads, or a cluster member must absorb a lost peer's load).
4. **Measure I/O:** set provisioned IOPS/throughput to observed p99 + 30–50 % headroom; align `innodb_io_capacity`.
5. **Resize memory first, then CPU.** The buffer pool resizes online. Changing instance class needs a restart or failover. On managed services, do it during a window, or via a replica/blue-green switchover.
6. **Re-check after one full business cycle.** Record the decision and the metrics used.

### H.4 Idle detection and auto-suspend / scale-to-zero

| Platform | Mechanism | Label | Notes |
|---|---|---|---|
| Self-managed MySQL | None built in | — | Stop dev/test VMs with a scheduler. In Kubernetes, scale dev StatefulSets to 0 off-hours. |
| Amazon RDS for MySQL | Stop instance | Managed-service only | Restarts automatically after 7 days. Storage is still billed while stopped. |
| Aurora MySQL Serverless v2 | Minimum capacity **0 ACU** = auto-pause after an idle period (`SecondsUntilAutoPause`) | Managed-service only | Needs Aurora MySQL **3.08.0+**. The first connection after a pause waits about 15 s for resume, so set client connect timeouts above that. The idle interval is 300 s (default and minimum) up to 86,400 s. Without auto-pause the minimum is 0.5 ACU. |
| Aurora provisioned cluster | Stop cluster | Managed-service only | Can stay stopped for up to 7 days, then Aurora starts it automatically (same as RDS) |
| Azure Database for MySQL – Flexible Server | Stop server | Managed-service only | Restarts automatically after 30 days. Storage still billed. |
| Google Cloud SQL | Activation policy `NEVER` (stop) | Managed-service only | `gcloud sql instances patch <inst> --activation-policy=NEVER`. Storage and IPs still billed. |
| OCI MySQL HeatWave | Stop DB system; stop/attach HeatWave cluster | Managed-service only | ⚠️ VERIFY billing while stopped |

```bash
aws rds stop-db-instance --db-instance-identifier <id>
aws rds modify-db-cluster --db-cluster-identifier <id> \
  --serverless-v2-scaling-configuration MinCapacity=0,MaxCapacity=8,SecondsUntilAutoPause=600
az mysql flexible-server stop --resource-group <rg> --name <server>
gcloud sql instances patch <instance> --activation-policy=NEVER
```

### H.5 Autoscaling options and their limits

| Option | What scales | Limits |
|---|---|---|
| Aurora Serverless v2 | Compute (ACUs) up and down in fine steps, including to 0 (3.08+) | Max ACU per instance; buffer pool shrinks when scaling down, so warm cache is lost ⚠️ VERIFY current max ACU |
| Aurora Replica auto scaling | Number of Aurora readers (Application Auto Scaling on CPU or connections) | Up to 15 replicas per cluster ⚠️ VERIFY |
| RDS storage autoscaling | Disk grows when nearly full | **Never shrinks** |
| Azure Flexible Server | Storage auto-grow; IOPS autoscale | Compute changes need a restart |
| Cloud SQL | Automatic storage increase | Never shrinks; compute changes restart the instance |
| Self-managed | Online buffer pool resize; add replicas with Clone | Compute needs a VM resize/failover |

### H.6 Workload isolation

- **Separate replicas for analytics, ETL and backups.** Route them with ProxySQL hostgroups or a dedicated reader endpoint, so reporting never competes with OLTP for the primary's buffer pool.
- **Resource groups (Native, 8.0+)** pin threads to vCPUs and lower their priority:

```sql
CREATE RESOURCE GROUP batch TYPE = USER VCPU = 12-15 THREAD_PRIORITY = 10;  -- priority 0 (normal) .. 19 (lowest) for USER groups
SET RESOURCE GROUP batch FOR <thread_id>;            -- move an existing thread
SELECT /*+ RESOURCE_GROUP(batch) */ COUNT(*) FROM orders WHERE created_at >= '2026-01-01';
SELECT * FROM information_schema.resource_groups;
```

On Linux, `THREAD_PRIORITY` needs `CAP_SYS_NICE` for `mysqld` (otherwise it is ignored with a warning). Resource groups are unavailable when the Enterprise thread pool plugin is installed.
- **Per-account limits:** `MAX_USER_CONNECTIONS`, `MAX_QUERIES_PER_HOUR` (C.15).
- **Thread pool priority queues** (Enterprise / Percona) favour statements in open transactions.

### H.7 Query cost controls

| Control | Scope | Example |
|---|---|---|
| `max_execution_time` | Read-only SELECTs, global/session (ms) | `SET PERSIST max_execution_time = 60000;` |
| `MAX_EXECUTION_TIME` hint | One SELECT | `SELECT /*+ MAX_EXECUTION_TIME(5000) */ ...` |
| `connection_memory_limit`, `global_connection_memory_limit` | Memory per session / total | C.1 |
| `max_join_size`, `sql_select_limit` | Rows examined / returned per session | `SET SESSION max_join_size = 100000000;` |
| ProxySQL query rules | Timeout, block, or rewrite by digest | `UPDATE mysql_query_rules SET timeout=10000 WHERE rule_id=200;` or `error_msg='blocked'` |
| ProxySQL `mysql-default_query_timeout` | All queries via the proxy | 86400000 ms default |
| `KILL QUERY <id>` / watchdog | Emergency | `pt-kill --busy-time 120 --match-command Query --kill-query` (External OSS) |

### H.8 Storage lifecycle and compression

| Area | Lever | Trade-off |
|---|---|---|
| Binary logs | `binlog_expire_logs_seconds` (default 30 days) → match PITR + CDC needs (often 3–7 days); archive older binlogs to object storage | Shorter PITR window. **Check CDC consumers' lag first.** |
| Binlog size | `binlog_transaction_compression=ON` (zstd, `binlog_transaction_compression_level_zstd` default 3) | CPU on the source. Saves disk, replication bandwidth and egress. |
| Old rows | Partition by time and `DROP PARTITION`; or `pt-archiver` to an archive table / object storage | Partition rules (F.5) |
| Cold tables | `ROW_FORMAT=COMPRESSED KEY_BLOCK_SIZE=8` (zlib, works everywhere) | CPU, and compressed + uncompressed pages both live in the buffer pool |
| Cold tables (alternative) | Transparent page compression: `CREATE TABLE ... COMPRESSION='zstd'` is **not** supported; use `COMPRESSION='zlib'` or `'lz4'` | Needs sparse-file and hole-punching support (e.g. ext4, XFS); fragmentation; check `FILE_SIZE` vs `ALLOCATED_SIZE` in `information_schema.innodb_tablespaces` |
| Backups | MySQL Shell dumps use zstd (level 1) by default; XtraBackup `--compress=zstd` | CPU at backup time |
| Temp space | Cap `ibtmp1` (C.5); undo truncation (on by default) | Queries can fail at the cap |
| Logs | Keep `general_log` OFF; rotate slow/error logs (`logrotate` + `FLUSH SLOW LOGS`) | — |
| Managed storage | RDS/Cloud SQL storage cannot shrink: to reclaim, migrate to a new instance via dump/restore or blue/green | Effort |
| Data types | `utf8mb4` is needed for correctness, but avoid `TEXT`/`JSON` where a typed column fits; avoid `CHAR(36)` UUIDs | Schema changes |

### H.9 Network and egress cost notes

- Cross-AZ and cross-region traffic is usually billed by the cloud provider (replication, backups to another region, clients in another AZ) Check current rates on your provider's pricing page.
- Compress replication (`binlog_transaction_compression`) and client traffic where clients pull big result sets (`protocol_compression_algorithms`, client `--compression-algorithms=zstd`, 8.0.18+).
- Keep app servers in the same AZ as the primary they mostly talk to, and readers next to their replicas.
- Aurora bills storage I/O per request on the "Standard" configuration, and not on "I/O-Optimized" (which has higher instance and storage prices; AWS suggests it when I/O is 25 % or more of your Aurora spend). Pick based on measured I/O share of the bill.

### H.10 Waste Hunt checklist

- [ ] **Unused indexes** (each costs writes, RAM and disk). Uptime must cover all business cycles:
  `SELECT * FROM sys.schema_unused_indexes WHERE object_schema NOT IN ('mysql','sys','performance_schema');`
- [ ] **Redundant / duplicate indexes:**
  `SELECT table_schema, table_name, redundant_index_name, dominant_index_name, sql_drop_index FROM sys.schema_redundant_indexes;`
  (or `pt-duplicate-key-checker`). Make an index `INVISIBLE` for a week before dropping it.
- [ ] **Buffer pool larger than data:** H.1 query. Shrink online if free pages stay > 25–30 %.
- [ ] **`max_connections` far above peak:** `SHOW GLOBAL STATUS LIKE 'Max_used_connections%';`
- [ ] **Idle connections holding threads:** `SELECT user, COUNT(*) FROM information_schema.processlist WHERE command='Sleep' AND time > 600 GROUP BY user;`
- [ ] **Idle open transactions** blocking purge: D.5 query; plus `SELECT count FROM information_schema.innodb_metrics WHERE name='trx_rseg_history_len';`
- [ ] **Binlog retention longer than needed:** `SELECT @@binlog_expire_logs_seconds/86400 AS days; SHOW BINARY LOGS;`
- [ ] **Biggest tables and free space inside them:** `SELECT table_schema, table_name, ROUND((data_length+index_length)/1024/1024/1024,2) gb, ROUND(data_free/1024/1024/1024,2) free_gb FROM information_schema.tables ORDER BY gb DESC LIMIT 20;`
- [ ] **Tables with no primary key** (bad for replication and InnoDB): `SELECT t.table_schema, t.table_name FROM information_schema.tables t LEFT JOIN information_schema.table_constraints c ON c.table_schema=t.table_schema AND c.table_name=t.table_name AND c.constraint_type='PRIMARY KEY' WHERE t.table_type='BASE TABLE' AND c.constraint_name IS NULL AND t.table_schema NOT IN ('mysql','sys','performance_schema','information_schema');`
- [ ] **Tables nobody reads or writes:** `SELECT table_schema, table_name, rows_fetched, rows_inserted, rows_updated, rows_deleted FROM sys.schema_table_statistics WHERE rows_fetched=0 AND rows_inserted=0 AND rows_updated=0 AND rows_deleted=0;`
- [ ] **Full-scan queries burning CPU:** `SELECT * FROM sys.statements_with_full_table_scans ORDER BY total_latency DESC LIMIT 10;`
- [ ] **Temp tables spilling to disk:** `SELECT * FROM sys.statements_with_temp_tables ORDER BY disk_tmp_tables DESC LIMIT 10;`
- [ ] **Replicas nobody uses:** per-replica `SHOW GLOBAL STATUS LIKE 'Com_select';` sampled over a day, or ProxySQL `stats_mysql_connection_pool`.
- [ ] **Forgotten events and the general log:** `SELECT event_schema, event_name, status, interval_value, interval_field FROM information_schema.events; SELECT @@general_log;`
- [ ] **Non-prod instances running 24×7:** cloud inventory, then schedule stop/start or Aurora auto-pause (H.4).
- [ ] **Over-provisioned IOPS:** cloud volume metrics vs provisioned; adjust `innodb_io_capacity` together.

**Official docs:** [sys schema views](https://dev.mysql.com/doc/refman/8.4/en/sys-schema-views.html) · [Resource groups](https://dev.mysql.com/doc/refman/8.4/en/resource-groups.html) · [InnoDB table compression](https://dev.mysql.com/doc/refman/8.4/en/innodb-table-compression.html) · [InnoDB page compression](https://dev.mysql.com/doc/refman/8.4/en/innodb-page-compression.html) · [Binary log transaction compression](https://dev.mysql.com/doc/refman/8.4/en/binary-log-transaction-compression.html) · [Aurora Serverless v2 auto-pause](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2-auto-pause.html) · [Stopping an RDS instance](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_StopInstance.html) · [Azure Flexible Server stop/start](https://learn.microsoft.com/azure/mysql/flexible-server/how-to-stop-start-server-portal) · [Cloud SQL start/stop](https://cloud.google.com/sql/docs/mysql/start-stop-restart-instance)

---

## I. Security & Access Management

### I.1 Authentication methods

| Method | Label | Notes |
|---|---|---|
| `caching_sha2_password` | Native (default since 8.0) | SHA-256 with a server-side cache. Needs TLS or RSA key exchange for the first login. |
| `sha256_password` | Native, **deprecated** (8.0.16) | Use `caching_sha2_password` |
| `mysql_native_password` | Native, **disabled by default in 8.4**, **removed in 9.0** | Enable temporarily with `mysql_native_password=ON` in 8.4 while migrating old clients |
| `auth_socket` | Native | Unix socket peer-credential login for local OS users |
| LDAP (simple / SASL), Kerberos, Windows (AD), PAM, WebAuthn (FIDO2) | Native (paid / license) — MySQL Enterprise | Percona Server offers PAM and simple/SASL LDAP plugins (OSS) |
| OpenID Connect | Native (paid), Enterprise only: server plugin `authentication_openid_connect`, client plugin `authentication_openid_connect_client` ⚠️ VERIFY the first release that ships it | — |
| Multifactor authentication (up to 3 factors) | Native (8.0.27+) | `authentication_policy`; factors may be Enterprise plugins |
| Cloud IAM authentication | Managed-service only | RDS/Aurora IAM auth tokens, Cloud SQL IAM database auth, Azure Microsoft Entra ID auth |

### I.2 Authorization (RBAC)

- **Privileges:** static (`SELECT`, `INSERT`, `PROCESS`, `REPLICATION SLAVE`, `FILE`, `SUPER`...) and dynamic (`BACKUP_ADMIN`, `CONNECTION_ADMIN`, `SYSTEM_VARIABLES_ADMIN`, `REPLICATION_APPLIER`...). `SUPER` is deprecated; grant the specific dynamic privilege instead.
- **Roles** (8.0+): `CREATE ROLE`, `GRANT role TO user`, `SET DEFAULT ROLE`. `mandatory_roles`, `activate_all_roles_on_login`.
- **Partial revokes** (`partial_revokes=ON`): grant on `*.*` but revoke on one schema.
- **Column-level privileges:** `GRANT SELECT (id, name) ON app.customers TO ...` (Native).
- **Row-level security:** **not native.** Use views with `SQL SECURITY DEFINER` that filter on `CURRENT_USER()` or a mapping table, and grant access to the view only. Or enforce it in the application.

**Least-privilege example:**

```sql
CREATE ROLE 'app_rw', 'app_ro', 'etl_cdc';
GRANT SELECT, INSERT, UPDATE, DELETE ON app.* TO 'app_rw';
GRANT SELECT ON app.* TO 'app_ro';
GRANT SELECT, RELOAD, SHOW DATABASES, REPLICATION SLAVE, REPLICATION CLIENT ON *.* TO 'etl_cdc';  -- Debezium-style CDC

CREATE USER 'orders_svc'@'10.0.%' IDENTIFIED WITH caching_sha2_password BY '<password>'
  REQUIRE SSL
  WITH MAX_USER_CONNECTIONS 50
  PASSWORD EXPIRE INTERVAL 180 DAY
  FAILED_LOGIN_ATTEMPTS 5 PASSWORD_LOCK_TIME 1;
GRANT 'app_rw' TO 'orders_svc'@'10.0.%';
SET DEFAULT ROLE 'app_rw' TO 'orders_svc'@'10.0.%';

-- Audit who holds powerful privileges
SELECT grantee, privilege_type FROM information_schema.user_privileges
WHERE privilege_type IN ('SUPER','FILE','PROCESS','SHUTDOWN','CREATE USER','GRANT OPTION');
SELECT * FROM mysql.global_grants WHERE priv IN ('SYSTEM_VARIABLES_ADMIN','CONNECTION_ADMIN','BACKUP_ADMIN');
```

### I.3 Encryption in transit (TLS)

MySQL generates self-signed certificates at initialisation if none exist (auto-generation). Replace them with CA-signed certificates in production.

```ini
[mysqld]
require_secure_transport = ON
tls_version              = TLSv1.2,TLSv1.3
ssl_ca                   = /etc/mysql/tls/ca.pem
ssl_cert                 = /etc/mysql/tls/server-cert.pem
ssl_key                  = /etc/mysql/tls/server-key.pem
# Optional: separate TLS settings for the admin interface (admin_ssl_*, admin_tls_version)
```

```sql
ALTER INSTANCE RELOAD TLS;                 -- rotate certificates without a restart
SHOW STATUS LIKE 'Ssl_cipher';             -- this session's cipher
SELECT * FROM performance_schema.tls_channel_status;
```

```bash
mysql --ssl-mode=VERIFY_IDENTITY --ssl-ca=/etc/mysql/tls/ca.pem -h <host> -u <user> -p
```

In 8.4, `--ssl` / `have_ssl` were removed, and ciphers without perfect forward secrecy and AEAD are rejected.

### I.4 Encryption at rest

| Feature | Label | Config |
|---|---|---|
| InnoDB tablespace encryption (file-per-table, general, system, `mysql`) | Native | `CREATE TABLE ... ENCRYPTION='Y'`; `default_table_encryption=ON` |
| Redo / undo log encryption | Native | `innodb_redo_log_encrypt=ON`, `innodb_undo_log_encrypt=ON` |
| Binary / relay log encryption | Native (8.0.14+) | `binlog_encryption=ON` |
| Keyring: `component_keyring_file` | Native (Community) | Key in a local file: protects against stolen disks/backups, not against host compromise |
| Keyring: encrypted file, KMIP (Oracle Key Vault and others), AWS KMS, HashiCorp Vault, OCI Vault | Native (paid / license) — Enterprise | 8.4 components: `component_keyring_file` (Community and Enterprise), `component_keyring_encrypted_file` and `component_keyring_oci` (Enterprise). KMIP (`keyring_okv`), AWS (`keyring_aws`) and HashiCorp (`keyring_hashicorp`) are still plugins (Enterprise). ⚠️ VERIFY in the 8.4 release notes exactly which old keyring *plugins* were removed. |
| Percona keyring components (Vault, KMIP) | External/fork (OSS) | Percona Server only |
| Managed services | Managed-service only | Storage encryption with KMS on RDS/Aurora, Azure, Cloud SQL (usually on by default) |

### I.5 Secret management

- **Never** put passwords in `my.cnf` readable by others, or in `MYSQL_PWD`. Use `mysql_config_editor` login paths for CLI tools.
- **HashiCorp Vault database secrets engine** (MySQL plugin) issues short-lived users per app instance (External tool).
- **AWS Secrets Manager / Azure Key Vault / GCP Secret Manager** with rotation for managed instances; or IAM auth (I.1) to avoid static passwords.
- Use **dual passwords** (`ALTER USER ... IDENTIFIED BY '<new>' RETAIN CURRENT PASSWORD`, 8.0.14+) for zero-downtime rotation, then `DISCARD OLD PASSWORD`.

### I.6 Network restrictions

- `bind_address` to private interfaces; host-restricted accounts (`'user'@'10.0.%'`); `skip_name_resolve=ON`.
- Firewall / security groups allowing 3306 (and 33060 only if X Protocol is used) from app subnets only. Keep the admin port and ProxySQL 6032 private.
- Private endpoints for managed services: AWS PrivateLink / VPC-only RDS, Azure Private Link / VNet integration, GCP Private Service Connect / private IP.
- **MySQL Enterprise Firewall** (Native (paid)): SQL allowlists per account. ProxySQL query rules can block patterns (External OSS).
- Brute force: `FAILED_LOGIN_ATTEMPTS` / `PASSWORD_LOCK_TIME` per account (8.0.19+), and the connection-control plugin/component that adds delays after failed logins (Native: in 8.4 the `CONNECTION_CONTROL` and `CONNECTION_CONTROL_FAILED_LOGIN_ATTEMPTS` plugins; 9.2.0 added `component_connection_control` to replace them).

### I.7 Audit logging

| Option | Label | Notes |
|---|---|---|
| MySQL Enterprise Audit (`audit_log`, JSON filters) | Native (paid / license) | Rule-based filtering per user/event |
| Percona Audit Log Filter component | External/fork (OSS), Percona Server only | Similar filter model |
| RDS/Aurora: MariaDB Audit Plugin option group (RDS MySQL); Aurora advanced auditing | Managed-service only | RDS MySQL supports the MariaDB Audit Plugin on 5.7, 8.0, 8.4 and 9.7 |
| Azure Flexible Server: `audit_log_enabled` server parameter | Managed-service only | |
| Cloud SQL: `cloudsql_mysql_audit` flag + rules | Managed-service only | |
| General log | Native | ⚠️ Not an audit log: huge overhead, logs statements with literal values (including secrets). Avoid in prod. |

### I.8 Data masking

- **MySQL Enterprise Data Masking** functions/components (Native (paid)). MySQL 9.7 Enterprise adds query-time **Dynamic Data Masking** policies, e.g. `CREATE MASKING POLICY p(col) CASE WHEN CURRENT_ROLE_IN('admin') THEN col ELSE sha2(col,256) END`, attached with the column attribute `MASKING POLICY p`. MySQL Shell before 9.7.0 cannot load dumps that contain them.
- Percona Server data masking component (OSS fork).
- Community alternative: views exposing `CONCAT(LEFT(email,2),'***')` and similar, granting access to the view only.

### I.9 Backup encryption

- MySQL Enterprise Backup `--encrypt` (Native (paid)).
- Percona XtraBackup `--encrypt=AES256 --encrypt-key-file=<file>` (External OSS).
- Logical dumps: pipe through `age`/`gpg`, or write to an encrypted bucket with SSE-KMS. The MySQL Shell dump docs list no built-in encryption option, so use storage-side encryption or encrypt the files yourself.
- Tables encrypted with InnoDB TDE stay encrypted in physical backups, so **back up the keyring too**, separately from the data.

### I.10 Hardening checklist (quick)

`require_secure_transport=ON` · `local_infile=OFF` · `secure_file_priv` set to a dedicated directory · no `'%'` root (`CREATE USER 'root'@'localhost'` only) · `validate_password` component installed (`INSTALL COMPONENT 'file://component_validate_password';`) · no `SUPER`/`FILE`/`PROCESS` on app accounts · `mysql_native_password` disabled · X Plugin off if unused (`mysqlx=OFF`) · TLS on replication channels.

> ⚠️ Danger: `--skip-grant-tables` (used for root-password recovery) disables **all** authentication and privilege checks. MySQL also turns on `skip_networking` with it so only local connections work, but any local user or process gets full access. Use it only briefly in a maintenance window, then restart normally.

> ⚠️ Danger: ProxySQL ships with admin credentials `admin:admin`, and its admin interface (port 6032) can change routing and read stored backend passwords. Change `admin_credentials` and bind the admin interface to localhost or a private management network before first start.

> ⚠️ Danger: `innodb_doublewrite=OFF` on storage without atomic 16 KiB page writes means a power loss during a page write can leave a torn page that crash recovery cannot repair.

**Official docs:** [Security](https://dev.mysql.com/doc/refman/8.4/en/security.html) · [Authentication plugins](https://dev.mysql.com/doc/refman/8.4/en/authentication-plugins.html) · [Roles](https://dev.mysql.com/doc/refman/8.4/en/roles.html) · [Encrypted connections](https://dev.mysql.com/doc/refman/8.4/en/encrypted-connections.html) · [InnoDB data-at-rest encryption](https://dev.mysql.com/doc/refman/8.4/en/innodb-data-encryption.html) · [Keyring](https://dev.mysql.com/doc/refman/8.4/en/keyring.html) · [MySQL Enterprise Audit](https://dev.mysql.com/doc/refman/8.4/en/audit-log.html) · [Password management](https://dev.mysql.com/doc/refman/8.4/en/password-management.html)

---

## J. Monitoring & Observability

### J.1 Where the data lives

| Source | What it gives | Notes |
|---|---|---|
| `SHOW GLOBAL STATUS` / `performance_schema.global_status` | Counters (cumulative since start) and gauges | Take deltas over time |
| `performance_schema` | Statement digests, waits, stages, locks (`data_locks`), memory, threads, replication, TLS | ON by default; the most important source |
| `sys` schema | Human-readable views over Performance Schema and I_S | e.g. `sys.statement_analysis`, `sys.session`, `sys.innodb_lock_waits`, `sys.memory_global_by_current_bytes` |
| `information_schema` | Metadata, `innodb_trx`, `innodb_metrics`, `processlist` | `information_schema.processlist` is deprecated in favour of `performance_schema.processlist` ⚠️ VERIFY current status |
| `SHOW ENGINE INNODB STATUS\G` | Semaphores, last deadlock, buffer pool, log/checkpoint, row operations | Text snapshot |
| `SHOW REPLICA STATUS\G`, `performance_schema.replication_*` | Replication state, lag, applier errors | Group Replication: `replication_group_members`, `replication_group_member_stats` |
| Error log, slow log | Events, crashes, slow statements | Error log is also queryable: `performance_schema.error_log` (8.0.22+) |

### J.2 Key metrics and what "bad" looks like

| Metric | Source | Bad looks like (investigation trigger) |
|---|---|---|
| Threads running | `Threads_running` | Sustained > 2–4 × vCPU |
| Connections used | `Threads_connected` / `max_connections` | > 80 %; any `Connection_errors_max_connections` |
| Thread creation | `Threads_created` rate | Steadily climbing (connection churn, no pool) |
| QPS / TPS | `Questions`, `Com_commit` + `Com_rollback` deltas | Sudden drops (stalls) or unexpected spikes |
| Statement latency p95/p99 | Performance Schema digests (`quantile_95`, `quantile_99`) | Rising with flat traffic |
| Buffer pool disk reads | `Innodb_buffer_pool_reads` rate | Rising with flat traffic; `Innodb_buffer_pool_wait_free` > 0 |
| Redo / checkpoint | `Innodb_redo_log_*`, `SHOW ENGINE INNODB STATUS` LOG section | Checkpoint age approaching capacity; `Innodb_log_waits` > 0 |
| History list length | `innodb_metrics` `trx_rseg_history_len` | Climbing for hours (long transactions) |
| Row lock waits | `Innodb_row_lock_waits`, `Innodb_row_lock_time_avg` | Rising; deadlocks in error log |
| Temp tables on disk | `Created_tmp_disk_tables` / `Created_tmp_tables` | > 10 % |
| Full scans | `Select_scan`, `Handler_read_rnd_next` rates | High relative to QPS |
| Replication lag | `Seconds_Behind_Source`, or better, heartbeat table (pt-heartbeat) / `replication_applier_status_by_worker` timestamps | Above your RPO budget; growing |
| Replication threads | `Replica_IO_Running`, `Replica_SQL_Running` | Either "No" |
| Group Replication | `replication_group_members.MEMBER_STATE`, `COUNT_TRANSACTIONS_IN_QUEUE` | Not `ONLINE`; queue growing (flow control) |
| Aborted clients/connects | `Aborted_clients`, `Aborted_connects` | Growing: auth failures, timeouts, network problems |
| Disk | Free space, latency | < 20 % free; binlog disk growth |
| Memory | `sys.memory_global_total`, RSS, swap | RSS near limit; any swapping |

### J.3 Integrations

| Tool | Label | Notes |
|---|---|---|
| **Prometheus `mysqld_exporter`** (prometheus/mysqld_exporter) | External tool (OSS) | Listens on 9104 in its examples. Default collectors: `global_status`, `global_variables`, `slave_status`. Enable more with flags such as `--collect.info_schema.innodb_metrics`, `--collect.perf_schema.eventsstatements`, `--collect.info_schema.processlist`, `--collect.engine_innodb_status`. Credentials via `--config.my-cnf`. Sample alerts and dashboards: the `mysqld-mixin` directory in the repo. |
| **Grafana** | External tool | No dashboard is published by Oracle. Use `mysqld-mixin` dashboards, or the Percona dashboards (Grafana.com ID 7362 "MySQL Overview", from the PMM project; check its last-updated date before adopting it). |
| **Percona Monitoring and Management (PMM)** | External tool (OSS) | Query analytics (from slow log or Performance Schema), dashboards, advisors |
| **OpenTelemetry Collector `mysqlreceiver`** | External tool (OSS, collector-contrib) | Metrics into any OTel backend |
| **Datadog** (MySQL integration + Database Monitoring) | External tool (commercial) | Query samples, explain plans |
| **New Relic** (MySQL on-host integration) | External tool (commercial) | — |
| **MySQL Enterprise Monitor** | Native (paid) | ⚠️ VERIFY current support status (Oracle has been moving monitoring into OCI/HeatWave tooling) |
| **Cloud-native** | Managed-service only | AWS: CloudWatch, Enhanced Monitoring, CloudWatch Database Insights / Performance Insights (⚠️ VERIFY Performance Insights retirement timeline). Azure: Azure Monitor, Query Performance Insight. GCP: Cloud Monitoring, Query Insights. OCI: Monitoring + HeatWave console. |

```sql
-- Exporter account (from the exporter docs)
CREATE USER 'exporter'@'127.0.0.1' IDENTIFIED BY '<password>' WITH MAX_USER_CONNECTIONS 3;
GRANT PROCESS, REPLICATION CLIENT, SELECT ON *.* TO 'exporter'@'127.0.0.1';
```

### J.4 Top 15 monitoring queries / commands

```sql
-- 1. Connection and thread overview
SHOW GLOBAL STATUS WHERE variable_name IN ('Threads_connected','Threads_running','Threads_created','Max_used_connections','Aborted_connects','Aborted_clients','Connection_errors_max_connections');

-- 2. Active sessions with current statement (non-sleeping)
SELECT thd_id, user, db, command, time, state, LEFT(current_statement,120) stmt, trx_state
FROM sys.session WHERE command <> 'Sleep' ORDER BY time DESC;

-- 3. Top statements by total latency
SELECT * FROM sys.statement_analysis ORDER BY total_latency DESC LIMIT 10;

-- 4. Statements with p95 latency above normal
SELECT * FROM sys.statements_with_runtimes_in_95th_percentile LIMIT 10;

-- 5. Buffer pool efficiency
SELECT variable_name, variable_value FROM performance_schema.global_status
WHERE variable_name IN ('Innodb_buffer_pool_read_requests','Innodb_buffer_pool_reads','Innodb_buffer_pool_wait_free','Innodb_buffer_pool_pages_free','Innodb_buffer_pool_pages_dirty');

-- 6. Long-running transactions
SELECT trx_id, trx_mysql_thread_id, trx_state, trx_started,
       TIMESTAMPDIFF(SECOND, trx_started, NOW()) age_s, trx_rows_locked, trx_rows_modified
FROM information_schema.innodb_trx ORDER BY trx_started LIMIT 10;

-- 7. History list length (purge backlog)
SELECT name, count FROM information_schema.innodb_metrics WHERE name = 'trx_rseg_history_len';

-- 8. Lock waits (row and metadata)
SELECT * FROM sys.innodb_lock_waits\G
SELECT * FROM sys.schema_table_lock_waits\G

-- 9. Replication status and lag
SHOW REPLICA STATUS\G
SELECT channel_name, worker_id, last_applied_transaction,
       last_applied_transaction_end_apply_timestamp, applying_transaction
FROM performance_schema.replication_applier_status_by_worker;

-- 10. Group Replication members
SELECT member_host, member_state, member_role, member_version FROM performance_schema.replication_group_members;

-- 11. Memory by area
SELECT * FROM sys.memory_global_by_current_bytes LIMIT 15;

-- 12. I/O latency by file
SELECT * FROM sys.io_global_by_file_by_latency LIMIT 10;

-- 13. Temp tables and sorts
SHOW GLOBAL STATUS WHERE variable_name IN ('Created_tmp_tables','Created_tmp_disk_tables','Sort_merge_passes','Select_full_join','Select_scan');

-- 14. Largest tables
SELECT table_schema, table_name, ROUND((data_length+index_length)/1024/1024/1024,2) gb
FROM information_schema.tables ORDER BY data_length+index_length DESC LIMIT 15;

-- 15. Recent errors from the error log (8.0.22+)
SELECT logged, prio, error_code, LEFT(data,150) FROM performance_schema.error_log
WHERE prio IN ('Error','Warning') ORDER BY logged DESC LIMIT 20;
```

```bash
mysqladmin -u <user> -p extended-status -r -i 10 | grep -E "Threads_running|Questions|Innodb_buffer_pool_reads"   # deltas every 10 s
```

**Official docs:** [Performance Schema](https://dev.mysql.com/doc/refman/8.4/en/performance-schema.html) · [sys schema](https://dev.mysql.com/doc/refman/8.4/en/sys-schema.html) · [Server status variables](https://dev.mysql.com/doc/refman/8.4/en/server-status-variables.html) · [InnoDB monitors](https://dev.mysql.com/doc/refman/8.4/en/innodb-monitors.html) · [Replication monitoring](https://dev.mysql.com/doc/refman/8.4/en/replication-administration-status.html) · [mysqld_exporter](https://github.com/prometheus/mysqld_exporter) · [PMM](https://docs.percona.com/percona-monitoring-and-management/)

---

## K. Maintenance & Administration

### K.1 Backup and restore commands

```bash
# MySQL Shell: parallel logical dump / load (Native, GPL)
mysqlsh <admin>@<host>:3306 -- util dump-instance /backups/2026-12-10 --threads=8
mysqlsh <admin>@<target>:3306 -- util load-dump /backups/2026-12-10 --threads=8 --deferTableIndexes=all
# (In interactive JS mode: util.dumpInstance("/backups/2026-12-10", {threads: 8}))

# mysqldump: consistent logical dump of InnoDB without locking (single-threaded)
mysqldump --single-transaction --routines --events --triggers --source-data=2 \
          --set-gtid-purged=ON -u <admin> -p --all-databases | zstd > all-2026-12-10.sql.zst

# Percona XtraBackup: hot physical backup (External OSS)
xtrabackup --backup  --target-dir=/backups/full-2026-12-10 --user=<backup_user> --password=<pw>
xtrabackup --backup  --target-dir=/backups/inc-2026-12-11 --incremental-basedir=/backups/full-2026-12-10 --user=<backup_user> --password=<pw>
xtrabackup --prepare --target-dir=/backups/full-2026-12-10
xtrabackup --copy-back --target-dir=/backups/full-2026-12-10   # on a stopped server with an empty datadir
chown -R mysql:mysql /var/lib/mysql

# Archive binlogs continuously for PITR (stream from the server)
mysqlbinlog --read-from-remote-server --host=<primary> --user=<repl_user> --password \
            --raw --stop-never --result-file=/backups/binlogs/ binlog.000001
```

```sql
-- Clone a running instance onto this (empty or disposable) instance
INSTALL PLUGIN clone SONAME 'mysql_clone.so';            -- on both donor and recipient
SET GLOBAL clone_valid_donor_list = '<donor_host>:3306';  -- on the recipient
CLONE INSTANCE FROM 'clone_user'@'<donor_host>':3306 IDENTIFIED BY '<password>';
SELECT state, error_no, error_message FROM performance_schema.clone_status;
```

**Test restores.** A backup that has never been restored is a hope, not a backup. Restore into a scratch instance on a schedule and run sanity queries (row counts, `CHECK TABLE` on a sample).

Minimal backup user privileges vary by tool; for XtraBackup 8.4 the Percona docs list `RELOAD` and `FLUSH_TABLES` (for `FLUSH TABLES WITH READ LOCK`), `BACKUP_ADMIN` (log status, backup locks, page tracking), `REPLICATION CLIENT`, and `PROCESS` (required, for `SHOW ENGINE INNODB STATUS`). Add `CREATE TABLESPACE` to import tables, `REPLICATION_SLAVE_ADMIN` to stop/start replication, and `CREATE, ALTER, INSERT` on `PERCONA_SCHEMA.xtrabackup_history` to keep backup history.

### K.2 Migration tools

| Need | Tool | Label |
|---|---|---|
| Move a MySQL instance/schema | MySQL Shell dump/load, replication-based cutover (set up a replica, then switch) | Native |
| To or between clouds | AWS DMS, Azure Database Migration Service, Google Database Migration Service, HeatWave inbound replication | Managed-service only |
| Major upgrade with minimal downtime | Replica on the new version, then switch over; RDS Blue/Green Deployments | Native / Managed |
| From MySQL 8.0 to 8.4 or 9.7 | In-place (after `util.checkForServerUpgrade`) or logical dump/load | Native |
| Into analytics (CDC) | Debezium, AWS DMS, Fivetran, Airbyte (see [01-commands.md](01-commands.md) section 8) | External |

### K.3 Schema migration tooling

| Tool | Label | Notes |
|---|---|---|
| Flyway | External tool (OSS community edition + commercial editions) | Versioned SQL migrations |
| Liquibase | External tool (source-available / commercial) | Changelogs in XML/YAML/SQL. The main repository is now under the Functional Source License (FSL-1.1-ALv2, which converts to Apache 2.0 later), not a classic OSS licence; check the licence of the version you adopt. |
| Atlas | External tool (OSS core + commercial cloud) | Declarative schema as code |
| Skeema | External tool (OSS) | Declarative, MySQL-specific |
| gh-ost / pt-online-schema-change | External tool (OSS) | Run the big `ALTER`s these frameworks generate without blocking writes (F.11) |
| Vitess online DDL | External tool (OSS) | In Vitess deployments |

Run migrations with a low `lock_wait_timeout` (e.g. `SET SESSION lock_wait_timeout = 10;`) so a blocked DDL fails instead of freezing the table.

### K.4 Index, statistics and space maintenance

```sql
ANALYZE TABLE app.orders;                                  -- refresh index statistics (fast)
ANALYZE TABLE app.orders UPDATE HISTOGRAM ON status WITH 32 BUCKETS;
OPTIMIZE TABLE app.audit_log;                              -- online rebuild; only when data_free is large
CHECK TABLE app.orders;                                    -- consistency check (reads the table)
ALTER TABLE app.orders ALTER INDEX ix_old INVISIBLE;       -- step 1 of dropping an index
ALTER TABLE app.orders DROP INDEX ix_old;                  -- step 2, after a full business cycle
```

There is no VACUUM to schedule. Watch purge (HLL) and undo tablespace size instead (F.8).

### K.5 Health-check script

```bash
#!/usr/bin/env bash
# mysql-health.sh -- quick health snapshot; uses login path "monitor" (mysql_config_editor)
set -euo pipefail
M="mysql --login-path=monitor -N -B -e"
echo "== Version / uptime";         $M "SELECT @@version, @@hostname, VARIABLE_VALUE AS uptime_s FROM performance_schema.global_status WHERE VARIABLE_NAME='Uptime';"
echo "== Connections";              $M "SELECT VARIABLE_NAME, VARIABLE_VALUE FROM performance_schema.global_status WHERE VARIABLE_NAME IN ('Threads_connected','Threads_running','Max_used_connections');"
echo "== max_connections";          $M "SELECT @@max_connections;"
echo "== Long transactions (>60s)"; $M "SELECT trx_mysql_thread_id, TIMESTAMPDIFF(SECOND,trx_started,NOW()) FROM information_schema.innodb_trx WHERE trx_started < NOW() - INTERVAL 60 SECOND;"
echo "== History list length";      $M "SELECT count FROM information_schema.innodb_metrics WHERE name='trx_rseg_history_len';"
echo "== Buffer pool wait_free";    $M "SELECT VARIABLE_VALUE FROM performance_schema.global_status WHERE VARIABLE_NAME='Innodb_buffer_pool_wait_free';"
echo "== Replication";              mysql --login-path=monitor -e "SHOW REPLICA STATUS\G" | grep -E "Replica_IO_Running:|Replica_SQL_Running:|Seconds_Behind_Source:|Last_Error:" || echo "not a replica"
echo "== Read-only flags";          $M "SELECT @@read_only, @@super_read_only;"
echo "== Disk";                     df -h "$($M 'SELECT @@datadir;')"
echo "== Recent errors";            $M "SELECT logged, prio, LEFT(data,120) FROM performance_schema.error_log WHERE prio='Error' AND logged > NOW() - INTERVAL 1 DAY ORDER BY logged DESC LIMIT 10;"
```

### K.6 Upgrade paths and patching

| Upgrade | Supported path | Method |
|---|---|---|
| Patch within an LTS (8.4.x → 8.4.y, 9.7.x → 9.7.y) | Yes, in-place | Rolling: replicas first, then switchover, then old primary. InnoDB Cluster: one member at a time. |
| 8.0 → 8.4 | Yes (in-place or logical) | `util.checkForServerUpgrade('<user>@<host>:3306', {targetVersion: '8.4.<x>'})` first. Fix: `mysql_native_password` accounts, removed `MASTER`/`SLAVE` syntax in scripts, `expire_logs_days`, `AUTO_INCREMENT` on FLOAT/DOUBLE. Re-check the changed InnoDB defaults (C). |
| 8.4 → 9.7 | Yes (LTS to next LTS) | Same steps. `mysql_native_password` is gone in 9.x, so all accounts must use another plugin first. |
| Innovation → Innovation (9.x/26.x) | Yes, to the next release | Short support windows; plan quarterly upgrades |
| Skip an LTS (e.g. 8.0 → 9.7) | Not supported in-place ⚠️ VERIFY | Logical dump/load or chained upgrade |
| Downgrade | Limited | Keep a pre-upgrade backup; logical restore |

Upgrade steps (self-managed, replicated): upgrade replicas → validate (replication, performance, plans via `EXPLAIN` of top digests) → switch over → upgrade the old primary → keep it as a replica. Managed: use the provider's blue/green or upgrade-a-replica-first flow.

### K.7 Replication health checks

```sql
SHOW REPLICA STATUS\G      -- Replica_IO_Running / Replica_SQL_Running = Yes, Last_IO_Error / Last_SQL_Error empty
SELECT @@gtid_executed;    -- compare across members
SELECT * FROM performance_schema.replication_connection_status\G
SELECT * FROM performance_schema.replication_applier_status_by_worker WHERE last_error_number <> 0;
```

```bash
# Data drift check between source and replicas (Percona Toolkit, External OSS)
pt-table-checksum --replicate=percona.checksums h=<primary>,u=<user>,p=<pw>
pt-heartbeat --update --database percona --create-table -D percona h=<primary>   # accurate lag measurement
```

### K.8 Maintenance schedule (sample)

| Frequency | Task |
|---|---|
| Daily | Verify last night's backup finished and its size is plausible · check binlog archiving is current · replication health and lag · error log scan · disk headroom · top-10 digest review (5 minutes) |
| Weekly | Restore test of one backup into a scratch instance · review slow log (`pt-query-digest`) · check long transactions/HLL trends · review connection peaks vs `max_connections` · apply OS security patches on replicas |
| Monthly | Waste Hunt (H.10) · unused/redundant index review · capacity trend (data growth, buffer pool fit, IOPS) · rotate credentials/certs per policy · patch MySQL minor release (rolling) · DR failover drill on non-prod |
| Quarterly | Full DR drill (promote a replica / ClusterSet failover) · review partition rotation and archival · review versions vs EOL calendar · reassess instance sizes and reserved capacity |

**Official docs:** [MySQL Shell dump & load utilities](https://dev.mysql.com/doc/mysql-shell/8.4/en/mysql-shell-utilities-dump-instance-schema.html) · [mysqldump](https://dev.mysql.com/doc/refman/8.4/en/mysqldump.html) · [Upgrading MySQL](https://dev.mysql.com/doc/refman/8.4/en/upgrading.html) · [Upgrade checker utility](https://dev.mysql.com/doc/mysql-shell/8.4/en/mysql-shell-utilities-upgrade.html) · [Clone plugin](https://dev.mysql.com/doc/refman/8.4/en/clone-plugin.html) · [Percona XtraBackup](https://docs.percona.com/percona-xtrabackup/8.4/) · [Percona Toolkit](https://docs.percona.com/percona-toolkit/)

---

## L. Extensions, Plugins & Ecosystem

| Name | Category | Purpose | Install | License | Compatibility | Maintained by |
|---|---|---|---|---|---|---|
| MySQL Shell | Tool | AdminAPI (clusters), parallel dump/load, upgrade checker | Package `mysql-shell` | GPL v2 (Community) | 8.0/8.4/9.x; use a Shell version ≥ server version | Oracle |
| MySQL Router | Proxy | InnoDB Cluster routing, connection sharing | Package `mysql-router` | GPL v2 | Matches server line | Oracle |
| ProxySQL | Proxy | Pooling, multiplexing, query routing/caching/firewall | Packages / Docker | GPL v3 | MySQL 5.7–8.4 and forks; PostgreSQL in 3.x (⚠️ VERIFY 9.x support) | ProxySQL LLC |
| Vitess | Sharding middleware | Horizontal sharding, pooling, online DDL | Binaries / Vitess Operator | Apache 2.0 | MySQL 8.0/8.4 (v24 is the last release with 8.0; 9.7 planned for v25) | Vitess maintainers (CNCF graduated) |
| Percona XtraBackup | Backup | Hot physical backups | Percona repo | GPL v2 | Major version matched to server (8.0, 8.4) | Percona |
| Percona Toolkit | Tools | `pt-query-digest`, `pt-online-schema-change`, `pt-table-checksum`, `pt-archiver`, `pt-kill`, `pt-heartbeat` | Percona repo | GPL v2 | 8.0/8.4 | Percona |
| gh-ost | Tool | Triggerless online schema change | GitHub releases | MIT | Row-based binlog required | GitHub |
| Orchestrator (Percona fork) | HA tool | Topology discovery, automated failover for async replication | GitHub releases / Percona | Apache 2.0 | Async/semi-sync topologies | Percona (`openark/orchestrator` archived 2025) |
| mydumper / myloader | Backup | Parallel logical dump/load | Packages | GPL v3 | 8.0/8.4 | mydumper community |
| mysqld_exporter | Monitoring | Prometheus metrics | Binary / Docker | Apache 2.0 | 5.6+ / MariaDB | Prometheus community |
| Percona Monitoring and Management | Monitoring | Dashboards, query analytics | Docker / packages | AGPL-3.0 | MySQL, Percona Server, MariaDB | Percona |
| Debezium MySQL connector | CDC | Binlog → Kafka change events | Kafka Connect plugin | Apache 2.0 | 8.0/8.4 ⚠️ VERIFY 9.x | Debezium community |
| Clone plugin | Plugin (built-in) | Network/physical instance copy | `INSTALL PLUGIN clone SONAME 'mysql_clone.so'` | GPL (bundled) | 8.0.17+; same version on both sides | Oracle |
| `component_validate_password` | Component (built-in) | Password strength policy | `INSTALL COMPONENT 'file://component_validate_password'` | GPL (bundled) | 8.0+ | Oracle |
| `rpl_semi_sync_source` / `_replica` | Plugin (built-in) | Semi-sync replication | `INSTALL PLUGIN ...` | GPL (bundled) | 8.0.26+ names | Oracle |
| Group Replication | Plugin (built-in) | Paxos-based HA group | `plugin-load-add=group_replication.so` (Shell does it) | GPL (bundled) | 8.0+ | Oracle |
| Thread pool | Plugin | Thread pooling | `plugin-load-add=thread_pool.so` | Commercial (Enterprise) | Enterprise builds | Oracle |
| Enterprise Audit, Firewall, Data Masking, Backup, TDE keyrings | Plugins/components/tools | Compliance features | Enterprise packages | Commercial | Enterprise builds | Oracle |
| MyRocks | Storage engine | LSM storage, high compression for write-heavy data | Percona Server package | GPL v2 | Percona Server only (also MariaDB) | Percona / Meta upstream |
| MariaDB MaxScale | Proxy | Routing, failover (MariaDB-focused) | Packages | BSL 1.1 (each release becomes GPL v2+ on its Change Date) | Primarily MariaDB | MariaDB plc |
| HAProxy | Proxy (TCP) | Load balancing, health checks | Packages | GPL v2 | Any | HAProxy community |
| MySQL Operator for Kubernetes | Operator | InnoDB Cluster on K8s | Helm / manifests | UPL 1.0 | 8.0/8.4/9.x | Oracle |
| Percona Operator for MySQL | Operator | PXC or Percona Server clusters on K8s | Helm / manifests | Apache 2.0 | Percona builds | Percona |
| MOCO | Operator | Semi-sync MySQL clusters on K8s | Helm / manifests | Apache 2.0 | MySQL 8.x | Cybozu |
| MHA (Master High Availability) | HA tool | Legacy failover | — | GPL | **Unmaintained** — do not adopt | (archived) |
| Connector/J, Connector/Python, Connector/NET, Connector/ODBC, Connector/C++ | Drivers | Official drivers | Maven / pip / NuGet / packages | GPL v2 with FOSS exception (Community) | 8.0+ | Oracle |
| go-sql-driver/mysql | Driver | Go `database/sql` driver | `go get github.com/go-sql-driver/mysql` | MPL 2.0 | 5.7+/8.x | Community |
| mysql2 (Node.js) | Driver | Promise driver with pools and prepared statements | `npm i mysql2` | MIT | 5.7+/8.x | Community |
| PyMySQL / mysqlclient | Drivers | Python drivers (pure Python / C) | `pip install pymysql` / `mysqlclient` | MIT / GPL v2 | 8.x | Community |
| MySqlConnector (.NET) | Driver | Async ADO.NET driver | NuGet `MySqlConnector` | MIT | 8.x | Community |

**Official docs:** [MySQL Shell](https://dev.mysql.com/doc/mysql-shell/8.4/en/) · [MySQL Router](https://dev.mysql.com/doc/mysql-router/8.4/en/) · [Server plugins](https://dev.mysql.com/doc/refman/8.4/en/server-plugins.html) · [Components](https://dev.mysql.com/doc/refman/8.4/en/components.html) · [ProxySQL docs](https://proxysql.com/documentation/) · [Vitess docs](https://vitess.io/docs/) · [gh-ost](https://github.com/github/gh-ost) · [Percona Orchestrator](https://github.com/percona/orchestrator) · [MySQL Enterprise Edition](https://www.mysql.com/products/enterprise/)

---

## M. Workload Profiles (Production-Ready Configurations)

> These are **starting points to validate with load testing** (e.g. `sysbench`, or replaying production traffic), not optimal values. Every profile assumes MySQL 8.4 on Linux with InnoDB only. Values not shown stay at the 8.4 defaults. Managed services accept most of these through parameter groups / server parameters / flags; ones they do not accept are marked.

### M.1 Local dev

**Assumptions:** 2 vCPU, 4 GiB RAM (laptop or Docker), data < 5 GB, < 10 connections, disposable data.

```ini
[mysqld]
innodb_buffer_pool_size        = 512M
innodb_redo_log_capacity       = 512M
max_connections                = 50
innodb_flush_log_at_trx_commit = 2        # dev only (see danger note in C.5)
sync_binlog                    = 0        # dev only
skip_log_bin                               # no binlog unless you are testing CDC/replication
slow_query_log                 = ON
long_query_time                = 0        # log everything; find N+1 queries early
log_slow_extra                 = ON
performance_schema             = ON
```

**Why:** small footprint and fast commits. Logging every query catches bad ORM patterns before production.
**Trade-offs:** you can lose the last second of writes after a crash, and there is no PITR. Never copy this file to production.

### M.2 Small production

**Assumptions:** 4 vCPU, 16 GiB RAM, SSD (~3,000 IOPS baseline), data 20–50 GB, 5–10 app instances with pools of 5–10, one replica.

```ini
[mysqld]
server_id                      = 1
innodb_buffer_pool_size        = 10G      # ~65% of RAM (leaves room for connections + OS cache for binlogs)
innodb_redo_log_capacity       = 2G
innodb_io_capacity             = 2000     # below the volume's sustained IOPS
innodb_io_capacity_max         = 4000
innodb_flush_log_at_trx_commit = 1
sync_binlog                    = 1
log_bin                        = binlog
gtid_mode                      = ON
enforce_gtid_consistency       = ON
binlog_expire_logs_seconds     = 604800   # 7 days
max_connections                = 200
wait_timeout                   = 600
interactive_timeout            = 1800
max_execution_time             = 60000    # ms, read-only SELECTs
skip_name_resolve              = ON
require_secure_transport       = ON
slow_query_log                 = ON
long_query_time                = 1
log_slow_extra                 = ON
innodb_print_all_deadlocks     = ON
sql_require_primary_key        = ON
```

**Changed vs dev:** full durability, binlog + GTID for PITR and the replica, sane timeouts, TLS required, `innodb_io_capacity` lowered from the 8.4 default (10000) to what a small cloud volume sustains.
**Trade-offs:** commit latency includes two fsyncs (redo + binlog), amortised by group commit.

### M.3 Medium production

**Assumptions:** 16 vCPU, 64 GiB RAM, NVMe or provisioned SSD (~10,000 IOPS), data 200–500 GB, 50+ app pods, **ProxySQL** in front, 2 replicas (one serves reads, one for backups/ETL).

```ini
[mysqld]
innodb_buffer_pool_size        = 44G      # ~70% of RAM
innodb_redo_log_capacity       = 8G
innodb_io_capacity             = 5000
innodb_io_capacity_max         = 10000
innodb_buffer_pool_dump_pct    = 50
max_connections                = 600      # ProxySQL backends + replicas + admin; clients connect to ProxySQL
wait_timeout                   = 600
tmp_table_size                 = 64M
max_heap_table_size            = 64M
table_open_cache               = 8000
binlog_transaction_compression = ON
replica_parallel_workers       = 8        # used when this host is a replica
global_connection_memory_tracking = ON
global_connection_memory_limit = 12G
connection_memory_limit        = 1G
transaction_isolation          = READ-COMMITTED   # only after testing the app
# plus everything from M.2
```

ProxySQL: `mysql_servers.max_connections=300` per backend, `mysql-max_connections=8192` client side, read/write split rules as in D.10.

**Changed vs small:** more buffer pool and redo, compression of the binlog for cheaper replication, connection memory caps, and pooling/multiplexing so 50+ pods do not mean thousands of server threads.
**Trade-offs:** ProxySQL is another component to make highly available (run at least two, or one per app host). `READ-COMMITTED` changes semantics for code that relied on repeatable reads.

### M.4 High-throughput OLTP

**Assumptions:** 48–64 vCPU, 256–384 GiB RAM, local NVMe (100k+ IOPS), data 1–3 TB, thousands of client connections through ProxySQL, very high commit rates. Thread pool from **Percona Server** (OSS) or **MySQL Enterprise** (paid).

```ini
[mysqld]
innodb_buffer_pool_size        = 200G     # ~75% of a 256 GiB host
innodb_buffer_pool_chunk_size  = 1G       # keeps the chunk count well under 1000
innodb_redo_log_capacity       = 16G      # sized from measured redo rate (≈1 h of peak)
innodb_io_capacity             = 20000
innodb_io_capacity_max         = 40000
innodb_write_io_threads        = 16
innodb_purge_threads           = 8
innodb_page_cleaners           = 16
innodb_log_buffer_size         = 128M
binlog_group_commit_sync_delay = 200      # µs; only if fsync rate is the measured bottleneck
binlog_transaction_compression = ON
max_connections                = 1500
table_open_cache               = 16000
open_files_limit               = 65535
thread_handling                = pool-of-threads   # Percona Server; Enterprise: plugin-load-add=thread_pool.so
thread_pool_size               = 48                # ~ physical cores; benchmark
transaction_isolation          = READ-COMMITTED
innodb_lock_wait_timeout       = 10
```

**Changed vs medium:** bigger redo and IOPS budget, more background threads to keep flushing and purge ahead of the write rate, a thread pool so throughput stays flat at high concurrency, deliberate group commit batching.
**Trade-offs:** `binlog_group_commit_sync_delay` adds up to 200 µs to every commit. Thread pool tuning needs benchmarking. A single primary is still the write ceiling: plan sharding (Vitess) before you hit it.

### M.5 Read-heavy

**Assumptions:** same primary as M.3, read:write ≥ 10:1, 3–6 replicas behind ProxySQL or Router RO port, mostly point lookups and short range scans.

```ini
# Replicas
[mysqld]
read_only                      = ON
super_read_only                = ON
innodb_buffer_pool_size        = 48G      # replicas can use a bit more RAM (no app write buffers)
innodb_adaptive_hash_index     = ON       # benchmark: can help stable point lookups
replica_parallel_workers       = 16
replica_preserve_commit_order  = ON
innodb_flush_log_at_trx_commit = 2        # acceptable ONLY on replicas you can re-clone
sync_binlog                    = 0        # same condition; keep 1 if this replica may be promoted
max_execution_time             = 30000
```

ProxySQL: `max_replication_lag=5` on reader hostgroup members; route read-your-writes to the writer. Consider the ProxySQL query cache (TTL) for hot catalogue reads.

**Changed vs medium:** scale-out reads; AHI tested; relaxed durability **only** on non-promotable replicas.
**Trade-offs:** replica reads can be stale. Each replica costs a full copy of storage and compute. Prefer an app/Redis cache for very hot keys before adding the 5th replica.

> ⚠️ Danger: if a replica with `innodb_flush_log_at_trx_commit=2` / `sync_binlog=0` crashes, its data may be inconsistent with the source. Re-clone it rather than trusting it, and never promote it without checking.

### M.6 Write-heavy (ingest, events, IoT)

**Assumptions:** 16–32 vCPU, 128 GiB, NVMe, sustained inserts (10k–100k rows/s in batches), time-ordered data, retention-based deletes.

```ini
[mysqld]
innodb_buffer_pool_size        = 90G
innodb_redo_log_capacity       = 16G
innodb_io_capacity             = 15000
innodb_io_capacity_max         = 30000
innodb_write_io_threads        = 16
innodb_purge_threads           = 8
innodb_log_buffer_size         = 256M
innodb_change_buffering        = none     # 8.4 default; consider 'inserts' only on HDD
binlog_row_image               = MINIMAL  # only if no CDC consumer needs full images
binlog_transaction_compression = ON
binlog_group_commit_sync_delay = 500      # µs, batch fsyncs
binlog_expire_logs_seconds     = 259200   # 3 days, if PITR/CDC needs allow
innodb_autoinc_lock_mode       = 2
```

Schema practices matter more than settings here: monotonic primary keys, as few secondary indexes as possible, multi-row inserts (500–5,000 rows), time-range partitions dropped instead of `DELETE` (F.5), and a parallel replica applier.

**Changed vs medium:** much larger redo and IOPS budget, binlog volume reduced, group commit batching, partition-based retention.
**Trade-offs:** `binlog_row_image=MINIMAL` breaks CDC tools that need before-images. Bigger redo means longer crash recovery. Consider MyRocks (Percona Server) only after testing if storage, not CPU, is the limit.

### M.7 Analytics

**Assumptions:** reporting on the operational data: large scans, aggregations, joins over tens to hundreds of GB.

**Fit:** MySQL/InnoDB is a row store with single-threaded query execution. It is the wrong engine for heavy analytics. The right alternatives are:
- **MySQL HeatWave** (Managed-service only) to keep MySQL compatibility with an in-memory columnar engine.
- **CDC to a columnar store** (ClickHouse, a cloud warehouse, a lakehouse) with Debezium/DMS (see [01-commands.md](01-commands.md) section 8 and the [ClickHouse command file](../../warehouses/clickhouse/01-commands.md) (full guide planned)).

If you must report on MySQL, do it on a **dedicated reporting replica**:

```ini
[mysqld]
read_only                      = ON
super_read_only                = ON
innodb_buffer_pool_size        = 48G
tmp_table_size                 = 256M
max_heap_table_size            = 256M
temptable_max_ram              = 8G
innodb_parallel_read_threads   = 8
max_execution_time             = 600000   # 10 min cap per SELECT
transaction_isolation          = READ-COMMITTED   # shorter snapshots, less purge lag on this replica
# Raise sort/join buffers per session in the BI tool's init SQL, not globally:
#   SET SESSION sort_buffer_size = 8*1024*1024, join_buffer_size = 8*1024*1024;
```

**Changed vs medium:** larger in-memory temp space, per-session buffers, hard time caps, isolation from OLTP.
**Trade-offs:** queries still run on one core each; long reports hold read views that delay purge on this replica; summary tables (E.11) are usually the bigger win.

**Official docs:** [Optimizing InnoDB](https://dev.mysql.com/doc/refman/8.4/en/optimizing-innodb.html) · [Server system variables](https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html) · [Percona Server thread pool](https://docs.percona.com/percona-server/8.4/threadpool.html) · [MySQL HeatWave](https://dev.mysql.com/doc/heatwave/en/)

---

## N. Troubleshooting & Anti-Patterns

### N.1 Connection exhaustion ("Too many connections", error 1040)
- **Symptom:** new connections fail with 1040; `Connection_errors_max_connections` rising.
- **Diagnose:** connect through the admin port or the reserved `CONNECTION_ADMIN` slot, then `SELECT user, host, command, COUNT(*) FROM information_schema.processlist GROUP BY 1,2,3 ORDER BY 4 DESC;` · `SHOW GLOBAL STATUS LIKE 'Max_used_connections%';`
- **Root causes:** app pools too big × too many pods; connection leaks; a slow query makes every pool grow; failover storm.
- **Fix:** kill idle sessions of the offending account; temporarily `SET GLOBAL max_connections` higher *only if RAM allows*; fix the slow query that caused the pile-up.
- **Prevent:** pool sizing rule (D.9), ProxySQL/Router multiplexing, per-account `MAX_USER_CONNECTIONS`, alert at 80 % of `max_connections`, configure `admin_address`.

### N.2 High CPU
- **Symptom:** CPU near 100 %, `Threads_running` high, latency up.
- **Diagnose:** `sys.statement_analysis` ordered by total latency; `sys.statements_with_full_table_scans`; `SHOW PROCESSLIST` for repeated statements.
- **Root causes:** missing indexes (rows examined ≫ rows sent), bad plan after stats change or upgrade, too many concurrent threads (context switching), heavy sorts/temp tables.
- **Fix:** add the index / rewrite; `ANALYZE TABLE`; optimizer hints for a regression; cap concurrency (pool sizes, thread pool).
- **Prevent:** digest review in every release; plan checks for top digests before upgrades.

### N.3 High memory / OOM kills
- **Symptom:** `mysqld` RSS grows until the OOM killer restarts it.
- **Diagnose:** `SELECT * FROM sys.memory_global_by_current_bytes LIMIT 20;` · `SELECT * FROM sys.memory_by_thread_by_current_bytes LIMIT 10;` · check `innodb_buffer_pool_size` vs container limit.
- **Root causes:** buffer pool sized from host RAM inside a container; huge per-session buffers set globally; many connections each running big sorts/joins; TempTable growth; prepared statement leaks.
- **Fix:** lower global per-session buffers; shrink the buffer pool online; set `global_connection_memory_limit` / `connection_memory_limit`.
- **Prevent:** memory budget (C.1), container-aware sizing, alerts on RSS at 90 % of the limit.

### N.4 Disk saturation
- **Symptom:** high I/O wait, fsync latency spikes, commits slow.
- **Diagnose:** `iostat -x 5`; `sys.io_global_by_file_by_latency`; `SHOW ENGINE INNODB STATUS` (pending reads/writes, checkpoint age).
- **Root causes:** buffer pool too small (read I/O); redo too small (aggressive flushing); `innodb_io_capacity` far above or below the device; burst credits exhausted on cloud volumes; backups running on the primary.
- **Fix:** right-size buffer pool and redo; align `innodb_io_capacity`; move backups to a replica; provision IOPS.
- **Prevent:** monitor volume burst balance; capacity reviews (K.8).

### N.5 Slow queries
- **Symptom:** specific endpoints slow; slow log growing.
- **Diagnose:** `pt-query-digest` on the slow log; `EXPLAIN ANALYZE` on the top digests (F.3).
- **Root causes:** missing composite index, wrong column order, functions on indexed columns (`WHERE DATE(created_at)=...`), implicit type/collation conversions, large `OFFSET` pagination.
- **Fix:** composite/covering/functional indexes; sargable predicates (`created_at >= ... AND created_at < ...`); keyset pagination.
- **Prevent:** `long_query_time` ≤ 1 s everywhere, query review in code review.

### N.6 Lock contention and deadlocks
- **Symptom:** errors 1205 (lock wait timeout) and 1213 (deadlock); `Innodb_row_lock_waits` rising.
- **Diagnose:** `sys.innodb_lock_waits`; `SHOW ENGINE INNODB STATUS` "LATEST DETECTED DEADLOCK"; `innodb_print_all_deadlocks=ON` for history.
- **Root causes:** unindexed `UPDATE`/`DELETE` locking ranges; inconsistent row access order; long transactions; gap locks under REPEATABLE READ; hot rows (counters).
- **Fix:** index the predicates; shorten transactions; `READ COMMITTED`; `SKIP LOCKED` for queues; shard hot counters.
- **Prevent:** retry logic for 1213; transaction-duration alerts.

### N.7 Replication lag
- **Symptom:** `Seconds_Behind_Source` rising; stale reads.
- **Diagnose:** `SHOW REPLICA STATUS\G`; `performance_schema.replication_applier_status_by_worker`; is the bottleneck the receiver (network) or the applier (CPU/I/O)?
- **Root causes:** single huge transaction (big `DELETE`/`ALTER`), too few applier workers, replica I/O weaker than the source, tables without primary keys (row events need full scans on the replica), long queries on the replica.
- **Fix:** chunk big DML (F.7); raise `replica_parallel_workers`; add primary keys; right-size the replica.
- **Prevent:** `sql_require_primary_key=ON`; schema changes via gh-ost with lag throttling; lag alerts below your RPO budget.

### N.8 Cache misses (cold or too-small buffer pool)
- **Symptom:** latency much worse after a restart/failover, or slowly worse as data grows.
- **Diagnose:** `Innodb_buffer_pool_reads` rate; `Innodb_buffer_pool_load_status`; data size vs pool size (H.1).
- **Root causes:** buffer pool load disabled; working set outgrew the pool; a big scan (backup, report) evicted hot pages.
- **Fix:** keep dump/load ON and raise `innodb_buffer_pool_dump_pct`; run backups/reports on replicas; grow the pool or reduce data (archival).
- **Prevent:** capacity trend of data size vs pool size.

### N.9 Connection leaks
- **Symptom:** `Threads_connected` grows over days until restart; many `Sleep` sessions from one service.
- **Diagnose:** D.5 idle query grouped by user/host; pool metrics (HikariCP `leakDetectionThreshold`).
- **Root causes:** connections not returned in error paths; pools without max size; ORMs opening connections outside the pool.
- **Fix:** fix the code path; enable leak detection; lower `wait_timeout` for that account's sessions.
- **Prevent:** pool max sizes everywhere; per-account `MAX_USER_CONNECTIONS`; alert on idle count per user.

### N.10 Excessive indexing
- **Symptom:** slow inserts/updates, large `index_length`, buffer pool pressure.
- **Diagnose:** `sys.schema_unused_indexes`, `sys.schema_redundant_indexes`, `pt-duplicate-key-checker`.
- **Root causes:** an index per column "just in case"; duplicates of the primary key's leftmost prefix; ORMs creating indexes for every foreign key plus composites that already cover them.
- **Fix:** make the index invisible, observe for a full cycle, drop it.
- **Prevent:** index review as part of schema review.

### N.11 Poor partitioning
- **Symptom:** partitioned table no faster (or slower); DDL and opening tables slow.
- **Diagnose:** `EXPLAIN` shows all partitions in the `partitions` column; partition count in `information_schema.partitions`.
- **Root causes:** WHERE clauses do not use the partition key (no pruning); thousands of tiny partitions; partitioning used as a substitute for indexing.
- **Fix:** align the partition key with retention/time filters; merge small partitions; add proper indexes.
- **Prevent:** partition only for lifecycle (drop old data) or very clear pruning patterns.

### N.12 Unnecessary background jobs
- **Symptom:** periodic load spikes with no matching app traffic.
- **Diagnose:** `SELECT * FROM information_schema.events;` · `SELECT @@general_log;` · cron jobs running `OPTIMIZE`/`ANALYZE` on everything · monitoring tools polling heavy `information_schema` queries too often.
- **Root causes:** forgotten events; monitoring with `information_schema_stats_expiry=0` on thousands of tables; nightly `OPTIMIZE TABLE` on all tables.
- **Fix:** disable/drop unneeded events; reduce monitoring scrape scope/frequency; optimise only tables with big `data_free`.
- **Prevent:** keep scheduled jobs in one orchestrator (Airflow, cron in git); review events monthly.

### N.13 MySQL-specific: metadata lock pile-up ("Waiting for table metadata lock")
- **Symptom:** an `ALTER TABLE` (or `RENAME`, `DROP`) waits, and then **every** query on that table queues behind it.
- **Diagnose:** `SELECT * FROM sys.schema_table_lock_waits\G` shows the blocking thread; usually an idle open transaction that touched the table.
- **Root causes:** a long or idle transaction holds a shared metadata lock; the DDL waits for an exclusive one; new queries queue behind the DDL.
- **Fix:** kill the blocking session (`sql_kill_blocking_connection` column) or cancel the DDL.
- **Prevent:** `SET SESSION lock_wait_timeout = 5..30` before DDL; gh-ost/pt-osc for big tables; kill idle transactions (D.5).

### N.14 MySQL-specific: history list length and undo growth
- **Symptom:** undo tablespaces grow; reads get slower (long version chains); `trx_rseg_history_len` in the millions.
- **Diagnose:** J.4 queries 6 and 7; look for the oldest transaction or read view (including on replicas only if they are the source of the problem).
- **Root causes:** idle open transactions; long `mysqldump --single-transaction`; long BI queries on the primary; purge threads unable to keep up.
- **Fix:** end the old transaction; move dumps/reports to replicas; raise `innodb_purge_threads`.
- **Prevent:** alert on transaction age > N minutes and on HLL trend.

### N.15 MySQL-specific: "MySQL server has gone away" / "Communications link failure"
- **Symptom:** sporadic errors on the first query after idle periods.
- **Diagnose:** compare pool `maxLifetime`/idle settings with `wait_timeout`, ProxySQL timeouts and load-balancer idle timeouts; check `max_allowed_packet` for large payloads; error log for restarts.
- **Root causes:** the server or a middlebox closed an idle connection that the pool still believed valid; packets above `max_allowed_packet`; a server restart.
- **Fix/Prevent:** pool lifetime below all idle timeouts, keepalive/validation enabled, `max_allowed_packet` sized for the largest row.

### N.16 MySQL-specific: logins fail after upgrading to 8.4 / 9.x
- **Symptom:** `Plugin 'mysql_native_password' is not loaded` or authentication errors from old drivers.
- **Diagnose:** `SELECT user, host, plugin FROM mysql.user WHERE plugin = 'mysql_native_password';`
- **Root causes:** 8.4 disables `mysql_native_password` by default; 9.0 removed it.
- **Fix:** on 8.4 only as a bridge: `mysql_native_password=ON` in `my.cnf`, then `ALTER USER '<u>'@'<h>' IDENTIFIED WITH caching_sha2_password BY '<pw>';` and upgrade drivers.
- **Prevent:** run `util.checkForServerUpgrade` and migrate accounts before upgrading.

### N.17 MySQL-specific: Group Replication member expelled / flow control throttling
- **Symptom:** a member goes `UNREACHABLE`/`ERROR` and leaves; write throughput drops cluster-wide.
- **Diagnose:** `performance_schema.replication_group_members`, `replication_group_member_stats` (`COUNT_TRANSACTIONS_IN_QUEUE`), error log.
- **Root causes:** network latency/jitter between members, a slow member (I/O), very large transactions, members in different regions.
- **Fix:** fix the slow member or network; split large transactions; rejoin with `cluster.rejoinInstance()` in MySQL Shell.
- **Prevent:** same-region members, homogeneous hardware, transaction size limits, ClusterSet for cross-region.

**Official docs:** [Problems and common errors](https://dev.mysql.com/doc/refman/8.4/en/problems.html) · [Too many connections](https://dev.mysql.com/doc/refman/8.4/en/too-many-connections.html) · [MySQL server has gone away](https://dev.mysql.com/doc/refman/8.4/en/gone-away.html) · [Metadata locking](https://dev.mysql.com/doc/refman/8.4/en/metadata-locking.html) · [Deadlocks in InnoDB](https://dev.mysql.com/doc/refman/8.4/en/innodb-deadlocks.html) · [Group Replication troubleshooting](https://dev.mysql.com/doc/refman/8.4/en/group-replication-frequently-asked-questions.html)

---

## O. Quick Reference & Checklists

### O.1 Essential admin commands

```sql
SELECT @@version, @@version_comment;                         -- version and edition
SHOW GLOBAL VARIABLES LIKE 'innodb_buffer_pool%';
SET PERSIST max_connections = 400;                           -- dynamic + persisted
SET PERSIST_ONLY innodb_buffer_pool_instances = 8;           -- restart-only
RESET PERSIST IF EXISTS max_connections;
SELECT * FROM performance_schema.persisted_variables;
SHOW GLOBAL STATUS LIKE 'Threads_%';
SELECT * FROM sys.session WHERE command <> 'Sleep';
KILL QUERY <id>;  KILL <id>;
SHOW ENGINE INNODB STATUS\G
SHOW REPLICA STATUS\G
SHOW BINARY LOGS;  PURGE BINARY LOGS BEFORE NOW() - INTERVAL 3 DAY;
ANALYZE TABLE <db>.<table>;
EXPLAIN ANALYZE <select>;
ALTER INSTANCE RELOAD TLS;
TRUNCATE TABLE performance_schema.host_cache;                -- replaces FLUSH HOSTS (removed in 8.4)
SHUTDOWN;                                                    -- clean shutdown from SQL
```

```bash
mysqld --validate-config
mysqladmin -u <admin> -p status extended-status processlist
mysqlsh <admin>@<host> -- util check-for-server-upgrade
mysqlsh <admin>@<host> -- util dump-instance /backups/<date> --threads=8
```

### O.2 Top 20 parameters

| # | Parameter | 8.4 default | Starting point (rule) | Scope |
|---|---|---|---|---|
| 1 | `innodb_buffer_pool_size` | 128 MiB | 50–75 % of RAM / container limit | dynamic |
| 2 | `innodb_redo_log_capacity` | 100 MiB | ~1 h of peak redo | dynamic |
| 3 | `innodb_flush_log_at_trx_commit` | 1 | 1 on primaries | dynamic |
| 4 | `sync_binlog` | 1 | 1 on primaries | dynamic |
| 5 | `max_connections` | 151 | Σ pool max + replicas + admin + 10 % | dynamic |
| 6 | `wait_timeout` | 28800 s | 300–1800 s; > pool lifetime | dynamic + session |
| 7 | `innodb_io_capacity` | 10000 | 50–75 % of sustainable IOPS | dynamic |
| 8 | `innodb_flush_method` | O_DIRECT (Linux, if supported) | keep | restart |
| 9 | `innodb_buffer_pool_instances` | auto (8.4) | keep auto | restart |
| 10 | `binlog_expire_logs_seconds` | 2592000 (30 d) | PITR + CDC needs | dynamic |
| 11 | `gtid_mode` / `enforce_gtid_consistency` | OFF / OFF | ON / ON | dynamic (stepwise) |
| 12 | `transaction_isolation` | REPEATABLE-READ | READ-COMMITTED after testing | dynamic + session |
| 13 | `innodb_lock_wait_timeout` | 50 s | 5–10 s OLTP | dynamic + session |
| 14 | `lock_wait_timeout` | 31536000 s | 10–60 s for DDL sessions | dynamic + session |
| 15 | `max_execution_time` | 0 ms | 30–120 s for app SELECTs | dynamic + session |
| 16 | `long_query_time` / `slow_query_log` | 10 s / OFF | 0.5–1 s / ON | dynamic |
| 17 | `tmp_table_size` / `max_heap_table_size` | 16 MiB | 32–64 MiB (OLTP keep default) | dynamic + session |
| 18 | `table_open_cache` | 4000 | ≥ hot tables × concurrency | dynamic |
| 19 | `replica_parallel_workers` | 4 | 4–16 by lag | dynamic (applier restart) |
| 20 | `connection_memory_limit` / `global_connection_memory_limit` | unlimited | per measured peaks | dynamic |

### O.3 Checklists

**Performance tuning**
- [ ] Top 15 digests by total latency reviewed (F.1)
- [ ] Every table has a short, monotonic primary key
- [ ] No `type: ALL` plans in top digests unless intended
- [ ] Composite indexes follow equality → range → sort order
- [ ] Buffer pool fits the working set (`Innodb_buffer_pool_wait_free` = 0)
- [ ] Redo capacity covers ≥ ~1 h of peak writes
- [ ] `innodb_io_capacity` matches the storage
- [ ] Bulk writes batched; big DML chunked
- [ ] Slow log ON with `long_query_time` ≤ 1 s and `log_slow_extra=ON`

**Production readiness**
- [ ] 8.4 or 9.7 LTS (not 8.0, which is EOL); repo pinned to the LTS track
- [ ] `innodb_flush_log_at_trx_commit=1`, `sync_binlog=1` on primaries
- [ ] Binlog ON, GTID ON, row format, unique `server_id`
- [ ] At least one replica or a cluster; failover tested
- [ ] Backups + binlog archiving; restore tested in the last month
- [ ] `max_connections` sized from pools; pooler/proxy in place for large fleets
- [ ] Timeouts set (`wait_timeout`, `lock_wait_timeout` for DDL, `max_execution_time`)
- [ ] `sql_require_primary_key=ON`; `super_read_only=ON` on replicas
- [ ] `mysqld --validate-config` in the deployment pipeline
- [ ] Admin interface (`admin_address`) configured

**Security**
- [ ] `require_secure_transport=ON`; CA-signed certs; `tls_version` TLSv1.2+
- [ ] All accounts on `caching_sha2_password`; no `mysql_native_password`
- [ ] No remote `root`; no `SUPER`/`FILE`/`PROCESS` on app accounts; roles used
- [ ] `local_infile=OFF`; `secure_file_priv` set
- [ ] Encryption at rest (InnoDB TDE + keyring, or managed storage encryption); keyring backed up separately
- [ ] Audit logging (Enterprise, Percona, or managed) where compliance requires it
- [ ] Network: private subnets / private endpoints only; admin and proxy admin ports private
- [ ] Secrets in a vault, rotated with dual passwords or IAM auth

**Monitoring**
- [ ] Exporter or agent collecting status, Performance Schema digests, replication
- [ ] Alerts: connections > 80 %, `Threads_running` > 2–4 × vCPU, replica lag > RPO budget, replication thread stopped, HLL trend, disk < 20 % free, backup failure
- [ ] Slow log shipped to a log store and digested weekly
- [ ] Dashboards for buffer pool, redo, I/O latency, temp tables, locks

**Cost / efficiency**
- [ ] Waste Hunt (H.10) run this month
- [ ] Unused/redundant indexes removed (after an invisible period)
- [ ] Buffer pool and instance size justified by metrics (H.1–H.3)
- [ ] ProxySQL/Router multiplexing or a thread pool where client counts are high
- [ ] Binlog retention matched to real PITR/CDC needs; binlog compression ON for cross-AZ/region replicas
- [ ] Old data archived or dropped by partition
- [ ] Non-prod instances stopped or auto-paused when idle
- [ ] Reporting and ETL moved to replicas or an analytics engine

### O.4 Commonly used tools

`mysql` · `mysqladmin` · `mysqlsh` (MySQL Shell) · `mysqlrouter` · `mysqlbinlog` · `mysqldump` · `mysql_config_editor` · `my_print_defaults` · ProxySQL · Percona Toolkit (`pt-query-digest`, `pt-online-schema-change`, `pt-table-checksum`, `pt-archiver`, `pt-kill`, `pt-heartbeat`) · Percona XtraBackup · gh-ost · Orchestrator (Percona fork) · mydumper/myloader · mysqld_exporter + Grafana · PMM · sysbench (load testing).

**Official docs:** [MySQL 8.4 Reference Manual](https://dev.mysql.com/doc/refman/8.4/en/) · [MySQL 9.7 Reference Manual](https://dev.mysql.com/doc/refman/9.7/en/) · [Server option / variable reference](https://dev.mysql.com/doc/refman/8.4/en/server-option-variable-reference.html) · [MySQL Shell](https://dev.mysql.com/doc/mysql-shell/8.4/en/)

---

## Sources

Official MySQL documentation (Oracle):
- MySQL 8.4 Reference Manual — What is new in 8.4 (changed defaults, removals): https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html
- MySQL 9.7 Reference Manual — What is new: https://dev.mysql.com/doc/refman/9.7/en/mysql-nutshell.html
- Server system variables (8.4): https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html
- InnoDB startup options and system variables (8.4): https://dev.mysql.com/doc/refman/8.4/en/innodb-parameters.html
- Binary logging options and variables (8.4): https://dev.mysql.com/doc/refman/8.4/en/replication-options-binary-log.html
- Persisted system variables: https://dev.mysql.com/doc/refman/8.4/en/persisted-system-variables.html
- Automatic configuration for a dedicated MySQL server: https://dev.mysql.com/doc/refman/8.4/en/innodb-dedicated-server.html
- Configuring InnoDB buffer pool size (9.7): https://dev.mysql.com/doc/refman/9.7/en/innodb-buffer-pool-resize.html
- Connection interfaces: https://dev.mysql.com/doc/refman/8.4/en/connection-interfaces.html
- MySQL Enterprise Thread Pool (9.7): https://dev.mysql.com/doc/refman/9.7/en/thread-pool.html
- InnoDB architecture: https://dev.mysql.com/doc/refman/8.4/en/innodb-architecture.html
- Group Replication: https://dev.mysql.com/doc/refman/8.4/en/group-replication.html
- Semisynchronous replication: https://dev.mysql.com/doc/refman/8.4/en/replication-semisync.html
- Performance Schema: https://dev.mysql.com/doc/refman/8.4/en/performance-schema.html
- sys schema: https://dev.mysql.com/doc/refman/8.4/en/sys-schema.html
- Resource groups: https://dev.mysql.com/doc/refman/8.4/en/resource-groups.html
- Online DDL: https://dev.mysql.com/doc/refman/8.4/en/innodb-online-ddl-operations.html
- Partitioning: https://dev.mysql.com/doc/refman/8.4/en/partitioning.html
- Security, authentication plugins, encryption: https://dev.mysql.com/doc/refman/8.4/en/security.html
- Clone plugin: https://dev.mysql.com/doc/refman/8.4/en/clone-plugin.html
- Upgrading MySQL: https://dev.mysql.com/doc/refman/8.4/en/upgrading.html
- MySQL 8.0 release notes (end-of-life note, 8.0.46): https://dev.mysql.com/doc/relnotes/mysql/8.0/en/
- MySQL Router 8.4 — Connection sharing and reuse: https://dev.mysql.com/doc/mysql-router/8.4/en/mysql-router-general-features-connection-sharing.html
- MySQL Router 8.4 — Configuration file options: https://dev.mysql.com/doc/mysql-router/8.4/en/mysql-router-conf-options.html
- MySQL Shell 8.4 (AdminAPI, utilities): https://dev.mysql.com/doc/mysql-shell/8.4/en/
- MySQL release model / calendar versioning (26.7): https://dev.mysql.com/doc/refman/26.7/en/mysql-releases.html

Proxies, tools and forks:
- ProxySQL MySQL variables: https://proxysql.com/documentation/global-variables/mysql-variables/
- ProxySQL multiplexing: https://proxysql.com/documentation/multiplexing/
- ProxySQL query cache: https://proxysql.com/documentation/query-cache/
- Percona Server for MySQL 8.4 thread pool: https://docs.percona.com/percona-server/8.4/threadpool.html
- Percona XtraBackup 8.4: https://docs.percona.com/percona-xtrabackup/8.4/
- Percona Toolkit: https://docs.percona.com/percona-toolkit/
- Percona Monitoring and Management: https://docs.percona.com/percona-monitoring-and-management/
- Percona Operator for MySQL: https://docs.percona.com/percona-operator-for-mysql/pxc/index.html
- MySQL Operator for Kubernetes: https://github.com/mysql/mysql-operator
- Prometheus mysqld_exporter: https://github.com/prometheus/mysqld_exporter
- Vitess: https://vitess.io/docs/
- gh-ost: https://github.com/github/gh-ost
- Orchestrator (Percona fork): https://github.com/percona/orchestrator
- MOCO: https://github.com/cybozu-go/moco
- MariaDB thread pool: https://mariadb.com/kb/en/thread-pool-in-mariadb/
- HikariCP: https://github.com/brettwooldridge/HikariCP

Managed services:
- Amazon Aurora Serverless v2 auto-pause (scale to 0 ACU): https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2-auto-pause.html
- Amazon RDS Proxy: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.html
- Stopping an Amazon RDS DB instance: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_StopInstance.html
- Azure Database for MySQL – Flexible Server stop/start: https://learn.microsoft.com/azure/mysql/flexible-server/how-to-stop-start-server-portal
- Google Cloud SQL for MySQL start/stop: https://cloud.google.com/sql/docs/mysql/start-stop-restart-instance
- MySQL HeatWave: https://dev.mysql.com/doc/heatwave/en/

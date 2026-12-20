# DuckDB — Architecture, Configuration & Efficiency Guide

> Commands reference: [01-commands.md](01-commands.md)
> Versions covered: DuckDB 1.4+ (latest 1.x). In-process OLAP; no server process.
> Last verified: 2026-12-10

## ⚡ Efficiency at a Glance

| Lever | What it saves | Type | Where configured | Section |
|---|---|---|---|---|
| `memory_limit` set appropriately | Spills to disk avoided; controls per-query RAM budget; default often too low for large joins | Native | `duckdb.sql_conf()` or CLI `--memory` | [E](#e-caching--resource-optimization) |
| `threads` configured for concurrency | Parallel query speedup; too many threads cause contention; default uses all cores | Native | `duckdb.sql_conf()` or CLI `-t` | [E](#e-caching--resource-optimization) |
| Spill to disk control (`temp_directory`) | Predictable performance; avoid unexpected disk I/O from spilling; configure a fast temp dir | Native | `duckdb.sql_conf()` or CLI `--temp-dir` | [E](#e-caching--resource-optimization) |
| Parquet column pruning + `filter_pushdown` | Only relevant columns and rows read from columnar files; reduces I/O dramatically | Native | Reader options in SQL | [F](#f-performance-tuning) |
| MotherDuck for managed cloud | Offload compute; scale-to-zero; share state across processes; pay-per-use vs self-hosted | Managed-service only | Connection string `?motherduck=...` | [H](#h-resource-utilization--cost-optimization) |
| Read-only mode for concurrent access | Safe multi-process read without locking overhead; `-\-readonly` flag | Native | CLI flag | [D](#d-connection-management--pooling) |
| Extension loading only when needed | Avoid startup latency; don't load `iceberg`/`delta` unless used | Native | `INSTALL` / `LOAD` in SQL | [L](#l-extensions-plugins--ecosystem) |

## Table of Contents

## A. Architecture

DuckDB is an **in-process OLAP** database. There is no server process — the engine runs inside the client process (Python, Node, Go, Rust, or CLI binary). It uses a **columnar storage model** with Parquet/CSV/JSON readers, and queries data where it lives (local disk, S3, ADLS). A single process uses all available CPU cores; concurrency is achieved by running multiple processes (each gets its own core allocation). There is no inter-process communication, no shared buffers, and no network wire protocol.

**Mermaid diagram:**

```mermaid
flowchart TB
    subgraph Client["Client Process (Python/Node/Go/CLI)"]
        C["Application Code"] --> E["DuckDB Engine (in-process)"]
    end
    E --> R["Columnar Reader (Parquet/CSV/JSON)"]
    R --> S["Storage (local/S3/ADLS)"]
    E -->|Memory/CPU| O["OS: page cache, mmap"]
    O --> S
```

### A.1 Process model

- **Single process**: One DuckDB process = one engine instance. No daemon, no listener, no background workers.
- **Concurrency**: Multiple processes can access the same database file if all are `READ-ONLY`. One writer at a time via internal lock file.
- **CPU**: Uses all logical cores by default for parallel query execution. Controlled by the `threads` setting.
- **Memory**: Allocated from the OS heap; no separate buffer pool. `memory_limit` caps total per-process RAM before spilling to disk.

### A.2 Storage model

- Data is never modified in place. Reads use column pruning and row-group min/max statistics.
- Write path: `CREATE TABLE ... AS SELECT` or `INSERT INTO` builds files (Parquet/CSV/ICEBERG) with copy-on-write.
- On-disk format: Parquet-like columnar with row groups (typically 1M rows), min/max statistics per column, and optional compression (ZSTD, LZ4, GZIP).
- Attachments: Multiple `.duckdb` files can be attached via `ATTACH 'path' AS alias;`.

### A.3 Query lifecycle

1. **Parse** SQL → AST.
2. **Plan**: Optimizer rewrites, applies pushdowns (filter, projection), joins reorder.
3. **Execute**: Columnar scan → row-group filter → aggregation/projection → result.
4. **Spill**: If `memory_limit` exceeded, spills intermediate results to disk in `temp_directory`.

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Command | Notes |
|---|---|---|
| **Package manager** | `brew install duckdb` (macOS)<br>`apt-get install -y duckdb` (Debian/Ubuntu)<br>`dnf install -y duckdb` (Fedora) | System package may lag behind latest; use pip for newest |
| **Python** | `pip install "duckdb>=1.4"` | Pulls the bundled extension; recommend virtualenv/conda |
| **Node** | `npm install duckdb` | Browser and Node.js support |
| **Go** | `go get github.com/duckdb/duckdb-go` | ODBC/JDBC drivers also available |
| **CLI binary** | Download from <https://duckdb.org> | Single binary, no dependencies |
| **Docker** | `mcr.microsoft.com/azure-samples/duckdb` | Available as demo image |

### B.2 Version management

- DuckDB follows **semantic versioning** (1.x.y). Bugfix releases are drop-in compatible.
- **1.4** added: `memory_limit` enforcement, `threads` control, improved spill management.
- **1.3** added: Iceberg extension, better Parquet statistics.
- Always check `duckdb.version()` from SQL or `duckdb_info()` from CLI.

### B.3 Config file locations

- **No persistent config file** by default. All settings are specified at connection time via `duckdb.sql_conf()` or CLI flags.
- Settings can be persisted in a `.duckdb/duckdb.conf` file (INI-style) per process/environment, or set environment variables:
  - `DUCKDB_MEMORY_LIMIT` (e.g. `4GB`)
  - `DUCKDB_THREADS` (number of threads)
  - `DUCKDB_TEMP_DIRECTORY` (path)
  - `DUCKDB_EXTENSIONS` (comma-separated list to auto-load)

### B.4 Docker Compose example (dev / CI)

```yaml
services:
  duckdb:
    image: mcr.microsoft.com/azure-samples/duckdb:latest
    environment:
      DUCKDB_MEMORY_LIMIT: "2GB"
      DUCKDB_THREADS: "4"
    volumes:
      - ./data:/data
```

### B.5 Config validation commands

```sql
-- Check current settings
CALL duckdb_sql_conf();

-- Or via CLI
duckdb -c "SHOW;"          -- list all settings
duckdb -c "SELECT * FROM db_memory();"  -- current memory limit
duckdb -c "SELECT * FROM db_threads();" -- current thread count
```

### B.6 Dev / staging / prod differences

| Area | Dev | Staging | Prod |
|---|---|---|---|
| `memory_limit` | Default (often 2GB or less) | Tuned to workload | Explicit, capped to avoid spills |
| `threads` | All cores | Match expected concurrency | Tuned; ≤ available cores |
| Persistence | Ephemeral in-memory | Local Parquet files | MotherDuck cloud or durable S3 |
| Extensions | Loaded as needed | Key extensions pre-loaded | Only essential extensions |
| Concurrency | Single process | Multiple read-only processes | Multiple read-only + one writer |

## C. Configuration Reference

DuckDB has **no global config file**; all parameters are set per-connection. Below are the most important parameters, grouped by function.

| Parameter | Purpose | Unit | Default (version) | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `memory_limit` | Total memory before spilling to disk | bytes | `2147483647` (2 GiB, compiled default) | ~25% of available RAM on dedicated host | session-level (SET) | Query speed, spills to disk | Reduce spills for large joins/aggregations | Lower = less RAM but more disk I/O; raise only if you have RAM to spare |
| `threads` | Parallel execution threads | count | `0` = all available logical cores | Number of concurrent queries × 2 | session-level (SET) | Query speed, CPU usage | More concurrent queries need more threads | Too many threads → context switching overhead; too few → under-utilized CPU |
| `temp_directory` | Directory for spill files | path | OS temp dir (`/tmp`) | Fast SSD or RAM disk (`/dev/shm`) | session-level (SET) | Spill performance, disk wear | Spills are frequent or temp dir is slow | Avoid filling root disk; use separate fast storage |
| `preserve_insertion_order` | Whether INSERT order is preserved | boolean | `true` | `true` for OLTP-like loads | session-level (SET) | Storage layout, debugging | Debugging insert order issues | Setting `false` can improve compression/row-group stats |
| `auto_delete` | Auto-delete stale data (experimental) | boolean | `false` | `false` unless needed | session-level (SET) | Storage size, automatic cleanup | Managing data lifecycle without external tools | Experimental; may remove data unexpectedly |

**Config snippet — `postgresql.conf`-style (not a real file, shown for format):**

```ini
# DuckDB does not use postgresql.conf.
# Set parameters per-session or via CLI/env:
CALL duckdb.sql_conf('memory_limit', '4GB');
CALL duckdb.sql_conf('threads', '4');
```

## D. Connection Management & Pooling

### D.1 Native connection pooling

**DuckDB has no native connection pooling.** It is an in-process engine. "Connections" are process-level, not socket-level.

- One DuckDB process = one "connection" to a database file.
- Multiple processes can read the same database file simultaneously in **read-only** mode (via internal lock file).
- One writer at a time; concurrent writes require application-level serialization or separate database files.

### D.2 External poolers

**Not applicable.** There is no wire protocol, no listener, no pooler needed. The "pool" is at the application level: process reuse.

### D.3 Database proxies

**Not applicable.** No proxy needed for in-process engine.

### D.4 Connection multiplexing

- **Process-level multiplexing**: One process can run multiple concurrent queries (via threading, async, or `Task` parallelism in the host language).
- **Connection reuse**: Reuse the same DuckDB instance/client across multiple queries within the same process. Call `close()` or `destroy()` when done to free resources.

### D.5 Idle connection management and timeouts

- **No idle-timeout concept** because there are no persistent connections.
- Each query starts a fresh session. If a process holds a long-running transaction, it ties up memory (`memory_limit`) and thread slots.
- Use `PRAGMA timeout` or language-specific timeout mechanisms to limit individual query duration.

### D.6 Connection reuse (driver-level pool settings)

| Driver | Recommended approach |
|---|---|
| **Python** (`duckdb`) | Create one `duckdb.connect()` per process/reuse within a task; don't share across threads without synchronization |
| **Node** (`duckdb`) | One client per process; use worker_threads for concurrency |
| **Go** (`duckdb-go`) | One client per goroutine or reuse with `db.Ping()` to check liveness |
| **Rust** (`duckdb`) | One client per thread; `Arc<DuckDB>` for shared read-only access |
| **CLI** | Each invocation is a new process; no pooling |

### D.7 Connection limits

- **Server-side**: None. DuckDB is in-process; limited only by OS process limits (`ulimit -u`).
- **Client-side**: One "connection" per process. No per-user or per-database limits.

### D.8 Connection monitoring

```sql
-- Who is connected? (read-only processes)
SELECT * FROM system();

-- Current memory usage
SELECT * FROM db_memory();

-- Current threads
SELECT * FROM db_threads();
```

> **Pooling N/A (in-process):** DuckDB has no server, no listeners, and no wire protocol. Concurrency is achieved by running multiple processes, each with its own DuckDB instance. For multi-query within one process, reuse the same instance and manage `memory_limit` per workload.

## E. Caching & Resource Optimization

### E.1 Buffer pool / shared buffers

**Not applicable.** DuckDB has no server-side buffer pool. Data is read from object storage (Parquet/CSV/JSON) on each query, using client-side column pruning and row-group min/max statistics. The OS page cache may cache frequently read files, but this is OS-level, not DuckDB-internal.

### E.2 OS page cache

- The OS page cache caches file blocks for any file on disk, including Parquet files read by DuckDB.
- No configuration needed; benefit depends on workload and OS memory pressure.
- On a dedicated DuckDB host with sufficient RAM, the page cache can hold entire frequently accessed datasets.

### E.3 Block/row/key cache

- **Row-group min/max statistics** are stored in every Parquet/CSV file read by DuckDB. These are the primary "cache" that enables predicate pushdown and partition pruning.
- **Statistics**: `SELECT * FROM parquet_metadata('file.parquet')` shows row group-level min/max for each column.
- No separate configuration; statistics are generated automatically when data is written (or via `ANALYZE` on Iceberg tables).

### E.4 Query/result cache

- DuckDB does **not** result-cache across queries. Each query starts fresh.
- However, **parameterized queries** with the same planning structure benefit from the plan cache (internal to the engine process).
- `PREPARE` / `EXECUTE` reuses the compiled plan without re-optimizing.

### E.5 Plan cache

- Internal plan cache within a DuckDB process.
- Prepared statements (`PREPARE ... AS ...`) reuse the compiled plan for repeated executions.
- No configuration; bounded by process memory.

### E.6 Materialized views / projections

- **Materialized views** are not supported in the same way as server-based DBs. Use `CREATE TABLE ... AS SELECT` refreshed manually or via external orchestrator.
- **Iceberg projections** (via the Iceberg extension) provide automatic row-level and Z-Ordering optimization.

### E.7 External caches (Redis/DAX/integrated cache)

- Not applicable natively. MotherDuck (managed service) provides a shared result-cache and state persistence across processes.

### E.8 SSD/local disk cache

- Spill to disk uses the configured `temp_directory`. On SSD, spills are fast; on HDD, they can dominate query latency.
- Configure `temp_directory` on a fast SSD or tmpfs (`/dev/shm` on Linux) for performance-critical workloads.

### E.9 TTL / expiration

- Not applicable. Data lifecycle is managed externally (file deletion, S3 lifecycle policies, Iceberg expiring partitions).

### E.10 Active defrag / optimization

- Not applicable. DuckDB’s copy-on-write storage means writes rewrite entire files; no defragmentation needed.

## F. Performance Tuning

### F.1 Index types

DuckDB has **no traditional index types**. Performance comes from:

- **Min/max statistics** per column per row group (automatic, embedded in Parquet/CSV).
- **Partition pruning** via `hive_partitioning` reader option or date-column filters.
- **Column pruning** — only requested columns are read.
- **Zone-mapping** in Iceberg (via extension).

### F.2 Reading execution plans

```sql
-- Enable verbose mode
SET enable_verbose = true;
EXPLAIN SELECT * FROM large_table WHERE amount > 1000;

-- Show the physical plan
EXPLAIN (verbose, cost, rows) SELECT * FROM reads_parquet('data.parquet') WHERE sum > 500;
```

### F.3 Slow-query analysis

```sql
-- Time queries
SET timer = true;
-- Profile a specific query
CALL system.profile('SELECT * FROM big_table WHERE date = DATE ''2026-01-01'');
```

### F.4 Partitioning

- **Hive-style partition pruning**: `read_parquet('s3://bucket/key/*/', hive_partitioning = true)` — folder names become columns, and DuckDB uses folder-based pruning when the WHERE clause matches partition values.
- **Custom partitioning**: Filter on a date column; DuckDB’s statistics (min/max per row group) will prune row groups automatically.

### F.5 Parallelism

- Controlled by `threads` setting. Default = all logical cores.
- For concurrent queries, each query gets a fraction of the available threads.
- `max_threads_per_query` (internal, not user-facing) limits per-query thread count.

### F.6 Batch load / fastest update paths

- `INSERT INTO ... SELECT` or `CREATE TABLE ... AS SELECT` — bulk write.
- For incremental updates, use `INSERT OVERWRITES` or rewrite the entire table.
- No incremental row-level updates "in place"; DuckDB rewrites affected row groups/files.

### F.7 Vacuum / compaction / merge

- **No vacuum**. DuckDB’s CoW model means old row groups are garbage-collected when a `VACUUM`-like operation runs or when the connection closes and frees memory.
- **Iceberg merge** (via extension) provides `MERGE` semantics with file-level compaction.
- `OPTIMIZE` (Iceberg) compacts small files into larger ones.

### F.8 Statistics

- Min/max per column per row group — auto-generated, auto-used for predicate pushdown.
- `CALL show_statistics();` to view.
- `ANALYZE` (Iceberg extension) updates statistics for Iceberg tables.

### F.9 Locking and deadlock prevention

- **No lock management**. DuckDB uses a single-file lock for concurrent write access. Readers never block writers (except the write lock).
- Writers exclusive-lock the database file; readers can proceed concurrently in read-only mode.

### F.10 Storage layout / compression

- **Compression codecs**: ZSTD (default, best balance), LZ4 (fastest), GZIP (slowest, highest ratio).
- Set per-column: `CREATE TABLE t (c1 INT CODEC(ZSTD), c2 TEXT CODEC(LZ4));`
- Compression reduces I/O at the cost of CPU during read; choose based on whether the workload is I/O- or CPU-bound.

## G. Scalability & HA

### G.1 Vertical vs horizontal

- **Vertical**: Add more CPU cores and RAM to the host. This is the primary scaling lever for DuckDB.
- **Horizontal**: Not natively supported. Scale out by:
  - Running multiple DuckDB processes on different data subsets.
  - Using MotherDuck to share state and offload compute.
  - Exporting results to a columnar warehouse (ClickHouse, Snowflake) for true horizontal scaling.

### G.2 Read replicas

- **Not applicable.** Read-only processes can coexist on the same file, but there is no replication protocol.
- Multiple `READ-ONLY` processes can attach to the same `.duckdb` file simultaneously.

### G.3 Write scaling

- **Single writer** at a time per database file. For higher write throughput:
  - Use separate database files per write workload, then merge externally.
  - Use MotherDuck which handles write coordination internally.
  - Stage data in object storage, then `INSERT INTO ... SELECT` from Parquet files.

### G.4 Sharding / partitioning

- **No native sharding**. Data is stored per-process or per-file.
- Scale out by partitioning data into multiple `.duckdb` or Parquet files, queried unioned via `READ_PARQUET('file1.parquet', 'file2.parquet', ...)`.

### G.5 Automatic failover

- **Not applicable.** No server = no failover. If the process dies, in-progress queries are lost. Restart and re-run.
- For critical workloads, use process supervisors (systemd, PM2, Docker restart policy) to auto-restart the process.

### G.6 Backup / restore

- **Backup**: Copy the `.duckdb` file or Parquet files while DuckDB is not writing (read-only mode).
- **Restore**: Copy the file back. No point-in-time recovery.
- MotherDuck provides automated backups and cross-process state persistence.

### G.7 Multi-region

- Duplicate data to multiple regions; each region runs its own DuckDB process.
- Use object storage (S3/ADLS) as the shared data layer; each region reads from its local endpoint.

## H. Resource Utilization & Cost Optimization

### H.1 Over-provisioned detection

- **Signal**: `spills to disk` > 0 in query profile (`CALL system.profile()`), high `memory_usage` relative to `memory_limit`, CPU > 80% with low query throughput.
- **Exact check**: `SELECT * FROM db_memory();` — if `memory_usage` is a small fraction of `memory_limit`, you are over-provisioned.
- **Threshold**: Spill ratio > 10% of queries indicates over-provisioned `memory_limit`.

### H.2 Under-provisioned detection

- **Signal**: Frequent spills to disk (check query profiles), `threads` at max but CPU < 70% (waiting on memory), `memory_usage` ≈ `memory_limit`.
- **Exact check**: Run a representative query with `timer = true` and `enable_verbose = true`; if `Spilled to disk: true`, under-provisioned.
- **Threshold**: > 5% of queries spill indicates under-provisioning.

### H.3 Right-sizing procedure

1. Start with `memory_limit` = 25% of available system RAM.
2. Run representative queries; check `Spilled to disk` in profile.
3. If spills > 0, increase `memory_limit` by 25% increments until spills = 0.
4. Tune `threads` to match concurrent query count: `threads` ≈ `concurrent_queries × 2`.
5. Verify CPU utilization is 70–85%; adjust down if context switching dominates.

### H.4 Idle detection and auto-suspend / pause / scale-to-zero

- **No server** to suspend. "Idle" = no active process.
- **MotherDuck** provides serverless compute that scales to 0 when no queries are running; you pay only for query seconds.
- For self-hosted: shut down the process when not in use; each process startup is instant (sub-second).

### H.5 Autoscaling options

- **Not applicable** for self-hosted. MotherDuck auto-scales: adds threads when queries arrive, scales to 0 when idle.

### H.6 Workload isolation

- **Not applicable** at the engine level. Isolation is at the OS level (separate processes, separate VMs/containers).
- Run different workloads in separate DuckDB processes or separate containers.

### H.7 Query cost controls

- `memory_limit` acts as a hard cap per process.
- `threads` limits per-query parallelism.
- `temp_directory` fill-up limit (OS-level) prevents disk-full crashes.

### H.8 Storage lifecycle: retention, TTL, tiering, archival, compression codecs and ratios trade-offs

- **Retention**: Delete Parquet/CSV files manually or via shell glob.
- **TTL**: Not native; use external orchestrator (Airflow, Prefect) to drop old files.
- **Compression trade-offs**: ZSTD (ratio 3–5×, speed moderate), LZFAST (ratio 1.5×, speed very fast), GZIP (ratio 5–10×, speed slow). Choose based on read/frequency vs. storage cost.

### H.9 Network/egress cost notes for cloud services

- Read directly from object storage (S3, ADLS, GCS) — no egress if compute and storage are in the same region.
- MotherDuck transfers data between regions; be aware of inter-region data transfer costs.

### H.10 "Waste Hunt" checklist (10–15 concrete checks)

- [ ] `memory_limit` is set — verify it is not the compiled default `2147483647` (2 GiB) for production workloads.
- [ ] `threads` is set to a reasonable number — not just "all cores" if running concurrent queries.
- [ ] `temp_directory` is on fast storage (SSD or tmpfs), not root disk.
- [ ] Column pruning is used: `SELECT column1, column2` instead of `SELECT *`.
- [ ] Row-group pruning via partition filters: `WHERE date = '2026-01-01'` prunes row groups.
- [ ] Compression codec is appropriate: ZSTD for mixed workloads, LZ4 for fast-read, GZIP for cold archival.
- [ ] MotherDuck is used if workload is intermittent — scales to 0, pay-per-use.
- [ ] Unnecessary extensions are not loaded at startup (`INSTALL` / `LOAD` only when needed).
- [ ] `preserve_insertion_order` is `true` only when needed; `false` can improve compression.
- [ ] Plan cache is effective: use `PREPARE` / `EXECUTE` for repeated queries.
- [ ] No `SELECT *` on wide tables without column pruning — reads all columns from disk.
- [ ] Spill-to-disk frequency is monitored; spills > 10% of queries warrant `memory_limit` increase.
- [ ] `temp_directory` is not filling the root filesystem.
- [ ] Extensions are only loaded when needed — check `SHOW extensions;`.
- [ ] Database files are not growing unexpectedly — monitor with `SELECT file_size();`.

## I. Security & Access Management

### I.1 Authentication

- **Not applicable.** DuckDB is an in-process library. Authentication is the responsibility of the host application (OS file permissions, IAM for cloud storage).
- **File system level**: Read/Write permissions on the `.duckdb` file or Parquet files via the OS.
- **Cloud storage IAM**: Use AWS IAM, GCP IAM, or Azure AD to control access to S3/ADLS/GC buckets containing data files.

### I.2 Authorization / RBAC

- **Not applicable.** No users, roles, or grants within DuckDB itself.
- Authorization is handled by the host application or cloud storage IAM.
- **Row-level security**: Not supported. Implement in the application query or view.

### I.3 Encryption at rest

- **Not natively.** Encryption is provided by the host OS or cloud storage:
  - S3 bucket encryption (SSE-S3, SSE-KMS).
  - GCS CMEK or default encryption.
  - Azure Storage encryption.
- **Transparent data encryption**: Not a DuckDB feature; encrypt the `.duckdb` file or its containing directory at the filesystem or cloud-storage level.

### I.4 Encryption in transit

- **Not applicable.** DuckDB does not listen on a network port. Data at rest is encrypted as above; data in motion is handled by the host application (TLS in the application layer, SSH tunnels for CLI access).

### I.5 Secret management integration

- Use cloud-native secret stores (AWS Secrets Manager, HashiCorp Vault, GCP Secret Manager) to provide credentials to the application.
- For S3 access: use IAM role assumption, instance profiles, or `credential_chain` secret in DuckDB (`CREATE SECRET aws_creds (TYPE s3, PROVIDER credential_chain)`).
- Never hard-code secrets in SQL; use environment variables or the host language's secret management.

### I.6 Network restrictions/IP allowlists

- **Not applicable.** No network endpoints. IP allowlists are enforced at the cloud-storage layer (S3 bucket policies, VPC endpoints, GCS IAM conditions).

### I.7 Audit logging

- **Not applicable.** DuckDB does not emit audit logs. Application-level logging should capture:
  - Which queries were run.
  - Which files were accessed.
  - `DUCKDB_LOG` environment variable enables minimal debug logging.

### I.8 Data masking / row-level / column-level security

- **Not supported** natively. Implement in the application layer (views, SQL `CASE` expressions, or Iceberg row-level security via the extension).

### I.9 Backup encryption

- Backup = copy of `.duckdb` file or Parquet files. Encrypt at the filesystem level (dm-crypt, BitLocker) or cloud-storage level (SSE-KMS, CMEK). DuckDB itself does not provide backup encryption.

## J. Monitoring & Observability

### J.1 System views / tables / commands

```sql
-- List all settings
CALL duckdb_sql_conf();

-- Current memory usage
SELECT * FROM db_memory();

-- Current thread count
SELECT * FROM db_threads();

-- System status
SELECT * FROM system();
```

### J.2 Key metrics: what "bad" looks like

| Metric | Good | Bad | How to check |
|---|---|---|---|
| `memory_usage` / `memory_limit` | < 70% | > 95% (causes spills) | `SELECT * FROM db_memory();` |
| `spills to disk` | 0 per query | > 0 frequent | Query profile (`timer = true`) |
| `threads` utilization | 70–85% | > 95% (context switching) | `SELECT * FROM db_threads();` |
| query latency | < 5 sec for typical | > 30 sec with spills | `SET timer = true;` |
| CPU usage | 70–85% | > 95% sustained | OS `top` / `ps` |

### J.3 Slow query logs

- Enable per-query: `SET timer = true;` or `SET enable_verbose = true;`
- CLI: `duckdb -timer on script.sql`
- No persistent slow-query log; each query's timing is on its own.

### J.4 Integration: Prometheus exporter, Grafana, OpenTelemetry, Datadog

- **Not applicable.** No native exporters.
- Custom exporter possible: wrap the DuckDB process and emit metrics via OS environment or a sidecar.
- MotherDuck provides built-in monitoring dashboard (accessible via `motherduck.com`).

### J.5 Top 15 monitoring queries/commands

```sql
-- Current memory state
SELECT * FROM db_memory();

-- Current thread state
SELECT * FROM db_threads();

-- Check for spills in recent queries (from system profile)
SELECT * FROM system.profile() WHERE "Spilled to disk" = true LIMIT 10;

-- Top queries by duration
SELECT query, total_time / execution_count AS avg_ms
FROM pg_stat_queries;  -- not DuckDB; use app-level logging instead

-- File sizes of attached databases
SELECT * FROM db_files();

-- Active extensions
SELECT * FROM extensions();

-- Memory limit setting
SHOW memory_limit;

-- Thread count setting
SHOW threads;

-- Temp directory
SHOW temp_directory;

-- Check for long-running queries
SELECT * FROM active_queries();  -- app-dependent

-- Check partition pruning effectiveness
SELECT count(*) FROM reads_parquet('data.parquet') WHERE date_col = DATE '2026-01-01';

-- Verify column pruning
EXPLAIN SELECT col1, col2 FROM large_table;

-- Check compression stats
SELECT codec, uncompressed_size, compressed_size FROM file_storage_info();

-- MotherDuck query stats (if applicable)
SELECT * FROM motherduck_stats();

-- OS-level process info
-- (use your OS tools: top, ps, pidstat)
```

## K. Maintenance & Administration

### K.1 Backup and restore

- **Backup**: While DuckDB is not writing, copy the `.duckdb` file or the directory containing Parquet/CSV data files.
- **Restore**: Copy the file/directory back. No special restore procedure.
- **MotherDuck**: Backups are automatic; point-in-time restore via the MotherDuck UI or `RESTORE FROM` SQL.

### K.2 Migration tools

- **From CSV/Parquet** to DuckDB: `CREATE TABLE t AS SELECT * FROM read_parquet('files.parquet');`
- **From other DBs**: Export data to CSV/Parquet, then import via `read_parquet()` or `read_csv()`.
- **DuckDB → MotherDuck**: `ATTACH 'motherduck://db_name' AS md; COPY t TO md.'md.t';`

### K.3 Schema-migration tooling

- **Not applicable.** DuckDB is schema-on-read. Changes to the CREATE TABLE statement are reflected on the next query.
- Use `ALTER TABLE` (if supported by the host language/extension) or recreate the table.

### K.4 Index and stats maintenance

- **No index maintenance.** Statistics are auto-generated and auto-used.
- For Iceberg tables: `OPTIMIZE table` compacts files and updates statistics.
- `ANALYZE` (Iceberg) updates column statistics.

### K.5 Cleanup / archival

- Delete old Parquet/CSV files: `rm data-2023-*.parquet;`
- MotherDuck: use `DROP TABLE` or table-level TTL (configured in Iceberg metadata).
- Vacuum/garbage collection: happens automatically when connections close and memory is freed.

### K.6 Health-check script

```bash
#!/bin/bash
# Quick health check for a DuckDB process
DUCKDB_PATH="./data.duckdb"

# Verify file exists and is not locked
if [ ! -f "$DUCKDB_PATH" ]; then
  echo "ERROR: DuckDB file not found"
  exit 1
fi

# Check process is running (if expected)
PGREP -q "duckdb" || echo "WARNING: No DuckDB process running"

# Run a simple query to verify engine responsiveness
duckdb "$DUCKDB_PATH" -c "SELECT 1 AS health_check;" > /dev/null 2>&1
if [ $? -ne 0 ]; then
  echo "ERROR: DuckDB engine not responding"
  exit 1
fi

echo "DuckDB health check passed"
exit 0
```

### K.7 Upgrade paths (major vs minor)

- **Minor version** (e.g. 1.4 → 1.5): Drop-in replacement. Bug fixes, new features. Reinstall or upgrade via package manager.
- **Major version** (e.g. 1.x → 2.0): Check [DuckDB release notes](https://duckdb.org/2024/06/18/release-2.0.html) for breaking changes. API may change; test before production upgrade.

### K.8 Patchouli / patch management

- Not applicable. Use package manager (`brew upgrade duckdb`, `pip install --upgrade duckdb`) or download new binary.

## L. Extensions, Plugins & Ecosystem

| Name | Category | Purpose | Install | License | Compatibility | Maintained |
|---|---|---|---|---|---|---|
| `iceberg` | Extension | Iceberg table format support (time-travel, partitioning, compaction) | `INSTALL iceberg; LOAD iceberg;` | Apache 2.0 | DuckDB 1.3+ | Active |
| `postgres` | Extension | Read from PostgreSQL tables via FDW | `INSTALL postgres; LOAD postgres;` | Apache 2.0 | DuckDB 1.0+ | Active |
| `httpfs` | Extension | Read from HTTP/ S3, ADLS, GCS via HTTP proxy | `INSTALL httpfs; LOAD httpfs;` | Apache 2.0 | DuckDB 1.0+ | Active |
| `json | Extension | Read/write JSON formats | `INSTALL json; LOAD json;` | Apache 2.0 | DuckDB 1.0+ | Active |
| `delta` | Extension | Delta Lake format support | `INSTALL delta; LOAD delta;` | Apache 2.0 | DuckDB 1.3+ | Active |
| `fulltext` | Extension | Full-text search (Lucene-based) | `INSTALL fulltext; LOAD fulltext;` | Apache 2.0 | DuckDB 1.0+ | Active |
| `spatial` | Extension | PostGIS-like spatial operations | `INSTALL spatial; LOAD spatial;` | Apache 2.0 | DuckDB 1.0+ | Active |

### L.1 Installing and loading extensions

```sql
-- Install and load in one step
INSTALL iceberg;
LOAD iceberg;

-- After loading, use Iceberg syntax
CREATE TABLE iceberg.t (i INT) WITH (format = 'iceberg');
INSERT INTO iceberg.t SELECT * FROM read_parquet('data.parquet');

-- List loaded extensions
SELECT * FROM extensions();
```

### L.2 Extension lifecycle

- **Enabled**: `LOAD extension_name;` persists for the session.
- **Disabled**: Unload by restarting the process (DuckDB unloads all extensions on new connection).
- **Archived**: Check the [DuckDB extension registry](https://extensions.duckdb.org/) for status.

## M. Workload Profiles (Production-Ready Configurations)

### M.1 Local dev

| Assumption | Value |
|---|---|
| Data size | < 100 MB |
| Concurrency | 1 process, 1 query at a time |
| `memory_limit` | Default (2 GiB) or 1 GiB |
| `threads` | All cores (default) |
| Storage | In-memory or local Parquet |
| Extensions | None loaded |

**Config snippet:**
```sql
-- Nothing to set; use defaults
```

### M.2 Small prod

| Assumption | Value |
|---|---|
| Data size | 100 MB – 10 GB |
| Concurrency | 1–2 processes, each running 1–2 concurrent queries |
| `memory_limit` | 4 GiB (25% of 16 GB host) |
| `threads` | 4 (match expected concurrency) |
| Storage | Local SSD + Parquet on S3 |
| Extensions | `iceberg` if needed for ACID |

**Config snippet:**
```sql
CALL duckdb.sql_conf('memory_limit', '4GB');
CALL duckdb.sql_conf('threads', '4');
```

### M.3 Medium prod

| Assumption | Value |
|---|---|
| Data size | 10 GB – 100 GB |
| Concurrency | 4–8 processes, each running 2–4 concurrent queries |
| `memory_limit` | 8–16 GiB (25% of 64 GB host) |
| `threads` | 8–16 (match concurrent queries × 2) |
| Storage | Dedicated SSD for temp_directory; S3 for durable storage |
| Extensions | `iceberg`, `httpfs` for cloud access |

**Config snippet:**
```sql
CALL duckdb.sql_conf('memory_limit', '16GB');
CALL duckdb.sql_conf('threads', '12');
CALL duckdb.sql_conf('temp_directory', '/ssd/duckdb_temp');
```

### M.4 High-throughput

| Assumption | Value |
|---|---|
| Data size | 100 GB – 1 TB |
| Concurrency | 8–16 processes, each running 4–8 concurrent queries |
| `memory_limit` | 32–64 GiB (25% of 256 GB host) |
| `threads` | 24–32 (match concurrency) |
| Storage | Fast NVMe for temp_directory; partitioned Parquet on S3 |
| Extensions | `iceberg`, `delta`, `httpfs` |

**Config snippet:**
```sql
CALL duckdb.sql_conf('memory_limit', '64GB');
CALL duckdb.sql_conf('threads', '24');
CALL duckdb.sql_conf('temp_directory', '/mnt/nvme/duckdb_temp');
```

### M.5 Read-heavy

| Assumption | Value |
|---|---|
| Data size | 10 GB – 500 GB |
| Concurrency | Multiple read-only processes (no writer) |
| `memory_limit` | 16–32 GiB |
| `threads` | All cores, but cap at 2× concurrent readers |
| Storage | S3 with strong column-pruning (partitioned by date) |
| Extensions | `iceberg` for Z-ordering, `spatial` if needed |

**Config snippet:**
```sql
CALL duckdb.sql_conf('memory_limit', '32GB');
CALL duckdb.sql_conf('threads', '16');
```

### M.6 Write-heavy

| Assumption | Value |
|---|---|
| Data size | 1 GB – 100 GB |
| Concurrency | 1 writer at a time; readers concurrent |
| `memory_limit` | 8–16 GiB |
| `threads` | 4–8 (writer) + readers use separate processes |
| Storage | Local SSD for writes; S3 for read-only archives |
| Extensions | None (CoW model handles writes) |

**Config snippet:**
```sql
CALL duckdb.sql_conf('memory_limit', '16GB');
CALL duckdb.sql_conf('threads', '4');
```

### M.7 Analytics

| Assumption | Value |
|---|---|
| Data size | 100 GB – 10 TB |
| Concurrency | 1–4 processes, ad-hoc analytical queries |
| `memory_limit` | 64–128 GiB (large aggregations/jobs) |
| `threads` | All cores, capped at 32 |
| Storage | Columnar (Parquet) on S3 with partitioning and Z-ordering |
| Extensions | `iceberg` (Z-ordering, compaction), `delta` |

**Config snippet:**
```sql
CALL duckdb.sql_conf('memory_limit', '128GB');
CALL duckdb.sql_conf('threads', '32');
CALL duckdb.sql_conf('temp_directory', '/ssd/duckdb_temp');
```

> **Note:** These profiles are **starting points to be validated with load testing**, not optimal values. Adjust based on actual query patterns, data distribution, and hardware.

## N. Troubleshooting & Anti-Patterns

### N.1 Connection exhaustion

- **Symptom**: `cannot open database file: another process is writing` or process crash.
- **Diagnose**: Check if another process is writing to the same `.duckdb` file. Use `lsof` or `fuser` to check locks.
- **Root causes**: Two writers simultaneously; long-running writer blocking readers.
- **Fix**: Ensure only one writer at a time; use separate database files for concurrent writes; use MotherDuck for coordinated writes.
- **Prevent**: Always open in `READ-ONLY` mode for readers; use `PRAGMA timeout` for queries.

### N.2 High memory usage

- **Symptom**: OOM kill, spills to disk, slow queries.
- **Diagnose**: `SELECT * FROM db_memory();` — check `memory_usage` vs `memory_limit`. Run `EXPLAIN` on problematic queries to see memory grants.
- **Root causes**: `memory_limit` too small for workload; missing column pruning causing full table scans; large joins/hash aggregates.
- **Fix**: Increase `memory_limit`; add column pruning (`SELECT col1, col2` not `SELECT *`); ensure proper statistics (min/max per row group).
- **Prevent**: Size `memory_limit` to 25% of RAM; use `threads` to match concurrency; avoid `SELECT *` on wide tables.

### N.3 Disk saturation from spills

- **Symptom**: `temp_directory` fills disk, query fails.
- **Diagnose**: Check query profiles for `Spilled to disk: true`. Use `df -h` on `temp_directory`.
- **Root causes**: `memory_limit` set too low; large intermediate results from joins/aggregations; temp_directory on slow/ full disk.
- **Fix**: Increase `memory_limit`; move `temp_directory` to faster/dedicated storage; optimize queries to reduce intermediate row counts.
- **Prevent**: Never set `temp_directory` on root disk; monitor free space; set `memory_limit` before running large jobs.

### N.4 Poor partition pruning

- **Symptom**: Queries scan all files/row groups instead of pruning.
- **Diagnose**: `EXPLAIN` the query; check if folder names match partition values when using `hive_partitioning = true`.
- **Root causes**: Non-standard folder naming; missing min/max statistics; `hive_partitioning = false`.
- **Fix**: Use `hive_partitioning = true` with consistent folder names (`dt=2026-01-01`); run `ANALYZE` or `VACUUM` to refresh statistics.
- **Prevent**: Always partition data by date in folder structure; use `hive_partitioning = true` for date-filtered queries.

### N.5 Unnecessary full-table scans

- **Symptom**: High I/O, long query times, high CPU.
- **Diagnose**: `EXPLAIN` the query; check if column pruning is applied (`SELECT col1, col2` vs `SELECT *`).
- **Root causes**: `SELECT *` on wide tables; missing statistics; overly selective filters not pushed down.
- **Fix**: Always list needed columns; ensure data is partitioned; use `WHERE` clauses that match statistics.
- **Prevent**: Train team on column pruning; use `SHOW TABLES` / `DESCRIBE` to understand available columns.

### N.6 Missing statistics leading to bad plans

- **Symptom**: Query scans all row groups; spills to disk; high latency.
- **Diagnose**: `CALL show_statistics();` — check if min/max are present for filtered columns.
- **Root causes**: Data written without DuckDB (e.g., raw Parquet from other tools); statistics not generated.
- **Fix**: `OPTIMIZE` (Iceberg) or `VACUUM` (DuckDB) to regenerate; re-read data with `read_parquet()` after write.
- **Prevent**: Write data through DuckDB (`COPY`, `INSERT INTO ... SELECT`) which generates statistics automatically. For externally generated Parquet, run `ANALYZE` via the Iceberg extension.

### N.7 Writer-reader conflicts

- **Symptom**: Writer blocks all readers; readers see inconsistent data.
- **Diagnose**: Check for write lock; use `duckdb -readonly` mode for readers.
- **Root causes**: Two processes writing simultaneously; writer not using `BEGIN/COMMIT` properly.
- **Fix**: Single writer at a time; readers use `READ-ONLY` mode; use MotherDuck for coordinated access.
- **Prevent**: Always open readers in read-only mode; coordinate writes through application logic or MotherDuck.

### N.8 Overusing `SELECT *`

- **Symptom**: High I/O, slow queries, large result sets.
- **Diagnose**: `EXPLAIN` the query; check if all columns are read from disk.
- **Root causes**: Lazy querying habit; not reviewing needed columns.
- **Fix**: Always specify `SELECT col1, col2, ...`; use `DESCRIBE` or `SHOW COLUMNS` to understand schema.
- **Prevent**: Adopt "explicit columns" linter rule; use ORM or query builder that forces column listing.

## O. Quick Reference & Checklists

### O.1 Essential admin commands

```sql
-- Current settings
CALL duckdb_sql_conf();

-- Memory usage
SELECT * FROM db_memory();

-- Threads
SELECT * FROM db_threads();

-- System status
SELECT * FROM system();

-- File info
SELECT * FROM db_files();

-- Extensions
SELECT * FROM extensions();

-- Simple query
SELECT current_setting('memory_limit');
SELECT current_setting('threads');
```

### O.2 Production readiness checklist

- [ ] `memory_limit` is set to a value appropriate for the workload (not the compiled default 2 GiB).
- [ ] `threads` is configured to match expected concurrent query count.
- [ ] `temp_directory` is on fast, dedicated storage (SSD or tmpfs), not root disk.
- [ ] Column pruning is used: `SELECT col1, col2` instead of `SELECT *` for typical queries.
- [ ] Data is partitioned by date/filter column with `hive_partitioning = true` for relevant queries.
- [ ] Compression codec is appropriate for the workload (ZSTD for balance, LZ4 for speed, GZIP for cold archival).
- [ ] Extensions are only loaded when needed (`INSTALL` / `LOAD` per session, not globally).
- [ ] `preserve_insertion_order` is set correctly (`true` for debugging, `false` for production compression).
- [ ] Query profiles are monitored for spills; spills > 10% of queries warrant `memory_limit` increase.
- [ ] MotherDuck is considered for intermittent workloads (scales to 0, pay-per-use).
- [ ] File permissions are correct for the operating user/role.
- [ ] Backup strategy is in place (copy `.duckdb` or Parquet files while read-only).
- [ ] No secret values are hard-coded in SQL; use environment variables or secret management.
- [ ] OS-level process supervisor is configured (systemd, PM2, Docker restart policy) for auto-restart.

### O.3 Commonly used tools

- **CLI**: `duckdb`, `duckdb -c "..."`, `duckdb -readonly`, `duckdb -ui`
- **Python**: `import duckdb`, `duckdb.connect()`, `duckdb.sql_conf()`
- **Node**: `const db = require('duckdb')`, `db.open()`, `db.sql_conf()`
- **Go**: `github.com/duckdb/duckdb-go`, `db.Open()`, `db.Exec()`
- **Rust**: `duckdb-sys`, `Connection::new()`
- **Extensions**: `INSTALL iceberg; LOAD iceberg;`, `INSTALL httpfs; LOAD httpfs;`
- **MotherDuck**: `?motherduck= token` in connection string for managed cloud

## Sources

- Official DuckDB documentation: <https://duckdb.org/docs>
- Release notes: <https://duckdb.org/docs/releases>
- MotherDuck documentation: <https://motherduck.com/docs>
- Python API: <://api.duckdb.org>
- Iceberg extension: <https://duckdb.org/docs/extensions/iceberg>
- Httpfs extension: <https://duckdb.org/docs/extensions/httpfs>
- Spatial extension: <https://duckdb.org/docs/extensions/spatial>
- Fulltext extension: <https://duckdb.org/docs/extensions/fulltext>
- Delta Lake extension: <https://duckdb.org/docs/extensions/delta>

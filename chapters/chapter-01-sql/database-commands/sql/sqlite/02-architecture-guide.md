# SQLite — Architecture, Configuration & Efficiency Guide

> Command reference: [01-commands.md](01-commands.md)
> Versions covered: SQLite 3.24 through 3.45+. In-process embedded database; no server process. Last verified: 2026-12-10

## ⚡ Efficiency at a Glance

| Lever | What it saves | Type | Where configured | Section |
|---|---|---|---|---|
| `memory_limit` | Caps total memory usage; prevents OOM in embedded apps | Native | `PRAGMA memory_limit=N;` | [E](#e-caching--resource-optimization) |
| `threads` | Parallel query workers; more threads = more CPU but faster reads | Native | `PRAGMA threads=N;` | [F](#f-performance-tuning) |
| `temp_store` | Controls temp storage location (memory vs file); avoids disk spills | Native | `PRAGMA temp_store=MEMORY|FILE;` | [E](#e-caching--resource-optimization) |
| `mmap_size` | Memory-maps database file; reduces read latency for large scans | Native | `PRAGMA mmap_size=N;` | [E](#e-caching--resource-optimization) |
| `cache_size` | Page cache size (thousands of pages); balances read speed vs RAM | Native | `PRAGMA cache_size=N;` | [E](#e-caching--resource-optimization) |
| `page_size` | Row storage granularity; smaller = more rows per page, larger = less overhead | Native | `PRAGMA page_size=N;` (compile-time) | [C](#c-configuration-reference) |
| `journal_mode` | Write-ahead logging vs rollback; affects concurrency & disk I/O | Native | `PRAGMA journal_mode=WAL|DELETE;` | [K](#k-maintenance--administration) |
| `synchronous` | fsync safety level; lower = faster writes, higher risk of corruption | Native | `PRAGMA synchronous=NORMAL|FULL|OFF;` | [K](#k-maintenance--administration) |
| `automatic_index` | Automatic index creation (2.29+); avoids manual index tuning | Native | `PRAGMA automatic_index=ON|OFF;` | [F](#f-performance-tuning) |

## Table of Contents

## A. Architecture

### A.1 In-process Embedded Model

- **No server process**: SQLite runs within the application process. All code (SQL parser, B-tree engine, pager, wal etc.) executes in the same address space.
- **Single database file**: Complete database (schema + data) stored in one cross-platform file (`*.db`, `*.sqlite`, `*.sqlite3`).
- **No authentication**: File-system permissions are the only access control. Any process reading the file can read/write the database.
- **ACID guarantees**: Atomicity, Consistency, Isolation, Durability are provided via the WAL (Write-Ahead Logging) mechanism.
- **Concurrency**: Serial by default; WAL mode allows concurrent readers + one writer. Multiple writers still serialized.

### A.2 B-Tree Storage Engine

- **Page-based**: Database stored in fixed-size pages (default 4096 bytes, settable at `PRAGMA page_size` compile time).
- **B-Tree indexes**: All non-rowid tables use linear B-Tree indexes. Rowid tables have an implicit rowid index.
- **Cell layout**: Each page contains cells (record data + payload). Cell layout: header, column count, column types, column values.
- **Overflow pages**: If a cell won't fit on its page, overflow pages are linked via `F` pointers.

### A.3 WAL (Write-Ahead Logging) Model

- **Default journal mode**: `DELETE` — on close, all WAL changes are replayed into the main database file.
- **WAL mode**: `PRAGMA journal_mode=WAL;` — writes go to WAL file first; readers read from WAL, ensuring consistent views without blocking.
- **WAL benefits**: Readers never block writers; writers never block readers (except for checkpoint). Better concurrency for read-heavy workloads.
- **WAL drawbacks**: WAL file grows; requires checkpoint to truncate. Additional disk I/O for write workloads.
- **Checkpoint**: Periodic merge of WAL back into main database file. Can be manual (`PRAGMA wal_checkpoint(TRUNCATE)`) or auto.

### A.4 Mermaid diagram:

```mermaid
flowchart TB
    subgraph App["Application Process"]
        Dir["SQLite Library (C source)"]
        Dir -->|SQL Statements| Parser["SQL Parser + VDBE"]
        Parser -->|Code Generation| Engine["B-Tree Engine + Pager"]
        Engine -->|Read/Write| DBFile["Database File (*.db)"]
        Engine -->|WAL Write| WALFile["WAL File (*.db-wal)"]
        Engine -->|Checkpoint| DBFile
    end
    WALFile -->|Read View| Dir
    DBFile -->|Page Cache| Dir
```

### A.5 Command-line vs library usage

| Usage | CLI tool | Library |
|---|---|---|
| **Query ad-hoc** | `sqlite3 mydb.db "SELECT ..."` | `sqlite3_open()` / `sqlite3_exec()` |
| **Batch script** | `sqlite3 db.sql` | — |
| **Embedded** | — | `sqlite3_prepare_v2()` → `sqlite3_step()` → `sqlite3_column_*()` → `sqlite3_finalize()` |
| **Configure PRAGMAs** | `sqlite3 db.db "PRAGMA ..."` | `sqlite3_exec(db, "PRAGMA ...", ...)` |

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Command / Steps | Notes |
|---|---|---|
| **Package manager (Linux)** | `apt-get install -y sqlite3` / `yum install -y sqlite` | System SQLite; often old version (3.35–3.40). |
| **Package manager (macOS)** | `brew install sqlite` | Homebrew; usually latest stable. |
| **Source compile** | `./configure; make; make install` | Full control; enables `FTS5`, `RTREE`, JSON1 extensions. |
| **Bundle with app** | `sqlite3.c` + `sqlite3.h` from official source | Embedded; no system install needed. |
| **Python bundled** | `import sqlite3` (built-in) | Python 3.12+ ships SQLite 3.45+. |
| **Node.js bundled** | `require('better-sqlite3')` or `node-sqlite3` | Native addon; requires build tools. |

### B.2 Key PRAGMA settings

| PRAGMA | Purpose | Unit / Range | Default | Recommended prod | Change scope | Impacts |
|---|---|---|---|---|---|---|
| `memory_limit` | Total memory cap for all internal allocations | bytes | 0 (unlimited) | 64–256 MB (embedded) | Dynamic (per-connection) | Prevents OOM; caps malloc/arrays/caches |
| `threads` | Number of parallel query workers | integer ≥ 1 | 1 | `auto` (1–4 based on CPU) | Dynamic (per-connection) | Parallel scans; more CPU usage |
| `temp_store` | Where temp objects stored | enum: `DEFAULT`/`MEMORY`/`FILE` | `DEFAULT` (OS temp dir) | `MEMORY` for < 100 MB data | Dynamic (per-connection) | `MEMORY`: faster, less disk; `FILE`: larger data |
| `mmap_size` | Max mmap size for database read | bytes | 0 (disabled) | 256–512 MB for large DBs | Dynamic (per-connection) | Reduces read latency; requires OS mmap support |
| `cache_size` | Page cache size (×1000 pages) | integer (negative = KiB) | -2000 (~2 MB) | -10000 to -50000 (10–50 MB) | Dynamic (per-connection) | Larger = fewer disk reads; more RAM pressure |
| `page_size` | Fixed page size for database | integer 512–8192 | 4096 (compile-time) | 4096 (default) | Compile-time / `ATTACH` only | Smaller = more rows/page; larger = less overhead |
| `journal_mode` | Write-ahead logging mode | enum: `DELETE`/`WAL`/`TRUNCATE`/`MEMORY` | `DELETE` | `WAL` (concurrent readers) | Dynamic (per-connection) | Affects concurrency, disk I/O, recovery |
| `synchronous` | fsync safety level | enum: `FULL`/`NORMAL`/`OFF` | `FULL` | `NORMAL` (prod) | Dynamic (per-connection) | `FULL`: safest, slowest; `OFF`: fastest, risk |
| `automatic_index` | Auto-create indexes for queries | boolean | `OFF` (pre-2.29) / `ON` (2.29+) | `ON` if 2.29+ | Dynamic (per-connection) | Avoids manual tuning; slight overhead on writes |

### B.3 SQLite CLI environment

```bash
-- Open database
sqlite3 mydatabase.db

-- Read-only open
sqlite3 -readonly mydatabase.db

-- Show all PRAGMAs
sqlite3 mydatabase.db "PRAGMA;"

-- Show server version
sqlite3 mydatabase.db "SELECT sqlite_version();"

-- Import CSV into table
.mode csv
.import data.csv mytable

-- Common CLI settings
SET SEPARATER |
NULL ''
HEADING on
OUTPUT file.html
```

### B.4 Dev / staging / prod differences

| Area | Dev | Staging | Prod |
|---|---|---|---|
| `memory_limit` | Unlimited (0) | 128 MB | 64–256 MB |
| `threads` | 1 | 2 | `auto` (1–4) |
| `temp_store` | `DEFAULT` | `MEMORY` | `MEMORY` (if data < 100 MB) else `FILE` |
| `mmap_size` | 0 | 128 MB | 256–512 MB |
| `cache_size` | -2000 (~2 MB) | -10000 (~10 MB) | -50000 (~50 MB) |
| `journal_mode` | `DELETE` | `WAL` | `WAL` |
| `synchronous` | `FULL` | `NORMAL` | `NORMAL` |
| `automatic_index` | `OFF` | `ON` (2.29+) | `ON` (if 2.29+) |
| Backup | Disk copy only | Disk copy + checksum | WAL archival + checksum |
| Concurrency | Single process | Multiple processes | WAL + connection pooling |

### B.5 Docker Compose example (SQLite in container)

```yaml
services:
  app:
    image: python:3.12-slim
    volumes:
      - sqlite-data:/app/data
    command: ["python", "app.py"]

volumes:
  sqlite-data:
```

### B.6 Config validation commands

```bash
-- Open and show all PRAGMAs
sqlite3 mydatabase.db "PRAGMA;"

-- Check journal mode
sqlite3 mydatabase.db "PRAGMA journal_mode;"

-- Check page size
sqlite3 mydatabase.db "PRAGMA page_size;"

-- Check cache size (in KiB: -cache_size * 1024)
sqlite3 mydatabase.db "PRAGMA cache_size;"

-- Check temp store
sqlite3 mydatabase.db "PRAGMA temp_store;"

-- Check memory limit
sqlite3 mydatabase.db "PRAGMA memory_limit;"

-- Check synchronous mode
sqlite3 mydatabase.db "PRAGMA synchronous;"

-- Check threads
sqlite3 mydatabase.db "PRAGMA threads;"
```

### B.7 Dockerfile for SQLite-enabled app

```dockerfile
FROM python:3.12-slim

# Install SQLite (usually bundled in Python)
RUN pip install --no-cache-dir sqlite3

# Copy app
WORKDIR /app
COPY . .

CMD ["python", "app.py"]
```

### B.8 Dev / staging / prod parameter comparison

| Parameter | Dev | Staging | Prod |
|---|---|---|---|
| `memory_limit` | 0 (unlimited) | 128M | 64M |
| `threads` | 1 | 2 | 4 |
| `temp_store` | DEFAULT | MEMORY | MEMORY (small) / FILE (large) |
| `mmap_size` | 0 | 128M | 512M |
| `cache_size` | -2000 | -10000 | -50000 |
| `journal_mode` | DELETE | WAL | WAL |
| `synchronous` | FULL | NORMAL | NORMAL |
| `automatic_index` | OFF | ON | ON |

## C. Configuration Reference

| PRAGMA | Purpose | Unit | Default | Starting point | Change scope | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|
| `memory_limit` | Cap total internal memory | bytes | 0 (unlimited) | 64–256 MB (embedded) | Dynamic (per-connection) | Set if app risks OOM; prevent runaway queries | Lower = safer; higher = better performance |
| `threads` | Parallel query DOP | integer ≥ 1 | 1 | `auto` (1–4) | Dynamic (per-connection) | CPU-intensive queries; large scans | More threads = faster, more CPU |
| `temp_store` | Temp storage location | enum | `DEFAULT` | `MEMORY` (small data) | Dynamic (per-connection) | Data > RAM; avoid disk spills | `MEMORY`: faster, less disk; `FILE`: larger |
| `mmap_size` | Max mmap for reads | bytes | 0 | 256–512 MB | Dynamic (per-connection) | Large DBs; reduce page cache pressure | Requires OS support; can conflict with r/o media |
| `cache_size` | Page cache size (×1000 pages) | integer (neg=KiB) | -2000 (~2 MB) | -10000 to -50000 (10–50 MB) | Dynamic (per-connection) | Frequent full scans; reduce disk I/O | Larger = more RAM, fewer reads |
| `page_size` | Database page size | integer 512–8192 | 4096 (compile) | 4096 (default) | Compile-time / ATTACH only | Unusual I/O patterns; SSD vs HDD | Smaller = more rows/page; larger = less overhead |
| `journal_mode` | WAL/DELETE/TRUNCATE/MEMORY | enum | `DELETE` | `WAL` (concurrent) | Dynamic (per-connection) | Multi-process access; write contention | `WAL`: better concurrency; `DELETE`: simpler |
| `synchronous` | fsync safety | enum | `FULL` | `NORMAL` (prod) | Dynamic (per-connection) | Write-heavy workloads; latency sensitivity | `FULL`: safest, slowest; `OFF`: risk of corruption |
| `automatic_index` | Auto index creation | boolean | `OFF` (pre-2.29) | `ON` (2.29+) | Dynamic (per-connection) | Manual index avoidance; frequent ad-hoc queries | ON: less tuning; slight write overhead |

### C.1 Sizing example — 8 GB RAM server (embedded in app)

| PRAGMA | Value | Rationale |
|---|---|---|
| `memory_limit` | 256 MB | Cap for safety; app has 8 GB but DB shouldn't consume all |
| `threads` | 4 | 4 CPU cores; parallelize scans |
| `temp_store` | `MEMORY` | Data < 100 MB; keep in RAM |
| `mmap_size` | 512 MB | Memory-map hot data; reduce cache reads |
| `cache_size` | -50000 (~50 MB) | Working set fits in RAM; fewer disk reads |
| `page_size` | 4096 | Default; compatible with all tools |
| `journal_mode` | `WAL` | Concurrent readers + one writer |
| `synchronous` | `NORMAL` | Good safety; acceptable write latency |
| `automatic_index` | `ON` | Avoid manual index tuning for ad-hoc queries |

### C.2 "Waste Hunt" checklist (10 concrete checks)

- [ ] `memory_limit` is set to 64–256 MB to prevent OOM in embedded context.
- [ ] `threads` is set to `auto` or a value ≤ CPU core count; >4 yields diminishing returns.
- [ ] `temp_store` is `MEMORY` for data < 100 MB; `FILE` for larger datasets.
- [ ] `mmap_size` is 256–512 MB for databases > 100 MB; 0 if on r/o media or no mmap support.
- [ ] `cache_size` is -10000 to -50000 (10–50 MB) for typical workloads; adjust based on working set size.
- [ ] `journal_mode` is `WAL` for any multi-process or concurrent-read scenario; `DELETE` for single-process embedded.
- [ ] `synchronous` is `NORMAL` for production; `FULL` only if data integrity is paramount.
- [ ] `automatic_index` is `ON` if SQLite 2.29+; `OFF` if manual index preferred.
- [ ] `page_size` is 4096 (default); avoid changing after data creation.
- [ ] No OOM crashes or excessive disk spills observed in production run; if yes, re-tune `memory_limit`/`temp_store`.

## D. Connection Management & Pooling

### D.1 SQLite connection architecture

- **Single connection per thread**: SQLite uses file-level locking; one connection per thread is the standard pattern.
- **No persistent server**: Connection = opening the database file. No handshake, no listener.
- **Shared-cache mode**: `PRAGMA shared_cache=ON;` allows multiple connections to share the same cache (rarely used).
- **Immutable schema**: After `CREATE TABLE`, adding columns requires `ALTER TABLE`; SQLite supports limited ALTER.

### D.2 Connection pooling strategies

- **Per-thread connection**: Each thread opens its own `sqlite3*` handle; no sharing across threads.
- **Connection pool (application-level)**: Wrap `sqlite3_open`/`sqlite3_close` in a pool; max size = concurrent threads.
- **WAL mode + short transactions**: Enables concurrency; keep transactions minimal.
- **`max_page_count`**: Limit database size (`PRAGMA max_page_count=N;`).

### D.3 Idle connection management

- **No server-side timeout**: SQLite has no concept of "idle connection" — the file is either open or closed.
- **Application-level timeout**: Use `PRAGMA busy_timeout=N;` (milliseconds) to set the busy timeout for lock contention.
- **Close connections**: Always `sqlite3_close()` when done; or rely on process exit (OS cleanup).

### D.4 Busy timeout

```sql
-- Set busy timeout to 5 seconds (5000 ms)
PRAGMA busy_timeout = 5000;

-- Check current busy timeout
PRAGMA busy_timeout;
```

- **Purpose**: When another process holds a lock, SQLite will retry for N milliseconds before returning `SQLITE_BUSY`.
- **Default**: `0` (immediate return if locked).
- **Recommendation**: Set to 1000–5000 ms for production; avoid `0` in concurrent scenarios.

### D.5 Multi-process access patterns

| Pattern | journal_mode | Behavior |
|---|---|---|
| **Single process, single thread** | `DELETE` | Simple; no WAL overhead. |
| **Single process, multiple threads** | `DELETE` or `WAL` | Thread-safe with mutex; WAL allows concurrent reads. |
| **Multiple processes, readers + 1 writer** | `WAL` | Readers don't block writer; writer doesn't block readers. |
| **Multiple processes, multiple writers** | `WAL` + `busy_timeout` | Serialized via `SQLITE_BUSY;` retries. |

### D.6 Connection string examples

```bash
-- CLI open
sqlite3 /path/to/mydb.db

-- Via Python
import sqlite3
conn = sqlite3.connect('/path/to/mydb.db')

-- With busy timeout
conn = sqlite3.connect('/path/to/mydb.db', timeout=5)  # seconds

-- Read-only
conn = sqlite3.connect('/path/to/mydb.db', timeout=5)
conn.execute("PRAGMA query_only = TRUE;")
```

## E. Caching & Resource Optimization

### E.1 Page cache (buffer cache)

- **`cache_size`**: Controls number of pages kept in memory (default -2000 = ~2 MB).
- **Negative value**: `-N` means `N × 1000` pages (not KiB; each page is `page_size` bytes).
- **Hit ratio**: Larger cache → higher hit ratio → fewer disk reads. Typical working set: 10–50 MB cache.
- **Monitoring**: `PRAGMA cache_size;` shows current setting. No built-in hit-ratio view; use OS `vmstat` / `iostat`.

### E.2 WAL (Write-Ahead Logging) cache

- **WAL file**: Appends new pages; readers use a snapshot of the database as of the last checkpoint.
- **WAL size**: Can grow unbounded; checkpoint periodically to truncate.
- **Checkpoint strategies**:
  - `PRAGMA wal_checkpoint(TRUNCATE);` — merge all WAL into DB, reset WAL.
  - `PRAGMA wal_checkpoint(FAST);` — merge recent frames only.
  - `PRAGMA wal_checkpoint(RECOVER);` — force recovery (rarely needed).

### E.3 Memory optimization

- **`memory_limit`**: Caps total memory used by SQLite internal allocations (mmap, page cache, scratch). Prevents OOM in constrained environments.
- **`threads`**: Each parallel worker uses additional scratch memory. Set to `1` (or `auto` limiting) if memory is constrained.
- **`temp_store = MEMORY`**: Keeps temporary tables/spills in RAM instead of temp files. Avoid for data > 100 MB.

### E.4 mmap (memory-mapped I/O)

- **`mmap_size`**: Maps up to N bytes of the database file into the process address space.
- **Benefit**: OS handles page cache; reduces SQLite's own cache overhead; faster sequential scans.
- **Limitation**: Not supported on all OS/filesystems (e.g., some network mounts, r/o media). May conflict with address space layout.
- **Typical value**: 256–512 MB for databases > 100 MB.

### E.5 "Waste Hunt" checklist (10–15 concrete checks)

- [ ] `memory_limit` is set to 64–256 MB to prevent OOM in embedded context.
- [ ] `threads` is set to `auto` or a value ≤ CPU core count; >4 yields diminishing returns.
- [ ] `temp_store` is `MEMORY` for data < 100 MB; `FILE` for larger datasets.
- [ ] `mmap_size` is 256–512 MB for databases > 100 MB; 0 if on r/o media or no mmap support.
- [ ] `cache_size` is -10000 to -50000 (10–50 MB) for typical workloads; adjust based on working set size.
- [ ] `journal_mode` is `WAL` for any multi-process or concurrent-read scenario; `DELETE` for single-process embedded.
- [ ] `synchronous` is `NORMAL` for production; `FULL` only if data integrity is paramount.
- [ ] `automatic_index` is `ON` if SQLite 2.29+; `OFF` if manual index preferred.
- [ ] `page_size` is 4096 (default); avoid changing after data creation.
- [ ] No OOM crashes or excessive disk spills observed in production run; if yes, re-tune `memory_limit`/`temp_store`.
- [ ] `busy_timeout` is set to 1000–5000 ms for concurrent access; not `0`.
- [ ] WAL checkpoint runs periodically (e.g., every 1000 writes or via cron); WAL file not growing unbounded.
- [ ] mmap does not cause address-space conflicts (check `top` / `ps` for virtual size anomalies).
- [ ] `cache_size` not so large that it pressures OS page cache; typical 10–50 MB per active database.
- [ ] No `SQLITE_BUSY` timeouts > 5 sec in logs; if yes, increase `busy_timeout` or reduce lock contention.
- [ ] Database file size is reasonable; `max_page_count` set if needed (default 1 << 31 pages ≈ 512 TB).

### E.6 Result caching (note: SQLite has no result cache like Oracle/MySQL)

- **No built-in result cache**: SQLite does not cache query results across executions.
- **Application-level caching**: Use an external cache (Redis, Memcached) or app-layer memoization.
- **Prepared statements**: Reuse `sqlite3_stmt*` via `sqlite3_prepare_v2()` / `sqlite3_step()` / `sqlite3_finalize()` to avoid re-parse overhead.
- **Benefit**: Avoids re-parsing SQL and re-building the B-tree navigation on every call.

### E.7 Temporary storage management

- **`temp_store`**: Controls where temporary tables, sort results, and B-tree builds are stored.
  - `DEFAULT`: OS temp directory (usually `/tmp`).
  - `MEMORY`: Stored in RAM (limited by `memory_limit`).
  - `FILE`: Stored in a temp file in the OS temp directory.
- **When to change**: If temp spills to disk cause latency; if RAM is ample, `MEMORY` is faster.
- **Monitoring**: Observe disk I/O during complex queries; if `temp_file` grows, consider `MEMORY` or increasing `cache_size`.

## F. Performance Tuning

### F.1 Index types

| Index Type | When to Use | Characteristics |
|---|---|---|
| **B-Tree** | Default; equality (`=`), range (`<`, `>`, `BETWEEN`, `LIKE 'prefix%'`), sorting (`ORDER BY`). | Standard; smallest footprint. |
| **FTS5** | Full-text search on `TEXT`/`BLOB` columns. | Specialized parser/lexer; `MATCH` operator. |
| **RTREE** | Geospatial queries (contains, intersects, within). | Minimal; only supports distance and range operators. |
| **JSON1** (built-in function) | Queries on JSON documents; `json_extractor()` path lookups. | No separate index; uses scan + `json_valid()`. |
| **Automatic index** (2.29+) | Queries where optimizer decides an index would help; hidden index created transparently. | Auto-dropped after N executions if not used. |

### F.2 Automatic indexes (SQLite 2.29+)

- **How it works**: When a query performs a full table scan, SQLite automatically creates a transient B-Tree index. After the query finishes, the index is dropped.
- **Enabling**: `PRAGMA automatic_index = ON;` (on by default in 2.29+).
- **Benefit**: Avoids manual index tuning for ad-hoc queries.
- **Overhead**: Slight write penalty for index maintenance; index is ephemeral.
- **Monitoring**: `PRAGMA automatic_index;` shows status. No direct view of auto-created indexes.

### F.3 Query optimization

- **Avoid `SELECT *`**: Specify columns needed; reduces data transfer and memory usage.
- **Use `WHERE` indexable columns**: Columns in `=`/`LIKE`/`BETWEEN` can leverage B-Tree index.
- **Limit result set**: Use `LIMIT N` to cap rows returned; especially important with `SELECT *`.
- **Avoid `OR` without index**: `WHERE a = 1 OR b = 2` may force full scan; consider `UNION ALL` instead.
- **Use `EXPLAIN`**: `EXPLAIN QUERY PLAN` shows which indexes are used.

```sql
-- Show query plan
EXPLAIN QUERY PLAN SELECT * FROM users WHERE email = 'alice@example.com';

-- Output: SEARCH users USING INDEX (auto index or btree)
```

### F.4 Analyzing query performance

```bash
-- Show query plan (text)
sqlite3 mydb.db "EXPLAIN QUERY PLAN SELECT * FROM sales WHERE amount > 1000;"

-- Show full plan with details
sqlite3 mydb.db "EXPLAIN QUERY PLAN SELECT * FROM sales WHERE amount > 1000; WITH DETAIL;"

-- Show output format
-- MATTER: children, eqp, detail columns show scan type, table, index, etc.
```

### F.5 Parallel query execution (threads)

```sql
-- Set number of parallel workers
PRAGMA threads = 4;

-- Check current setting
PRAGMA threads;
```

- **Purpose**: Uses N worker threads for table scans and sorts. Helpful for large read-only queries.
- **Limitation**: No benefit for index lookups or small tables. May hurt small-CPU machines.
- **Interacts with**: `memory_limit` — more threads = more scratch memory.

### F.6 Statistics and ANALYZE

```sql
-- Run ANALYZE to update query planner statistics
ANALYZE;

-- Show table statistics
SELECT * FROM sqlite_master WHERE type='index';

-- Reset statistics
-- (no direct command; re-run ANALYZE)
```

- **`ANALYZE`**: Collects statistics about index distribution; used by query optimizer to choose better plans.
- **Sampling**: By default uses `ANALYZE SAMPLE` (random sample). Can specify `ANALYZE sqlite_master...` for full scan.
- **When to run**: After large DML loads; periodically for skewed data distributions.

### F.7 Explain query plan patterns

| Pattern | Description |
|---|---|
| `SEARCH table USING INDEX idx_name` | Index lookup; fast point query. |
| `SCAN table` | Full table scan; no usable index. |
| `SEARCH table USING COVERING INDEX idx_name` | Covering index — all columns from index; no table read. |
| `EXECUTE` | Subquery or CTE materialization. |
| `SEQUENCE` | Rowid generation. |

### F.8 Storage layout / compression

- **No built-in table compression**: SQLite data is stored as-is; no row-level or page-level compression.
- **Workaround**: Compress data before INSERT (e.g., zlib, gzip); decompress on SELECT.
- **Page-level**: Page size can be set at compile time (`-DSQLITE_DEFAULT_PAGE_SIZE=8192`), but cannot be changed on existing database without `PRAGMA page_size` (limited).
- **External compression**: Store large BLOBs as compressed bytes; compress using app logic.

### F.9 Materialized views (note: SQLite has no native materialized views)

- **No native materialized views**: SQLite does not support materialized views.
- **Workaround**: Use a separate table + `INSERT INTO ... SELECT ...` refreshed periodically; or use triggers to maintain a summary table.
- **Example**:

```sql
-- Create summary table
CREATE TABLE sales_daily_summary (
  sale_date DATE,
  total_amount INTEGER,
  num_sales INTEGER
);

-- Populate (run periodically or via trigger)
INSERT INTO sales_daily_summary (sale_date, total_amount, num_sales)
SELECT DATE(sale_date), SUM(amount), COUNT(*)
FROM sales
GROUP BY DATE(sale_date);
```

### F.10 Common performance anti-patterns

- **No `busy_timeout`**: Returns `SQLITE_BUSY` immediately in concurrent scenarios.
- **`memory_limit` unbounded**: OOM in embedded or constrained environments.
- **`threads` too high**: More threads than CPU cores → context-switch overhead; slower.
- **`cache_size` too small**: Every read goes to disk; high latency.
- **`journal_mode = DELETE` with multiple processes**: Writers block readers; readers block writers.
- **`synchronous = OFF`**: Risk of corruption if power loss occurs during write.
- **`SELECT *` without LIMIT**: Unbounded result sets; high memory/CPU.
- **No `ANALYZE` after bulk loads**: Suboptimal query plans due to stale statistics.
- **Frequent `PRAGMA` changes per connection**: Overhead; set once at open.
- **Long-running transactions in WAL**: WAL file grows; defer checkpoint.

## G. Scalability & HA

### G.1 Vertical vs horizontal

- **Vertical**: Faster CPU, more RAM, larger disk; single-process model.
- **Horizontal**: Not applicable — SQLite is embedded; no multi-node scale-out.
- **Scale-up limits**: Database file limited to ~1 PB (2^31 pages × page_size). Practical limits: OS file size, RAM for cache.

### G.2 Multi-process concurrency

- **WAL mode**: Allows concurrent readers + one writer. Multiple writers serialized via `SQLITE_BUSY`.
- **Connection pooling**: One connection per thread; no shared-state beyond the database file.
- **File locking**: OS-level `flock`/`lockf`; SQLite adds its own layer on top.

### G.3 Read replicas (not applicable)

- **Not applicable**: SQLite has no replication built-in.
- **Workarounds**: 
  - File copy (`cp db.db replica.db`) — point-in-time snapshot.
  - Custom replication script (read from slave copy, write to master).
  - SQLite Cloud / FloSync (third-party replication services).

### G.4 Sharding (not applicable)

- **Not applicable**: SQLite is single-file; no built-in sharding.
- **Workarounds**: 
  - Application-level sharding: multiple DB files, each with its own key range.
  - Virtual table (`virtualtable`) to partition logic.
  - External system (e.g., Apache Arrow, Pandas) for large-scale analytics.

### G.5 Backup / restore

- **File copy**: `cp mydb.db mydb.db.bak` — consistent if no writer; use WAL + `PRAGMA wal_checkpoint(TRUNCATE)` first.
- **SQLite Backup API**: `sqlite3_backup_open()` / `sqlite3_backup_step()` / `sqlite3_backup_finish()` — incremental backup to another connection.
- **Point-in-time recovery**: Not natively supported; relies on OS snapshots or WAL archival.

```bash
-- File copy backup (best-effort, consistent if no writer)
cp mydb.db mydb.db.bak

-- WAL-aware backup
sqlite3 mydb.db <<'EOF'
PRAGMA wal_checkpoint(TRUNCATE);
EOF
cp mydb.db mydb.db.bak

-- Incremental backup via Backup API
sqlite3 backup.db <<'EOF'
sqlite3_backup_open(v2, "mydb.db");
sqlite3_backup_step(v2, -1);  -- copy all
sqlite3_backup_finish(v2);
EOF
```

### G.6 Multi-region (not applicable)

- **Not applicable**: Single-file embedded database.
- **Workarounds**: 
  - Replicate to cloud object storage (S3, GCS) as backup.
  - Use `sqlite3_export` to dump SQL; import into cloud DB (Postgres/MySQL) in another region.

## H. Resource Utilization & Cost Optimization

### H.1 Over-provisioned detection

- **Signal**: `memory_limit` far above actual usage (e.g., 1 GB set, actual < 50 MB); `cache_size` much larger than working set; `threads` >> CPU cores.
- **Exact check**: `PRAGMA memory_limit;` / `PRAGMA cache_size;` / `lscpu | grep '^CPU(s):'`.
- **Threshold**: `memory_limit` > 2× actual peak usage; `cache_size` > 2× working set size; `threads` > 2× core count.

### H.2 Under-provisioned detection

- **Signal**: Frequent disk I/O during reads; `SQLITE_BUSY` timeouts; query latency > expected; `temp_store` spilling to disk.
- **Exact check**: `PRAGMA cache_size;` (increase if many disk reads); `PRAGMA temp_store;` (switch to `MEMORY`); OS `iostat` during queries.
- **Threshold**: `cache_size` < 5 MB with frequent full scans; `temp_store = FILE` with large sort/spill; `memory_limit` causing OOM.

### H.3 Right-sizing procedure

1. **Start with defaults** for new application.
2. **Run typical workload** with `PRAGMA cache_size = -10000;` and `PRAGMA threads = auto;`.
3. **Monitor**:
   - Disk I/O (e.g., `iostat -xz 1` during query runs).
   - Memory usage (`top` / `psutil` for process RSS).
   - Query latency (with `EXPLAIN QUERY PLAN`).
   - `SQLITE_BUSY` count (via `sqlite3_busy_timeout` callback or log).
4. **Adjust**:
   - Increase `cache_size` (more negative) if disk I/O high and RAM available.
   - Decrease `cache_size` if memory pressure.
   - Set `threads` to `auto` or a value ≤ core count.
   - Set `temp_store = MEMORY` if data < 100 MB and RAM ample.
   - Set `memory_limit` to cap worst-case (64–256 MB typical).
5. **Validate** after each change; re-run workload 24 hours (or representative sample).

### H.4 Idle detection and auto-suspend / pause / scale-to-zero

- **Not applicable**: SQLite is embedded; the process always runs.
- **Application-level**: Close database connection when idle ( `sqlite3_close()` ).
- **Process management**: Use process manager (systemd, Docker restart policy) to stop/start the app as needed.
- **No server-side suspend**: The database file persists; no "pause" concept.

### H.5 Autoscaling options

- **Not applicable**: No server; no multi-node cluster.
- **Application-level**: Scale out by running multiple app instances each with their own SQLite file; use file-based locking or message queue for coordination.
- **Hybrid**: Use SQLite for local cache; primary data in networked DB (Postgres/MySQL).

### H.6 Workload isolation

- **Per-database file**: Each workload gets its own `*.db` file; no shared-state contention.
- **Different `memory_limit`**: Different app processes can have different caps.
- **WAL mode isolation**: Each database has its own WAL file; no cross-process interference unless sharing the same file.

### H.7 Query cost controls

- **`LIMIT`**: Always cap result set size; prevents unbounded scans.
- **`WHERE` clause selectivity**: Indexable columns reduce scanned rows.
- **Avoid `OR`**: Prefer `UNION ALL`; optimizer may not optimize `OR` across columns.
- **Prepared statements**: Reuse `sqlite3_stmt*` to avoid re-parse and planning overhead.

### H.8 "Waste Hunt" checklist (10–15 concrete checks)

- [ ] `memory_limit` is set to 64–256 MB to prevent OOM in embedded context.
- [ ] `threads` is set to `auto` or a value ≤ CPU core count; >4 yields diminishing returns.
- [ ] `temp_store` is `MEMORY` for data < 100 MB; `FILE` for larger datasets.
- [ ] `mmap_size` is 256–512 MB for databases > 100 MB; 0 if on r/o media or no mmap support.
- [ ] `cache_size` is -10000 to -50000 (10–50 MB) for typical workloads; adjust based on working set size.
- [ ] `journal_mode` is `WAL` for any multi-process or concurrent-read scenario; `DELETE` for single-process embedded.
- [ ] `synchronous` is `NORMAL` for production; `FULL` only if data integrity is paramount.
- [ ] `automatic_index` is `ON` if SQLite 2.29+; `OFF` if manual index preferred.
- [ ] `page_size` is 4096 (default); avoid changing after data creation.
- [ ] No OOM crashes or excessive disk spills observed in production run; if yes, re-tune `memory_limit`/`temp_store`.
- [ ] `busy_timeout` is set to 1000–5000 ms for concurrent access; not `0`.
- [ ] WAL checkpoint runs periodically (e.g., every 1000 writes or via cron); WAL file not growing unbounded.
- [ ] mmap does not cause address-space conflicts (check `top` / `ps` for virtual size anomalies).
- [ ] `cache_size` not so large that it pressures OS page cache; typical 10–50 MB per active database.
- [ ] No `SQLITE_BUSY` timeouts > 5 sec in logs; if yes, increase `busy_timeout` or reduce lock contention.
- [ ] Database file size is reasonable; `max_page_count` set if needed (default 1 << 31 pages ≈ 512 TB).

### H.9 Cost-saving settings and trade-offs

- **`memory_limit` lower** = less RAM risk, but potential OOM crashes if set too low. Trade-off: safety vs performance.
- **`cache_size` lower** = less memory pressure, but more disk I/O and slower reads. Trade-off: memory availability vs query speed.
- **`threads = 1`** = minimal CPU, but serial scans for large tables. Trade-off: parallelism vs simplicity.
- **`journal_mode = DELETE`** = simpler, less disk overhead, but concurrent access blocked. Trade-off: simplicity vs concurrency.
- **`synchronous = OFF`** = fastest writes, but risk of corruption on power loss. Trade-off: speed vs durability.
- **`automatic_index = ON`** = less manual tuning, but slight write overhead for index maintenance. Trade-off: convenience vs minor write penalty.
- **`mmap_size` larger** = faster reads, but may consume address space; not supported on all filesystems. Trade-off: read speed vs compatibility.
- **`temp_store = MEMORY`** = faster temp ops, but consumes RAM. Trade-off: temp speed vs RAM availability.

### H.10 Network/egress cost notes

- **Not applicable**: SQLite is embedded, no network data transfer.
- **Workarounds**: 
  - Export to CSV/JSON for transfer; compression reduces size.
  - Attach remote database via `ATTACH DATABASE 'path';` — still local file.
  - Use `sqlite3_export` to dump SQL for migration to cloud DB.

## I. Security & Access Management

### I.1 Authentication

- **No built-in authentication**: SQLite relies on OS file permissions. No username/password within the file.
- **OS-level**: Read/write permissions on `*.db` file determine access. `chmod 600` for restricted access.
- **Linux permissions**: `chown sqlite:sqlite mydb.db;` — run as specific user.
- **No network authentication**: All connections are local to the process; no TLS/SQLnet equivalent.

### I.2 Authorization / RBAC

- **No role system**: No GRANT/REVOKE inside SQLite.
- **OS-level RBAC**: File permissions (`r`, `w`, `x`) on the database file.
- **Application-level**: Enforce permissions in app code; check user role before SQL execution.
- **Row-level security**: Not natively supported; implement via `WHERE` clauses or VPD-like patterns in app code.

### I.3 Encryption at rest

- **No built-in TDE**: SQLite does not encrypt data at rest.
- **Third-party encryption**: `sqlcipher` — AES-256 encryption; transparent encryption plugin.
  ```bash
  -- Install sqlcipher
  brew install sqlcipher
  
  -- Open encrypted database
  sqlite3 encrypted.db "PRAGMA key='mysecret';"
  
  -- Create encrypted DB
  sqlite3 encrypted.db "PRAGMA key='mysecret'; CREATE TABLE t (x INT);"
  ```
- **VFS hook**: Custom VFS can encrypt/decrypt on read/write; requires compilation.

### I.4 Encryption in transit

- **Not applicable**: SQLite has no network protocol; all communication is intra-process.
- **Workarounds**: 
  - Use TLS-enabled middleware (e.g., gRPC, HTTPS) that sits between app and DB.
  - Export data over encrypted channel (SSH tunnel) if remote access needed.

### I.5 Secret management integration

- **No native secret storage**: SQLite has no keyring integration.
- **Workarounds**: 
  - Use `sqlcipher` with key derived from OS keyring or environment variable.
  - Application passes decryption key at open time; never hard-coded in SQL.
  - Use `PRAGMA key` via CLI argument or env var; restrict file permissions.

### I.6 Network restrictions/IP allowlists

- **Not applicable**: No network listener; port 0 (local only).
- **Workarounds**: 
  - File-system permissions are the only access control.
  - Run app in sandbox (Docker, Firejail) to restrict file access.
  - Use container orchestration security (pod security policies) to limit db file access.

### I.7 Audit logging

- **No built-in audit**: SQLite does not log queries or access.
- **Workarounds**: 
  - Application-level logging: log every `SELECT`/`INSERT`/`UPDATE`/`DELETE` in app code.
  - Trigger-based logging: `CREATE TRIGGER audit_log AFTER INSERT ON t BEGIN ... END;`
  - OS-level auditing: `auditd` on Linux; file access monitoring.
  - Third-party: `sqlcipher` audit logs, custom VFS.

### I.8 Data masking / column-level security

- **No native masking**: No `MASK WITH FUNCTION` or VPD equivalent.
- **Workarounds**: 
  - Store sensitive data encrypted (see §I.3); decrypt in app code.
  - Use `UPDATE` to replace sensitive columns with masked values after query.
  - Application-layer filtering: only select non-sensitive columns per user role.

### I.9 Backup encryption

- **No native backup encryption**: `sqlite3_backup_step` copies raw bytes.
- **Workarounds**: 
  - Encrypt backup file at OS level (`gpg -c backup.db`).
  - Use `sqlcipher` — backup is already encrypted (AES-256).
  - Post-backup: `gpg --symmetric backup.db.bak`.

### I.10 Privilege analysis

- **No privilege system**: No `SELECT ANY TABLE`, `CREATE USER`, etc.
- **Osmond**: Only OS file permissions matter.
- **Workarounds**: 
  - Enforce access in application code.
  - Use OS-level `chmod`/`chown` to restrict who can read/write the `.db` file.
  - For multi-tenant apps: separate `.db` file per tenant.

## J. Monitoring & Observability

### J.1 System views / tables / commands

```bash
-- Show all PRAGMAs
sqlite3 mydb.db "PRAGMA;"

-- Check journal mode
sqlite3 mydb.db "PRAGMA journal_mode;"

-- Check page size
sqlite3 mydb.db "PRAGMA page_size;"

-- Check cache size (returns negative value)
sqlite3 mydb.db "PRAGMA cache_size;"

-- Check temp store
sqlite3 mydb.db "PRAGMA temp_store;"

-- Check memory limit
sqlite3 mydb.db "PRAGMA memory_limit;"

-- Check threads
sqlite3 mydb.db "PRAGMA threads;"

-- Check busy timeout
sqlite3 mydb.db "PRAGMA busy_timeout;"

-- Show query plan
sqlite3 mydb.db "EXPLAIN QUERY PLAN SELECT * FROM t WHERE x = 1;"

-- Run ANALYZE
sqlite3 mydb.db "ANALYZE;"

-- Check database integrity
sqlite3 mydb.db "PRAGMA integrity_check;"

-- Check WAL state
sqlite3 mydb.db "PRAGMA wal_checkpoint(TRUNCATE);"
```

### J.2 Key metrics: what "bad" looks like

| Metric | Good | Bad | How to check |
|---|---|---|---|
| `cache_size` vs working set | Cache > working set (few disk reads) | Cache << working set (every read hits disk) | `PRAGMA cache_size;` + `iostat` during queries |
| `memory_limit` vs usage | Usage < limit (margin > 20%) | Usage approaching limit (risk OOM) | `top` / `psutil` process RSS vs `PRAGMA memory_limit;` |
| `threads` vs CPU | threads ≤ core count | threads >> core count (context-switch overhead) | `lscpu | grep '^CPU(s):'` vs `PRAGMA threads;` |
| `SQLITE_BUSY` count | < 1% of transactions | > 5% (lock contention) | Application logs; `busy_handler` callback |
| `temp_store` | `MEMORY` with small data | `FILE` with large sorts (disk spills) | `PRAGMA temp_store;` + query plan analysis |
| `mmap_size` vs file | mmap ≤ file size, no issues | mmap > file or address-space conflicts | `top` virtual size; `PRAGMA mmap_size;` |
| `integrity_check` | Returns `ok` | Returns `error` (corruption) | `PRAGMA integrity_check;` |

### J.3 Top 15 monitoring queries/commands

```bash
-- Show all PRAGMAs (baseline)
sqlite3 mydb.db "PRAGMA;"

-- Check integrity
sqlite3 mydb.db "PRAGMA integrity_check;"

-- Check journal mode
sqlite3 mydb.db "PRAGMA journal_mode;"

-- Check cache size
sqlite3 mydb.db "PRAGMA cache_size;"

-- Check temp store
sqlite3 mydb.db "PRAGMA temp_store;"

-- Check memory limit
sqlite3 mydb.db "PRAGMA memory_limit;"

-- Check threads
sqlite3 mydb.db "PRAGMA threads;"

-- Check busy timeout
sqlite3 mydb.db "PRAGMA busy_timeout;"

-- Show query plan
sqlite3 mydb.db "EXPLAIN QUERY PLAN SELECT * FROM sales WHERE amount > 1000;"

-- Run ANALYZE
sqlite3 mydb.db "ANALYZE;"

-- Check WAL checkpoint
sqlite3 mydb.db "PRAGMA wal_checkpoint(TRUNCATE);"

-- Count BUSY errors in application log
grep -c "SQLITE_BUSY" /var/log/app.log

-- Check database size (pages × page_size)
sqlite3 mydb.db "PRAGMA page_count;"  -- × PRAGMA page_size;

-- List all tables and indexes
sqlite3 mydb.db ".tables"
sqlite3 mydb.db ".indices"
```

### J.4 Integration: Prometheus exporter, Grafana, OpenTelemetry, Datadog

- **No native metrics endpoint**: SQLite has no HTTP/metrics server.
- **Workarounds**: 
  - Custom exporter: shell script that runs `PRAGMA;` queries and exposes via HTTP.
  - `node-exporter` `sqlite3` collector (community).
  - Application-level metrics: track `busy_timeout`, `cache_size`, query latency in app metrics.
  - `Prometheus Node Exporter` `sqlite3` metrics (if available in your Linux distro).
  - `Grafana` direct file monitoring via `logcli` or `tail` for SQLite logs.

### J.5 Top 15 monitoring queries/commands

(See §J.3 — same commands listed for quick reference)

### J.6 AWR (Automatic Workload Repository)

- **Not applicable**: SQLite has no AWR or automatic statistics collection.
- **Workarounds**: 
  - Manual `ANALYZE` after large loads.
  - Application-level logging of query plans and execution times.
  - `EXPLAIN QUERY PLAN` run periodically; store results for trend analysis.

### J.7 ORA‑error diagnostics (not applicable; SQLite errors)

- **SQLITE_BUSY**: Lock contention; increase `busy_timeout` or reduce concurrent writers.
- **SQLITE_IOERR**: Disk I/O error; check disk health, `temp_store`/`cache_size`.
- **SQLITE_CORRUPT**: Database corruption; run `PRAGMA integrity_check;` and restore from backup.
- **SQLITE_NOMEM**: Out of memory; increase `memory_limit` or reduce `cache_size`.
- **SQLITE_READONLY**: Database file read-only; check file permissions, `mmap_size` conflicts.
- **SQLITE_CONSTRAINT**: Constraint violation (UNIQUE, CHECK, FOREIGN KEY).

### J.8 Common monitoring mistakes

- **Expecting HTTP metrics**: SQLite has no built-in metrics endpoint.
- **Ignoring `SQLITE_BUSY`**: Lock contention ignored; application errors.
- **Setting `cache_size` too large**: Memory pressure; OOM on multi-app process.
- **`threads` too high**: Context-switch overhead; slower queries.
- **No `integrity_check` after crashes**: Corruption may go undetected.
- **Ignoring `temp_store`**: Disk spills cause latency; monitor for large sorts.

## K. Maintenance & Administration

### K.1 Backup and restore

- **File copy** (best-effort, consistent if no writer):
  ```bash
  cp mydb.db mydb.db.bak
  ```
- **WAL-aware backup**:
  ```bash
  sqlite3 mydb.db <<'EOF'
  PRAGMA wal_checkpoint(TRUNCATE);
  EOF
  cp mydb.db mydb.db.bak
  ```
- **Incremental backup via Backup API**:
  ```bash
  sqlite3 backup.db <<'EOF'
  sqlite3 *v2 = sqlite3_open("backup.db", 0);
  sqlite3 *c1 = sqlite3_open("mydb.db", 0);
  sqlite3_backup *b = sqlite3_backup_open(v2, c1);
  sqlite3_backup_step(b, -1);   -- copy all pages
  sqlite3_backup_finish(b);
  sqlite3_close(v2);
  sqlite3_close(c1);
  EOF
  ```
- **Point-in-time recovery**: Not natively supported; relies on file-level snapshots or WAL archival.
- **Export via SQL**: `sqlite3 mydb.db .dump > dump.sql` — full SQL export for reimport.

### K.2 Migration tools

- **SQLite → PostgreSQL**: Use `sqlite3` `.dump` → `psql`; modify types (SQLite affinity vs PostgreSQL types). Tools: `sqldiff`, `etlware`, custom scripts.
- **SQLite → MySQL**: Similar; `.dump` → `mysql`; note affinity differences (TEXT vs VARCHAR).
- **SQLite → SQL Server**: `.dump` → `sqlcmd`; identity columns, type mapping.
- **SQLite → BigQuery / Snowflake**: Export CSV/JSON; use cloud loader (`bq load`, `snowflake COPY`).
- **SQLite → DuckDB**: Direct attach; `ATTACH DATABASE 'mydb.db';` or export `.duckdb` format.

### K.3 Schema‑migration tooling

- **`sqlite3` `.dump` / `.restore`**: Export all schema + data as SQL; import to target.
- **`sqldiff`**: Compare two SQLite databases; show differences.
- **`AlterTable`**: SQLite supports limited ALTER (ADD COLUMN, rename column). `DROP COLUMN` not supported directly; use new table + data copy.
- **`migration scripts`**: Write up/down SQL scripts; apply via `sqlite3 db.db < migration.sql`.

### K.4 Index and stats maintenance

- **No REINDEX**: Use `CREATE INDEX ... IF NOT EXISTS` / `DROP INDEX` manually.
- **`ANALYZE`**: Re-run after large DML to update planner statistics.
- **`PRAGMA integrity_check`**: Verify database after structural changes.
- **Index bloat**: No automatic reclamation; `DROP INDEX` removes it; consider `SQLITE_FCNTL_PRAGMA` for advanced.

### K.5 Cleanup / archival

- **`VACUUM`**: Reclaims free space; rewrites database without gaps.
  ```sql
  VACUUM;  -- rewrites entire database; may take time
  ```
- **`VACUUM INTO`** (since 3.27.0): Creates new database with vacuumed pages.
  ```sql
  VACUUM INTO 'new_vacuumed.db';  -- creates new file, original unchanged
  ```
- **`PRAGMA page_count`**: Shows page count; combined with `page_size` gives total size.
- **Drop unused indexes**: `DROP INDEX idx_name;`
- **Archive old data**: Move to separate DB file; `ATTACH DATABASE` + `DETACH`.

### K.6 Health‑check script

```bash
#!/bin/bash
# Quick health check for SQLite Database
DB="/path/to/mydb.db"

# Check file exists
if [ ! -f "$DB" ]; then
  echo "ERROR: Database file not found: $DB"
  exit 1
fi

# Check database integrity
RESULT=$(sqlite3 "$DB" "PRAGMA integrity_check;")
if [ "$RESULT" != "ok" ]; then
  echo "ERROR: Database integrity check failed: $RESULT"
  exit 1
fi

# Show key PRAGMAs
echo "=== Key PRAGMAs ==="
sqlite3 "$DB" "PRAGMA journal_mode;"
sqlite3 "$DB" "PRAGMA cache_size;"
sqlite3 "$DB" "PRAGMA memory_limit;"
sqlite3 "$DB" "PRAGMA threads;"
sqlite3 "$DB" "PRAGMA temp_store;"

# Check page count and size
echo "=== Size ==="
PAGE_SIZE=$(sqlite3 "$DB" "PRAGMA page_size;")
PAGE_COUNT=$(sqlite3 "$DB" "PRAGMA page_count;")
echo "Page size: $PAGE_SIZE bytes"
echo "Page count: $PAGE_COUNT"
echo "Estimated size: $((PAGE_SIZE * PAGE_COUNT)) bytes ($((PAGE_SIZE * PAGE_COUNT / 1024 / 1024)) MB)"

# Run a simple query
QUERY_RESULT=$(sqlite3 "$DB" "SELECT COUNT(*) FROM mytable;")
echo "=== Row count: $QUERY_RESULT ==="

echo "SQLite health check passed"
exit 0
```

### K.7 Upgrade paths (major vs minor)

- **Minor version** (e.g. 3.40 → 3.45): New features, bug fixes, performance improvements. Backward-compatible file format. Read databases from older versions; write may require upgrade.
- **Major version jumps** (e.g. 3.35 → 3.40+): New JSON1, FTS5, RTREE, auto-index. File format generally compatible; may need `PRAGMA` adjustments.
- **Upgrade procedure**: 
  1. Backup database file.
  2. Replace `sqlite3` binary (package manager or source).
  3. Open existing database with new version; verify `PRAGMA integrity_check;` succeeds.
  4. Re-run `ANALYZE;` if query plans change.
- **Compatibility**: Databases created by SQLite 3.35+ are readable in 3.45+. Some `PRAGMA` defaults may differ.

### K.8 Patch management

- **No "patches" for SQLite**: New versions released on roughly quarterly schedule.
- **Version check**: `sqlite3 --version;` or `SELECT sqlite_version();`
- **Security advisories**: Monitor [SQLite security page](https://www.sqlite.org/security.html) for CVEs.
- **Rolling upgrade**: Replace binary; existing databases continue to work read-only; write operations use new format/feature set.
- **Distribution**: System packages (`apt`, `brew`, `yum`) usually update automatically; bundling `sqlite3.c` in app gives full control.

## L. Extensions, Plugins & Ecosystem

| Name | Category | Purpose | Install | License | Compatibility | Maintained |
|---|---|---|---|---|---|---|
| `sqlcipher` | Encryption | AES-256 transparent encryption; TDE for SQLite | `brew install sqlcipher` / source compile | BSD/MPL | 3.7.0+ | Active |
| `FTS5` | Full-text search | `CREATE VIRTUAL TABLE ... USING fts5(...)` | Built-in (compile-time) | Public domain | 3.9.0+ | Active |
| `RTREE` | Geospatial | `CREATE VIRTUAL TABLE ... USING rtree(...)` | Built-in (compile-time) | Public domain | 3.7.0+ | Active |
| `JSON1` | JSON functions | `json_extract()`, `json_object()`, `json_array()` | Built-in (compile-time) | Public domain | 3.9.0+ | Active |
| `REGEXP` | Regex matching | `REGEXP` operator (alternative to `LIKE`) | Loadable extension | Public domain | 3.33.0+ | Active |
| `Parquet` | Columnar read | Read Parquet files via `read_parquet()` | Loadable extension | Apache 2.0 | 3.38.0+ | Active |
| `Delta Lake` | Table format | Delta Lake transaction semantics | External (LakeFS, etc.) | — | — | — |

### L.1 sqlcipher installation

```bash
-- macOS
brew install sqlcipher

-- From source (any OS)
./configure --enable-sqlcipher
make
make install

-- Open/create encrypted database
sqlite3 encrypted.db "PRAGMA key='mysecret';"
sqlite3 encrypted.db "PRAGMA key='mysecret'; CREATE TABLE t (x INT);"

-- Verify encryption
sqlite3 encrypted.db "PRAGMA key='mysecret'; SELECT * FROM t;"  -- works
sqlite3 encrypted.db "SELECT * FROM t;"  -- fails without key
```

### L.2 Extension lifecycle

- **Built-in** (FTS5, RTREE, JSON1, REGEXP): Always available if compiled into `sqlite3` binary. Most pre-built binaries include them.
- **Loadable extensions** (sqlcipher, Parquet): Must be compiled as `.so`/`.dll` and loaded via `LOAD extension;` or `-load` CLI flag.
- **De‑installation**: Remove `.so`/`.dll`; built-in extensions cannot be removed without recompiling SQLite.

### L.3 Popular add‑on packages

- **Python**: `pysqlite3` / `sqlite3` (built-in); `apsw` (SQLite Wrapper, richer API).
- **Node.js**: `better-sqlite3` (native addon, faster); `sql.js` (in‑browser JS implementation).
- **R**: `RSQLite` package; `DBI` interface.
- **Go**: `modernc.org/sqlite` (CGO-based); `github.com/mattn/go-sqlite3` (CGO).
- **Rust**: `rusqlite` (bindings to libsqlite3); `sqlx` (ORM + query builder).

## M. Workload Profiles (Production-Ready Configurations)

### M.1 Local dev

| Assumption | Value |
|---|---|
| Data size | < 100 MB |
| Users | 1–5 (single process) |
| `memory_limit` | Unlimited (0) |
| `threads` | 1 |
| `temp_store` | `DEFAULT` |
| `mmap_size` | 0 |
| `cache_size` | -2000 (~2 MB) |
| `journal_mode` | `DELETE` |
| `synchronous` | `FULL` |
| `automatic_index` | `OFF` |

**PRAGMA snippet (open):**
```bash
sqlite3 mydb.db <<'EOF'
PRAGMA journal_mode=DELETE;
PRAGMA synchronous=FULL;
PRAGMA automatic_index=OFF;
PRAGMA cache_size=-2000;
PRAGMA temp_store=DEFAULT;
EOF
```

### M.2 Small app

| Assumption | Value |
|---|---|
| Data size | 100 MB – 1 GB |
| Users | 1–10 (single process, multi-threaded) |
| `memory_limit` | 64 MB |
| `threads` | 2 |
| `temp_store` | `MEMORY` |
| `mmap_size` | 128 MB |
| `cache_size` | -10000 (~10 MB) |
| `journal_mode` | `WAL` |
| `synchronous` | `NORMAL` |
| `automatic_index` | `ON` |

**PRAGMA snippet (open):**
```bash
sqlite3 mydb.db <<'EOF'
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA automatic_index=ON;
PRAGMA memory_limit=64000000;  -- 64 MB
PRAGMA threads=2;
PRAGMA cache_size=-10000;        -- 10 MB
PRAGMA temp_store=MEMORY;
PRAGMA mmap_size=134217728;      -- 128 MB
EOF
```

### M.3 Medium app

| Assumption | Value |
|---|---|
| Data size | 1 GB – 10 GB |
| Users | 10–50 (single process, thread-pool) |
| `memory_limit` | 128 MB |
| `threads` | 4 |
| `temp_store` | `MEMORY` (if data fits) else `FILE` |
| `mmap_size` | 256 MB |
| `cache_size` | -50000 (~50 MB) |
| `journal_mode` | `WAL` |
| `synchronous` | `NORMAL` |
| `automatic_index` | `ON` |

**PRAGMA snippet (open):**
```bash
sqlite3 mydb.db <<'EOF'
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA automatic_index=ON;
PRAGMA memory_limit=134217728;  -- 128 MB
PRAGMA threads=4;
PRAGMA cache_size=-50000;         -- 50 MB
PRAGMA temp_store=MEMORY;
PRAGMA mmap_size=268435456;       -- 256 MB
EOF
```

### M.4 High-throughput

| Assumption | Value |
|---|---|
| Data size | 10 GB – 100 GB |
| Users | 50–200 (single process, concurrent queries) |
| `memory_limit` | 256 MB |
| `threads` | 8 |
| `temp_store` | `FILE` (large sorts) |
| `mmap_size` | 512 MB |
| `cache_size` | -100000 (~100 MB) |
| `journal_mode` | `WAL` |
| `synchronous` | `NORMAL` |
| `automatic_index` | `ON` |

**PRAGMA snippet (open):**
```bash
sqlite3 mydb.db <<'EOF'
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA automatic_index=ON;
PRAGMA memory_limit=268435456;  -- 256 MB
PRAGMA threads=8;
PRAGMA cache_size=-100000;       -- 100 MB
PRAGMA temp_store=FILE;
PRAGMA mmap_size=536870912;      -- 512 MB
EOF
```

### M.5 Read-heavy

| Assumption | Value |
|---|---|
| Data size | 10 GB – 100 GB |
| Users | Multiple readers; few writers |
| `memory_limit` | 128 MB |
| `threads` | 4 |
| `temp_store` | `MEMORY` |
| `mmap_size` | 512 MB |
| `cache_size` | -100000 (~100 MB) |
| `journal_mode` | `WAL` |
| `synchronous` | `NORMAL` |
| `automatic_index` | `ON` |

**PRAGMA snippet (open):**
```bash
sqlite3 mydb.db <<'EOF'
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA automatic_index=ON;
PRAGMA memory_limit=134217728;  -- 128 MB
PRAGMA threads=4;
PRAGMA cache_size=-100000;       -- 100 MB
PRAGMA temp_store=MEMORY;
PRAGMA mmap_size=536870912;      -- 512 MB
EOF
```

### M.6 Write-heavy

| Assumption | Value |
|---|---|
| Data size | 1 GB – 100 GB |
| Users | 1–5 writers; many readers |
| `memory_limit` | 64 MB |
| `threads` | 2 |
| `temp_store` | `FILE` |
| `mmap_size` | 0 (write-optimized) |
| `cache_size` | -10000 (~10 MB) |
| `journal_mode` | `WAL` |
| `synchronous` | `FULL` |
| `automatic_index` | `ON` |

**PRAGMA snippet (open):**
```bash
sqlite3 mydb.db <<'EOF'
PRAGMA journal_mode=WAL;
PRAGMA synchronous=FULL;
PRAGMA automatic_index=ON;
PRAGMA memory_limit=67108864;   -- 64 MB
PRAGMA threads=2;
PRAGMA cache_size=-10000;        -- 10 MB
PRAGMA temp_store=FILE;
PRAGMA mmap_size=0;
EOF
```

### M.7 Analytics

| Assumption | Value |
|---|---|
| Data size | 100 GB – 1 TB |
| Users | 1–20 ad‑hoc analytical queries |
| `memory_limit` | 512 MB |
| `threads` | 8 |
| `temp_store` | `FILE` (large sorts) |
| `mmap_size` | 512 MB |
| `cache_size` | -200000 (~200 MB) |
| `journal_mode` | `WAL` |
| `synchronous` | `NORMAL` |
| `automatic_index` | `ON` |

**PRAGMA snippet (open):**
```bash
sqlite3 mydb.db <<'EOF'
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA automatic_index=ON;
PRAGMA memory_limit=536870912;  -- 512 MB
PRAGMA threads=8;
PRAGMA cache_size=-200000;       -- 200 MB
PRAGMA temp_store=FILE;
PRAGMA mmap_size=536870912;      -- 512 MB
EOF
```

> **Note**: These profiles are **starting points to be validated with workload testing**, not optimal values. Adjust based on actual query patterns, data distribution, and hardware.

## N. Troubleshooting & Anti-Patterns

### N.1 Connection exhaustion / SQLITE_BUSY

- **Symptom**: `SQLITE_BUSY` returned; application retries or fails.
- **Diagnose**: Check `PRAGMA busy_timeout;` (default 0). Observe `SQLITE_BUSY` count in application logs.
- **Root causes**: 
  - No `busy_timeout` set; immediate return if locked.
  - Multiple writers in WAL mode without retry logic.
  - Long-running transaction holding read lock.
- **Fix**: Set `PRAGMA busy_timeout = 5000;` (5 sec); ensure transactions are short; use `WAL` mode for concurrent readers.
- **Prevent**: Always set `busy_timeout` ≥ 1000 ms in production; design app to retry on `SQLITE_BUSY`.

### N.2 High memory usage / OOM

- **Symptom**: Process RSS grows unbounded; OOM killer or `SQLITE_NOMEM`.
- **Diagnose**: `PRAGMA memory_limit;` vs process RSS (`top` / `psutil`). Check `cache_size` value vs working set.
- **Root causes**: 
  - `cache_size` too large for available RAM.
  - `memory_limit` too high or unset (0 = unlimited).
  - Large result sets without `LIMIT`.
  - `mmap_size` consuming address space.
- **Fix**: Lower `cache_size` (less negative); set `memory_limit` to cap (64–256 MB); add `LIMIT` to queries; reduce `mmap_size`.
- **Prevent**: Right-size memory PRAGMAs during install; monitor RSS after deploy.

### N.3 Database corruption

- **Symptom**: `PRAGMA integrity_check` returns `error`; data reads wrong; app crashes.
- **Diagnose**: `sqlite3 mydb.db "PRAGMA integrity_check;"`. Check OS disk health (`smartctl`, `dmesg`).
- **Root causes**: 
  - Power loss during write (`synchronous = OFF`).
  - Filesystem corruption.
  - Bug in SQLite version; concurrent write without WAL.
- **Fix**: 
  - Restore from last backup.
  - Run `PRAGMA integrity_check;` after any crash.
  - If corruption in WAL: `PRAGMA wal_checkpoint(TRUNCATE);` then `integrity_check`.
  - For `sqlcipher`: rotate key, re-encrypt.
- **Prevent**: 
  - `synchronous = NORMAL` or `FULL` (never `OFF` in production).
  - Regular backups.
  - Clean shutdown (SIGTERM handler calls `sqlite3_close`).

### N.4 OOM during large query

- **Symptom**: Query aborts with `SQLITE_NOMEM`; process killed.
- **Diagnose**: Check `PRAGMA memory_limit;` — is it too low for the query's intermediate results? Check `cache_size` and working set.
- **Root causes**: 
  - `memory_limit` set too low for query's scratch memory needs.
  - Large `IN` clause or `JOIN` producing many intermediate rows.
  - `temp_store = MEMORY` with data > `memory_limit`.
- **Fix**: 
  - Increase `memory_limit` temporarily for the query.
  - Add `LIMIT` to cap result set.
  - Switch `temp_store = FILE` for large sorts.
  - Reduce `cache_size` if RAM is pressured.
- **Prevent**: Right-size `memory_limit` based on query patterns; avoid unbounded result sets.

### N.5 Lock contention / deadlock

- **Symptom**: `SQLITE_BUSY` recurring; applications waiting long; apparent deadlock.
- **Diagnose**: Check `busy_timeout`; observe which connections hold locks; use `PRAGMA lock_status;` (if compiled with `SQLITE_ENABLE_LOCK_STATUS`).
- **Root causes**: 
  - Multiple writers without `busy_timeout`/retry.
  - Long transaction holding read lock in `DELETE` journal mode.
  - Two connections updating same page.
- **Fix**: 
  - Set `busy_timeout = 5000;` and retry on `SQLITE_BUSY`.
  - Use `WAL` mode for concurrent readers + one writer.
  - Keep transactions short; commit frequently.
  - Access objects in consistent order across transactions.
- **Prevent**: 
  - Design transaction flow with lock ordering.
  - Use `WAL` mode for read-heavy workloads.
  - Test concurrency patterns before production deploy.

### N.6 Stale ANALYZE leading to bad plans

- **Symptom**: Optimizer chooses full table scan instead of index; query slow.
- **Diagnose**: `EXPLAIN QUERY PLAN` — check access method; re-run `ANALYZE;` and observe plan change.
- **Root causes**: 
  - `ANALYZE` not run after large DML loads.
  - Skewed data distribution; `ANALYZE SAMPLE` not representative.
  - Table modified significantly since last `ANALYZE`.
- **Fix**: 
  - `ANALYZE;` after any bulk INSERT/UPDATE/DELETE.
  - `ANALYZE;` with `FULL` option for skewed data: `ANALYZE FULL;` (scans all rows).
  - Use `WHERE` clause columns that are indexed for best plan choice.
- **Prevent**: 
  - Schedule `ANALYZE` as part of deployment pipeline.
  - Run `ANALYZE` after any schema or data change > 10% of rows.

### N.7 Overusing `SELECT *`

- **Symptom**: High memory/CPU; large result sets; slow transfer.
- **Diagnose**: `EXPLAIN QUERY PLAN` — check for full scan; application profiling; query latency.
- **Root causes**: Lazy querying habit; ORM default; not reviewing needed columns.
- **Fix**: Always specify `SELECT col1, col2, ...`; use `LIMIT` to cap rows.
- **Prevent**: Team standard: "explicit columns only"; code linter rule; query builder that forces listing.

### N.8 Index usage degeneration

- **Symptom**: Index not used; full table scan; query slow.
- **Diagnose**: `EXPLAIN QUERY PLAN` — check access method; `PRAGMA index_list(table_name);` — check indexing.
- **Root causes**: 
  - Function-based query without matching index.
  - `LIKE '%pattern%'` (leading wildcard) cannot use index.
  - `OR` across non-indexed columns.
  - Stale `ANALYZE`; optimizer picks scan over index.
- **Fix**: 
  - Ensure predicate matches index column (e.g., `WHERE col = val` not `WHERE UPPER(col) = UPPER(val)` unless function-based index).
  - Avoid `LIKE '%pattern%'`; use `LIKE 'pattern%'` or full‑text search (FTS5).
  - Re-run `ANALYZE;` if plan changed after data load.
  - Consider covering index including all selected columns.
- **Prevent**: 
  - Regular index maintenance; `ANALYZE` after loads.
  - Test new queries with `EXPLAIN QUERY PLAN` before deploying.

### N.9 `sqlcipher` key management

- **Symptom**: Cannot open encrypted database; `PRAGMA key` fails.
- **Diagnose**: Verify key string matches exactly; check `sqlcipher` version; ensure `PRAGMA key` was used at open time.
- **Root causes**: 
  - Key mismatch (case, whitespace).
  - Key used after `CREATE TABLE` instead of before.
  - Database not actually encrypted (opened without `PRAGMA key` first).
- **Fix**: 
  - Use exact key string; store in environment variable, not in code.
  - `PRAGMA key='mysecret';` must be first command after `sqlite3`.
  - Re-encrypt with new key if needed: `PRAGMA rekey='newkey';`
- **Prevent**: 
  - Store key in secure env var or OS keyring.
  - Always `PRAGMA key` as first command; never hard-code in SQL files.
  - Test open/close cycle during development.

### N.10 Missing `ANALYZE` after bulk loads

- **Symptom**: Query plans suboptimal after large INSERT/UPDATE/DELETE; full scan instead of index.
- **Diagnose**: `EXPLAIN QUERY PLAN` before and after `ANALYZE;`; compare plans.
- **Root causes**: 
  - `ANALYZE` not run after bulk data load.
  - Statistics stale; optimizer uses outdated cardinality estimates.
  - Table modified > 10% of rows since last `ANALYZE`.
- **Fix**: 
  - `ANALYZE;` immediately after bulk load.
  - `ANALYZE FULL;` for complete statistics (scans all rows).
  - Re-run `ANALYZE` periodically (e.g., weekly) for stable workloads.
- **Prevent**: 
  - Include `ANALYZE` step in migration/deployment scripts.
  - Automate `ANALYZE` as part of CI/CD pipeline for data-heavy apps.

## O. Quick Reference & Checklists

### O.1 Essential PRAGMA commands

```bash
-- Open database and set PRAGMAs
sqlite3 mydb.db <<'EOF'
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA automatic_index=ON;
PRAGMA cache_size=-10000;      -- 10 MB
PRAGMA temp_store=MEMORY;
PRAGMA mmap_size=134217728;    -- 128 MB
PRAGMA memory_limit=67108864;  -- 64 MB
PRAGMA threads=4;
PRAGMA busy_timeout=5000;      -- 5 seconds
EOF

-- Show all current PRAGMAs
sqlite3 mydb.db "PRAGMA;"

-- Check integrity
sqlite3 mydb.db "PRAGMA integrity_check;"

-- Check WAL checkpoint
sqlite3 mydb.db "PRAGMA wal_checkpoint(TRUNCATE);"
```

### O.2 Production readiness checklist

- [ ] `memory_limit` is set to 64–256 MB to prevent OOM in embedded context.
- [ ] `threads` is set to `auto` or a value ≤ CPU core count; >4 yields diminishing returns.
- [ ] `temp_store` is `MEMORY` for data < 100 MB; `FILE` for larger datasets.
- [ ] `mmap_size` is 256–512 MB for databases > 100 MB; 0 if on r/o media or no mmap support.
- [ ] `cache_size` is -10000 to -50000 (10–50 MB) for typical workloads; adjust based on working set size.
- [ ] `journal_mode` is `WAL` for any multi-process or concurrent-read scenario; `DELETE` for single-process embedded.
- [ ] `synchronous` is `NORMAL` for production; `FULL` only if data integrity is paramount.
- [ ] `automatic_index` is `ON` if SQLite 2.29+; `OFF` if manual index preferred.
- [ ] `page_size` is 4096 (default); avoid changing after data creation.
- [ ] No OOM crashes or excessive disk spills observed in production run; if yes, re-tune `memory_limit`/`temp_store`.
- [ ] `busy_timeout` is set to 1000–5000 ms for concurrent access; not `0`.
- [ ] WAL checkpoint runs periodically (e.g., every 1000 writes or via cron); WAL file not growing unbounded.
- [ ] mmap does not cause address-space conflicts (check `top` / `ps` for virtual size anomalies).
- [ ] `cache_size` not so large that it pressures OS page cache; typical 10–50 MB per active database.
- [ ] No `SQLITE_BUSY` timeouts > 5 sec in logs; if yes, increase `busy_timeout` or reduce lock contention.
- [ ] Database file size is reasonable; `max_page_count` set if needed (default 1 << 31 pages ≈ 512 TB).
- [ ] HTTPS/SSL not applicable; file‑system permissions are the only access control.
- [ ] TDE via `sqlcipher` if encryption at rest is required; backup encrypted with `gpg`.
- [ ] Auditing enabled via application‑level logging or trigger-based audit.
- [ ] Backup strategy in place (file copy + WAL checkpoint + incremental Backup API; verified restore).
- [ ] Health‑check script verified and running periodically.
- [ ] Patch plan in place (new SQLite version every ~6 months; test backward compatibility).
- [ ] `ANALYZE` run after any bulk DML load; statistics not stale.

### O.3 Commonly used tools

- **CLI**: `sqlite3`, `sqlite3 -readonly`, `sqlite3 .dump`, `sqlite3 .schema`, `sqlite3 VACUUM`
- **Backup**: `sqlite3` Backup API (`sqlite3_backup_open/step/finish`), `cp` (file copy), `gpg` (encrypt backup)
- **Extensions**: `sqlcipher` (AES-256 encryption), `FTS5` (full-text), `RTREE` (geospatial), `JSON1` (JSON functions), `REGEXP` (regex operator), `Parquet` (columnar read)
- **Language bindings**: Python `sqlite3` / `apsw`, Node.js `better-sqlite3` / `sql.js`, Go `modernc.org/sqlite` / `github.com/mattn/go-sqlite3`, Rust `rusqlite`, R `RSQLite`
- **Comparison tools**: `sqldiff` (compare two databases), `sqlite3compare` (community)
- **Visualizers**: `DB Browser for SQLite` (GUI), `sqlite3` output with `.headers on` / `.mode column`
- **Monitoring**: `PRAGMA;` queries, `EXPLAIN QUERY PLAN`, `ANALYZE`, `integrity_check`, `iostat`/`vmstat` for disk I/O, `top`/`psutil` for memory

## Sources

- SQLite Documentation: <https://www.sqlite.org/docs.html>
- SQLite Wiki: <https://www.sqlite.org/wiki/>
- SQLite By Example: <https://sqlitebyexample.com/>
- SQLite Performance Patterns: <https://sqliteperformance.com/>
- SQL As Understood By SQLite: <https://www.sqlite.org/lang.html>
- SQLite C Interface: <https://www.sqlite.org/c3ref/index.html>
- SQLite FTS5 Guide: <https://www.sqlite.org/fts5.html>
- SQLite Rtree Guide: <https://www.sqlite.org/rtree.html>
- SQLite JSON1 Extension: <https://www.sqlite.org/json1.html>
- SQLCipher Documentation: <https://sqlcipher.net/docs/>
- SQLite OSS Release Blog: <://blog.sqlite.org/>
- "SQLite in Production" Articles: Various (tales from embedded deployments)
- LWN.net SQLite Articles: <https://lwn.net/tag/sqlite/>
- Stack Overflow SQLite Tags: <https://stackoverflow.com/questions/tagged/sqlite>
# Oracle Database — Architecture, Configuration & Efficiency Guide

> Commands reference: [01-commands.md](01-commands.md)
> Versions covered: Oracle Database 12c Release 2 (12.2) through 23ai (23.1). Enterprise Edition focus; Standard Edition noted where differences. Last verified: 2026-12-10

## ⚡ Efficiency at a Glance

| Lever | What it saves | Type | Where configured | Section |
|---|---|---|---|---|
| SGA_TARGET / PGA_AGGREGATE_TARGET | Memory allocation; avoids sor/hash spills to temp; core sizing knob | Native | init.ora / spfile / ALTER SYSTEM | [E](#e-caching--resource-optimization) |
| PARALLEL_DEGREE_POLICY | Controls automatic degree of parallelism; prevents over‑parallelism hurting CPU | Native | init.ora / session ALTER SESSION | [F](#f-performance-tuning) |
| RESULT_CACHE_MAX_SIZE | Query result set caching; avoids re‑execution for repeated reads | Native | init.ora / session ALTER SESSION | [E](#e-caching--resource-optimization) |
| MEMORY_TARGET | Combined SGA + PGA target (11g/12c); replaces separate SGA/PGA targets | Native | spfile | [E](#e-caching--resource-optimization) |
| TEMP tablespace size / TEMP extent management | Avoids TEMP space errors; temp groups on fast SSD | Native | init.ora / ALTER TABLESPACE | [E](#e-caching--resource-optimization) |
| Resource Manager (CPU_PORTION, CPU_UTILIZATION) | CPU partitioning; prevents one workload from starving another | Native | init.ora / DBMS_RESOURCE_MANAGER | [F](#f-performance-tuning) |
| Index Advisor (DBMS_INDEX_ADVISOR) | Recommends indexes; avoids full table scans | Native | PL/SQL ad-hoc | [F](#f-performance-tuning) |
| Automatic Indexing (21c+ | Manual/Automatic mode) | Automatic index creation; reduces manual tuning | Native | 21c+ | [F](#f-performance-tuning) |
| SEC_MAX_FAILED_LOGIN_ATTEMPTS / PASSWORD_LOCK_TIME | Brute-force protection; lockout duration | Native | profiled profiles / ALTER PROFILE | [I](#i-security--access-management) |
| Auditing (Unified Auditing) | Security monitoring; minimal overhead vs fine‑grained redaction | Native | ENABLE AUDITING | [I](#i-security--access-management) |
| Transportable Tablespace / Data Pump | Fast migration; minimal downtime when moving data | Native | expdp/impdp | [K](#k-maintenance--administration) |
| PDB-level resource plans | Isolate workloads per container; prevent noisy neighbor | Native | CDB/PDB level | [G](#g-scalability--ha) |
| Optimizer statistics (DBMS_STATS) | Cardinality accuracy; good plans vs full scans | Native | GATHER_TABLE_STATS | [F](#f-performance-tuning) |
| Server Parameter Group (OCI) | Cloud‑managed SGA/PGA for Autonomous DB | Managed-service | OCI console | [H](#h-resource-utilization--cost-optimization) |
| Memory Management (Automatic Memory Management) | Oracle handles SGA/PGA auto‑tuning | Native | MEMORY_TARGET + AMM | [E](#e-caching--resource-optimization) |
| Spatial index / options | Geometry spatial indexes; spatial query performance | Native | CTXSYS.CONTEXT | [F](#f-performance-tuning) |

## Table of Contents

## A. Architecture

Oracle Database is a **multiprocess, multithreaded** relational database engine. Since Oracle 12c, the architecture is split into a **Container Database (CDB)** containing zero or more **Pluggable Databases (PDBs)**. Each PDB behaves like a separate database with its own data dictionary, users, and objects.

### A.1 Process and Thread Model

- **Instance**: Set of background processes (DBWR, LGWR, CKPT, PMON, SMON, etc.) + System Global Area (SGA).
- **PDB**: A portable container of schema objects. Multiple PDBs share the CDB’s instance and SGA.
- **Background processes**: DBWR (database writer), LGWR (log writer), CKPT (checkpoint), PMON (process monitor), SMON (system monitor), RECO (recovery), ARCH (archiver), MMON (management monitor), MOMM (memory management monitor).
- **Parallel execution**: Multiple server processes spawned on demand for parallel queries/DML. Controlled by `PARALLEL_DEGREE_POLICY` and resource manager.

### A.2 Storage Architecture

- **Datafiles**: Physical files storing database data. One or more per tablespace.
- **Redo logs**: Protect against loss; multiplexed (at least 2 groups, 2 members each).
- **Control file**: Multi-copy; stores database structure metadata, current SCN, log file locations.
- **Tablespaces**: Logical storage containers (SYSTEM, SYSAUX, USER, UNDO, TEMP).
- **Undo**: Stores before-images for consistent reads, flashback, recovery. Managed via undo tablespaces or automatic undo management (AUM).

### A.3 Memory Architectures

| Architecture | Introduced | Description |
|---|---|---|
| **SGA** | Pre‑12c | System Global Area: shared memory for buffer cache, redo log buffer, dictionary, shared pools. Sized via `SGA_TARGET`, `SGA_MAX_SIZE`. |
| **PGA** | Pre‑12c | Program Global Area: per‑process memory for sorts, hashes, PL/SQL state. Sized via `PGA_AGGREGATE_TARGET`, `PGA_AGGREGATE_LIMIT`. |
| **Automatic Memory Management (AMM)** | 11g R2 | `MEMORY_TARGET` + `MEMORY_MAX_SIZE`; Oracle auto‑distributes between SGA and PGA. |
| **PDB‑specific SGA** | 18c+ | Each PDB can have its own SGA fraction of the CDB SGA, controlled by `PDB_OS` and resource plans. |

### A.4 Mermaid diagram:

```mermaid
flowchart TB
    subgraph CDB["Container Database"]
        DBInst["Instance (BG Processes + SGA)"]
        CDB --> PDBs["Pluggable Databases (PDBs)"]
        DBInst -->|Shared SGA| SGA["SGA (Buffer Cache + Redo + Dictionary)"]
        DBInst -->|Background Procs| BG["DBWR, LGWR, CKPT, PMON, SMON..."]
    end
    PDBs -->|Schema objects| PDBData["User Data, Undo, Temp"]
    SGA -->|Buffer Cache| Datafiles["Datafiles on Disk"]
    SGA -->|Redo Buffer| RedoLogs["Redo Log Groups"]
    PDBs -->|Undo| UndoTbls["Undo Tablespaces"]
    PDBs -->|Temp| TempTbls["Temp Tablespaces"]
```

### A.5 CDB vs Non‑CDB

| Aspect | Non‑CDB (Pre‑12c) | CDB (12c+) |
|---|---|---|
| **Structure** | Single database | CDB + 1+ PDBs |
| **Root container** | N/A | CDB$ROOT (system metadata) |
| **Pluggable databases** | N/A | PDBs can be plugged/unplugged |
| **Upgrades** | Whole database | PDBs can be upgraded independently |
| **Consolidation** | One app per DB | Multiple apps in PDBs sharing CDB instance |

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Command / Steps | Notes |
|---|---|---|
| **Oracle Autonomous Database** | OCI Console → Create ADB cluster | Fully managed; no server admin. SQL*Plus / JDBC conn. |
| **Oracle Database on OCI/EC2** | `oraInstall` or `dbca` (Database Configuration Assistant) | GUI installer; best for production. |
| **Docker (Free trial)** | `docker run -p 1521:1521 gvenzl/oracle-free` | Single‑process DB for learning; not production. |
| **Oracle XE (Free)** | `docker run -d -p 1521:1521 oracle/xe` | Limited to 12 GB RAM, 1 PDB. Good for dev. |
| **From RPM/DEB (Linux)** | `yum install -y oracle-database-enterprise-19c` | Pre‑seeded response file install. |
| **From ZIP (any OS)** | `unzip linuxx64_193000_database.zip; ./runInstaller` | Manual; full control. |

### B.2 Key initialization parameters (`init.ora` / `spfile`)

| Parameter | Default | Recommended prod | Description |
|---|---|---|---|
| `SGA_TARGET` | 0 (no limit) | 60–80% of RAM | Total SGA size. Oracle auto‑tunes sub‑components. |
| `SGA_MAX_SIZE` | `SGA_TARGET` | `SGA_TARGET × 1.2` | Max SGA size; can’t exceed at runtime. |
| `PGA_AGGREGATE_TARGET` | 0 (no limit) | 20–30% of RAM | Target total PGA aggregate. Auto‑limits sorts/hash. |
| `PGA_AGGREGATE_LIMIT` | 3× `PGA_AGGREGATE_TARGET` | Same | Hard cap on PGA usage across all processes. |
| `MEMORY_TARGET` | 0 | 70–80% of RAM (AMM) | Combined SGA + PGA target (replaces separate SGA/PGA). |
| `MEMORY_MAX_SIZE` | `MEMORY_TARGET` | 2× `MEMORY_TARGET` | Max for AMM. |
| `UNDO_RETENTION` | 120 seconds | 900–3600 seconds | Guaranteed undo retention for Flashback Query. |
| `DB_CREATEFILE_DEST` | OS default | Fast disk / ASM | Default tablespace datafile location. |
| `OPEN_CURSORS` | 300 | 500–1000 | Max open cursors per session. |
| `SESSIONS` | `1.5 × PROCESSES` | `PROCESSES + 5` | Max concurrent sessions. |
| `PROCESSES` | 100 | 200–500 (based on concurrent users) | Max OS processes for the instance. |
| `PARALLEL_DEGREE_POLICY` | `AUTO` | `AUTO` or `Limited` | Controls auto DOP for parallel queries. |
| `TIMESTAMP_TRACE` | `FALSE` | `FALSE` (production) | Timestamp tracing for debugging. |

### B.3 Oracle Database Creation (DBCA)

1. **Database Name**: `ORCL` (or custom).
2. **Deployment Type**: **Transaction Processing** (OLTP) or **Data Warehouse**.
3. **Configuration**: 
   - **CDB**: Create a Container Database (recommended for 12c+).
   - **PDBs**: Number of pluggable databases (0 for non‑CDB).
   - **Templates**: Use `General Purpose` or `Data Warehouse`.
4. **Storage**: 
   - **File system** (simple).
   - **Oracle ASM** (recommended for production; provides mirroring, striping).
   - **Raw devices** (legacy).
5. **Initialization Parameters**: Auto‑generated based on selections; editable before creation.
6. **Recovery**: Configure **Fast Recovery Area** (FRA) — optional but recommended for backups.

### B.4 SQL*Plus / SQLcl environment

```bash
-- Set environment variables
export ORACLE_SID=ORCL          -- Instance name
export ORACLE_HOME=/u01/app/oracle/product/19c/dbhome_1
export PATH=$ORACLE_HOME/bin:$PATH

-- Common SQL*Plus settings
SET LINESIZE 200
SET PAGESIZE 0
SET FEEDBACK OFF
SET VERIFY OFF
SET TERMOUT ON
COLUMN emp_name FORMAT A20

-- SQLcl specific
sql ORCL/practice_user@//localhost:1521/FREEPDB1
```

### B.5 Docker Compose example (Oracle XE)

```yaml
services:
  oracle-xe:
    image: gvenzl/oracle-free:latest
    environment:
      - ORACLE_PWD=Welcome18c
    ports:
      - "1521:1521"
    volumes:
      - oracle-data:/opt/oracle/oradata
volumes:
  oracle-data:
```

### B.6 Config validation commands

```sql
-- Check current parameter values
SELECT name, value FROM v$parameter WHERE name IN (
  'SGA_TARGET', 'PGA_AGGREGATE_TARGET', 'PROCESSES', 'SESSIONS',
  'OPEN_CURSORS', 'PARALLEL_DEGREE_POLICY', 'UNDO_RETENTION'
);

-- Check instance type
SELECT name, open_mode FROM v$containers;  -- CDB vs PDBs

-- Check current SGA/PGA usage
SELECT * FROM v$sgostat;      -- SGA statistics
SELECT * FROM v$pgastat;      -- PGA statistics

-- Check resource manager plan
SELECT plan, status FROM dba_resource_plans WHERE name = 'DEFAULT_PLAN';
```

### B.7 Dev / staging / prod differences

| Area | Dev | Staging | Prod |
|---|---|---|---|
| `SGA_TARGET` | 1–2 GB | 4–8 GB | 60–80% of server RAM |
| `PGA_AGGREGATE_TARGET` | 512 MB | 2 GB | 20–30% of server RAM |
| `PROCESSES` | 50 | 100 | 200–500 |
| `OPEN_CURSORS` | 50 | 100 | 500–1000 |
| Parallelism | `PARALLEL_DEGREE_POLICY = LIMITED` | `AUTO` | `AUTO` with Resource Manager |
| Undo retention | 300 seconds | 600 seconds | 900–3600 seconds |
| Auditing | Disabled | Enabled (fine‑grained) | Enabled (Unified Auditing) |
| Backup strategy | Export dump only | RMAN full + incremental | RMAN full + incremental + archivelog |
| Resource Manager | Disabled | Enabled (simple CPU plan) | Enabled (multi‑consumer CPU plan) |

## C. Configuration Reference

| Parameter | Purpose | Unit | Default | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `SGA_TARGET` | Total SGA size | bytes | 0 (no limit) | 60–80% of available RAM | Instance restart (online via ALTER SYSTEM) | Buffer cache, redo buffer, shared pool, Java pool, Streams pool | Increase if buffer cache hit ratio < 95%; reduce if SGA paging occurs | Larger = more memory for caching; smaller = more RAM free for OS/apps |
| `PGA_AGGREGATE_TARGET` | Target total PGA | bytes | 0 (no limit) | 20–30% of available RAM | Dynamic (no restart) | Sorts, hashes, PL/SQL memory, bitmap indexes | Increase if sorts hash to disk; decrease if PGA PGA-agg exceeds target | Larger = fewer sorts to disk; smaller = more pressure on temp |
| `MEMORY_TARGET` | Combined SGA + PGA (AMM) | bytes | 0 | 70–80% of RAM (if AMM enabled) | Dynamic (no restart) | Replaces SGA_TARGET + PGA_AGGREGATE_TARGET | Use if you want Oracle to auto‑tune SGA/PGA split | AMM may not be suitable for all workloads; manual tuning may be needed |
| `PGA_AGGREGATE_LIMIT` | Hard cap on PGA | bytes | 3× `PGA_AGGREGATE_TARGET` | Same | Dynamic | Prevents runaway PGA usage | Lower if you want stricter PGA caps; raise if large sorts needed | Hard limit; may kill queries exceeding it |
| `UNDO_RETENTION` | Guaranteed undo retention | seconds | 120 | 900–3600 (prod) | Dynamic | Flashback Query, consistent reads | Increase if Flashback Query performance poor; decrease if undo tablespace fills too fast | Longer = more undo retention; shorter = less undo space needed |
| `PROCESSES` | Max concurrent OS processes | count | 100 | 200–500 (based on concurrent users) | Instance restart | Allocates process slots | Increase if ORA-00007: "too many processes" | Higher = more concurrent connections; consumes OS resources |
| `SESSIONS` | Max concurrent sessions | count | `1.5 × PROCESSES` | `PROCESSES + 5` | Instance restart | Session handles | Increase if ORA-00020: "maximum number of sessions exceeded" | Higher = more users; must exceed PROCESSES |
| `OPEN_CURSORS` | Max open cursors per session | count | 300 | 500–1000 | Dynamic | Cursor cache per session | Increase if ORA-06510: "open cursor limits exceeded" | Higher = more complex queries; no real downside if RAM allows |
| `PARALLEL_DEGREE_POLICY` | Auto DOP control | enum: `AUTO` / `LIMITED` / `MANUAL` | `AUTO` | `AUTO` for data warehouse; `LIMITED` for OLTP | Session / Instance | Automatic degree of parallelism | Set `AUTO` for warehouse; `LIMITED` (e.g., 4) for OLTP to prevent over‑parallelism | `AUTO` can spawn many parallel servers; `LIMITED` caps degree |
| `RESOURCE_MANAGER_PLAN` | CPU partitioning plan name | string | `NULL` (no RM) | `DEFAULT_PLAN` for multi‑workload | Instance restart | CPU port per consumer group | Create plan when multiple workloads compete | Adds CPU overhead; requires plan design |

### C.1 Sizing example — 64 GB RAM server

| Parameter | Value | Rationale |
|---|---|---|
| `SGA_TARGET` | 32 GB (50% of RAM) | Buffer cache dominant; leave room for OS |
| `PGA_AGGREGATE_TARGET` | 10 GB (15.6% of RAM) | Sorts/hashes for typical queries |
| `MEMORY_TARGET` | N/A (manual mode) | — |
| `PROCESSES` | 300 | ~30 concurrent users × 10 |
| `SESSIONS` | 350 | `PROCESSES + 50` |
| `OPEN_CURSORS` | 1000 | Complex ad-hoc queries |
| `UNDO_RETENTION` | 1800 seconds | 30 min Flashback window |
| `PARALLEL_DEGREE_POLICY` | `AUTO` | Warehouse workload |
| `RESOURCE_MANAGER_PLAN` | `DEFAULT_CPU_PLAN` | Mixed OLTP + BW |

## D. Connection Management & Pooling

### D.1 Oracle connection architecture

- **Listener**: OS process (`listener.exe` on Windows, `listener` on Unix) that listens on a TCP port (default 1521) for client connection requests.
- **Session**: One user process connected to one instance. Sessions have a `SID` (Session ID) and `SERIAL#`.
- **Service**: A logical name mapping to one or more instances. Clients connect via service name, not SID.
- **PDB**: Each PDB has its own service name(s); connecting to a PDB attaches to that PDB within the CDB.

### D.2 Client connection pooling

| Client | Pooling approach | Key settings |
|---|---|---|
| **SQL*Plus** | No pooling; each session is a new process. | Use `CONNECT` / `DISCONNECT`. |
| **SQLcl** | No native pool; reuse session via `CONNECT`. | `CONNECT user/pass@service_name`. |
| **JDBC (thin)** | Use connection pool (HikariCP, C3P0, DBCP). | `minimumIdle`, `maximumPoolSize`, `idleTimeout`, `maxLifetime`, `validateConnection`. |
| **ODBC** | Use ODBC connection pool (Windows) or app-level pool. | Connection string parameters: `MinPoolSize`, `MaxPoolSize`, `ConnectionTimeout`. |
| **OCI (Oracle Call Interface)** | Explicit connection management; no auto‑pool. | `OCI connection pool` parameters if using OCI Thread/Pool. |
| **Python (cx_Oracle / oracledb)** | Use `oracledb` pool (built‑in) or HikariCP. | `pool_min`, `pool_max`, `pool_increment`, `pool_timeout`. |
| **Node (node-oracledb)** | Use `oracledb` pool (built‑in). | `poolMin`, `poolMax`, `poolIncrement`, `poolTimeout`. |

### D.3 Listener configuration (`listener.ora`)

| Parameter | Default | Recommended prod | Description |
|---|---|---|---|
| `LISTENER` | `(ADDRESS = (PROTOCOL = TCP)(HOST = host_name)(PORT = 1521))` | Custom port / IP restr. | Listener endpoint. |
| `DEFAULT_SERVICE` | `db_name` | Custom service name | Default service for connections. |
| `INBOUND_Timeout` | 0 (no timeout) | `60` seconds | Disconnect idle clients after N seconds. |
| `TRACE_LEVEL` | `OFF` | `USER` (debug) | Enable listener tracing. |
| `LOG_DIRECTORY` | `./log` | `/var/log/oracle/` | Listener log directory. |
| `LOG_FILE` | `listener.log` | `listener.log` | Log file name. |

### D.4 Service configuration (`tnsnames.ora` / `sqlnet.ora`)

| Parameter | Description |
|---|---|
| `SERVER = DEDICATED` / `SHARED` | Dedicated server = one process per client. Shared server = many clients share a process. |
| `SDU` (Session Data Unit) | Default 8 KB; increase for large payloads (e.g., 2 MB for bulk loads). |
| `POOL` | For shared server: `pool_size` = max sessions per dispatcher. |
| `INSTANCE_NAME` | CDB name or PDB name. |

### D.5 Connection limits

- **Per‑instance**: Limited by `PROCESSES` parameter. Each session consumes one process slot.
- **Per‑session**: No hard limit beyond OS file descriptor limits.
- **PDB**: Each PDB shares the CDB’s `PROCESSES` pool; PDB‑specific `SESSIONS` limit applies.
- **Shared server**: `SESSIONS` parameter governs total sessions across all instances; `SESSIONS_PER_USER` per user.

### D.6 Idle connection management and timeouts

- **`INBOUND_Timeout`** (listener): Disconnects clients idle for N seconds. Default 0 (no timeout).
- **`SQLNET.EXPIRE_TIME`** (sqlnet.ora): Probe interval for broken connections (default 0).
- **`IDLE_TIME`** (profile): Database profile parameter; automatic disconnect after N minutes of idle.
- **`VALIDATE_CONNECTION`** (pool): Validate connection before handing to client.

### D.7 Connection reuse (pool settings)

| Pool type | Recommended settings |
|---|---|
| **HikariCP** | `maximumPoolSize`: 20–100 (based on concurrent users)<br>`minimumIdle`: 5–20<br>`idleTimeout`: 600000 (10 min)<br>`maxLifetime`: 1800000 (30 min)<br>`autoCommit`: false for transactions |
| **C3P0** | `minPoolSize`: 5, `maxPoolSize`: 50, `idleTime`: 3000, `maxIdleTime`: 600000 |
| **WebLogic data source** | `InitialCapacity`: 10, `MaxCapacity`: 100, `MinCapacity`: 5, `MaxIdleTime`: 30 min |

### D.8 Connection monitoring

```sql
-- Active sessions
SELECT sid, serial#, username, machine, program, status, logon_time, last_call_et 
FROM v$session WHERE status = 'ACTIVE';

-- Listener status
lsnrctl status

-- Service status
SELECT name, status, network FROM v$services;

-- Process usage
SELECT * FROM v$process;

-- Wait events (indicates contention)
SELECT event, total_waits, time_waited FROM v$system_event WHERE time_waited > 0;
```

### D.9 High‑availability (HA) for listeners

- **Multiple listeners**: Run 2+ listeners on different ports/IPs; clients use load‑balancing address list.
- **Oracle Clusterware**: CRS manages listener failover in RAC environments.
- **Client failover**: Use `FAILOVER` in `tnsnames.ora` (`(SERVER = DEDICATED)(FAILOVER = YES)`).
- **Graceful restart**: `lsnrctl stop` / `lsnrctl start` without dropping active sessions (depends on sessions in progress).

### D.10 Connection string examples

```bash
-- Dedicated server (SQL*Plus)
sqlplus hr/hr@//localhost:1521/XE

-- Shared server
sqlplus hr/hr@//localhost:1521/XE (with dispatcher)

-- PDB in CDB
sqlplus hr/hr@//host:1521/ORCLPDB1

-- Service name (JDBC)
jdbc:oracle:thin:@//host:1521/orcl.example.com

-- With service preferences
jdbc:oracle:thin:@(DESCRIPTION=(ADDRESS=(PROTOCOL=TCP)(HOST=host)(PORT=1521))(CONNECT_DATA=(SERVICE_NAME=orcl.example.com)))
```

## E. Caching & Resource Optimization

### E.1 Buffer pool (DEFAULT, KEEP, RECYCLE)

- **Buffer cache** subdivisions: `DEFAULT` (most tables), `KEEP` (tables kept in memory), `RECYCLE` (small tables, frequently re-read).
- **Configuration**: `DB_BLOCK_BUFFERS` (deprecated, replaced by `SGA_TARGET`); use `ALTER SYSTEM SET SGA_TARGET = 4G;` and Oracle auto‑configures.
- **Keep/Recycle pools**: `ALTER TABLE t KEEP;`
  ```sql
  ALTER TABLE orders KEEP;
  ALTER TABLE temp_data RECYCLE;
  ```
- **Diagnostic**: `SELECT * FROM v$buffer_pool;`

### E.2 Result cache

- **Query result cache**: `SELECT /*+ RESULT_CACHE */ * FROM t;` (session‑level).
- **Pl/sql function result cache**: `CREATE FUNCTION ... RESULT_CACHE;` (function‑level).
- **Configuration**: `RESULT_CACHE_MAX_SIZE` (bytes); `RESULT_CACHE_MODE` (MANUAL / DEFAULT).
- **Benefit**: Avoids re‑execution for repeated reads of same data.
- **Limitation**: Not suitable for frequently changing data; size too small may evict results.

### E.3 Program Global Area (PGA) caching

- **PGA** stores: sort areas, hash areas, bitmap indexes, PL/SQL state, large object lobs.
- **Auto‑tuning**: `PGA_AGGREGATE_TARGET` limits total PGA; Oracle spills to temp if exceeded.
- **Per‑operation sizing**: `SORT_AREA_SIZE` (deprecated in 12c, replaced by automatic PGA management), `HASH_AREA_SIZE`.

### E.4 Result Cache vs Buffer Cache

| Aspect | Result Cache | Buffer Cache |
|---|---|---|
| **What it caches** | Query result set (rows + columns) | Data blocks read from datafiles |
| **Scope** | Session‑level or function‑level | Instance‑level (shared) |
| **Invalidation** | On DML on underlying tables | On DML + LRU replacement |
| **Use case** | Repeated reads of same reference data | Repeated reads of hot tables |
| **Configuration** | `RESULT_CACHE_MAX_SIZE`, `RESULT_CACHE_MODE` | `SGA_TARGET`, `DB_CACHE_SIZE` (deprecated) |

### E.5 PGA memory management

- **Automatic PGA Management** (default since 11g R2): Oracle tracks PGA usage and auto‑adjusts workarea size based on `PGA_AGGREGATE_TARGET`.
- **Manual PGA Management**: Set `PGA_AGGREGATE_TARGET = 0` and individual `AREA_SIZE` parameters (deprecated).
- **Spill to temp**: When PGA exceeds `PGA_AGGREGATE_TARGET`, Oracle spills sort/hash operations to temp tablespace.
- **Monitoring**: `SELECT * FROM v$pgastat;` — see `pga_total`, `pga_free`, `pga_max`.

### E.6 Temporary tablespace management

- **Temp tablespaces**: Store sort/hash/spill results. Use `TEMP` tablespace by default.
- **Temp groups**: At least 2 temp groups for multiplexing; avoid contention.
- **Tempfile size**: Auto‑extensible; set `MAXSIZE` unlimited or large value.
- **Temp space error**: `ORA-01652: unable to extend temp segment by N in table TEMP` — increase tempfile size or reduce sort size.
- **Temporary segments**: Created in temp tablespace for sort/hash operations; released after operation.

### E.7 Result Cache configuration

```sql
-- Enable result cache at instance level
ALTER SYSTEM SET RESULT_CACHE_MAX_SIZE = 100M SCOPE = SPFILE;
ALTER SYSTEM SET RESULT_CACHE_MODE = MANUAL;

-- Query with result cache hint
SELECT /*+ RESULT_CACHE */ * FROM employees WHERE department_id = 10;

-- Check result cache size
SELECT * FROM V$RESULT_CACHE_STATS;
```

### E.8 "Waste Hunt" checklist (10–15 concrete checks)

- [ ] `SGA_TARGET` is set to 60–80% of server RAM; `SGA_MAX_SIZE` is ≥ `SGA_TARGET × 1.2`.
- [ ] `PGA_AGGREGATE_TARGET` is set to 20–30% of server RAM.
- [ ] `PROCESSES` and `SESSIONS` are sized to peak concurrent connections + headroom.
- [ ] `OPEN_CURSORS` is ≥ typical max open cursors per session (500–1000).
- [ ] `UNDO_RETENTION` is set to guarantee Flashback Query window (900–3600 s prod).
- [ ] `PARALLEL_DEGREE_POLICY` is `AUTO` for warehouse; `LIMITED` (e.g., 4) for OLTP.
- [ ] Result cache `RESULT_CACHE_MAX_SIZE` is set (100M–500M) if repeated reads exist.
- [ ] Temp tablespace has auto‑extensible datafiles; at least 2 temp groups.
- [ ] `PGA_AGGREGATE_LIMIT` is not set to a value that kills large sorts.
- [ ] Buffer cache hit ratio > 95% (check `v$buffer_pool_hitratio`).
- [ ] No ORA-01652 (temp space exceeded) in last 30 days; if yes, increase temp or optimize sorts.
- [ ] `RESOURCE_MANAGER_PLAN` is active if multiple workloads compete for CPU.
- [ ] `INBOUND_TIMEOUT` is set (60 s) to disconnect stale clients.
- [ ] Listener `INBOUND_TIMEOUT` matches DB idle timeout; no orphaned connections.
- [ ] Connection pool `maxLifetime` set ≤ 30 min; connections recycled before expiry.

## F. Performance Tuning

### F.1 Index types

| Index Type | When to Use | Characteristics |
|---|---|---|
| **B‑Tree** | Default; high‑cardinality columns, range queries, equality. | Standard; degrades with low cardinality (< 5% distinct). |
| **Bitmap** | Low‑cardinality (< 10% distinct), read‑mostly data warehouses. | Not suitable for high‑concurrency OLTP (lock contention). |
| **Function‑based** | Queries on functions/expressions (e.g., `UPPER(name)`, `TO_DATE(str)`). | Index expression must match query exactly. |
| **Domain** | Custom types (e.g., spatial, network). | Requires type implementation. |
| **Partitioned** | Large tables partitioned by range/list; pruning at partition level. | Each partition has its own index or global index. |
| **Reverse Key** | Avoid hot spots on sequences (e.g., primary key inserts). | Reverses key bytes; range scans become value‑range scans. |
| **Oracle Text** | Full‑text search on large VARCHAR/CLOB columns. | Special index; `CONTAINS()` operator. |
| **Adaptive** (21c+) | Automatic index creation; optimizer creates hidden index if beneficial. | Transparent; can be accepted/dropped via `DBMS_ADVISOR`. |

### F.2 Reading execution plans

```sql
-- Basic EXPLAIN PLAN
EXPLAIN PLAN SET statement_id = 'my_plan' FOR
SELECT * FROM employees WHERE department_id = 10;

-- Display the plan
SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY);

-- With predicates and operations
SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY(NULL, 'ALLSTATS LAST'));

-- Using SQL Developer or Oracle GUI
-- Plan shown: TABLE ACCESS FULL, INDEX RANGE SCAN, PARTITION RANGE ITERATOR, etc.
```

### F.3 Slow-query analysis

```sql
-- Enable SQL tracing for a session
ALTER SESSION SET SQL_TRACE = TRUE;

-- Or enable at instance level
ALTER SYSTEM SET SQL_TRACE = TRUE SCOPE = SPFILE;

-- Generate TKPROF report
TKPROF trace_file ORCL_ORCL.trp TABLE=sys.user_table;

-- Wait events (no tracing needed)
SELECT * FROM v$system_event ORDER BY time_waited DESC;

-- Active Session History (ASH)
SELECT * FROM V$ACTIVE_SESSION_HISTORY WHERE sample_time > SYSDATE - 1/24;
```

### F.4 Partitioning

- **Range partitioning**: `PARTITION BY RANGE (order_date)` — common for time‑series data.
- **List partitioning**: `PARTITION BY LIST (region)` — by discrete values.
- **Hash partitioning**: `PARTITION BY HASH (customer_id)` — even distribution.
- **Composite**: `PARTITION BY RANGE (order_date) SUBPARTITION BY LIST (status)`.
- **Partition pruning**: WHERE clause on partition key eliminates irrelevant partitions.
- **Interval partitioning**: Automatic range partitions (12c+: `INTERVAL (NUMTOYMINTERVAL(1, 'MONTH'))`).
- **Reference partitioning**: Referential integrity between parent/child partitions.

```sql
-- Example: Range partitioning by month
CREATE TABLE sales (
  sale_id NUMBER,
  amount NUMBER,
  sale_date DATE
)
PARTITION BY RANGE (sale_date)
INTERVAL (NUMTOYMINTERVAL(1, 'MONTH'))
(
  PARTITION sales_2025_jan VALUES LESS THAN (DATE '2026-01-01')
);
```

### F.5 Parallelism

- **Degree of parallelism (DOP)**: Number of server processes used for parallel operation.
- **Auto DOP**: `PARALLEL_DEGREE_POLICY = AUTO`; Oracle chooses DOP based on object size, CPU, and workload.
- **Manual DOP**: `SELECT /*+ PARALLEL(t 4) */ * FROM sales t;` — force DOP 4.
- **Resource Manager**: Can cap DOP per consumer group.
- **Parallel server processes**: Consumes from `PROCESSES` pool; monitor if many parallel queries.

```sql
-- Check auto DOP
SELECT * FROM dba_parallel_execution;

-- Force DOP on a query
SELECT /*+ PARALLEL(4) */ COUNT(*) FROM huge_table;

-- Display current DOP for an object
SELECT degree, instances FROM dba_tables WHERE table_name = 'SALES';
```

### F.6 Statistics gathering

```sql
-- Gather table statistics (cascade to indexes)
BEGIN
  DBMS_STATS.GATHER_TABLE_STATS(
    ownname => USER,
    tabname => 'EMPLOYEES',
    cascade => TRUE,
    degree => 'AUTO'
  );
END;
/

-- Gather schema statistics
BEGIN
  DBMS_STATS.GATHER_SCHEMA_STATS(
    ownname => USER,
    cascade => TRUE,
    degree => 'AUTO'
  );
END;
/

-- Lock statistics to prevent overwrite
BEGIN
  DBMS_STATS.LOCK_TABLE_STATS(
    ownname => USER,
    tabname => 'EMPLOYEES'
  );
END;
/

-- Export statistics for migration
BEGIN
  DBMS_STATS.EXPORT_TABLE_STATS(
    ownname => USER,
    tabname => 'EMPLOYEES',
    name => 'EMP_STATS_BACKUP'
  );
END;
/
```

### F.7 Locking and deadlock prevention

- **Lock modes**: Share (S), Exclusive (X), Row Share (RS), Row Exclusive (RX).
- **Enqueue types**: TX (transaction enqueue - row lock), TM (dictionary enqueue - table lock), CF (controlfile enqueue).
- **Deadlock detection**: Oracle detects via wait-for graph; one session is chosen as victim and raised `ORA-00060: deadlock detected`.
- **Prevention**: Access objects in consistent order; use `SELECT ... FOR UPDATE` with care; set `LOCK_TIMEOUT`; use application-level serialization.
- **Row-level locking**: Default for DML; can be overridden with `LOCK TABLE t IN EXCLUSIVE MODE`.

### F.8 Storage layout / compression

| Compression Type | When to Use | Ratio | CPU Impact |
|---|---|---|---|
| **Basic Table Compression** (11g+) | OLTP bulk loads; reduces storage, modest CPU | 2–3× | Low–moderate during load; read unaffected |
| **OLTP Compression** (18c+) | Online DML tables; compresses data as it’s written | 2–4× | Moderate CPU on every INSERT/UPDATE |
| **Archive Compression** | Cold data, historical archives; read‑only | 4–6× | High CPU on scan; not for online |
| **Query High Compression** (21c+) | Mixed workloads; balances ratio/speed | 3–5× | Moderate CPU |
| **No compression** | Max write performance; small tables | 1× | None |

```sql
-- Enable table compression
ALTER TABLE sales COMPRESS BASIC;         -- 11g+
ALTER TABLE sales COMPRESS OLTP;          -- 18c+, online DML
ALTER TABLE sales COMPRESS ARCHIVE LOW;   -- 12c+, read‑only

-- Move an existing table to compressed
ALTER TABLE sales MOVE COMPRESS BASIC;
```

### F.9 Materialized views

- **Snapshot / Materialized view**: Pre‑computed result set; refreshed periodically or on commit.
- **Refresh modes**: `ON COMMIT` (after each transaction), `ON DEMAND` (via DBMS_MVIEW), `FAST` (if materialized log exists), `COMPLETE` (full re‑compute).
- **Use case**: Data warehouse aggregation, reporting, distant copies of data.
- **Example**:

```sql
CREATE MATERIALIZED VIEW sales_by_day
BUILD IMMEDIATE
REFRESH ON COMMIT
AS
SELECT sale_date, SUM(amount) AS total_sales
FROM sales
GROUP BY sale_date;
```

### F.10 Oracle Text (full‑text search)

- **Index type**: `CONTEXT` index on VARCHAR2/CLOB columns.
- **Configuration**: `CTXSYS.CONTEXT` index; `preference` for language, stopwords, etc.
- **Query operator**: `CONTAINS(column, 'query')`; `FREETEXT`, `NEAR`, `THESAURUS`.
- **Example**:

```sql
-- Create CONTEXT index
CREATE INDEX idx_emp_resume ON employees (resume_text) INDEXTYPE IS CTXSYS.CONTEXT;

-- Search
SELECT emp_name, salary FROM employees WHERE CONTAINS(resume_text, 'Oracle AND (DBA OR manager)') > 0;
```

## G. Scalability & HA

### G.1 Vertical vs horizontal

- **Vertical**: Add CPUs, increase SGA/PGA, larger disks; Oracle RAC adds nodes.
- **Horizontal**: **Oracle Real Application Clusters (RAC)** — multiple instances on different servers sharing same storage (ASM). Linear scale‑out for read‑heavy workloads; write scaling limited by Global Cache Coordination.

### G.2 Oracle RAC

- **Multiple instances** on different servers; single database (same datafiles in ASM).
- **Global Cache**: Cache fusion — coordinates block changes between instances; allows parallel query across instances.
- **License**: Additional cost per core (RAC option).
- **Use case**: Read‑heavy, many concurrent users; write workloads should be moderate.

### G.3 Read replicas (Oracle GoldenGate + Read Only)

- **Read‑only PDBs**: PDBs can be opened in READ ONLY mode; clients connect for read‑only workloads.
- **GoldenGate**: Real‑time replication to standby database (physical or logical standby).
- **Oracle Data Guard**: Physical standby (exact copy) or logical standby (SQL apply); offload reporting to standby.

### G.4 Sharding / partitioning

- **Range/List/Hash partitioning** within a single database (see §F.4).
- **Oracle Sharding** (formerly DB Sharding): Horizontally partitions data across multiple shards; each shard is a smaller Oracle DB. Use case: massive scale‑out (> 100 TB, thousands of concurrent users).
- **Key‑based sharding**: Shard key determines which shard holds the data.

### G.5 Automatic failover (Data Guard)

- **Physical Standby**: Synchronized copy of primary; can be switchover/failover.
- **Logical Standby**: Logical replication; allows DML on standby for reporting.
- **Switchover**: Planned role swap (e.g., maintenance).
- **Failover**: Unplanned role change after primary outage.
- **Configuration**: `DGMGRL` (Data Guard Manager) or `srvctl`.

### G.6 Backup / restore

- **RMAN** (Recovery Manager): Oracle’s native backup tool.
- **Full backup**: `RMAN> BACKUP DATABASE;`
- **Incremental**: `RMAN> BACKUP INCREMENTAL LEVEL 0;` / `LEVEL 1;`
- **Archive log**: `RMAN> BACKUP ARCHIVELOG ALL;` — required for point‑in‑time recovery.
- **Recovery**: `RMAN> RESTORE DATABASE; RMAN> RECOVER DATABASE;`
- **User-managed**: `ALTER TABLESPACE READ ONLY; COPY datafiles; ALTER TABLESPACE READ WRITE;` (limited).

### G.7 Multi‑region

- **GoldenGate** for cross‑region replication.
- **Data Guard** with maximum performance protection (asynchronous log shipping).
- **Oracle Cloud**: Multiple regions; use Data Guard with cross‑region archivelog shipping.
- **Read‑only PDBs** in each region; route read workloads to local PDB.

## H. Resource Utilization & Cost Optimization

### H.1 Over-provisioned detection

- **Signal**: `buffer cache hit ratio` > 99% (over‑cached, diminishing returns); PGA usage << `PGA_AGGREGATE_TARGET`; `SGA_TARGET` much larger than actual usage.
- **Exact check**: `SELECT * FROM V$SGASTAT;` — see component sizes vs `V$PARAMETER`.
- **Threshold**: `SGA_TARGET` > 80% of RAM with no benefit; or `PGA_AGGREGATE_TARGET` > 40% of RAM with frequent PGA‑to‑temp spills indicating mis‑sized.

### H.2 Under-provisioned detection

- **Signal**: `buffer cache hit ratio` < 90%; sorts/hash spills to temp (`V$SYSSTAT: sorts to temp`); `ORA-01652` temp errors; high CPU from re‑reading data.
- **Exact check**: `SELECT * FROM V$PGASTAT;` — if `pga_allocated` near `pga_target`, under‑provisioned.
- **Threshold**: Buffer cache hit ratio < 90%; sorts to temp > 10% of total sorts; query latency spikes.

### H.3 Right-sizing procedure

1. **Start with Oracle defaults** for new installation.
2. **Monitor 48–72 hours** with `AWR` (Automatic Workload Repository) enabled (Enterprise Edition) or `STATSPACK` (Standard/Enterprise).
3. **Check key metrics**:
   - `Buffer cache hit ratio` (target > 95%).
   - `PGA aggregates target` adequacy (sorts to temp < 5%).
   - `CPU usage` vs `active sessions` (from `V$SYSTEM_EVENT`).
   - `I/O` statistics (from `V$IOSTAT_FILE`).
4. **Adjust**:
   - Increase `SGA_TARGET` if buffer cache hit ratio < 95%.
   - Increase `PGA_AGGREGATE_TARGET` if sorts to temp > 5%.
   - Increase `PROCESSES`/`SESSIONS` if ORA-00007/ORA-00020.
   - Enable `PARALLEL_DEGREE_POLICY = AUTO` for warehouse; `LIMITED` for OLTP.
   - Configure `RESULT_CACHE_MAX_SIZE` if repeated reads.
5. **Validate** after each change; re‑monitor 24 hours.

### H.4 Idle detection and auto-suspend / pause / scale-to-zero

- **Not applicable** for on‑prem Oracle; the database server always runs.
- **Oracle Cloud Infrastructure (OCI) Autonomous Database**: Auto‑scales; serverless; pay‑per‑use; scales to 0 when no activity.
- **Oracle Database on OCI/EC2**: Can use **Cluster Autoscaling** (RAC) or **Oracle Restart** to start/stop instances; not native DB-level suspend.
- **Pluggable Databases** can be **closed** (disassociated from CDB) to save resources: `ALTER PLUGGABLE DATABASE CLOSE ALL;` — data remains, but PDB is not open.

### H.5 Autoscaling options

- **OCI Autonomous Database**: Automatic scaling of CPU and memory based on workload; zero‑ downtime.
- **Oracle RAC**: Add/remove instances via Clusterware; linear scale‑out.
- **Oracle Restart**: Auto‑restart failed instances; not scaling.
- **Third‑party**: Some cloud providers offer DB‑level auto‑scale (AWS RDS Oracle, Azure Oracle).

### H.6 Workload isolation

- **Resource Manager**: CPU portfolios per consumer group; prevents noisy neighbor.
- **PDB-level resource plans**: Isolate workloads per PDB within CDB.
- **Proxy**: Use Oracle Proxy connections for application‑level isolation.
- **Package privilege**: Grant minimal privileges; use `CREATE PROCEDURE` with `AUTHID CURRENT_USER`.

### H.7 Query cost controls

- **Optimizer goals**: `FIRST_ROWS_n` (first‑n rows) vs `ALL_ROWS` (full result).
- **SQL Plan Management (SPM)**: Store baselines; prevent plan regression after upgrade.
- **SQL Profiling**: `DBMS_SQLTUNE` — automatically fix sub‑optimal plans.
- **Cursor sharing**: `EXACT` (default), `SIMILAR`, `FORCE` — controls how literals are matched.
- **Adaptive SQL Plan Control** (19c+): Auto‑reoptimize plans during execution.

### H.8 "Waste Hunt" checklist (10–15 concrete checks)

- [ ] `SGA_TARGET` is set to 60–80% of server RAM; `SGA_MAX_SIZE` is ≥ `SGA_TARGET × 1.2`.
- [ ] `PGA_AGGREGATE_TARGET` is set to 20–30% of server RAM.
- [ ] `PROCESSES` and `SESSIONS` are sized to peak concurrent connections + headroom.
- [ ] `OPEN_CURSORS` is ≥ typical max open cursors per session (500–1000).
- [ ] `UNDO_RETENTION` is set to guarantee Flashback Query window (900–3600 s prod).
- [ ] `PARALLEL_DEGREE_POLICY` is `AUTO` for warehouse; `LIMITED` (e.g., 4) for OLTP.
- [ ] Result cache `RESULT_CACHE_MAX_SIZE` is set (100M–500M) if repeated reads exist.
- [ ] Temp tablespace has auto‑extensible datafiles; at least 2 temp groups.
- [ ] `PGA_AGGREGATE_LIMIT` is not set to a value that kills large sorts.
- [ ] Buffer cache hit ratio > 95% (check `V$BUFFER_POOL_HITRATIO`).
- [ ] No ORA-01652 (temp space exceeded) in last 30 days; if yes, increase temp or optimize sorts.
- [ ] `RESOURCE_MANAGER_PLAN` is active if multiple workloads compete for CPU.
- [ ] `INBOUND_TIMEOUT` is set (60 s) to disconnect stale clients.
- [ ] Listener `INBOUND_TIMEOUT` matches DB idle timeout; no orphaned connections.
- [ ] Connection pool `maxLifetime` set ≤ 30 min; connections recycled before expiry.

### H.9 Network/egress cost notes for cloud services

- **OCI/ AWS / GCP**: Data egress from DB region to another region applies. Keep workloads in same region as storage.
- **GoldenGate cross‑region**: Inter‑region bandwidth costs; configure compression (`TRAIL` compression) to reduce volume.
- **Data Pump over network**: `NETWORK_LINK` — data transferred over network; consider compression (`NETWORK COMPRESSION`).
- **Audit data export**: Minimize by filtering; use `WHERE` clauses to reduce exported rows.

### H.10 Cost-saving settings and trade-offs

- **`SGA_TARGET` lower** = less RAM used, but buffer cache hit ratio may drop → more disk I/O.
- **`PGA_AGGREGATE_TARGET` lower** = less memory, but more sorts/hash to temp → more I/O and query latency.
- **Result cache** = avoids re‑execution; cost is memory. Trade‑off: size too small → constant eviction; too large → memory pressure.
- **Table compression** = reduces storage cost; cost is CPU on write. Trade‑off: OLTP compression adds moderate CPU on every INSERT/UPDATE; Archive compression high CPU on read.
- **PARALLEL_DEGREE_POLICY = AUTO** = optimal DOP; cost is potential over‑parallelism hurting CPU context‑switching. Trade‑off: `LIMITED` caps DOP for OLTP.
- **Resource Manager** = CPU isolation; cost is management overhead and potential sub‑optimal CPU usage if plans not tuned.
- **Result cache** = memory cost; benefit depends on repeatability of queries.

## I. Security & Access Management

### I.1 Authentication

- **Password files**: `ORAPWD` creates `PWFILE$ORCL`; `SYSDBA`/`SYSOPER` logins via `CONNECT AS SYSDBA`.
- **OS authentication**: `CONNECT / AS SYSDBA` if OS user is `oracle` and `OS_AUTHICING = TRUE`.
- **Network authentication**: **Kerberos** (`Authentication = KERBEROS` in `sqlnet.ora`); **SPNEGO** (single sign‑on).
- **Password complexity**: `PROFILE` feature; limits password length, reuse, complexity (`PASSWORD_LOCK_TIME`, `PASSWORD_LIFE_TIME`).

### I.2 Authorization / RBAC

- **Roles**: Named groups of privileges (`CREATE ROLE`, `GRANT`).
- **Default roles**: `RESOURCE` (create tables, indexes, sequences), `CONNECT` (basic session), `DBA` (all).
- **Enterprise roles**: `IMP_FULL_DATABASE`, `EXP_FULL_DATABASE`, `SELECT_CATALOG_ROLE`.
- **Fine‑grained access**: `GRANT SELECT ON table TO role;` `GRANT EXECUTE ON procedure TO role;`
- **Secure application roles**: `CREATE ROLE secure_app_role; GRAPP secure_app_role TO USER IDENTIFIED USING pkg;` — role enabled only when running app code.

### I.3 Encryption at rest

- **Transparent Data Encryption (TDE)**: Encrypts data at rest (tablespaces, columns, PDB‑level).
  ```sql
  -- Create wallet
  ORAPLE Wallet
  
  -- Enable TDE
  ADMINISTER KEY MANAGEMENT SET KEY ... ;

  -- Encrypt tablespace
  ALTER TABLESPACE users ENCRYPT DEFAULT COLLATE USING 'USING';

  -- Encrypt column
  ALTER TABLE employees MODIFY (salary ENCRYPT);
  ```
- **Tablespace‑level encryption**: All data in tablespace encrypted; `DECRYPT` on access.
- **Column‑level encryption**: Specific columns only; `ENCRYPT` keyword in `ALTER TABLE`.
- **Key management**: Wallet (`ewallet.p12`) or Hardware Security Module (HSM) via `ADMINISTER KEY MANAGEMENT`.

### I.4 Encryption in transit

- **TNSLSR** (Oracle Native Encryption): `SQLNET.ENCRYPTION_SERVER = required` / `optional` / `rejected`.
- **TNSLSR checksum**: `SQLNET.ENCRYPTION_CLIENT = required` / `optional` / `rejected`; `SQLNET.CHECKSUM_CLIENT = required` / `optional` / `rejected`.
- **TLS/SSL**: Configure `SQLNET.ENCRYPTION_SERVER` / `CLIENT`; `WALLET_LOCATION` in `sqlnet.ora`.
- **Be/JDBC**: Use `jdbc:oracle:thin:@localhost:1521/SID` with `encrypt=true;` or configure TLS.
- **Best practice**: Always encrypt in production; `REQUIRED` for both server and client.

### I.5 Secret management integration

- **Oracle Key Vault (OKV)**: Central secret management; integrates with TDE, GoldenGate, OCI Vault.
- **AWS Secrets Manager / GCP Secret Manager**: Store passwords, connect strings; reference via `oci_secrets` or custom UDF.
- **Hardware Security Modules (HSM)**: `oracle.security.modules.HSM` provider for TDE wallet.
- **Best practice**: Use OKV or cloud secret store; never hard‑code passwords in SQL/ scripts.

### I.6 Network restrictions/IP allowlists

- **TNS listener** port (1521) can be firewalled; only allow trusted application IPs/hosts.
- **Oracle Cloud Infrastructure**: Use **Service Gateway** or **NAT Gateway** for private access; no public IP needed for DB systems in VCN.
- **PDB services**: Each PDB can have its own service; restrict via `LOCAL_LISTENER`.
- **VPC security lists**: In cloud, restrict 1521/5500 to application subnets only.

### I.7 Audit logging

- **Unified Auditing** (`AUDIT`): Minimal overhead; all SQL statements captured.
  ```sql
  -- Enable unified auditing
  AUDIT SYSTEM;
  AUDIT SELECT TABLE, INSERT TABLE, UPDATE TABLE, DELETE TABLE BY ACCESS;
  ```
- **Fine‑grained auditing (FGA)**: `DBMS_FGA.ADD_POLICY` — monitors specific conditions (e.g., `SELECT` on `salary > 100000`).
- **Audit records**: Stored in `UNIFIED_AUDIT_Trail` view (X$ or `DBA_AUDIT_UNIFIED`).
- **Fine‑grained**: Can write to OS file, XML, or DB table; policy-based.

### I.8 Data masking / column‑level security

- **VPD (Virtual Private Database)**: `DBMS_RLS.ADD_POLICY` — row‑level or column‑level security.
  ```sql
  -- Column‑level VPD: mask salary for non‑DBA users
  BEGIN
    DBMS_RLS.ADD_POLICY(
      object_name => 'employees',
      policy_name => 'mask_salary',
      statement_schema => USER,
      statement_module => 'APP',
      predicate => 'SYS_CONTEXT(''USERENV'',''SESSION_USER'') != ''DBA''',
      column_name => 'salary',
      function_type => 'DEFAULT',
      value => '*****'
    );
  END;
  /
  ```
- **Dynamic Data Masking** (12c+): `ALTER TABLE employees MODIFY (salary MASK WITH FUNCTION mask_func);` — masks at query time without VPD.
- **Masking functions**: Custom PL/SQL function that returns masked value based on user role.

### I.9 Backup encryption

- **RMAN backups** can be encrypted: `RMAN> SET ENCRYPTION ON IDENTIFIED BY "password";`
- **TDE‑encrypted tablespaces**: Backup already encrypted; no additional step needed.
- **Export/Import (Data Pump)**: `ENCRYPTION` parameter (`ENCRYPTION = ALL` or `ENCRYPTION = METADATA_ONLY`).
- **Backup location**: Encrypt at filesystem level (ASM disk encryption, OS‑level) or cloud‑level (SSE‑KMS).

### I.10 Privilege analysis

- **`SELECT ANY TABLE`**: Powerful; avoid in production. Use object‑level grants instead.
- **`DEBUG CONNECT SESSION`**: Allows debugging; restrict to dev users.
- **`ORACLE_KEY_ACCESS`**: For OKV integration.
- **Privilege analysis** (`DBMS_PRIVILEGE_CAPTURE`): Capture, enable, disable unused privileges.

## J. Monitoring & Observability

### J.1 System views / tables / commands

```sql
-- Current parameter values
SELECT name, value, isdefault FROM v$parameter WHERE name IN (
  'SGA_TARGET', 'PGA_AGGREGATE_TARGET', 'PROCESSES', 'SESSIONS',
  'OPEN_CURSORS', 'PARALLEL_DEGREE_POLICY', 'UNDO_RETENTION'
);

-- SGA component breakdown
SELECT * FROM V$SGASTAT;

-- PGA breakdown
SELECT * FROM V$PGSTAT;

-- Session activity
SELECT sid, serial#, username, machine, program, status, logon_time, last_call_et 
FROM v$session WHERE username IS NOT NULL;

-- Wait events
SELECT event, total_waits, time_waited FROM v$system_event ORDER BY time_waited DESC;

-- ASH (Active Session History)
SELECT * FROM V$ACTIVE_SESSION_HISTORY WHERE sample_time > SYSDATE - 1/48;

-- Resource Manager
SELECT plan, status FROM dba_resource_plans WHERE name = 'DEFAULT_PLAN';

-- Services
SELECT name, status, network FROM V$SERVICES;

-- Buffer pool hit ratio
SELECT * FROM V$BUFFER_POOL;

-- TNS listener status
!lsnrctl status

-- Data Guard status
DGMGRL> SHOW CONFIGURATION;
```

### J.2 Key metrics: what "bad" looks like

| Metric | Good | Bad | How to check |
|---|---|---|---|
| Buffer cache hit ratio | > 95% | < 90% (lots of disk I/O) | `SELECT * FROM V$BUFFER_POOL;` |
| PGA target utilization | 70–80% | > 95% (risk of ORA-04030) | `SELECT * FROM V$PGASTAT;` |
| SGA target utilization | 60–70% of RAM | > 80% with paging (OS swap) | `top` / `sar`; `V$SGASTAT` |
| Sorts to temp (% of total) | < 5% | > 15% (poor sort performance) | `V$SYSSTAT: sorts (disk)` |
| Active sessions vs `PROCESSES` | 70–80% utilization | > 95% (saturation) / < 30% (under‑utilized) | `V$SESSION` |
| Redo log switch rate | < 5 per hour | > 30 per hour (high write load) | `SELECT * FROM V$LOG_HIST;` |
| Lock waits | < 1% of transactions | > 5% (deadlocks/contention) | `SELECT * FROM V$LOCK;` |
| Parse calls per execution | < 1 | > 5 (hard parsing overhead) | `V$SYSSTAT: parse count (total)` |

### J.3 Slow query logs

- **Tracing**: `ALTER SESSION SET SQL_TRACE = TRUE;` → generate TKPROF.
- **ASH**: `SELECT * FROM V$ACTIVE_SESSION_HISTORY WHERE sql_id = '...';`
- **AWR** (Enterprise): `SELECT * FROM DBA_HIST_ACTIVE_SESS_HISTORY;` — top SQL, wait events.
- **ADR** (Automatic Diagnostic Repository): `$ORANGE_HOME/rdbms/log/diag/...` — trace files.
- **EM Express** (Cloud Control): Top SQL page.

### J.4 Integration: Prometheus exporter, Grafana, OpenTelemetry, Datadog

- **Oracle Enterprise Manager (EM)**: Native dashboards; metrics (CPU, memory, I/O, SQL performance).
- **JMX exporter**: Oracle DB metrics exposed via JMX; scrape with Prometheus.
- **Oracle Management Agent (OMA)**: Collects metrics; forward to external systems.
- **Datadog / New Relic**: Pre‑built Oracle integrations; dashboards, alerts.
- **OpenTelemetry**: Oracle 19c+ supports OTEL instrumentation for metrics/traces.

### J.5 Top 15 monitoring queries/commands

```sql
-- Top 10 SQL by elapsed time (from AWR/ASH)
SELECT sql_id, round(elapsed_time_total/1000000, 2) AS elapsed_ms,
       executions, round(elapsed_time_total/executions/1000000, 2) AS avg_ms
FROM gv$sqlarea ORDER BY elapsed_time_total DESC FETCH FIRST 10 ROWS ONLY;

-- Current wait events
SELECT event, total_waits, time_waited FROM v$system_event WHERE time_waited > 0 ORDER BY time_waited DESC;

-- Top sessions by wait time
SELECT s.sid, s.username, s.machine, w.event, w.time_waited/1000000 AS wait_ms
FROM v$session s JOIN v$active_session_history w ON s.sid = w.sid AND s.serial# = w.serial#
WHERE w.sample_time > SYSDATE - 1/24 ORDER BY wait_ms DESC FETCH FIRST 10 ROWS ONLY;

-- PGA memory usage
SELECT component, sum(pga_used_mem)/1024/1024 AS used_MB, sum(pga_alloc_mem)/1024/1024 AS alloc_MB
FROM V$PGSTAT GROUP BY component;

-- Buffer cache hit ratio (per instance)
SELECT 1 - (physical_reads / (db_block_gets + consistent_gets)) AS "Buffer Hit %"
FROM (SELECT SUM(physical_reads) physical_reads, SUM(db_block_gets) db_block_gets, 
             SUM(consistent_gets) consistent_gets FROM v$buffer_pool_stats);

-- Active sessions count
SELECT COUNT(*) AS active_sessions FROM v$session WHERE status = 'ACTIVE';

-- Redo log switches
SELECT GROUP#, BYTES, ARCHIVED, STATUS FROM V$LOG;

-- Resource plan CPU usage
SELECT plan, status, cpu_usage FROM V$RSRC_SESSION_INFO;

-- Table scan statistics
SELECT owner, table_name, num_rows, blocks, avg_row_len FROM dba_tables WHERE owner = USER ORDER BY blocks DESC FETCH FIRST 5 ROWS ONLY;

-- Index usage (high‑level)
SELECT name, table_name, unique_or_nulls FROM dba_indexes WHERE owner = USER;

-- Session count over time (from ASH)
SELECT TO_CHAR(sample_time, 'HH24:MI') AS hour, COUNT(*) AS sessions
FROM V$ACTIVE_SESSION_HISTORY WHERE sample_time > SYSDATE - 1 GROUP BY TO_CHAR(sample_time, 'HH24:MI') ORDER BY hour;

-- SQL plan stability (from SPM)
SELECT sql_id, plan_hash_value, executions FROM gv$sql WHERE executions > 10 ORDER BY executions DESC;

-- Flashback log size
SELECT * FROM V$FLASHFILESPACE;

-- PDB open mode
SELECT name, open_mode FROM V$PDBS;
```

### J.6 AWR (Automatic Workload Repository)

- **Enterprise Edition only**. Licensed feature.
- **Snapshots**: Automatic every hour; manually `EXEC DBMS_WORKLOAD_REPOSITORY.CREATE_SNAPSHOT;`
- **AWR reports**: `DBMS_WORKLOAD_REPOSITORY.AWR_REPORT_TEXT(sql_id => '...');`
- **Key sections**: Instance Efficiency Percentages, Top 5 Timed Events, Top 5 SQL Statements, Instance Activity.
- **Compare periods**: `DBMS_WORKLOAD_REPOSITORY.AWR_REPORT_HTML(sql_id => '...', begin_snap => 1, end_snap => 5);`

### J.7 ORA‑error diagnostics

- **ORA‑01652**: Temp space exceeded — increase temp datafile or optimize sort/hash.
- **ORA‑04030**: PGA memory exhausted — increase `PGA_AGGREGATE_TARGET` or reduce sort area.
- **ORA-00060**: Deadlock — review application lock order; add `LOCK_TIMEOUT`.
- **ORA-00060**: “another session is accessing the same data” — check for uncommitted transactions.
- **ORA-01555**: Snapshot too old — increase `UNDO_RETENTION` or undo tablespace size.
- **ORA-01578**: ORACLE block corrupted — run `RMAN > REPAIR FAILURE`; restore from backup.

## K. Maintenance & Administration

### K.1 Backup and restore

- **RMAN baseline**:
  ```bash
  # Full database backup
  rman target / <<EOF
  BACKUP DATABASE;
  BACKUP ARCHIVELOG ALL;
  BACKUP CURRENT CONTROLFILE;
  EOF
  
  # Incremental level 0
  rman target / <<EOF
  BACKUP INCREMENTAL LEVEL 0 DATABASE;
  EOF
  
  # Delete obsolete backups
  rman target <<EOF
  DELETE OBSOLETE;
  DELETE EXPIRED BACKUP;
  DELETE EXPIRED ARCHIVELOG;
  EOF
  ```
- **User‑managed (hot backup)**:
  ```sql
  -- Begin backup (tablespace level)
  ALTER TABLESPACE users BEGIN BACKUP;
  !cp /path/users01.dbf /backup/users01.dbf
  ALTER TABLESPACE users END BACKUP;
  -- Repeat for each tablespace
  ```
- **Point‑in‑time recovery**:
  ```bash
  rman target / <<EOF
  SET UNTIL TIME '2026-12-10:00:00';
  RESTORE DATABASE;
  RECOVER DATABASE;
  EOF
  ```
- **Data Pump export/import**:
  ```bash
  expdp system/password DIRECTORY=dpump_dir DUMPFILE=db.dmp SCHEMES=hr
  impdp system/password DIRECTORY=dpump_dir DUMPFILE=db.dmp TABLES=hr.employees
  ```

### K.2 Migration tools

- **Oracle → Snowflake**: Use `Snowflake's Oracle connector`; migrate via `CREATE TABLE ... AS SELECT FROM EXTERNAL TABLE` or Oracle Data Pump dump → Snowflake `LOAD DATA`.
- **Oracle → Databricks**: Use Spark SQL JDBC (`oracle.jdbc.OracleDriver`) or Oracle GoldenGate + Delta Lake.
- **Oracle → AWS Redshift**: Use `COPY` from S3 (export via Data Pump → S3 → Redshift `COPY`).
- **Oracle → Azure Synapse**: Similar; use PolyBase or Data Factory.
- **GoldenGate**: Real‑time CDC replication to target (MySQL, PostgreSQL, Snowflake, etc.).

### K.3 Schema‑migration tooling

- **Oracle SQL Developer**: GUI; migration wizard from Oracle to target platform.
- **Liquibase / Flyway**: Database migration tooling; supports Oracle as source/target.
- **Oracle Data Pump** (`expdp`/`impdp`): Export schema, import to target.
- **Oracle‑to‑PostgreSQL** conversion scripts (community); test thoroughly.

### K.4 Index and stats maintenance

- **Index rebuild**: `ALTER INDEX idx_name REBUILD;` — reduces fragmentation; can be online (`ONLINE = TRUE`).
- **Index coalesce**: `ALTER INDEX idx_name COALESCE;` — merges leaf blocks; less I/O than rebuild.
- **Statistics gathering**: `DBMS_STATS.GATHER_TABLE_STATS` (see §F.6).
- **Lock stats**: `DBMS_STATS.LOCK_TABLE_STATS` to prevent auto‑overwrite.
- **Delete stale stats**: `DBMS_STATS.DELETE_TABLE_STATS(ownname => USER, tabname => 'EMP');`

### K.5 Cleanup / archival

- **`PURGE RECYCLEBIN;`**: Permanently delete dropped tables from Recycle Bin.
- **`FLASHBACK ARCHIVE`**: Long‑term undo (Fine‑grained Auditing). `ALTER TABLE t FLASHBACK ARCHIVE;`
- **Partitioning**: Drop old partitions `ALTER TABLE t DROP PARTITION old_part;`
- **Tablespace offline/read‑only**: `ALTER TABLESPACE users OFFLINE;` / `ALTER TABLESPACE users READ ONLY;`
- **Data archiving**: Move cold data to separate tablespace or external storage; use `TABLESPACE ARCHIVE`.

### K.6 Health‑check script

```bash
#!/bin/bash
# Quick health check for Oracle Database
ORACLE_HOME="/u01/app/oracle/product/19c/dbhome_1"
ORACLE_SID="ORCL"

# Set environment
export ORACLE_HOME ORACLE_SID
export PATH=$ORACLE_HOME/bin:$PATH

# Check Oracle process
if ! ps -p $(pgrep -f "ora_pmon_$ORACLE_SID") > /dev/null 2>&1; then
  echo "ERROR: Oracle instance $ORACLE_SID not running"
  exit 1
fi

# Run a simple query via SQL*Plus
$ORACLE_HOME/bin/sqlplus -s "/as sysdba" <<'EOF' > /dev/null 2>&1
SET HEADING OFF FEEDBACK OFF VERIFY OFF
SELECT 'Oracle is responding' FROM dual;
EXIT;
EOF
if [ $? -ne 0 ]; then
  echo "ERROR: Oracle not responding to queries"
  exit 1
fi

# Check basic parameter values
$ORACLE_HOME/bin/sqlplus -s "/as sysdba" <<'EOF' > /dev/null 2>&1
SET HEADING OFF FEEDBACK OFF VERIFY OFF
SELECT VALUE FROM V$PARAMETER WHERE NAME = 'SGA_TARGET';
SELECT VALUE FROM V$PARAMETER WHERE NAME = 'PGA_AGGREGATE_TARGET';
EXIT;
EOF

echo "Oracle health check passed"
exit 0
```

### K.7 Upgrade paths (major vs minor)

- **Minor version** (e.g. 19.15 → 19.18): Patch Set Update (PSU). Apply via `opatch`; rolling upgrade possible in RAC. Test in staging before prod.
- **Major version** (e.g. 12c → 18c / 18c → 19c / 19c → 21c / 21c → 23ai): Major feature set changes. Requires `UPGRADE SCRIPT`; typically involves `STARTUP UPGRADE` mode, running `catctl.pl`, extensive testing. Oracle recommends **pre‑upgrade checklist** (200+ steps) and **post‑upgrade validation**.
- **12c → 18c / 19c**: In‑place upgrade supported; `ORACLE_HOME` can be same or new. **PDB upgrade**: `ALTER PLUGGABLE DATABASE ALL UPGRADE;` after CDB upgrade.
- **21c → 23ai**: New features: JSON relational duality, automatic indexing, vector search. Upgrade path same as other major versions.

### K.8 Patch management

- **Patch Set Update (PSU)**: Critical security and bug fixes. Quarterly (`Jan, Apr, Jul, Oct`).
- **Release Update (RU)**: New features + PSU. Less frequent.
- **OPatch**: `opatch apply /patches/` — apply to `ORACLE_HOME`.
- **Rolling patch**: For RAC — one node at a time; `opatch apply -rolling`.
- **Auto‑patch**: OCI Autonomous Database applies patches automatically.
- **Pre‑patch steps**: Run `UTLRP` (recompile invalid objects); backup; test in staging.
- **Post‑patch steps**: `UTLIRP` (recompile with `IMU`); run `catctl.pl`; validate.

## L. Extensions, Plugins & Ecosystem

| Name | Category | Purpose | Install | License | Compatibility | Maintained |
|---|---|---|---|---|---|---|
| `Oracle Text` (CTXSYS) | Full‑text search | `CONTAINS()`, `FREETEXT()`, themes, themes, lexers | Built‑in (install option) | Oracle Tech | 10g+ | Active |
| `Oracle Machine Learning (OML)` | In‑DB ML | `DBMS_DATA_MINING`; logistic regression, k‑means, NMF | `OML4R` package; Oracle Advanced Analytics | Oracle | 11g+ | Active |
| `Oracle R` | In‑DB R | Run R scripts from SQL; `DBMS_R` package | `R` integration; Oracle Advanced Analytics | Oracle | 12c+ | Active |
| `Oracle Data Pump` | Data movement | `expdp`/`impdp`; network link export/import | Built‑in | Oracle | All | Active |
| `Oracle GoldenGate` | CDC / replication | Real‑time data replication, | Separate license | Oracle | 10g+ | Active |
| `Oracle Advanced Analytics` | Advanced features | Mining, R integration, TDE key mgmt | Add‑on option | Oracle | 11g+ | Active |
| `Oracle Real Application Testing` | Workload replay | Replay captured workload on new hardware | `UTL_REPLAY` package | Oracle | 11g+ | Active |

### L.1 Oracle Text (CONTEXT index) installation

```bash
-- On Linux: ensured during DB install; if missing:
$ORACLE_HOME/ctx/bin/ctxctl -version

-- Create CONTEXT index
CREATE INDEX idx_emp_resume ON employees (resume_text) INDEXTYPE IS CTXSYS.CONTEXT;

-- Basic search
SELECT emp_name, salary FROM employees WHERE CONTAINS(resume_text, 'Oracle AND (DBA OR manager)') > 0;

-- Add preference for English language
BEGIN
  CTXSYS.CTX_DDL.SET_ATTRIBUTE(
    index_name => 'idx_emp_resume',
    attribute => 'FILTER',
    name => 'NULL_FILTER');
  CTXSYS.CTX_DDL.SET_ATTRIBUTE(
    index_name => 'idx_emp_resume',
    attribute => 'LEXER',
    name => 'ENGLISH_LEXER');
END;
/
```

### L.2 Extension lifecycle

- **Built‑in**: Oracle Text, Data Pump, R integration — always available (if option licensed).
- **Optional**: Oracle Machine Learning, Advanced Analytics — purchased as add‑on; enabled via `CATALOG.sql` or `admin/catproc/rdbms/admin/`.
- **GoldenGate**: Separate software installation; integrates via admin APIs.
- **De‑installation**: Some optional components can be removed via `opatch`; others remain for compatibility.

## M. Workload Profiles (Production-Ready Configurations)

### M.1 Local dev

| Assumption | Value |
|---|---|
| Data size | < 1 GB |
| Users | 1–5 concurrent |
| `SGA_TARGET` | 1–2 GB |
| `PGA_AGGREGATE_TARGET` | 512 MB |
| `PROCESSES` | 50 |
| `OPEN_CURSORS` | 50 |
| Parallelism | `LIMITED` (degree 2) |
| Auditing | Disabled |
| Backup | Export dump only |

**Init parameters snippet:**
```sql
ALTER SYSTEM SET SGA_TARGET = 2G SCOPE = SPFILE;
ALTER SYSTEM SET PGA_AGGREGATE_TARGET = 512M SCOPE = SPFILE;
ALTER SYSTEM SET PROCESSES = 50 SCOPE = SPFILE;
ALTER SYSTEM SET OPEN_CURSORS = 50 SCOPE = SPFILE;
ALTER SYSTEM SET PARALLEL_DEGREE_POLICY = LIMITED SCOPE = SPFILE;
```

### M.2 Small prod

| Assumption | Value |
|---|---|
| Data size | 1 GB – 100 GB |
| Users | 20–50 concurrent |
| `SGA_TARGET` | 4–8 GB (15–25% of 32 GB server) |
| `PGA_AGGREGATE_TARGET` | 2 GB (6% of 32 GB) |
| `PROCESSES` | 200 |
| `OPEN_CURSORS` | 1000 |
| Parallelism | `AUTO` (warehouse) or `LIMITED 4` (OLTP) |
| Auditing | Enabled (fine‑grained) |
| Backup | RMAN full + archivelog |

**Init parameters snippet:**
```sql
ALTER SYSTEM SET SGA_TARGET = 4G SCOPE = SPFILE;
ALTER SYSTEM SET PGA_AGGREGATE_TARGET = 2G SCOPE = SPFILE;
ALTER SYSTEM SET PROCESSES = 200 SCOPE = SPFILE;
ALTER SYSTEM SET OPEN_CURSORS = 1000 SCOPE = SPFILE;
ALTER SYSTEM SET PARALLEL_DEGREE_POLICY = AUTO SCOPE = SPFILE;
-- Resource Manager plan
BEGIN
  DBMS_RESOURCE_MANAGER.CREATE_PLAN(
    plan => 'DEFAULT_CPU_PLAN');
  DBMS_RESOURCE_MANAGER.CREATE_CONSUMER_GROUP(
    plan => 'DEFAULT_CPU_PLAN', consumer_group => 'LOW');
  DBMS_RESOURCE_MANAGER.CREATE_CONSUMER_GROUP(
    plan => 'DEFAULT_CPU_PLAN', consumer_group => 'MEDIUM');
  DBMS_RESOURCE_MANAGER.CREATE_CONSUMER_GROUP(
    plan => 'DEFAULT_CPU_PLAN', consumer_group => 'HIGH');
  DBMS_RESOURCE_MANAGER.CREATE_PLAN_DIRECTIVE(
    plan => 'DEFAULT_CPU_PLAN', group => 'HIGH', amount => 50);
  DBMS_RESOURCE_MANAGER.CREATE_PLAN_DIRECTIVE(
    plan => 'DEFAULT_CPU_PLAN', group => 'MEDIUM', amount => 30);
  DBMS_RESOURCE_MANAGER.CREATE_PLAN_DIRECTIVE(
    plan => 'DEFAULT_CPU_PLAN', group => 'LOW', amount => 20);
  DBMS_RESOURCE_MANAGER.VALIDATE_PENDING_AREA;
  DBMS_RESOURCE_MANAGER.SET_CHANGE_PLAN('DEFAULT_CPU_PLAN');
END;
/
```

### M.3 Medium prod

| Assumption | Value |
|---|---|
| Data size | 100 GB – 1 TB |
| Users | 100–300 concurrent |
| `SGA_TARGET` | 16–32 GB (25–50% of 64 GB server) |
| `PGA_AGGREGATE_TARGET` | 8–12 GB (12–19% of 64 GB) |
| `PROCESSES` | 500 |
| `OPEN_CURSORS` | 2000 |
| Parallelism | `AUTO` with Resource Manager |
| Auditing | Enabled (Unified) |
| Backup | RMAN incremental + archivelog |

**Init parameters snippet:**
```sql
ALTER SYSTEM SET SGA_TARGET = 20G SCOPE = SPFILE;
ALTER SYSTEM SET PGA_AGGREGATE_TARGET = 10G SCOPE = SPFILE;
ALTER SYSTEM SET PROCESSES = 500 SCOPE = SPFILE;
ALTER SYSTEM SET OPEN_CURSORS = 2000 SCOPE = SPFILE;
ALTER SYSTEM SET PARALLEL_DEGREE_POLICY = AUTO SCOPE = SPFILE;
-- Resource Manager plan as in small prod, with more consumer groups
```

### M.4 High-throughput

| Assumption | Value |
|---|---|
| Data size | 1 TB – 10 TB |
| Users | 500–1000 concurrent |
| `SGA_TARGET` | 40–64 GB (60–80% of 128 GB server) |
| `PGA_AGGREGATE_TARGET` | 20–30 GB (15–25% of 128 GB) |
| `PROCESSES` | 1000+ |
| `OPEN_CURSORS` | 5000 |
| Parallelism | `AUTO` + Resource Manager consumer groups |
| Auditing | Enabled; regularly purge |
| Backup | RMAN incremental + archivelog; RMAN compression |

**Init parameters snippet:**
```sql
ALTER SYSTEM SET SGA_TARGET = 50G SCOPE = SPFILE;
ALTER SYSTEM SET PGA_AGGREGATE_TARGET = 25G SCOPE = SPFILE;
ALTER SYSTEM SET PROCESSES = 2000 SCOPE = SPFILE;
ALTER SYSTEM SET OPEN_CURSORS = 5000 SCOPE = SPFILE;
ALTER SYSTEM SET PARALLEL_DEGREE_POLICY = AUTO SCOPE = SPFILE;
-- Resource Manager with many consumer groups for OLTP, BW, reporting
```

### M.5 Read-heavy

| Assumption | Value |
|---|---|
| Data size | 10 GB – 500 GB |
| Users | Multiple read-only; few writers |
| `SGA_TARGET` | 16–32 GB |
| `PGA_AGGREGATE_TARGET` | 8 GB |
| `PROCESSES` | 300 |
| `OPEN_CURSORS` | 1000 |
| Parallelism | `AUTO`; enable result cache |
| Auditing | Enabled, minimal |
| Backup | RMAN + active standby (Data Guard) |

**Init parameters snippet:**
```sql
ALTER SYSTEM SET SGA_TARGET = 20G SCOPE = SPFILE;
ALTER SYSTEM SET PGA_AGGREGATE_TARGET = 8G SCOPE = SPFILE;
ALTER SYSTEM SET PROCESSES = 300 SCOPE = SPFILE;
ALTER SYSTEM SET OPEN_CURSORS = 1000 SCOPE = SPFILE;
ALTER SYSTEM SET RESULT_CACHE_MAX_SIZE = 500M SCOPE = SPFILE;
ALTER SYSTEM SET PARALLEL_DEGREE_POLICY = AUTO SCOPE = SPFILE;
-- Data Guard for read offload
```

### M.6 Write-heavy

| Assumption | Value |
|---|---|
| Data size | 1 GB – 100 GB |
| Users | 1–5 writers; many readers |
| `SGA_TARGET` | 8–16 GB |
| `PGA_AGGREGATE_TARGET` | 4 GB |
| `PROCESSES` | 200 |
| `OPEN_CURSORS` | 500 |
| Parallelism | `LIMITED 4` to prevent over‑parallelism on writes |
| Auditing | Enabled |
| Backup | RMAN frequent incremental |

**Init parameters snippet:**
```sql
ALTER SYSTEM SET SGA_TARGET = 12G SCOPE = SPFILE;
ALTER SYSTEM SET PGA_AGGREGATE_TARGET = 4G SCOPE = SPFILE;
ALTER SYSTEM SET PROCESSES = 200 SCOPE = SPFILE;
ALTER SYSTEM SET OPEN_CURSORS = 500 SCOPE = SPFILE;
ALTER SYSTEM SET PARALLEL_DEGREE_POLICY = LIMITED SCOPE = SPFILE;
-- Resource Manager to prioritize writer workload
```

### M.7 Analytics

| Assumption | Value |
|---|---|
| Data size | 100 GB – 10 TB |
| Users | 1–20 ad‑hoc analytical queries |
| `SGA_TARGET` | 64–128 GB (50–80% of 256 GB server) |
| `PGA_AGGREGATE_TARGET` | 30–60 GB |
| `PROCESSES` | 1000 |
| `OPEN_CURSORS` | 5000 |
| Parallelism | `AUTO`; high DOP for large scans |
| Auditing | Enabled; partition‑pruned |
| Backup | RMAN incremental + archivelog; Data Guard |

**Init parameters snippet:**
```sql
ALTER SYSTEM SET SGA_TARGET = 100G SCOPE = SPFILE;
ALTER SYSTEM SET PGA_AGGREGATE_TARGET = 50G SCOPE = SPFILE;
ALTER SYSTEM SET PROCESSES = 1000 SCOPE = SPFILE;
ALTER SYSTEM SET OPEN_CURSORS = 5000 SCOPE = SPFILE;
ALTER SYSTEM SET PARALLEL_DEGREE_POLICY = AUTO SCOPE = SPFILE;
-- Result cache for repeated analytical queries
```

> **Note:** These profiles are **starting points to be validated with AWR/STATSPACK load testing**, not optimal values. Adjust based on actual query patterns, data distribution, and hardware.

## N. Troubleshooting & Anti-Patterns

### N.1 Connection exhaustion

- **Symptom**: `ORA-00020: maximum number of sessions exceeded` or `ORA-00007: cannot open process`.
- **Diagnose**: `SELECT * FROM V$SESSION` — count sessions; `SELECT * FROM V$PROCESS` — count processes; compare to `PROCESSES` parameter.
- **Root causes**: Connection leak (apps not closing sessions); `PROCESSES` too low for workload; shared server `SESSIONS` limit reached.
- **Fix**: Increase `PROCESSES`/`SESSIONS`; fix app code to close connections; switch to shared server if many idle clients.
- **Prevent**: Monitor session count; set connection pool `maxLifetime`; use dedicated proxy (Oracle Connection Manager).

### N.2 High memory usage

- **Symptom**: OS swap, ORA-04030 (PGA memory exhausted), SGA paging.
- **Diagnose**: `SELECT * FROM V$PGASTAT;` — see `pga_alloc`, `pga_free`; `SELECT * FROM V$SGASTAT;` — see SGA components; `top` for OS memory.
- **Root causes**: `SGA_TARGET` too large for RAM; `PGA_AGGREGATE_TARGET` too small; large sorts/hash spilling to temp; undeclared global variables in PL/SQL.
- **Fix**: Tune `SGA_TARGET`/`PGA_AGGREGATE_TARGET`; optimize queries to reduce sort size; increase temp tablespace; reduce PL/SQL state size.
- **Prevent**: Right‑size memory parameters during install; monitor 48‑72 hours after change.

### N.3 Poor partition pruning

- **Symptom**: Full table scans; high I/O; query latency > expected.
- **Diagnose**: `EXPLAIN PLAN` — check for `PARTITION RANGE ITERATOR` missing; `V$TABLEACCESS` — check access method; `PARTITION` view — verify partition pruning predicate.
- **Root causes**: Partition pruning column not in WHERE clause; partition bound mis‑aligned with query values; stale statistics.
- **Fix**: Ensure WHERE clause references partition key; `DBMS_STATS.GATHER_TABLE_STATS` with `ESTIMATE_PERCENT => DBMS_STATS.AUTO_SAMPLE_SIZE`; verify partition bounds.
- **Prevent**: Design partitions based on query filter columns; run `DBMS_STATS` after load.

### N.4 ORA-01652: unable to extend temp segment

- **Symptom**: Sort/hash operation fails; query aborts.
- **Diagnose**: `SELECT * FROM V$TEMPSPACEUSAGE;` — see tablespace, session, operation; `ALTER TABLESPACE temp ADD TEMPFILE 'path' SIZE 10G AUTOEXTEND ON;`
- **Root causes**: Sort area too large for available temp; insufficient temp file size; many concurrent sorts.
- **Fix**: Increase temp datafile size; reduce sort area via `PGA_AGGREGATE_TARGET`; optimize query to reduce intermediate row count.
- **Prevent**: Size temp tablespace based on max sort/hash; monitor temp usage; set `PGA_AGGREGATE_TARGET` appropriately.

### N.5 Deadlock detected (ORA-00060)

- **Symptom**: Transaction aborted; application error.
- **Diagnose**: Application logs; `V$SESSION` — identify deadlock victims; `V$PROCESS` — OS processes; `ORA-00060` detail (which locks involved).
- **Root causes**: Two sessions locking same objects in different order; long-running transactions holding locks; application‑level deadlock.
- **Fix**: Reorder object access; use `SELECT ... FOR UPDATE` with consistent order; set `LOCK_TIMEOUT`; break long transactions into smaller units.
- **Prevent**: Design transaction flow with lock ordering; use application‑level serialization; keep transactions short.

### N.6 Stale statistics leading to bad plans

- **Symptom**: optimizer chooses full table scan instead of index; poor cardinality estimates.
- **Diagnose**: `SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY_CURSOR(sql_id => '...', child_number => 0));` — check plan; `SELECT * FROM V$TABLE_STATISTICS;` — check stats; `SELECT stale_stats FROM USER_TAB_STATISTICS;` — verify.
- **Root causes**: `DBMS_STATS` not gathered after load; partition changed without `MSCK REPAIR` equivalent; `ESTIMATE_PERCENT` too low.
- **Fix**: `DBMS_STATS.GATHER_TABLE_STATS` with `DEGREE => 'AUTO'`; `DBMS_STATS.SET_TABLE_STATS` if known; `DBMS_STATS.SET_INDEX_STATS`.
- **Prevent**: Schedule `DBMS_STATS.AUTO_TASK`; gather stats after any DDL/DML; use `DBMS_STATS.AUTO_SAMPLE_SIZE`.

### N.7 Writer-reader conflicts

- **Symptom**: Reader sees ORA-01555 (snapshot too old); writer blocked by reader lock.
- **Diagnose**: `V$SESSION` — check undo blocks getting; `V$TRANSACTION` — active locks; `V$SESSION_WAIT` — wait events.
- **Root causes**: Undo retention too short for reader’s query duration; writer commits frequently changing data reader is using; `READ COMMITTED` isolation without proper undo.
- **Fix**: Increase `UNDO_RETENTION`; increase undo tablespace size; use `SET TRANSACTION ISOLATION LEVEL READ ONLY` for long reads; ensure adequate undo.
- **Prevent**: Size undo based on max query duration + safety margin; use `FLASHBACK` features for debugging; avoid mixing long reads with high-write workloads.

### N.8 ORA-01555: snapshot too old

- **Symptom**: Query fails with “snapshot too old”; undo retention exceeded.
- **Diagnose**: `SELECT * FROM V$UNDOSTAT;` — see undo retention, max query length; `ALTER SYSTEM SET UNDO_RETENTION = 3600;` — increase retention.
- **Root causes**: `UNDO_RETENTION` too short; undo tablespace too small for workload; long‑running queries (> retention) reading old data.
- **Fix**: Increase `UNDO_RETENTION`; add datafiles to undo tablespace; break long query into smaller chunks; use `READ ONLY` transactions for long reports.
- **Prevent**: Set `UNDO_RETENTION` based on longest query + 20% margin; monitor `V$UNDOSTAT` for max undo size.

### N.8 Overusing `SELECT *`

- **Symptom**: High I/O, long parse times, large result sets.
- **Diagnose**: `EXPLAIN PLAN` — check for full table scan; `V$SQL` — high parse count; application profiling.
- **Root causes**: Lazy querying habit; not reviewing needed columns; ORM default.
- **Fix**: Always specify `SELECT col1, col2, ...`; use `DESCRIBE` to understand schema.
- **Prevent**: Adopt “explicit columns” standard in team; use code linter; query builder that forces listing.

### N.9 Index usage degeneration

- **Symptom**: Index not used; full table scan; query slow.
- **Diagnose**: `EXPLAIN PLAN` — check access method; `SELECT * FROM V$SESSION_LONGOPS`; `SELECT clustering_factor FROM USER_INDEXES;` — high CF = poor locality.
- **Root causes**: Index fragmented; statistics stale; query predicate not matching index column; function‑based index not used.
- **Fix**: `ALTER INDEX idx_name REBUILD ONLINE;`; `DBMS_STATS.GATHER_INDEX_STATS`; ensure predicate matches index column; consider function‑based index.
- **Prevent**: Regular index maintenance; stats gathering after load; test new queries with EXPLAIN.

### N.10 TNS‑03505: Failure in identifying client session

- **Symptom**: Client cannot connect; `TNS-03505` in listener log.
- **Diagnose**: `lsnrctl status`; `tnsping`; check `sqlnet.ora`; verify listener is up.
- **Root causes**: Listener not running; `sqlnet.ora` mis‑configured; `tnsnames.ora` syntax error; firewall blocking port.
- **Fix**: Start listener (`lsnrctl start`); fix `sqlnet.ora`/`tnsnames.ora`; open firewall port 1521.
- **Prevent**: Verify listener up after reboot; maintain config files; use configuration management.

## O. Quick Reference & Checklists

### O.1 Essential admin commands

```sql
-- Check parameter values
SELECT name, value FROM v$parameter WHERE name IN (
  'SGA_TARGET', 'PGA_AGGREGATE_TARGET', 'PROCESSES', 'SESSIONS',
  'OPEN_CURSORS', 'PARALLEL_DEGREE_POLICY', 'UNDO_RETENTION'
);

-- Check instance type (CDB/PDB)
SELECT name, open_mode FROM V$CONTAINERS;

-- Check SGA/PGA usage
SELECT * FROM V$SGASTAT;      -- SGA breakdown
SELECT * FROM V$PGASTAT;      -- PGA breakdown

-- Check active sessions
SELECT sid, serial#, username, machine, program, status 
FROM v$session WHERE status = 'ACTIVE';

-- Check wait events
SELECT event, total_waits, time_waited FROM v$system_event ORDER BY time_waited DESC;

-- Check resource manager plan
SELECT plan, status FROM DBA_RESOURCE_PLANS WHERE name = 'DEFAULT_CPU_PLAN';

-- Check buffer cache hit ratio
SELECT * FROM V$BUFFER_POOL;

-- Check TNS listener status
!lsnrctl status

-- Enable result cache
ALTER SYSTEM SET RESULT_CACHE_MAX_SIZE = 100M SCOPE = SPFILE;

-- Enable unified auditing
AUDIT SYSTEM;
AUDIT SELECT TABLE, INSERT TABLE, UPDATE TABLE, DELETE TABLE BY ACCESS;
```

### O.2 Production readiness checklist

- [ ] `SGA_TARGET` is set to 60–80% of server RAM; `SGA_MAX_SIZE` is ≥ `SGA_TARGET × 1.2`.
- [ ] `PGA_AGGREGATE_TARGET` is set to 20–30% of server RAM.
- [ ] `PROCESSES` and `SESSIONS` are sized to peak concurrent connections + headroom.
- [ ] `OPEN_CURSORS` is ≥ typical max open cursors per session (500–1000).
- [ ] `UNDO_RETENTION` is set to guarantee Flashback Query window (900–3600 s prod).
- [ ] `PARALLEL_DEGREE_POLICY` is `AUTO` for warehouse; `LIMITED` (e.g., 4) for OLTP.
- [ ] Result cache `RESULT_CACHE_MAX_SIZE` is set (100M–500M) if repeated reads exist.
- [ ] Temp tablespace has auto‑extensible datafiles; at least 2 temp groups.
- [ ] `PGA_AGGREGATE_LIMIT` is not set to a value that kills large sorts.
- [ ] Buffer cache hit ratio > 95% (check `V$BUFFER_POOL_HITRATIO`).
- [ ] No ORA-01652 (temp space exceeded) in last 30 days; if yes, increase temp or optimize sorts.
- [ ] `RESOURCE_MANAGER_PLAN` is active if multiple workloads compete for CPU.
- [ ] `INBOUND_TIMEOUT` is set (60 s) to disconnect stale clients.
- [ ] Listener `INBOUND_TIMEOUT` matches DB idle timeout; no orphaned connections.
- [ ] Connection pool `maxLifetime` set ≤ 30 min; connections recycled before expiry.
- [ ] HTTPS/SSL configured for DB access; encryption in transit enabled (`SQLNET.ENCRYPTION`).
- [ ] TDE (Transparent Data Encryption) enabled for sensitive tablespaces/columns.
- [ ] Auditing enabled (Unified or Fine‑grained) for compliance.
- [ ] Backup strategy in place (RMAN full + incremental + archivelog; verified restore).
- [ ] HS2 HA setup: multiple instances behind load balancer; shared HMS (for CDB/PDB).
- [ ] Kerberos or network authentication configured for production; password files protected.
- [ ] Network firewall rules: listener port (1521) restricted to trusted hosts.
- [ ] Monitoring dashboards configured (AWR reports, ASH, EM Express, JMX metrics).
- [ ] Health‑check script verified and running periodically.
- [ ] Patch plan in place (PSU/RU schedule; test in staging before prod).

### O.3 Commonly used tools

- **CLI**: `sqlplus`, `sqlcl`, `sqlplus / as sysdba`, `lsnrctl`, `dgmgrl`
- **GUI**: Oracle Database Console (EM Express), Oracle SQL Developer, Oracle Enterprise Manager
- **Configuration**: `init.ora` / `spfile.ora`, `listener.ora`, `tnsnames.ora`, `sqlnet.ora`
- **Backup**: `RMAN` (Recovery Manager), `expdp`/`impdp` (Data Pump), `OS` copy (user‑managed)
- **Monitoring**: AWR reports, ASH queries, `V$` views, Oracle EM, JMX, Prometheus exporter
- **Auth**: `CONNECT AS SYSDBA`, `ORAPWD` (password file), Kerberos (`Authentication = KERBEROS`), OS auth
- **Extensions**: Oracle Text (`CTXSYS`), Oracle Machine Learning (`DBMS_DATA_MINING`), Advanced Analytics, GoldenGate
- **Table compression**: `ALTER TABLE ... COMPRESS BASIC/OLTP/ARCHIVE`
- **Partitioning**: `PARTITION BY RANGE/LIST/HASH`; `ALTER TABLE ... DROP/PARTITION`
- **Resource Manager**: `DBMS_RESOURCE_MANAGER`, `DBMS_RESOURCE_MANAGER_PR`
- **Security**: TDE, VPD, Fine‑grained auditing, profiles, password complexity
- **Migration**: SQL Developer migration wizard, Liquibase, Flyway, GoldenGate CDC

## Sources

- Oracle Database Documentation: <https://docs.oracle.com/en/database/oracle/oracle-database/23/>
- Oracle Database 23ai Release Notes: <https://www.oracle.com/database/technologies/23ai-relnotes.html>
- Oracle Base: <https://oraclebase.com/>
- OTN Forums: <https://community.oracle.com/>
- Jonathan Lewis Oracle Blog: <https://jonathanlewis.wordpress.com/>
- Tanel Poder's Blog: <https://tanelpoder.com/>
- Oracle Metalink (Doc IDs): Various (accessible via My Oracle Support)
- Oracle Press Books: "Oracle Database 19c Performance Tuning Recipes", "Oracle Database 12c: The Complete Reference"
- OCI Documentation: <https://docs.oracle.com/en/iaas/>
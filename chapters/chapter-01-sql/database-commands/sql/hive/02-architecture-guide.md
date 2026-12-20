# Hive — Architecture, Configuration & Efficiency Guide

> Commands reference: [01-commands.md](01-commands.md)
> Versions covered: Hive 3.x on Apache Hive (CDP, HDP, MapR). Query engines: Tez, Spark, Trino, Flink. Last verified: 2026-12-10

## ⚡ Efficiency at a Glance

| Lever | What it saves | Type | Where configured | Section |
|---|---|---|---|---|
| `hive-site.xml` `hive.exec.compress.output` | Compression on write; reduces storage and read I/O | Native | `hive-site.xml` or per-query `SET` | [E](#e-caching--resource-optimization) |
| `hive.exec.dynamic.partition.mode` | Enables dynamic partitioning; prevents accidental static partition insertion | Native | `hive-site.xml` or per-query `SET` | [E](#e-caching--resource-optimization) |
| `hive.exec.max.dynamic.partitions` / `hive.exec.max.dynamic.partitions.per.node` | Caps dynamic partitions; prevents OOM from runaway partition count | Native | `hive-site.xml` | [E](#e-caching--resource-optimization) |
| `hive.cli.print.header` / `hive.cli.print.tables` | Output formatting overhead; disable for scripted workloads | Native | `hive-site.xml` or CLI flag | [E](#e-caching--resource-optimization) |
| Tez vs MapReduce engine | Tez is generally faster; avoids read-write round trips; config via `hive-site.xml` | Native | `hive-site.xml` | [F](#f-performance-tuning) |
| Bucketing + `hive.optimize.bucketing` | Bucket joins/aggregations on join keys; reduces data scanned | Native | `hive-site.xml` or per-query `SET` | [F](#f-performance-tuning) |
| `hive.auto.convert.join` | Auto-convert large joins to map-side; reduces shuffle | Native | `hive-site.xml` or per-query `SET` | [F](#f-performance-tuning) |
| Parquet/ORC file format | Columnar storage with predicate pushdown; huge I/O savings vs text | Native | Table property `FILEFORMAT` | [F](#f-performance-tuning) |
| Bucket pruning (`hive.exec.printbucketpruning`) | Skip unnecessary buckets during join/aggregation | Native | `hive-site.xml` | [F](#f-performance-tuning) |
| LRU Cache (`hive.exec.scratchdir`) | Temporary scratch space; configure on fast disk | Native | `hive-site.xml` | [E](#e-caching--resource-optimization) |
| Server-side Sort (`hive.merge.mapred.conf`) | Merge sort for reduce side; config size and strategy | Native | `hive-site.xml` | [F](#f-performance-tuning) |
| `hive.exec.parallel` | Enable parallel execution of independent operators | Native | `hive-site.xml` | [F](#f-performance-tuning) |
| `hive.server2.idle.operation.timeout` | Idle operation timeout for HiveServer2; prevent connection leaks | Native | `hive-site.xml` | [D](#d-connection-management--pooling) |
| Hue / Beeline connection pooling | Client-level pool settings; `beeline -n` / `-u` | External | `beeline-site.xml` or CLI | [D](#d-connection-management--pooling) |
| Load balancing across HiveServer2 nodes | Distribute client connections across HS2 instances | External | Load balancer | [D](#d-connection-management--pooling) |
| `.hiverc` auto-execution | Initialize session vars, set `SET` commands on connect | Native | `~/.hiverc` | [D](#d-connection-management--pooling) |
| Mother Duck / Spark SQL offload | Offload heavy analytics to Spark/SQL DW; avoid Hive anti-patterns | Managed-service | Connection string / app config | [H](#h-resource-utilization--cost-optimization) |

## Table of Contents

## A. Architecture

Apache Hive is a **data warehouse software** that provides query language (HiveQL / SQL) and abstraction over storage systems (HDFS, S3, ADLS, GCS). Hive does not store data itself; it reads/writes to underlying storage. Hive is typically used via **HiveServer2 (HS2)** — a Thrift/JDBC/ODBC server that accepts client connections and executes queries. Underneath, Hive uses **Tez** or **MapReduce** as the execution engine, with DAG planning, stage planning, and task dispatching.

### A.1 Deployment modes

| Mode | Description | Use case |
|---|---|---|
| **Local mode** | Hive runs in a single JVM; uses local filesystem. | Development, learning, small datasets (< 10 GB) |
| **Embedded mode** | HS2 runs in the same JVM as the client (Beeline). | Quick interactive queries; not for production |
| **Standalone mode** | HS2 is a separate JVM process; clients connect via JDBC/ODBC/Beeline. | Production; supports multiple concurrent clients |
| **YARN cluster mode** | HS2 runs as an YARN application; managed by Hadoop cluster. | Multi-tenant clusters; resource isolation |

### A.2 Execution engine

- **Tez**: DAG-based execution; avoids MapReduce's read-write round trips; generally faster for interactive and iterative workloads. Configurable via `hive-site.xml` (`hive.execution.engine=tez`).
- **MapReduce**: Original engine; suitable for batch workloads that benefit from Hadoop's resource management. Legacy; being phased out.

### A.3 Data model

- **Tables**: Managed (internal) or External. Managed tables: data stored in Hive warehouse dir (`/user/hive/warehouse/`). External tables: data stored outside warehouse; DROP TABLE only removes metadata.
- **Partitions**: Directory-level partitioning (`dt=2026-01-01/`). Pruning occurs when WHERE clause matches partition column values.
- **Buckets**: Hash-based logical bucketing within a table/partition. Used for join optimization, sampling, MCV analysis.
- **SerDes**: Serialization/Deserialization for custom formats (JSON, Avro, Parquet, ORC).

### A.4 Hive Metastore (HMS)

- Central catalog storing schema, partitions, table properties, HDFS/S3 paths.
- **Local Derby** (single-user/dev) or **MySQL/PostgreSQL** (multi-user/prod).
- HMS is a **separate service**; HS2 queries HMS for schema, not the data files directly.
- HMS single-write-multiple-read pattern; lock contention possible under high DDL throughput.

### A.5 Mermaid diagram:

```mermaid
flowchart TB
    subgraph Client["Client (Beeline, JDBC app)"]
        C["Connection"] -->|JDBC/Thrift| HS2["HiveServer2"]
    end
    HS2 -->|Metastore query| HMS["HMS (MySQL/PostgreSQL)"]
    HS2 -->|DAG plan| TezEngine["Tez Engine"]
    TezEngine -->|Read| FS["HDFS / S3 / ADLS"]
    TezEngine -->|Write| FS
    HS2 -->|Status/Metrics| Metrics["Metrics / Monitoring"]
```

## B. Installation & Environment Configuration

### B.1 Install methods

| Method | Command | Notes |
|---|---|---|
| **CDP (Cloudera Data Platform)** | `sudo cluv manager install hive` | CDP auto-configures HMS, HS2, Tez. Recommended for enterprise. |
| **HDP (Hortonworks Data Platform)** | `yum install -y hive hive-hcatalog` | Manual config needed for HMS, HS2. |
| **From Apache tarball** | `./bin/hive --service hs2` | Manual setup; good for learning. |
| **Docker** | `docker run -p 10000:10000 apache/hive` | Quick dev setup; limited customization. |
| **Cloudera Manager** | Web UI: Add Service → Hive | Best practice for production; handles all config. |

### B.2 Hive-site.xml key properties

| Property | Default | Recommended prod | Description |
|---|---|---|---|
| `hive.exec.compress.output` | `true` | `true` | Compress job output. Reduces storage/transfer I/O. |
| `hive.exec.dynamic.partition.mode` | `strict` | `nonstrict` | Allow dynamic partitions. `strict` throws error if no static partition in INSERT. |
| `hive.exec.max.dynamic.partitions` | `100` | `1000` | Max dynamic partitions per query. Prevent OOM. |
| `hive.exec.max.dynamic.partitions.per.node` | `10` | `100` | Max dynamic partitions per mapper/reducer. |
| `hive.auto.convert.join` | `true` | `true` | Auto-convert large joins to map-side join. Reduces shuffle. |
| `hive.merge.mapred.conf` | `true` | `true` | Enable small file merge at end of job. Reduces number of output files. |
| `hive.exec.parallel` | `false` | `true` | Execute independent operators in parallel. Speedup for wide DAGs. |
| `hive.cli.print.header` | `true` | `false` | Disable header in CLI output for scripted workloads. |
| `hive.exec.scratchdir` | `/tmp` | Fast disk / SSD | Scratch directory for MapReduce/Tez spills. |
| `hive.merge.tez.input` | `false` | `true` | Merge small input files before Tez execution. |
| `hive.enforce.bucketing` | `false` | `true` | Enforce bucketing during writes. Improves join/aggregation pushdown. |

### B.3 Version-specific notes

| Version | Key changes |
|---|---|
| **Hive 3.x** (current) | Tez default engine; HMS MySQL/PostgreSQL support; bucketing improvements; ORC/Parquet support expanded. |
| **Hive 2.x** | MapReduce default; HS2 introduced; HDFS/S3 coexistence. |
| **Hive 1.x** | Old SQL features; no HS2; Ivy/before. |

### B.4 Docker Compose example (dev)

```yaml
services:
  hive:
    image: apache/hive:3.1.3
    environment:
      - HIVE_CONCURRENCY=TRUE
      - HIVE_EXEC_ENGINE=tez
    ports:
      - "10000:10000"
    volumes:
      - ./hive-conf:/etc/hive/conf
      - ./data:/data
```

### B.5 Config validation commands

```sql
-- Via Beeline
beeline -u "jdbc:hive2://localhost:10000/default" -e "SET hive.exec.compress.output;"
beeline -u "jdbc:hive2://localhost:10000/default" -e "SET;"
-- List all Hive configuration
beeline -u "jdbc:hive2://localhost:10000/default" -e "SELECT * FROM sys.x$parameter;"
```

### B.6 Dev / staging / prod differences

| Area | Dev | Staging | Prod |
|---|---|---|---|
| `hive.exec.compress.output` | `false` (dev speed) | `true` | `true` |
| `hive.exec.parallel` | `false` | `true` | `true` |
| Execution engine | MapReduce | Tez | Tez |
| HMS | Embedded Derby | External MySQL | External PostgreSQL |
| `hive.exec.max.dynamic.partitions` | `100` | `500` | `1000` |
| Connection pool size | Small (10–20) | Medium (30–50) | Large (100+) |
| Scratch dir | `/tmp` | Dedicated SSD | Dedicated fast storage |

## C. Configuration Reference

| Parameter | Purpose | Unit | Default | Starting point | Change scope | Impacts | When to change | Trade-offs |
|---|---|---|---|---|---|---|---|---|
| `hive.exec.compress.output` | Compress job output files | boolean | `true` | `true` for prod | `hive-site.xml` / per-query `SET` | Storage size, transfer time | Always enable in prod | Compression CPU overhead; choose codec based on workload |
| `hive.exec.dynamic.partition.mode` | Allow dynamic partitions | enum: `strict`/`nonstrict` | `strict` | `nonstrict` for flexibility | `hive-site.xml` | Partition insertion behavior | Use `strict` for data quality; `nonstrict` for dev | `strict` prevents accidental data issues |
| `hive.exec.max.dynamic.partitions` | Max dynamic partitions per query | count | `100` | `500` for staging | `hive-site.xml` | OOM prevention | Increase if queries fail with partition limit | Higher = more flexibility, risk of OOM |
| `hive.auto.convert.join` | Auto-convert joins to map-side | boolean | `true` | `true` | `hive-site.xml` / per-query `SET` | Join performance, shuffle reduction | Keep `true` for star schemas | May not convert if predicate too complex |
| `hive.merge.mapred.conf` | Merge small output files | boolean | `true` | `true` | `hive-site.xml` | Number of output files, NameNode load | Always enable | Merge adds slight overhead, reduces file count |
| `hive.exec.parallel` | Execute independent operators in parallel | boolean | `false` | `true` for wide DAGs | `hive-site.xml` | Query latency, CPU usage | Enable for analytic queries | May cause resource contention on shared clusters |
| `hive.cli.print.header` | Print column headers in output | boolean | `true` | `false` for scripts | `hive-site.xml` / CLI | Output formatting overhead | `false` for all scripted workloads | Visual output unaffected |
| `hive.exec.scratchdir` | Scratch directory for spills | path | `/tmp` | Fast SSD / RAM disk | `hive-site.xml` | Spill performance, disk wear | Scratches frequently or temp dir slow | Avoid root disk; use separate fast storage |

## D. Connection Management & Pooling

### D.1 HiveServer2 (HS2) connection model

- **HS2 is a Thrift/JDBC/ODBC server** that accepts client connections and executes queries.
- **Each connection = one HS2 session**. Sessions are independent; state is minimal (current database, configured variables).
- **Concurrency**: HS2 handles multiple concurrent queries per connection; thread pool controls number of concurrent queries.
- **Connection pooling** is at the **client level** (Beeline, JDBC driver, Hue). No native server-side pool tunable beyond HS2 thread pool.

### D.2 Client-side connection pooling

| Client | Pooling approach | Key settings |
|---|---|---|
| **Beeline** | Reuse connection; `--reset` to close | `beeline -u JDBC_URL`; set `hive.cli.print.header=false` in `.beelineinit` |
| **JDBC** | Use connection pool (HikariCP, C3P0, DBCP) | `minimumIdle`, `maximumPoolSize`, `idleTimeout`, `maxLifetime` |
| **Hue** | Built-in pool; configure via Hue UI | `pool_size`, `max_idle_time`, `connection_timeout` |
| **Python (pyhive / sqlalchemy)** | Use DB-API pool; create engine per process | `pool_size`, `max_overflow`, `pool_timeout` |

### D.3 HS2 thread pool configuration

| Property | Default | Recommended prod | Description |
|---|---|---|---|
| `hive.server2.thread.factory` | `org.apache.hadoop.hive.server.HiveServer2ThreadFactory` | Same or custom | Thread factory for HS2 server threads |
| `hive.server2.threadpool.size` | `0` (no pool, direct threads) | `100–200` | Size of thread pool for query execution |
| `hive.server2.threadpool.keep.alive` | `10` seconds | `30` seconds | Keep-alive time for idle pool threads |
| `hive.server2.idle.operation.timeout` | `0` (no timeout) | `300` seconds | Idle operation timeout; prevent connection leaks |

### D.4 Connection limits

- **HS2 thread pool**: Limited by `hive.server2.threadpool.size`. Exceeding creates queue/timeout.
- **Per-client**: No hard limit; client OS/file descriptor limits apply.
- **HMS**: No connection limit; limited by database (MySQL/PostgreSQL) max connections.

### D.5 Idle connection management and timeouts

- **`hive.server2.idle.operation.timeout`**: Timeout for idle operations on a connection. After timeout, HS2 closes the operation but keeps the connection.
- **`hive.server2.idle.close.timeout`**: Timeout for idle connections; connection closed after this period.
- **Best practice**: Set both to 300–600 seconds; configure client pool to recycle connections before timeout.

### D.6 Connection reuse (driver-level pool settings)

| Driver | Recommended approach |
|---|---|
| **Beeline** | Use persistent connection; set `beeline -n user -p pass` for auth; reuse same session for related queries |
| **JDBC + HikariCP** | `hikariConfig.setMaximumPoolSize(50);` `hikariConfig.setConnectionTimeout(30000);` |
| **Python pyhive** | `Session = get_session(...);` reuse session; `session.close()` when done |
| **Hue** | Hue manages pool internally; no manual config needed |

### D.7 Connection monitoring

```sql
-- Via Beeline / JDBC
beeline -u "jdbc:hive2://localhost:10000/default" -e "SHOW TABLES;"
-- Check HS2 daemon status
jps | grep HiveServer2
-- Thread pool usage
beeline -u "jdbc:hive2://localhost:10000/default" -e "SET hive.daemon.logger=INFO; SHOW STATUS LIKE 'thread_pool';"
```

### D.8 Pooling best practices

- **Size pool** to expected concurrent queries × 1.5–2.0.
- **Set idle timeout** 30–60 seconds less than pool recycle time.
- **Monitor HS2 metrics**: active threads, queue length, rejected connections.
- **Use load balancer** in front of multiple HS2 instances for horizontal scale-out.

### D.9 High-availability (HS2 HA)

- Run **multiple HS2 instances** behind a **load balancer** (TCP port 10000).
- **Shared HMS** (MySQL/PostgreSQL) ensures consistent metadata.
- **Client reconnection**: JDBC/Beeline will reconnect to another HS2 instance if one fails.
- **State**: Minimal per-connection state; session variables reset on reconnect.

## E. Caching & Resource Optimization

### E.1 Result cache / query cache

- **Hive does not result-cache** across queries.
- **HS2 does not cache query results** by default.
- **Beeline result format** can cache output locally (client-side), but not shared.
- **Third-party**: integrate with Tachyon, Alluxio, or use Iceberg layer for caching.

### E.2 HDFS / OS block cache

- **HDFS DataNode** has block cache (LRU, 40% of heap by default).
- **OS page cache** caches file blocks for any file on HDFS/S3.
- **Benefit**: Repeated reads of same data hit cache; reduces disk I/O.
- **No Hive config needed**; benefit depends on workload and cluster memory.

### E.3 Bucket cache / temp scratch space

- **`hive.exec.scratchdir`**: Directory for MapReduce/Tez spills.
- **LRU cache** within scratch dir for intermediate files.
- **Configure on fast disk** (SSD or dedicated spindle); avoid root disk.
- **`hive.exec.local.scratchdir`**: Per-mapper scratch dir (also configurable).

### E.4 Cost-based optimization (CBO) cache

- **Hive CBO** uses statistics (column min/max, NDV) for predicate pushdown, join optimization.
- **Statistics generated**: `ANALYZE TABLE table_name COMPUTE STATISTICS FOR COLUMNS;`
- **Cached in HMS**; used by optimizer for cost-based planning.
- **No TTL**; refreshed manually or via `MSCK REPAIR TABLE`.

### E.5 Materialized views

- **Not supported** in standard Hive. Use **Iceberg** or **Delta Lake** layers above Hive for materialized view semantics.
- **Hive 3.x**: `CREATE MATERIALIZED VIEW` is **not** a native feature; some Hive-derived products (e.g., Cloudera) may offer it.

### E.6 External caches (Redis, Squid, etc.)

- **Not natively integrated**. Some clusters use Redis for YARN resource tracking, not Hive query caching.
- **Application-level**: cache results in Redis or Memcached if needed.

### E.7 TTL / expiration

- **Not applicable** for Hive query cache. Data lifecycle managed via partitions (`DROP PARTITION Dt='2026-01-01'` DDL), bucket expiration, or external orchestrator.

### E.8 Active defrag / optimization

- **`hive.merge.mapred.conf` / `hive.merge.tez.input`**: Merge small files at end of job.
- **`MSCK REPAIR TABLE`**: Refresh partition metadata.
- **`VACUUM`** (Hive 3.x): Delete data files no longer referenced by any partition.
- **Bucket compaction**: `INSERT OVERWRITE TABLE ... CLUSTER BY ...;` or Iceberg `OPTIMIZE`.

## F. Performance Tuning

### F.1 Index types

- **Hive has no traditional indexes**. Performance relies on:
  - **Partition pruning**: WHERE clause matches partition column → skip entire directories.
  - **Bucket pruning**: Join on bucketed columns → only relevant buckets processed.
  - **Min/max statistics**: Per-column statistics for predicate pushdown.
  - **Indexing via external systems**: Spark SQL, Presto/Trino, or Iceberg/Delta Lake indexes.

### F.2 Reading execution plans

```sql
-- Enable verbose explain
set hive.explain.output.format=vertical;
EXPLAIN SELECT * FROM table_name WHERE dt = '2026-01-01' AND col > 100;

-- Tez DAG view
set hive.cli.print.header=false;
EXPLAIN SELECT * FROM table_name;
-- Output shows: MapReduce/Tez stages, operators, shuffle rows, estimated time
```

### F.3 Slow-query analysis

```sql
-- Enable logging
set hive.cli.print.header=false;
set hive.daemon.logger=INFO;
set hive.root.logger=INFO,console;

-- Query-specific
set mapreduce.job.running.timeout=3600;
-- Check HS2 logs: /var/log/hive/hive.log
-- Check Tez UI: typically http://<host>:9871/tez
```

### F.4 Partitioning

- **Static partitions**: `INSERT OVERWRITE TABLE t PARTITION (dt='2026-01-01') SELECT ...;` — folder `dt=2026-01-01/` must exist.
- **Dynamic partitions**: `SET hive.exec.dynamic.partition=true; INSERT INTO t SELECT ...;` — folders created automatically.
- **Partition pruning**: WHERE clause on partition column skips irrelevant partitions.
- **Best practice**: Partition by date/time; keep ≤ 1000 partitions per table for metadata performance.
- **`MSCK REPAIR TABLE`**: After adding/dropping partitions, refresh HMS metadata.

### F.5 Parallelism

- **`hive.exec.parallel`**: Enable parallel execution of independent operators within a stage.
- **`hive.exec.parallel.thread.number`**: Number of threads per operator (default 8).
- **`hive.exec.parallel.by.column`**: Partition by column for parallelism (experimental).
- **Requirements**: `hive-site.xml`: `hive.exec.parallel=TRUE`, `hive.exec.parallel.thread.number=8`, and each operator must have `select` and `project` only (no aggregations/reductions across operators).

### F.6 Batch load / fastest update paths

- **`LOAD DATA INPATH 'file.txt' INTO TABLE t;`**: Quick load; moves file to warehouse.
- **`INSERT OVERWRITE DIRECTORY 'path' SELECT ...;**: Direct HDFS write; bypasses Metastore (external table needed).
- **`CREATE EXTERNAL TABLE ... LOCATION 's3://bucket/path';**: Reference data in-place; no data movement.
- **For ACID tables**: Use `INSERT INTO` with `Transactional=true` (Hive 3.x ACID).

### F.7 Vacuum / compaction / merge

- **`VACUUM TABLE table_name;`**: Delete data files older than `hive.exec.delete.safe.keep` (default 0 = immediate).
- **`MSCK REPAIR TABLE;`**: Refresh partition metadata from HDFS/S3.
- **File merge**: `SET hive.merge.mapred.conf=true;` or `SET hive.merge.tez.input=true;` — merge small output files at job end.
- **Bucket compaction**: `INSERT OVERWRITE TABLE t SELECT ... CLUSTER BY bucket_id;`

### F.8 Statistics

- **`ANALYZE TABLE table_name COMPUTE STATISTICS FOR COLUMNS;`**: Generate column min/max, NDV.
- **`ANALYZE TABLE table_name COMPUTE STATISTICS;`**: Generate total row count, histogram.
- **Used by**: CBO for predicate pushdown, join ordering, cardinality estimation.
- **Refresh**: After data loads, partitions added/removed; schedule periodic job.

### F.9 Locking and deadlock prevention

- **Hive ACID** (transactional tables): Row-level locking via HBase or MySQL lock tables.
- **Non-ACID**: No locking; concurrent readers see snapshot; writers write new data files.
- **Deadlock**: Possible with long-running transactions + DDL; avoid long transactions, use `COMMIT` frequently.
- **Isolation**: Read Committed (default); Repeatable Read not supported.

### F.10 Storage layout / compression

- **File formats**: Text, RCFile, SequenceFile, Avro, Parquet, ORC.
- **Compression codecs**: 
  - **Parquet**: Snappy (default, fast), GZIP (slowest, highest ratio), ZSTD (newer, good ratio/speed).
  - **ORC**: Zlib (default), Snappy, LZ4, HCatalog.
- **Set per-table**: `CREATE TABLE t (c1 INT) STORED AS PARQUET;`
- **Compression reduces I/O** at cost of CPU during read; choose based on I/O-bound vs CPU-bound workload.

## G. Scalability & HA

### G.1 Vertical vs horizontal

- **Vertical**: Add more HDFS DataNode RAM/CPU; increase HS2 heap; larger block size.
- **Horizontal**: Add more HS2 instances behind load balancer; add more DataNodes; scale out Hadoop cluster.

### G.2 Read replicas

- **Not applicable.** Hive is a warehouse; all reads go through HS2. Multiple HS2 instances share same HMS.
- **Read scale-out**: Add HS2 instances; distribute client connections via load balancer.

### G.3 Write scaling

- **Single writer** at a time for ACID tables (HBase lock). Non-ACID: multiple writers can write different data files; deduplication needed.
- **Scale out**: Multiple HS2 instances; coordinated writes via application logic or DistCp.

### G.4 Sharding / partitioning

- **Data partitioning** is the primary scale-out mechanism. Partition by high-cardinality column (date, region).
- **Bucketing** within partitions provides another dimension for join optimization.
- **Horizontal scale**: Add more HS2 + HMS + DataNode; distribute data via HDFS block pool.

### G.5 Automatic failover

- **HS2 HA**: Run 2+ HS2 instances; use load balancer (DNS round-robin, HAProxy, Kubernetes Service).
- **HMS HA**: External MySQL/PostgreSQL with replication; Patroni or native DB HA.
- **Data availability**: HDFS replicated blocks (default 3); S3 is inherently redundant.

### G.6 Backup / restore

- **Metadata**: Backup HMS database (MySQL/PostgreSQL dumps).
- **Data**: Copy HDFS directory (`hdfs dfs -cp`) or S3 bucket versioning.
- **Warehouse dir**: `/user/hive/warehouse/` — copy while HS2 is down.
- **External data**: If tables are external, data is outside warehouse; backup separately.

### G.7 Multi-region

- **Duplicate data** to multiple regions (S3/ADLS in each region).
- **HMS** can be global (single external DB) or regional (per-region DB + sync).
- **Client config**: Point JDBC URL to regional HS2; or use smart client with failover.

## H. Resource Utilization & Cost Optimization

### H.1 Over-provisioned detection

- **Signal**: High CPU but low query throughput; large number of small output files; excessive compression CPU.
- **Exact check**: `beeline -e "SET hive.exec.max.dynamic.partitions=1000; SHOW STATUS LIKE 'dynamic_partitions'";` — if frequently hitting limit, over-provisioned.
- **Threshold**: > 80% of `hive.exec.max.dynamic.partitions` used per query indicates tuning needed.

### H.2 Under-provisioned detection

- **Signal**: Queries timing out; Tez UI shows long queues; many spills to scratch dir; `hive.exec.scratchdir` filling up.
- **Exact check**: Tez UI (port 9871) — view stage durations, task durations, shuffle read/write. HS2 logs: `QUEUE_LENGTH` high.
- **Threshold**: Avg query latency > 2× expected; Tez queue length > 50% of thread pool size.

### H.3 Right-sizing procedure

1. Start with default `hive-site.xml` properties.
2. Enable `hive.exec.parallel=TRUE` for analytic workloads.
3. Set `hive.exec.compress.output=true` and choose codec (Snappy for balance).
4. Tune `hive.exec.max.dynamic.partitions` based on observed max per query.
5. Configure `hive.exec.scratchdir` on fast SSD; monitor free space.
6. Tune HS2 thread pool: start with 100 threads, adjust based on concurrent query count.
7. Monitor Tez UI for stage durations; reduce stage size if any > 5 minutes.
8. Verify partition pruning: `EXPLAIN` queries with partition WHERE clause; confirm pruning.

### H.4 Idle detection and auto-suspend / pause / scale-to-zero

- **Not applicable** for server-based Hive. HS2 stays up for client connections.
- **YARN mode**: Application auto-terminates after `yarn.application.delete` or timeout.
- **Some clouds (CDP)**: HS2 can be configured to scale down during idle periods via YARN auto-scaling.

### H.5 Autoscaling options

- **YARN cluster**: HS2 app scales with YARN resource availability; add/remove nodes to change capacity.
- **CDP**: Auto-scaling policies for HS2 based on queue depth, CPU, memory.
- **Not a native Hive feature**; rely on cluster manager (YARN, Kubernetes) for scaling.

### H.6 Workload isolation

- **YARN queues**: Assign different workloads to different YARN queues; each gets dedicated resources.
- **HS2 per-db**: Multiple HS2 instances each pointing to different HMS db; not recommended (split metadata).
- **Resource groups**: Some CDP deployments offer resource pools / quotas per user/group.

### H.7 Query cost controls

- **`hive.exec.rowcolor` / `hive.exec.reducer.return`**: Internal cost controls (rarely needed).
- **`hive.fetch.task.conversion`**: Convert fetch task to local task; reduce data transfer for small results.
- **`hive.auto.convert.join`**: Auto-convert large joins to map-side; reduces shuffle.
- **`hive.mapjoin.memory.size`**: Memory limit for map-side join (default 1GB).

### H.8 "Waste Hunt" checklist (10–15 concrete checks)

- [ ] `hive.exec.compress.output` is `true` for all production jobs.
- [ ] `hive.auto.convert.join` is `true`; verify map-side conversions in Tez UI.
- [ ] `hive.exec.parallel` is `true` for wide DAGs; operators are simple select/project.
- [ ] `hive.exec.max.dynamic.partitions` is set appropriately (default 100 may be too low).
- [ ] `hive.exec.scratchdir` is on fast SSD, not root disk; free space monitored.
- [ ] `hive.merge.mapred.conf` / `hive.merge.tez.input` are `true`; output file count is reasonable.
- [ ] Partition pruning is working: `EXPLAIN` confirms partition elimination.
- [ ] Bucket pruning is enabled: `hive.enforce.bucketing=true` and bucketed join observed.
- [ ] Compression codec is appropriate: Snappy for balance, GZIP for cold storage.
- [ ] HS2 thread pool is sized to concurrent queries; queue length monitored.
- [ ] HMS is external (MySQL/PostgreSQL), not embedded Derby, for prod.
- [ ] Table statistics are current: `ANALYZE TABLE` run after major loads.
- [ ] Dynamic partition mode is set correctly (`nonstrict` for flexibility, `strict` for data quality`.
- [ ] Small file problem addressed: merge enabled; output file count within target.
- [ ] Connection pool sized to expected concurrency × 1.5–2.0.
- [ ] Idle timeouts configured (`hive.server2.idle.operation.timeout`, `hive.server2.idle.close.timeout`).

### H.9 Network/egress cost notes for cloud services

- **Read from same-region S3/ADLS**: No egress compute cost; data locality matters.
- **Cross-region queries**: Data transfer costs apply; consider data locality or regional deployment.
- **Output file transfer**: Compressed output reduces egress; consider writing results to regional storage.

### H.10 Cost-saving settings and trade-offs

- **`hive.exec.compress.output=true`**: Reduces storage cost; adds CPU compression overhead.
- **`hive.exec.parallel=true`**: Reduces query latency; may increase cluster CPU usage.
- **`hive.auto.convert.join=true`**: Reduces shuffle and memory; may not convert for complex predicates.
- **Compression codec**: Snappy = less CPU, moderate ratio; GZIP = more CPU, higher ratio; choose based on read vs. storage cost.
- **Dynamic partition capping**: Prevents OOM; too low = failed queries, too high = resource waste.

## I. Security & Access Management

### I.1 Authentication

- **HiveServer2** supports **Kerberos** (`hive.server2.authentication=KERBEROS`) or **LDAP** (`hive.server2.authentication=LDAP`).
- **Simple** mode (`hive.server2.authentication=SIMPLE`) usernames/passwords stored in `hive-site.xml`; not secure for multi-tenant.
- **CLI (Beeline)**: `beeline -u "jdbc:hive2://host:10000/default;principal=hive/_host@REALM"` for Kerberos.
- ** JDBC**: Use appropriate auth string in connection URL.

### I.2 Authorization / RBAC

- **Hive Authorization (CA):** `hive.security.authorization.enabled=true` + `hive.security.authorization.manager` — **Not active by default**.
- **Sentry** (`hive.security.authorization.manager=sentry`): Row-level and column-level authorization. Supports GRANT/REVOKE on tables, partitions, columns.
- **Default**: No authorization; all users who can connect to HS2 have full access to all data.
- **Best practice**: Enable Sentry for multi-tenant clusters; define roles and grants.

### I.3 Encryption at rest

- **HDFS** encryption (Transit or At-rest) via Key Management Server (KMS).
- **S3 bucket encryption**: SSE-S3, SSE-KMS, or CMEK.
- **Hive does not provide** its own at-rest encryption; relies on underlying storage.
- **Configure**: `dfs.encrypt.data.transfer=true` for HDFS transfer encryption.

### I.4 Encryption in transit

- **HTTP** (port 10000) by default — **not encrypted**.
- **HTTPS**: Configure `hive.server2.https.port` and keystore/truststore.
- **Beeline**: `beeline --ssl` or use JDBC `ssl=true` in URL.
- **Best practice**: Always use HTTPS/SSL in production; avoid plain HTTP over network.

### I.5 Secret management integration

- **Kerberos keytabs** for service principal authentication.
- **Sentry policies** stored in external database (MySQL/PostgreSQL); manage via CLI or API.
- **HDFS/KMS** credentials managed via OS or cloud IAM; not in Hive config.
- **Best practice**: Use Kerberos for auth; Sentry for authorization; cloud IAM for storage access.

### I.6 Network restrictions/IP allowlists

- **HS2 port** (default 10000) can be firewalled; only allow trusted IPs/hosts.
- **Kerberos**: Requires network access to KDC and LDAP server.
- **Best practice**: Firewall HS2 port; use VPC peering or private links for cloud storage.

### I.7 Audit logging

- **Sentry** emits audit logs when authorization is enabled: `GRANT`, `REVOKE`, `SELECT`, `INSERT`, etc.
- **Log location**: `hive.log` (HS2), or Sentry-specific log config.
- **Centralize**: Integrate with external logging system (ELK, Splunk).
- **Without Sentry**: No built-in audit; application-level logging recommended.

### I.8 Data masking / column-level security

- **Sentry** supports column-level authorization: `GRANT SELECT (col1, col2) ON TABLE t TO role r;`
- **UDF-based masking**: Create UDF that masks data; grant SELECT on masked UDF output.
- **Not a native Hive feature**; some Hive-derived products offer it.

### I.9 Backup encryption

- **Backup** = export of Metastore DB + data file copy. Encrypt at filesystem level (dm-crypt, BitLocker) or cloud-storage level (SSE-KMS).
- **Hive does not provide** backup encryption; encrypt the backup artifact.

## J. Monitoring & Observability

### J.1 System views / tables / commands

```sql
-- Via Beeline / JDBC
beeline -u "jdbc:hive2://localhost:10000/default" -e "SHOW TABLES;"
beeline -u "jdbc:hive2://localhost:10000/default" -e "DESCRIBE table_name;"
beeline -u "jdbc:hive2://localhost:10000/default" -e "SELECT * FROM sys.x$parameter;"
-- HMS meta via SQL (if HMS is MySQL/PostgreSQL)
mysql -u hive_user -p hms -e "SELECT * FROM table_parameters;"
-- Tez UI: http://<hs2-host>:9871
-- HS2 logs: /var/log/hive/hive.log
```

### J.2 Key metrics: what "bad" looks like

| Metric | Good | Bad | How to check |
|---|---|---|---|
| Tez queue length | < 20% of thread pool | > 80% — queries waiting | Tez UI, HS2 logs |
| Avg query latency | < 30 sec for typical | > 2 min with queueing | HS2 logs, Beeline timing |
| Output file count | < 100 per job | > 1000 — small file problem | Job output directory listing |
| Compression ratio | 2–4× for Snappy | < 1.5× or > 10× (misconfigured) | Compare input/output size |
| HMS query latency | < 50 ms | > 500 ms — contention | `SELECT * FROM information_schema.processlist;` (MySQL) |
| Active HS2 threads | 70–80% utilization | > 95% (saturating) or < 30% (under-utilized) | HS2 metrics, JMX |

### J.3 Slow query logs

- **HS2 logs**: `/var/log/hive/hive.log` — set `hive.daemon.logger=INFO,console` for detail.
- **Tez UI**: View stage/task durations, shuffle read/write at <https://<host>:9871/tez>.
- **Beeline**: `SET hive.daemon.logger=DEBUG;` for per-query timing.
- **No persistent slow-query log** in Hive; rely on external logging (ELK, Splunk).

### J.4 Integration: Prometheus exporter, Grafana, OpenTelemetry, Datadog

- **Not native.** Some clusters export HS2 metrics via JMX to Prometheus using `jmx_exporter`.
- **Tez metrics** can be scraped from UI or JMX.
- **Cloudera Manager / CDP** provides built-in dashboards (Cloudera Manager, Ambari).
- **Custom exporter**: Scrape HS2/Sentry JMX beans; feed to Prometheus.

### J.5 Top 15 monitoring queries/commands

```sql
-- Current Hive configuration
beeline -u "jdbc:hive2://localhost:10000/default" -e "SET;"

-- Check dynamic partition count in current query
beeline -u "jdbc:hive2://localhost:10000/default" -e "SET hive.exec.dynamic.partition.mode=nonstrict;"

-- Show Tez stage info (from UI, not SQL)
-- View HS2 thread pool usage via JMX

-- Check partition count per table
beeline -u "jdbc:hive2://localhost:10000/default" -e "SELECT * FROM table_partitions WHERE table_name='t';"

-- Verify statistics exist
beeline -u "jdbc:hive2://localhost:10000/default" -e "SHOW TABLE EXTENDED table_name;"

-- Check output file count after job
hdfs dfs -ls /user/hive/warehouse/t/ | wc -l

-- Monitor scratch dir usage
du -sh $HIVE_SCRATCH_DIR

-- Tez DAG status
open http://<host>:9871/tez

-- HMS connection pool usage (via JDBC to HMS DB)
SELECT * FROM pg_stat_activity WHERE application_name = 'hms';

-- Query duration from HS2 logs
grep "Time taken" /var/log/hive/hive.log | tail -20

-- Active queries on HS2
beeline -u "jdbc:hive2://localhost:10000/default" -e "SELECT * FROM sys.x$current_queries;"

-- Sentry policy cache hit/miss (if enabled)
beeline -u "jdbc:hive2://localhost:10000/default" -e "SHOW SENTRY POLICY CACHE;"

-- HDFS block health
hdfs dfs -datanodes

-- YARN queue usage
yarn node -list -admin | head -20

-- Memory usage on HS2 process
jmap -histo:live <hs2-pid> | tail -20
```

## K. Maintenance & Administration

### K.1 Backup and restore

- **Metastore**: Dump MySQL/PostgreSQL database daily. Use `pg_dump` or `mysqldump`.
- **Data files**: `hdfs dfs -cp /user/hive/warehouse/ /backup/warehouse/` while HS2 is down.
- **External data** (LOCATION in CREATE TABLE): Backup S3/ADLS bucket separately (versioning, snapshots).
- **Sentry policies**: Export/import via `schemaplus` or Sentry CLI.

### K.2 Migration tools

- **Hive → Iceberg/Delta**: Use `CREATE TABLE iceberg.t AS SELECT * FROM hive_t;` or tools like `hive-iceberg-sync`.
- **Hive → Presto/Trino**: Point Presto catalog at Hive Metastore; queries run directly on Hive data.
- **Hive → Spark SQL**: Use `spark.sql.catalogImplementation=hive;` or `USE hive;` in Spark session.

### K.3 Schema-migration tooling

- **`ALTER TABLE t ADD COLUMNS (c NEW_TYPE);`**: Add column (if format supports).
- **`ALTER TABLE t REPLACE COLUMNS (c1 TYPE1, c2 TYPE2);`**: Replace all columns (Parquet/ORC).
- **`MSCK REPAIR TABLE;`**: Refresh partition metadata after DDL.
- **`ALTER TABLE t SET TBLPROPERTIES (key=val);`**: Update table properties.

### K.4 Index and stats maintenance

- **No native indexes**. Statistics: `ANALYZE TABLE table_name COMPUTE STATISTICS FOR COLUMNS;` — run after data loads.
- **Refresh partitions**: `MSCK REPAIR TABLE table_name;` — run after ADD/DROP PARTITION.
- **File compaction**: `SET hive.merge.mapred.conf=true;` or `INSERT OVERWRITE TABLE ... CLUSTER BY ...;`

### K.5 Cleanup / archival

- **`VACUUM TABLE table_name;`**: Delete files older than `hive.exec.delete.safe.keep` seconds (default 0).
- **`MSCK REPAIR TABLE;`**: Refresh metadata after partition changes.
- **Drop old partitions**: `ALTER TABLE t DROP PARTITION (dt='2023-01-01');`
- **External table**: `DROP TABLE t;` only removes metadata; data remains at LOCATION.

### K.6 Health-check script

```bash
#!/bin/bash
# Quick health check for HiveServer2 and connectivity
HS2_HOST="localhost"
HS2_PORT="10000"
BEELINE="beeline"

# Verify HS2 is running
if ! ${BEELINE} -u "jdbc:hive2://${HS2_HOST}:${HS2_PORT}/default" -e "SELECT 1;" > /dev/null 2>&1; then
  echo "ERROR: HiveServer2 not responding at ${HS2_HOST}:${HS2_PORT}"
  exit 1
fi

# Verify Metastore is accessible
if ! ${BEELINE} -u "jdbc:hive2://${HS2_HOST}:${HS2_PORT}/default" -e "SHOW TABLES;" > /dev/null 2>&1; then
  echo "ERROR: Cannot access HMS/metastore"
  exit 1
fi

# Verify basic query works
${BEELINE} -u "jdbc:hive2://${HS2_HOST}:${HS2_PORT}/default" -e "SELECT current_database();" > /dev/null 2>&1
if [ $? -ne 0 ]; then
  echo "ERROR: Basic query failed"
  exit 1
fi

echo "Hive health check passed"
exit 0
```

### K.7 Upgrade paths (major vs minor)

- **Minor version** (e.g. Hive 3.1 → 3.2): Bug fixes, new function support. Re-cluster or upgrade via package manager. Backup HMS first.
- **Major version** (e.g. Hive 2.x → 3.x): Significant changes: HS2, Tez default, ACID, Sentry support, ORC/Parquet improvements. Full migration guide needed; backup HMS; test in staging.

### K.8 Patch management

- Use package manager (`yum install hive=3.1.3`, `apt-get install hive=3.1.3`).
- For Apache tarball: Download new version, re-configure `hive-site.xml`, restart HS2.
- CDP: Use Cloudera Manager for rolling upgrades.

## L. Extensions, Plugins & Ecosystem

| Name | Category | Purpose | Install | License | Compatibility | Maintained |
|---|---|---|---|---|---|---|
| `Sentry` | Authorization | Row/column-level access control | `hive-site.xml` config + policy files | Apache 2.0 | Hive 0.13+ | Maintenance mode |
| `Iceberg` | Table format | Time-travel, partitioning, compaction, ACID | `spark.sql.catalog.iceberg=...` | Apache 2.0 | Hive 3.x + Spark 3.x | Active |
| `Delta Lake` | Table format | ACID, time-travel, optimized writes | Same as Iceberg | Apache 2.0 | Hive 3.x + Spark 3.x | Active |
| `Hudi` | Table format | Upserts, deletes, incremental sync | Same as Iceberg | Apache 2.0 | Hive 3.x + Spark 3.x | Active |
| `Presto/Trino` | Query engine | Run HiveQL/SQL on Hive data via catalog | `connector.hive` in Trino config | Apache 2.0 | Any Hive | Active |
| `Spark SQL` | Query engine | Run HiveQL/SQL with Spark optimizer | `spark.sql.catalogImplementation=hive` | Apache 2.0 | Hive 3.x | Active |

### L.1 Installing and loading extensions (Sentry example)

```xml
<!-- hive-site.xml -->
<property>
  <name>hive.security.authorization.enabled</name>
  <value>true</value>
</property>
<property>
  <name>hive.security.authorization.manager</name>
  <value>sentry</value>
</property>
<property>
  <name>hive.security.sentry.provider.dir</name>
  <value>/etc/hive/conf/sentry</value>
</property>
```

Policy file (`/etc/hive/conf/sentry/default-policy.grant`):

```grant ALL to `hive` identified by `hive_password`;
grant SELECT on table `default.t` to `role1`;
grant ALL on table `default.t` to `role2` with grant option;
```

Reload without restart:

```sql
beeline -u "jdbc:hive2://localhost:10000/default" -e "ADD JAR s3://path/to/sentry.jar; CALL sentry.Setup();"
```

### L.2 Extension lifecycle

- **Enabled**: Policy files on disk; Sentry reloads on `CALL sentry.Setup()` (no HS2 restart needed).
- **Disabled**: Set `hive.security.authorization.enabled=false`; policy files ignored.
- **Archived**: Check Cloudera Manager or CDP console for policy versioning.

## M. Workload Profiles (Production-Ready Configurations)

### M.1 Local dev

| Assumption | Value |
|---|---|
| Data size | < 1 GB |
| Concurrency | 1 user, 1 query at a time |
| Execution engine | MapReduce (default) |
| `hive.exec.compress.output` | `false` (dev speed) |
| HMS | Embedded Derby |
| `hive.exec.parallel` | `false` |

**Config snippet:**
```xml
<!-- nothing to set; use defaults -->
```

### M.2 Small prod

| Assumption | Value |
|---|---|
| Data size | 1 GB – 100 GB |
| Concurrency | 10–30 concurrent users |
| Execution engine | Tez |
| `hive.exec.compress.output` | `true` (Snappy) |
| HMS | External MySQL |
| `hive.exec.parallel` | `true` |
| `hive.auto.convert.join` | `true` |

**Config snippet:**
```xml
<!-- hive-site.xml -->
<property>
  <name>hive.exec.compress.output</name>
  <value>true</value>
</property>
<property>
  <name>hive.exec.parallel</name>
  <value>true</value>
</property>
<property>
  <name>hive.auto.convert.join</name>
  <value>true</value>
</property>
<property>
  <name>hive.exec.max.dynamic.partitions</name>
  <value>500</value>
</property>
```

### M.3 Medium prod

| Assumption | Value |
|---|---|
| Data size | 100 GB – 1 TB |
| Concurrency | 50–200 concurrent users |
| Execution engine | Tez |
| `hive.exec.compress.output` | `true` (Snappy) |
| HMS | External PostgreSQL |
| `hive.exec.parallel` | `true` |
| `hive.exec.max.dynamic.partitions` | `1000` |
| `hive.exec.scratchdir` | Dedicated SSD |
| `hive.merge.mapred.conf` | `true` |

**Config snippet:**
```xml
<!-- hive-site.xml -->
<property>
  <name>hive.exec.compress.output</name>
  <value>true</value>
</property>
<property>
  <name>hive.exec.parallel</name>
  <name>hive.exec.parallel</name>
  <value>true</value>
</property>
<property>
  <name>hive.exec.max.dynamic.partitions</name>
  <value>1000</value>
</property>
<property>
  <name>hive.exec.scratchdir</name>
  <value>/ssd/hive_scratch</value>
</property>
<property>
  <name>hive.merge.mapred.conf</name>
  <value>true</value>
</property>
<property>
  <name>hive.server2.threadpool.size</name>
  <value>200</value>
</property>
<property>
  <name>hive.server2.idle.operation.timeout</name>
  <value>300</value>
</property>
```

### M.4 High-throughput

| Assumption | Value |
|---|---|
| Data size | 1 TB – 10 TB |
| Concurrency | 200–500 concurrent users |
| Execution engine | Tez |
| `hive.exec.compress.output` | `true` (Snappy) |
| HMS | External PostgreSQL with read replica |
| `hive.exec.parallel` | `true` |
| `hive.exec.max.dynamic.partitions` | `2000` |
| `hive.merge.tez.input` | `true` |
| `hive.server2.threadpool.size` | `500` |
| `hive.server2.idle.close.timeout` | `600` |

**Config snippet:**
```xml
<!-- hive-site.xml -->
<property>
  <name>hive.exec.compress.output</name>
  <value>true</value>
</property>
<property>
  <name>hive.exec.max.dynamic.partitions</name>
  <value>2000</value>
</property>
<property>
  <name>hive.merge.tez.input</name>
  <value>true</value>
</property>
<property>
  <name>hive.server2.threadpool.size</name>
  <value>500</value>
</property>
<property>
  <name>hive.server2.idle.close.timeout</name>
  <value>600</value>
</property>
<property>
  <name>hive.exec.scratchdir</name>
  <value>/mnt/nvme/hive_scratch</value>
</property>
```

### M.5 Read-heavy

| Assumption | Value |
|---|---|
| Data size | 10 GB – 500 GB |
| Concurrency | Multiple read-only users; no writer |
| Execution engine | Tez |
| `hive.exec.compress.output` | `true` |
| HMS | External PostgreSQL |
| `hive.exec.parallel` | `true` |
| `hive.auto.convert.join` | `true` |
| `hive.enforce.bucketing` | `true` for dimension tables |

**Config snippet:**
```xml
<!-- hive-site.xml -->
<property>
  <name>hive.exec.compress.output</name>
  <value>true</value>
</property>
<property>
  <name>hive.exec.parallel</name>
  <value>true</value>
</property>
<property>
  <name>hive.auto.convert.join</name>
  <value>true</value>
</property>
<property>
  <name>hive.enforce.bucketing</name>
  <value>true</value>
</property>
```

### M.6 Write-heavy

| Assumption | Value |
|---|---|
| Data size | 1 GB – 100 GB |
| Concurrency | 1 writer at a time; readers concurrent |
| Execution engine | Tez (ACID tables) |
| `hive.exec.dynamic.partition.mode` | `strict` (enforce data quality) |
| HMS | External PostgreSQL |
| `hive.vault.auth` | Configure for transactional storage |

**Config snippet:**
```xml
<!-- hive-site.xml -->
<property>
  <name>hive.exec.dynamic.partition.mode</name>
  <value>strict</value>
</property>
<property>
  <name>hive.vog</name>
  <value>kms://...</value>
</property>
```

### M.7 Analytics

| Assumption | Value |
|---|---|
| Data size | 100 GB – 10 TB |
| Concurrency | 1–10 ad-hoc analytical queries |
| Execution engine | Tez |
| `hive.exec.compress.output` | `true` |
| HMS | External PostgreSQL |
| `hive.exec.parallel` | `true` |
| `hive.auto.convert.join` | `true` |
| `hive.mapjoin.memory.size` | `2GB` (increase for large joins) |

**Config snippet:**
```xml
<!-- hive-site.xml -->
<property>
  <name>hive.exec.compress.output</name>
  <value>true</value>
</property>
<property>
  <name>hive.exec.parallel</name>
  <value>true</value>
</property>
<property>
  <name>hive.mapjoin.memory.size</name>
  <value>2000000000</value>
</property>
```

> **Note:** These profiles are **starting points to be validated with load testing**, not optimal values. Adjust based on actual query patterns, data distribution, and cluster size.

## N. Troubleshooting & Anti-Patterns

### N.1 Connection exhaustion

- **Symptom**: `ERROR: Connection refused` or `Too many connections` from Beeline/JDBC; HS2 daemon down.
- **Diagnose**: Check HS2 process (`jps | grep HiveServer2`). Check `yarn application -list` for YARN mode. Check OS file descriptor limits.
- **Root causes**: HS2 thread pool exhausted; connection leak (connections not closed); OS ulimit too low; HMS DB max connections reached.
- **Fix**: Increase `hive.server2.threadpool.size`; fix client code to close connections; increase OS ulimit; increase HMS DB max connections.
- **Prevent**: Monitor HS2 metrics; set idle timeouts; use connection pool with maxLifetime.

### N.2 High memory usage

- **Symptom**: HS2 OOM kill, Tez task OOM, scratch dir filling.
- **Diagnose**: `jmap -histo:live <pid>` on HS2; Tez UI memory per task; `df -h` on scratch dir.
- **Root causes**: `hive.exec.scratchdir` on slow/full disk; too many dynamic partitions; large join results; insufficient HS2 heap.
- **Fix**: Move scratch dir to fast SSD; tune `hive.exec.max.dynamic.partitions`; increase HS2 heap (`-hive2 HeapSize`); optimize queries to reduce intermediate row counts.
- **Prevent**: Right-size scratch dir; monitor disk usage; set dynamic partition caps.

### N.3 Poor partition pruning

- **Symptom**: Queries scan all partitions; Tez UI shows full table scan; high latency.
- **Diagnose**: `EXPLAIN` the query; check if partition column is in WHERE clause. Verify partition directories exist with correct naming.
- **Root causes**: Partition naming mismatch (e.g., `dt=2026-01-01` vs `dt=2026/01/01/`); `MSCK REPAIR TABLE` not run after partition changes; `hive.exec.dynamic.partition.mode` too strict.
- **Fix**: Standardize partition naming (`dt=2026-01-01`); run `MSCK REPAIR TABLE`; adjust dynamic partition mode.
- **Prevent**: Consistent partition naming from data ingest; automate `MSCK REPAIR TABLE` after schema changes.

### N.4 Small file problem

- **Symptom**: Hundreds of thousands of tiny output files; NameNode load; poor read performance.
- **Diagnose**: `hdfs dfs -ls /user/hive/warehouse/t/ | head -20;` count files. Tez UI: many small map outputs.
- **Root causes**: `hive.merge.mapred.conf=false`; `hive.merge.tez.input=false`; many small input files; no bucketing.
- **Fix**: Enable `hive.merge.mapred.conf=true` / `hive.merge.tez.input=true`; use bucketing for frequent query patterns; consolidate data.
- **Prevent**: Always enable merge settings; use `DISTRIBUTE BY` / `CLUSTER BY` for common aggregation patterns.

### N.5 Out-of-memory (OOM) on dynamic partitions

- **Symptor**: Query fails with `Number of dynamic partitions (X) exceeds max (100)`.
- **Diagnose**: Check query plan for dynamic partition count; Tez UI task logs.
- **Root causes**: `hive.exec.max.dynamic.partitions` too low; query generates many partitions dynamically.
- **Fix**: Increase `hive.exec.max.dynamic.partitions` in `hive-site.xml`; or coalesce partitions in SQL.
- **Prevent**: Set appropriate cap based on expected workload; monitor dynamic partition count.

### N.6 Stale statistics leading to bad plans

- **Symptom**: CBO chooses wrong join order; scans too many files/partitions; high latency.
- **Diagnose**: `SHOW TABLE EXTENDED table_name;` — check if stats version is recent. `ANALYZE TABLE` output.
- **Root causes**: `ANALYZE` not run after data loads; partitions added/removed without `MSCK REPAIR`.
- **Fix**: Run `ANALYZE TABLE table_name COMPUTE STATISTICS FOR COLUMNS;` after load. Run `MSCK REPAIR TABLE;` after partition changes.
- **Prevent**: Schedule periodic `ANALYZE` and `MSCK REPAIR` jobs; integrate into CI/CD pipeline.

### N.7 Writer-reader conflicts

- **Symptom**: Writer blocks readers; readers see inconsistent data; `LockWaitException`.
- **Diagnose**: Check ACID transaction status; lock wait timeout; Tez UI for queued operations.
- **Root causes**: Non-ACID table being written while readers query; long-running transaction without COMMIT; Sentry policies blocking read.
- **Fix**: Use ACID tables for concurrent read-write; ensure COMMIT after writes; check Sentry grants.
- **Prevent**: Always commit transactions; use `ISOLATION LEVEL READ COMMITTED`; coordinate DDL/DML.

### N.8 SELECT * on wide tables

- **Symptom**: High I/O, long query times, large result sets.
- **Diagnose**: `EXPLAIN` the query; check if all columns read from disk.
- **Root causes**: Lazy querying habit; not reviewing needed columns; missing partition pruning.
- **Fix**: Always specify `SELECT col1, col2, ...`; use `DESCRIBE` to understand schema.
- **Prevent**: Adopt "explicit columns" standard; use ORM or query builder that forces column listing.

### N.8 Missing statistics leading to bad plans

- **Symptom**: CBO chooses wrong plan; scans all partitions; high latency.
- **Diagnose**: `SHOW TABLE EXTENDED;` — check stats version. Run `ANALYZE TABLE` if missing.
- **Root causes**: `ANALYZE` not run after data loads; partitions added/removed without `MSCK REPAIR`.
- **Fix**: Run `ANALYZE TABLE table_name COMPUTE STATISTICS FOR COLUMNS;` after load. Run `MSCK REPAIR TABLE;` after partition changes.
- **Prevent**: Schedule periodic `ANALYZE` and `MSCK REPAIR` jobs; integrate into CI/CD pipeline.

### N.10 Overusing `SELECT *`

- **Symptom**: High I/O, slow queries, large result sets.
- **Diagnose**: `EXPLAIN` the query; check if all columns are read from disk.
- **Root causes**: Lazy querying habit; not reviewing needed columns.
- **Fix**: Always specify `SELECT col1, col2, ...`; use `DESCRIBE` or `SHOW COLUMNS` to understand schema.
- **Prevent**: Train team on explicit columns; use query builder that forces column listing.

## O. Quick Reference & Checklists

### O.1 Essential admin commands

```sql
-- Via Beeline
beeline -u "jdbc:hive2://localhost:10000/default"

-- Show tables
beeline -e "SHOW TABLES;"

-- Describe table
beeline -e "DESCRIBE table_name;"

-- Show partition info
beeline -e "SHOW PARTITIONS table_name;"

-- Set configuration
beeline -e "SET hive.exec.parallel=true;"

-- Show all configuration
beeline -e "SET;"

-- Vacuum old files
beeline -e "VACUUM TABLE table_name;"

-- MSCK repair partitions
beeline -e "MSCK REPAIR TABLE table_name;"

-- Grant/revoke (with Sentry)
beeline -e "GRANT SELECT ON TABLE t TO role r;"
beeline -e "REVOKE SELECT ON TABLE t FROM role r;"
```

### O.2 Production readiness checklist

- [ ] `hive.exec.compress.output` is `true` for all production jobs.
- [ ] `hive.exec.parallel` is `true` for wide DAGs; operators are simple select/project.
- [ ] `hive.auto.convert.join` is `true`; map-side conversions verified in Tez UI.
- [ ] `hive.exec.max.dynamic.partitions` is set appropriately (default 100 may be too low).
- [ ] `hive.exec.scratchdir` is on fast SSD, not root disk; free space monitored.
- [ ] `hive.merge.mapred.conf` / `hive.merge.tez.input` are `true`; output file count is reasonable.
- [ ] Partition pruning is working: `EXPLAIN` confirms partition elimination.
- [ ] Bucket pruning is enabled: `hive.enforce.bucketing=true` and bucketed join observed.
- [ ] Compression codec is appropriate: Snappy for balance, GZIP for cold storage.
- [ ] HMS is external (MySQL/PostgreSQL), not embedded Derby, for prod.
- [ ] Table statistics are current: `ANALYZE TABLE` run after major loads.
- [ ] Dynamic partition mode is set correctly (`nonstrict` for flexibility, `strict` for data quality`.
- [ ] Small file problem addressed: merge enabled; output file count within target.
- [ ] Connection pool sized to expected concurrency × 1.5–2.0.
- [ ] Idle timeouts configured (`hive.server2.idle.operation.timeout`, `hive.server2.idle.close.timeout`).
- [ ] Sentry authorization enabled for multi-tenant clusters; policies defined and tested.
- [ ] HTTPS/SSL configured for HS2; plain HTTP avoided in production.
- [ ] Backup strategy in place (Metastore dump + data file copy).
- [ ] HS2 HA setup: multiple instances behind load balancer; shared HMS.
- [ ] Kerberos or LDAP authentication configured for production; Simple mode only for dev.
- [ ] Network firewall rules: HS2 port (10000) restricted to trusted hosts.
- [ ] Monitoring dashboards configured (Tez UI, HS2 metrics, HMS connection pool).
- [ ] Health-check script verified and running periodically.

### O.3 Commonly used tools

- **CLI**: `beeline`, `beeline -u JDBC_URL`, `beeline -e "SQL"`, `beeline --ssl`
- **Web UIs**: HiveServer2 UI (port 10000), Tez UI (port 9871), Hue (portal), HDFS UI (port 9870)
- **Configuration**: `hive-site.xml`, `hive-env.sh`, `beeline-site.xml`, `.beelineinit`
- **Extensions**: Sentry policies (`/etc/hive/conf/sentry/`), Iceberg/Delta/Hudi runtime JARs
- **Table formats**: Parquet, ORC, Avro, JSON (via SerDes)
- **Monitoring**: Tez UI, HS2 logs (`/var/log/hive/hive.log`), HMS DB metrics, YARN UI
- **Backup**: `pg_dump`/`mysqldump` for HMS, `hdfs dfs -cp` for data, S3 versioning for external data
- **Auth**: `kinit` for Kerberos, `beeline -u JDBC_URL` for Simple/LDAP
- **Load balancer**: HAProxy, Kubernetes Service, DNS round-robin for HS2 HA

## Sources

- Apache Hive documentation: <https://downloads.apache.org/hudge/docs/>
- Hive 3.x Release Notes: <https://cwiki.apache.org/confluence/display/Hive/3.0.0+Release+Notes>
- Cloudera Hive documentation: <https://www.cloudera.com/documentation/enterprise/6.3.x/topics/hive.html>
- CDP Hive documentation: <https://www.cloudera.com/documentation/hdp/>
- Hive Metastore guide: <https://cwiki.apache.org/confluence/display/Hive+SQL+Command+Language+Manual+Appendix+Metastore>
- Sentry authorization: <https://cwiki.apache.org/confluence/display/Hive/Sentry+Authorization>
- Tez UI guide: <https://cwiki.apache.org/confluence/display/Tez/Using+the+Tez+UI>
- Parquet compression: <https://parquet.apache.org/documentation/latest/>
- ORC compression: <https://orc.apache.org/docs/>
# Database Commands: Side-by-Side Comparison

> Use this page as a **quick translator** between databases. Each database also has its own detailed file:
>
> **SQL databases:** [PostgreSQL](sql/postgresql/01-commands.md) · [MySQL](sql/mysql/01-commands.md) · [SQL Server](sql/sqlserver/01-commands.md) · [Oracle](sql/oracle/01-commands.md) · [SQLite](sql/sqlite/01-commands.md)
> **Embedded analytics:** [DuckDB](sql/duckdb/01-commands.md)
> **Big data / query engines:** [Spark SQL & Databricks](sql/spark-sql-databricks/01-commands.md) · [Hive](sql/hive/01-commands.md) · [Trino / Presto / Athena](sql/trino-presto-athena/01-commands.md)
> **Warehouses:** [Snowflake](warehouses/snowflake/01-commands.md) · [BigQuery](warehouses/bigquery/01-commands.md) · [Redshift](warehouses/redshift/01-commands.md) · [Azure Synapse / Fabric](warehouses/azure-synapse-fabric/01-commands.md) · [ClickHouse](warehouses/clickhouse/01-commands.md) · [Teradata](warehouses/teradata/01-commands.md)
> **NoSQL:** [Cassandra](nosql/cassandra/01-commands.md) · [MongoDB](nosql/mongodb/01-commands.md) · [Redis](nosql/redis/01-commands.md) · [DynamoDB](nosql/dynamodb/01-commands.md) · [Cosmos DB](nosql/cosmosdb/01-commands.md) · [Elasticsearch](nosql/elasticsearch/01-commands.md) · [HBase](nosql/hbase/01-commands.md) · [Neo4j](nosql/neo4j/01-commands.md)
> **Vector:** [Qdrant](vector/qdrant/01-commands.md) · [pgvector](vector/pgvector/01-commands.md) (embeddings and similarity search; see lesson 01 §3.3.2)

## Database Navigation

**How this handbook is organised.** Databases are grouped into four folders: `sql/`, `warehouses/`, `nosql/` and `vector/`. Each database has its own folder holding three files, read in this order:

```
sql/postgresql/
├── README.md                  ← start page: what it is and where to go next
├── 01-commands.md             ← step 1: quick reference for everyday commands (short)
└── 02-architecture-guide.md   ← step 2: how it works inside, configuration, efficiency (long)
```

The `_maintainer/` folder holds tools for keeping the handbook up to date. Learners can skip it.

**How to use this handbook.** Each database has two documents. The **Commands** file (`01-commands.md`) is the quick reference for day-to-day SQL, shell and API commands. The **Architecture & Configuration** guide (`02-architecture-guide.md`) is the architect's view: how the engine works, which settings matter, connection pooling, caching, performance, high availability, security, cost, monitoring, maintenance, workload profiles, troubleshooting and checklists (sections A–O). Every guide opens with an **⚡ Efficiency at a Glance** table, so you can start there and go deeper only where you need to. Values marked `⚠️ VERIFY` could not be confirmed against official docs; check them before you rely on them in production.

| Category | Database | Commands | Architecture & Configuration | Key efficiency levers |
|---|---|---|---|---|
| SQL | PostgreSQL | [Commands](./sql/postgresql/01-commands.md) | [Guide](./sql/postgresql/02-architecture-guide.md) | PgBouncer, autovacuum, shared_buffers |
| SQL | MySQL | [Commands](./sql/mysql/01-commands.md) | [Guide](./sql/mysql/02-architecture-guide.md) | innodb_buffer_pool_size, ProxySQL / Router pooling, redo log sizing |
| SQL | SQL Server | [Commands](./sql/sqlserver/01-commands.md) | [Guide](./sql/sqlserver/02-architecture-guide.md) | max server memory, MAXDOP / cost threshold, Query Store |
| SQL | Oracle | [Commands](./sql/oracle/01-commands.md) | [Guide](./sql/oracle/02-architecture-guide.md) | SGA/PGA sizing, connection pooling (DRCP/UCP), AWR-driven tuning |
| SQL | SQLite | [Commands](./sql/sqlite/01-commands.md) | [Guide](./sql/sqlite/02-architecture-guide.md) | WAL mode, busy_timeout, batched transactions |
| Embedded analytics | DuckDB | [Commands](./sql/duckdb/01-commands.md) | [Guide](./sql/duckdb/02-architecture-guide.md) | memory_limit / threads, Parquet with pushdown, persistent database files |
| Big data / query engines | Spark SQL / Databricks | [Commands](./sql/spark-sql-databricks/01-commands.md) | [Guide](./sql/spark-sql-databricks/02-architecture-guide.md) | job/serverless compute + auto-termination, AQE + liquid clustering, cluster policies |
| Big data / query engines | Hive | [Commands](./sql/hive/01-commands.md) | [Guide](./sql/hive/02-architecture-guide.md) | Tez/LLAP, ORC + partitioning, cost-based optimizer stats |
| Big data / query engines | Trino / Presto / Athena | [Commands](./sql/trino-presto-athena/01-commands.md) | [Guide](./sql/trino-presto-athena/02-architecture-guide.md) | partition pruning + columnar formats, memory limits / resource groups, Athena workgroup scan limits |
| Warehouses | Snowflake | [Commands](./warehouses/snowflake/01-commands.md) | [Guide](./warehouses/snowflake/02-architecture-guide.md) | auto-suspend + right-sized warehouses, resource monitors, clustering / pruning |
| Warehouses | BigQuery | [Commands](./warehouses/bigquery/01-commands.md) | [Guide](./warehouses/bigquery/02-architecture-guide.md) | partitioning + clustering, editions / slot reservations, maximum bytes billed |
| Warehouses | Redshift | [Commands](./warehouses/redshift/01-commands.md) | [Guide](./warehouses/redshift/02-architecture-guide.md) | dist/sort keys, auto WLM + concurrency scaling, Serverless base RPU / pause-resume |
| Warehouses | Azure Synapse / Fabric | [Commands](./warehouses/azure-synapse-fabric/01-commands.md) | [Guide](./warehouses/azure-synapse-fabric/02-architecture-guide.md) | pause/resume + DWU sizing, hash distribution + CCI, Fabric capacity smoothing |
| Warehouses | ClickHouse | [Commands](./warehouses/clickhouse/01-commands.md) | [Guide](./warehouses/clickhouse/02-architecture-guide.md) | ORDER BY key design, batched inserts / async inserts, codecs + TTL tiering |
| Warehouses | Teradata | [Commands](./warehouses/teradata/01-commands.md) | [Guide](./warehouses/teradata/02-architecture-guide.md) | Primary Index distribution, collected statistics, TASM workload management |
| NoSQL | Cassandra | [Commands](./nosql/cassandra/01-commands.md) | [Guide](./nosql/cassandra/02-architecture-guide.md) | bounded partitions + right compaction, token-aware driver + LOCAL_QUORUM, TTL + TWCS |
| NoSQL | MongoDB | [Commands](./nosql/mongodb/01-commands.md) | [Guide](./nosql/mongodb/02-architecture-guide.md) | WiredTiger cache, driver pool sizing, ESR-rule indexes |
| NoSQL | Redis | [Commands](./nosql/redis/01-commands.md) | [Guide](./nosql/redis/02-architecture-guide.md) | maxmemory + eviction policy, pipelining, persistence mode choice |
| NoSQL | DynamoDB | [Commands](./nosql/dynamodb/01-commands.md) | [Guide](./nosql/dynamodb/02-architecture-guide.md) | high-cardinality keys + Query not Scan, capacity mode choice, projections + TTL |
| NoSQL | Cosmos DB | [Commands](./nosql/cosmosdb/01-commands.md) | [Guide](./nosql/cosmosdb/02-architecture-guide.md) | partition key + capacity mode, trimmed indexing policy, singleton direct-mode client |
| NoSQL | Elasticsearch | [Commands](./nosql/elasticsearch/01-commands.md) | [Guide](./nosql/elasticsearch/02-architecture-guide.md) | shard + heap sizing, ILM tiers + searchable snapshots, bulk size + refresh_interval |
| NoSQL | HBase | [Commands](./nosql/hbase/01-commands.md) | [Guide](./nosql/hbase/02-architecture-guide.md) | row key design, BlockCache / MemStore sizing, compaction tuning |
| NoSQL | Neo4j | [Commands](./nosql/neo4j/01-commands.md) | [Guide](./nosql/neo4j/02-architecture-guide.md) | page cache sizing, indexes on anchors + parameters, batched writes |
| Vector | Qdrant | [Commands](./vector/qdrant/01-commands.md) | [Guide](./vector/qdrant/02-architecture-guide.md) | HNSW m / ef, quantization + on-disk vectors, payload indexes for filters |
| Vector | pgvector | [Commands](./vector/pgvector/01-commands.md) | [Guide](./vector/pgvector/02-architecture-guide.md) | HNSW vs IVFFlat choice, maintenance_work_mem for builds, halfvec + iterative scans |

**Feature labels used in every guide:**

| Label | Meaning |
|---|---|
| **Native** | Built into the open-source or standard edition; no extra licence |
| **Native (paid edition / license)** | Built in, but only in an enterprise or paid edition, or with a paid licence |
| **Managed-service only** | Available only in a cloud-managed offering (for example RDS, Atlas, Azure) |
| **External tool (OSS)** | A separate open-source tool you install and run yourself |
| **External tool (commercial)** | A separate paid product from the vendor or a third party |

## Which ones should I focus on?
| Priority | Database | Why |
|---|---|---|
| ⭐⭐⭐ | PostgreSQL | Learn all the concepts here; a common OLTP source |
| ⭐⭐⭐ | Spark SQL / Databricks | Your course's main platform |
| ⭐⭐ | SQL Server / Azure SQL | A very common source system in Azure projects |
| ⭐⭐ | Snowflake **or** BigQuery **or** Redshift | Pick the warehouse of your target cloud |
| ⭐⭐ | MySQL | A common app database (CDC source) |
| ⭐ | Oracle | Legacy enterprise sources (banks, telecom) |
| ⭐ | Hive | Covered in Phase 1; legacy Hadoop |
| ⭐⭐ | MongoDB, Cassandra | NoSQL sources/sinks; Cassandra is in Phase 3 |
| ⭐ | Redis, DynamoDB | Caching / AWS app databases; awareness level |
| ⭐⭐ | Azure Synapse / Fabric | The warehouse in Azure projects (T-SQL) |
| ⭐⭐ | Trino / Athena | Querying the data lake with SQL (Athena in the AWS track) |
| ⭐⭐ | DuckDB | Fast local analytics on Parquet/CSV; great for practice and tests |
| ⭐ | Cosmos DB | Azure's NoSQL app database (CDC via change feed) |
| ⭐ | SQLite | Embedded/local database; handy for quick practice |
| ⭐ | ClickHouse | Real-time OLAP / analytics dashboards |
| ⭐ | Elasticsearch | Search and log analytics; a common sink |
| ⭐ | Teradata | Legacy warehouse; shows up in cloud migration projects |
| ⭐ | HBase, Neo4j | Legacy Hadoop wide-column / graph data; awareness level |
| ⭐⭐ | pgvector, Qdrant | Vector search for semantic search and RAG pipelines; increasingly common in AI-related data work |

---

## 1. Connecting & exploring

| Task | PostgreSQL | MySQL | SQL Server | Oracle | Databricks | Snowflake | BigQuery |
|---|---|---|---|---|---|---|---|
| CLI client | `psql` | `mysql` | `sqlcmd` | `sqlplus` / `sql` (SQLcl) | `databricks` CLI / SQL editor | `snowsql` / `snow` | `bq` |
| Default port | 5432 | 3306 | 1433 | 1521 | 443 (HTTPS) | 443 | 443 |
| List databases | `\l` | `SHOW DATABASES;` | `SELECT name FROM sys.databases;` | (PDBs) `SELECT name FROM v$pdbs;` | `SHOW CATALOGS;` | `SHOW DATABASES;` | `bq ls` (datasets) |
| Switch | `\c db` | `USE db;` | `USE db;` | `ALTER SESSION SET CURRENT_SCHEMA = s;` | `USE CATALOG c; USE SCHEMA s;` | `USE DATABASE d; USE SCHEMA s;` | — (fully qualify `project.dataset.table`) |
| List schemas | `\dn` | (schema = database) | `SELECT name FROM sys.schemas;` | `SELECT username FROM all_users;` | `SHOW SCHEMAS;` | `SHOW SCHEMAS;` | `bq ls project:` |
| List tables | `\dt` | `SHOW TABLES;` | `SELECT name FROM sys.tables;` | `SELECT table_name FROM user_tables;` | `SHOW TABLES;` | `SHOW TABLES;` | `bq ls dataset` |
| Describe table | `\d t` | `DESCRIBE t;` | `EXEC sp_help 't';` | `DESC t` | `DESCRIBE TABLE EXTENDED t;` | `DESC TABLE t;` | `bq show --schema dataset.t` |
| Show DDL | `pg_dump -s -t t` | `SHOW CREATE TABLE t;` | SSMS "Script as" | `SELECT DBMS_METADATA.GET_DDL('TABLE','T') FROM dual;` | `SHOW CREATE TABLE t;` | `SELECT GET_DDL('TABLE','t');` | `INFORMATION_SCHEMA.TABLES.ddl` |
| Standard catalog | `information_schema` | `information_schema` | `INFORMATION_SCHEMA`, `sys.*` | `user_*`, `all_*`, `dba_*` views | `information_schema` (Unity Catalog) | `INFORMATION_SCHEMA`, `SNOWFLAKE.ACCOUNT_USAGE` | `INFORMATION_SCHEMA` |
| Current user / time | `SELECT current_user, now();` | `SELECT USER(), NOW();` | `SELECT SUSER_NAME(), GETDATE();` | `SELECT USER, SYSDATE FROM dual;` | `SELECT current_user(), now();` | `SELECT CURRENT_USER(), CURRENT_TIMESTAMP();` | `SELECT SESSION_USER(), CURRENT_TIMESTAMP();` |

## 2. Query syntax differences

| Feature | PostgreSQL | MySQL | SQL Server | Oracle | Spark / Databricks | Snowflake | BigQuery |
|---|---|---|---|---|---|---|---|
| Top N | `LIMIT n` | `LIMIT n` | `TOP n` | `FETCH FIRST n ROWS ONLY` | `LIMIT n` | `LIMIT n` / `TOP n` | `LIMIT n` |
| Skip rows | `OFFSET m` | `LIMIT m, n` | `OFFSET m ROWS FETCH NEXT n ROWS ONLY` | `OFFSET m ROWS FETCH …` | `OFFSET m` (3.4+) | `OFFSET m` | `OFFSET m` |
| String concat | `\|\|` | `CONCAT()` | `+` / `CONCAT()` | `\|\|` | `\|\|` / `concat()` | `\|\|` | `\|\|` / `CONCAT()` |
| Identifier quote | `"col"` | `` `col` `` | `[col]` | `"COL"` | `` `col` `` | `"COL"` | `` `col` `` |
| NULL replace | `COALESCE` | `IFNULL` | `ISNULL` | `NVL` | `NVL`/`IFNULL` | `NVL`/`IFNULL` | `IFNULL` |
| If-else shortcut | `CASE` | `IF()` | `IIF()` | `DECODE()` | `IF()` | `IFF()` | `IF()` |
| Current date | `CURRENT_DATE` | `CURDATE()` | `CAST(GETDATE() AS DATE)` | `TRUNC(SYSDATE)` | `current_date()` | `CURRENT_DATE()` | `CURRENT_DATE()` |
| Add days | `d + 7` | `DATE_ADD(d, INTERVAL 7 DAY)` | `DATEADD(day,7,d)` | `d + 7` | `date_add(d,7)` | `DATEADD(day,7,d)` | `DATE_ADD(d, INTERVAL 7 DAY)` |
| Days between | `d2 - d1` | `DATEDIFF(d2,d1)` | `DATEDIFF(day,d1,d2)` | `d2 - d1` | `datediff(d2,d1)` | `DATEDIFF(day,d1,d2)` | `DATE_DIFF(d2,d1,DAY)` |
| Month start | `DATE_TRUNC('month',d)` | `DATE_FORMAT(d,'%Y-%m-01')` | `DATETRUNC(month,d)` (2022) | `TRUNC(d,'MM')` | `trunc(d,'MM')` | `DATE_TRUNC('month',d)` | `DATE_TRUNC(d, MONTH)` |
| Format date | `TO_CHAR(d,'YYYY-MM')` | `DATE_FORMAT(d,'%Y-%m')` | `FORMAT(d,'yyyy-MM')` | `TO_CHAR(d,'YYYY-MM')` | `date_format(d,'yyyy-MM')` | `TO_CHAR(d,'YYYY-MM')` | `FORMAT_DATE('%Y-%m',d)` |
| Safe cast | — | — | `TRY_CAST` | `CAST(… DEFAULT NULL ON CONVERSION ERROR)` | `try_cast` | `TRY_CAST` | `SAFE_CAST` |
| String agg | `STRING_AGG` | `GROUP_CONCAT` | `STRING_AGG` | `LISTAGG` | `array_join(collect_list())` | `LISTAGG` | `STRING_AGG` |
| Window filter | CTE | CTE | CTE | CTE | `QUALIFY` | `QUALIFY` | `QUALIFY` |
| Full outer join | ✅ | ❌ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Except | `EXCEPT` | `EXCEPT` (8.0.31+) | `EXCEPT` | `MINUS` | `EXCEPT` | `EXCEPT`/`MINUS` | `EXCEPT DISTINCT` |
| Pivot | `crosstab` / CASE | CASE | `PIVOT` | `PIVOT` | `PIVOT` | `PIVOT` | `PIVOT` |
| Recursive CTE | `WITH RECURSIVE` | `WITH RECURSIVE` | `WITH` | `WITH` / `CONNECT BY` | recent runtimes only | `WITH RECURSIVE` | `WITH RECURSIVE` |
| `5/2` = | 2 | 2.5000 | 2 | 2.5 | 2.5 | 2.5 | 2.5 |
| `'a' = 'A'`? | false | **true** | **true** (default collation) | false | false | false | false |
| `''` is NULL? | no | no | no | **yes** | no | no | no |

## 3. DDL & DML

| Feature | PostgreSQL | MySQL | SQL Server | Oracle | Databricks | Snowflake | BigQuery |
|---|---|---|---|---|---|---|---|
| Auto ID | `GENERATED … AS IDENTITY` | `AUTO_INCREMENT` | `IDENTITY(1,1)` | `GENERATED AS IDENTITY` | `GENERATED ALWAYS AS IDENTITY` | `AUTOINCREMENT` | `GENERATE_UUID()` |
| Text type | `TEXT`/`VARCHAR` | `VARCHAR` | `NVARCHAR` | `VARCHAR2` | `STRING` | `VARCHAR` | `STRING` |
| Replace table | DROP + CREATE | DROP + CREATE | DROP + CREATE | DROP + CREATE | `CREATE OR REPLACE TABLE` | `CREATE OR REPLACE TABLE` | `CREATE OR REPLACE TABLE` |
| Upsert | `ON CONFLICT` / `MERGE` (15+) | `ON DUPLICATE KEY UPDATE` | `MERGE` | `MERGE` | `MERGE INTO` | `MERGE` | `MERGE` |
| Clone table | — | — | — | — | `SHALLOW/DEEP CLONE` | `CLONE` (zero-copy) | `CLONE` / `COPY` |
| Time travel | — | — | Temporal tables | Flashback query | `VERSION/TIMESTAMP AS OF` | `AT(OFFSET => …)` | `FOR SYSTEM_TIME AS OF` |
| PK enforced? | ✅ | ✅ | ✅ | ✅ | ❌ informational | ❌ informational | ❌ (`NOT ENFORCED`) |
| Bulk load | `COPY t FROM 'f.csv'` | `LOAD DATA INFILE` | `BULK INSERT` / `bcp` | SQL*Loader / external tables | `COPY INTO` / Auto Loader | `COPY INTO` / Snowpipe | `bq load` / `LOAD DATA` |
| Bulk export | `COPY t TO` / `\copy` | `SELECT … INTO OUTFILE` | `bcp out` | Data Pump `expdp` | `df.write` | `COPY INTO @stage` | `EXPORT DATA` |

## 4. Admin & monitoring

| Task | PostgreSQL | MySQL | SQL Server | Oracle | Snowflake |
|---|---|---|---|---|---|
| Running queries | `SELECT * FROM pg_stat_activity;` | `SHOW PROCESSLIST;` | `EXEC sp_who2;` / `sys.dm_exec_requests` | `SELECT * FROM v$session WHERE status='ACTIVE';` | `SHOW TRANSACTIONS;` / `QUERY_HISTORY()` |
| Kill a query | `SELECT pg_cancel_backend(pid);` | `KILL QUERY id;` | `KILL spid;` | `ALTER SYSTEM KILL SESSION 'sid,serial#';` | `SELECT SYSTEM$CANCEL_QUERY('id');` |
| Table size | `SELECT pg_size_pretty(pg_total_relation_size('t'));` | `information_schema.tables` (data_length) | `EXEC sp_spaceused 't';` | `SELECT bytes FROM user_segments WHERE segment_name='T';` | `SHOW TABLES` (bytes column) |
| Explain plan | `EXPLAIN ANALYZE` | `EXPLAIN ANALYZE` | Actual execution plan | `DBMS_XPLAN` | Query Profile |
| Update statistics | `ANALYZE t;` | `ANALYZE TABLE t;` | `UPDATE STATISTICS t;` | `DBMS_STATS.GATHER_TABLE_STATS` | automatic |

## 5. NoSQL vs SQL concepts

| SQL concept | Cassandra | MongoDB | Redis | DynamoDB |
|---|---|---|---|---|
| Database | Keyspace | Database | Database number (0–15) | (account/region) |
| Table | Table | Collection | (key namespace, e.g. `user:*`) | Table |
| Row | Row (partition + clustering) | Document (JSON/BSON) | Key → value | Item |
| Column | Column | Field | Hash field | Attribute |
| Primary key | Partition key + clustering columns | `_id` | The key | Partition key (+ sort key) |
| Query language | CQL (SQL-like) | MQL (JSON-based) + aggregation pipeline | Commands (`GET`, `SET`, `HSET`…) | API / PartiQL |
| SELECT | `SELECT … WHERE partition_key = ?` | `db.c.find({...})` | `GET k` / `HGETALL k` | `GetItem` / `Query` |
| INSERT | `INSERT` (an upsert!) | `insertOne()` | `SET k v` | `PutItem` |
| UPDATE | `UPDATE` (also an upsert) | `updateOne({$set})` | `SET` / `HSET` | `UpdateItem` |
| DELETE | `DELETE` (writes a tombstone) | `deleteOne()` | `DEL k` | `DeleteItem` |
| JOIN | ❌ (denormalize) | `$lookup` (limited) | ❌ | ❌ |
| GROUP BY | Within a partition only | `$group` | ❌ | ❌ |
| Index | Secondary index / SAI | `createIndex()` | — | GSI / LSI |
| Expiry | `USING TTL` | TTL index | `EXPIRE` | TTL attribute |
| Transactions | Lightweight transactions (`IF`) | Multi-document transactions | `MULTI/EXEC` | `TransactWriteItems` |

| SQL concept | Cosmos DB (NoSQL API) | Elasticsearch | HBase | Neo4j |
|---|---|---|---|---|
| Database | Account → Database | Cluster | Namespace | Database |
| Table | Container | Index | Table | (Label, e.g. `:Customer`) |
| Row | Item (JSON) | Document (JSON) | Row (identified by row key) | Node / Relationship |
| Column | Property | Field | Column family : qualifier | Property |
| Primary key | `id` + partition key | `_id` | Row key | Internal element ID (+ uniqueness constraint) |
| Query language | SQL-like (`SELECT … FROM c`) | Query DSL (JSON), ES\|QL, SQL API | `hbase shell` / Java API (Phoenix for SQL) | Cypher |
| SELECT | `SELECT * FROM c WHERE c.city = 'Pune'` | `GET idx/_search` | `get` / `scan` | `MATCH (c:Customer) RETURN c` |
| INSERT | `createItem` / `upsertItem` | `PUT idx/_doc/1` | `put` (an upsert) | `CREATE` / `MERGE` |
| JOIN | Only inside one item (arrays) | ❌ (denormalize) | ❌ | ✅ Native (relationships) |
| GROUP BY | `GROUP BY` (limited) | Aggregations | ❌ | Implicit in `RETURN` with aggregates |
| Index | All properties by default (indexing policy) | Inverted index on every field | Row key only | `CREATE INDEX` |
| Transactions | Within one logical partition | Per document only | Single-row atomic | ✅ ACID |

## 6. CAP theorem: where each database sits ⭐
**Recap:** CAP only matters for a **distributed** system. When a network **partition (P)** splits the nodes, the system must either refuse some requests to stay correct (**CP**) or keep answering and risk returning stale data (**AP**). There's no third option during a partition, because partitions can't be avoided. "CA" just means "a single node, so partitions can't happen". See [01-introduction-to-databases.md §3.4](../01-introduction-to-databases.md) for the basics.

> **Interview tip:** Most real databases are **tunable**, so they aren't strictly CP or AP. Say "X **leans** AP by default, and you can make it stronger with …". That answer scores better than a one-word label.

### NoSQL databases (where CAP questions usually come from)
| Database | CAP | Why | Can you change it? |
|---|---|---|---|
| **Cassandra** | **AP** | Masterless. Any replica accepts writes, so a cut-off node keeps serving and syncs later (hinted handoff, read repair) | Yes, per query: `QUORUM` reads + `QUORUM` writes give strong consistency (R + W > RF) |
| **DynamoDB** | **AP** (default) | Reads are eventually consistent by default; global tables replicate across regions asynchronously | `ConsistentRead=true` for strong reads in one region (costs 2× read capacity) |
| **MongoDB** | **CP** | One primary per replica set. If the primary is cut off from the majority, it steps down and writes wait until a new primary is elected | Weaker: read from secondaries (`readPreference`). Stronger: `writeConcern: majority` + `readConcern: majority` |
| **HBase** | **CP** | Each row is served by exactly one RegionServer. If it dies, those rows are unavailable until the region is reassigned | Mostly no. Optional region replicas allow `Consistency.TIMELINE` reads, which may be stale |
| **Cosmos DB** | **Tunable** | Five consistency levels: Strong, Bounded staleness, **Session (default)**, Consistent prefix, Eventual | Strong ≈ CP; the other four lean AP. Set per account, and you can relax it per request |
| **Redis** (Cluster / Sentinel) | **Neither strictly** (often called CP-leaning) | Replication is asynchronous, so a failover can **lose acknowledged writes**. In Cluster, the minority side stops accepting writes after the node timeout (Sentinel only does this with `min-replicas-to-write`) | `WAIT` reduces the risk but doesn't make it strongly consistent |
| **Elasticsearch** | **CP-leaning** | A master needs a majority vote, so the minority side can't accept writes. Search is **near-real-time**: new documents show up after a refresh (1 s by default) | `refresh=wait_for` on a write to make it visible to search before returning |
| **Neo4j** (cluster) | **CP** | Writes go through a Raft majority of primary servers | Read from secondaries for scale (causal consistency via bookmarks) |

### SQL databases (OLTP)
| Database | CAP | Why |
|---|---|---|
| **PostgreSQL, MySQL, SQL Server, Oracle** | **CA** on a single server → **CP** when replicated | They choose consistency: on failure, writes stop until failover finishes. With **async** replicas, reads from a replica can be stale and the last few writes can be lost on failover. With **sync** replication (e.g. SQL Server Always On synchronous commit, Oracle Data Guard maximum protection), commits wait for the replica |
| **SQLite, DuckDB** | **Not applicable** | Embedded and single-process, with no network between nodes. Fully ACID on one machine |

### Warehouses, lakehouses & query engines
| Database | CAP | Why |
|---|---|---|
| **Snowflake, BigQuery, Redshift, Azure Synapse / Fabric, Teradata** | **CP** | ACID warehouses. A query either sees committed data or fails; they never return a half-written result. Availability is handled by the cloud provider (multiple zones, retries) |
| **Databricks / Delta Lake, Iceberg** | **CP** | ACID through the transaction log. If two writers conflict, one fails and retries (optimistic concurrency) |
| **ClickHouse** (replicated) | **AP-leaning** | `ReplicatedMergeTree` replicas copy data asynchronously, so a read from another replica can briefly miss new rows. Use `insert_quorum` + `select_sequential_consistency` for stronger guarantees |
| **Hive** | **CP** | Metadata lives in a relational metastore; ACID tables use transactions on top of it |
| **Trino / Presto / Athena** | **Inherited** | These are query engines with no storage of their own. They get the guarantees of whatever they read (S3 + Iceberg, Hive, a database…) |

### Quick picture
```
CP  (correct, may refuse requests)  MongoDB, HBase, Neo4j, Elasticsearch (leaning), replicated RDBMS,
                                     Snowflake, BigQuery, Redshift, Synapse/Fabric, Teradata, Delta/Iceberg, Hive
AP  (always answers, may be stale)  Cassandra, DynamoDB (default), ClickHouse replicas
Tunable                              Cosmos DB (5 levels), Cassandra (QUORUM), DynamoDB (ConsistentRead)
CA  (single node, no partitions)    PostgreSQL / MySQL / SQL Server / Oracle on one server
N/A                                  SQLite, DuckDB (embedded); Trino/Athena (inherit from storage)
Neither strictly                     Redis Cluster (async replication can lose acknowledged writes)
```

### Beyond CAP: PACELC (a good follow-up answer)
CAP only describes what happens **during a partition**. **PACELC** adds the normal case: if **P**artition, choose **A** or **C**; **E**lse, choose **L**atency or **C**onsistency.
| Database | PACELC | Meaning |
|---|---|---|
| Cassandra, DynamoDB | PA/EL | Fast and available; consistency is relaxed in both cases |
| MongoDB | **PA/EC** (textbook answer) | During a partition, reads from secondaries can still be served (stale). Normally it reads from the primary, so it is consistent. With `majority` read/write concerns it behaves closer to PC/EC |
| Cosmos DB | Depends on the consistency level | Strong = PC/EC; Eventual = PA/EL |
| PostgreSQL with sync replicas | PC/EC | Every commit waits for the replica: correct but slower |

## 7. JDBC URLs (for Spark / Databricks `spark.read.format("jdbc")`)
| Database | JDBC URL | Driver class |
|---|---|---|
| PostgreSQL | `jdbc:postgresql://host:5432/db` | `org.postgresql.Driver` |
| MySQL | `jdbc:mysql://host:3306/db` | `com.mysql.cj.jdbc.Driver` |
| SQL Server | `jdbc:sqlserver://host:1433;databaseName=db;encrypt=true` | `com.microsoft.sqlserver.jdbc.SQLServerDriver` |
| Oracle | `jdbc:oracle:thin:@//host:1521/service` | `oracle.jdbc.OracleDriver` |
| Snowflake | Use the Spark connector: `format("snowflake")` | `net.snowflake.spark.snowflake` |
| BigQuery | Use the connector: `format("bigquery")` | — |
| Redshift | `jdbc:redshift://host:5439/db` | `com.amazon.redshift.jdbc42.Driver` |

```python
# Typical Spark JDBC read (credentials come from a secret scope, never hard-coded)
df = (spark.read.format("jdbc")
      .option("url", "jdbc:postgresql://host:5432/practice")
      .option("dbtable", "public.orders")             # or .option("query", "SELECT …")
      .option("user", dbutils.secrets.get("scope", "pg-user"))
      .option("password", dbutils.secrets.get("scope", "pg-password"))
      .option("partitionColumn", "order_id").option("lowerBound", 1)
      .option("upperBound", 1000000).option("numPartitions", 8)   # parallel read
      .load())
```

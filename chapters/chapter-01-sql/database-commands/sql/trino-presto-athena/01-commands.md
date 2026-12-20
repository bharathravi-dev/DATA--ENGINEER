# Trino / Presto / Amazon Athena Commands

> **What it is:** a **distributed SQL query engine** with no storage of its own. It queries data where it lives (lake files via Hive/Iceberg/Delta catalogs, or databases like PostgreSQL) and can **join across them in one query**. **Presto** came from Facebook; its creators forked it as **Trino**. **Amazon Athena** is serverless Trino (engine v3) over S3, with the **AWS Glue Data Catalog** as metastore: core in the AWS track. Azure's nearest equivalent is Synapse serverless SQL (`OPENROWSET` over ADLS).
> Practice data: [sample-data/spark-databricks.sql](../../../sample-data/spark-databricks.sql) is the closest (it already uses `DATE'…'` literals and no primary keys). For Trino's built-in `memory` catalog: replace `STRING` with `VARCHAR`, delete every `USING DELTA` and the `DROP VIEW` line, and change the first lines to `CREATE SCHEMA IF NOT EXISTS memory.practice; USE memory.practice;`. For Athena, make each table an Iceberg table (section 4).

---

## 1. Running queries

```bash
# Local Trino in Docker (comes with tpch, tpcds and memory catalogs)
docker run -d -p 8080:8080 --name trino trinodb/trino
docker exec -it trino trino                                   # CLI inside the container
trino --server localhost:8080 --catalog hive --schema sales   # CLI from your machine
trino --execute "SELECT COUNT(*) FROM tpch.tiny.orders"
trino --file script.sql --output-format CSV_HEADER > out.csv

# Athena: console query editor, JDBC/ODBC, or the AWS CLI (asynchronous)
aws athena start-query-execution --work-group primary \
  --query-execution-context Database=sales --query-string "SELECT COUNT(*) FROM orders"
aws athena get-query-results --query-execution-id <id>
```

---

## 2. Catalogs, schemas, tables ⭐

Names have three parts: **catalog.schema.table**, e.g. `hive.sales.orders` or `postgresql.public.customers`. A catalog = one configured connector. In Athena the default catalog is `AwsDataCatalog` (Glue), and a Glue *database* = a schema.

```sql
SHOW CATALOGS;
SHOW SCHEMAS FROM hive;
SHOW TABLES FROM hive.sales;
USE hive.sales;
DESCRIBE orders;                         -- or SHOW COLUMNS FROM orders
SHOW CREATE TABLE orders;
SHOW STATS FOR orders;                   -- row count, null fraction, distinct values
SELECT * FROM hive.information_schema.columns WHERE table_schema = 'sales';

-- Federation: one query, two systems
SELECT c.customer_name, SUM(o.amount) AS total
FROM postgresql.public.customers c
JOIN hive.sales.orders o ON o.customer_id = c.customer_id
GROUP BY c.customer_name;
```
A catalog is a properties file on the Trino cluster:
```properties
# etc/catalog/hive.properties  → catalog "hive"
connector.name=hive
hive.metastore=glue                     # or: hive.metastore.uri=thrift://metastore:9083
# (plus file-system settings for S3 / ADLS)

# etc/catalog/postgresql.properties
connector.name=postgresql
connection-url=jdbc:postgresql://host:5432/practice
connection-user=etl_user
connection-password=${ENV:PG_PASSWORD}  # read from an environment variable, never hard-coded
```
Other connectors: `iceberg`, `delta_lake`, `mysql`, `sqlserver`, `kafka`… Athena uses Lambda-based **federated query** connectors instead.

---

## 3. Hive & Iceberg tables in Trino

```sql
-- Hive connector: Parquet files, partitioned by folder (partition columns go LAST)
CREATE TABLE hive.sales.orders (
  order_id BIGINT, customer_id BIGINT, amount DECIMAL(12,2), status VARCHAR, order_date DATE
)
WITH (format = 'PARQUET', partitioned_by = ARRAY['order_date'],
      external_location = 's3://my-bucket/curated/orders/');

-- Register partition folders that were written by another tool (like MSCK REPAIR)
CALL hive.system.sync_partition_metadata('sales', 'orders', 'ADD');

-- Iceberg connector: hidden partitioning, UPDATE/DELETE/MERGE, time travel
CREATE TABLE iceberg.sales.orders_ice (order_id BIGINT, amount DECIMAL(12,2), order_date DATE)
WITH (format = 'PARQUET', partitioning = ARRAY['month(order_date)']);
SELECT * FROM iceberg.sales."orders_ice$snapshots";            -- also $history, $files, $partitions
SELECT * FROM iceberg.sales.orders_ice FOR TIMESTAMP AS OF TIMESTAMP '2026-03-01 00:00:00 UTC';
ALTER TABLE iceberg.sales.orders_ice EXECUTE optimize;                                   -- compact small files
```

---

## 4. Athena specifics ⭐

```sql
-- DDL is Hive-style (backticks); queries use double quotes for identifiers
CREATE EXTERNAL TABLE IF NOT EXISTS sales.orders_raw (
  order_id INT, customer_id INT, amount INT, status STRING
)
PARTITIONED BY (dt STRING)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION 's3://my-bucket/raw/orders/'
TBLPROPERTIES ('skip.header.line.count' = '1');

-- New dt=… folders are invisible until registered:
MSCK REPAIR TABLE sales.orders_raw;                  -- scans S3 for key=value folders (slow with many partitions)
ALTER TABLE sales.orders_raw ADD IF NOT EXISTS
  PARTITION (dt = '2026-03-01') LOCATION 's3://my-bucket/raw/orders/dt=2026-03-01/';
SHOW PARTITIONS sales.orders_raw;
```

### Partition projection (no partition registration at all)
Athena computes partitions from table properties instead of looking them up in Glue: faster planning, and no `MSCK REPAIR` after each load.
```sql
ALTER TABLE sales.orders_raw SET TBLPROPERTIES (
  'projection.enabled'          = 'true',
  'projection.dt.type'          = 'date',
  'projection.dt.range'         = '2024-01-01,NOW',
  'projection.dt.format'        = 'yyyy-MM-dd',
  'projection.dt.interval'      = '1',
  'projection.dt.interval.unit' = 'DAYS',
  'storage.location.template'   = 's3://my-bucket/raw/orders/dt=${dt}/'
);
```
Types: `date`, `integer`, `enum`, `injected`. Once enabled, Glue partitions for that table are ignored.

### CTAS, INSERT, UNLOAD
```sql
-- CTAS: convert raw CSV to partitioned Parquet in one statement
CREATE TABLE sales.orders_curated
WITH (format = 'PARQUET', write_compression = 'SNAPPY',
      external_location = 's3://my-bucket/curated/orders/',     -- must be an empty location
      partitioned_by = ARRAY['dt'])
AS SELECT order_id, customer_id, amount, status, dt FROM sales.orders_raw;   -- partition column last

INSERT INTO sales.orders_curated SELECT … ;                   -- appends files (Hive tables: no UPDATE/DELETE)
-- Iceberg table in Athena: supports UPDATE, DELETE, MERGE INTO, time travel
CREATE TABLE sales.orders_ice (order_id INT, order_date DATE, amount INT, status STRING)
PARTITIONED BY (month(order_date))
LOCATION 's3://my-bucket/iceberg/orders/'
TBLPROPERTIES ('table_type' = 'ICEBERG');
OPTIMIZE sales.orders_ice REWRITE DATA USING BIN_PACK;       -- compaction
VACUUM sales.orders_ice;                                      -- expire old snapshots, delete orphan files

-- UNLOAD: write a query result to S3 in a chosen format (use an empty prefix)
UNLOAD (SELECT * FROM sales.orders_curated WHERE dt >= '2026-03-01')
TO 's3://my-bucket/exports/orders/'
WITH (format = 'PARQUET', compression = 'SNAPPY');
```
A single CTAS / INSERT INTO can write at most **100 partitions**; split bigger loads into several INSERTs.

### Cost
- Pay **per TB of data scanned** (about $5/TB in most regions; check current pricing), rounded up per MB with a **10 MB minimum per query**. DDL and failed queries are free. Provisioned capacity is the per-hour alternative.
- **Workgroups** separate teams, set the S3 result location, and can cap the bytes scanned per query.

---

## 5. Functions that differ ⭐

```sql
-- Dates
SELECT date_add('day', 7, DATE '2026-03-01'),                       -- 2026-03-08  (unit, amount, date)
       date_diff('day', DATE '2026-01-01', DATE '2026-03-01'),      -- 59          (unit, start, end)
       date_trunc('month', DATE '2026-03-15'),                      -- 2026-03-01
       last_day_of_month(DATE '2026-02-10'),                        -- 2026-02-28
       date_format(TIMESTAMP '2026-03-15 10:00:00', '%Y-%m'),       -- MySQL-style codes
       date_parse('05/01/2026', '%d/%m/%Y'),                        -- string → timestamp
       current_timestamp AT TIME ZONE 'Asia/Kolkata',
       DATE '2026-03-01' + INTERVAL '7' DAY;                        -- the number is QUOTED

-- Safe conversion: NULL instead of an error
SELECT try_cast('12a' AS INTEGER), try(10 / 0), if(1 > 0, 'yes', 'no');

-- Aggregates
SELECT approx_distinct(customer_id),                 -- HyperLogLog estimate (~2.3% error), much cheaper
       approx_percentile(amount, 0.5),               -- approximate median
       count_if(status = 'DELIVERED'),
       max_by(order_id, amount),                     -- order_id of the biggest order
       array_join(array_agg(status ORDER BY status), ', ')
FROM sales.orders;

-- Arrays (1-based) and maps
SELECT ARRAY[10, 20, 30][1],                         -- 10  ([0] or past-the-end → error)
       element_at(ARRAY[10, 20, 30], 5),             -- NULL (safe)
       cardinality(ARRAY[1, 2]), contains(ARRAY[1, 2], 2), transform(ARRAY[1, 2, 3], x -> x * 10),
       sequence(DATE '2026-03-01', DATE '2026-03-07', INTERVAL '1' DAY);
SELECT MAP(ARRAY['plan'], ARRAY['gold'])['plan'],              -- gold (a missing key → error)
       element_at(MAP(ARRAY['plan'], ARRAY['gold']), 'city');  -- NULL (safe)

-- UNNEST (Spark/Hive: LATERAL VIEW explode)
SELECT u.id, t.tag
FROM users u CROSS JOIN UNNEST(u.tags) AS t(tag);                         -- drops users with empty arrays
SELECT u.id, t.tag FROM users u LEFT JOIN UNNEST(u.tags) AS t(tag) ON TRUE;  -- keeps them (Trino / Athena v3)
SELECT u.id, t.k, t.v FROM users u CROSS JOIN UNNEST(u.props) AS t(k, v);   -- a map unnests to key, value

-- JSON stored as a string
SELECT json_extract_scalar(payload, '$.user.city'),                      -- returns VARCHAR
       CAST(json_extract(payload, '$.tags') AS ARRAY(VARCHAR))
FROM events;
```

---

## 6. Performance tips

| Tip | Why |
|---|---|
| **Parquet/ORC** + Snappy/ZSTD | Only selected columns are read; min/max stats skip row groups |
| Partition by what you filter on (usually date) | Partition pruning; but avoid thousands of tiny partitions |
| Few large files (roughly 128 MB+) | Each file costs an S3 request; compact with CTAS / `OPTIMIZE` |
| No `SELECT *` on wide tables | Less data scanned = faster and cheaper |
| Athena: **larger table on the left** of a join | The right side is built in memory (Trino reorders joins itself when `ANALYZE` stats exist) |
| `ORDER BY` with `LIMIT` | A full global sort of a big result can run out of memory |
| Check `EXPLAIN ANALYZE` | Rows/bytes per stage and whether pruning happened |

---

## 7. Interview questions

| Question | Short answer |
|---|---|
| Trino vs Spark? | Trino: MPP, in-memory, pipelined, for fast interactive SQL; a failed node usually fails the query (unless fault-tolerant execution is on). Spark: fault-tolerant stages, better for long, heavy ETL. |
| How do you reduce Athena cost? | Parquet + compression, partitions (or projection), select fewer columns, compact small files, workgroup scan limits, CTAS once instead of re-scanning raw CSV. |
| New data landed in S3 but Athena doesn't show it. Why? | The new partition isn't registered: run `MSCK REPAIR TABLE` / `ALTER TABLE ADD PARTITION`, run a Glue crawler, or use partition projection. |

---

## 8. Gotchas

| Gotcha | Detail |
|---|---|
| Integer division | `5/2 = 2` |
| No automatic string → date | `WHERE order_date = '2026-03-01'` fails on a DATE column; write `DATE '2026-03-01'` |
| Interval syntax | `INTERVAL '7' DAY` (quoted number), not `INTERVAL 7 DAY` |
| Argument order | `date_diff(unit, start, end)`; Spark's `datediff(end, start)` is reversed |
| Arrays are 1-based | Out-of-range subscripts raise errors; use `element_at` |
| Double quotes = identifiers | `"DELIVERED"` is read as a column name; strings need single quotes |
| No `QUALIFY` in Athena | Filter `ROW_NUMBER()` in a subquery or CTE |
| Hive tables are append-only | No UPDATE/DELETE/MERGE in Athena unless the table is Iceberg |
| Schema-on-read | Bad rows become NULLs or `HIVE_BAD_DATA`; drifting partition schemas give `HIVE_PARTITION_SCHEMA_MISMATCH` |
| Memory-bound | Huge joins/aggregations can fail with "Query exhausted resources at this scale factor" |
| `LIMIT` doesn't reliably cut cost | Partition filters and column selection are what reduce the bytes scanned |

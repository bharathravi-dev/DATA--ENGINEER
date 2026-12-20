# Snowflake Commands

> **What it is:** a cloud data warehouse (it runs on AWS, Azure or GCP) that **separates storage from compute**. You pay for storage plus **virtual warehouses** (compute clusters) while they run. It's very common as the **serving/warehouse layer** after Databricks or Spark pipelines, and a frequent requirement in job descriptions.
> Practice data: [sample-data/snowflake.sql](../../../sample-data/snowflake.sql) (free 30-day trial account)

---

## 1. Architecture in 30 seconds
```
 ┌────────────── Cloud Services (metadata, optimizer, security, result cache) ─────────────┐
 │  Virtual Warehouse A (XS)    Virtual Warehouse B (L)    ← compute, scales independently │
 └─────────────────────────────── Storage: micro-partitions (columnar, compressed) ─────────┘
```
- **Virtual warehouse** = a compute cluster (sizes XS, S, M, L, XL…; each size up doubles the credits per hour). It auto-suspends and auto-resumes.
- **Micro-partitions** = immutable columnar files of 50–500 MB (uncompressed), with min/max metadata used for pruning.
- No indexes, no vacuum, no manual partitioning needed.

---

## 2. Context & exploring
```sql
-- Hierarchy: ACCOUNT → DATABASE → SCHEMA → TABLE/VIEW/STAGE/PIPE/TASK/STREAM
USE ROLE sysadmin;
USE WAREHOUSE compute_wh;
USE DATABASE practice;
USE SCHEMA public;
SELECT CURRENT_ROLE(), CURRENT_WAREHOUSE(), CURRENT_DATABASE(), CURRENT_SCHEMA();

SHOW DATABASES;  SHOW SCHEMAS;  SHOW TABLES;  SHOW VIEWS;  SHOW WAREHOUSES;  SHOW STAGES;
SHOW TABLES LIKE 'ord%' IN SCHEMA practice.public;
DESC TABLE employees;
SELECT GET_DDL('TABLE', 'employees');
SELECT * FROM practice.INFORMATION_SCHEMA.COLUMNS WHERE table_name = 'EMPLOYEES';
```
⚠️ Unquoted identifiers are stored in **UPPERCASE** (`employees` → `EMPLOYEES`).

---

## 3. Warehouses (compute)
```sql
CREATE WAREHOUSE IF NOT EXISTS etl_wh
  WAREHOUSE_SIZE = 'XSMALL'
  AUTO_SUSPEND = 60            -- seconds idle before suspending (saves money)
  AUTO_RESUME = TRUE
  INITIALLY_SUSPENDED = TRUE;
ALTER WAREHOUSE etl_wh SET WAREHOUSE_SIZE = 'MEDIUM';     -- scale up (faster big queries)
ALTER WAREHOUSE etl_wh SET MIN_CLUSTER_COUNT = 1 MAX_CLUSTER_COUNT = 3;   -- scale out (more concurrent users; Enterprise edition)
ALTER WAREHOUSE etl_wh SUSPEND;
```
**Cost tip (an interview favourite):** separate warehouses for ETL, BI and data science; short auto-suspend; right-size the warehouses; use resource monitors.

---

## 4. Snowflake-specific SQL
```sql
-- Data types: NUMBER, VARCHAR/STRING, BOOLEAN, DATE, TIMESTAMP_NTZ / _LTZ / _TZ, VARIANT, ARRAY, OBJECT
CREATE OR REPLACE TABLE orders_demo (
  order_id NUMBER AUTOINCREMENT,
  payload  VARIANT,
  loaded_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- Casting
SELECT '42'::INT, TRY_CAST('12a' AS INT), TRY_TO_DATE('2026-13-01'), TO_NUMBER('1,234', '9,999');

-- IFF, NVL, DECODE, ZEROIFNULL, DIV0
SELECT IFF(salary > 100000, 'High', 'Normal'), NVL(email, 'n/a'), DIV0(10, 0) FROM employees;

-- QUALIFY
SELECT * FROM employees QUALIFY ROW_NUMBER() OVER (PARTITION BY dept_id ORDER BY salary DESC) = 1;

-- Dates
SELECT DATEADD(day, 7, '2026-03-01'::DATE), DATEDIFF(day, '2026-01-01', '2026-03-01'),   -- 59
       DATE_TRUNC('month', '2026-03-15'::DATE), LAST_DAY('2026-02-10'::DATE),
       TO_CHAR(CURRENT_DATE, 'YYYY-MM'), CONVERT_TIMEZONE('UTC', 'Asia/Kolkata', CURRENT_TIMESTAMP());

-- String aggregation, conditional count
SELECT dept_id, LISTAGG(emp_name, ', ') WITHIN GROUP (ORDER BY emp_name), COUNT_IF(salary > 100000)
FROM employees GROUP BY dept_id;

-- Semi-structured data (VARIANT): Snowflake's big strength
SELECT PARSE_JSON('{"user":{"city":"Pune"},"items":[{"sku":"A"},{"sku":"B"}]}') AS v,
       v:user.city::STRING AS city;                         -- path : and cast ::
SELECT f.value:sku::STRING AS sku
FROM (SELECT PARSE_JSON('{"items":[{"sku":"A"},{"sku":"B"}]}') AS v) t,
     LATERAL FLATTEN(input => t.v:items) f;                 -- explode an array

-- Generate rows / series
SELECT DATEADD(day, SEQ4(), '2026-03-01'::DATE) AS d FROM TABLE(GENERATOR(ROWCOUNT => 7));

-- Column aliases can be reused in WHERE (Snowflake allows this; most databases don't)
SELECT salary * 12 AS annual FROM employees WHERE annual > 1000000;

-- Sampling
SELECT * FROM orders SAMPLE (10);                           -- ~10% of rows
```

---

## 5. Time Travel, cloning, undrop
```sql
SELECT * FROM orders AT(OFFSET => -60*10);                      -- 10 minutes ago
SELECT * FROM orders AT(TIMESTAMP => '2026-03-01 10:00:00'::TIMESTAMP_LTZ);
SELECT * FROM orders BEFORE(STATEMENT => '<query_id>');         -- just before a bad statement ran
UNDROP TABLE orders;  UNDROP SCHEMA s;  UNDROP DATABASE d;
CREATE TABLE orders_dev CLONE orders;                           -- ZERO-COPY clone (instant, no extra storage until it changes)
CREATE DATABASE practice_dev CLONE practice AT(OFFSET => -3600);
ALTER TABLE orders SET DATA_RETENTION_TIME_IN_DAYS = 7;         -- 1 day default (up to 90 on Enterprise)
```
After Time Travel ends, there are 7 more days of **Fail-safe** (recoverable by Snowflake support only).

---

## 6. Loading data: stages, COPY INTO, Snowpipe
```sql
-- 1. A file format
CREATE OR REPLACE FILE FORMAT csv_fmt TYPE = CSV SKIP_HEADER = 1 FIELD_OPTIONALLY_ENCLOSED_BY = '"' NULL_IF = ('', 'NULL');

-- 2. A stage (where the files are)
CREATE OR REPLACE STAGE my_s3_stage
  URL = 's3://my-bucket/orders/'
  STORAGE_INTEGRATION = my_s3_int            -- secure, role-based access (no keys in SQL)
  FILE_FORMAT = csv_fmt;
LIST @my_s3_stage;
SELECT $1, $2, $3 FROM @my_s3_stage LIMIT 10;     -- peek at the files before loading

-- 3. Load (already-loaded files are skipped automatically for 64 days → idempotent)
COPY INTO orders FROM @my_s3_stage
  PATTERN = '.*orders_.*[.]csv'
  ON_ERROR = 'CONTINUE';                     -- or ABORT_STATEMENT (default), SKIP_FILE
COPY INTO orders FROM @my_s3_stage VALIDATION_MODE = RETURN_ERRORS;   -- dry run

-- Parquet → match columns by name
COPY INTO orders FROM @parquet_stage FILE_FORMAT = (TYPE = PARQUET) MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE;

-- Unload (export)
COPY INTO @my_s3_stage/export/ FROM (SELECT * FROM orders) FILE_FORMAT = (TYPE = PARQUET);

-- Internal stage from a laptop (SnowSQL / Snowflake CLI)
-- PUT file:///tmp/orders.csv @~/staged;

-- Snowpipe: continuous auto-ingest when new files land (triggered by S3/ADLS events)
CREATE PIPE orders_pipe AUTO_INGEST = TRUE AS COPY INTO orders FROM @my_s3_stage;
```

---

## 7. Streams, Tasks, Dynamic Tables (in-warehouse pipelines)
```sql
-- STREAM = CDC on a table (rows changed since the last consumption)
CREATE OR REPLACE STREAM orders_stream ON TABLE orders;
SELECT *, METADATA$ACTION, METADATA$ISUPDATE FROM orders_stream;

-- TASK = a scheduled SQL statement (cron or interval; can be chained into DAGs)
CREATE OR REPLACE TASK merge_orders_task
  WAREHOUSE = etl_wh
  SCHEDULE = 'USING CRON 0 * * * * UTC'
WHEN SYSTEM$STREAM_HAS_DATA('orders_stream')
AS
  MERGE INTO orders_clean t USING orders_stream s ON t.order_id = s.order_id
  WHEN MATCHED THEN UPDATE SET t.status = s.status
  WHEN NOT MATCHED THEN INSERT (order_id, status) VALUES (s.order_id, s.status);
ALTER TASK merge_orders_task RESUME;          -- tasks are created suspended

-- DYNAMIC TABLE = declare the result, and Snowflake keeps it refreshed within a target lag
CREATE OR REPLACE DYNAMIC TABLE customer_revenue
  TARGET_LAG = '15 minutes' WAREHOUSE = etl_wh
AS SELECT customer_id, SUM(amount) AS revenue FROM orders GROUP BY customer_id;
```

---

## 8. Performance
- **Query Profile** (UI): look at partitions scanned vs total (pruning), "bytes spilled to local/remote storage" (the warehouse is too small) and exploding joins.
- **Clustering keys** for very large tables (multi-TB) filtered on the same columns: `ALTER TABLE orders CLUSTER BY (order_date);` and check with `SELECT SYSTEM$CLUSTERING_INFORMATION('orders');`
- **Caches:** result cache (identical query within 24 h, free), warehouse local disk cache, metadata cache (`COUNT(*)`, `MIN/MAX` are often instant).
- Search Optimization Service for point lookups; materialized views for repeated aggregations.
```sql
SELECT query_id, query_text, total_elapsed_time/1000 AS secs, bytes_scanned, warehouse_name
FROM TABLE(INFORMATION_SCHEMA.QUERY_HISTORY()) ORDER BY start_time DESC LIMIT 20;
SELECT SYSTEM$CANCEL_QUERY('<query_id>');
```

---

## 9. Security (role-based access control)
```sql
USE ROLE securityadmin;
CREATE ROLE analyst;
GRANT USAGE ON WAREHOUSE bi_wh TO ROLE analyst;
GRANT USAGE ON DATABASE practice TO ROLE analyst;
GRANT USAGE ON SCHEMA practice.public TO ROLE analyst;
GRANT SELECT ON ALL TABLES IN SCHEMA practice.public TO ROLE analyst;
GRANT SELECT ON FUTURE TABLES IN SCHEMA practice.public TO ROLE analyst;
GRANT ROLE analyst TO USER ravi;
-- Masking policy (column-level security)
CREATE MASKING POLICY email_mask AS (val STRING) RETURNS STRING ->
  CASE WHEN CURRENT_ROLE() IN ('HR') THEN val ELSE '***MASKED***' END;
ALTER TABLE employees MODIFY COLUMN email SET MASKING POLICY email_mask;
```
System roles: ACCOUNTADMIN (top; use rarely) → SECURITYADMIN → USERADMIN; SYSADMIN (objects); PUBLIC.

---

## 10. Gotchas
| Gotcha | Detail |
|---|---|
| UPPERCASE identifiers | Quoted mixed-case names from Spark DataFrames (`"orderId"`) must always be quoted |
| PK/UNIQUE/FK not enforced | Duplicates load fine; dedupe in the pipeline |
| Warehouse left running | Costs money; set AUTO_SUSPEND |
| `COPY INTO` skips already-loaded files | `FORCE = TRUE` reloads (duplicates!) |
| `TIMESTAMP` alias | Maps to `TIMESTAMP_NTZ` by default (`TIMESTAMP_TYPE_MAPPING`) |
| `CONCAT` / `\|\|` with NULL | Returns NULL |
| VARIANT paths are case-sensitive | `v:User` ≠ `v:user` |

**Spark connector:** `df.write.format("snowflake").options(**sf_options).option("dbtable", "ORDERS").save()`.

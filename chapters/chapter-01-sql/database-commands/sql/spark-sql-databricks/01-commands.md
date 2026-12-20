# Spark SQL & Databricks Commands

> **What it is:** Spark SQL is the SQL engine of Apache Spark; **Databricks** adds Delta Lake, Unity Catalog, SQL warehouses and Photon on top. **This is your course's main platform**, so learn this file well. The Delta-specific commands are covered in more depth in the course (Phase 1–2) and in Chapter 6.
> Practice data: [sample-data/spark-databricks.sql](../../../sample-data/spark-databricks.sql)

---

## 1. Where to run Spark SQL
| Place | How |
|---|---|
| Databricks SQL editor | Runs on a **SQL warehouse** (serverless or pro) |
| Databricks notebook | A cell starting with `%sql`, or `spark.sql("…")` in Python |
| Local Spark | `spark-sql` CLI, or `pyspark` → `spark.sql()` |

```python
# Python ↔ SQL interop
df = spark.sql("SELECT * FROM practice.employees WHERE salary > 100000")
df.createOrReplaceTempView("high_earners")          # now queryable from SQL
spark.sql("SELECT COUNT(*) FROM high_earners").show()
display(df)                                          # Databricks rich table/chart output
```

---

## 2. Unity Catalog: the three-level namespace
```
metastore → CATALOG → SCHEMA (database) → TABLE / VIEW / VOLUME / FUNCTION / MODEL
            main        practice              employees
Full name:  main.practice.employees
```
```sql
SHOW CATALOGS;
USE CATALOG main;
CREATE SCHEMA IF NOT EXISTS practice COMMENT 'Chapter 1 practice';
USE SCHEMA practice;                 -- or USE practice;
SHOW SCHEMAS;
SHOW TABLES;                         -- SHOW TABLES IN main.practice
SHOW VIEWS;
SHOW FUNCTIONS LIKE 'date*';
SELECT current_catalog(), current_schema(), current_user();

DESCRIBE TABLE employees;            -- columns
DESCRIBE TABLE EXTENDED employees;   -- + location, provider, owner, properties
DESCRIBE DETAIL employees;           -- Delta: numFiles, sizeInBytes, partitionColumns
DESCRIBE HISTORY employees;          -- Delta: every write (version, operation, user)
SHOW CREATE TABLE employees;
SHOW TBLPROPERTIES employees;
SHOW PARTITIONS sales_partitioned;

-- information_schema works across the catalog
SELECT table_name, table_type FROM main.information_schema.tables WHERE table_schema = 'practice';
```

---

## 3. Creating tables
```sql
-- Managed Delta table (Unity Catalog manages the storage)
CREATE TABLE IF NOT EXISTS orders_demo (
  order_id    BIGINT GENERATED ALWAYS AS IDENTITY,
  customer_id INT NOT NULL,
  order_date  DATE,
  amount      DECIMAL(12,2),
  status      STRING,
  order_month STRING GENERATED ALWAYS AS (date_format(order_date, 'yyyy-MM'))   -- generated column
)
USING DELTA                               -- default on Databricks
CLUSTER BY (customer_id)                  -- liquid clustering (recommended over PARTITIONED BY)
COMMENT 'Demo orders'
TBLPROPERTIES ('delta.enableChangeDataFeed' = 'true');

-- External table (data stays at your own cloud path)
CREATE TABLE ext_orders (order_id INT, amount INT)
USING DELTA LOCATION 'abfss://container@account.dfs.core.windows.net/path/orders';

-- CTAS / replace
CREATE OR REPLACE TABLE high_earners AS SELECT * FROM employees WHERE salary > 100000;

-- Query files directly (no table needed)
SELECT * FROM parquet.`/Volumes/main/practice/raw/orders/`;
SELECT * FROM read_files('/Volumes/main/practice/raw/orders.csv', format => 'csv', header => true);
SELECT * FROM json.`/Volumes/main/practice/raw/events/*.json`;

-- Views
CREATE OR REPLACE VIEW v_delivered AS SELECT * FROM orders WHERE status = 'DELIVERED';
CREATE OR REPLACE TEMP VIEW tmp_x AS SELECT 1 AS a;            -- session only
CREATE MATERIALIZED VIEW mv_monthly AS SELECT …;               -- refreshed by Databricks pipelines

-- Clone
CREATE TABLE orders_dev SHALLOW CLONE orders;    -- copies metadata only (points to the same files)
CREATE TABLE orders_bak DEEP CLONE orders;       -- full copy
```
**Spark data types:** `TINYINT, SMALLINT, INT, BIGINT, FLOAT, DOUBLE, DECIMAL(p,s), STRING, BOOLEAN, DATE, TIMESTAMP, TIMESTAMP_NTZ, BINARY, ARRAY<T>, MAP<K,V>, STRUCT<…>, VARIANT` (semi-structured, on newer runtimes).

---

## 4. Spark SQL-specific syntax
```sql
-- QUALIFY: filter on window functions
SELECT * FROM employees
QUALIFY ROW_NUMBER() OVER (PARTITION BY dept_id ORDER BY salary DESC) = 1;

-- Semi / anti joins
SELECT * FROM customers c LEFT ANTI JOIN orders o ON c.customer_id = o.customer_id;   -- Farhan
SELECT * FROM customers c LEFT SEMI JOIN orders o ON c.customer_id = o.customer_id;

-- Null-safe equality
SELECT * FROM employees WHERE dept_id <=> NULL;

-- Conditional aggregates
SELECT COUNT_IF(status = 'DELIVERED') AS delivered, SUM(amount) FILTER (WHERE status <> 'CANCELLED') AS net
FROM orders;

-- Dates (Java-style format patterns: yyyy MM dd HH mm ss)
SELECT current_date(), current_timestamp(), date_add(current_date(), 7), add_months(current_date(), 1),
       datediff(DATE'2026-03-01', DATE'2026-01-01') AS days,       -- 59  (end, start)
       months_between(DATE'2026-03-15', DATE'2026-01-15') AS months, -- 2.0
       trunc(DATE'2026-03-15', 'MM') AS month_start,                -- 2026-03-01
       date_trunc('MONTH', TIMESTAMP'2026-03-15 10:00:00'),
       date_format(DATE'2026-03-15', 'yyyy-MM'), to_date('05/01/2026', 'dd/MM/yyyy'),
       last_day(DATE'2026-02-10'), dayofweek(DATE'2026-03-15'),
       from_utc_timestamp(current_timestamp(), 'Asia/Kolkata');

-- Safe cast (ANSI mode makes a bad CAST raise an error)
SELECT try_cast('12a' AS INT), try_divide(10, 0);

-- Arrays and maps (complex types: Phase 2 of the course covers these deeply)
SELECT explode(array(1, 2, 3)) AS n;
SELECT dept_id, collect_list(emp_name) AS names, collect_set(dept_id) FROM employees GROUP BY dept_id;
SELECT array_join(array_sort(collect_list(emp_name)), ', ') FROM employees;
SELECT explode(sequence(DATE'2026-03-01', DATE'2026-03-07', INTERVAL 1 DAY)) AS day;   -- date series
SELECT transform(array(1, 2, 3), x -> x * 10), filter(array(1, 2, 3), x -> x > 1);       -- higher-order functions

-- JSON from a string column
SELECT get_json_object('{"user":{"city":"Pune"}}', '$.user.city');
SELECT '{"user":{"city":"Pune"}}':user.city;                       -- Databricks JSON path syntax
SELECT from_json('{"a":1}', 'a INT').a;

-- PIVOT / UNPIVOT / STACK
SELECT * FROM (SELECT status, amount FROM orders) PIVOT (SUM(amount) FOR status IN ('DELIVERED', 'SHIPPED'));

-- Lateral column alias (reuse an alias in the same SELECT, Spark 3.4+)
SELECT salary * 12 AS annual, annual * 0.1 AS bonus FROM employees;

-- Parameters / variables (Databricks)
DECLARE VARIABLE min_sal INT DEFAULT 100000;
SELECT * FROM employees WHERE salary > min_sal;
```

---

## 5. Delta Lake DML & maintenance
```sql
-- DML (all ACID)
INSERT INTO orders SELECT * FROM staging_orders;
INSERT OVERWRITE orders SELECT * FROM staging_orders;                       -- replace all
INSERT INTO orders REPLACE WHERE order_date >= '2026-03-01' SELECT …;       -- replace a slice (idempotent reloads)
UPDATE orders SET status = 'DELIVERED' WHERE order_id = 7;
DELETE FROM orders WHERE status = 'CANCELLED';

-- MERGE (upsert / CDC)
MERGE INTO customers t
USING (SELECT * FROM customer_updates QUALIFY ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY updated_at DESC) = 1) s
ON t.customer_id = s.customer_id
WHEN MATCHED AND NOT (t.city <=> s.city) THEN UPDATE SET t.city = s.city
WHEN NOT MATCHED THEN INSERT (customer_id, city) VALUES (s.customer_id, s.city)
WHEN NOT MATCHED BY SOURCE THEN DELETE;      -- optional: remove rows missing from the source (full sync)

-- Time travel
SELECT * FROM orders VERSION AS OF 5;
SELECT * FROM orders TIMESTAMP AS OF '2026-03-01T00:00:00';
RESTORE TABLE orders TO VERSION AS OF 5;

-- Change Data Feed (row-level changes between versions)
SELECT * FROM table_changes('orders', 2, 5);         -- _change_type: insert / update_preimage / update_postimage / delete

-- Maintenance
OPTIMIZE orders;                                     -- compact small files
OPTIMIZE orders ZORDER BY (customer_id);             -- for non-liquid tables
ALTER TABLE orders CLUSTER BY (customer_id, order_date);   -- liquid clustering
VACUUM orders RETAIN 168 HOURS;                      -- delete unreferenced files older than 7 days (limits time travel!)
ANALYZE TABLE orders COMPUTE STATISTICS FOR ALL COLUMNS;

-- Schema evolution
ALTER TABLE orders ADD COLUMNS (channel STRING COMMENT 'web/app');
ALTER TABLE orders SET TBLPROPERTIES ('delta.columnMapping.mode' = 'name');   -- enables RENAME/DROP COLUMN
ALTER TABLE orders RENAME COLUMN channel TO sales_channel;
ALTER TABLE orders ALTER COLUMN amount COMMENT 'Order value in INR';

-- Constraints (NOT NULL and CHECK are enforced; PK/FK are informational)
ALTER TABLE orders ADD CONSTRAINT positive_amount CHECK (amount > 0);
ALTER TABLE orders ALTER COLUMN customer_id SET NOT NULL;

-- Recover
UNDROP TABLE main.practice.orders;                   -- Unity Catalog managed tables, within the retention window
```

### COPY INTO (idempotent file ingestion; Auto Loader is covered in the course)
```sql
COPY INTO raw_orders
FROM '/Volumes/main/practice/landing/orders/'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');               -- already-loaded files are skipped on rerun
```

---

## 6. Governance (Unity Catalog)
```sql
GRANT USE CATALOG ON CATALOG main TO `data-analysts`;
GRANT USE SCHEMA ON SCHEMA main.practice TO `data-analysts`;
GRANT SELECT ON TABLE main.practice.orders TO `data-analysts`;
GRANT MODIFY ON TABLE main.practice.orders TO `etl-service-principal`;
REVOKE SELECT ON TABLE main.practice.employees FROM `data-analysts`;
SHOW GRANTS ON TABLE main.practice.orders;
ALTER TABLE orders OWNER TO `data-engineers`;

-- Row filter & column mask
CREATE FUNCTION mask_email(email STRING) RETURN CASE WHEN is_account_group_member('hr') THEN email ELSE '***' END;
ALTER TABLE employees ALTER COLUMN email SET MASK mask_email;

-- Volumes (governed file storage)
CREATE VOLUME main.practice.raw;
LIST '/Volumes/main/practice/raw/';
```

---

## 7. Performance & debugging
```sql
EXPLAIN FORMATTED SELECT … ;                 -- physical plan: look for BroadcastHashJoin, Exchange (shuffle), PushedFilters
EXPLAIN COST SELECT … ;
CACHE TABLE orders;  UNCACHE TABLE orders;   -- Spark in-memory cache
SET spark.sql.shuffle.partitions = 200;      -- number of shuffle partitions
SET spark.sql.autoBroadcastJoinThreshold = 10485760;   -- 10 MB
SELECT /*+ BROADCAST(d) */ * FROM employees e JOIN departments d ON e.dept_id = d.dept_id;
SELECT /*+ REPARTITION(8) */ * FROM orders;
```
The Query Profile (SQL warehouse) and the Spark UI (clusters) show time per stage, skew and spill. Chapter 7 covers this in detail.

---

## 8. Gotchas
| Gotcha | Detail |
|---|---|
| Format patterns are Java-style | `yyyy-MM-dd HH:mm:ss`; `mm` = minutes, `MM` = month |
| `datediff(end, start)` | The opposite argument order from SQL Server/Snowflake |
| Arrays are 0-based | `split(s, ',')[0]` (`element_at` is 1-based) |
| NULLs sort first in ASC | Use `NULLS LAST` |
| ANSI mode | Newer Databricks runtimes default to ANSI: bad casts and divide-by-zero **raise errors** (use `try_cast`, `try_divide`) |
| A CTE used twice is computed twice | Cache it, or materialize it into a table |
| Window without PARTITION BY | Moves all data to one task (OOM risk) |
| `VACUUM` with a short retention | Breaks time travel and concurrent readers |
| Identity columns | Unique, but with gaps; not consecutive |
| PK/FK not enforced | Dedupe in the pipeline |

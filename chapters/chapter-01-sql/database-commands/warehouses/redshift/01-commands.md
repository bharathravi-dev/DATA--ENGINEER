# Amazon Redshift Commands

> **What it is:** AWS's data warehouse, an **MPP (massively parallel processing), columnar** database based on PostgreSQL 8. It comes as **provisioned clusters** (RA3 nodes) or **Redshift Serverless**. It's the main warehouse in the AWS track (alongside S3, EMR, Glue and Athena).
> Practice data: [sample-data/postgresql.sql](../../../sample-data/postgresql.sql) works on Redshift (drop the `CASCADE` on DROP TABLE if it errors, and `PRIMARY KEY` is informational).

---

## 1. Connecting & exploring
- **Query Editor v2** (AWS console), `psql`, DBeaver, the JDBC/ODBC drivers, or the **Redshift Data API** (`aws redshift-data execute-statement`)
```bash
psql -h my-cluster.xxxx.ap-south-1.redshift.amazonaws.com -p 5439 -U admin -d dev
```
```sql
SELECT current_database(), current_user, version();
SELECT * FROM pg_namespace;                                      -- schemas
SELECT schemaname, tablename FROM pg_tables WHERE schemaname = 'public';
SELECT * FROM svv_table_info ORDER BY size DESC;                 -- size (MB), rows, skew, sort key, dist style
SELECT * FROM svv_columns WHERE table_name = 'orders';
SHOW TABLES FROM SCHEMA dev.public;                              -- newer syntax
```

---

## 2. Distribution & sort keys ⭐ (the core Redshift interview topic)
Redshift spreads table rows across **slices** on the compute nodes. How rows are distributed decides whether joins need data movement over the network.

```sql
CREATE TABLE orders (
  order_id    BIGINT IDENTITY(1,1),
  customer_id INT,
  order_date  DATE,
  amount      DECIMAL(12,2),
  status      VARCHAR(20)
)
DISTSTYLE KEY
DISTKEY (customer_id)            -- rows with the same customer_id land on the same slice
SORTKEY (order_date);            -- stored sorted by date → zone maps skip blocks on date filters
```
| DISTSTYLE | How rows are placed | Use for |
|---|---|---|
| `KEY` | By the hash of the DISTKEY column | Large fact tables; pick the **most common join key** so joins are co-located |
| `ALL` | A full copy on every node | Small dimension tables (< a few million rows) |
| `EVEN` | Round-robin | Tables with no clear join key |
| `AUTO` (default) | Redshift chooses and adjusts | Start here |

| Sort key | Meaning |
|---|---|
| Compound `SORTKEY (a, b)` | Like a composite index: best when filters use the leading column |
| `INTERLEAVED SORTKEY (a, b)` | Equal weight to each column (rarely used now) |
| `SORTKEY AUTO` | Redshift chooses |

**Skew:** a bad DISTKEY (e.g. one with many NULLs, or a few dominant values) puts most rows on one slice, so that one slice does all the work. Check the `skew_rows` column in `svv_table_info`.

---

## 3. SQL specifics (PostgreSQL-like, with differences)
```sql
-- Supported: window functions, CTEs (incl. recursive), MERGE, QUALIFY, PIVOT/UNPIVOT, LISTAGG
SELECT dept_id, LISTAGG(emp_name, ', ') WITHIN GROUP (ORDER BY emp_name) FROM employees GROUP BY dept_id;
SELECT * FROM employees QUALIFY ROW_NUMBER() OVER (PARTITION BY dept_id ORDER BY salary DESC) = 1;

-- Dates
SELECT GETDATE(), SYSDATE, DATEADD(day, 7, '2026-03-01'::date), DATEDIFF(day, '2026-01-01', '2026-03-01'),
       DATE_TRUNC('month', '2026-03-15'::date), TO_CHAR(GETDATE(), 'YYYY-MM'), NVL(email, 'n/a')
FROM employees LIMIT 1;

-- MERGE (since 2023)
MERGE INTO customers USING staging_customers s ON customers.customer_id = s.customer_id
WHEN MATCHED THEN UPDATE SET city = s.city
WHEN NOT MATCHED THEN INSERT VALUES (s.customer_id, s.customer_name, s.city, s.signup_date);

-- Classic Redshift upsert pattern (still very common in older pipelines)
BEGIN;
DELETE FROM customers USING staging_customers s WHERE customers.customer_id = s.customer_id;
INSERT INTO customers SELECT * FROM staging_customers;
COMMIT;

-- Semi-structured: SUPER type + PartiQL
CREATE TABLE events (payload SUPER);
SELECT payload.user.city FROM events;
```
**Not supported or limited compared with PostgreSQL:** no indexes (sort keys and zone maps instead), PK/FK/UNIQUE are **informational**, limited data types, no `ON CONFLICT`, a single-row `INSERT … VALUES` is very slow (always load with COPY).

---

## 4. Loading & unloading
```sql
-- COPY: the fast, parallel way to load (split the input into multiple files, ideally a multiple of the slice count)
COPY orders
FROM 's3://my-bucket/orders/'
IAM_ROLE 'arn:aws:iam::123456789012:role/RedshiftS3Read'
FORMAT AS CSV IGNOREHEADER 1 DATEFORMAT 'auto' REGION 'ap-south-1';

COPY orders FROM 's3://my-bucket/orders_parquet/' IAM_ROLE '…' FORMAT AS PARQUET;

-- Check load errors
SELECT * FROM sys_load_error_detail ORDER BY start_time DESC LIMIT 10;   -- (older: stl_load_errors)

-- UNLOAD: export a query result to S3 (in parallel)
UNLOAD ('SELECT * FROM orders WHERE order_date >= ''2026-01-01''')
TO 's3://my-bucket/export/orders_'
IAM_ROLE '…' FORMAT AS PARQUET PARTITION BY (order_date);
```

---

## 5. Redshift Spectrum & the lakehouse
Query S3 data in place through the Glue Data Catalog:
```sql
CREATE EXTERNAL SCHEMA spectrum
FROM DATA CATALOG DATABASE 'lake_db'
IAM_ROLE 'arn:aws:iam::123456789012:role/RedshiftSpectrum'
CREATE EXTERNAL DATABASE IF NOT EXISTS;

SELECT s.order_id, c.customer_name
FROM spectrum.orders_raw s           -- Parquet files on S3
JOIN public.customers c ON c.customer_id = s.customer_id;   -- local Redshift table
```
Related: **Athena** (serverless Trino/Presto over S3 with the same Glue catalog), and zero-ETL integrations (Aurora → Redshift).

---

## 6. Maintenance & monitoring
```sql
VACUUM orders;                 -- re-sort rows and reclaim deleted space (Redshift also runs auto vacuum)
ANALYZE orders;                -- refresh statistics
EXPLAIN SELECT …;              -- look for DS_BCAST_INNER / DS_DIST_BOTH (data redistributed across nodes = expensive)
SELECT * FROM sys_query_history ORDER BY start_time DESC LIMIT 20;
SELECT pg_cancel_backend(pid);
```
**Workload management (WLM):** queues and concurrency scaling. **Materialized views** with `AUTO REFRESH YES`.

---

## 7. Gotchas
| Gotcha | Detail |
|---|---|
| Single-row INSERTs | Extremely slow; use COPY from S3 |
| Constraints not enforced | Duplicates possible, and the optimizer may *trust* a declared PK, giving wrong results if the data violates it |
| A bad DISTKEY → skew | One slice does all the work |
| Lots of DELETE/UPDATE | Unsorted regions and ghost rows; VACUUM needed |
| Integer division | `5/2 = 2` (PostgreSQL behaviour) |
| PostgreSQL 8 base | Many modern PostgreSQL functions are missing |

**Spark:** the Redshift connector (`format("io.github.spark_redshift_community.spark.redshift")`, or the AWS Glue / EMR connectors) unloads to S3 and reads in parallel. Avoid plain JDBC for big tables.

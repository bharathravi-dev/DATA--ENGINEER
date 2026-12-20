# Google BigQuery Commands (GoogleSQL)

> **What it is:** Google Cloud's **serverless** data warehouse: no clusters to manage. You pay per **bytes scanned** (on-demand) or for reserved **slots** (capacity). It's the main warehouse in GCP data engineering (with Dataproc, Composer and Dataflow in your course's GCP track).
> Practice data: [sample-data/bigquery.sql](../../../sample-data/bigquery.sql) (the BigQuery Sandbox is free)

---

## 1. Hierarchy & tools
```
PROJECT (billing) → DATASET (schema) → TABLE / VIEW / MATERIALIZED VIEW / ROUTINE / MODEL
my-project          practice           employees
Full name: `my-project.practice.employees`   (backticks are required when the name has a hyphen)
```
**Tools:** the BigQuery console, the `bq` CLI (part of the gcloud SDK), client libraries, Spark/Dataproc connectors.
```bash
bq ls                                        # datasets in the default project
bq ls practice                               # tables in a dataset
bq show --schema --format=prettyjson practice.employees
bq query --use_legacy_sql=false 'SELECT COUNT(*) FROM practice.employees'
bq query --use_legacy_sql=false --dry_run 'SELECT * FROM practice.orders'   # shows bytes to be scanned (cost) without running
bq mk --dataset --location=asia-south1 my-project:practice                  # create a dataset (Mumbai region)
bq rm -r -f practice                                                        # delete a dataset (careful)
bq load --source_format=CSV --skip_leading_rows=1 --autodetect practice.orders gs://bucket/orders.csv
bq extract --destination_format=PARQUET practice.orders 'gs://bucket/export/orders-*.parquet'
bq cp practice.orders practice.orders_backup
```
> Always use **Standard SQL** (`--use_legacy_sql=false`). Legacy SQL is obsolete.

---

## 2. Exploring with INFORMATION_SCHEMA
```sql
SELECT table_name, table_type, creation_time FROM practice.INFORMATION_SCHEMA.TABLES;
SELECT column_name, data_type, is_nullable FROM practice.INFORMATION_SCHEMA.COLUMNS WHERE table_name = 'employees';
SELECT ddl FROM practice.INFORMATION_SCHEMA.TABLES WHERE table_name = 'orders';
SELECT * FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY)
ORDER BY total_bytes_processed DESC LIMIT 10;       -- the most expensive queries today
```

---

## 3. Data types
`INT64`, `NUMERIC`, `BIGNUMERIC`, `FLOAT64`, `BOOL`, `STRING`, `BYTES`, `DATE`, `TIME`, `DATETIME` (no time zone), `TIMESTAMP` (an absolute instant, shown in UTC), `INTERVAL`, `JSON`, `GEOGRAPHY`, **`ARRAY<T>`**, **`STRUCT<…>`** (nested and repeated fields are first-class).

---

## 4. GoogleSQL specifics
```sql
-- Tables are referenced with the dataset (and project) prefix
SELECT emp_name, salary FROM practice.employees ORDER BY salary DESC LIMIT 3;

-- DDL
CREATE OR REPLACE TABLE practice.orders_part (
  order_id INT64, customer_id INT64, order_ts TIMESTAMP, amount NUMERIC, status STRING
)
PARTITION BY DATE(order_ts)                   -- partition by day (also by RANGE_BUCKET on integers, or ingestion time)
CLUSTER BY customer_id, status                -- sort within partitions (up to 4 columns)
OPTIONS (require_partition_filter = TRUE, partition_expiration_days = 365);

-- Dates: note the argument order DATE_ADD(date, INTERVAL n unit) and DATE_TRUNC(date, PART)
SELECT CURRENT_DATE(), DATE_ADD(DATE '2026-03-01', INTERVAL 7 DAY),
       DATE_DIFF(DATE '2026-03-01', DATE '2026-01-01', DAY) AS days,   -- 59
       DATE_TRUNC(DATE '2026-03-15', MONTH), LAST_DAY(DATE '2026-02-10'),
       FORMAT_DATE('%Y-%m', DATE '2026-03-15'), PARSE_DATE('%d/%m/%Y', '05/01/2026'),
       EXTRACT(DAYOFWEEK FROM DATE '2026-03-15'),
       DATETIME(CURRENT_TIMESTAMP(), 'Asia/Kolkata');

-- Safe functions: return NULL instead of erroring
SELECT SAFE_CAST('12a' AS INT64), SAFE_DIVIDE(10, 0), SAFE.PARSE_DATE('%Y-%m-%d', 'bad');

-- IF / IFNULL / COUNTIF / QUALIFY
SELECT IF(salary > 100000, 'High', 'Normal'), IFNULL(email, 'n/a') FROM practice.employees;
SELECT COUNTIF(status = 'DELIVERED') FROM practice.orders;
SELECT * FROM practice.employees WHERE TRUE
QUALIFY ROW_NUMBER() OVER (PARTITION BY dept_id ORDER BY salary DESC) = 1;

-- Set operations must say DISTINCT or ALL
SELECT city FROM practice.customers UNION DISTINCT SELECT location FROM practice.departments;
SELECT city FROM practice.customers EXCEPT DISTINCT SELECT location FROM practice.departments;

-- SELECT * EXCEPT / REPLACE (very handy)
SELECT * EXCEPT (email) FROM practice.employees;
SELECT * REPLACE (UPPER(emp_name) AS emp_name) FROM practice.employees;

-- ARRAYS & STRUCTS
SELECT dept_id, ARRAY_AGG(emp_name ORDER BY emp_name) AS team,
       ARRAY_AGG(STRUCT(emp_name, salary) ORDER BY salary DESC LIMIT 1)[OFFSET(0)].emp_name AS top_earner
FROM practice.employees GROUP BY dept_id;

SELECT d FROM UNNEST(GENERATE_DATE_ARRAY('2026-03-01', '2026-03-07')) AS d;   -- date series

-- Flatten a repeated field (like explode)
SELECT o.order_id, item
FROM practice.orders_nested o, UNNEST(o.items) AS item;        -- comma = CROSS JOIN UNNEST

-- JSON
SELECT JSON_VALUE('{"user":{"city":"Pune"}}', '$.user.city');

-- Approximate aggregates (cheap and fast)
SELECT APPROX_COUNT_DISTINCT(customer_id), APPROX_QUANTILES(amount, 4) FROM practice.orders;

-- PIVOT
SELECT * FROM (SELECT customer_id, status, amount FROM practice.orders)
PIVOT (SUM(amount) FOR status IN ('DELIVERED', 'SHIPPED', 'CANCELLED'));

-- Wildcard tables (sharded tables like events_20260301, events_20260302…)
SELECT * FROM `my-project.analytics.events_*` WHERE _TABLE_SUFFIX BETWEEN '20260301' AND '20260307';
```

### DML & MERGE
```sql
MERGE practice.customers t
USING (SELECT customer_id, city FROM practice.customer_updates
       QUALIFY ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY updated_at DESC) = 1) s
ON t.customer_id = s.customer_id
WHEN MATCHED AND t.city IS DISTINCT FROM s.city THEN UPDATE SET city = s.city
WHEN NOT MATCHED THEN INSERT (customer_id, city) VALUES (s.customer_id, s.city);

-- UPDATE and DELETE require a WHERE clause (use WHERE TRUE to affect every row)
DELETE FROM practice.orders WHERE TRUE;
TRUNCATE TABLE practice.orders;
```

### Scripting, time travel, snapshots
```sql
DECLARE min_sal INT64 DEFAULT 100000;
SELECT * FROM practice.employees WHERE salary > min_sal;

SELECT * FROM practice.orders FOR SYSTEM_TIME AS OF TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 HOUR);   -- up to 7 days
CREATE SNAPSHOT TABLE practice.orders_snap CLONE practice.orders;
CREATE TABLE practice.orders_dev CLONE practice.orders;
```

---

## 5. Loading & external data
```sql
-- SQL load from Cloud Storage
LOAD DATA INTO practice.orders FROM FILES (format = 'CSV', skip_leading_rows = 1, uris = ['gs://bucket/orders/*.csv']);

-- External table (query files in place; also BigLake / Iceberg tables)
CREATE OR REPLACE EXTERNAL TABLE practice.ext_orders
OPTIONS (format = 'PARQUET', uris = ['gs://bucket/orders/*.parquet']);

-- Export
EXPORT DATA OPTIONS (uri = 'gs://bucket/export/orders-*.parquet', format = 'PARQUET', overwrite = TRUE)
AS SELECT * FROM practice.orders;
```
Streaming inserts: the **Storage Write API** (used by Dataflow / Pub/Sub subscriptions). Spark: `df.write.format("bigquery").option("table", "practice.orders").save()`.

---

## 6. Cost control ⭐ (an interview favourite for GCP roles)
| Practice | Why |
|---|---|
| **Never `SELECT *`** | You pay for every column scanned. `LIMIT` does **not** reduce the bytes scanned! |
| Partition + `require_partition_filter` | Prevents accidental full-table scans |
| Cluster on common filter/join columns | Fewer bytes scanned |
| `--dry_run` / the console's bytes estimate | Know the cost before running |
| Materialized views / BI Engine | Repeated dashboard queries get cheaper |
| Table preview (free) instead of `SELECT * LIMIT 10` | Free |
| Custom quotas, `maximum_bytes_billed` | A hard cap per query |
| Partition expiration | Old data is deleted automatically |

---

## 7. Permissions (IAM)
- Roles: `roles/bigquery.dataViewer` (read), `dataEditor` (write), `jobUser` (run queries), `admin`
- Granted on a project, dataset or table (plus row-level and column-level security via policy tags)
```sql
GRANT `roles/bigquery.dataViewer` ON TABLE practice.orders TO "group:analysts@example.com";
CREATE ROW ACCESS POLICY india_only ON practice.orders GRANT TO ("group:india-team@example.com") FILTER USING (country = 'IN');
```

---

## 8. Gotchas
| Gotcha | Detail |
|---|---|
| `LIMIT` doesn't cut cost | Bytes scanned depend on the columns and partitions read |
| Bare `UNION` / `EXCEPT` error | Write `UNION ALL` / `UNION DISTINCT` |
| UPDATE/DELETE need WHERE | Use `WHERE TRUE` |
| `DATE_TRUNC(date, MONTH)` | The argument order is reversed compared with PostgreSQL / Snowflake |
| Arrays: `OFFSET` (0-based) vs `ORDINAL` (1-based) | `arr[OFFSET(0)]` = `arr[ORDINAL(1)]` |
| PK/FK `NOT ENFORCED` | Informational only |
| DML quotas & concurrency | Batch many small updates into a MERGE |
| Datasets are regional | You can't join tables across regions |

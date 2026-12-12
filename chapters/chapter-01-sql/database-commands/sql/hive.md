# Apache Hive Commands (HiveQL)

> **What it is:** a SQL layer on Hadoop that turns SQL into MapReduce/Tez/Spark jobs over files in HDFS or S3. It's covered in **Phase 1** of your course. Hive is largely legacy now, but two parts are still everywhere:
> 1. The **Hive Metastore** (table definitions), used by Spark, Presto/Trino, AWS Glue Catalog (Hive-compatible) and older Databricks workspaces (`hive_metastore` catalog).
> 2. The **partitioned folder layout** (`table/dt=2026-03-01/part-0000.parquet`), used by Spark, Athena and BigQuery external tables.

---

## 1. CLI
```bash
beeline -u jdbc:hive2://localhost:10000 -n user        # modern client (HiveServer2)
hive                                                   # old CLI (deprecated)
beeline -u … -f script.hql                             # run a file
```
```sql
SHOW DATABASES;
USE practice;
SHOW TABLES;
DESCRIBE employees;
DESCRIBE FORMATTED employees;        -- location, input format, SerDe, managed vs external, partitions
SHOW CREATE TABLE employees;
SHOW PARTITIONS sales;
SHOW FUNCTIONS;  DESCRIBE FUNCTION EXTENDED date_add;
SET hive.execution.engine;           -- mr / tez / spark
```

---

## 2. Tables: managed vs external
```sql
CREATE DATABASE IF NOT EXISTS practice LOCATION '/warehouse/practice.db';

-- MANAGED table: Hive owns the data. DROP TABLE deletes the data files too!
CREATE TABLE employees (
  emp_id INT, emp_name STRING, dept_id INT, salary INT, hire_date DATE
)
STORED AS PARQUET;

-- EXTERNAL table: Hive stores only metadata. DROP TABLE keeps the files.
CREATE EXTERNAL TABLE raw_orders (
  order_id INT, customer_id INT, amount INT, status STRING
)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/data/raw/orders/'
TBLPROPERTIES ('skip.header.line.count' = '1');
```
| | Managed (internal) | External |
|---|---|---|
| `DROP TABLE` | Deletes metadata **and data** | Deletes metadata only |
| Location | The Hive warehouse directory | Your path |
| Use for | Hive-owned intermediate tables | **Raw data shared with other tools** (the usual choice) |

**File formats:** `TEXTFILE`, `SEQUENCEFILE`, `AVRO`, **`ORC`** (Hive's best format; supports ACID), **`PARQUET`**.

---

## 3. Partitioning & bucketing
```sql
CREATE TABLE sales (order_id INT, customer_id INT, amount INT)
PARTITIONED BY (order_date STRING)          -- partition column is NOT in the column list
CLUSTERED BY (customer_id) INTO 8 BUCKETS   -- bucketing: hash into a fixed number of files
STORED AS ORC;

-- Static partition insert
INSERT INTO TABLE sales PARTITION (order_date = '2026-03-01')
SELECT order_id, customer_id, amount FROM staging WHERE order_date = '2026-03-01';

-- Dynamic partition insert (the partition value comes from the last SELECT column)
SET hive.exec.dynamic.partition = true;
SET hive.exec.dynamic.partition.mode = nonstrict;
INSERT OVERWRITE TABLE sales PARTITION (order_date)
SELECT order_id, customer_id, amount, order_date FROM staging;

-- Partitions added directly in storage need registering:
MSCK REPAIR TABLE sales;                                  -- scan folders, add the missing partitions
ALTER TABLE sales ADD PARTITION (order_date = '2026-03-02') LOCATION '/data/sales/order_date=2026-03-02';
ALTER TABLE sales DROP PARTITION (order_date = '2026-01-01');
```
| | Partitioning | Bucketing |
|---|---|---|
| Splits by | Column **value** → folders | **Hash** of a column → a fixed number of files |
| Good for | Filtering (pruning) on low-cardinality columns (date) | Joins/sampling on high-cardinality columns (customer_id) |
| Risk | Too many partitions → small files | The bucket count is fixed up front |

---

## 4. HiveQL specifics
```sql
-- Loading files
LOAD DATA INPATH '/landing/orders.csv' INTO TABLE raw_orders;          -- MOVES the file from HDFS
LOAD DATA LOCAL INPATH '/home/me/orders.csv' INTO TABLE raw_orders;    -- copies from the local disk
INSERT OVERWRITE TABLE t SELECT …;                                     -- replace
INSERT INTO TABLE t VALUES (1, 'a');                                   -- small inserts (Hive 0.14+)

-- Complex types
CREATE TABLE users (id INT, tags ARRAY<STRING>, props MAP<STRING,STRING>, addr STRUCT<city:STRING, pin:INT>);
SELECT id, tags[0], props['plan'], addr.city FROM users;

-- Explode arrays with LATERAL VIEW
SELECT u.id, t.tag FROM users u LATERAL VIEW explode(u.tags) t AS tag;
SELECT u.id, t.tag FROM users u LATERAL VIEW OUTER explode(u.tags) t AS tag;   -- keep empty arrays

-- Aggregation into collections
SELECT dept_id, collect_list(emp_name), collect_set(emp_name), concat_ws(',', collect_list(emp_name))
FROM employees GROUP BY dept_id;

-- Sorting variants (Hive-specific)
SELECT * FROM t ORDER BY a;          -- total order: all data goes through ONE reducer (slow)
SELECT * FROM t SORT BY a;           -- sorted within each reducer only
SELECT * FROM t DISTRIBUTE BY a;     -- rows with the same key go to the same reducer
SELECT * FROM t CLUSTER BY a;        -- DISTRIBUTE BY + SORT BY on the same column

-- Date functions
SELECT current_date, date_add('2026-03-01', 7), datediff('2026-03-01', '2026-01-01'),
       from_unixtime(unix_timestamp()), date_format('2026-03-15', 'yyyy-MM');

-- Window functions (0.11+), CTEs (0.13+); no recursive CTEs
SELECT emp_name, RANK() OVER (PARTITION BY dept_id ORDER BY salary DESC) FROM employees;
```

### ACID tables (Hive 3)
UPDATE, DELETE and MERGE need **transactional ORC tables**:
```sql
CREATE TABLE customers_acid (id INT, city STRING) STORED AS ORC TBLPROPERTIES ('transactional' = 'true');
UPDATE customers_acid SET city = 'Mysore' WHERE id = 1;
MERGE INTO customers_acid t USING updates s ON t.id = s.id
WHEN MATCHED THEN UPDATE SET city = s.city WHEN NOT MATCHED THEN INSERT VALUES (s.id, s.city);
```
These were hard to operate (compactions), which is one reason **Delta Lake / Iceberg replaced Hive tables**.

---

## 5. Performance settings (commonly asked)
```sql
SET hive.execution.engine = tez;                    -- much faster than MapReduce
SET hive.auto.convert.join = true;                  -- map-side join for small tables (like a Spark broadcast)
SET hive.vectorized.execution.enabled = true;       -- process batches of rows (ORC)
SET hive.cbo.enable = true;                         -- cost-based optimizer
ANALYZE TABLE sales PARTITION (order_date) COMPUTE STATISTICS;
SELECT /*+ MAPJOIN(d) */ * FROM employees e JOIN departments d ON e.dept_id = d.dept_id;
```

---

## 6. Hive → Spark / Databricks mapping
| Hive | Spark / Databricks |
|---|---|
| `LATERAL VIEW explode()` | Same, or `SELECT explode()` / `inline()` |
| `MSCK REPAIR TABLE` | Same (for non-Delta tables); Delta doesn't need it |
| `INSERT OVERWRITE … PARTITION` | Same; Delta: `REPLACE WHERE` |
| Managed/external tables | Unity Catalog managed/external tables |
| Hive Metastore | Unity Catalog (`hive_metastore` is the legacy catalog) |
| ORC ACID tables | Delta Lake tables |
| `DISTRIBUTE BY` / `CLUSTER BY` | `REPARTITION` hint / `df.repartition()`; `CLUSTER BY` in Delta now means liquid clustering |

## Gotchas
- `LOAD DATA INPATH` **moves** the source file (it disappears from the landing folder).
- Dropping a managed table deletes its data.
- `ORDER BY` on big data uses one reducer, so it's slow.
- New partition folders are invisible until `MSCK REPAIR` / `ADD PARTITION`.
- Schema-on-read: bad data shows up as NULLs, not errors.

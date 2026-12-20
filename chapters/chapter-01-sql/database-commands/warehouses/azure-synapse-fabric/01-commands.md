# Azure Synapse Analytics & Microsoft Fabric Warehouse Commands

> **What it is:** Microsoft's warehouse options in Azure, all speaking **T-SQL**. **Synapse dedicated SQL pool** is an **MPP, columnar** warehouse (formerly Azure SQL Data Warehouse) that you size in DWUs and can pause. **Synapse serverless SQL pool** queries files in ADLS in place. **Microsoft Fabric Warehouse** (and the Lakehouse **SQL analytics endpoint**) is the newer SaaS option: T-SQL over **Delta tables in OneLake**, with nothing to distribute or index. For base T-SQL syntax (TOP, DATEADD, MERGE, data types) see [sql/sqlserver/01-commands.md](../../sql/sqlserver/01-commands.md); this file covers only what's different. It's the warehouse layer of the course's Azure track.
> Practice data: [sample-data/sqlserver.sql](../../../sample-data/sqlserver.sql). **Dedicated pool:** drop the inline `PRIMARY KEY`s, replace `DROP … IF EXISTS` with `IF OBJECT_ID('dbo.t') IS NOT NULL DROP TABLE dbo.t;` per table, and split multi-row `INSERT … VALUES` into single-row INSERTs. **Fabric:** drop the inline `PRIMARY KEY`s, use one DROP per table, and change `DATETIME2` to `DATETIME2(6)`.

---

## 1. Which one is which?
| | Synapse dedicated | Synapse serverless | Fabric Warehouse | Fabric Lakehouse SQL endpoint |
|---|---|---|---|---|
| Data lives in | Its own columnar storage | Your files in ADLS | Delta in OneLake | Delta tables written by Spark |
| Compute & billing | Provisioned DWUs, per hour; pausable | Automatic, per TB scanned | Fabric capacity | Fabric capacity |
| INSERT/UPDATE/DELETE | ✅ | ❌ (views, external tables, CETAS only) | ✅ | ❌ read-only |

Microsoft steers new projects to **Fabric**; Synapse is still supported but gets little new feature work. You'll still meet many dedicated pools in existing projects.

---

## 2. Connecting & exploring
Tools: SSMS, VS Code mssql extension, `sqlcmd`, Synapse Studio, the Fabric portal; log in with **Microsoft Entra ID**. Endpoints: dedicated `myws.sql.azuresynapse.net`, serverless `myws-ondemand.sql.azuresynapse.net`, Fabric `<guid>.datawarehouse.fabric.microsoft.com`.
```bash
sqlcmd -S myws.sql.azuresynapse.net -d sqlpool1 -G        # -G = Entra ID authentication
```
```sql
SELECT name FROM sys.tables;
-- Dedicated pool: how each table is distributed
SELECT t.name, dp.distribution_policy_desc
FROM sys.tables t JOIN sys.pdw_table_distribution_properties dp ON dp.object_id = t.object_id;
DBCC PDW_SHOWSPACEUSED('dbo.orders');      -- rows per distribution (spot skew)
```

---

## 3. Dedicated pool: distributions ⭐ (the core Synapse interview topic)
Every table is split into **60 distributions** spread over the compute nodes. Joins and GROUP BYs are fast when matching rows sit in the same distribution; otherwise data is moved (**shuffle** or **broadcast**).
```sql
CREATE TABLE dbo.orders (
  order_id INT NOT NULL, customer_id INT, order_date DATE, amount DECIMAL(12,2), status VARCHAR(20)
)
WITH (
  DISTRIBUTION = HASH(customer_id),       -- same customer_id → same distribution
  CLUSTERED COLUMNSTORE INDEX,            -- the default index: columnar, compressed
  PARTITION (order_date RANGE RIGHT FOR VALUES ('2026-01-01', '2026-02-01', '2026-03-01'))
);
-- Small dimension:  WITH (DISTRIBUTION = REPLICATE, CLUSTERED INDEX (dept_id))
-- Staging table:    WITH (DISTRIBUTION = ROUND_ROBIN, HEAP)        -- fastest to load
```
| Distribution | Rows placed | Use for |
|---|---|---|
| `HASH(col)` | By hash of the column | Large facts; a column with many distinct values, few NULLs, used in joins / GROUP BY |
| `ROUND_ROBIN` (default) | Evenly, at random | Staging; no good join key |
| `REPLICATE` | Full copy on every compute node | Small dimensions (under ~2 GB compressed) |

- Don't hash on a date you filter by: a one-day query then runs on only a few distributions.
- **Skew** (one distribution much bigger) comes from a bad HASH key, e.g. lots of NULLs.
- A columnstore rowgroup wants ~1 million rows. With 60 distributions that's ~60 million rows per partition, so **don't over-partition**.
- PK/UNIQUE exist only as unenforced metadata (same in Fabric): `ALTER TABLE dbo.orders ADD CONSTRAINT pk_orders PRIMARY KEY NONCLUSTERED (order_id) NOT ENFORCED;`

---

## 4. The CTAS pattern ⭐
`CREATE TABLE AS SELECT` is the standard way to transform, redistribute or rebuild a table: fully parallel and minimally logged.
```sql
-- Upsert by rebuilding: staged rows + existing rows that weren't changed
CREATE TABLE dbo.customers_new
WITH (DISTRIBUTION = HASH(customer_id), CLUSTERED COLUMNSTORE INDEX)
AS
SELECT customer_id, customer_name, city, signup_date FROM stg.customers
UNION ALL
SELECT c.customer_id, c.customer_name, c.city, c.signup_date FROM dbo.customers c
WHERE NOT EXISTS (SELECT 1 FROM stg.customers s WHERE s.customer_id = c.customer_id);

-- Swap names
RENAME OBJECT dbo.customers     TO customers_old;
RENAME OBJECT dbo.customers_new TO customers;
DROP TABLE dbo.customers_old;
```
`MERGE` now also works in dedicated pools (with restrictions), but most existing pipelines use CTAS. Fabric supports CTAS without the `WITH (…)` options.

---

## 5. Loading: COPY INTO & PolyBase external tables
```sql
-- COPY INTO: the recommended loader (dedicated pool and Fabric Warehouse)
COPY INTO dbo.orders
FROM 'https://mystorage.blob.core.windows.net/raw/orders/*.parquet'
WITH (FILE_TYPE = 'PARQUET', CREDENTIAL = (IDENTITY = 'Managed Identity'));   -- Fabric: your Entra ID or a SAS
-- CSV: WITH (FILE_TYPE = 'CSV', FIRSTROW = 2, FIELDTERMINATOR = ',', …)

-- PolyBase external table (dedicated pool): read lake files, then CTAS them in
CREATE MASTER KEY ENCRYPTION BY PASSWORD = '<strong password>';            -- once per database
CREATE DATABASE SCOPED CREDENTIAL msi_cred WITH IDENTITY = 'Managed Service Identity';
CREATE EXTERNAL DATA SOURCE lake
WITH (TYPE = HADOOP, LOCATION = 'abfss://raw@mystorage.dfs.core.windows.net', CREDENTIAL = msi_cred);
CREATE EXTERNAL FILE FORMAT parquet_ff WITH (FORMAT_TYPE = PARQUET);
CREATE EXTERNAL TABLE ext.orders (order_id INT, customer_id INT, order_date DATE, amount DECIMAL(12,2), status VARCHAR(20))
WITH (LOCATION = '/orders/', DATA_SOURCE = lake, FILE_FORMAT = parquet_ff);
CREATE TABLE dbo.orders_loaded WITH (DISTRIBUTION = HASH(customer_id)) AS SELECT * FROM ext.orders;

-- CETAS: write a query result to the lake (files + external table)
CREATE EXTERNAL TABLE ext.orders_2026
WITH (LOCATION = '/export/orders_2026/', DATA_SOURCE = lake, FILE_FORMAT = parquet_ff)
AS SELECT * FROM dbo.orders WHERE order_date >= '2026-01-01';
```
**Spark:** Databricks writes to dedicated pools with `format("com.databricks.spark.sqldw")`, which stages files in ADLS and loads them with COPY/PolyBase. Avoid plain JDBC for big writes.

---

## 6. Workload management & monitoring (dedicated pool)
```sql
CREATE WORKLOAD GROUP wg_etl
WITH (MIN_PERCENTAGE_RESOURCE = 30, CAP_PERCENTAGE_RESOURCE = 60, REQUEST_MIN_RESOURCE_GRANT_PERCENT = 5);
CREATE WORKLOAD CLASSIFIER wc_etl WITH (WORKLOAD_GROUP = 'wg_etl', MEMBERNAME = 'etl_user', IMPORTANCE = HIGH);
-- Older style: resource classes, e.g. EXEC sp_addrolemember 'largerc', 'etl_user';

SELECT COUNT(*) FROM dbo.orders OPTION (LABEL = 'daily_orders_check');   -- label queries to find them later

-- Running requests ⭐
SELECT request_id, session_id, status, submit_time, total_elapsed_time, [label], command
FROM sys.dm_pdw_exec_requests
WHERE status NOT IN ('Completed', 'Failed', 'Cancelled') ORDER BY submit_time DESC;

-- Steps of one query: ShuffleMoveOperation / BroadcastMoveOperation = data movement
SELECT step_index, operation_type, status, total_elapsed_time, row_count
FROM sys.dm_pdw_request_steps WHERE request_id = 'QID12345' ORDER BY step_index;

KILL 'SID678';                         -- session_id from sys.dm_pdw_exec_sessions
UPDATE STATISTICS dbo.orders;          -- after big loads
ALTER INDEX ALL ON dbo.orders REBUILD; -- recompress columnstore rowgroups
```
Pause/resume to save money: `az synapse sql pool pause --name sqlpool1 --workspace-name myws --resource-group rg` (and `resume`).

---

## 7. Serverless SQL pool: OPENROWSET over ADLS ⭐
```sql
-- Parquet (schema inferred)
SELECT TOP 10 *
FROM OPENROWSET(BULK 'https://mystorage.dfs.core.windows.net/raw/orders/*.parquet', FORMAT = 'PARQUET') AS r;

-- A Delta table written by Databricks: point at the table folder
SELECT status, COUNT(*) AS orders
FROM OPENROWSET(BULK 'https://mystorage.dfs.core.windows.net/lake/silver/orders/', FORMAT = 'DELTA') AS r
GROUP BY status;

-- Partition pruning on folders: filepath(1) = the value matched by the first *
SELECT COUNT(*)
FROM OPENROWSET(BULK 'https://mystorage.dfs.core.windows.net/raw/orders/year=*/*.parquet', FORMAT = 'PARQUET') AS r
WHERE r.filepath(1) = '2026';
```
- Create a database (`CREATE DATABASE lakedb COLLATE Latin1_General_100_BIN2_UTF8;`) to hold **views** over OPENROWSET for BI tools. The UTF-8 collation avoids string conversion warnings on Parquet and lets filters push down.
- Cost = bytes read: Parquet/Delta with partition folders is far cheaper than CSV.

---

## 8. Fabric Warehouse & the Lakehouse SQL endpoint
- **Fabric Warehouse:** read-write T-SQL (DDL, DML, multi-statement transactions, CTAS, COPY INTO). Tables are **Delta Parquet in OneLake**, so Spark can read them too. No distributions, indexes or DWUs.
- **Lakehouse SQL analytics endpoint:** created for every Lakehouse; **read-only** T-SQL over Spark-written Delta tables. You can add views, functions and permissions.
```sql
-- Cross-database query in one workspace (three-part names)
SELECT o.order_id, c.customer_name
FROM SalesWarehouse.dbo.orders o JOIN BronzeLakehouse.dbo.customers c ON c.customer_id = o.customer_id;

CREATE TABLE dbo.orders_dev AS CLONE OF dbo.orders;                                 -- zero-copy clone
SELECT * FROM dbo.orders OPTION (FOR TIMESTAMP AS OF '2026-03-01T10:00:00.000');    -- time travel (UTC)
```
**Not supported or limited** (high level; check the Fabric "T-SQL surface area" docs, the list shrinks often):
- No `CREATE INDEX`, triggers, enforced constraints, or `WITH (DISTRIBUTION …)`
- Data types: `DATETIME2` precision max 6; types like `datetime` and `money` aren't available (use `datetime2(6)`, `decimal`)
- Lakehouse endpoint: no DML on tables; new Spark tables can take a short while to show up (metadata sync)

---

## 9. Interview questions
| Question | Short answer |
|---|---|
| HASH vs ROUND_ROBIN vs REPLICATE? | Big facts on a join key / staging / small dimensions |
| How do you find and fix skew? | `DBCC PDW_SHOWSPACEUSED`; CTAS into a better HASH column |
| Why CTAS instead of UPDATE? | Parallel, minimally logged, can change distribution in one step |
| Dedicated vs serverless? | Provisioned MPP with its own storage vs pay-per-TB queries over lake files |
| Where does Databricks fit? | It builds Delta bronze/silver/gold; Synapse serverless or Fabric serves it to SQL and Power BI |

---

## 10. Gotchas
| Gotcha | Detail |
|---|---|
| PK/UNIQUE not enforced | Duplicates load fine, and the optimizer may trust the constraint → wrong results |
| Single-row INSERTs | Very slow in dedicated pools; use COPY INTO or CTAS |
| Dedicated-pool T-SQL gaps | No multi-row `VALUES`, no `DROP … IF EXISTS`, no recursive CTEs |
| Over-partitioning | Small columnstore rowgroups, poor compression |
| Paused pool | Compute billing stops, storage doesn't; queries fail until resumed |
| Fabric is case-sensitive by default | Default collation `Latin1_General_100_BIN2_UTF8`: `'a' = 'A'` is **false**, unlike SQL Server |
| Serverless over CSV | Reads every byte; use Parquet/Delta and filter on folder paths |

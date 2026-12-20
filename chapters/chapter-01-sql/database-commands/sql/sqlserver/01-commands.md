# SQL Server / Azure SQL Commands (T-SQL)

> **What it is:** Microsoft's relational database. Its dialect, **T-SQL**, is also used by **Azure SQL Database**, **Azure SQL Managed Instance**, **Azure Synapse dedicated pools** and **Microsoft Fabric warehouses**. It's a very common **source system in Azure data engineering projects** (ADF / Databricks read from it).
> Practice data: [sample-data/sqlserver.sql](../../../sample-data/sqlserver.sql)

---

## 1. Tools & connecting
- **SSMS** (SQL Server Management Studio, Windows), **Azure Data Studio** / VS Code mssql extension (Mac/Linux), `sqlcmd` CLI
```bash
sqlcmd -S localhost,1433 -U sa -d practice -i script.sql      # run a file (prompts for the password)
sqlcmd -S myserver.database.windows.net -d practice -G        # Azure SQL with Microsoft Entra ID auth
```
**`GO`** is a **batch separator** for the client tools (not a T-SQL statement). Some statements (`CREATE VIEW`, `CREATE PROCEDURE`) must be the first statement in a batch, so put `GO` before them.

```sql
SELECT name FROM sys.databases;                          -- list databases
USE practice;                                            -- switch (not supported in Azure SQL Database: connect directly)
SELECT name FROM sys.schemas;                            -- schemas (dbo is the default)
SELECT TABLE_SCHEMA, TABLE_NAME FROM INFORMATION_SCHEMA.TABLES;
EXEC sp_help 'employees';                                -- describe a table
EXEC sp_columns 'employees';
EXEC sp_helpindex 'orders';
SELECT @@VERSION;
```
**Hierarchy:** server → database → schema (`dbo`) → table, so a full name is `practice.dbo.employees`.

---

## 2. Data types
| Type | Notes |
|---|---|
| `INT`, `BIGINT`, `SMALLINT`, `TINYINT` (0–255) | — |
| `DECIMAL(p,s)` / `NUMERIC`, `MONEY` | Prefer DECIMAL |
| `VARCHAR(n)`, **`NVARCHAR(n)`** | N = Unicode (needed for Hindi/Tamil text, etc.); `VARCHAR(MAX)` for long text |
| `BIT` | Boolean (0/1) |
| `DATE`, `TIME`, **`DATETIME2`**, `DATETIMEOFFSET` | Use DATETIME2 (more precise than the old DATETIME) |
| ⚠️ `TIMESTAMP` / `ROWVERSION` | **Not a date!** An auto-incrementing binary row version (useful for incremental extraction) |
| `UNIQUEIDENTIFIER` | GUID: `NEWID()` |
| `IDENTITY(1,1)` | Auto ID |
| Unicode literals | `N'text'` |

---

## 3. T-SQL-specific syntax

```sql
-- TOP instead of LIMIT
SELECT TOP 3 emp_name, salary FROM employees ORDER BY salary DESC;
SELECT TOP 2 WITH TIES emp_name, salary FROM employees ORDER BY salary DESC;   -- includes ties
SELECT TOP 10 PERCENT * FROM orders;

-- Pagination (ORDER BY required)
SELECT * FROM orders ORDER BY order_id OFFSET 3 ROWS FETCH NEXT 3 ROWS ONLY;

-- String functions
SELECT emp_name + ' (' + CAST(emp_id AS VARCHAR(10)) + ')',   -- + concatenation (NULL if any part is NULL)
       CONCAT(emp_name, '-', emp_id),                        -- NULL-safe
       LEN(emp_name), CHARINDEX('@', email), LEFT(email, 3),
       ISNULL(email, 'n/a'), IIF(salary > 100000, 'High', 'Normal')
FROM employees;

-- Dates
SELECT GETDATE(), SYSDATETIME(), GETUTCDATE(),
       CAST(GETDATE() AS DATE)                        AS today,
       DATEADD(day, 7, '2026-03-01')                  AS plus7,
       DATEDIFF(day, '2026-01-01', '2026-03-01')      AS days_between,   -- 59
       DATEPART(month, '2026-03-15')                  AS mon,
       DATENAME(weekday, '2026-03-15')                AS day_name,
       EOMONTH('2026-02-10')                          AS month_end,       -- 2026-02-28
       FORMAT(CAST('2026-03-15' AS DATE), 'yyyy-MM')  AS ym,
       CONVERT(VARCHAR(10), GETDATE(), 23)            AS iso_date;        -- style 23 = yyyy-mm-dd

-- Safe conversion
SELECT TRY_CAST('12a' AS INT), TRY_CONVERT(DATE, '2026-13-01');   -- NULL, NULL

-- Variables and control flow
DECLARE @dept INT = 1;
SELECT * FROM employees WHERE dept_id = @dept;
IF EXISTS (SELECT 1 FROM orders WHERE status = 'CANCELLED')
    PRINT 'Has cancellations';

-- SELECT INTO = CTAS (creates a new table)
SELECT * INTO high_earners FROM employees WHERE salary > 100000;

-- Temp tables
SELECT * INTO #tmp_orders FROM orders WHERE status = 'DELIVERED';   -- # local, ## global
SELECT * FROM #tmp_orders;
DROP TABLE IF EXISTS #tmp_orders;

-- Table variables
DECLARE @ids TABLE (id INT);
INSERT INTO @ids VALUES (1), (2);

-- APPLY (lateral join): latest order per customer
SELECT c.customer_name, x.order_id, x.order_date
FROM customers c
OUTER APPLY (SELECT TOP 1 order_id, order_date FROM orders o
             WHERE o.customer_id = c.customer_id ORDER BY order_date DESC) x;

-- STRING_AGG / STRING_SPLIT
SELECT dept_id, STRING_AGG(emp_name, ', ') WITHIN GROUP (ORDER BY emp_name) FROM employees GROUP BY dept_id;
SELECT value FROM STRING_SPLIT('a,b,c', ',');

-- Delete duplicates through a CTE (a T-SQL specialty)
WITH d AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY customer_id, city, updated_at ORDER BY (SELECT NULL)) AS rn
  FROM customer_updates
)
DELETE FROM d WHERE rn > 1;

-- OUTPUT clause (like PostgreSQL RETURNING)
UPDATE products SET price = price * 1.1 OUTPUT inserted.product_name, deleted.price AS old_price, inserted.price
WHERE category = 'Furniture';
```

### MERGE in T-SQL (must end with a semicolon!)
```sql
MERGE customers AS tgt
USING (SELECT customer_id, city FROM (
         SELECT customer_id, city,
                ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY updated_at DESC) AS rn
         FROM customer_updates) x WHERE rn = 1) AS src
ON tgt.customer_id = src.customer_id
WHEN MATCHED AND tgt.city <> src.city THEN UPDATE SET city = src.city
WHEN NOT MATCHED BY TARGET THEN INSERT (customer_id, city) VALUES (src.customer_id, src.city)
OUTPUT $action, inserted.customer_id;      -- shows INSERT/UPDATE per row
```

---

## 4. Stored procedures (common in legacy ETL)
```sql
CREATE OR ALTER PROCEDURE dbo.usp_load_dept_summary
    @min_salary INT = 0
AS
BEGIN
    SET NOCOUNT ON;
    BEGIN TRY
        BEGIN TRANSACTION;
        TRUNCATE TABLE dbo.dept_summary;
        INSERT INTO dbo.dept_summary (dept_id, headcount, total_salary)
        SELECT dept_id, COUNT(*), SUM(salary) FROM dbo.employees
        WHERE salary >= @min_salary GROUP BY dept_id;
        COMMIT;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK;
        THROW;          -- re-raise the error
    END CATCH
END;
GO
EXEC dbo.usp_load_dept_summary @min_salary = 50000;
```

---

## 5. Indexes & performance
```sql
CREATE CLUSTERED INDEX cix_orders_date ON orders (order_date);          -- one per table (the PK is clustered by default)
CREATE NONCLUSTERED INDEX ix_orders_customer ON orders (customer_id) INCLUDE (amount, status);
CREATE UNIQUE INDEX ux_emp_email ON employees (email) WHERE email IS NOT NULL;   -- filtered index (allows many NULLs)
CREATE NONCLUSTERED COLUMNSTORE INDEX ncci_orders ON orders (customer_id, amount);   -- analytics
DROP INDEX ix_orders_customer ON orders;

SET STATISTICS IO, TIME ON;          -- show logical reads and CPU time
-- SSMS: Ctrl+M = include the actual execution plan. Look for Index Seek (good) vs Scan, and Key Lookup
UPDATE STATISTICS orders;
ALTER INDEX ALL ON orders REBUILD;
```

---

## 6. Admin & monitoring
```sql
EXEC sp_who2;                                             -- sessions
SELECT session_id, status, command, blocking_session_id, wait_type, total_elapsed_time
FROM sys.dm_exec_requests WHERE session_id > 50;          -- running requests and blocking
KILL 57;                                                  -- kill a session

EXEC sp_spaceused 'orders';                               -- table size
SELECT TOP 10 qs.total_elapsed_time / qs.execution_count AS avg_time, st.text
FROM sys.dm_exec_query_stats qs CROSS APPLY sys.dm_exec_sql_text(qs.sql_handle) st
ORDER BY avg_time DESC;                                   -- slowest queries
```

---

## 7. Security
```sql
-- Server login + database user
CREATE LOGIN etl_login WITH PASSWORD = '********';
USE practice;
CREATE USER etl_user FOR LOGIN etl_login;
ALTER ROLE db_datareader ADD MEMBER etl_user;            -- built-in role: read all tables
GRANT SELECT ON SCHEMA::dbo TO etl_user;
GRANT EXECUTE ON dbo.usp_load_dept_summary TO etl_user;
DENY SELECT ON dbo.employees (salary) TO etl_user;       -- column-level deny
-- Azure SQL: CREATE USER [app-identity] FROM EXTERNAL PROVIDER;  (managed identity / Entra ID)
```

---

## 8. Import / export
```sql
BULK INSERT orders FROM 'C:\data\orders.csv'
WITH (FORMAT = 'CSV', FIRSTROW = 2, FIELDTERMINATOR = ',', ROWTERMINATOR = '\n');
-- Azure: BULK INSERT … FROM 'file.csv' WITH (DATA_SOURCE = 'MyAzureBlob', FORMAT = 'CSV');
-- Synapse / Fabric: COPY INTO dbo.orders FROM 'https://…/orders/*.parquet' WITH (FILE_TYPE = 'PARQUET');
```
```bash
bcp practice.dbo.orders out orders.csv -c -t, -S localhost -U sa      # export
bcp practice.dbo.orders in  orders.csv -c -t, -S localhost -U sa      # import
```

---

## 9. Incremental extraction & CDC (data engineering)
| Method | How |
|---|---|
| Watermark column | `WHERE modified_at > @last_watermark` (ADF's standard pattern) |
| `ROWVERSION` column | `WHERE rv > @last_rv` (a binary counter that changes on every update) |
| **Change Tracking** | `ALTER DATABASE practice SET CHANGE_TRACKING = ON;` then `CHANGETABLE(CHANGES dbo.orders, @last_version)`: which rows changed (keys only) |
| **Change Data Capture (CDC)** | `EXEC sys.sp_cdc_enable_db; EXEC sys.sp_cdc_enable_table @source_schema='dbo', @source_name='orders', @role_name=NULL;` then read `cdc.fn_cdc_get_all_changes_dbo_orders(…)`: full before/after rows. Used by Debezium and ADF. |
| Temporal tables | `SYSTEM_VERSIONING = ON` keeps full history: `SELECT * FROM t FOR SYSTEM_TIME AS OF '2026-03-01'` |

---

## 10. Gotchas
| Gotcha | Detail |
|---|---|
| `TIMESTAMP` ≠ date | Use DATETIME2 |
| Integer division & `AVG(int)` | Both return integers |
| `+` concatenation with NULL | Returns NULL; use CONCAT |
| `LEN` ignores trailing spaces | `DATALENGTH` for bytes |
| Case-insensitive by default | Depends on the collation (e.g. `SQL_Latin1_General_CP1_CI_AS`, CI = case-insensitive) |
| UNIQUE allows only one NULL | Use a filtered unique index |
| `WITH (NOLOCK)` | Dirty reads, and can skip or duplicate rows |
| Recursion limit | 100 by default → `OPTION (MAXRECURSION 0)` |
| `GO` inside scripts | Variables don't survive across batches |
| MERGE | Must end with `;`, and has known edge-case bugs; some teams use UPDATE + INSERT instead |

**Spark read:** `jdbc:sqlserver://host:1433;databaseName=practice;encrypt=true;trustServerCertificate=false`, driver `com.microsoft.sqlserver.jdbc.SQLServerDriver`.

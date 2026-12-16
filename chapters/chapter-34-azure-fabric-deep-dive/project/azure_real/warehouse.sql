-- Fabric Warehouse (T-SQL). NOT RUN here. Run in the warehouse's SQL editor.

-- 1) Load from ADLS / OneLake files (COPY INTO is the fast bulk path)
CREATE TABLE stg.orders (order_id BIGINT, customer_id INT, city VARCHAR(30), status VARCHAR(20),
                         amount DECIMAL(12,2), placed_at DATETIME2(6));
COPY INTO stg.orders
FROM 'https://<storageaccount>.dfs.core.windows.net/lakehouse/raw/orders_csv/*.csv'
WITH (FILE_TYPE = 'CSV', FIRSTROW = 2);

-- 2) CTAS into the model (Fabric Warehouse supports CREATE TABLE AS SELECT)
CREATE TABLE dw.fact_orders AS
SELECT o.order_id, CAST(DATEADD(MINUTE, 330, o.placed_at) AS DATE) AS order_date, o.city, o.customer_id,
       o.status, o.amount
FROM stg.orders AS o;

-- Cross-database query: read a Lakehouse table through its SQL analytics endpoint, no copy
SELECT TOP 10 * FROM foodrun_lh.dbo.gold_daily_city ORDER BY order_date DESC;

-- 3) Upsert late changes
MERGE dw.fact_orders AS t
USING stg.order_changes AS s ON t.order_id = s.order_id
WHEN MATCHED AND t.status <> s.status THEN UPDATE SET status = s.status
WHEN NOT MATCHED THEN INSERT (order_id, order_date, city, customer_id, status, amount)
                      VALUES (s.order_id, s.order_date, s.city, s.customer_id, s.status, s.amount);

-- 4) Time travel: the table as it was before a bad load
SELECT COUNT(*) FROM dw.fact_orders OPTION (FOR TIMESTAMP AS OF '2026-12-02T03:00:00');

-- 5) Security: row-level security, column-level security, dynamic data masking
CREATE SCHEMA sec;
GO
CREATE FUNCTION sec.fn_city(@city VARCHAR(30)) RETURNS TABLE WITH SCHEMABINDING AS
RETURN SELECT 1 AS ok FROM dbo.city_access a WHERE a.city = @city AND a.upn = USER_NAME();
GO
CREATE SECURITY POLICY sec.city_policy ADD FILTER PREDICATE sec.fn_city(city) ON dw.fact_orders WITH (STATE = ON);
GRANT SELECT ON dw.fact_orders (order_id, order_date, city, status, amount) TO [analysts@example.com];   -- no customer_id
ALTER TABLE dw.customers ALTER COLUMN phone ADD MASKED WITH (FUNCTION = 'partial(0,"XXXXXX",4)');

-- 6) What ran and how long (query insights)
SELECT TOP 20 start_time, total_elapsed_time_ms, row_count, command
FROM queryinsights.exec_requests_history ORDER BY total_elapsed_time_ms DESC;

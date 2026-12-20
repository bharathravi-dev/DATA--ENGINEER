# 06: Fabric Warehouse and T-SQL

> The Fabric **Warehouse** is a T-SQL warehouse that stores its tables as Delta in OneLake. You model star schemas, load with `COPY INTO` / CTAS, upsert with `MERGE`, and secure with row-level security and masking. The lab runs the same T-SQL on SQL Server 2022.

**Code:** [project/labs/lab_06_tsql_warehouse.py](project/labs/lab_06_tsql_warehouse.py) · **Output:** [results/lab_06_tsql_warehouse.txt](project/results/lab_06_tsql_warehouse.txt) (SQL Server 2022 container)

---

## 1. The lab
```
1) star schema: dim_date 7 rows, dim_city 4, fact_orders 1051
2) day 1 by city (rank, share, running total):
     2026-12-01 Bengaluru  ₹34,764.00  rank 1   27.5%  running ₹34,764.00
     2026-12-01 Hyderabad  ₹33,033.00  rank 2   26.1%  running ₹33,033.00
     ...
   running totals on the last day equal Python city totals: True
3) MERGE run 1: 4 rows updated
3) MERGE run 2: 0 rows updated
4-5) the same query as each user:
     dbo    Bengaluru 265, Chennai 255, Hyderabad 275, Pune 256      phone: 9800000399
     meera  Bengaluru 265, Chennai 255                               phone: XXXXXX0262
     arjun  Bengaluru 265, Chennai 255, Hyderabad 275, Pune 256      phone: 9800000399
```
Same query, three answers: RLS filtered Meera to her two cities, and masking hid the phone number from her but not from Arjun, who has `UNMASK`.

## 2. The T-SQL you need
```sql
-- window functions (Ch 1 L10)
SELECT d.date, c.city, SUM(f.amount) AS revenue,
       RANK() OVER (PARTITION BY d.date ORDER BY SUM(f.amount) DESC)                AS rnk,
       SUM(f.amount) * 1.0 / SUM(SUM(f.amount)) OVER (PARTITION BY d.date)        AS share,
       SUM(SUM(f.amount)) OVER (PARTITION BY c.city ORDER BY d.date ROWS UNBOUNDED PRECEDING) AS running
FROM dw.fact_orders f JOIN dw.dim_date d ON ... JOIN dw.dim_city c ON ...
GROUP BY d.date, c.city;

-- rerun-safe upsert
MERGE dw.fact_orders AS t
USING stg.changes AS s ON t.order_id = s.order_id
WHEN MATCHED AND t.status <> s.status THEN UPDATE SET status = s.status
WHEN NOT MATCHED BY TARGET THEN INSERT (...) VALUES (...);

-- row-level security
CREATE FUNCTION sec.fn_city_filter(@city_key INT) RETURNS TABLE WITH SCHEMABINDING AS
  RETURN SELECT 1 AS ok FROM dw.dim_city c JOIN dw.city_access a ON a.city = c.city
         WHERE c.city_key = @city_key AND a.user_name = USER_NAME();
CREATE SECURITY POLICY sec.city_policy ADD FILTER PREDICATE sec.fn_city_filter(city_key) ON dw.fact_orders WITH (STATE = ON);

-- dynamic data masking
ALTER TABLE dw.fact_orders ALTER COLUMN phone ADD MASKED WITH (FUNCTION = 'partial(0,"XXXXXX",4)');
GRANT UNMASK ON dw.fact_orders(phone) TO arjun;
```
In Fabric, `USER_NAME()` returns the Entra user principal name (`meera@foodrun.in`), so the mapping table stores UPNs. Masking is a display control, not encryption: a user who can run arbitrary queries can infer values with `WHERE phone LIKE '98%'`. Use column-level security (`GRANT SELECT` on specific columns) to really hide a column.

## 3. Loading the warehouse
| Method | Use |
|---|---|
| `COPY INTO dw.stage FROM 'https://.../*.parquet' WITH (FILE_TYPE='PARQUET')` | Fastest bulk load from ADLS/OneLake files |
| `CREATE TABLE AS SELECT` (CTAS) / `INSERT ... SELECT` | Transform inside the warehouse |
| Cross-database queries | `SELECT ... FROM lakehouse_name.dbo.silver_orders` reads a lakehouse table in the same workspace, no copy |
| `OPENROWSET(BULK ...)` | Query files ad hoc |
| Pipelines / Copy job / Dataflow Gen2 | Orchestrated loads |

Avoid singleton `INSERT ... VALUES` in loops: each statement creates new Parquet files and a new Delta version.

## 4. Fabric Warehouse vs SQL Server: what differs
From the Fabric T-SQL surface area page (checked December 2026):
- **Supported:** `MERGE` (GA), IDENTITY columns, session `#temp` tables, time travel (`OPTION (FOR TIMESTAMP AS OF '...')`), zero-copy table clones, warehouse snapshots, multi-table transactions (snapshot isolation).
- **Constraints are not enforced:** PRIMARY KEY, UNIQUE and FOREIGN KEY need `NOT ENFORCED`. Your pipeline must deduplicate; the optimiser only uses them as hints.
- **Not supported:** triggers, materialized views, recursive CTEs, synonyms, `SET TRANSACTION ISOLATION LEVEL`, `CREATE USER` (users come from Entra), FOR XML. `ALTER TABLE` is limited (add nullable columns, drop column).
- No indexes to tune: storage is columnar Delta; performance comes from statistics (automatic), file layout, and data clustering.

The lab uses `CREATE USER ... WITHOUT LOGIN` only because SQL Server needs local users; in Fabric you grant to Entra users and groups.

## 5. Optimising a warehouse (DP-700)
- Right data types (no `VARCHAR(8000)` keys; `DATE` not strings).
- Load in batches; compact with the automatic compaction Fabric runs in the background.
- Keep statistics fresh (automatic; `UPDATE STATISTICS` after big loads if plans look wrong).
- **Result set caching** for repeated dashboard queries; **data clustering** on common filter columns.
- Look at `queryinsights.exec_requests_history` and `queryinsights.long_running_queries` for slow queries.

## Check yourself
1. Why is a PRIMARY KEY in Fabric Warehouse not a guarantee, and what does your pipeline do about it?
2. Meera can't see Pune rows but sees masked phones. Can she still learn a customer's phone number?
3. When would you read a lakehouse table through a cross-database query instead of copying it into the warehouse?

---

**Next:** [07: Real-Time Intelligence with KQL](07-real-time-intelligence-kql.md)

# 11: Set Operations & Pivot / Unpivot

## What you'll learn
- UNION, UNION ALL, INTERSECT, EXCEPT / MINUS, and how they differ from joins
- The rules for combining queries
- Using set operations for data reconciliation
- PIVOT (rows → columns) and UNPIVOT (columns → rows) in every database
- Dynamic pivot (when you don't know the column values in advance)

---

## 1. Set operations

Set operations combine the **results of two queries vertically** (stacking rows), while joins combine **horizontally** (adding columns).

```
 JOIN (side by side)                 UNION (stacked)
 ┌────┬────┐   ┌────┬────┐          ┌────┬────┐
 │ id │ a  │ + │ id │ b  │          │ id │ a  │   query 1
 └────┴────┘   └────┴────┘          ├────┼────┤
      → │ id │ a │ b │              │ id │ a  │   query 2
                                     └────┴────┘
```

Example data:
```
customers.city:      Bangalore, Mumbai, Chennai, Hyderabad, Pune
departments.location: Bangalore, Mumbai, Chennai, Delhi
```

| Operation | Returns | Result for the cities above |
|---|---|---|
| `UNION` | Rows in either query, **duplicates removed** | Bangalore, Mumbai, Chennai, Hyderabad, Pune, Delhi (6) |
| `UNION ALL` | Rows in either query, **duplicates kept** | 9 rows |
| `INTERSECT` | Rows in **both** queries | Bangalore, Mumbai, Chennai |
| `EXCEPT` (Oracle: `MINUS`) | Rows in the first but **not** the second | Hyderabad, Pune |

```sql
SELECT city FROM customers
UNION
SELECT location FROM departments;

SELECT city FROM customers
INTERSECT
SELECT location FROM departments;

SELECT city FROM customers
EXCEPT
SELECT location FROM departments;
```

### Rules
1. Both queries must have the **same number of columns**.
2. Corresponding columns must have **compatible data types**.
3. Column **names come from the first query**.
4. `ORDER BY` goes **once, at the very end**, and applies to the combined result.
5. Set operations treat NULLs as equal (unlike `=`), so two NULL rows count as duplicates.

### UNION vs UNION ALL ⭐
| | UNION | UNION ALL |
|---|---|---|
| Duplicates | Removed | Kept |
| Speed | Slower (needs a sort or hash to dedupe) | **Faster** |
| Use when | You genuinely need unique rows | Combining partitions or sources that can't overlap, or when duplicates matter |

**Data engineering use:** combining monthly tables, or data from several sources:
```sql
SELECT 'web' AS source, order_id, amount FROM web_orders
UNION ALL
SELECT 'app' AS source, order_id, amount FROM app_orders;     -- UNION ALL: we want every row
```
> **Interview tip:** default to `UNION ALL` unless you need deduplication, and say why.

### Precedence
`INTERSECT` binds tighter than `UNION` / `EXCEPT` (in PostgreSQL, SQL Server, Oracle and others). Use parentheses when mixing them.

### ⭐ Reconciliation with EXCEPT
"Did all rows from the source reach the target?"
```sql
-- Rows in source but missing or changed in target
SELECT customer_id, city FROM source_customers
EXCEPT
SELECT customer_id, city FROM target_customers;

-- Both directions at once
(SELECT 'missing_in_target' AS issue, * FROM (SELECT * FROM src EXCEPT SELECT * FROM tgt) a)
UNION ALL
(SELECT 'extra_in_target'  AS issue, * FROM (SELECT * FROM tgt EXCEPT SELECT * FROM src) b);
```
Real-world use: validating a migration (Oracle → Databricks), testing a refactored pipeline, data quality checks.

### Across databases
| Operation | PostgreSQL | MySQL | SQL Server | Oracle | Spark / Databricks | Snowflake | BigQuery |
|---|---|---|---|---|---|---|---|
| UNION / UNION ALL | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | `UNION DISTINCT` / `UNION ALL` (bare `UNION` not allowed) |
| INTERSECT | ✅ | ✅ 8.0.31+ | ✅ | ✅ | ✅ | ✅ | `INTERSECT DISTINCT` |
| EXCEPT | ✅ | ✅ 8.0.31+ | ✅ | `MINUS` (21c+ also `EXCEPT`) | `EXCEPT` / `MINUS` | `EXCEPT` / `MINUS` | `EXCEPT DISTINCT` |
| INTERSECT ALL / EXCEPT ALL | ✅ | ✅ | ❌ | ✅ (21c+) | ✅ | ❌ | ❌ |
| Match by column name | ❌ | ❌ | ❌ | ❌ | DataFrame `unionByName()` | `UNION ALL BY NAME` | check current docs |

> ⚠️ **Position vs name:** SQL UNION matches columns **by position**, not by name. If query 2 has `(amount, order_id)` instead of `(order_id, amount)`, the values land in the wrong columns, silently if the types are compatible. In PySpark, prefer `unionByName()` over `union()`.

---

## 2. PIVOT: rows → columns

*"Show revenue per month, with one column per status."*

**Before (rows):**
| month | status | amount |
|---|---|---|
| 2026-01 | DELIVERED | 60800 |
| 2026-01 | DELIVERED | 800 |
| 2026-02 | DELIVERED | 12000 |
| 2026-02 | CANCELLED | 7000 |
| … | … | … |

**After (pivoted):**
| month | delivered | shipped | cancelled |
|---|---|---|---|
| 2026-01 | 61600 | 0 | 0 |
| 2026-02 | 31000 | 0 | 7000 |
| 2026-03 | 73600 | 7000 | 0 |

### Method 1: conditional aggregation (works in EVERY database) ✅
```sql
SELECT TO_CHAR(order_date, 'YYYY-MM') AS month,
       SUM(CASE WHEN status = 'DELIVERED' THEN amount ELSE 0 END) AS delivered,
       SUM(CASE WHEN status = 'SHIPPED'   THEN amount ELSE 0 END) AS shipped,
       SUM(CASE WHEN status = 'CANCELLED' THEN amount ELSE 0 END) AS cancelled
FROM orders
GROUP BY TO_CHAR(order_date, 'YYYY-MM')
ORDER BY month;
```
**How it works:** each CASE keeps the amount only for its status (0 otherwise), and SUM adds them up per month. **Learn this one first.** It's portable and interviewers accept it everywhere.

### Method 2: native PIVOT syntax
**SQL Server**
```sql
SELECT month, [DELIVERED], [SHIPPED], [CANCELLED]
FROM (
  SELECT FORMAT(order_date, 'yyyy-MM') AS month, status, amount FROM orders
) src
PIVOT (SUM(amount) FOR status IN ([DELIVERED], [SHIPPED], [CANCELLED])) p
ORDER BY month;
```
**Oracle**
```sql
SELECT * FROM (
  SELECT TO_CHAR(order_date, 'YYYY-MM') AS month, status, amount FROM orders
)
PIVOT (SUM(amount) FOR status IN ('DELIVERED' AS delivered, 'SHIPPED' AS shipped, 'CANCELLED' AS cancelled))
ORDER BY month;
```
**Spark SQL / Databricks**
```sql
SELECT * FROM (
  SELECT DATE_FORMAT(order_date, 'yyyy-MM') AS month, status, amount FROM orders
)
PIVOT (SUM(amount) FOR status IN ('DELIVERED' AS delivered, 'SHIPPED' AS shipped, 'CANCELLED' AS cancelled))
ORDER BY month;
```
**Snowflake**
```sql
SELECT * FROM (
  SELECT TO_CHAR(order_date, 'YYYY-MM') AS month, status, amount FROM orders
)
PIVOT (SUM(amount) FOR status IN ('DELIVERED', 'SHIPPED', 'CANCELLED')) AS p
ORDER BY month;
-- Snowflake also supports IN (ANY ORDER BY status) for a dynamic pivot
```
**BigQuery**
```sql
SELECT * FROM (
  SELECT FORMAT_DATE('%Y-%m', order_date) AS month, status, amount FROM practice.orders
)
PIVOT (SUM(amount) FOR status IN ('DELIVERED', 'SHIPPED', 'CANCELLED'));
```
**PostgreSQL:** no native PIVOT. Use conditional aggregation, or the `crosstab()` function from the `tablefunc` extension.
**MySQL:** no native PIVOT. Use conditional aggregation.

> Native PIVOT puts **NULL** (not 0) where there's no data. Wrap the columns in `COALESCE(col, 0)` if needed.

### PySpark pivot
```python
orders.withColumn("month", F.date_format("order_date", "yyyy-MM")) \
      .groupBy("month").pivot("status", ["DELIVERED", "SHIPPED", "CANCELLED"]).sum("amount")
```
> Always pass the list of values to `.pivot()` in Spark. Without it, Spark runs an extra job to find the distinct values.

---

## 3. UNPIVOT: columns → rows

The reverse: a wide table becomes a long (tall) table. This is common when ingesting Excel-style reports.

**Before:**
| month | delivered | shipped | cancelled |
|---|---|---|---|
| 2026-02 | 31000 | 0 | 7000 |

**After:**
| month | status | amount |
|---|---|---|
| 2026-02 | delivered | 31000 |
| 2026-02 | shipped | 0 |
| 2026-02 | cancelled | 7000 |

### Method 1: UNION ALL (works everywhere)
```sql
SELECT month, 'delivered' AS status, delivered AS amount FROM monthly_wide
UNION ALL
SELECT month, 'shipped',   shipped   FROM monthly_wide
UNION ALL
SELECT month, 'cancelled', cancelled FROM monthly_wide;
```
(It scans the table once per column, which is fine for small tables.)

### Method 2: native or lateral syntax
| Database | Syntax |
|---|---|
| SQL Server | `SELECT month, status, amount FROM monthly_wide UNPIVOT (amount FOR status IN (delivered, shipped, cancelled)) u;` |
| Oracle | `SELECT * FROM monthly_wide UNPIVOT (amount FOR status IN (delivered, shipped, cancelled));` |
| Spark / Databricks | `SELECT * FROM monthly_wide UNPIVOT (amount FOR status IN (delivered, shipped, cancelled));` or `STACK(3, 'delivered', delivered, 'shipped', shipped, 'cancelled', cancelled) AS (status, amount)` |
| Snowflake | `SELECT * FROM monthly_wide UNPIVOT (amount FOR status IN (delivered, shipped, cancelled));` |
| BigQuery | `SELECT * FROM monthly_wide UNPIVOT (amount FOR status IN (delivered, shipped, cancelled));` |
| PostgreSQL | `SELECT m.month, v.status, v.amount FROM monthly_wide m CROSS JOIN LATERAL (VALUES ('delivered', m.delivered), ('shipped', m.shipped), ('cancelled', m.cancelled)) AS v(status, amount);` |
| MySQL | UNION ALL |

> Native UNPIVOT **drops rows where the value is NULL** by default (`INCLUDE NULLS` keeps them in Oracle, Spark, Snowflake and BigQuery).

**PySpark:** `df.unpivot(ids=["month"], values=["delivered", "shipped", "cancelled"], variableColumnName="status", valueColumnName="amount")` (Spark 3.4+; also called `melt`).

---

## 4. Dynamic pivot (unknown column values)

SQL needs to know the output columns **before** running. If the statuses change over time, you have these options:
1. **Generate the SQL dynamically:** query the distinct values, build the SQL string, and execute it (`EXECUTE` in PostgreSQL, `sp_executesql` in SQL Server, `EXECUTE IMMEDIATE` in Oracle, Snowflake and Databricks).
2. **Snowflake:** `PIVOT (… FOR status IN (ANY))`.
3. **PySpark:** `.pivot("status")` without a list (Spark discovers the values).
4. Often the best answer: **keep the data long (unpivoted)** in the warehouse and let the BI tool (Power BI, Tableau) pivot it for display.

---

## Common mistakes
1. Using UNION when UNION ALL is correct, and paying for an unnecessary dedupe
2. Columns in a different order across UNION branches (matched by position!)
3. ORDER BY inside each UNION branch (not allowed without parentheses or a subquery)
4. Forgetting that native PIVOT gives NULL rather than 0
5. Writing `MINUS` in PostgreSQL or `EXCEPT` in old Oracle

## Interview questions
1. UNION vs UNION ALL: which is faster, and why?
2. UNION vs JOIN?
3. How do you find rows in table A that aren't in table B using a set operator?
4. How do you pivot rows to columns without the PIVOT keyword?
5. What happens if UNION queries have columns in a different order?
6. How would you validate that a migration copied all rows correctly?

## Try it yourself (answers in [17-solutions.md](17-solutions.md#11-set-operations-and-pivot))
1. Produce a single list of all people names: employees and customers, with a column saying which type each is.
2. Find cities that have customers but no department office.
3. Pivot: for each customer, show the count of orders per status as columns.
4. Pivot: show total units sold per product with one column per month (Jan, Feb, Mar).
5. Unpivot the result of exercise 3 back into rows.

**Next:** [12-ddl-dml-merge.md](12-ddl-dml-merge.md)

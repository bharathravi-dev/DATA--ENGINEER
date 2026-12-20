# 04: BigQuery SQL: Nested Data, QUALIFY and MERGE

> BigQuery prefers **wide, nested tables**: an order row that holds its items as `ARRAY<STRUCT>`, instead of a separate items table. It avoids a join on every query. You read nested data with `UNNEST`.

**Code:** [project/labs/lab_03_bigquery_sql.py](project/labs/lab_03_bigquery_sql.py) · **Output:** [results/lab_03_bigquery_sql.txt](project/results/lab_03_bigquery_sql.txt) · **Real:** [gcp_real/bigquery.sql](project/gcp_real/bigquery.sql)

The lab's SQL is BigQuery SQL. `common.bq()` translates it with sqlglot and runs it on DuckDB, so you see both dialects; each answer is checked against Python.

---

## 1. Types
| BigQuery | Holds | Notes |
|---|---|---|
| `INT64`, `FLOAT64`, `NUMERIC`, `BIGNUMERIC` | Numbers | Use NUMERIC for money |
| `STRING`, `BYTES` | Text, binary | |
| `DATE`, `DATETIME`, `TIMESTAMP` | Time | TIMESTAMP is an instant (UTC); DATETIME has no time zone |
| `STRUCT<a T, b U>` | A record | `o.customer.city` |
| `ARRAY<T>` | A list | No arrays of arrays (wrap in a STRUCT) |
| `JSON` | Semi-structured | `JSON_VALUE(j, '$.city')` |

## 2. UNNEST: one row per element
```sql
SELECT i.sku, SUM(i.qty) AS units, ROUND(SUM(i.qty * i.price), 2) AS revenue
FROM orders AS o, UNNEST(o.items) AS i          -- comma = CROSS JOIN with the order's own array
WHERE o.status = 'delivered'
GROUP BY i.sku ORDER BY revenue DESC
```
```
             sku  units  revenue
margherita pizza  613.0 183287.0
 chicken biryani  590.0 153400.0
```
DuckDB's translation: `FROM orders AS o CROSS JOIN UNNEST(o.items) AS _t0(i)`. Traps:
- An order with an **empty array disappears** from a comma/CROSS JOIN. Use `LEFT JOIN UNNEST(o.items) AS i` to keep it.
- Order-level columns repeat per item, so `SUM(o.delivery_fee)` after UNNEST counts each fee once per item. Aggregate order-level columns before unnesting.

## 3. Keep the nesting: correlated subqueries
```sql
SELECT order_id, ARRAY_LENGTH(items) AS n_items,
       (SELECT ROUND(SUM(i.qty * i.price), 2) FROM UNNEST(items) AS i) AS total
FROM orders
```
One row per order, no GROUP BY, no join. This is the usual way to compute per-row facts from an array.

## 4. QUALIFY and MERGE
```sql
-- latest status per order (dedupes the repeated 'delivered' event too)
SELECT order_id, status, changed_at FROM order_changes WHERE TRUE
QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY changed_at DESC) = 1
```
BigQuery needs a `WHERE`, `GROUP BY` or `HAVING` next to QUALIFY, hence `WHERE TRUE`.
```sql
MERGE order_status AS t
USING (... the query above ...) AS s
ON t.order_id = s.order_id
WHEN MATCHED AND s.changed_at > t.changed_at THEN UPDATE SET status = s.status, changed_at = s.changed_at
WHEN NOT MATCHED THEN INSERT (order_id, status, changed_at) VALUES (s.order_id, s.status, s.changed_at)
```
```
   run 1: rows 0 -> 3
   run 2: rows 3 -> 3
```
Dedupe the source first: BigQuery errors if one target row matches several source rows. In production, add a partition filter on the target (`AND t.order_date >= ...`) so MERGE doesn't scan the whole table.

## 5. Build nested output
```sql
SELECT city, ARRAY_AGG(STRUCT(sku, units) ORDER BY units DESC LIMIT 3) AS top_skus
FROM sku_units GROUP BY city
```
```
   Bengaluru  masala dosa (174), idli (167), paneer tikka (160)
   Hyderabad  paneer tikka (213), gulab jamun (198), margherita pizza (187)
```
DuckDB doesn't allow `LIMIT` inside `ARRAY_AGG`, so the lab does the top 3 with QUALIFY first. That's a real-world lesson too: dialects differ, and sqlglot tells you where.

## 6. BigQuery SQL worth knowing
| Function | Does |
|---|---|
| `SAFE_DIVIDE(a, b)`, `SAFE_CAST(x AS INT64)` | NULL instead of an error |
| `COUNTIF(cond)`, `IF(cond, a, b)`, `ANY_VALUE(x)` | Shorter aggregates |
| `DATE(ts, 'Asia/Kolkata')` | Business date in IST |
| `DATE_TRUNC(d, WEEK(MONDAY))`, `GENERATE_DATE_ARRAY` | Calendars |
| `APPROX_COUNT_DISTINCT`, `HLL_COUNT.*` | Fast distinct counts, mergeable sketches |
| `PIVOT`, `UNPIVOT` | Reshape |
| `table.*` wildcard with `_TABLE_SUFFIX` | Query sharded tables (prefer partitioning instead) |
| `FOR SYSTEM_TIME AS OF TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 HOUR)` | Time travel |
| `CREATE TEMP FUNCTION`, `DECLARE`, `BEGIN ... END` | UDFs and scripting |

## Check yourself
1. Why can a CROSS JOIN UNNEST lose orders, and how do you keep them?
2. Why must the MERGE source be deduplicated?
3. When is a nested `ARRAY<STRUCT>` better than a separate items table, and when isn't it?

---

**Next:** [05: BigQuery Performance and Cost](05-bigquery-performance-and-cost.md)

# 06: Aggregations, GROUP BY & HAVING

## What you'll learn
- Aggregate functions: COUNT, SUM, AVG, MIN, MAX, and the statistical and string ones
- GROUP BY: how grouping works internally
- HAVING vs WHERE
- Conditional aggregation (the most useful trick in reporting SQL)
- ROLLUP, CUBE and GROUPING SETS for subtotals
- String aggregation (STRING_AGG / GROUP_CONCAT / LISTAGG) in every database
- Approximate aggregates for big data

---

## 1. Aggregate functions

An **aggregate** function takes **many rows** and returns **one value**.

```sql
SELECT COUNT(*)                AS employees,       -- 9
       SUM(salary)             AS total_payroll,   -- 880000
       ROUND(AVG(salary), 2)   AS avg_salary,      -- 97777.78
       MIN(salary)             AS min_salary,      -- 65000
       MAX(salary)             AS max_salary,      -- 150000
       MIN(hire_date)          AS first_hire,      -- 2018-03-15  (works on dates)
       MAX(emp_name)           AS last_name_alpha  -- Suresh      (works on text, alphabetical)
FROM employees;
```

| Function | Notes |
|---|---|
| `COUNT(*)` | Counts rows, **including** NULLs |
| `COUNT(col)` | Counts non-NULL values |
| `COUNT(DISTINCT col)` | Counts unique non-NULL values |
| `SUM`, `AVG` | Numbers only; ignore NULLs |
| `MIN`, `MAX` | Numbers, dates, strings |
| `STDDEV`, `VARIANCE` | Statistics (names vary: `STDEV` in SQL Server) |
| `PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY x)` | Median (PostgreSQL, Oracle, SQL Server*, Snowflake) |
| `MEDIAN(x)` | Oracle, Snowflake, Databricks |

\* SQL Server supports it only as a window function: `PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY x) OVER ()`.

> ⚠️ **Integer AVG:** `AVG` of an INT column returns a decimal in PostgreSQL, but a **truncated integer** in SQL Server. Use `AVG(salary * 1.0)` or `AVG(CAST(salary AS DECIMAL(12,2)))` in SQL Server.

---

## 2. GROUP BY: one result row per group

**GROUP BY splits rows into groups, then applies the aggregate to each group.**

```sql
SELECT dept_id, COUNT(*) AS headcount, SUM(salary) AS payroll
FROM employees
GROUP BY dept_id
ORDER BY dept_id;
```

### What happens internally
```
Step 1: rows                         Step 2: grouped by dept_id         Step 3: aggregate each group
Asha    1 150000                     dept 1 → Asha, Ravi, Meena, Karthik   → 4 rows, 480000
Ravi    1 120000                     dept 2 → Priya, Arjun, Divya          → 3 rows, 255000
Meena   1 120000                     dept 3 → Suresh                       → 1 row,   65000
Karthik 1  90000                     NULL   → Lakshmi                      → 1 row,   80000
Priya   2 110000
...
```
**Expected output:**
| dept_id | headcount | payroll |
|---|---|---|
| 1 | 4 | 480000 |
| 2 | 3 | 255000 |
| 3 | 1 | 65000 |
| NULL | 1 | 80000 |

### The golden rule
**Every column in SELECT must either be in GROUP BY or be inside an aggregate.**
```sql
SELECT dept_id, emp_name, COUNT(*) FROM employees GROUP BY dept_id;   -- ❌ emp_name isn't grouped
SELECT dept_id, COUNT(*) FROM employees GROUP BY dept_id;             -- ✅
```

### Grouping by multiple columns
```sql
SELECT customer_id, status, COUNT(*) AS orders, SUM(amount) AS total
FROM orders
GROUP BY customer_id, status
ORDER BY customer_id, status;
```
| customer_id | status | orders | total |
|---|---|---|---|
| 1 | DELIVERED | 2 | 72800 |
| 1 | SHIPPED | 1 | 7000 |
| 2 | DELIVERED | 2 | 19800 |
| 3 | CANCELLED | 1 | 7000 |
| 3 | DELIVERED | 1 | 12800 |
| 4 | DELIVERED | 1 | 60800 |

### Grouping by an expression
```sql
-- Hires per year
SELECT EXTRACT(YEAR FROM hire_date) AS hire_year, COUNT(*) AS hires
FROM employees
GROUP BY EXTRACT(YEAR FROM hire_date)
ORDER BY hire_year;
```
> Some databases (PostgreSQL, MySQL, Spark, Snowflake, BigQuery) allow `GROUP BY hire_year` (the alias) or `GROUP BY 1` (the position). SQL Server and Oracle require the full expression.

---

## 3. HAVING: filter groups

| | WHERE | HAVING |
|---|---|---|
| Filters | Individual **rows** | **Groups** |
| Runs | Before GROUP BY | After GROUP BY |
| Can use aggregates? | ❌ No | ✅ Yes |

```sql
-- Departments with more than 2 employees, counting only those hired before 2022
SELECT dept_id, COUNT(*) AS headcount
FROM employees
WHERE hire_date < '2022-01-01'     -- row filter: removes Arjun (2022) and Lakshmi (2023)
GROUP BY dept_id
HAVING COUNT(*) > 2;               -- group filter
```
| dept_id | headcount |
|---|---|
| 1 | 4 |

(Sales has Priya and Divya left = 2, so it's filtered out by HAVING.)

---

## 4. ⭐ Conditional aggregation

**Idea:** put a `CASE` inside an aggregate to compute many metrics **in one pass** over the data.

```sql
SELECT COUNT(*)                                                  AS total_orders,
       SUM(CASE WHEN status = 'DELIVERED' THEN 1 ELSE 0 END)     AS delivered,
       SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END)     AS cancelled,
       SUM(CASE WHEN status <> 'CANCELLED' THEN amount ELSE 0 END) AS net_revenue,
       ROUND(100.0 * SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END) / COUNT(*), 1) AS cancel_pct
FROM orders;
```
| total_orders | delivered | cancelled | net_revenue | cancel_pct |
|---|---|---|---|---|
| 8 | 6 | 1 | 173200 | 12.5 |

**Per group:**
```sql
SELECT customer_id,
       COUNT(*) AS orders,
       SUM(CASE WHEN status = 'DELIVERED' THEN amount ELSE 0 END) AS delivered_amount,
       MAX(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END)      AS ever_cancelled
FROM orders
GROUP BY customer_id
ORDER BY customer_id;
```

### Shortcuts by database
| Database | Count where | Sum where |
|---|---|---|
| ANSI / all | `SUM(CASE WHEN c THEN 1 ELSE 0 END)` | `SUM(CASE WHEN c THEN x END)` |
| PostgreSQL, SQLite | `COUNT(*) FILTER (WHERE c)` | `SUM(x) FILTER (WHERE c)` |
| Spark / Databricks | `COUNT_IF(c)` or `COUNT(*) FILTER (WHERE c)` | `SUM(x) FILTER (WHERE c)` |
| Snowflake | `COUNT_IF(c)` | `SUM(IFF(c, x, 0))` |
| BigQuery | `COUNTIF(c)` | `SUM(IF(c, x, 0))` |
| MySQL | `SUM(c)` (booleans are 1/0) | `SUM(IF(c, x, 0))` |

This trick is also how you **pivot** rows into columns ([11-set-operations-and-pivot.md](11-set-operations-and-pivot.md)).

---

## 5. ROLLUP, CUBE, GROUPING SETS: subtotals

```sql
SELECT customer_id, status, SUM(amount) AS revenue
FROM orders
GROUP BY ROLLUP (customer_id, status)
ORDER BY customer_id, status;
```
| customer_id | status | revenue | |
|---|---|---|---|
| 1 | DELIVERED | 72800 | detail |
| 1 | SHIPPED | 7000 | detail |
| 1 | NULL | 79800 | ← subtotal for customer 1 |
| 2 | DELIVERED | 19800 | |
| 2 | NULL | 19800 | ← subtotal |
| 3 | CANCELLED | 7000 | |
| 3 | DELIVERED | 12800 | |
| 3 | NULL | 19800 | ← subtotal |
| 4 | DELIVERED | 60800 | |
| 4 | NULL | 60800 | ← subtotal |
| NULL | NULL | 180200 | ← grand total |

| Clause | Groupings produced |
|---|---|
| `ROLLUP(a, b)` | (a, b), (a), () — hierarchical subtotals |
| `CUBE(a, b)` | (a, b), (a), (b), () — every combination |
| `GROUPING SETS ((a), (b), ())` | Exactly the ones you list |

Use `GROUPING(col)` (returns 1 on subtotal rows) to tell a subtotal NULL apart from a real NULL:
```sql
SELECT CASE WHEN GROUPING(customer_id) = 1 THEN 'ALL' ELSE CAST(customer_id AS VARCHAR(10)) END AS customer,
       SUM(amount) AS revenue
FROM orders
GROUP BY ROLLUP (customer_id);
```
| Database | Syntax |
|---|---|
| PostgreSQL, SQL Server, Oracle, Snowflake, Spark, BigQuery, Redshift | `GROUP BY ROLLUP (a, b)` |
| MySQL, SQL Server (older form) | `GROUP BY a, b WITH ROLLUP` |

---

## 6. String aggregation: combine values into one string

*"List the employee names in each department as one comma-separated string."*

| Database | Syntax |
|---|---|
| PostgreSQL, SQL Server 2017+ | `STRING_AGG(emp_name, ', ' ORDER BY emp_name)` (SQL Server: `STRING_AGG(emp_name, ', ') WITHIN GROUP (ORDER BY emp_name)`) |
| MySQL | `GROUP_CONCAT(emp_name ORDER BY emp_name SEPARATOR ', ')` |
| Oracle, Snowflake, Redshift, Db2 | `LISTAGG(emp_name, ', ') WITHIN GROUP (ORDER BY emp_name)` |
| BigQuery | `STRING_AGG(emp_name, ', ' ORDER BY emp_name)` |
| Spark / Databricks | `ARRAY_JOIN(ARRAY_SORT(COLLECT_LIST(emp_name)), ', ')` or `STRING_AGG` / `LISTAGG` (newer runtimes) |
| Hive | `CONCAT_WS(', ', COLLECT_LIST(emp_name))` |

```sql
-- PostgreSQL
SELECT dept_id, STRING_AGG(emp_name, ', ' ORDER BY emp_name) AS team
FROM employees
WHERE dept_id IS NOT NULL
GROUP BY dept_id
ORDER BY dept_id;
```
| dept_id | team |
|---|---|
| 1 | Asha, Karthik, Meena, Ravi |
| 2 | Arjun, Divya, Priya |
| 3 | Suresh |

**Collecting into arrays** (useful in Spark and JSON outputs): `ARRAY_AGG(x)` (PostgreSQL, Snowflake, BigQuery), `COLLECT_LIST(x)` / `COLLECT_SET(x)` (Spark, Hive; SET removes duplicates).

---

## 7. Approximate aggregates (big data)

On billions of rows, an exact `COUNT(DISTINCT)` is slow (it needs a full shuffle). Approximations use the HyperLogLog algorithm, typically with about 1–2% error:

| Database | Function |
|---|---|
| Spark / Databricks | `APPROX_COUNT_DISTINCT(col)` |
| Snowflake | `APPROX_COUNT_DISTINCT(col)` / `HLL(col)` |
| BigQuery | `APPROX_COUNT_DISTINCT(col)` |
| SQL Server 2019+ | `APPROX_COUNT_DISTINCT(col)` |
| Oracle 12c+ | `APPROX_COUNT_DISTINCT(col)` |
| Redshift | `APPROXIMATE COUNT(DISTINCT col)` |
| Percentiles | `APPROX_PERCENTILE(col, 0.5)` (Spark, Snowflake), `APPROX_QUANTILES` (BigQuery) |

Use them for dashboards and monitoring, **not** for financial numbers.

---

## Common mistakes
1. Selecting a non-aggregated column that isn't in GROUP BY
2. Putting aggregate conditions in WHERE instead of HAVING
3. Putting row conditions in HAVING (slower)
4. Integer division in AVG/ratios (`100 * a / b` where both are INT gives an integer in PostgreSQL / SQL Server). Use `100.0`.
5. Confusing ROLLUP's subtotal NULLs with real NULLs (use `GROUPING()`)
6. `COUNT(*)` after a LEFT JOIN counts 1 for groups with no match. Use `COUNT(right_table.col)`.

## Interview questions
1. WHERE vs HAVING?
2. COUNT(*) vs COUNT(1) vs COUNT(col)? *(COUNT(*) and COUNT(1) are the same in modern databases; COUNT(col) skips NULLs.)*
3. What is conditional aggregation? Give an example.
4. ROLLUP vs CUBE?
5. How do you concatenate values from multiple rows into one string in MySQL, PostgreSQL and Oracle?
6. How would you count distinct users on 10 billion rows quickly?

## Try it yourself (answers in [17-solutions.md](17-solutions.md#06-aggregations-group-by))
1. Count orders per status.
2. Average salary per department, rounded, only for departments with an average above 80,000.
3. In one query: total customers, customers who signed up in 2026, customers from Bangalore.
4. Per product category: number of distinct orders and total units sold.
5. List each customer id with all its order ids as a comma-separated string.

**Next:** [07-string-date-functions.md](07-string-date-functions.md)

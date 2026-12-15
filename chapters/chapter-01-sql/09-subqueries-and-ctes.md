# 09: Subqueries & CTEs

## What you'll learn
- What a subquery is, and the 4 places it can appear
- Scalar, multi-row, correlated and derived-table subqueries
- IN vs EXISTS vs JOIN: when to use which
- ANY / ALL
- CTEs (`WITH`): writing complex queries in readable steps
- Recursive CTEs for hierarchies and series, with syntax for every database
- CTE vs subquery vs temp table vs view

---

## 1. What is a subquery?

A **subquery** (inner query) is a query inside another query. The inner query's result is used by the outer one.

**Analogy:** "Find employees who earn more than the average." You first need the average (the inner question), then you compare against it (the outer question).
```sql
SELECT emp_name, salary
FROM employees
WHERE salary > (SELECT AVG(salary) FROM employees);    -- inner query → 97777.78
```
| emp_name | salary |
|---|---|
| Asha | 150000 |
| Ravi | 120000 |
| Meena | 120000 |
| Priya | 110000 |

### Where subqueries can go
| Location | Returns | Example |
|---|---|---|
| `WHERE` / `HAVING` | a value or a list | `WHERE salary > (SELECT AVG…)` |
| `SELECT` list | one value per row | `(SELECT COUNT(*) FROM orders o WHERE o.customer_id = c.customer_id)` |
| `FROM` | a table (derived table) | `FROM (SELECT …) t` |
| `JOIN` | a table | `JOIN (SELECT …) t ON …` |

---

## 2. Types of subqueries

### 2.1 Scalar subquery: returns exactly one value (1 row × 1 column)
```sql
-- Each employee's salary vs the company max
SELECT emp_name, salary,
       (SELECT MAX(salary) FROM employees) - salary AS gap_to_max
FROM employees;
```
> ⚠️ If a scalar subquery returns **more than one row**, you get an error ("more than one row returned by a subquery used as an expression").

### 2.2 Multi-row subquery: returns a list (use with IN, ANY, ALL, EXISTS)
```sql
-- Employees in departments located in Bangalore or Mumbai
SELECT emp_name FROM employees
WHERE dept_id IN (SELECT dept_id FROM departments WHERE location IN ('Bangalore', 'Mumbai'));
```

### 2.3 Correlated subquery: references the outer query, and runs once per outer row
```sql
-- Employees earning more than THEIR OWN department's average
SELECT e.emp_name, e.dept_id, e.salary
FROM employees e
WHERE e.salary > (
  SELECT AVG(e2.salary)
  FROM employees e2
  WHERE e2.dept_id = e.dept_id        -- ← links to the outer row
);
```
**How it executes (conceptually):**
```
Outer row: Asha  (dept 1) → inner: AVG of dept 1 = 120000 → 150000 > 120000 ✅
Outer row: Ravi  (dept 1) → inner: 120000               → 120000 > 120000 ❌
Outer row: Priya (dept 2) → inner: AVG of dept 2 = 85000 → 110000 > 85000 ✅
...
```
| emp_name | dept_id | salary |
|---|---|---|
| Asha | 1 | 150000 |
| Priya | 2 | 110000 |

> **Performance:** a correlated subquery *logically* runs once per row. Good optimizers rewrite it as a join, but not always. On big data, rewrite it with a **window function**:
> ```sql
> SELECT emp_name, dept_id, salary FROM (
>   SELECT *, AVG(salary) OVER (PARTITION BY dept_id) AS dept_avg FROM employees
> ) t WHERE salary > dept_avg;
> ```

### 2.4 Derived table: a subquery in FROM
```sql
SELECT dept_id, avg_sal
FROM (
  SELECT dept_id, AVG(salary) AS avg_sal
  FROM employees
  GROUP BY dept_id
) AS dept_stats                        -- an alias is REQUIRED in PostgreSQL, MySQL and SQL Server
WHERE avg_sal > 80000;
```
> Oracle doesn't allow `AS` before a table alias: write `) dept_stats`.

### 2.5 Subquery in SELECT (per-row lookup)
```sql
SELECT c.customer_name,
       (SELECT COUNT(*) FROM orders o WHERE o.customer_id = c.customer_id) AS order_count
FROM customers c;
```
This works, but a `LEFT JOIN … GROUP BY` is usually faster for many columns.

---

## 3. IN vs EXISTS vs JOIN

| | `IN (subquery)` | `EXISTS (subquery)` | `JOIN` |
|---|---|---|---|
| Question it answers | Is the value in this list? | Does at least one matching row exist? | Combine columns from both |
| Duplicates in the output | No | No | **Yes**, if many matches |
| NULL safety | `NOT IN` breaks with NULLs | `NOT EXISTS` is safe | `LEFT JOIN … IS NULL` is safe |
| Stops early | — | Yes (at the first match) | — |
| Use when | Small, static lists | Checking existence, anti-joins | You need columns from both tables |

```sql
-- Same question three ways: "customers who placed a cancelled order"
SELECT customer_name FROM customers
WHERE customer_id IN (SELECT customer_id FROM orders WHERE status = 'CANCELLED');

SELECT customer_name FROM customers c
WHERE EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id AND o.status = 'CANCELLED');

SELECT DISTINCT c.customer_name FROM customers c
JOIN orders o ON o.customer_id = c.customer_id AND o.status = 'CANCELLED';
-- All return: Chetan
```
> `SELECT 1` inside EXISTS is a convention. EXISTS only checks whether a row exists, so the selected value doesn't matter.

---

## 4. ANY / ALL

```sql
-- Earn more than ANY (at least one) Sales employee → more than the minimum Sales salary (70000)
SELECT emp_name, salary FROM employees
WHERE salary > ANY (SELECT salary FROM employees WHERE dept_id = 2);

-- Earn more than ALL Sales employees → more than the maximum Sales salary (110000)
SELECT emp_name, salary FROM employees
WHERE salary > ALL (SELECT salary FROM employees WHERE dept_id = 2);
-- Asha, Ravi, Meena
```
| Expression | Equivalent |
|---|---|
| `> ANY (…)` | `> MIN(…)` |
| `> ALL (…)` | `> MAX(…)` |
| `= ANY (…)` | `IN (…)` |
| `<> ALL (…)` | `NOT IN (…)` (same NULL trap!) |

Supported in PostgreSQL, MySQL, SQL Server, Oracle and Snowflake. **Not in Spark SQL or BigQuery**, so use MIN/MAX instead. Rarely used in practice, but sometimes asked.

---

## 5. CTEs (Common Table Expressions)

A **CTE** is a **named temporary result** defined with `WITH`, which exists only for the duration of one query.

**Why use CTEs?** They turn a nested, hard-to-read query into **readable steps**, like functions in programming.

### Nested subqueries (hard to read)
```sql
SELECT * FROM (
  SELECT dept_id, avg_sal FROM (
    SELECT dept_id, AVG(salary) AS avg_sal FROM employees GROUP BY dept_id
  ) a WHERE avg_sal > 80000
) b JOIN departments d ON b.dept_id = d.dept_id;
```

### The same with CTEs (reads top to bottom)
```sql
WITH dept_avg AS (                       -- step 1: average per department
  SELECT dept_id, AVG(salary) AS avg_sal
  FROM employees
  GROUP BY dept_id
),
high_paying AS (                         -- step 2: keep the high-paying ones
  SELECT dept_id, avg_sal
  FROM dept_avg
  WHERE avg_sal > 80000
)
SELECT d.dept_name, ROUND(h.avg_sal) AS avg_salary    -- step 3: add names
FROM high_paying h
JOIN departments d ON h.dept_id = d.dept_id
ORDER BY avg_salary DESC;
```
| dept_name | avg_salary |
|---|---|
| Engineering | 120000 |
| Sales | 85000 |

**Rules:**
- Multiple CTEs are separated by commas, with **one** `WITH` at the start.
- A later CTE can reference earlier ones.
- A CTE can be referenced **multiple times** in the main query.
- The query must follow immediately after the CTEs.

### Real data engineering example: a mini pipeline in one query
```sql
WITH clean_orders AS (            -- 1. filter bad/cancelled data
  SELECT * FROM orders WHERE status <> 'CANCELLED'
),
customer_totals AS (              -- 2. aggregate
  SELECT customer_id, COUNT(*) AS orders, SUM(amount) AS revenue
  FROM clean_orders
  GROUP BY customer_id
),
ranked AS (                       -- 3. rank
  SELECT *, RANK() OVER (ORDER BY revenue DESC) AS revenue_rank
  FROM customer_totals
)
SELECT c.customer_name, r.orders, r.revenue, r.revenue_rank     -- 4. enrich
FROM ranked r
JOIN customers c ON c.customer_id = r.customer_id
ORDER BY r.revenue_rank;
```
| customer_name | orders | revenue | revenue_rank |
|---|---|---|---|
| Anil | 3 | 79800 | 1 |
| Deepa | 1 | 60800 | 2 |
| Bhavna | 2 | 19800 | 3 |
| Chetan | 1 | 12800 | 4 |

This "chain of CTEs" style is exactly how **dbt models** and **Databricks SQL transformations** are written in industry.

---

## 6. Recursive CTEs

A **recursive CTE** references **itself**, which lets you walk hierarchies (org charts, category trees, bill of materials) or generate series.

### Structure
```
WITH RECURSIVE cte AS (
    anchor query             ← runs once: the starting rows
  UNION ALL
    recursive query          ← joins to cte itself; repeats until it returns no new rows
)
SELECT * FROM cte;
```

### Example: walk the org chart from the CEO down
```sql
WITH RECURSIVE org AS (
  -- Anchor: the top of the tree (no manager)
  SELECT emp_id, emp_name, manager_id, 1 AS level,
         CAST(emp_name AS VARCHAR(500)) AS path
  FROM employees
  WHERE manager_id IS NULL

  UNION ALL

  -- Recursive step: people whose manager is in the previous level
  SELECT e.emp_id, e.emp_name, e.manager_id, o.level + 1,
         CAST(o.path || ' > ' || e.emp_name AS VARCHAR(500))
  FROM employees e
  JOIN org o ON e.manager_id = o.emp_id
)
SELECT level, emp_name, path
FROM org
ORDER BY path;
```
**Iterations:**
```
Iteration 1 (anchor):  Asha                                  level 1
Iteration 2:           Ravi, Meena, Priya, Suresh            level 2
Iteration 3:           Karthik, Arjun, Divya                 level 3
Iteration 4:           Lakshmi                               level 4
Iteration 5:           (no rows) → stop
```
| level | emp_name | path |
|---|---|---|
| 1 | Asha | Asha |
| 2 | Meena | Asha > Meena |
| 2 | Priya | Asha > Priya |
| 3 | Arjun | Asha > Priya > Arjun |
| 4 | Lakshmi | Asha > Priya > Arjun > Lakshmi |
| 3 | Divya | Asha > Priya > Divya |
| 2 | Ravi | Asha > Ravi |
| 3 | Karthik | Asha > Ravi > Karthik |
| 2 | Suresh | Asha > Suresh |

### Example: generate a date series (fill gaps in reports)
```sql
WITH RECURSIVE days AS (
  SELECT DATE '2026-03-01' AS d
  UNION ALL
  SELECT CAST(d + INTERVAL '1 day' AS DATE) FROM days WHERE d < DATE '2026-03-07'
)
SELECT d.d, COUNT(l.user_id) AS logins
FROM days d
LEFT JOIN logins l ON l.login_date = d.d
GROUP BY d.d
ORDER BY d.d;
```
| d | logins |
|---|---|
| 2026-03-01 | 2 |
| 2026-03-02 | 2 |
| 2026-03-03 | 3 |
| 2026-03-04 | 1 |
| 2026-03-05 | 2 |
| 2026-03-06 | 1 |
| 2026-03-07 | 0 |

> Simpler built-ins exist: PostgreSQL `GENERATE_SERIES('2026-03-01'::date, '2026-03-07', '1 day')`, Spark `EXPLODE(SEQUENCE(DATE'2026-03-01', DATE'2026-03-07'))`, BigQuery `UNNEST(GENERATE_DATE_ARRAY(...))`, Snowflake `GENERATOR(ROWCOUNT => 7)`.

### Recursive CTEs across databases
| Database | Syntax notes |
|---|---|
| PostgreSQL, MySQL 8+, SQLite, BigQuery, Redshift, Snowflake | `WITH RECURSIVE` |
| SQL Server | `WITH` (no RECURSIVE keyword); default limit of 100 levels → `OPTION (MAXRECURSION 1000)` |
| Oracle 11gR2+ | `WITH` (no keyword), and **column aliases are required**: `WITH org (emp_id, emp_name, …) AS (…)` |
| Oracle (legacy) | `START WITH manager_id IS NULL CONNECT BY PRIOR emp_id = manager_id` (`LEVEL` and `SYS_CONNECT_BY_PATH` available) |
| Snowflake | Also supports `CONNECT BY` |
| Spark / Databricks | Recursive CTEs are supported only in recent runtimes (check your version's docs). Otherwise use iterative DataFrame joins in a loop, or GraphFrames. |
| Hive | ❌ Not supported |

⚠️ **Infinite loops:** if the data has a cycle (A manages B, B manages A), the recursion never ends. Add a level limit (`WHERE o.level < 20`) as protection.

---

## 7. CTE vs subquery vs temp table vs view

| | CTE | Subquery | Temp table | View |
|---|---|---|---|---|
| Lifetime | One query | One query | Session | Permanent (until dropped) |
| Stored physically | Usually no (inlined)* | No | **Yes** | No (saved query) |
| Reusable within the query | ✅ Multiple references | ❌ | ✅ | ✅ |
| Reusable across queries | ❌ | ❌ | ✅ (same session) | ✅ (everyone) |
| Indexable | ❌ | ❌ | ✅ | ❌ (materialized views can be) |
| Recursion | ✅ | ❌ | ❌ | (with a recursive CTE inside) |
| Best for | Readability, step-by-step logic | Simple one-off filters | Large intermediate results reused many times | Shared business logic, security |

\* PostgreSQL ≤ 11 always materialized CTEs (an "optimization fence"); PostgreSQL 12+ inlines them unless you write `WITH x AS MATERIALIZED (…)`. In Spark, a CTE used twice is **computed twice** unless you cache a temp view. That matters for expensive steps.

---

## Common mistakes
1. A scalar subquery that returns multiple rows
2. `NOT IN (subquery)` with NULLs
3. Forgetting the derived-table alias (`FROM (SELECT …)` with no alias errors in PostgreSQL, MySQL and SQL Server)
4. A correlated subquery on big tables where a window function would be much faster
5. A recursive CTE without a termination condition or protection against cycles
6. Starting the second CTE with another `WITH` (use a comma)
7. Assuming a CTE runs only once in Spark when it's referenced twice

## Interview questions
1. What's the difference between a correlated and a non-correlated subquery?
2. IN vs EXISTS: which is faster, and why?
3. What is a CTE? How is it different from a temp table?
4. Write a recursive CTE to find all reports (direct and indirect) under a manager.
5. Can you use a CTE in an UPDATE or DELETE? *(Yes in PostgreSQL, SQL Server, Snowflake and Spark/Delta MERGE sources; the syntax varies.)*
6. How would you rewrite a correlated subquery for better performance?

## Try it yourself (answers in [17-solutions.md](17-solutions.md#09-subqueries-and-ctes))
1. Find the employee(s) with the highest salary in the company (using a subquery).
2. Find customers whose total spend is above the average customer spend (customers with orders only).
3. Using a CTE, find each department's highest salary and the name of the person earning it.
4. Using a recursive CTE, list everyone who reports (directly or indirectly) to Priya.
5. Find the products that appear in more orders than the average product does.

**Next:** [10-window-functions.md](10-window-functions.md)

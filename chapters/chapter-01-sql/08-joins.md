# 08: Joins

## What you'll learn
- Why joins exist, and how to think about them
- INNER, LEFT, RIGHT, FULL OUTER, CROSS and SELF joins with diagrams and outputs
- ON vs WHERE in outer joins (the most common bug)
- Anti-joins and semi-joins (find rows with or without a match)
- Joining 3+ tables, joining on multiple keys, non-equi joins
- The fan-out (duplicate rows) trap and how to detect it
- How databases physically execute joins (nested loop, hash, merge, broadcast)
- Join syntax differences across databases

---

## 1. Why joins?

Normalized databases split data across tables (see [01](01-introduction-to-databases.md#7-normalization-a-quick-preview)). To answer "Which department does Asha work in?", you need data from **two tables**:
```
employees: emp_name=Asha, dept_id=1      departments: dept_id=1, dept_name=Engineering
                         └──────── match on dept_id ────────┘
```
A **join** combines rows from two tables where a **join condition** (usually key = key) is true.

---

## 2. The join types (visual)

Our two tables for the examples:
```
employees (9 rows)                    departments (4 rows)
emp_name  dept_id                     dept_id  dept_name
Asha      1                           1        Engineering
Ravi      1                           2        Sales
Meena     1                           3        HR
Karthik   1                           4        Marketing   ← no employees
Priya     2
Arjun     2
Divya     2
Suresh    3
Lakshmi   NULL   ← no department
```

```
 INNER JOIN           LEFT JOIN            RIGHT JOIN           FULL OUTER JOIN
  ┌───┬───┐           ┌───┬───┐            ┌───┬───┐            ┌───┬───┐
  │ A │▓B │           │▓▓▓│▓B │            │ A │▓▓▓│            │▓▓▓│▓▓▓│
  │  ▓│▓  │           │▓▓▓│▓  │            │  ▓│▓▓▓│            │▓▓▓│▓▓▓│
  └───┴───┘           └───┴───┘            └───┴───┘            └───┴───┘
 only matches       all of A + matches   all of B + matches   everything
 8 rows             9 rows (Lakshmi       9 rows (Marketing    10 rows (both)
                    with NULL dept)       with NULL emp)
```

### 2.1 INNER JOIN: only matching rows
```sql
SELECT e.emp_name, d.dept_name
FROM employees e
INNER JOIN departments d ON e.dept_id = d.dept_id      -- "INNER" is optional: JOIN = INNER JOIN
ORDER BY e.emp_name;
```
**8 rows.** Lakshmi (no dept) and Marketing (no employees) are both excluded.
| emp_name | dept_name |
|---|---|
| Arjun | Sales |
| Asha | Engineering |
| Divya | Sales |
| Karthik | Engineering |
| Meena | Engineering |
| Priya | Sales |
| Ravi | Engineering |
| Suresh | HR |

### 2.2 LEFT (OUTER) JOIN: everything from the left + matches
```sql
SELECT e.emp_name, d.dept_name
FROM employees e
LEFT JOIN departments d ON e.dept_id = d.dept_id
ORDER BY e.emp_name;
```
**9 rows**: all employees. **Lakshmi | NULL** appears because she has no matching department.

**When to use:** "show all X, with Y if available". All customers with their orders (including customers without orders), all products with their sales, and so on. **It's the most-used join in data engineering**, because you rarely want to silently lose rows.

### 2.3 RIGHT (OUTER) JOIN: everything from the right + matches
```sql
SELECT e.emp_name, d.dept_name
FROM employees e
RIGHT JOIN departments d ON e.dept_id = d.dept_id;
```
**9 rows**: all departments; **NULL | Marketing** appears.
> A RIGHT JOIN is just a LEFT JOIN with the tables swapped. Most teams write only LEFT JOINs for readability.

### 2.4 FULL (OUTER) JOIN: everything from both sides
```sql
SELECT e.emp_name, d.dept_name
FROM employees e
FULL OUTER JOIN departments d ON e.dept_id = d.dept_id;
```
**10 rows**: 8 matches + Lakshmi (NULL dept) + Marketing (NULL employee).

**Data engineering use:** **reconciliation**, i.e. comparing source and target tables to find rows missing on either side:
```sql
SELECT COALESCE(s.id, t.id) AS id,
       CASE WHEN t.id IS NULL THEN 'missing in target'
            WHEN s.id IS NULL THEN 'extra in target'
            ELSE 'in both' END AS status
FROM source_table s
FULL OUTER JOIN target_table t ON s.id = t.id
WHERE s.id IS NULL OR t.id IS NULL;
```
> ⚠️ **MySQL doesn't support FULL OUTER JOIN.** Emulate it with `LEFT JOIN … UNION … RIGHT JOIN`:
> ```sql
> SELECT e.emp_name, d.dept_name FROM employees e LEFT JOIN departments d ON e.dept_id = d.dept_id
> UNION
> SELECT e.emp_name, d.dept_name FROM employees e RIGHT JOIN departments d ON e.dept_id = d.dept_id;
> ```

### 2.5 CROSS JOIN: every combination (Cartesian product)
```sql
SELECT c.customer_name, p.product_name
FROM customers c
CROSS JOIN products p;           -- 5 customers × 4 products = 20 rows
```
**Uses:** generating all combinations, such as every date × every store for a report skeleton (so days with no sales show 0), or every size × colour.
> ⚠️ An accidental cross join (forgetting the ON condition) on big tables can produce billions of rows and kill a cluster. `1M × 1M = 1 trillion rows`.

### 2.6 SELF JOIN: a table joined to itself
Used for hierarchies (employee → manager) and comparing rows within the same table.
```sql
SELECT e.emp_name AS employee, m.emp_name AS manager
FROM employees e
LEFT JOIN employees m ON e.manager_id = m.emp_id     -- same table, two aliases
ORDER BY e.emp_id;
```
| employee | manager |
|---|---|
| Asha | NULL |
| Ravi | Asha |
| Meena | Asha |
| Karthik | Ravi |
| Priya | Asha |
| Arjun | Priya |
| Divya | Priya |
| Suresh | Asha |
| Lakshmi | Arjun |

**Classic question: employees who earn more than their manager**
```sql
SELECT e.emp_name, e.salary, m.emp_name AS manager, m.salary AS manager_salary
FROM employees e
JOIN employees m ON e.manager_id = m.emp_id
WHERE e.salary > m.salary;
```
| emp_name | salary | manager | manager_salary |
|---|---|---|---|
| Lakshmi | 80000 | Arjun | 70000 |

**Pairs within the same group** (avoid duplicate pairs with `<`):
```sql
-- All pairs of employees in the same department
SELECT a.emp_name, b.emp_name, a.dept_id
FROM employees a
JOIN employees b ON a.dept_id = b.dept_id AND a.emp_id < b.emp_id;
```

---

## 3. ⭐ ON vs WHERE in a LEFT JOIN

This is the most common join bug in real pipelines.

*"Show **all** customers, with their DELIVERED orders."*
```sql
-- ❌ WRONG: filter in WHERE
SELECT c.customer_name, o.order_id, o.status
FROM customers c
LEFT JOIN orders o ON c.customer_id = o.customer_id
WHERE o.status = 'DELIVERED';
```
**What happens:**
1. The LEFT JOIN keeps Farhan with `o.status = NULL`.
2. WHERE checks `NULL = 'DELIVERED'` → UNKNOWN → **Farhan is removed**.
3. The LEFT JOIN has silently become an INNER JOIN.

```sql
-- ✅ RIGHT: put the right-table filter in ON
SELECT c.customer_name, o.order_id, o.status
FROM customers c
LEFT JOIN orders o
  ON c.customer_id = o.customer_id
 AND o.status = 'DELIVERED'
ORDER BY c.customer_name, o.order_id;
```
Now Farhan appears with NULLs, and Chetan shows only his delivered order (8).

**Rule:**
| Filter on… | Put it in… |
|---|---|
| The **left** table (the one you keep all rows from) | `WHERE` |
| The **right** table, to restrict which rows get attached | `ON` |
| The right table, to find **non-matches** (`IS NULL`) | `WHERE` (that's an anti-join, below) |

For an INNER JOIN, ON vs WHERE gives the same result.

---

## 4. Anti-join and semi-join

### 4.1 Anti-join: rows with **no** match
*"Customers who have never ordered."*
```sql
-- Method 1: LEFT JOIN + IS NULL
SELECT c.customer_name
FROM customers c
LEFT JOIN orders o ON c.customer_id = o.customer_id
WHERE o.order_id IS NULL;                       -- Farhan

-- Method 2: NOT EXISTS (recommended: NULL-safe and clear)
SELECT c.customer_name
FROM customers c
WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id);   -- Farhan

-- Method 3: NOT IN (⚠️ breaks if the subquery returns any NULL; see 05-null-handling)
SELECT customer_name FROM customers
WHERE customer_id NOT IN (SELECT customer_id FROM orders WHERE customer_id IS NOT NULL);

-- Method 4: EXCEPT (set-based; compares ids only)
SELECT customer_id FROM customers
EXCEPT
SELECT customer_id FROM orders;                 -- 5
```

### 4.2 Semi-join: rows that **have** a match (without duplicating them)
*"Customers who have ordered at least once."*
```sql
-- ❌ JOIN duplicates customers with several orders (Anil appears 3 times)
SELECT c.customer_name FROM customers c JOIN orders o ON c.customer_id = o.customer_id;

-- ✅ EXISTS returns each customer once
SELECT c.customer_name FROM customers c
WHERE EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id);

-- ✅ IN also works
SELECT customer_name FROM customers WHERE customer_id IN (SELECT customer_id FROM orders);
```

### Spark / Databricks / Hive have explicit syntax
```sql
SELECT c.* FROM customers c LEFT SEMI JOIN orders o ON c.customer_id = o.customer_id;  -- semi-join
SELECT c.* FROM customers c LEFT ANTI JOIN orders o ON c.customer_id = o.customer_id;  -- anti-join
```
Only left-table columns are returned. The DataFrame API equivalent is `df.join(other, "key", "left_anti")`.

---

## 5. Joining 3+ tables

*"Which products did each customer buy?"* Path: customers → orders → order_items → products
```sql
SELECT c.customer_name, o.order_id, p.product_name, oi.quantity
FROM customers c
JOIN orders o       ON c.customer_id = o.customer_id
JOIN order_items oi ON o.order_id    = oi.order_id
JOIN products p     ON oi.product_id = p.product_id
WHERE o.status <> 'CANCELLED'
ORDER BY c.customer_name, o.order_id, p.product_name;
```
**Tip:** draw the path first (`customers → orders → order_items → products`), then write one JOIN per arrow.

> ⚠️ **Mixing LEFT and INNER joins:** `A LEFT JOIN B … INNER JOIN C ON B.x = C.x` drops the A rows that had no B, because B.x is NULL and the INNER JOIN removes them. Once you start a LEFT JOIN chain, keep the later joins LEFT too (or join B and C first in a subquery).

---

## 6. Multiple-column and non-equi joins

### Composite key
```sql
-- Join on two columns (e.g. a daily snapshot keyed by id + date)
SELECT * FROM daily_balance a
JOIN daily_limits b ON a.account_id = b.account_id AND a.balance_date = b.limit_date;
```

### Non-equi join: a condition other than `=`
```sql
-- Assign each employee a salary band from a bands table
SELECT e.emp_name, e.salary, b.band
FROM employees e
JOIN (VALUES ('Junior', 0, 79999), ('Mid', 80000, 119999), ('Senior', 120000, 9999999))
     AS b(band, low_sal, high_sal)
  ON e.salary BETWEEN b.low_sal AND b.high_sal
ORDER BY e.salary DESC;
```
**Uses:** tax slabs, price tiers, SCD Type 2 lookups (`fact.date BETWEEN dim.start_date AND dim.end_date`), event-to-session matching.
> `VALUES` as an inline table works in PostgreSQL, SQL Server, Snowflake, Spark and MySQL 8.0.19+ (as `VALUES ROW(...)`). In Oracle, use `SELECT … FROM dual UNION ALL …`.

---

## 7. ⭐ The fan-out (duplicate rows) trap

**Joining a table to a "many" side multiplies rows.** Then SUM and COUNT inflate.

```
orders (1 row per order)          order_items (many rows per order)
order 1, amount 60800      ×      order 1 → Laptop
                                  order 1 → Mouse
                     = 2 rows, each carrying amount 60800 → SUM doubles!
```
```sql
-- ❌ WRONG revenue per customer
SELECT o.customer_id, SUM(o.amount) AS revenue
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
GROUP BY o.customer_id
ORDER BY o.customer_id;
```
| customer_id | revenue (wrong) |
|---|---|
| 1 | 140600 |
| 2 | 38800 |
| 3 | 32600 |
| 4 | 121600 |

```sql
-- ✅ CORRECT: don't join tables you don't need, or aggregate before joining
SELECT customer_id, SUM(amount) AS revenue
FROM orders
GROUP BY customer_id
ORDER BY customer_id;
```
| customer_id | revenue |
|---|---|
| 1 | 79800 |
| 2 | 19800 |
| 3 | 19800 |
| 4 | 60800 |

**If you need data from both levels, aggregate the many side first:**
```sql
WITH items_per_order AS (
  SELECT order_id, COUNT(*) AS item_count
  FROM order_items
  GROUP BY order_id
)
SELECT o.customer_id, SUM(o.amount) AS revenue, SUM(i.item_count) AS items
FROM orders o
JOIN items_per_order i ON o.order_id = i.order_id
GROUP BY o.customer_id;
```

### How to detect a fan-out
1. **Know the grain** (what one row means) of every table: `orders` = one per order, `order_items` = one per order + product.
2. **Count before and after the join:** if `COUNT(*)` grows unexpectedly, you've fanned out.
3. **Check key uniqueness on the side you expect to be "one":**
   ```sql
   SELECT dept_id, COUNT(*) FROM departments GROUP BY dept_id HAVING COUNT(*) > 1;   -- should return nothing
   ```
4. Don't "fix" it with `DISTINCT` or `SUM(DISTINCT amount)`; two different orders can have the same amount. Fix the grain.

---

## 8. How databases physically execute joins

| Algorithm | How it works | Best when | Seen in |
|---|---|---|---|
| **Nested loop** | For each row in A, scan or seek B | A is small and B has an index | OLTP databases |
| **Hash join** | Build a hash table on the smaller table, probe it with the bigger one | Large tables, equality joins | PostgreSQL, SQL Server, Oracle, Snowflake |
| **Sort-merge join** | Sort both on the key, then merge like a zipper | Both inputs large or already sorted | Spark (default for big ⋈ big) |
| **Broadcast hash join** | Copy the small table to every worker; no shuffle of the big table | One side small (Spark default threshold: 10 MB) | Spark, Databricks |

**Spark preview (Chapter 7):** most slow Spark jobs are join problems: data skew, sort-merge joins that should have been broadcast, or exploding joins. Everything in this file applies directly to `df.join()`.
```python
# PySpark equivalents
emp.join(dept, "dept_id", "inner")
emp.join(dept, "dept_id", "left")
emp.join(F.broadcast(dept), "dept_id")          # force a broadcast join
cust.join(orders, "customer_id", "left_anti")   # anti-join
```

---

## 9. Join syntax across databases
| Feature | PostgreSQL | MySQL | SQL Server | Oracle | Spark / Databricks | Snowflake | BigQuery |
|---|---|---|---|---|---|---|---|
| INNER / LEFT / RIGHT | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| FULL OUTER | ✅ | ❌ (UNION trick) | ✅ | ✅ | ✅ | ✅ | ✅ |
| `USING (col)` | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ | ✅ |
| `NATURAL JOIN` | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ | ❌ |
| LEFT SEMI / ANTI | ❌ (EXISTS) | ❌ | ❌ | ❌ | ✅ | ❌ (EXISTS) | ❌ |
| Lateral join | `LATERAL` | `LATERAL` (8.0.14+) | `CROSS APPLY` / `OUTER APPLY` | `LATERAL`, `CROSS APPLY` | `LATERAL VIEW explode()` | `LATERAL FLATTEN()` | `CROSS JOIN UNNEST()` |
| Null-safe join | `IS NOT DISTINCT FROM` | `<=>` | `IS NOT DISTINCT FROM` (2022) | `DECODE` | `<=>` | `EQUAL_NULL` | `IS NOT DISTINCT FROM` |
| Old Oracle outer syntax | — | — | — | `WHERE a.id = b.id(+)` (legacy; avoid) | — | `(+)` also supported | — |

**`USING`** is shorthand when both columns have the same name: `JOIN departments USING (dept_id)`. The output then has a single `dept_id` column.
**Avoid `NATURAL JOIN`**: it silently joins on *every* column with the same name, and breaks when someone adds a column like `updated_at` to both tables.

**Lateral joins** run a subquery once per row of the left table. A common use is "top N per group" or exploding arrays:
```sql
-- PostgreSQL: each customer's most recent order
SELECT c.customer_name, lo.order_id, lo.order_date
FROM customers c
LEFT JOIN LATERAL (
  SELECT order_id, order_date FROM orders o
  WHERE o.customer_id = c.customer_id
  ORDER BY order_date DESC
  LIMIT 1
) lo ON TRUE;
-- SQL Server: OUTER APPLY (SELECT TOP 1 … ORDER BY order_date DESC) lo
```

---

## Common mistakes
1. Filtering the right table in WHERE after a LEFT JOIN (turns it into an INNER JOIN)
2. Fan-out duplicates, then patching them with DISTINCT
3. A forgotten join condition → accidental cross join
4. `NOT IN` with NULLs for anti-joins
5. Joining on columns of different types (`'101'` vs `101`) causes implicit casts, slow scans and missed matches
6. Joining untrimmed or different-case strings
7. A LEFT JOIN followed by an INNER JOIN on the right table's column
8. `COUNT(*)` after a LEFT JOIN when you meant `COUNT(right.col)`

## Interview questions
1. Explain all join types with an example.
2. How many rows does a LEFT JOIN return? *(At least the left table's row count; more if there are multiple matches.)*
3. If table A has 3 rows with key 1 and table B has 4 rows with key 1, how many rows does an INNER JOIN on the key produce? *(12)*
4. What's the difference between ON and WHERE in a LEFT JOIN?
5. How do you find records in A that are not in B? (Give 3 ways.)
6. What is a self join? Give a use case.
7. What is a semi-join?
8. How does a broadcast join work in Spark, and when is it used?
9. What happens if you join on a column that contains NULLs?
10. How do you emulate FULL OUTER JOIN in MySQL?

## Try it yourself (answers in [17-solutions.md](17-solutions.md#08-joins))
1. List every department with its employee count (Marketing should show 0).
2. Show each order with the customer name and the number of items in the order.
3. Find products that were never in a cancelled order.
4. Find customers who bought from **both** categories (Electronics and Furniture).
5. Show each employee, their manager and their manager's department name.
6. Using a CROSS JOIN, build a grid of every customer × every month (Jan–Mar 2026) with their order count (0 if none).

**Next:** [09-subqueries-and-ctes.md](09-subqueries-and-ctes.md)

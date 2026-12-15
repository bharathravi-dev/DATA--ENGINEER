# 04: SELECT, Filtering & Sorting

## What you'll learn
- SELECT: choosing columns, expressions, aliases
- WHERE with every operator (comparison, BETWEEN, IN, LIKE, IS NULL, AND/OR/NOT)
- ORDER BY with multiple columns, NULL ordering, custom order
- Limiting rows: `LIMIT`, `TOP`, `FETCH FIRST` (how each database does it)
- DISTINCT
- CASE WHEN (if-else logic)
- Identifier quoting and case sensitivity across databases

---

## 1. SELECT: choosing what to show

```sql
SELECT * FROM employees;                         -- all columns (avoid in production)
SELECT emp_name, salary FROM employees;          -- specific columns
SELECT emp_name, salary, salary * 12 AS annual_salary FROM employees;   -- expression + alias
SELECT emp_name AS "Employee Name" FROM employees;                       -- alias with spaces
SELECT 'Hello' AS greeting, 2 + 3 AS total;       -- no table needed (PostgreSQL, MySQL, SQL Server, Spark, Snowflake, BigQuery)
SELECT 'Hello' FROM dual;                          -- Oracle (before 23ai) needs the dummy table DUAL
```

**Why avoid `SELECT *`?**
1. It reads every column. On columnar stores (Parquet, Delta, Snowflake, BigQuery) that's much more data, and in BigQuery that literally means **more money**.
2. If someone adds a column, downstream code may break.
3. It's unclear which columns you actually depend on.

**Table aliases** shorten queries and are required in self joins:
```sql
SELECT e.emp_name, e.salary FROM employees e;      -- "AS" is optional for table aliases
SELECT e.emp_name FROM employees AS e;             -- Oracle does NOT allow AS for table aliases
```

---

## 2. WHERE: filtering rows

```sql
SELECT emp_name, salary
FROM employees
WHERE salary > 100000;
```

### 2.1 Operators
| Operator | Meaning | Example |
|---|---|---|
| `=` | equal | `dept_id = 1` |
| `<>` or `!=` | not equal | `status <> 'CANCELLED'` (`<>` is the ANSI standard) |
| `>` `<` `>=` `<=` | comparison | `salary >= 100000` |
| `BETWEEN a AND b` | in range, **inclusive** | `salary BETWEEN 70000 AND 90000` (includes 70000 and 90000) |
| `IN (...)` | matches any value in the list | `dept_id IN (1, 3)` |
| `NOT IN (...)` | matches none | `dept_id NOT IN (1, 3)` ⚠️ NULL trap, see [05](05-null-handling.md) |
| `LIKE` | pattern match | `emp_name LIKE 'A%'` |
| `IS NULL` / `IS NOT NULL` | NULL check | `email IS NULL` |
| `AND` `OR` `NOT` | logical | `dept_id = 1 AND salary > 100000` |

### 2.2 Examples with outputs
```sql
-- Employees in Engineering earning 100k or more
SELECT emp_name, salary FROM employees
WHERE dept_id = 1 AND salary >= 100000;
```
| emp_name | salary |
|---|---|
| Asha | 150000 |
| Ravi | 120000 |
| Meena | 120000 |

```sql
-- Salaries between 70k and 90k (inclusive)
SELECT emp_name, salary FROM employees
WHERE salary BETWEEN 70000 AND 90000
ORDER BY salary;
```
| emp_name | salary |
|---|---|
| Arjun | 70000 |
| Divya | 75000 |
| Lakshmi | 80000 |
| Karthik | 90000 |

```sql
-- Hired in 2021 (date range)
SELECT emp_name, hire_date FROM employees
WHERE hire_date >= '2021-01-01' AND hire_date < '2022-01-01';
-- Karthik, Divya
```
> **Why `>= '2021-01-01' AND < '2022-01-01'` instead of `BETWEEN '2021-01-01' AND '2021-12-31'`?** If the column is a TIMESTAMP, `BETWEEN … '2021-12-31'` misses everything after midnight on Dec 31 (e.g. `2021-12-31 15:00`). The half-open range `[start, next_start)` is always correct. Use it as a habit.

### 2.3 LIKE patterns
| Pattern | Matches | Example matches |
|---|---|---|
| `'A%'` | starts with A | Asha, Arjun |
| `'%a'` | ends with a | Asha, Meena, Priya, Divya |
| `'%ar%'` | contains "ar" | Karthik |
| `'_r%'` | 2nd letter is r | Priya |
| `'____'` | exactly 4 characters | Asha, Ravi |

```sql
SELECT emp_name FROM employees WHERE emp_name LIKE 'A%';    -- Asha, Arjun
```

**Case-insensitive matching across databases:**
| Database | Case-insensitive LIKE |
|---|---|
| PostgreSQL, Databricks, Snowflake | `ILIKE 'a%'` |
| MySQL, SQL Server | `LIKE` is already case-insensitive (default collation) |
| Oracle, BigQuery | `LOWER(emp_name) LIKE 'a%'` (Oracle also has `REGEXP_LIKE(col, '^a', 'i')`) |

**Regular expressions:**
| Database | Syntax |
|---|---|
| PostgreSQL | `emp_name ~ '^A'` (case-sensitive), `~*` (case-insensitive) |
| MySQL 8 | `emp_name REGEXP '^A'` |
| Oracle | `REGEXP_LIKE(emp_name, '^A')` |
| Spark / Databricks | `emp_name RLIKE '^A'` or `REGEXP '^A'` |
| Snowflake | `RLIKE(emp_name, '^A.*')` / `REGEXP_LIKE` (must match the whole string) |
| BigQuery | `REGEXP_CONTAINS(emp_name, r'^A')` |
| SQL Server | No native regex before SQL Server 2025 (which adds `REGEXP_LIKE`); use `LIKE '[A-C]%'` character ranges |

### 2.4 AND / OR precedence ⚠️
**AND is evaluated before OR**, just like × before + in maths.
```sql
-- Intended: Engineering or Sales employees earning > 100k
-- ❌ Actually means: dept 1 (any salary) OR (dept 2 AND salary > 100000)
SELECT emp_name FROM employees
WHERE dept_id = 1 OR dept_id = 2 AND salary > 100000;
-- Returns Asha, Ravi, Meena, Karthik, Priya. Karthik (90000) shouldn't be there!

-- ✅ Use parentheses
SELECT emp_name FROM employees
WHERE (dept_id = 1 OR dept_id = 2) AND salary > 100000;
-- Asha, Ravi, Meena, Priya
```
**Rule: whenever you mix AND and OR, add parentheses.**

---

## 3. ORDER BY: sorting

```sql
SELECT emp_name, dept_id, salary
FROM employees
ORDER BY dept_id ASC, salary DESC;    -- sort by dept, then highest salary within each dept
```
- `ASC` (ascending) is the default; `DESC` is descending.
- You can sort by a column not in SELECT (except with DISTINCT).
- You can sort by an alias: `ORDER BY annual_salary`.
- You can sort by position, `ORDER BY 2, 3`, but avoid it in production (it breaks when columns change).

### NULL ordering differs between databases ⚠️
| Database | NULLs in ASC order | NULLs in DESC order |
|---|---|---|
| PostgreSQL, Oracle, Snowflake | **last** | first |
| MySQL, SQL Server, Spark, BigQuery, SQLite | **first** | last |

Be explicit when it matters (supported by PostgreSQL, Oracle, Snowflake, Spark, BigQuery):
```sql
SELECT emp_name, dept_id FROM employees ORDER BY dept_id ASC NULLS LAST;
```
MySQL / SQL Server workaround: `ORDER BY CASE WHEN dept_id IS NULL THEN 1 ELSE 0 END, dept_id`.

### Custom sort order
```sql
-- Show DELIVERED first, then SHIPPED, then CANCELLED
SELECT order_id, status FROM orders
ORDER BY CASE status
           WHEN 'DELIVERED' THEN 1
           WHEN 'SHIPPED'   THEN 2
           WHEN 'CANCELLED' THEN 3
         END, order_id;
```

---

## 4. Limiting rows: the biggest syntax difference between databases

"Top 3 highest-paid employees":

| Database | Syntax |
|---|---|
| PostgreSQL, MySQL, SQLite, Spark/Databricks, Snowflake, BigQuery, Redshift, Hive | `SELECT … ORDER BY salary DESC LIMIT 3;` |
| SQL Server, Azure SQL, Synapse | `SELECT TOP 3 … ORDER BY salary DESC;` (or `TOP (3)`) |
| Oracle 12c+, PostgreSQL, SQL Server 2012+ (with OFFSET), Db2 (ANSI standard) | `SELECT … ORDER BY salary DESC FETCH FIRST 3 ROWS ONLY;` |
| Oracle 11g and older | `SELECT * FROM (SELECT … ORDER BY salary DESC) WHERE ROWNUM <= 3;` |

```sql
-- PostgreSQL
SELECT emp_name, salary FROM employees ORDER BY salary DESC LIMIT 3;
```
| emp_name | salary |
|---|---|
| Asha | 150000 |
| Ravi | 120000 |
| Meena | 120000 |

> ⚠️ **Ties:** Ravi and Meena both have 120000. With `LIMIT 2`, which one appears is **arbitrary**. To include ties: SQL Server `TOP 2 WITH TIES`, Oracle/PostgreSQL 13+ `FETCH FIRST 2 ROWS WITH TIES`, or use `DENSE_RANK()` ([10-window-functions.md](10-window-functions.md)).

### Pagination (skip rows)
| Database | Rows 4–6 |
|---|---|
| PostgreSQL, MySQL, Snowflake, BigQuery, Redshift, Spark 3.4+ | `LIMIT 3 OFFSET 3` |
| MySQL (alternate form) | `LIMIT 3, 3` (offset first!) |
| SQL Server, Oracle 12c+, PostgreSQL | `OFFSET 3 ROWS FETCH NEXT 3 ROWS ONLY` (SQL Server requires ORDER BY) |

> In data pipelines, **avoid OFFSET pagination on big tables**. `OFFSET 1000000` still reads and discards a million rows. Use **keyset pagination** instead: `WHERE id > :last_seen_id ORDER BY id LIMIT 1000`. The same idea is used when extracting data from APIs and JDBC sources.

---

## 5. DISTINCT

```sql
SELECT DISTINCT dept_id FROM employees;            -- 1, 2, 3, NULL  (NULL counts as one distinct value)
SELECT DISTINCT dept_id, manager_id FROM employees; -- unique COMBINATIONS of both columns
SELECT COUNT(DISTINCT dept_id) FROM employees;      -- 3 (COUNT ignores NULL)
```
- DISTINCT applies to the **whole row** of selected columns, not just the first column.
- DISTINCT is expensive on big data (it needs a sort or hash plus a shuffle in Spark). Don't add it "just in case". If you get duplicates, find out **why** (usually a join fan-out; see [08-joins.md](08-joins.md)).
- PostgreSQL-only: `SELECT DISTINCT ON (dept_id) dept_id, emp_name, salary FROM employees ORDER BY dept_id, salary DESC;` returns the first row per dept (the top earner).

---

## 6. CASE WHEN: if/else in SQL

### Searched CASE (most common)
```sql
SELECT emp_name, salary,
       CASE
         WHEN salary >= 120000 THEN 'Senior'
         WHEN salary >= 80000  THEN 'Mid'
         ELSE 'Junior'
       END AS band
FROM employees
ORDER BY salary DESC;
```
| emp_name | salary | band |
|---|---|---|
| Asha | 150000 | Senior |
| Ravi | 120000 | Senior |
| Meena | 120000 | Senior |
| Priya | 110000 | Mid |
| Karthik | 90000 | Mid |
| Lakshmi | 80000 | Mid |
| Divya | 75000 | Junior |
| Arjun | 70000 | Junior |
| Suresh | 65000 | Junior |

**How it works:** conditions are checked **top to bottom**, and the first TRUE wins. Order matters: if `>= 80000` came first, Asha would be labelled "Mid".
Without `ELSE`, unmatched rows get **NULL**.

### Simple CASE (comparing one column to values)
```sql
SELECT order_id,
       CASE status WHEN 'DELIVERED' THEN 'Done'
                   WHEN 'SHIPPED'   THEN 'On the way'
                   ELSE 'Other' END AS status_text
FROM orders;
```

### Where CASE can be used
`SELECT`, `WHERE`, `ORDER BY`, `GROUP BY`, inside aggregates (`SUM(CASE …)`, see [06](06-aggregations-group-by.md)), in `UPDATE … SET`, and in JOIN conditions.

### Database-specific shortcuts
| Database | Shortcut | Equivalent CASE |
|---|---|---|
| MySQL, Spark, BigQuery, Snowflake (`IFF`) | `IF(cond, a, b)` | `CASE WHEN cond THEN a ELSE b END` |
| SQL Server 2012+ | `IIF(cond, a, b)` | same |
| Oracle, Snowflake | `DECODE(status, 'DELIVERED', 'Done', 'Other')` | simple CASE |

Use standard `CASE` in interviews; it works everywhere.

---

## 7. Identifiers: quoting & case sensitivity

If a column name is a reserved word (`order`, `user`, `date`) or contains spaces, you must quote it:
| Database | Quote style | Unquoted names are stored as |
|---|---|---|
| PostgreSQL, Redshift | `"order"` | **lowercase** |
| Oracle, Snowflake | `"order"` | **UPPERCASE** |
| MySQL, Spark/Databricks, Hive, BigQuery | `` `order` `` (backticks) | as written (MySQL table-name case depends on the OS) |
| SQL Server | `[order]` or `"order"` | as written (case-insensitive by default) |

> ⚠️ **Snowflake / Oracle trap:** `CREATE TABLE t ("myCol" INT)` creates a case-sensitive column. Afterwards, `SELECT mycol` fails, and you must write `"myCol"` forever. Avoid quoted mixed-case names. This often bites when Spark writes DataFrames with camelCase columns into Snowflake.

---

## Common mistakes
1. `WHERE email = NULL`: it never matches. Use `IS NULL`.
2. Mixing AND/OR without parentheses.
3. `BETWEEN` on timestamps with an end date (misses the last day's rows after midnight).
4. Expecting a stable order without ORDER BY.
5. Using `LIMIT` in SQL Server or `TOP` in PostgreSQL.
6. Adding DISTINCT to hide duplicates caused by a bad join.
7. Wrong CASE order (a broad condition first swallows the specific ones).

## Interview questions
1. How do you get the top 5 rows in SQL Server, Oracle and PostgreSQL?
2. Is BETWEEN inclusive?
3. What's the difference between `LIKE '%a%'` and `ILIKE '%a%'`?
4. How do you sort NULLs last in MySQL?
5. Why is OFFSET pagination slow on large tables, and what's the alternative?
6. What does `SELECT DISTINCT a, b` return?

## Try it yourself (answers in [17-solutions.md](17-solutions.md#04-select-filter-sort))
1. List customers whose name contains the letter "h" (any case).
2. Show orders above 10,000 that are not cancelled, newest first.
3. Show the 2nd and 3rd most recently hired employees.
4. Label each order as 'Big' (≥ 50000), 'Medium' (≥ 10000) or 'Small'.
5. List employees with no email, or who joined before 2020.

**Next:** [05-null-handling.md](05-null-handling.md)

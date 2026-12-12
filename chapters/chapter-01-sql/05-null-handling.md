# 05: NULL Handling

## What you'll learn
- What NULL really means (and what it doesn't)
- Three-valued logic: TRUE, FALSE, UNKNOWN
- NULL functions in every database: COALESCE, NULLIF, ISNULL, IFNULL, NVL, NVL2
- How NULL behaves in aggregates, joins, GROUP BY, ORDER BY, DISTINCT and constraints
- The NULL traps interviewers love

---

## 1. What is NULL?

**NULL means "unknown" or "missing".** It is **not** zero, **not** an empty string and **not** false.

| Value | Meaning |
|---|---|
| `0` | We know the value: it's zero |
| `''` | We know the value: it's an empty text |
| `NULL` | We **don't know** the value |

**Analogy:** a form with a blank "phone number" field. Blank doesn't mean the phone number is 0. It means we don't know it.

In our data: Meena's and Divya's `email` is NULL (unknown), Lakshmi's `dept_id` is NULL (not assigned), and Asha's `manager_id` is NULL (she has no manager).

> ⚠️ **Oracle exception:** Oracle treats `''` (empty string) as NULL. `WHERE col = ''` never matches in Oracle; use `IS NULL`. This causes bugs when migrating Oracle data to other databases.

---

## 2. Three-valued logic

Because NULL is unknown, any comparison with NULL is also **unknown**:
- Is `NULL = 5`? We don't know → **UNKNOWN**
- Is `NULL = NULL`? Two unknowns may or may not be equal → **UNKNOWN**

**WHERE keeps only rows where the condition is TRUE.** UNKNOWN rows are dropped, just like FALSE ones.

### Truth tables
| A | B | A AND B | A OR B |
|---|---|---|---|
| TRUE | UNKNOWN | UNKNOWN | **TRUE** |
| FALSE | UNKNOWN | **FALSE** | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

| A | NOT A |
|---|---|
| UNKNOWN | UNKNOWN |

### Arithmetic and strings
| Expression | Result |
|---|---|
| `NULL + 100` | NULL |
| `NULL * 0` | NULL |
| `'Hi ' \|\| NULL` | NULL (PostgreSQL, Oracle* , Snowflake, Spark) |
| `CONCAT('Hi ', NULL)` | `'Hi '` in PostgreSQL, SQL Server, Oracle (NULL treated as empty) · **NULL** in MySQL, Spark, Snowflake, BigQuery |

\* Oracle `'Hi ' || NULL` returns `'Hi '`, because NULL is treated as an empty string there.

---

## 3. Checking for NULL

```sql
SELECT emp_name FROM employees WHERE email = NULL;      -- ❌ 0 rows, always
SELECT emp_name FROM employees WHERE email IS NULL;     -- ✅ Meena, Divya
SELECT emp_name FROM employees WHERE email IS NOT NULL; -- ✅ the other 7
```

### The `<>` trap
```sql
-- "Everyone not in department 1"
SELECT emp_name FROM employees WHERE dept_id <> 1;
-- Returns Priya, Arjun, Divya, Suresh. Lakshmi is MISSING (NULL <> 1 is UNKNOWN).

-- ✅ Include NULLs explicitly
SELECT emp_name FROM employees WHERE dept_id <> 1 OR dept_id IS NULL;
```

### Null-safe equality (treats NULL = NULL as TRUE)
| Database | Syntax |
|---|---|
| PostgreSQL, SQL Server 2022+, Snowflake, Spark, BigQuery, Redshift | `a IS NOT DISTINCT FROM b` |
| MySQL, Spark / Databricks, Hive | `a <=> b` |
| Snowflake | `EQUAL_NULL(a, b)` |
| Oracle | `DECODE(a, b, 1, 0) = 1` (DECODE treats NULLs as equal), or `(a = b OR (a IS NULL AND b IS NULL))` |

**Why data engineers care:** in MERGE and change detection (`WHEN MATCHED AND tgt.city <> src.city`), a NULL on either side makes the comparison UNKNOWN, and **the change is silently skipped**. Use `IS DISTINCT FROM` / `NOT (a <=> b)` in pipelines.

---

## 4. NULL functions

### COALESCE: first non-NULL value (ANSI, works everywhere) ✅
```sql
SELECT emp_name, COALESCE(email, 'not provided') AS email
FROM employees;
-- Meena → 'not provided', Divya → 'not provided', others → their email

SELECT COALESCE(NULL, NULL, 'third', 'fourth');   -- 'third'
```

### NULLIF: returns NULL if the two values are equal
```sql
SELECT NULLIF(10, 10);   -- NULL
SELECT NULLIF(10, 5);    -- 10

-- Classic use: avoid divide-by-zero errors
SELECT 500 / NULLIF(0, 0);    -- NULL instead of a "division by zero" error
-- in real queries: revenue / NULLIF(order_count, 0)

-- Convert empty strings to NULL while cleaning data
SELECT NULLIF(TRIM(city), '') AS city FROM customers;
```

### Database-specific functions
| Function | Databases | Meaning |
|---|---|---|
| `COALESCE(a, b, ...)` | **All** | first non-NULL (any number of arguments) |
| `ISNULL(a, b)` | SQL Server | a if not NULL else b (exactly 2 arguments) |
| `IFNULL(a, b)` | MySQL, Spark, BigQuery, Snowflake, SQLite | same |
| `NVL(a, b)` | Oracle, Snowflake, Spark, Redshift, Hive | same |
| `NVL2(a, x, y)` | Oracle, Snowflake, Spark, Redshift | x if a is NOT NULL, else y |
| `ZEROIFNULL(a)` | Snowflake, Teradata | 0 if NULL |
| `ISNULL(a)` | MySQL | returns 1/0 (a test, not a replacement!) |

> ⚠️ In **MySQL**, `ISNULL(email)` returns 1 or 0. In **SQL Server**, `ISNULL(email, 'x')` replaces the NULL. Same name, different behaviour.
> **Interview tip:** always answer with `COALESCE`; it's standard and portable.

### COALESCE vs ISNULL (SQL Server)
| | COALESCE | ISNULL |
|---|---|---|
| Standard | ANSI | SQL Server only |
| Arguments | Many | Exactly 2 |
| Result type | Highest-precedence type among the arguments | Type of the **first** argument (can truncate!) |

---

## 5. NULL in aggregates

**Aggregate functions ignore NULLs** (except `COUNT(*)`).
```sql
SELECT COUNT(*)      AS all_rows,      -- 9  counts rows
       COUNT(email)  AS with_email,    -- 7  counts non-NULL values
       COUNT(dept_id) AS with_dept,    -- 8
       COUNT(DISTINCT dept_id) AS depts -- 3 (NULL is not counted)
FROM employees;
```

### The AVG trap
Suppose a `bonus` column has values `100, NULL, 200`:
- `AVG(bonus)` = (100 + 200) / **2** = 150 (the NULL is ignored)
- `SUM(bonus) / COUNT(*)` = 300 / **3** = 100
- If NULL means "no bonus" (i.e. 0), the correct answer is `AVG(COALESCE(bonus, 0))` = 100

**Ask yourself: does NULL mean "unknown" or "zero" in this business context?**

### SUM of only NULLs is NULL, not 0
```sql
SELECT SUM(amount) FROM orders WHERE customer_id = 5;            -- NULL (Farhan has no orders)
SELECT COALESCE(SUM(amount), 0) FROM orders WHERE customer_id = 5; -- 0
```

---

## 6. NULL in other places

| Where | Behaviour |
|---|---|
| **GROUP BY** | All NULLs form **one group** |
| **DISTINCT** | All NULLs count as **one** value |
| **ORDER BY** | Placed first or last depending on the database (see [04](04-select-filter-sort.md#3-order-by-sorting)) |
| **JOIN ON a = b** | NULL never matches NULL, so rows with NULL keys don't join |
| **UNIQUE constraint** | PostgreSQL, Oracle, MySQL: multiple NULLs allowed · SQL Server: only **one** NULL allowed |
| **PRIMARY KEY** | NULL not allowed |
| **CHECK constraint** | Passes if the result is UNKNOWN (NULL slips through unless the column is NOT NULL) |
| **`IN (1, NULL)`** | `2 IN (1, NULL)` → UNKNOWN (not FALSE) |
| **`NOT IN (1, NULL)`** | Always UNKNOWN, so **no rows**. See below. |

### GROUP BY example
```sql
SELECT dept_id, COUNT(*) FROM employees GROUP BY dept_id ORDER BY dept_id;
```
| dept_id | count |
|---|---|
| 1 | 4 |
| 2 | 3 |
| 3 | 1 |
| NULL | 1 |

---

## 7. ⭐ The NOT IN trap (the most famous NULL question)

*"Find departments that have no employees."*
```sql
SELECT dept_name FROM departments
WHERE dept_id NOT IN (SELECT dept_id FROM employees);
-- Returns 0 rows! Marketing should have appeared.
```

**Why, step by step:**
1. The subquery returns `(1, 1, 1, 1, 2, 2, 2, 3, NULL)`, which includes Lakshmi's NULL.
2. For Marketing (dept_id = 4), `4 NOT IN (1, 2, 3, NULL)` means `4<>1 AND 4<>2 AND 4<>3 AND 4<>NULL`.
3. That's `TRUE AND TRUE AND TRUE AND UNKNOWN` = **UNKNOWN**.
4. WHERE drops UNKNOWN, so Marketing disappears.

**Fixes:**
```sql
-- ✅ Best: NOT EXISTS (NULL-safe)
SELECT d.dept_name FROM departments d
WHERE NOT EXISTS (SELECT 1 FROM employees e WHERE e.dept_id = d.dept_id);

-- ✅ Or filter the NULLs out of the subquery
SELECT dept_name FROM departments
WHERE dept_id NOT IN (SELECT dept_id FROM employees WHERE dept_id IS NOT NULL);

-- ✅ Or LEFT JOIN … IS NULL
SELECT d.dept_name FROM departments d
LEFT JOIN employees e ON d.dept_id = e.dept_id
WHERE e.emp_id IS NULL;
```
All three return **Marketing**.

---

## 8. Handling NULLs in data pipelines

| Situation | Approach |
|---|---|
| Source sends `''`, `'NULL'`, `'N/A'` or `'-'` as text | Standardize to real NULL: `NULLIF(TRIM(col), '')`, `CASE WHEN col IN ('NULL','N/A','-') THEN NULL ELSE col END` |
| A NULL foreign key in a fact table | Map it to an "Unknown" dimension member (e.g. key `-1`) so joins don't drop rows |
| Joining on nullable keys | `COALESCE(key, '#NULL#')` on both sides, or a null-safe join (`<=>`) |
| Change detection | `IS DISTINCT FROM`, or compare hashes of `COALESCE`d columns |
| Spark DataFrames | `df.fillna()`, `df.dropna()`, `F.coalesce()`, `eqNullSafe()` |

---

## Across databases: summary
| Task | PostgreSQL | MySQL | SQL Server | Oracle | Spark | Snowflake | BigQuery |
|---|---|---|---|---|---|---|---|
| Replace NULL | `COALESCE` | `COALESCE`, `IFNULL` | `COALESCE`, `ISNULL` | `COALESCE`, `NVL` | `COALESCE`, `NVL`, `IFNULL` | `COALESCE`, `NVL`, `IFNULL` | `COALESCE`, `IFNULL` |
| Null-safe equal | `IS NOT DISTINCT FROM` | `<=>` | `IS NOT DISTINCT FROM` (2022+) | `DECODE` | `<=>` | `EQUAL_NULL` / `IS NOT DISTINCT FROM` | `IS NOT DISTINCT FROM` |
| `'' IS NULL`? | No | No | No | **Yes** | No | No | No |

## Common mistakes
1. `= NULL` instead of `IS NULL`
2. `NOT IN` with a nullable subquery
3. Forgetting that `<>` excludes NULL rows
4. `AVG` when NULL should mean 0
5. Not wrapping `SUM` in `COALESCE` for "zero" results
6. NULL-unsafe comparisons in MERGE change detection

## Interview questions
1. What is NULL? Is `NULL = NULL` true?
2. Why does `NOT IN` return no rows when the subquery has a NULL?
3. COUNT(*) vs COUNT(column)?
4. COALESCE vs ISNULL vs NVL vs IFNULL?
5. How are NULLs treated in GROUP BY and in a UNIQUE constraint?
6. How do you detect changed rows when columns can be NULL?

## Try it yourself (answers in [17-solutions.md](17-solutions.md#05-null-handling))
1. Show every employee with their department id, displaying 'UNASSIGNED' when it's NULL. (Hint: you need a CAST, because dept_id is a number.)
2. Count employees who have an email and employees who don't, in one query.
3. Show each customer's total order amount, with 0 for customers without orders.
4. Find employees whose manager_id is not 101 (include Asha, who has no manager).

**Next:** [06-aggregations-group-by.md](06-aggregations-group-by.md)

# 03: How a Query Executes (Logical Order)

## What you'll learn
- The difference between the order you **write** SQL and the order the database **evaluates** it
- Why "column does not exist" errors happen with aliases
- Why you can't use `SUM()` in WHERE or a window function in WHERE
- Logical order vs physical execution (what the optimizer really does)

---

## 1. The key idea

You **write** a query in this order:
```
SELECT … FROM … WHERE … GROUP BY … HAVING … ORDER BY … LIMIT …
```
But the database **thinks about it** in this order:
```
 ① FROM / JOIN   →  ② WHERE  →  ③ GROUP BY  →  ④ HAVING  →  ⑤ window functions
 →  ⑥ SELECT  →  ⑦ DISTINCT  →  ⑧ ORDER BY  →  ⑨ LIMIT / OFFSET / TOP
```

**Analogy: cooking from a recipe**
1. **FROM/JOIN:** take the ingredients out of the fridge (pick and combine the tables)
2. **WHERE:** throw away the spoiled ones (filter rows)
3. **GROUP BY:** sort them into bowls (group)
4. **HAVING:** discard bowls you don't need (filter groups)
5. **Window functions:** compare items across bowls without mixing them
6. **SELECT:** decide what goes on the plate (choose columns, name them)
7. **DISTINCT:** remove identical plates
8. **ORDER BY:** arrange the plates
9. **LIMIT:** serve only the first few

---

## 2. Step-by-step walkthrough

Query: *"Departments (excluding HR) whose average salary is above 80,000, highest first."*
```sql
SELECT   d.dept_name, AVG(e.salary) AS avg_salary
FROM     employees e
JOIN     departments d ON e.dept_id = d.dept_id
WHERE    d.dept_name <> 'HR'
GROUP BY d.dept_name
HAVING   AVG(e.salary) > 80000
ORDER BY avg_salary DESC
LIMIT    5;
```

**① FROM + JOIN** → combine employees and departments (Lakshmi drops out because her dept_id is NULL): **8 rows**
```
Asha-Engineering, Ravi-Engineering, Meena-Engineering, Karthik-Engineering,
Priya-Sales, Arjun-Sales, Divya-Sales, Suresh-HR
```
**② WHERE** `dept_name <> 'HR'` → Suresh removed: **7 rows**

**③ GROUP BY dept_name** → 2 groups
```
Engineering: [150000, 120000, 120000, 90000]
Sales:       [110000, 70000, 75000]
```
**④ HAVING AVG > 80000** → Engineering (120000) ✅, Sales (85000) ✅

**⑥ SELECT** → compute the output columns, and the alias `avg_salary` is born here

**⑧ ORDER BY avg_salary DESC** → the alias works here, because SELECT already ran

**⑨ LIMIT 5** → both rows returned

**Expected output:**
| dept_name | avg_salary |
|---|---|
| Engineering | 120000 |
| Sales | 85000 |

---

## 3. What the order explains (common errors)

### Error 1: using a SELECT alias in WHERE
```sql
-- ❌ ERROR: column "bonus" does not exist
SELECT emp_name, salary * 0.10 AS bonus
FROM employees
WHERE bonus > 10000;
```
**Why:** WHERE (②) runs before SELECT (⑥), so `bonus` doesn't exist yet.

**Fixes:**
```sql
-- Fix A: repeat the expression
SELECT emp_name, salary * 0.10 AS bonus
FROM employees
WHERE salary * 0.10 > 10000;

-- Fix B: compute it in a subquery or CTE first, then filter
WITH b AS (SELECT emp_name, salary * 0.10 AS bonus FROM employees)
SELECT * FROM b WHERE bonus > 10000;
```
> **Exceptions:** MySQL allows aliases in `HAVING`, and Spark SQL, Snowflake and BigQuery allow some alias reuse. Don't rely on it in interviews; write portable SQL.

### Error 2: an aggregate in WHERE
```sql
-- ❌ ERROR: aggregate functions are not allowed in WHERE
SELECT dept_id FROM employees WHERE AVG(salary) > 80000 GROUP BY dept_id;

-- ✅ Use HAVING (it runs after GROUP BY)
SELECT dept_id FROM employees GROUP BY dept_id HAVING AVG(salary) > 80000;
```

### Error 3: a window function in WHERE
```sql
-- ❌ ERROR: window functions are not allowed in WHERE
SELECT emp_name FROM employees
WHERE ROW_NUMBER() OVER (ORDER BY salary DESC) = 1;

-- ✅ Wrap it in a CTE (works in every database)
WITH r AS (SELECT emp_name, ROW_NUMBER() OVER (ORDER BY salary DESC) AS rn FROM employees)
SELECT emp_name FROM r WHERE rn = 1;

-- ✅ Or QUALIFY (Databricks, Snowflake, BigQuery, Teradata only)
SELECT emp_name FROM employees
QUALIFY ROW_NUMBER() OVER (ORDER BY salary DESC) = 1;
```

### Error 4: selecting a non-grouped column
```sql
-- ❌ ERROR: column "emp_name" must appear in the GROUP BY clause or be used in an aggregate
SELECT dept_id, emp_name, MAX(salary) FROM employees GROUP BY dept_id;
```
**Why:** after GROUP BY, each group has many emp_names. Which one should be shown?
> ⚠️ Older MySQL versions (with `ONLY_FULL_GROUP_BY` disabled) silently return a **random** emp_name. That's a hidden bug. Use window functions instead (see [10-window-functions.md](10-window-functions.md)).

### Why WHERE vs HAVING matters for performance
```sql
-- Both return the same result, but the first is faster:
SELECT dept_id, COUNT(*) FROM employees WHERE dept_id = 1 GROUP BY dept_id;   -- filter BEFORE grouping
SELECT dept_id, COUNT(*) FROM employees GROUP BY dept_id HAVING dept_id = 1;  -- groups everything, then filters
```
**Rule:** filter rows in WHERE. Use HAVING only for conditions on aggregates. (Modern optimizers often rewrite the second form, but don't rely on that.)

---

## 4. Logical order vs physical execution

The logical order defines **what the result means**. The **optimizer** may physically do things differently, as long as the result is the same:
- **Predicate pushdown:** apply WHERE filters before or while reading the data (even before joins)
- **Join reordering:** join small tables first
- **Choosing the access path:** use an index instead of a full scan
- **Partition pruning:** skip whole files or partitions (Spark, Delta, Hive, Snowflake, BigQuery)

You can see the physical plan with `EXPLAIN` (covered in [14-indexes-and-performance.md](14-indexes-and-performance.md)).

| Database | Show the plan |
|---|---|
| PostgreSQL | `EXPLAIN ANALYZE SELECT ...` |
| MySQL | `EXPLAIN SELECT ...` / `EXPLAIN ANALYZE SELECT ...` (8.0.18+) |
| SQL Server | `SET SHOWPLAN_TEXT ON;` or "Display Estimated Execution Plan" in SSMS |
| Oracle | `EXPLAIN PLAN FOR SELECT ...;` then `SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY);` |
| Spark / Databricks | `EXPLAIN FORMATTED SELECT ...` or `df.explain()` |
| Snowflake | `EXPLAIN SELECT ...` + the Query Profile in the UI |
| BigQuery | "Execution details" tab after running |

---

## Common mistakes
- Using an alias in WHERE or GROUP BY in databases that don't support it
- Putting row filters in HAVING (slower and confusing)
- Filtering on a window function without a CTE or QUALIFY
- Assuming the result order without ORDER BY. **Without ORDER BY, row order is never guaranteed**, even if it "looks sorted" today.

## Interview questions
1. What is the logical order of execution of a SQL query?
2. Why can't you use a column alias in WHERE?
3. WHERE vs HAVING: what's the difference, and can HAVING be used without GROUP BY? *(Yes: the whole table becomes one group, e.g. `SELECT COUNT(*) FROM employees HAVING COUNT(*) > 5`.)*
4. When are window functions evaluated?
5. Is a result's order guaranteed without ORDER BY? *(No.)*

## Try it yourself
1. Write the execution order for: `SELECT DISTINCT dept_id FROM employees WHERE salary > 70000 ORDER BY dept_id LIMIT 2;` and predict the output.
2. Fix this query: `SELECT emp_name, salary*12 AS annual FROM employees WHERE annual > 1000000 ORDER BY annual;`
3. Why does `SELECT dept_id, COUNT(*) AS c FROM employees GROUP BY dept_id HAVING c > 2` work in MySQL but fail in PostgreSQL?

**Next:** [04-select-filter-sort.md](04-select-filter-sort.md)

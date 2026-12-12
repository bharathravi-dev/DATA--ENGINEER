# 10: Window Functions ⭐

> **The single most important topic for SQL interviews in data engineering.** Expect at least one window function question in almost every SQL round.

## What you'll learn
- What a window function is, and how it differs from GROUP BY
- The `OVER()` clause: PARTITION BY, ORDER BY, frame
- Ranking: ROW_NUMBER, RANK, DENSE_RANK, NTILE, PERCENT_RANK, CUME_DIST
- Value functions: LAG, LEAD, FIRST_VALUE, LAST_VALUE, NTH_VALUE
- Aggregate windows: running totals, moving averages, percent of total
- Frames: ROWS vs RANGE, and the default-frame trap
- Filtering on window results: CTE vs QUALIFY
- Support and syntax across databases, plus the PySpark equivalent

---

## 1. What is a window function?

A window function computes a value **across a set of related rows** (the "window") **without collapsing them**. Every input row stays in the output.

**Analogy:** picture a class photo.
- **GROUP BY** is like replacing each row of students with a single sign saying "Row 2: average height 160 cm". The individual students disappear.
- A **window function** is like each student holding a card saying "my height: 165, my row's average: 160, my rank in my row: 2". Everyone stays, with extra information.

```sql
-- GROUP BY: 4 rows (one per department)
SELECT dept_id, AVG(salary) AS dept_avg
FROM employees
GROUP BY dept_id;

-- Window: 9 rows (every employee), each with their department's average
SELECT emp_name, dept_id, salary,
       AVG(salary) OVER (PARTITION BY dept_id) AS dept_avg
FROM employees
ORDER BY dept_id, salary DESC;
```
| emp_name | dept_id | salary | dept_avg |
|---|---|---|---|
| Asha | 1 | 150000 | 120000 |
| Ravi | 1 | 120000 | 120000 |
| Meena | 1 | 120000 | 120000 |
| Karthik | 1 | 90000 | 120000 |
| Priya | 2 | 110000 | 85000 |
| Divya | 2 | 75000 | 85000 |
| Arjun | 2 | 70000 | 85000 |
| Suresh | 3 | 65000 | 65000 |
| Lakshmi | NULL | 80000 | 80000 |

Now you can compare each row to its group, e.g. `salary - dept_avg`, without a self join or subquery.

---

## 2. The OVER() clause

```sql
function_name(args) OVER (
    PARTITION BY col1, col2      -- ① split rows into independent groups (optional)
    ORDER BY col3 DESC           -- ② order rows inside each group (needed for ranking, LAG, running totals)
    ROWS BETWEEN … AND …         -- ③ frame: which rows around the current one to include (optional)
)
```

```
                      PARTITION BY dept_id
   ┌──────────── dept 1 ────────────┐  ┌────── dept 2 ──────┐  ┌ dept 3 ┐
   │ Asha 150k  ← ORDER BY salary   │  │ Priya 110k          │  │ Suresh │
   │ Ravi 120k     DESC inside      │  │ Divya  75k          │  │  65k   │
   │ Meena 120k    each partition   │  │ Arjun  70k          │  └────────┘
   │ Karthik 90k                    │  └─────────────────────┘
   └────────────────────────────────┘
   The function restarts for every partition (rank resets to 1, running sum resets to 0).
```

| Part | No PARTITION BY | No ORDER BY |
|---|---|---|
| Effect | The whole result is one window | The frame is the entire partition (for aggregates); ranking functions **require** ORDER BY |

`OVER ()` with nothing inside means the window is all rows. That's useful for a grand total on every row:
```sql
SELECT emp_name, salary, SUM(salary) OVER () AS total_payroll FROM employees;   -- 880000 on every row
```

---

## 3. Ranking functions

```sql
SELECT emp_name, salary,
       ROW_NUMBER() OVER (ORDER BY salary DESC) AS row_num,
       RANK()       OVER (ORDER BY salary DESC) AS rnk,
       DENSE_RANK() OVER (ORDER BY salary DESC) AS dense_rnk
FROM employees
WHERE dept_id = 1;
```
| emp_name | salary | row_num | rnk | dense_rnk |
|---|---|---|---|---|
| Asha | 150000 | 1 | 1 | 1 |
| Ravi | 120000 | 2 | 2 | 2 |
| Meena | 120000 | 3 | 2 | 2 |
| Karthik | 90000 | 4 | **4** | **3** |

**Analogy: a race where two runners tie for second.**
- `ROW_NUMBER`: everyone gets a unique number; the tie is broken arbitrarily (1, 2, 3, 4)
- `RANK`: the Olympic style; both get silver, and nobody gets bronze (1, 2, 2, 4)
- `DENSE_RANK`: both get 2nd, and the next person is 3rd (1, 2, 2, 3)

| Function | Ties | Gaps | Typical use |
|---|---|---|---|
| `ROW_NUMBER()` | Unique numbers | — | **Dedup**, pick exactly 1 row per group, pagination |
| `RANK()` | Same rank | Yes | Competition rankings |
| `DENSE_RANK()` | Same rank | No | **Nth highest value**, top N including ties |
| `NTILE(n)` | — | — | Split into n buckets (quartiles, deciles) |
| `PERCENT_RANK()` | — | — | Relative rank from 0 to 1: `(rank-1)/(rows-1)` |
| `CUME_DIST()` | — | — | Fraction of rows ≤ the current one |

> ⚠️ **Make ROW_NUMBER deterministic:** with ties, `ROW_NUMBER() OVER (ORDER BY salary DESC)` may give Ravi 2 today and Meena 2 tomorrow. In pipelines (dedup!), always add a unique tie-breaker: `ORDER BY salary DESC, emp_id`.

### Ranking within groups (PARTITION BY)
```sql
SELECT emp_name, dept_id, salary,
       DENSE_RANK() OVER (PARTITION BY dept_id ORDER BY salary DESC) AS rank_in_dept
FROM employees
WHERE dept_id IS NOT NULL
ORDER BY dept_id, rank_in_dept;
```
| emp_name | dept_id | salary | rank_in_dept |
|---|---|---|---|
| Asha | 1 | 150000 | 1 |
| Ravi | 1 | 120000 | 2 |
| Meena | 1 | 120000 | 2 |
| Karthik | 1 | 90000 | 3 |
| Priya | 2 | 110000 | 1 |
| Divya | 2 | 75000 | 2 |
| Arjun | 2 | 70000 | 3 |
| Suresh | 3 | 65000 | 1 |

### NTILE: buckets
```sql
SELECT emp_name, salary, NTILE(3) OVER (ORDER BY salary DESC) AS salary_tier
FROM employees;
-- 9 rows → 3 tiers of 3: tier 1 = top 3 earners, tier 3 = bottom 3
```

---

## 4. Filtering on a window function: top N per group

Window functions run **after WHERE** (see [03](03-query-execution-order.md)), so you can't filter on them directly.

```sql
-- ❌ ERROR: window functions are not allowed in WHERE
SELECT emp_name FROM employees WHERE DENSE_RANK() OVER (ORDER BY salary DESC) <= 2;
```

### Solution 1: CTE / subquery (works everywhere)
```sql
WITH ranked AS (
  SELECT emp_name, dept_id, salary,
         DENSE_RANK() OVER (PARTITION BY dept_id ORDER BY salary DESC) AS rnk
  FROM employees
  WHERE dept_id IS NOT NULL
)
SELECT emp_name, dept_id, salary
FROM ranked
WHERE rnk <= 2;
```
→ Engineering: Asha, Ravi, Meena · Sales: Priya, Divya · HR: Suresh

### Solution 2: QUALIFY (Databricks, Snowflake, BigQuery, Teradata, DuckDB)
```sql
SELECT emp_name, dept_id, salary
FROM employees
WHERE dept_id IS NOT NULL
QUALIFY DENSE_RANK() OVER (PARTITION BY dept_id ORDER BY salary DESC) <= 2;
```
`QUALIFY` is to window functions what `HAVING` is to aggregates. It's not available in PostgreSQL, MySQL, SQL Server or Oracle.

---

## 5. Value functions: LAG, LEAD, FIRST_VALUE, LAST_VALUE

### LAG / LEAD: look at the previous / next row
```sql
SELECT customer_id, order_id, order_date, amount,
       LAG(order_date)  OVER w AS prev_order_date,
       order_date - LAG(order_date) OVER w AS days_since_prev,
       LEAD(amount)     OVER w AS next_amount
FROM orders
WINDOW w AS (PARTITION BY customer_id ORDER BY order_date)    -- named window (PostgreSQL, MySQL, Spark, BigQuery, Snowflake)
ORDER BY customer_id, order_date;
```
| customer_id | order_id | order_date | amount | prev_order_date | days_since_prev | next_amount |
|---|---|---|---|---|---|---|
| 1 | 1 | 2026-01-05 | 60800 | NULL | NULL | 12000 |
| 1 | 3 | 2026-02-03 | 12000 | 2026-01-05 | 29 | 7000 |
| 1 | 7 | 2026-03-10 | 7000 | 2026-02-03 | 35 | NULL |
| 2 | 2 | 2026-01-12 | 800 | NULL | NULL | 19000 |
| 2 | 5 | 2026-02-20 | 19000 | 2026-01-12 | 39 | NULL |
| 3 | 4 | 2026-02-15 | 7000 | NULL | NULL | 12800 |
| 3 | 8 | 2026-03-22 | 12800 | 2026-02-15 | 35 | NULL |
| 4 | 6 | 2026-03-01 | 60800 | NULL | NULL | NULL |

**Syntax:** `LAG(column, offset = 1, default = NULL)`, e.g. `LAG(amount, 1, 0)` returns 0 instead of NULL for the first row.

**Typical uses:**
- Day-over-day or month-over-month change
- Time between events (churn, sessionization)
- Detecting status changes (`status <> LAG(status)`)
- Building SCD Type 2 validity ranges: `end_date = LEAD(start_date) - 1`

### FIRST_VALUE / LAST_VALUE / NTH_VALUE
```sql
SELECT emp_name, dept_id, salary,
       FIRST_VALUE(emp_name) OVER (PARTITION BY dept_id ORDER BY salary DESC) AS top_earner,
       LAST_VALUE(emp_name)  OVER (PARTITION BY dept_id ORDER BY salary DESC
                                   ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS lowest_earner
FROM employees
WHERE dept_id IS NOT NULL;
```
> ⚠️ Why the frame on LAST_VALUE? See [section 7](#7--frames-rows-vs-range-and-the-default-frame-trap). Without it, LAST_VALUE returns the **current** row's value.

---

## 6. Aggregate window functions

Any aggregate (`SUM`, `AVG`, `COUNT`, `MIN`, `MAX`) can be a window function.

### Running total (cumulative sum)
```sql
WITH monthly AS (
  SELECT DATE_TRUNC('month', order_date)::date AS month, SUM(amount) AS revenue
  FROM orders
  WHERE status <> 'CANCELLED'
  GROUP BY 1
)
SELECT month, revenue,
       SUM(revenue) OVER (ORDER BY month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_total,
       ROUND(AVG(revenue) OVER (ORDER BY month ROWS BETWEEN 1 PRECEDING AND CURRENT ROW), 0) AS moving_avg_2m
FROM monthly
ORDER BY month;
```
| month | revenue | running_total | moving_avg_2m |
|---|---|---|---|
| 2026-01-01 | 61600 | 61600 | 61600 |
| 2026-02-01 | 31000 | 92600 | 46300 |
| 2026-03-01 | 80600 | 173200 | 55800 |

### Percent of total and of group
```sql
SELECT emp_name, dept_id, salary,
       ROUND(100.0 * salary / SUM(salary) OVER (), 1)                     AS pct_of_company,
       ROUND(100.0 * salary / SUM(salary) OVER (PARTITION BY dept_id), 1) AS pct_of_dept
FROM employees
WHERE dept_id = 2;
```
| emp_name | dept_id | salary | pct_of_company | pct_of_dept |
|---|---|---|---|---|
| Priya | 2 | 110000 | 43.1 | 43.1 |
| Arjun | 2 | 70000 | 27.5 | 27.5 |
| Divya | 2 | 75000 | 29.4 | 29.4 |

> Notice that `pct_of_company` equals `pct_of_dept` here. **WHERE runs before window functions**, so `SUM() OVER ()` only sees the 3 Sales rows. To get the true company share, compute the window in a CTE over all rows and filter afterwards. This is a classic trick question.

### Count and compare within a group
```sql
SELECT emp_name, salary,
       COUNT(*) OVER (PARTITION BY salary) AS same_salary_count     -- find duplicates/ties
FROM employees;
```

---

## 7. ⭐ Frames: ROWS vs RANGE, and the default-frame trap

The **frame** decides which rows, relative to the current one, the function sees.
```
ROWS BETWEEN <start> AND <end>

<start>/<end> can be:
  UNBOUNDED PRECEDING   first row of the partition
  n PRECEDING           n rows before
  CURRENT ROW
  n FOLLOWING           n rows after
  UNBOUNDED FOLLOWING   last row of the partition
```
| Frame | Meaning | Use |
|---|---|---|
| `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` | start → current | Running total |
| `ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` | 7 rows ending here | 7-day moving average |
| `ROWS BETWEEN 1 PRECEDING AND 1 FOLLOWING` | 3 rows centred here | Smoothing |
| `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING` | the whole partition | FIRST/LAST_VALUE, totals |

### ROWS vs RANGE
- **ROWS** counts **physical rows**.
- **RANGE** groups **rows with the same ORDER BY value** (peers) together.

```sql
-- Running total ordered by salary: Ravi and Meena tie at 120000
SELECT emp_name, salary,
       SUM(salary) OVER (ORDER BY salary DESC ROWS  BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS rows_total,
       SUM(salary) OVER (ORDER BY salary DESC RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS range_total
FROM employees
WHERE dept_id = 1;
```
| emp_name | salary | rows_total | range_total |
|---|---|---|---|
| Asha | 150000 | 150000 | 150000 |
| Ravi | 120000 | 270000 | **390000** |
| Meena | 120000 | 390000 | 390000 |
| Karthik | 90000 | 480000 | 480000 |

With RANGE, Ravi's total already includes Meena, because they are peers (same salary).

### ⚠️ The default-frame trap
**If you write ORDER BY without a frame, the default is `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`.**

Consequences:
1. Running totals over tied ORDER BY values jump (as above). Use `ROWS` explicitly, or add a tie-breaker to ORDER BY.
2. `LAST_VALUE(x) OVER (ORDER BY y)` returns the **current row's value** (or its last peer's), because the frame ends at the current row. Use `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING`.

**Rule: for running calculations, always write the frame explicitly with ROWS.**

---

## 8. Practical patterns (preview of [15-interview-patterns.md](15-interview-patterns.md))

| Problem | Window technique |
|---|---|
| Remove duplicates, keep the latest | `ROW_NUMBER() OVER (PARTITION BY key ORDER BY updated_at DESC) = 1` |
| Nth highest salary | `DENSE_RANK() OVER (ORDER BY salary DESC) = N` |
| Top N per group | `ROW_NUMBER / DENSE_RANK … PARTITION BY group` ≤ N |
| Month-over-month growth | `LAG(revenue) OVER (ORDER BY month)` |
| Running total / YTD | `SUM() OVER (PARTITION BY year ORDER BY month ROWS UNBOUNDED PRECEDING)` |
| Consecutive streaks | `date - ROW_NUMBER()` (gaps and islands) |
| Sessionization | `LAG` → new-session flag → running `SUM` of flags |
| First/last event per user | `FIRST_VALUE` / `ROW_NUMBER` |
| Compare to the group average | `AVG() OVER (PARTITION BY …)` |

---

## 9. Across databases

| Feature | PostgreSQL | MySQL | SQL Server | Oracle | Spark / Databricks | Snowflake | BigQuery | Hive |
|---|---|---|---|---|---|---|---|---|
| Window functions | ✅ 8.4+ | ✅ **8.0+ only** | ✅ 2012+ (full) | ✅ | ✅ | ✅ | ✅ | ✅ 0.11+ |
| `QUALIFY` | ❌ | ❌ | ❌ | ❌ | ✅ | ✅ | ✅ | ❌ |
| Named `WINDOW w AS (…)` | ✅ | ✅ | ✅ (2022+) | ✅ (21c+) | ✅ | ❌ | ✅ | ✅ |
| `IGNORE NULLS` in LAG / FIRST_VALUE | ❌ | ❌ | ✅ (2022+) | ✅ | ✅ | ✅ | ✅ | via 2nd argument: `LAST_VALUE(x, true)` |

> **MySQL 5.7 has no window functions.** If an interviewer says "MySQL 5.7", the expected answer uses variables (`@rn := @rn + 1`) or self joins.

**`IGNORE NULLS`** is very useful for **forward-filling** missing values:
```sql
-- Snowflake / Spark / Oracle / BigQuery: carry the last known price forward
SELECT d, LAST_VALUE(price IGNORE NULLS) OVER (ORDER BY d ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS price_filled
FROM daily_prices;
```

### PySpark equivalent (you'll use this in the course)
```python
from pyspark.sql import Window, functions as F

w = Window.partitionBy("dept_id").orderBy(F.col("salary").desc())
df = (employees
      .withColumn("rn",   F.row_number().over(w))
      .withColumn("rnk",  F.dense_rank().over(w))
      .withColumn("prev_salary", F.lag("salary").over(w))
      .withColumn("dept_avg", F.avg("salary").over(Window.partitionBy("dept_id")))
      .withColumn("running", F.sum("salary").over(w.rowsBetween(Window.unboundedPreceding, Window.currentRow))))
top2 = df.filter("rnk <= 2")
```
> **Performance note (Spark):** a window with `PARTITION BY` shuffles the data by that key. A window **without** PARTITION BY moves **all data to one executor**, which is fine for small tables and an OOM risk on big ones. Spark warns: "No Partition Defined for Window operation!"

---

## Common mistakes
1. Filtering on a window function in WHERE
2. Non-deterministic ROW_NUMBER (no tie-breaker) used for dedup
3. Relying on the default RANGE frame for running totals with ties
4. LAST_VALUE without a full frame
5. Using RANK when the question wants DENSE_RANK (or the other way round). Ask: "Should ties create gaps?"
6. Forgetting that WHERE runs before the window (percent-of-total on filtered data)
7. A window without PARTITION BY on huge Spark tables

## Interview questions
1. What's the difference between ROW_NUMBER, RANK and DENSE_RANK? Show the output for tied values.
2. How is a window function different from GROUP BY?
3. Find the 2nd highest salary in each department.
4. What does `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` mean?
5. What's the default window frame, and why does it matter?
6. How would you calculate a 7-day moving average?
7. How do you filter on a window function result? What is QUALIFY?
8. How do you remove duplicates keeping the latest record?
9. How would you compute month-over-month growth %?
10. Why might LAST_VALUE return unexpected results?

## Try it yourself (answers in [17-solutions.md](17-solutions.md#10-window-functions))
1. Number the orders of each customer in date order (1st order, 2nd order…).
2. For each employee, show the difference between their salary and the highest salary in their department.
3. Show each customer's first order date and first order amount on every order row.
4. Show a running count of customers by signup date.
5. For each order, show the customer's cumulative spend up to and including that order.
6. Rank products by total quantity sold (non-cancelled orders), with ties sharing a rank.

**Next:** [11-set-operations-and-pivot.md](11-set-operations-and-pivot.md)

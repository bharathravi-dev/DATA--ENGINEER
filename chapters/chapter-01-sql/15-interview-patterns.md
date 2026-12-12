# 15: SQL Interview Patterns ⭐

> Most SQL interview questions are variations of about a dozen **patterns**. Learn to **recognise the pattern** from the question's wording, and you can solve problems you've never seen.

## How to approach any SQL interview question
1. **Clarify:** ask about ties, NULLs, duplicates, and the expected output columns and order.
2. **Find the grain:** what does one row of the output represent? (one per customer? per month?)
3. **Recognise the pattern** (the table below).
4. **Build in steps with CTEs:** say each step out loud.
5. **Check edge cases:** an empty group, ties, NULLs, the first/last row (LAG gives NULL).
6. **Mention performance** if asked: indexes, partitions, avoiding correlated subqueries.

## Pattern recognition table
| If the question says… | Pattern | Key tool |
|---|---|---|
| "Nth highest / second highest" | [P1 Nth value](#p1-nth-highest-value) | `DENSE_RANK` |
| "Top N per / highest in each" | [P2 Top N per group](#p2-top-n-per-group) | `ROW_NUMBER`/`DENSE_RANK` + `PARTITION BY` |
| "Duplicates / latest record / keep one" | [P3 Dedup](#p3-find-and-remove-duplicates) | `ROW_NUMBER` / `GROUP BY HAVING` |
| "Never / not / without / missing" | [P4 Anti-join](#p4-anti-join-x-without-y) | `NOT EXISTS` / `LEFT JOIN IS NULL` |
| "Both X and Y / X but not Y" | [P5 Set conditions](#p5-did-x-and-y--did-x-but-not-y) | Conditional aggregation in `HAVING` |
| "Consecutive / streak / in a row" | [P6 Gaps & islands](#p6-gaps-and-islands-consecutive-streaks) | `date - ROW_NUMBER()` |
| "Compared to previous / growth / change" | [P7 Period-over-period](#p7-period-over-period-growth) | `LAG` |
| "Running / cumulative / YTD / moving average" | [P8 Running totals](#p8-running-totals-ytd-moving-averages) | `SUM() OVER (ROWS …)` |
| "% of total / share / contribution" | [P9 Percent of total](#p9-percent-of-total) | `SUM() OVER ()` |
| "Session / inactivity / gap > X minutes" | [P10 Sessionization](#p10-sessionization) | `LAG` + flag + running `SUM` |
| "Retention / returned / active again" | [P11 Retention & cohorts](#p11-retention--cohorts) | Self join on user + period |
| "Hierarchy / reports to / tree" | [P12 Hierarchy](#p12-hierarchies) | Recursive CTE / self join |
| "Pivot / one column per…" | [P13 Pivot](#p13-pivot) | `SUM(CASE …)` |
| "Median / percentile" | [P14 Median](#p14-median--percentiles) | `PERCENTILE_CONT` / row numbers |
| "Each day even if no data" | [P15 Fill missing dates](#p15-fill-missing-dates) | Date series + `LEFT JOIN` |

---

## P1: Nth highest value
*"Find the 2nd highest salary."*
```sql
-- ✅ Best answer: DENSE_RANK (handles ties correctly)
WITH r AS (
  SELECT salary, DENSE_RANK() OVER (ORDER BY salary DESC) AS rnk
  FROM employees
)
SELECT DISTINCT salary FROM r WHERE rnk = 2;      -- 120000
```
**Alternatives an interviewer may ask for:**
```sql
-- Without window functions
SELECT MAX(salary) FROM employees WHERE salary < (SELECT MAX(salary) FROM employees);

-- With LIMIT/OFFSET (PostgreSQL/MySQL); TOP/OFFSET-FETCH in SQL Server
SELECT DISTINCT salary FROM employees ORDER BY salary DESC LIMIT 1 OFFSET 1;

-- Correlated (generic N): salaries with exactly N-1 distinct higher salaries
SELECT DISTINCT salary FROM employees e1
WHERE 1 = (SELECT COUNT(DISTINCT salary) FROM employees e2 WHERE e2.salary > e1.salary);   -- N = 2
```
**Follow-ups:**
- *"Return NULL if it doesn't exist"* → `SELECT (SELECT DISTINCT salary FROM r WHERE rnk = 10) AS result;`
- *"Why DENSE_RANK, not RANK?"* → with Ravi and Meena tied at 120000, RANK skips 3, so "3rd highest" via RANK = 3 returns nothing.
- *"Nth highest per department"* → add `PARTITION BY dept_id` (that's P2).

---

## P2: Top N per group
*"Top 2 earners in each department."*
```sql
WITH r AS (
  SELECT emp_name, dept_id, salary,
         DENSE_RANK() OVER (PARTITION BY dept_id ORDER BY salary DESC) AS rnk
  FROM employees
  WHERE dept_id IS NOT NULL
)
SELECT dept_id, emp_name, salary FROM r WHERE rnk <= 2 ORDER BY dept_id, salary DESC;
```
| dept_id | emp_name | salary |
|---|---|---|
| 1 | Asha | 150000 |
| 1 | Ravi | 120000 |
| 1 | Meena | 120000 |
| 2 | Priya | 110000 |
| 2 | Divya | 75000 |
| 3 | Suresh | 65000 |

**Clarify:** "If there's a tie at #2, include both?" → yes: `DENSE_RANK`/`RANK`; exactly 2 rows: `ROW_NUMBER` with a tie-breaker.
**Variants:** latest order per customer, most expensive product per category, highest-scoring player per team.

---

## P3: Find and remove duplicates
```sql
-- 1. FIND exact duplicates
SELECT customer_id, city, updated_at, COUNT(*) AS copies
FROM customer_updates
GROUP BY customer_id, city, updated_at
HAVING COUNT(*) > 1;
-- (2, Mumbai, 2026-01-05 12:00:00, 2)

-- 2. KEEP the latest row per key (the most common pipeline task)
WITH r AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY updated_at DESC) AS rn
  FROM customer_updates
)
SELECT customer_id, city, updated_at FROM r WHERE rn = 1;
-- 1 Mysore · 2 Mumbai · 3 Coimbatore
```
**3. DELETE duplicates in place: per database**
| Database | Approach |
|---|---|
| PostgreSQL | `DELETE FROM t a USING t b WHERE a.ctid > b.ctid AND a.k = b.k …` (ctid = physical row id) |
| SQL Server | `WITH d AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY k ORDER BY ts DESC) rn FROM t) DELETE FROM d WHERE rn > 1;` (you can delete through a CTE!) |
| Oracle | `DELETE FROM t WHERE ROWID NOT IN (SELECT MIN(ROWID) FROM t GROUP BY k);` |
| MySQL | `DELETE t1 FROM t t1 JOIN t t2 ON t1.k = t2.k AND t1.id > t2.id;` (needs a unique id) |
| Databricks / Snowflake / BigQuery | Rewrite: `CREATE OR REPLACE TABLE t AS SELECT … QUALIFY ROW_NUMBER() OVER (PARTITION BY k ORDER BY ts DESC) = 1;` |

**Interview follow-up:** *"How do you prevent duplicates in the first place?"* → idempotent loads (MERGE on the business key), dedupe in staging, data-quality uniqueness checks.

---

## P4: Anti-join (X without Y)
*"Customers who never ordered", "departments with no employees", "products never sold".*
```sql
SELECT c.customer_name
FROM customers c
WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id);   -- Farhan
```
Always mention the **NOT IN + NULL trap** (see [05-null-handling.md](05-null-handling.md#7--the-not-in-trap-the-most-famous-null-question)).

---

## P5: "Did X and Y" / "did X but not Y"
*"Customers who bought a Laptop but never a Desk."*
```sql
SELECT c.customer_name
FROM customers c
JOIN orders o       ON o.customer_id = c.customer_id
JOIN order_items oi ON oi.order_id   = o.order_id
JOIN products p     ON p.product_id  = oi.product_id
GROUP BY c.customer_name
HAVING SUM(CASE WHEN p.product_name = 'Laptop' THEN 1 ELSE 0 END) > 0
   AND SUM(CASE WHEN p.product_name = 'Desk'   THEN 1 ELSE 0 END) = 0;
-- Deepa
```
**The trick:** group by the entity, then express each condition as a count in HAVING.
- "Bought both" → both counts `> 0`
- "Bought exactly these 2 products" → `COUNT(DISTINCT p.product_name) = 2` AND both `> 0`
- "Bought from every category" → `COUNT(DISTINCT p.category) = (SELECT COUNT(DISTINCT category) FROM products)` (this is **relational division**)

---

## P6: Gaps and islands (consecutive streaks)
*"Users who logged in on 3+ consecutive days."*

**The trick:** for consecutive dates, `date − row_number` is **constant**. That constant identifies the "island".
```
user 1   login_date  rn   login_date - rn
         03-01        1   02-28  ┐
         03-02        2   02-28  ├ island A (3 days)
         03-03        3   02-28  ┘
         03-05        4   03-01  ┐ island B (2 days)
         03-06        5   03-01  ┘
```
```sql
WITH d AS (
  SELECT DISTINCT user_id, login_date FROM logins                 -- dedupe same-day logins
),
g AS (
  SELECT user_id, login_date,
         login_date - CAST(ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY login_date) AS INT) AS grp
  FROM d
)
SELECT user_id, MIN(login_date) AS streak_start, MAX(login_date) AS streak_end, COUNT(*) AS days
FROM g
GROUP BY user_id, grp
HAVING COUNT(*) >= 3
ORDER BY user_id;
```
| user_id | streak_start | streak_end | days |
|---|---|---|---|
| 1 | 2026-03-01 | 2026-03-03 | 3 |
| 3 | 2026-03-02 | 2026-03-05 | 4 |

Date minus integer by database: PostgreSQL `d - n`, Spark `DATE_SUB(d, n)`, SQL Server `DATEADD(day, -n, d)`, Snowflake `DATEADD(day, -n, d)`, BigQuery `DATE_SUB(d, INTERVAL n DAY)`, Oracle `d - n`, MySQL `DATE_SUB(d, INTERVAL n DAY)`.

**Variants:** longest streak per user (`MAX(days)`), consecutive months with sales, seats next to each other, **missing ids** (the gaps: `LEAD(id) - id > 1`), and status islands such as "periods when a server was DOWN". For non-date values, use `ROW_NUMBER() OVER (ORDER BY ts) - ROW_NUMBER() OVER (PARTITION BY status ORDER BY ts)`.

---

## P7: Period-over-period growth
*"Month-over-month revenue growth %."*
```sql
WITH m AS (
  SELECT DATE_TRUNC('month', order_date)::date AS month, SUM(amount) AS revenue
  FROM orders
  WHERE status <> 'CANCELLED'
  GROUP BY 1
)
SELECT month, revenue,
       LAG(revenue) OVER (ORDER BY month) AS prev_revenue,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month))
             / NULLIF(LAG(revenue) OVER (ORDER BY month), 0), 2) AS growth_pct
FROM m
ORDER BY month;
```
| month | revenue | prev_revenue | growth_pct |
|---|---|---|---|
| 2026-01-01 | 61600 | NULL | NULL |
| 2026-02-01 | 31000 | 61600 | -49.68 |
| 2026-03-01 | 80600 | 31000 | 160.00 |

**Watch out:** a month with **no sales** is missing entirely, so LAG compares with the wrong month. Fill missing months first (P15). Year-over-year: `LAG(revenue, 12)` on a complete monthly series, or join on `month - INTERVAL '1 year'`.

---

## P8: Running totals, YTD, moving averages
```sql
WITH m AS (
  SELECT DATE_TRUNC('month', order_date)::date AS month, SUM(amount) AS revenue
  FROM orders WHERE status <> 'CANCELLED' GROUP BY 1
)
SELECT month, revenue,
       SUM(revenue) OVER (ORDER BY month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_total,
       SUM(revenue) OVER (PARTITION BY EXTRACT(YEAR FROM month) ORDER BY month
                          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)              AS ytd,
       ROUND(AVG(revenue) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 0) AS moving_avg_3m
FROM m
ORDER BY month;
```
**Always write `ROWS`** (see the default-frame trap in [10](10-window-functions.md#7--frames-rows-vs-range-and-the-default-frame-trap)).

---

## P9: Percent of total
```sql
SELECT p.category,
       SUM(p.price * oi.quantity) AS revenue,
       ROUND(100.0 * SUM(p.price * oi.quantity) / SUM(SUM(p.price * oi.quantity)) OVER (), 1) AS pct
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id AND o.status <> 'CANCELLED'
JOIN products p ON p.product_id = oi.product_id
GROUP BY p.category;
```
| category | revenue | pct |
|---|---|---|
| Electronics | 123200 | 71.1 |
| Furniture | 50000 | 28.9 |

**Note the `SUM(SUM(x)) OVER ()`:** a window over an aggregate. The inner SUM is per group; the outer window SUM adds up all the groups. This is a common "aha" moment in interviews.

---

## P10: Sessionization
*"Split clickstream events into sessions; a new session starts after 30 minutes of inactivity."*
```sql
-- Assume a table events(user_id, event_time)
WITH flagged AS (
  SELECT user_id, event_time,
         CASE WHEN LAG(event_time) OVER (PARTITION BY user_id ORDER BY event_time) IS NULL
                OR event_time - LAG(event_time) OVER (PARTITION BY user_id ORDER BY event_time) > INTERVAL '30 minutes'
              THEN 1 ELSE 0 END AS new_session
  FROM events
),
sessions AS (
  SELECT user_id, event_time,
         SUM(new_session) OVER (PARTITION BY user_id ORDER BY event_time
                                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS session_no
  FROM flagged
)
SELECT user_id, session_no, MIN(event_time) AS session_start, MAX(event_time) AS session_end, COUNT(*) AS events
FROM sessions
GROUP BY user_id, session_no;
```
**The general pattern** ("flag the change, then take a running sum of the flags") also solves: grouping consecutive identical statuses, counting price changes, and building SCD2 versions from a change log.

---

## P11: Retention & cohorts
*"Of the users active in January, what % were active again in February?"*
```sql
WITH monthly AS (
  SELECT DISTINCT customer_id, DATE_TRUNC('month', order_date)::date AS month
  FROM orders WHERE status <> 'CANCELLED'
)
SELECT a.month AS month,
       COUNT(DISTINCT a.customer_id) AS active,
       COUNT(DISTINCT b.customer_id) AS retained_next_month,
       ROUND(100.0 * COUNT(DISTINCT b.customer_id) / COUNT(DISTINCT a.customer_id), 1) AS retention_pct
FROM monthly a
LEFT JOIN monthly b
  ON b.customer_id = a.customer_id
 AND b.month = a.month + INTERVAL '1 month'
GROUP BY a.month
ORDER BY a.month;
```
| month | active | retained_next_month | retention_pct |
|---|---|---|---|
| 2026-01-01 | 2 | 2 | 100.0 |
| 2026-02-01 | 2 | 1 | 50.0 |
| 2026-03-01 | 3 | 0 | 0.0 |

**Cohort analysis:** assign each customer the month of their first order (`MIN(month) OVER (PARTITION BY customer_id)`), then count the active customers per cohort per "months since first order".

---

## P12: Hierarchies
- **One level** (employee → manager): a self join (see [08](08-joins.md#26-self-join-a-table-joined-to-itself))
- **Any depth** (all reports under a manager, the full path, the level): a recursive CTE (see [09](09-subqueries-and-ctes.md#6-recursive-ctes))
```sql
-- Everyone under Priya (direct + indirect)
WITH RECURSIVE reports AS (
  SELECT emp_id, emp_name FROM employees WHERE manager_id = 105
  UNION ALL
  SELECT e.emp_id, e.emp_name FROM employees e JOIN reports r ON e.manager_id = r.emp_id
)
SELECT emp_name FROM reports;     -- Arjun, Divya, Lakshmi
```

---

## P13: Pivot
*"Show order counts per customer with one column per status."*
```sql
SELECT customer_id,
       SUM(CASE WHEN status = 'DELIVERED' THEN 1 ELSE 0 END) AS delivered,
       SUM(CASE WHEN status = 'SHIPPED'   THEN 1 ELSE 0 END) AS shipped,
       SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END) AS cancelled
FROM orders
GROUP BY customer_id
ORDER BY customer_id;
```
More in [11-set-operations-and-pivot.md](11-set-operations-and-pivot.md).

---

## P14: Median & percentiles
```sql
-- PostgreSQL / Oracle / Snowflake
SELECT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY salary) AS median_salary FROM employees;   -- 90000

-- Portable approach without percentile functions (works in MySQL 8)
WITH r AS (
  SELECT salary,
         ROW_NUMBER() OVER (ORDER BY salary) AS rn,
         COUNT(*) OVER () AS cnt
  FROM employees
)
SELECT AVG(salary) AS median_salary
FROM r
WHERE rn IN (FLOOR((cnt + 1) / 2.0), CEIL((cnt + 1) / 2.0));
```
| Database | Median |
|---|---|
| PostgreSQL, Oracle, Snowflake | `PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY x)` |
| SQL Server | `PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY x) OVER ()` (window form only) |
| Oracle, Snowflake, Databricks | `MEDIAN(x)` |
| Spark / Databricks | `PERCENTILE(x, 0.5)`, `PERCENTILE_APPROX(x, 0.5)` |
| BigQuery | `PERCENTILE_CONT(x, 0.5) OVER ()`, `APPROX_QUANTILES(x, 2)[OFFSET(1)]` |
| MySQL | The ROW_NUMBER approach above |

`PERCENTILE_CONT` interpolates between values; `PERCENTILE_DISC` returns an actual value from the data.

---

## P15: Fill missing dates
*"Daily login counts, including days with zero logins."*
```sql
SELECT d::date AS day, COUNT(l.user_id) AS logins
FROM GENERATE_SERIES(DATE '2026-03-01', DATE '2026-03-07', INTERVAL '1 day') AS d
LEFT JOIN logins l ON l.login_date = d::date
GROUP BY d
ORDER BY d;
```
Date series by database: PostgreSQL `GENERATE_SERIES`, Spark `EXPLODE(SEQUENCE(start, end, INTERVAL 1 DAY))`, BigQuery `UNNEST(GENERATE_DATE_ARRAY(start, end))`, Snowflake `GENERATOR` + `DATEADD`, SQL Server 2022 `GENERATE_SERIES(0, 6)` + `DATEADD`, otherwise a recursive CTE or a permanent **calendar (date dimension) table**. The calendar table is the standard warehouse solution (Chapter 4).

---

## More classic questions (practice these)
| Question | Hint |
|---|---|
| Employees earning more than their manager | Self join |
| Department with the highest average salary | GROUP BY + ORDER BY + LIMIT, or RANK |
| Customers whose every order was delivered | `HAVING SUM(CASE WHEN status <> 'DELIVERED' THEN 1 ELSE 0 END) = 0` |
| Second order of each customer | `ROW_NUMBER() … = 2` |
| Days between the 1st and 2nd purchase | `LEAD` or ROW_NUMBER + a self join |
| Swap male/female values in a column | `UPDATE t SET g = CASE g WHEN 'M' THEN 'F' ELSE 'M' END` |
| Cumulative distinct users by day | `MIN(date)` per user (first seen), then a running count |
| Rows where the value increased 3 times in a row | `LAG` 1 and 2, compare |
| Each customer's share of their city's revenue | `SUM() OVER (PARTITION BY city)` |
| Find the overlapping bookings | Self join: `a.start < b.end AND b.start < a.end AND a.id < b.id` |
| Friend requests acceptance rate | Two counts + a safe division |
| Products bought together (market basket) | Self join `order_items` on order_id with `a.product_id < b.product_id`, then count pairs |

---

## Interview-day checklist
- [ ] Restate the question and ask about ties, NULLs and duplicates
- [ ] State the grain of the output
- [ ] Build in CTE steps and narrate them
- [ ] Use explicit `ROWS` frames and deterministic tie-breakers
- [ ] Handle division by zero (`NULLIF`) and integer division (`100.0`)
- [ ] Mention how you'd test it (row counts, a known example)
- [ ] Offer an alternative (window vs subquery) and discuss performance

**Next:** [16-exercises.md](16-exercises.md)

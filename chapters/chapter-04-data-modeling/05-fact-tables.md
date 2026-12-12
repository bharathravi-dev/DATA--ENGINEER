# 05: Fact Tables

## What you'll learn
- The four types of fact table: **transaction**, **periodic snapshot**, **accumulating snapshot** and **factless**
- Measure types: **additive**, **semi-additive** and **non-additive**, and how to aggregate each one correctly
- Design rules for fact tables (keys, degenerate dimensions, nulls, units)
- Building each type in SQL

> **Setup:** run this block first. It rebuilds the small star schema from [file 04](04-dimensional-modeling-basics.md) on top of [Chapter 1's data](../chapter-01-sql/sample-data/postgresql.sql).
```sql
CREATE SCHEMA IF NOT EXISTS dw;
CREATE TABLE dw.dim_date AS
SELECT TO_CHAR(d, 'YYYYMMDD')::INT AS date_key, d::DATE AS full_date, TO_CHAR(d, 'YYYY-MM') AS year_month
FROM GENERATE_SERIES(DATE '2026-01-01', DATE '2026-12-31', INTERVAL '1 day') AS d;
CREATE TABLE dw.dim_customer (customer_key SERIAL PRIMARY KEY, customer_id INT, customer_name TEXT, city TEXT);
INSERT INTO dw.dim_customer (customer_id, customer_name, city)
  SELECT customer_id, customer_name, city FROM customers ORDER BY customer_id;
CREATE TABLE dw.dim_product (product_key SERIAL PRIMARY KEY, product_id INT, product_name TEXT, category TEXT);
INSERT INTO dw.dim_product (product_id, product_name, category)
  SELECT product_id, product_name, category FROM products ORDER BY product_id;
CREATE TABLE dw.fact_sales AS
SELECT d.date_key, c.customer_key, p.product_key, o.order_id, o.status AS order_status,
       oi.quantity, pr.price AS unit_price, oi.quantity * pr.price AS sales_amount
FROM order_items oi
JOIN orders o ON o.order_id = oi.order_id
JOIN products pr ON pr.product_id = oi.product_id
JOIN dw.dim_date d ON d.full_date = o.order_date
JOIN dw.dim_customer c ON c.customer_id = o.customer_id
JOIN dw.dim_product p ON p.product_id = oi.product_id;
```

---

## 1. The four fact table types

| Type | One row = | Rows are… | Example | Typical questions |
|---|---|---|---|---|
| **Transaction** | One event at one instant | Inserted once, never updated | An order line, a payment, a click | "How much did we sell?" |
| **Periodic snapshot** | The state of something at regular intervals | Inserted per period (day/month) | Account balance per day; stock per product per store per day | "What was the balance / stock level at the end of each month?" |
| **Accumulating snapshot** | One process instance with **milestones** | **Updated** as milestones happen | An order's lifecycle (placed → shipped → delivered); a loan application | "How long does each stage take? Where are things stuck?" |
| **Factless** | An event or a coverage relationship **with no measures** | Inserted | Student attendance, logins, which products were on promotion | "How many / which happened (or didn't happen)?" |

---

## 2. Transaction fact tables

The most common type: one row per business event, at the atomic grain. `dw.fact_sales` (one row per order line) is a transaction fact.
- **Insert-only**: an event never changes after it happens. Corrections arrive as new events (a return, a reversal), or as a controlled restatement.
- Can be **huge** (billions of rows), so partition or cluster by date.
- **Sparse**: a row exists only when something happened (no sale → no row).

```sql
SELECT COUNT(*) AS lines, COUNT(DISTINCT order_id) AS orders, SUM(sales_amount) AS revenue
FROM dw.fact_sales WHERE order_status <> 'CANCELLED';
```
| lines | orders | revenue |
|---|---|---|
| 11 | 7 | 173200 |

---

## 3. Periodic snapshot fact tables

**One row per entity per period**, **dense** (a row exists even when nothing happened), so you can answer "what was the state at the end of each period?" without replaying every transaction.
```sql
-- Grain: one row per customer per month
CREATE TABLE dw.fact_customer_month AS
WITH months AS (
  SELECT GENERATE_SERIES(DATE '2026-01-01', DATE '2026-03-01', INTERVAL '1 month')::DATE AS month_start
),
monthly AS (
  SELECT f.customer_key, DATE_TRUNC('month', d.full_date)::DATE AS month_start,
         COUNT(DISTINCT f.order_id) AS orders, SUM(f.sales_amount) AS revenue
  FROM dw.fact_sales f JOIN dw.dim_date d ON d.date_key = f.date_key
  WHERE f.order_status <> 'CANCELLED'
  GROUP BY 1, 2
)
SELECT TO_CHAR(m.month_start, 'YYYYMMDD')::INT AS month_key,
       c.customer_key,
       COALESCE(x.orders, 0)  AS orders,                         -- additive
       COALESCE(x.revenue, 0) AS revenue,                        -- additive
       SUM(COALESCE(x.revenue, 0)) OVER (PARTITION BY c.customer_key ORDER BY m.month_start)
                             AS cumulative_revenue               -- SEMI-additive (a balance)
FROM months m
CROSS JOIN dw.dim_customer c                                     -- dense: every customer, every month
LEFT JOIN monthly x ON x.customer_key = c.customer_key AND x.month_start = m.month_start;

SELECT c.customer_name, s.revenue, s.cumulative_revenue
FROM dw.fact_customer_month s JOIN dw.dim_customer c USING (customer_key)
WHERE s.month_key = 20260301
ORDER BY c.customer_name;
```
| customer_name | revenue | cumulative_revenue |
|---|---|---|
| Anil | 7000 | 79800 |
| Bhavna | 0 | 19800 |
| Chetan | 12800 | 12800 |
| Deepa | 60800 | 60800 |
| Farhan | 0 | 0 |

Real-world periodic snapshots: **daily account balances** (banking), **daily inventory on hand** per product and warehouse, **monthly subscription status** per customer (MRR), daily open-ticket counts.

### ⚠️ Semi-additive measures
`cumulative_revenue` (like an account balance or a stock level) **can be summed across customers, but not across time**:
```sql
SELECT c.customer_name,
       SUM(s.cumulative_revenue) AS wrong_sum_over_months,
       MAX(s.cumulative_revenue) FILTER (WHERE s.month_key = 20260301) AS correct_end_of_period
FROM dw.fact_customer_month s JOIN dw.dim_customer c USING (customer_key)
WHERE c.customer_name = 'Anil'
GROUP BY c.customer_name;
```
| customer_name | wrong_sum_over_months | correct_end_of_period |
|---|---|---|
| Anil | 213400 | 79800 |

Across time, take the **last** value of the period (or an average balance), never the sum.

---

## 4. Accumulating snapshot fact tables

**One row per process instance** (an order, a claim, a loan application), with **one date column per milestone**. The row is **updated** each time a milestone happens. This is the only fact type that is routinely updated.
```sql
-- Source: lifecycle events from the order system
CREATE TABLE order_events (order_id INT, event TEXT, event_date DATE);
INSERT INTO order_events VALUES
  (1, 'PLACED', '2026-01-05'), (1, 'SHIPPED', '2026-01-06'), (1, 'DELIVERED', '2026-01-08'),
  (3, 'PLACED', '2026-02-03'), (3, 'SHIPPED', '2026-02-04'), (3, 'DELIVERED', '2026-02-07'),
  (4, 'PLACED', '2026-02-15'), (4, 'CANCELLED', '2026-02-15'),
  (7, 'PLACED', '2026-03-10'), (7, 'SHIPPED', '2026-03-11');

-- Grain: one row per order (its whole lifecycle)
CREATE TABLE dw.fact_order_fulfilment (
  order_id         INT PRIMARY KEY,
  placed_date      DATE,
  shipped_date     DATE,
  delivered_date   DATE,
  cancelled_date   DATE,
  days_to_ship     INT,
  days_to_deliver  INT,
  current_stage    TEXT
);

-- The refresh is an UPSERT: rerun it whenever new events arrive (idempotent)
INSERT INTO dw.fact_order_fulfilment
SELECT order_id, placed, shipped, delivered, cancelled,
       shipped - placed, delivered - placed,
       CASE WHEN cancelled IS NOT NULL THEN 'CANCELLED' WHEN delivered IS NOT NULL THEN 'DELIVERED'
            WHEN shipped IS NOT NULL THEN 'SHIPPED' ELSE 'PLACED' END
FROM (
  SELECT order_id,
         MIN(event_date) FILTER (WHERE event = 'PLACED')    AS placed,
         MIN(event_date) FILTER (WHERE event = 'SHIPPED')   AS shipped,
         MIN(event_date) FILTER (WHERE event = 'DELIVERED') AS delivered,
         MIN(event_date) FILTER (WHERE event = 'CANCELLED') AS cancelled
  FROM order_events GROUP BY order_id
) e
ON CONFLICT (order_id) DO UPDATE SET
  shipped_date = EXCLUDED.shipped_date, delivered_date = EXCLUDED.delivered_date,
  cancelled_date = EXCLUDED.cancelled_date, days_to_ship = EXCLUDED.days_to_ship,
  days_to_deliver = EXCLUDED.days_to_deliver, current_stage = EXCLUDED.current_stage;

SELECT order_id, placed_date, shipped_date, delivered_date, days_to_ship, days_to_deliver, current_stage
FROM dw.fact_order_fulfilment ORDER BY order_id;
```
| order_id | placed_date | shipped_date | delivered_date | days_to_ship | days_to_deliver | current_stage |
|---|---|---|---|---|---|---|
| 1 | 2026-01-05 | 2026-01-06 | 2026-01-08 | 1 | 3 | DELIVERED |
| 3 | 2026-02-03 | 2026-02-04 | 2026-02-07 | 1 | 4 | DELIVERED |
| 4 | 2026-02-15 | NULL | NULL | NULL | NULL | CANCELLED |
| 7 | 2026-03-10 | 2026-03-11 | NULL | 1 | NULL | SHIPPED |

Two days later, order 7 is delivered. The **same row is updated**:
```sql
INSERT INTO order_events VALUES (7, 'DELIVERED', '2026-03-13');
INSERT INTO dw.fact_order_fulfilment
SELECT order_id, placed, shipped, delivered, cancelled, shipped - placed, delivered - placed,
       CASE WHEN cancelled IS NOT NULL THEN 'CANCELLED' WHEN delivered IS NOT NULL THEN 'DELIVERED'
            WHEN shipped IS NOT NULL THEN 'SHIPPED' ELSE 'PLACED' END
FROM (SELECT order_id,
             MIN(event_date) FILTER (WHERE event = 'PLACED') AS placed,
             MIN(event_date) FILTER (WHERE event = 'SHIPPED') AS shipped,
             MIN(event_date) FILTER (WHERE event = 'DELIVERED') AS delivered,
             MIN(event_date) FILTER (WHERE event = 'CANCELLED') AS cancelled
      FROM order_events GROUP BY order_id) e
ON CONFLICT (order_id) DO UPDATE SET
  delivered_date = EXCLUDED.delivered_date, days_to_deliver = EXCLUDED.days_to_deliver,
  current_stage = EXCLUDED.current_stage;

SELECT current_stage, COUNT(*) AS orders, ROUND(AVG(days_to_deliver), 2) AS avg_days_to_deliver
FROM dw.fact_order_fulfilment GROUP BY current_stage ORDER BY current_stage;
```
| current_stage | orders | avg_days_to_deliver |
|---|---|---|
| CANCELLED | 1 | NULL |
| DELIVERED | 3 | 3.33 |

Real-world accumulating snapshots: order fulfilment, insurance claims (filed → assessed → approved → paid), loan origination, hiring pipelines (applied → interviewed → offered → joined), support tickets. They answer **"where is everything right now, and how long does each stage take?"**
In a lakehouse, the refresh is a Delta `MERGE` on the process key (file 11).

---

## 5. Factless fact tables

A fact table **with no numeric measures**: the row itself is the fact, and you **count** rows.
### Event tracking
```sql
-- Grain: one row per user per login day
CREATE TABLE dw.fact_login AS
SELECT DISTINCT d.date_key, l.user_id
FROM logins l JOIN dw.dim_date d ON d.full_date = l.login_date;

SELECT d.full_date, COUNT(*) AS users_logged_in
FROM dw.fact_login f JOIN dw.dim_date d USING (date_key)
GROUP BY d.full_date ORDER BY d.full_date;
```
| full_date | users_logged_in |
|---|---|
| 2026-03-01 | 2 |
| 2026-03-02 | 2 |
| 2026-03-03 | 3 |
| 2026-03-04 | 1 |
| 2026-03-05 | 2 |
| 2026-03-06 | 1 |

Other examples: student attendance (student, class, date), course enrollments, an employee's eligibility for a benefit.

### Coverage ("what did NOT happen")
Transaction facts only contain things that happened. To find what **didn't** happen, compare against the full **set of possibilities**: a coverage table, or the dimension itself:
```sql
-- Products with no (non-cancelled) sales in February 2026
SELECT p.product_name
FROM dw.dim_product p
WHERE NOT EXISTS (
  SELECT 1 FROM dw.fact_sales f JOIN dw.dim_date d ON d.date_key = f.date_key
  WHERE f.product_key = p.product_key AND d.year_month = '2026-02' AND f.order_status <> 'CANCELLED')
ORDER BY p.product_name;
```
| product_name |
|---|
| Laptop |
| Mouse |

A classic **coverage factless fact** is `fact_promotion_coverage(date_key, product_key, store_key)`: which products were *on promotion* in which stores. Anti-joining it with sales answers "which promoted products didn't sell?"

---

## 6. ⭐ Additive, semi-additive and non-additive measures

| Type | Can be summed across… | Examples | How to aggregate |
|---|---|---|---|
| **Additive** | **All** dimensions | sales_amount, quantity, cost, clicks | `SUM` |
| **Semi-additive** | Some dimensions, **not time** | Account balance, inventory level, headcount, cumulative totals | `SUM` across entities; across time take the period-end value (or `AVG`) |
| **Non-additive** | **No** dimension | Unit price, ratios and percentages (margin %, conversion rate), averages, distinct counts | Recompute from additive parts: `SUM(a) / SUM(b)`, `COUNT(DISTINCT …)` at the needed level |

**Store the additive components, not the ratio.** Store `revenue` and `cost`, and compute `margin % = SUM(revenue − cost) / SUM(revenue)` at query time. An average of per-row percentages is wrong.

A grain-related example, average order value:
```sql
SELECT ROUND(SUM(sales_amount) * 1.0 / COUNT(DISTINCT order_id), 2) AS avg_order_value,
       ROUND(AVG(sales_amount), 2)                                  AS avg_line_value_not_aov
FROM dw.fact_sales WHERE order_status <> 'CANCELLED';
```
| avg_order_value | avg_line_value_not_aov |
|---|---|
| 24742.86 | 15745.45 |

`AVG(sales_amount)` averages **lines**, but the question was about **orders**. Recompute the ratio from additive parts at the right grain.

---

## 7. Fact table design rules

| Rule | Why |
|---|---|
| Declare the grain in the table comment/docs | Prevents mixed-grain misuse |
| Columns are **foreign keys to dimensions** + **measures** + degenerate dimensions (order_id, invoice number) | Descriptions belong in dimensions |
| Use **surrogate keys** of the dimensions, not natural keys (file 06) | Supports SCD Type 2 history and unknown members |
| **Never NULL foreign keys**: point to an "Unknown" dimension row (key `-1`) | Inner joins don't silently drop facts (file 06) |
| Measures in **consistent units** (one currency, or the amount plus a currency key; quantities in base units) | Sums make sense |
| Store **additive components** (amount, cost, discount, tax) rather than derived ratios | Correct aggregation |
| Nullable measures: NULL = "not applicable/unknown", 0 = "measured zero" | Averages stay correct |
| Partition/cluster by the main date | Pruning (file 13) |
| Add audit columns: `_loaded_at`, `_batch_id`, `_source` | Lineage, debugging, reprocessing |

---

## Common mistakes
1. Summing a semi-additive balance over time
2. Storing percentages or averages instead of their components
3. Updating transaction facts in place instead of recording corrections as new events
4. Sparse snapshots (missing rows when nothing happened, so "balance = 0" and "no data" look the same)
5. Accumulating snapshots without a clear process key, or without handling the "cancelled" path
6. NULL foreign keys in facts

## Interview questions
1. Name and explain the types of fact tables, with an example of each.
2. What is a factless fact table? Give two use cases.
3. Additive vs semi-additive vs non-additive measures?
4. How do you aggregate an account balance across months?
5. Which fact type is updated after it's inserted, and why?
6. How would you model an insurance claim's lifecycle?
7. How do you find products that didn't sell during a promotion?

## Try it yourself (answers in [18-solutions.md](18-solutions.md#05-fact-tables))
1. Classify each as transaction / periodic snapshot / accumulating snapshot / factless: (a) daily stock per warehouse, (b) card swipes, (c) students attending lectures, (d) a mortgage application's stages, (e) monthly active subscriptions.
2. Classify each measure as additive / semi-additive / non-additive: quantity sold, account balance, discount %, number of distinct customers, temperature, revenue.
3. Using `dw.fact_customer_month`, compute each customer's **average monthly revenue** over Jan–Mar.
4. Add a `returned_date` milestone to the fulfilment design. Which columns and stage logic change?

**Next:** [06-dimension-tables.md](06-dimension-tables.md)

# 04: Dimensional Modeling Basics ⭐

> The most important file in this chapter. Dimensional modeling (Ralph Kimball) is the standard way to model data for analytics, and the basis of most "Gold" layers.
> The SQL builds a small star schema in schema `dw` from [Chapter 1's practice data](../chapter-01-sql/sample-data/postgresql.sql) (PostgreSQL).

## What you'll learn
- Facts vs dimensions, explained with everyday questions
- ⭐ **Grain**: the single most important decision
- Star schema vs snowflake schema
- Kimball's 4-step design process
- Building and querying a star schema in SQL
- The enterprise bus matrix and conformed dimensions

---

## 1. Facts and dimensions

Every business question has the same shape:

> "Show me **revenue** and **quantity** … **by month**, **by product category** and **by customer city**."

| Part of the question | Name | Stored in |
|---|---|---|
| revenue, quantity (numbers you add up) | **Measures / facts** | **Fact table** |
| month, category, city (the "by" words: how you filter and group) | **Dimension attributes** | **Dimension tables** |

- A **fact table** records **business events** (measurements): an order line, a payment, a page view, a shipment. It's long and narrow: **many rows**, mostly **keys and numbers**.
- A **dimension table** describes the **who, what, where, when, why and how** of those events: customer, product, store, date, channel. It's short and wide: **fewer rows**, many **descriptive text columns**.

```
                     ┌───────────────┐
                     │   dim_date    │  date_key, full_date, month, quarter, year, is_weekend…
                     └───────┬───────┘
┌───────────────┐   ┌────────┴────────┐   ┌───────────────┐
│ dim_customer  ├───┤   fact_sales    ├───┤  dim_product  │
│ customer_key  │   │ date_key   (FK) │   │ product_key   │
│ name, city…   │   │ customer_key(FK)│   │ name,category │
└───────────────┘   │ product_key(FK) │   └───────────────┘
                    │ order_id  (DD)  │   DD = degenerate dimension (file 06)
                    │ quantity        │
                    │ sales_amount    │
                    └─────────────────┘
       A STAR: one fact table in the centre, dimensions around it, one join away
```

---

## 2. ⭐ Grain: declare it first, always

**The grain is the exact meaning of one row in a fact table.**
| Possible grain for sales | One row = |
|---|---|
| Order line (**atomic**) | One product within one order |
| Order | One order (any number of products) |
| Daily product summary | One product on one day |
| Monthly customer summary | One customer in one month |

**Rules:**
1. **Declare the grain in one sentence before choosing any columns:** "One row per order line, i.e. one product in one order."
2. **Every measure and dimension must be true at that grain.** At the order-line grain you can have `product_key`. At the order grain you can't (which product?).
3. **Prefer the most atomic grain** the source provides. You can always aggregate up (line → order → day → month), but you can't drill down from a summary into detail that was never stored.
4. **Never mix grains in one fact table** (e.g. order lines and order totals in the same table), or sums double count.

**The classic grain bug**, also seen in Chapter 1 (file 08, fan-out): putting the **order-level** `amount` on every **order line** row. The order total gets summed once per line. Order 1 (2 lines × 60,800) would show as 121,600.

---

## 3. Kimball's 4-step design process

| Step | Question | Our example |
|---|---|---|
| **1. Choose the business process** | Which activity generates the events? | Selling products (orders) |
| **2. Declare the grain** | What is one fact row? | One row per **order line** |
| **3. Identify the dimensions** | How do people describe and filter the events? | Date, customer, product (+ order id as a degenerate dimension, order status) |
| **4. Identify the facts** | What numbers are measured at this grain? | quantity, unit_price, sales_amount |

Say these four steps out loud in every design interview, in this order.

---

## 4. Build the star schema

### Dimensions
```sql
CREATE SCHEMA IF NOT EXISTS dw;

-- Date dimension: one row per calendar day (file 06 builds a fuller version)
CREATE TABLE dw.dim_date AS
SELECT TO_CHAR(d, 'YYYYMMDD')::INT        AS date_key,      -- smart key: 20260105
       d::DATE                            AS full_date,
       EXTRACT(YEAR FROM d)::INT          AS year,
       EXTRACT(QUARTER FROM d)::INT       AS quarter,
       EXTRACT(MONTH FROM d)::INT         AS month,
       TO_CHAR(d, 'YYYY-MM')              AS year_month,
       TO_CHAR(d, 'FMDay')                AS day_name,
       EXTRACT(ISODOW FROM d) IN (6, 7)   AS is_weekend
FROM GENERATE_SERIES(DATE '2026-01-01', DATE '2026-12-31', INTERVAL '1 day') AS d;

-- Customer dimension (surrogate key + natural key; SCD Type 2 comes in file 07)
CREATE TABLE dw.dim_customer (
  customer_key  SERIAL PRIMARY KEY,         -- surrogate key: owned by the warehouse
  customer_id   INT NOT NULL,               -- natural/business key from the source
  customer_name TEXT,
  city          TEXT
);
INSERT INTO dw.dim_customer (customer_id, customer_name, city)
SELECT customer_id, customer_name, city FROM customers ORDER BY customer_id;

-- Product dimension
CREATE TABLE dw.dim_product (
  product_key  SERIAL PRIMARY KEY,
  product_id   INT NOT NULL,
  product_name TEXT,
  category     TEXT
);
INSERT INTO dw.dim_product (product_id, product_name, category)
SELECT product_id, product_name, category FROM products ORDER BY product_id;

SELECT COUNT(*) AS days, MIN(full_date) AS first_day, MAX(full_date) AS last_day FROM dw.dim_date;
```
| days | first_day | last_day |
|---|---|---|
| 365 | 2026-01-01 | 2026-12-31 |

### The fact table
```sql
-- Grain: one row per order line (one product in one order)
CREATE TABLE dw.fact_sales AS
SELECT d.date_key,
       c.customer_key,
       p.product_key,
       o.order_id,                                -- degenerate dimension (no separate dim table)
       o.status       AS order_status,
       oi.quantity,
       pr.price       AS unit_price,              -- see the note below
       oi.quantity * pr.price AS sales_amount
FROM order_items oi
JOIN orders o           ON o.order_id = oi.order_id
JOIN products pr        ON pr.product_id = oi.product_id
JOIN dw.dim_date d      ON d.full_date = o.order_date
JOIN dw.dim_customer c  ON c.customer_id = o.customer_id
JOIN dw.dim_product p   ON p.product_id = oi.product_id;

SELECT COUNT(*) AS fact_rows, SUM(sales_amount) AS total_sales FROM dw.fact_sales;
```
| fact_rows | total_sales |
|---|---|
| 12 | 180200 |

> **Note:** the source has no price per order line, so we use the product's list price. In a real system you'd take the **price actually charged** on the order line (file 02, section 4). Facts store what happened at transaction time.

**Check the grain** right after building a fact. The key that defines the grain must be unique:
```sql
SELECT order_id, product_key, COUNT(*) FROM dw.fact_sales
GROUP BY order_id, product_key HAVING COUNT(*) > 1;
```
(No rows: the grain holds.)

---

## 5. Querying a star schema

Every question becomes the same pattern: **join the fact to the dimensions you need, filter on dimension attributes, group by them, aggregate the measures.**
```sql
-- Revenue by month and category (excluding cancelled orders)
SELECT d.year_month, p.category, SUM(f.sales_amount) AS revenue
FROM dw.fact_sales f
JOIN dw.dim_date d    ON d.date_key = f.date_key
JOIN dw.dim_product p ON p.product_key = f.product_key
WHERE f.order_status <> 'CANCELLED'
GROUP BY d.year_month, p.category
ORDER BY d.year_month, p.category;
```
| year_month | category | revenue |
|---|---|---|
| 2026-01 | Electronics | 61600 |
| 2026-02 | Furniture | 31000 |
| 2026-03 | Electronics | 61600 |
| 2026-03 | Furniture | 19000 |

```sql
-- Revenue by customer city
SELECT c.city, SUM(f.sales_amount) AS revenue
FROM dw.fact_sales f
JOIN dw.dim_customer c ON c.customer_key = f.customer_key
WHERE f.order_status <> 'CANCELLED'
GROUP BY c.city
ORDER BY revenue DESC;
```
| city | revenue |
|---|---|
| Bangalore | 79800 |
| Hyderabad | 60800 |
| Mumbai | 19800 |
| Chennai | 12800 |

```sql
-- Weekend vs weekday revenue: trivial because the date dimension pre-computes is_weekend
SELECT CASE WHEN d.is_weekend THEN 'weekend' ELSE 'weekday' END AS day_type,
       SUM(f.sales_amount) AS revenue
FROM dw.fact_sales f
JOIN dw.dim_date d ON d.date_key = f.date_key
WHERE f.order_status <> 'CANCELLED'
GROUP BY 1
ORDER BY 1;
```
| day_type | revenue |
|---|---|
| weekday | 99600 |
| weekend | 73600 |

Compare that with the normalized source: revenue by city would need `order_items → orders → customers` plus `products`, and weekday logic written into every query. **The star schema puts business-friendly attributes one join away, and makes every query look the same**, which is exactly what BI tools (Power BI, Tableau, Looker) are designed for.

---

## 6. Star vs snowflake schema

In a **snowflake** schema, dimensions are **normalized** into sub-dimensions:
```
STAR:       fact_sales ──► dim_product(product_key, product_name, category, category_manager)

SNOWFLAKE:  fact_sales ──► dim_product(product_key, product_name, category_key) ──► dim_category(category_key, category, category_manager)
```
```sql
-- Snowflaking the product dimension
CREATE TABLE dw.dim_category AS
SELECT ROW_NUMBER() OVER (ORDER BY category) AS category_key, category
FROM (SELECT DISTINCT category FROM dw.dim_product) c;
CREATE TABLE dw.dim_product_sf AS
SELECT p.product_key, p.product_id, p.product_name, c.category_key
FROM dw.dim_product p JOIN dw.dim_category c ON c.category = p.category;

-- The same "revenue by category" now needs one extra join
SELECT c.category, SUM(f.sales_amount) AS revenue
FROM dw.fact_sales f
JOIN dw.dim_product_sf p ON p.product_key = f.product_key
JOIN dw.dim_category c   ON c.category_key = p.category_key
WHERE f.order_status <> 'CANCELLED'
GROUP BY c.category ORDER BY c.category;
```
| category | revenue |
|---|---|
| Electronics | 123200 |
| Furniture | 50000 |

| | Star | Snowflake |
|---|---|---|
| Dimension design | Denormalized (flat) | Normalized (hierarchies split into tables) |
| Joins per query | Fewer | More |
| Query simplicity and BI friendliness | ✅ Better | Worse |
| Storage | Slightly more (repeated text) | Slightly less |
| Maintaining a shared hierarchy | Repeated in each dim | One place |
| **Recommendation** | **Default choice** | Only when a sub-dimension is large, shared, or changes independently |

On modern columnar engines the repeated text in star dimensions compresses extremely well, so the storage argument for snowflaking has mostly disappeared.

---

## 7. The bus matrix and conformed dimensions

A company has many business processes: **one fact table per process (at its own grain)**, sharing dimensions. The **enterprise bus matrix** plans this:
| Business process (fact table) | Grain | Date | Customer | Product | Store | Employee | Promotion |
|---|---|---|---|---|---|---|---|
| Sales (`fact_sales`) | Order line | ✅ | ✅ | ✅ | ✅ | ✅ (salesperson) | ✅ |
| Returns (`fact_returns`) | Returned item | ✅ | ✅ | ✅ | ✅ | | |
| Inventory (`fact_inventory_daily`) | Product per store per day | ✅ | | ✅ | ✅ | | |
| Payments (`fact_payments`) | Payment transaction | ✅ | ✅ | | | | |
| Web activity (`fact_page_views`) | Page view | ✅ | ✅ | ✅ | | | ✅ |

**Conformed dimensions** are dimensions shared **identically** (same keys, same attribute values) by several fact tables. Because `dim_product` and `dim_date` are conformed, you can compare sales vs returns vs inventory **by the same product and month**, a "drill-across" query:
```sql
-- template (fact_returns isn't built here): drill across two facts via conformed dimensions
WITH s AS (SELECT product_key, SUM(sales_amount) AS sold FROM dw.fact_sales GROUP BY product_key),
     r AS (SELECT product_key, SUM(return_amount) AS returned FROM dw.fact_returns GROUP BY product_key)
SELECT p.product_name, s.sold, COALESCE(r.returned, 0) AS returned
FROM s JOIN dw.dim_product p USING (product_key) LEFT JOIN r USING (product_key);
```
(Aggregate each fact **separately** to the common grain first, then join. Joining two fact tables row-to-row causes a fan-out.)

**Without conformed dimensions**, every team builds its own "customer" or "product" table and the numbers never match. Conformed dimensions are what turns separate data marts into an integrated warehouse.

---

## Common mistakes
1. Not declaring the grain, or mixing grains in one fact table
2. Storing order-level amounts on line-level rows (double counting)
3. Aggregating too early ("we only need daily totals"); later questions need detail
4. Text descriptions in the fact table instead of in dimensions
5. Snowflaking everything out of OLTP habit
6. Joining two fact tables directly
7. Different teams building different versions of the same dimension

## Interview questions
1. What is a fact table? A dimension table? Give examples.
2. What is the grain of a fact table? Why is it so important?
3. Star schema vs snowflake schema?
4. Walk through Kimball's 4-step dimensional design process.
5. What are conformed dimensions? Why do they matter?
6. What is a bus matrix?
7. Why should facts be stored at the most atomic grain?
8. How would you combine sales and returns facts in one report?

## Try it yourself (answers in [18-solutions.md](18-solutions.md#04-dimensional-modeling-basics))
1. State the grain, dimensions and facts for: (a) a supermarket checkout system, (b) a hotel bookings system, (c) a ride-hailing app's trips.
2. Using `dw.fact_sales`, find the revenue per **quarter** and **day name** (non-cancelled).
3. Write a query showing each category's share (%) of total non-cancelled revenue.
4. Someone proposes `fact_orders(order_id, product_key, order_total, quantity)`, with one row per order line and `order_total` repeated on each line. What goes wrong? Show the wrong total with SQL on our data.

**Next:** [05-fact-tables.md](05-fact-tables.md)

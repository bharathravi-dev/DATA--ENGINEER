# 18: Solutions

> ⚠️ Try first, then compare. Modeling questions have several good answers; what matters is a clear grain, sound keys and history handling, and the reasons behind your choices.
> SQL answers were run on PostgreSQL against [Chapter 1's data](../chapter-01-sql/sample-data/postgresql.sql), after the setup block below (which builds the warehouse used by the exercises).

**Contents:** [Setup](#setup) · [Try-it-yourself solutions (files 01–14)](#try-it-yourself-solutions) · [Exercise solutions](#exercise-solutions)

---

## Setup
```sql
CREATE SCHEMA IF NOT EXISTS dw;
CREATE SCHEMA IF NOT EXISTS mart;

CREATE TABLE dw.holidays (holiday_date DATE PRIMARY KEY, holiday_name TEXT);
INSERT INTO dw.holidays VALUES ('2026-01-26', 'Republic Day'), ('2026-08-15', 'Independence Day');

CREATE TABLE dw.dim_date AS
SELECT TO_CHAR(d, 'YYYYMMDD')::INT AS date_key, d::DATE AS full_date, TO_CHAR(d, 'YYYY-MM') AS year_month,
       EXTRACT(QUARTER FROM d)::INT AS calendar_quarter, TO_CHAR(d, 'FMDay') AS day_name,
       CASE WHEN EXTRACT(ISODOW FROM d) IN (6, 7) THEN 'Weekend' ELSE 'Weekday' END AS weekday_flag,
       h.holiday_name IS NOT NULL AS is_holiday
FROM GENERATE_SERIES(DATE '2026-01-01', DATE '2026-12-31', INTERVAL '1 day') d
LEFT JOIN dw.holidays h ON h.holiday_date = d::DATE;

CREATE TABLE dw.dim_product AS
SELECT product_id AS product_key, product_id, product_name, category, price AS list_price FROM products;

-- SCD2 customer dimension, rebuilt from the change log (file 07, section 5)
CREATE TABLE dw.dim_customer AS
WITH events AS (
  SELECT customer_id, city, signup_date AS change_date FROM customers
  UNION SELECT customer_id, city, updated_at::DATE FROM customer_updates
), flagged AS (
  SELECT *, LAG(city) OVER (PARTITION BY customer_id ORDER BY change_date) AS prev_city FROM events
), versions AS (
  SELECT customer_id, city, change_date AS valid_from FROM flagged WHERE prev_city IS DISTINCT FROM city
)
SELECT ROW_NUMBER() OVER (ORDER BY v.customer_id, v.valid_from)::INT AS customer_key,
       v.customer_id, c.customer_name, v.city, v.valid_from,
       COALESCE(LEAD(v.valid_from) OVER w, DATE '9999-12-31') AS valid_to,
       LEAD(v.valid_from) OVER w IS NULL AS is_current
FROM versions v JOIN customers c USING (customer_id)
WINDOW w AS (PARTITION BY v.customer_id ORDER BY v.valid_from);

-- Sales fact: order-line grain, customer version as of the order date
CREATE TABLE dw.fact_sales AS
SELECT d.date_key, c.customer_key, oi.product_id AS product_key, o.order_id, o.status AS order_status,
       oi.quantity, p.price AS unit_price, oi.quantity * p.price AS sales_amount
FROM order_items oi
JOIN orders o ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id
JOIN dw.dim_date d ON d.full_date = o.order_date
JOIN dw.dim_customer c ON c.customer_id = o.customer_id
                      AND o.order_date >= c.valid_from AND o.order_date < c.valid_to;

-- Monthly customer snapshot (file 05), keyed by the natural customer id
CREATE TABLE dw.fact_customer_month AS
WITH months AS (SELECT GENERATE_SERIES(DATE '2026-01-01', DATE '2026-03-01', INTERVAL '1 month')::DATE AS m),
rev AS (SELECT c.customer_id, DATE_TRUNC('month', d.full_date)::DATE AS m, SUM(f.sales_amount) AS revenue
        FROM dw.fact_sales f JOIN dw.dim_date d USING (date_key) JOIN dw.dim_customer c USING (customer_key)
        WHERE f.order_status <> 'CANCELLED' GROUP BY 1, 2)
SELECT TO_CHAR(months.m, 'YYYYMMDD')::INT AS month_key, cu.customer_id, COALESCE(rev.revenue, 0) AS revenue
FROM months CROSS JOIN customers cu LEFT JOIN rev ON rev.customer_id = cu.customer_id AND rev.m = months.m;

-- Org closure table (file 08)
CREATE TABLE dw.bridge_org AS
WITH RECURSIVE closure AS (
  SELECT emp_id AS ancestor_id, emp_id AS descendant_id, 0 AS depth FROM employees
  UNION ALL SELECT c.ancestor_id, e.emp_id, c.depth + 1 FROM closure c JOIN employees e ON e.manager_id = c.descendant_id
) SELECT * FROM closure;

-- One Big Table (file 10)
CREATE TABLE mart.obt_sales AS
SELECT o.order_id, o.order_date, TO_CHAR(o.order_date, 'YYYY-MM') AS order_month, o.status AS order_status,
       c.customer_id, c.customer_name, c.city AS customer_city, p.category, oi.quantity * p.price AS sales_amount
FROM order_items oi JOIN orders o USING (order_id) JOIN customers c USING (customer_id) JOIN products p USING (product_id);

SELECT (SELECT COUNT(*) FROM dw.dim_customer) AS customer_versions, (SELECT COUNT(*) FROM dw.fact_sales) AS fact_rows;
```
| customer_versions | fact_rows |
|---|---|
| 8 | 12 |

---

# Try-it-yourself solutions

## 01 Why Data Modeling
1. **Processes:** ordering (questions: orders per restaurant per hour; average basket value; repeat-customer rate), delivery (average delivery time by area; late-delivery %; partner utilisation), payments (payment-method mix; failed-payment rate; refunds), ratings (average restaurant rating by cuisine; rating vs delivery time; partners with low ratings).
2. Conceptual model: `Customer —places→ Order ←receives— Restaurant`; `Order —contains→ Menu Item (many-to-many via order lines)`; `Restaurant —offers→ Menu Item`; `Delivery Partner —delivers→ Order`.
3. (a) "Sales by customer city for last year": customers who moved get last year's sales reported under their new city. (b) "Revenue by customer segment over time": customers upgraded to Premium this month make Premium look like it had high revenue all year.

## 02 ER Modeling and Normalization
1. 3NF: `students(student_id, student_name)`, `instructors(instructor_name PK or instructor_id, instructor_office)`, `courses(course_id, course_title, instructor_id)`, `enrollments(student_id, course_id, grade)` with PK `(student_id, course_id)`. (This assumes one instructor per course; if instructors vary per term, add a `course_offering` entity.)
2. **Update:** changing a course title means updating every enrollment row. **Insert:** a new course can't be stored until a student enrolls. **Delete:** deleting a course's last enrollment loses the course title and the instructor's office.
3. Entities: AUTHOR, BOOK, PUBLISHER, MEMBER, LOAN. `AUTHOR >|──|< BOOK` via `book_author(author_id, book_id)`; `PUBLISHER ||──o< BOOK`; `MEMBER ||──o< LOAN >o──|| BOOK` (a loan is an associative entity with `loan_date`, `due_date`, `return_date`).
```sql
SELECT o.order_id, c.customer_name, COUNT(DISTINCT oi.product_id) AS products
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
JOIN order_items oi ON oi.order_id = o.order_id
GROUP BY o.order_id, c.customer_name ORDER BY o.order_id;
```
| order_id | customer_name | products |
|---|---|---|
| 1 | Anil | 2 |
| 2 | Bhavna | 1 |
| 3 | Anil | 1 |
| 4 | Chetan | 1 |
| 5 | Bhavna | 2 |
| 6 | Deepa | 2 |
| 7 | Anil | 1 |
| 8 | Chetan | 2 |

4. **Two joins**, because the customer's name lives in `customers` and the product lines in `order_items`. Normalization spreads facts across tables.

## 03 Warehouse Lake Lakehouse
1. **Bronze:** `shop_orders_raw`, `shop_order_items_raw`, `shop_customers_raw`, `shop_customer_updates_raw`, `shop_products_raw` (as received, plus ingestion metadata). **Silver:** `orders`, `order_items` (typed, deduped), `customers_history` (SCD2), `products`. **Gold:** `dim_date`, `dim_customer`, `dim_product`, `fact_sales`, `agg_sales_monthly`.
2. **Silver (the integration layer):** standardise and match the records (deterministic rules like email/phone, or fuzzy matching), create a **master customer key** (with a cross-reference table mapping each source id to it), and build a **conformed `dim_customer`** in Gold from it.
3. ELT on Databricks: the raw data stays in Bronze (reprocess any time); transformations use elastic Spark/SQL compute next to the data; there's no separate ETL server to license and scale; everything is version-controlled SQL/Python (dbt, Asset Bundles) instead of GUI SSIS packages; and it unifies batch and streaming.

## 04 Dimensional Modeling Basics
1. (a) Supermarket: grain = one row per item scanned per receipt line; dims = date, time, store, product, cashier, promotion, payment method, receipt number (degenerate); facts = quantity, sales amount, discount, cost. (b) Hotel: one row per room-night booked; dims = stay date, booking date (role-playing), hotel, room type, guest, channel, rate plan; facts = room revenue, nights (= 1), taxes. (c) Ride-hailing: one row per trip (see [file 16, case 1](16-design-case-studies.md#case-1-ride-hailing-uberola-style)).
```sql
SELECT d.calendar_quarter, d.day_name, SUM(f.sales_amount) AS revenue
FROM dw.fact_sales f JOIN dw.dim_date d USING (date_key)
WHERE f.order_status <> 'CANCELLED'
GROUP BY d.calendar_quarter, d.day_name ORDER BY revenue DESC, d.day_name;
```
| calendar_quarter | day_name | revenue |
|---|---|---|
| 1 | Sunday | 73600 |
| 1 | Monday | 61600 |
| 1 | Friday | 19000 |
| 1 | Tuesday | 19000 |

```sql
SELECT p.category, ROUND(100.0 * SUM(f.sales_amount) / SUM(SUM(f.sales_amount)) OVER (), 1) AS pct
FROM dw.fact_sales f JOIN dw.dim_product p USING (product_key)
WHERE f.order_status <> 'CANCELLED'
GROUP BY p.category ORDER BY p.category;
```
| category | pct |
|---|---|
| Electronics | 71.1 |
| Furniture | 28.9 |

```sql
SELECT (SELECT SUM(o.amount) FROM order_items oi JOIN orders o USING (order_id)) AS wrong_total_order_total_per_line,
       (SELECT SUM(amount) FROM orders) AS correct_total;
```
| wrong_total_order_total_per_line | correct_total |
|---|---|
| 333600 | 180200 |

4. The order-level `order_total` repeats on each line, so summing it counts multi-line orders several times (333,600 instead of 180,200). Fix: keep only line-level measures in a line-grain fact, or put the order totals in a separate order-grain fact.

## 05 Fact Tables
1. (a) Periodic snapshot (b) transaction (c) factless (d) accumulating snapshot (e) periodic snapshot.
2. Quantity sold: additive · account balance: semi-additive · discount %: non-additive · number of distinct customers: non-additive (recompute it with COUNT DISTINCT at the needed level) · temperature: non-additive (average it; summing it is meaningless) · revenue: additive.
```sql
SELECT c.customer_name, ROUND(AVG(s.revenue), 2) AS avg_monthly_revenue
FROM dw.fact_customer_month s JOIN customers c USING (customer_id)
GROUP BY c.customer_name ORDER BY c.customer_name;
```
| customer_name | avg_monthly_revenue |
|---|---|
| Anil | 26600.00 |
| Bhavna | 6600.00 |
| Chetan | 4266.67 |
| Deepa | 20266.67 |
| Farhan | 0.00 |

4. Add `returned_date` and `days_to_return` (returned_date − delivered_date), with a `RETURNED` stage checked before `DELIVERED` in the CASE (returned implies it was delivered). Optionally add a `return_reason_key` (a dimension).

## 06 Dimension Tables
```sql
SELECT COUNT(*) AS business_days_jan_2026
FROM dw.dim_date
WHERE year_month = '2026-01' AND weekday_flag = 'Weekday' AND NOT is_holiday;
```
| business_days_jan_2026 |
|---|
| 21 |

1. The column itself: `ALTER TABLE dw.dim_date ADD COLUMN is_business_day BOOLEAN; UPDATE dw.dim_date SET is_business_day = (weekday_flag = 'Weekday' AND NOT is_holiday);`. January has 22 weekdays, minus Republic Day (Monday 26th) = 21.
```sql
CREATE TABLE dw.dim_product_u AS SELECT product_key, product_id, product_name FROM dw.dim_product;
INSERT INTO dw.dim_product_u VALUES (-1, NULL, 'Unknown');
SELECT x.order_id, COALESCE(p.product_key, -1) AS product_key
FROM (VALUES (9, 99)) AS x(order_id, product_id)
LEFT JOIN dw.dim_product_u p ON p.product_id = x.product_id;
```
| order_id | product_key |
|---|---|
| 9 | -1 |

3. Role-playing: `dim_airport` as **departure airport** and **arrival airport**; `dim_date` as **scheduled departure date** and **actual departure date** (plus `dim_time` as scheduled and actual departure time, if you track the time of day).
4. 4 payment methods × 2 first-order values × 2 devices = **16 rows**.

## 07 Slowly Changing Dimensions
```sql
SELECT customer_id, city FROM dw.dim_customer
WHERE DATE '2026-02-20' >= valid_from AND DATE '2026-02-20' < valid_to
ORDER BY customer_id;
```
| customer_id | city |
|---|---|
| 1 | Mysore |
| 2 | Mumbai |
| 3 | Madurai |
| 4 | Hyderabad |
| 5 | Pune |

```sql
ALTER TABLE dw.dim_customer ADD COLUMN email TEXT;
UPDATE dw.dim_customer SET email = 'chetan@new-mail.com' WHERE customer_id = 3;      -- Type 1: ALL versions
SELECT COUNT(*) AS versions_updated FROM dw.dim_customer WHERE email = 'chetan@new-mail.com';
```
| versions_updated |
|---|
| 3 |

3. The normal load would expire the **current** Coimbatore version (from 2026-03-01) with valid_to = 2026-02-15, which is **before** its valid_from, giving an inverted period, and it would insert Salem as the "current" city. The fix: treat it as a late-arriving change: insert Salem as a version **between** Madurai and Coimbatore (Madurai's valid_to becomes 02-15; Salem runs 02-15 → 03-01), or simply rebuild that customer's history from the full change log (section 5), then re-run the point-in-time fact lookup for affected orders (order 4 on 02-15 would now map to Salem).
```sql
SELECT customer_id, 'not exactly one current version' AS problem
FROM dw.dim_customer GROUP BY customer_id HAVING COUNT(*) FILTER (WHERE is_current) <> 1
UNION ALL
SELECT a.customer_id, 'overlapping periods'
FROM dw.dim_customer a JOIN dw.dim_customer b
  ON a.customer_id = b.customer_id AND a.customer_key < b.customer_key
 AND a.valid_from < b.valid_to AND b.valid_from < a.valid_to;
```
(No rows: the dimension is healthy.)

5. `dim_product(product_key, product_id, description, price_tier, valid_from, valid_to, is_current)`: the change detection compares **only `price_tier`** to create a new version; `description` changes are applied as a Type 1 update to all versions (or only the current one).

## 08 Advanced Dimensional Patterns
```sql
SELECT e.emp_name, b.depth
FROM dw.bridge_org b JOIN employees e ON e.emp_id = b.descendant_id
WHERE b.ancestor_id = (SELECT emp_id FROM employees WHERE emp_name = 'Ravi') AND b.depth > 0;
```
| emp_name | depth |
|---|---|
| Karthik | 1 |

```sql
SELECT p.product_name, p.price * oi.quantity AS line_amount,
       ROUND(1000.0 * (p.price * oi.quantity) / SUM(p.price * oi.quantity) OVER (), 2) AS allocated_discount
FROM order_items oi JOIN products p USING (product_id)
WHERE oi.order_id = 6 ORDER BY p.product_name;
```
| product_name | line_amount | allocated_discount |
|---|---|---|
| Laptop | 60000 | 986.84 |
| Mouse | 800 | 13.16 |

> ⚠️ Write `1000.0`, not `1000`. `price` and `quantity` are integers, so `1000 * 60000 / 60800` is **integer division** in PostgreSQL, giving `986` and `13`. The allocated amounts would then add up to 999, not 1,000. Spark SQL's `/` always returns a decimal or double, so this trap is specific to PostgreSQL, SQL Server and similar engines.

3. `fact_visit(visit_key, date_key, patient_key, hospital_key, doctor_key, visit_cost)` at one row per visit, plus `bridge_visit_diagnosis(visit_key, diagnosis_key, weight)` and `dim_diagnosis`. Cost by diagnosis = `SUM(visit_cost * weight)` for an allocation that adds up to the total; `SUM(visit_cost)` for "cost of visits involving diagnosis X".
4. `SELECT customer_id FROM dw.dim_customer WHERE is_inferred AND inferred_at < CURRENT_TIMESTAMP - INTERVAL '3 days';`

## 09 Data Vault
1. `hub_product(product_hk, product_id, load_ts, record_source)`; `link_order_product(link_hk, order_hk, product_hk, load_ts, record_source)`; `sat_order_line(link_hk, load_ts, hash_diff, quantity, unit_price, record_source)` (a satellite **on the link**, because quantity describes the relationship); `sat_product_details(product_hk, load_ts, hash_diff, product_name, category, price)`.
2. Add a **new satellite** `sat_customer_crm(customer_hk, load_ts, hash_diff, email, record_source='crm')` on the existing `hub_customer`. If the CRM uses different customer ids, add its keys to the hub (or a `same-as` link mapping CRM ids to shop ids). No existing table changes.
```sql
-- template (needs the dv schema from file 09)
SELECT h.customer_id, s.city, s.load_ts::DATE AS valid_from,
       COALESCE(LEAD(s.load_ts::DATE) OVER (PARTITION BY s.customer_hk ORDER BY s.load_ts), DATE '9999-12-31') AS valid_to
FROM dv.sat_customer_details s JOIN dv.hub_customer h USING (customer_hk)
ORDER BY h.customer_id, s.load_ts;
```

## 10 OBT and Modern Modeling
```sql
SELECT order_month, COUNT(DISTINCT customer_id) AS customers, SUM(sales_amount) AS revenue
FROM mart.obt_sales WHERE order_status <> 'CANCELLED'
GROUP BY order_month ORDER BY order_month;
```
| order_month | customers | revenue |
|---|---|---|
| 2026-01 | 2 | 61600 |
| 2026-02 | 2 | 31000 |
| 2026-03 | 3 | 80600 |

2. **OBT-only:** the customer's city is copied onto every row, so the whole table (or at least all of Anil's rows) must be **rebuilt or updated**, and you must decide whether history changes too (overwriting rewrites the past; keeping it requires storing the city as of each order). **Star + SCD2:** add one new `dim_customer` version; facts are untouched; both "as was" and "as is" stay available. You'd then rebuild the OBT from the star if one is needed.
3. Staging: `stg_shop__orders`, `stg_shop__order_items`, `stg_shop__customers`, `stg_shop__customer_updates`, `stg_shop__products`. Intermediate: `int_order_lines_enriched`, `int_customer_city_history`. Marts: `dim_date`, `dim_customer` (from a snapshot), `dim_product`, `fct_sales`, `agg_sales_monthly`.

## 11 Lakehouse Modeling
```sql
-- Databricks
CREATE TABLE gold.fact_sales (
  date_key INT NOT NULL, customer_key BIGINT NOT NULL, product_key BIGINT NOT NULL,
  order_id INT NOT NULL, order_status STRING, quantity INT, unit_price DECIMAL(12,2), sales_amount DECIMAL(14,2),
  _loaded_at TIMESTAMP,
  CONSTRAINT qty_positive CHECK (quantity > 0),
  CONSTRAINT amount_non_negative CHECK (sales_amount >= 0)
) CLUSTER BY (date_key, customer_key)
COMMENT 'Grain: one row per order line';

-- Databricks: reload one day's slice
INSERT INTO gold.fact_sales REPLACE WHERE date_key = 20260305
SELECT … FROM silver.order_items i JOIN silver.orders o USING (order_id) WHERE o.order_date = DATE'2026-03-05';
```
3. Make the dimension key deterministic, e.g. `customer_key = xxhash64(customer_id, valid_from)`. The fact pipeline joins the order to the **Silver customer history** (or a small "versions" table) on `customer_id` + `order_date BETWEEN valid_from AND valid_to` to find `valid_from`, then computes the same hash, with no lookup against the Gold dimension's identity values. (Some teams instead use the natural key + date and let the semantic layer resolve the version.)

## 12 NoSQL and Other Models
1. `messages_by_conversation`: `PRIMARY KEY ((conversation_id), sent_at, message_id)` with `CLUSTERING ORDER BY (sent_at DESC)` (bucket very active conversations by month); `conversations_by_user`: `PRIMARY KEY ((user_id), last_activity_at, conversation_id)` with a DESC order. Updating `last_activity_at` means delete + insert, because clustering columns can't be updated.
2. Embed comments **only if they're bounded** (e.g. the latest 50 with a count); otherwise store them in a separate `comments` collection referencing `post_id`, because a viral post could exceed the document size limit and updating the comments would rewrite the post document.
3. Raw table `bronze.sensor_readings` (grain: device × reading timestamp; ~8.6B rows/day) → Silver `readings` clustered by `(device_id, reading_ts)`; Gold rollups `agg_device_minute`, `agg_device_hour` (min/max/avg/count); retention: raw for 30 days, hourly for 3 years.

## 13 Modeling for Performance
1. An aggregate (or materialized view) at **day × store** grain (90 days × N stores is tiny), refreshed incrementally; and cluster/partition `fact_sales` by `date_key` (+ `store_key`) so ad-hoc detail queries prune. Optionally cache the dashboard results.
2. `fact_sales`: `DISTKEY(customer_key)` (if it's joined most often to the big customer dim) and `SORTKEY(date_key)`; `dim_customer` (50M rows): `DISTKEY(customer_key)` to co-locate the join; `dim_date`: `DISTSTYLE ALL`.
3. `CLUSTER BY (date_key, region_key)` (or date + store, if region is derived from the store).

## 14 Naming Documentation Contracts
```sql
CREATE TABLE dw.t14 AS SELECT * FROM dw.fact_sales;
COMMENT ON TABLE dw.t14 IS 'Grain: one row per order line (order_id + product). Source: order_items + orders.';
COMMENT ON COLUMN dw.t14.sales_amount IS 'quantity * unit list price, INR, before tax; includes cancelled orders (filter on order_status)';
SELECT obj_description('dw.t14'::regclass) LIKE 'Grain:%' AS documented;
```
| documented |
|---|
| true |

```sql
SELECT customer_id FROM dw.dim_customer
GROUP BY customer_id HAVING COUNT(*) FILTER (WHERE is_current) <> 1;
```
(No rows.)

```sql
SELECT CASE WHEN (SELECT MAX(order_date) FROM orders) - (SELECT MAX(d.full_date) FROM dw.fact_sales f JOIN dw.dim_date d USING (date_key)) <= 2
            THEN 'fresh' ELSE 'STALE' END AS freshness;
```
| freshness |
|---|
| fresh |

---

# Exercise solutions

## A. Grain, fact types & measures
- **A1:** One row per dose administered (patient, medication, date/time, nurse, ward, dose quantity). A transaction fact.
- **A2:** A periodic snapshot: one row per subscriber per day (status), or an aggregate snapshot (one row per day × plan × region with an `active_subscribers` count). Active subscribers is semi-additive over time.
- **A3:** An accumulating snapshot, one row per parcel: `picked_date`, `in_transit_date`, `out_for_delivery_date`, `delivered_date` (+ durations between them and a current stage).
- **A4:** bytes_downloaded: additive · account_balance: semi-additive · conversion_rate: non-additive · inventory_on_hand: semi-additive · number_of_items: additive · average_rating: non-additive (store the rating sum + count).
- **A5:** (a) degenerate (b) role-playing (c) junk (d) conformed.
- **A6:** name: Type 1 · department: Type 2 · date_of_birth: Type 0 (or Type 1 for corrections) · salary_band: Type 2 (or a mini-dimension if it changes often) · personal_email: Type 1.
- **A7:** It mixes grains: `order_total` is order-level, but the rows are lines, so `SUM(order_total)` double counts multi-line orders. Keep `line_amount` only (or move order totals to an order-grain fact).
- **A8:** A factless fact, `fact_attendance(date_key, lecture_key, student_key)`. Attendance rate = attended rows ÷ (enrolled students × lectures held), which needs a coverage table of "expected" attendance (the enrollments × lecture schedule).

## B. SQL on the star schema
```sql
-- B1: top customer per month
WITH m AS (
  SELECT d.year_month, c.customer_name, SUM(f.sales_amount) AS revenue
  FROM dw.fact_sales f JOIN dw.dim_date d USING (date_key) JOIN dw.dim_customer c USING (customer_key)
  WHERE f.order_status <> 'CANCELLED' GROUP BY 1, 2
)
SELECT year_month, customer_name, revenue FROM (
  SELECT *, RANK() OVER (PARTITION BY year_month ORDER BY revenue DESC) AS rk FROM m) x
WHERE rk = 1 ORDER BY year_month;
```
| year_month | customer_name | revenue |
|---|---|---|
| 2026-01 | Anil | 60800 |
| 2026-02 | Bhavna | 19000 |
| 2026-03 | Deepa | 60800 |

```sql
-- B2: as-was vs as-is side by side
WITH as_was AS (
  SELECT c.city, SUM(f.sales_amount) AS rev FROM dw.fact_sales f JOIN dw.dim_customer c USING (customer_key)
  WHERE f.order_status <> 'CANCELLED' GROUP BY c.city
), as_is AS (
  SELECT cur.city, SUM(f.sales_amount) AS rev FROM dw.fact_sales f
  JOIN dw.dim_customer v USING (customer_key)
  JOIN dw.dim_customer cur ON cur.customer_id = v.customer_id AND cur.is_current
  WHERE f.order_status <> 'CANCELLED' GROUP BY cur.city
)
SELECT COALESCE(w.city, i.city) AS city, COALESCE(w.rev, 0) AS revenue_as_was, COALESCE(i.rev, 0) AS revenue_as_is
FROM as_was w FULL OUTER JOIN as_is i ON i.city = w.city
ORDER BY city;
```
| city | revenue_as_was | revenue_as_is |
|---|---|---|
| Bangalore | 72800 | 0 |
| Coimbatore | 12800 | 12800 |
| Hyderabad | 60800 | 60800 |
| Mumbai | 19800 | 19800 |
| Mysore | 7000 | 79800 |

```sql
-- B3: month-over-month growth
WITH m AS (
  SELECT d.year_month, SUM(f.sales_amount) AS revenue
  FROM dw.fact_sales f JOIN dw.dim_date d USING (date_key)
  WHERE f.order_status <> 'CANCELLED' GROUP BY 1
)
SELECT year_month, revenue,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY year_month)) / LAG(revenue) OVER (ORDER BY year_month), 2) AS growth_pct
FROM m ORDER BY year_month;
```
| year_month | revenue | growth_pct |
|---|---|---|
| 2026-01 | 61600 | NULL |
| 2026-02 | 31000 | -49.68 |
| 2026-03 | 80600 | 160.00 |

```sql
-- B4: bought from both categories
SELECT c.customer_name
FROM dw.fact_sales f JOIN dw.dim_customer c USING (customer_key) JOIN dw.dim_product p USING (product_key)
WHERE f.order_status <> 'CANCELLED'
GROUP BY c.customer_name HAVING COUNT(DISTINCT p.category) = 2 ORDER BY 1;
```
| customer_name |
|---|
| Anil |
| Bhavna |
| Chetan |

```sql
-- B5: versions and current city per customer
SELECT customer_id, COUNT(*) AS versions, MAX(city) FILTER (WHERE is_current) AS current_city
FROM dw.dim_customer GROUP BY customer_id ORDER BY customer_id;
```
| customer_id | versions | current_city |
|---|---|---|
| 1 | 2 | Mysore |
| 2 | 1 | Mumbai |
| 3 | 3 | Coimbatore |
| 4 | 1 | Hyderabad |
| 5 | 1 | Pune |

```sql
-- B6: orders per customer version (all statuses), including zero
SELECT c.customer_key, c.city, COUNT(DISTINCT f.order_id) AS orders
FROM dw.dim_customer c LEFT JOIN dw.fact_sales f USING (customer_key)
GROUP BY c.customer_key, c.city ORDER BY c.customer_key;
```
| customer_key | city | orders |
|---|---|---|
| 1 | Bangalore | 2 |
| 2 | Mysore | 1 |
| 3 | Mumbai | 2 |
| 4 | Chennai | 0 |
| 5 | Madurai | 1 |
| 6 | Coimbatore | 1 |
| 7 | Hyderabad | 1 |
| 8 | Pune | 0 |

```sql
-- B7: weekend share of revenue
SELECT ROUND(100.0 * SUM(f.sales_amount) FILTER (WHERE d.weekday_flag = 'Weekend') / SUM(f.sales_amount), 2) AS weekend_pct
FROM dw.fact_sales f JOIN dw.dim_date d USING (date_key) WHERE f.order_status <> 'CANCELLED';
```
| weekend_pct |
|---|
| 42.49 |

```sql
-- B8: lapsed customers (ordered before March, not in March)
SELECT c.customer_name
FROM dw.fact_sales f JOIN dw.dim_date d USING (date_key) JOIN dw.dim_customer c USING (customer_key)
WHERE f.order_status <> 'CANCELLED'
GROUP BY c.customer_id, c.customer_name
HAVING COUNT(*) FILTER (WHERE d.year_month < '2026-03') > 0 AND COUNT(*) FILTER (WHERE d.year_month = '2026-03') = 0
ORDER BY 1;
```
| customer_name |
|---|
| Bhavna |

```sql
-- B9: running revenue
SELECT d.year_month, SUM(f.sales_amount) AS revenue,
       SUM(SUM(f.sales_amount)) OVER (ORDER BY d.year_month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_revenue
FROM dw.fact_sales f JOIN dw.dim_date d USING (date_key)
WHERE f.order_status <> 'CANCELLED' GROUP BY d.year_month ORDER BY d.year_month;
```
| year_month | revenue | running_revenue |
|---|---|---|
| 2026-01 | 61600 | 61600 |
| 2026-02 | 31000 | 92600 |
| 2026-03 | 80600 | 173200 |

```sql
-- B10: customer 360
WITH lines AS (
  SELECT c.customer_id, d.full_date, f.order_id, p.category, f.sales_amount
  FROM dw.fact_sales f JOIN dw.dim_customer c USING (customer_key)
  JOIN dw.dim_date d USING (date_key) JOIN dw.dim_product p USING (product_key)
  WHERE f.order_status <> 'CANCELLED'
), fav AS (
  SELECT DISTINCT ON (customer_id) customer_id, category
  FROM (SELECT customer_id, category, SUM(sales_amount) AS rev FROM lines GROUP BY 1, 2) x
  ORDER BY customer_id, rev DESC
)
SELECT cur.customer_name, cur.city AS current_city,
       MIN(l.full_date) AS first_order, MAX(l.full_date) AS last_order,
       COUNT(DISTINCT l.order_id) AS orders, COALESCE(SUM(l.sales_amount), 0) AS revenue,
       fav.category AS favourite_category
FROM dw.dim_customer cur
LEFT JOIN lines l ON l.customer_id = cur.customer_id
LEFT JOIN fav ON fav.customer_id = cur.customer_id
WHERE cur.is_current
GROUP BY cur.customer_name, cur.city, fav.category
ORDER BY cur.customer_name;
```
| customer_name | current_city | first_order | last_order | orders | revenue | favourite_category |
|---|---|---|---|---|---|---|
| Anil | Mysore | 2026-01-05 | 2026-03-10 | 3 | 79800 | Electronics |
| Bhavna | Mumbai | 2026-01-12 | 2026-02-20 | 2 | 19800 | Furniture |
| Chetan | Coimbatore | 2026-03-22 | 2026-03-22 | 1 | 12800 | Furniture |
| Deepa | Hyderabad | 2026-03-01 | 2026-03-01 | 1 | 60800 | Electronics |
| Farhan | Pune | NULL | NULL | 0 | 0 | NULL |

## C. Design
**C1: Food delivery.** Facts: `fact_order_line` (grain: menu item in an order), `fact_delivery` (accumulating snapshot per order: placed → accepted → picked up → delivered; durations), `fact_partner_daily` (snapshot: online minutes, deliveries, earnings), `fact_rating` (one row per rating). Dimensions: date, time, customer (SCD2 on area and segment), restaurant (SCD2 on cuisine, area, commission tier), menu_item, delivery_partner (SCD2 on vehicle and zone), area/zone (role-playing: restaurant area vs customer area), payment method, a junk order_profile (coupon, scheduled, packaging). Report delivery time = an `AVG(delivered_at − placed_at)` measure from the accumulating snapshot, by restaurant and area.

**C2: SaaS.** `fact_subscription_monthly` (snapshot: customer × month: plan, MRR, seats, status) → MRR movement categories (new, expansion, contraction, churn, reactivation) computed by comparing a customer's MRR with the previous month (LAG). `fact_subscription_event` (upgrade, downgrade, cancel, with delta MRR) as a transaction fact. Dims: customer (SCD2: country, segment, industry), plan (SCD2 on price), date. MRR is semi-additive over time.

**C3: Airline.** `fact_flight_segment_booking` (grain: passenger × flight segment booked: fare, class, taxes), `fact_flight` (one row per scheduled flight: delays, load factor = passengers/seats, computed from counts), `fact_loyalty_miles` (transaction). Dims: date (role-playing: booking date, flight date), airport (role-playing: origin, destination), route, aircraft, fare class, passenger (SCD2 on loyalty tier), channel. On-time % = on-time flights / flights (from the counts).

**C4: University.** `fact_enrollment` (student × course offering × semester: grade points, credits, final grade), `fact_attendance` (factless: student × lecture), `fact_student_semester` (snapshot: GPA, credits, status). Dims: student (SCD2: program, cohort; Type 0 admission year), course, course_offering (semester, instructor), department, date/semester. GPA = SUM(grade points × credits) / SUM(credits) (never an average of GPAs).

**C5: Returns.** `fact_return_line` (grain: returned item; return amount, quantity, reason key) sharing **conformed** `dim_product`, `dim_date`, `dim_customer` (and the `order_id` degenerate dimension) with `fact_sales`. Return rate by product/month = drill-across: aggregate each fact to product × month separately, then join (returned qty / sold qty). The return date and the original sale date are role-playing date keys on the return fact.

**C6: IoT sensors.** 2,000 sites × N sensors × 1,440 readings/day. Bronze/Silver `fact_sensor_reading` (sensor × minute; clustered by `sensor_id, reading_ts`; 30-day retention), Gold `agg_sensor_hourly` (min/max/avg/count) and `agg_site_daily`; `fact_alert` (transaction: threshold breaches, from streaming); dims: sensor (SCD2 on location, calibration), site, date, hour. Real-time alerts come from streaming (watermarks); trends come from the aggregates.

## D. Critique
- **D1:** No dimensions. Customer/product text is repeated on every row, there's no history, no conformed reuse, and no surrogate keys. Fix: split into `dim_customer` (SCD2), `dim_product`, `dim_date` and `fact_sales` with keys and a declared grain; keep a wide OBT only as a convenience view.
- **D2:** Joining on the natural key matches **every version** of the customer, so facts are multiplied (fan-out) and "as was" is impossible. Fix: store the **surrogate key of the version valid at the transaction time** (point-in-time lookup during the load).
- **D3:** Balances are **semi-additive**: summing daily balances over a month is meaningless. Use the month-end snapshot (the last day) or the average daily balance.
- **D4:** Facts silently disappear and the totals don't reconcile. Fix: a left join plus a `-1` unknown member, or an inferred member; monitor the counts.
- **D5:** CTR is **non-additive**, so `AVG(ctr)` weights a 10-impression ad the same as a 1M-impression ad. Store `clicks` and `impressions`; compute `SUM(clicks) / SUM(impressions)`.
- **D6:** Non-conformed dimensions mean three versions of the truth, and the facts can't be compared. Fix: one conformed `dim_customer`, built in the integration layer with a master customer key and a source cross-reference; all facts use it.

---

**Next:** [19: Interview Questions: Data Modeling & Warehousing](19-interview-questions.md)

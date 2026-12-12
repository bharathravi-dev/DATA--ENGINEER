# 06: Dimension Tables

## What you'll learn
- What makes a good dimension: descriptive, flat, business-friendly
- ⭐ Surrogate keys vs natural keys: why warehouses create their own keys (sequences vs hash keys)
- Building a complete **date dimension** (plus fiscal calendars and holidays)
- The **unknown member** (`-1`) pattern for missing or late references
- Special dimensions: **conformed, role-playing, junk, degenerate, outrigger, mini-dimensions**
- Hierarchies inside dimensions

> **Setup:** runs on [Chapter 1's practice data](../chapter-01-sql/sample-data/postgresql.sql) in PostgreSQL.
```sql
CREATE SCHEMA IF NOT EXISTS dw;
```

---

## 1. What makes a good dimension

Dimensions are the **entry points for every query**: the filters, row labels and groupings people use. Design them for people:
| Do | Don't |
|---|---|
| Use clear, business names: `customer_city`, `product_category` | Cryptic source codes: `CUST_CTY_CD` |
| Store **decoded descriptions**: `'Delivered'`, `'Premium customer'` | Make analysts join lookup tables for codes |
| Keep it **flat** (denormalized): product name, category, department in one table | Snowflake into many tables (file 04) |
| Replace NULLs with meaningful values: `'Unknown'`, `'Not applicable'` | Leave NULLs (they vanish from GROUP BYs and filters) |
| Write flags as descriptive values: `is_weekend` → `'Weekend'` / `'Weekday'` (or a boolean plus a label) | Bare `Y/N` or `1/0` everywhere |
| Include **every attribute people group by**, even derived ones (age band, tenure band) | Make every report recompute them |

Dimensions are **wide** (dozens to hundreds of columns are normal) and **much smaller** than facts (thousands to millions of rows).

---

## 2. ⭐ Surrogate keys vs natural keys

| | Natural (business) key | Surrogate key |
|---|---|---|
| What | The id from the source system: `customer_id`, `product_code`, email | A meaningless integer (or hash) **created by the warehouse** |
| Example | `customer_id = 3` | `customer_key = 7` |
| Stable? | Can change, be reused, or collide between sources | Fully controlled by the warehouse |

**Why facts should join on surrogate keys:**
1. **History (SCD Type 2):** one customer can have **several versions** (Chennai → Madurai → Coimbatore). Each version needs its own key, and a fact row points to the version that was valid at transaction time (file 07).
2. **Several sources:** CRM customer `C-001` and shop customer `1` are the same person. The warehouse key unifies them.
3. **Unknown and late members:** you need a key (`-1`) for "customer not found" (section 4).
4. **Performance:** small integer keys make compact, fast joins (compared with long strings or composite keys).
5. **Insulation:** if the source re-numbers or reuses ids, the warehouse history isn't corrupted.

**Always keep the natural key in the dimension too** (as an attribute), so loads can look up surrogate keys and analysts can trace records back to the source.

### Generating surrogate keys
| Method | How | Pros | Cons |
|---|---|---|---|
| **Sequence / identity** | `SERIAL`, `GENERATED ALWAYS AS IDENTITY`, Delta `IDENTITY` | Small integers, simple | Needs a lookup to find the key; Spark/Delta identity values aren't consecutive; awkward for parallel loads |
| **Hash key** | `MD5(source || '|' || natural_key)` (or SHA-256) | Deterministic (the same input always gives the same key), with no lookup needed: facts and dimensions compute it independently and in parallel | Longer (32-character strings / 128-bit), with a theoretical collision risk; a new SCD2 version needs the effective date in the hash |
| **Smart key** | Meaningful values, e.g. `date_key = 20260105` | Readable, easy to partition by | Only sensible for the **date** dimension |

```sql
SELECT MD5('1') AS md5_of_id_1,
       LEFT(MD5('shop|1'), 12) AS short_hash_shop_customer_1;
```
| md5_of_id_1 | short_hash_shop_customer_1 |
|---|---|
| c4ca4238a0b923820dcc509a6f75849b | a6a8bc90c0d6 |

**Hash keys are popular in lakehouses and Data Vault (file 09)**, because Spark jobs can compute keys in parallel without a central sequence. Sequence keys remain common in classic warehouses.

---

## 3. ⭐ The date dimension

Every warehouse has one. Calendar logic (weekends, quarters, fiscal periods, holidays) is computed **once**, in one table, instead of in every query.
```sql
CREATE TABLE dw.holidays (holiday_date DATE PRIMARY KEY, holiday_name TEXT);
INSERT INTO dw.holidays VALUES
  ('2026-01-26', 'Republic Day'), ('2026-08-15', 'Independence Day'), ('2026-10-02', 'Gandhi Jayanti');

CREATE TABLE dw.dim_date AS
SELECT TO_CHAR(d, 'YYYYMMDD')::INT                         AS date_key,
       d::DATE                                             AS full_date,
       EXTRACT(YEAR FROM d)::INT                           AS calendar_year,
       EXTRACT(QUARTER FROM d)::INT                        AS calendar_quarter,
       EXTRACT(MONTH FROM d)::INT                          AS month_number,
       TO_CHAR(d, 'FMMonth')                               AS month_name,
       TO_CHAR(d, 'YYYY-MM')                               AS year_month,
       EXTRACT(DAY FROM d)::INT                            AS day_of_month,
       EXTRACT(ISODOW FROM d)::INT                         AS day_of_week,          -- 1 = Monday
       TO_CHAR(d, 'FMDay')                                 AS day_name,
       EXTRACT(WEEK FROM d)::INT                           AS iso_week,
       CASE WHEN EXTRACT(ISODOW FROM d) IN (6, 7) THEN 'Weekend' ELSE 'Weekday' END AS weekday_flag,
       (d + INTERVAL '1 day')::DATE = DATE_TRUNC('month', d + INTERVAL '1 day')::DATE AS is_month_end,
       -- Indian financial year: April–March. FY2027 = Apr 2026 – Mar 2027
       EXTRACT(YEAR FROM d)::INT + CASE WHEN EXTRACT(MONTH FROM d) >= 4 THEN 1 ELSE 0 END AS fiscal_year,
       ((EXTRACT(MONTH FROM d)::INT + 8) % 12) / 3 + 1     AS fiscal_quarter,       -- Apr–Jun = Q1
       h.holiday_name,
       (h.holiday_date IS NOT NULL)                        AS is_holiday
FROM GENERATE_SERIES(DATE '2026-01-01', DATE '2027-12-31', INTERVAL '1 day') AS d
LEFT JOIN dw.holidays h ON h.holiday_date = d::DATE;

SELECT full_date, day_name, weekday_flag, fiscal_year, fiscal_quarter, holiday_name
FROM dw.dim_date
WHERE full_date IN ('2026-01-26', '2026-03-31', '2026-04-01', '2026-08-15')
ORDER BY full_date;
```
| full_date | day_name | weekday_flag | fiscal_year | fiscal_quarter | holiday_name |
|---|---|---|---|---|---|
| 2026-01-26 | Monday | Weekday | 2026 | 4 | Republic Day |
| 2026-03-31 | Tuesday | Weekday | 2026 | 4 | NULL |
| 2026-04-01 | Wednesday | Weekday | 2027 | 1 | NULL |
| 2026-08-15 | Saturday | Weekend | 2027 | 2 | Independence Day |

```sql
SELECT calendar_quarter, COUNT(*) AS days,
       COUNT(*) FILTER (WHERE weekday_flag = 'Weekend') AS weekend_days,
       COUNT(*) FILTER (WHERE is_month_end) AS month_ends
FROM dw.dim_date WHERE calendar_year = 2026
GROUP BY calendar_quarter ORDER BY calendar_quarter;
```
| calendar_quarter | days | weekend_days | month_ends |
|---|---|---|---|
| 1 | 90 | 26 | 3 |
| 2 | 91 | 26 | 3 |
| 3 | 92 | 26 | 3 |
| 4 | 92 | 26 | 3 |

Tips:
- Generate **10–20 years** (past and future): a few thousand rows is tiny.
- Typical extras: `is_business_day`, `week_start_date`, `same_day_last_year`, retail 4-4-5 calendars, `days_in_month`.
- **Time of day** (hours/minutes) goes in a **separate** `dim_time` (1,440 rows for minutes), not in the date dimension.
- Spark: `SELECT explode(sequence(DATE'2020-01-01', DATE'2035-12-31', INTERVAL 1 DAY)) AS full_date`, then derive the columns.

---

## 4. ⭐ The unknown member: never lose facts

If a fact arrives with a customer that isn't (yet) in the dimension, an **inner join drops the fact**, and revenue silently disappears. Instead, every dimension gets **special rows**, and facts point to them:
| Key | Meaning |
|---|---|
| `-1` | **Unknown**: the reference is missing or invalid |
| `-2` | **Not applicable**: e.g. no promotion was used (optional) |
| `-3` | **Late-arriving**: known id, details not loaded yet (file 08 covers inferred members) |

```sql
CREATE TABLE dw.dim_customer (customer_key INT PRIMARY KEY, customer_id INT, customer_name TEXT, city TEXT);
INSERT INTO dw.dim_customer VALUES (-1, NULL, 'Unknown', 'Unknown');
INSERT INTO dw.dim_customer
  SELECT ROW_NUMBER() OVER (ORDER BY customer_id), customer_id, customer_name, city FROM customers;

-- New orders arrive; one references customer 99, who doesn't exist (yet)
CREATE TABLE stage_orders AS SELECT order_id, customer_id, amount FROM orders;
INSERT INTO stage_orders VALUES (100, 99, 5000);

CREATE TABLE dw.fact_order AS
SELECT s.order_id, COALESCE(c.customer_key, -1) AS customer_key, s.amount
FROM stage_orders s LEFT JOIN dw.dim_customer c ON c.customer_id = s.customer_id;

SELECT c.customer_name, COUNT(*) AS orders, SUM(f.amount) AS amount
FROM dw.fact_order f JOIN dw.dim_customer c ON c.customer_key = f.customer_key
GROUP BY c.customer_name ORDER BY c.customer_name;
```
| customer_name | orders | amount |
|---|---|---|
| Anil | 3 | 79800 |
| Bhavna | 2 | 19800 |
| Chetan | 2 | 19800 |
| Deepa | 1 | 60800 |
| Unknown | 1 | 5000 |

All 185,200 is accounted for; with an inner join, order 100 would have vanished. Monitor how many facts point to `-1`: it's a data-quality signal.

---

## 5. Special kinds of dimensions

### Conformed dimension
The **same** dimension (same keys and values) shared by several fact tables and data marts, e.g. one `dim_product` used by sales, returns and inventory. It enables drill-across reporting (file 04). Building conformed dimensions is the main **integration** work of a warehouse.

### Role-playing dimension
**One physical dimension used in several roles** in the same fact. An order has an order date, a ship date and a delivery date, all pointing to `dim_date`:
```sql
CREATE TABLE dw.fact_shipment (order_id INT, order_date_key INT, ship_date_key INT);
INSERT INTO dw.fact_shipment VALUES (1, 20260105, 20260106), (3, 20260203, 20260204);

-- Views give each role its own clear column names
CREATE VIEW dw.dim_order_date AS SELECT date_key AS order_date_key, full_date AS order_date, day_name AS order_day FROM dw.dim_date;
CREATE VIEW dw.dim_ship_date  AS SELECT date_key AS ship_date_key,  full_date AS ship_date,  day_name AS ship_day  FROM dw.dim_date;

SELECT f.order_id, od.order_day, sd.ship_day
FROM dw.fact_shipment f
JOIN dw.dim_order_date od USING (order_date_key)
JOIN dw.dim_ship_date sd  USING (ship_date_key)
ORDER BY f.order_id;
```
| order_id | order_day | ship_day |
|---|---|---|
| 1 | Monday | Tuesday |
| 3 | Tuesday | Wednesday |

Other examples: flights (departure airport / arrival airport → `dim_airport`), transfers (from account / to account), employees (employee / manager).

### Junk dimension
Several **low-cardinality flags and codes** (status, payment method, gift wrap Y/N, channel) would each make a tiny dimension, or clutter the fact. Combine them into **one junk dimension** holding every combination, and give the fact one key:
```sql
CREATE TABLE dw.dim_order_profile AS
SELECT ROW_NUMBER() OVER (ORDER BY s.status, ch.channel, g.gift_wrap) AS order_profile_key,
       s.status, ch.channel, g.gift_wrap
FROM (VALUES ('DELIVERED'), ('SHIPPED'), ('CANCELLED'), ('PENDING')) AS s(status)
CROSS JOIN (VALUES ('web'), ('app')) AS ch(channel)
CROSS JOIN (VALUES ('Gift wrap'), ('No gift wrap')) AS g(gift_wrap);

SELECT COUNT(*) AS profiles FROM dw.dim_order_profile;
```
| profiles |
|---|
| 16 |

(4 × 2 × 2 combinations. Alternatively, insert only the combinations that actually occur, as they appear.)

### Degenerate dimension
A dimension **key with no dimension table**: the transaction identifiers left in the fact table, such as `order_id`, `invoice_number` or `ticket_id`. All its descriptive attributes have already been spread across other dimensions, but it's still useful for grouping lines into orders, counting distinct orders, and tracing back to the source. `dw.fact_sales.order_id` in file 04 is a degenerate dimension.

### Outrigger
A dimension that references **another** dimension, e.g. `dim_customer.first_purchase_date_key → dim_date`. Acceptable in moderation, though it's a mild form of snowflaking.

### Mini-dimension
For **large** dimensions (say 50M customers) with **rapidly changing** attributes (age band, income band, loyalty tier), SCD Type 2 on the main table would explode its size. Move the volatile attributes into a small **mini-dimension** of band combinations (`dim_customer_profile`: age_band × income_band × tier), and put its key on the fact (and/or on the customer row). History comes from the facts.

### Other terms
| Term | Meaning |
|---|---|
| **Shrunken dimension** | A subset of a dimension's rows and columns at a higher grain (e.g. `dim_month` from `dim_date`, or `dim_category` from `dim_product`) for aggregate facts |
| **Static / reference dimension** | Rarely changing lookups (country, currency) |
| **Audit dimension** | Describes the load (batch id, source file, load time) for lineage |

---

## 6. Hierarchies inside dimensions

Most dimensions contain natural **drill paths**:
| Dimension | Hierarchy (coarse → fine) |
|---|---|
| Date | year → quarter → month → day |
| Product | department → category → subcategory → product |
| Geography | country → state → city → store |
| Organisation | company → division → department → employee |

**Fixed-depth hierarchies** (like the ones above) are simply **columns** in the flat dimension, and BI tools drill through them. **Ragged or variable-depth** hierarchies (org charts, account trees) need special handling: flattening or a bridge table (file 08).

---

## Common mistakes
1. Joining facts to dimensions on natural keys (this breaks history and multi-source integration)
2. No unknown member, so inner joins silently drop facts
3. NULLs and codes in dimension attributes instead of business-friendly descriptions
4. Calculating calendar logic in every query instead of in a date dimension
5. Separate date tables per fact (instead of role-playing one conformed date dimension)
6. Fifteen tiny flag dimensions instead of one junk dimension
7. SCD Type 2 on huge, fast-changing attributes instead of a mini-dimension

## Interview questions
1. What is a surrogate key? Why not just use the source id?
2. Sequence surrogate keys vs hash keys: what are the trade-offs?
3. What goes in a date dimension? Why have one?
4. How do you handle a fact whose dimension member doesn't exist yet?
5. Explain role-playing, junk and degenerate dimensions with examples.
6. What is a conformed dimension?
7. What is a mini-dimension, and when would you use one?
8. How do you represent a fiscal year that starts in April?

## Try it yourself (answers in [18-solutions.md](18-solutions.md#06-dimension-tables))
1. Add `is_business_day` (a weekday and not a holiday) to `dw.dim_date`, and count the business days in January 2026.
2. Write the SQL to add a `-1` "Unknown" row to a `dim_product` and load `order_items` with a product id that doesn't exist.
3. A flight has a departure airport, an arrival airport, a scheduled departure time and an actual departure time. Which role-playing dimensions does the fact table need?
4. Design a junk dimension for an e-commerce order with: payment method (card/UPI/COD/wallet), is_first_order (Y/N), device (mobile/desktop). How many rows does it have?

**Next:** [07-slowly-changing-dimensions.md](07-slowly-changing-dimensions.md)

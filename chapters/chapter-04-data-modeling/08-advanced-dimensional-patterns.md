# 08: Advanced Dimensional Patterns

## What you'll learn
- **Many-to-many** dimensions with **bridge tables** (and the weighting factor that prevents double counting)
- **Hierarchies**: flattening, plus closure (ancestor/descendant) tables for org charts and other variable-depth trees
- **Late-arriving dimensions** (inferred members) and **late-arriving facts**
- **Allocating** header-level facts (shipping, discounts) down to line grain
- **Aggregate tables**, and keeping them consistent with the detail
- Other patterns: multi-currency, header/line facts, slowly changing facts

> **Setup** (PostgreSQL, on [Chapter 1's data](../chapter-01-sql/sample-data/postgresql.sql)):
```sql
CREATE SCHEMA IF NOT EXISTS dw;
CREATE TABLE dw.dim_customer (customer_key INT PRIMARY KEY, customer_id INT UNIQUE, customer_name TEXT, city TEXT,
                              is_inferred BOOLEAN DEFAULT FALSE);
INSERT INTO dw.dim_customer (customer_key, customer_id, customer_name, city)
  SELECT customer_id, customer_id, customer_name, city FROM customers;     -- key = id here, for readability
CREATE TABLE dw.fact_orders AS                                             -- grain: one row per order
  SELECT order_id, order_date, customer_id AS customer_key, amount, status FROM orders;
```

---

## 1. Many-to-many: bridge tables

A fact row normally points to **one** member of each dimension. But some relationships are many-to-many:
- a customer has **several interests/segments** (premium **and** early-adopter)
- a bank account has **several holders**
- a patient visit has **several diagnoses**
- a movie has **several genres**

Solution: a **bridge table** between the dimension and a "group" of members:
```
fact_orders ──► dim_customer ──► bridge_customer_tag (customer_key, tag_key, weight) ◄── dim_tag
```
```sql
CREATE TABLE dw.dim_tag (tag_key INT PRIMARY KEY, tag TEXT);
INSERT INTO dw.dim_tag VALUES (-1, 'No tag'), (1, 'premium'), (2, 'early-adopter'), (3, 'new');

CREATE TABLE dw.bridge_customer_tag (customer_key INT, tag_key INT, weight NUMERIC(5,4));
INSERT INTO dw.bridge_customer_tag (customer_key, tag_key) VALUES
  (1, 1), (2, 1), (2, 2), (3, -1), (4, 3), (5, 3);          -- Bhavna has TWO tags; Chetan has none
UPDATE dw.bridge_customer_tag b                             -- weighting factor = 1 / number of tags
SET weight = 1.0 / (SELECT COUNT(*) FROM dw.bridge_customer_tag x WHERE x.customer_key = b.customer_key);

SELECT t.tag,
       SUM(f.amount)            AS revenue_naive,      -- each tag gets the FULL customer revenue
       SUM(f.amount * b.weight) AS revenue_weighted    -- revenue split across the customer's tags
FROM dw.fact_orders f
JOIN dw.bridge_customer_tag b ON b.customer_key = f.customer_key
JOIN dw.dim_tag t             ON t.tag_key = b.tag_key
WHERE f.status <> 'CANCELLED'
GROUP BY t.tag ORDER BY t.tag;
```
| tag | revenue_naive | revenue_weighted |
|---|---|---|
| No tag | 12800 | 12800.0000 |
| early-adopter | 19800 | 9900.0000 |
| new | 60800 | 60800.0000 |
| premium | 99600 | 89700.0000 |

```sql
SELECT SUM(amount) AS true_total FROM dw.fact_orders WHERE status <> 'CANCELLED';
```
| true_total |
|---|
| 173200 |

- **Naive totals add up to 193,000**, more than the real 173,200, because Bhavna's 19,800 is counted under both of her tags. That's fine for the question "revenue from customers who have tag X" (an **impact** report), but wrong as a **breakdown** that should sum to the total.
- **Weighted totals add up exactly to 173,200** (an **allocation** report).
- Chetan maps to `-1 'No tag'`, so his revenue isn't silently dropped.

**Always tell report users which one they're looking at.** Bridge tables are powerful, but easy to misuse.

---

## 2. Hierarchies

### Fixed depth: just columns
`country → state → city`, `category → subcategory → product`: flat columns in the dimension (file 06).

### Variable depth (ragged): org charts, account trees, bill of materials
The employee hierarchy in the practice data: Asha → Priya → Arjun → Lakshmi (4 levels deep in one branch, 2 in another).

**Option A: flatten** into level columns (fine when the maximum depth is known and small):
```sql
CREATE TABLE dw.dim_employee AS
WITH RECURSIVE org AS (
  SELECT emp_id, emp_name, manager_id, 1 AS lvl, emp_name::TEXT AS path,
         emp_name::TEXT AS level_1, NULL::TEXT AS level_2, NULL::TEXT AS level_3, NULL::TEXT AS level_4
  FROM employees WHERE manager_id IS NULL
  UNION ALL
  SELECT e.emp_id, e.emp_name, e.manager_id, o.lvl + 1, o.path || ' > ' || e.emp_name,
         o.level_1,
         CASE WHEN o.lvl + 1 = 2 THEN e.emp_name ELSE o.level_2 END,
         CASE WHEN o.lvl + 1 = 3 THEN e.emp_name ELSE o.level_3 END,
         CASE WHEN o.lvl + 1 = 4 THEN e.emp_name ELSE o.level_4 END
  FROM employees e JOIN org o ON e.manager_id = o.emp_id
)
SELECT * FROM org;

SELECT emp_name, lvl, level_1, level_2, level_3, level_4
FROM dw.dim_employee WHERE emp_name IN ('Lakshmi', 'Karthik', 'Asha') ORDER BY lvl, emp_name;
```
| emp_name | lvl | level_1 | level_2 | level_3 | level_4 |
|---|---|---|---|---|---|
| Asha | 1 | Asha | NULL | NULL | NULL |
| Karthik | 3 | Asha | Ravi | Karthik | NULL |
| Lakshmi | 4 | Asha | Priya | Arjun | Lakshmi |

**Option B: a closure (hierarchy bridge) table**, with one row per **ancestor–descendant pair** at any depth (including each node paired with itself, at depth 0). It handles any depth, and rolling up a whole subtree becomes a single join:
```sql
CREATE TABLE dw.bridge_org AS
WITH RECURSIVE closure AS (
  SELECT emp_id AS ancestor_id, emp_id AS descendant_id, 0 AS depth FROM employees
  UNION ALL
  SELECT c.ancestor_id, e.emp_id, c.depth + 1
  FROM closure c JOIN employees e ON e.manager_id = c.descendant_id
)
SELECT * FROM closure;

-- Total payroll of each manager's whole team (themselves + everyone below them)
SELECT m.emp_name AS manager, COUNT(*) - 1 AS team_size, SUM(e.salary) AS team_payroll
FROM dw.bridge_org b
JOIN employees m ON m.emp_id = b.ancestor_id
JOIN employees e ON e.emp_id = b.descendant_id
GROUP BY m.emp_name
HAVING COUNT(*) > 1
ORDER BY team_payroll DESC;
```
| manager | team_size | team_payroll |
|---|---|---|
| Asha | 8 | 880000 |
| Priya | 3 | 335000 |
| Ravi | 1 | 210000 |
| Arjun | 1 | 150000 |

In a fact model, put `employee_key` on the fact (e.g. sales by salesperson). To report "sales of Priya's whole team", join `fact → bridge_org (descendant) → manager (ancestor = Priya)`.
**Option C: parent–child** (`manager_key` on the dimension): simple to store, but every rollup needs recursion at query time (which many BI tools can't do).

---

## 3. Late-arriving dimensions (inferred members)

**Scenario:** an order arrives for customer 6, but the customer master record hasn't been loaded yet (the CRM extract runs later).
| Option | Result |
|---|---|
| Drop the fact | ❌ Revenue disappears |
| Point it at `-1 Unknown` | OK, but you can't re-attach it later without updating facts |
| ✅ **Inferred member** | Insert a placeholder dimension row for customer 6 now; the fact gets its real key; fill in the details when the master data arrives |

```sql
CREATE TABLE stage_new_orders (order_id INT, order_date DATE, customer_id INT, amount INT, status TEXT);
INSERT INTO stage_new_orders VALUES (101, '2026-03-28', 6, 4000, 'DELIVERED');

-- 1. Create inferred members for unknown customer ids
INSERT INTO dw.dim_customer (customer_key, customer_id, customer_name, city, is_inferred)
SELECT DISTINCT s.customer_id, s.customer_id, 'Unknown (pending)', 'Unknown', TRUE
FROM stage_new_orders s
WHERE NOT EXISTS (SELECT 1 FROM dw.dim_customer d WHERE d.customer_id = s.customer_id);

-- 2. Load the fact: every order now finds its key
INSERT INTO dw.fact_orders
SELECT s.order_id, s.order_date, d.customer_key, s.amount, s.status
FROM stage_new_orders s JOIN dw.dim_customer d ON d.customer_id = s.customer_id;

-- 3. Later, the customer master arrives: update the inferred row IN PLACE (not a new SCD2 version)
UPDATE dw.dim_customer SET customer_name = 'Gita', city = 'Pune', is_inferred = FALSE
WHERE customer_id = 6 AND is_inferred;

SELECT f.order_id, d.customer_name, d.city, d.is_inferred
FROM dw.fact_orders f JOIN dw.dim_customer d USING (customer_key) WHERE f.order_id = 101;
```
| order_id | customer_name | city | is_inferred |
|---|---|---|---|
| 101 | Gita | Pune | false |

The fact was never touched. Monitor how many inferred members are still waiting: rows that stay inferred for days point to a broken source feed.

## 4. Late-arriving facts

**Scenario:** a sale from **two weeks ago** arrives today (an offline store syncs late, or a mobile app was offline).
- Look up dimension **versions as of the event date**, not today (the SCD2 point-in-time join from [file 07](07-slowly-changing-dimensions.md#4--point-in-time-joins-facts-get-the-version-valid-at-that-time)).
- Insert it into the **correct date partition** (an old one), so partitioned processing must be able to rewrite past partitions.
- Rebuild any **aggregates and snapshots** that cover that date (section 6).
- In streaming, set a **watermark** for how late data may arrive, and handle anything later separately (course Phase 3: Structured Streaming).

---

## 5. Allocating header facts to line grain

Some facts exist at the **order header** (shipping fee, order-level discount) while the fact table is at the **line** grain. Don't repeat the header amount on every line (double counting, file 04). **Allocate** it in proportion to something meaningful:
```sql
CREATE TABLE order_shipping (order_id INT, shipping_fee NUMERIC(10,2));
INSERT INTO order_shipping VALUES (1, 200.00), (5, 150.00);

SELECT oi.order_id, p.product_name, p.price * oi.quantity AS line_amount,
       ROUND(s.shipping_fee * (p.price * oi.quantity)
             / SUM(p.price * oi.quantity) OVER (PARTITION BY oi.order_id), 2) AS allocated_shipping
FROM order_items oi
JOIN products p ON p.product_id = oi.product_id
JOIN order_shipping s ON s.order_id = oi.order_id
ORDER BY oi.order_id, p.product_name;
```
| order_id | product_name | line_amount | allocated_shipping |
|---|---|---|---|
| 1 | Laptop | 60000 | 197.37 |
| 1 | Mouse | 800 | 2.63 |
| 5 | Chair | 7000 | 55.26 |
| 5 | Desk | 12000 | 94.74 |

The allocated amounts add back up to each order's fee (197.37 + 2.63 = 200). With many lines, rounding can leave a paisa or two of difference, so give the remainder to the largest line. Alternatives: keep a separate **order-grain fact** for header measures (`fact_order_header`) and drill across to it.

---

## 6. Aggregate (summary) tables

Big fact tables can be slow and costly for dashboards that always ask the same coarse questions. **Aggregate tables** pre-compute them:
```sql
CREATE TABLE dw.agg_revenue_month AS
SELECT TO_CHAR(order_date, 'YYYY-MM') AS year_month, COUNT(*) AS orders, SUM(amount) AS revenue
FROM dw.fact_orders WHERE status <> 'CANCELLED'
GROUP BY 1;

-- Reconcile: the aggregate must always match the detail
SELECT CASE WHEN (SELECT SUM(revenue) FROM dw.agg_revenue_month)
              = (SELECT SUM(amount) FROM dw.fact_orders WHERE status <> 'CANCELLED')
            THEN 'aggregate matches detail' ELSE 'MISMATCH: rebuild the aggregate' END AS check_result;
```
| check_result |
|---|
| aggregate matches detail |

Rules:
- Build aggregates **from the atomic fact**, never from the source separately (otherwise the numbers drift apart).
- Rebuild the affected periods whenever detail changes (late facts, corrections).
- Name them clearly (`agg_` prefix) and document the grain.
- Modern alternatives: **materialized views** (Snowflake, BigQuery, Databricks), **Databricks materialized views / Lakeflow pipelines**, BI-tool aggregations (Power BI aggregations), and OLAP accelerators. See file 13.

---

## 7. Other patterns (interview awareness)

| Pattern | Problem | Solution |
|---|---|---|
| **Multi-currency** | Sales in INR, USD and EUR | Store the transaction amount + a `currency_key`, plus a converted amount in a **reporting currency** using the rate on the transaction date (from a `fact_fx_rate` daily snapshot) |
| **Header/line facts** | Orders and order lines both have measures | Two fact tables (`fact_order_header`, `fact_order_line`), or allocate (section 5) |
| **Slowly changing facts / restatements** | A sale is corrected later | Insert **adjustment rows** (+/– deltas) with a reason, rather than updating; or a bitemporal design (`valid_time` + `recorded_time`) for audit |
| **Bitemporal modeling** | "What did we *believe* on 1 March about February's sales?" | Two time axes: business-effective dates and system/recorded dates |
| **Heterogeneous products** | Laptops have RAM, chairs have material | A core `dim_product` with common attributes + type-specific extension tables (or a semi-structured attributes column) |
| **Event/state duration** | "How long was each ticket in each status?" | Build intervals from status-change events with `LEAD()` (like SCD2 rebuilding) into a fact with start/end and the duration |

---

## Common mistakes
1. Bridge tables without explaining naive vs weighted totals (numbers that don't add up)
2. Parent–child hierarchies that BI tools can't roll up (provide flattened or closure versions)
3. Dropping facts whose dimension member is missing
4. Late-arriving facts joined to the **current** dimension version
5. Repeating header measures on line rows
6. Aggregates built separately from the source, so they drift from the detail

## Interview questions
1. How do you model a many-to-many relationship between a fact and a dimension?
2. What is a weighting factor in a bridge table?
3. How would you model an organisation hierarchy of unknown depth for reporting?
4. What is an inferred member? How do you handle late-arriving dimension data?
5. How do you handle late-arriving facts with SCD2 dimensions?
6. How would you allocate an order-level discount to order lines?
7. When would you build aggregate tables? How do you keep them correct?
8. How would you model multi-currency sales?

## Try it yourself (answers in [18-solutions.md](18-solutions.md#08-advanced-dimensional-patterns))
1. Using `dw.bridge_org`, list everyone (at any depth) under Ravi, with their depth.
2. Allocate an order-level **discount** of 1,000 on order 6 to its lines in proportion to line amount.
3. Design the tables for "patients can have multiple diagnoses per hospital visit; report visit cost by diagnosis".
4. Write a check that lists inferred customers that have been waiting for more than 3 days (assume an `inferred_at` timestamp column).

**Next:** [09-data-vault.md](09-data-vault.md)

# 07: Slowly Changing Dimensions (SCD) ⭐

> "Explain SCD Type 2 and implement it" is one of the most common data engineering interview questions. This file implements every SCD type in **PostgreSQL** (verified), then shows the **Delta Lake MERGE**, Databricks pipeline and dbt equivalents.
> The data comes from [Chapter 1's practice data](../chapter-01-sql/sample-data/postgresql.sql): `customers` (current state) and `customer_updates` (a change log: customer 1 moves Bangalore → Mysore; customer 3 moves Chennai → Madurai → Coimbatore).

## What you'll learn
- The problem: dimension attributes change over time
- SCD Types **0, 1, 2, 3, 4, 6** (plus 5 and 7, briefly): what each does and when to use it
- ⭐ A complete, idempotent **SCD Type 2 load** in SQL (expire + insert)
- **Point-in-time joins**: attaching each fact to the dimension version valid at that time
- Rebuilding SCD2 history from a change log with window functions
- SCD2 with Delta `MERGE`, Databricks `AUTO CDC` / `APPLY CHANGES`, and dbt snapshots

---

## 1. The problem

Customer 3 (Chetan) lived in Chennai, then Madurai, then Coimbatore. He placed an order on 15 Feb (while in Madurai) and another on 22 Mar (in Coimbatore).
**"Revenue by customer city"** has two different correct answers, depending on the question:
- "...by the city they lived in **when they ordered**" → Madurai and Coimbatore
- "...by their **current** city" → Coimbatore for both

If the dimension simply overwrites the city, only the second question can ever be answered, and **every past report changes retroactively**. SCD types are the standard ways of deciding **what to keep**.

| Type | What happens on change | History kept | Typical use |
|---|---|---|---|
| **0** | Nothing: the value never changes | Original value only | Date of birth, original signup channel |
| **1** | **Overwrite** | ❌ None | Corrections (typos), attributes nobody analyses historically |
| **2** | **Add a new row** (new version); expire the old one | ✅ Full | City, segment, price tier, manager: anything analysed "as it was" |
| **3** | Add a "previous value" **column** | One level back | Planned re-organisations ("old region" vs "new region") |
| **4** | Current table + separate **history table** | ✅ Full (separately) | Very large or fast-changing dimensions |
| **6** | Type 2 rows **plus** a `current_` column overwritten (1 + 2 + 3) | ✅ Full + current on every row | "As was" and "as is" reporting without a self-join |

---

## 2. Type 0 and Type 1

**Type 0:** never update the attribute after the first load (e.g. `first_signup_city`). It's just a load rule.

**Type 1:** overwrite. Simple, but history is lost.
```sql
CREATE SCHEMA IF NOT EXISTS dw;
CREATE TABLE dw.dim_customer_t1 AS SELECT customer_id, customer_name, city FROM customers;

-- Apply the latest known city per customer (overwrite)
UPDATE dw.dim_customer_t1 d
SET city = u.city
FROM (SELECT DISTINCT ON (customer_id) customer_id, city
      FROM customer_updates ORDER BY customer_id, updated_at DESC) u
WHERE d.customer_id = u.customer_id AND d.city IS DISTINCT FROM u.city;

SELECT customer_id, city FROM dw.dim_customer_t1 WHERE customer_id IN (1, 3) ORDER BY customer_id;
```
| customer_id | city |
|---|---|
| 1 | Mysore |
| 3 | Coimbatore |

Chetan's orders from Chennai and Madurai now look as if they came from Coimbatore. Fine for **fixing a typo**; wrong for analysing where sales happened.

---

## 3. ⭐ Type 2: full history with versioned rows

### The table design
```sql
CREATE TABLE dw.dim_customer (
  customer_key  INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,  -- surrogate key: ONE PER VERSION
  customer_id   INT  NOT NULL,                                 -- natural key: the same across versions
  customer_name TEXT,
  city          TEXT,                                          -- the tracked (Type 2) attribute
  valid_from    DATE NOT NULL,                                 -- version starts (inclusive)
  valid_to      DATE NOT NULL DEFAULT DATE '9999-12-31',       -- version ends (exclusive); far future = still current
  is_current    BOOLEAN NOT NULL DEFAULT TRUE
);

-- Initial load: one version per customer, valid since signup
INSERT INTO dw.dim_customer (customer_id, customer_name, city, valid_from)
SELECT customer_id, customer_name, city, signup_date FROM customers ORDER BY customer_id;
SELECT COUNT(*) AS versions FROM dw.dim_customer;
```
| versions |
|---|
| 5 |

| Column | Purpose |
|---|---|
| `customer_key` | The **version** id. Facts store this key, so each fact is tied to the version valid when it happened |
| `customer_id` | Groups all versions of one customer |
| `valid_from` / `valid_to` | The period the version was true. **Half-open** `[from, to)`: the old version's `valid_to` equals the new version's `valid_from`, with no gaps or overlaps |
| `is_current` | A quick filter for "the latest version" (redundant with `valid_to = '9999-12-31'`, but convenient) |
| Optional | `row_hash` (fast change detection), `_loaded_at`, `_batch_id`, `is_deleted` |

### The load: two steps, in one transaction
**Step 0: stage the incoming changes**, one row per customer (the latest state as of the load).
**Step 1: expire** current versions whose tracked attributes changed.
**Step 2: insert** new versions for changed **and** brand-new customers.

**Load A**, run on 15 Feb 2026:
```sql
BEGIN;
CREATE TEMP TABLE stage_customer AS
SELECT DISTINCT ON (customer_id) customer_id, city, updated_at::DATE AS change_date
FROM customer_updates WHERE updated_at < '2026-02-15'
ORDER BY customer_id, updated_at DESC;

-- Step 1: expire changed versions (IS DISTINCT FROM = NULL-safe comparison)
UPDATE dw.dim_customer d
SET valid_to = s.change_date, is_current = FALSE
FROM stage_customer s
WHERE d.customer_id = s.customer_id AND d.is_current AND d.city IS DISTINCT FROM s.city;

-- Step 2: insert a new current version for every staged customer that no longer has one
INSERT INTO dw.dim_customer (customer_id, customer_name, city, valid_from)
SELECT s.customer_id, c.customer_name, s.city, s.change_date
FROM stage_customer s
JOIN customers c USING (customer_id)
LEFT JOIN dw.dim_customer d ON d.customer_id = s.customer_id AND d.is_current
WHERE d.customer_id IS NULL
ORDER BY s.customer_id;
DROP TABLE stage_customer;
COMMIT;
SELECT COUNT(*) AS versions, COUNT(*) FILTER (WHERE is_current) AS current_versions FROM dw.dim_customer;
```
| versions | current_versions |
|---|---|
| 7 | 5 |

Customers 1 (→ Mysore) and 3 (→ Madurai) got new versions; customer 2's staged city (Mumbai) hadn't changed, so nothing happened.

**Load B**, run on 15 Mar 2026: the same SQL, a later cut-off:
```sql
BEGIN;
CREATE TEMP TABLE stage_customer AS
SELECT DISTINCT ON (customer_id) customer_id, city, updated_at::DATE AS change_date
FROM customer_updates WHERE updated_at < '2026-03-15'
ORDER BY customer_id, updated_at DESC;
UPDATE dw.dim_customer d SET valid_to = s.change_date, is_current = FALSE
FROM stage_customer s
WHERE d.customer_id = s.customer_id AND d.is_current AND d.city IS DISTINCT FROM s.city;
INSERT INTO dw.dim_customer (customer_id, customer_name, city, valid_from)
SELECT s.customer_id, c.customer_name, s.city, s.change_date
FROM stage_customer s JOIN customers c USING (customer_id)
LEFT JOIN dw.dim_customer d ON d.customer_id = s.customer_id AND d.is_current
WHERE d.customer_id IS NULL ORDER BY s.customer_id;
DROP TABLE stage_customer;
COMMIT;

SELECT customer_key, customer_id, city, valid_from, valid_to, is_current
FROM dw.dim_customer ORDER BY customer_id, valid_from;
```
| customer_key | customer_id | city | valid_from | valid_to | is_current |
|---|---|---|---|---|---|
| 1 | 1 | Bangalore | 2025-11-01 | 2026-02-10 | false |
| 6 | 1 | Mysore | 2026-02-10 | 9999-12-31 | true |
| 2 | 2 | Mumbai | 2025-12-15 | 9999-12-31 | true |
| 3 | 3 | Chennai | 2026-01-07 | 2026-02-01 | false |
| 7 | 3 | Madurai | 2026-02-01 | 2026-03-01 | false |
| 8 | 3 | Coimbatore | 2026-03-01 | 9999-12-31 | true |
| 4 | 4 | Hyderabad | 2026-02-01 | 9999-12-31 | true |
| 5 | 5 | Pune | 2026-02-20 | 9999-12-31 | true |

**Idempotency check:** running Load B again changes nothing:
```sql
CREATE TEMP TABLE stage_customer AS
SELECT DISTINCT ON (customer_id) customer_id, city, updated_at::DATE AS change_date
FROM customer_updates WHERE updated_at < '2026-03-15' ORDER BY customer_id, updated_at DESC;
UPDATE dw.dim_customer d SET valid_to = s.change_date, is_current = FALSE
FROM stage_customer s
WHERE d.customer_id = s.customer_id AND d.is_current AND d.city IS DISTINCT FROM s.city;
INSERT INTO dw.dim_customer (customer_id, customer_name, city, valid_from)
SELECT s.customer_id, c.customer_name, s.city, s.change_date
FROM stage_customer s JOIN customers c USING (customer_id)
LEFT JOIN dw.dim_customer d ON d.customer_id = s.customer_id AND d.is_current
WHERE d.customer_id IS NULL;
DROP TABLE stage_customer;
SELECT COUNT(*) AS versions FROM dw.dim_customer;
```
| versions |
|---|
| 8 |

### Gotchas
| Gotcha | Fix |
|---|---|
| Duplicate staged rows per key (several changes in one batch) | Dedupe to one row per key (`DISTINCT ON` / `ROW_NUMBER`), or process the changes in time order (section 5) |
| NULL ↔ value changes missed by `<>` | `IS DISTINCT FROM` (Spark: `NOT (a <=> b)`) |
| Many tracked columns | Compare a `row_hash = MD5(CONCAT_WS('|', col1, col2, …))` instead of each column |
| Mixed Type 1 and Type 2 columns | Type 2 columns trigger a new version; Type 1 columns are updated **on all versions** (or only the current one; decide which) |
| A change date earlier than the current version's `valid_from` (late or out-of-order data) | Needs special handling: rebuild that key's history from the log (section 5), or insert the version in the middle |
| Deleted at the source | Expire the current version and/or set `is_deleted = TRUE`; never physically delete history |
| Running the two steps outside a transaction | A failure between them leaves a customer with no current version. Use one transaction (or a single MERGE) |

---

## 4. ⭐ Point-in-time joins: facts get the version valid at that time

When loading facts, look up the dimension version whose validity period **contains the event date**:
```sql
CREATE TABLE dw.fact_orders AS
SELECT o.order_id, o.order_date, d.customer_key, o.amount, o.status
FROM orders o
JOIN dw.dim_customer d
  ON d.customer_id = o.customer_id
 AND o.order_date >= d.valid_from AND o.order_date < d.valid_to;     -- half-open interval

SELECT f.order_id, f.order_date, f.customer_key, d.city
FROM dw.fact_orders f JOIN dw.dim_customer d USING (customer_key)
ORDER BY f.order_id;
```
| order_id | order_date | customer_key | city |
|---|---|---|---|
| 1 | 2026-01-05 | 1 | Bangalore |
| 2 | 2026-01-12 | 2 | Mumbai |
| 3 | 2026-02-03 | 1 | Bangalore |
| 4 | 2026-02-15 | 7 | Madurai |
| 5 | 2026-02-20 | 2 | Mumbai |
| 6 | 2026-03-01 | 4 | Hyderabad |
| 7 | 2026-03-10 | 6 | Mysore |
| 8 | 2026-03-22 | 8 | Coimbatore |

Now **both** questions can be answered from the same model:
```sql
-- "As was": city at the time of the order
SELECT d.city, SUM(f.amount) AS revenue
FROM dw.fact_orders f JOIN dw.dim_customer d USING (customer_key)
WHERE f.status <> 'CANCELLED'
GROUP BY d.city ORDER BY revenue DESC, d.city;
```
| city | revenue |
|---|---|
| Bangalore | 72800 |
| Hyderabad | 60800 |
| Mumbai | 19800 |
| Coimbatore | 12800 |
| Mysore | 7000 |

```sql
-- "As is": the customer's CURRENT city (hop from the version to the current version)
SELECT cur.city, SUM(f.amount) AS revenue
FROM dw.fact_orders f
JOIN dw.dim_customer v   ON v.customer_key = f.customer_key
JOIN dw.dim_customer cur ON cur.customer_id = v.customer_id AND cur.is_current
WHERE f.status <> 'CANCELLED'
GROUP BY cur.city ORDER BY revenue DESC, cur.city;
```
| city | revenue |
|---|---|
| Mysore | 79800 |
| Hyderabad | 60800 |
| Mumbai | 19800 |
| Coimbatore | 12800 |

**Interview point:** the fact table stores the **surrogate key of the version**. That single design choice makes "as was" reporting a simple join, and "as is" one extra hop (or a Type 6 column, section 7).

---

## 5. Rebuilding SCD2 from a change log (window functions)

If you have the **full change history** (e.g. CDC events in Bronze), you can compute every version in one query. This is also how you **repair** history after late-arriving changes:
```sql
WITH events AS (                              -- the initial state + every change
  SELECT customer_id, city, signup_date AS change_date FROM customers
  UNION                                       -- UNION also removes exact duplicate events
  SELECT customer_id, city, updated_at::DATE FROM customer_updates
),
flagged AS (
  SELECT *, LAG(city) OVER (PARTITION BY customer_id ORDER BY change_date) AS prev_city
  FROM events
),
versions AS (                                 -- keep only the rows where the value actually changed
  SELECT customer_id, city, change_date AS valid_from
  FROM flagged WHERE prev_city IS DISTINCT FROM city
)
SELECT customer_id, city, valid_from,
       COALESCE(LEAD(valid_from) OVER (PARTITION BY customer_id ORDER BY valid_from),
                DATE '9999-12-31') AS valid_to
FROM versions ORDER BY customer_id, valid_from;
```
| customer_id | city | valid_from | valid_to |
|---|---|---|---|
| 1 | Bangalore | 2025-11-01 | 2026-02-10 |
| 1 | Mysore | 2026-02-10 | 9999-12-31 |
| 2 | Mumbai | 2025-12-15 | 9999-12-31 |
| 3 | Chennai | 2026-01-07 | 2026-02-01 |
| 3 | Madurai | 2026-02-01 | 2026-03-01 |
| 3 | Coimbatore | 2026-03-01 | 9999-12-31 |
| 4 | Hyderabad | 2026-02-01 | 9999-12-31 |
| 5 | Pune | 2026-02-20 | 9999-12-31 |

The same 8 versions as the incremental loads, which is a good way to **test** an incremental SCD2 pipeline. (Use the full timestamp, not just the date, to order several changes on the same day.)

---

## 6. Type 3: a "previous value" column

```sql
CREATE TABLE dw.dim_customer_t3 AS SELECT customer_id, customer_name, city, NULL::TEXT AS previous_city FROM customers;

UPDATE dw.dim_customer_t3 d
SET previous_city = d.city, city = u.city
FROM (SELECT DISTINCT ON (customer_id) customer_id, city
      FROM customer_updates ORDER BY customer_id, updated_at DESC) u
WHERE d.customer_id = u.customer_id AND d.city IS DISTINCT FROM u.city;

SELECT customer_id, city, previous_city FROM dw.dim_customer_t3 WHERE customer_id IN (1, 3) ORDER BY customer_id;
```
| customer_id | city | previous_city |
|---|---|---|
| 1 | Mysore | Bangalore |
| 3 | Coimbatore | Chennai |

Note that Madurai is **lost**: Type 3 keeps exactly one previous value. (Applying the changes one at a time would keep Madurai as `previous_city` instead, but still only one level.) It's useful for "before vs after" analysis of a **one-time** change, like a sales territory re-alignment.

---

## 7. Type 4 and Type 6

### Type 4: current table + history table
- `dim_customer` holds **only current** rows (small, fast, Type 1 behaviour).
- `dim_customer_history` holds every version (a Type 2-style table).
- Facts reference the current dimension (and optionally a history key). Used when the main dimension must stay small, or the history is only needed occasionally. A **mini-dimension** (file 06) is a related idea.

### Type 6: Type 2 rows plus a "current" column (1 + 2 + 3 = 6)
Each version row also carries `current_city`, **overwritten on all versions** whenever the customer moves. "As was" (`city`) and "as is" (`current_city`) sit side by side, with no self-join:
```sql
ALTER TABLE dw.dim_customer ADD COLUMN current_city TEXT;
UPDATE dw.dim_customer d
SET current_city = cur.city
FROM dw.dim_customer cur
WHERE cur.customer_id = d.customer_id AND cur.is_current;

SELECT customer_key, customer_id, city AS city_at_the_time, current_city
FROM dw.dim_customer WHERE customer_id = 3 ORDER BY valid_from;
```
| customer_key | customer_id | city_at_the_time | current_city |
|---|---|---|---|
| 3 | 3 | Chennai | Coimbatore |
| 7 | 3 | Madurai | Coimbatore |
| 8 | 3 | Coimbatore | Coimbatore |

```sql
SELECT d.current_city, SUM(f.amount) AS revenue
FROM dw.fact_orders f JOIN dw.dim_customer d USING (customer_key)
WHERE f.status <> 'CANCELLED'
GROUP BY d.current_city ORDER BY revenue DESC, d.current_city;
```
| current_city | revenue |
|---|---|
| Mysore | 79800 |
| Hyderabad | 60800 |
| Mumbai | 19800 |
| Coimbatore | 12800 |

(The same answer as the "as is" self-join in section 4, from a single join.)
Rarely asked, for completeness: **Type 5** = a mini-dimension (file 06) with its current key stored on the base dimension as a Type 1 outrigger; **Type 7** = the fact carries **both** the version key and the durable natural key, so "as is" can join on the natural key to the current rows.

### Choosing types per attribute (a typical customer dimension)
| Attribute | Type | Why |
|---|---|---|
| customer_name | 1 | Spelling fixes; history rarely matters |
| date_of_birth | 0 / 1 | Never changes (corrections only) |
| city, state, segment, loyalty_tier | **2** | Sales "as was" by region/segment is a core requirement |
| email, phone | 1 | Contact details: only the latest is useful (and privacy: don't keep old PII unnecessarily) |
| sales_region (after a re-org) | 3 or 6 | Compare the old vs new territory structures |

---

## 8. SCD2 on other platforms

### Delta Lake MERGE (Databricks / Spark): the classic single-statement pattern
`MERGE` can update **or** insert per source row, but a changed customer needs **both** (expire the old version *and* insert the new one). The trick: stage the changed rows **twice**: once to match (to expire), and once with a NULL merge key (so it can't match, and gets inserted):
```sql
-- Databricks / Delta Lake
MERGE INTO dw.dim_customer AS t
USING (
  SELECT s.customer_id AS merge_key, s.* FROM stage_customer s          -- matches → expire the current version
  UNION ALL
  SELECT NULL AS merge_key, s.* FROM stage_customer s                   -- never matches → insert the new version
  JOIN dw.dim_customer d ON d.customer_id = s.customer_id AND d.is_current
  WHERE NOT (d.city <=> s.city)                                         -- only for CHANGED customers
) AS src
ON t.customer_id = src.merge_key AND t.is_current
WHEN MATCHED AND NOT (t.city <=> src.city) THEN
  UPDATE SET t.is_current = false, t.valid_to = src.change_date
WHEN NOT MATCHED THEN
  INSERT (customer_id, customer_name, city, valid_from, valid_to, is_current)
  VALUES (src.customer_id, src.customer_name, src.city, src.change_date, DATE'9999-12-31', true);
```
(New customers have no current row, so their first copy doesn't match and gets inserted; the second copy isn't produced for them because of the inner join. Use a Delta `IDENTITY` column or a hash for `customer_key`.)

### Databricks Lakeflow Declarative Pipelines (DLT): SCD2 declared, not coded
```sql
-- Databricks (Lakeflow Declarative Pipelines; the newer syntax is AUTO CDC … INTO)
CREATE OR REFRESH STREAMING TABLE dim_customer;
APPLY CHANGES INTO dim_customer
FROM STREAM(silver.customer_changes)
KEYS (customer_id)
APPLY AS DELETE WHEN operation = 'DELETE'
SEQUENCE BY updated_at                   -- handles out-of-order events correctly
COLUMNS * EXCEPT (operation)
STORED AS SCD TYPE 2;                    -- adds __START_AT / __END_AT columns automatically
```

### dbt snapshots
```sql
-- template: dbt snapshot (snapshots/customers_snapshot.sql)
{% snapshot customers_snapshot %}
{{ config(target_schema='snapshots', unique_key='customer_id',
          strategy='check', check_cols=['city', 'segment']) }}
SELECT * FROM {{ source('shop', 'customers') }}
{% endsnapshot %}
-- dbt adds dbt_valid_from / dbt_valid_to / dbt_scd_id; `dbt snapshot` runs the expire + insert for you
```

### Snowflake
`MERGE` works the same way as Delta (use the UNION trick, or two statements in a transaction). **Streams + Tasks** can run the SCD2 load automatically whenever the staging table changes.

---

## Common mistakes
1. Joining facts on the natural key (you get every version, so the fact is multiplied)
2. Overlapping or gapped validity periods (inconsistent `valid_to` conventions, or inclusive end dates)
3. Using `BETWEEN valid_from AND valid_to` with inclusive end dates equal to the next start (double matches on the boundary day)
4. Not deduplicating the staged changes before the load
5. `<>` comparisons that miss NULL changes
6. Expire and insert in separate, non-atomic steps
7. Treating every attribute as Type 2 (the dimension explodes) or none (no history)
8. Forgetting new customers in the insert step

## Interview questions
1. Explain SCD Types 0, 1, 2, 3 and 6 with examples.
2. Which columns does an SCD2 dimension need, and why?
3. Write the SQL to load an SCD2 dimension. How do you make it idempotent?
4. How do facts join to an SCD2 dimension? What key do they store?
5. How do you report by both "as was" and "as is" attributes?
6. How do you implement SCD2 with a single MERGE in Delta Lake?
7. How do you handle late-arriving or out-of-order changes?
8. What's the difference between SCD2 and a snapshot table?
9. When would you choose Type 1 over Type 2?

## Try it yourself (answers in [18-solutions.md](18-solutions.md#07-slowly-changing-dimensions))
1. Using the final `dw.dim_customer`, write a query that returns each customer's city **as of 2026-02-20**.
2. Add a Type 1 attribute `email` to the SCD2 dimension. Write the UPDATE that applies a new email to **all** of a customer's versions.
3. A source sends a change for customer 3 dated 2026-02-15 (city: Salem) **after** Load B has run. What's wrong with simply running the normal expire + insert, and how would you fix the history?
4. Write a query that finds data-quality problems in an SCD2 table: customers with zero or several current versions, or overlapping periods.
5. Design an SCD2 product dimension where a price-tier change creates a new version but a description change doesn't.

**Next:** [08-advanced-dimensional-patterns.md](08-advanced-dimensional-patterns.md)

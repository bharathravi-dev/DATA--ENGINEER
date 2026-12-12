# 09: Data Vault 2.0

## What you'll learn
- What problem Data Vault solves, and when it's (and isn't) worth it
- The three building blocks: **hubs, links, satellites**
- Hash keys, hash diffs, load timestamps and record sources
- Loading a small vault in SQL (insert-only, history built in)
- Querying a vault: current state, as-of state, and why you still build stars on top
- Raw vault vs business vault; PIT and bridge tables

> PostgreSQL examples on [Chapter 1's data](../chapter-01-sql/sample-data/postgresql.sql).

---

## 1. Why Data Vault?

Dimensional models are great for **consumption**, but an integration layer fed by **many changing sources** has different needs:
| Need | How Data Vault answers it |
|---|---|
| Many sources describe the same business entities (customer in the CRM, the shop and billing) | **Hubs** hold the business keys once; each source adds its own satellites |
| Sources and their structures change often | New sources and attributes become **new satellites/links**, with no redesign of existing tables |
| Full audit: "what did source X tell us, and when?" | **Insert-only**: every change is a new satellite row with a load timestamp and record source |
| Parallel, scalable loading | **Hash keys** are computed independently, so hubs, links and satellites load in parallel |

**Trade-offs:** many more tables and joins, harder to query directly, and you still need a dimensional (or OBT) layer for BI. It's common in banking, insurance, telecom and large enterprises; often overkill for a startup with three sources.

---

## 2. The three building blocks

```
         ┌──────────────┐                                  ┌──────────────┐
         │ HUB_CUSTOMER │◄───────┐                ┌───────►│  HUB_ORDER   │
         │ customer_hk  │        │                │        │  order_hk    │
         │ customer_id  │   ┌────┴────────────────┴───┐    │  order_id    │
         │ load_ts, src │   │ LINK_CUSTOMER_ORDER     │    │ load_ts, src │
         └──────┬───────┘   │ link_hk, customer_hk,   │    └──────┬───────┘
                │           │ order_hk, load_ts, src  │           │
   ┌────────────┴─────────┐ └─────────────────────────┘ ┌─────────┴────────────┐
   │ SAT_CUSTOMER_DETAILS │                              │ SAT_ORDER_DETAILS    │
   │ customer_hk, load_ts │  history of descriptive      │ order_hk, load_ts    │
   │ hash_diff, name, city│  attributes (insert-only)    │ amount, status …     │
   └──────────────────────┘                              └──────────────────────┘
```
| Table | Contains | Changes? |
|---|---|---|
| **Hub** | The unique **business key** of a core entity (customer_id, order_id, product code) + a hash key, load timestamp and record source | Insert-only; one row per business key, ever |
| **Link** | A **relationship/transaction** between hubs (customer ↔ order, order ↔ product) | Insert-only; one row per unique combination |
| **Satellite** | **Descriptive attributes and their history** for a hub or a link | Insert-only; a new row whenever the attributes change |

Standard columns:
- `*_hk`: **hash key** = `MD5(UPPER(TRIM(business_key)))` (some teams use SHA-1/SHA-256)
- `load_ts`: when the warehouse loaded the row
- `record_source`: which system it came from (`'shop_db'`, `'crm'`)
- `hash_diff` (satellites): a hash of all the descriptive columns, so changes are detected by comparing one value

---

## 3. Build and load a small vault

```sql
CREATE SCHEMA IF NOT EXISTS dv;
CREATE TABLE dv.hub_customer (customer_hk CHAR(32) PRIMARY KEY, customer_id INT, load_ts TIMESTAMP, record_source TEXT);
CREATE TABLE dv.hub_order    (order_hk CHAR(32) PRIMARY KEY, order_id INT, load_ts TIMESTAMP, record_source TEXT);
CREATE TABLE dv.link_customer_order (link_hk CHAR(32) PRIMARY KEY, customer_hk CHAR(32), order_hk CHAR(32),
                                     load_ts TIMESTAMP, record_source TEXT);
CREATE TABLE dv.sat_customer_details (customer_hk CHAR(32), load_ts TIMESTAMP, hash_diff CHAR(32),
                                      customer_name TEXT, city TEXT, record_source TEXT,
                                      PRIMARY KEY (customer_hk, load_ts));

-- Hubs: distinct business keys (re-runnable: only keys not seen before are added)
INSERT INTO dv.hub_customer
SELECT MD5(customer_id::TEXT), customer_id, signup_date::TIMESTAMP, 'shop_db' FROM customers
ON CONFLICT (customer_hk) DO NOTHING;
INSERT INTO dv.hub_order
SELECT MD5(order_id::TEXT), order_id, order_date::TIMESTAMP, 'shop_db' FROM orders
ON CONFLICT (order_hk) DO NOTHING;

-- Link: the customer–order relationship
INSERT INTO dv.link_customer_order
SELECT MD5(customer_id::TEXT || '|' || order_id::TEXT), MD5(customer_id::TEXT), MD5(order_id::TEXT),
       order_date::TIMESTAMP, 'shop_db'
FROM orders ON CONFLICT (link_hk) DO NOTHING;

-- Satellite: insert a row only when the attributes CHANGED (compare hash_diff with the previous record)
INSERT INTO dv.sat_customer_details
SELECT customer_hk, load_ts, hash_diff, customer_name, city, record_source
FROM (
  SELECT MD5(customer_id::TEXT) AS customer_hk, load_ts, customer_name, city, record_source,
         MD5(customer_name || '|' || city) AS hash_diff,
         LAG(MD5(customer_name || '|' || city)) OVER (PARTITION BY customer_id ORDER BY load_ts) AS prev_hash
  FROM (
    SELECT customer_id, customer_name, city, signup_date::TIMESTAMP AS load_ts, 'shop_db' AS record_source FROM customers
    UNION
    SELECT u.customer_id, c.customer_name, u.city, u.updated_at, 'crm' FROM customer_updates u JOIN customers c USING (customer_id)
  ) incoming
) x
WHERE prev_hash IS DISTINCT FROM hash_diff;

SELECT (SELECT COUNT(*) FROM dv.hub_customer) AS customers, (SELECT COUNT(*) FROM dv.hub_order) AS orders,
       (SELECT COUNT(*) FROM dv.link_customer_order) AS links, (SELECT COUNT(*) FROM dv.sat_customer_details) AS sat_rows;
```
| customers | orders | links | sat_rows |
|---|---|---|---|
| 5 | 8 | 8 | 8 |

The satellite has 8 rows: the 5 initial states plus 3 real changes (customer 1 → Mysore; customer 3 → Madurai → Coimbatore). Unchanged updates (customer 2's repeated "Mumbai") were skipped by the hash-diff comparison. Nothing was ever updated or deleted.

---

## 4. Querying the vault

### Current state: the latest satellite row per hub key
```sql
SELECT h.customer_id, s.city
FROM dv.hub_customer h
JOIN LATERAL (SELECT city FROM dv.sat_customer_details s
              WHERE s.customer_hk = h.customer_hk ORDER BY load_ts DESC LIMIT 1) s ON TRUE
ORDER BY h.customer_id;
```
| customer_id | city |
|---|---|
| 1 | Mysore |
| 2 | Mumbai |
| 3 | Coimbatore |
| 4 | Hyderabad |
| 5 | Pune |

### As-of state ("what did we know on 20 Feb?")
```sql
SELECT h.customer_id, s.city
FROM dv.hub_customer h
JOIN LATERAL (SELECT city FROM dv.sat_customer_details s
              WHERE s.customer_hk = h.customer_hk AND s.load_ts < TIMESTAMP '2026-02-21'
              ORDER BY load_ts DESC LIMIT 1) s ON TRUE
ORDER BY h.customer_id;
```
| customer_id | city |
|---|---|
| 1 | Mysore |
| 2 | Mumbai |
| 3 | Madurai |
| 4 | Hyderabad |
| 5 | Pune |

### Hub → link → hub: orders per customer
```sql
SELECT hc.customer_id, COUNT(*) AS orders
FROM dv.link_customer_order l
JOIN dv.hub_customer hc ON hc.customer_hk = l.customer_hk
GROUP BY hc.customer_id ORDER BY hc.customer_id;
```
| customer_id | orders |
|---|---|
| 1 | 3 |
| 2 | 2 |
| 3 | 2 |
| 4 | 1 |

Even simple questions need several joins and "latest row" logic. **That's why a vault is an integration layer, and you build dimensional marts (or OBTs) on top for BI.** An SCD2 `dim_customer` is essentially "a satellite + validity ranges" (`LEAD(load_ts)` gives `valid_to`).

---

## 5. Raw vault, business vault, PIT and bridge tables

| Component | Purpose |
|---|---|
| **Raw vault** | Hubs/links/satellites loaded straight from the sources: **no business rules**, fully auditable |
| **Business vault** | Derived satellites/links with business rules applied (cleansed names, computed segments, de-duplicated customer matches) |
| **PIT (point-in-time) table** | For each hub key and snapshot date, the `load_ts` of the valid row in **each** satellite, which turns multi-satellite "as-of" joins into simple equi-joins (performance) |
| **Bridge table** (DV) | Pre-joined hub/link paths for faster querying |
| **Information marts** | The dimensional/OBT models built from the vault for consumption |

```
Sources → Staging (hash keys computed) → RAW VAULT → BUSINESS VAULT (+ PIT/bridges) → INFORMATION MARTS (stars) → BI
```
In a lakehouse: the raw vault ≈ Silver, the information marts ≈ Gold. Tools like **dbt + AutomateDV / datavault4dbt** generate vault loading code from metadata.

---

## 6. When to choose which approach

| Situation | Recommended |
|---|---|
| A few sources, analytics-focused, a small team | **Dimensional** (Kimball) directly in Silver/Gold |
| Many sources and frequent source changes, strict audit/lineage (banks, insurers), a large team | **Data Vault** in the integration layer + dimensional marts |
| One BI tool, simple domain, speed matters most | **OBT / wide tables** (file 10) on top of a star |
| Operational, current-state integration | 3NF / ODS |

**Interview answer:** "Data Vault separates business keys (hubs), relationships (links) and descriptive history (satellites). Everything is insert-only with hash keys, so it's auditable, absorbs new sources easily and loads in parallel. It's harder to query, so we build star schemas on top. I'd choose it when there are many volatile sources and strong audit requirements; otherwise I'd go straight to a dimensional model."

---

## Common mistakes
1. Exposing the raw vault directly to BI users
2. Business rules in the raw vault (it should be a faithful, auditable copy)
3. Inconsistent hash-key rules (trimming/case/delimiters), so the same key hashes differently in different loads
4. Satellites with mixed change rates (split fast- and slow-changing attributes)
5. Choosing Data Vault for a small, simple domain

## Interview questions
1. What are hubs, links and satellites?
2. Why does Data Vault use hash keys?
3. What is a hash diff used for?
4. How does Data Vault keep history?
5. What are PIT tables?
6. Data Vault vs Kimball: when would you use each?
7. How would you add a new source system to an existing vault?

## Try it yourself (answers in [18-solutions.md](18-solutions.md#09-data-vault))
1. Design the hub, link and satellite tables for products and order lines (`order_items`).
2. A second source (a CRM) also sends customer emails. How do you add that without changing existing tables?
3. Write a query that turns `dv.sat_customer_details` into SCD2-style rows with `valid_from` / `valid_to`.

**Next:** [10-obt-and-modern-modeling.md](10-obt-and-modern-modeling.md)

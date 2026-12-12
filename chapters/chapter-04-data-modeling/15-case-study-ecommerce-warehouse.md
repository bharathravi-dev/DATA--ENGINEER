# 15: Case Study: Building an E-commerce Warehouse ⭐

> The mini project for this chapter. It takes the shop's **OLTP database** from [Chapter 1](../chapter-01-sql/sample-data/postgresql.sql) and builds a tested **star schema** with a date dimension, an SCD Type 1 product dimension, an **SCD Type 2 customer dimension**, and a sales fact at order-line grain, loaded **incrementally and idempotently**.
> Code: [project/](project/), with SQL in `project/sql/` and the runner in `project/run_all.sh`. Everything here was run on PostgreSQL 18; the outputs below are real.

---

## 1. Requirements (what the business asked)

1. "Revenue by month and product category."
2. "Revenue by customer city, **as it was when they ordered**, and also by where they live now."
3. "Weekday vs weekend sales, and figures by **Indian fiscal year** (April–March)."
4. "Numbers must match the order system exactly, and loads must be safe to rerun."
5. "Keep the history of customers moving city."

## 2. Source profiling (Chapter 1's shop database)

| Source table | Grain | Notes found while profiling |
|---|---|---|
| `orders` | One row per order | Has `status` (CANCELLED orders exist); `amount` is the order total |
| `order_items` | One row per order line | **No line price**, only quantity → use the product list price |
| `products` | One row per product | Current price only |
| `customers` | One row per customer (current state) | The city is overwritten in the source |
| `customer_updates` | Change log of customer cities | Contains a duplicate row and no-change rows; customer 3 moved twice |

## 3. Design (Kimball's 4 steps)

| Step | Decision |
|---|---|
| Business process | Selling products (orders) |
| **Grain** | **One row per order line** (order_id + product) |
| Dimensions | `dim_date` (role: order date), `dim_customer` (**SCD2** on city, Type 1 on name), `dim_product` (SCD1), order_id as a **degenerate** dimension, order_status as a fact attribute |
| Facts | `quantity`, `unit_price`, `sales_amount` (additive) |

```
                 dim_date (date_key YYYYMMDD, year_month, weekday_flag, fiscal_year…)
                        │
dim_customer ───── fact_sales ───── dim_product
(customer_key per     PK (order_id, product_key)      (product_key, product_id,
 VERSION; valid_from/  date_key, customer_key,          name, category, list_price)
 valid_to/is_current)  product_key, order_status,
                       quantity, unit_price, sales_amount
```
**Key design decisions:**
- **Surrogate keys** from sequences; key `-1` = the **Unknown** member in each dimension.
- `fact_sales` has `PRIMARY KEY (order_id, product_key)`: the **database enforces the declared grain**.
- Validity periods are **half-open** `[valid_from, valid_to)`; `9999-12-31` marks the current version; a partial unique index guarantees **one current version per customer**.
- The fact's `customer_key` is looked up **as of the order date** (point-in-time join).
- Every load script is **idempotent** (`ON CONFLICT DO NOTHING / DO UPDATE`, IS DISTINCT FROM checks).

## 4. The load pipeline

| Script | What it does | Idempotency mechanism |
|---|---|---|
| [`01_schema.sql`](project/sql/01_schema.sql) | Creates `dw` tables, constraints, unknown members, run log | Drops and recreates the schema |
| [`02_load_dim_date.sql`](project/sql/02_load_dim_date.sql) | Calendar 2025–2027 with weekday and fiscal-year columns | `ON CONFLICT (date_key) DO NOTHING` |
| [`03_load_dim_product.sql`](project/sql/03_load_dim_product.sql) | SCD1: insert new products, overwrite changed ones | `NOT EXISTS` + `IS DISTINCT FROM` |
| [`04_load_dim_customer_scd2.sql`](project/sql/04_load_dim_customer_scd2.sql) | SCD2 as of `load_date`: stage → Type 1 name update → expire changed → insert new versions (one transaction) | Only real changes create versions |
| [`05_load_fact_sales.sql`](project/sql/05_load_fact_sales.sql) | Order lines up to `load_date`, with a point-in-time customer key and `-1` fallbacks | `ON CONFLICT (order_id, product_key) DO UPDATE` (status changes and late customer changes are re-applied) |
| [`06_tests.sql`](project/sql/06_tests.sql) | 8 model tests; **raises an error if any fails** (non-zero exit) | n/a |
| [`07_reports.sql`](project/sql/07_reports.sql) | The business questions | n/a |

The heart of the SCD2 step (excerpt):
```sql
-- template (excerpt of project/sql/04_load_dim_customer_scd2.sql)
UPDATE dw.dim_customer d SET valid_to = s.change_date, is_current = FALSE
FROM stage_customer s
WHERE d.customer_id = s.customer_id AND d.is_current AND d.city IS DISTINCT FROM s.city;

INSERT INTO dw.dim_customer (customer_key, customer_id, customer_name, city, valid_from)
SELECT NEXTVAL('dw.customer_key_seq'), s.customer_id, s.customer_name, s.city, …
FROM stage_customer s JOIN customers c USING (customer_id)
WHERE NOT EXISTS (SELECT 1 FROM dw.dim_customer d WHERE d.customer_id = s.customer_id AND d.is_current);
```
And the point-in-time fact lookup:
```sql
-- template (excerpt of project/sql/05_load_fact_sales.sql)
LEFT JOIN dw.dim_customer c
       ON c.customer_id = o.customer_id
      AND o.order_date >= c.valid_from AND o.order_date < c.valid_to
…
ON CONFLICT (order_id, product_key) DO UPDATE SET order_status = EXCLUDED.order_status, customer_key = EXCLUDED.customer_key, …
```

## 5. Run it

```bash
createdb dw_practice
cd chapters/chapter-04-data-modeling/project
./run_all.sh -d dw_practice            # add -h/-p/-U as needed
```
The runner simulates **three daily loads plus a rerun**:
```text
### load as of 2026-01-31
customer versions: 3, fact rows: 3
### load as of 2026-02-15
customer versions: 6, fact rows: 5
### load as of 2026-03-31
customer versions: 8, fact rows: 12
### rerun the last load (must change nothing)
### load as of 2026-03-31
customer versions: 8, fact rows: 12
```
> **Why three loads?** An incremental SCD2 load only sees the **state at each run**. If the very first load ran on 31 March, customer 3 would appear to have always lived in Coimbatore, and the Chennai and Madurai history would never be captured. Real pipelines run daily (or consume CDC events), and for backfills you **rebuild from the change log** ([file 07, section 5](07-slowly-changing-dimensions.md#5-rebuilding-scd2-from-a-change-log-window-functions)).

### Test results
```text
                               test                                | failures | result
-------------------------------------------------------------------+----------+--------
 fact grain unique (order_id, product_key)                         |        0 | PASS
 fact rows reconcile with source order lines (as of the last load) |        0 | PASS
 fact sales_amount reconciles with source (qty * price)            |        0 | PASS
 facts pointing to unknown customer (-1)                           |        0 | PASS
 facts pointing to unknown product (-1)                            |        0 | PASS
 customer with not exactly one current version                     |        0 | PASS
 overlapping or gapped SCD2 periods                                |        0 | PASS
 order_status accepted values                                      |        0 | PASS
```
If a test fails, `06_tests.sql` raises `model tests failed` and psql exits with code 3. (Verified by corrupting a fact row: the "unknown customer" test reports `FAIL`, and the run stops.)

## 6. Answers to the business questions

**Revenue by month and category**
| year_month | category | revenue |
|---|---|---|
| 2026-01 | Electronics | 61600.00 |
| 2026-02 | Furniture | 31000.00 |
| 2026-03 | Electronics | 61600.00 |
| 2026-03 | Furniture | 19000.00 |

**Revenue by city: as was vs as is**
| City (at order time) | Revenue | | City (current) | Revenue |
|---|---|---|---|---|
| Bangalore | 72800.00 | | Mysore | 79800.00 |
| Hyderabad | 60800.00 | | Hyderabad | 60800.00 |
| Mumbai | 19800.00 | | Mumbai | 19800.00 |
| Coimbatore | 12800.00 | | Coimbatore | 12800.00 |
| Mysore | 7000.00 | | | |

**Fiscal year and weekday/weekend**
| fiscal_year | weekday_flag | orders | revenue |
|---|---|---|---|
| 2026 | Weekday | 5 | 99600.00 |
| 2026 | Weekend | 2 | 73600.00 |

**Customer dimension history** (SCD2)
| customer_key | customer_id | city | valid_from | valid_to | is_current |
|---|---|---|---|---|---|
| -1 | | Unknown | 1900-01-01 | 9999-12-31 | t |
| 1 | 1 | Bangalore | 2025-11-01 | 2026-02-10 | f |
| 4 | 1 | Mysore | 2026-02-10 | 9999-12-31 | t |
| 2 | 2 | Mumbai | 2025-12-15 | 9999-12-31 | t |
| 3 | 3 | Chennai | 2026-01-07 | 2026-02-01 | f |
| 5 | 3 | Madurai | 2026-02-01 | 2026-03-01 | f |
| 7 | 3 | Coimbatore | 2026-03-01 | 9999-12-31 | t |
| 6 | 4 | Hyderabad | 2026-02-01 | 9999-12-31 | t |
| 8 | 5 | Pune | 2026-02-20 | 9999-12-31 | t |

These match the independent calculations in files 04 and 07: the same totals from different code paths, which is good evidence the pipeline is correct.

## 7. Extend it (portfolio ideas)

| Level | Extension |
|---|---|
| ⭐ | Add `dim_customer.segment` (Type 2) and a `first_order_date` attribute |
| ⭐ | Add a monthly periodic snapshot `fact_customer_month` (file 05) and an aggregate table, with a reconciliation test |
| ⭐⭐ | Add an accumulating snapshot `fact_order_fulfilment` with milestone dates (file 05) |
| ⭐⭐ | Add a **late-arriving** customer (an order for customer 6 before their master record) using inferred members (file 08) |
| ⭐⭐ | Port the pipeline to **Databricks**: Delta tables, identity/hash keys, the SCD2 MERGE (file 07, section 8), `REPLACE WHERE` facts, Workflows scheduling |
| ⭐⭐⭐ | Rewrite it as a **dbt** project: staging → intermediate → marts, a snapshot for SCD2, dbt tests, docs |
| ⭐⭐⭐ | Orchestrate with Airflow (one task per script, `load_date` = the logical date), with CI running the tests |

## 8. How to talk about it in an interview

> "I modeled an e-commerce sales process as a Kimball star schema at the order-line grain: conformed date, product and customer dimensions, with SCD Type 2 on customer city so we can report 'as was' and 'as is'. Loads are incremental and idempotent: SCD2 expire-and-insert inside a transaction, facts upserted on the grain key with a point-in-time customer lookup and unknown-member fallbacks. A test suite checks grain uniqueness, reconciliation against the source, SCD2 integrity and accepted values, and fails the run if anything is off. I ran three simulated daily loads plus a rerun to prove idempotency."

**Follow-ups to prepare for:** why order-line grain? · why surrogate keys? · how would you handle a late change to a customer's city? (the fact upsert re-applies point-in-time keys, or rebuild from the change log) · how does this map to Databricks? (file 11)

**Next:** [16-design-case-studies.md](16-design-case-studies.md)

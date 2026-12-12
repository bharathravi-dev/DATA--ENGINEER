# 14: Naming, Documentation, Model Tests & Data Contracts

## What you'll learn
- Naming conventions for layers, tables, columns and keys
- What to document for every model (grain, keys, sources, owners)
- ⭐ Model tests: uniqueness, not-null, referential integrity, accepted values, reconciliation (in SQL)
- Data contracts between producers and consumers
- Lineage

> PostgreSQL examples on [Chapter 1's data](../chapter-01-sql/sample-data/postgresql.sql).

---

## 1. Naming conventions

Pick one convention and apply it everywhere. A typical set:
| Object | Convention | Examples |
|---|---|---|
| Layers / schemas | `bronze`, `silver`, `gold` (or `raw`, `staging`, `marts`) | `prod.gold.fact_sales` |
| Fact tables | `fact_<process>` (or `fct_`) | `fact_sales`, `fact_payments`, `fact_inventory_daily` |
| Dimensions | `dim_<entity>` | `dim_customer`, `dim_date` |
| Bridges / aggregates / OBTs | `bridge_`, `agg_`, `obt_` | `bridge_customer_tag`, `agg_sales_monthly` |
| Staging (dbt) | `stg_<source>__<table>` | `stg_shop__orders` |
| Surrogate keys | `<entity>_key` | `customer_key` |
| Natural keys | `<entity>_id` (as in the source) | `customer_id` |
| Dates / timestamps | `<event>_date`, `<event>_at` / `_ts` | `order_date`, `shipped_at` |
| Booleans | `is_` / `has_` | `is_current`, `has_discount` |
| Amounts | Include the unit or currency where ambiguous | `amount_inr`, `weight_kg` |
| Audit columns | Leading underscore | `_loaded_at`, `_batch_id`, `_source_file` |
| Casing | `snake_case`, singular nouns for entities | `dim_customer` (not `DimCustomers`) |

Avoid reserved words (`order`, `date`, `user`), abbreviations only you understand, and spaces or mixed case (they cause quoting pain in Snowflake/Oracle; Chapter 1, file 04).

---

## 2. What to document for every model

| Item | Example for `gold.fact_sales` |
|---|---|
| **Grain** | One row per order line (order_id + product) |
| Primary/unique key | `(order_id, product_key)` |
| Foreign keys | `date_key → dim_date`, `customer_key → dim_customer` (SCD2 version), `product_key → dim_product` |
| Measures + definitions | `sales_amount` = quantity × unit price at order time, INR, before tax |
| Inclusions/exclusions | Includes cancelled orders (filter with `order_status`) |
| Sources and lineage | `silver.order_items`, `silver.orders` |
| Load pattern and frequency | Incremental MERGE, hourly, 3-day lookback |
| Owner and SLA | Data platform team; available by 06:00 IST |
| Known caveats | Unit price comes from the product list price before 2026-04 |

Store it **with the code**: table/column comments (`COMMENT ON`), dbt YAML docs, Unity Catalog descriptions, a data catalog (Unity Catalog, Purview, DataHub, Atlan). A **data dictionary** is the list of every column with its meaning, type, allowed values and example.

---

## 3. ⭐ Model tests in SQL

Every model should be tested **after every load**. A test is just a query that returns **failing rows** (zero rows = pass). First, a small star to test:
```sql
CREATE SCHEMA IF NOT EXISTS dw;
CREATE TABLE dw.dim_customer AS SELECT customer_id AS customer_key, customer_id, customer_name, city FROM customers;
CREATE TABLE dw.dim_product  AS SELECT product_id AS product_key, product_id, product_name, category FROM products;
CREATE TABLE dw.fact_sales AS
SELECT oi.order_id, o.customer_id AS customer_key, oi.product_id AS product_key, o.status AS order_status,
       oi.quantity, oi.quantity * p.price AS sales_amount
FROM order_items oi JOIN orders o USING (order_id) JOIN products p USING (product_id);
```
Then the test suite: one query per test, all combined into a report:
```sql
SELECT 'fact_sales grain is unique (order_id, product_key)' AS test,
       (SELECT COUNT(*) FROM (SELECT order_id, product_key FROM dw.fact_sales
                              GROUP BY 1, 2 HAVING COUNT(*) > 1) x) AS failures
UNION ALL
SELECT 'dim_customer key is unique',
       (SELECT COUNT(*) FROM (SELECT customer_key FROM dw.dim_customer GROUP BY 1 HAVING COUNT(*) > 1) x)
UNION ALL
SELECT 'fact keys are not null',
       (SELECT COUNT(*) FROM dw.fact_sales WHERE customer_key IS NULL OR product_key IS NULL)
UNION ALL
SELECT 'every fact customer exists in dim_customer (referential integrity)',
       (SELECT COUNT(*) FROM dw.fact_sales f
        WHERE NOT EXISTS (SELECT 1 FROM dw.dim_customer d WHERE d.customer_key = f.customer_key))
UNION ALL
SELECT 'order_status has only accepted values',
       (SELECT COUNT(*) FROM dw.fact_sales
        WHERE order_status NOT IN ('DELIVERED', 'SHIPPED', 'CANCELLED', 'PENDING'))
UNION ALL
SELECT 'sales_amount is non-negative',
       (SELECT COUNT(*) FROM dw.fact_sales WHERE sales_amount < 0)
UNION ALL
SELECT 'row count reconciles with the source (order_items)',
       ABS((SELECT COUNT(*) FROM dw.fact_sales) - (SELECT COUNT(*) FROM order_items));
```
| test | failures |
|---|---|
| fact_sales grain is unique (order_id, product_key) | 0 |
| dim_customer key is unique | 0 |
| fact keys are not null | 0 |
| every fact customer exists in dim_customer (referential integrity) | 0 |
| order_status has only accepted values | 0 |
| sales_amount is non-negative | 0 |
| row count reconciles with the source (order_items) | 0 |

Now simulate a broken load (a duplicated line, and an orphan customer) and watch the tests catch it:
```sql
INSERT INTO dw.fact_sales VALUES (1, 1, 1, 'DELIVERED', 1, 60000), (99, 42, 2, 'LOST', 1, 800);
SELECT 'grain unique' AS test,
       (SELECT COUNT(*) FROM (SELECT order_id, product_key FROM dw.fact_sales GROUP BY 1, 2 HAVING COUNT(*) > 1) x) AS failures
UNION ALL
SELECT 'referential integrity',
       (SELECT COUNT(*) FROM dw.fact_sales f WHERE NOT EXISTS (SELECT 1 FROM dw.dim_customer d WHERE d.customer_key = f.customer_key))
UNION ALL
SELECT 'accepted status values',
       (SELECT COUNT(*) FROM dw.fact_sales WHERE order_status NOT IN ('DELIVERED', 'SHIPPED', 'CANCELLED', 'PENDING'))
UNION ALL
SELECT 'row count reconciles', ABS((SELECT COUNT(*) FROM dw.fact_sales) - (SELECT COUNT(*) FROM order_items));
```
| test | failures |
|---|---|
| grain unique | 1 |
| referential integrity | 1 |
| accepted status values | 1 |
| row count reconciles | 2 |

In a pipeline, **any failure stops the publish** (or alerts), so bad data never reaches dashboards. The same tests exist as one-liners in **dbt** (`unique`, `not_null`, `relationships`, `accepted_values`), in Great Expectations / Soda, and as Lakeflow (DLT) expectations.

### Test checklist per model type
| Model | Tests |
|---|---|
| Every fact | Grain uniqueness, not-null FKs, RI to each dimension (or counts of `-1` unknowns), measure ranges, row/amount reconciliation with the source |
| Every dimension | Surrogate key unique; natural key unique **among current rows** |
| SCD2 dimension | Exactly one current row per natural key; no overlapping or gapped validity periods (see [file 07](07-slowly-changing-dimensions.md), "Try it yourself" question 4) |
| Aggregates | Totals equal the detail fact |
| Freshness | `MAX(_loaded_at)` within the SLA |

---

## 4. Data contracts

A **data contract** is an agreement between a data **producer** (an app team or a source system) and **consumers** (data engineering, analytics) about the shape and quality of the data:
```yaml
# template: data contract for the orders feed (illustrative format)
dataset: shop.orders
owner: checkout-team@company.com
schema:
  - {name: order_id,    type: int,       required: true, unique: true}
  - {name: customer_id, type: int,       required: true}
  - {name: order_date,  type: date,      required: true}
  - {name: amount,      type: "decimal(12,2)", required: true, min: 0}
  - {name: status,      type: string,    allowed: [PENDING, SHIPPED, DELIVERED, CANCELLED]}
sla: {freshness: "1 hour", availability: "99.5%"}
change_policy: "breaking changes announced 30 days ahead; new optional columns allowed"
```
- Breaking changes (a renamed or removed column, a changed type) are caught **before** they break pipelines: the contract is validated in CI and at ingestion.
- They're a key idea in **data mesh** (domains own their "data products").
- Tools: dbt model contracts (`contract: {enforced: true}`), Data Contract Specification / ODCS, schema registries for Kafka (Avro/Protobuf compatibility rules).

---

## 5. Lineage

**Lineage** = which sources and transformations produce each table and column. It answers "what breaks if this source column changes?" and "where does this dashboard number come from?"
| Tool | Lineage |
|---|---|
| Unity Catalog | Automatic table- and column-level lineage for Databricks workloads |
| dbt | A model DAG (`ref()` graph) + docs site |
| OpenLineage / Marquez | Open standard; Airflow and Spark integrations |
| Purview, DataHub, Atlan, Collibra | Enterprise catalogs |

---

## Common mistakes
1. No documented grain or owner for Gold tables
2. Tests only on the source, none on the models
3. Tests that run but don't block publishing
4. Inconsistent names (`cust_id`, `customerId`, `CustomerID` in one warehouse)
5. Silent breaking schema changes from producers (no contract)

## Interview questions
1. What naming conventions do you use for warehouse tables and keys?
2. What should be documented for a fact table?
3. Which tests would you put on a fact table? An SCD2 dimension?
4. What is a data contract? Why are they useful?
5. What is data lineage? Which tools provide it?
6. How do you check referential integrity when the warehouse doesn't enforce foreign keys?

## Try it yourself (answers in [18-solutions.md](18-solutions.md#14-naming-documentation-contracts))
1. Write `COMMENT ON TABLE` / `COMMENT ON COLUMN` statements documenting the grain and `sales_amount` of `dw.fact_sales`.
2. Write a test returning the customers in an SCD2 dimension that have **zero or more than one** current row.
3. Write a freshness test that fails if the latest `order_date` in the fact is more than 2 days older than the latest order in the source.

**Next:** [15-case-study-ecommerce-warehouse.md](15-case-study-ecommerce-warehouse.md)

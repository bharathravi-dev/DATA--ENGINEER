# 10: One Big Table (OBT) & the Modern Modeling Stack

## What you'll learn
- One Big Table / wide tables: what they are, pros and cons, and how to build them **from** a star
- Activity schema and event-centric models (awareness)
- The dbt-style layering: sources → staging → intermediate → marts
- Semantic and metrics layers: defining "revenue" once
- How to pick between star, OBT and vault in a modern stack

> PostgreSQL examples on [Chapter 1's data](../chapter-01-sql/sample-data/postgresql.sql).

---

## 1. One Big Table (OBT)

An **OBT** is a single, very wide, denormalized table: the fact columns **plus** all the dimension attributes, pre-joined.
```sql
CREATE SCHEMA IF NOT EXISTS mart;
-- Built FROM the source models: grain = one row per order line
CREATE TABLE mart.obt_sales AS
SELECT o.order_id, o.order_date,
       TO_CHAR(o.order_date, 'YYYY-MM')       AS order_month,
       EXTRACT(ISODOW FROM o.order_date) IN (6, 7) AS is_weekend,
       o.status                               AS order_status,
       c.customer_id, c.customer_name, c.city AS customer_city, c.signup_date,
       p.product_id, p.product_name, p.category,
       oi.quantity, p.price AS unit_price, oi.quantity * p.price AS sales_amount
FROM order_items oi
JOIN orders o    ON o.order_id = oi.order_id
JOIN customers c ON c.customer_id = o.customer_id
JOIN products p  ON p.product_id = oi.product_id;

-- Queries need no joins at all
SELECT customer_city, category, SUM(sales_amount) AS revenue
FROM mart.obt_sales WHERE order_status <> 'CANCELLED'
GROUP BY customer_city, category ORDER BY customer_city, category;
```
| customer_city | category | revenue |
|---|---|---|
| Bangalore | Electronics | 60800 |
| Bangalore | Furniture | 19000 |
| Chennai | Electronics | 800 |
| Chennai | Furniture | 12000 |
| Hyderabad | Electronics | 60800 |
| Mumbai | Electronics | 800 |
| Mumbai | Furniture | 19000 |

| ✅ Pros | ❌ Cons |
|---|---|
| The simplest possible queries (great for analysts, BI tools, ML features) | Huge redundancy: every attribute repeated on every row (columnar compression helps a lot) |
| Fast on columnar engines: no joins, column pruning | A change to a dimension attribute means **rebuilding** the whole table |
| Easy to explain | History handling is awkward (which version of the customer is on each row?) |
| | Many OBTs → definitions drift between them; a new question may need a new OBT |
| | Mixing grains (order-level and line-level measures) tempts double counting |

**Best practice:** build OBTs **on top of** a dimensional (or vault) core, as consumption-specific outputs, not **instead of** a model. A star is the reusable foundation; OBTs are convenient views of it.
```
Silver (clean entities) → Gold star schema (facts + conformed dims) → OBT / wide marts for specific dashboards and ML
```

---

## 2. Event-centric models & the activity schema (awareness)

Product analytics (clickstream, app events) often use an **event table**: one row per event, with `entity_id`, `event_type`, `timestamp` and a JSON/struct of properties. The **activity schema** standardises this into a single "activity stream" table per entity (customer), with features like `activity_occurrence` and `activity_repeated_at`, so funnel and retention questions become simple self-joins.
| Model | Good for |
|---|---|
| Star schema | Business processes with stable dimensions (sales, finance, inventory) |
| Event / activity stream | Behaviour analytics: funnels, sessions, retention (Chapter 1's sessionization pattern) |
| OBT | Specific dashboards, ML training tables |

---

## 3. The dbt-style layering (analytics engineering)

**dbt** popularised a layered SQL modeling structure that maps neatly onto medallion layers:
| dbt layer | Purpose | Example model | Medallion |
|---|---|---|---|
| **sources** | Declared raw tables (with freshness checks) | `source('shop', 'orders')` | Bronze |
| **staging** (`stg_`) | One model per source table: rename, cast, light cleaning, **no joins** | `stg_shop__orders` | Silver (early) |
| **intermediate** (`int_`) | Reusable joins and business logic | `int_order_lines_enriched` | Silver |
| **marts** (`dim_`, `fct_`) | Business-facing star schemas / wide tables per domain | `dim_customer`, `fct_sales` | Gold |
| **snapshots** | SCD2 history of sources (file 07) | `customers_snapshot` | Silver |

```sql
-- template: models/marts/fct_sales.sql (dbt)
{{ config(materialized='incremental', unique_key=['order_id', 'product_id']) }}
SELECT l.order_id, l.product_id, d.date_key, c.customer_key, l.quantity, l.sales_amount
FROM {{ ref('int_order_lines_enriched') }} l
JOIN {{ ref('dim_customer') }} c
  ON c.customer_id = l.customer_id AND l.order_date >= c.valid_from AND l.order_date < c.valid_to
JOIN {{ ref('dim_date') }} d ON d.full_date = l.order_date
{% if is_incremental() %}
WHERE l.order_date >= (SELECT MAX(order_date) - INTERVAL '3 days' FROM {{ this }})   -- reprocess a lookback window
{% endif %}
```
dbt also adds **tests** (unique, not_null, relationships, accepted_values), **documentation** and **lineage graphs**. That's the "contracts and quality" side of modeling (file 14). The same layering works with plain Databricks SQL or PySpark jobs.

---

## 4. Semantic and metrics layers

**Problem:** even with a clean star, five dashboards can compute "revenue" five ways (with or without cancelled orders, tax, refunds…).
**Solution:** define metrics **once**, centrally, on top of the models, and have every tool query through that definition:
```yaml
# template: a metric definition (dbt Semantic Layer / MetricFlow style)
metrics:
  - name: net_revenue
    description: "Sales amount excluding cancelled orders, before tax"
    type: simple
    type_params:
      measure: sales_amount
    filter: "{{ Dimension('order__order_status') }} != 'CANCELLED'"
```
| Tool | Semantic layer |
|---|---|
| dbt Semantic Layer (MetricFlow) | YAML metrics served to BI tools |
| Databricks | Unity Catalog **metric views**, AI/BI Genie spaces |
| Snowflake | Semantic views |
| Looker | LookML |
| Power BI | The semantic model (DAX measures), "Direct Lake" on lakehouse tables |
| Cube, AtScale | Standalone semantic layers |

**Why data engineers care:** the semantic layer relies on clean grains, conformed dimensions and well-defined facts. A bad model can't be fixed with a semantic layer.

---

## 5. Choosing an approach today

```
                       ┌─────────────── consumption ───────────────┐
Bronze (raw) ─► Silver (clean entities, SCD2, maybe Data Vault) ─► Gold: STAR SCHEMAS ─► OBT / aggregates / metrics layer
```
| Question | If yes… |
|---|---|
| Many volatile sources plus strong audit? | Consider Data Vault in Silver |
| Multiple business processes sharing customers/products/dates? | **Star schemas with conformed dimensions** in Gold |
| A specific dashboard or ML model needs speed and simplicity? | An OBT built from the stars |
| Many tools and teams defining metrics? | Add a semantic/metrics layer |

---

## Common mistakes
1. OBT as the **only** model (no reusable core; definitions drift)
2. Mixing grains in a wide table
3. dbt projects where staging models contain joins and business logic (layers blur)
4. Defining the same metric differently in each BI report
5. Treating the semantic layer as a fix for a poor underlying model

## Interview questions
1. What is One Big Table? What are its pros and cons compared with a star schema?
2. How would you structure a dbt project?
3. What is a semantic layer, and why use one?
4. Where do OBTs fit in a medallion architecture?
5. How do you model clickstream data for funnel analysis?

## Try it yourself (answers in [18-solutions.md](18-solutions.md#10-obt-and-modern-modeling))
1. Using `mart.obt_sales`, compute the number of distinct customers and the revenue per month (non-cancelled).
2. The customer "Anil" moves to Mysore. What has to happen to `mart.obt_sales` in an OBT-only design, compared with a star schema with an SCD2 customer dimension?
3. Sketch the dbt model names (staging → intermediate → marts) for the Chapter 1 shop data.

**Next:** [11-lakehouse-modeling.md](11-lakehouse-modeling.md)

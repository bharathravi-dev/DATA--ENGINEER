# 06: Design: A Data Warehouse for an E-commerce Company

> "Design the analytics warehouse for an online marketplace." This one is mostly modelling: declare the grain, design facts and dimensions, handle history, and prove the numbers match the source. Platform choices matter less than getting revenue right.

**Lab:** [project/labs/lab_05_ecommerce_warehouse.py](project/labs/lab_05_ecommerce_warehouse.py) · output [results/labs/lab_05_ecommerce_warehouse.txt](project/results/labs/lab_05_ecommerce_warehouse.txt) · background: Ch 4 (modelling), Ch 17 (dbt and cloud warehouses)

---

## 1. Clarify
- Business processes: orders, payments, refunds, deliveries, marketing spend, inventory/menus.
- Users: finance (exact revenue, daily close), marketing (acquisition, cohorts), ops (delivery times), execs (KPIs).
- Volume: 2M orders/day, ~5 lines each; 10 years of history; 300 analysts; BI tool + ad-hoc SQL.
- Freshness: daily for finance; hourly for ops/marketing.

## 2. Design
```
OLTP (orders, payments, customers, products) --CDC (lesson 05)--> bronze --> silver (conformed, cleaned)
marketing APIs, payment gateway files ---------batch ingestion---> bronze --> silver
silver --dbt--> marts:  fact_order_line, fact_payment, fact_refund, fact_delivery
                         dim_customer (SCD2), dim_product (SCD2), dim_restaurant, dim_date, dim_city
        --> semantic layer (metric definitions: net_revenue, AOV, active customers) --> BI / SQL
reconciliation: fact totals vs source and vs payment gateway settlements, every load
```
Platform: a lakehouse (Delta + SQL warehouse) or a cloud warehouse (Snowflake, BigQuery, Redshift, Fabric) are both fine at this scale; choose by what the company already runs and how much ML/streaming shares the data (Ch 25 has the trade-off).

## 3. Deep dives
**Grain first.** The lab's fact is *one row per order line* (order_id, product_id): additive measures qty, gross, discount, net. Mixing grains (order-level delivery fee on line rows) is the most common modelling bug: it double-counts when summed. Put order-level measures in an order-grain fact, or allocate them explicitly.

**SCD2 dimensions answer "as it was".** 120 of 800 customers moved city or became gold during March. Revenue by tier at the time of the order vs with current values:
```
SCD2 (as it was):   gold 450,986   silver 5,678,008
type-1 (as it is):  gold 844,154   silver 5,284,840
```
Neither is wrong; they answer different questions. Keep SCD2 with a current flag so both are easy. Note where the history came from: the OLTP table only holds current values, so you need the snapshot + change capture. Without CDC, SCD2 is impossible after the fact.

**Reconciliation.** The fact table must match the source: same line count (the SCD2 join can drop or double rows if validity ranges overlap or have gaps) and the same net total. The lab asserts both. In production also reconcile revenue to the payment gateway's settlement files (Ch 20 finance-close).

**Semantic layer.** "Revenue" means gross? net of discounts? of refunds? delivered only? Define each metric once (dbt semantic layer / MetricFlow, LookML, Cube, Databricks metric views ⚠️ VERIFY) so every dashboard agrees (Ch 25).

**Performance.** Partition/cluster facts by date, cluster by common filters (city, restaurant); aggregate tables for the top dashboards; materialised views where the platform supports incremental refresh.

## 4. Failure handling, cost, security, monitoring
- **Failures/idempotency:** dbt incremental models with unique keys (MERGE); late-arriving dimensions handled with "unknown" members then corrected (Ch 4).
- **Cost:** separate warehouses/compute for ELT vs BI; auto-suspend; incremental models instead of full rebuilds; watch the biggest queries.
- **Security:** row-level security by region; masked PII; finance marts restricted.
- **Monitoring:** dbt tests on keys and relationships, freshness checks, reconciliation results on a dashboard finance trusts.

## 5. Follow-ups
- *"Marketing wants cohort retention."* A customer-month grain snapshot fact or a cohort mart built from `fact_order_line` + `dim_customer.first_order_date`.
- *"Refunds arrive weeks later."* A separate refund fact at refund grain, linked to the order; revenue metrics subtract refunds by refund date or order date (agree which).
- *"Why not one big wide table?"* Fine as a serving layer for one dashboard; the star schema is the maintainable source for many.

## Check yourself
1. Declare the grain for a payments fact and a deliveries fact.
2. Why does the SCD2 join need non-overlapping, gap-free ranges?
3. Give two definitions of revenue and say where you'd define them once.
4. What two reconciliations would you run every load?

---

**Next:** [07: Design: A Real-Time Fraud Detection Pipeline](07-realtime-fraud-detection.md)

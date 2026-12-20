# 15: Solutions

Run `python solutions/solutions.py` from `project/`: `Summary: 6 of 6 exercises check out`. Full output: [project/results/solutions_output.txt](project/results/solutions_output.txt).

## 1. Top SKUs per city
```sql
WITH lines AS (SELECT v:order_id::INT order_id, v:restaurant.city::STRING city, i.value:sku::STRING sku, i.value:qty::INT qty
               FROM raw.order_events, LATERAL FLATTEN(input => v:items) i WHERE v:status::STRING = 'placed'
               QUALIFY ROW_NUMBER() OVER (PARTITION BY v:order_id, i.index ORDER BY v:event_ts) = 1)
SELECT city, sku, SUM(qty) AS units FROM lines GROUP BY city, sku
QUALIFY RANK() OVER (PARTITION BY city ORDER BY SUM(qty) DESC, sku) <= 2;
```
```
Bengaluru  CHI-7  36 | Bengaluru  PIZ-1  29 | Chennai  SOU-2  36 | Chennai  SOU-6  35
Hyderabad  CHI-6  43 | Hyderabad  NOR-3  38 | Pune     CHI-2  38 | Pune     NOR-9  29
```
The first QUALIFY stops duplicate events double-counting lines. (Real Snowflake also accepts `GROUP BY ALL` with QUALIFY; the local emulator doesn't.)

## 2. Refunds after delivery
`LAG(status)` and `LAG(ts)` over `PARTITION BY order_id ORDER BY ts`, then `WHERE status = 'refunded' AND prev_status = 'delivered'`: **22 refunds, on average 25.3 hours after delivery**. `SELECT DISTINCT` first so duplicate events don't create fake transitions.

## 3. Duplicates
`QUALIFY ROW_NUMBER() OVER (PARTITION BY v:order_id, v:status, v:event_ts ORDER BY 1) > 1` → **14**, same as Python.

## 4. Reverse FLATTEN
`ARRAY_AGG(OBJECT_CONSTRUCT('sku', sku, 'qty', qty)) WITHIN GROUP (ORDER BY line_no)` rebuilds `[{'sku': 'PIZ-5', 'qty': 1}, {'sku': 'BIR-6', 'qty': 1}, {'sku': 'PIZ-8', 'qty': 1}]`, equal to the source. `WITHIN GROUP` keeps line order.

## 5. Warehouse for steady short queries
```
XS: query 8.0 s, 10.01 credits/day   S: 4.0 s, 20.02   M: 2.0 s, 40.03
```
A query every 36 s keeps the warehouse running all 10 hours whatever the size, so cost is just hours × rate: XS wins. Bigger only if users need faster answers, or if queries queue (then multi-cluster XS before a bigger size).

## 6. A FINANCE role
`GRANT ROLE analyst TO ROLE finance; GRANT ROLE finance TO ROLE sysadmin;` plus all cities in the row-access mapping. Finance inherits analyst privileges (marts, BI warehouse), sees 3 rows with masked phones, and has no INSERT on raw.

## 7. A 4 TB table, two access patterns
Cluster by `order_date` (or `TO_DATE(order_ts)`) if pruning is poor (check `SYSTEM$CLUSTERING_INFORMATION` first: time-ordered loads may already be clustered). Add **search optimization** on `EQUALITY(customer_id)` for the support lookups. Don't add `customer_id` to the clustering key: it would dilute date pruning.

## 8. Warehouses and roles for 40 people
| Warehouse | Size | Settings | Used by |
|---|---|---|---|
| WH_LOAD | XS | suspend 60 s | Loader service users (Snowpipe is serverless anyway) |
| WH_TRANSFORM | M | suspend 60 s, statement timeout 1 h | dbt service user |
| WH_BI | S, multi-cluster 1–3 | suspend 300 s | BI tool service user |
| WH_ADHOC | S | suspend 60 s, timeout 30 min | Analysts and engineers |
| WH_DS | L (or Snowpark-optimized) | suspend 60 s | Data science |
Each gets a resource monitor (notify 75%, suspend 100%) and an account-level monitor on top. Roles: access roles per schema (`raw_rw`, `marts_ro`...) granted to functional roles (`loader`, `transformer`, `analyst`, `data_scientist`), all rolled up to SYSADMIN; SCIM from the identity provider maps people to functional roles.

## 9. Which mechanism
(a) Revenue mart: **dynamic table** (pure SELECT, lag in minutes). (b) SCD2: **stream + task** with the MERGE + INSERT (custom logic, exact change handling), or a dbt snapshot. (c) External API per row: **stream + task** calling an external function / external access integration, or do it outside Snowflake (Airflow), because dynamic tables can't call external services.

## 10. The bill doubled
1. `METERING_DAILY_HISTORY` / `METERING_HISTORY` by `service_type`: warehouses or a serverless feature (clustering, search optimization, pipes, dynamic tables)?
2. `WAREHOUSE_METERING_HISTORY` by warehouse and day: which one and since when?
3. `QUERY_ATTRIBUTION_HISTORY` + `QUERY_HISTORY`: top queries by credits; new queries; same query running far more often (a dashboard refresh loop, a task schedule changed to 1 minute)?
4. `WAREHOUSE_EVENTS_HISTORY`: size or auto-suspend changes.
5. `TABLE_STORAGE_METRICS`: time-travel/fail-safe growth from a table rewritten daily.
Then fix, and add resource monitors and budgets so the next spike alerts on day 1.

## 11–12 (trial account)
Restore by `CREATE TABLE ... CLONE core.orders BEFORE(STATEMENT => '<bad query id>')` then `ALTER TABLE ... SWAP WITH`, or `INSERT OVERWRITE INTO core.orders SELECT * FROM core.orders AT(OFFSET => -600)`. For 12, compare `SELECT COUNT(*), SUM(IFF(status='delivered', amount, 0)) FROM core.orders` with the local batch 2 numbers (746, 790,351.26).

---

**Next:** [16: Interview Questions](16-interview-questions.md)

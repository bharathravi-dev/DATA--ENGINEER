# 13: Solutions

> Exercises 4, 5, 13–16, 18, 19 and 22 are checked by [project/solutions/solutions.py](project/solutions/solutions.py) on a copy of the dbt project; output in [results/solutions.txt](project/results/solutions.txt) (run 2026-12-15). Cloud answers (Snowflake, BigQuery, Redshift, Databricks) are ⚠️ NOT RUN.

## A. Warehouses
**1.** Storage (compressed micro-partitions on object storage, TB/month), compute (virtual warehouses, credits per second while running), cloud services (metadata, optimizer, security; free up to ~10% of compute ⚠️ VERIFY). Compute clusters are independent and all read the same storage, so the ELT warehouse and the BI warehouse never compete for CPU or memory; they only share data.

**2.** (a) Rows arrive in random date order (backfills, late data) so every micro-partition spans many dates → cluster key `order_date` or re-insert sorted. (b) The filter wraps the column in a function (`WHERE to_char(order_date) = ...` or a cast on the wrong side) so pruning can't use min/max → filter on the raw column. (c) The filter is on a joined dimension, not on the fact column (`d.date = ...` joined on a surrogate key) → filter on the fact's date column too. Check with the query profile: "partitions scanned / partitions total".

**3.**
```sql
SELECT * FROM fct_orders AT (OFFSET => -2*60*60);
UNDROP TABLE fct_orders;
CREATE DATABASE foodrun_dev CLONE foodrun;
```

**4.** Output: `2 / 120 groups, 0.20 MB (vs 1 / 24 groups, 0.5 MB with 50k rows)`. Smaller blocks prune more precisely (less data read for selective filters), but mean more metadata, more per-block overhead and worse compression for large scans. Warehouses choose 50–500 MB micro-partitions (Snowflake) or ~128 MB–1 GB files (Delta) as a balance.

**5.** Per query: 2 TiB × (7/700/8) × 6.25 = USD 0.0156. Slots: 100 × 24 × 0.06 × 30 = USD 4,320/month. Break-even ≈ **9,216 queries/day**. Below that, on-demand on a well-partitioned table is cheaper; this is why table design comes before buying capacity.

**6.**
```sql
CREATE TABLE analytics.events (event_ts TIMESTAMP, event_date DATE, country STRING, user_id INT64, event_name STRING, props JSON)
PARTITION BY event_date
CLUSTER BY country, event_name
OPTIONS (require_partition_filter = TRUE, partition_expiration_days = 400);
```
Plus `maximum_bytes_billed` on the BI service account and a custom per-user daily quota.

**7.** `fct_orders`: `DISTKEY(customer_id)` (the biggest join: 80 M customers would be expensive to broadcast) and `COMPOUND SORTKEY(order_date)`. `dim_restaurants`: `DISTSTYLE ALL` (tiny, copied to every node, so the restaurant join is local). `dim_customers`: `DISTKEY(customer_id)` so its join with the fact is co-located. Or start with `AUTO` and check `SVV_TABLE_INFO` skew and the query plan for `DS_BCAST_INNER` / `DS_DIST_BOTH` (data movement).

**8.**
```sql
SELECT TOP 50 city, month, orders, revenue, rnk
FROM (
  SELECT restaurant_city AS city, DATETRUNC(month, ordered_at) AS month, COUNT_BIG(*) AS orders, SUM(amount_rupees) AS revenue,
         ROW_NUMBER() OVER (PARTITION BY DATETRUNC(month, ordered_at) ORDER BY SUM(amount_rupees) DESC) AS rnk
  FROM marts.fct_orders
  WHERE ordered_at >= DATEADD(day, -90, CAST(GETDATE() AS date)) AND status = 'delivered'
  GROUP BY restaurant_city, DATETRUNC(month, ordered_at)
) AS t
WHERE rnk <= 3
ORDER BY month, rnk;
```
TOP and ORDER BY outside the subquery, explicit GROUP BY expressions, DATEADD instead of INTERVAL. (`DATETRUNC` needs SQL Server 2022 / Fabric ⚠️ VERIFY on Synapse dedicated pools; there use `DATEFROMPARTS(YEAR(x), MONTH(x), 1)`.)

## B. dbt basics
**9.**
```yaml
# _sources.yml: add under tables
      - name: refund_requests
```
```sql
-- models/staging/stg_refund_requests.sql
select id as refund_request_id, order_id, requested_at, lower(trim(reason)) as reason
from {{ source('foodrun_app', 'refund_requests') }}
```
```yaml
  - name: stg_refund_requests
    columns:
      - name: refund_request_id
        data_tests: [unique, not_null]
      - name: order_id
        data_tests:
          - relationships: {arguments: {to: ref('stg_orders'), field: order_id}}
```

**10.** `+mart_city_daily_revenue`: the mart and all ancestors: the seed city_regions, the snapshot, stg_orders, int_orders_enriched (inlined), fct_orders, plus their tests. `stg_orders+ --exclude dim_customers`: stg_orders, fct_orders, mart_city_daily_revenue and their tests (int_orders_enriched is ephemeral, so it's compiled into fct_orders).

**11.** No DAG edge: dbt may build the new model before fct_orders is updated (or in parallel), lineage and docs miss it, `state:modified+` won't select it when fct_orders changes, and in dev/CI it reads **production** `marts.fct_orders` instead of the dev version (or fails where that schema doesn't exist).

**12.** Possible (merge on customer_id with a filter on `updated_at` of customers **and** of their orders), but lifetime metrics change whenever a customer orders, so most rows change anyway, and the logic gets fragile. A 500 k-row dimension rebuilds in seconds as a table. Make it incremental only when it is huge and its changes are easy to detect.

**13.** Output: `current filter, late order loaded? False` → `3-day lookback, late order loaded? True | duplicates: 0`. The filter becomes `updated_at > (select max(updated_at) - interval 3 day from {{ this }})`; the merge on `unique_key` keeps it duplicate-free. The cost is re-reading 3 days each run; size the window from how late data really arrives (measure `_loaded_at - updated_at`).

**14.** Output: `ignore: new_col in table? False (run succeeded, column silently not added)`. Use `append_new_columns` or `fail` for important models; `sync_all_columns` also drops removed columns.

## C. Tests, snapshots, Jinja
**15.**
```sql
{% test not_in_future(model, column_name) %}
select * from {{ model }} where {{ column_name }} > current_timestamp
{% endtest %}
```
Applied as `- name: ordered_at` / `data_tests: [not_in_future]`. Output: `PASS not_in_future_stg_orders_ordered_at`. (Mind timezones: compare in UTC.)

**16.** `tests/assert_no_customer_over_50_orders_a_day.sql`:
```sql
select customer_id, order_date, count(*) as n from {{ ref('stg_orders') }} group by 1, 2 having count(*) > 50
```
Output: `PASS`. Consider `severity: warn` because this is a fraud/anomaly signal rather than broken data.

**17.**
```yaml
unit_tests:
  - name: test_mart_sums_delivered_by_method
    model: mart_city_daily_revenue
    given:
      - input: ref('fct_orders')
        rows:
          - {order_date: '2026-03-01', restaurant_city: Pune, region: West, amount_rupees: 100.00, payment_method: upi,  counts_as_revenue: true}
          - {order_date: '2026-03-01', restaurant_city: Pune, region: West, amount_rupees: 50.00,  payment_method: card, counts_as_revenue: true}
          - {order_date: '2026-03-01', restaurant_city: Pune, region: West, amount_rupees: 70.00,  payment_method: upi,  counts_as_revenue: false}
    expect:
      rows:
        - {order_date: '2026-03-01', city: Pune, delivered_orders: 2, revenue: 150.00, revenue_upi: 100.00, revenue_card: 50.00, revenue_cash: 0, revenue_wallet: 0}
```
(Unit tests on an incremental parent may need `overrides: {macros: {is_incremental: false}}` on the child's inputs ⚠️ VERIFY; here the mart is a table, so it's not needed.)

**18.** Output:
```
(5, 'Pune',      2026-12-15 08:34:41, 2026-12-15 08:34:47)
(5, 'Hyderabad', 2026-12-15 08:34:47, None)
```
With `check`, dbt doesn't know when the change happened, so validity starts at **snapshot run time** (today), not 2026-03-05 09:00. Point-in-time joins on business timestamps then attribute the move to the wrong day. Prefer `timestamp` when a trustworthy updated_at exists.

**19.**
```sql
{% macro limit_in_dev(n) -%}{% if target.name == 'dev' %}limit {{ n }}{% endif %}{%- endmacro %}
```
Output: dev compiles to `... limit 10`, ci to no limit.

**20.**
```sql
{% macro count_marts() %}
  {% set rels = run_query("select table_name from information_schema.tables where table_schema = 'marts'") %}
  {% for r in rels.rows %}
    {% set n = run_query("select count(*) from marts." ~ r[0]).columns[0].values()[0] %}
    {{ log(r[0] ~ ": " ~ n, info=True) }}
  {% endfor %}
{% endmacro %}
```
`dbt run-operation count_marts`. (Or `dbt_utils.get_relations_by_schema` to list relations portably.)

## D. Production
**21.**
```yaml
prod:
  type: databricks
  host: "{{ env_var('DATABRICKS_HOST') }}"
  http_path: "{{ env_var('DATABRICKS_HTTP_PATH') }}"
  auth_type: oauth
  client_id: "{{ env_var('DATABRICKS_CLIENT_ID') }}"
  client_secret: "{{ env_var('DBT_ENV_SECRET_DATABRICKS_CLIENT_SECRET') }}"
  catalog: foodrun
  schema: marts
  threads: 8
```
⚠️ NOT RUN, ⚠️ VERIFY key names in dbt-databricks docs. Host, http_path and client id are configuration (env vars); the secret comes from the CI secret store with the `DBT_ENV_SECRET_` prefix so it's masked in logs.

**22.** Output: `['dim_customers', 'fct_orders', 'int_orders_enriched', 'mart_city_daily_revenue', 'stg_orders']`. The `+` selects every descendant: anything reading stg_orders could change, so CI rebuilds and tests them all. For huge DAGs, teams sometimes use `state:modified+1` or limit to models with contracts, accepting some risk.

**23.** Deleted orders stay in the warehouse forever (cursor sync never sees deletes), so order counts and revenue are too high. Fixes: switch the connector to log-based CDC (Fivetran then sets `_fivetran_deleted = true`; filter it out in staging), ask the app team for soft deletes, or schedule periodic re-syncs. Add a reconciliation test (daily counts vs the source) so it can't happen silently again.

**24.** One reasonable design:
```
Postgres app DB --Debezium CDC--> Kafka --+--> Spark streaming --> Delta bronze (Ch 13/14) --> warehouse external tables
Salesforce, Stripe --Fivetran--> raw schemas                    |
Kafka clickstream --Snowpipe Streaming / Kafka connector--> raw.events
                         Snowflake (or Databricks SQL)
dbt: staging -> intermediate -> marts (+ snapshots), dev/ci/prod databases, zero-copy clones for CI
Airflow (or dbt Cloud): freshness -> dbt build -> assets notify dashboards; alerts to Slack
GitHub Actions: SQLFluff, dbt parse, unit tests, slim CI with --defer; deploy on merge
Quality: dbt tests + reconciliation, source freshness, Elementary/Monte Carlo (Ch 20)
Cost: separate ELT/BI warehouses, auto-suspend 60 s, resource monitors, partition/cluster big facts, query tags
```
Justify each choice: CDC for the app DB (deletes, volume), managed connectors for SaaS, slim CI for speed, and freshness first in the daily run.

---

**Next:** [14: Interview Questions](14-interview-questions.md)

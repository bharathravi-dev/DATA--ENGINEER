# 06: Tests and Documentation

> A dbt test is a SELECT that returns the bad rows; zero rows = pass. Tests run right after each model in `dbt build`, so bad data stops before it reaches the marts. Docs and lineage are generated from the same YAML.

## What you'll learn
- Generic tests (built-in and custom), singular tests, unit tests
- Severity, `store_failures`, and what a failing build means for the orchestrator
- Source freshness
- Descriptions, docs blocks, exposures, `dbt docs`

**Lab:** [project/labs/lab_06_tests_docs.py](project/labs/lab_06_tests_docs.py) · output [results/labs/lab_06_tests_docs.txt](project/results/labs/lab_06_tests_docs.txt)

---

## 1. Data tests
```yaml
# models/staging/_staging.yml
models:
  - name: stg_orders
    columns:
      - name: order_id
        data_tests: [unique, not_null]
      - name: status
        data_tests:
          - accepted_values:
              arguments:
                values: ['placed', 'delivered', 'cancelled', 'refunded']
      - name: amount_rupees
        data_tests: [positive_value]          # custom generic test
      - name: customer_id
        data_tests:
          - relationships:
              arguments: {to: ref('stg_customers'), field: customer_id}
```
- Built-in generic tests: `unique`, `not_null`, `accepted_values`, `relationships`. Packages add many more (`dbt_utils`, `dbt_expectations`, Elementary).
- The key is `data_tests:` (older projects say `tests:`); test parameters go under `arguments:` in recent dbt versions ⚠️ VERIFY for your version.
- **Custom generic test** (reusable, takes `model` and `column_name`):
  ```sql
  -- tests/generic/positive_value.sql
  {% test positive_value(model, column_name) %}
  select * from {{ model }} where {{ column_name }} <= 0
  {% endtest %}
  ```
- **Singular test**: a one-off SQL file in `tests/` that returns failing rows. Ours checks the mart reconciles with staging:
  ```sql
  -- tests/assert_mart_revenue_matches_orders.sql
  with mart as (select round(sum(revenue), 2) as r from {{ ref('mart_city_daily_revenue') }}),
       src  as (select round(sum(amount_rupees), 2) as r from {{ ref('stg_orders') }}
                where status = 'delivered' and amount_rupees > {{ var('min_order_rupees') }})
  select mart.r as mart_revenue, src.r as staging_revenue from mart, src
  where abs(coalesce(mart.r, 0) - coalesce(src.r, 0)) > 0.01
  ```

Lab 06 lands three bad rows (negative amount, status `lost_in_space`, unknown customer):
```
4 of 7 FAIL 1 positive_value_stg_orders_amount_rupees .......................... [FAIL 1 in 0.17s]
1 of 7 FAIL 1 accepted_values_stg_orders_status__placed__delivered__cancelled__refunded  [FAIL 1 in 0.18s]
2 of 7 FAIL 1 assert_mart_revenue_matches_orders ............................... [FAIL 1 in 0.22s]
5 of 7 FAIL 1 relationships_stg_orders_customer_id__customer_id__ref_stg_customers_  [FAIL 1 in 0.14s]
exit code 1: a CI job or Airflow task would fail here
```

### Severity and stored failures
```yaml
- name: restaurant_city
  data_tests:
    - not_null:
        config: {severity: warn}         # or error_if: ">100", warn_if: ">0"
```
`store_failures: true` (set for all tests in `dbt_project.yml`) writes the failing rows to a table, so whoever is on call can query them:
```
test_failures.accepted_values_stg_orders_...: 1 row(s) -> ('lost_in_space', 1)
test_failures.relationships_stg_orders_...:   1 row(s) -> (99999,)
```

## 2. Unit tests (dbt 1.8+)
Data tests check real data; **unit tests** check your SQL logic on fixed input rows, without depending on what's in the warehouse. Run them in CI.
```yaml
unit_tests:
  - name: test_stg_orders_converts_cents_and_lowercases_status
    model: stg_orders
    given:
      - input: source('foodrun_app', 'orders')
        rows:
          - {id: 1, customer_id: 1, restaurant_id: 1, ordered_at: '2026-03-01 10:00:00', amount_cents: 12345, status: 'DELIVERED', payment_method: upi, updated_at: '2026-03-01 10:40:00'}
    expect:
      rows:
        - {order_id: 1, order_date: '2026-03-01', amount_rupees: 123.45, status: 'delivered'}
```

## 3. Source freshness
```yaml
sources:
  - name: foodrun_app
    loaded_at_field: _loaded_at
    freshness:
      warn_after: {count: 24, period: hour}
      error_after: {count: 48, period: hour}
```
`dbt source freshness` compares `max(_loaded_at)` with now. Lab output: `ERROR STALE freshness of foodrun_app.orders` (the sample data was loaded in March 2026). Run it first in the daily pipeline: if the ingestion tool stopped syncing, don't build marts that look fine but are a day old.

## 4. Documentation and lineage
- `description:` on models and columns; long text in **docs blocks** (`{% docs fct_orders %}...{% enddocs %}` in `models/marts/docs.md`, used as `"{{ doc('fct_orders') }}"`).
- **Exposures** declare downstream consumers (dashboards, ML models), so lineage shows what breaks if a model changes:
  ```yaml
  exposures:
    - name: city_ops_dashboard
      type: dashboard
      owner: {name: Data Engineering, email: data@example.com}
      depends_on: [ref('mart_city_daily_revenue')]
  ```
- `dbt docs generate` writes `manifest.json` (the full project graph) and `catalog.json` (columns and types from the warehouse); `dbt docs serve` shows the site. Lab: "catalog: 31 relations documented; manifest: 33 nodes, 1 exposure". The manifest also feeds catalogs (DataHub, Unity Catalog, OpenMetadata) and slim CI (lesson 09).
- **Model contracts** (`contract: {enforced: true}` with declared column types) fail the build if a model's output shape changes: use them on models other teams depend on.

## 5. What to test (a sensible default)
| Where | Tests |
|---|---|
| Sources | freshness; `unique` + `not_null` on primary keys |
| Staging | primary keys, accepted values on status-like columns, relationships to other staging models |
| Marts | grain (`unique` on the key or a unique combination), reconciliation (singular test against staging or the source), not_null on business-critical columns |
| Logic | unit tests for tricky CASE/regex/date logic |

Too many low-value tests slow builds and get ignored; failing tests nobody owns are worse than none. Chapter 20 goes further (anomaly detection, data contracts, observability).

## 6. Interview answer
> "dbt tests are queries returning failing rows: generic tests like unique, not_null, accepted_values and relationships, custom generic tests, and singular tests for reconciliations. dbt build runs them right after each model and skips downstream models on failure; store_failures keeps the bad rows for triage, and severity: warn handles known noise. Unit tests check logic on fixed inputs in CI, and source freshness stops a run when ingestion is stale. Descriptions, docs blocks and exposures give a docs site with lineage from the same YAML."

---

**Next:** [07: Snapshots (SCD Type 2)](07-snapshots.md)

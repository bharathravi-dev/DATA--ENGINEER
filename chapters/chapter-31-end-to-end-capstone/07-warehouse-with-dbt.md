# 07: The Warehouse with dbt

> The lakehouse holds clean data; the warehouse shapes it for questions. dbt builds a star schema from silver, tests it on every run, and documents every model.

**Code:** [project/pipeline/publish.py](project/pipeline/publish.py), [project/warehouse/](project/warehouse/).

---

## 1. Getting silver into the warehouse
`publish.py` writes each silver Delta table, at a pinned version, to a Parquet snapshot and records the version in `exports/manifest.json`:
```json
{"tables": {"orders": {"delta_version": 7, "rows": 1127}, "customers_scd2": {"delta_version": 7, "rows": 630}, ...}}
```
Every warehouse number traces to a lake version. On a real platform you'd usually skip the copy: Snowflake and BigQuery read Iceberg/Delta directly, Databricks SQL reads Delta natively, and DuckDB has `delta_scan()`.

dbt reads the snapshots as sources:
```yaml
sources:
  - name: silver
    meta:
      external_location: "read_parquet('exports/{name}/*.parquet')"
```

## 2. The models
| Model | Type | Grain | Notes |
|---|---|---|---|
| `stg_*` (5) | view | as source | Rename, cast, nothing else |
| `dim_restaurant` | table | restaurant | |
| `dim_customer` | table | customer × city version | SCD2 with `customer_sk`, `valid_from`, `valid_to` |
| `fct_orders` | table | order | Point-in-time join to `dim_customer`; `net_revenue` = delivered only; rating |
| `fct_events` | **incremental** | event | `delete+insert` on `event_id`, rebuilds the last 3 days each run |
| `agg_funnel_daily` | table | day × platform | Sessions per funnel step |
| `agg_daily_city` | table | day × city | Additive columns only (Ch 30 lesson 03) |

The point-in-time join, the reason for SCD2:
```sql
left join {{ ref('dim_customer') }} c
  on c.customer_id = o.customer_id
 and o.placed_at >= c.valid_from and o.placed_at < c.valid_to
```
A customer who moved from Pune to Chennai at 10:00 has their 09:00 order in Pune and their 20:00 order in Chennai.

## 3. Tests that run on every build
| Test | Catches |
|---|---|
| `unique` / `not_null` on keys | Duplicates from a bad MERGE or join |
| `relationships` fct → dim_restaurant | Orphans |
| `accepted_values` on status and stars | New status nobody told you about |
| `not_null` on `fct_orders.customer_sk` | A gap in SCD2 validity ranges |
| `one_current_row_per_customer` (singular) | Broken SCD2: zero or two current rows, overlaps |
| `daily_city_reconciles_to_orders` (singular) | Rollup drifting from the fact |
| `dbt_utils_free_unique_combo` (generic, in `macros/`) | Duplicate day × city rows |

```
Done. PASS=26 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=26
```

## 4. Incremental with a look-back
```sql
{{ config(materialized='incremental', unique_key='event_id', incremental_strategy='delete+insert') }}
select * from {{ ref('stg_events') }}
{% if is_incremental() %}
where event_date >= (select max(event_date) - {{ var('lookback_days') }} from {{ this }})
{% endif %}
```
Late events (a phone offline for a day) land in a recent partition that's rebuilt anyway. Reruns don't duplicate because rows with the same key are deleted first.

## 5. Run dbt by hand
```bash
cd warehouse
dbt build --profiles-dir .            # models + tests in dependency order
dbt docs generate --profiles-dir . && dbt docs serve --profiles-dir .   # lineage graph in the browser
```

## Check yourself
1. Why can't `fct_orders` just use the customer's current city?
2. What does `delete+insert` give you that `append` doesn't?
3. Which test would catch a silver MERGE that duplicated orders?

---

**Next:** [08: Data Quality Gates](08-data-quality-gates.md)

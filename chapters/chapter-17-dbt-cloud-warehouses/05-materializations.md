# 05: Materializations: view, table, incremental, ephemeral

> A materialization is how dbt persists a model. Picking the right one is a trade-off between freshness, build cost and query cost. Incremental models are where most real bugs live.

## What you'll learn
- The four built-in materializations and when to use each
- Incremental models: `is_incremental()`, `unique_key`, strategies, `--full-refresh`
- Late-arriving data, schema changes and the dimension-change trap
- Microbatch and materialized views/dynamic tables

**Lab:** [project/labs/lab_05_materializations.py](project/labs/lab_05_materializations.py) · output [results/labs/lab_05_materializations.txt](project/results/labs/lab_05_materializations.txt)

---

## 1. The four
| Materialization | Creates | Build cost | Query cost | Use for |
|---|---|---|---|---|
| `view` | `CREATE VIEW` | none | re-computed every query | staging, light logic |
| `table` | `CREATE TABLE AS` (full rebuild) | whole model each run | cheap | marts up to tens of millions of rows, dimensions |
| `incremental` | table, then inserts/merges only new or changed rows | small | cheap | big facts, event tables |
| `ephemeral` | nothing: inlined as a CTE | none | in the parent | small reusable logic |

Set them per folder in `dbt_project.yml` (`+materialized: view` for staging, `table` for marts) and override per model with `{{ config(materialized='incremental') }}`. Lab 05:
```
marts.fct_orders                     BASE TABLE
staging.stg_orders                   VIEW
int_orders_enriched: not in the list (ephemeral = a CTE inside fct_orders)
```

## 2. Incremental models
```sql
{{ config(materialized='incremental', unique_key='order_id', incremental_strategy='merge',
          on_schema_change='append_new_columns') }}
select order_id, ..., updated_at,
       status = 'delivered' and amount_rupees > {{ var('min_order_rupees') }} as counts_as_revenue
from {{ ref('int_orders_enriched') }}
{% if is_incremental() %}
where updated_at > (select coalesce(max(updated_at), '1900-01-01') from {{ this }})
{% endif %}
```
- First run (or `--full-refresh`): `is_incremental()` is false, the whole SELECT builds the table.
- Later runs: only rows changed since the newest row already loaded; `{{ this }}` is the existing table.
- `unique_key` + `merge`: changed rows update existing ones (refunds!), new rows insert. Lab 05 after day 2:
  ```
  2 of 2 OK created sql incremental model marts.fct_orders ....................... [OK 2025 in 0.27s]
  rows: 5000 | refunded: 25
  same counts as the source? (5000, 25)
  ```
  2,025 = 2,000 new orders + 25 refunded orders re-processed.

### Strategies (adapter-dependent)
| Strategy | How | Notes |
|---|---|---|
| `append` | INSERT | duplicates if a row is reprocessed; only for immutable events |
| `merge` | MERGE on unique_key | default on Snowflake/BigQuery/Databricks; full scan of target unless you add `incremental_predicates` |
| `delete+insert` | delete matching keys, insert | good where MERGE is slow |
| `insert_overwrite` | replace whole partitions | BigQuery/Spark; idempotent per partition, no unique key needed |
| `microbatch` | dbt splits the run into time batches (`event_time`, `batch_size: day`), each replaceable and retryable | dbt 1.9+; backfill with `--event-time-start/--event-time-end` |

### The three classic bugs
1. **Late-arriving data.** `updated_at > max(updated_at)` misses a row that arrives later with an older timestamp (Chapter 14 watermark ideas, lab 10's blind spot 3). Fix: a lookback window `> max(updated_at) - interval '3 days'` with `unique_key` dedup, or filter on the load timestamp (`_loaded_at`) instead of the business timestamp.
2. **Logic changes don't touch old rows.** Changing the revenue rule only affects newly processed rows. Run `--full-refresh` (or a targeted backfill) after logic changes; for huge tables, set `full_refresh: false` to protect them and backfill by partition.
3. **Joining to a changing dimension.** First version of this chapter's `fct_orders` joined to `dim_restaurants` (current city). Restaurant 5 moved from Pune to Hyderabad on day 2: incremental rows kept "Pune" for old orders, while a full refresh rewrote them as "Hyderabad". The mini project's check against Python caught it (6 cells mismatched). Fix: a **point-in-time join** to the snapshot (`ordered_at` between `valid_from` and `valid_to`, see `int_orders_enriched.sql`), so the result no longer depends on when a row was processed. Now incremental and full refresh produce identical marts (mini project step 3b).

### Schema changes
`on_schema_change`: `ignore` (default: new columns silently missing), `fail`, `append_new_columns`, `sync_all_columns`. Removing or retyping columns usually still needs a full refresh.

## 3. Beyond the four
- **Materialized views / dynamic tables** (`materialized='materialized_view'`, `'dynamic_table'` on Snowflake): the warehouse keeps them fresh; dbt only defines them.
- **Snapshots** (lesson 07) and **seeds** are their own resource types.
- Custom materializations are possible (macros) but rarely needed.

## 4. Interview answer
> "Views for staging, tables for most marts, incremental for big facts, ephemeral for small shared logic. An incremental model filters with is_incremental() on a reliable timestamp, merges on a unique key so updates apply, and uses a lookback window for late data. I full-refresh after logic changes, and I make incremental results independent of processing time: for example a point-in-time join to an SCD2 snapshot instead of the current dimension. I test that by comparing an incremental run with a full refresh."

---

**Next:** [06: Tests and Documentation](06-tests-docs.md)

# 11: Mini Project: FoodRun's dbt Warehouse, Verified

> Build and operate FoodRun's warehouse models across two ingestion syncs, prove the marts are right with an independent calculation, show that bad data stops the build, and show that reruns change nothing.

**Code:** [project/mini_project.py](project/mini_project.py), dbt project [project/foodrun_dbt/](project/foodrun_dbt/) · **Run:** `./run_local.sh` (mini project + 6 pytest tests, about 40 s) · **Output:** [results/mini_project.txt](project/results/mini_project.txt), [results/tests.txt](project/results/tests.txt)

---

## 1. The pipeline
```
ingest.py (stands in for Fivetran)      dbt build
raw.orders ──────► stg_orders ──┐
raw.customers ───► stg_customers├─► int_orders_enriched (ephemeral, point-in-time join) ─► fct_orders (incremental merge)
raw.restaurants ─► restaurants_snapshot (SCD2) ┘                                              │
                    └─► dim_restaurants (current)          seeds/city_regions ─┘            ▼
                                                                         mart_city_daily_revenue ─► city_ops_dashboard (exposure)
tests: unique/not_null/accepted_values/relationships/positive_value, unit test, mart-vs-staging reconciliation, unique (date, city)
```

## 2. What the driver does, and what it printed
| Step | Action | Result |
|---|---|---|
| 1 | day 1 sync, `dbt build` | `PASS=32 ERROR=0`, fct_orders 3,000 rows |
| 2 | day 2 sync (2,000 new orders, 25 refunds as in-place updates, restaurant 5 moves Pune → Hyderabad), `dbt build` | fct_orders 5,000 rows = source; 25 refunded; snapshot has 2 versions of restaurant 5 |
| 3 | compare `mart_city_daily_revenue` with revenue computed in plain Python from raw rows | 26 cells, 0 mismatches, total 3,526,314.13 on both sides |
| 3b | full-refresh `fct_orders+` and compare with the incremental result | identical |
| 4 | bad sync (negative amount, unknown status, unknown customer), `dbt build` | exit code 1, `ERROR=3 SKIP=11`: the marts were not rebuilt with bad data; failing rows in `test_failures.*` |
| 5 | delete the bad rows at the source, rebuild, build again | identical totals: idempotent |

## 3. The bug the verification caught
The first version of `int_orders_enriched` joined orders to `dim_restaurants` (current city). Step 3 failed:
```
cells: truth 30, mart 27, mismatches 6
((2026-03-01, 'Hyderabad'), (23177.14, None)), ((2026-03-01, 'Pune'), (120706.61, 143883.75)), ...
```
Day 1 orders were loaded while restaurant 5 was in Pune; incremental runs never touch them again, so they kept Pune, while the Python check (and any full refresh) used the current city. The totals matched, only the split by city was wrong, which is why the check compares every cell, not just the sum. The fix: a point-in-time join to the snapshot (lesson 07), which makes the answer independent of when a row was processed. Step 3b now proves incremental = full refresh.

A second, smaller bug: the idempotency check compared `sum(revenue)` and failed with `3526314.13` vs `3526314.1300000004`. Floating-point sums can differ in the last digit between runs because parallel engines add in different orders. Compare rounded values (or use DECIMAL end to end) in reconciliation checks.

## 4. Tests ([project/tests/test_dbt_project.py](project/tests/test_dbt_project.py))
Each run builds a separate DuckDB under `work/test/`:
1. `dbt parse` succeeds
2. the `cents_to_rupees` macro compiles to the expected SQL
3. day 1 build: 3,000 fact rows and no table for the ephemeral model
4. day 2: incremental matches full refresh; 5,000 rows, 25 refunded
5. snapshot holds Pune (closed) and Hyderabad (current) for restaurant 5
6. bad data makes the three staging tests fail

## 5. Make it yours
1. Add a `fct_order_items` model and a `dim_date` from a date spine; build a star schema (Chapter 4).
2. Change `fct_orders` to filter on `_loaded_at` with a 2-day lookback instead of `updated_at`. Prove the result is the same.
3. Convert `fct_orders` to the `microbatch` strategy with `event_time: ordered_at`, then backfill one day with `--event-time-start`.
4. Add `hard_deletes: invalidate` to the snapshot, delete a restaurant in `ingest.py`, and check what happens to its orders.
5. Orchestrate it with the Chapter 16 Airflow: a DAG running `ingest.py day2` → `dbt source freshness` → `dbt build` with an asset on the mart.
6. Write a CI script that runs lab 09's slim CI for any change you make and fails if tests fail.

## 6. Interview story
> "I built FoodRun's dbt warehouse: staging views, an SCD2 snapshot for restaurants, an incremental merge fact table and a revenue mart, with generic, custom, singular and unit tests. I verified the mart cell by cell against an independent Python calculation, which caught a real bug: the incremental fact table kept old restaurant cities after a restaurant moved, while a full refresh used the new city. I fixed it with a point-in-time join to the snapshot and added a test that incremental equals full refresh. Bad data stops the build with failing rows stored for triage, and reruns are idempotent."

---

**Next:** [12: Exercises](12-exercises.md)

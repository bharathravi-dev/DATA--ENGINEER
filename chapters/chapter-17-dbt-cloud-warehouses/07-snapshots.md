# 07: Snapshots (SCD Type 2)

> Most source tables only keep the current state: when a restaurant moves city, the old city is gone. A dbt snapshot records every version with validity dates, so you can answer "where was restaurant 5 on 3 March?" and attribute old revenue correctly.

## What you'll learn
- What snapshots do and how they relate to SCD2 (Chapter 4 lesson 07)
- `timestamp` vs `check` strategies, hard deletes
- Using snapshot history: current dimension, point-in-time joins
- Snapshot pitfalls

**Lab:** [project/labs/lab_07_snapshots.py](project/labs/lab_07_snapshots.py) · output [results/labs/lab_07_snapshots.txt](project/results/labs/lab_07_snapshots.txt)

---

## 1. Define a snapshot (YAML, dbt 1.9+)
```yaml
# snapshots/restaurants_snapshot.yml
snapshots:
  - name: restaurants_snapshot
    relation: source('foodrun_app', 'restaurants')
    config:
      unique_key: id
      strategy: timestamp
      updated_at: updated_at
```
Older projects define snapshots in `.sql` files inside `{% snapshot %}` blocks with the same config; both work.

`dbt snapshot` (also part of `dbt build`) compares the source with the snapshot table and:
- inserts new keys with `dbt_valid_from` = their `updated_at`, `dbt_valid_to` = NULL;
- for changed keys, closes the current row (`dbt_valid_to` = new `updated_at`) and inserts the new version.

Lab 07:
```
== after the first snapshot ==
    (5, 'Restaurant 5', 'Pune', datetime(2026, 1, 1, 0, 0), None)
== day 2: restaurant 5 moves to Hyderabad, restaurant 31 opens ==
    1 of 1 OK snapshotted snapshots.restaurants_snapshot ........................... [OK 2 in 0.17s]
== after the second snapshot ==
    (5, 'Restaurant 5', 'Pune',      datetime(2026, 1, 1, 0, 0), datetime(2026, 3, 5, 9, 0))
    (5, 'Restaurant 5', 'Hyderabad', datetime(2026, 3, 5, 9, 0), None)
    (31, 'Restaurant 31', 'Pune',    datetime(2026, 3, 4, 8, 0), None)
point-in-time query: where was restaurant 5 on 2026-03-03? [('Pune',)]
```
Snapshot tables also get `dbt_scd_id` and `dbt_updated_at`; column names can be customised with `snapshot_meta_column_names` ⚠️ VERIFY.

## 2. Strategies
| Strategy | Detects change by | Use when |
|---|---|---|
| `timestamp` | `updated_at` column increased | the source has a trustworthy updated_at (preferred: fast, exact timing) |
| `check` | values in `check_cols` (a list or `all`) differ | no reliable updated_at; costs a comparison of every row, and validity starts at snapshot time, not at the real change time |

- `hard_deletes: invalidate` closes the current row when a key disappears from the source; `new_record` adds a row flagged as deleted; default `ignore` keeps it current forever (older versions: `invalidate_hard_deletes: true`) ⚠️ VERIFY option names for your dbt version.
- Snapshots see only what exists at the moment they run. If a value changes twice between two runs, the middle version is never captured. For full history, use CDC from the database log (Chapter 14) and build SCD2 from the change events instead.

## 3. Using the history
**Current dimension** (`dim_restaurants.sql`):
```sql
select id as restaurant_id, name as restaurant_name, city, cuisine, dbt_valid_from as valid_from
from {{ ref('restaurants_snapshot') }}
where dbt_valid_to is null
```
**Point-in-time join** (`int_orders_enriched.sql`): each order gets the restaurant's attributes as they were when it was ordered.
```sql
with restaurant_versions as (
    select id as restaurant_id, city, ...,
           case when row_number() over (partition by id order by dbt_valid_from) = 1
                then timestamp '1900-01-01' else dbt_valid_from end   as valid_from,
           coalesce(dbt_valid_to, timestamp '9999-12-31')             as valid_to
    from {{ ref('restaurants_snapshot') }}
)
select o.*, r.city as restaurant_city, ...
from {{ ref('stg_orders') }} o
left join restaurant_versions r
  on o.restaurant_id = r.restaurant_id and o.ordered_at >= r.valid_from and o.ordered_at < r.valid_to
```
- The first version is stretched back to 1900 because the snapshot only started observing on day 1; orders placed earlier would otherwise find no match.
- `valid_to` is exclusive (`<`) so a boundary timestamp matches exactly one version.
- With this join, revenue before 5 March stays in Pune and later revenue goes to Hyderabad, whether `fct_orders` is built incrementally or from scratch (lesson 05, bug 3).

Kimball calls this SCD2 with a surrogate key; in a classic star schema you would look up `restaurant_sk` at load time. With dbt and snapshots the point-in-time join on the natural key and dates does the same job.

## 4. Pitfalls
- **Run snapshots on a schedule, before the models that use them**: `dbt build` does this in DAG order. Missed runs = missed versions.
- **Never full-refresh or drop a snapshot**: it is the only copy of the history. Back it up or protect it (separate schema, restricted permissions, Time Travel).
- Snapshot the **source** (raw) table, lightly cleaned at most; business logic in a snapshot can't be changed later without losing history.
- Keep `unique_key` truly unique; duplicates produce overlapping versions. Test with a unique-combination test on `(id, dbt_valid_from)`.
- Timezones: make `updated_at` and comparisons use the same zone (UTC).

## 5. Interview answer
> "A dbt snapshot builds an SCD2 table from a source that only keeps current state: the timestamp strategy uses updated_at, the check strategy compares columns. Each version has dbt_valid_from and dbt_valid_to; the current dimension filters dbt_valid_to is null, and facts use a point-in-time join so history is attributed correctly. Snapshots only capture states that exist when they run, so for every intermediate change I'd build SCD2 from CDC events. And I never drop a snapshot: it holds history nobody else has."

---

**Next:** [08: Jinja and Macros](08-jinja-macros.md)

# 03: Modeling for BI: Star Schemas, Date Dimensions and Rollups

> BI tools are built for star schemas. Power BI's engine, Tableau's relationships and Looker's explores all assume a fact table joined many-to-one to dimensions. Give a BI tool a normalised OLTP schema or one giant flat table and you get slow, wrong or unmaintainable dashboards.

**Code:** [project/gold/build_gold.py](project/gold/build_gold.py) builds FoodRun's Gold layer in DuckDB.

---

## 1. FoodRun's Gold layer
```
            dim_date ──┐                ┌── dim_user
                       │                │
 dim_restaurant ── fct_orders (grain: one row per order)
                       
            dim_date ── fct_sessions (grain: one row per app session) ── dim_user

 agg_daily_city  (rollup: one row per day × city, for fast dashboards)
 meta_load       (when the data was loaded: for the freshness banner)
```
| Table | Rows | Notes |
|---|---|---|
| `dim_date` | 121 | One row per day for the whole range, **including days with no orders** |
| `dim_user` | 1,500 | `user_key` surrogate, city, platform, signup date |
| `dim_restaurant` | 40 | city, cuisine |
| `fct_orders` | 2,176 | amount, status, delivery minutes, `is_late` |
| `fct_sessions` | 12,450 | reached checkout, ordered, platform, channel |
| `agg_daily_city` | 294 | additive parts only: orders, revenue, counts |

Ch 4 lessons 04–08 cover dimensional modeling in depth. Here are the BI-specific rules.

## 2. BI-specific modeling rules
| Rule | Why |
|---|---|
| **A real date dimension**, marked as the date table | Time intelligence (MTD, YoY, rolling) needs every day to exist; missing days break DAX `DATEADD` and line charts |
| **Integer surrogate keys** for relationships | Smaller, faster joins and compression in VertiPaq/Hyper |
| **Many-to-one, single-direction relationships** | Bi-directional filters cause ambiguous paths and slow, surprising results |
| **Facts hold numbers and keys; dims hold text** | Text in a 1B-row fact bloats memory; filters belong on dims |
| **Pre-compute flags** (`is_late`, `is_weekend`) | Simpler measures, faster filters, one definition |
| **Avoid snowflaking** for BI | Each extra hop is a join on every query; flatten `city → state → region` into one dim |
| **Store additive parts, not ratios**, in rollups | A rollup with `aov` can't be re-aggregated; one with `net_revenue` and `delivered_orders` can |
| **Role-playing dates** (order date, delivery date) | One date dim, joined twice (inactive relationship + `USERELATIONSHIP` in DAX) |

## 3. Star vs one big table (OBT) for BI
| | Star schema | One big table |
|---|---|---|
| Power BI / Tableau extracts | ✅ Best: small dims, compressed facts | Works, bigger model, duplicate text |
| Looker / Superset over a warehouse | ✅ | ✅ Simple, fast on columnar warehouses |
| Changing a dimension attribute | Update one dim row | Rewrite every fact row |
| Self-service users | Need to understand joins (the BI tool hides them) | Easiest |
| Recommendation | Default for semantic models | Fine for a single-purpose dataset or ML features |

Many teams do both: a star schema as the source of truth, plus a few wide "reporting views" for tools or users that need them.

## 4. Rollups (aggregate tables)
A rollup pre-sums the fact at a coarser grain. FoodRun's `agg_daily_city` has 294 rows instead of 2,176 (at real scale: thousands instead of billions). Rules:
- Keep only **additive** columns. Ratios are recomputed from parts.
- Pick a grain that matches most dashboard queries (day × city here).
- Refresh incrementally: recompute only the changed days (lesson 09 measures 30× faster).
- Test that the rollup and the fact agree (lesson 10, `rollup_parity`).

Power BI calls these **aggregations** (with automatic query redirection), Tableau has **aggregated extracts**, Looker has **aggregate awareness**, and warehouses have **materialized views**.

## 5. Late-arriving and changing data
- A dimension row that arrives after its fact: load an "Unknown" member (`key = -1`) and fix it later (Ch 4 lesson 08).
- A changed attribute (restaurant moves city): SCD2 in the dim, so old orders stay in the old city.
- An order that changes status after midnight: the rollup for *that* day must be refreshed, so incremental refresh must look back a few days, not only at "today".

## Check yourself
1. Why must `dim_date` contain days with no orders?
2. Which columns belong in a rollup table and which don't?
3. Give two reasons to avoid bi-directional relationships.

---

**Next:** [04: The Semantic Layer: Define a Metric Once](04-semantic-layer.md)

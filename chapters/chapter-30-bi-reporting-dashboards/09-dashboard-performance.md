# 09: Dashboard Performance

> People abandon dashboards that take more than a few seconds. Slow dashboards also cost money: every tile on every page view is a query, and on a warehouse that bills by compute, a popular slow dashboard can be the biggest line on the bill. Most fixes are data-engineering fixes, not BI-tool settings.

**Code:** [project/perf/perf_lab.py](project/perf/perf_lab.py) builds a 10M-row order table and times what an 8-tile dashboard sends.

---

## 1. The lab
```
built 10,000,000 raw rows in 1.3s
rollup: 2,190 rows (day x city), built in 0.17s

8-tile dashboard, best of 3:
  raw fact (10,000,000 rows) :    497.5 ms
  daily x city rollup        :      8.1 ms   (61x faster)
  result cache hit           :    0.019 ms
  same answers raw vs rollup: True

refresh after one new day:
  incremental (one day) :      6.9 ms
  full rebuild          :    205.5 ms   (30x slower)
```
Your times will differ (this was 4 threads on a laptop-class machine). The ratios are the point: pre-aggregating to the grain dashboards use makes them about 60× faster, a cache makes repeat views nearly free, and incremental refresh keeps the rollup cheap.

## 2. Where dashboard time goes
| Layer | Typical problem | Fix |
|---|---|---|
| Model | Querying the detail fact for summary tiles | Rollups / aggregations / materialized views |
| SQL | Full scans; functions on filter columns; fan-out joins | Partition/cluster on date; filter on raw columns; aggregate before joining |
| Warehouse | Cold start; warehouse too small; queueing at 9 AM Monday | Keep it warm during business hours; size up or scale out (multi-cluster) |
| BI tool | 30 visuals per page; high-cardinality slicers; complex DAX iterators | Fewer visuals; split pages; simpler measures |
| Network / extract | Huge extracts; refreshing all history every time | Only needed columns; incremental refresh |
| Concurrency | 500 people open it at 9 AM | Result caching; import/extract mode; pre-warm the cache after refresh |

## 3. The tools, by platform
| Technique | Power BI | Tableau | Looker | Warehouses / lakehouses |
|---|---|---|---|---|
| Pre-aggregation | Aggregation tables (auto-redirect) | Aggregated extracts | Aggregate awareness | Materialized views (Snowflake, BigQuery, Redshift, Databricks), dbt rollup models |
| Caching | VertiPaq (import), query caching | Extract + cache | Result cache, datagroups | Result cache (Snowflake 24 h), BI Engine (BigQuery), Databricks SQL result/disk cache |
| Partition pruning | Incremental refresh partitions | Extract filters | `sql_trigger` + partitioned tables | Partition/cluster/liquid clustering on date |
| Measuring | Performance Analyzer, DAX Studio | Performance Recording | SQL Runner, query history | Query profile / query history |

## 4. Rules of thumb
1. **Aggregate to the grain of the dashboard.** Daily × city tiles shouldn't read order rows.
2. **Store additive columns** in rollups so any coarser grain can be derived.
3. **Refresh incrementally**, with a look-back window for late changes (status updates arrive late).
4. **Cache results** until the next data load, then invalidate and warm the cache.
5. **Keep the hot path short:** one fact, few joins, no `DISTINCT` over billions of rows (use sketches like HLL for distinct counts).
6. **Measure first.** Find the one slow tile; it's usually one bad query.

## 5. Freshness vs speed
"Can the dashboard be real-time *and* fast?" Usually you choose per tile:
- KPIs and trends: refreshed every 15–60 minutes from rollups → fast and cheap.
- An "orders in the last 10 minutes" tile: a streaming aggregate (Ch 14) or a real-time OLAP store (ClickHouse, Pinot, Druid: Ch 25 lesson 06).
- Detail drill-down: DirectQuery on a partitioned table, filtered to a small range.

## Check yourself
1. Why must a rollup store revenue and order counts, not AOV?
2. What does incremental refresh need to look back for?
3. A dashboard is slow only on Monday at 9 AM. What's likely, and what do you do?

---

**Next:** [10: Testing Dashboard Numbers](10-testing-dashboard-numbers.md)

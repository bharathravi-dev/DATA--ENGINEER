# 06: Performance: Pruning, Clustering, Caches and Warehouse Sizing

> Snowflake has no indexes to tune. Speed comes from scanning fewer micro-partitions, reusing caches, and giving the query enough compute. Learn to read the Query Profile and you can fix most slow queries.

**Code:** [project/labs/lab_06_pruning.py](project/labs/lab_06_pruning.py) · real SQL: [project/snowflake_sql/06_performance.sql](project/snowflake_sql/06_performance.sql)

---

## 1. Pruning, measured
Snowflake keeps min/max for every column in every micro-partition. A filter skips partitions whose range can't match. The lab cuts 2M orders into 200 partitions three ways and runs a one-week date filter:
```
layout                        partitions scanned  clustering depth
random load order                     200 of 200            200.00
arrival order (by time)                26 of 200             42.47
clustered on order_date                 4 of 200              2.99
WHERE city = 'Pune' on the date-clustered table scans 200 of 200: clustering helps only the columns it's on.
```
- Data loaded in time order is **naturally clustered** on time. Most fact tables need no clustering key.
- Random load order (many sources, backfills, `MERGE` rewrites) destroys it.
- **Clustering depth** (from `SYSTEM$CLUSTERING_INFORMATION`) = how many partitions overlap a value on average. Lower is better.

## 2. Clustering keys
```sql
ALTER TABLE core.big_orders CLUSTER BY (o_orderdate);
```
Automatic Clustering then reorganises in the background (serverless credits). Use it when: the table is large (multi-TB), queries filter on the key most of the time, and the query profile shows poor pruning. Pick low-to-medium cardinality columns (a date, not a timestamp; `TO_DATE(ts)` as an expression is fine), at most 3–4 columns, most-filtered first.

## 3. Other accelerators
| Feature | For | Cost |
|---|---|---|
| **Result cache** | Identical query, unchanged data, 24 h (extends with reuse, max 31 days) | Free; no warehouse |
| **Warehouse (local disk) cache** | Repeated scans of the same data on a running warehouse | Lost on suspend: a reason for longer auto-suspend on BI warehouses |
| **Search optimization** | Point lookups / selective filters on high-cardinality columns, substring and VARIANT searches | Serverless build + storage |
| **Materialized views** | Repeated aggregations on one table | Serverless maintenance |
| **Query acceleration service** | Outlier queries with big scans on an otherwise small warehouse | Serverless, capped by a scale factor |
| Dynamic tables / pre-aggregation | Dashboards (Ch 30 rollups) | Refresh compute |

## 4. Reading a Query Profile
| You see | It means | Fix |
|---|---|---|
| Partitions scanned ≈ total | No pruning | Filter on the clustered column; avoid functions on it; cluster if worth it |
| Bytes spilled to local/remote storage | Not enough memory | Bigger warehouse, or reduce data earlier (filter, aggregate before join) |
| Huge row explosion at a join | Fan-out / bad join keys | Fix keys; dedupe first |
| Long queue time | Warehouse busy | Multi-cluster (concurrency) or a separate warehouse |
| "Query result reuse" | Result cache hit | Nothing; it's free |

## 5. Scale up vs scale out
| Problem | Do |
|---|---|
| One big query is slow, spills | **Scale up** (bigger size): about twice the speed per step for big scans, same credits |
| Many small queries queue at 9 AM | **Scale out** (multi-cluster, Enterprise): more clusters, same size |
| Mixed workloads hurt each other | **Separate warehouses** per workload |
Gen2 standard warehouses (newer hardware, faster DML/MERGE) cost more credits per hour; benchmark your workload before switching.

## Check yourself
1. Why does a table loaded daily in time order often need no clustering key?
2. A query spills 40 GB to remote storage on a Medium warehouse. What do you try?
3. Search optimization or clustering for `WHERE customer_email = ?` on 5B rows?

---

**Next:** [07: Cost and FinOps](07-cost-and-finops.md)

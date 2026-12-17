# 10: Predicate Pushdown, Column Pruning, Partition Pruning, Dynamic Partition Pruning

> The fastest data is data you never read. Four optimizations cut I/O before any task does real work. The lab measures the **input bytes** each one saves, and found a surprising case where dynamic partition pruning silently didn't happen.

## What you'll learn
- Column pruning: read only the columns you use
- Predicate pushdown: skip row groups with min/max statistics (and why sorting matters)
- Partition pruning: skip folders
- Dynamic partition pruning (DPP): skip folders using a filter on *another* table

**Lab:** [project/labs/lab_10_pushdown_pruning.py](project/labs/lab_10_pushdown_pruning.py) · output in [results/labs/lab_10_pushdown_pruning.txt](project/results/labs/lab_10_pushdown_pruning.txt)

---

## 1. Column pruning
```
select * (all columns)             2.07s | input 40.7 MB
select order_id, total_amount      0.26s | input 20.5 MB
```
Parquet/Delta/ORC store each column separately, so Spark reads only the columns the query needs (`ReadSchema` in the plan). Half the bytes, 8× faster. Things that defeat it: `select *` into a UDF, `df.rdd` / `toPandas()` on the whole frame, caching the raw table (lesson 09), CSV/JSON (row formats: everything is read anyway).

## 2. Predicate pushdown
```
filter amount > 970, unsorted file   0.51s | input  41.0 MB
filter amount > 970, sorted file     0.14s | input 815.7 KB
PushedFilters: [IsNotNull(total_amount), GreaterThan(total_amount,970.0)]
```
The filter was pushed down in **both** cases. But pushdown only saves I/O if the reader can **skip** row groups using their min/max statistics (Ch 7 lesson 03). In the unsorted file every row group contains amounts from 80 to 979, so no group can be skipped: 41 MB read. In the file sorted by amount, only the last row groups have max > 970: **816 KB read, 50× less.**

That's the whole idea behind Z-ORDER and liquid clustering in Delta (Ch 7 lessons 10–11): co-locate values you filter on so statistics can skip files and row groups.

Pushdown is blocked by: functions on the column (`upper(status) = 'X'`), UDFs, casts that change type, and some data sources. Check `PushedFilters` in the plan.

## 3. Partition pruning
```
all 28 dates                  0.61s | input   6.2 MB
order_date = '2026-03-03'     0.13s | input 228.8 KB
```
With `partitionBy("order_date")` folders, a filter on `order_date` becomes a `PartitionFilters` entry and Spark lists only matching folders. 1/28 of the data read.

## 4. Dynamic partition pruning (DPP)
The filter is on a **dimension**, not on the partitioned fact:
```python
orders_by_date.join(calendar.filter("kind = 'weekend'"), "order_date")
```
At planning time Spark doesn't know which dates are weekends. With DPP, Spark first evaluates the filtered dimension (usually reusing the broadcast of the join), then uses the resulting join keys as a **runtime partition filter** on the fact scan.
```
filter kind = 'weekend'  DPP false   0.71s | input 6.3 MB
filter kind = 'weekend'  DPP true    0.33s | input 1.8 MB          <- 8 of 28 days read
filter kind = 'weekend' -> plan contains dynamicpruning: True
filter is_weekend        DPP false   0.42s | input 6.3 MB
filter is_weekend        DPP true    0.40s | input 6.3 MB          <- no pruning!
filter is_weekend -> plan contains dynamicpruning: False
```
**The surprise:** the same logic written as a boolean column filter (`is_weekend`) got **no DPP**. Spark only inserts DPP when the dimension side has a predicate it considers *selective* (comparisons such as `=`, `<`, `IN`, `LIKE`), and a bare boolean column reference didn't qualify in Spark 4.0.5 (found while building this lab; `is_weekend = true` may behave differently ⚠️ VERIFY). The lesson isn't the specific rule; it's **check the plan** (`dynamicpruningexpression` in the fact scan's `PartitionFilters`) instead of assuming an optimization fired.

DPP requirements: the fact table is partitioned on the join key; the join is an equi-join; the dimension side has a selective filter; with the default `reuseBroadcastOnly=true`, the dimension side is broadcast. It's on by default (`spark.sql.optimizer.dynamicPartitionPruning.enabled`). It's the reason star-schema queries on partitioned fact tables are fast.

## Try it
1. Read only `order_id` from the sorted file with the filter. How many bytes?
2. Change the DPP filter to `is_weekend = true`. Does the plan contain dynamic pruning?
3. Partition orders by `restaurant_id` and filter restaurants by city in a join. Does DPP kick in?

## Key takeaways
- Column pruning: read only needed columns (half the bytes, 8× faster here).
- Pushdown saves I/O only when stats can skip row groups: sorting/clustering made it 50× fewer bytes.
- Partition pruning skips folders; DPP does it with a filter on a joined dimension.
- Verify in the plan: an innocent-looking filter disabled DPP.

Next: [11: Other optimizations](11-other-optimizations.md)

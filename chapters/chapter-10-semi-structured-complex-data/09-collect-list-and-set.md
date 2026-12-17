# 09: collect_list and collect_set

> `explode` goes from arrays to rows; `collect_list` and `collect_set` go back from rows to arrays. You use them to build a customer's purchase history, to rebuild nested documents for an API or NoSQL store, and in sessionisation. They're also an easy way to run out of memory.

## What you'll learn
- `collect_list` (keeps duplicates) vs `collect_set` (distinct)
- Order: collected arrays have **no guaranteed order**; how to get one
- Rebuilding nested data with `collect_list(struct(...))`
- The single-task memory trap

**Lab:** [project/labs/lab_09_collect_list_set.py](project/labs/lab_09_collect_list_set.py) · output in [results/labs/lab_09_collect_list_set.txt](project/results/labs/lab_09_collect_list_set.txt)

---

## 1. list vs set
```python
lines.groupBy("customer_id").agg(F.collect_list("sku").alias("all_skus"),
                                 F.collect_set("sku").alias("distinct_skus"))
```
```
|customer_id|n_list|n_set|first_4_sorted                       |
|1          |27    |16   |[BR-CHK, BR-RAITA, BR-VEG, CT-COFFEE]|
```
Customer 1 bought 27 item lines covering 16 distinct SKUs. Both functions skip NULLs (SQL also has `array_agg` = `collect_list`).

## 2. Order is not guaranteed
`collect_list` gathers values in whatever order the rows reach the aggregating task, which depends on partitioning and shuffle timing. Sorting a DataFrame before `groupBy` does **not** reliably order the list. Two reliable ways:

```python
# a) collect structs, then sort the array (here: by price, descending, with a comparator)
F.array_sort(F.collect_list(F.struct(F.col("price").alias("p"), "sku")),
             lambda l, r: F.when(l["p"] > r["p"], -1).when(l["p"] < r["p"], 1).otherwise(0))
```
```
|5 |[{340.0, PD-BUTTER}, {80.0, PD-LASSI}, {50.0, PD-NAAN}]  |
|9 |[{320.0, GB-BOWL}, {260.0, GB-CAESAR}, {140.0, GB-JUICE}]|
```
```python
# b) sort_array on structs sorts by the first field, then the next
F.sort_array(F.collect_list(F.struct("event_ts", "page")))      # chronological clickstream
```
Put the sort key **first** in the struct.

## 3. Rebuilding nested data
```python
lines.groupBy("order_id", "customer_id").agg(
    F.collect_list(F.struct("sku", "qty", "price")).alias("items"),
    F.round(F.sum(F.col("qty") * F.col("price")), 2).alias("total"))
# rows: 5000 (back to one per order)
# items: array<struct<sku, qty, price>>
```
Then `to_json` it for an API, or write it to MongoDB/Cassandra/Elasticsearch, which want documents (Ch 15).

## 4. The memory trap
```
largest list per customer: 43 elements; fine here.
collect_list on a key with 50 million rows builds a 50-million-element array in ONE task -> OOM.
```
Unlike `sum`, `collect_list` can't shrink partial results: everything for a key ends up in one array in one executor's memory (it's the `groupByKey` of DataFrames, Ch 8 lesson 09). With skewed keys (one bot customer with millions of events) a single task dies. Guards:
- Cap it: `F.slice(F.collect_list(...), 1, 100)` still collects everything first, so filter/rank **before** collecting (e.g. `row_number() <= 100` per key).
- Collect only what you need (IDs, not whole structs).
- `collect_list` with `.over(window)` builds running arrays per row: even more memory.

## Try it
1. A customer's distinct SKUs, sorted, and how many.
2. Rebuild nested orders from flat rows and `to_json` them.
3. Each customer's last 5 orders as an array, newest first (rank first, then collect, then sort).

## Key takeaways
- `collect_list` keeps duplicates, `collect_set` dedups; both skip NULLs.
- Collected order is not guaranteed: collect structs with the sort key first, then sort the array.
- `collect_list(struct(...))` rebuilds documents.
- Everything for one key lands in one task: filter before collecting.

Next: [10: Mini project: FoodRun order events to silver tables](10-mini-project-foodrun-events.md)

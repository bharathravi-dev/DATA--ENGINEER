# 11: Dynamic Partition Overwrite and bucketBy

> Two write features for big tables: **dynamic partition overwrite** lets you re-run one day without deleting the other 364, and **bucketing** pre-shuffles a table so joins on the bucket key skip the shuffle. The lab shows both, including the default that deletes six days of data.

## What you'll learn
- Static vs dynamic partition overwrite, measured
- Delta's alternative (`replaceWhere`)
- `bucketBy` + `sortBy`, the shuffle it removes, and why it's rarely used now

**Lab:** [project/labs/lab_10_read_write.py](project/labs/lab_10_read_write.py) (sections 3–4)

---

## 1. Re-running one day

The scenario: 3 March's data was wrong. You fix it and overwrite... just 3 March.

```python
fix = o.filter("order_date = '2026-03-03'").withColumn(...)
fix.write.mode("overwrite").partitionBy("order_date").parquet(pp)
```
```
static (default) overwrite of one day -> folders left: 1 (the other 6 days are GONE)
dynamic overwrite of one day          -> folders left: 7 | 3 March revenue now: 1357.0
```

| `spark.sql.sources.partitionOverwriteMode` | What `overwrite` deletes |
|---|---|
| `static` (default) | **The whole table path**, then writes the new partitions |
| `dynamic` | Only the partitions present in the DataFrame being written |

```python
spark.conf.set("spark.sql.sources.partitionOverwriteMode", "dynamic")
# or per write:
fix.write.option("partitionOverwriteMode", "dynamic").mode("overwrite").partitionBy("order_date").parquet(pp)
```

Dynamic overwrite makes a daily job **idempotent per partition**: run it twice for 3 March, get the same result. It's the classic Hive/Parquet backfill pattern.

**For Delta tables**, prefer an explicit predicate:
```python
fix.write.format("delta").mode("overwrite") \
   .option("replaceWhere", "order_date = '2026-03-03'").save(path)
```
`replaceWhere` also checks that every row you write matches the predicate, which catches the bug of writing 4 March's rows into a 3 March overwrite. Delta also supports dynamic partition overwrite (Delta 2.0+).

## 2. Bucketing

```python
o.write.bucketBy(8, "customer_id").sortBy("customer_id").saveAsTable("orders_b")
customers.write.bucketBy(8, "customer_id").sortBy("customer_id").saveAsTable("customers_b")
spark.table("orders_b").join(spark.table("customers_b"), "customer_id")
```
```
bucketed join  : Exchange operators = 0 | SortMergeJoin: True
unbucketed join: Exchange operators = 2
```

Bucketing hashes rows into N files per partition by a column, at write time. Two tables bucketed the same way (same column, same N) can be sort-merge joined **without a shuffle**, because matching keys are already in matching buckets. You pay the shuffle once at write; every later join is free.

Rules and limits:
- Only with **`saveAsTable`** (bucket info lives in the metastore), not `.parquet(path)`.
- Both sides need the same bucket count (or one a multiple of the other, with a config).
- Bucketing **isn't supported for Delta tables**. Delta uses Z-ORDER / liquid clustering instead, which help skipping but don't remove join shuffles.
- Too many buckets × partitions = small files.

That's why you'll see bucketing in Hive-era warehouses and interview questions more than in new lakehouses. Know what it does, why it removes the `Exchange`, and that liquid clustering is the modern answer for layout.

## Try it
1. With static mode, overwrite 3 March, then list folders. Re-create the table and do it in dynamic mode.
2. Bucket orders by `customer_id` into 8 buckets and customers into 4. Is there an `Exchange` in the join? (Look for `spark.sql.bucketing.coalesceBucketsInJoin.enabled`.)

## Key takeaways
- Default overwrite is **static**: it deletes the whole table. Use dynamic mode or Delta `replaceWhere` for partition re-runs.
- Bucketing removes join shuffles for tables bucketed the same way, only via `saveAsTable`, not for Delta.

Next: [12: Bad records](12-bad-records.md)

# 08: De-duplication ⭐

> Every source sends duplicates: retried API calls, re-uploaded files, CDC replays, late updates. Choosing *which* copy to keep is a business decision, and Spark's easy option (`dropDuplicates`) keeps an **arbitrary** one. This lesson compares the three ways and gives the pattern to use in pipelines.

## What you'll learn
- `distinct()` vs `dropDuplicates(cols)` vs `row_number()` over a window
- Why `dropDuplicates` is non-deterministic, and when that's fine
- The "latest record wins" pattern used in the mini project
- Dedup in streaming (preview of Ch 14)

**Lab:** [project/labs/lab_08_windows_dedup.py](project/labs/lab_08_windows_dedup.py) (section 5)

---

## 1. Three ways, one dataset

The lab adds 300 near-duplicates: the first 300 orders again with `total_amount + 1` (think "a corrected copy").

```
rows with dupes                   : 10300
distinct()                        : 10300  (rows differ in amount, so dupes stay)
dropDuplicates(['order_id'])      : 10000  (keeps an ARBITRARY copy)
row_number() keep highest amount  : 10000 | order 1 amount: 120.0 vs original 119.0
```

| Method | Compares | Keeps | Deterministic? |
|---|---|---|---|
| `distinct()` / `dropDuplicates()` | **All** columns | One of each identical row | Yes (rows are identical) |
| `dropDuplicates(["order_id"])` | The listed columns | Whichever copy a task sees first | **No** |
| `row_number()` over `partitionBy(key).orderBy(rule)` then `rn = 1` | The key | The row your rule ranks first | Yes, if the rule has no ties |

`distinct()` did nothing because the copies differ in one column. Real duplicates usually do differ: an `ingested_at` column, a corrected amount, a new status.

`dropDuplicates(["order_id"])` keeps the first row each task happens to see. After a shuffle, that order depends on which map task's data arrives first, so a re-run can keep a different copy. Fine for exact duplicates; wrong whenever the copies differ and one is "more right".

## 2. The pattern: latest record wins

```python
from pyspark.sql import Window

def latest_per_key(df, key, order_cols):
    w = Window.partitionBy(*key).orderBy(*order_cols)
    return df.withColumn("_rn", F.row_number().over(w)).filter("_rn = 1").drop("_rn")

latest_per_key(orders_raw, ["order_id"], [F.desc("updated_at"), F.asc("status")])
```

The mini project's `latest_per_order` is exactly this: the order's newest `updated_at` wins, so 30 late "CANCELLED" updates replace their earlier "DELIVERED" rows, and 40 exact re-uploads collapse. The second sort column (`status`) is a deterministic tie-breaker for two rows with the same timestamp.

**Decide the rule with the business**, and write it down:
- Latest `updated_at` (CDC, status changes)
- Highest `version` / sequence number (more reliable than clocks)
- Earliest `ingested_at` (first arrival wins; idempotent re-loads)
- Non-NULL fields preferred (`orderBy(F.col("phone").isNull())` sorts non-NULL first)

## 3. Where to dedupe
- **Bronze**: keep everything, duplicates included (it's your replay log, Ch 7 lesson 13).
- **Silver**: dedupe by business key with a documented rule. Then `MERGE` into the target so re-running the same batch doesn't duplicate (Ch 7 lesson 08).
- **Within a batch vs across batches**: the window only sees the current batch. An order that arrived yesterday and again today needs a `MERGE` (or an anti join against the target) to stay unique.

## 4. Cost
Both `dropDuplicates(cols)` and the window shuffle by the key. `dropDuplicates` is a hash aggregate (cheaper: partial dedup before the shuffle); the window shuffles everything and sorts. On huge tables with mostly exact duplicates, `dropDuplicates` first and the window second can halve the shuffle.

In Structured Streaming, `dropDuplicates` needs a watermark to bound its state, and Spark 3.5 added `dropDuplicatesWithinWatermark` (Ch 14).

## Try it
1. Make 50 exact duplicates and 50 near-duplicates. Show that `distinct()` removes only the first 50.
2. Run `dropDuplicates(["order_id"])` twice with `repartition(7)` and `repartition(3)` before it. Did order 1 keep the same amount both times?
3. Keep the copy with a non-NULL coupon if one exists, otherwise the latest.

## Key takeaways
- `distinct` needs identical rows; `dropDuplicates(cols)` keeps an arbitrary copy.
- In pipelines use `row_number()` with an explicit, tie-free rule, then `MERGE` across batches.
- Keep duplicates in bronze; dedupe in silver.

Next: [09: Spark SQL, temp views and mixing SQL with DataFrames](09-spark-sql-temp-views.md)

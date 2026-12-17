# 07: Window Functions in PySpark ⭐⭐

> You learned window functions in SQL (Ch 1 lesson 10). In PySpark they're the same idea with a `Window` object: compute something over a group of related rows **without collapsing them** like `groupBy` does. Ranking, previous/next row, running totals and de-duplication all use them. They appear in nearly every Spark interview.

## What you'll learn
- `Window.partitionBy().orderBy()` and the frame (`rowsBetween`, `rangeBetween`)
- `row_number` vs `rank` vs `dense_rank`, and the tie-breaker trap
- `lag` / `lead`, running totals, moving averages, percent of total
- What a window costs (shuffle + sort), and the global-window warning

**Lab:** [project/labs/lab_08_windows_dedup.py](project/labs/lab_08_windows_dedup.py) · output in [results/labs/lab_08_windows_dedup.txt](project/results/labs/lab_08_windows_dedup.txt)

---

## 1. The shape

```python
from pyspark.sql import Window
w = Window.partitionBy("restaurant_id").orderBy(F.desc("total_amount"))
df.withColumn("rn", F.row_number().over(w))
```

| Part | SQL | Meaning |
|---|---|---|
| `partitionBy(cols)` | `PARTITION BY` | Rows are compared only within the same group (here: one restaurant) |
| `orderBy(cols)` | `ORDER BY` | Order inside the group; needed for ranking, lag/lead, running totals |
| `rowsBetween(a, b)` | `ROWS BETWEEN` | The frame: which rows the aggregate sees, by position |
| `rangeBetween(a, b)` | `RANGE BETWEEN` | The frame by value of the order column (e.g. last 3 days) |

`Window.unboundedPreceding`, `Window.currentRow`, `Window.unboundedFollowing` are the named frame bounds; `-2` means "2 rows before".

---

## 2. Ranking

```python
w = Window.partitionBy("restaurant_id").orderBy(F.desc("total_amount"), "order_id")
(o.withColumn("row_number", F.row_number().over(w))
  .withColumn("rank", F.rank().over(w))
  .withColumn("dense_rank", F.dense_rank().over(w))
  .filter("row_number <= 2"))
```
```
|restaurant_id|order_id|total_amount|row_number|rank|dense_rank|
|            1|    4718|       900.0|         1|   1|         1|
|            1|      20|       899.0|         2|   2|         2|
|            2|     835|       400.0|         1|   1|         1|
|            2|    1641|       400.0|         2|   2|         2|   <- same amount, rank 2?
```

Restaurant 2's top two orders are both ₹400, yet `rank` says 1 and 2. Because the window orders by `total_amount` **and** `order_id`, the rows aren't tied any more. `rank` and `dense_rank` only see ties on the **full** `orderBy`. A tie-breaker is right for `row_number` (you want a deterministic pick) and wrong for `rank` (you want ties to share). The mini project hit this exact bug: its unit test caught it (lesson 15).

On a true tie (`orderBy(desc("amt"))` only):
```
| id|  amt|row_number|rank|dense_rank|
|  a|900.0|         1|   1|         1|
|  b|900.0|         2|   1|         1|
|  c|700.0|         3|   3|         2|
```

| Function | Ties | Gaps | Use for |
|---|---|---|---|
| `row_number()` | Different numbers (arbitrary unless tie-broken) | No | Top-1 per group, dedup |
| `rank()` | Same number | Yes (1, 1, 3) | Competition ranking |
| `dense_rank()` | Same number | No (1, 1, 2) | "Top 3 distinct amounts" |
| `ntile(n)` | | | Quartiles, deciles |
| `percent_rank()`, `cume_dist()` | | | Percentiles |

**Top-N per group** is `row_number() ... filter(rn <= N)`. Without a unique tie-breaker, `row_number` can pick different rows on different runs, because partition order isn't fixed after a shuffle.

---

## 3. lag and lead

```python
wc = Window.partitionBy("customer_id").orderBy("order_ts")
(o.filter("customer_id = 42")
  .withColumn("prev_ts", F.lag("order_ts").over(wc))
  .withColumn("hours_since_prev", F.round((F.col("order_ts").cast("long") - F.col("prev_ts").cast("long")) / 3600, 1))
  .withColumn("next_amount", F.lead("total_amount").over(wc)))
```
```
|order_id|           order_ts|total_amount|hours_since_prev|next_amount|
|    9161|2026-03-01 08:35:54|       265.0|            NULL|      227.0|
|    7723|2026-03-01 22:04:04|       227.0|            13.5|      288.0|
|    1188|2026-03-02 09:20:55|       288.0|            11.3|      371.0|
```
The first row has no previous order, so `lag` is NULL (pass a default: `F.lag("x", 1, 0)`). Uses: time between orders, session gaps (a gap > 30 min starts a new session), change detection for SCD2 (Ch 4 lesson 07), day-over-day growth.

---

## 4. Running totals, moving averages, percent of total

```python
wd = Window.orderBy("order_date")
(daily
  .withColumn("running_total", F.sum("revenue").over(wd.rowsBetween(Window.unboundedPreceding, Window.currentRow)))
  .withColumn("moving_avg_3d", F.round(F.avg("revenue").over(wd.rowsBetween(-2, 0)), 0))
  .withColumn("pct_of_week", F.round(100 * F.col("revenue") / F.sum("revenue").over(Window.partitionBy()), 1)))
```
```
|order_date| revenue|running_total|moving_avg_3d|pct_of_week|
|2026-03-01|204151.0|     204151.0|     204151.0|       14.0|
|2026-03-02|206622.0|     410773.0|     205387.0|       14.2|
|2026-03-03|193836.0|     604609.0|     201536.0|       13.3|
...
|2026-03-07|206921.0|    1454054.0|     213409.0|       14.2|
```
The last running total (1,454,054) equals Mumbai's weekly revenue from lesson 03: a free sanity check.

### The default frame trap
With `orderBy` and no explicit frame, Spark uses `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`. With `RANGE`, rows with the **same** order value are all "current", so a running total jumps by the whole tie group at once. With duplicate dates that gives surprising numbers. Spell out `rowsBetween` when you mean rows.

`rangeBetween` frames by value, which is how you do "last 7 days" when some days are missing:
```python
w7 = Window.partitionBy("city").orderBy(F.col("order_date").cast("timestamp").cast("long")) \
           .rangeBetween(-6 * 86400, 0)
```

---

## 5. What windows cost

```
Exchange hashpartitioning(restaurant_id)     <- shuffle by the partition key
Sort [restaurant_id, total_amount DESC]      <- sort inside each partition
Window [row_number() ...]
```

A window is a shuffle plus a sort. Several windows with the **same** `partitionBy`/`orderBy` share one shuffle; different specs each add one.

> **Warning: `Window.orderBy(...)` with no `partitionBy`** (as in section 4) moves **all rows into one partition** on one core. Spark logs `WARN WindowExec: No Partition Defined for Window operation! Moving all data to a single partition`. It's fine on 7 daily rows; on 100 million rows it's the slowest line in the job. For a global running total over big data, aggregate first (to daily rows), then window.

---

## Try it
1. Top 3 customers by revenue per city, with ties sharing a rank.
2. For each customer, the gap in days to their next order. What's the median gap?
3. Day-over-day revenue change (%) per city using `lag`.
4. Per restaurant, the share of its city's revenue (window `partitionBy("city")` over a grouped DataFrame).

## Key takeaways
- `Window.partitionBy().orderBy()` + a frame; rows aren't collapsed.
- `rank`/`dense_rank` tie only on the whole `orderBy`: don't add a tie-breaker if ties should share.
- Use `rowsBetween` explicitly; the default `RANGE` frame groups ties.
- A window = shuffle + sort. A window without `partitionBy` runs on one core.

Next: [08: De-duplication](08-deduplication.md)

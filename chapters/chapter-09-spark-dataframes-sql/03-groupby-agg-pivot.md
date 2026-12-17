# 03: groupBy, agg, orderBy and pivot

> Aggregation is where most reports come from: revenue per city, orders per day, cancel rate per restaurant. In Spark, `groupBy` is a **wide** transformation (a shuffle), and Spark is smart about it: it aggregates inside each partition first, then shuffles the small partial results. This lesson covers the API, conditional aggregation, `pivot`, and the NULL rules of `count`.

## What you'll learn
- `groupBy().agg()` with several aggregates at once
- Conditional aggregation with `F.when` inside `sum`/`avg`
- `pivot` (and why you should pass the values)
- `count(*)` vs `count(col)` vs `countDistinct` vs `approx_count_distinct`

**Lab:** [project/labs/lab_03_groupby_agg.py](project/labs/lab_03_groupby_agg.py) · output in [results/labs/lab_03_groupby_agg.txt](project/results/labs/lab_03_groupby_agg.txt)

---

## 1. groupBy + agg

```python
o = orders.join(restaurants.select("restaurant_id", "city"), "restaurant_id")

(o.filter("status = 'DELIVERED'")
  .groupBy("city")
  .agg(F.count("*").alias("orders"),
       F.round(F.sum("total_amount"), 0).alias("revenue"),
       F.round(F.avg("total_amount"), 1).alias("avg_order"),
       F.min("total_amount").alias("min"), F.max("total_amount").alias("max"),
       F.countDistinct("customer_id").alias("customers"))
  .orderBy(F.desc("revenue")))
```

Real output:

```
+---------+------+---------+---------+-----+------+---------+
|     city|orders|  revenue|avg_order|  min|   max|customers|
+---------+------+---------+---------+-----+------+---------+
|   Mumbai|  2408|1454054.0|    603.8|220.0|1100.0|      495|
|Bangalore|  3532|1217037.0|    344.6| 90.0| 800.0|      500|
|Hyderabad|  1782|1038278.0|    582.6|250.0| 900.0|      481|
|  Chennai|  1079| 234371.0|    217.2| 80.0| 350.0|      439|
+---------+------+---------+---------+-----+------+---------+
```

Bangalore has the most orders but Mumbai earns more: higher average order (pizza and salads vs South Indian tiffin). This is why a report needs both counts and sums.

**Always alias aggregates.** Without `.alias`, the column is called `sum(total_amount)`, which is awkward to reference and illegal in some writers (Parquet/Delta don't allow some characters in column names without column mapping).

Shortcuts exist (`groupBy("city").count()`, `.sum("total_amount")`, `.agg({"total_amount": "sum"})`) but you can't alias them inline, so `agg(F.xxx().alias())` is the habit to build.

### What Spark does physically
```
HashAggregate (partial: per partition, per city)   ← runs before the shuffle
Exchange hashpartitioning(city)                    ← shuffles only 4 small rows per partition
HashAggregate (final: merge the partials)
```
This is the DataFrame version of `reduceByKey` (Ch 8 lesson 09). `sum`, `count`, `min`, `max`, `avg` all combine partially. `countDistinct` needs an extra aggregation step (it shuffles distinct values), and `collect_list` can't shrink anything, so it's the `groupByKey` of DataFrames.

---

## 2. Conditional aggregation

One pass, one row per city, a column per condition:

```python
(o.groupBy("city")
  .agg(F.sum(F.when(F.col("status") == "DELIVERED", 1).otherwise(0)).alias("delivered"),
       F.sum(F.when(F.col("status") == "CANCELLED", 1).otherwise(0)).alias("cancelled"),
       F.round(100 * F.avg((F.col("status") == "CANCELLED").cast("int")), 1).alias("cancel_pct")))
```

```
|     city|delivered|cancelled|cancel_pct|
|Bangalore|     3532|      314|       7.9|
|  Chennai|     1079|      103|       8.4|
|Hyderabad|     1782|      150|       7.5|
|   Mumbai|     2408|      226|       8.2|
```

`avg(boolean cast to int)` is a neat trick: the average of 0/1 values is the percentage. SQL also has `count_if(status = 'CANCELLED')` and `sum(...) FILTER (WHERE ...)`.

---

## 3. pivot

```python
o.groupBy("city").pivot("payment_method", ["UPI", "CARD", "CASH"]).count()
```

```
|     city| UPI|CARD|CASH|
|Bangalore|2353| 985| 592|
|  Chennai| 721| 291| 191|
```

**Pass the values list.** Without it Spark runs an extra job to find the distinct values first, and if the data has 3,000 distinct values you get 3,000 columns (the default cap is `spark.sql.pivotMaxValues` = 10,000). Passing the list also fixes the column order and drops values you didn't ask for: the NULL payment method isn't a column here.

The reverse (columns → rows) is `unpivot` / `melt` (Spark 3.4+):
```python
wide.unpivot("city", ["UPI", "CARD", "CASH"], "payment_method", "orders")
```

---

## 4. count and NULLs

```
|count_star|count_payment|count_coupon|distinct_coupons|
|     10000|         9813|        1526|               2|
```

| Expression | Counts |
|---|---|
| `count("*")` / `count(1)` | Rows |
| `count("payment_method")` | Rows where it's **not NULL** (187 orders have no payment method) |
| `countDistinct("coupon")` | Distinct non-NULL values (2: `WELCOME50`, `FOODRUN10`) |
| `avg("x")` | Ignores NULLs: the average of non-NULL values, not sum/rows |

That last row bites: if missing amounts should count as 0, write `avg(coalesce(x, 0))`.

### approx_count_distinct
```
| exact|approx|
|   500|   494|
```
`approx_count_distinct` uses HyperLogLog++: a fixed few KB of memory per group, default ~5% relative error (`rsd=0.05`), no shuffle of all distinct values. On 500 customers the exact count is cheap. On a billion user IDs per day, exact distinct is one of the most expensive things you can ask Spark for, and dashboards rarely need the last 1%.

---

## Try it
1. Revenue and orders per `(city, payment_method)`; order by city then revenue.
2. Per restaurant: share of orders that used a coupon, as a percentage.
3. Pivot statuses per city without passing values. How many jobs ran (Spark UI or `explain`)? Now pass the list.

## Key takeaways
- `groupBy().agg(F.x().alias())`; aggregate partially before the shuffle.
- Conditional aggregation (`sum(when(...))`, `avg(cond.cast("int"))`) beats several filtered queries.
- Always give `pivot` its values.
- `count(col)` and `avg` skip NULLs; `approx_count_distinct` is the cheap distinct.

Next: [04: Joins and join strategies](04-joins-and-join-strategies.md)

# 17: Solutions

> Answers to [16-exercises.md](16-exercises.md). All code is in [project/solutions/solutions.py](project/solutions/solutions.py); outputs below are copied from [project/results/solutions.txt](project/results/solutions.txt) (PySpark 4.0.5, `local[4]`, session time zone UTC). Answers to the lesson "Try it" questions are at the end.

```python
o = orders.join(F.broadcast(restaurants.select("restaurant_id", "city", F.col("name").alias("restaurant"))), "restaurant_id")
```

### 1. Non-nullable schema
```python
sch = StructType([StructField("customer_id", IntegerType(), False), StructField("name", StringType()), ...])
c2 = spark.createDataFrame(customers.rdd, sch)
# struct<customer_id:int,...> | customer_id nullable: False
```

### 2. Peak orders
```python
h = F.hour("order_ts")
orders.filter(h.between(12, 14) | h.between(19, 21)).count()      # 4068
```
`between` is inclusive on both ends, so `between(12, 14)` covers 12:00–14:59.

### 3. Average items by status
```
|CANCELLED       | 3.53| 793|
|DELIVERED       |  3.5|8801|
|OUT_FOR_DELIVERY| 3.41| 406|
```

### 4. Revenue per city and payment method
```
|Bangalore|UPI |2077|714222.0|
|Bangalore|CARD| 866|294926.0|
|Bangalore|CASH| 529|187957.0|
|Bangalore|NULL|  60| 19932.0|
```
`groupBy` keeps NULL as its own group. That's usually what you want in a report (label it with `coalesce` → `UNKNOWN`), unlike `filter`, which drops NULLs.

### 5. Coupon usage per restaurant
```python
o.groupBy("restaurant").agg(F.round(100 * F.avg(F.col("coupon").isNotNull().cast("int")), 1).alias("coupon_pct"))
```
Chennai Tiffins leads at 16.8%; all restaurants are between 14.4% and 16.8% because the generator assigns coupons randomly (≈15%).

### 6. Customers who never ordered
```python
customers.join(orders, "customer_id", "left_anti").count()     # 0
```
All 500 customers ordered at least once (10,000 orders spread over 500 IDs). The anti join is still the right tool; on real data it's how you find inactive customers.

### 7. Left join keeps 10,000
`customer_id` is unique in customers, so each order matches at most one row; a left join never drops left rows. If the count grew, the dimension would have duplicate keys.

### 8. Join on city: row explosion
```
rows when joining orders to customers on CITY: 1,269,715
```
Every order matches every customer in the same city (~125 each): 10,000 → 1.27 million. This is what a wrong or incomplete join key does in production: inflated revenue, a slow job, sometimes an out-of-disk shuffle. Always check counts before and after a join.

### 9. unionByName with missing columns
```
[(1, 'DELIVERED'), (2, 'DELIVERED'), (1, None)]
```

### 10. Non-UPI with NULLs
```
!= 'UPI'           : 3963
!= 'UPI' or NULL   : 4150         # ~F.col("payment_method").eqNullSafe("UPI")
```
The difference, 187, is exactly the number of NULL payment methods (lesson 06).

### 11. IST vs UTC dates
```
|2026-03-01|1427|2026-03-01| 997|
...
|      NULL|NULL|2026-03-08| 433|
```
IST is UTC+5:30. Orders placed after 18:30 UTC fall on the **next** IST day, so 1 March loses 430 orders to 2 March and 7 March's evening orders become 8 March in IST. Which date you partition on is a business decision.

### 12. Top 3 customers per city
```python
w = Window.partitionBy("city").orderBy(F.desc("rev"))        # no tie-breaker: ties share a rank
cust_rev.withColumn("rk", F.rank().over(w)).filter("rk <= 3")
```
Mumbai's top customer (328) spent ₹9,512.

### 13. Median gap
```python
wc = Window.partitionBy("customer_id").orderBy("order_ts")
gaps = orders.withColumn("gap_h", (F.col("order_ts").cast("long") - F.lag("order_ts").over(wc).cast("long")) / 3600)
gaps.agg(F.percentile_approx("gap_h", 0.5))     # 4.0 hours
```
`percentile_approx` ignores the NULL gap on each customer's first order.

### 14. Day-over-day change
```
|Chennai|2026-03-02|34018.0| -5.1|
|Chennai|2026-03-04|30482.0| -9.4|
|Chennai|2026-03-06|35058.0|  8.5|
```
`partitionBy("city")` keeps each city's `lag` separate.

### 15. Share of city revenue
```
|Bangalore|Punjab Dhaba| 685681.0| 56.3|
|Mumbai   |Slice Street|1117211.0| 76.8|
```
`F.sum("rev").over(Window.partitionBy("city"))` puts the city total on each row without a second join.

### 16. dropDuplicates isn't deterministic
```
amounts kept for order 1 across 3 partitionings with dropDuplicates: [119.0, 120.0]
```
Three runs, two different answers. Deterministic version:
```python
w = Window.partitionBy("order_id").orderBy(F.desc("total_amount"))      # or desc("updated_at")
dupes.withColumn("rn", F.row_number().over(w)).filter("rn = 1").drop("rn")
```

### 17. SQL top 2
```sql
SELECT restaurant_id, order_id, total_amount FROM (
  SELECT *, row_number() OVER (PARTITION BY restaurant_id ORDER BY total_amount DESC, order_id) AS rn
  FROM orders WHERE status = 'DELIVERED') WHERE rn <= 2
```
Same rows as lesson 07 (4718, 20, 835, 1641, ...).

### 18. Parameterized function
```python
def orders_above(amount):
    return spark.sql("SELECT count(*) AS n FROM orders WHERE total_amount > :amt", args={"amt": amount})
orders_above(1000)       # 238
```

### 19. Files per partition
```
repartition(200)           -> 1399 files
repartition('order_date')  -> 7 files
```
200 tasks × 7 dates ≈ 1,400 files of ~7 rows each. `repartition("order_date")` sends each date to one task: one file per folder. On big data use `repartition(n, "order_date")` or `maxRecordsPerFile` so one huge date isn't one huge file.

### 20. PERMISSIVE without `_corrupt_record`
```
[(1, 250.0), (2, None)]   <- row 2 looks like a real NULL amount
```
You can't tell a corrupt value from a genuinely missing one. Always include `_corrupt_record` (or use `badRecordsPath` on Databricks).

### 21. Quoted comma
```
default: [('6', '1,200.0', 'DELIVERED')]
```
No extra options needed: the CSV reader's default quote character is `"`. Problems start with other quoting (`'`), escaped quotes inside values (`escape`), or newlines inside values (`multiLine=True`). Note the value is the string `1,200.0`: casting it to double needs `regexp_replace(",", "")` first.

### 22. Phone mask
```python
F.regexp_replace("phone", r"\d(?=\d{4})", "X")      # 9601051017 -> XXXXXX1017
```

### 23. Pushdown
```
built-in     PushedFilters: [IsNotNull(status)]
plain column PushedFilters: [IsNotNull(status), EqualTo(status,DELIVERED)]
udf          PushedFilters: []
```
- A comparison on the **raw column** is pushed into the Parquet reader (row-group skipping using min/max stats, Ch 7 lesson 03).
- Wrapping the column in **any function**, even a built-in like `upper`, prevents pushing the equality, because Parquet stats are for `status`, not `upper(status)`. Spark still pushes `IsNotNull`.
- A **UDF** pushes nothing: Spark can't even assume it returns NULL for NULL input.

Lesson: filter on raw columns (`status = 'DELIVERED'`), normalise data on write, not in every filter.

### 24. ANSI off
`cast('abc' AS DOUBLE)` → `None`. Spark 4.0 turned ANSI on because silent NULLs hide bad data until a report is wrong; an error at load time is cheaper.

### 25. count and avg with NULLs
```
|rows|non_null|  avg|avg_null_as_0|
|   3|       2|150.0|        100.0|
```

---

## "Try it" answers (short)

**Lesson 01.** (2) An inferred CSV schema gives `order_id` as `int` (not `bigint`) and `order_ts` as `timestamp`; types depend on the values seen. (3) Inference runs an extra job that scans the data.

**Lesson 02.** (2–3) One `select` with all expressions gives the same physical plan: Catalyst collapses projections.

**Lesson 03.** (3) Without the values list, `pivot` runs an extra job to collect distinct statuses.

**Lesson 04.** (1) 0 (see exercise 6). (2) Yes, 10,000. (3) Threshold 1,000 bytes < 5,554 → SortMergeJoin. (4) Without the broadcast the range join becomes a Cartesian product and is dramatically slower.

**Lesson 05.** (1) The values are swapped silently. (2) With ANSI off the failed cast becomes NULL instead of an error.

**Lesson 06.** (1) 187 NULL payments; 3,963 vs 4,150. (2) See exercise 11. (3) With session zone UTC it shows `2026-03-07 15:45:00`: the instant converted to UTC.

**Lesson 07.** (1) Exercise 12. (2) Exercise 13 (4 hours median). (3) Exercise 14. (4) Exercise 15.

**Lesson 08.** (2) Exercise 16: not guaranteed the same. (3) `orderBy(F.col("coupon").isNull(), F.desc("updated_at"))`: `false` sorts before `true`, so non-NULL coupons win.

**Lesson 09.** (2) The view's query appears twice in the plan (two scans); after `cache()` you see `InMemoryTableScan` twice over one cached relation.

**Lesson 10.** (1) Exercise 19. (2) 6 × 7 = 42 folders; a filter on `restaurant_id` alone still prunes (each partition column is pruned independently). (3) Use dynamic overwrite, Delta `replaceWhere`, or `MERGE`.

**Lesson 11.** (2) With different bucket counts Spark shuffles one side unless bucket coalescing applies ⚠️ VERIFY on your version.

**Lesson 12.** (1) Exercise 21. (2) Exercise 20.

**Lesson 13.** (2) Exercise 23. (3) Once per task (per partition): 4 sleeps with 4 partitions, not one per batch.

**Lesson 14.** (3) `test_latest_per_order_keeps_newest_update` fails with a `[DIFFERENT_ROWS]` diff showing `DELIVERED` instead of `CANCELLED` for order 1.

---

**Next:** [18: Interview Questions](18-interview-questions.md)

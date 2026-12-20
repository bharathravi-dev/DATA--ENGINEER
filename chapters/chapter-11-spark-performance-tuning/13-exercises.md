# 13: Exercises

> Performance work is diagnosis, so most exercises are "run this, read the metrics, explain". Labs are in [project/labs/](project/labs/); every lab prints its numbers, so you can compare yours with [project/results/labs/](project/results/labs/). Your times will differ from the recorded ones; the *ratios* should be similar.

Difficulty: 🟢 easy · 🟡 medium · 🔴 hard. Solutions: [14-solutions.md](14-solutions.md).

## A. Spark UI and plans (lessons 01–02)
1. 🟢 Run lab 01 and open http://localhost:4040 while it pauses (or read the printed metrics). For the aggregation job, name each stage, its task count and why it has that many tasks.
2. 🟢 In the physical plan of `orders.filter(status='DELIVERED').groupBy('city').agg(sum)`, find: the scan, `PushedFilters`, the partial aggregate, the `Exchange`, the final aggregate. Which operators run before the shuffle?
3. 🟡 Explain why `explain("formatted")` shows `HashAggregate` twice. What would happen to the shuffle size if there were no partial aggregate?

## B. Partitioning (lesson 03)
4. 🟢 A table is 60 GB of Parquet. Roughly how many read partitions will Spark create with default `maxPartitionBytes`? How many with `256m`?
5. 🟡 Lab 03 shows `repartition(8)` taking 3.52 s and `coalesce(8)` 1.27 s. Explain the difference, then give one case where `repartition` is the right choice anyway.
6. 🟡 With `spark.sql.shuffle.partitions=2000` a 25 MB aggregation took 4.67 s, with 4 it took 0.38 s. Why? Why is `4` still a bad production setting?

## C. Joins (lesson 04)
7. 🟢 Which join strategy will Spark pick for: (a) 40 GB orders ⋈ 2 MB restaurants, (b) 40 GB ⋈ 30 GB, (c) a non-equi join on a range, (d) a join with no condition?
8. 🟡 Lab 04 shows a DataFrame built from a Python list has an estimated size of `Long.MaxValue`. What does that do to broadcast decisions, and what are two ways to fix it?
9. 🟡 Write the hint syntax (DataFrame and SQL) to force a broadcast, a shuffle hash join and a sort-merge join.

## D. Skew (lessons 05–06)
10. 🟢 In the Spark UI's stage page, which three numbers tell you a stage is skewed? What ratio would make you act?
11. 🟡 Implement salting for `orders ⋈ restaurants` on `restaurant_id` with 8 salts (lab 05 has one version; write your own first). What happens to the small side's row count?
12. 🔴 Lab 05's first AQE skew attempt did **not** split the skewed partition. Explain why (hint: bytes, not rows) and what changed to make it trigger.

## E. AQE (lesson 07)
13. 🟢 List AQE's three main runtime optimizations and the config that controls each.
14. 🟡 Lab 07's SMJ → BHJ switch only happened with `customer_id % 1000 = 0` and a 300 KB threshold. Why does the switch need a *runtime* size below the threshold, and why can't AQE avoid the shuffle of the big side once the stage has run?

## F. Memory, cache, spill (lessons 08–09)
15. 🟢 An executor has `spark.executor.memory=8g`. Roughly how much is the unified (execution + storage) region with defaults? What's `memoryOverhead` for?
16. 🟡 Classify each OOM and give the fix: (a) `java.lang.OutOfMemoryError` in the driver after `df.collect()`; (b) container killed by YARN/K8s "exceeding memory limits" with lots of pandas UDFs; (c) one task OOMs in a join stage while others finish in seconds.
17. 🟡 Lab 08 spilled 65.9 MB with 4 partitions and 0 with 64. Explain. Then: when is `cache()` a bad idea?

## G. Pushdown, pruning, other (lessons 10–11)
18. 🟢 Why did reading 2 columns read 20.5 MB instead of 40.7 MB, but a filter on an *unsorted* column still read ~41 MB?
19. 🟡 Lab 10 showed DPP firing for `kind = 'weekend'` but not for the boolean `is_weekend`. Write down how you'd confirm DPP in a plan and one way to make a filter DPP-friendly. ⚠️ The boolean behaviour is what we saw in Spark 4.0.5 local; check it on your version.
20. 🟡 Code review: find the four performance problems.
    ```python
    df = spark.read.parquet("s3://lake/orders")
    print("rows:", df.count())
    clean = df.withColumn("gst", gst_udf("total_amount")).filter("status = 'DELIVERED'")
    for city in [r.city for r in clean.select("city").distinct().collect()]:
        clean.filter(F.col("city") == city).coalesce(1).write.mode("append").parquet(f"s3://out/{city}")
    ```

## H. Project (lesson 12)
21. 🔴 Apply the mini project's fixes one at a time (B1 → B6) and record wall time after each. Which fix mattered most? Then rerun with `skew=False` and compare.
22. 🔴 Write your own "slow job to fast job" interview story in 6 sentences: symptom, evidence, root cause, change, numbers, verification.

---

**Next:** [14: Solutions](14-solutions.md)

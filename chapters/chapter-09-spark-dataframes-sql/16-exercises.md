# 16: Exercises

> 25 exercises on the FoodRun data, in lesson order. Use `frames(spark)` from [project/common.py](project/common.py) to get `orders`, `customers` and `restaurants`. Every exercise has a runnable answer in [project/solutions/solutions.py](project/solutions/solutions.py) and real output in [project/results/solutions.txt](project/results/solutions.txt). Try first, then check [17-solutions.md](17-solutions.md).

Difficulty: 🟢 warm-up · 🟡 needs thought · 🔴 interview-level

## Creating and selecting (lessons 01–02)
1. 🟢 Build the customers DataFrame with a `StructType` where `customer_id` is **not nullable**. Print the schema string and the nullability.
2. 🟢 Count "peak" orders: placed between 12:00–14:59 or 19:00–21:59 (UTC).
3. 🟢 Average items per order for each status, rounded to 2 places, sorted by status.

## Aggregation (lesson 03)
4. 🟢 Delivered revenue and order count per `(city, payment_method)`, ordered by city then revenue descending. What happens to orders with no payment method?
5. 🟡 For each restaurant, the percentage of orders that used a coupon. Which restaurant's customers use coupons most?

## Joins and unions (lessons 04–05)
6. 🟢 How many customers never placed an order? Use an anti join.
7. 🟢 Left join orders to customers. Prove the row count is still 10,000 and explain why it must be.
8. 🟡 Join orders (with city from restaurants) to customers on **city** instead of customer ID. How many rows do you get, and why is this a classic production bug?
9. 🟢 `unionByName` a 2-column and a 1-column DataFrame with `allowMissingColumns=True`.

## NULLs and dates (lesson 06)
10. 🟡 Count orders "not paid by UPI" two ways: one that silently drops NULL payments and one that keeps them. What's the difference?
11. 🟡 Count orders per **IST** date and per UTC date side by side. Why does 8 March appear?

## Windows and dedup (lessons 07–08)
12. 🟡 Top 3 customers by delivered revenue in each city, with ties sharing a rank.
13. 🟡 The median gap in hours between consecutive orders by the same customer.
14. 🟡 Day-over-day delivered revenue change (%) per city. Show Chennai.
15. 🟡 Each restaurant's share of its city's delivered revenue.
16. 🔴 Show that `dropDuplicates(["order_id"])` can keep **different** copies depending on partitioning. Then write the deterministic version.

## Spark SQL (lesson 09)
17. 🟢 Write lesson 07's "top 2 delivered orders per restaurant" in SQL.
18. 🟢 Write `orders_above(amount)` using parameterized SQL.

## Read / write and bad records (lessons 10–12)
19. 🟡 Write orders partitioned by `order_date` after `repartition(200)`, then after `repartition("order_date")`. Count the files each time.
20. 🟡 Read a CSV with a bad amount in PERMISSIVE mode **without** `_corrupt_record` in the schema. What do you see, and why is it dangerous?
21. 🟢 Read a CSV row with a quoted comma (`6,"1,200.0",DELIVERED`). Does it need extra options?

## UDFs (lesson 13)
22. 🟢 Mask phone numbers to show only the last 4 digits, with no UDF.
23. 🔴 Compare `PushedFilters` for three filters on a Parquet read: `status = 'DELIVERED'`, `upper(status) = 'DELIVERED'`, and a Python UDF `upper`. Explain the differences.

## Bringing it together
24. 🟡 Turn ANSI mode off and cast `'abc'` to double. What do you get, and why did Spark 4.0 change the default?
25. 🟢 On `[(1, 100), (2, NULL), (3, 200)]`, compute `count(*)`, `count(amt)`, `avg(amt)` and the average treating NULL as 0.

## Bonus (no solution given)
- B1. Extend the mini project with a `suspicious items` rule (items > 20) and a test.
- B2. Rewrite `city_daily` in Spark SQL and add a test that both versions return the same rows (`assertDataFrameEqual`).
- B3. Write a pandas UDF (`Iterator[pd.Series]`) that loads a fake model once per task and scores each order.

---

**Next:** [17: Solutions](17-solutions.md)

-- FoodRun on Hive: step 2, ask questions.
USE foodrun;

-- Q1. Orders per city. The same job as mapper_city_count.py + reducer_sum.py,
--     written as one line of SQL. Hive turns it into map and reduce work for you.
SELECT city, COUNT(*) AS orders
FROM orders
GROUP BY city
ORDER BY city;

-- Q2. Delivered revenue per city (compare with results/city_revenue.tsv).
SELECT city, SUM(total_amount) AS revenue
FROM orders
WHERE status = 'DELIVERED'
GROUP BY city
ORDER BY city;

-- Q3. One day only. Because order_date is the partition column, Hive reads
--     just one folder instead of all seven (partition pruning).
SELECT COUNT(*) AS orders_on_mar_3
FROM orders
WHERE order_date = '2026-03-03';

-- Q4. Top 3 restaurants by delivered revenue.
SELECT restaurant_name, SUM(total_amount) AS revenue
FROM orders
WHERE status = 'DELIVERED'
GROUP BY restaurant_name
ORDER BY revenue DESC
LIMIT 3;

-- Q5. Daily cancellation rate, in percent.
SELECT order_date,
       ROUND(100.0 * SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancel_pct
FROM orders
GROUP BY order_date
ORDER BY order_date;

-- Q6. Payment mix per city, with a window function.
SELECT city, payment_method, cnt,
       ROUND(100.0 * cnt / SUM(cnt) OVER (PARTITION BY city), 1) AS pct_of_city
FROM (
  SELECT city, payment_method, COUNT(*) AS cnt
  FROM orders
  GROUP BY city, payment_method
) t
ORDER BY city, payment_method;

-- Q7. Look at the plan. Find the line that says how many partitions are read.
EXPLAIN DEPENDENCY
SELECT COUNT(*) FROM orders WHERE order_date = '2026-03-03';

-- Q8. Where does each table live, and is it MANAGED or EXTERNAL?
DESCRIBE FORMATTED orders_raw;
DESCRIBE FORMATTED orders;

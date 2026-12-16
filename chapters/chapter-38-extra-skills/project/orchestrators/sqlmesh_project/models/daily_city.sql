MODEL (
  name foodrun.daily_city,
  kind INCREMENTAL_BY_TIME_RANGE (time_column day),
  grain (day, city),
  audits (
    not_null(columns := (day, city, revenue)),
    unique_combination_of_columns(columns := (day, city))
  ),
  description 'Delivered orders and revenue per day and city'
);

SELECT CAST(placed_ts AS DATE) AS day, city, COUNT(*) AS orders, ROUND(SUM(amount), 2) AS revenue
FROM foodrun.orders
WHERE status = 'delivered'
  AND CAST(placed_ts AS DATE) BETWEEN @start_ds AND @end_ds   -- only the intervals being processed
GROUP BY ALL

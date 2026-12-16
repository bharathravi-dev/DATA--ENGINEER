-- Athena engine v3 (Trino dialect). The Glue job (glue/foodrun_silver_job.py) normally builds
-- silver; this CTAS version exists so you can compare the two and so the lab still works
-- if you skip Glue to save money. Each @check block is verified locally by tools/check_sql.py
-- (sqlglot transpiles Trino -> DuckDB and the result must equal common/reference.py).
-- NOT RUN here against real Athena.

CREATE DATABASE IF NOT EXISTS foodrun_silver;
CREATE DATABASE IF NOT EXISTS foodrun_gold;

-- @check silver.orders
CREATE TABLE foodrun_silver.orders
WITH (format = 'PARQUET', write_compression = 'SNAPPY',
      external_location = 's3://${BUCKET}/silver/orders/')
AS
SELECT order_id, restaurant_id, rider_id, status, amount, placed_ts, delivered_ts,
       CAST(placed_ts AS date) AS order_date
FROM (
  SELECT e.*,
         row_number() OVER (PARTITION BY order_id ORDER BY event_ts DESC, event_id DESC) AS rn
  FROM foodrun_raw.order_events e
) t
WHERE rn = 1;

-- @check gold.daily_city
CREATE TABLE foodrun_gold.daily_city
WITH (format = 'PARQUET', external_location = 's3://${BUCKET}/gold/daily_city/')
AS
SELECT s.order_date, r.city,
       count(*)                                         AS orders,
       count_if(s.status = 'delivered')                 AS delivered,
       round(sum(s.amount) FILTER (WHERE s.status = 'delivered'), 2) AS revenue,
       round(avg(date_diff('second', s.placed_ts, s.delivered_ts) / 60.0)
             FILTER (WHERE s.status = 'delivered'), 2)  AS avg_delivery_min
FROM foodrun_silver.orders s
JOIN foodrun_raw.restaurants r ON r.restaurant_id = s.restaurant_id
GROUP BY s.order_date, r.city;

-- @check gold.top_restaurants
CREATE TABLE foodrun_gold.top_restaurants
WITH (format = 'PARQUET', external_location = 's3://${BUCKET}/gold/top_restaurants/')
AS
SELECT city, restaurant_id, name, revenue, rnk
FROM (
  SELECT r.city, r.restaurant_id, r.name, round(sum(s.amount), 2) AS revenue,
         row_number() OVER (PARTITION BY r.city ORDER BY sum(s.amount) DESC, r.restaurant_id) AS rnk
  FROM foodrun_silver.orders s
  JOIN foodrun_raw.restaurants r ON r.restaurant_id = s.restaurant_id
  WHERE s.status = 'delivered'
  GROUP BY r.city, r.restaurant_id, r.name
) x
WHERE rnk <= 3;

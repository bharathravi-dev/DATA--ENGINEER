-- Snowflake SQL. raw.order_events is loaded by 01_setup_and_load.sql (COPY INTO from a stage).
-- Silver and gold are DYNAMIC TABLES: Snowflake keeps them fresh within TARGET_LAG, so there
-- is no scheduler to write. Each @check block is verified locally by tools/check_sql.py.
-- NOT RUN here against a real Snowflake account.

USE DATABASE FOODRUN;

-- @check silver.orders
CREATE OR REPLACE DYNAMIC TABLE silver.orders
  TARGET_LAG = '1 day'      -- lab setting: one refresh a day. '1 hour' costs ~24x more (lesson 06)
  WAREHOUSE = FOODRUN_XS
AS
SELECT order_id, restaurant_id, rider_id, status, amount, placed_ts, delivered_ts,
       TO_DATE(placed_ts) AS order_date
FROM raw.order_events
QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY event_ts DESC, event_id DESC) = 1;

-- @check gold.daily_city
CREATE OR REPLACE DYNAMIC TABLE gold.daily_city
  TARGET_LAG = DOWNSTREAM
  WAREHOUSE = FOODRUN_XS
AS
SELECT s.order_date, r.city,
       COUNT(*) AS orders,
       COUNT_IF(s.status = 'delivered') AS delivered,
       ROUND(SUM(IFF(s.status = 'delivered', s.amount, NULL)), 2) AS revenue,
       ROUND(AVG(IFF(s.status = 'delivered',
                     DATEDIFF('second', s.placed_ts, s.delivered_ts) / 60.0, NULL)), 2) AS avg_delivery_min
FROM silver.orders s
JOIN raw.restaurants r ON r.restaurant_id = s.restaurant_id
GROUP BY s.order_date, r.city;

-- @check gold.top_restaurants
CREATE OR REPLACE DYNAMIC TABLE gold.top_restaurants
  TARGET_LAG = DOWNSTREAM
  WAREHOUSE = FOODRUN_XS
AS
SELECT r.city, r.restaurant_id, r.name, ROUND(SUM(s.amount), 2) AS revenue,
       ROW_NUMBER() OVER (PARTITION BY r.city ORDER BY SUM(s.amount) DESC, r.restaurant_id) AS rnk
FROM silver.orders s
JOIN raw.restaurants r ON r.restaurant_id = s.restaurant_id
WHERE s.status = 'delivered'
GROUP BY r.city, r.restaurant_id, r.name
QUALIFY rnk <= 3;

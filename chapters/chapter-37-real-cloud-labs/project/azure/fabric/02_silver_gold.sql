-- Microsoft Fabric Warehouse T-SQL (also runs on a Synapse dedicated pool, not on serverless).
-- raw.order_events is loaded by the ADF / Fabric pipeline Copy activity (see ../adf/).
-- Each @check block is verified locally by tools/check_sql.py.
-- NOT RUN here against a real Fabric warehouse.
-- T-SQL has no QUALIFY, no FILTER clause and no CREATE OR REPLACE TABLE, so we
-- drop and recreate, and use CASE inside the aggregates.

DROP TABLE IF EXISTS silver.orders;
-- @check silver.orders
CREATE TABLE silver.orders AS
SELECT order_id, restaurant_id, rider_id, status, amount, placed_ts, delivered_ts,
       CAST(placed_ts AS DATE) AS order_date
FROM (
  SELECT e.*,
         ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY event_ts DESC, event_id DESC) AS rn
  FROM raw.order_events AS e
) AS t
WHERE rn = 1;

DROP TABLE IF EXISTS gold.daily_city;
-- @check gold.daily_city
CREATE TABLE gold.daily_city AS
SELECT s.order_date, r.city,
       COUNT(*) AS orders,
       SUM(CASE WHEN s.status = 'delivered' THEN 1 ELSE 0 END) AS delivered,
       ROUND(SUM(CASE WHEN s.status = 'delivered' THEN s.amount END), 2) AS revenue,
       ROUND(AVG(CASE WHEN s.status = 'delivered'
                      THEN DATEDIFF(second, s.placed_ts, s.delivered_ts) / 60.0 END), 2) AS avg_delivery_min
FROM silver.orders AS s
JOIN raw.restaurants AS r ON r.restaurant_id = s.restaurant_id
GROUP BY s.order_date, r.city;

DROP TABLE IF EXISTS gold.top_restaurants;
-- @check gold.top_restaurants
CREATE TABLE gold.top_restaurants AS
SELECT city, restaurant_id, name, revenue, rnk
FROM (
  SELECT r.city, r.restaurant_id, r.name, ROUND(SUM(s.amount), 2) AS revenue,
         ROW_NUMBER() OVER (PARTITION BY r.city ORDER BY SUM(s.amount) DESC, r.restaurant_id) AS rnk
  FROM silver.orders AS s
  JOIN raw.restaurants AS r ON r.restaurant_id = s.restaurant_id
  WHERE s.status = 'delivered'
  GROUP BY r.city, r.restaurant_id, r.name
) AS x
WHERE rnk <= 3;

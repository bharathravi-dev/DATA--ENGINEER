-- BigQuery GoogleSQL. Run by workflows/foodrun_pipeline.yaml as three query jobs, or paste
-- into the BigQuery console. Each @check block is verified locally by tools/check_sql.py.
-- NOT RUN here against real BigQuery.

-- @check silver.orders
CREATE OR REPLACE TABLE foodrun_silver.orders
PARTITION BY order_date
CLUSTER BY restaurant_id
AS
SELECT order_id, restaurant_id, rider_id, status, amount, placed_ts, delivered_ts,
       DATE(placed_ts) AS order_date
FROM foodrun_raw.order_events
WHERE TRUE
QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY event_ts DESC, event_id DESC) = 1;

-- @check gold.daily_city
CREATE OR REPLACE TABLE foodrun_gold.daily_city AS
SELECT s.order_date, r.city,
       COUNT(*)                                   AS orders,
       COUNTIF(s.status = 'delivered')            AS delivered,
       ROUND(SUM(IF(s.status = 'delivered', s.amount, NULL)), 2) AS revenue,
       ROUND(AVG(IF(s.status = 'delivered',
                    TIMESTAMP_DIFF(s.delivered_ts, s.placed_ts, SECOND) / 60.0, NULL)), 2) AS avg_delivery_min
FROM foodrun_silver.orders s
JOIN foodrun_raw.restaurants r ON r.restaurant_id = s.restaurant_id
GROUP BY s.order_date, r.city;

-- @check gold.top_restaurants
CREATE OR REPLACE TABLE foodrun_gold.top_restaurants AS
SELECT r.city, r.restaurant_id, r.name, ROUND(SUM(s.amount), 2) AS revenue,
       ROW_NUMBER() OVER (PARTITION BY r.city ORDER BY SUM(s.amount) DESC, r.restaurant_id) AS rnk
FROM foodrun_silver.orders s
JOIN foodrun_raw.restaurants r ON r.restaurant_id = s.restaurant_id
WHERE s.status = 'delivered'
GROUP BY r.city, r.restaurant_id, r.name
QUALIFY rnk <= 3;

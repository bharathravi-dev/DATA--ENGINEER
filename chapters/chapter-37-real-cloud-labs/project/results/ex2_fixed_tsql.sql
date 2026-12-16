-- Four mistakes people really make when porting this pipeline to T-SQL.
-- tools/check_sql.py --platform fabric --file fixtures/common_mistakes_tsql.sql
-- must report a DIFF for every table. Lab 01 explains each one.

-- MISTAKE 1: "latest event" ordered by arrival partition (dt) instead of event time,
-- so a late-arriving 'placed' event overwrites the real final 'delivered' state.
-- @check silver.orders
CREATE TABLE silver.orders AS
SELECT order_id, restaurant_id, rider_id, status, amount, placed_ts, delivered_ts,
       CAST(placed_ts AS DATE) AS order_date
FROM (
  SELECT e.*, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY event_ts DESC, event_id DESC) AS rn
  FROM raw.order_events AS e
) AS t
WHERE rn = 1;

-- MISTAKE 2: integer division. DATEDIFF returns INT, and INT / 60 is INT in T-SQL,
-- so 45.74 minutes becomes 45. MISTAKE 3: revenue counts cancelled orders too.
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

-- MISTAKE 4: RANK without a tie-breaker and <= 3 on the wrong side of the window
-- (filtering in WHERE before ranking keeps only rows with amount > 1000).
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

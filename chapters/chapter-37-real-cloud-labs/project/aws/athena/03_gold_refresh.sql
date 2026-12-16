-- The statements Step Functions runs after the Glue job, one Athena query each, in order.
-- The SELECTs are the same as the @check blocks in 02_silver_gold.sql
-- (tests/test_aws.py proves they have not drifted apart).
-- stepfunctions/build_asl.py reads this file to build pipeline.asl.json.

-- @step DeleteDailyCity
DELETE FROM foodrun_gold.daily_city;

-- @step InsertDailyCity
INSERT INTO foodrun_gold.daily_city
SELECT s.order_date, r.city,
       count(*)                                         AS orders,
       count_if(s.status = 'delivered')                 AS delivered,
       round(sum(s.amount) FILTER (WHERE s.status = 'delivered'), 2) AS revenue,
       round(avg(date_diff('second', s.placed_ts, s.delivered_ts) / 60.0)
             FILTER (WHERE s.status = 'delivered'), 2)  AS avg_delivery_min
FROM foodrun_silver.orders s
JOIN foodrun_raw.restaurants r ON r.restaurant_id = s.restaurant_id
GROUP BY s.order_date, r.city;

-- @step DeleteTopRestaurants
DELETE FROM foodrun_gold.top_restaurants;

-- @step InsertTopRestaurants
INSERT INTO foodrun_gold.top_restaurants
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

-- @step CountGoldRows
SELECT count(*) AS n FROM foodrun_gold.daily_city;

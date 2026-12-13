-- FoodRun on Hive: every query from lesson 10 (HiveQL basics), in order.
-- run_hive_docker.sh copies data/orders_sample.csv to /tmp/foodrun/ first.
-- Expected results are in the lesson. They were computed with Python and then
-- matched against this file's Beeline output on apache/hive:4.0.0 (2026-12-13).

CREATE DATABASE IF NOT EXISTS foodrun;
USE foodrun;

-- §1 Create a table over the CSV and load it
DROP TABLE IF EXISTS orders_sample;
CREATE TABLE orders_sample (
  order_id        INT,
  order_date      STRING,
  order_time      STRING,
  city            STRING,
  restaurant_id   INT,
  restaurant_name STRING,
  cuisine         STRING,
  customer_id     INT,
  status          STRING,
  payment_method  STRING,
  total_amount    INT
)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
TBLPROPERTIES ('skip.header.line.count' = '1');

LOAD DATA LOCAL INPATH '/tmp/foodrun/orders_sample.csv'
INTO TABLE orders_sample;

-- §2 SELECT, WHERE, ORDER BY, LIMIT
SELECT order_id, city, status, total_amount
FROM orders_sample
LIMIT 3;

SELECT order_id, restaurant_name, total_amount
FROM orders_sample
WHERE city = 'Bangalore' AND status = 'DELIVERED'
ORDER BY total_amount DESC;

-- §3 GROUP BY, HAVING, CASE
SELECT city,
       COUNT(*)                    AS orders,
       SUM(total_amount)           AS total,
       ROUND(AVG(total_amount), 2) AS avg_amount,
       MAX(total_amount)           AS biggest
FROM orders_sample
GROUP BY city
ORDER BY city;

SELECT city, COUNT(*) AS orders
FROM orders_sample
GROUP BY city
HAVING COUNT(*) >= 3;

SELECT CASE
         WHEN total_amount < 300 THEN 'small'
         WHEN total_amount < 800 THEN 'medium'
         ELSE 'large'
       END AS order_size,
       COUNT(*) AS orders
FROM orders_sample
GROUP BY CASE
           WHEN total_amount < 300 THEN 'small'
           WHEN total_amount < 800 THEN 'medium'
           ELSE 'large'
         END
ORDER BY order_size;

SELECT CAST(substr(order_time, 1, 2) AS INT) AS hour, COUNT(*) AS orders
FROM orders_sample
GROUP BY CAST(substr(order_time, 1, 2) AS INT)
ORDER BY hour;

-- §4 Division and NULL checks
SELECT SUM(total_amount)              AS revenue,
       COUNT(*)                       AS orders,
       SUM(total_amount) / COUNT(*)   AS avg_slash,
       SUM(total_amount) DIV COUNT(*) AS avg_div
FROM orders_sample
WHERE status = 'DELIVERED';

SELECT COUNT(*) AS bad_amounts
FROM orders_sample
WHERE total_amount IS NULL;

-- §5 JOINs (same six restaurants as the Chapter 1 FoodRun playground)
DROP TABLE IF EXISTS restaurants;
CREATE TABLE restaurants (
  restaurant_id   INT,
  restaurant_name STRING,
  cuisine         STRING,
  city            STRING,
  rating          DECIMAL(2,1)
);

INSERT INTO restaurants VALUES
  (1, 'Biryani Junction', 'Biryani',      'Hyderabad', 4.4),
  (2, 'Udupi Upahar',     'South Indian', 'Bangalore', 4.6),
  (3, 'Punjab Dhaba',     'North Indian', 'Bangalore', 4.1),
  (4, 'Slice Street',     'Pizza',        'Mumbai',    3.9),
  (5, 'Chennai Tiffins',  'South Indian', 'Chennai',   4.5),
  (6, 'Green Bowl',       'Salads',       'Mumbai',    4.2);

SELECT r.restaurant_name,
       r.rating,
       COUNT(o.order_id) AS orders
FROM restaurants r
LEFT JOIN orders_sample o
  ON r.restaurant_id = o.restaurant_id
GROUP BY r.restaurant_name, r.rating
ORDER BY orders DESC, r.restaurant_name;

-- §6 Window functions
SELECT city, order_id, total_amount,
       ROW_NUMBER() OVER (PARTITION BY city ORDER BY total_amount DESC) AS rank_in_city
FROM orders_sample
ORDER BY city, rank_in_city;

SELECT order_id, order_date, order_time, total_amount,
       SUM(total_amount) OVER (ORDER BY order_date, order_time
                               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_total
FROM orders_sample
WHERE city = 'Bangalore'
ORDER BY order_date, order_time;

-- §7 DISTRIBUTE BY / SORT BY
SELECT city, order_id, total_amount
FROM orders_sample
DISTRIBUTE BY city
SORT BY city, total_amount DESC;

-- §8 INSERT INTO vs INSERT OVERWRITE, CTAS
DROP TABLE IF EXISTS delivered_orders;
CREATE TABLE delivered_orders (order_id INT, city STRING, total_amount INT);

INSERT INTO TABLE delivered_orders
SELECT order_id, city, total_amount FROM orders_sample WHERE status = 'DELIVERED';
SELECT COUNT(*) AS after_first_insert_into FROM delivered_orders;    -- expect 9

INSERT INTO TABLE delivered_orders
SELECT order_id, city, total_amount FROM orders_sample WHERE status = 'DELIVERED';
SELECT COUNT(*) AS after_second_insert_into FROM delivered_orders;   -- expect 18

INSERT OVERWRITE TABLE delivered_orders
SELECT order_id, city, total_amount FROM orders_sample WHERE status = 'DELIVERED';
SELECT COUNT(*) AS after_insert_overwrite FROM delivered_orders;     -- expect 9

DROP TABLE IF EXISTS city_totals;
CREATE TABLE city_totals AS
SELECT city, COUNT(*) AS orders, SUM(total_amount) AS total
FROM orders_sample
GROUP BY city;
SELECT * FROM city_totals ORDER BY city;

-- §9 Complex types
SELECT split('Idli,Vada,Coffee', ',')[0]   AS first_item;
SELECT size(split('Idli,Vada,Coffee', ',')) AS how_many;
SELECT explode(split('Idli,Vada,Coffee', ',')) AS item;

-- §10 Looking around
SHOW TABLES;
DESCRIBE orders_sample;
SHOW CREATE TABLE orders_sample;

-- UPDATE / DELETE (lesson 10 §8) are in 03_acid_optional.hql, because they
-- need ACID switched on and may fail in a default container.

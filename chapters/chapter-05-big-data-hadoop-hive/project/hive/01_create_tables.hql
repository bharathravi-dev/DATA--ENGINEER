-- FoodRun on Hive: step 1, create the tables.
-- run_hive_docker.sh copies the generated CSV folders to /tmp/foodrun/raw first.
-- The folder layout it copies is:
--   /tmp/foodrun/raw/order_date=2026-03-01/orders.csv
--   /tmp/foodrun/raw/order_date=2026-03-02/orders.csv  ... and so on

CREATE DATABASE IF NOT EXISTS foodrun;
USE foodrun;

-- 1. EXTERNAL table over the raw files. Hive only remembers WHERE the files are.
--    DROP TABLE removes that memory (metadata) and leaves the files alone.
DROP TABLE IF EXISTS orders_raw;
CREATE EXTERNAL TABLE orders_raw (
  order_id        INT,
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
PARTITIONED BY (order_date STRING)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/tmp/foodrun/raw';

-- The folders exist, but the metastore does not know about them yet.
SHOW PARTITIONS orders_raw;
-- MSCK REPAIR scans the location and registers every order_date=... folder.
MSCK REPAIR TABLE orders_raw;
SHOW PARTITIONS orders_raw;

-- 2. MANAGED table, stored as ORC, partitioned by day.
--    Hive owns these files: DROP TABLE deletes the data too.
DROP TABLE IF EXISTS orders;
CREATE TABLE orders (
  order_id        INT,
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
PARTITIONED BY (order_date STRING)
STORED AS ORC;

-- Dynamic partitioning: Hive reads order_date from the LAST column of the
-- SELECT and creates one partition per value.
SET hive.exec.dynamic.partition=true;
SET hive.exec.dynamic.partition.mode=nonstrict;
INSERT OVERWRITE TABLE orders PARTITION (order_date)
SELECT order_id, order_time, city, restaurant_id, restaurant_name, cuisine,
       customer_id, status, payment_method, total_amount, order_date
FROM orders_raw;

SHOW PARTITIONS orders;

-- 3. BUCKETED table: rows are spread over 4 files by hash(customer_id).
DROP TABLE IF EXISTS orders_by_customer;
CREATE TABLE orders_by_customer (
  order_id     INT,
  customer_id  INT,
  city         STRING,
  status       STRING,
  total_amount INT
)
CLUSTERED BY (customer_id) INTO 4 BUCKETS
STORED AS ORC;

INSERT OVERWRITE TABLE orders_by_customer
SELECT order_id, customer_id, city, status, total_amount FROM orders_raw;

-- 4. The same data as Parquet, to compare formats.
DROP TABLE IF EXISTS orders_parquet;
CREATE TABLE orders_parquet STORED AS PARQUET AS
SELECT * FROM orders_raw;

SHOW TABLES;

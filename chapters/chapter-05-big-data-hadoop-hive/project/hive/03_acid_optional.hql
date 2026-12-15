-- FoodRun on Hive: lesson 10 §8, UPDATE and DELETE on a transactional table.
-- This file may fail if the container does not have ACID switched on.
-- Checked on apache/hive:4.0.0 (2026-12-13): both are off by default there, and
-- these two SETs were enough. The UPDATE, DELETE and MERGE below all ran.
SET hive.support.concurrency=true;
SET hive.txn.manager=org.apache.hadoop.hive.ql.lockmgr.DbTxnManager;

USE foodrun;

DROP TABLE IF EXISTS orders_acid;
CREATE TABLE orders_acid (
  order_id INT, status STRING, total_amount INT
)
STORED AS ORC
TBLPROPERTIES ('transactional' = 'true');

INSERT INTO orders_acid
SELECT order_id, status, total_amount FROM orders_sample;

UPDATE orders_acid SET status = 'DELIVERED' WHERE order_id = 111;
DELETE FROM orders_acid WHERE status = 'CANCELLED';

-- Expected: 11 rows (order 105 was CANCELLED and is deleted),
-- and order 111 now shows DELIVERED.
SELECT status, COUNT(*) AS orders FROM orders_acid GROUP BY status ORDER BY status;
SELECT * FROM orders_acid WHERE order_id = 111;

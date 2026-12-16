-- Lab 05 job, submitted to the Flink session cluster with the SQL client.
-- Kafka orders_in -> (1) orders_out: every event, enriched, exactly-once
--                 -> (2) city_5min: placed orders and revenue per city per 5-minute window, exactly-once
SET 'pipeline.name' = 'foodrun-orders';
SET 'parallelism.default' = '2';
SET 'execution.checkpointing.interval' = '5s';
SET 'execution.checkpointing.mode' = 'EXACTLY_ONCE';
SET 'table.local-time-zone' = 'UTC';

CREATE TABLE orders_in (
  event_id STRING, order_id BIGINT, type STRING, city STRING, amount DOUBLE, customer_id INT, ts TIMESTAMP(3),
  WATERMARK FOR ts AS ts - INTERVAL '10' MINUTE
) WITH (
  'connector' = 'kafka', 'topic' = 'orders_in', 'properties.bootstrap.servers' = 'kafka:19092',
  'properties.group.id' = 'foodrun-orders', 'scan.startup.mode' = 'earliest-offset', 'format' = 'json'
);

CREATE TABLE orders_out (
  event_id STRING, order_id BIGINT, type STRING, city STRING, amount DOUBLE, ts TIMESTAMP(3), ist_hour BIGINT
) WITH (
  'connector' = 'kafka', 'topic' = 'orders_out', 'properties.bootstrap.servers' = 'kafka:19092', 'format' = 'json',
  'sink.delivery-guarantee' = 'exactly-once', 'sink.transactional-id-prefix' = 'foodrun-orders-out',
  'properties.transaction.timeout.ms' = '900000'
);

CREATE TABLE city_5min (
  window_start TIMESTAMP(3), city STRING, orders BIGINT, revenue DOUBLE
) WITH (
  'connector' = 'kafka', 'topic' = 'city_5min', 'properties.bootstrap.servers' = 'kafka:19092', 'format' = 'json',
  'sink.delivery-guarantee' = 'exactly-once', 'sink.transactional-id-prefix' = 'foodrun-city-5min',
  'properties.transaction.timeout.ms' = '900000'
);

EXECUTE STATEMENT SET BEGIN
INSERT INTO orders_out
  SELECT event_id, order_id, type, city, amount, ts, HOUR(ts + INTERVAL '5:30' HOUR TO MINUTE) FROM orders_in;
INSERT INTO city_5min
  SELECT window_start, city, COUNT(*), SUM(amount)
  FROM TABLE(TUMBLE(TABLE orders_in, DESCRIPTOR(ts), INTERVAL '5' MINUTES))
  WHERE type = 'placed'
  GROUP BY window_start, window_end, city;
END;

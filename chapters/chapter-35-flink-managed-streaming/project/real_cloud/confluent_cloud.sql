-- Confluent Cloud for Apache Flink. NOT RUN here.
-- In Confluent Cloud every Kafka topic in the environment is already a table (catalog = environment,
-- database = cluster). $rowtime is the Kafka record timestamp with a default watermark strategy.
-- Run in a SQL workspace attached to a compute pool (billed in CFUs per minute).

-- An explicit table with our own event-time column and watermark (creates the topic and schema):
CREATE TABLE order_events (
  event_id STRING, order_id BIGINT, `type` STRING, city STRING, amount DOUBLE, customer_id INT,
  ts TIMESTAMP_LTZ(3),
  WATERMARK FOR ts AS ts - INTERVAL '5' SECOND
) DISTRIBUTED BY HASH(order_id) INTO 4 BUCKETS WITH ('value.format' = 'json-registry');

-- Lab 03: 5-minute revenue per city
CREATE TABLE city_revenue_5min AS
SELECT window_start, city, COUNT(*) AS orders, SUM(amount) AS revenue
FROM TABLE(TUMBLE(TABLE order_events, DESCRIPTOR(ts), INTERVAL '5' MINUTES))
WHERE `type` = 'placed'
GROUP BY window_start, window_end, city;

-- Lab 06: dedup, then interval join placed -> delivered within 45 minutes
CREATE TABLE on_time AS
WITH events AS (
  SELECT * FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY $rowtime) AS rn FROM order_events) WHERE rn = 1
)
SELECT p.order_id, p.city, d.ts AS delivered_at
FROM events p JOIN events d
  ON p.order_id = d.order_id AND p.`type` = 'placed' AND d.`type` = 'delivered'
 AND d.ts BETWEEN p.ts AND p.ts + INTERVAL '45' MINUTE;

-- Mini project: SLA alerts as an interval LEFT JOIN (absence of an event)
CREATE TABLE sla_alerts AS
SELECT p.order_id, p.city, 'not delivered within 45 min' AS reason
FROM (SELECT * FROM order_events WHERE `type` = 'placed') p
LEFT JOIN (SELECT * FROM order_events WHERE `type` IN ('delivered', 'cancelled')) d
  ON p.order_id = d.order_id AND d.ts BETWEEN p.ts AND p.ts + INTERVAL '45' MINUTE
WHERE d.order_id IS NULL;

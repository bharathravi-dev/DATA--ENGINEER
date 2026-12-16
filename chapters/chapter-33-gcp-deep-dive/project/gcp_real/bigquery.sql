-- FoodRun on BigQuery. NOT RUN in the course environment. Replace my-foodrun-sandbox with your project.
-- Run in the BigQuery console; check "bytes processed" (top right) before each query.

-- 1) Load raw JSON lines from Cloud Storage (lab 02 layout). Batch loads are free.
LOAD DATA INTO raw.orders_json (
  order_id INT64, customer_id INT64, city STRING, platform STRING, status STRING, placed_at TIMESTAMP,
  items ARRAY<STRUCT<sku STRING, qty INT64, price NUMERIC>>)
FROM FILES (format = 'JSON', uris = ['gs://my-foodrun-sandbox-raw/orders/dt=*/part-*.jsonl']);

-- 2) A partitioned, clustered table (lessons 03 and 05)
CREATE OR REPLACE TABLE core.orders
PARTITION BY order_date
CLUSTER BY city, platform
OPTIONS (require_partition_filter = TRUE, partition_expiration_days = 1095)
AS
SELECT order_id, customer_id, city, platform, status, placed_at,
       DATE(placed_at, 'Asia/Kolkata') AS order_date,
       (SELECT SUM(i.qty * i.price) FROM UNNEST(items) AS i) AS total,
       items
FROM raw.orders_json;

-- Dry run in the CLI to see bytes before paying:
--   bq query --use_legacy_sql=false --dry_run 'SELECT city, SUM(total) FROM core.orders WHERE order_date >= "2026-12-01" GROUP BY city'

-- 3) Nested queries (lesson 04)
SELECT i.sku, SUM(i.qty) AS units, SUM(i.qty * i.price) AS revenue
FROM core.orders AS o, UNNEST(o.items) AS i
WHERE o.order_date BETWEEN '2026-12-01' AND '2026-12-07' AND o.status = 'delivered'
GROUP BY i.sku ORDER BY revenue DESC;

SELECT city, ARRAY_AGG(STRUCT(order_id, total) ORDER BY total DESC LIMIT 3) AS biggest_orders
FROM core.orders WHERE order_date = '2026-12-01' GROUP BY city;

-- 4) Rerun-safe upsert from a change feed (lesson 04, mini project)
MERGE core.order_status AS t
USING (
  SELECT order_id, status, event_ts FROM raw.order_events
  WHERE DATE(event_ts) >= DATE_SUB(CURRENT_DATE(), INTERVAL 3 DAY)
  QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY event_ts DESC) = 1) AS s
ON t.order_id = s.order_id
WHEN MATCHED AND s.event_ts > t.updated_at THEN UPDATE SET status = s.status, updated_at = s.event_ts
WHEN NOT MATCHED THEN INSERT (order_id, status, updated_at) VALUES (s.order_id, s.status, s.event_ts);

-- 5) A materialized view for a dashboard (lesson 05)
CREATE MATERIALIZED VIEW mart.daily_city_mv
OPTIONS (enable_refresh = TRUE, refresh_interval_minutes = 30) AS
SELECT order_date, city, COUNT(*) AS orders, SUM(IF(status = 'delivered', total, 0)) AS net_revenue
FROM core.orders GROUP BY order_date, city;

-- 6) Row-level security: south managers see only Chennai and Bengaluru (lesson 11)
CREATE ROW ACCESS POLICY south_only ON core.orders
GRANT TO ('group:south-managers@example.com')
FILTER USING (city IN ('Chennai', 'Bengaluru'));
-- Column security: attach a policy tag (from a taxonomy) to customer_id in the schema, then grant
-- roles/datacatalog.categoryFineGrainedReader only to the people who may see it.

-- 7) Cost: what ran, who ran it, how many bytes (lesson 05)
SELECT user_email, COUNT(*) AS queries,
       ROUND(SUM(total_bytes_billed) / POW(1024, 4), 3) AS tib_billed,
       ROUND(SUM(total_bytes_billed) / POW(1024, 4) * 6.25, 2) AS usd_on_demand
FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY) AND job_type = 'QUERY'
GROUP BY user_email ORDER BY tib_billed DESC;

-- The 10 most expensive queries of the week
SELECT job_id, user_email, total_bytes_billed, total_slot_ms, LEFT(query, 120) AS query_start
FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
ORDER BY total_bytes_billed DESC LIMIT 10;

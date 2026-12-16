-- 05: incremental processing inside Snowflake. Two ways to build core.orders from raw.order_events.
USE ROLE foodrun_engineer; USE WAREHOUSE wh_transform; USE DATABASE foodrun;

-- A) STREAM + TASK: you write the MERGE, Snowflake tracks what's new
CREATE OR REPLACE STREAM raw.order_events_stream ON TABLE raw.order_events APPEND_ONLY = TRUE;

CREATE OR REPLACE TABLE core.orders (order_id INT, customer_id INT, restaurant_id INT, city STRING,
  status STRING, event_ts TIMESTAMP_NTZ, amount NUMBER(12,2));

CREATE OR REPLACE TASK core.merge_orders
  WAREHOUSE = wh_transform
  SCHEDULE = '5 MINUTE'
  WHEN SYSTEM$STREAM_HAS_DATA('raw.order_events_stream')          -- skipped (no compute) when empty
AS
MERGE INTO core.orders t USING (
  SELECT v:order_id::INT order_id, v:customer.id::INT customer_id, v:restaurant.id::INT restaurant_id,
         v:restaurant.city::STRING city, v:status::STRING status, v:event_ts::TIMESTAMP_NTZ event_ts,
         (SELECT SUM(f.value:qty::INT * f.value:price::NUMBER(10,2)) FROM LATERAL FLATTEN(input => v:items) f) amount
  FROM raw.order_events_stream
  QUALIFY ROW_NUMBER() OVER (PARTITION BY v:order_id ORDER BY v:event_ts DESC) = 1
) s ON t.order_id = s.order_id
WHEN MATCHED AND s.event_ts > t.event_ts THEN UPDATE SET status = s.status, event_ts = s.event_ts
WHEN NOT MATCHED THEN INSERT VALUES (s.order_id, s.customer_id, s.restaurant_id, s.city, s.status, s.event_ts, s.amount);

ALTER TASK core.merge_orders RESUME;                               -- tasks are created suspended
EXECUTE TASK core.merge_orders;                                    -- run once now
SELECT name, state, scheduled_time, completed_time, error_message
FROM TABLE(INFORMATION_SCHEMA.TASK_HISTORY(TASK_NAME => 'MERGE_ORDERS')) ORDER BY scheduled_time DESC LIMIT 10;
SELECT SYSTEM$STREAM_HAS_DATA('raw.order_events_stream');           -- FALSE after the task consumed it

-- B) DYNAMIC TABLE: you write the SELECT, Snowflake keeps it fresh within TARGET_LAG (incrementally when it can)
CREATE OR REPLACE DYNAMIC TABLE marts.daily_city_revenue
  TARGET_LAG = '10 minutes' WAREHOUSE = wh_transform REFRESH_MODE = AUTO
AS
SELECT event_ts::DATE AS order_day, city,
       COUNT_IF(status = 'delivered') AS delivered_orders,
       SUM(IFF(status = 'delivered', amount, 0)) AS net_revenue
FROM core.orders GROUP BY ALL;

SELECT name, refresh_mode, refresh_mode_reason FROM TABLE(INFORMATION_SCHEMA.DYNAMIC_TABLES()) ;
SELECT * FROM TABLE(INFORMATION_SCHEMA.DYNAMIC_TABLE_REFRESH_HISTORY()) ORDER BY refresh_start_time DESC LIMIT 5;

-- Turn things off when done (tasks bill compute each run)
ALTER TASK core.merge_orders SUSPEND;
ALTER DYNAMIC TABLE marts.daily_city_revenue SUSPEND;

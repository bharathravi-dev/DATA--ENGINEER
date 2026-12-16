-- 10: the mini project, production-shaped: Snowpipe -> stream -> task (MERGE) -> dynamic table.
-- Assumes 00, 02 (pipe on an S3/ADLS/GCS stage) and 05 have run. Then:
--   1. Drop a new order_events file into the bucket: Snowpipe loads it within a minute.
--   2. The task sees stream data and MERGEs into core.orders (every 5 minutes).
--   3. marts.daily_city_revenue refreshes within its 10-minute target lag.
-- Check each hop:
SELECT SYSTEM$PIPE_STATUS('foodrun.raw.order_events_pipe');
SELECT COUNT(*) FROM foodrun.raw.order_events;
SELECT SYSTEM$STREAM_HAS_DATA('foodrun.raw.order_events_stream');
SELECT * FROM TABLE(foodrun.INFORMATION_SCHEMA.TASK_HISTORY()) ORDER BY scheduled_time DESC LIMIT 5;
SELECT * FROM foodrun.marts.daily_city_revenue ORDER BY order_day DESC, city;
-- Data check (compare with the Python truth printed by mini_project/foodrun_on_snowflake.py):
SELECT COUNT(*) AS orders, SUM(IFF(status = 'delivered', amount, 0)) AS net_revenue FROM foodrun.core.orders;

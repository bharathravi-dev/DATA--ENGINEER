-- 07: where the credits go. ACCOUNT_USAGE views lag by up to ~3 hours.
USE ROLE ACCOUNTADMIN;

SELECT warehouse_name, SUM(credits_used) AS credits, SUM(credits_used_compute) AS compute, SUM(credits_used_cloud_services) AS cloud_services
FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY
WHERE start_time > DATEADD(day, -7, CURRENT_TIMESTAMP()) GROUP BY 1 ORDER BY 2 DESC;

-- Serverless features bill separately: pipes, tasks (serverless), clustering, search optimization, dynamic tables...
SELECT service_type, SUM(credits_used) FROM SNOWFLAKE.ACCOUNT_USAGE.METERING_HISTORY
WHERE start_time > DATEADD(day, -7, CURRENT_TIMESTAMP()) GROUP BY 1 ORDER BY 2 DESC;

-- Storage (active, time travel, fail-safe) per table
SELECT table_catalog, table_schema, table_name, active_bytes/1e9 AS active_gb, time_travel_bytes/1e9 AS tt_gb, failsafe_bytes/1e9 AS fs_gb
FROM SNOWFLAKE.ACCOUNT_USAGE.TABLE_STORAGE_METRICS ORDER BY active_bytes DESC LIMIT 20;

-- Cost per query (attribution), last 7 days
SELECT query_id, warehouse_name, credits_attributed_compute
FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_ATTRIBUTION_HISTORY
WHERE start_time > DATEADD(day, -7, CURRENT_TIMESTAMP()) ORDER BY credits_attributed_compute DESC LIMIT 20;

-- Cheap defaults
ALTER WAREHOUSE wh_transform SET AUTO_SUSPEND = 60 STATEMENT_TIMEOUT_IN_SECONDS = 3600;
ALTER WAREHOUSE wh_bi SET STATEMENT_QUEUED_TIMEOUT_IN_SECONDS = 600;

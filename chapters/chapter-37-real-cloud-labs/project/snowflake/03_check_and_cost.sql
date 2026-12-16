-- After 02_silver_gold.sql: check freshness, data, and what the lab has cost so far.
USE ROLE FOODRUN_ENGINEER;
USE WAREHOUSE FOODRUN_XS;
USE DATABASE FOODRUN;

-- dynamic tables: are they refreshing, and how far behind are they?
SELECT name, target_lag, refresh_mode, scheduling_state, data_timestamp
FROM TABLE(INFORMATION_SCHEMA.DYNAMIC_TABLES());

-- the answer: compare with results/reference_gold_daily_city.csv
SELECT * FROM gold.daily_city ORDER BY order_date, city LIMIT 10;

-- credits used by the lab warehouse (ACCOUNT_USAGE lags up to ~3 hours)
USE ROLE ACCOUNTADMIN;
SELECT DATE_TRUNC('day', start_time) AS day, ROUND(SUM(credits_used), 3) AS credits
FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY
WHERE warehouse_name = 'FOODRUN_XS'
GROUP BY 1 ORDER BY 1;

SHOW RESOURCE MONITORS LIKE 'FOODRUN_MONITOR';

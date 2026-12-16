-- Teardown. Dynamic tables refresh on a schedule and use the warehouse, so stopping them
-- matters: a forgotten TARGET_LAG = '1 minute' table can eat a trial in days.
USE ROLE ACCOUNTADMIN;
ALTER DYNAMIC TABLE IF EXISTS FOODRUN.SILVER.ORDERS SUSPEND;
DROP DATABASE IF EXISTS FOODRUN;          -- tables, stage files, dynamic tables
DROP WAREHOUSE IF EXISTS FOODRUN_XS;
DROP RESOURCE MONITOR IF EXISTS FOODRUN_MONITOR;
DROP ROLE IF EXISTS FOODRUN_ENGINEER;
-- audit: all three should return no rows
SHOW DATABASES LIKE 'FOODRUN';
SHOW WAREHOUSES LIKE 'FOODRUN%';
SHOW DYNAMIC TABLES LIKE '%' IN ACCOUNT;

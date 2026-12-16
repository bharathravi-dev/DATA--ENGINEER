-- 00: account setup for the FoodRun labs. Run as ACCOUNTADMIN.
USE ROLE ACCOUNTADMIN;

-- Warehouses: one per workload, small, suspend fast (lesson 07)
CREATE WAREHOUSE IF NOT EXISTS wh_load      WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 60 AUTO_RESUME = TRUE INITIALLY_SUSPENDED = TRUE;
CREATE WAREHOUSE IF NOT EXISTS wh_transform WAREHOUSE_SIZE = SMALL  AUTO_SUSPEND = 60 AUTO_RESUME = TRUE INITIALLY_SUSPENDED = TRUE;
CREATE WAREHOUSE IF NOT EXISTS wh_bi        WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 300 AUTO_RESUME = TRUE INITIALLY_SUSPENDED = TRUE
  MIN_CLUSTER_COUNT = 1 MAX_CLUSTER_COUNT = 2 SCALING_POLICY = STANDARD;   -- multi-cluster needs Enterprise edition

-- A spending guard: notify at 75%, suspend at 100% of 20 credits a month
CREATE OR REPLACE RESOURCE MONITOR rm_foodrun WITH CREDIT_QUOTA = 20 FREQUENCY = MONTHLY START_TIMESTAMP = IMMEDIATELY
  TRIGGERS ON 75 PERCENT DO NOTIFY ON 100 PERCENT DO SUSPEND ON 110 PERCENT DO SUSPEND_IMMEDIATE;
ALTER WAREHOUSE wh_load      SET RESOURCE_MONITOR = rm_foodrun;
ALTER WAREHOUSE wh_transform SET RESOURCE_MONITOR = rm_foodrun;
ALTER WAREHOUSE wh_bi        SET RESOURCE_MONITOR = rm_foodrun;

-- Database and schemas (medallion-style)
CREATE DATABASE IF NOT EXISTS foodrun;
CREATE SCHEMA IF NOT EXISTS foodrun.raw;
CREATE SCHEMA IF NOT EXISTS foodrun.core;
CREATE SCHEMA IF NOT EXISTS foodrun.marts;

-- Functional roles, rolled up to SYSADMIN (lesson 08)
USE ROLE SECURITYADMIN;
CREATE ROLE IF NOT EXISTS foodrun_loader;
CREATE ROLE IF NOT EXISTS foodrun_engineer;
CREATE ROLE IF NOT EXISTS foodrun_analyst;
GRANT ROLE foodrun_loader   TO ROLE foodrun_engineer;
GRANT ROLE foodrun_engineer TO ROLE SYSADMIN;
GRANT ROLE foodrun_analyst  TO ROLE SYSADMIN;
GRANT ROLE foodrun_engineer TO USER <your_user_name>;          -- replace with your login name

USE ROLE SYSADMIN;
GRANT USAGE ON WAREHOUSE wh_load TO ROLE foodrun_loader;
GRANT USAGE ON WAREHOUSE wh_transform TO ROLE foodrun_engineer;
GRANT USAGE ON WAREHOUSE wh_bi TO ROLE foodrun_analyst;
GRANT USAGE ON DATABASE foodrun TO ROLE foodrun_loader;
GRANT USAGE ON DATABASE foodrun TO ROLE foodrun_analyst;
GRANT USAGE, CREATE TABLE, CREATE STAGE, CREATE FILE FORMAT, CREATE PIPE ON SCHEMA foodrun.raw TO ROLE foodrun_loader;
GRANT ALL ON SCHEMA foodrun.core  TO ROLE foodrun_engineer;
GRANT ALL ON SCHEMA foodrun.marts TO ROLE foodrun_engineer;
GRANT USAGE ON SCHEMA foodrun.marts TO ROLE foodrun_analyst;
GRANT SELECT ON FUTURE TABLES IN SCHEMA foodrun.marts TO ROLE foodrun_analyst;   -- future grants: new tables too

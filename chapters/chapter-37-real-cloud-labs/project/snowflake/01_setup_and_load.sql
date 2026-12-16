-- Snowflake 30-day trial: warehouse, resource monitor (the Snowflake "budget"), database,
-- stage, file formats and COPY INTO. Run as ACCOUNTADMIN in a Snowsight worksheet,
-- except the PUT commands, which run from Snowflake CLI (`snow sql -f ...`) or SnowSQL.
-- NOT RUN here: needs a trial account.

USE ROLE ACCOUNTADMIN;
SET current_user_name = CURRENT_USER();  -- step 0

-- 1. A spending cap FIRST. Unlike cloud budgets, a resource monitor can actually SUSPEND compute.
CREATE OR REPLACE RESOURCE MONITOR FOODRUN_MONITOR
  WITH CREDIT_QUOTA = 10                 -- credits per month for this lab
  FREQUENCY = MONTHLY START_TIMESTAMP = IMMEDIATELY
  TRIGGERS ON 50 PERCENT DO NOTIFY
           ON 80 PERCENT DO NOTIFY
           ON 100 PERCENT DO SUSPEND
           ON 110 PERCENT DO SUSPEND_IMMEDIATE;

-- 2. The smallest warehouse, suspends after 60 idle seconds (billing is per second, 60 s minimum per resume)
CREATE OR REPLACE WAREHOUSE FOODRUN_XS
  WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 60 AUTO_RESUME = TRUE INITIALLY_SUSPENDED = TRUE
  RESOURCE_MONITOR = FOODRUN_MONITOR
  STATEMENT_TIMEOUT_IN_SECONDS = 900;

-- 3. A role for the pipeline instead of doing everything as ACCOUNTADMIN
CREATE ROLE IF NOT EXISTS FOODRUN_ENGINEER;
GRANT USAGE, OPERATE ON WAREHOUSE FOODRUN_XS TO ROLE FOODRUN_ENGINEER;
GRANT ROLE FOODRUN_ENGINEER TO USER IDENTIFIER($current_user_name);  -- set in step 0 below

CREATE OR REPLACE DATABASE FOODRUN DATA_RETENTION_TIME_IN_DAYS = 1;  -- 1 day of Time Travel is plenty for a lab
CREATE SCHEMA FOODRUN.RAW;
CREATE SCHEMA FOODRUN.SILVER;
CREATE SCHEMA FOODRUN.GOLD;
GRANT OWNERSHIP ON DATABASE FOODRUN TO ROLE FOODRUN_ENGINEER COPY CURRENT GRANTS;
GRANT OWNERSHIP ON ALL SCHEMAS IN DATABASE FOODRUN TO ROLE FOODRUN_ENGINEER COPY CURRENT GRANTS;
GRANT CREATE DYNAMIC TABLE ON SCHEMA FOODRUN.SILVER TO ROLE FOODRUN_ENGINEER;

USE ROLE FOODRUN_ENGINEER;
USE WAREHOUSE FOODRUN_XS;
USE SCHEMA FOODRUN.RAW;

CREATE OR REPLACE FILE FORMAT ff_jsonl TYPE = JSON STRIP_OUTER_ARRAY = FALSE;
CREATE OR REPLACE FILE FORMAT ff_csv TYPE = CSV SKIP_HEADER = 1 FIELD_OPTIONALLY_ENCLOSED_BY = '"';
CREATE OR REPLACE STAGE landing DIRECTORY = (ENABLE = TRUE);

-- 4. Upload (Snowflake CLI or SnowSQL, from the project folder; not from a worksheet):
--   snow stage copy data/raw/order_events @FOODRUN.RAW.landing/order_events --recursive
--   snow stage copy data/raw/restaurants/restaurants.csv @FOODRUN.RAW.landing/restaurants/

CREATE OR REPLACE TABLE order_events (
  event_id STRING, order_id STRING, restaurant_id INT, rider_id INT, status STRING,
  amount NUMBER(10,2), event_ts TIMESTAMP_NTZ, placed_ts TIMESTAMP_NTZ, delivered_ts TIMESTAMP_NTZ,
  dt STRING, source_file STRING, loaded_at TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
);

-- COPY INTO remembers which files it loaded (64 days), so re-running it does not duplicate rows
COPY INTO order_events (event_id, order_id, restaurant_id, rider_id, status, amount,
                        event_ts, placed_ts, delivered_ts, dt, source_file)
FROM (
  SELECT $1:event_id::STRING, $1:order_id::STRING, $1:restaurant_id::INT, $1:rider_id::INT,
         $1:status::STRING, $1:amount::NUMBER(10,2), $1:event_ts::TIMESTAMP_NTZ,
         $1:placed_ts::TIMESTAMP_NTZ, $1:delivered_ts::TIMESTAMP_NTZ,
         REGEXP_SUBSTR(METADATA$FILENAME, 'dt=([0-9-]+)', 1, 1, 'e'), METADATA$FILENAME
  FROM @landing/order_events/
)
FILE_FORMAT = (FORMAT_NAME = ff_jsonl)
ON_ERROR = ABORT_STATEMENT;

CREATE OR REPLACE TABLE restaurants (restaurant_id INT, name STRING, city STRING);
COPY INTO restaurants FROM @landing/restaurants/ FILE_FORMAT = (FORMAT_NAME = ff_csv);

-- expect 61,679 events and 50 restaurants with the default generator settings
SELECT COUNT(*) AS events, COUNT(DISTINCT order_id) AS orders FROM order_events;

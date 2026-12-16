-- 02: stage -> COPY INTO, then continuous loading with Snowpipe.
USE ROLE foodrun_engineer; USE WAREHOUSE wh_load; USE SCHEMA foodrun.raw;

CREATE OR REPLACE FILE FORMAT ff_json TYPE = JSON STRIP_OUTER_ARRAY = FALSE;
CREATE OR REPLACE FILE FORMAT ff_csv  TYPE = CSV SKIP_HEADER = 1 FIELD_OPTIONALLY_ENCLOSED_BY = '"' NULL_IF = ('', 'NULL');
CREATE OR REPLACE STAGE landing FILE_FORMAT = ff_json;             -- internal stage

-- Upload from your laptop with SnowSQL / Snowflake CLI:
--   snow stage copy data/out/order_events.json @foodrun.raw.landing
--   snow stage copy data/out/customers.csv     @foodrun.raw.landing
LIST @landing;

CREATE OR REPLACE TABLE order_events (v VARIANT, file_name STRING, loaded_at TIMESTAMP_LTZ);
COPY INTO order_events (v, file_name, loaded_at)
  FROM (SELECT $1, METADATA$FILENAME, CURRENT_TIMESTAMP() FROM @landing)
  PATTERN = '.*order_events.*[.]json[.]gz'
  ON_ERROR = 'CONTINUE';                                            -- skip bad rows, report them

CREATE OR REPLACE TABLE customers (customer_id INT, name STRING, city STRING, signup_date DATE);
COPY INTO customers FROM @landing/customers.csv.gz FILE_FORMAT = (FORMAT_NAME = ff_csv);

-- Run the first COPY again: 0 files, because load metadata remembers loaded files for 64 days
-- What loaded, what failed:
SELECT file_name, status, row_count, row_parsed, first_error_message
FROM TABLE(INFORMATION_SCHEMA.COPY_HISTORY(TABLE_NAME => 'ORDER_EVENTS', START_TIME => DATEADD(hour, -1, CURRENT_TIMESTAMP())));
-- Dry run a file before loading it (VALIDATION_MODE works on a COPY without a transforming SELECT):
COPY INTO customers FROM @landing/customers.csv.gz FILE_FORMAT = (FORMAT_NAME = ff_csv) VALIDATION_MODE = RETURN_ERRORS;

-- Continuous loading from cloud storage (S3 shown). Needs a storage integration set up by ACCOUNTADMIN:
-- CREATE STORAGE INTEGRATION s3_int TYPE = EXTERNAL_STAGE STORAGE_PROVIDER = 'S3' ENABLED = TRUE
--   STORAGE_AWS_ROLE_ARN = 'arn:aws:iam::<acct>:role/<role>' STORAGE_ALLOWED_LOCATIONS = ('s3://<bucket>/foodrun/');
-- CREATE STAGE s3_landing URL = 's3://<bucket>/foodrun/' STORAGE_INTEGRATION = s3_int FILE_FORMAT = ff_json;
-- CREATE PIPE order_events_pipe AUTO_INGEST = TRUE AS
--   COPY INTO order_events (v, file_name, loaded_at) FROM (SELECT $1, METADATA$FILENAME, CURRENT_TIMESTAMP() FROM @s3_landing);
-- SHOW PIPES;  -- copy notification_channel into the bucket's S3 event notification (SQS)
-- SELECT SYSTEM$PIPE_STATUS('order_events_pipe');

-- BigQuery: external tables over the raw files in GCS (no load job, no storage cost in BQ).
-- ${BUCKET} is replaced by scripts/foodrun_gcp.sh. NOT RUN here.

CREATE SCHEMA IF NOT EXISTS foodrun_raw OPTIONS (location = 'asia-south1');
CREATE SCHEMA IF NOT EXISTS foodrun_silver OPTIONS (location = 'asia-south1', default_table_expiration_days = 30);
CREATE SCHEMA IF NOT EXISTS foodrun_gold OPTIONS (location = 'asia-south1', default_table_expiration_days = 30);

-- hive partitioning: dt becomes a column and WHERE dt = '...' prunes files
CREATE OR REPLACE EXTERNAL TABLE foodrun_raw.order_events (
  event_id STRING, order_id STRING, restaurant_id INT64, rider_id INT64, status STRING,
  amount NUMERIC, event_ts TIMESTAMP, placed_ts TIMESTAMP, delivered_ts TIMESTAMP
)
WITH PARTITION COLUMNS (dt STRING)
OPTIONS (
  format = 'NEWLINE_DELIMITED_JSON',
  uris = ['gs://${BUCKET}/raw/order_events/*'],
  hive_partition_uri_prefix = 'gs://${BUCKET}/raw/order_events',
  require_hive_partition_filter = false
);

CREATE OR REPLACE EXTERNAL TABLE foodrun_raw.restaurants (
  restaurant_id INT64, name STRING, city STRING
)
OPTIONS (format = 'CSV', uris = ['gs://${BUCKET}/raw/restaurants/restaurants.csv'], skip_leading_rows = 1);

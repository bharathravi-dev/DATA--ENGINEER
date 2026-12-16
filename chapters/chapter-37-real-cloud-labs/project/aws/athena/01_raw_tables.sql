-- Athena (Trino dialect) DDL over the raw files in S3. Run once after deploy.sh uploads data.
-- ${BUCKET} is replaced by scripts/foodrun_aws.py before the statement is sent.
-- NOT RUN here: needs a real AWS account.

CREATE DATABASE IF NOT EXISTS foodrun_raw;

CREATE EXTERNAL TABLE IF NOT EXISTS foodrun_raw.order_events (
  event_id      string,
  order_id      string,
  restaurant_id int,
  rider_id      int,
  status        string,
  amount        decimal(10,2),
  event_ts      timestamp,
  placed_ts     timestamp,
  delivered_ts  timestamp
)
PARTITIONED BY (dt string)
ROW FORMAT SERDE 'org.openx.data.jsonserde.JsonSerDe'
LOCATION 's3://${BUCKET}/raw/order_events/'
TBLPROPERTIES (
  -- partition projection: no crawler and no MSCK REPAIR needed when a new dt= folder lands
  'projection.enabled'          = 'true',
  'projection.dt.type'          = 'date',
  'projection.dt.format'        = 'yyyy-MM-dd',
  'projection.dt.range'         = '2026-12-01,NOW',
  'storage.location.template'   = 's3://${BUCKET}/raw/order_events/dt=${dt}/'
);

CREATE EXTERNAL TABLE IF NOT EXISTS foodrun_raw.restaurants (
  restaurant_id int,
  name          string,
  city          string
)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
LOCATION 's3://${BUCKET}/raw/restaurants/'
TBLPROPERTIES ('skip.header.line.count' = '1');

-- Silver: written by the Glue job as Parquet partitioned by order_date.
CREATE DATABASE IF NOT EXISTS foodrun_silver;

CREATE EXTERNAL TABLE IF NOT EXISTS foodrun_silver.orders (
  order_id      string,
  restaurant_id int,
  rider_id      int,
  status        string,
  amount        decimal(10,2),
  placed_ts     timestamp,
  delivered_ts  timestamp
)
PARTITIONED BY (order_date date)
STORED AS PARQUET
LOCATION 's3://${BUCKET}/silver/orders/'
TBLPROPERTIES (
  'projection.enabled'         = 'true',
  'projection.order_date.type' = 'date',
  'projection.order_date.format' = 'yyyy-MM-dd',
  'projection.order_date.range'  = '2026-11-01,NOW',
  'storage.location.template'  = 's3://${BUCKET}/silver/orders/order_date=${order_date}/'
);

-- Gold: Apache Iceberg tables, so each pipeline run can DELETE + INSERT (or MERGE)
-- and a re-run gives the same answer. Plain Parquet CTAS fails if the S3 folder is not empty.
CREATE DATABASE IF NOT EXISTS foodrun_gold;

CREATE TABLE IF NOT EXISTS foodrun_gold.daily_city (
  order_date       date,
  city             string,
  orders           bigint,
  delivered        bigint,
  revenue          decimal(18,2),
  avg_delivery_min double
)
LOCATION 's3://${BUCKET}/gold/daily_city/'
TBLPROPERTIES ('table_type' = 'ICEBERG', 'format' = 'parquet');

CREATE TABLE IF NOT EXISTS foodrun_gold.top_restaurants (
  city          string,
  restaurant_id int,
  name          string,
  revenue       decimal(18,2),
  rnk           bigint
)
LOCATION 's3://${BUCKET}/gold/top_restaurants/'
TBLPROPERTIES ('table_type' = 'ICEBERG', 'format' = 'parquet');

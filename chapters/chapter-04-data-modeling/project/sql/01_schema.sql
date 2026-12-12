-- 01_schema.sql: create the warehouse schema (safe to rerun: drops and recreates dw)
-- Source (OLTP) tables live in the public schema, loaded from chapter-01-sql/sample-data/postgresql.sql
DROP SCHEMA IF EXISTS dw CASCADE;
CREATE SCHEMA dw;

-- Date dimension: one row per calendar day. Smart key YYYYMMDD.
CREATE TABLE dw.dim_date (
  date_key        INT PRIMARY KEY,
  full_date       DATE NOT NULL UNIQUE,
  calendar_year   INT  NOT NULL,
  calendar_quarter INT NOT NULL,
  month_number    INT  NOT NULL,
  month_name      TEXT NOT NULL,
  year_month      TEXT NOT NULL,
  day_name        TEXT NOT NULL,
  weekday_flag    TEXT NOT NULL,          -- 'Weekday' / 'Weekend'
  fiscal_year     INT  NOT NULL           -- Indian FY (April–March), labelled by the year it ends
);

-- Product dimension: SCD Type 1 (overwrite). Key -1 = Unknown.
CREATE TABLE dw.dim_product (
  product_key   INT PRIMARY KEY,
  product_id    INT UNIQUE,               -- natural key (NULL for the unknown member)
  product_name  TEXT NOT NULL,
  category      TEXT NOT NULL,
  list_price    NUMERIC(12,2),
  _updated_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE SEQUENCE dw.product_key_seq START 1;

-- Customer dimension: SCD Type 2 on city; name is Type 1. Key -1 = Unknown.
CREATE TABLE dw.dim_customer (
  customer_key  INT PRIMARY KEY,
  customer_id   INT,                       -- natural key: repeats across versions
  customer_name TEXT NOT NULL,
  city          TEXT NOT NULL,
  valid_from    DATE NOT NULL,
  valid_to      DATE NOT NULL DEFAULT DATE '9999-12-31',   -- exclusive end
  is_current    BOOLEAN NOT NULL DEFAULT TRUE,
  _loaded_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE SEQUENCE dw.customer_key_seq START 1;
CREATE UNIQUE INDEX one_current_version ON dw.dim_customer (customer_id) WHERE is_current AND customer_id IS NOT NULL;

-- Sales fact. Grain: one row per order line (order_id + product).
CREATE TABLE dw.fact_sales (
  date_key      INT NOT NULL REFERENCES dw.dim_date (date_key),
  customer_key  INT NOT NULL REFERENCES dw.dim_customer (customer_key),
  product_key   INT NOT NULL REFERENCES dw.dim_product (product_key),
  order_id      INT NOT NULL,                       -- degenerate dimension
  order_status  TEXT NOT NULL,
  quantity      INT NOT NULL CHECK (quantity > 0),
  unit_price    NUMERIC(12,2) NOT NULL,
  sales_amount  NUMERIC(14,2) NOT NULL,
  _loaded_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (order_id, product_key)               -- enforces the declared grain
);

-- Unknown members (never lose facts with missing references)
INSERT INTO dw.dim_product (product_key, product_id, product_name, category, list_price)
VALUES (-1, NULL, 'Unknown', 'Unknown', NULL);
INSERT INTO dw.dim_customer (customer_key, customer_id, customer_name, city, valid_from)
VALUES (-1, NULL, 'Unknown', 'Unknown', DATE '1900-01-01');

-- Run log for auditing loads
CREATE TABLE dw.etl_run_log (
  run_id      SERIAL PRIMARY KEY,
  load_date   DATE NOT NULL,
  step        TEXT NOT NULL,
  rows_affected INT,
  logged_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE dw.fact_sales IS 'Grain: one row per order line. sales_amount = quantity * list price (source has no line price).';
COMMENT ON TABLE dw.dim_customer IS 'SCD2 on city (valid_from inclusive, valid_to exclusive). Key -1 = Unknown.';

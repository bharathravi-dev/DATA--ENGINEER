-- 04_load_dim_customer_scd2.sql: SCD Type 2 load as of :load_date (idempotent; one transaction)
-- Inputs: customers (current master data), customer_updates (change log with timestamps)
BEGIN;

-- 0. Stage: the latest known state of every customer as of the load date
CREATE TEMP TABLE stage_customer ON COMMIT DROP AS
SELECT c.customer_id, c.customer_name,
       COALESCE(u.city, c.city)                 AS city,
       COALESCE(u.change_date, c.signup_date)   AS change_date
FROM customers c
LEFT JOIN (
  SELECT DISTINCT ON (customer_id) customer_id, city, updated_at::DATE AS change_date
  FROM customer_updates
  WHERE updated_at < (:'load_date'::DATE + 1)
  ORDER BY customer_id, updated_at DESC
) u USING (customer_id)
WHERE c.signup_date <= :'load_date'::DATE;

-- 1. Type 1 attribute (name): overwrite on ALL versions
UPDATE dw.dim_customer d SET customer_name = s.customer_name
FROM stage_customer s
WHERE d.customer_id = s.customer_id AND d.customer_name IS DISTINCT FROM s.customer_name;

-- 2. Type 2 attribute (city): expire the current version when it changed
UPDATE dw.dim_customer d
SET valid_to = s.change_date, is_current = FALSE
FROM stage_customer s
WHERE d.customer_id = s.customer_id AND d.is_current AND d.city IS DISTINCT FROM s.city;

-- 3. Insert a new current version for changed customers and brand-new customers
INSERT INTO dw.dim_customer (customer_key, customer_id, customer_name, city, valid_from)
SELECT NEXTVAL('dw.customer_key_seq'), s.customer_id, s.customer_name, s.city,
       CASE WHEN EXISTS (SELECT 1 FROM dw.dim_customer x WHERE x.customer_id = s.customer_id)
            THEN s.change_date               -- a new version starts when the change happened
            ELSE c.signup_date END           -- a first version starts at signup
FROM stage_customer s
JOIN customers c USING (customer_id)
WHERE NOT EXISTS (SELECT 1 FROM dw.dim_customer d WHERE d.customer_id = s.customer_id AND d.is_current)
ORDER BY s.customer_id;

INSERT INTO dw.etl_run_log (load_date, step, rows_affected)
SELECT :'load_date', 'dim_customer', COUNT(*) FROM dw.dim_customer WHERE customer_key > 0;
COMMIT;

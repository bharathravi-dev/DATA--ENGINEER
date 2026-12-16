-- 09: time travel, UNDROP, zero-copy cloning, secure data sharing.
USE ROLE foodrun_engineer; USE WAREHOUSE wh_transform; USE DATABASE foodrun;

SET before_ts = CURRENT_TIMESTAMP();
UPDATE core.orders SET status = 'cancelled' WHERE city = 'Pune';         -- oops
SELECT status, COUNT(*) FROM core.orders AT(TIMESTAMP => $before_ts) WHERE city = 'Pune' GROUP BY 1;  -- the past
SELECT status, COUNT(*) FROM core.orders BEFORE(STATEMENT => LAST_QUERY_ID()) WHERE city = 'Pune' GROUP BY 1;
CREATE OR REPLACE TABLE core.orders CLONE core.orders AT(TIMESTAMP => $before_ts);   -- restore by cloning the past

DROP TABLE core.order_items; UNDROP TABLE core.order_items;              -- within the retention period

ALTER TABLE core.orders SET DATA_RETENTION_TIME_IN_DAYS = 7;              -- 1 by default; up to 90 on Enterprise
-- After retention: 7 days of FAIL-SAFE that only Snowflake Support can recover from (and you pay storage for)

-- Zero-copy clone: a full dev copy in seconds, storage shared until rows change
CREATE OR REPLACE DATABASE foodrun_dev CLONE foodrun;

-- Secure data sharing: a restaurant partner sees live data, nothing is copied (run as ACCOUNTADMIN)
-- CREATE SHARE foodrun_partner_share;
-- GRANT USAGE ON DATABASE foodrun TO SHARE foodrun_partner_share;
-- GRANT USAGE ON SCHEMA foodrun.marts TO SHARE foodrun_partner_share;
-- CREATE SECURE VIEW foodrun.marts.partner_daily AS SELECT ... WHERE restaurant_id = <partner>;
-- GRANT SELECT ON VIEW foodrun.marts.partner_daily TO SHARE foodrun_partner_share;
-- ALTER SHARE foodrun_partner_share ADD ACCOUNTS = <org>.<partner_account>;

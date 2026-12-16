-- 06: seeing and improving performance.
USE ROLE foodrun_engineer; USE WAREHOUSE wh_transform; USE DATABASE foodrun;

-- A big table to play with (sample data shared with every account)
CREATE OR REPLACE TABLE core.big_orders AS
SELECT * FROM SNOWFLAKE_SAMPLE_DATA.TPCH_SF10.ORDERS;          -- 15M rows

SELECT SYSTEM$CLUSTERING_INFORMATION('core.big_orders', '(o_orderdate)');   -- average_depth, overlaps

-- Run a filtered query, then open Query Profile: look at "Partitions scanned" vs "Partitions total"
SELECT COUNT(*), SUM(o_totalprice) FROM core.big_orders WHERE o_orderdate BETWEEN '1995-06-01' AND '1995-06-07';

-- Run it again: "QUERY RESULT REUSE" in the profile, no warehouse time (24 h result cache)
SELECT COUNT(*), SUM(o_totalprice) FROM core.big_orders WHERE o_orderdate BETWEEN '1995-06-01' AND '1995-06-07';
ALTER SESSION SET USE_CACHED_RESULT = FALSE;                    -- for honest timing tests

-- Clustering key (automatic clustering is a serverless cost; use only for big, frequently filtered tables)
ALTER TABLE core.big_orders CLUSTER BY (o_orderdate);

-- Point lookups on a high-cardinality column: search optimization (Enterprise, serverless cost)
ALTER TABLE core.big_orders ADD SEARCH OPTIMIZATION ON EQUALITY(o_custkey);

-- Find your slowest and most spilled queries
SELECT query_id, warehouse_size, total_elapsed_time/1000 AS sec, bytes_scanned, partitions_scanned, partitions_total,
       bytes_spilled_to_local_storage, bytes_spilled_to_remote_storage
FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY
WHERE start_time > DATEADD(day, -1, CURRENT_TIMESTAMP()) ORDER BY total_elapsed_time DESC LIMIT 20;

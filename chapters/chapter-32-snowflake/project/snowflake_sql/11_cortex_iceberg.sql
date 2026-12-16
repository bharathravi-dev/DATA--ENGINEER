-- 11: newer features. Cortex AI functions are billed per token; availability varies by region.
USE ROLE foodrun_engineer; USE WAREHOUSE wh_transform; USE DATABASE foodrun;

CREATE OR REPLACE TABLE core.reviews (review_id INT, restaurant_id INT, text STRING);
INSERT INTO core.reviews VALUES (1, 7, 'Food arrived cold and 40 minutes late'),
                                (2, 7, 'Loved the biryani, fast delivery'),
                                (3, 9, 'Wrong item delivered, refund took a week');

SELECT review_id,
       AI_SENTIMENT(text)                                                   AS sentiment,
       AI_CLASSIFY(text, ['late delivery', 'food quality', 'wrong order', 'praise']):labels AS topic,
       AI_FILTER(PROMPT('Is this review about a refund? {0}', text))        AS about_refund,
       AI_COMPLETE('llama3.1-70b', 'Reply politely in one sentence to: ' || text) AS draft_reply
FROM core.reviews;

SELECT restaurant_id, AI_AGG(text, 'Summarise the main complaint in one line') AS summary
FROM core.reviews GROUP BY 1;

-- An Iceberg table managed by Snowflake, readable by Spark/Trino through the Iceberg catalog
-- (needs an external volume pointing at your bucket, created by ACCOUNTADMIN):
-- CREATE ICEBERG TABLE core.orders_iceberg (order_id INT, city STRING, amount NUMBER(12,2))
--   CATALOG = 'SNOWFLAKE' EXTERNAL_VOLUME = 'foodrun_vol' BASE_LOCATION = 'orders_iceberg/';

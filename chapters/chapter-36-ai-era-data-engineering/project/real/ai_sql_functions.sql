-- NOT RUN here. Lab 04's patterns in three warehouses. Check current docs: function names,
-- arguments and preview/GA status change often.

---------------------------------------------------------------- Databricks SQL
-- Task function: no prompt to write, billed as AI Functions usage on top of SQL compute.
CREATE OR REPLACE TABLE gold.review_ai AS
SELECT review_id, ai_classify(text, ARRAY('late_delivery','food_quality','wrong_or_missing',
                                          'rider','app_payment','praise')) AS category
FROM silver.reviews
WHERE review_date >= current_date() - INTERVAL 1 DAY;          -- filter first

-- General function with your own prompt and a model serving endpoint
SELECT review_id,
       ai_query('databricks-claude-opus-5-5',                  -- endpoint name in your workspace
                CONCAT('Return only JSON {"refund": true|false}. Review: ', text)) AS answer
FROM silver.reviews WHERE rating <= 2;

---------------------------------------------------------------- Snowflake Cortex
SELECT review_id,
       AI_CLASSIFY(text, ['late_delivery','food_quality','wrong_or_missing',
                          'rider','app_payment','praise']):labels[0]::STRING AS category
FROM silver.reviews
WHERE review_date = CURRENT_DATE - 1;

-- Filter and aggregate with natural language
SELECT city, AI_AGG(text, 'List the top 3 complaint themes in one line each') AS themes
FROM silver.reviews
WHERE AI_FILTER(PROMPT('Is this review about a late delivery? {0}', text))
GROUP BY city;

-- Estimate before you spend
SELECT SUM(AI_COUNT_TOKENS('ai_classify', text)) FROM silver.reviews WHERE review_date = CURRENT_DATE - 1;

---------------------------------------------------------------- BigQuery
SELECT review_id,
       AI.CLASSIFY(text, categories => ['late_delivery','food_quality','wrong_or_missing',
                                        'rider','app_payment','praise']) AS category
FROM silver.reviews
WHERE review_date = DATE_SUB(CURRENT_DATE(), INTERVAL 1 DAY);

SELECT city, COUNT(*) AS late_complaints
FROM silver.reviews
WHERE AI.IF(('Is this review about a late delivery? ', text))
GROUP BY city;

-- In every warehouse: materialise the result once, refresh incrementally, and point dashboards
-- at the table. Never put an AI function inside a view that dashboards query.

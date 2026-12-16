-- Fails the job if gold is empty: a pipeline that "succeeds" with zero rows is still broken.
SELECT CASE WHEN COUNT(*) = 0
            THEN raise_error('gold_daily_city is empty after refresh')
            ELSE COUNT(*) END AS gold_rows
FROM gold_daily_city;

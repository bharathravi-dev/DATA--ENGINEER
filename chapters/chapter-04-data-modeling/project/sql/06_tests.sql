-- 06_tests.sql: model tests. Prints a report; raises an error (non-zero exit) if any test fails.
CREATE TEMP TABLE test_results (test TEXT, failures BIGINT);

INSERT INTO test_results
SELECT 'fact grain unique (order_id, product_key)',
       COUNT(*) FROM (SELECT order_id, product_key FROM dw.fact_sales GROUP BY 1, 2 HAVING COUNT(*) > 1) x
UNION ALL
SELECT 'fact rows reconcile with source order lines (as of the last load)',
       ABS((SELECT COUNT(*) FROM dw.fact_sales)
         - (SELECT COUNT(*) FROM order_items oi JOIN orders o USING (order_id)
            WHERE o.order_date <= (SELECT MAX(load_date) FROM dw.etl_run_log)))
UNION ALL
SELECT 'fact sales_amount reconciles with source (qty * price)',
       CASE WHEN (SELECT SUM(sales_amount) FROM dw.fact_sales)
               = (SELECT SUM(oi.quantity * p.price) FROM order_items oi JOIN orders o USING (order_id)
                  JOIN products p USING (product_id)
                  WHERE o.order_date <= (SELECT MAX(load_date) FROM dw.etl_run_log)) THEN 0 ELSE 1 END
UNION ALL
SELECT 'facts pointing to unknown customer (-1)', COUNT(*) FROM dw.fact_sales WHERE customer_key = -1
UNION ALL
SELECT 'facts pointing to unknown product (-1)', COUNT(*) FROM dw.fact_sales WHERE product_key = -1
UNION ALL
SELECT 'customer with not exactly one current version',
       COUNT(*) FROM (SELECT customer_id FROM dw.dim_customer WHERE customer_id IS NOT NULL
                      GROUP BY customer_id HAVING COUNT(*) FILTER (WHERE is_current) <> 1) x
UNION ALL
SELECT 'overlapping or gapped SCD2 periods',
       COUNT(*) FROM (
         SELECT valid_to, LEAD(valid_from) OVER (PARTITION BY customer_id ORDER BY valid_from) AS next_from
         FROM dw.dim_customer WHERE customer_id IS NOT NULL) x
       WHERE next_from IS NOT NULL AND next_from <> valid_to
UNION ALL
SELECT 'order_status accepted values',
       COUNT(*) FROM dw.fact_sales WHERE order_status NOT IN ('DELIVERED', 'SHIPPED', 'CANCELLED', 'PENDING');

\pset footer off
SELECT test, failures, CASE WHEN failures = 0 THEN 'PASS' ELSE 'FAIL' END AS result FROM test_results;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM test_results WHERE failures > 0) THEN
    RAISE EXCEPTION 'model tests failed';
  END IF;
END $$;

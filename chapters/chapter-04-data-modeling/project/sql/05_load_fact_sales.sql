-- 05_load_fact_sales.sql: load order lines up to :load_date (idempotent upsert on the grain key)
-- Customer key = the SCD2 version valid on the order date (point-in-time lookup); unknown → -1
INSERT INTO dw.fact_sales (date_key, customer_key, product_key, order_id, order_status,
                           quantity, unit_price, sales_amount)
SELECT d.date_key,
       COALESCE(c.customer_key, -1),
       COALESCE(p.product_key, -1),
       o.order_id,
       o.status,
       oi.quantity,
       COALESCE(p.list_price, 0),
       oi.quantity * COALESCE(p.list_price, 0)
FROM order_items oi
JOIN orders o           ON o.order_id = oi.order_id
JOIN dw.dim_date d      ON d.full_date = o.order_date
LEFT JOIN dw.dim_product p ON p.product_id = oi.product_id
LEFT JOIN dw.dim_customer c
       ON c.customer_id = o.customer_id
      AND o.order_date >= c.valid_from AND o.order_date < c.valid_to
WHERE o.order_date <= :'load_date'::DATE
ON CONFLICT (order_id, product_key) DO UPDATE SET
  order_status = EXCLUDED.order_status,           -- statuses can change (e.g. SHIPPED → DELIVERED)
  customer_key = EXCLUDED.customer_key,
  quantity     = EXCLUDED.quantity,
  unit_price   = EXCLUDED.unit_price,
  sales_amount = EXCLUDED.sales_amount,
  _loaded_at   = CURRENT_TIMESTAMP;

INSERT INTO dw.etl_run_log (load_date, step, rows_affected)
SELECT :'load_date', 'fact_sales', COUNT(*) FROM dw.fact_sales;

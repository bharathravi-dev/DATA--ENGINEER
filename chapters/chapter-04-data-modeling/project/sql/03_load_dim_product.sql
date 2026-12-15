-- 03_load_dim_product.sql: SCD Type 1 upsert from the source products table (idempotent)
INSERT INTO dw.dim_product (product_key, product_id, product_name, category, list_price)
SELECT NEXTVAL('dw.product_key_seq'), p.product_id, p.product_name, p.category, p.price
FROM products p
WHERE NOT EXISTS (SELECT 1 FROM dw.dim_product d WHERE d.product_id = p.product_id)
ORDER BY p.product_id;

UPDATE dw.dim_product d
SET product_name = p.product_name, category = p.category, list_price = p.price, _updated_at = CURRENT_TIMESTAMP
FROM products p
WHERE d.product_id = p.product_id
  AND (d.product_name, d.category, d.list_price) IS DISTINCT FROM (p.product_name, p.category, p.price::NUMERIC(12,2));

INSERT INTO dw.etl_run_log (load_date, step, rows_affected)
SELECT :'load_date', 'dim_product', COUNT(*) FROM dw.dim_product WHERE product_key > 0;

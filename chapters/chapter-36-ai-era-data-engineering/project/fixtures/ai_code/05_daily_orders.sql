-- "Orders on 3 Dec, table is partitioned by ordered_at" (AI-generated)
SELECT count(*) AS orders
FROM orders
WHERE CAST(ordered_at AS DATE) = DATE '2026-12-03';

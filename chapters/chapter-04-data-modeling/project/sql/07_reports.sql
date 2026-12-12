-- 07_reports.sql: business questions answered from the star schema
\pset footer off
\echo '== Revenue by month and category (non-cancelled)'
SELECT d.year_month, p.category, SUM(f.sales_amount) AS revenue
FROM dw.fact_sales f
JOIN dw.dim_date d    USING (date_key)
JOIN dw.dim_product p USING (product_key)
WHERE f.order_status <> 'CANCELLED'
GROUP BY d.year_month, p.category
ORDER BY d.year_month, p.category;

\echo '== Revenue by customer city AT THE TIME of the order (SCD2 "as was")'
SELECT c.city, SUM(f.sales_amount) AS revenue
FROM dw.fact_sales f JOIN dw.dim_customer c USING (customer_key)
WHERE f.order_status <> 'CANCELLED'
GROUP BY c.city ORDER BY revenue DESC, c.city;

\echo '== Revenue by CURRENT customer city ("as is")'
SELECT cur.city, SUM(f.sales_amount) AS revenue
FROM dw.fact_sales f
JOIN dw.dim_customer v   ON v.customer_key = f.customer_key
JOIN dw.dim_customer cur ON cur.customer_id = v.customer_id AND cur.is_current
WHERE f.order_status <> 'CANCELLED'
GROUP BY cur.city ORDER BY revenue DESC, cur.city;

\echo '== Fiscal year and weekday/weekend split'
SELECT d.fiscal_year, d.weekday_flag, COUNT(DISTINCT f.order_id) AS orders, SUM(f.sales_amount) AS revenue
FROM dw.fact_sales f JOIN dw.dim_date d USING (date_key)
WHERE f.order_status <> 'CANCELLED'
GROUP BY d.fiscal_year, d.weekday_flag ORDER BY d.fiscal_year, d.weekday_flag;

\echo '== Customer dimension history'
SELECT customer_key, customer_id, customer_name, city, valid_from, valid_to, is_current
FROM dw.dim_customer ORDER BY customer_id NULLS FIRST, valid_from;

SELECT c.customer_id, c.email, c.home_city, count(o.order_id) AS orders, sum(o.amount) AS lifetime_value
FROM stg_customers AS c
JOIN stg_orders AS o ON o.customer_id = c.customer_id
WHERE o.status = 'delivered'
GROUP BY c.customer_id, c.email, c.home_city

SELECT order_id, customer_id, restaurant_id, city, amount, status, ordered_at, CAST(ordered_at AS DATE) AS order_date
FROM raw_orders
WHERE amount > 0

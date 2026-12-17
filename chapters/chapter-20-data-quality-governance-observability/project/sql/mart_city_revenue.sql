SELECT o.order_date, o.city, count(*) AS orders, sum(o.amount) AS revenue
FROM stg_orders AS o
WHERE o.status = 'delivered'
GROUP BY o.order_date, o.city

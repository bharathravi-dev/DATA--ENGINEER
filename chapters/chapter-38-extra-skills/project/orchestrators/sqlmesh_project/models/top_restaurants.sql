MODEL (
  name foodrun.top_restaurants,
  kind FULL,
  grain (city, rnk)
);

SELECT city, restaurant_id, ROUND(SUM(amount), 2) AS revenue,
       ROW_NUMBER() OVER (PARTITION BY city ORDER BY SUM(amount) DESC, restaurant_id) AS rnk
FROM foodrun.orders
WHERE status = 'delivered'
GROUP BY city, restaurant_id
QUALIFY rnk <= 3

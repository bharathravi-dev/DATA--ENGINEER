-- "GMV by city" (reviewed, fine)
SELECT r.city, sum(o.amount) AS gmv
FROM orders o
JOIN restaurants r ON r.restaurant_id = o.restaurant_id
WHERE o.status = 'delivered'
  AND o.ordered_at >= TIMESTAMP '2026-12-01' AND o.ordered_at < TIMESTAMP '2026-12-08'
GROUP BY r.city;

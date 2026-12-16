-- "Revenue per city for the dashboard" (AI-generated)
SELECT *
FROM orders o, restaurants r
WHERE o.status = 'delivered';

-- "Customers who are not blocked" (AI-generated)
SELECT c.customer_id, c.city
FROM customers c
WHERE c.customer_id NOT IN (SELECT customer_id FROM blocked_customers);

# 17: Solutions

> ⚠️ **Try each question yourself before reading the solution.** Reading a solution feels like learning, but you only learn by struggling first.
> All solutions are in **PostgreSQL** syntax and were run against the [sample data](sample-data/postgresql.sql). There's usually more than one correct answer; if yours returns the same rows, it's correct.
> Rerun the sample-data script after solutions that modify data (sections 12 and 13, and H8).

**Contents:** [Try-it-yourself solutions](#try-it-yourself-solutions) (one section per topic file) · [Exercise solutions](#exercise-solutions) (E, M, H, N)

---

# Try-it-yourself solutions

## 04 Select Filter Sort
```sql
-- 1. Customers whose name contains 'h' (any case)
SELECT customer_name FROM customers WHERE customer_name ILIKE '%h%';
-- portable: WHERE LOWER(customer_name) LIKE '%h%'
-- → Bhavna, Chetan, Farhan

-- 2. Non-cancelled orders above 10,000, newest first
SELECT order_id, order_date, amount FROM orders
WHERE amount > 10000 AND status <> 'CANCELLED'
ORDER BY order_date DESC;
-- → 8, 6, 5, 3, 1

-- 3. 2nd and 3rd most recently hired
SELECT emp_name, hire_date FROM employees
ORDER BY hire_date DESC
LIMIT 2 OFFSET 1;
-- → Arjun (2022-02-14), Divya (2021-09-30)
-- SQL Server: ORDER BY hire_date DESC OFFSET 1 ROWS FETCH NEXT 2 ROWS ONLY

-- 4. Order size label
SELECT order_id, amount,
       CASE WHEN amount >= 50000 THEN 'Big'
            WHEN amount >= 10000 THEN 'Medium'
            ELSE 'Small' END AS size
FROM orders;

-- 5. No email OR joined before 2020
SELECT emp_name, email, hire_date FROM employees
WHERE email IS NULL OR hire_date < '2020-01-01';
-- → Asha, Ravi, Meena, Priya, Divya
```

## 05 Null Handling
```sql
-- 1. 'UNASSIGNED' for a NULL dept (CAST needed: you can't mix INT and text in COALESCE)
SELECT emp_name, COALESCE(CAST(dept_id AS VARCHAR(10)), 'UNASSIGNED') AS dept
FROM employees;

-- 2. With/without email in one query
SELECT COUNT(email) AS with_email, COUNT(*) - COUNT(email) AS without_email FROM employees;
-- → 7, 2

-- 3. Total per customer, 0 when there are no orders
SELECT c.customer_name, COALESCE(SUM(o.amount), 0) AS total
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id
GROUP BY c.customer_name
ORDER BY total DESC;
-- → Anil 79800, Deepa 60800, Bhavna 19800, Chetan 19800, Farhan 0

-- 4. manager_id is not 101, including NULL
SELECT emp_name, manager_id FROM employees
WHERE manager_id IS DISTINCT FROM 101;      -- or: manager_id <> 101 OR manager_id IS NULL
-- → Asha, Karthik, Arjun, Divya, Lakshmi
```

## 06 Aggregations Group By
```sql
-- 1. Orders per status
SELECT status, COUNT(*) AS orders FROM orders GROUP BY status ORDER BY orders DESC;
-- → DELIVERED 6, then CANCELLED 1 and SHIPPED 1

-- 2. Rounded average salary per department, only where the average > 80000
SELECT dept_id, ROUND(AVG(salary)) AS avg_salary
FROM employees
GROUP BY dept_id
HAVING AVG(salary) > 80000;
-- → dept 1: 120000, dept 2: 85000   (Lakshmi's NULL group averages exactly 80000, so it's excluded)

-- 3. Three counts in one pass
SELECT COUNT(*) AS total_customers,
       SUM(CASE WHEN signup_date >= '2026-01-01' THEN 1 ELSE 0 END) AS signed_up_2026,
       SUM(CASE WHEN city = 'Bangalore' THEN 1 ELSE 0 END)          AS from_bangalore
FROM customers;
-- → 5, 3, 1

-- 4. Per category: distinct orders and units
SELECT p.category, COUNT(DISTINCT oi.order_id) AS orders, SUM(oi.quantity) AS units
FROM order_items oi
JOIN products p ON p.product_id = oi.product_id
GROUP BY p.category;
-- → Electronics 4 orders / 6 units, Furniture 5 orders / 6 units

-- 5. Order ids per customer as a string
SELECT customer_id, STRING_AGG(CAST(order_id AS VARCHAR(10)), ', ' ORDER BY order_id) AS order_ids
FROM orders
GROUP BY customer_id
ORDER BY customer_id;
-- → 1: "1, 3, 7" · 2: "2, 5" · 3: "4, 8" · 4: "6"
```

## 07 String Date Functions
```sql
-- 1. Uppercase name and length, longest first
SELECT UPPER(emp_name) AS name, LENGTH(emp_name) AS len
FROM employees
ORDER BY len DESC, name;
-- → KARTHIK 7, LAKSHMI 7, …

-- 2. Employees per email domain
SELECT SPLIT_PART(email, '@', 2) AS domain, COUNT(*) AS employees
FROM employees
WHERE email IS NOT NULL
GROUP BY 1;
-- → co.com 7

-- 3. Day name and weekend flag
SELECT order_id, order_date,
       TO_CHAR(order_date, 'FMDay') AS day_name,                       -- FM removes the padding spaces
       EXTRACT(ISODOW FROM order_date) IN (6, 7) AS is_weekend         -- ISO: Monday = 1 … Sunday = 7
FROM orders
ORDER BY order_date;
-- → weekend orders: 4 (Sun 15 Feb), 6 (Sun 1 Mar), 8 (Sun 22 Mar)

-- 4. Days from signup to first order
SELECT c.customer_name, c.signup_date, MIN(o.order_date) AS first_order,
       MIN(o.order_date) - c.signup_date AS days_to_first_order
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
GROUP BY c.customer_name, c.signup_date
ORDER BY days_to_first_order;
-- → Bhavna 28, Deepa 28, Chetan 39, Anil 65

-- 5. Orders in the last 30 days of the data
SELECT order_id, order_date FROM orders
WHERE order_date >= (SELECT MAX(order_date) FROM orders) - 30
ORDER BY order_date;
-- → 5, 6, 7, 8   (on or after 2026-02-20)
```

## 08 Joins
```sql
-- 1. Department headcount, including 0
SELECT d.dept_name, COUNT(e.emp_id) AS headcount
FROM departments d
LEFT JOIN employees e ON e.dept_id = d.dept_id
GROUP BY d.dept_name
ORDER BY headcount DESC;
-- → Engineering 4, Sales 3, HR 1, Marketing 0

-- 2. Each order with the customer name and item count (aggregate the items first: no fan-out)
WITH items AS (
  SELECT order_id, COUNT(*) AS item_count FROM order_items GROUP BY order_id
)
SELECT o.order_id, c.customer_name, o.amount, i.item_count
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
LEFT JOIN items i ON i.order_id = o.order_id
ORDER BY o.order_id;

-- 3. Products never in a cancelled order
SELECT p.product_name
FROM products p
WHERE NOT EXISTS (
  SELECT 1 FROM order_items oi
  JOIN orders o ON o.order_id = oi.order_id
  WHERE oi.product_id = p.product_id AND o.status = 'CANCELLED'
);
-- → Laptop, Mouse, Desk

-- 4. Customers who bought from BOTH categories
SELECT c.customer_name
FROM customers c
JOIN orders o       ON o.customer_id = c.customer_id
JOIN order_items oi ON oi.order_id = o.order_id
JOIN products p     ON p.product_id = oi.product_id
GROUP BY c.customer_name
HAVING COUNT(DISTINCT p.category) = 2;
-- → Anil, Bhavna, Chetan

-- 5. Employee, manager, and the manager's department
SELECT e.emp_name, m.emp_name AS manager, d.dept_name AS manager_dept
FROM employees e
LEFT JOIN employees m   ON m.emp_id = e.manager_id
LEFT JOIN departments d ON d.dept_id = m.dept_id
ORDER BY e.emp_id;

-- 6. Customer × month grid with order counts (0 if none)
SELECT c.customer_name, m.month, COUNT(o.order_id) AS orders
FROM customers c
CROSS JOIN (VALUES (DATE '2026-01-01'), (DATE '2026-02-01'), (DATE '2026-03-01')) AS m(month)
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
 AND o.order_date >= m.month AND o.order_date < m.month + INTERVAL '1 month'
GROUP BY c.customer_name, m.month
ORDER BY c.customer_name, m.month;
-- 15 rows (5 customers × 3 months)
```

## 09 Subqueries and CTEs
```sql
-- 1. Highest-paid employee(s)
SELECT emp_name, salary FROM employees
WHERE salary = (SELECT MAX(salary) FROM employees);
-- → Asha

-- 2. Customers spending more than the average customer (customers with orders only)
WITH totals AS (
  SELECT customer_id, SUM(amount) AS total FROM orders GROUP BY customer_id
)
SELECT c.customer_name, t.total
FROM totals t
JOIN customers c ON c.customer_id = t.customer_id
WHERE t.total > (SELECT AVG(total) FROM totals);
-- average = 45050 → Anil (79800), Deepa (60800)

-- 3. Highest salary per department and who earns it
WITH dept_max AS (
  SELECT dept_id, MAX(salary) AS max_salary FROM employees GROUP BY dept_id
)
SELECT e.dept_id, e.emp_name, e.salary
FROM employees e
JOIN dept_max m ON m.dept_id = e.dept_id AND m.max_salary = e.salary
ORDER BY e.dept_id;
-- → 1 Asha, 2 Priya, 3 Suresh   (Lakshmi's NULL dept never matches in a join)

-- 4. Everyone under Priya (direct and indirect)
WITH RECURSIVE team AS (
  SELECT emp_id, emp_name FROM employees WHERE manager_id = (SELECT emp_id FROM employees WHERE emp_name = 'Priya')
  UNION ALL
  SELECT e.emp_id, e.emp_name FROM employees e JOIN team t ON e.manager_id = t.emp_id
)
SELECT emp_name FROM team;
-- → Arjun, Divya, Lakshmi

-- 5. Products in more orders than the average product
WITH per_product AS (
  SELECT product_id, COUNT(DISTINCT order_id) AS orders FROM order_items GROUP BY product_id
)
SELECT p.product_name, pp.orders
FROM per_product pp
JOIN products p ON p.product_id = pp.product_id
WHERE pp.orders > (SELECT AVG(orders) FROM per_product);
-- Laptop 2, Mouse 4, Desk 3, Chair 3 → average 3 → Mouse
```

## 10 Window Functions
```sql
-- 1. Order sequence number per customer
SELECT customer_id, order_id, order_date,
       ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date, order_id) AS order_seq
FROM orders
ORDER BY customer_id, order_seq;

-- 2. Gap to the department's top salary
SELECT emp_name, dept_id, salary,
       MAX(salary) OVER (PARTITION BY dept_id) - salary AS gap_to_top
FROM employees;

-- 3. First order date and amount on every row
SELECT customer_id, order_id, order_date, amount,
       FIRST_VALUE(order_date) OVER w AS first_order_date,
       FIRST_VALUE(amount)     OVER w AS first_order_amount
FROM orders
WINDOW w AS (PARTITION BY customer_id ORDER BY order_date);

-- 4. Running count of customers by signup date
SELECT customer_name, signup_date,
       COUNT(*) OVER (ORDER BY signup_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS customers_so_far
FROM customers;

-- 5. Cumulative spend per customer
SELECT customer_id, order_id, order_date, amount,
       SUM(amount) OVER (PARTITION BY customer_id ORDER BY order_date
                         ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_spend
FROM orders
ORDER BY customer_id, order_date;

-- 6. Rank products by units sold (non-cancelled), ties sharing a rank
SELECT p.product_name, SUM(oi.quantity) AS units,
       DENSE_RANK() OVER (ORDER BY SUM(oi.quantity) DESC) AS rnk
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id AND o.status <> 'CANCELLED'
JOIN products p ON p.product_id = oi.product_id
GROUP BY p.product_name
ORDER BY rnk, p.product_name;
-- → Mouse 4 (1), Desk 3 (2), Chair 2 (3), Laptop 2 (3)
```

## 11 Set Operations and Pivot
```sql
-- 1. All names with a type column
SELECT emp_name AS name, 'employee' AS person_type FROM employees
UNION ALL
SELECT customer_name, 'customer' FROM customers
ORDER BY person_type, name;

-- 2. Cities with customers but no department office
SELECT city FROM customers
EXCEPT
SELECT location FROM departments;
-- → Hyderabad, Pune

-- 3. Order count per status per customer (pivot)
SELECT customer_id,
       SUM(CASE WHEN status = 'DELIVERED' THEN 1 ELSE 0 END) AS delivered,
       SUM(CASE WHEN status = 'SHIPPED'   THEN 1 ELSE 0 END) AS shipped,
       SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END) AS cancelled
FROM orders
GROUP BY customer_id
ORDER BY customer_id;

-- 4. Units per product with one column per month
SELECT p.product_name,
       SUM(CASE WHEN EXTRACT(MONTH FROM o.order_date) = 1 THEN oi.quantity ELSE 0 END) AS jan,
       SUM(CASE WHEN EXTRACT(MONTH FROM o.order_date) = 2 THEN oi.quantity ELSE 0 END) AS feb,
       SUM(CASE WHEN EXTRACT(MONTH FROM o.order_date) = 3 THEN oi.quantity ELSE 0 END) AS mar
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id
GROUP BY p.product_name
ORDER BY p.product_name;

-- 5. Unpivot result 3 back into rows
WITH wide AS (
  SELECT customer_id,
         SUM(CASE WHEN status = 'DELIVERED' THEN 1 ELSE 0 END) AS delivered,
         SUM(CASE WHEN status = 'SHIPPED'   THEN 1 ELSE 0 END) AS shipped,
         SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END) AS cancelled
  FROM orders GROUP BY customer_id
)
SELECT w.customer_id, v.status, v.orders
FROM wide w
CROSS JOIN LATERAL (VALUES ('delivered', w.delivered), ('shipped', w.shipped), ('cancelled', w.cancelled)) AS v(status, orders)
ORDER BY w.customer_id, v.status;
```

## 12 DDL DML MERGE
```sql
-- 1. A summary table filled by INSERT … SELECT
DROP TABLE IF EXISTS dept_summary;
CREATE TABLE dept_summary (
  dept_id      INT,
  headcount    INT,
  total_salary BIGINT,
  refreshed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
INSERT INTO dept_summary (dept_id, headcount, total_salary)
SELECT dept_id, COUNT(*), SUM(salary) FROM employees GROUP BY dept_id;
SELECT * FROM dept_summary;

-- 2. 5% raise for HR, checked before and after
SELECT e.emp_name, e.salary FROM employees e JOIN departments d ON d.dept_id = e.dept_id WHERE d.dept_name = 'HR';
UPDATE employees SET salary = salary * 1.05
WHERE dept_id = (SELECT dept_id FROM departments WHERE dept_name = 'HR');
SELECT e.emp_name, e.salary FROM employees e JOIN departments d ON d.dept_id = e.dept_id WHERE d.dept_name = 'HR';
-- Suresh: 65000 → 68250

-- 3. MERGE upsert into products
MERGE INTO products AS t
USING (VALUES (2, 'Mouse', 'Electronics', 900),
              (5, 'Monitor', 'Electronics', 15000)) AS s(product_id, product_name, category, price)
ON t.product_id = s.product_id
WHEN MATCHED THEN UPDATE SET price = s.price
WHEN NOT MATCHED THEN INSERT (product_id, product_name, category, price)
                      VALUES (s.product_id, s.product_name, s.category, s.price);

-- 4. The same upsert with ON CONFLICT
INSERT INTO products (product_id, product_name, category, price) VALUES
  (2, 'Mouse', 'Electronics', 900),
  (5, 'Monitor', 'Electronics', 15000)
ON CONFLICT (product_id) DO UPDATE SET price = EXCLUDED.price;

-- 5. Delete the duplicate in customer_updates, keeping one copy
DELETE FROM customer_updates a
USING customer_updates b
WHERE a.ctid > b.ctid
  AND a.customer_id = b.customer_id
  AND a.city = b.city
  AND a.updated_at = b.updated_at;
-- 1 row deleted; 6 remain
```

## 13 Views Transactions ACID
```sql
-- 1. Customer revenue view
CREATE OR REPLACE VIEW v_customer_revenue AS
SELECT c.customer_name,
       COUNT(o.order_id)           AS orders,
       COALESCE(SUM(o.amount), 0)  AS revenue
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id AND o.status <> 'CANCELLED'
GROUP BY c.customer_name;
SELECT * FROM v_customer_revenue ORDER BY revenue DESC;

-- 2. Delete, check, roll back
BEGIN;
DELETE FROM orders WHERE status = 'CANCELLED';
SELECT COUNT(*) FROM orders;                  -- 7 (only you can see this)
ROLLBACK;
SELECT COUNT(*) FROM orders;                  -- 8 again: order 4 is back

-- 3. Savepoint: keep only the first insert
BEGIN;
INSERT INTO products VALUES (5, 'Monitor', 'Electronics', 15000);
SAVEPOINT after_first;
INSERT INTO products VALUES (6, 'Lamp', 'Furniture', 1500);
ROLLBACK TO SAVEPOINT after_first;
COMMIT;
SELECT * FROM products WHERE product_id >= 5;   -- only Monitor

-- 4. (Think) Two pipelines MERGE into the same Delta table at the same time:
-- Delta uses OPTIMISTIC concurrency. Both read version N and write new files; the first commit
-- creates version N+1. The second writer checks whether the first changed the files it read.
-- If so, it fails with a ConcurrentModificationException (e.g. ConcurrentAppendException),
-- and nothing is half-written, so the table stays consistent.
-- Fixes: retry the job, make the MERGE conditions touch disjoint partitions
-- (e.g. include the partition column in the ON clause), or serialize the writers in the orchestrator.
```

## 14 Indexes and Performance
```sql
-- 1. Sargable rewrite
SELECT * FROM orders
WHERE order_date >= DATE '2026-02-01' AND order_date < DATE '2026-03-01';

-- 2. Index for: WHERE customer_id = ? AND status = 'DELIVERED' ORDER BY order_date DESC (selecting order_id, amount)
CREATE INDEX idx_orders_cust_status_date
  ON orders (customer_id, status, order_date DESC)    -- equality columns first, then the sort column
  INCLUDE (order_id, amount);                          -- covering: no table lookups needed

-- 3. EXPLAIN ANALYZE a join
EXPLAIN ANALYZE
SELECT c.customer_name, SUM(o.amount)
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
GROUP BY c.customer_name;
-- On these tiny tables you'll typically see a Hash Join or Nested Loop with Seq Scans.
-- That's correct: scanning 8 rows is cheaper than using an index.

-- 4. Why might the optimizer ignore an index on orders.status?
-- • Low selectivity: one value (DELIVERED) covers most rows, so a full scan is cheaper
-- • The table is small
-- • Stale statistics → run ANALYZE
-- • The query wraps the column in a function, or compares it to a different type
```

---

# Exercise solutions

## Easy

```sql
-- E1. Names starting with a vowel
SELECT emp_name FROM employees WHERE emp_name ~* '^[aeiou]';
-- portable: WHERE UPPER(LEFT(emp_name, 1)) IN ('A','E','I','O','U')
-- → Asha, Arjun

-- E2. Hires per year
SELECT EXTRACT(YEAR FROM hire_date) AS hire_year, COUNT(*) AS hires
FROM employees GROUP BY 1 ORDER BY 1;
-- → 2018:1, 2019:2, 2020:2, 2021:2, 2022:1, 2023:1

-- E3. Non-cancelled revenue per customer city
SELECT c.city, SUM(o.amount) AS revenue
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
WHERE o.status <> 'CANCELLED'
GROUP BY c.city ORDER BY revenue DESC;
-- → Bangalore 79800, Hyderabad 60800, Mumbai 19800, Chennai 12800

-- E4. Departments in cities where we have customers
SELECT d.dept_name, d.location FROM departments d
WHERE EXISTS (SELECT 1 FROM customers c WHERE c.city = d.location);
-- → Engineering (Bangalore), Sales (Mumbai), HR (Chennai)

-- E5. Signed up in February 2026
SELECT customer_name, signup_date FROM customers
WHERE signup_date >= '2026-02-01' AND signup_date < '2026-03-01';
-- → Deepa, Farhan

-- E6. Highest order per customer
SELECT customer_id, MAX(amount) AS max_order FROM orders GROUP BY customer_id ORDER BY customer_id;
-- → 1: 60800, 2: 19000, 3: 12800, 4: 60800

-- E7. Shared salaries
SELECT emp_name, salary FROM (
  SELECT emp_name, salary, COUNT(*) OVER (PARTITION BY salary) AS cnt FROM employees
) t WHERE cnt > 1;
-- → Ravi, Meena (120000)

-- E8. Above the average product price
SELECT product_name, price FROM products WHERE price > (SELECT AVG(price) FROM products);
-- average 19950 → Laptop

-- E9. Orders per weekday
SELECT TO_CHAR(order_date, 'FMDay') AS weekday, COUNT(*) AS orders
FROM orders
GROUP BY TO_CHAR(order_date, 'FMDay'), EXTRACT(ISODOW FROM order_date)
ORDER BY EXTRACT(ISODOW FROM order_date);
-- → Monday 2, Tuesday 2, Friday 1, Sunday 3

-- E10. Managers
SELECT m.emp_name FROM employees m
WHERE EXISTS (SELECT 1 FROM employees e WHERE e.manager_id = m.emp_id)
ORDER BY m.emp_id;
-- → Asha, Ravi, Priya, Arjun
```

## Medium

```sql
-- M1. Second most recent order per customer
WITH r AS (
  SELECT customer_id, order_id, order_date,
         ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date DESC, order_id DESC) AS rn
  FROM orders
)
SELECT customer_id, order_id, order_date FROM r WHERE rn = 2 ORDER BY customer_id;
-- → 1: order 3 · 2: order 2 · 3: order 4

-- M2. Department with the highest payroll
SELECT d.dept_name, SUM(e.salary) AS payroll
FROM employees e JOIN departments d ON d.dept_id = e.dept_id
GROUP BY d.dept_name
ORDER BY payroll DESC
LIMIT 1;
-- → Engineering 480000   (to handle ties, use RANK() and keep rank 1)

-- M3. Company rank, department rank, gap to the next-higher earner
SELECT emp_name, dept_id, salary,
       RANK()       OVER (ORDER BY salary DESC)                      AS company_rank,
       DENSE_RANK() OVER (PARTITION BY dept_id ORDER BY salary DESC) AS dept_rank,
       LAG(salary)  OVER (ORDER BY salary DESC, emp_id) - salary     AS gap_to_next_higher
FROM employees
ORDER BY salary DESC, emp_id;

-- M4. Customers whose every order was delivered
SELECT c.customer_name
FROM customers c JOIN orders o ON o.customer_id = c.customer_id
GROUP BY c.customer_name
HAVING SUM(CASE WHEN o.status <> 'DELIVERED' THEN 1 ELSE 0 END) = 0;
-- → Bhavna, Deepa

-- M5. New signups and ordering customers per month
WITH months AS (
  SELECT DATE_TRUNC('month', signup_date)::date AS m FROM customers
  UNION
  SELECT DATE_TRUNC('month', order_date)::date FROM orders
),
signups AS (
  SELECT DATE_TRUNC('month', signup_date)::date AS m, COUNT(*) AS new_customers FROM customers GROUP BY 1
),
buyers AS (
  SELECT DATE_TRUNC('month', order_date)::date AS m, COUNT(DISTINCT customer_id) AS ordering_customers
  FROM orders WHERE status <> 'CANCELLED' GROUP BY 1
)
SELECT months.m AS month,
       COALESCE(s.new_customers, 0)      AS new_customers,
       COALESCE(b.ordering_customers, 0) AS ordering_customers
FROM months
LEFT JOIN signups s ON s.m = months.m
LEFT JOIN buyers  b ON b.m = months.m
ORDER BY month;

-- M6. Top customer per month by non-cancelled revenue
WITH m AS (
  SELECT DATE_TRUNC('month', order_date)::date AS month, customer_id, SUM(amount) AS revenue
  FROM orders WHERE status <> 'CANCELLED'
  GROUP BY 1, 2
),
r AS (
  SELECT *, RANK() OVER (PARTITION BY month ORDER BY revenue DESC) AS rk FROM m
)
SELECT month, customer_id, revenue FROM r WHERE rk = 1 ORDER BY month;
-- → Jan: 1 (60800) · Feb: 2 (19000) · Mar: 4 (60800)

-- M7. Products bought together
SELECT pa.product_name AS product_a, pb.product_name AS product_b, COUNT(*) AS orders_together
FROM order_items a
JOIN order_items b ON a.order_id = b.order_id AND a.product_id < b.product_id   -- < avoids duplicates and self-pairs
JOIN products pa ON pa.product_id = a.product_id
JOIN products pb ON pb.product_id = b.product_id
GROUP BY pa.product_name, pb.product_name
ORDER BY orders_together DESC, product_a;
-- → Laptop + Mouse 2, then Desk + Chair 1, Mouse + Desk 1

-- M8. Cancelled percentage per customer
SELECT customer_id,
       ROUND(100.0 * SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END) / COUNT(*), 1) AS cancelled_pct
FROM orders GROUP BY customer_id ORDER BY customer_id;
-- → customer 3: 50.0, the others 0.0

-- M9. Average tenure in days per department as of 2026-11-29
SELECT d.dept_name, ROUND(AVG(DATE '2026-11-29' - e.hire_date)) AS avg_tenure_days
FROM employees e JOIN departments d ON d.dept_id = e.dept_id
GROUP BY d.dept_name ORDER BY avg_tenure_days DESC;

-- M10. Gaps between logins, plus the maximum gap per user
WITH g AS (
  SELECT user_id, login_date,
         login_date - LAG(login_date) OVER (PARTITION BY user_id ORDER BY login_date) AS gap_days
  FROM logins
)
SELECT user_id, login_date, gap_days,
       MAX(gap_days) OVER (PARTITION BY user_id) AS max_gap
FROM g ORDER BY user_id, login_date;
-- max gap → user 1: 2, user 2: 2, user 3: 1

-- M11. The order where cumulative spend first reached 50,000
WITH r AS (
  SELECT customer_id, order_id, order_date,
         SUM(amount) OVER (PARTITION BY customer_id ORDER BY order_date
                           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running
  FROM orders WHERE status <> 'CANCELLED'
),
hit AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date) AS rn
  FROM r WHERE running >= 50000
)
SELECT customer_id, order_id, order_date, running FROM hit WHERE rn = 1;
-- → customer 1: order 1 (60800) · customer 4: order 6 (60800)

-- M12. Strictly increasing order amounts
WITH x AS (
  SELECT customer_id, amount,
         LAG(amount) OVER (PARTITION BY customer_id ORDER BY order_date) AS prev_amount
  FROM orders
)
SELECT customer_id
FROM x
GROUP BY customer_id
HAVING COUNT(*) >= 2
   AND SUM(CASE WHEN prev_amount IS NOT NULL AND amount <= prev_amount THEN 1 ELSE 0 END) = 0;
-- → 2, 3
```

## Hard

```sql
-- H1. Longest login streak per user (gaps & islands)
WITH d AS (SELECT DISTINCT user_id, login_date FROM logins),
g AS (
  SELECT user_id, login_date,
         login_date - CAST(ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY login_date) AS INT) AS grp
  FROM d
),
streaks AS (
  SELECT user_id, grp, COUNT(*) AS streak_days FROM g GROUP BY user_id, grp
)
SELECT user_id, MAX(streak_days) AS longest_streak FROM streaks GROUP BY user_id ORDER BY user_id;
-- → 1: 3 · 2: 1 · 3: 4

-- H2. SCD Type 2 history from the change log
WITH d AS (
  SELECT DISTINCT customer_id, city, updated_at FROM customer_updates      -- remove exact duplicates
),
v AS (
  SELECT customer_id, city,
         updated_at AS valid_from,
         LEAD(updated_at) OVER (PARTITION BY customer_id ORDER BY updated_at) AS valid_to
  FROM d
)
SELECT customer_id, city, valid_from, valid_to, (valid_to IS NULL) AS is_current
FROM v ORDER BY customer_id, valid_from;
-- customer 3 → Chennai (closed), Madurai (closed), Coimbatore (current)
-- In a real warehouse, valid_to is often set to '9999-12-31' for the current row: COALESCE(valid_to, TIMESTAMP '9999-12-31')

-- H3. Median salary per department
SELECT dept_id, PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY salary) AS median_salary
FROM employees WHERE dept_id IS NOT NULL
GROUP BY dept_id ORDER BY dept_id;
-- → 1: 120000 · 2: 75000 · 3: 65000

-- H4. Team size (direct + indirect reports)
WITH RECURSIVE chain AS (
  SELECT emp_id AS manager_id, emp_id AS member_id FROM employees      -- everyone is in their own chain
  UNION ALL
  SELECT c.manager_id, e.emp_id
  FROM chain c JOIN employees e ON e.manager_id = c.member_id
)
SELECT m.emp_name, COUNT(*) - 1 AS team_size                          -- minus themselves
FROM chain c JOIN employees m ON m.emp_id = c.manager_id
GROUP BY m.emp_name
ORDER BY team_size DESC, m.emp_name;
-- → Asha 8, Priya 3, Arjun 1, Ravi 1, the others 0

-- H5. Compare customers with the latest update
WITH latest AS (
  SELECT customer_id, city FROM (
    SELECT customer_id, city,
           ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY updated_at DESC) AS rn
    FROM customer_updates) x
  WHERE rn = 1
)
SELECT COALESCE(c.customer_id, l.customer_id) AS customer_id,
       c.city AS current_city, l.city AS latest_city,
       CASE WHEN l.customer_id IS NULL THEN 'no update'
            WHEN c.customer_id IS NULL THEN 'missing in customers'
            WHEN c.city IS DISTINCT FROM l.city THEN 'changed'
            ELSE 'unchanged' END AS status
FROM customers c
FULL OUTER JOIN latest l ON l.customer_id = c.customer_id
ORDER BY 1;
-- → 1 changed · 2 unchanged · 3 changed · 4 no update · 5 no update

-- H6. Daily active users for 1–7 March, with a 3-day moving average
WITH days AS (
  SELECT d::date AS day FROM GENERATE_SERIES(DATE '2026-03-01', DATE '2026-03-07', INTERVAL '1 day') AS d
),
dau AS (
  SELECT days.day, COUNT(DISTINCT l.user_id) AS active_users
  FROM days LEFT JOIN logins l ON l.login_date = days.day
  GROUP BY days.day
)
SELECT day, active_users,
       ROUND(AVG(active_users) OVER (ORDER BY day ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS moving_avg_3d
FROM dau ORDER BY day;
-- active users → 2, 2, 3, 1, 2, 1, 0

-- H7. Above the department average AND the company average
WITH s AS (
  SELECT emp_name, dept_id, salary,
         AVG(salary) OVER (PARTITION BY dept_id) AS dept_avg,
         AVG(salary) OVER ()                     AS company_avg
  FROM employees
)
SELECT emp_name, dept_id, salary FROM s
WHERE salary > dept_avg AND salary > company_avg;
-- → Asha, Priya

-- H8. Idempotent change-feed MERGE with deletes
MERGE INTO products AS t
USING (VALUES (2, 'Mouse',   'Electronics', 900,   'U'),
              (4, NULL,      NULL,          NULL,  'D'),
              (5, 'Monitor', 'Electronics', 15000, 'I')) AS s(product_id, product_name, category, price, op)
ON t.product_id = s.product_id
WHEN MATCHED AND s.op = 'D' THEN DELETE
WHEN MATCHED THEN UPDATE SET product_name = s.product_name, category = s.category, price = s.price
WHEN NOT MATCHED AND s.op <> 'D' THEN
  INSERT (product_id, product_name, category, price) VALUES (s.product_id, s.product_name, s.category, s.price);
-- Rerunning it gives the same final table (idempotent): Mouse stays 900, Chair stays deleted, Monitor isn't duplicated.
```

## NoSQL

**N1: MongoDB: the department with the highest payroll**
```js
db.employees.aggregate([
  { $match: { dept_id: { $ne: null } } },
  { $group: { _id: "$dept_id", payroll: { $sum: "$salary" } } },
  { $sort: { payroll: -1 } },
  { $limit: 1 },
  { $lookup: { from: "departments", localField: "_id", foreignField: "_id", as: "dept" } },
  { $project: { _id: 0, dept_name: { $first: "$dept.dept_name" }, payroll: 1 } }
]);
// → { payroll: 480000, dept_name: "Engineering" }
```

**N2: Cassandra: the 10 most recent logins of a user**
```sql
CREATE TABLE logins_recent_by_user (
  user_id   int,
  login_ts  timestamp,
  device    text,
  PRIMARY KEY ((user_id), login_ts)
) WITH CLUSTERING ORDER BY (login_ts DESC)
  AND default_time_to_live = 7776000;          -- keep 90 days, then auto-expire

INSERT INTO logins_recent_by_user (user_id, login_ts, device) VALUES (1, '2026-03-06 09:15:00', 'android');

SELECT login_ts, device FROM logins_recent_by_user WHERE user_id = 1 LIMIT 10;
-- One partition read; rows are already stored newest-first, so no sorting at query time.
-- For very active users, bucket the partition: PRIMARY KEY ((user_id, login_month), login_ts)
```

**N3: Redis: live revenue leaderboard**
```bash
ZINCRBY leaderboard:revenue 60800 customer:1   # order 1
ZINCRBY leaderboard:revenue 800   customer:2   # order 2
ZINCRBY leaderboard:revenue 12000 customer:1   # order 3
#        order 4 is CANCELLED → skip it (or ZINCRBY with -7000 if it was added earlier)
ZINCRBY leaderboard:revenue 19000 customer:2   # order 5
ZINCRBY leaderboard:revenue 60800 customer:4   # order 6
ZINCRBY leaderboard:revenue 7000  customer:1   # order 7
ZINCRBY leaderboard:revenue 12800 customer:3   # order 8
ZRANGE leaderboard:revenue 0 2 REV WITHSCORES
# → customer:1 79800, customer:4 60800, customer:2 19800
```

**N4: DynamoDB key design**
| Access pattern | Key design |
|---|---|
| (a) Orders of a customer by date | **Table:** PK = `customer_id`, SK = `order_date#order_id` → `Query PK = 1 AND begins_with(SK, '2026-02')` |
| (b) Orders by status by date | **GSI:** PK = `status`, SK = `order_date#order_id` → `Query status = 'SHIPPED'` |

⚠️ A status-based GSI partition key has very few distinct values (a hot partition when one status dominates). For high volume, shard it: GSI PK = `status#<0-9>` (a random suffix), then query all 10 shards and merge the results, or use `status#yyyy-mm`.

**N5: Neo4j: customers who share a restaurant with customer 1**

Graph model: `(:Customer)-[:ORDERED_FROM]->(:Restaurant)`. One hop out from customer 1 to a restaurant, one hop back in to the other customers.
```cypher
MATCH (me:Customer {customer_id: 1})-[:ORDERED_FROM]->(r:Restaurant)<-[:ORDERED_FROM]-(other:Customer)
WHERE other <> me
RETURN DISTINCT other.customer_id, r.restaurant_name
ORDER BY r.restaurant_name;
```
The same question in SQL (each hop in the graph is one more join of `orders` to itself):
```sql
SELECT DISTINCT o2.customer_id, r.restaurant_name
FROM orders o1
JOIN orders o2
  ON  o2.restaurant_id = o1.restaurant_id
  AND o2.customer_id  <> o1.customer_id
JOIN restaurants r ON r.restaurant_id = o1.restaurant_id
WHERE o1.customer_id = 1
ORDER BY r.restaurant_name;
-- 2 rows: customer 4 via Punjab Dhaba, customer 4 via Udupi Upahar
```
A third hop ("restaurants those customers tried that I have not") is one more line in Cypher but two more joins in SQL. For "any number of hops" SQL needs a recursive CTE (lesson 09); a graph database follows the links directly.

**N6: Vector search: closest cheap breakfast dishes**

Real embeddings have hundreds of numbers. To see the idea, give each dish 3 hand-made numbers: how *spicy/rich*, how *South Indian breakfast*, how *sweet*. The search text "crispy South Indian breakfast" becomes the query vector `[0.1, 0.95, 0.05]`.

Qdrant (REST, collection `dishes`, price stored in the payload):
```http
POST /collections/dishes/points/query
{
  "query":  [0.1, 0.95, 0.05],
  "filter": { "must": [ { "key": "price", "range": { "lte": 100 } } ] },
  "limit":  3,
  "with_payload": true
}
```
pgvector (column `embedding vector(3)` on `menu_items`):
```sql
SELECT item_name, price, 1 - (embedding <=> '[0.1,0.95,0.05]') AS cosine_similarity
FROM menu_items
WHERE price <= 100
ORDER BY embedding <=> '[0.1,0.95,0.05]'   -- <=> is cosine distance; smallest first
LIMIT 3;
```
Plain SQL, scoring every row with a dot product (what the vector database avoids doing):
```sql
WITH emb(item_id, spicy_rich, south_breakfast, sweet) AS (
  VALUES (4,0.1,0.9,0.0), (14,0.2,0.9,0.1), (3,0.0,0.1,0.9), (8,0.8,0.0,0.1),
         (7,0.9,0.0,0.1), (13,0.1,0.8,0.1), (5,0.0,0.85,0.0)
)
SELECT m.item_name, m.price,
       ROUND(e.spicy_rich*0.1 + e.south_breakfast*0.95 + e.sweet*0.05, 3) AS score
FROM emb e
JOIN menu_items m ON m.item_id = e.item_id
WHERE m.price <= 100
ORDER BY score DESC
LIMIT 3;
-- Masala Dosa ₹90 (0.865), Idli Vada ₹70 (0.807), Pongal ₹80 (0.775)
-- Ghee Roast Dosa scores highest of all (0.880) but costs ₹120, so the filter drops it.
```
The plain-SQL version reads every row. Qdrant and pgvector (with an HNSW index) jump to the nearest neighbours instead, which is what makes search over millions of vectors fast. The `price <= 100` part is a *payload filter* in Qdrant and an ordinary `WHERE` in pgvector. The same three dishes come back from Qdrant and pgvector, but in a different order: cosine ignores a vector's length, so Pongal (0.997) edges past Idli Vada (0.993). A dot product rewards longer vectors too. Pick the measure your embedding model was trained for (most text models: cosine).

---

**Next:** [18: SQL & Database Interview Questions (with answers)](18-interview-questions.md)

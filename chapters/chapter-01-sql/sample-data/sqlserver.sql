-- =====================================================================
-- Chapter 1 practice data: Microsoft SQL Server 2016+ / Azure SQL (T-SQL)
-- How to run: sqlcmd -S localhost -U sa -i sqlserver.sql   (or run it in SSMS / Azure Data Studio)
-- Safe to rerun: it drops/replaces the tables and reloads identical data.
-- =====================================================================

-- Note: in SQL Server, TIMESTAMP means a row-version number, NOT a date-time.
-- That's why updated_at uses DATETIME2.
DROP VIEW IF EXISTS v_dept_summary;
DROP TABLE IF EXISTS logins, customer_updates, order_items, orders, products, customers, employees, departments;
GO

CREATE TABLE departments (
  dept_id        INT PRIMARY KEY,
  dept_name      VARCHAR(50),
  location       VARCHAR(50)
);

CREATE TABLE employees (
  emp_id         INT PRIMARY KEY,
  emp_name       VARCHAR(50),
  dept_id        INT,
  manager_id     INT,
  salary         INT,
  hire_date      DATE,
  email          VARCHAR(100)
);

CREATE TABLE customers (
  customer_id    INT PRIMARY KEY,
  customer_name  VARCHAR(50),
  city           VARCHAR(50),
  signup_date    DATE
);

CREATE TABLE products (
  product_id     INT PRIMARY KEY,
  product_name   VARCHAR(50),
  category       VARCHAR(50),
  price          INT
);

CREATE TABLE orders (
  order_id       INT PRIMARY KEY,
  customer_id    INT,
  order_date     DATE,
  amount         INT,
  status         VARCHAR(20)
);

CREATE TABLE order_items (
  order_id       INT,
  product_id     INT,
  quantity       INT
);

CREATE TABLE customer_updates (
  customer_id    INT,
  city           VARCHAR(50),
  updated_at     DATETIME2
);

CREATE TABLE logins (
  user_id        INT,
  login_date     DATE
);

INSERT INTO departments VALUES
  (1, 'Engineering', 'Bangalore'),
  (2, 'Sales', 'Mumbai'),
  (3, 'HR', 'Chennai'),
  (4, 'Marketing', 'Delhi');

INSERT INTO employees VALUES
  (101, 'Asha', 1, NULL, 150000, '2018-03-15', 'asha@co.com'),
  (102, 'Ravi', 1, 101, 120000, '2019-07-01', 'ravi@co.com'),
  (103, 'Meena', 1, 101, 120000, '2020-01-10', NULL),
  (104, 'Karthik', 1, 102, 90000, '2021-06-20', 'karthik@co.com'),
  (105, 'Priya', 2, 101, 110000, '2019-11-05', 'priya@co.com'),
  (106, 'Arjun', 2, 105, 70000, '2022-02-14', 'arjun@co.com'),
  (107, 'Divya', 2, 105, 75000, '2021-09-30', NULL),
  (108, 'Suresh', 3, 101, 65000, '2020-05-18', 'suresh@co.com'),
  (109, 'Lakshmi', NULL, 106, 80000, '2023-01-09', 'lakshmi@co.com');

INSERT INTO customers VALUES
  (1, 'Anil', 'Bangalore', '2025-11-01'),
  (2, 'Bhavna', 'Mumbai', '2025-12-15'),
  (3, 'Chetan', 'Chennai', '2026-01-07'),
  (4, 'Deepa', 'Hyderabad', '2026-02-01'),
  (5, 'Farhan', 'Pune', '2026-02-20');

INSERT INTO products VALUES
  (1, 'Laptop', 'Electronics', 60000),
  (2, 'Mouse', 'Electronics', 800),
  (3, 'Desk', 'Furniture', 12000),
  (4, 'Chair', 'Furniture', 7000);

INSERT INTO orders VALUES
  (1, 1, '2026-01-05', 60800, 'DELIVERED'),
  (2, 2, '2026-01-12', 800, 'DELIVERED'),
  (3, 1, '2026-02-03', 12000, 'DELIVERED'),
  (4, 3, '2026-02-15', 7000, 'CANCELLED'),
  (5, 2, '2026-02-20', 19000, 'DELIVERED'),
  (6, 4, '2026-03-01', 60800, 'DELIVERED'),
  (7, 1, '2026-03-10', 7000, 'SHIPPED'),
  (8, 3, '2026-03-22', 12800, 'DELIVERED');

INSERT INTO order_items VALUES
  (1, 1, 1),
  (1, 2, 1),
  (2, 2, 1),
  (3, 3, 1),
  (4, 4, 1),
  (5, 3, 1),
  (5, 4, 1),
  (6, 1, 1),
  (6, 2, 1),
  (7, 4, 1),
  (8, 3, 1),
  (8, 2, 1);

INSERT INTO customer_updates VALUES
  (1, 'Bangalore', '2026-01-01 10:00:00'),
  (1, 'Mysore', '2026-02-10 09:30:00'),
  (2, 'Mumbai', '2026-01-05 12:00:00'),
  (2, 'Mumbai', '2026-01-05 12:00:00'),
  (3, 'Chennai', '2026-01-07 08:00:00'),
  (3, 'Madurai', '2026-02-01 11:15:00'),
  (3, 'Coimbatore', '2026-03-01 18:45:00');

INSERT INTO logins VALUES
  (1, '2026-03-01'),
  (1, '2026-03-02'),
  (1, '2026-03-03'),
  (1, '2026-03-05'),
  (1, '2026-03-06'),
  (2, '2026-03-01'),
  (2, '2026-03-03'),
  (3, '2026-03-02'),
  (3, '2026-03-03'),
  (3, '2026-03-04'),
  (3, '2026-03-05');


-- Quick check: should return 9
SELECT COUNT(*) AS employee_count FROM employees;

-- =====================================================================
-- Chapter 1 practice data: Google BigQuery (GoogleSQL)
-- How to run: Paste into the BigQuery console editor, or: bq query --use_legacy_sql=false < bigquery.sql
-- Safe to rerun: it drops/replaces the tables and reloads identical data.
-- =====================================================================

-- Every table lives inside a dataset (schema). This creates a dataset called `practice`.
CREATE SCHEMA IF NOT EXISTS practice;

CREATE OR REPLACE TABLE practice.departments (
  dept_id        INT64,
  dept_name      STRING,
  location       STRING
);

CREATE OR REPLACE TABLE practice.employees (
  emp_id         INT64,
  emp_name       STRING,
  dept_id        INT64,
  manager_id     INT64,
  salary         INT64,
  hire_date      DATE,
  email          STRING
);

CREATE OR REPLACE TABLE practice.customers (
  customer_id    INT64,
  customer_name  STRING,
  city           STRING,
  signup_date    DATE
);

CREATE OR REPLACE TABLE practice.products (
  product_id     INT64,
  product_name   STRING,
  category       STRING,
  price          INT64
);

CREATE OR REPLACE TABLE practice.orders (
  order_id       INT64,
  customer_id    INT64,
  order_date     DATE,
  amount         INT64,
  status         STRING
);

CREATE OR REPLACE TABLE practice.order_items (
  order_id       INT64,
  product_id     INT64,
  quantity       INT64
);

CREATE OR REPLACE TABLE practice.customer_updates (
  customer_id    INT64,
  city           STRING,
  updated_at     DATETIME
);

CREATE OR REPLACE TABLE practice.logins (
  user_id        INT64,
  login_date     DATE
);

INSERT INTO practice.departments VALUES
  (1, 'Engineering', 'Bangalore'),
  (2, 'Sales', 'Mumbai'),
  (3, 'HR', 'Chennai'),
  (4, 'Marketing', 'Delhi');

INSERT INTO practice.employees VALUES
  (101, 'Asha', 1, NULL, 150000, DATE '2018-03-15', 'asha@co.com'),
  (102, 'Ravi', 1, 101, 120000, DATE '2019-07-01', 'ravi@co.com'),
  (103, 'Meena', 1, 101, 120000, DATE '2020-01-10', NULL),
  (104, 'Karthik', 1, 102, 90000, DATE '2021-06-20', 'karthik@co.com'),
  (105, 'Priya', 2, 101, 110000, DATE '2019-11-05', 'priya@co.com'),
  (106, 'Arjun', 2, 105, 70000, DATE '2022-02-14', 'arjun@co.com'),
  (107, 'Divya', 2, 105, 75000, DATE '2021-09-30', NULL),
  (108, 'Suresh', 3, 101, 65000, DATE '2020-05-18', 'suresh@co.com'),
  (109, 'Lakshmi', NULL, 106, 80000, DATE '2023-01-09', 'lakshmi@co.com');

INSERT INTO practice.customers VALUES
  (1, 'Anil', 'Bangalore', DATE '2025-11-01'),
  (2, 'Bhavna', 'Mumbai', DATE '2025-12-15'),
  (3, 'Chetan', 'Chennai', DATE '2026-01-07'),
  (4, 'Deepa', 'Hyderabad', DATE '2026-02-01'),
  (5, 'Farhan', 'Pune', DATE '2026-02-20');

INSERT INTO practice.products VALUES
  (1, 'Laptop', 'Electronics', 60000),
  (2, 'Mouse', 'Electronics', 800),
  (3, 'Desk', 'Furniture', 12000),
  (4, 'Chair', 'Furniture', 7000);

INSERT INTO practice.orders VALUES
  (1, 1, DATE '2026-01-05', 60800, 'DELIVERED'),
  (2, 2, DATE '2026-01-12', 800, 'DELIVERED'),
  (3, 1, DATE '2026-02-03', 12000, 'DELIVERED'),
  (4, 3, DATE '2026-02-15', 7000, 'CANCELLED'),
  (5, 2, DATE '2026-02-20', 19000, 'DELIVERED'),
  (6, 4, DATE '2026-03-01', 60800, 'DELIVERED'),
  (7, 1, DATE '2026-03-10', 7000, 'SHIPPED'),
  (8, 3, DATE '2026-03-22', 12800, 'DELIVERED');

INSERT INTO practice.order_items VALUES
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

INSERT INTO practice.customer_updates VALUES
  (1, 'Bangalore', DATETIME '2026-01-01 10:00:00'),
  (1, 'Mysore', DATETIME '2026-02-10 09:30:00'),
  (2, 'Mumbai', DATETIME '2026-01-05 12:00:00'),
  (2, 'Mumbai', DATETIME '2026-01-05 12:00:00'),
  (3, 'Chennai', DATETIME '2026-01-07 08:00:00'),
  (3, 'Madurai', DATETIME '2026-02-01 11:15:00'),
  (3, 'Coimbatore', DATETIME '2026-03-01 18:45:00');

INSERT INTO practice.logins VALUES
  (1, DATE '2026-03-01'),
  (1, DATE '2026-03-02'),
  (1, DATE '2026-03-03'),
  (1, DATE '2026-03-05'),
  (1, DATE '2026-03-06'),
  (2, DATE '2026-03-01'),
  (2, DATE '2026-03-03'),
  (3, DATE '2026-03-02'),
  (3, DATE '2026-03-03'),
  (3, DATE '2026-03-04'),
  (3, DATE '2026-03-05');


-- Quick check: should return 9
SELECT COUNT(*) AS employee_count FROM practice.employees;

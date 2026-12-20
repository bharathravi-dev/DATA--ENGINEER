-- =====================================================================
-- Chapter 1 practice data: Apache Cassandra (CQL)
-- How to run:  cqlsh -f cassandra.cql      (or paste into cqlsh / Astra DB CQL console)
-- Safe to rerun: tables are dropped and recreated.
--
-- IMPORTANT: Cassandra is NOT relational. There are no JOINs, and you can only
-- filter efficiently on the PRIMARY KEY. So we design ONE TABLE PER QUERY and
-- copy (denormalize) the same data into several tables.
-- See ../database-commands/nosql/cassandra/01-commands.md for the full explanation.
-- =====================================================================

-- A keyspace is like a database/schema. SimpleStrategy + RF 1 is for a single-node laptop setup only.
CREATE KEYSPACE IF NOT EXISTS practice
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

USE practice;

DROP TABLE IF EXISTS employees_by_dept;
DROP TABLE IF EXISTS orders_by_customer;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS logins_by_user;
DROP TABLE IF EXISTS product_views;

-- Query 1: "List employees of a department, highest salary first"
--   Partition key  = dept_id   (all rows of one dept live together on the same node)
--   Clustering key = salary DESC, emp_id   (rows inside the partition are stored sorted)
-- Cassandra can't store a NULL partition key, so Lakshmi (no department) goes into dept 0 = 'Unassigned'.
CREATE TABLE employees_by_dept (
  dept_id     int,
  dept_name   text,
  salary      int,
  emp_id      int,
  emp_name    text,
  manager_id  int,
  hire_date   date,
  email       text,
  PRIMARY KEY ((dept_id), salary, emp_id)
) WITH CLUSTERING ORDER BY (salary DESC, emp_id ASC);

-- Query 2: "Show a customer's orders, newest first"
CREATE TABLE orders_by_customer (
  customer_id  int,
  order_date   date,
  order_id     int,
  amount       int,
  status       text,
  products     list<text>,                 -- collection type: the items are stored inside the row
  PRIMARY KEY ((customer_id), order_date, order_id)
) WITH CLUSTERING ORDER BY (order_date DESC, order_id ASC);

-- Query 3: "Get a customer's profile by id" (simple key-value lookup)
CREATE TABLE customers (
  customer_id    int PRIMARY KEY,
  customer_name  text,
  city           text,
  signup_date    date,
  tags           set<text>
);

-- Query 4: "Get a user's login days in date order"
CREATE TABLE logins_by_user (
  user_id     int,
  login_date  date,
  PRIMARY KEY ((user_id), login_date)
);

-- Counter table: a special column type that can only be incremented or decremented
CREATE TABLE product_views (
  product_name  text PRIMARY KEY,
  views         counter
);

-- ---------- Data ----------
INSERT INTO employees_by_dept (dept_id, dept_name, salary, emp_id, emp_name, manager_id, hire_date, email) VALUES (1, 'Engineering', 150000, 101, 'Asha', null, '2018-03-15', 'asha@co.com');
INSERT INTO employees_by_dept (dept_id, dept_name, salary, emp_id, emp_name, manager_id, hire_date, email) VALUES (1, 'Engineering', 120000, 102, 'Ravi', 101, '2019-07-01', 'ravi@co.com');
INSERT INTO employees_by_dept (dept_id, dept_name, salary, emp_id, emp_name, manager_id, hire_date, email) VALUES (1, 'Engineering', 120000, 103, 'Meena', 101, '2020-01-10', null);
INSERT INTO employees_by_dept (dept_id, dept_name, salary, emp_id, emp_name, manager_id, hire_date, email) VALUES (1, 'Engineering', 90000, 104, 'Karthik', 102, '2021-06-20', 'karthik@co.com');
INSERT INTO employees_by_dept (dept_id, dept_name, salary, emp_id, emp_name, manager_id, hire_date, email) VALUES (2, 'Sales', 110000, 105, 'Priya', 101, '2019-11-05', 'priya@co.com');
INSERT INTO employees_by_dept (dept_id, dept_name, salary, emp_id, emp_name, manager_id, hire_date, email) VALUES (2, 'Sales', 70000, 106, 'Arjun', 105, '2022-02-14', 'arjun@co.com');
INSERT INTO employees_by_dept (dept_id, dept_name, salary, emp_id, emp_name, manager_id, hire_date, email) VALUES (2, 'Sales', 75000, 107, 'Divya', 105, '2021-09-30', null);
INSERT INTO employees_by_dept (dept_id, dept_name, salary, emp_id, emp_name, manager_id, hire_date, email) VALUES (3, 'HR', 65000, 108, 'Suresh', 101, '2020-05-18', 'suresh@co.com');
INSERT INTO employees_by_dept (dept_id, dept_name, salary, emp_id, emp_name, manager_id, hire_date, email) VALUES (0, 'Unassigned', 80000, 109, 'Lakshmi', 106, '2023-01-09', 'lakshmi@co.com');

INSERT INTO orders_by_customer (customer_id, order_date, order_id, amount, status, products) VALUES (1, '2026-01-05', 1, 60800, 'DELIVERED', ['Laptop', 'Mouse']);
INSERT INTO orders_by_customer (customer_id, order_date, order_id, amount, status, products) VALUES (2, '2026-01-12', 2, 800, 'DELIVERED', ['Mouse']);
INSERT INTO orders_by_customer (customer_id, order_date, order_id, amount, status, products) VALUES (1, '2026-02-03', 3, 12000, 'DELIVERED', ['Desk']);
INSERT INTO orders_by_customer (customer_id, order_date, order_id, amount, status, products) VALUES (3, '2026-02-15', 4, 7000, 'CANCELLED', ['Chair']);
INSERT INTO orders_by_customer (customer_id, order_date, order_id, amount, status, products) VALUES (2, '2026-02-20', 5, 19000, 'DELIVERED', ['Desk', 'Chair']);
INSERT INTO orders_by_customer (customer_id, order_date, order_id, amount, status, products) VALUES (4, '2026-03-01', 6, 60800, 'DELIVERED', ['Laptop', 'Mouse']);
INSERT INTO orders_by_customer (customer_id, order_date, order_id, amount, status, products) VALUES (1, '2026-03-10', 7, 7000, 'SHIPPED', ['Chair']);
INSERT INTO orders_by_customer (customer_id, order_date, order_id, amount, status, products) VALUES (3, '2026-03-22', 8, 12800, 'DELIVERED', ['Desk', 'Mouse']);

INSERT INTO customers (customer_id, customer_name, city, signup_date, tags) VALUES (1, 'Anil', 'Bangalore', '2025-11-01', {'premium'});
INSERT INTO customers (customer_id, customer_name, city, signup_date, tags) VALUES (2, 'Bhavna', 'Mumbai', '2025-12-15', {'premium', 'early-adopter'});
INSERT INTO customers (customer_id, customer_name, city, signup_date, tags) VALUES (3, 'Chetan', 'Chennai', '2026-01-07', {});
INSERT INTO customers (customer_id, customer_name, city, signup_date, tags) VALUES (4, 'Deepa', 'Hyderabad', '2026-02-01', {'new'});
INSERT INTO customers (customer_id, customer_name, city, signup_date, tags) VALUES (5, 'Farhan', 'Pune', '2026-02-20', {'new'});

INSERT INTO logins_by_user (user_id, login_date) VALUES (1, '2026-03-01');
INSERT INTO logins_by_user (user_id, login_date) VALUES (1, '2026-03-02');
INSERT INTO logins_by_user (user_id, login_date) VALUES (1, '2026-03-03');
INSERT INTO logins_by_user (user_id, login_date) VALUES (1, '2026-03-05');
INSERT INTO logins_by_user (user_id, login_date) VALUES (1, '2026-03-06');
INSERT INTO logins_by_user (user_id, login_date) VALUES (2, '2026-03-01');
INSERT INTO logins_by_user (user_id, login_date) VALUES (2, '2026-03-03');
INSERT INTO logins_by_user (user_id, login_date) VALUES (3, '2026-03-02');
INSERT INTO logins_by_user (user_id, login_date) VALUES (3, '2026-03-03');
INSERT INTO logins_by_user (user_id, login_date) VALUES (3, '2026-03-04');
INSERT INTO logins_by_user (user_id, login_date) VALUES (3, '2026-03-05');

UPDATE product_views SET views = views + 120 WHERE product_name = 'Laptop';
UPDATE product_views SET views = views + 340 WHERE product_name = 'Mouse';
UPDATE product_views SET views = views + 75  WHERE product_name = 'Desk';
UPDATE product_views SET views = views + 50  WHERE product_name = 'Chair';

-- Quick check: Engineering employees, highest salary first
SELECT emp_name, salary FROM employees_by_dept WHERE dept_id = 1;

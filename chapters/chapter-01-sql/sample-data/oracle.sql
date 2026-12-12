-- =====================================================================
-- Chapter 1 practice data: Oracle Database 12c+ (Oracle 23ai also supports DROP TABLE IF EXISTS and multi-row INSERT)
-- How to run: sqlplus user/password@db @oracle.sql   (or run it in SQL Developer / Oracle Live SQL)
-- Safe to rerun: it drops/replaces the tables and reloads identical data.
-- =====================================================================

-- Oracle (before 23ai) has no DROP TABLE IF EXISTS, so this PL/SQL block drops only tables that exist.
BEGIN
  FOR t IN (SELECT table_name FROM user_tables
            WHERE table_name IN ('LOGINS', 'CUSTOMER_UPDATES', 'ORDER_ITEMS', 'ORDERS', 'PRODUCTS', 'CUSTOMERS', 'EMPLOYEES', 'DEPARTMENTS'))
  LOOP
    EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
  END LOOP;
END;
/

CREATE TABLE departments (
  dept_id        NUMBER(10) PRIMARY KEY,
  dept_name      VARCHAR2(50),
  location       VARCHAR2(50)
);

CREATE TABLE employees (
  emp_id         NUMBER(10) PRIMARY KEY,
  emp_name       VARCHAR2(50),
  dept_id        NUMBER(10),
  manager_id     NUMBER(10),
  salary         NUMBER(10),
  hire_date      DATE,
  email          VARCHAR2(100)
);

CREATE TABLE customers (
  customer_id    NUMBER(10) PRIMARY KEY,
  customer_name  VARCHAR2(50),
  city           VARCHAR2(50),
  signup_date    DATE
);

CREATE TABLE products (
  product_id     NUMBER(10) PRIMARY KEY,
  product_name   VARCHAR2(50),
  category       VARCHAR2(50),
  price          NUMBER(10)
);

CREATE TABLE orders (
  order_id       NUMBER(10) PRIMARY KEY,
  customer_id    NUMBER(10),
  order_date     DATE,
  amount         NUMBER(10),
  status         VARCHAR2(20)
);

CREATE TABLE order_items (
  order_id       NUMBER(10),
  product_id     NUMBER(10),
  quantity       NUMBER(10)
);

CREATE TABLE customer_updates (
  customer_id    NUMBER(10),
  city           VARCHAR2(50),
  updated_at     TIMESTAMP
);

CREATE TABLE logins (
  user_id        NUMBER(10),
  login_date     DATE
);

INSERT INTO departments VALUES (1, 'Engineering', 'Bangalore');
INSERT INTO departments VALUES (2, 'Sales', 'Mumbai');
INSERT INTO departments VALUES (3, 'HR', 'Chennai');
INSERT INTO departments VALUES (4, 'Marketing', 'Delhi');

INSERT INTO employees VALUES (101, 'Asha', 1, NULL, 150000, DATE '2018-03-15', 'asha@co.com');
INSERT INTO employees VALUES (102, 'Ravi', 1, 101, 120000, DATE '2019-07-01', 'ravi@co.com');
INSERT INTO employees VALUES (103, 'Meena', 1, 101, 120000, DATE '2020-01-10', NULL);
INSERT INTO employees VALUES (104, 'Karthik', 1, 102, 90000, DATE '2021-06-20', 'karthik@co.com');
INSERT INTO employees VALUES (105, 'Priya', 2, 101, 110000, DATE '2019-11-05', 'priya@co.com');
INSERT INTO employees VALUES (106, 'Arjun', 2, 105, 70000, DATE '2022-02-14', 'arjun@co.com');
INSERT INTO employees VALUES (107, 'Divya', 2, 105, 75000, DATE '2021-09-30', NULL);
INSERT INTO employees VALUES (108, 'Suresh', 3, 101, 65000, DATE '2020-05-18', 'suresh@co.com');
INSERT INTO employees VALUES (109, 'Lakshmi', NULL, 106, 80000, DATE '2023-01-09', 'lakshmi@co.com');

INSERT INTO customers VALUES (1, 'Anil', 'Bangalore', DATE '2025-11-01');
INSERT INTO customers VALUES (2, 'Bhavna', 'Mumbai', DATE '2025-12-15');
INSERT INTO customers VALUES (3, 'Chetan', 'Chennai', DATE '2026-01-07');
INSERT INTO customers VALUES (4, 'Deepa', 'Hyderabad', DATE '2026-02-01');
INSERT INTO customers VALUES (5, 'Farhan', 'Pune', DATE '2026-02-20');

INSERT INTO products VALUES (1, 'Laptop', 'Electronics', 60000);
INSERT INTO products VALUES (2, 'Mouse', 'Electronics', 800);
INSERT INTO products VALUES (3, 'Desk', 'Furniture', 12000);
INSERT INTO products VALUES (4, 'Chair', 'Furniture', 7000);

INSERT INTO orders VALUES (1, 1, DATE '2026-01-05', 60800, 'DELIVERED');
INSERT INTO orders VALUES (2, 2, DATE '2026-01-12', 800, 'DELIVERED');
INSERT INTO orders VALUES (3, 1, DATE '2026-02-03', 12000, 'DELIVERED');
INSERT INTO orders VALUES (4, 3, DATE '2026-02-15', 7000, 'CANCELLED');
INSERT INTO orders VALUES (5, 2, DATE '2026-02-20', 19000, 'DELIVERED');
INSERT INTO orders VALUES (6, 4, DATE '2026-03-01', 60800, 'DELIVERED');
INSERT INTO orders VALUES (7, 1, DATE '2026-03-10', 7000, 'SHIPPED');
INSERT INTO orders VALUES (8, 3, DATE '2026-03-22', 12800, 'DELIVERED');

INSERT INTO order_items VALUES (1, 1, 1);
INSERT INTO order_items VALUES (1, 2, 1);
INSERT INTO order_items VALUES (2, 2, 1);
INSERT INTO order_items VALUES (3, 3, 1);
INSERT INTO order_items VALUES (4, 4, 1);
INSERT INTO order_items VALUES (5, 3, 1);
INSERT INTO order_items VALUES (5, 4, 1);
INSERT INTO order_items VALUES (6, 1, 1);
INSERT INTO order_items VALUES (6, 2, 1);
INSERT INTO order_items VALUES (7, 4, 1);
INSERT INTO order_items VALUES (8, 3, 1);
INSERT INTO order_items VALUES (8, 2, 1);

INSERT INTO customer_updates VALUES (1, 'Bangalore', TIMESTAMP '2026-01-01 10:00:00');
INSERT INTO customer_updates VALUES (1, 'Mysore', TIMESTAMP '2026-02-10 09:30:00');
INSERT INTO customer_updates VALUES (2, 'Mumbai', TIMESTAMP '2026-01-05 12:00:00');
INSERT INTO customer_updates VALUES (2, 'Mumbai', TIMESTAMP '2026-01-05 12:00:00');
INSERT INTO customer_updates VALUES (3, 'Chennai', TIMESTAMP '2026-01-07 08:00:00');
INSERT INTO customer_updates VALUES (3, 'Madurai', TIMESTAMP '2026-02-01 11:15:00');
INSERT INTO customer_updates VALUES (3, 'Coimbatore', TIMESTAMP '2026-03-01 18:45:00');

INSERT INTO logins VALUES (1, DATE '2026-03-01');
INSERT INTO logins VALUES (1, DATE '2026-03-02');
INSERT INTO logins VALUES (1, DATE '2026-03-03');
INSERT INTO logins VALUES (1, DATE '2026-03-05');
INSERT INTO logins VALUES (1, DATE '2026-03-06');
INSERT INTO logins VALUES (2, DATE '2026-03-01');
INSERT INTO logins VALUES (2, DATE '2026-03-03');
INSERT INTO logins VALUES (3, DATE '2026-03-02');
INSERT INTO logins VALUES (3, DATE '2026-03-03');
INSERT INTO logins VALUES (3, DATE '2026-03-04');
INSERT INTO logins VALUES (3, DATE '2026-03-05');


COMMIT;

-- Quick check: should return 9
SELECT COUNT(*) AS employee_count FROM employees;

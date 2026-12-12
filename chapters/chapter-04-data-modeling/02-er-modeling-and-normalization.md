# 02: ER Modeling & Normalization

> Entity-relationship (ER) modeling and normalization are how **source (OLTP) systems** are designed. As a data engineer you need to **read** them (to extract data correctly) and know **why** warehouses deliberately break the rules.
> The SQL runs in PostgreSQL on top of [Chapter 1's practice data](../chapter-01-sql/sample-data/postgresql.sql).

## What you'll learn
- Entities, attributes, keys and relationships
- Cardinality (1:1, 1:N, M:N) and how to draw it (crow's foot notation)
- Special cases: associative entities, recursive relationships, weak entities, subtypes
- Update / insert / delete anomalies: why normalization exists
- 1NF, 2NF, 3NF and BCNF, with a worked example in SQL
- Denormalization: when and why to break the rules

---

## 1. ER building blocks

| Concept | Meaning | Example |
|---|---|---|
| **Entity** | A "thing" the business tracks; becomes a table | Customer, Order, Product |
| **Attribute** | A property of an entity; becomes a column | customer_name, city |
| **Primary key (PK)** | Uniquely identifies an entity instance | `customer_id` |
| **Foreign key (FK)** | A reference to another entity's PK | `orders.customer_id → customers.customer_id` |
| **Relationship** | How entities are connected | A customer **places** orders |
| **Cardinality** | How many instances on each side | One customer → many orders |

### Cardinality and crow's foot notation
```
 ──||──    exactly one             ──o|──   zero or one
 ──|<──    one or many             ──o<──   zero or many  (crow's foot = "many")

 CUSTOMER ──||───────o<── ORDER          one customer places zero or many orders;
                                         each order belongs to exactly one customer

 ORDER ──||───────|<── ORDER_ITEM ──>|───────||── PRODUCT
                                         many-to-many between ORDER and PRODUCT,
                                         resolved by the ORDER_ITEM bridge (associative) entity
```
| Relationship | Example | Implementation |
|---|---|---|
| **1 : 1** | Employee ↔ passport | FK + UNIQUE (or the same table) |
| **1 : N** | Department → employees | FK on the "many" side (`employees.dept_id`) |
| **M : N** | Orders ↔ products | **Bridge table** `order_items(order_id, product_id, quantity)` with a composite PK |

### Special cases you'll meet in source systems
| Pattern | Example in the practice data | Note |
|---|---|---|
| **Recursive (self) relationship** | `employees.manager_id → employees.emp_id` | Hierarchies (file 08 shows how to model them in a warehouse) |
| **Associative entity** | `order_items` | Often has its own attributes (quantity, discount) |
| **Weak entity** | An order line can't exist without its order | Its PK includes the parent's key: `(order_id, line_no)` |
| **Supertype / subtype** | `payment` → `card_payment`, `upi_payment` | One table with a type column, or a table per subtype |

The Chapter 1 schema as an ER diagram:
```
DEPARTMENTS ──||────o<── EMPLOYEES ──o|────┐  (manager_id: self-reference)
                              └──────────o<─┘
CUSTOMERS ──||────o<── ORDERS ──||────|<── ORDER_ITEMS ──>|────||── PRODUCTS
```

---

## 2. Why normalize? The three anomalies

Imagine the business keeps orders in one big spreadsheet:
```sql
CREATE SCHEMA IF NOT EXISTS norm;
CREATE TABLE norm.order_sheet (
  order_id      INT,
  order_date    DATE,
  customer_name TEXT,
  customer_city TEXT,
  city_state    TEXT,
  products      TEXT,      -- a comma-separated list!
  prices        TEXT
);
INSERT INTO norm.order_sheet VALUES
  (1, '2026-01-05', 'Anil',   'Bangalore', 'Karnataka',   'Laptop, Mouse', '60000, 800'),
  (3, '2026-02-03', 'Anil',   'Bangalore', 'Karnataka',   'Desk',          '12000'),
  (5, '2026-02-20', 'Bhavna', 'Mumbai',    'Maharashtra', 'Desk, Chair',   '12000, 7000');
SELECT order_id, customer_name, customer_city, products FROM norm.order_sheet ORDER BY order_id;
```
| order_id | customer_name | customer_city | products |
|---|---|---|---|
| 1 | Anil | Bangalore | Laptop, Mouse |
| 3 | Anil | Bangalore | Desk |
| 5 | Bhavna | Mumbai | Desk, Chair |

| Anomaly | What goes wrong here |
|---|---|
| **Update anomaly** | Anil moves to Mysore: we must update **every** row of his. Miss one, and the data contradicts itself |
| **Insert anomaly** | We can't record a new product (say "Monitor") until somebody orders it, because there's no place to put a product without an order |
| **Delete anomaly** | Deleting order 5 also deletes the only record that Bhavna exists and lives in Mumbai |

**Normalization** removes these problems by splitting the data so that **each fact is stored exactly once**.

---

## 3. The normal forms, step by step

### 1NF: atomic values, no repeating groups
**Rule:** every cell holds **one** value, and every row is unique (it has a key). `products = 'Laptop, Mouse'` breaks 1NF.
```sql
CREATE TABLE norm.order_lines_1nf AS
SELECT s.order_id, s.order_date, s.customer_name, s.customer_city, s.city_state,
       u.product, u.price::INT AS price
FROM norm.order_sheet s,
     unnest(string_to_array(s.products, ', '), string_to_array(s.prices, ', ')) AS u(product, price);
SELECT order_id, customer_name, product, price FROM norm.order_lines_1nf ORDER BY order_id, product;
```
| order_id | customer_name | product | price |
|---|---|---|---|
| 1 | Anil | Laptop | 60000 |
| 1 | Anil | Mouse | 800 |
| 3 | Anil | Desk | 12000 |
| 5 | Bhavna | Chair | 7000 |
| 5 | Bhavna | Desk | 12000 |

The key is now `(order_id, product)`. But customer data is repeated even more than before.

### 2NF: no partial dependencies
**Rule:** 1NF + every non-key column depends on the **whole** key, not just part of it. (This only matters for composite keys.)
With key `(order_id, product)`:
- `order_date`, `customer_name`, `customer_city`, `city_state` depend only on **order_id** → partial dependency ❌
- `price` depends only on **product** → partial dependency ❌

Fix: split them out.
```sql
CREATE TABLE norm.orders_2nf AS
  SELECT DISTINCT order_id, order_date, customer_name, customer_city, city_state FROM norm.order_lines_1nf;
CREATE TABLE norm.products_2nf AS
  SELECT DISTINCT product, price FROM norm.order_lines_1nf;
CREATE TABLE norm.order_items_2nf AS
  SELECT order_id, product FROM norm.order_lines_1nf;
SELECT product, price FROM norm.products_2nf ORDER BY product;
```
| product | price |
|---|---|
| Chair | 7000 |
| Desk | 12000 |
| Laptop | 60000 |
| Mouse | 800 |

### 3NF: no transitive dependencies
**Rule:** 2NF + non-key columns depend **only on the key**, not on other non-key columns. ("Every non-key attribute depends on the key, the whole key, and nothing but the key.")
In `orders_2nf`: `order_id → customer_name → customer_city → city_state`. The city's state depends on the city, not on the order ❌. Customer details depend on the customer ❌.
```sql
CREATE TABLE norm.cities AS
  SELECT DISTINCT customer_city AS city, city_state AS state FROM norm.orders_2nf;
CREATE TABLE norm.customers AS
  SELECT ROW_NUMBER() OVER (ORDER BY customer_name) AS customer_id, customer_name, customer_city AS city
  FROM (SELECT DISTINCT customer_name, customer_city FROM norm.orders_2nf) c;
CREATE TABLE norm.orders AS
  SELECT o.order_id, o.order_date, c.customer_id
  FROM norm.orders_2nf o JOIN norm.customers c ON c.customer_name = o.customer_name;
SELECT * FROM norm.customers ORDER BY customer_id;
```
| customer_id | customer_name | city |
|---|---|---|
| 1 | Anil | Bangalore |
| 2 | Bhavna | Mumbai |

Now every fact lives in exactly one place:
```
cities(city PK, state)
customers(customer_id PK, customer_name, city FK)
orders(order_id PK, order_date, customer_id FK)
products(product PK, price)
order_items(order_id FK, product FK)       PK = (order_id, product)
```
- Anil moves → update **one** row in `customers` (no update anomaly).
- A new product → insert into `products` (no insert anomaly).
- Delete order 5 → Bhavna stays in `customers` (no delete anomaly).

The flip side: reconstructing the original sheet now takes **4 joins**:
```sql
SELECT o.order_id, c.customer_name, ci.state, oi.product, p.price
FROM norm.orders o
JOIN norm.customers c    ON c.customer_id = o.customer_id
JOIN norm.cities ci      ON ci.city = c.city
JOIN norm.order_items_2nf oi ON oi.order_id = o.order_id
JOIN norm.products_2nf p ON p.product = oi.product
ORDER BY o.order_id, oi.product;
```
| order_id | customer_name | state | product | price |
|---|---|---|---|---|
| 1 | Anil | Karnataka | Laptop | 60000 |
| 1 | Anil | Karnataka | Mouse | 800 |
| 3 | Anil | Karnataka | Desk | 12000 |
| 5 | Bhavna | Maharashtra | Chair | 7000 |
| 5 | Bhavna | Maharashtra | Desk | 12000 |

**That trade-off is the reason warehouses use a different modeling style** (dimensional, file 04).

### BCNF and beyond (interview awareness)
| Normal form | Rule | In practice |
|---|---|---|
| **BCNF** (Boyce–Codd) | Every determinant (anything that determines another column) is a candidate key: a stricter 3NF | Rarely differs from 3NF in real systems |
| **4NF** | No multi-valued dependencies (don't store two independent lists in one table) | e.g. split `employee_skills` and `employee_languages` |
| **5NF** | No join dependencies | Academic; almost never discussed in data engineering |
**Most production OLTP schemas aim for 3NF.**

---

## 4. ⚠️ A real modeling issue the normalized design exposes: prices change

In `products_2nf`, `price` is the **current** list price. But an order should keep the price **at the time of purchase**. If the Laptop's price changes to 65,000 tomorrow, old orders must still show 60,000.
**Fix:** store the **transaction price on the order line** (`order_items.unit_price`). That's not a normalization violation: it's a different fact (the price paid, not the list price).
This is why the Chapter 1 schema has both `products.price` and `orders.amount`, and why **facts store the values as they happened** (file 05).

---

## 5. Denormalization: breaking the rules on purpose

**Denormalization** = deliberately storing redundant data to make **reads** simpler and faster.
| Normalize when… | Denormalize when… |
|---|---|
| Many writes and updates (OLTP) | Mostly reads, big scans (OLAP) |
| Integrity is critical, and multiple apps write | Data is loaded by controlled pipelines |
| Storage is expensive | Storage is cheap, compute/joins are expensive |
| The current state matters | History and analysis matter |

The dimensional model (file 04) is a **controlled** denormalization: descriptive attributes are flattened into **dimension tables** (e.g. `dim_customer` holds name, city **and** state), so queries need one join per dimension instead of a chain.

---

## Common mistakes
1. Lists or JSON inside a single column in an OLTP design ("Laptop, Mouse")
2. Storing derived values that can drift out of sync (an `order_total` that isn't kept in step with the items)
3. Losing the transaction-time price/attribute by referencing only the current master data
4. Normalizing a warehouse to 3NF and making every report join 10 tables
5. Composite keys that are wrong (e.g. `order_id` alone on an order-line table)

## Interview questions
1. What is normalization? Why do OLTP systems normalize?
2. Explain 1NF, 2NF and 3NF with an example.
3. What are update, insert and delete anomalies?
4. How do you implement a many-to-many relationship?
5. What is denormalization, and when would you use it?
6. Why should an order line store the unit price instead of joining to the product's price?
7. What is a recursive relationship? Give an example.

## Try it yourself (answers in [18-solutions.md](18-solutions.md#02-er-modeling-and-normalization))
1. Normalize this to 3NF: `enrollment(student_id, student_name, course_id, course_title, instructor_name, instructor_office, grade)`.
2. Which anomalies would you hit in the original `enrollment` table? Give one example of each.
3. Draw the ER diagram (with crow's feet) for: authors write books (a book can have several authors), publishers publish books, members borrow books (keep each loan's dates).
4. Write a query on the Chapter 1 data that shows, for each order, the customer name and the number of distinct products: how many joins did you need, and why?

**Next:** [03-warehouse-lake-lakehouse.md](03-warehouse-lake-lakehouse.md)

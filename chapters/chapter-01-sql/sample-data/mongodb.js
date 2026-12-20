// =====================================================================
// Chapter 1 practice data: MongoDB
// How to run:  mongosh mongodb.js          (or paste into mongosh / MongoDB Atlas shell)
// Safe to rerun: collections are dropped and reloaded.
//
// MongoDB stores JSON-like DOCUMENTS in COLLECTIONS (≈ rows in tables).
// Instead of a separate order_items table, the items are EMBEDDED inside each order.
// See ../database-commands/nosql/mongodb/01-commands.md for the full explanation.
// =====================================================================

db = db.getSiblingDB("practice");   // same as: use practice

db.departments.drop();
db.employees.drop();
db.customers.drop();
db.orders.drop();
db.logins.drop();

db.departments.insertMany([
  { _id: 1, dept_name: "Engineering", location: "Bangalore" },
  { _id: 2, dept_name: "Sales",       location: "Mumbai" },
  { _id: 3, dept_name: "HR",          location: "Chennai" },
  { _id: 4, dept_name: "Marketing",   location: "Delhi" }
]);

// Fields can simply be missing (Meena and Divya have no email field at all).
db.employees.insertMany([
  { _id: 101, emp_name: "Asha",    dept_id: 1,    manager_id: null, salary: 150000, hire_date: ISODate("2018-03-15"), email: "asha@co.com" },
  { _id: 102, emp_name: "Ravi",    dept_id: 1,    manager_id: 101,  salary: 120000, hire_date: ISODate("2019-07-01"), email: "ravi@co.com" },
  { _id: 103, emp_name: "Meena",   dept_id: 1,    manager_id: 101,  salary: 120000, hire_date: ISODate("2020-01-10") },
  { _id: 104, emp_name: "Karthik", dept_id: 1,    manager_id: 102,  salary: 90000,  hire_date: ISODate("2021-06-20"), email: "karthik@co.com" },
  { _id: 105, emp_name: "Priya",   dept_id: 2,    manager_id: 101,  salary: 110000, hire_date: ISODate("2019-11-05"), email: "priya@co.com" },
  { _id: 106, emp_name: "Arjun",   dept_id: 2,    manager_id: 105,  salary: 70000,  hire_date: ISODate("2022-02-14"), email: "arjun@co.com" },
  { _id: 107, emp_name: "Divya",   dept_id: 2,    manager_id: 105,  salary: 75000,  hire_date: ISODate("2021-09-30") },
  { _id: 108, emp_name: "Suresh",  dept_id: 3,    manager_id: 101,  salary: 65000,  hire_date: ISODate("2020-05-18"), email: "suresh@co.com" },
  { _id: 109, emp_name: "Lakshmi", dept_id: null, manager_id: 106,  salary: 80000,  hire_date: ISODate("2023-01-09"), email: "lakshmi@co.com" }
]);

db.customers.insertMany([
  { _id: 1, customer_name: "Anil",   city: "Bangalore", signup_date: ISODate("2025-11-01"), tags: ["premium"] },
  { _id: 2, customer_name: "Bhavna", city: "Mumbai",    signup_date: ISODate("2025-12-15"), tags: ["premium", "early-adopter"] },
  { _id: 3, customer_name: "Chetan", city: "Chennai",   signup_date: ISODate("2026-01-07"), tags: [] },
  { _id: 4, customer_name: "Deepa",  city: "Hyderabad", signup_date: ISODate("2026-02-01"), tags: ["new"] },
  { _id: 5, customer_name: "Farhan", city: "Pune",      signup_date: ISODate("2026-02-20"), tags: ["new"] }
]);

// Each order EMBEDS its items (no join needed to read an order with its products).
db.orders.insertMany([
  { _id: 1, customer_id: 1, order_date: ISODate("2026-01-05"), amount: 60800, status: "DELIVERED",
    items: [ { product: "Laptop", category: "Electronics", price: 60000, qty: 1 },
             { product: "Mouse",  category: "Electronics", price: 800,   qty: 1 } ] },
  { _id: 2, customer_id: 2, order_date: ISODate("2026-01-12"), amount: 800, status: "DELIVERED",
    items: [ { product: "Mouse",  category: "Electronics", price: 800,   qty: 1 } ] },
  { _id: 3, customer_id: 1, order_date: ISODate("2026-02-03"), amount: 12000, status: "DELIVERED",
    items: [ { product: "Desk",   category: "Furniture",   price: 12000, qty: 1 } ] },
  { _id: 4, customer_id: 3, order_date: ISODate("2026-02-15"), amount: 7000, status: "CANCELLED",
    items: [ { product: "Chair",  category: "Furniture",   price: 7000,  qty: 1 } ] },
  { _id: 5, customer_id: 2, order_date: ISODate("2026-02-20"), amount: 19000, status: "DELIVERED",
    items: [ { product: "Desk",   category: "Furniture",   price: 12000, qty: 1 },
             { product: "Chair",  category: "Furniture",   price: 7000,  qty: 1 } ] },
  { _id: 6, customer_id: 4, order_date: ISODate("2026-03-01"), amount: 60800, status: "DELIVERED",
    items: [ { product: "Laptop", category: "Electronics", price: 60000, qty: 1 },
             { product: "Mouse",  category: "Electronics", price: 800,   qty: 1 } ] },
  { _id: 7, customer_id: 1, order_date: ISODate("2026-03-10"), amount: 7000, status: "SHIPPED",
    items: [ { product: "Chair",  category: "Furniture",   price: 7000,  qty: 1 } ] },
  { _id: 8, customer_id: 3, order_date: ISODate("2026-03-22"), amount: 12800, status: "DELIVERED",
    items: [ { product: "Desk",   category: "Furniture",   price: 12000, qty: 1 },
             { product: "Mouse",  category: "Electronics", price: 800,   qty: 1 } ] }
]);

db.logins.insertMany([
  { user_id: 1, login_date: ISODate("2026-03-01") }, { user_id: 1, login_date: ISODate("2026-03-02") },
  { user_id: 1, login_date: ISODate("2026-03-03") }, { user_id: 1, login_date: ISODate("2026-03-05") },
  { user_id: 1, login_date: ISODate("2026-03-06") }, { user_id: 2, login_date: ISODate("2026-03-01") },
  { user_id: 2, login_date: ISODate("2026-03-03") }, { user_id: 3, login_date: ISODate("2026-03-02") },
  { user_id: 3, login_date: ISODate("2026-03-03") }, { user_id: 3, login_date: ISODate("2026-03-04") },
  { user_id: 3, login_date: ISODate("2026-03-05") }
]);

print("employees:", db.employees.countDocuments());   // should print 9

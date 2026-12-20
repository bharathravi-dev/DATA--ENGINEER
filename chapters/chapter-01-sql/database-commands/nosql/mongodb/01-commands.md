# MongoDB Commands (MQL)

> **What it is:** the most popular **document database**. It stores JSON-like documents (BSON) in collections, with a flexible schema. It's common behind web and mobile apps, product catalogues and user profiles.
> **As a data engineer** you'll extract Mongo data into the lakehouse (Spark connector, Debezium/Kafka, Atlas → S3/ADLS exports) and **flatten nested documents** into tables.
> **Managed:** MongoDB Atlas (free M0 tier), Azure Cosmos DB for MongoDB, Amazon DocumentDB (compatible).
> Practice data: [sample-data/mongodb.js](../../../sample-data/mongodb.js)

---

## 1. Concepts: SQL → MongoDB
| SQL | MongoDB |
|---|---|
| Database | Database |
| Table | **Collection** |
| Row | **Document** (a JSON object) |
| Column | **Field** |
| Primary key | `_id` (auto-generated `ObjectId` if you don't give one) |
| JOIN | **Embedding** (store related data inside the document) or `$lookup` |
| `GROUP BY` | `$group` in an **aggregation pipeline** |
| Schema | Flexible: documents in a collection can have different fields (validation is optional) |

**Embedding vs referencing:**
```js
// EMBEDDED (one read gets everything): good for "contains" relationships read together
{ _id: 1, customer_id: 1, status: "DELIVERED",
  items: [ { product: "Laptop", price: 60000, qty: 1 }, { product: "Mouse", price: 800, qty: 1 } ] }

// REFERENCED (like a foreign key): good for large or shared data, many-to-many
{ _id: 1, customer_id: 1 }   // customer details live in the customers collection
```
Rule of thumb: **embed** what you read together and what's bounded in size; **reference** what's unbounded (e.g. millions of log entries) or shared. The document size limit is 16 MB.

---

## 2. mongosh basics
```bash
mongosh "mongodb://localhost:27017"
mongosh "mongodb+srv://cluster0.xxxx.mongodb.net/practice" --username me   # Atlas
mongosh mongodb.js                                                          # run a script
```
| Command | Does |
|---|---|
| `show dbs` | List databases |
| `use practice` | Switch (created on first insert) |
| `show collections` | List collections |
| `db.orders.findOne()` | Look at one document |
| `db.orders.countDocuments({})` | Count |
| `db.orders.stats()` | Size and index info |
| `db.getCollectionInfos()` | Collection options/validators |
| `db.dropDatabase()` | Delete the current database ⚠️ |
| `exit` | Quit |

---

## 3. Create (insert)
```js
db.customers.insertOne({ _id: 6, customer_name: "Gita", city: "Pune", tags: ["new"] });
db.customers.insertMany([
  { _id: 7, customer_name: "Hari", city: "Delhi" },
  { _id: 8, customer_name: "Isha", city: "Goa", phone: "98xxxxxx" }    // extra field is fine
]);
```

---

## 4. Read (find)
```js
// SELECT * FROM employees
db.employees.find();

// SELECT emp_name, salary FROM employees WHERE dept_id = 1
db.employees.find({ dept_id: 1 }, { emp_name: 1, salary: 1, _id: 0 });   // 2nd argument = projection

// WHERE salary > 100000 ORDER BY salary DESC LIMIT 3
db.employees.find({ salary: { $gt: 100000 } }).sort({ salary: -1 }).limit(3);

// Pagination: OFFSET 3 LIMIT 3
db.employees.find().sort({ _id: 1 }).skip(3).limit(3);
```
### Query operators
| SQL | MongoDB |
|---|---|
| `=` | `{ dept_id: 1 }` or `{ dept_id: { $eq: 1 } }` |
| `<>` | `{ status: { $ne: "CANCELLED" } }` |
| `>`, `>=`, `<`, `<=` | `$gt`, `$gte`, `$lt`, `$lte` |
| `IN (…)` / `NOT IN` | `{ dept_id: { $in: [1, 2] } }` / `$nin` |
| `AND` | `{ dept_id: 1, salary: { $gt: 100000 } }` (comma = AND) or `$and: [...]` |
| `OR` | `{ $or: [ { dept_id: 1 }, { salary: { $lt: 70000 } } ] }` |
| `IS NULL` (field missing or null) | `{ email: null }` |
| Field is missing | `{ email: { $exists: false } }` → Meena, Divya |
| `LIKE 'A%'` | `{ emp_name: /^A/ }` or `{ emp_name: { $regex: "^A", $options: "i" } }` |
| `BETWEEN` | `{ salary: { $gte: 70000, $lte: 90000 } }` |
| Array contains | `{ tags: "premium" }` |
| Array element matches | `{ items: { $elemMatch: { product: "Laptop", qty: { $gte: 1 } } } }` |
| Nested field | `{ "items.product": "Desk" }` (dot notation, in quotes) |
| Dates | `{ order_date: { $gte: ISODate("2026-02-01"), $lt: ISODate("2026-03-01") } }` |

```js
// Orders that contain a Desk
db.orders.find({ "items.product": "Desk" }, { _id: 1, customer_id: 1 });   // orders 3, 5, 8

db.employees.countDocuments({ dept_id: 1 });                 // 4
db.employees.distinct("dept_id");                            // [ null, 1, 2, 3 ]
```

---

## 5. Update
```js
// UPDATE customers SET city = 'Mysore' WHERE _id = 1
db.customers.updateOne({ _id: 1 }, { $set: { city: "Mysore" } });

// UPDATE employees SET salary = salary * 1.05 WHERE dept_id = 3
db.employees.updateMany({ dept_id: 3 }, { $mul: { salary: 1.05 } });

// Increment, remove a field, add to an array
db.employees.updateOne({ _id: 101 }, { $inc: { salary: 5000 } });
db.employees.updateOne({ _id: 101 }, { $unset: { email: "" } });
db.customers.updateOne({ _id: 2 }, { $addToSet: { tags: "vip" } });     // add if not present ($push always adds)
db.orders.updateOne({ _id: 7 }, { $push: { items: { product: "Bag", price: 500, qty: 1 } } });

// UPSERT: update if found, insert if not
db.customers.updateOne(
  { _id: 9 },
  { $set: { customer_name: "Jaya", city: "Kochi" } },
  { upsert: true }
);

db.customers.replaceOne({ _id: 9 }, { customer_name: "Jaya", city: "Kochi", tags: [] });   // replaces the whole document
```

## 6. Delete
```js
db.customers.deleteOne({ _id: 9 });
db.orders.deleteMany({ status: "CANCELLED" });
db.logins.deleteMany({});                // delete ALL documents (keeps the collection and indexes)
db.logins.drop();                        // drop the collection
```

---

## 7. ⭐ Aggregation pipeline (MongoDB's GROUP BY / JOIN / window)
Documents flow through **stages**, like Unix pipes:
```
collection → $match → $group → $sort → $project → result
            (WHERE)  (GROUP BY) (ORDER BY) (SELECT)
```
| SQL | Stage |
|---|---|
| WHERE | `$match` |
| GROUP BY + aggregates | `$group` (`$sum`, `$avg`, `$min`, `$max`, `$push`, `$addToSet`, `$count`) |
| HAVING | `$match` **after** `$group` |
| SELECT / computed columns | `$project`, `$addFields` / `$set` |
| ORDER BY / LIMIT / OFFSET | `$sort`, `$limit`, `$skip` |
| JOIN | `$lookup` |
| explode an array | `$unwind` |
| window functions | `$setWindowFields` (5.0+) |
| UNION ALL | `$unionWith` |
| CREATE TABLE AS / INSERT INTO | `$out` / `$merge` |

```js
// Revenue per customer (non-cancelled), highest first
// SQL: SELECT customer_id, SUM(amount) revenue, COUNT(*) orders FROM orders
//      WHERE status <> 'CANCELLED' GROUP BY customer_id ORDER BY revenue DESC
db.orders.aggregate([
  { $match: { status: { $ne: "CANCELLED" } } },
  { $group: { _id: "$customer_id", revenue: { $sum: "$amount" }, orders: { $sum: 1 } } },
  { $sort: { revenue: -1 } }
]);
// [ {_id:1, revenue:79800, orders:3}, {_id:4, revenue:60800, orders:1}, {_id:2, revenue:19800, orders:2}, {_id:3, revenue:12800, orders:1} ]

// Average salary per department, only for avg > 80000 (HAVING)
db.employees.aggregate([
  { $group: { _id: "$dept_id", avg_salary: { $avg: "$salary" }, headcount: { $sum: 1 } } },
  { $match: { avg_salary: { $gt: 80000 } } },
  { $sort: { avg_salary: -1 } }
]);

// Units sold per product: $unwind explodes the items array (one document per item)
db.orders.aggregate([
  { $match: { status: { $ne: "CANCELLED" } } },
  { $unwind: "$items" },
  { $group: { _id: "$items.product", units: { $sum: "$items.qty" },
              revenue: { $sum: { $multiply: ["$items.price", "$items.qty"] } } } },
  { $sort: { units: -1 } }
]);
// Mouse 4 units first

// JOIN: orders with the customer name ($lookup = LEFT OUTER JOIN)
db.orders.aggregate([
  { $lookup: { from: "customers", localField: "customer_id", foreignField: "_id", as: "customer" } },
  { $unwind: "$customer" },
  { $project: { _id: 0, order_id: "$_id", amount: 1, customer_name: "$customer.customer_name" } }
]);

// Customers with no orders (anti-join)
db.customers.aggregate([
  { $lookup: { from: "orders", localField: "_id", foreignField: "customer_id", as: "o" } },
  { $match: { o: { $size: 0 } } },
  { $project: { customer_name: 1 } }
]);   // Farhan

// Window function: rank employees by salary within each department
db.employees.aggregate([
  { $setWindowFields: {
      partitionBy: "$dept_id",
      sortBy: { salary: -1 },
      output: { rank_in_dept: { $denseRank: {} }, dept_total: { $sum: "$salary", window: { documents: ["unbounded", "unbounded"] } } }
  } },
  { $match: { rank_in_dept: 1 } }
]);

// Monthly revenue (date grouping)
db.orders.aggregate([
  { $group: { _id: { $dateToString: { format: "%Y-%m", date: "$order_date" } }, revenue: { $sum: "$amount" } } },
  { $sort: { _id: 1 } }
]);

// Save the results to a collection
db.orders.aggregate([ /* … */ { $merge: { into: "customer_revenue", whenMatched: "replace" } } ]);
```

---

## 8. Indexes & performance
```js
db.orders.createIndex({ customer_id: 1 });                       // 1 = ascending
db.orders.createIndex({ customer_id: 1, order_date: -1 });       // compound (the leftmost-prefix rule applies)
db.customers.createIndex({ customer_name: 1 }, { unique: true });
db.orders.createIndex({ "items.product": 1 });                   // multikey index on an array field
db.sessions.createIndex({ created_at: 1 }, { expireAfterSeconds: 3600 });   // TTL index: auto-delete after 1 hour
db.products.createIndex({ description: "text" });                // text search
db.orders.getIndexes();
db.orders.dropIndex("customer_id_1");

db.orders.find({ customer_id: 1 }).explain("executionStats");
// Look for stage: "IXSCAN" (index scan, good) vs "COLLSCAN" (full scan), and totalDocsExamined vs nReturned
```
**ESR rule** for compound indexes: **E**quality fields first, then **S**ort fields, then **R**ange fields.

---

## 9. Schema validation, transactions, change streams
```js
// Optional schema enforcement
db.createCollection("payments", { validator: { $jsonSchema: {
  bsonType: "object", required: ["amount", "currency"],
  properties: { amount: { bsonType: "number", minimum: 0 }, currency: { enum: ["INR", "USD"] } }
} } });

// Multi-document transaction (replica set needed)
const s = db.getMongo().startSession();
s.startTransaction();
s.getDatabase("practice").orders.updateOne({ _id: 1 }, { $set: { status: "RETURNED" } });
s.getDatabase("practice").customers.updateOne({ _id: 1 }, { $inc: { returns: 1 } });
s.commitTransaction();

// CHANGE STREAMS = CDC: a real-time feed of inserts/updates/deletes (used by Kafka connectors)
const cs = db.orders.watch();
```

---

## 10. Data engineering: getting Mongo data into Spark
```python
df = (spark.read.format("mongodb")                      # MongoDB Spark Connector 10.x
      .option("connection.uri", mongo_uri_from_secret)
      .option("database", "practice").option("collection", "orders")
      .load())
from pyspark.sql import functions as F
items = df.select(F.col("_id").alias("order_id"), "customer_id", F.explode("items").alias("item")) \
          .select("order_id", "customer_id", "item.product", "item.price", "item.qty")   # flatten nested data
```
Challenges: **schema drift** (fields appear or disappear, types change, e.g. a price stored as both a string and a number), deeply nested arrays, and `ObjectId`/`ISODate` types. Land the data raw in Bronze as JSON, then flatten and type it in Silver.

```bash
mongoexport --uri="mongodb://localhost/practice" --collection=orders --out=orders.json   # JSON lines
mongoimport --uri="mongodb://localhost/practice" --collection=orders --file=orders.json
mongodump --uri="mongodb://localhost/practice" --out=backup/    # binary backup
mongorestore backup/
```

---

## Interview questions
1. Embedding vs referencing: when would you use each?
2. How does the aggregation pipeline map to SQL?
3. What does `$unwind` do?
4. How do you do a join in MongoDB?
5. What is a TTL index?
6. How would you ingest MongoDB data into a Delta lake? How do you handle schema drift?
7. MongoDB vs Cassandra?

## Gotchas
- Queries are **case-sensitive** and **type-sensitive** (`{ dept_id: "1" }` ≠ `{ dept_id: 1 }`)
- `{ field: null }` matches both null **and missing** fields
- `updateOne` without an operator like `$set` (old drivers) replaces the whole document
- Unbounded arrays grow documents toward the 16 MB limit
- `$lookup` on large collections is slow; if you need joins all the time, reconsider the model
- `skip()` with a large offset is slow (use range-based pagination on `_id`)

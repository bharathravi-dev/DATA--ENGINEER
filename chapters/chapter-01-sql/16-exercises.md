# 16: Practice Exercises

> These exercises **mix topics**, like real interview questions. Each topic file also ends with smaller "Try it yourself" questions.
> All solutions are in [17-solutions.md](17-solutions.md#exercise-solutions). **Try for at least 15 minutes before looking.**
> Use the practice data from [sample-data/](sample-data/). Rerun the script whenever you modify data.

**How to practise:**
1. Write your answer in PostgreSQL first.
2. Then rewrite it for **one other database** you're targeting (SQL Server, Databricks, Snowflake…) using [database-commands/README.md](database-commands/README.md).
3. Time yourself: easy ≤ 5 min, medium ≤ 12 min, hard ≤ 20 min (typical interview pace).

---

## Easy (E1–E10)

| # | Question | Topics |
|---|---|---|
| E1 | List employees whose name starts with a vowel. | LIKE / regex |
| E2 | Show the number of employees hired in each year, oldest year first. | EXTRACT, GROUP BY |
| E3 | Show the total non-cancelled revenue per customer **city**, highest first. | JOIN, GROUP BY |
| E4 | Which departments are located in a city where we also have customers? | JOIN on non-key columns / EXISTS |
| E5 | List customers who signed up in February 2026. | Date range |
| E6 | Show each customer's highest single order amount. | GROUP BY / MAX |
| E7 | List employees who share their salary with at least one other employee. | Window COUNT / self join |
| E8 | List products priced above the average product price. | Scalar subquery |
| E9 | Count the orders placed on each weekday (Monday, Tuesday…). | Date formatting |
| E10 | List every employee who manages at least one person. | EXISTS / self join |

## Medium (M1–M12)

| # | Question | Topics |
|---|---|---|
| M1 | For each customer with at least 2 orders, show their **second most recent** order. | ROW_NUMBER |
| M2 | Which department has the highest total payroll? Show the name and the total. | GROUP BY + ORDER/LIMIT or RANK |
| M3 | For each employee, show their salary rank in the company, their rank in their department, and how much less they earn than the next-higher earner in the company. | RANK, DENSE_RANK, LAG |
| M4 | Find customers whose **every** order was delivered. | HAVING with conditional aggregation |
| M5 | For each month in the data, show the number of new signups and the number of distinct customers who placed a non-cancelled order. | Combining two aggregations |
| M6 | For each month, show the customer with the highest non-cancelled revenue. | GROUP BY + RANK per partition |
| M7 | "Products bought together": for each pair of products, count how many orders contain both. | Self join on order_items |
| M8 | For each customer with orders, show the percentage of their orders that were cancelled. | Conditional aggregation, decimal division |
| M9 | Show the average tenure in days per department as of 2026-11-29. | Date arithmetic, GROUP BY |
| M10 | For each user, show the gap in days between consecutive logins, and each user's maximum gap. | LAG, nested aggregation |
| M11 | For each customer, find the order at which their cumulative non-cancelled spend first reached 50,000. | Running SUM + first match |
| M12 | Find customers (with 2+ orders) whose order amounts strictly increased over time. | LAG + HAVING |

## Hard (H1–H8)

| # | Question | Topics |
|---|---|---|
| H1 | Find the longest consecutive login streak for each user. | Gaps & islands |
| H2 | Build an **SCD Type 2 history** from `customer_updates`: `customer_id, city, valid_from, valid_to, is_current` (remove the exact duplicates first). | Dedup + LEAD |
| H3 | Show the median salary of each department. | PERCENTILE_CONT / row-number approach |
| H4 | For each employee, show their total team size (direct + indirect reports). | Recursive CTE |
| H5 | Compare `customers` with the latest record per customer in `customer_updates`; label each customer `changed`, `unchanged` or `no update`. | Dedup + FULL OUTER JOIN + IS DISTINCT FROM |
| H6 | For 1–7 March 2026, show the distinct active users per day (including zero days) and a 3-day moving average. | Date series, LEFT JOIN, window frame |
| H7 | Find employees who earn more than their department's average **and** more than the company average. | Window functions in a CTE |
| H8 | Apply this change feed to `products` in one idempotent statement: `(2,'Mouse','Electronics',900,'U')`, `(4,NULL,NULL,NULL,'D')`, `(5,'Monitor','Electronics',15000,'I')`, where `op` is I/U/D. | MERGE with DELETE |

## NoSQL translation (N1–N6)

| # | Question | Database |
|---|---|---|
| N1 | Write M2 (department with the highest payroll) as a MongoDB aggregation pipeline. | MongoDB |
| N2 | Design a Cassandra table to answer "the 10 most recent logins of a user", then write the insert and the query. | Cassandra |
| N3 | Using Redis, keep a live leaderboard of customer revenue: add the revenue for orders 1–8 as they arrive, then fetch the top 3. | Redis |
| N4 | Design DynamoDB keys to support (a) all orders of a customer by date and (b) all orders with a given status by date. | DynamoDB |
| N5 | On FoodRun, find the other customers who ordered from a restaurant that customer 1 ordered from. Write it in Cypher, then in SQL. | Neo4j (graph) |
| N6 | On FoodRun, find the 3 dishes priced at most ₹100 closest to the search "crispy South Indian breakfast". Write it for Qdrant and for pgvector, then in plain SQL with small hand-made embeddings. | Qdrant, pgvector (vector) |

---

## Bonus: rewrite challenges
Take these solutions and rewrite them in another dialect. They're the most common translations asked in interviews:
1. M1 in **SQL Server** (TOP / ROW_NUMBER) and **Databricks** (QUALIFY)
2. E9 in **MySQL** (`DAYNAME`) and **Spark** (`date_format(…, 'EEEE')`)
3. H2 in **Snowflake** (QUALIFY + LEAD)
4. H8 in **MySQL** (no MERGE: use `INSERT … ON DUPLICATE KEY UPDATE` plus a separate DELETE)

**Next:** [17-solutions.md](17-solutions.md)

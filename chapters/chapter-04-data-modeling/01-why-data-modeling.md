# 01: Why Data Modeling?

## What you'll learn
- What a data model is, in plain terms
- The three levels: conceptual, logical and physical
- Why OLTP (application) and OLAP (analytics) systems are modeled differently
- The questions a model must answer, and the cost of getting it wrong
- A repeatable modeling process you can use on the job and in interviews

---

## 1. What is a data model?

A **data model** is a deliberate decision about **how data is organised**: which tables exist, what one row of each table means, which columns it has, how tables relate, and how changes over time are kept.

**Analogy:** a city map before the city is built. It decides where the roads (relationships), the buildings (tables) and the addresses (keys) go. You can build without a plan, but you'll end up with dead ends and traffic jams (slow, wrong queries).

**A good model makes these easy:**
- Getting **correct** numbers, consistently, for everyone ("revenue" means the same thing in every report)
- **Answering new questions** without rebuilding everything
- **Fast and cheap** queries
- **History**: "what did this look like last March?"
- Understanding: an analyst can find the right table without asking you

---

## 2. Three levels of modeling

| Level | Audience | Shows | Example |
|---|---|---|---|
| **Conceptual** | The business, product managers | The main **things** (entities) and how they relate. No columns, no technology | "Customers place Orders; Orders contain Products" |
| **Logical** | Data engineers, analysts, architects | Entities, **attributes**, **keys**, relationships with **cardinality**, normalization. Still technology-neutral | `Order(order_id PK, customer_id FK, order_date, status)` |
| **Physical** | The database / lakehouse | Actual tables, **data types**, indexes, partitions, clustering, constraints, file formats | `CREATE TABLE dw.fact_sales (… ) USING DELTA CLUSTER BY (date_key)` |

```
CONCEPTUAL                    LOGICAL                                    PHYSICAL
┌──────────┐ places ┌──────┐   customer(customer_id PK, name, city)       CREATE TABLE customers (
│ Customer │───────►│Order │   orders(order_id PK, customer_id FK →,        customer_id INT PRIMARY KEY,
└──────────┘ 1    * └──────┘          order_date, amount, status)            customer_name VARCHAR(50), …);
                                one customer → many orders                 + indexes, partitions, types
```
In interviews, you'll usually move from conceptual to logical on the whiteboard, and mention the physical choices at the end (partitioning, clustering, file format).

---

## 3. OLTP vs OLAP: two different goals

(Recap from [Chapter 1, file 01](../chapter-01-sql/01-introduction-to-databases.md#4-oltp-vs-olap).)

| | OLTP model (application database) | OLAP model (warehouse / lakehouse) |
|---|---|---|
| Goal | Record business events quickly and correctly | Analyse history quickly and correctly |
| Typical query | "Insert order 9" / "get customer 42" | "Revenue by city by month for 3 years" |
| Design style | **Normalized** (3NF): no duplication, many small tables | **Dimensional** (star schema) or wide tables: some duplication, few joins |
| History | Usually only the **current** state (rows are updated in place) | **Full history** (snapshots, SCD Type 2) |
| Who designs it | Application developers | **Data engineers** / analytics engineers |
| Modeling technique | ER modeling + normalization (file 02) | Dimensional modeling (files 04–08), Data Vault (09), OBT (10) |

**Why not just copy the OLTP tables into the warehouse and query them?**
1. **Too many joins:** a simple revenue report might need 8 joins across normalized tables, which is slow and error-prone.
2. **No history:** the OLTP `customers` table only knows the customer's **current** city, so last year's sales get reported under this year's city.
3. **Business logic scattered everywhere:** every analyst re-implements "what counts as revenue?" differently.
4. **Many sources:** the CRM, the shop database and the payment gateway each have their own customer ids, which must be integrated and conformed.

So data engineers **transform** source data into an **analytical model**. That's the core of the Silver → Gold layers in the course.

---

## 4. What goes wrong without modeling

| Symptom | Underlying modeling problem |
|---|---|
| "Revenue in this dashboard doesn't match finance's number" | No agreed definitions; facts at mixed grains; double counting from a join fan-out (Chapter 1, file 08) |
| "We can't show sales by the customer's city *at the time of purchase*" | No history in dimensions (needs SCD Type 2, file 07) |
| "The query takes 20 minutes and costs a lot" | Wrong grain, no aggregates, poor partitioning/clustering, too many joins (file 13) |
| "Nobody knows which table to use" | No naming conventions, documentation or layering (file 14) |
| "Adding a new source broke three reports" | No integration layer; reports built directly on raw source tables |

---

## 5. A repeatable modeling process

Use this sequence at work and **out loud in interviews**:
```
1. UNDERSTAND THE BUSINESS     What processes generate data? (ordering, payments, shipping)
        │                       What questions must be answered? Who uses it? How fresh must it be?
        ▼
2. PROFILE THE SOURCES          Tables, keys, volumes, update patterns, data-quality issues, history available?
        │
        ▼
3. CONCEPTUAL MODEL            Entities + relationships (boxes and lines)
        │
        ▼
4. CHOOSE THE APPROACH          Dimensional (most analytics) / Data Vault (many sources, heavy audit) / OBT (simple BI)
        │
        ▼
5. LOGICAL MODEL               For dimensional: business process → GRAIN → dimensions → facts (file 04)
        │                       Keys, history rules (SCD types), conformed dimensions
        ▼
6. PHYSICAL MODEL              Data types, surrogate keys, partitioning/clustering, file format, constraints
        │
        ▼
7. BUILD + TEST + DOCUMENT     Load pipelines (MERGE, SCD2), tests (uniqueness, referential integrity), docs
        │
        ▼
8. ITERATE                     New questions → new facts/dimensions, without breaking existing ones
```
**Interview tip:** when given a design question, **don't start drawing tables immediately**. Spend the first 2–3 minutes asking about the business process, the key questions, volumes and history requirements. Interviewers grade the questions as much as the answer.

### Questions to ask before modeling
- What are the **business processes** (events) we care about? (orders, payments, shipments, page views)
- What **questions** must the data answer? (Give examples.)
- What does **one event** look like? What is the smallest level of detail available?
- Which **attributes** do people filter and group by? (date, product, region, channel)
- Must we keep **history** of attribute changes? Which attributes?
- **Volumes and growth?** Real-time or daily?
- How many **source systems** describe the same entity (e.g. customers in the CRM and the shop)?
- Any **compliance** needs (audit, GDPR deletion, PII)?

---

## Common mistakes
1. Copying OLTP tables 1:1 into the warehouse and calling it a model
2. Starting from the tables you have instead of the questions the business asks
3. Not defining the grain (file 04), which leads to double counting
4. Ignoring history requirements until someone asks "what was it last year?"
5. Modeling without talking to the users of the data

## Interview questions
1. What is data modeling? Why does it matter?
2. Conceptual vs logical vs physical models?
3. Why are OLTP and OLAP systems modeled differently?
4. Why not run analytics directly on the production database?
5. Walk me through how you'd approach modeling a new domain.

## Try it yourself (answers in [18-solutions.md](18-solutions.md#01-why-data-modeling))
1. For a food-delivery app, list 4 business processes that generate data, and 3 questions the business would ask about each.
2. Draw a conceptual model (boxes and lines) for: customers, restaurants, menu items, orders, delivery partners.
3. Give two concrete examples of reports that would be **wrong** if the warehouse only kept the current state of the `customers` table.

**Next:** [02-er-modeling-and-normalization.md](02-er-modeling-and-normalization.md)

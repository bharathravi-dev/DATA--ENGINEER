# Chapter 4: Data Modeling & Warehousing

> Part of the [Additional Syllabus](../../ADDITIONAL_SYLLABUS.md) (topics not covered in the course).
> Previous: [Chapter 3: Linux & Shell Scripting](../chapter-03-linux-shell/README.md) · Next: [Chapter 5: Big Data Evolution, Hadoop & Hive](../chapter-05-big-data-hadoop-hive/README.md)
>
> **Before you start:** Finish Ch 1 (joins, GROUP BY and MERGE are used everywhere here). The project needs PostgreSQL (`createdb`, `psql`).

## Why this chapter matters

- **Data modeling is what separates senior data engineers from tool operators.** Anyone can write `df.write.saveAsTable()`. Deciding *which tables, at what grain, with which keys, and how history is kept* is the real design work.
- **It's in almost every mid/senior interview:** "Design a star schema for an e-commerce company", "What is the grain of this fact table?", "Explain SCD Type 2 and implement it", "Kimball vs Inmon vs Data Vault?"
- **Bad models are expensive.** Wrong grain means wrong numbers; no history means "what was the customer's city last year?" can't be answered; joins in the wrong place mean slow dashboards and big cloud bills.
- **It ties the other chapters together:** SQL (Chapter 1) to query models, Python/Spark to load them, and Delta Lake/Databricks (the course) to store them as Bronze/Silver/Gold.

## How this chapter is organised

### Part 1: Foundations
| File | What you'll learn | Time |
|---|---|---|
| [01-why-data-modeling.md](01-why-data-modeling.md) | What a data model is; conceptual / logical / physical; OLTP vs OLAP modeling; the modeling process | 1 hr |
| [02-er-modeling-and-normalization.md](02-er-modeling-and-normalization.md) | Entities, relationships, cardinality, ER diagrams; 1NF → 3NF/BCNF with a worked example; anomalies | 3 hrs |
| [03-warehouse-lake-lakehouse.md](03-warehouse-lake-lakehouse.md) | Warehouse, lake, lakehouse, data marts; ETL vs ELT; **Inmon vs Kimball**; layered architectures (medallion) | 2 hrs |

### Part 2: Dimensional modeling (Kimball) ⭐
| File | What you'll learn | Time |
|---|---|---|
| [04-dimensional-modeling-basics.md](04-dimensional-modeling-basics.md) ⭐ | Facts, dimensions, **grain**, star vs snowflake, the 4-step design process, the bus matrix | 3 hrs |
| [05-fact-tables.md](05-fact-tables.md) | Transaction, periodic snapshot, accumulating snapshot and factless facts; additive / semi-additive / non-additive measures | 3 hrs |
| [06-dimension-tables.md](06-dimension-tables.md) | Surrogate keys, the date dimension, conformed / role-playing / junk / degenerate dimensions, unknown members | 3 hrs |
| [07-slowly-changing-dimensions.md](07-slowly-changing-dimensions.md) ⭐ | SCD Types 0, 1, 2, 3, 4, 6, **implemented in SQL** (PostgreSQL + Delta MERGE) | 4 hrs |
| [08-advanced-dimensional-patterns.md](08-advanced-dimensional-patterns.md) | Bridge tables, hierarchies, late-arriving data, aggregate tables, point-in-time joins | 3 hrs |

### Part 3: Other modeling approaches & the modern stack
| File | What you'll learn | Time |
|---|---|---|
| [09-data-vault.md](09-data-vault.md) | Hubs, links, satellites, hash keys, PIT tables; when Data Vault fits | 2 hrs |
| [10-obt-and-modern-modeling.md](10-obt-and-modern-modeling.md) | One Big Table, wide tables, dbt layering, semantic / metrics layers | 2 hrs |
| [11-lakehouse-modeling.md](11-lakehouse-modeling.md) ⭐ | Modeling on Delta Lake: medallion → star schema, keys, MERGE, CDF, partitioning/clustering, schema evolution | 3 hrs |
| [12-nosql-and-other-models.md](12-nosql-and-other-models.md) | Query-first modeling (Cassandra, DynamoDB, MongoDB), time-series and graph models | 1 hr |
| [13-modeling-for-performance.md](13-modeling-for-performance.md) | Denormalization trade-offs, partitioning/clustering/distribution per warehouse, aggregates, materialized views | 2 hrs |
| [14-naming-documentation-contracts.md](14-naming-documentation-contracts.md) | Naming conventions, data dictionaries, model tests, data contracts, lineage | 1 hr |

### Part 4: Build it & practise
| File | What it is |
|---|---|
| [15-case-study-ecommerce-warehouse.md](15-case-study-ecommerce-warehouse.md) ⭐ | **Mini project:** build a full star schema (date, customer SCD2, product dims + sales fact) from Chapter 1's OLTP data, with load SQL and tests ([project/](project/)) |
| [16-design-case-studies.md](16-design-case-studies.md) | Interview-style design walkthroughs: ride-sharing, banking, music streaming, ad clicks, HR, inventory |
| [17-exercises.md](17-exercises.md) | 30 exercises: identify the grain, design, SQL, SCD, critique |
| [18-solutions.md](18-solutions.md) | Solutions to every exercise and "Try it yourself" question |
| [19-interview-questions.md](19-interview-questions.md) | 60 data modeling interview questions with answers |
| [20-practice-plan-and-checklist.md](20-practice-plan-and-checklist.md) | 3-week plan, books, checklist |

## How to use this chapter
1. **Concepts first, then SQL.** Every pattern has a "why" before the "how".
2. **Run the SQL.** The examples use **PostgreSQL** and build a warehouse (schema `dw`) on top of [Chapter 1's practice data](../chapter-01-sql/sample-data/postgresql.sql), which acts as the OLTP source. Load that script first. Blocks with a markdown table after them show the exact result.
3. **Draw before you build.** For every design exercise, sketch the tables and their keys on paper first. Interviews are whiteboard exercises.
4. Blocks starting with a comment like `-- Databricks` or `-- Snowflake` show other platforms' syntax and aren't run.

## Learning path
```
01 Why ─► 02 ER & normalization ─► 03 Warehouse/lake/lakehouse
                                          │
      ┌───────────────────────────────────┘
      ▼
04 DIMENSIONAL BASICS ⭐ ─► 05 Facts ─► 06 Dimensions ─► 07 SCD ⭐ ─► 08 Advanced patterns
                                                                        │
      ┌─────────────────────────────────────────────────────────────────┘
      ▼
09 Data Vault ─► 10 OBT/modern ─► 11 LAKEHOUSE ⭐ ─► 12 NoSQL ─► 13 Performance ─► 14 Naming/contracts
                                                                        │
      ┌─────────────────────────────────────────────────────────────────┘
      ▼
15 CASE STUDY PROJECT ⭐ ─► 16 Design case studies ─► 17–20 Practice & interview
```

## Key references (books worth reading)
| Book | Why |
|---|---|
| *The Data Warehouse Toolkit* (Kimball & Ross, 3rd ed.) | **The** dimensional modeling reference. Chapters 1–3 and 5 are must-reads |
| *Building a Scalable Data Warehouse with Data Vault 2.0* (Linstedt & Olschimke) | Data Vault |
| *Fundamentals of Data Engineering* (Reis & Housley) | Where modeling fits in the modern data lifecycle |
| *Designing Data-Intensive Applications* (Kleppmann) | Storage, data models and distributed-systems depth |

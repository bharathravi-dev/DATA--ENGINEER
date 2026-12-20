# Chapter 1: SQL & Databases

> Part of the [Additional Syllabus](../../ADDITIONAL_SYLLABUS.md) (topics not covered in the course).
> Next: [Chapter 2: Python for Data Engineering](../chapter-02-python/README.md)
>
> **Before you start:** No earlier chapter needed. Set up your laptop with [Chapter 0](../../DATA_ENGINEERING_ROADMAP.md#chapter-0-prerequisites--software-setup-) first. The lessons run in the in-browser SQL playground; SQLite, DuckDB or PostgreSQL on your laptop is optional.

## Why this chapter is the most important one

- **SQL is the first filter.** Most data engineering interviews start with a live SQL round. If you fail it, nobody looks at your Spark or cloud skills.
- **SQL is everywhere in data engineering:** Databricks SQL, Spark SQL, Hive, Snowflake, BigQuery, Redshift, dbt and Airflow SQL tasks all use it.
- **Different databases speak slightly different SQL.** A data engineer moves data *between* systems (e.g. MySQL → Databricks → Snowflake), so you must recognise each one's syntax.
- **Not every database uses SQL.** Cassandra, MongoDB, Redis and DynamoDB have their own commands and data models. You'll meet them as pipeline sources and sinks.

## How this chapter is organised

### Part 1: Foundations
| File | What you'll learn | Time |
|---|---|---|
| [00-big-picture.md](00-big-picture.md) | Start here, no code: client/server/network/database, the cloud, the four data roles, the data lifecycle, batch vs streaming | 45 min |
| [01-introduction-to-databases.md](01-introduction-to-databases.md) | What a database is, the types (relational, NewSQL, NoSQL, graph, vector, time-series, warehouse, lakehouse), SQL sub-languages, data types | 2 hrs |
| [02-setup-and-sample-data.md](02-setup-and-sample-data.md) | Install or open a database, load the practice data, understand the tables | 1–2 hrs |
| [03-query-execution-order.md](03-query-execution-order.md) | How the database actually runs your query (the key to avoiding errors) | 1 hr |

### Part 2: Core SQL
| File | What you'll learn | Time |
|---|---|---|
| [04-select-filter-sort.md](04-select-filter-sort.md) | SELECT, WHERE, operators, ORDER BY, LIMIT/TOP, DISTINCT, CASE | 3 hrs |
| [05-null-handling.md](05-null-handling.md) | What NULL really means, three-valued logic, NULL functions, traps | 2 hrs |
| [06-aggregations-group-by.md](06-aggregations-group-by.md) | COUNT/SUM/AVG, GROUP BY, HAVING, conditional aggregation, ROLLUP | 3 hrs |
| [07-string-date-functions.md](07-string-date-functions.md) | String, date, number and conversion functions in every database | 3 hrs |
| [08-joins.md](08-joins.md) | All join types with visuals, self join, anti/semi join, fan-out trap | 4 hrs |
| [09-subqueries-and-ctes.md](09-subqueries-and-ctes.md) | Scalar, correlated and derived subqueries, IN vs EXISTS, CTEs, recursive CTEs | 3 hrs |

### Part 3: Advanced SQL
| File | What you'll learn | Time |
|---|---|---|
| [10-window-functions.md](10-window-functions.md) ⭐ | Ranking, LAG/LEAD, running totals, frames, QUALIFY | 5 hrs |
| [11-set-operations-and-pivot.md](11-set-operations-and-pivot.md) | UNION/INTERSECT/EXCEPT, PIVOT/UNPIVOT | 2 hrs |
| [12-ddl-dml-merge.md](12-ddl-dml-merge.md) | CREATE/ALTER/DROP, INSERT/UPDATE/DELETE, MERGE & upserts, constraints, GRANT/REVOKE | 3 hrs |
| [13-views-transactions-acid.md](13-views-transactions-acid.md) | Views, materialized views, temp tables, transactions, ACID, isolation levels | 2 hrs |
| [14-indexes-and-performance.md](14-indexes-and-performance.md) | Indexes, EXPLAIN plans, sargable queries, partitioning, optimization rules | 3 hrs |
| [15-interview-patterns.md](15-interview-patterns.md) ⭐ | The 12 problem patterns that cover most SQL interview questions | 5 hrs |

### Part 4: Database-specific commands
| File | Database |
|---|---|
| [database-commands/README.md](database-commands/README.md) | **Start here:** side-by-side comparison of all databases |
| [database-commands/sql/postgresql/01-commands.md](database-commands/sql/postgresql/01-commands.md) | PostgreSQL |
| [database-commands/sql/mysql/01-commands.md](database-commands/sql/mysql/01-commands.md) | MySQL / MariaDB |
| [database-commands/sql/sqlserver/01-commands.md](database-commands/sql/sqlserver/01-commands.md) | SQL Server / Azure SQL (T-SQL) |
| [database-commands/sql/oracle/01-commands.md](database-commands/sql/oracle/01-commands.md) | Oracle (PL/SQL) |
| [database-commands/sql/spark-sql-databricks/01-commands.md](database-commands/sql/spark-sql-databricks/01-commands.md) | Spark SQL / Databricks / Delta Lake |
| [database-commands/sql/hive/01-commands.md](database-commands/sql/hive/01-commands.md) | Apache Hive (HiveQL) |
| [database-commands/sql/sqlite/01-commands.md](database-commands/sql/sqlite/01-commands.md) | SQLite |
| [database-commands/sql/duckdb/01-commands.md](database-commands/sql/duckdb/01-commands.md) | DuckDB |
| [database-commands/sql/trino-presto-athena/01-commands.md](database-commands/sql/trino-presto-athena/01-commands.md) | Trino / Presto / Amazon Athena |
| [database-commands/warehouses/snowflake/01-commands.md](database-commands/warehouses/snowflake/01-commands.md) | Snowflake |
| [database-commands/warehouses/bigquery/01-commands.md](database-commands/warehouses/bigquery/01-commands.md) | Google BigQuery |
| [database-commands/warehouses/redshift/01-commands.md](database-commands/warehouses/redshift/01-commands.md) | Amazon Redshift |
| [database-commands/warehouses/azure-synapse-fabric/01-commands.md](database-commands/warehouses/azure-synapse-fabric/01-commands.md) | Azure Synapse Analytics / Microsoft Fabric Warehouse |
| [database-commands/warehouses/clickhouse/01-commands.md](database-commands/warehouses/clickhouse/01-commands.md) | ClickHouse |
| [database-commands/warehouses/teradata/01-commands.md](database-commands/warehouses/teradata/01-commands.md) | Teradata |
| [database-commands/nosql/cassandra/01-commands.md](database-commands/nosql/cassandra/01-commands.md) | Apache Cassandra (CQL) |
| [database-commands/nosql/mongodb/01-commands.md](database-commands/nosql/mongodb/01-commands.md) | MongoDB (MQL) |
| [database-commands/nosql/redis/01-commands.md](database-commands/nosql/redis/01-commands.md) | Redis |
| [database-commands/nosql/dynamodb/01-commands.md](database-commands/nosql/dynamodb/01-commands.md) | Amazon DynamoDB |
| [database-commands/nosql/cosmosdb/01-commands.md](database-commands/nosql/cosmosdb/01-commands.md) | Azure Cosmos DB |
| [database-commands/nosql/elasticsearch/01-commands.md](database-commands/nosql/elasticsearch/01-commands.md) | Elasticsearch / OpenSearch |
| [database-commands/nosql/hbase/01-commands.md](database-commands/nosql/hbase/01-commands.md) | Apache HBase |
| [database-commands/nosql/neo4j/01-commands.md](database-commands/nosql/neo4j/01-commands.md) | Neo4j (Cypher) |
| [database-commands/vector/qdrant/01-commands.md](database-commands/vector/qdrant/01-commands.md) | Qdrant (vector database: REST + Python) |
| [database-commands/vector/pgvector/01-commands.md](database-commands/vector/pgvector/01-commands.md) | pgvector (vector search inside PostgreSQL) |

### Part 5: Practice & interview
| File | What it is |
|---|---|
| [16-exercises.md](16-exercises.md) | 36 mixed-topic exercises (easy → hard, plus NoSQL, graph and vector) |
| [17-solutions.md](17-solutions.md) | Solutions to every exercise and every "Try it yourself" question (open only after trying) |
| [18-interview-questions.md](18-interview-questions.md) | 79 theory questions with answers (now including graph, vector, time-series and NewSQL), plus scenario questions |
| [19-practice-plan-and-checklist.md](19-practice-plan-and-checklist.md) | 6-week plan, online platforms, completion checklist |

### Practice data
| Folder | Contents |
|---|---|
| [sample-data/](sample-data/) | The same practice data as a ready-to-run script for **PostgreSQL, MySQL, SQL Server, Oracle, Spark/Databricks, Snowflake, BigQuery, Cassandra and MongoDB** |

## How to study each file

1. **Read the concept section first.** Don't skip the "why".
2. **Predict, then run.** Before running each query, write down what you think the output will be, then compare with the "Expected output".
3. **Type the queries; don't copy and paste them.** Typing builds muscle memory for the interview.
4. **Read the "Across databases" table** in each file. Interviewers often ask "how would you do this in SQL Server / Snowflake?"
5. **Do the "Try it yourself" questions** at the end of each file before moving on.
6. **Revise with the "Common mistakes" section.** Those are the exact traps interviewers set.

## Which database should I practise on?

| If your target job uses… | Practise mainly on | Also read |
|---|---|---|
| Databricks / Azure (most common in India) | **PostgreSQL** for learning + **Databricks SQL** | SQL Server (Azure SQL is a common source) |
| AWS | PostgreSQL + Redshift / Athena | MySQL, DynamoDB |
| GCP | PostgreSQL + BigQuery | — |
| Snowflake | PostgreSQL + Snowflake | — |

**Recommendation:** Learn all the concepts on **PostgreSQL**, which is free and closest to standard SQL. Then use the database-commands files to learn the differences. The concepts are about 90% the same everywhere.

## Learning path diagram

```
01 Intro ─► 02 Setup ─► 03 Execution order
                              │
      ┌───────────────────────┘
      ▼
04 SELECT ─► 05 NULL ─► 06 GROUP BY ─► 07 Functions ─► 08 JOINS ─► 09 Subqueries/CTE
                                                                         │
      ┌──────────────────────────────────────────────────────────────────┘
      ▼
10 WINDOW ⭐ ─► 11 Set ops ─► 12 DDL/DML/MERGE ─► 13 Transactions ─► 14 Performance
                                                                         │
      ┌──────────────────────────────────────────────────────────────────┘
      ▼
15 Interview patterns ⭐ ─► 16 Exercises ─► 18 Interview Q ─► 19 Online practice (100+ problems)

Side track (anytime after 08): database-commands/ (one database per day)
```

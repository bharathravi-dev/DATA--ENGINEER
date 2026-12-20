# 19: 6-Week Practice Plan & Completion Checklist

## Daily routine (about 1.5–2 hours, alongside the course)
| Time | Activity |
|---|---|
| 45 min | Read one topic file and run every example (predict the output first) |
| 30 min | The "Try it yourself" questions for that file |
| 30 min | 2 online problems (LeetCode / DataLemur / StrataScratch) |
| 10 min | Revise yesterday's "Common mistakes" section |

## 6-week plan
| Week | Topic files | Database commands (side track) | Online target |
|---|---|---|---|
| 1 | 01 Intro, 02 Setup, 03 Execution order, 04 SELECT, 05 NULL | [PostgreSQL](database-commands/sql/postgresql/01-commands.md) | LeetCode SQL 50: the first 15 (select, basic joins) |
| 2 | 06 GROUP BY, 07 Functions, 08 Joins | [MySQL](database-commands/sql/mysql/01-commands.md), [SQL Server](database-commands/sql/sqlserver/01-commands.md) | 15 more (aggregation, joins) |
| 3 | 09 Subqueries/CTEs, 10 Window functions ⭐ | [Spark SQL / Databricks](database-commands/sql/spark-sql-databricks/01-commands.md) | Finish SQL 50 + 10 window-function problems |
| 4 | 11 Set ops/Pivot, 12 DDL/DML/MERGE, 13 Transactions | [Snowflake](database-commands/warehouses/snowflake/01-commands.md) or [BigQuery](database-commands/warehouses/bigquery/01-commands.md) or [Redshift](database-commands/warehouses/redshift/01-commands.md) | DataLemur: 15 easy/medium |
| 5 | 14 Performance, 15 Interview patterns ⭐ | [Oracle](database-commands/sql/oracle/01-commands.md), [Hive](database-commands/sql/hive/01-commands.md) | DataLemur/StrataScratch: 15 medium |
| 6 | 16 Exercises (all), 18 Interview questions (aloud) | [Cassandra](database-commands/nosql/cassandra/01-commands.md), [MongoDB](database-commands/nosql/mongodb/01-commands.md), [Redis](database-commands/nosql/redis/01-commands.md), [DynamoDB](database-commands/nosql/dynamodb/01-commands.md) | 10 hard + 2 timed mock interviews |

**After week 6:** 2 problems a day for maintenance, plus one mock SQL interview a week.

## Online practice platforms
| Platform | Best for | Notes |
|---|---|---|
| **LeetCode**: "SQL 50" study plan | Fundamentals → window functions | Free tier covers most of it; choose PostgreSQL or MySQL |
| **DataLemur** | Real company-style data questions | Many free questions; great explanations |
| **StrataScratch** | Real interview questions from FAANG and product companies | Filter by difficulty and company |
| **HackerRank SQL** | Basics, and some company screening tests | Many service-based companies use it for screening |
| **SQLZoo / SQLBolt** | Absolute basics, interactive | Week 1 warm-up |
| **pgexercises.com** | PostgreSQL-specific practice | Good for joins and aggregates |
| **Databricks Free Edition** | Practising Spark SQL on real Delta tables | Combine with the course |

**Problem-solving rule:** if you're stuck for 20 minutes, read the solution, then **close it and re-solve the problem from scratch the next day**. Keep a "mistakes log": one line per mistake.

## Chapter 1 completion checklist

### Concepts
- [ ] I can explain OLTP vs OLAP, SQL vs NoSQL and the CAP theorem with examples
- [ ] I know the main data types and their differences across databases (DATETIME2, VARCHAR2, STRING, INT64…)
- [ ] I can explain the logical order of execution and fix alias, aggregate and window errors

### Core SQL
- [ ] SELECT, WHERE (all operators), ORDER BY with NULL ordering, LIMIT/TOP/FETCH
- [ ] I avoid the NULL traps: `= NULL`, `NOT IN`, `<>` dropping NULLs, COUNT(col), AVG
- [ ] GROUP BY, HAVING, conditional aggregation, ROLLUP, string aggregation
- [ ] String and date functions in PostgreSQL and in my target database (plus the DATEDIFF argument-order trap)
- [ ] All join types, ON vs WHERE, anti/semi joins, the fan-out trap, self joins
- [ ] Scalar/correlated subqueries, IN vs EXISTS, CTE chains, recursive CTEs

### Advanced SQL
- [ ] ROW_NUMBER / RANK / DENSE_RANK / NTILE, and I know which to use when
- [ ] LAG/LEAD, FIRST/LAST_VALUE, running totals, moving averages
- [ ] ROWS vs RANGE and the default-frame trap
- [ ] UNION vs UNION ALL, EXCEPT for reconciliation, pivot/unpivot
- [ ] CREATE/ALTER/CTAS, UPDATE with JOIN in 2+ databases, DELETE vs TRUNCATE vs DROP
- [ ] MERGE / upserts in PostgreSQL, MySQL, SQL Server and Databricks; dedupe the source first; null-safe change detection
- [ ] Idempotency patterns
- [ ] Views vs materialized views, transactions, ACID, isolation levels, deadlocks
- [ ] Indexes (clustered, composite, covering), EXPLAIN plans, sargable filters, partitioning

### Patterns (I can solve these in ≤ 15 minutes without help)
- [ ] Nth highest · top N per group · dedup latest · anti-join · X-and-Y / X-not-Y
- [ ] Gaps & islands · period-over-period growth · running totals/YTD · percent of total
- [ ] Sessionization · retention · hierarchy (recursive) · pivot · median · date-series fill

### Databases
- [ ] I can connect to, explore and describe tables in PostgreSQL, MySQL, SQL Server and Databricks
- [ ] I know my target warehouse's specifics (Snowflake / BigQuery / Redshift): loading, cost and performance
- [ ] I can explain Cassandra data modeling (partition/clustering keys, query-first design)
- [ ] I can write MongoDB find/update/aggregate queries
- [ ] I know when and how Redis and DynamoDB are used
- [ ] I can write a simple Cypher query and say when a graph database beats SQL joins
- [ ] I can explain embeddings, cosine distance and HNSW, and run a filtered search in Qdrant or pgvector
- [ ] I can say when to use a time-series database (TimescaleDB, InfluxDB) and a NewSQL database (CockroachDB, Spanner)

### Practice
- [ ] All "Try it yourself" questions done
- [ ] All 36 exercises in 16-exercises.md done
- [ ] 100+ online problems solved
- [ ] 2 timed mock interviews done
- [ ] All 79 interview questions answered aloud

---

**Next chapter:** [Chapter 2: Python for Data Engineering](../chapter-02-python/README.md)

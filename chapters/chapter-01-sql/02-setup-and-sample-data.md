# 02: Setup & Sample Data

## What you'll learn
- How to get a database to practise on (online, local or cloud), for every database in this chapter
- How to load the practice data
- What each practice table contains, and which "tricky" rows were added on purpose

---

## 1. Pick where to practise

### Option A: zero install (start today)
| Database | Free online option |
|---|---|
| PostgreSQL, MySQL, SQL Server | db-fiddle.com, sqlfiddle.com, onecompiler.com: choose the database, paste the script from `sample-data/`, run |
| Oracle | Oracle Live SQL (livesql.oracle.com, free account) |
| Databricks | **Databricks Free Edition** (free account): SQL editor or notebook |
| Snowflake | 30-day free trial account |
| BigQuery | BigQuery Sandbox (free, no credit card; some DML limits apply) |
| MongoDB | MongoDB Atlas free tier (M0 cluster) |
| Cassandra | DataStax Astra DB free tier |
| Redis | Redis Cloud free tier, or try.redis.io-style online consoles |

### Option B: local install (best for serious practice)
**PostgreSQL on macOS (recommended main database)**
```bash
brew install postgresql@16
brew services start postgresql@16
createdb practice
psql -d practice -f sample-data/postgresql.sql
psql -d practice            # opens the interactive shell
```

**Any database with Docker** (install Docker Desktop first):
```bash
# PostgreSQL
docker run -d --name pg    -e POSTGRES_PASSWORD=practice -p 5432:5432 postgres:16
# MySQL
docker run -d --name mysql -e MYSQL_ROOT_PASSWORD=practice -p 3306:3306 mysql:8.4
# SQL Server (on Apple Silicon this runs under emulation, which is slow; Azure SQL Edge is lighter)
docker run -d --name mssql -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD='Practice#2026' -p 1433:1433 mcr.microsoft.com/mssql/server:2022-latest
# Oracle Free
docker run -d --name oracle -e ORACLE_PASSWORD=practice -p 1521:1521 gvenzl/oracle-free
# Cassandra
docker run -d --name cassandra -p 9042:9042 cassandra:5
# MongoDB
docker run -d --name mongo -p 27017:27017 mongo:8
# Redis
docker run -d --name redis -p 6379:6379 redis:7
# Neo4j (graph). Browser UI at http://localhost:7474, drivers on 7687. The password must be at least 8 characters.
docker run -d --name neo4j -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/password123 neo4j:5
# Qdrant (vector). REST API and dashboard at http://localhost:6333/dashboard, gRPC on 6334
docker run -d --name qdrant -p 6333:6333 -p 6334:6334 qdrant/qdrant
# PostgreSQL with pgvector (vector search inside Postgres). Port 5433, so it can run next to the plain Postgres above
docker run -d --name pgvector -e POSTGRES_PASSWORD=practice -p 5433:5432 pgvector/pgvector:pg17
docker exec -it pgvector psql -U postgres -c "CREATE EXTENSION IF NOT EXISTS vector;"
```
> These passwords are throwaway values for a local practice container only. Never reuse them anywhere real.

**GUI tools (optional):** DBeaver (free, connects to almost everything), pgAdmin (Postgres), MySQL Workbench, SSMS / Azure Data Studio (SQL Server), SQL Developer (Oracle), MongoDB Compass, Neo4j Browser (built in at :7474), Qdrant dashboard (built in at :6333/dashboard).

---

## 2. Load the practice data

Each file in [`sample-data/`](sample-data/) creates **the same tables with the same rows**, written in that database's syntax:

| File | Database | How to run |
|---|---|---|
| [postgresql.sql](sample-data/postgresql.sql) | PostgreSQL, Redshift | `psql -d practice -f postgresql.sql` |
| [mysql.sql](sample-data/mysql.sql) | MySQL 8+, MariaDB | `mysql -u root -p < mysql.sql` |
| [sqlserver.sql](sample-data/sqlserver.sql) | SQL Server 2016+, Azure SQL | SSMS / Azure Data Studio, or `sqlcmd -i` |
| [oracle.sql](sample-data/oracle.sql) | Oracle 12c+ | SQL Developer, Live SQL, or `sqlplus @oracle.sql` |
| [spark-databricks.sql](sample-data/spark-databricks.sql) | Databricks, Spark SQL | Databricks SQL editor or a `%sql` cell |
| [snowflake.sql](sample-data/snowflake.sql) | Snowflake | Snowsight worksheet → Run All |
| [bigquery.sql](sample-data/bigquery.sql) | BigQuery | BigQuery console editor |
| [cassandra.cql](sample-data/cassandra.cql) | Cassandra | `cqlsh -f cassandra.cql` |
| [mongodb.js](sample-data/mongodb.js) | MongoDB | `mongosh mongodb.js` |

**Every script is safe to rerun.** It drops and recreates the tables, so if you break the data while practising UPDATE / DELETE / MERGE, just rerun it.

**Check that it worked:** `SELECT COUNT(*) FROM employees;` should return **9**.

> Comparing the files side by side is a learning exercise in itself. Open `postgresql.sql` and `oracle.sql` together and notice: `VARCHAR` vs `VARCHAR2`, `DATE '...'` literals, no multi-row INSERT in Oracle, and the PL/SQL block used instead of `DROP TABLE IF EXISTS`.

---

## 3. The practice tables

### Entity-relationship diagram
```
 departments                employees                      customers
 ┌────────────┐            ┌──────────────┐               ┌───────────────┐
 │ dept_id PK │◄───────────│ dept_id FK   │               │ customer_id PK│◄──┐
 │ dept_name  │            │ emp_id PK    │◄──┐           │ customer_name │   │
 │ location   │            │ emp_name     │   │ manager_id│ city          │   │
 └────────────┘            │ manager_id FK│───┘ (self)    │ signup_date   │   │
                           │ salary       │               └───────────────┘   │
                           │ hire_date    │                                   │
                           │ email        │      orders                       │
                           └──────────────┘     ┌──────────────┐              │
                                                │ order_id PK  │              │
 products                  order_items          │ customer_id FK│─────────────┘
 ┌──────────────┐         ┌──────────────┐      │ order_date   │
 │ product_id PK│◄────────│ product_id FK│      │ amount       │
 │ product_name │         │ order_id FK  │─────►│ status       │
 │ category     │         │ quantity     │      └──────────────┘
 │ price        │         └──────────────┘
 └──────────────┘          (bridge table: orders ↔ products is many-to-many)

 customer_updates (customer_id, city, updated_at)   ← change log with duplicates
 logins (user_id, login_date)                        ← for streak problems
```

### departments (4 rows)
| dept_id | dept_name | location |
|---|---|---|
| 1 | Engineering | Bangalore |
| 2 | Sales | Mumbai |
| 3 | HR | Chennai |
| 4 | Marketing | Delhi |

### employees (9 rows)
| emp_id | emp_name | dept_id | manager_id | salary | hire_date | email |
|---|---|---|---|---|---|---|
| 101 | Asha | 1 | NULL | 150000 | 2018-03-15 | asha@co.com |
| 102 | Ravi | 1 | 101 | 120000 | 2019-07-01 | ravi@co.com |
| 103 | Meena | 1 | 101 | 120000 | 2020-01-10 | NULL |
| 104 | Karthik | 1 | 102 | 90000 | 2021-06-20 | karthik@co.com |
| 105 | Priya | 2 | 101 | 110000 | 2019-11-05 | priya@co.com |
| 106 | Arjun | 2 | 105 | 70000 | 2022-02-14 | arjun@co.com |
| 107 | Divya | 2 | 105 | 75000 | 2021-09-30 | NULL |
| 108 | Suresh | 3 | 101 | 65000 | 2020-05-18 | suresh@co.com |
| 109 | Lakshmi | NULL | 106 | 80000 | 2023-01-09 | lakshmi@co.com |

### customers (5 rows)
| customer_id | customer_name | city | signup_date |
|---|---|---|---|
| 1 | Anil | Bangalore | 2025-11-01 |
| 2 | Bhavna | Mumbai | 2025-12-15 |
| 3 | Chetan | Chennai | 2026-01-07 |
| 4 | Deepa | Hyderabad | 2026-02-01 |
| 5 | Farhan | Pune | 2026-02-20 |

### products (4 rows)
| product_id | product_name | category | price |
|---|---|---|---|
| 1 | Laptop | Electronics | 60000 |
| 2 | Mouse | Electronics | 800 |
| 3 | Desk | Furniture | 12000 |
| 4 | Chair | Furniture | 7000 |

### orders (8 rows)
| order_id | customer_id | order_date | amount | status |
|---|---|---|---|---|
| 1 | 1 | 2026-01-05 | 60800 | DELIVERED |
| 2 | 2 | 2026-01-12 | 800 | DELIVERED |
| 3 | 1 | 2026-02-03 | 12000 | DELIVERED |
| 4 | 3 | 2026-02-15 | 7000 | CANCELLED |
| 5 | 2 | 2026-02-20 | 19000 | DELIVERED |
| 6 | 4 | 2026-03-01 | 60800 | DELIVERED |
| 7 | 1 | 2026-03-10 | 7000 | SHIPPED |
| 8 | 3 | 2026-03-22 | 12800 | DELIVERED |

### order_items (12 rows): which products are in each order
| order_id | product_id | quantity |
|---|---|---|
| 1 | 1 (Laptop) | 1 |
| 1 | 2 (Mouse) | 1 |
| 2 | 2 (Mouse) | 1 |
| 3 | 3 (Desk) | 1 |
| 4 | 4 (Chair) | 1 |
| 5 | 3 (Desk) | 1 |
| 5 | 4 (Chair) | 1 |
| 6 | 1 (Laptop) | 1 |
| 6 | 2 (Mouse) | 1 |
| 7 | 4 (Chair) | 1 |
| 8 | 3 (Desk) | 1 |
| 8 | 2 (Mouse) | 1 |

### customer_updates (7 rows): a change log, like CDC data
| customer_id | city | updated_at |
|---|---|---|
| 1 | Bangalore | 2026-01-01 10:00:00 |
| 1 | Mysore | 2026-02-10 09:30:00 |
| 2 | Mumbai | 2026-01-05 12:00:00 |
| 2 | Mumbai | 2026-01-05 12:00:00 |
| 3 | Chennai | 2026-01-07 08:00:00 |
| 3 | Madurai | 2026-02-01 11:15:00 |
| 3 | Coimbatore | 2026-03-01 18:45:00 |

### logins (11 rows)
| user_id | login dates |
|---|---|
| 1 | Mar 1, 2, 3, 5, 6 |
| 2 | Mar 1, 3 |
| 3 | Mar 2, 3, 4, 5 |

### Org chart (employees.manager_id)
```
Asha (101, CEO)
├── Ravi (102)
│   └── Karthik (104)
├── Meena (103)
├── Priya (105)
│   ├── Arjun (106)
│   │   └── Lakshmi (109)
│   └── Divya (107)
└── Suresh (108)
```

---

## 4. The tricky rows (added on purpose)

Real data is messy, and interview questions test exactly these cases. Remember them:

| Tricky case | Row(s) | What it tests |
|---|---|---|
| Employee with **no department** | Lakshmi (`dept_id` NULL) | INNER vs LEFT JOIN, `NOT IN` NULL trap |
| Department with **no employees** | Marketing | Anti-join, `COUNT(*)` vs `COUNT(col)` |
| Customer with **no orders** | Farhan | LEFT JOIN + `COALESCE` to show 0 |
| **NULL emails** | Meena, Divya | `COUNT(col)`, `IS NULL`, `COALESCE` |
| **Tied salaries** | Ravi & Meena (120000) | ROW_NUMBER vs RANK vs DENSE_RANK |
| Employee **earning more than their manager** | Lakshmi (80000) vs Arjun (70000) | Self join |
| **Cancelled** order | Order 4 | Conditional aggregation, filtering in ON vs WHERE |
| **Exact duplicate** row | customer_updates (2, Mumbai) | Deduplication |
| **Multiple versions** of a record | customer_updates for customers 1 and 3 | "Latest record per key", MERGE source dedupe |
| One order → **many items** | Orders 1, 5, 6, 8 | The join fan-out (duplicate sum) trap |
| **Login streaks** with gaps | logins | Gaps and islands |
| A **4-level hierarchy** | Asha → Priya → Arjun → Lakshmi | Recursive CTE |

---

## 5. Basic shell commands you'll use daily

| Task | PostgreSQL (`psql`) | MySQL (`mysql`) | SQL Server (`sqlcmd`) | Oracle (`sqlplus`) |
|---|---|---|---|---|
| Connect | `psql -h host -U user -d db` | `mysql -h host -u user -p db` | `sqlcmd -S host -U user -d db` | `sqlplus user@//host:1521/service` |
| List databases | `\l` | `SHOW DATABASES;` | `SELECT name FROM sys.databases;` | `SELECT name FROM v$database;` |
| Switch database | `\c db` | `USE db;` | `USE db;` | (connect to another service) |
| List tables | `\dt` | `SHOW TABLES;` | `SELECT name FROM sys.tables;` | `SELECT table_name FROM user_tables;` |
| Describe table | `\d employees` | `DESCRIBE employees;` | `EXEC sp_help 'employees';` | `DESC employees` |
| Run a script | `\i file.sql` | `SOURCE file.sql;` | `:r file.sql` | `@file.sql` |
| Quit | `\q` | `exit` | `exit` | `exit` |

Full command lists for each database: [database-commands/](database-commands/README.md)

**Next:** [03-query-execution-order.md](03-query-execution-order.md)

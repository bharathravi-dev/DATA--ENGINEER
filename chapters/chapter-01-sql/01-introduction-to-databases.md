# 01: Introduction to Databases

## What you'll learn
- What a database and a DBMS are, and why we don't just use Excel or files
- Tables, rows, columns and keys explained simply
- The main families of databases (relational, NoSQL, warehouse, lakehouse) and where each fits in a data pipeline
- Newer types up close: graph (Neo4j), vector (Qdrant, pgvector, Pinecone, Weaviate, Milvus, Chroma), time-series (InfluxDB, TimescaleDB), NewSQL (CockroachDB, Spanner) and multi-model
- OLTP vs OLAP
- What SQL is, and its 5 sub-languages (DDL, DML, DQL, DCL, TCL)
- Common data types and how they differ across databases

---

## 1. What is a database?

A **database** is an organised collection of data that can be stored, searched and updated efficiently.
A **DBMS (Database Management System)** is the software that manages it: PostgreSQL, MySQL, Oracle, MongoDB and so on.

**Analogy:** a database is like a library.
- The **books** are the data.
- The **shelves and catalogue system** are the structure (tables, indexes).
- The **librarian** is the DBMS: you ask for something and the librarian finds it fast. You don't search every shelf yourself.

### Why not just use Excel or CSV files?
| Problem with files | How a database solves it |
|---|---|
| Two people edit at the same time → data gets overwritten | **Concurrency control:** many users read and write safely |
| A crash during a save → a half-written file | **Transactions:** a change is either fully saved or not at all |
| Searching 100 million rows is slow | **Indexes:** find rows without scanning everything |
| Anyone can open and change the file | **Security:** users, roles, permissions |
| Nothing stops bad data (e.g. text in an age column) | **Constraints and data types** |
| Hard to combine data from many files | **SQL joins** |

---

## 2. Relational basics: tables, rows, columns, keys

A **relational database** stores data in **tables** (also called relations).

```
                   employees  (table)
   ┌────────┬──────────┬─────────┬────────┐
   │ emp_id │ emp_name │ dept_id │ salary │   ◄── columns (attributes / fields)
   ├────────┼──────────┼─────────┼────────┤
   │  101   │ Asha     │    1    │ 150000 │   ◄── row (record / tuple)
   │  102   │ Ravi     │    1    │ 120000 │
   │  105   │ Priya    │    2    │ 110000 │
   └────────┴──────────┴─────────┴────────┘
       ▲                    ▲
  primary key          foreign key → departments.dept_id
```

| Term | Meaning | Example |
|---|---|---|
| **Table** | A set of rows with the same columns | `employees` |
| **Row / record** | One item | Asha's details |
| **Column / field** | One attribute, with a fixed data type | `salary INT` |
| **Schema** | (1) the structure of a table, or (2) a namespace that groups tables | `practice.employees` |
| **Primary key (PK)** | Uniquely identifies each row; cannot be NULL | `emp_id` |
| **Foreign key (FK)** | A column that points to a PK in another table | `employees.dept_id → departments.dept_id` |
| **Candidate key** | Any column (or set of columns) that could be the PK | `emp_id`, `email` |
| **Composite key** | A key made of 2+ columns | `(order_id, product_id)` in `order_items` |
| **Natural key** | A key with business meaning | email, PAN number |
| **Surrogate key** | An artificial, system-generated key | auto-increment `id` |

### Relationships
| Type | Example | How it's stored |
|---|---|---|
| **One-to-one** | employee ↔ employee_passport | FK + UNIQUE constraint |
| **One-to-many** | department → many employees | FK on the "many" side (`employees.dept_id`) |
| **Many-to-many** | orders ↔ products | A **bridge (junction) table**: `order_items(order_id, product_id)` |

---

## 3. Families of databases

```
                              DATABASES
        ┌──────────────────────────┼──────────────────────────────┐
   RELATIONAL (SQL)          NoSQL (non-relational)          ANALYTICAL (OLAP)
   ─────────────────    ─────────────────────────────      ──────────────────────
   PostgreSQL           Key-value:    Redis, DynamoDB      Warehouses: Snowflake,
   MySQL / MariaDB      Document:     MongoDB, Cosmos DB     BigQuery, Redshift,
   SQL Server           Wide-column:  Cassandra, HBase       Synapse
   Oracle               Graph:        Neo4j, Neptune       Lakehouse: Databricks
                        Search:       Elasticsearch          (Delta), Iceberg
   NewSQL (distributed) Time-series:  InfluxDB,            Query engines: Hive,
   CockroachDB, Spanner,              TimescaleDB            Spark SQL, Trino, Athena
   YugabyteDB, TiDB     Vector:       Qdrant, Pinecone,
                                      Weaviate, Milvus,
                                      Chroma, pgvector

   MULTI-MODEL (one engine, several of the above): Cosmos DB, ArangoDB,
   PostgreSQL + extensions (JSONB, pgvector, TimescaleDB, PostGIS, Apache AGE)
```

### 3.1 Relational databases (RDBMS)
- Data in tables with a **fixed schema**; relationships via keys; queried with **SQL**
- Strong **ACID** guarantees (covered in [13-views-transactions-acid.md](13-views-transactions-acid.md))
- Best for: transactions such as banking, orders, inventory and user accounts
- Examples: PostgreSQL, MySQL, SQL Server, Oracle
- **NewSQL / distributed SQL** (CockroachDB, Spanner, YugabyteDB, TiDB) is relational too: the same SQL and ACID, spread over many machines (see 3.3.4)

### 3.2 NoSQL databases
"NoSQL" = "Not only SQL". They were built for **huge scale, flexible schemas or very fast lookups**.

| Type | How data looks | Example | Typical use |
|---|---|---|---|
| **Key-value** | `key → value` | Redis, DynamoDB | Caching, sessions, shopping carts |
| **Document** | JSON documents | MongoDB, Cosmos DB | Product catalogues, user profiles, app backends |
| **Wide-column** | Rows partitioned by key, flexible columns | Cassandra, HBase | IoT, time-series, messaging, huge write volumes |
| **Graph** | Nodes + edges | Neo4j | Social networks, fraud rings, recommendations |
| **Search** | Inverted index | Elasticsearch, OpenSearch | Full-text search, log analytics |
| **Time-series** | `(time, tags, values)`, appended in time order | InfluxDB, TimescaleDB, Prometheus | Sensor and GPS readings, app and pipeline metrics |
| **Vector** | `id + list of numbers (embedding) + metadata` | Qdrant, Pinecone, Weaviate, Milvus, Chroma, pgvector | "Find similar" search, recommendations, AI chat over documents (RAG) |

Two more labels you will meet. They are not NoSQL, but they sit next to it:
- **NewSQL / distributed SQL** (CockroachDB, Google Spanner, YugabyteDB, TiDB): normal SQL and ACID transactions, spread across many machines.
- **Multi-model** (Cosmos DB, ArangoDB, PostgreSQL with extensions): one engine that stores several of the models above.

### 3.3 Graph, vector, time-series and NewSQL, up close
The table above is the short version. These four types come up more and more in data-engineering work, so here is each one with a FoodRun example.

#### 3.3.1 Graph databases (Neo4j, Amazon Neptune, ArangoDB, Memgraph)
**In plain words:** a graph database stores *things* and the *links between them*. A thing is a **node** (Anil, an order, Punjab Dhaba). A link is a **relationship**, also called an **edge** (ORDERED, FROM). Both can carry **properties** (`name: 'Anil'`, `total: 339`).

```
 (Anil:Customer) ─ORDERED─► (Order 102) ─FROM─► (Punjab Dhaba:Restaurant)
                                                        ▲
 (Deepa:Customer) ─ORDERED─► (Order 109) ─FROM──────────┘
```

Question: *"Which other customers ordered from a restaurant Anil ordered from?"* In SQL you join `orders` to itself through `restaurants`. In Neo4j you draw the path with **Cypher**:

```cypher
MATCH (a:Customer {name: 'Anil'})-[:ORDERED]->(:Order)-[:FROM]->(r:Restaurant)
      <-[:FROM]-(:Order)<-[:ORDERED]-(other:Customer)
WHERE other <> a
RETURN DISTINCT other.name, r.name;      -- Deepa (Udupi Upahar, Punjab Dhaba)
```

```sql
-- The same question in SQL (runs in the playground)
SELECT DISTINCT c2.customer_name, r.restaurant_name
FROM orders o1
JOIN restaurants r ON r.restaurant_id = o1.restaurant_id
JOIN orders o2     ON o2.restaurant_id = r.restaurant_id AND o2.customer_id <> o1.customer_id
JOIN customers c2  ON c2.customer_id = o2.customer_id
WHERE o1.customer_id = 1;
```

For one or two hops, SQL is fine. A graph database wins when the path is long or of unknown length ("friends of friends of friends", "is this card linked to a known fraudster within 5 hops?"). It follows stored links from node to node (**index-free adjacency**) instead of running a join per hop.

| Point | Detail |
|---|---|
| Two graph models | **Property graph** (Neo4j, Neptune, Memgraph: nodes + relationships + properties) and **RDF triples** (`subject → predicate → object`, used for knowledge graphs) |
| Query languages | **Cypher** (Neo4j, Memgraph), **Gremlin** (Neptune, JanusGraph, Cosmos DB), **SPARQL** (RDF), **GQL** (the ISO graph query standard from 2024, close to Cypher) |
| Good for | Fraud rings, recommendations ("people who ordered this also ordered…"), social networks, knowledge graphs, **data lineage** (which table feeds which dashboard) |
| Poor for | Big aggregations ("revenue per month for 5 years"). Use SQL or a warehouse for those |
| Data engineer's job | Turn relational rows into nodes and relationships (`LOAD CSV`, the Neo4j Spark connector), and keep them in sync |

Commands: [database-commands/nosql/neo4j/01-commands.md](database-commands/nosql/neo4j/01-commands.md).

#### 3.3.2 Vector databases (Qdrant, Pinecone, Weaviate, Milvus, Chroma, pgvector)
**In plain words:** a vector database finds things that are **similar in meaning**, not things that match exactly. A FoodRun customer types *"crispy South Indian breakfast"*. No dish has those words, but Masala Dosa should come first. `LIKE '%breakfast%'` can't do that. A vector database can.

How it works, in three steps:
1. An **embedding model** (a small AI model) turns each piece of text, or each image, into a list of numbers called a **vector** or **embedding**. Real ones have 384, 768 or 1536 numbers. Texts with similar meaning get vectors that are close together.
2. The database stores each vector with an id and some **metadata** (Qdrant calls it the **payload**): price, is_veg, restaurant.
3. To search, you embed the question the same way and ask for the **nearest** vectors. This is **similarity search**, also called **k-nearest-neighbour (kNN) search**.

A toy example with 3 numbers per dish (made-up meanings: *rich curry*, *South Indian tiffin*, *sweet*):
```
 dish               vector             cosine similarity to the query [0.10, 0.95, 0.05]
 Masala Dosa        [0.1, 0.9, 0.0]    0.999   ← nearest
 Ghee Roast Dosa    [0.2, 0.9, 0.1]    0.992
 Double Ka Meetha   [0.0, 0.1, 0.9]    0.162
 Dal Makhani        [0.8, 0.0, 0.1]    0.110
 Butter Chicken     [0.9, 0.0, 0.1]    0.110
```

| Term | Meaning |
|---|---|
| **Distance metric** | How "close" is measured. **Cosine** (the angle between vectors; the usual choice for text), **dot product**, **Euclidean (L2)** |
| **Exact (flat) search** | Compare the query to every vector. Correct, but slow at millions of vectors |
| **ANN (approximate nearest neighbour)** | An index that checks only a small part of the data and is nearly always right. Much faster |
| **HNSW** | The most common ANN index: a layered graph of "neighbour" links that the search walks through. Others: IVF, PQ (compression) |
| **Filtering** | "Similar dishes, but only veg and under ₹300." The database applies metadata filters during the search |
| **Hybrid search** | Combine vector similarity with keyword (BM25) search, for exact words such as dish names |
| **RAG** | Retrieval-augmented generation: find the most relevant documents with vector search, then give them to an AI chat model as context |

The main products:

| Product | What it is | Notes |
|---|---|---|
| **Qdrant** | Open-source vector database written in Rust. Self-host (Docker) or Qdrant Cloud | **Collection** ≈ table, **point** ≈ row (id + vector + JSON payload). Strong payload filtering, REST + gRPC, Python client |
| **Pinecone** | Fully managed cloud service only | Serverless, no servers to run; **index** + **namespace** |
| **Weaviate** | Open source, self-host or cloud | Built-in modules that call embedding models for you; hybrid search; GraphQL + REST |
| **Milvus** (Zilliz Cloud) | Open source, distributed | Built for billions of vectors; many index types; GPU support |
| **Chroma** | Lightweight, runs inside your Python process | Great for prototypes and notebooks |
| **pgvector** | PostgreSQL extension | A `VECTOR(n)` column type and distance operators. Your vectors sit next to your relational data, with normal SQL, joins and ACID |
| Built into other databases | Elasticsearch/OpenSearch kNN, MongoDB Atlas Vector Search, Redis, Oracle 23ai `VECTOR`, SQL Server 2025 `VECTOR`, Snowflake `VECTOR`, BigQuery `VECTOR_SEARCH`, Databricks Vector Search | Often enough when you already run that database |

pgvector shows the idea in plain SQL (PostgreSQL only; the SQLite playground can't run it):
```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE dish_vectors (
  item_id   INT PRIMARY KEY REFERENCES menu_items(item_id),
  embedding VECTOR(3)                    -- real models: VECTOR(384), VECTOR(1536)
);
INSERT INTO dish_vectors VALUES
  (4, '[0.1,0.9,0.0]'), (14, '[0.2,0.9,0.1]'), (3, '[0.0,0.1,0.9]'), (7, '[0.9,0.0,0.1]');

-- <=> cosine distance (smaller = closer), <-> Euclidean, <#> negative dot product
SELECT m.item_name, d.embedding <=> '[0.1,0.95,0.05]' AS distance
FROM dish_vectors d JOIN menu_items m USING (item_id)
WHERE m.is_veg = TRUE                    -- a normal filter, joined to normal tables
ORDER BY distance
LIMIT 3;

CREATE INDEX ON dish_vectors USING hnsw (embedding vector_cosine_ops);   -- ANN index
```

**Qdrant or pgvector?** Start with pgvector if you already run PostgreSQL and have up to a few million vectors. Move to a dedicated vector database (Qdrant, Milvus, Pinecone) when you have tens of millions of vectors or more, need heavy filtered search at low latency, or need to scale search separately from your OLTP database.

**What the data engineer builds** is the pipeline around it: split documents into **chunks** → call the embedding model in batches → **upsert** vectors with their payload → keep them in sync when the source text changes (CDC) → **re-embed everything** when you change the model. Vectors from two different models can't be compared.

Commands: [Qdrant](database-commands/vector/qdrant/01-commands.md) · [pgvector](database-commands/vector/pgvector/01-commands.md).

#### 3.3.3 Time-series databases (InfluxDB, TimescaleDB, Prometheus, QuestDB)
**In plain words:** time-series data is *"a value at a moment"*, arriving all the time and almost never updated. FoodRun example: each rider's phone sends its location and speed every 5 seconds.

```
 time                  partner   lat       lon       speed_kmh
 2026-03-01 19:00:00   Ramesh    12.9716   77.5946   22
 2026-03-01 19:00:05   Ramesh    12.9720   77.5950   25
 2026-03-01 19:00:10   Ramesh    12.9726   77.5957   27
```

You *can* keep this in a normal table. A time-series database earns its place when the write rate is high and almost every query is "per time window":

| Feature | What it does |
|---|---|
| Time partitioning | Stores data in chunks by time, so "last hour" reads only the newest chunk |
| Compression | Readings next to each other are similar, so they compress 10× or more |
| Time-bucket functions | `time_bucket('1 minute', time)` (TimescaleDB) or `GROUP BY time(1m)` (InfluxQL) |
| Retention and downsampling | Keep 5-second data for 7 days and 1-minute averages for 2 years, automatically |
| InfluxDB vocabulary | **measurement** ≈ table, **tags** = indexed labels (partner, city), **fields** = the values (speed), plus the timestamp |

```sql
-- TimescaleDB is PostgreSQL + an extension, so it is still SQL
SELECT time_bucket('1 minute', time) AS minute, partner_id, AVG(speed_kmh) AS avg_speed
FROM partner_pings
WHERE time > now() - INTERVAL '1 hour'
GROUP BY minute, partner_id
ORDER BY minute;
```

Prometheus is the time-series store most teams use to **monitor** systems, including pipelines (job duration, rows loaded, lag). Cassandra and warehouses also hold time-series data. Pick a dedicated database for heavy, real-time window queries.

#### 3.3.4 NewSQL / distributed SQL (CockroachDB, Spanner, YugabyteDB, TiDB)
**In plain words:** "we outgrew one PostgreSQL server, but we still need SQL, joins and transactions." NewSQL databases look like a normal SQL database to your code, and spread the data across many machines, even across regions.

| Point | Detail |
|---|---|
| How | Data is split into ranges. Each range is copied to 3+ machines that agree on every write with a consensus protocol (**Raft** or **Paxos**). Spanner also uses very accurate clocks (**TrueTime**) |
| Compatibility | CockroachDB and YugabyteDB speak the **PostgreSQL** protocol. TiDB speaks **MySQL**. Spanner has GoogleSQL and a PostgreSQL dialect |
| CAP | **CP**: during a network split, the minority side stops taking writes rather than serve wrong data |
| Cost | Each write waits for a majority of copies, so writes are slower than on one server, and the system is more complex to run |

#### 3.3.5 Multi-model databases
One engine, several data models:
- **Azure Cosmos DB:** document (NoSQL API), MongoDB API, Cassandra API, Gremlin (graph) API and Table (key-value) API.
- **ArangoDB:** document + graph + key-value in one query language (AQL).
- **PostgreSQL with extensions:** JSONB (document), pgvector (vector), TimescaleDB (time-series), PostGIS (maps and locations), Apache AGE (graph with Cypher).

The trade-off: fewer systems to run, but each model is usually less tuned than a specialist database.

#### 3.3.6 Which type for which question?
| Your question sounds like… | Reach for |
|---|---|
| "Get order 102 and update its status, safely" | Relational (OLTP) |
| "Session or cart for user 42, in under a millisecond" | Key-value |
| "Store items whose fields differ a lot" | Document |
| "Who is connected to whom, several hops away?" | Graph |
| "What is *similar in meaning* to this?" | Vector |
| "What happened in each minute of the last hour?" | Time-series |
| "Relational, but too big for one server or across regions" | NewSQL |
| "Totals over years of history" | Warehouse / lakehouse |

### 3.4 SQL vs NoSQL
| | SQL (relational) | NoSQL |
|---|---|---|
| Schema | Fixed; defined up front | Flexible (schema-on-read) |
| Scaling | Mostly vertical (a bigger machine) | Horizontal (more machines) |
| Joins | Yes | Mostly no; you denormalize instead |
| Consistency | Strong (ACID) | Often **eventual** (tunable in Cassandra) |
| Design approach | Model the **data**, then write any query | Model the **queries** first, then the tables |
| Query language | SQL (standard, with dialects) | Different per database (CQL, MQL, Redis commands) |

### 3.5 The CAP theorem (asked in interviews)
In a **distributed** system, when a network **P**artition happens, you must choose between:
- **C**onsistency: every read gets the latest write (or an error)
- **A**vailability: every request gets a response (maybe stale)

| Choice | Examples |
|---|---|
| **CP** (consistency over availability) | MongoDB (default config), HBase, NewSQL (CockroachDB, Spanner, YugabyteDB) |
| **AP** (availability over consistency) | Cassandra, DynamoDB (default), CouchDB, Pinecone, Weaviate (default) |
| CA (no partitions; a single node) | A traditional single-server RDBMS, Chroma (embedded), pgvector on one PostgreSQL server |

Some databases let you choose per request. Qdrant and Milvus, for example, have consistency settings you can tune per write or per search.

Every database in these notes, with the reason and how to tune it: [database-commands/README.md §6](database-commands/README.md#6-cap-theorem-where-each-database-sits-).

### 3.6 Analytical systems: warehouse, lake, lakehouse
| | Data warehouse | Data lake | Lakehouse |
|---|---|---|---|
| Stores | Structured, cleaned data | Any raw files (CSV, JSON, Parquet, images) | Files + table format (Delta / Iceberg) |
| Schema | On write | On read | Enforced, but evolvable |
| ACID | Yes | No | Yes (via the transaction log) |
| Examples | Snowflake, BigQuery, Redshift, Synapse | S3, ADLS, GCS | Databricks Delta, Apache Iceberg |
| Users | BI analysts | Data scientists, engineers | Everyone |

### 3.7 Where each one sits in a data pipeline
```
 SOURCES (OLTP)            INGEST              STORE & PROCESS              SERVE
 ──────────────        ─────────────       ─────────────────────       ─────────────
 MySQL / Postgres ─┐                       ┌─ Bronze (raw)  ─┐
 SQL Server/Oracle ┤──► Kafka / CDC  ───►  │  Silver (clean) │  ───►  Snowflake / BigQuery
 MongoDB / Cassandra┤    Auto Loader       │  Gold (business)│        Power BI / Tableau
 APIs / files  ────┘    ADF / Airflow      └─ Databricks / Spark ┘   Redis (fast app lookups)
                                                  │                     Qdrant / pgvector (AI search)
                                                  └── embed text ──►    Neo4j (relationships, lineage)
```
**As a data engineer you'll *read from* OLTP databases (MySQL, Postgres, SQL Server, Oracle, MongoDB, Cassandra) and *write to* analytical systems (Delta, Snowflake, BigQuery).** That's why this chapter covers all of them. More and more, you'll also feed **vector databases** (embeddings for AI search) and **graph databases** (relationships, lineage) from the same pipeline.

---

## 4. OLTP vs OLAP

| | OLTP (Online Transaction Processing) | OLAP (Online Analytical Processing) |
|---|---|---|
| Purpose | Run the business | Analyse the business |
| Example query | "Insert this order", "Get user 42's balance" | "Revenue by region by month for 5 years" |
| Rows per query | Few | Millions to billions |
| Operations | INSERT / UPDATE / DELETE, many small transactions | Large SELECTs with aggregations |
| Design | Normalized (3NF), many tables | Denormalized (star schema) |
| Storage | Row-oriented | Column-oriented |
| Examples | PostgreSQL, MySQL, Oracle, SQL Server | Snowflake, BigQuery, Redshift, Databricks |

### Row-oriented vs column-oriented storage
```
Table:  (id, name, salary)   rows: (1,Asha,150) (2,Ravi,120) (3,Priya,110)

Row store (OLTP):     [1,Asha,150] [2,Ravi,120] [3,Priya,110]
                      → fast to read/write ONE whole row

Column store (OLAP):  [1,2,3] [Asha,Ravi,Priya] [150,120,110]
                      → SUM(salary) reads ONLY the salary block; compresses very well
```
This is why `SELECT *` is costly on warehouses and Parquet: every column block must be read.

---

## 5. What is SQL?

**SQL (Structured Query Language)** is the standard language for relational databases. It is **declarative**: you describe *what* you want, and the database's **query optimizer** decides *how* to get it.

```sql
-- You say WHAT: "names of Engineering employees"
SELECT emp_name FROM employees WHERE dept_id = 1;
-- The optimizer decides HOW: use an index? scan the table? which join algorithm?
```

**ANSI SQL** is the standard. Every database implements it plus its own extensions, called a **dialect**:
| Dialect | Database |
|---|---|
| PL/pgSQL | PostgreSQL |
| T-SQL (Transact-SQL) | SQL Server, Azure SQL, Synapse |
| PL/SQL | Oracle |
| MySQL SQL | MySQL / MariaDB |
| Spark SQL | Databricks, Spark |
| HiveQL | Hive |
| GoogleSQL | BigQuery |
| Snowflake SQL | Snowflake |

### SQL sub-languages
| Sub-language | Full form | Commands | Purpose |
|---|---|---|---|
| **DDL** | Data Definition Language | `CREATE`, `ALTER`, `DROP`, `TRUNCATE`, `RENAME`, `COMMENT` | Define structure |
| **DML** | Data Manipulation Language | `INSERT`, `UPDATE`, `DELETE`, `MERGE` | Change data |
| **DQL** | Data Query Language | `SELECT` | Read data |
| **DCL** | Data Control Language | `GRANT`, `REVOKE` | Permissions |
| **TCL** | Transaction Control Language | `BEGIN`, `COMMIT`, `ROLLBACK`, `SAVEPOINT` | Manage transactions |

> Some books put SELECT inside DML. In interviews, either answer is accepted if you explain it.

### SQL writing conventions
- Keywords are **case-insensitive** (`select` = `SELECT`). By convention, write keywords in UPPERCASE and names in lowercase.
- End statements with `;`.
- Comments: `-- single line` and `/* multi-line */`.
- Strings use **single quotes** (`'Asha'`). Double quotes are for **identifiers** in standard SQL (`"order"`).

---

## 6. Data types

### 6.1 Common types (ANSI)
| Category | Types | Notes |
|---|---|---|
| Integer | `SMALLINT`, `INT`, `BIGINT` | Use BIGINT for IDs that can exceed 2.1 billion |
| Exact decimal | `DECIMAL(p,s)` / `NUMERIC(p,s)` | **Always use for money.** `DECIMAL(10,2)` = up to 99,999,999.99 |
| Approximate | `REAL`, `FLOAT`, `DOUBLE` | Never for money (0.1 + 0.2 ≠ 0.3) |
| Fixed text | `CHAR(n)` | Padded with spaces |
| Variable text | `VARCHAR(n)` | Up to n characters |
| Long text | `TEXT` / `STRING` / `CLOB` | — |
| Date | `DATE` | 2026-03-01 |
| Time | `TIME` | 14:30:00 |
| Date + time | `TIMESTAMP` | Without a time zone |
| With time zone | `TIMESTAMP WITH TIME ZONE` | Store event times in UTC |
| Boolean | `BOOLEAN` | TRUE / FALSE / NULL |
| Binary | `BINARY`, `VARBINARY`, `BLOB`, `BYTEA` | Files, images |
| Semi-structured | `JSON`, `JSONB`, `VARIANT`, `ARRAY`, `STRUCT`, `MAP` | Varies a lot by database |
| Vector (embeddings) | `VECTOR(n)` | A fixed-length list of numbers for similarity search. Not in the ANSI standard yet; each database names it differently (see 6.2) |

### 6.2 Data types across databases
| Concept | PostgreSQL | MySQL | SQL Server | Oracle | Spark / Databricks | Snowflake | BigQuery |
|---|---|---|---|---|---|---|---|
| Integer | `INT`, `BIGINT` | `INT`, `BIGINT` | `INT`, `BIGINT` | `NUMBER(10)` | `INT`, `BIGINT` | `NUMBER(38,0)` (INT is an alias) | `INT64` |
| Decimal | `NUMERIC(10,2)` | `DECIMAL(10,2)` | `DECIMAL(10,2)` | `NUMBER(10,2)` | `DECIMAL(10,2)` | `NUMBER(10,2)` | `NUMERIC` |
| Text | `VARCHAR`, `TEXT` | `VARCHAR`, `TEXT` | `VARCHAR`, `NVARCHAR` (Unicode) | `VARCHAR2`, `NVARCHAR2` | `STRING` | `VARCHAR` / `STRING` | `STRING` |
| Boolean | `BOOLEAN` | `TINYINT(1)` / `BOOL` | `BIT` | `BOOLEAN` only in 23ai+ (else `NUMBER(1)`) | `BOOLEAN` | `BOOLEAN` | `BOOL` |
| Date + time | `TIMESTAMP` | `DATETIME` | `DATETIME2` ⚠️ | `TIMESTAMP` (`DATE` also stores time!) | `TIMESTAMP` | `TIMESTAMP_NTZ` | `DATETIME` |
| With time zone | `TIMESTAMPTZ` | `TIMESTAMP` (stored as UTC) | `DATETIMEOFFSET` | `TIMESTAMP WITH TIME ZONE` | `TIMESTAMP` (session time zone) | `TIMESTAMP_TZ` / `_LTZ` | `TIMESTAMP` (always UTC) |
| JSON | `JSON`, `JSONB` | `JSON` | `NVARCHAR` + JSON functions | `JSON` (21c+) | `STRING` / `VARIANT` / `STRUCT` | `VARIANT` | `JSON` |
| Auto ID | `GENERATED ALWAYS AS IDENTITY` / `SERIAL` | `AUTO_INCREMENT` | `IDENTITY(1,1)` | `GENERATED AS IDENTITY` / `SEQUENCE` | `GENERATED ALWAYS AS IDENTITY` (Delta) | `AUTOINCREMENT` / `IDENTITY` | none (use `GENERATE_UUID()`) |
| Vector (384 numbers) | `VECTOR(384)` (pgvector extension) | `VECTOR(384)` (9.0+) | `VECTOR(384)` (2025 / Azure SQL) | `VECTOR(384, FLOAT32)` (23ai) | `ARRAY<FLOAT>` (+ Databricks Vector Search) | `VECTOR(FLOAT, 384)` | `ARRAY<FLOAT64>` (+ `VECTOR_SEARCH`) |

**Gotchas that cause real pipeline bugs:**
- ⚠️ SQL Server `TIMESTAMP` is **not a date**. It's a row-version number. Use `DATETIME2`.
- ⚠️ Oracle `DATE` **includes the time** (to the second). `WHERE hire_date = DATE '2020-01-10'` can miss rows that have a time part.
- ⚠️ Oracle treats an **empty string `''` as NULL**.
- ⚠️ MySQL `VARCHAR` comparison is **case-insensitive** by default (`'asha' = 'ASHA'` is true). PostgreSQL, Oracle, Spark and Snowflake are case-sensitive.
- ⚠️ Moving data between databases means **type mapping** (e.g. Oracle `NUMBER` → Spark `DECIMAL(38,10)`). Wrong mappings cause precision loss. Always check the target types.

---

## 7. Normalization (a quick preview)

**Normalization** means organising tables to avoid duplicated data and update anomalies. Chapter 4 covers it in depth; here's the idea:

```
❌ Unnormalized: department info repeated on every employee row
emp_id | emp_name | dept_name   | dept_location
101    | Asha     | Engineering | Bangalore
102    | Ravi     | Engineering | Bangalore      ← if Engineering moves, update MANY rows

✅ Normalized: split into two tables, linked by dept_id
employees(emp_id, emp_name, dept_id)     departments(dept_id, dept_name, location)
```
| Normal form | Rule (simplified) |
|---|---|
| **1NF** | Atomic values: no lists in a cell, no repeating groups |
| **2NF** | 1NF + every non-key column depends on the **whole** key (matters for composite keys) |
| **3NF** | 2NF + no column depends on another **non-key** column |

OLTP databases are normalized (to avoid anomalies). Warehouses are **denormalized** on purpose (fewer joins means faster analytics).

---

## Common mistakes
- Using `FLOAT` for money → rounding errors. Use `DECIMAL`.
- Thinking NoSQL means "no schema". The schema still exists; it lives in your application and queries.
- Applying relational thinking to Cassandra (expecting joins and ad-hoc filters).
- Storing timestamps without a time zone when sources come from different regions. Store them in UTC.
- Comparing vectors made by two different embedding models, or changing the model without re-embedding the old rows. The search returns nonsense and nothing errors.
- Using a graph database for big totals ("revenue per month"), or using SQL self-joins for 6-hop "who is connected to whom" questions. Each tool has its job.
- Adding a dedicated vector database too early. If you already run PostgreSQL and have a few million vectors, pgvector is often enough.

## Interview questions
1. What is the difference between a database and a DBMS?
2. Primary key vs unique key vs foreign key?
3. Explain OLTP vs OLAP with examples.
4. Why are columnar databases faster for analytics?
5. SQL vs NoSQL: when would you choose Cassandra over PostgreSQL?
6. What is the CAP theorem? Where do Cassandra and MongoDB sit?
7. What are DDL, DML, DCL and TCL? Give examples.
8. Data warehouse vs data lake vs lakehouse?
9. Why should you never store money as FLOAT?
10. What is a surrogate key, and why do warehouses use them?
11. When would you use a graph database instead of SQL joins? What is Cypher?
12. What is a vector database? Explain embeddings, cosine similarity and ANN indexes such as HNSW.
13. Qdrant (or Pinecone, Milvus) vs pgvector: how do you choose?
14. Why use a time-series database instead of a normal table with a timestamp column?
15. What is NewSQL (CockroachDB, Spanner)? Where does it sit in CAP, and what does it cost?

(Answers: [18-interview-questions.md](18-interview-questions.md))

## Try it yourself
1. Draw the tables and relationships for a food-delivery app (customers, restaurants, orders, menu items, delivery partners). Which relationship is many-to-many?
2. For each, pick a database family and justify it: (a) bank account balances, (b) user session cache, (c) product catalogue with varying attributes, (d) 5 years of sales analytics, (e) IoT sensor readings every second from 1M devices.
3. Same exercise, newer types: (f) "show dishes similar to Masala Dosa" from free-text descriptions, (g) find groups of accounts that share phone numbers and cards (a fraud ring), (h) average rider speed per minute from GPS pings every 5 seconds, (i) orders that must stay correct across three regions even if one region goes down.

**Next:** [02-setup-and-sample-data.md](02-setup-and-sample-data.md)

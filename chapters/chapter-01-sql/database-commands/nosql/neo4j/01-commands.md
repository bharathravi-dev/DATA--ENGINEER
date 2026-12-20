# Neo4j Commands (Cypher)

> **What it is:** the most popular **graph database**. Data is stored as **nodes** connected by **relationships**, and queries follow those connections directly instead of joining tables. It's used for fraud rings, recommendations, org charts, network/IT dependencies, identity resolution and knowledge graphs (GraphRAG).
> **As a data engineer** you'll load curated tables from the lakehouse into Neo4j (Spark connector, `LOAD CSV`) and bring graph results (e.g. fraud scores) back into Delta.
> **Managed:** Neo4j AuraDB (free tier; runs on AWS, Azure and GCP). Cloud alternatives: Amazon Neptune (openCypher and Gremlin), Azure Cosmos DB for Apache Gremlin.
> Practice data: no Neo4j script ships with the sample data. Section 5 builds a small graph from the `employees`, `departments` and order tables in [sample-data/postgresql.sql](../../../sample-data/postgresql.sql).

---

## 1. The property graph model
```
 (:Employee {name:'Karthik'}) -[:REPORTS_TO]-> (:Employee {name:'Ravi'}) -[:REPORTS_TO]-> (:Employee {name:'Asha'})
          │
     [:WORKS_IN]
          ▼
 (:Department {name:'Engineering'})
```
| Term | Meaning | SQL analogy |
|---|---|---|
| **Node** | An entity, written `(n)` | A row |
| **Label** | The node's type, `(n:Employee)`; a node can have several | A table |
| **Relationship** | A typed, directed connection, `-[:REPORTS_TO]->`; exactly one type | A foreign key / join-table row |
| **Property** | A key-value pair on a node **or** a relationship | A column |

**Why it's fast for connected data:** each node stores direct pointers to its relationships (**index-free adjacency**), so a hop costs the same whether the graph has a thousand or a billion nodes. In SQL every hop is another JOIN, and a deep hierarchy needs a recursive CTE.

---

## 2. When to use a graph database
| ✅ Good fit | ❌ Poor fit |
|---|---|
| Many-hop questions ("who is within 3 hops of this fraudster?") | Aggregates over all rows ("revenue per month"): use Spark/a warehouse |
| Variable-depth hierarchies (org charts, bills of materials) | Simple CRUD by key |
| Recommendations, shortest paths, network impact | Huge append-only event streams, data with few relationships |

---

## 3. Running Neo4j
```bash
docker run -d --name neo4j -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/password123 -e NEO4J_PLUGINS='["apoc"]' neo4j:5
# Browser UI: http://localhost:7474     Bolt protocol (drivers, Spark): neo4j://localhost:7687

docker exec -it neo4j cypher-shell -u neo4j -p password123     # Cypher shell (-f file.cypher runs a script)
```
Handy: `CALL db.schema.visualization()` (draw the model), `CALL db.labels()`, `SHOW INDEXES`, `SHOW CONSTRAINTS`, and `EXPLAIN` / `PROFILE` before a query to see its plan.

---

## 4. Indexes & constraints (create them first)
```cypher
// A uniqueness constraint also creates an index; MERGE and MATCH by id use it
CREATE CONSTRAINT employee_id IF NOT EXISTS FOR (e:Employee) REQUIRE e.emp_id IS UNIQUE;
CREATE CONSTRAINT dept_id     IF NOT EXISTS FOR (d:Department) REQUIRE d.dept_id IS UNIQUE;
CREATE CONSTRAINT customer    IF NOT EXISTS FOR (c:Customer) REQUIRE c.name IS UNIQUE;
CREATE CONSTRAINT product     IF NOT EXISTS FOR (p:Product) REQUIRE p.name IS UNIQUE;

CREATE INDEX employee_name IF NOT EXISTS FOR (e:Employee) ON (e.name);   // plain index for lookups (DROP INDEX employee_name)
```
Existence (`IS NOT NULL`) and node key (`IS NODE KEY`) constraints need **Enterprise Edition** (or AuraDB).

---

## 5. Create data: CREATE & MERGE ⭐
```cypher
// Nodes. UNWIND turns a list into rows (like a VALUES list)
UNWIND [[1,'Engineering'],[2,'Sales'],[3,'HR'],[4,'Marketing']] AS d
CREATE (:Department {dept_id: d[0], name: d[1]});

UNWIND [[101,'Asha',150000],[102,'Ravi',120000],[103,'Meena',120000],[104,'Karthik',90000],
        [105,'Priya',110000],[106,'Arjun',70000],[107,'Divya',75000],[108,'Suresh',65000],
        [109,'Lakshmi',80000]] AS e
CREATE (:Employee {emp_id: e[0], name: e[1], salary: e[2]});

// Relationships: MATCH both ends, then CREATE the arrow (Lakshmi has no department)
UNWIND [[101,1],[102,1],[103,1],[104,1],[105,2],[106,2],[107,2],[108,3]] AS x
MATCH (e:Employee {emp_id: x[0]})
MATCH (d:Department {dept_id: x[1]})
CREATE (e)-[:WORKS_IN]->(d);

UNWIND [[102,101],[103,101],[104,102],[105,101],[106,105],[107,105],[108,101],[109,106]] AS x
MATCH (e:Employee {emp_id: x[0]})
MATCH (m:Employee {emp_id: x[1]})
CREATE (e)-[:REPORTS_TO]->(m);

// Who bought what (non-cancelled orders). MERGE = "match it, or create it if missing" (idempotent)
UNWIND [['Anil','Laptop'],['Anil','Mouse'],['Anil','Desk'],['Anil','Chair'],['Bhavna','Mouse'],
        ['Bhavna','Desk'],['Bhavna','Chair'],['Chetan','Desk'],['Chetan','Mouse'],
        ['Deepa','Laptop'],['Deepa','Mouse']] AS x
MERGE (c:Customer {name: x[0]})
MERGE (p:Product {name: x[1]})
MERGE (c)-[:BOUGHT]->(p);
```
**CREATE vs MERGE:** `CREATE` always makes a new node, so running a script twice duplicates everything. `MERGE` matches on the given properties first. Use `MERGE` for pipelines and reruns:
```cypher
MERGE (c:Customer {name: 'Farhan'})
ON CREATE SET c.city = 'Pune', c.created_at = datetime()
ON MATCH  SET c.last_seen = datetime();
```

---

## 6. Read: MATCH, WHERE, RETURN
```cypher
// SELECT name, salary FROM employees WHERE salary > 100000 ORDER BY salary DESC
MATCH (e:Employee)
WHERE e.salary > 100000
RETURN e.name, e.salary ORDER BY e.salary DESC;          // Asha, Ravi, Meena, Priya

// A join is a pattern: employees of Engineering
MATCH (e:Employee)-[:WORKS_IN]->(:Department {name: 'Engineering'})
RETURN e.name;                                            // Asha, Ravi, Meena, Karthik

// Asha's direct reports (arrow direction matters)
MATCH (r:Employee)-[:REPORTS_TO]->(:Employee {name: 'Asha'})
RETURN r.name;                                            // Ravi, Meena, Priya, Suresh

// Recommendations for Deepa: products bought by customers who share her purchases
MATCH (me:Customer {name: 'Deepa'})-[:BOUGHT]->(:Product)<-[:BOUGHT]-(other:Customer)-[:BOUGHT]->(rec:Product)
WHERE NOT EXISTS { (me)-[:BOUGHT]->(rec) }
RETURN rec.name, count(DISTINCT other) AS buyers ORDER BY buyers DESC;   // Desk 3, Chair 2
```
Useful `WHERE` forms: `e.name STARTS WITH 'A'`, `CONTAINS`, `=~ '(?i)a.*'` (regex), `IN [101, 102]`, `IS NULL`, `NOT EXISTS { pattern }`.

---

## 7. Variable-length paths & shortestPath ⭐
```cypher
// Everyone under Asha at ANY depth (SQL needs a recursive CTE for this)
MATCH (r:Employee)-[:REPORTS_TO*1..]->(:Employee {name: 'Asha'})
RETURN r.name;                                            // all 8 other employees

// Levels 1 and 2 only, with the depth
MATCH p = (r:Employee)-[:REPORTS_TO*1..2]->(:Employee {name: 'Asha'})
RETURN r.name, length(p) AS level ORDER BY level;
// level 1: Ravi, Meena, Priya, Suresh · level 2: Karthik, Arjun, Divya

// Lakshmi's full management chain up to the top
MATCH p = (:Employee {name: 'Lakshmi'})-[:REPORTS_TO*]->(top:Employee)
WHERE NOT EXISTS { (top)-[:REPORTS_TO]->() }
RETURN [n IN nodes(p) | n.name] AS chain, length(p) AS hops;
// ["Lakshmi", "Arjun", "Priya", "Asha"], 3

// Shortest connection between two people, ignoring direction
MATCH p = shortestPath((a:Employee {name: 'Karthik'})-[:REPORTS_TO*]-(b:Employee {name: 'Divya'}))
RETURN [n IN nodes(p) | n.name] AS route, length(p) AS hops;
// ["Karthik", "Ravi", "Asha", "Priya", "Divya"], 4
```
- `*` = any length, `*2` = exactly 2, `*1..3` = 1 to 3 hops. `allShortestPaths()` returns every path of the minimum length.
- Neo4j 5.9+ also supports quantified paths: `(r)-[:REPORTS_TO]->{1,3}(boss)`.

---

## 8. Aggregation, OPTIONAL MATCH & WITH
There's no `GROUP BY`: the non-aggregated columns in `RETURN` are the grouping keys.
```cypher
MATCH (e:Employee)-[:WORKS_IN]->(d:Department)
RETURN d.name AS dept, count(e) AS headcount, avg(e.salary) AS avg_salary
ORDER BY avg_salary DESC;
// Engineering 4 120000.0 · Sales 3 85000.0 · HR 1 65000.0

// OPTIONAL MATCH = LEFT JOIN (keeps departments with nobody)
MATCH (d:Department)
OPTIONAL MATCH (e:Employee)-[:WORKS_IN]->(d)
RETURN d.name, count(e) AS headcount;                      // … Marketing 0

// WITH pipes results to the next part (here it works like HAVING)
MATCH (m:Employee)<-[:REPORTS_TO]-(r:Employee)
WITH m, count(r) AS reports
WHERE reports > 1
RETURN m.name, reports;                                    // Asha 4, Priya 2
```

---

## 9. Update & delete
```cypher
MATCH (e:Employee {name: 'Karthik'}) SET e.salary = 95000, e:Senior;   // set a property, add a label
MATCH (e:Employee {name: 'Karthik'}) REMOVE e:Senior;

MATCH (c:Customer {name: 'Farhan'}) DELETE c;          // fails if the node still has relationships
MATCH (c:Customer {name: 'Farhan'}) DETACH DELETE c;   // deletes its relationships too
MATCH (n) DETACH DELETE n;                             // wipe the whole graph ⚠️
```

---

## 10. LOAD CSV, APOC & the Spark connector
```cypher
// Export first from PostgreSQL:  \copy employees TO 'employees.csv' CSV HEADER
// Then put the file in Neo4j's import/ folder (/var/lib/neo4j/import in Docker)
LOAD CSV WITH HEADERS FROM 'file:///employees.csv' AS row
MERGE (e:Employee {emp_id: toInteger(row.emp_id)})       // CSV values are always STRINGS
SET e.name = row.emp_name, e.salary = toInteger(row.salary);

// Big files: commit every 1000 rows (prefix with :auto in Neo4j Browser)
LOAD CSV WITH HEADERS FROM 'file:///employees.csv' AS row
CALL {
  WITH row                          // Neo4j 5.23+ prefers the form CALL (row) { … }
  MERGE (e:Employee {emp_id: toInteger(row.emp_id)})
  SET e.salary = toInteger(row.salary)
} IN TRANSACTIONS OF 1000 ROWS;
```
For an initial load of millions of rows into an empty database, `neo4j-admin database import full` is much faster.

**APOC** is the standard procedure library, e.g. `apoc.periodic.iterate` (batched updates), `apoc.load.json`, `apoc.meta.stats()`. The **Graph Data Science (GDS)** library adds algorithms such as PageRank and community detection.

```python
# Neo4j Connector for Apache Spark  (Maven: org.neo4j:neo4j-connector-apache-spark_2.12:<version>_for_spark_3)
neo = {"url": "neo4j://neo4j-host:7687",
       "authentication.basic.username": "neo4j",
       "authentication.basic.password": dbutils.secrets.get("scope", "neo4j-password")}

# Read: .option("labels", "Employee") for whole nodes, or a Cypher query
chain = (spark.read.format("org.neo4j.spark.DataSource").options(**neo)
         .option("query", "MATCH (e:Employee)-[:REPORTS_TO]->(m:Employee) RETURN e.name AS emp, m.name AS manager")
         .load())

(customers_df.write.format("org.neo4j.spark.DataSource").options(**neo)
   .option("labels", ":Customer").option("node.keys", "customer_id")
   .mode("Overwrite").save())          # Overwrite = MERGE on node.keys (safe to rerun)
```

---

## 11. SQL → Cypher cheat sheet
| SQL | Cypher |
|---|---|
| `SELECT * FROM employees` | `MATCH (e:Employee) RETURN e` |
| `WHERE salary > 100000` | `WHERE e.salary > 100000` (or `{name: 'Asha'}` inline for equality) |
| Upsert / `MERGE` | `MERGE (…) ON CREATE SET … ON MATCH SET …` |
| `JOIN … ON e.dept_id = d.dept_id` | `MATCH (e)-[:WORKS_IN]->(d)` |
| `LEFT JOIN` | `OPTIONAL MATCH` |
| `GROUP BY` | Implicit: non-aggregated `RETURN` columns |
| `HAVING` | `WITH … WHERE …` |
| `ORDER BY … LIMIT 5 OFFSET 10` | `ORDER BY … SKIP 10 LIMIT 5` |
| `STRING_AGG` / `ARRAY_AGG` | `collect()` |
| Recursive CTE | `-[:REPORTS_TO*]->` |
| `NOT EXISTS (subquery)` | `WHERE NOT EXISTS { pattern }` |

---

## Interview questions
1. Nodes, relationships, labels and properties: what is each?
2. What is index-free adjacency, and why are multi-hop queries faster than SQL joins?
3. `CREATE` vs `MERGE`? What goes wrong with `MERGE` on a full pattern?
4. How do you find all reports of a manager at any depth? *(`-[:REPORTS_TO*]->`, or a recursive CTE in SQL.)*
5. When would you choose a graph database over a relational one, and when not?
6. How do you reload a Delta table into Neo4j without duplicates? *(Spark connector `Overwrite` + `node.keys`, or `MERGE`, backed by uniqueness constraints.)*

## Gotchas
- **`MERGE` on a full pattern** creates the **whole** pattern if any part is missing: `MERGE (c:Customer {name:'Anil'})-[:BOUGHT]->(p:Product {name:'Pen'})` creates a **second Anil** when that relationship doesn't exist yet. `MERGE` each node first, then `MERGE` the relationship
- **Cartesian products:** `MATCH (c:Customer), (p:Product)` with no connecting pattern returns every combination (customers × products); the Browser warns about it
- Unbounded `*` paths on a dense graph can explode; always set an upper bound (`*1..5`) in production
- **Supernodes** (a node with millions of relationships, e.g. a "country" node) make traversals through them slow
- `MERGE`/`MATCH` on a property without an index or constraint scans every node with that label
- `LOAD CSV` reads everything as strings: wrap with `toInteger()`, `toFloat()`, `date()`
- Labels, relationship types and property names are **case-sensitive** (`:Employee` ≠ `:employee`)
- `DELETE` fails on a node that still has relationships; use `DETACH DELETE`

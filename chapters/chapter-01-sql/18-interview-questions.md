# 18: SQL & Database Interview Questions (with answers)

> Answer out loud, as if you're in an interview: definition → example → when or why it matters. The short answers below are the core; expand them with examples from the sample data.

---

## A. Fundamentals

**1. Database vs DBMS?**
A database is the organised data; a DBMS is the software that stores, secures and queries it (PostgreSQL, Oracle, MongoDB).

**2. What are DDL, DML, DQL, DCL and TCL?**
DDL defines structure (CREATE, ALTER, DROP, TRUNCATE); DML changes data (INSERT, UPDATE, DELETE, MERGE); DQL reads it (SELECT); DCL handles permissions (GRANT, REVOKE); TCL manages transactions (COMMIT, ROLLBACK, SAVEPOINT).

**3. Primary key vs unique key vs foreign key?**
PK: unique + not null, one per table. Unique key: unique, NULLs allowed, many per table. FK: references a key in another table to enforce referential integrity.

**4. Surrogate vs natural key?**
A natural key has business meaning (an email, a PAN). A surrogate key is system-generated (an identity column, a hash). Warehouses use surrogate keys because natural keys can change, come from several sources, or are long; they also make SCD Type 2 versioning possible.

**5. OLTP vs OLAP?**
OLTP: many small transactions, normalized, row storage (PostgreSQL, MySQL). OLAP: large analytical scans, denormalized star schemas, columnar storage (Snowflake, BigQuery, Databricks).

**6. Why are columnar databases faster for analytics?**
They read only the columns a query needs, compress similar values well, and support vectorized processing and min/max-based skipping.

**7. Normalization: 1NF, 2NF, 3NF?**
1NF: atomic values, no repeating groups. 2NF: no partial dependency on part of a composite key. 3NF: no transitive dependency (non-key → non-key). The goal is to avoid redundancy and update anomalies.

**8. Why denormalize in a warehouse?**
Fewer joins mean faster, simpler analytical queries. Storage is cheap, and the data is mostly read rather than updated.

**9. CHAR vs VARCHAR?**
CHAR(n) is fixed length and padded with spaces; VARCHAR(n) is variable length. Use VARCHAR unless the values are truly fixed length (e.g. country codes).

**10. Why not FLOAT for money?**
Binary floating point can't represent decimals like 0.1 exactly, so rounding errors build up. Use DECIMAL/NUMERIC.

## B. Querying

**11. Logical order of execution?**
FROM/JOIN → WHERE → GROUP BY → HAVING → window functions → SELECT → DISTINCT → ORDER BY → LIMIT.

**12. WHERE vs HAVING?**
WHERE filters rows before grouping and can't use aggregates. HAVING filters groups after aggregation.

**13. Why can't I use a SELECT alias in WHERE?**
WHERE runs before SELECT, so the alias doesn't exist yet. Repeat the expression or use a CTE. (Snowflake is an exception.)

**14. COUNT(*) vs COUNT(1) vs COUNT(col) vs COUNT(DISTINCT col)?**
COUNT(*) = COUNT(1) = all rows. COUNT(col) skips NULLs. COUNT(DISTINCT col) counts unique non-NULL values.

**15. DISTINCT vs GROUP BY?**
Both can dedupe; GROUP BY also allows aggregates. Performance is usually the same. Don't use DISTINCT to hide join duplicates.

**16. How do you get the top N rows in different databases?**
`LIMIT n` (PostgreSQL, MySQL, Spark, Snowflake, BigQuery), `TOP n` (SQL Server), `FETCH FIRST n ROWS ONLY` (Oracle and the ANSI standard).

**17. UNION vs UNION ALL?**
UNION removes duplicates (with a sort or hash, so it's slower); UNION ALL keeps them (faster). Default to UNION ALL when duplicates are impossible or wanted.

**18. What is NULL? Is NULL = NULL?**
NULL means unknown or missing. `NULL = NULL` is UNKNOWN (not TRUE), so use `IS NULL` / `IS NOT DISTINCT FROM`.

**19. Why does NOT IN return no rows sometimes?**
If the subquery returns a NULL, `x NOT IN (…, NULL)` evaluates to UNKNOWN for every row. Use NOT EXISTS.

**20. COALESCE vs ISNULL vs NVL vs IFNULL?**
All replace NULLs. COALESCE is ANSI and takes many arguments; ISNULL (SQL Server), NVL (Oracle) and IFNULL (MySQL, BigQuery, Spark) take two.

**21. CASE WHEN: where can you use it?**
In SELECT, WHERE, ORDER BY, GROUP BY, inside aggregates (conditional aggregation) and in UPDATE SET.

**22. What is conditional aggregation?**
`SUM(CASE WHEN cond THEN x ELSE 0 END)`: several filtered metrics or pivots in one pass.

## C. Joins & subqueries

**23. Explain the join types.**
INNER (matches only), LEFT (all left rows + matches), RIGHT (the mirror image), FULL (everything from both sides), CROSS (every combination), SELF (a table joined to itself).

**24. A has 3 rows with key 1 and B has 4 rows with key 1. How many rows does an INNER JOIN return?**
12 (3 × 4). This is how fan-out happens.

**25. ON vs WHERE in a LEFT JOIN?**
A right-table filter in WHERE removes the NULL-extended rows, turning the LEFT JOIN into an INNER JOIN. Put the right-table filters in ON.

**26. How do you find rows in A that are not in B?**
NOT EXISTS (best), LEFT JOIN … WHERE b.key IS NULL, EXCEPT, or NOT IN (only if B's key can't be NULL).

**27. What is a self join? Example?**
A table joined to itself under two aliases, e.g. employee → manager, or pairs in the same group.

**28. Semi-join vs anti-join?**
A semi-join returns the A rows that have a match (EXISTS / LEFT SEMI JOIN), without duplicates. An anti-join returns the A rows with no match (NOT EXISTS / LEFT ANTI JOIN).

**29. Correlated vs non-correlated subquery?**
A correlated subquery references the outer query and logically runs once per outer row. A non-correlated one runs once on its own.

**30. IN vs EXISTS?**
IN checks membership in a list; EXISTS checks whether any matching row exists and stops at the first match. NOT EXISTS is NULL-safe. Modern optimizers often produce the same plan for IN and EXISTS.

**31. CTE vs subquery vs temp table?**
A CTE is a named step for one query (readable, reusable within it, recursion possible). A subquery is inline. A temp table is physically stored for the session and can be indexed and reused across queries.

**32. What is a recursive CTE used for?**
Hierarchies (org charts, category trees), graph walks and generating series: an anchor query, then UNION ALL with a recursive part.

**33. How do joins work physically?**
Nested loop (small inputs or indexed lookups), hash join (large equality joins), sort-merge join (large sorted inputs; Spark's default for big ⋈ big), broadcast join (a small table copied to every worker).

## D. Window functions

**34. Window function vs GROUP BY?**
GROUP BY collapses rows into one per group; a window function keeps every row and adds a computed value over related rows.

**35. ROW_NUMBER vs RANK vs DENSE_RANK?**
For the values 100, 90, 90, 80: ROW_NUMBER gives 1, 2, 3, 4; RANK gives 1, 2, 2, 4; DENSE_RANK gives 1, 2, 2, 3.

**36. How do you find the Nth highest salary?**
`DENSE_RANK() OVER (ORDER BY salary DESC) = N` in a CTE. Alternatives: LIMIT/OFFSET with DISTINCT, or a correlated COUNT(DISTINCT).

**37. Top N per group?**
ROW_NUMBER/DENSE_RANK with PARTITION BY the group in a CTE, then filter rn ≤ N (or QUALIFY).

**38. How do you remove duplicates, keeping the latest row?**
`ROW_NUMBER() OVER (PARTITION BY key ORDER BY updated_at DESC)`, keep rn = 1 (add a tie-breaker so the result is deterministic).

**39. LAG/LEAD use cases?**
Period-over-period change, the gap between events, detecting status changes, sessionization, building SCD2 end dates.

**40. What's the default window frame?**
With ORDER BY: RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW. That's why running totals over tied values jump, and why LAST_VALUE returns the current row. Specify ROWS explicitly.

**41. ROWS vs RANGE?**
ROWS counts physical rows; RANGE includes every peer row with the same ORDER BY value.

**42. How do you filter on a window function?**
Wrap it in a CTE/subquery and filter outside, or use QUALIFY (Databricks, Snowflake, BigQuery).

**43. How do you calculate a 7-day moving average?**
`AVG(x) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)` on a complete daily series (fill the missing days first).

**44. How do you solve "consecutive days" problems?**
Gaps and islands: `date - ROW_NUMBER()` is constant within a streak. Group by it and count.

## E. DML, transactions, design

**45. DELETE vs TRUNCATE vs DROP?**
DELETE removes the selected rows (logged, fires triggers, can roll back). TRUNCATE removes all rows quickly (DDL; rollback depends on the database). DROP removes the table entirely.

**46. What is MERGE?**
One atomic statement that updates matched rows, inserts new ones and optionally deletes rows. It's the basis of incremental and CDC loads.

**47. Why might MERGE fail with "multiple source rows matched"?**
The source has duplicate keys. Dedupe the source with ROW_NUMBER first.

**48. How do you upsert without MERGE?**
PostgreSQL: `INSERT … ON CONFLICT DO UPDATE`. MySQL: `INSERT … ON DUPLICATE KEY UPDATE`. Or DELETE matching rows + INSERT inside a transaction.

**49. What is idempotency, and how do you achieve it?**
Running a job twice gives the same result as running it once. Use MERGE on business keys, partition overwrites, DELETE+INSERT per batch in one transaction, and dedupe in staging.

**50. What is ACID?**
Atomicity (all or nothing), Consistency (constraints hold), Isolation (concurrent transactions don't interfere), Durability (committed data survives crashes).

**51. What are the isolation levels and the anomalies they prevent?**
Read Uncommitted (allows dirty reads) → Read Committed (no dirty reads) → Repeatable Read (no non-repeatable reads) → Serializable (no phantoms). Most databases default to Read Committed; MySQL defaults to Repeatable Read.

**52. What is a deadlock?**
Two transactions each hold a lock the other needs. The database aborts one of them. Prevent it with a consistent access order and short transactions.

**53. View vs materialized view?**
A view is a saved query, always fresh, with no storage. A materialized view stores the results; it's fast to query but must be refreshed.

**54. How does Delta Lake provide ACID on object storage?**
A transaction log (`_delta_log`) records which files form each version. Commits are atomic log entries, readers see snapshots, and optimistic concurrency handles writers.

**55. Are primary keys enforced in Snowflake / Databricks / BigQuery?**
No, they're informational (only NOT NULL, and CHECK in Delta, are enforced). Uniqueness must be enforced by pipeline logic and data-quality checks.

## F. Performance

**56. What is an index? How does a B-tree work?**
A sorted structure that lets the database find rows without a full scan. A B-tree is a balanced tree of sorted keys with about log(n) lookups.

**57. Clustered vs non-clustered index?**
A clustered index stores the table rows in key order (one per table). A non-clustered index is a separate structure pointing to the rows (many per table).

**58. Composite index column order?**
Leftmost-prefix rule: the index helps queries filtering on the leading column(s). Put equality columns first, then range/sort columns.

**59. When should you not index?**
Small tables, low-cardinality columns, write-heavy tables, columns rarely filtered on.

**60. What does sargable mean?**
The predicate can use an index or pruning: no functions or calculations on the filtered column (use date ranges instead of `YEAR(col) = 2026`).

**61. How do you troubleshoot a slow query?**
Read the plan (EXPLAIN ANALYZE): full scans, bad join order, row-estimate mismatches (stale statistics), spills, skew. Check for non-sargable filters, missing indexes or partition filters, fan-out joins, and blocking or locks. Measure before and after.

**62. Partitioning vs indexing?**
Partitioning splits a table physically so queries skip whole partitions (great for date filters on huge tables). An index speeds up lookups within the data. Warehouses rely on partitioning, clustering and min/max skipping instead of indexes.

**63. What is the small-file problem?**
Too many tiny files (from over-partitioning or frequent small writes) make the metadata and task overhead dominate. Fix it with compaction (OPTIMIZE), better partitioning and batching.

## G. Multi-database & NoSQL

**64. SQL vs NoSQL: when do you choose each?**
SQL: structured data, joins, strong consistency, transactions. NoSQL: huge scale, flexible schemas, known access patterns, low-latency key lookups.

**65. What is the CAP theorem?**
During a network partition, a distributed system must choose consistency or availability. Cassandra and DynamoDB lean AP; HBase and MongoDB (default) lean CP.

**66. Cassandra partition key vs clustering key?**
The partition key decides which node stores the data (all rows with it live together). Clustering keys sort the rows within the partition.

**67. Why doesn't Cassandra support joins or ad-hoc filters?**
Data is distributed by partition key, so filtering on other columns means scanning every node. You denormalize into one table per query instead.

**68. How does MongoDB's aggregation pipeline map to SQL?**
$match = WHERE/HAVING, $group = GROUP BY, $project = SELECT, $sort/$limit = ORDER BY/LIMIT, $lookup = LEFT JOIN, $unwind = explode, $setWindowFields = window functions.

**69. What would you use Redis for in a data platform?**
Low-latency serving of precomputed results, caching, counters and leaderboards, rate limiting, deduplicating stream events.

**70. Name 5 syntax differences between SQL Server and PostgreSQL.**
TOP vs LIMIT; `+` vs `||` for concatenation; ISNULL vs COALESCE; DATEADD/DATEDIFF vs interval arithmetic; `#temp` tables vs `CREATE TEMP TABLE`; OUTER APPLY vs LATERAL; DATETIME2 vs TIMESTAMP.

**71. What problems come up when migrating Oracle data to Databricks or Snowflake?**
NUMBER precision mapping, `''` = NULL semantics, DATE values containing time, uppercase identifiers, PL/SQL logic to rewrite, sequences and identity columns, CONNECT BY queries to rewrite as recursive CTEs or iterative logic, and character sets.

**72. How do you extract data incrementally from a source database?**
A watermark column (`updated_at > last_run`), ROWVERSION/sequence ids, database CDC (SQL Server CDC, MySQL binlog, Postgres logical decoding, Oracle LogMiner/GoldenGate) via Debezium/DMS/ADF, then MERGE into the target.

**73. When would you choose a graph database over SQL?**
When the questions are about relationships many hops deep: recommendations ("people who ordered here also ordered..."), fraud rings, social networks, network or dependency maps. Each hop in SQL is another join (or a recursive CTE), and the query slows as the depth grows. A graph database (Neo4j, Amazon Neptune) stores each link directly and follows it. For flat reporting and aggregates, SQL is still better.

**74. What is an embedding, and what does a vector database do?**
An embedding is a list of numbers (often 384 to 3072 of them) that an ML model produces for a piece of text, an image or a product, so that similar things get nearby numbers. A vector database (Qdrant, Pinecone, Weaviate, Milvus, Chroma, or pgvector inside Postgres) stores these vectors with their metadata and answers "find the k most similar to this one", usually by cosine similarity, dot product or Euclidean (L2) distance.

**75. What is approximate nearest neighbour (ANN) search, and what is HNSW?**
Comparing the query with every vector is exact but too slow at millions of rows. ANN indexes trade a little accuracy (recall) for a lot of speed. HNSW (Hierarchical Navigable Small World) is the most common: a layered graph of vectors that the search walks down, from coarse to fine. Its settings (`m`, `ef_construct`, `ef` or `ef_search`) trade memory and build time for recall. IVF (pgvector's IVFFlat) is the other common family: it clusters vectors and searches only the nearest clusters.

**76. pgvector or a dedicated vector database like Qdrant: how do you choose?**
pgvector: the data is already in Postgres, the scale is up to a few million vectors, and you want vectors, filters, joins and transactions in one place with one backup. A dedicated database (Qdrant, Pinecone, Milvus): tens of millions of vectors or more, heavy filtered search, quantization to save memory, built-in hybrid (keyword + vector) search, or scaling search separately from the main database.

**77. What is RAG, and what is the data engineer's part in it?**
Retrieval-augmented generation: before an LLM answers, the app embeds the question, fetches the most similar chunks of your documents from a vector database and puts them in the prompt. The data engineering work is the pipeline: extract and clean the documents, split them into chunks, embed them, load the vectors with metadata (source, date, access rights), keep them in sync when the source changes (CDC, deletes), and re-embed everything when the embedding model changes, because vectors from different models cannot be compared.

**78. What makes a time-series database different?**
The data is mostly appends of timestamped readings (metrics, IoT, prices) that are queried by time range. TimescaleDB (a Postgres extension) and InfluxDB partition by time automatically, compress old chunks, roll raw data up into per-minute or per-hour summaries (downsampling), and drop data past its retention period. In plain SQL the same query is a GROUP BY on a truncated timestamp.

**79. What is NewSQL (distributed SQL)?**
Databases that keep SQL and ACID transactions but spread the data over many nodes like NoSQL does: CockroachDB, Google Spanner, YugabyteDB, TiDB. They replicate with consensus (Raft or Paxos), so they survive a node or region failing without losing committed data. The cost is higher write latency, because a commit waits for a majority of replicas. Choose one when one Postgres or MySQL server is no longer enough but you still need transactions.

---

## Scenario questions (practise answering in 2–3 minutes)
1. Yesterday's revenue on the dashboard is double the expected figure. How do you investigate? *(Check duplicate loads (non-idempotent rerun), join fan-out, a timezone shift, double-counted late data; compare the source and target counts per key.)*
2. A query that took 5 seconds now takes 5 minutes. What do you check?
3. How would you design tables to store order status history so you can answer "what was the status on any date"? *(An SCD2 / status-history table with valid_from/valid_to.)*
4. Your MERGE job failed halfway. Is the target corrupted? *(In ACID systems like Delta, Snowflake and SQL Server, no: the statement is atomic. Rerun it; MERGE is idempotent.)*
5. How do you load 1 billion rows from Oracle into Databricks efficiently? *(Parallel JDBC reads with partitionColumn/bounds and fetchsize, or an export to files plus Auto Loader; incremental extraction after the first full load; Delta MERGE.)*

---

**Next:** [19: 6-Week Practice Plan & Completion Checklist](19-practice-plan-and-checklist.md)

# 01: SQL vs NoSQL, and the Four NoSQL Families

> "Should this be in Postgres, Cassandra, MongoDB or Redis?" is a design question you'll get both at work and in system design interviews. The answer comes from the access pattern, scale and consistency needs, not from fashion.

## What you'll learn
- What relational databases give you, and what they cost at scale
- The four NoSQL families: key-value, document, wide-column (column-family), graph
- CAP and PACELC in plain words
- A decision table for FoodRun's data

---

## 1. What a relational database gives you
- **A flexible query language**: any join, filter, aggregate, decided at query time.
- **Transactions (ACID)** across rows and tables.
- **Constraints**: foreign keys, unique, check.
- **Normalization**: each fact stored once.

The cost: one primary node takes all writes (scale up, then shard by hand), and joins across shards are hard. Modern "NewSQL"/distributed SQL (CockroachDB, YugabyteDB, Spanner, Aurora DSQL ⚠️ VERIFY) keep SQL and scale out, at higher latency per write.

## 2. The NoSQL families
| Family | Data shape | Examples | Strengths | Weak at | FoodRun use |
|---|---|---|---|---|---|
| **Key-value** | key → opaque value (or small structures) | Redis, DynamoDB (also document), Memcached, RocksDB | Sub-ms gets/sets, simple scaling | Queries by anything but the key | Session cache, menu cache, rate limits, rider live state |
| **Document** | key → JSON-like document, nested, flexible schema | MongoDB, Couchbase, Firestore, DynamoDB | Flexible schema, rich queries on fields, embed related data | Multi-document transactions (possible but costly), joins | Restaurant profile with menu, promos, varied attributes |
| **Wide-column** | partition key → sorted rows of columns | **Cassandra**, ScyllaDB, HBase, Bigtable | Massive write throughput, linear scale-out, multi-region, always on | Ad-hoc queries, joins, aggregations | Order tracking timeline, rider GPS, event history at scale |
| **Graph** | nodes + edges with properties | Neo4j, Amazon Neptune, TigerGraph | Traversals: friends of friends, fraud rings, recommendations | Bulk analytics, simple lookups | "Customers who share a device/address" fraud detection |

Also common: **search engines** (Elasticsearch/OpenSearch: full-text, logs), **time-series** (InfluxDB, TimescaleDB), **vector databases** (Ch 21).

## 3. CAP and PACELC
- **CAP:** during a network **P**artition, a distributed store must choose **C**onsistency (refuse some requests) or **A**vailability (answer, maybe stale).
- **PACELC:** if Partition → A or C; **E**lse (normal operation) → **L**atency or **C**onsistency. Cassandra and DynamoDB default to PA/EL (available, low latency, tunable up); a single-primary RDBMS or Spanner is PC/EC.
- Cassandra is *tunable*: QUORUM reads and writes give strong consistency per request (lesson 04).

## 4. Choosing for FoodRun
| Data | Access pattern | Choice | Why |
|---|---|---|---|
| Orders, payments (system of record) | Transactions, joins, reports | Postgres | Money needs ACID; CDC (Ch 14) feeds the lake |
| Order status timeline, rider GPS | 50k writes/s, read by key, always on | Cassandra | Write-optimized, scales linearly, no single primary |
| Restaurant profiles + menus | Read by id, flexible attributes | MongoDB (or Postgres JSONB) | Nested documents |
| Sessions, menu cache, rate limits | Sub-ms by key, expiry | Redis | In memory, TTLs |
| Analytics | Scans and aggregations | Lakehouse / warehouse (Ch 7, 17) | Columnar, cheap storage |

"Polyglot persistence": each workload in the store that fits it, connected by CDC and events. The data engineer's job is moving data between them reliably.

## 5. Interview answer
> "I start from access patterns. Relational for transactions and flexible queries; key-value like Redis for sub-millisecond lookups and caching; document stores for flexible nested entities; wide-column like Cassandra for huge write volumes read by key with high availability; graph for relationship traversals. Analytics goes to a columnar lakehouse or warehouse, fed by CDC."

---

**Next:** [02: Cassandra Architecture: Ring, Partition Key, Clustering Key](02-cassandra-architecture.md)

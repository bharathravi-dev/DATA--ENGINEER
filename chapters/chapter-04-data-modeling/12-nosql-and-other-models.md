# 12: NoSQL, Time-Series & Graph Modeling

> A short tour of modeling for non-relational stores. The commands for each database are in [Chapter 1's database-commands](../chapter-01-sql/database-commands/README.md).

## What you'll learn
- Query-first modeling (Cassandra, DynamoDB) vs entity-first modeling (relational)
- Document modeling (MongoDB): embed or reference
- Time-series modeling
- Graph modeling (awareness)
- How NoSQL data is remodeled when it lands in the lakehouse

---

## 1. Entity-first vs query-first

| | Relational / dimensional | Cassandra / DynamoDB (wide-column, key-value) |
|---|---|---|
| Start from | **Entities and relationships** (then write any query) | The **queries** the application will run |
| Joins | Yes | **No**: denormalize; one table per query pattern |
| Duplicate data | Avoided (OLTP) / controlled (dimensional) | **Expected**: the same data in several tables |
| Keys | PK/FK, surrogate keys | **Partition key** (distribution) + **clustering/sort key** (order within a partition) |
| Flexibility for new questions | High | Low: new queries often need new tables |

### Cassandra example (from Chapter 1)
Query: "a customer's orders, newest first" → `orders_by_customer`, `PRIMARY KEY ((customer_id), order_date, order_id) WITH CLUSTERING ORDER BY (order_date DESC)`.
Query: "orders with a given status in a month" → a **second** table, `orders_by_status`, `PRIMARY KEY ((status, order_month), order_date, order_id)`.
Both are written at the same time (a logged batch). [More: Chapter 1, cassandra commands](../chapter-01-sql/database-commands/nosql/cassandra/01-commands.md)

### Modeling steps for query-first stores
1. List the **access patterns** (queries with their filters and sort order).
2. Choose the **partition key** for each: high cardinality, even distribution, one partition per query, and bounded size (bucket time series by day/month).
3. Choose the **clustering/sort key** for the required order and range filters.
4. Denormalize: copy the attributes each query needs into its table.
5. Plan how writes keep the copies consistent (batches, CDC, application logic).
DynamoDB's **single-table design** takes this further: several entity types in one table, with generic `PK`/`SK` keys ([Chapter 1, dynamodb commands](../chapter-01-sql/database-commands/nosql/dynamodb/01-commands.md)).

---

## 2. Document modeling (MongoDB)

| Embed (store inside the parent document) | Reference (store an id, look it up separately) |
|---|---|
| The data is read together with the parent (order + its items) | The data is shared by many parents (product catalogue) |
| The child is bounded in size | The child grows without limit (all of a user's events) |
| One-to-few relationships | One-to-many (large) / many-to-many |
| Atomic updates of parent + child are needed | Children are updated independently |

Example: an `orders` document embeds its `items` array and a **snapshot** of the shipping address (as it was at order time: a "Type 2 in miniature"), while referencing `customer_id`. [Chapter 1, mongodb commands](../chapter-01-sql/database-commands/nosql/mongodb/01-commands.md)

---

## 3. Time-series modeling

Sensor readings, metrics, prices, IoT, logs:
| Design point | Guidance |
|---|---|
| Grain | One row per series per timestamp (or per interval after downsampling) |
| Keys | `series_id` (device/metric) + `timestamp`; in Cassandra, partition by `(series_id, day)` to bound partition size |
| Retention | TTLs, or tiered storage: raw for 30 days, hourly rollups for 2 years |
| Rollups | Pre-aggregate (min/max/avg/count per minute/hour), just like aggregate tables (file 08) |
| Late/out-of-order data | Watermarks (streaming), upserts by `(series_id, ts)` |
| Stores | TimescaleDB, InfluxDB, Cassandra, Delta tables clustered by `(series_id, ts)`, Druid/ClickHouse for real-time analytics |

In a warehouse, a time series is a **periodic snapshot fact** (file 05) at the chosen interval.

---

## 4. Graph modeling (awareness)

Nodes (people, accounts, devices) and edges (knows, transferred_to, logged_in_from) with properties. Graph databases (Neo4j, Amazon Neptune) shine at multi-hop questions: fraud rings, recommendations, network analysis.
In a lakehouse, graphs are usually stored as **two tables**, `nodes(id, type, props)` and `edges(src, dst, type, props, ts)`, and processed with recursive SQL (like the closure table in file 08) or GraphFrames.

---

## 5. Landing NoSQL data in the lakehouse

When Cassandra/MongoDB/DynamoDB data is ingested for analytics, you **remodel** it:
| NoSQL shape | Lakehouse model |
|---|---|
| Several denormalized query tables with the same entity | **One** clean Silver entity table (dedupe and reconcile the copies) |
| Embedded arrays (order items in an order document) | Explode into a line-grain Silver table (`order_items`) |
| Flexible/missing fields | Explicit schema in Silver; unknown fields in a `_rescued_data` / VARIANT column |
| Current-state documents | CDC (change streams, DynamoDB Streams) → SCD2 history in Silver |
| Then | Conformed dimensions and facts in Gold, as usual |

---

## Common mistakes
1. Designing Cassandra/DynamoDB tables like relational tables (expecting joins and ad-hoc filters)
2. Unbounded partitions (all of a sensor's readings in one partition)
3. Embedding unbounded arrays in documents (the 16 MB limit, slow updates)
4. Copying NoSQL query tables 1:1 into the lakehouse instead of remodeling them

## Interview questions
1. How is data modeling different in Cassandra compared with a relational database?
2. How do you choose a partition key?
3. MongoDB: when do you embed vs reference?
4. How would you model IoT sensor data for both real-time and historical analysis?
5. How do you bring MongoDB data into a star schema?

## Try it yourself (answers in [18-solutions.md](18-solutions.md#12-nosql-and-other-models))
1. List the Cassandra tables (with primary keys) for a messaging app: "messages in a conversation, newest first" and "a user's conversations, by last activity".
2. Design the MongoDB document for a blog post with comments. Would you embed the comments? Why?
3. Design a Delta table for 1M devices sending a reading every 10 seconds: the grain, the clustering and the rollup tables.

**Next:** [13-modeling-for-performance.md](13-modeling-for-performance.md)

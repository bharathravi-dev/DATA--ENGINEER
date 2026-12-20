# Chapter 15: NoSQL (Cassandra, MongoDB, Redis)

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-15-nosql-cassandra-optional) (Phase 3, optional in the course 🎓, MongoDB/Redis added ➕).
> Previous: [Chapter 14: Spark Structured Streaming & CDC](../chapter-14-structured-streaming-cdc/README.md) · Next: [Chapter 16: Orchestration with Airflow](../chapter-16-airflow-orchestration/README.md)
>
> **Before you start:** Finish Ch 14 (and Ch 10 for nested data). Needs Python and Java 11 or 17 for the 3-node Cassandra cluster (script included).

## Why this chapter matters
- **Data engineers move data in and out of operational stores.** You'll extract from MongoDB, feed Redis caches and serve data from Cassandra.
- **"Where would you store this?" is a system design staple.** You need to justify a store by access pattern and consistency.
- **Cassandra teaches distributed-systems basics.** Partitioning, replication, quorums and repair come up again in Kafka, lakehouses and system design.

## How this chapter is organised
Cassandra labs run on a **real 3-node Apache Cassandra 5.0 cluster on your machine**, started from the official tarball by one script. The labs stop nodes to show what each consistency level survives, and produce a real stale read. MongoDB and Redis use in-process emulators, so they need no servers. Labs ran on 2026-12-15; outputs in [project/results/](project/results/).

| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [01-sql-vs-nosql.md](01-sql-vs-nosql.md) | Relational vs key-value, document, wide-column, graph; CAP/PACELC; choosing | | 45 min |
| [02-cassandra-architecture.md](02-cassandra-architecture.md) ⭐ | Ring, tokens, replication, partition/clustering keys, write path, tombstones | lab 02 | 1 hr |
| [03-query-first-data-modeling.md](03-query-first-data-modeling.md) ⭐⭐ | One table per query, denormalization, ALLOW FILTERING, SAI, bucketing, TTL | lab 03 | 1.5 hr |
| [04-consistency-levels.md](04-consistency-levels.md) ⭐⭐ | ONE/QUORUM/ALL, R + W > RF, stale reads, read repair, LWT | lab 04 | 1 hr |
| [05-mongodb-redis-basics.md](05-mongodb-redis-basics.md) | Documents, aggregation pipelines; Redis data structures and patterns | lab 05 | 1 hr |
| [06-mini-project-order-tracking.md](06-mini-project-order-tracking.md) ⭐⭐ | **Mini project:** order tracking tables, 125k writes, latency, node failure, verified answers | project | 1.5 hrs |
| [07-exercises.md](07-exercises.md) | 18 exercises | | |
| [08-solutions.md](08-solutions.md) | Solutions | | |
| [09-interview-questions.md](09-interview-questions.md) | 20 interview questions + rapid-fire | | |
| [10-practice-plan-and-checklist.md](10-practice-plan-and-checklist.md) | 3-day plan and roadmap checklist | | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
2. Java 11 or 17 is what Cassandra 5.0 supports (`brew install openjdk@17` on macOS); the script also allows newer JDKs (the labs ran on Java 21).
3. macOS only, for 3 nodes: `sudo ifconfig lo0 alias 127.0.0.2 up && sudo ifconfig lo0 alias 127.0.0.3 up` (Linux needs nothing).
4. `./run_labs.sh` (starts 3 nodes, ~1 GB RAM each, first run downloads Cassandra ~75 MB; lab 04 restarts nodes and takes ~6 min). `./run_labs.sh 05` runs only the MongoDB/Redis lab, no Cassandra needed.
5. `./run_local.sh` for tests + mini project (`./run_local.sh 1` with a single node).
6. `./cassandra/stop_cluster.sh` when done.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 1: SQL, normalization | Ch 21: vector search (SAI in Cassandra 5.0, vector DBs) |
| Ch 10: nested JSON (MongoDB documents) | Ch 22: choosing stores in system design |
| Ch 13: partitions, replication, ISR (same ideas) | Ch 26: availability, consistency, multi-region NFRs |
| Ch 14: CDC from operational stores | |

## Key references
| Resource | Why |
|---|---|
| [Apache Cassandra documentation](https://cassandra.apache.org/doc/latest/) | Architecture, CQL, operations |
| [Cassandra data modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html) ⚠️ VERIFY URL | Query-first method (lesson 03) |
| [DataStax Python driver](https://docs.datastax.com/en/developer/python-driver/latest/) | Driver used in the labs |
| [MongoDB manual](https://www.mongodb.com/docs/manual/) | Queries, aggregation, change streams |
| [Redis docs](https://redis.io/docs/latest/) | Data types and patterns |
| *Designing Data-Intensive Applications*, Kleppmann (O'Reilly) | Chapters 5–7: replication, partitioning, consistency |

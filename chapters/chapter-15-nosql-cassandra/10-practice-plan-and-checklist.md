# 10: Practice Plan and Checklist

This chapter is optional in the course: do it if job descriptions you target mention Cassandra, MongoDB or Redis, or before system design interviews.

## 3-day plan (about 2 hours a day)
| Day | Do | Done when |
|---|---|---|
| 1 | Lessons 01–02, start the cluster, lab 02, exercises 1–7 | You can draw the ring and explain the write path |
| 2 | Lessons 03–04, labs 03–04, exercises 8–16 | You can model tables from a list of queries and explain R + W > RF |
| 3 | Lessons 05–06, lab 05, `./run_local.sh`, exercises 17–18, interview questions | You can defend the order tracking design and pick a store for any FoodRun workload |

## Roadmap checklist (Chapter 15)
- [ ] SQL vs NoSQL; types: key-value, document, column-family, graph → [01](01-sql-vs-nosql.md)
- [ ] Cassandra architecture: ring, partition key, clustering key → [02](02-cassandra-architecture.md)
- [ ] Query-first data modeling → [03](03-query-first-data-modeling.md)
- [ ] Consistency levels → [04](04-consistency-levels.md)
- [ ] MongoDB and Redis basics → [05](05-mongodb-redis-basics.md)

## Self-check
- [ ] Given 3 app queries, I can write the Cassandra tables and explain each primary key.
- [ ] I can explain why ONE/ONE can return stale data and QUORUM/QUORUM can't.
- [ ] I can say when I'd pick Postgres, Cassandra, MongoDB or Redis, and why.

When finished: `project/cassandra/stop_cluster.sh` (add `--clean` to delete the data).

Next chapter: [Chapter 16: Orchestration with Airflow](../chapter-16-airflow-orchestration/README.md)

# 09: Interview Questions

> 20 questions plus rapid-fire. NoSQL questions usually come inside system design rounds ("where would you store this?") rather than as a standalone topic.

## Choosing
1. **SQL vs NoSQL: how do you choose?** Access patterns, scale, consistency, flexibility of queries. → [01](01-sql-vs-nosql.md)
2. **Name the NoSQL families with an example and a use case each.** Key-value (Redis, cache), document (MongoDB, catalog), wide-column (Cassandra, event timelines), graph (Neo4j, fraud rings).
3. **Explain CAP. Where does Cassandra sit?** AP by default, tunable per request; PACELC: PA/EL.
4. **Why not just use Postgres for everything?** Often you should; NoSQL wins when write volume, availability across regions, or schema flexibility exceed what one primary handles.

## Cassandra internals
5. **Describe Cassandra's architecture.** Masterless ring, consistent hashing with vnodes, gossip, replication by RF, coordinator. → [02](02-cassandra-architecture.md)
6. **Partition key vs clustering key?** Placement vs sort order inside the partition.
7. **Why are writes fast?** Commit log + memtable, immutable SSTables, no read-before-write.
8. **What are tombstones and why do they hurt?** Delete markers kept for gc_grace; scanning many slows reads; zombie data if repair doesn't run.
9. **Compaction strategies?** STCS (write-heavy), LCS (read-heavy), TWCS (time series + TTL), UCS (5.0, adaptive).
10. **How are conflicts resolved?** Per-cell last-write-wins by timestamp.

## Modeling ⭐
11. **How do you model data in Cassandra?** Query-first, one table per query, denormalize. → [03](03-query-first-data-modeling.md)
12. **What's wrong with ALLOW FILTERING?** Full scan across nodes; unpredictable latency.
13. **How do you handle a partition that grows forever?** Time bucket or bucket number in the partition key.
14. **Secondary indexes / SAI: when?** Occasional lookups, filters within a partition; not hot app queries.
15. **When do you use batches?** Logged batch for denormalized copies of one change; not for bulk loads.

## Consistency ⭐
16. **Explain consistency levels and R + W > RF.** → [04](04-consistency-levels.md)
17. **What do hinted handoff, read repair and repair do?**
18. **What are lightweight transactions and their cost?** Paxos compare-and-set, ~4 round trips (lab: 4× slower).

## MongoDB, Redis, design
19. **MongoDB: embed or reference?** Embed bounded, read-together data; reference large/unbounded/shared. → [05](05-mongodb-redis-basics.md)
20. **Design FoodRun's live order tracking.** Walk through the mini project tables, LOCAL_QUORUM, TTL, node failure. → [06](06-mini-project-order-tracking.md)

## Rapid-fire
| Q | A |
|---|---|
| Default partitioner | Murmur3Partitioner |
| QUORUM with RF 5 | 3 |
| Default gc_grace_seconds | 864000 (10 days) |
| Default num_tokens (4.0+) | 16 |
| Is INSERT an upsert? | Yes |
| Can you join in CQL? | No |
| Redis persistence options | RDB snapshots, AOF |
| MongoDB CDC feature | Change streams (oplog) |
| Cassandra 5.0 index type | SAI (storage-attached index) |
| Production replication strategy | NetworkTopologyStrategy |

---

**Next:** [10: Practice Plan and Checklist](10-practice-plan-and-checklist.md)

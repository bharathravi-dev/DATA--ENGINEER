# 05: MongoDB and Redis Basics

> Both show up in most data engineering job descriptions: MongoDB as an application database you'll extract from (CDC, connectors), Redis as the cache and fast state store next to your pipelines. Enough to read their data models, query them, and know when to use them.

## What you'll learn
- MongoDB: documents, embedding vs referencing, queries, updates, aggregation pipelines, indexes
- Redis: strings, hashes, lists, sets, sorted sets, streams, TTL, typical patterns
- How each gets into the lakehouse

**Lab:** [project/labs/lab_05_mongodb_redis.py](project/labs/lab_05_mongodb_redis.py) · output [results/labs/lab_05_mongodb_redis.txt](project/results/labs/lab_05_mongodb_redis.txt). Uses **mongomock** and **fakeredis** (in-process emulators of pymongo and redis-py), so it runs without servers. Real servers: `docker run -p 27017:27017 mongo` and `docker run -p 6379:6379 redis`, then change the client line ⚠️ NOT RUN against real servers.

---

## Part A: MongoDB
### 1. Documents
```js
{ _id: 2, name: "Biryani House", city: "Chennai", rating: 4.4, tags: ["biryani"],
  menu: [ { item: "Chicken Biryani", price: 280 } ],
  delivery: { radius_km: 6, free_above: 499 } }        // only this restaurant has 'delivery'
```
- Database → collections → documents (BSON). Schema is per document (enforce with JSON Schema validation if you need it).
- **Embed** what you read together and is bounded (menu items); **reference** (store ids) what's large, shared or unbounded (orders of a restaurant). Max document size 16 MB.

### 2. Queries (lab)
```python
db.restaurants.find({"city": "Pune", "rating": {"$gte": 4}}, {"_id": 0, "name": 1, "rating": 1})   # [{'name': 'Dosa Corner', 'rating': 4.5}]
db.restaurants.find({"menu.price": {"$lt": 100}})            # inside an embedded array -> ['Dosa Corner']
db.restaurants.find({"tags": "veg"})                          # array contains -> ['Dosa Corner', 'Pizza Planet']
db.restaurants.update_one({"_id": 3}, {"$set": {"rating": 4.1}, "$push": {"menu": {...}}})
```
### 3. Aggregation pipeline (MongoDB's GROUP BY)
```python
[{"$unwind": "$menu"},
 {"$group": {"_id": "$city", "avg_price": {"$avg": "$menu.price"}, "items": {"$sum": 1}}},
 {"$sort": {"_id": 1}}]
# Chennai avg 280.0 over 1 items | Pune avg 177.8 over 5 items
```
Stages map to SQL: `$match` = WHERE, `$group` = GROUP BY, `$project` = SELECT, `$lookup` = LEFT JOIN, `$unwind` = explode (Ch 10).

### 4. Scaling and getting data out
- Indexes: single, compound (`[("city", 1), ("rating", -1)]`), multikey (arrays), text, geo. Same left-prefix rules as SQL.
- Replica sets (primary + secondaries, automatic failover); sharding by a shard key (hashed or ranged).
- To the lake: **change streams** (MongoDB's CDC, built on the oplog), Debezium MongoDB connector, Kafka Connect, or Spark's MongoDB connector. Nested documents land as structs/arrays: flatten them with Ch 10 techniques.

## Part B: Redis
### 5. Data structures (lab)
```
1. cache-aside: ['miss', 'hit', 'hit'] -> database called 1 time, TTL 300 s
2. atomic counters: {'orders:today:Chennai': '3', 'orders:today:Pune': '5'}
3. sorted set top 3: [('Momo Point', 4.7), ('Dosa Corner', 4.5), ('Biryani House', 4.4)]
4. hash: {'lat': '18.52', 'lon': '73.85', 'status': 'delivering', 'order': '9001'} | expires in 60 s
5. rate limit (3/min): [True, True, True, False, False]
6. list as queue: LPOP -> order 9001 confirmed | stream (XADD/XRANGE): PLACED, DELIVERED
```
| Type | Commands | Use |
|---|---|---|
| String | `GET/SET key [EX s]`, `INCR` | Cache, counters, locks (`SET key val NX EX 30`) |
| Hash | `HSET/HGETALL` | Object with fields (rider state) |
| List | `LPUSH/RPOP/BRPOP` | Simple queues |
| Set / Sorted set | `SADD`, `ZADD/ZREVRANGE` | Unique members, leaderboards, top-N |
| Stream | `XADD/XREADGROUP` | Small event log with consumer groups (Kafka-lite) |

### 6. Know the limits
- Everything in RAM; persistence via RDB snapshots and/or AOF log; replication + Sentinel or Redis Cluster for HA/sharding. Treat it as a cache unless configured as durable.
- Single-threaded command execution: one slow command (`KEYS *` on millions of keys) blocks everyone; use `SCAN`.
- Cache invalidation: TTLs + delete on update; watch for thundering herds when a hot key expires.
- License note: Redis changed licenses in 2024 (and added AGPL in 2025); **Valkey** is the Linux Foundation fork used by AWS ElastiCache and others ⚠️ VERIFY.

## 7. Interview answer
> "MongoDB stores flexible JSON documents: I embed bounded data that's read together, reference unbounded data, and use aggregation pipelines for analytics-style queries; change streams or Debezium get it into the lake. Redis is an in-memory key-value store with data structures: caching with TTLs, counters, leaderboards with sorted sets, rate limiting; it's fast but RAM-bound and not a system of record by default."

---

**Next:** [06: Mini Project: FoodRun Order Tracking on Cassandra](06-mini-project-order-tracking.md)

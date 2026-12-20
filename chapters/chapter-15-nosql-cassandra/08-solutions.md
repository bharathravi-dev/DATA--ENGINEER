# 08: Solutions

> Answers marked ✅ RUN were checked on the local 3-node Cassandra 5.0.9 cluster on 2026-12-15; ⚠️ NOT RUN marks reasoning only.

## A. Choosing a store
**1.** (a) Key-value/document (Redis with persistence or DynamoDB): read/write by user id, small, high volume. (b) Document (MongoDB) or Postgres JSONB: varied attributes, queries on fields. (c) Graph (Neo4j/Neptune): multi-hop traversals. (d) Relational (Postgres): ACID, constraints, audits. (e) Wide-column (Cassandra/ScyllaDB/Bigtable) partitioned by user (+ time bucket): huge write rate, read by key.

**2.** Availability: rider GPS and order-status timeline: during a partition it's better to show a slightly old position than an error. Consistency: payment capture or coupon redemption: refusing is better than charging twice or redeeming a coupon twice.

## B. Architecture
**3.** With RF 3 and vnodes, replicas of different partitions are spread over all nodes, so **2** failed nodes are enough to make *some* partitions lose quorum (those whose two replicas include both failed nodes). Every partition is unreadable at QUORUM only when every replica set has 2 failures: with 6 nodes that needs at least 5 down in the worst case ⚠️ NOT RUN (depends on token layout; with racks/NTS placement, losing one whole rack is tolerated).

**4.** The coordinator is the node the client sent the request to: it finds the replicas, forwards the request, waits for the consistency level and answers. A token-aware driver computes the token itself and sends the request to a replica, which then coordinates (saves a network hop).

**5.**
```sql
CREATE TABLE rider_gps (rider_id int, ts timestamp, lat double, lon double,
  PRIMARY KEY ((rider_id), ts)) WITH CLUSTERING ORDER BY (ts DESC) AND default_time_to_live = 86400;
INSERT INTO rider_gps (rider_id, ts, lat, lon) VALUES (42, '2026-03-01 12:00:00', 18.52, 73.85);
```
Inserting the same `(rider_id, ts)` again overwrites the row (upsert, last write wins); no error (lab 02 section 4).

**6.** Writes append to the commit log and memtable only; no read-before-write, no in-place update. Reads must check the memtable and possibly many SSTables and merge cells by timestamp. More SSTables and tombstones slow reads; compaction (choose the right strategy: LCS/UCS for read-heavy, TWCS for TTL time series) and fewer deletes fix it.

**7.** Deletes write tombstones that stay for `gc_grace_seconds` (10 days); reads of the queue partition scan through millions of tombstones (warnings and eventually `TombstoneOverwhelmingException`). Redesign: don't use Cassandra as a queue (use Kafka); if you must, partition by time bucket and read only the current bucket, let old buckets expire with TTL + TWCS, never delete row by row.

## C. Modeling
**8.**
```sql
CREATE TABLE reviews_by_restaurant (restaurant_id int, review_time timestamp, review_id uuid, customer_id int, rating int, text text,
  PRIMARY KEY ((restaurant_id), review_time, review_id)) WITH CLUSTERING ORDER BY (review_time DESC, review_id ASC);
CREATE TABLE reviews_by_customer (customer_id int, review_time timestamp, review_id uuid, restaurant_id int, rating int,
  PRIMARY KEY ((customer_id), review_time, review_id)) WITH CLUSTERING ORDER BY (review_time DESC, review_id ASC);
CREATE TABLE rating_totals (restaurant_id int PRIMARY KEY, reviews counter, rating_sum counter);   -- avg = sum / count
```
Write each review to both tables in a logged batch; update counters separately (counters can't be batched with non-counters). If a restaurant could get millions of reviews, add a month bucket to `reviews_by_restaurant`.

**9.** ✅ RUN. (a) works (356 rows). (b) fails: partition key incomplete → "Cannot execute this query as it might involve data filtering". (c) works (range on the first clustering column; 171 rows). (d) fails: `PRIMARY KEY column "order_id" cannot be restricted as preceding column "order_time" is not restricted`. (e) works: ORDER BY on the clustering column (reverse of the defined order) is allowed when the partition key is fixed.

**10.** 200,000 × 300 B = 60 MB and 200k rows per partition, and the partition is hot all day. Too big. Use `((restaurant_id, day, hour))` (~8k rows/hour at peak) or `((restaurant_id, day, bucket))` with `bucket = order_id % 16` and query the 16 buckets in parallel.

**11.** Right: writing the same logical change to several denormalized tables (atomic: all eventually apply). Anti-pattern: bulk loading many unrelated partitions in one batch; the coordinator must hold and write all of them and becomes a bottleneck (`batch_size_fail_threshold`). Use concurrent async writes for bulk loads. Unlogged batches are fine only for many rows of the **same** partition.

**12.** ✅ RUN on the mini project data: `CREATE INDEX ON orders_by_customer (amount) USING 'sai'` then `SELECT count(*) ... WHERE amount > 1000` returned 3,615 without ALLOW FILTERING. The query still touches every node. Keep the index for occasional/admin queries or to filter inside a partition (`WHERE customer_id = ? AND amount > ?`); build a query table if this is a hot app query.

## D. Consistency
**13.** Strong when R + W > 3: (ONE, ALL) 1+3=4 ✓; (QUORUM, QUORUM) 2+2=4 ✓; (ONE, QUORUM) 1+2=3 ✗; (ALL, ONE) 3+1=4 ✓; (TWO, TWO) 2+2=4 ✓. (Lab 04 showed ONE/ONE returning stale data.)

**14.** LOCAL_QUORUM waits for 2 of 3 replicas in the local DC: low latency, and a full outage of the *other* DC doesn't affect it. QUORUM needs 4 of 6 across both DCs: every request waits on cross-DC round trips, and if one whole DC is down only 3 of 6 replicas remain, so QUORUM fails. Use LOCAL_QUORUM per region; EACH_QUORUM only for writes that must be durable in every region before acking.

**15.** Hinted handoff: coordinator stores missed writes for a down replica and replays them when it returns (only for `max_hint_window`, 3 h). Read repair: a read at QUORUM/ALL that sees different versions writes the newest back. `nodetool repair`: full comparison (Merkle trees) and sync of all data. Without repair, replicas that missed writes beyond the hint window stay inconsistent, and if a replica missed a tombstone and `gc_grace_seconds` passes, the deleted data **comes back** (zombie data).

**16.** ✅ RUN
```sql
CREATE TABLE users_by_name (username text PRIMARY KEY, customer_id int);
INSERT INTO users_by_name (username, customer_id) VALUES ('dosa_fan', 1) IF NOT EXISTS;   -- [applied] = True
INSERT INTO users_by_name (username, customer_id) VALUES ('dosa_fan', 2) IF NOT EXISTS;   -- [applied] = False, customer_id = 1
```
The failed claim returns the existing row, so the app can say "taken".

## E. MongoDB and Redis
**17.**
```python
db.restaurants.aggregate([
    {"$match": {"city": "Pune"}},
    {"$unwind": "$tags"},
    {"$group": {"_id": "$tags", "restaurants": {"$sum": 1}}},
    {"$sort": {"restaurants": -1}},
    {"$limit": 3}])
```
⚠️ NOT RUN (same stages as lab 05).

**18.**
```
(a) INCR rl:{user}:{epoch_minute} ; EXPIRE rl:{user}:{epoch_minute} 60 ; allow if value <= 100
    (sliding window: ZADD rl:{user} now now ; ZREMRANGEBYSCORE rl:{user} 0 now-60000 ; ZCARD rl:{user})
(b) ZINCRBY top:orders:2026-03-04 1 "restaurant:17" on each order ; ZREVRANGE top:orders:2026-03-04 0 9 WITHSCORES ;
    EXPIRE top:orders:2026-03-04 172800
(c) SET menu:{restaurant_id} '<json>' EX 600 ; GET menu:{restaurant_id} ; DEL menu:{restaurant_id} when the menu changes
```

---

**Next:** [09: Interview Questions](09-interview-questions.md)

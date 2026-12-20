# 07: Exercises

> 18 exercises. Cassandra ones run against `./cassandra/start_cluster.sh` (cqlsh: `work/apache-cassandra-5.0.9/bin/cqlsh 127.0.0.1`). Solutions in [08-solutions.md](08-solutions.md).

## A. Choosing a store (lesson 01)
1. For each, pick a store family and say why: (a) shopping cart for 10M users, (b) product catalog with very different attributes per category, (c) "people who ordered from the same restaurants as you", (d) payments ledger, (e) clickstream at 200k events/s read by user.
2. Explain CAP with a FoodRun example where you'd choose availability, and one where you'd choose consistency.

## B. Cassandra architecture (lesson 02)
3. A 6-node cluster, RF 3. How many nodes can fail before *some* partition becomes unreadable at QUORUM? Before *every* partition is unreadable?
4. What is the coordinator, and how does a token-aware driver change its role?
5. Write a table for "rider GPS points, newest first per rider" and insert 3 points. What happens if you insert the same (rider_id, ts) twice?
6. Why are Cassandra writes faster than reads? What makes reads slower over time, and what fixes it?
7. You delete 1 million rows per day from a "queue" table and reads get slower. Why? How should you redesign?

## C. Data modeling (lesson 03)
8. Model these queries for FoodRun reviews: (a) reviews of a restaurant, newest first, (b) reviews written by a customer, (c) average rating per restaurant (approximate OK). Give the tables with primary keys.
9. Which of these queries work on `PRIMARY KEY ((restaurant_id, day), order_time, order_id)`? (a) `WHERE restaurant_id=1 AND day='2026-03-04'`, (b) `WHERE restaurant_id=1`, (c) `WHERE restaurant_id=1 AND day='2026-03-04' AND order_time > '2026-03-04 12:00'`, (d) `WHERE restaurant_id=1 AND day='2026-03-04' AND order_id=5`, (e) `... ORDER BY order_time DESC`.
10. A restaurant gets 200,000 orders a day at peak and each row is 300 bytes. Is a day bucket OK? Propose a better key.
11. When is a logged batch the right tool, and when is it an anti-pattern?
12. Create a SAI index on `orders_by_customer.amount` and query `amount > 1000`. Compare with a query table. When would you keep the index?

## D. Consistency (lesson 04)
13. RF 3. Which combinations give strong consistency: (W=ONE, R=ALL), (QUORUM, QUORUM), (ONE, QUORUM), (ALL, ONE), (TWO, TWO)?
14. Two data centers, RF 3 each. Compare LOCAL_QUORUM and QUORUM for latency and for what survives a full DC outage.
15. Explain hinted handoff, read repair and `nodetool repair`. What goes wrong if repair never runs?
16. Implement "claim a unique username" with an LWT and show the result of a second claim.

## E. MongoDB and Redis (lesson 05)
17. Write a MongoDB aggregation for the top 3 cuisines (tags) by number of restaurants in Pune.
18. Design Redis keys for (a) a per-user rate limit of 100 requests/minute, (b) a live "top 10 restaurants by orders today" board, (c) caching a restaurant's menu for 10 minutes. Give commands.

---

**Next:** [08: Solutions](08-solutions.md)

# 03: Query-first Data Modeling ⭐⭐

> In a relational database you model the data, then write any query. In Cassandra you list the queries first, then build one table per query, so every read hits one partition. This lesson does that for FoodRun and shows what breaks when you don't.

## What you'll learn
- The query-first process (Chebotko method in short)
- Denormalization and keeping copies in sync with logged batches
- Why non-key filters fail, `ALLOW FILTERING`, and SAI indexes (Cassandra 5.0)
- Partition sizing and bucketing
- TTL, counters and other modeling tools

**Lab:** [project/labs/lab_03_query_first_modeling.py](project/labs/lab_03_query_first_modeling.py) · output [results/labs/lab_03_query_first_modeling.txt](project/results/labs/lab_03_query_first_modeling.txt)

---

## 1. The process
1. **List the application's queries** (with their filters and sort order).
2. **One table per query**: partition key = the equality filter; clustering columns = the sort and range filters; add columns the screen needs.
3. **Check partition size** (rows × row size): bucket if unbounded.
4. **Write paths**: every event writes to every table that needs it.

| Query | Table | Primary key |
|---|---|---|
| Q1 customer's orders, newest first | `orders_by_customer` | `((customer_id), order_time DESC, order_id)` |
| Q2 restaurant's orders for a day, by time | `orders_by_restaurant_day` | `((restaurant_id, day), order_time, order_id)` |
| Q3 order status timeline | `order_status_by_order` | `((order_id), status_time)` |

Naming convention `<entity>_by_<partition key>` makes the purpose obvious. The `order_id` clustering column makes the key unique when two orders share a timestamp.

## 2. Lab results
```
loaded 3000 orders into 3 query tables with logged batches in 14.7s
Q1: customer 42's orders: 2026-03-11 12:28 order 25 ... (newest first, one partition)
Q2: restaurant 1, 2026-03-05, between 12:00 and 14:00: 2 orders
Q3: order 7: PLACED -> PICKED_UP -> DELIVERED
```
**Logged batch** = the writes to the 3 tables either all eventually apply or none (atomic, not isolated). Use batches for keeping denormalized copies consistent, **not** for bulk loading many partitions (that overloads the coordinator; use concurrent async writes instead, as the mini project does).

## 3. What you can't do
```
WHERE restaurant_id = 3 -> Cannot execute this query as it might involve data filtering and thus may have
                           unpredictable performance. If you want to execute this query despite the performance
                           unpredictability, use ALLOW FILTERING
with ALLOW FILTERING: 94 rows, but it scanned all 3000 rows on every node
partition key half missing (no day) -> same error
```
- Filtering by a non-key column means reading every partition. `ALLOW FILTERING` makes Cassandra do it: fine on 3,000 rows, a timeout on a billion. It's acceptable only *within* one partition (`WHERE customer_id = 42 AND amount > 500 ALLOW FILTERING`).
- **SAI (Storage-Attached Index, 5.0)**: `CREATE INDEX ON orders_by_customer (restaurant_id) USING 'sai'` made the query work without ALLOW FILTERING (94 rows). It still asks every node, so use it for occasional lookups or together with the partition key, not as a replacement for a query table. (SAI also powers vector search in 5.0.)
- Materialized views exist but are experimental and off by default: maintain your own tables.

## 4. Partition size and bucketing
```
unbucketed (restaurant_id): biggest partition = restaurant 1 with 866 rows, grows forever
bucketed (restaurant_id, day): biggest partition = 70 rows; bounded by one day
```
Rules of thumb: partitions under ~100 MB and ~100k rows; avoid hot partitions (one popular key getting most traffic). Bucket by time (day/hour/month) or add a bucket number (`(restaurant_id, bucket)` with `bucket = order_id % 8`, then query all 8). Estimate: rows per partition = rate × bucket length; size = rows × avg row bytes.

## 5. Other tools
- **TTL**: `default_time_to_live` per table or `USING TTL` per write. Lab: rider location with TTL 2 s was gone after 3 s. Pair time-series + TTL with TWCS compaction.
- **Counters**: `UPDATE t SET orders = orders + 1`: a separate table type, not idempotent (a retry can double count). Fine for approximate dashboards.
- **Static columns**: one value per partition (e.g. restaurant name in `orders_by_restaurant_day`).
- **Collections** (`list`, `set`, `map`) and UDTs: small, bounded data only.
- **No joins, no foreign keys**: the application or the pipeline keeps copies consistent.

## 6. Interview answer
> "I list the queries first and design one table per query, choosing the partition key from the equality filter and clustering columns from the sort and range. Data is duplicated across tables and written together with a logged batch. I check partition size and add a time bucket for unbounded keys. I avoid ALLOW FILTERING and secondary indexes on the hot path."

---

**Next:** [04: Consistency Levels](04-consistency-levels.md)

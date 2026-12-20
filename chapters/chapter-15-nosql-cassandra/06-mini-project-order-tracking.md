# 06: Mini Project: FoodRun Order Tracking on Cassandra ⭐⭐

> The FoodRun app shows "my orders", the kitchen screen shows today's orders, and customers watch the order status and rider position live. These reads must be fast and keep working when a node dies. This project designs the tables query-first, loads 125,000 writes, measures latency, kills a node and checks every answer against a ground truth.

**Code:** [project/pipeline/order_tracking.py](project/pipeline/order_tracking.py) · output [project/results/mini_project.txt](project/results/mini_project.txt) · tests [project/tests/test_order_tracking.py](project/tests/test_order_tracking.py)

## 1. Queries → tables
| Query | Table | Primary key | Notes |
|---|---|---|---|
| Q1 my orders, newest first | `orders_by_customer` | `((customer_id), order_time DESC, order_id)` | `LIMIT 10` for the first screen |
| Q2 restaurant's orders today | `orders_by_restaurant_day` | `((restaurant_id, day), order_time, order_id)` | Bucketed by day |
| Q3 latest status + timeline | `status_by_order` | `((order_id), status_time DESC)` | `LIMIT 1` = latest |
| Q4 rider's last position | `rider_location` | `((rider_id), ts DESC)` | `default_time_to_live = 3600` |
| Orders per restaurant per day | `restaurant_daily_counts` | `((restaurant_id), day)` | Counter column |

Keyspace RF 3, reads and writes at `LOCAL_QUORUM`.

## 2. Run it
```bash
cd project
./run_local.sh          # starts 3 nodes (macOS: add loopback aliases first, see cassandra/start_cluster.sh), tests, pipeline
./run_local.sh 1        # single node: RF 1, skips the node-failure part
```

## 3. Results (2026-12-15, 3 local nodes on one machine)
```
loaded 20,000 orders and 65,090 status events = 125,090 writes in 50.1s (2,496 writes/s from one Python process, concurrency 100)
Q1 customer 439: 4 orders, newest 2026-03-06 05:56 (order 124)
Q2 restaurant 1 on 2026-03-04: 356 orders, first 00:07, last 23:52
Q3 order 124 latest: DELIVERED; timeline (newest first): ['DELIVERED', 'PICKED_UP', 'ACCEPTED', 'PLACED']
latency over 200 random calls each (median / p99 ms):  Q1 1.90 / 6.43   Q2 2.40 / 9.36   Q3 1.88 / 7.90
correctness vs ground truth (300 random orders): Q1 300/300, Q2 300/300, Q3 300/300, CNT 300/300

node 3 down: wrote 100 new orders with a node down; reads: all 300/300
node 3 restarted; reads at ALL: all 300/300; the 100 orders written while node 3 was down, read at ALL: 100/100
'all orders of restaurant 1' from orders_by_customer with ALLOW FILTERING: 2804 rows in 74 ms (full scan of every partition)
```
Reading it:
- **Throughput** here is limited by one Python client and three nodes sharing one machine; real clusters do tens of thousands of writes/s per node, and you scale by adding nodes and clients.
- **Every query is one partition**, so latency stays in single-digit milliseconds regardless of table size. The ALLOW FILTERING scan is already slower at 20k rows and grows linearly.
- **A node died and nothing failed**: LOCAL_QUORUM needs 2 of 3. After restart, hints brought node 3 up to date.
- **Counters matched** because nothing retried; counter updates aren't idempotent, so a timeout + retry could over-count. Don't use counters for money.

## 4. Design decisions to defend
| Decision | Why | Alternative |
|---|---|---|
| One table per query, 4 copies of each order | Single-partition reads | SAI indexes: simpler writes, slower fan-out reads |
| Day bucket for restaurants | Popular restaurants would make unbounded partitions | Hour bucket for very busy ones |
| `status_by_order` DESC + LIMIT 1 for latest status | One partition, newest row first | A separate `latest_status` table (one more write, no clustering scan) |
| LOCAL_QUORUM | Strong consistency, tolerates one replica down | ONE for rider GPS (stale is OK, faster) |
| TTL on rider locations | Data cleans itself; no delete jobs | TWCS compaction to drop whole expired SSTables |
| execute_concurrent with prepared statements | Fast bulk load without batches | Spark Cassandra Connector for big backfills ⚠️ check Spark 4 support |

## 5. Where it fits in a data platform
The order service writes to Postgres (system of record) and emits events (Ch 13). A consumer (or Spark job, Ch 14) writes the tracking tables in Cassandra for the app. Analytics never query Cassandra directly: they read the same events in the lakehouse. If you must extract from Cassandra: Spark Cassandra Connector full scans by token range, or CDC (Cassandra's `cdc_raw` commit-log segments, or a Debezium Cassandra connector ⚠️ VERIFY maturity).

## 6. Make it yours
1. Add `latest_status_by_order` (one row per order) and compare Q3 latency.
2. Make rider GPS write at `ONE` and measure the difference in write throughput.
3. Add an hour bucket to `orders_by_restaurant_day` for restaurant 1 only; how does Q2 change?
4. Stop node 2 *and* 3: which queries fail at LOCAL_QUORUM? Switch reads to ONE and retry.
5. Add `orders_by_rider_day` and fill it from the status events where `rider_id` is set.

---

**Next:** [07: Exercises](07-exercises.md)

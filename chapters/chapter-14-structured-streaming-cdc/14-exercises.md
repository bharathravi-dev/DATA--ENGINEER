# 14: Exercises

> 22 exercises. Run them against the Ch 13 Kafka cluster (`project/kafka.sh start`) and `project/common.py` helpers. Solutions in [15-solutions.md](15-solutions.md).

## A. Model, sources, sinks (lessons 01–02)
1. Write a streaming query that reads `foodrun.orders.ch14` from Kafka and prints the count per partition to the console every 5 seconds. Which output mode do you need?
2. Explain why `df.count()` fails on a streaming DataFrame, and how you'd get a running count instead.
3. A query uses `startingOffsets=earliest`. It ran yesterday; today you restart it. Does it re-read the topic from the beginning? Why?
4. Write bronze from Kafka to Delta with `maxOffsetsPerTrigger=500` and `availableNow`. With 2,000 waiting messages, how many batches do you expect? Check `recentProgress`.
5. Which of these sinks are exactly-once: Delta, Kafka, foreachBatch with `mode("append")`, foreachBatch with MERGE on a key, console?

## B. Output modes and triggers (lessons 03–04)
6. For each query pick the allowed output modes: (a) filter + select, (b) `groupBy("city").count()`, (c) windowed count with watermark, (d) stream-stream inner join.
7. Your team runs a streaming job 24/7 that feeds a dashboard refreshed every hour. Suggest a cheaper setup and what you must keep.
8. Why was `trigger(once=True)` deprecated in favour of `availableNow`?

## C. Checkpoints and fault tolerance (lesson 05)
9. Draw the files written for batch 7 in order, and say what happens if the driver dies after each one.
10. A developer changes `groupBy("city")` to `groupBy("city", "zone")` and restarts with the same checkpoint. What happens and what should they do?
11. In foreachBatch you append to a Delta table. Make the write idempotent two different ways.
12. The job was down for 9 days; topic retention is 7 days. What happens at restart, and what are your options?

## D. Watermarks, windows, joins (lessons 06–08)
13. Watermark delay 5 minutes, 10-minute tumbling windows. Events arrive in batches: [10:02, 10:09], [10:14], [10:06, 10:21], [10:04]. After each batch, give the watermark, which windows are emitted (append mode) and which events are dropped.
14. Compute 30-minute revenue every 10 minutes per city. How many windows does an order at 12:17 fall into? List them.
15. Count customer sessions with a 20-minute gap. What output mode do you use and when is a session emitted?
16. Join orders with payments (payment within 15 minutes of the order). Write the join with watermarks. What happens to state if you forget the time condition?
17. A stream-static join against a Delta dimension: a restaurant is added 2 minutes after its first order. What do you see, and how would you fix it?

## E. foreachBatch and CDC (lessons 09–12)
18. Write a foreachBatch MERGE that keeps the latest status per order, ignoring older events. Why must you dedupe the batch first?
19. List three things query-based CDC misses that log-based CDC captures.
20. Given these Debezium events for one key in one batch: `c lsn 10`, `u lsn 12`, `u lsn 11` (arrived late), `d lsn 14`, `c lsn 15`: what's the final state? What if the target already has LSN 16?
21. Why does Debezium send a tombstone after a delete, and what must your Spark code do with it?
22. Design: Postgres `orders` table (50M rows, 2,000 changes/s) must be in Delta with < 5 min latency, plus an SCD2 history. Sketch components, keys, partitioning and the MERGE.

---

**Next:** [15: Solutions](15-solutions.md)

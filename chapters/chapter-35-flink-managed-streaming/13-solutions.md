# 13: Solutions

Exercises 1–6 are checked against plain Python by [project/solutions/solutions.py](project/solutions/solutions.py): `Summary: 6 of 6 exercises check out`. All queries run on the deduplicated `events` view:
```sql
CREATE TEMPORARY VIEW events AS SELECT * FROM (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY pt) AS rn FROM raw_events) WHERE rn = 1;
```

---

## 1. Delivered per city per 15 minutes
```sql
SELECT window_start, city, COUNT(*) FROM TABLE(TUMBLE(TABLE events, DESCRIPTOR(ts), INTERVAL '15' MINUTES))
WHERE type = 'delivered' GROUP BY window_start, window_end, city;
```
24 windows; busiest is 14:30 UTC (20:00 IST) Bengaluru with 37 deliveries, then 14:45 Bengaluru 28. Deliveries peak about 40 minutes after the orders do.

## 2. Session windows per order
```sql
SELECT order_id, COUNT(*) AS sessions FROM (
  SELECT order_id, window_start FROM TABLE(SESSION(TABLE events PARTITION BY order_id, DESCRIPTOR(ts), INTERVAL '25' MINUTES))
  GROUP BY order_id, window_start, window_end)
GROUP BY order_id;
```
75 of 352 orders have a gap of more than 25 minutes between two consecutive events (usually pickup → delivery), so they split into 2 sessions. Session windows group bursts of activity; a long gap is itself a signal (slow delivery).

## 3. Window Top-N
```sql
SELECT window_start, city, revenue, rn FROM (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY window_start, window_end ORDER BY revenue DESC) AS rn FROM (
    SELECT window_start, window_end, city, SUM(amount) AS revenue
    FROM TABLE(TUMBLE(TABLE events, DESCRIPTOR(ts), INTERVAL '15' MINUTES))
    WHERE type = 'placed' GROUP BY window_start, window_end, city))
WHERE rn <= 2;
```
13:30 UTC: Bengaluru ₹15,809, Chennai ₹8,522; 13:45: Bengaluru ₹11,618, Hyderabad ₹11,319. Window Top-N is append-only because each window is final when it fires; a Top-N without windows would emit updates forever.

## 4. A 30-second watermark
Predicted with `simulate(events, timedelta(seconds=30))`: 3 dropped. Flink counted 358 of 361. Compare: 5 s dropped 4, 10 min dropped 0. Only events more than ~5 minutes late are at risk with a 5-minute window, so the delay matters less than the tail of lateness.

## 5. Repeat customers within 60 minutes
```sql
SELECT customer_id, MAX(n) FROM (
  SELECT customer_id, COUNT(*) OVER (PARTITION BY customer_id ORDER BY ts
                                     RANGE BETWEEN INTERVAL '60' MINUTE PRECEDING AND CURRENT ROW) AS n
  FROM events WHERE type = 'placed')
GROUP BY customer_id HAVING MAX(n) >= 2;
```
59 customers placed 2+ orders within an hour; 5 placed 3+. An OVER window gives a value *per event* (good for fraud features), unlike a GROUP BY window which gives one row per window.

## 6. upsert-kafka
```sql
CREATE TABLE city_counts (city STRING, placed BIGINT, PRIMARY KEY (city) NOT ENFORCED)
WITH ('connector' = 'upsert-kafka', 'topic' = 'city_counts', 'key.format' = 'json', 'value.format' = 'json', ...);
INSERT INTO city_counts SELECT city, COUNT(*) FROM events WHERE type = 'placed' GROUP BY city;
```
352 messages, one per update (no −U retractions are written; the key identifies the row). The answer is the **last value per key**: Bengaluru 126, Chennai 90, Hyderabad 79, Pune 57. Use a compacted topic (`cleanup.policy=compact`) so Kafka keeps only the latest per key.

## 7. Rider GPS state
400,000 riders × 20 points × 50 bytes ≈ 400 MB of raw state, plus overhead (RocksDB keys, serialization) — plan for ~1–2 GB. RocksDB with incremental checkpoints. Use `ListState` capped at 20 (drop the oldest on add), and TTL of 30 minutes since last write so offline riders disappear; an event-time timer can also emit "rider offline" when no point arrives for 5 minutes.

## 8. Idle partitions
The source watermark is the minimum over its partitions; idle partitions hold it at their last value, so no window fires and no event-time timer fires until they get data: dashboards freeze at night. Set `'scan.watermark.idle-timeout'`/`table.exec.source.idle-timeout = 1 min` (SQL) or `WatermarkStrategy.with_idleness(Duration.of_minutes(1))`. Consider watermark alignment if partitions differ a lot in speed.

## 9. Fraud rule
DataStream `KeyedProcessFunction` keyed by `customer_id`: `ListState` of (ts, city) for the last 10 minutes; on each placed event, append, drop entries older than 10 minutes, and emit an alert if `len >= 3` and `len({city}) >= 2`; register a timer at ts + 10 min to clean up. Latency is per event (milliseconds). SQL alternative with `MATCH_RECOGNIZE` (a sketch, not run here; it needs a stream of placed events only, so filter first):
```sql
SELECT * FROM events MATCH_RECOGNIZE (
  PARTITION BY customer_id ORDER BY ts
  MEASURES FIRST(A.ts) AS first_ts, LAST(C.ts) AS last_ts
  ONE ROW PER MATCH AFTER MATCH SKIP PAST LAST ROW
  PATTERN (A B C) WITHIN INTERVAL '10' MINUTE
  DEFINE A AS type = 'placed', B AS type = 'placed',
         C AS type = 'placed' AND (C.city <> LAST(A.city) OR C.city <> LAST(B.city) OR LAST(B.city) <> LAST(A.city)));
```
SQL is easier to review; DataStream is easier to extend (more conditions, model scores). Either way, deduplicate first or a duplicate send triggers alerts.

## 10. Changing the aggregation key
State keyed by `city` can't be reused for `city, zone`. Run the new job **in parallel** (blue/green): start it from the earliest needed offset (or a timestamp at the start of today) with a new consumer group and a new output topic/table; let it catch up; compare its totals per city with the old job; switch the dashboard to the new output at a window boundary; stop the old job with a final savepoint (for rollback). No gap (both run during the switch) and no double counting (the dashboard reads one output at a time).

## 11. Engine choice
(a) Live ETA updates per order: **Flink**: per-order state, event-time timers, millisecond updates. (b) Orders table into Delta every minute: **Spark Structured Streaming** (or Flink CDC → Delta/Paimon); minute latency fits micro-batch and the team's Spark skills. (c) Coupon service reacting to cart events: **Kafka Streams** inside the service: no separate cluster, the logic belongs to the service.

## 12. Real cloud
Not run here. Expect the same window counts as lab 03 for the same watermark, since the data is seeded; differences point at watermark settings or time zones. Cost example: a 2-KPU MSF application ≈ 3 KPU × 730 h a month at the regional KPU price; compare with Confluent Flink CFU-minutes actually used. Delete the application or compute pool afterwards.

---

**Next:** [14: Interview Questions](14-interview-questions.md)

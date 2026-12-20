# 04: Design: Real-Time Clickstream Analytics

> "Product wants a live dashboard of app activity per city, updated within a minute." Streaming designs are judged on event time vs processing time, watermarks, state, exactly-once sinks, and how you serve fast queries.

**Lab:** [project/labs/lab_03_realtime_clickstream.py](project/labs/lab_03_realtime_clickstream.py) (an event-time window processor in plain Python, the logic Spark and Flink run for you) · output [results/labs/lab_03_realtime_clickstream.txt](project/results/labs/lab_03_realtime_clickstream.txt)

---

## 1. Clarify
- Metrics: events, searches, checkouts and conversion per city per minute; top restaurants viewed in the last 15 minutes.
- Freshness: < 1 minute. Accuracy: ~99% live is fine; daily numbers must be exact.
- Volume: 200M clicks/day ≈ 2,300/s, ~11,500/s peak, ~7 MB/s.
- Dashboard: 50 concurrent users slicing by city/platform, sub-second queries.

## 2. Design
```
apps -> collector -> Kafka (clicks, 12 partitions by user_id, Avro + schema registry)
   -> Structured Streaming / Flink: parse, dedupe on event_id within watermark, 1-min event-time windows
        -> gold.clicks_minute (Delta, MERGE by window) ----> SQL warehouse (minute freshness)   OR
        -> real-time OLAP store (Pinot / Druid / ClickHouse) ingesting Kafka directly (sub-second slicing)
   -> bronze raw events (Delta, append) -> nightly batch restates yesterday's aggregates exactly
```

## 3. Deep dives
**Event time, not processing time.** Bucketing by arrival time is simple and wrong: the lab's processing-time counts are off by 3,316 events out of 60,000, because network delay moves events into the wrong minute and duplicates are counted twice.

**Watermarks** trade latency for completeness. The lab runs three:
```
watermark   5s: 1581 late events dropped; error 1319; dedup state 1,129 ids
watermark  60s: 1203 late events dropped; error 1175; dedup state 2,026 ids
watermark 600s:  699 late events dropped; error  683; dedup state 10,899 ids
```
A longer watermark means more complete results, later, with more state in memory. 2% of events arrive 2–30 minutes late (phones offline), so no reasonable watermark catches all of them.

**Stragglers: stream + batch correction.** Late events go to a dead-letter path, and the nightly batch recomputes yesterday from the raw log (error 0 in the lab). Live numbers are ~98% right within a minute; history is exact. With Delta or Iceberg the same code can run as a stream and as a batch over one table (the "kappa-ish" lakehouse pattern, Ch 25).

**State and dedup.** Keep dedup ids only while their window is open (the lab drops them when the window closes); Spark's `dropDuplicatesWithinWatermark` does this. State size = keys × window × watermark: estimate it, use RocksDB state stores for large state.

**Exactly-once sinks.** Kafka source offsets + checkpoint + idempotent sink: Delta's transactional writes with `foreachBatch` keyed on `batchId`, or MERGE on (window, city, event_type). At-least-once into an upsert sink gives effectively-once results.

**Serving.** A dashboard must never scan raw events. Pre-aggregate per minute and serve from:
| Option | Freshness | Query speed | Notes |
|---|---|---|---|
| Delta gold + SQL warehouse | ~1 min | seconds | simplest if you're on a lakehouse |
| Pinot / Druid / ClickHouse | seconds | sub-second, high concurrency | another system to run |
| Redis counters | seconds | ms | fixed metrics only, no slicing |

## 4. Failure handling, cost, security, monitoring
- **Failures:** restart from checkpoint; poison messages to a DLQ topic; schema registry rejects incompatible producers.
- **Cost:** an always-on stream cluster is the main cost; size from peak MB/s and state; consider micro-batch every 30–60 s instead of continuous.
- **Security:** pseudonymous user ids; no PII in the dashboard aggregates.
- **Monitoring:** consumer lag (seconds behind), batch duration vs trigger interval, late-event rate, state size, end-to-end freshness of the gold table.

## 5. Follow-ups
- *"Sessions instead of minutes?"* Session windows with a gap (30 min); state grows with active users; watermark matters more.
- *"Unique users per city per hour?"* Exact distinct counts need state per user; use HyperLogLog (`approx_count_distinct`) for dashboards.
- *"Dashboard is slow at peak."* Pre-aggregate more, add a real-time OLAP store, cache common queries.

## Check yourself
1. Why is processing-time bucketing wrong for analytics?
2. What does a longer watermark cost?
3. How do you make the daily numbers exact if the stream drops late events?
4. Pick a serving store for 50 users slicing by city with sub-second response, and justify it.

---

**Next:** [05: Design: CDC from an OLTP Database into a Lakehouse](05-cdc-into-lakehouse.md)

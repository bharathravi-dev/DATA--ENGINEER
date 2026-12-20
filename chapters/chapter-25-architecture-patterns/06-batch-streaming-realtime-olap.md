# 06 · Batch vs Streaming, and Real-time Analytics Stores ⭐⭐

> Lab: [lab_06_latency_and_realtime_olap.py](project/labs/lab_06_latency_and_realtime_olap.py) · output: [results](project/results/labs/lab_06_latency_and_realtime_olap.txt) · decisions: [stream_engine.yaml](project/decisions/stream_engine.yaml), [realtime_store.yaml](project/decisions/realtime_store.yaml)

## 1. Ask "how fresh?" first, then "how much will it cost?"

Before choosing an engine, get the freshness requirement **as a number with a reason**. "Real time" from a stakeholder can mean 50 ms, 1 minute or "before my 9 a.m. meeting".

Lab 06 part A models end-to-end latency (event happens → visible) over a day of events. The overheads are stated assumptions, not a benchmark:

```
mode                    p50 s    p99 s  runs/day  cluster
batch hourly           2098.5   3863.5        24  on demand
batch every 15 min      572.0   1011.6        96  on demand
micro-batch 30 s         22.9     37.7     2,880  24x7
micro-batch 1 s           1.1      1.6    86,400  24x7
record-at-a-time          0.1      0.1 per event  24x7
```

- Latency ≈ half the trigger interval + processing time.
- **The cost step is not linear.** It is the jump from "cluster runs on demand" to "cluster runs 24×7". Going from 15 minutes to 30 seconds can multiply compute cost several times. Going from 30 s to 1 s costs much less extra.

| Need | Engine pattern | FoodRun example |
|---|---|---|
| Hours | Scheduled batch (Spark, dbt, Airflow) | Finance reports, payouts |
| Minutes | Micro-batch (Spark Structured Streaming, `availableNow` or interval triggers) | City ops dashboard |
| Seconds | Continuous micro-batch, or record-at-a-time | Rider ETA updates |
| Milliseconds, per event | Record-at-a-time (Flink, Kafka Streams) | Fraud rule at checkout |

## 2. Spark Structured Streaming vs Apache Flink (awareness)

| | Spark Structured Streaming | Apache Flink |
|---|---|---|
| Model | Micro-batches (plus a newer low-latency real-time mode; ⚠️ VERIFY status) | Record-at-a-time, continuous |
| Latency | About 100 ms to minutes | Milliseconds |
| State | State store (RocksDB available) | RocksDB state backend, very large keyed state, timers |
| Batch + streaming | One API and one engine for both | Unified too, but most teams use it for streaming |
| Lakehouse sink | First-class Delta, good Iceberg | Good Iceberg, Delta connector, Paimon |
| Team fit | Teams that already use Spark | Teams with streaming specialists |

ADR [0002](project/adrs/0002-use-spark-structured-streaming-for-order-streams.md) picks Spark for FoodRun's streams because of skills and one platform. Its "Negative" section records when that changes: the 5-second fraud rule. Lab 08 shows ADR 0005 superseding it after production showed a p99 of 9 s.

**Why record-at-a-time engines are built differently (lab 06 part B, measured):**

```
5,000 one-row inserts: 4.224s (1,184 rows/s)
one 5,000-row insert:  0.0253s (197,522 rows/s), 167x faster
```

Analytic stores want batches. Flink keeps state locally, emits results continuously and writes to sinks in batches or to stores built for per-event writes (Kafka, key-value stores).

## 3. Real-time OLAP stores: ClickHouse, Apache Druid, Apache Pinot

These are for **user-facing or operational dashboards**: sub-second queries, hundreds to thousands of queries per second, data seconds old. Lakehouse SQL warehouses are great for analysts but are not built for 500 QPS from a partner app.

How they get speed (lab 06 part C shows the core trick with DuckDB):

```
raw rows 5,000,000; rollup rows 8,640 (579x fewer)
last-hour per-minute chart: raw    13.1 ms   rollup    1.7 ms
whole-day revenue by city:  raw    34.2 ms   rollup    1.2 ms
distinct customers: exact 1,835,825 (58 ms), HyperLogLog 1,811,388 (8 ms), error 1.33%
```

- **Rollup at ingestion:** pre-aggregate to (minute, city). You can't drill to `customer_id` any more; that is the trade.
- **Sketches** (HyperLogLog, theta) give mergeable approximate distinct counts.
- **Columnar storage, indexes** (Pinot's star-tree and inverted indexes, ClickHouse's sparse primary index), and segments partitioned by time.

| | ClickHouse | Apache Druid | Apache Pinot |
|---|---|---|---|
| Sweet spot | Fast SQL scans, logs and events, simpler to run | Streaming ingestion plus rollups, time-series slicing | Very high-concurrency, user-facing analytics, upserts |
| Known users (public talks) | Many observability and analytics products | Ad-tech and network analytics | LinkedIn ("who viewed your profile"), Uber Eats |
| Ops weight | Lower | Higher (several node types) | Higher (controller, broker, server, minion) |

The FoodRun scoring (`realtime_store.yaml`) is **not robust**: Pinot 4.17 vs ClickHouse 4.11, and the winner flips if concurrency matters 30% less. ADR [0004](project/adrs/0004-serve-the-partner-dashboard-from-a-real-time-olap-store.md) therefore stays **Proposed** until a load test measures concurrency. That is the right response to a close score: measure the criterion you disagree about.

## Interview angle
"Do we need streaming?" Turn "real time" into a number and a reason. Show the cost step from on-demand to 24×7. Pick the cheapest pattern that meets the number. For user-facing analytics at high QPS, name a real-time OLAP store and explain rollups and sketches. Mention Flink only when per-event latency or very large state demands it.

---

**Next:** [07 · Build vs Buy, Managed vs Self-hosted, Polyglot Persistence](07-build-vs-buy-polyglot-persistence.md)

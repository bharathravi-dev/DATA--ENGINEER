# 03: Design: A Batch Pipeline for 1 Billion Events per Day

> "Design a pipeline that processes 1B app events a day into tables analysts can query by 06:00." The classic batch design question. The scale sounds big; the real test is partitioning, idempotent reruns, late data and small files.

**Lab:** [project/labs/lab_02_batch_billion_events.py](project/labs/lab_02_batch_billion_events.py) (scaled 1,000×: 3M events over 3 days, DuckDB + Parquet) · output [results/labs/lab_02_batch_billion_events.txt](project/results/labs/lab_02_batch_billion_events.txt)

---

## 1. Clarify
- Events: app opens, searches, cart, checkout; JSON from mobile apps via an HTTP collector. ~1 KB each.
- Consumers: analysts (daily active users, funnels), product dashboards, ML features. Next-morning freshness (by 06:00 IST).
- Correctness: exact daily counts; late events (phones offline) must land in the right day.
- Retention: raw 2 years, aggregates forever. PII: user ids and device ids.

## 2. Estimate
From lesson 02: ~12k events/s average, ~35k peak, 1 TB/day raw, ~125 GB/day compressed, ~90 TB for 2 years; ~500 files/day at 256 MB; ~20 cores for one hour of JSON parsing (benchmark it).

## 3. Design
```
apps -> collector (HTTP, autoscaled) -> Kafka or Kinesis (buffer, 7 days) -> sink connector / Auto Loader
     -> bronze: raw JSON/Avro files by ingest_date/hour (append-only, 2-year lifecycle)
     -> daily Spark job (Workflows/Airflow, 01:00-03:00): parse, validate, dedupe on event_id, enrich
     -> silver.events  (Delta, partitioned by event_date, clustered by event_type/user_id)
     -> gold: daily_active_users, funnel_daily, sessions (dbt or Spark), reconcile counts
     -> Databricks SQL / Snowflake / BigQuery for analysts
```
Why a buffer (Kafka/Kinesis) even for batch? It absorbs spikes, decouples app releases from the lake, and lets you replay. Alternatives: the collector writes straight to object storage (simpler, Firehose-style), fine at this scale if you accept buffering in the collector.

## 4. Deep dives
**Partitioning: event date vs ingest date.** Analysts filter by when things happened (`event_date`). Processing tracks what arrived (`ingest_date`). The daily job reads one ingest day and rewrites every **event-date partition it touches**. In the lab, events from 03-01 that arrived on 03-02 (11,843 of them) are in the 03-01 partition.

**Idempotent reruns.** Each touched partition is recomputed from all landed data and swapped in whole (Delta `replaceWhere` / dynamic partition overwrite, Iceberg overwrite-partitions). Rerunning a day gives identical results. The lab also shows a subtle trap: if the rerun of 03-02 recomputed partitions from data ingested *up to 03-02 only*, it would silently drop late events that arrived on 03-03 and 03-04. Recompute up to the high-water mark.

**Deduplication.** Client retries send the same `event_id` twice (1% in the lab). Dedup with `row_number() OVER (PARTITION BY event_id ORDER BY ingest_time)` within the partition; across partitions, dedup keys must include the event date or you need a lookback window.

**Small files.** The landing zone gets thousands of small files (collectors flush every few seconds). Compact in the daily job (write ~256 MB–1 GB files), run `OPTIMIZE` / auto-compaction, and cluster on common filters. The lab's 154 small files vs 3 compacted ones: 13 ms vs 4 ms per query, and the gap grows with file count.

**Schema evolution.** Events are versioned (`schema_version` field, or Avro with a registry). Bronze accepts anything parseable; silver has an explicit schema; new optional fields are added with schema evolution, breaking changes need a new event version and a contract with the app team (Ch 25).

**Late data policy.** Accept events up to N days late (e.g. 7); older ones go to a `late_events` table and a monthly restatement. Publish the policy to consumers so they know when "yesterday" is final.

## 5. Failure handling, cost, security, monitoring
- **Failures:** job retries with backoff; partition-level atomic swaps mean a failed run leaves the old data intact; quarantine unparseable events with the reason (Ch 20).
- **Cost:** job clusters or serverless, spot workers for the daily batch, storage lifecycle (bronze → cool tier after 30 days). Compute dominates.
- **Security:** pseudonymise `user_id`/`device_id` in silver for analysts; raw access restricted; encryption at rest; private network paths.
- **Monitoring:** row counts vs collector counts (reconciliation), freshness of each gold table vs the 06:00 SLO, late-event rate, duplicate rate, file counts.

## 6. Follow-ups
- *"Now they want hourly freshness."* Run the same job hourly on `ingest_hour`; or switch silver to Structured Streaming with `availableNow` triggers (same code, incremental).
- *"10×?"* 10 TB/day raw: more workers, partition by `event_date` + clustering, maybe hourly partitions for bronze; Kafka partitions ×10. The design holds.
- *"A bad app release sends nulls for 6 hours."* Quality gate holds the partition (Ch 20 circuit breaker), fix, rerun the affected partitions from bronze.

## Check yourself
1. Why partition silver by event date but process by ingest date?
2. Explain the high-water-mark trap in a rerun.
3. Two ways to deal with small files at 1B events/day.
4. What do you monitor to know the 06:00 SLO is at risk at 03:00?

---

**Next:** [04: Design: Real-Time Clickstream Analytics](04-realtime-clickstream-analytics.md)

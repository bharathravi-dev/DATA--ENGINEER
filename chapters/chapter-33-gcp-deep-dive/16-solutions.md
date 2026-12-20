# 16: Solutions

Run `python solutions/solutions.py` from `project/` with the emulators up. Each answer is computed one way and checked another way. Full output: [project/results/solutions_output.txt](project/results/solutions_output.txt).
```
Summary: 6 of 6 exercises check out
```

## 1. AOV per platform 🟢
```sql
WITH t AS (SELECT o.order_id, o.platform, SUM(i.qty * i.price) AS total
           FROM orders AS o, UNNEST(o.items) AS i WHERE o.status = 'delivered'
           GROUP BY o.order_id, o.platform)
SELECT platform, COUNT(*) AS orders, ROUND(SUM(total) / COUNT(*), 2) AS aov
FROM t GROUP BY platform
```
```
platform  orders    aov
 android     527 758.56
     ios     284 713.06
     web     150 782.37
```
Roll up to one row per order **before** averaging. `AVG(i.qty * i.price)` straight after UNNEST would give the average *item line*, not the average order. Checked against Python.

## 2. Orders by number of items 🟢
```sql
SELECT ARRAY_LENGTH(items) AS n_items, COUNT(*) AS orders FROM orders GROUP BY 1 ORDER BY 1
```
```
 n_items  orders
       1     284
       2     238
       3     271
       4     235
```
No UNNEST needed: array functions work on the nested column directly, which is cheaper.

## 3. Bytes billed by hand 🟡
```
no filter: 48,000,000 bytes (3,000,000 rows x 2 INT64/FLOAT64 x 8 bytes)
last 30 days: 5,917,680 bytes (246,570 rows x 3 columns x 8 bytes)  -> 8.1x less
```
Fixed-width types are 8 bytes, so bytes = rows × columns × 8. The filtered query reads a third column (`order_date`) but only 30 of 365 partitions. On-demand, 48 MB costs nothing in practice; at 10,000× the size it's 480 GB ≈ $2.73 vs $0.34 with the filter.

## 4. Top SKU per IST day with Beam 🟡
```python
(parsed.good
   | beam.FlatMap(lambda o: [((o["order_date"], i["sku"]), i["qty"]) for i in o["items"]])
   | beam.CombinePerKey(sum)                                  # units per (day, sku)
   | beam.Map(lambda kv: (kv[0][0], (kv[1], kv[0][1])))        # re-key by day
   | beam.CombinePerKey(max))                                  # (units, sku) max per day
```
```
2026-12-01  chicken biryani    130
2026-12-02  margherita pizza   114
2026-12-03  filter coffee      145
```
Two CombinePerKey steps, no GroupByKey: combiners pre-aggregate on each worker before the shuffle, which is why Beam (and Spark) prefer them. Checked against Python.

## 5. A new subscription starts empty 🟡
```
early subscription: ['after-0', 'after-1', 'before-0', 'before-1', 'before-2']
late subscription:  ['after-0', 'after-1']
```
A subscription only gets messages published after it exists. To replay: turn on topic message retention (up to 31 days) or retain acked messages on the subscription (up to 7 days), then `gcloud pubsub subscriptions seek SUB --time=...` or seek to a snapshot taken before a risky deploy. Create subscriptions *before* the producer goes live.

## 6. Allowed lateness 10 minutes 🟡
```
Pune 19:00-19:10 panes: 3 ON_TIME, 4 LATE, 5 LATE
```
The 19:05 order arrived when the watermark was 19:16, which is inside 19:10 + 10 minutes, so a second LATE pane brings the count to the true 5. The cost is state: the runner keeps every window's state 5 minutes longer, which matters with millions of keys. Choose lateness from data (how late do events really arrive? measure the 99th percentile), not by guessing.

## 7. Bigtable keys 🟡
| Query | Key | Read |
|---|---|---|
| Orders of a restaurant in the last hour | `restaurant#<id>#<reverse_ts>#<order_id>` | Prefix `restaurant#17#`, stop when the timestamp is older than an hour (or a row range from `MAX-now` to `MAX-(now-3600)`) |
| A customer's last 20 orders | `customer#<id>#<reverse_ts>#<order_id>` | Prefix `customer#42#`, `limit=20` |
Two access patterns, two tables (or two row types in one table): Bigtable has no secondary indexes, so you denormalise and write twice. Restaurant ids are few (hundreds) and busy; if one restaurant is very hot, add a small salt (`restaurant#17#<ts % 4>#...`) and read the 4 buckets in parallel. Order ids at the end make keys unique when two orders share a second.

## 8. 5 TB/day clickstream in BigQuery 🔴
| Decision | Choice | Why |
|---|---|---|
| Raw table | `events_raw`, partitioned by `DATE(event_ts)` (day), clustered by `event_name, user_id`; `require_partition_filter`; partition expiration 90 days | Nearly every query filters a date range and an event type; old raw is rarely read |
| Nesting | One row per event with `device STRUCT`, `params ARRAY<STRUCT<key, value>>` | No joins; analysts unnest only what they need |
| Curated | `sessions_daily`, `funnel_daily`, `user_day` aggregates, partitioned by day | 95% of questions hit these small tables, not raw |
| Storage | 90 days × 5 TB ≈ 450 TB logical ≈ $9,600/month at about $0.023/GiB; physical billing with ~5× compression ≈ $3,400 | Check compression ratio, then pick logical or physical billing per dataset |
| Query cost | Assume 40 analysts × 50 queries/day × 20 GB after pruning = 39 TiB/day; 22 working days ≈ 860 TiB/month ≈ $5,400 on-demand | Above the ~700 TiB break-even from lab 04 |
| Pricing choice | Enterprise edition with a baseline (e.g. 100 slots) plus autoscaling, a separate reservation for ETL; quotas per user | Predictable bill; ETL doesn't slow analysts |
| Guardrails | `maximum_bytes_billed` in BI tools, BI Engine for dashboards, materialized views for top queries | Most cost comes from a few repeated queries |
State the assumptions (queries per analyst, GB per query); the interviewer cares more about the method than the exact number.

## 9. Which engine 🟡
| Case | Choice | Why |
|---|---|---|
| (a) nightly SQL rollup | BigQuery SQL via Dataform/dbt, scheduled by Composer | Data is already in BigQuery; no cluster or pipeline code |
| (b) real-time fraud scores, 10-minute windows | Dataflow (streaming, event time, state, late data), writing scores to Bigtable and BigQuery | Windows + low latency + exactly-once state |
| (c) 3,000-line PySpark job from Hadoop | Serverless for Apache Spark (or ephemeral Dataproc) reading GCS | Run the existing code with minimal change; rewrite later only if it pays |

## 10. Exactly-once results from Pub/Sub to BigQuery 🔴
| Option | How | Trade-off |
|---|---|---|
| Land raw, dedupe in SQL | BigQuery subscription (at-least-once) into `raw`; `QUALIFY` on `event_id` + MERGE into curated (the mini project) | Simplest and replayable; raw holds duplicates; curated is minutes behind |
| Dataflow with exactly-once | Dataflow streaming in exactly-once mode, dedupe on a message id attribute, Storage Write API committed streams | Seconds fresh, no duplicates in the table; costs more, more to operate |
| Storage Write API with offsets from your own consumer | Committed stream; retried appends at the same offset are ignored | Exactly-once writes, but your consumer must track offsets correctly |
All three still need an **event id from the producer**, because the publisher itself can send duplicates on retry.

## 11. Governance design for FoodRun 🔴
- **Projects:** `foodrun-ingest-prod` (Datastream, Pub/Sub, Dataflow), `foodrun-data-prod` (BigQuery `raw`, `core`, `mart`), `foodrun-analytics` (where analysts run and pay for queries), plus the same for dev. Billing export and budgets on each.
- **Groups → roles:** data-engineers: `dataEditor` on raw/core/mart in dev, `dataViewer` in prod (changes go through CI); analysts: `dataViewer` on `mart`, `jobUser` in `foodrun-analytics`; finance: `dataViewer` on `mart.finance_*`; support: an authorized view `support.order_lookup` with masked fields.
- **Rows:** row access policy on `mart.orders` by city for city managers.
- **Columns:** a taxonomy `PII` with tags `phone`, `email`, `address`; dynamic masking (last four) for most roles, Fine-Grained Reader for support leads.
- **Service accounts:** one per pipeline, no keys, Workload Identity Federation for CI.
- **Perimeter:** VPC Service Controls around ingest and data projects; organization policies for India locations, no public buckets, uniform bucket access.
- **Catalog:** Dataplex catalog with owners and glossary on gold tables, quality scans with alerts, lineage on.

## 12. On a real account 🔴
Expect the console's bytes processed for `SELECT city, SUM(total) ... WHERE order_date >= ...` to match lab 04's rule (8 bytes per number, 2 + length per string). Small differences come from the 10 MB minimum per table and from cluster pruning not being in the estimate. Run `99_cleanup.sh` (or delete the project) and check the billing report the next day.

---

**Next:** [17: Interview Questions](17-interview-questions.md)

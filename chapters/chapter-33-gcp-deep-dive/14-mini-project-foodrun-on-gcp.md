# 14: Mini Project: FoodRun Order Events on GCP

> Build the event pipeline the GCP way, on local emulators: the app publishes order events to Pub/Sub, a consumer lands them in Cloud Storage (bad ones to a dead-letter topic), a load job brings them into BigQuery, and BigQuery SQL dedupes, MERGEs and builds a mart. Then break it the way production breaks it.

**Code:** [project/mini_project/foodrun_on_gcp.py](project/mini_project/foodrun_on_gcp.py) · **Output:** [results/mini_project.txt](project/results/mini_project.txt)

---

## 1. The flow
```
app ──► Pub/Sub "order-events" ──► consumer ──bad──► Pub/Sub "order-events-dlq"
                                      │ good
                                      ▼
            gs://foodrun-lake/order_events/dt=YYYY-MM-DD/batch-NNNN.jsonl
                                      │ load job
                                      ▼
  raw.order_events ──QUALIFY (event_id) + latest per order + MERGE──► core.orders ──► mart.daily_city
```
| Step | GCP service | Here |
|---|---|---|
| Events | Pub/Sub | Emulator |
| Landing | Cloud Storage (in production often a Cloud Storage subscription, no consumer code) | gcp-storage-emulator |
| Load | BigQuery load job or BigLake table | DuckDB table |
| Transform | BigQuery SQL (Dataform/dbt in production) | BigQuery SQL through sqlglot |
| Quality | Dataplex quality scan / dbt tests | Python reconciliation |

## 2. What goes wrong on purpose
| Day | Problem | Handled by |
|---|---|---|
| 1 | 2% duplicate publishes (publisher retries) | `QUALIFY ROW_NUMBER() OVER (PARTITION BY event_id ...) = 1` |
| 1 | 2 poison messages (broken JSON, missing fields) | Validation → dead-letter topic; ack so they don't block |
| 2 | Refunds of 5 day-1 orders (late changes) | MERGE updates day-1 rows when the event is newer |
| 2 | The consumer crashes after writing a file but before acking | Pub/Sub redelivers 100 messages; the file is written again; dedupe on event_id |

## 3. Results
```
== Day 1 (2026-12-01)
   published 340 messages (332 events, 6 duplicates, 2 poison)
   consumer: 338 events written in 4 files, 2 to DLQ
   check day 1: mart has 166 orders, ₹118,868.00 delivered revenue; matches what the app sent: True
   rebuild without new data changes nothing: True

== Day 2 (2026-12-02)
   consumer crashed once after writing a file: 100 messages redelivered, 399 events written in 4 files
   load job: 737 raw rows (106 duplicate event_ids, removed by QUALIFY on event_id)
   check days 1-2: mart has 313 orders, ₹225,838.00 delivered revenue; matches what the app sent: True
   late refunds applied to day-1 rows by MERGE: 5 of 5
   DLQ holds 2 messages: ['{"event_id": "x1", "order_id": ', '{"hello": "no order here"}']

all checks pass: True
```
The lesson in one line: at-least-once delivery plus an **event id** plus **idempotent writes** (dedupe + MERGE) gives exactly-once *results*, which is what the business needs.

## 4. The production version
| Here | On GCP |
|---|---|
| Python consumer → GCS | Cloud Storage subscription (batches by time/size), or a BigQuery subscription straight into `raw` |
| Load all files every run | Load only new files (track by name), or a BigLake table + incremental MERGE on `event_ts` |
| Full MERGE | MERGE with a partition filter on the target (`t.order_date >= DATE_SUB(...)`) |
| Python checks | Dataform assertions / Dataplex quality scans; Composer fails the DAG and alerts |
| `make_data` app | Datastream from the orders database |
See [gcp_real/pubsub_to_bigquery.sh](project/gcp_real/pubsub_to_bigquery.sh) and [gcp_real/bigquery.sql](project/gcp_real/bigquery.sql).

## 5. Acceptance checklist
- [ ] `python mini_project/foodrun_on_gcp.py` ends with `all checks pass: True`
- [ ] You can explain where each of the 106 duplicate event_ids came from (6 + 100)
- [ ] You changed `max_messages` to 50 and the results stayed the same
- [ ] You added a third day with a cancellation of a day-2 order, and the check still passes
- [ ] You can draw the production version and name each service

## 6. Resume bullet
"Built an event pipeline on GCP patterns (Pub/Sub → Cloud Storage → BigQuery) with dead-letter handling, event-id deduplication and MERGE-based late-change handling; verified exactly-once results under duplicate publishes and consumer crashes with automated reconciliation."

---

**Next:** [15: Exercises](15-exercises.md)

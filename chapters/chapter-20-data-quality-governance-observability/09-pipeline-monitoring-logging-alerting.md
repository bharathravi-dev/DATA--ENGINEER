# 09: Pipeline Monitoring, Logging and Alerting

> When a pipeline breaks at 03:00, what you logged and measured decides whether the fix takes ten minutes or a day. This lesson covers structured logs, run metadata, metrics in the Prometheus model, and alerting that wakes people only when it should.

## What you'll learn
- Logs, metrics and traces for data pipelines
- Structured (JSON) logging with run context; what never to log
- A run table; Prometheus-style metrics; dashboards
- Alert design: severity, routing, deduplication, runbooks

**Lab:** [project/labs/lab_08_observability.py](project/labs/lab_08_observability.py) sections 1–3 and 8 · output [results/labs/lab_08_observability.txt](project/results/labs/lab_08_observability.txt) · code [project/monitors.py](project/monitors.py)

---

## 1. Two kinds of observability
- **Pipeline observability:** did the job run, succeed, on time, how long, how many retries, how much did it cost? (Airflow UI, Databricks job runs, Spark UI, CloudWatch/Azure Monitor.)
- **Data observability:** is the *output* right? Fresh, complete, valid, distributed as usual? (Lessons 01–04 and 10; tools such as Monte Carlo, Bigeye, Soda Cloud, Databricks Lakehouse Monitoring, Elementary for dbt.)
A job can succeed and still write wrong data (2026-03-06 in this chapter). You need both.

The three signal types:
| Signal | For | Data examples |
|---|---|---|
| **Logs** | what happened, in detail | "loaded 1,174 rows into silver.orders for 2026-03-04" |
| **Metrics** | numbers over time, cheap to store and alert on | rows processed, duration, lag, last success timestamp |
| **Traces** | one request/run across services | a run through ingestion → Spark → warehouse; OpenTelemetry; OpenLineage run events are the data-world cousin |

## 2. Structured logs
```
{"ts": "2026-12-15T10:02:35", "level": "INFO", "logger": "foodrun.orders_daily", "msg": "loaded",
 "pipeline": "orders_daily", "run_id": "9946d5c7", "order_date": "2026-03-04",
 "rows_in": 1327, "rows_valid": 1174, "rows_quarantined": 153, "duration_s": 41.2}
{"ts": ..., "level": "WARNING", "msg": "quarantine rate high", ..., "quarantine_rate": 0.115, "threshold": 0.02}
```
Rules:
- **One JSON object per line** with consistent field names, so CloudWatch Logs Insights, Azure Log Analytics (KQL), Loki, Splunk or Datadog can filter and aggregate (`| filter run_id = "9946d5c7"`).
- **Always include context:** pipeline, run id, logical date/partition, task, environment, version (the image tag from Ch 19).
- **Log events and counts, not data.** Never PII, secrets, full rows or connection strings. A logged email is a GDPR copy you now have to erase.
- **Levels mean something:** ERROR = needs action, WARNING = degraded but handled, INFO = milestones, DEBUG off in prod.
- In Spark, driver logs go to the cluster's log delivery (Databricks cluster log delivery, EMR S3 logs); executors log separately. Keep business events on the driver.

## 3. The run table
Every run writes one row: pipeline, run id, logical date, start, end, status, rows in/out/quarantined, retries, version, cost estimate. Lab:
```
order_date           landed_at  rows             finished_at
2026-03-06 2026-03-07 02:32:00   490 2026-03-07 02:32:24.900
2026-03-07 2026-03-08 09:40:00  1435 2026-03-08 09:40:34.350
```
It answers questions logs can't easily: "how has runtime grown this quarter?", "which partitions were loaded by version 1.4.2 (the buggy one)?", "rows in vs out per day". Airflow's metadata DB, Databricks system tables (`system.lakeflow.job_run_timeline`) and dbt's `run_results.json` / Elementary give you a version of it; your own table adds business counts. ⚠️ VERIFY system table names for your platform version.

## 4. Metrics
The Prometheus model: named time series with labels, three main types:
```
foodrun_rows_processed_total{outcome="valid",pipeline="orders_daily"} 1174.0           # counter: only goes up
foodrun_table_last_success_timestamp_seconds{table="silver.orders"} 1.77296283435e+09  # gauge: any value
foodrun_run_duration_seconds_count / _sum / _bucket{pipeline="orders_daily"}           # histogram
```
- Batch jobs are short-lived, so they **push** to a Pushgateway or to the cloud's metrics API (CloudWatch `PutMetricData`, Azure Monitor custom metrics), or the metrics are derived from the run table. Long-running streaming jobs expose `/metrics` for scraping.
- Key metrics: last success timestamp per table (freshness), rows in/out/rejected, duration, consumer lag for streams (Ch 13–14), cost per run, error counts.
- **Label cardinality:** labels like `table` or `pipeline` are fine; `order_id` or `customer_id` as a label will melt your metrics system.
- Alert expression for a stale table: `time() - foodrun_table_last_success_timestamp_seconds > 8*3600`.
- Dashboards (Grafana, Azure Workbooks, CloudWatch dashboards, Databricks SQL dashboards): one overview per domain (freshness of key tables, failed runs, quarantine rates, cost), one detail board per pipeline.

## 5. Alerting
```
critical freshness        silver.orders      -> page on-call (PagerDuty/Opsgenie)
high     volume           raw.orders         -> team channel + ticket
warning  orphan_customers silver.orders      -> team channel
info     row_count        mart_city_revenue  -> dashboard only
5 raw alerts, 4 after dedup.
```
- **Alert on symptoms users feel** (stale or wrong published data, SLO burn: lesson 10), not on every internal hiccup. A task retry that succeeded is not a page.
- **Severity decides routing.** Page only when someone must act now; everything else goes to a channel or a ticket.
- **Deduplicate and group:** one incident per problem, not one per retry or per table downstream of the same failure. Lineage helps group (all marts stale because silver failed = one alert).
- **Every alert has an owner and a runbook link:** what it means, how to check, how to fix, who to escalate to.
- **Review alert noise monthly:** if an alert fired and nobody acted, change it or delete it. Alert fatigue is how real incidents get missed.
- Use the tools you have: Airflow `on_failure_callback` and SLA callbacks, Databricks job notifications, CloudWatch alarms / Azure Monitor alerts → SNS / Action Groups → PagerDuty, Opsgenie, Slack, Teams.

## 6. Incidents
When something breaks: acknowledge, communicate (status note to consumers: "revenue dashboard for 6 March delayed"), mitigate (hold publication, roll back, rerun), fix, then a **blameless postmortem** with timeline, root cause, and action items (a new check, a new alert, a process change). Ch 23 practises this with scenarios.

## 7. Interview answer
> "I separate pipeline health from data health and monitor both. Jobs write structured JSON logs with run id, partition and version, never PII; each run writes a row with counts and timings to a run table; and key metrics like last-success timestamps, rows rejected and duration go to the metrics system. Alerts are on user-facing symptoms such as stale or failed-quality tables, routed by severity so only SLO-threatening problems page, deduplicated using lineage, and each has an owner and a runbook. We review noisy alerts regularly so pages stay meaningful."

---

**Next:** [10: Freshness, Volume Anomalies, SLAs and SLOs for Data](10-freshness-volume-anomalies-slas-slos.md)

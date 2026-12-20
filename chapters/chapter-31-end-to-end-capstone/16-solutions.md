# 16: Solutions

Run from `project/`, with the stack up:
```bash
python solutions/solutions.py                       # exercises 1, 2, 4, 5, 9 (each checked a second way)
python solutions/wap.py --day 2026-12-08            # exercise 3, happy path
python solutions/wap.py --day 2026-12-08 --break    # exercise 3, a check forced to fail
```
Full outputs: [solutions_output.txt](project/results/solutions_output.txt), [wap_publish.txt](project/results/wap_publish.txt), [wap_blocked.txt](project/results/wap_blocked.txt).

The outputs below were taken after the 7-day demo, the three drills (which add Dec 8) and the Airflow run for Dec 9. Exercises 1 and 2 are fixed to Dec 1–7; exercises 4 and 5 use all data, so after only `./run_demo.sh 7` your numbers are smaller, but every check still says OK.
```
Summary: 5 of 5 exercises check out
```

---

## 1. Revenue by city at order time vs current city 🟢
`fct_orders.customer_city_at_order` comes from the point-in-time join to the SCD2 dimension (lesson 07). The "current city" view joins `dim_customer` on `is_current`.
```sql
SELECT c.city, round(sum(f.net_revenue), 2) AS revenue_current_city
FROM marts.fct_orders f JOIN marts.dim_customer c ON c.customer_id = f.customer_id AND c.is_current
WHERE order_date BETWEEN '2026-12-01' AND '2026-12-07' GROUP BY 1;
```
```
     city  revenue_city_at_order  revenue_current_city
Bengaluru              154587.64             145474.27
  Chennai              169496.53             173287.35
Hyderabad              164636.64             161479.28
     Pune              155475.55             163955.46
orders whose customer has since moved city: 48
```
**Check:** pandas repeats the point-in-time lookup by hand on the silver snapshots (`valid_from <= placed_at < valid_to`) and gets the same "at order time" column. Every order matched exactly one customer version.

**Why it matters:** the "at order time" column never changes. The "current city" column changes every time a customer moves (39 orders before the Dec 9 run, 48 after it). Finance reports must use the first; "where do our customers live now" uses the second. Say which one a dashboard shows.

## 2. Late refunds per order day 🟢
```sql
SELECT order_date, count(*) AS refunded_later FROM staging.stg_orders
WHERE status = 'refunded' AND CAST(timezone('Asia/Kolkata', updated_at) AS DATE) > order_date
  AND order_date BETWEEN '2026-12-01' AND '2026-12-07'
GROUP BY 1 ORDER BY 1;
```
```
order_date  refunded_later
2026-12-01               4
2026-12-02               3
2026-12-03               4
2026-12-04               4
2026-12-05               4
2026-12-06               4
2026-12-07               5
```
**Check:** the same query in Postgres (the source) gives the same table.

**Why it matters:** a day's revenue keeps changing after the day ends. That is why silver MERGEs by `order_id` and dbt rebuilds the facts, instead of appending each day once. It is also why a "yesterday's revenue" number in a 9 AM email can differ from the same number next week.

## 3. Write-audit-publish 🔴
[solutions/wap.py](project/solutions/wap.py):

| Step | Code | Why |
|---|---|---|
| Write | `shutil.copyfile(live, staging)`, then `dbt build` with `FOODRUN_WAREHOUSE=staging` | Readers never see half-built tables |
| Audit | `quality.run_checks(day, ..., staging_connection)` | The same 5 gates as production |
| Publish | `os.replace(staging, live)` | One atomic rename: readers see the old file or the new one, never a mix |
| Fail | delete the staging copy, exit 1 | Live warehouse untouched |

Happy path:
```
live warehouse before: 1289 orders, ₹736,539.27
write: dbt build into the private copy ok
audit: PASS  reconcile orders with Postgres
audit: PASS  freshness
audit: PASS  volume vs trailing mean
audit: PASS  event quarantine rate
audit: PASS  dbt build
published atomically; live warehouse now: 1289 orders
```
With `--break` (it pretends Postgres has one more order):
```
audit: FAIL  reconcile orders with Postgres
not published: 1 check(s) failed; live warehouse unchanged: True
```
**In the cloud:** Snowflake zero-copy `CLONE` then `ALTER TABLE ... SWAP WITH`; BigQuery build in a staging dataset then switch views; Iceberg branches (Nessie, or `WAP` branch properties); Delta shallow clones; dbt "blue/green" schemas with a view or schema rename. The pattern is always the same: build aside, test aside, switch pointers.

## 4. Conversion by platform from raw events 🟡
```sql
WITH s AS (SELECT platform, session_id, max(event_name = 'order_placed')::int AS ordered
           FROM marts.fct_events GROUP BY ALL)
SELECT platform, count(*) AS sessions, sum(ordered) AS ordered,
       round(sum(ordered) / count(*), 4) AS conversion
FROM s GROUP BY 1 ORDER BY 1;
```
```
platform  sessions  ordered  conversion
 android      4726    767.0      0.1623
     ios      2566    428.0      0.1668
     web      1294    236.0      0.1824
```
**Check:** sessions and orders per platform equal `sum(sessions)` and `sum(ordered)` from `agg_funnel_daily`.

**Gotcha:** this only matches because a session has one platform. An early version of the producer picked the platform per event, so one session counted under two platforms and the totals disagreed. Always ask "what is the grain?" before you add things up.

## 5. Low-rated restaurants 🟡
```sql
SELECT r.restaurant_id, r.restaurant_name, r.cuisine, count(*) AS ratings, round(avg(f.stars), 2) AS avg_stars
FROM marts.fct_orders f JOIN marts.dim_restaurant r USING (restaurant_id)
WHERE f.stars IS NOT NULL GROUP BY ALL
HAVING count(*) >= 10 AND avg(f.stars) < 3.8 ORDER BY avg_stars;
```
```
 restaurant_id restaurant_name      cuisine  ratings  avg_stars
             1   Restaurant 01 North Indian       15       3.40
            21   Restaurant 21 North Indian       17       3.59
             5   Restaurant 05      Biryani       27       3.63
            37   Restaurant 37 South Indian       10       3.70
            19   Restaurant 19        Pizza       26       3.73
            29   Restaurant 29        Pizza       16       3.75
             2   Restaurant 02 South Indian       18       3.78
```
**Check:** pandas on the silver ratings snapshot finds the same 7 restaurants. `stars = 0` rows are in `ratings_quarantine`, so they don't drag averages down. The `>= 10` filter matters: a restaurant with 2 ratings of 1 star is noise, not a signal.

## 6. Schema-change drill 🟡
`ALTER TABLE orders ADD COLUMN tip NUMERIC(10,2) DEFAULT 0;` then run a day.

| Layer | What happens | Why |
|---|---|---|
| Debezium | Picks up the new column on the next change; the message schema now has `tip` | pgoutput sends the relation's columns with each change |
| Bronze | Nothing breaks: the Kafka value is stored as a raw string | Bronze keeps raw bytes, not columns |
| Silver | Nothing breaks, `tip` is **ignored** | `parse_cdc` uses an explicit schema; unknown JSON fields are dropped |
| dbt | Nothing breaks, no `tip` anywhere | Staging selects named columns |

To carry it through, on purpose: add `tip` to the silver schema and `typed_orders` (with `decimal.handling.mode=string`, cast it), add the column to the Delta table (`ALTER TABLE ... ADD COLUMNS` or `mergeSchema`), add it to `stg_orders` and `fct_orders`, add a test (`tip >= 0`), then backfill: replay silver from bronze (drill 1). Old rows get 0 from the default; ask the business whether that's right or should be NULL.

**The principle:** additive changes should never break a pipeline, and new fields should never appear in marts by accident. A dropped or renamed column is different: put a data contract on the source and fail loudly.

## 7. Two missing dbt tests 🟡
Many answers work. Two good ones:

| Test | Catches |
|---|---|
| `fct_orders`: `net_revenue <= amount` and `net_revenue = 0` when status isn't `delivered` | A bug that counts cancelled or refunded orders as revenue |
| `fct_orders.order_date` not after the run day, and `placed_at` not before `2026-12-01` | Time-zone bugs (UTC vs IST) that move late-night orders to the wrong day, and bad timestamps from the source |

Others: `relationships` from `fct_events.order_id` to `fct_orders` (clicks that reference orders we never received); `accepted_values` on `platform`; a freshness test on the sources (`dbt source freshness`); a row-count test that `dim_customer` has at least as many current rows as Postgres has customers.

## 8. Continuous bronze and silver at 1-minute freshness 🔴
| Area | Change |
|---|---|
| Code | `trigger(processingTime="1 minute")` instead of `availableNow`; one long-running app (or Databricks job / EMR step) per stream; same `foreachBatch` MERGE logic |
| Small files | Many tiny Delta files: schedule `OPTIMIZE` (or auto-compaction) and `VACUUM` |
| Orchestration | Airflow no longer runs bronze/silver; it only checks they're alive (connector status, last batch time) and runs the batch parts (dbt, checks, dashboard) on a schedule |
| Quality gate | Becomes **continuous**: freshness in minutes, lag alerts, per-batch quarantine rate. Reconciliation runs on closed windows (e.g. the previous hour) because open windows are always incomplete |
| Serving | Gold either stays batch (hourly dbt) or moves to a streaming engine / materialized views (Ch 35 Flink, Snowflake dynamic tables) |
| Cost | A cluster that never stops: roughly 24× the compute of a 1-hour daily job. Worth it only when someone acts on minute-fresh data (live ops, fraud), not for a daily revenue report |

## 9. Kafka consumer lag from the checkpoint 🟡
Spark doesn't commit offsets to Kafka. It keeps them in the checkpoint: `lake/_checkpoints/bronze_kafka_raw/offsets/<batch>`, whose last line is `{"topic": {"partition": next_offset}}`. Lag = topic end offset − checkpoint offset.
```python
_, high = consumer.get_watermark_offsets(TopicPartition(topic, p))
lag = high - committed[topic][str(p)]
```
After a run:
```
                     topic  checkpoint   end  lag
                app.events       20636 20636    0
  foodrun.public.customers         650   650    0
     foodrun.public.orders        3202  3202    0
foodrun.public.restaurants          40    40    0
```
Before the Dec 9 run (app wrote, pipeline not yet run) the same script showed `app.events` lag 2,030 and `orders` lag 580, which is exactly what a monitoring job should alert on when it doesn't drop to 0.

## 10. One-page cloud design 🔴
A good answer for AWS (lesson 13 has the mapping for all three clouds):

| Part | Choice | Why |
|---|---|---|
| Source + CDC | RDS Postgres (logical replication on) → MSK Connect running Debezium | Same connector config as local |
| Events | MSK Serverless (or Kinesis if the team has no Kafka skills) | Pay per use at small scale |
| Bronze/silver | EMR Serverless Spark jobs with Delta (or Iceberg) on S3 | No cluster to manage; same code |
| Warehouse | Athena + dbt-athena on the S3 tables (small) or Redshift Serverless / Snowflake (bigger, many BI users) | Start cheap |
| API ingest | Lambda on a schedule, token in Secrets Manager | Tiny job |
| Orchestration | MWAA (managed Airflow) with the same DAG, or Step Functions if only a few steps | Reuse the DAG |
| Dashboard | QuickSight, or the same static HTML on S3 + CloudFront behind SSO | |
| Network/security | Private subnets, VPC endpoints for S3, IAM roles per job, KMS encryption, no public DB | |
| IaC | Terraform modules per layer, one state per environment, CI plan on PR / apply on merge | |
| Cost (≈200 orders/day) | MSK Serverless and MWAA dominate (roughly $300–500/month together); EMR Serverless and Athena are a few dollars a day | Check current pricing pages before quoting |
| Drop at small scale | Kafka (read CDC with Debezium Server → Kinesis, or plain incremental queries on `updated_at`), MWAA (EventBridge + Step Functions) | Both are the expensive always-on parts |

The design doc should end with risks (replication slot growth if CDC stops, cost of always-on services) and what would make you change the choice (event volume, latency needs, team skills).

---

**Next:** [17: Interview Questions](17-interview-questions.md)

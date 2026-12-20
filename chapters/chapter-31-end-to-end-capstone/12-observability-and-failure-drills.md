# 12: Observability and Failure Drills

> A platform you haven't broken on purpose is a platform you don't understand. Three drills, each with the exact output, and the runbook that tells on-call what to do.

**Code:** [project/ops/drills.py](project/ops/drills.py), [project/pipeline/alerts.py](project/pipeline/alerts.py), [project/docs/runbook.md](project/docs/runbook.md).

---

## 1. What the platform tells you
| Signal | Where | Answers |
|---|---|---|
| Run log | `lake/_runs/<run_id>.jsonl`: task, status, seconds, row counts, error | What ran, how long, how much data |
| Data checks | `ops.dq_results`, dashboard panel | Are today's numbers right? |
| Alerts | Slack webhook (`SLACK_WEBHOOK_URL`) or `results/alerts.jsonl` | What failed and the exact rerun command |
| Connector status | `GET /connectors/foodrun-postgres/status` | Is CDC flowing? |
| Kafka consumer lag | Offsets in the bronze checkpoint vs topic end | Are we falling behind? |
| Replication slot lag | `pg_replication_slots` | Is Postgres holding WAL for us? |

An alert looks like:
```json
{"severity": "error", "title": "FoodRun pipeline failed at quality for 2026-12-08",
 "details": {"run_id": "20261208-a0be14", "task": "quality",
             "error": "2 blocking data check(s) failed: reconcile orders with Postgres; freshness",
             "rerun": "python -m pipeline.run --day 2026-12-08 --task quality"}}
```

## 2. Drill 1: replay everything
`python ops/drills.py replay` deletes the silver orders checkpoint and reprocesses all 2,291 order changes in bronze.
```
1) warehouse now: 1127 orders, ₹647,496.71
3) warehouse after replay: 1127 orders, ₹647,496.71
   identical: True  (MERGE on order_id + 'only if newer LSN' makes replays harmless)
```
**Lesson:** you can fix a silver bug and rebuild from bronze without fear.

## 3. Drill 2: CDC outage
`python ops/drills.py cdc-outage 2026-12-08`
```
1) pause the Debezium connector           connector state: PAUSED
2) the app keeps writing                   {'day': '2026-12-08', 'orders': 162, ...}
3) run the pipeline
   FAIL  reconcile orders with Postgres   source 162 orders / ₹92,342.91; warehouse 0 / ₹0.00
   FAIL  freshness                        newest order 2026-12-07 17:27 UTC, 31.0 h old
   ALERT [error] FoodRun pipeline failed at quality for 2026-12-08
4) resume the connector                    connector state: RUNNING
5) rerun the same day
   bronze_kafka ok  new_rows=336
   PASS  reconcile orders with Postgres   source 162 orders / ₹92,342.91; warehouse 162 / ₹92,342.91
```
**Lessons:** the replication slot kept the WAL, so nothing was lost; the gate stopped a "zero orders" day from reaching the dashboard; recovery was one rerun.

## 4. Drill 3: API outage
`python ops/drills.py api-outage`
```
bronze_api FAILED (attempt 1) ... (attempt 3): Failed to establish a new connection
ALERT [error] FoodRun pipeline failed at bronze_api for 2026-12-08
→ restart the API, rerun from bronze_api
bronze_api ok  fetched=9, asked_since=2026-12-08T19:19:58+00:00   ← from the old watermark: no gap
```

## 5. Drills you should add (exercises)
| Drill | Expectation |
|---|---|
| Kafka broker restart mid-run | Bronze rerun resumes from the checkpoint, no duplicates |
| A schema change: `ALTER TABLE orders ADD COLUMN tip NUMERIC` | Pipeline keeps working; new field visible in bronze; add it to silver deliberately |
| A bad app release: 20% events without `user_id` | Quarantine rate check fails and alerts |
| Delete a day's bronze files | Restore with Delta time travel (`RESTORE TABLE ... TO VERSION AS OF`) |

## 6. The runbook
[docs/runbook.md](project/docs/runbook.md) maps each alert to its likely cause, first checks and fix, plus how to backfill and whom to escalate to. Write the runbook *while* you build; on-call at 3 AM shouldn't be reading code.

## Check yourself
1. Why did the reconcile check fail but not dbt tests during the CDC outage?
2. What would happen to Postgres if the connector stayed paused for a week?
3. Which signal tells you the pipeline is getting slower over weeks?

---

**Next:** [13: Taking It to the Cloud](13-taking-it-to-the-cloud.md)

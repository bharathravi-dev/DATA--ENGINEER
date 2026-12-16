# Runbook: FoodRun Orders Platform

Alerts arrive in Slack (or `results/alerts.jsonl` locally) with the failed task and the exact rerun command.

| Alert / symptom | Likely cause | First checks | Fix |
|---|---|---|---|
| `quality` failed: reconcile, warehouse has fewer orders | CDC stopped (connector paused/failed, Kafka down) | `curl localhost:8083/connectors/foodrun-postgres/status` | Restart/resume connector; rerun the day: `python -m pipeline.run --day D` |
| `quality` failed: freshness | Upstream late, or the DAG didn't run | Airflow run history; newest `placed_at` | Rerun; if source is late, tell stakeholders, keep the banner |
| `bronze_api` failed after retries | Partner API down or token expired | `curl -H "Authorization: Bearer …" $RATINGS_API_URL/health` | Rerun when up; the watermark means no gap. Rotate token in the secret store |
| `dbt_build` failed | Model/test change, or bad data hitting a test | `warehouse/target/run_results.json` | Fix forward; never disable the test to get green |
| Quarantine rate warning | Broken app release sending bad events | `silver/events_quarantine` grouped by `reason` | Tell the app team; quarantined rows can be replayed after a fix |
| Postgres disk growing | Replication slot not advancing | `SELECT slot_name, active, pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) FROM pg_replication_slots;` | Fix Debezium; as a last resort drop and re-snapshot |
| Numbers wrong after a code fix | Need to reprocess history | — | Replay: delete the silver checkpoint for that table and rerun silver (MERGE makes it safe); or backfill days with Airflow |

**Backfill a range:** `airflow dags backfill foodrun_platform -s 2026-12-01 -e 2026-12-07` (or loop `python -m pipeline.run --day …`). Days run in order (`max_active_runs=1`).

**Escalation:** data-platform on-call → owner of the failing source (app team, partner team). Post status in the data channel when the dashboard will be late.

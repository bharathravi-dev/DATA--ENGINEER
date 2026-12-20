# 14: Presenting the Capstone (Resume, Story, Demo)

> A project only helps you if you can explain it in 30 seconds, 2 minutes and 30 minutes, with numbers, trade-offs and what went wrong.

---

## 1. Resume bullets (pick 2–3, edit the numbers to your run)
- Built an end-to-end orders platform: **log-based CDC (Debezium) from Postgres and app clickstream through Kafka into a Delta Lake medallion**, modeled with **dbt** into a star schema with **SCD2** customer history; orchestrated with **Airflow**.
- Made every stage **idempotent and replay-safe** (LSN-guarded MERGE, checkpointed streaming, watermark-based API ingestion); proved it with a replay of **2,291 CDC events** that reproduced the warehouse **to the paisa**.
- Added a **blocking data-quality gate** (source reconciliation, freshness, volume, quarantine rate, 26 dbt tests) that caught a simulated CDC outage before it reached the dashboard; recovery was a single rerun with **zero data loss**.
- Set up **CI** (ruff, 10 Spark unit tests, dbt parse, DAG import) and a GitHub Actions e2e job that starts the stack and verifies every Postgres order lands in the warehouse.

## 2. The 2-minute story (STAR-shaped)
1. **Situation:** "Ops needed a daily view of orders, revenue, ratings and app conversion by city, matching the orders DB exactly, by 06:30."
2. **Design:** "CDC with Debezium for correctness, Kafka for both CDC and clickstream, Spark Structured Streaming into Delta bronze and silver, dbt marts, Airflow."
3. **Hard parts:** "Out-of-order and replayed changes: I guard every MERGE on the WAL position. City at order time: SCD2 in silver and a point-in-time join. Late refunds: a look-back on incremental models."
4. **Trust:** "A gate reconciles with Postgres before publishing. In a drill I paused CDC: the gate blocked the day and alerted; after resuming, one rerun caught up with no loss."
5. **Result + next:** "Runs in about two minutes a day locally; next I'd add write-audit-publish and move it to [cloud] with [services]."

## 3. Deep-dive questions to prepare
| They ask | Your answer should mention |
|---|---|
| Why Debezium and not `updated_at` queries? | Deletes, intermediate states, no app load, LSN ordering; slot risk |
| How is it exactly-once? | Checkpoints + Delta batch commit in bronze; idempotent MERGE in silver; it's "effectively once" end to end |
| What if two updates for one order arrive in one batch? | Latest per key by LSN before MERGE |
| How do you handle late data? | Refunds via CDC update the old order; `fct_events` look-back; marts rebuilt |
| What breaks at 100× scale? | Daily full rebuilds of marts → incremental; Parquet copy → direct Delta/Iceberg reads; partitions and clustering; continuous streaming |
| What would you do differently? | Write-audit-publish; schema registry with Avro; data contracts with the app team; per-change SCD2 |
| How do you know it's correct? | Reconciliation, dbt tests, e2e test comparing every order, replay drill |

## 4. A 5-minute demo script
1. `./infra/up.sh` (stack up) → show topics and connector status.
2. `./run_demo.sh 2` → watch tasks and checks scroll by.
3. Open the dashboard: KPIs, then the **Data checks** panel.
4. `python ops/drills.py cdc-outage 2026-12-08` → the gate fails, alert appears, rerun passes.
5. Open `docs/architecture.md` and one ADR: show you made decisions, not just wrote code.

## 5. Publishing it on GitHub
- Top-level README: the problem, the diagram, "run it in 3 commands", a screenshot of the dashboard, results with numbers, what you'd do next.
- Keep `results/` committed so reviewers see real outputs without running anything.
- Don't commit `lake/`, `warehouse/*.duckdb`, `connect/plugins/` (see `.gitignore`).
- Link the ADRs and the runbook: they're what senior reviewers look for.

## Check yourself
1. Say your 30-second version out loud. Does it contain a number and a trade-off?
2. Which drill would you demo to an interviewer for a senior role, and why?
3. What is the weakest part of this design, in your own words?

---

**Next:** [15: Exercises (Extend the Platform)](15-exercises.md)

# 08: Data Quality Gates

> dbt tests check that tables are well-formed. The quality gate checks that the *pipeline* did its job: the numbers match the source, they're fresh, today's volume is plausible, bad-record rates are low, and dbt passed. If a blocking check fails, nothing is published and someone is told.

**Code:** [project/pipeline/quality.py](project/pipeline/quality.py). Tests: [project/tests/test_quality_and_api.py](project/tests/test_quality_and_api.py).

---

## 1. The five checks
```
PASS  reconcile orders with Postgres   2026-12-07: source 177 orders / ₹107,240.47; warehouse 177 / ₹107,240.47
PASS  freshness                        newest order 2026-12-07 17:27 UTC, 7.0 h old (limit 26 h)
PASS  volume vs trailing mean          177 orders vs trailing mean 158 (+12%, limit ±50%)
PASS  event quarantine rate            177 quarantined of 16120 (1.10%, limit 3%)
PASS  dbt build                        26 nodes, 0 failed
```
| Check | Severity | Independent of the pipeline? |
|---|---|---|
| Reconcile with Postgres (count + delivered revenue for day D) | error | Yes: queries the source directly |
| Freshness (newest order vs run time, 26 h) | error | Yes: wall clock |
| Volume vs trailing 7-day mean (±50%) | **warn** | Partly: compares with its own history |
| Event quarantine rate (≤ 3%) | error | Yes: counts what silver rejected |
| dbt build results | error | Reads `target/run_results.json` |

Volume is a **warning** because real days vary (festivals, rain, outages) and a false block at 06:00 is expensive. Make a check blocking only if a failure always means wrong data.

## 2. Where results go
- `ops.dq_results` in the warehouse (one row per check per business day, replaced on rerun) → the dashboard's **Data checks** panel.
- `results/dq_<day>.json` for the run.
- Any blocking failure raises, the task fails, and the runner (or Airflow's `on_failure_callback`) sends an alert with the exact rerun command.

## 3. The gate catching a real outage
From the CDC-outage drill (lesson 12): Debezium paused, the app wrote a day, the pipeline ran:
```
FAIL  reconcile orders with Postgres   2026-12-08: source 162 orders / ₹92,342.91; warehouse 0 / ₹0.00
FAIL  freshness                        newest order 2026-12-07 17:27 UTC, 31.0 h old (limit 26 h)
quality FAILED: 2 blocking data check(s) failed: reconcile orders with Postgres; freshness
ALERT [error] FoodRun pipeline failed at quality for 2026-12-08
```
Every task before it succeeded. Without the gate, the dashboard would have shown a day with zero orders.

## 4. Write-audit-publish (the next step)
Today dbt rebuilds the marts *then* the gate runs, so a failing day is already in the marts (the dashboard isn't rebuilt, but someone querying marts directly would see it). The stronger pattern:
```
write  → build into marts_staging (or a Delta/Iceberg branch, or a zero-copy clone)
audit  → run the gate against staging
publish→ swap staging into marts in one step (schema swap, ALTER TABLE ... SWAP, branch fast-forward)
```
That's exercise 3.

## 5. Tools that do this at scale
| Need | Tool |
|---|---|
| Table expectations | dbt tests, Great Expectations, Soda, Databricks DLT/Lakeflow expectations |
| Reconciliation | Custom (as here), Datafold data diff |
| Anomaly detection on volume/freshness | Monte Carlo, Bigeye, Elementary (dbt), Lakehouse Monitoring |
| Contracts at the source | dbt model contracts, schema registry compatibility rules (Ch 20) |

## Check yourself
1. Why must reconciliation query Postgres rather than silver?
2. Why is the volume check a warning?
3. In write-audit-publish, what does "publish" do and why must it be atomic?

---

**Next:** [09: Orchestration with Airflow](09-orchestration-airflow.md)

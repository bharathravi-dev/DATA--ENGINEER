# Chapter 23, Part 2: More Production Scenarios

> Added after the [course gap report](../../../COURSE_GAP_REPORT.md). The main chapter covers the 12 classic scenarios with Spark and Delta; these 18 add the incidents senior interviews now ask about, from Kafka lag to a PII leak to communicating a missed SLA. Same five-step answer: **clarify, contain, diagnose, fix, prevent**. Twelve have labs (DuckDB, pandas, delta-rs; no Spark needed); the rest are process scenarios with templates.

| File | Scenario | Lab |
|---|---|---|
| [01-kafka-consumer-lag.md](01-kafka-consumer-lag.md) ⭐⭐ | Consumer lag keeps growing; hot partitions | more_01 |
| [02-airflow-scheduler-stuck.md](02-airflow-scheduler-stuck.md) ⭐⭐ | Nothing runs: scheduler, pools, executor, metadata DB | checklist |
| [03-warehouse-cost-spike.md](03-warehouse-cost-spike.md) ⭐⭐ | The warehouse bill jumped; find it in query history | more_03 |
| [04-source-target-reconciliation.md](04-source-target-reconciliation.md) ⭐⭐ | Source and target don't match: three-level reconciliation | more_04 |
| [05-dst-timezone-bug.md](05-dst-timezone-bug.md) ⭐⭐ | 25-hour day: daylight saving and time zones | more_05 |
| [06-pii-leak.md](06-pii-leak.md) ⭐⭐⭐ | PII exposed: contain, escalate, remediate, prevent | process |
| [07-backfill-collides-with-daily-run.md](07-backfill-collides-with-daily-run.md) ⭐⭐ | Two writers on one partition | more_07 |
| [08-api-rate-limits.md](08-api-rate-limits.md) ⭐⭐ | 429s from a source API; pacing and resumable cursors | more_08 |
| [09-permission-and-credential-failures.md](09-permission-and-credential-failures.md) ⭐ | AccessDenied at midnight: expiry, rotation, policy changes | checklist |
| [10-communicating-an-sla-breach.md](10-communicating-an-sla-breach.md) ⭐⭐ | Telling stakeholders a dashboard will be late | templates |
| [11-silent-upstream-schema-change.md](11-silent-upstream-schema-change.md) ⭐⭐ | Green jobs, wrong revenue: renamed column | more_11 |
| [12-job-succeeded-but-wrote-zero-rows.md](12-job-succeeded-but-wrote-zero-rows.md) ⭐ | Volume anomaly checks | more_12 |
| [13-out-of-order-cdc-updates.md](13-out-of-order-cdc-updates.md) ⭐⭐ | Stale CDC events overwrote newer ones | more_13 |
| [14-roll-back-a-bad-deploy.md](14-roll-back-a-bad-deploy.md) ⭐⭐ | Restore data after a bad release | more_14 |
| [15-stale-dashboard-freshness.md](15-stale-dashboard-freshness.md) ⭐ | Dashboard shows old data: walk the chain | checklist |
| [16-late-arriving-dimension.md](16-late-arriving-dimension.md) ⭐⭐ | Facts dropped by a join to a late dimension | more_16 |
| [17-pressure-to-change-a-number.md](17-pressure-to-change-a-number.md) ⭐⭐ | "Just make the number match" | behavioural |
| [18-postmortems-and-on-call.md](18-postmortems-and-on-call.md) ⭐⭐ | On-call practice and blameless postmortems | templates |

## Run the labs
```bash
cd ../project
pip install -r requirements-more.txt
./run_more_labs.sh          # about 20 seconds; outputs in results/more/
```

## Rapid fire
| Question | Answer |
|---|---|
| Max useful consumers in a group? | The number of partitions |
| Catch-up time? | Backlog ÷ (consume rate − produce rate) |
| Three reconciliation levels? | Totals → per partition/day → per row (hashes) |
| Store event time as? | UTC / with offset; convert at the edge |
| First action in a PII leak? | Contain: revoke access, stop the pipeline |
| Two writers on one partition: what protects you? | Optimistic concurrency (Delta/Iceberg), one writer per partition |
| Upsert guard for CDC? | `WHEN MATCHED AND s.lsn > t.lsn` |
| Volume check statistic robust to outliers? | Median and MAD |
| Late dimension handling? | Unknown member + reprocess |
| First message of an SLA breach contains? | Impact, cause (brief), ETA, workaround, next update time |

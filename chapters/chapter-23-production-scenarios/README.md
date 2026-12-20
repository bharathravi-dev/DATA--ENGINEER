# Chapter 23: Production Scenario Questions ⭐

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-23-production-scenario-questions-) (Part F: Interview Preparation).
> Previous: [Chapter 22: Data Engineering System Design](../chapter-22-system-design/README.md) · Next: [Chapter 24: DSA Basics & Behavioral Rounds](../chapter-24-dsa-behavioral/README.md)
>
> **Before you start:** Finish Ch 22; the scenarios draw on Ch 7, 11, 14, 16, 19 and 20. Needs Python, PySpark + Delta and Java 17 or 21.

## Why this chapter matters
- **"What would you do if...?" questions separate people who have run pipelines from people who have read about them.** Every scenario here happens in real jobs, usually at 3 a.m.
- **The answers share one shape:** clarify, contain, diagnose, fix, prevent. Learn the shape once and every new scenario becomes manageable.
- **You can rehearse with real evidence.** Each scenario is reproduced on your laptop with Spark and Delta Lake, so your answers come with numbers, not adjectives.

## How this chapter is organised
Lesson 01 gives the answer structure and a debugging method. Lessons 02–13 take the roadmap's 12 scenarios one by one; each has a lab that breaks something on purpose and fixes it (Spark 4 + Delta Lake 4 for reruns, schema changes, late data, backfills, skew, OOM, duplicates and small files; DuckDB for cost, load strategies and dashboard debugging). Labs are numbered by scenario. The mini project is the "wrong dashboard numbers" incident end to end. Labs ran on 2026-12-15; outputs in [project/results/](project/results/).

| File | Scenario | Lab | Time |
|---|---|---|---|
| [01-how-to-answer-scenario-questions.md](01-how-to-answer-scenario-questions.md) ⭐⭐ | The five-step answer and a debugging method | | 30 min |
| [02-rerun-without-duplicates.md](02-rerun-without-duplicates.md) ⭐⭐ | A pipeline failed halfway: rerun without duplicates | lab 01 | 45 min |
| [03-schema-evolution.md](03-schema-evolution.md) ⭐⭐ | A column was added, removed or renamed | lab 02 | 45 min |
| [04-late-data.md](04-late-data.md) ⭐⭐ | Data arrived 2 days late | lab 03 | 45 min |
| [05-backfill-one-year.md](05-backfill-one-year.md) ⭐ | Backfilling one year of history | lab 04 | 45 min |
| [06-slow-job.md](06-slow-job.md) ⭐⭐ | 20 minutes → 2 hours: skew and small files | lab 05 | 1 hr |
| [07-executor-oom.md](07-executor-oom.md) ⭐⭐ | Executor and driver OOM | lab 06 | 45 min |
| [08-duplicates-in-target.md](08-duplicates-in-target.md) ⭐⭐ | Duplicate records: three causes | lab 07 | 45 min |
| [09-small-files.md](09-small-files.md) ⭐ | The small-file problem | lab 08 | 45 min |
| [10-reduce-cloud-cost.md](10-reduce-cloud-cost.md) ⭐ | Reducing cloud cost by 30% | lab 09 | 45 min |
| [11-full-vs-incremental.md](11-full-vs-incremental.md) ⭐ | Full vs incremental vs CDC | lab 10 | 30 min |
| [12-dev-to-prod-deployment.md](12-dev-to-prod-deployment.md) ⭐ | Dev → prod deployment | Ch 19 labs | 30 min |
| [13-mini-project-wrong-dashboard-numbers.md](13-mini-project-wrong-dashboard-numbers.md) ⭐⭐ | **Mini project:** wrong numbers on a dashboard, end to end | lab 12 | 1.5 hrs |
| [14-exercises.md](14-exercises.md) | 22 exercises | | |
| [15-solutions.md](15-solutions.md) | Solutions (5 checked by a script) | | |
| [16-interview-questions.md](16-interview-questions.md) | The 12 scenarios as 60-second answers + follow-ups | | |
| [17-practice-plan-and-checklist.md](17-practice-plan-and-checklist.md) | 6-day plan and roadmap checklist | | |

### Part 2: more scenarios (added after the gap report)
18 more incidents, 12 with fast labs (no Spark): [more-scenarios/README.md](more-scenarios/README.md).

| File | Scenario | Lab |
|---|---|---|
| [more-scenarios/01-kafka-consumer-lag.md](more-scenarios/01-kafka-consumer-lag.md) | Kafka consumer lag keeps growing | more_01 |
| [more-scenarios/02-airflow-scheduler-stuck.md](more-scenarios/02-airflow-scheduler-stuck.md) | Airflow scheduler looks stuck | checklist |
| [more-scenarios/03-warehouse-cost-spike.md](more-scenarios/03-warehouse-cost-spike.md) | Warehouse bill jumped | more_03 |
| [more-scenarios/04-source-target-reconciliation.md](more-scenarios/04-source-target-reconciliation.md) | Source vs target reconciliation | more_04 |
| [more-scenarios/05-dst-timezone-bug.md](more-scenarios/05-dst-timezone-bug.md) | Daylight-saving / time-zone bug | more_05 |
| [more-scenarios/06-pii-leak.md](more-scenarios/06-pii-leak.md) | PII leak incident | process |
| [more-scenarios/07-backfill-collides-with-daily-run.md](more-scenarios/07-backfill-collides-with-daily-run.md) | Backfill collides with the daily run | more_07 |
| [more-scenarios/08-api-rate-limits.md](more-scenarios/08-api-rate-limits.md) | Source API rate limits | more_08 |
| [more-scenarios/09-permission-and-credential-failures.md](more-scenarios/09-permission-and-credential-failures.md) | Permission and credential failures | checklist |
| [more-scenarios/10-communicating-an-sla-breach.md](more-scenarios/10-communicating-an-sla-breach.md) | Communicating an SLA breach | templates |
| [more-scenarios/11-silent-upstream-schema-change.md](more-scenarios/11-silent-upstream-schema-change.md) | Silent upstream schema change | more_11 |
| [more-scenarios/12-job-succeeded-but-wrote-zero-rows.md](more-scenarios/12-job-succeeded-but-wrote-zero-rows.md) | Job succeeded but wrote zero rows | more_12 |
| [more-scenarios/13-out-of-order-cdc-updates.md](more-scenarios/13-out-of-order-cdc-updates.md) | Out-of-order CDC updates | more_13 |
| [more-scenarios/14-roll-back-a-bad-deploy.md](more-scenarios/14-roll-back-a-bad-deploy.md) | Roll back a bad deploy | more_14 |
| [more-scenarios/15-stale-dashboard-freshness.md](more-scenarios/15-stale-dashboard-freshness.md) | Stale dashboard / freshness | checklist |
| [more-scenarios/16-late-arriving-dimension.md](more-scenarios/16-late-arriving-dimension.md) | Late-arriving dimension | more_16 |
| [more-scenarios/17-pressure-to-change-a-number.md](more-scenarios/17-pressure-to-change-a-number.md) | Pressure to change a number | behavioural |
| [more-scenarios/18-postmortems-and-on-call.md](more-scenarios/18-postmortems-and-on-call.md) | Postmortems and on-call | templates |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` (needs Java 17+ for Spark; the first run downloads the Delta jars).
2. `./run_labs.sh` runs all labs (about 12 minutes; Spark labs take 1–2 minutes each), or `./run_labs.sh 05` for one.
3. `./run_local.sh` runs the fast tests and the checked solutions (seconds); `./run_local.sh --all` adds the Spark smoke test.
4. Part 2: `pip install -r requirements-more.txt && ./run_more_labs.sh` runs the 12 more-scenario labs (about 20 seconds, no Spark).
No cloud account needed.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 7: Delta history, time travel, OPTIMIZE, VACUUM | Ch 24: turn these into STAR stories for behavioral rounds |
| Ch 11: Spark UI, skew, spill, AQE | Ch 26: reliability (idempotency, replay, DR) and FinOps as NFRs |
| Ch 14: watermarks, CDC; Ch 16: backfills in Airflow | Ch 27: run tables, alerts and runbooks as platform features |
| Ch 19: CI/CD and environments; Ch 20: monitors, reconciliation | Ch 28: incident communication with stakeholders |
| Ch 22: the same problems as design deep dives | |

## Key references
| Resource | Why |
|---|---|
| [Delta Lake: table batch reads and writes (replaceWhere, txnAppId)](https://docs.delta.io/latest/delta-batch.html) | Idempotent writes |
| [Delta Lake: schema enforcement and evolution](https://docs.delta.io/latest/delta-update.html) ⚠️ VERIFY URL | mergeSchema, column mapping |
| [Spark: Web UI](https://spark.apache.org/docs/latest/web-ui.html) and [performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html) | Stages, tasks, AQE |
| [Delta Lake: OPTIMIZE and VACUUM](https://docs.delta.io/latest/optimizations-oss.html) | Small files |
| [Google SRE book: postmortem culture](https://sre.google/sre-book/postmortem-culture/) | Incident notes |
| [FinOps Foundation framework](https://www.finops.org/framework/) | Cost practice |

# Chapter 20: Data Quality, Governance & Observability ➕

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-20-data-quality-governance--observability) (Phase 3, not in the course ➕; it comes up in senior-level conversations).
> Previous: [Chapter 19: DevOps for Data](../chapter-19-devops-for-data/README.md) · Next: [Chapter 21: AI for Data Engineers](../chapter-21-ai-for-data-engineers/README.md)
>
> **Before you start:** Finish Ch 19 and Ch 17 (dbt tests). Needs Python (Great Expectations, Soda, delta-rs).

## Why this chapter matters
- **Wrong data is worse than late data.** A dashboard that's quietly 10% off does more damage than one that says "delayed". Senior engineers are judged on how rarely that happens.
- **Privacy law is an engineering requirement.** GDPR and India's DPDP Act mean you must know where personal data is, protect it, and erase it on request, across every copy.
- **"How do you know your pipeline works?"** is a standard senior interview question. This chapter is the answer: rules, quarantine, reconciliation, monitors, lineage, SLOs.

## How this chapter is organised
FoodRun's sample data has real problems injected on purpose (missing cities, a negative-amount deploy, a duplicated load, orphan customers, an upstream outage, a late file), so every tool has something to find. Everything runs locally: Great Expectations and Soda Core on pandas/DuckDB, a warn/drop/fail engine with quarantine, sqlglot lineage and OpenLineage events, PII techniques with real cryptography, Delta Lake erasure with delta-rs, and monitors with Prometheus metrics. Platform features (Unity Catalog masks, DLT expectations, Purview, Lake Formation, KMS) are shown as ⚠️ NOT RUN snippets. Labs ran on 2026-12-15; outputs in [project/results/](project/results/).

| File | What you'll learn | Lab | Time |
|---|---|---|---|
| [01-data-quality-dimensions.md](01-data-quality-dimensions.md) ⭐⭐ | Completeness, accuracy/validity, consistency, timeliness, uniqueness; reconciliation | lab 01 | 45 min |
| [02-great-expectations.md](02-great-expectations.md) ⭐ | GX Core 1.x: suites, `mostly`, validation definitions, checkpoints, Data Docs | lab 02 | 1 hr |
| [03-soda-checks.md](03-soda-checks.md) ⭐ | SodaCL: warn/fail levels, schema, failed rows, reference, freshness; tool comparison | lab 03 | 45 min |
| [04-dbt-tests-dlt-expectations-quarantine.md](04-dbt-tests-dlt-expectations-quarantine.md) ⭐⭐ | warn/drop/fail, quarantine with reasons, circuit breaker, reprocessing, dbt tests, DLT | lab 04 | 1 hr |
| [05-catalogs-and-lineage.md](05-catalogs-and-lineage.md) ⭐⭐ | Unity Catalog, Purview, Glue/Lake Formation; classification; column lineage; OpenLineage | lab 05 | 1 hr |
| [06-pii-handling.md](06-pii-handling.md) ⭐⭐ | Masking, plain vs keyed hashing, tokenisation, envelope encryption, dynamic masking | lab 06 | 1 hr |
| [07-gdpr-dpdp-right-to-be-forgotten.md](07-gdpr-dpdp-right-to-be-forgotten.md) ⭐ | GDPR and DPDP basics, DELETE vs VACUUM, deletion vectors, crypto-shredding, erasure workflow | lab 07 | 1 hr |
| [08-encryption-at-rest-in-transit.md](08-encryption-at-rest-in-transit.md) | SSE options and CMKs per cloud, TLS on every hop, key management | | 30 min |
| [09-pipeline-monitoring-logging-alerting.md](09-pipeline-monitoring-logging-alerting.md) ⭐ | Structured logs, run tables, Prometheus metrics, alert routing, incidents | lab 08 | 45 min |
| [10-freshness-volume-anomalies-slas-slos.md](10-freshness-volume-anomalies-slas-slos.md) ⭐⭐ | Freshness, seasonal volume monitors, distribution monitors, SLI/SLO/SLA, error budgets | lab 08 | 1 hr |
| [11-mini-project-foodrun-data-reliability.md](11-mini-project-foodrun-data-reliability.md) ⭐⭐ | **Mini project:** checks, quarantine, circuit breaker, PII-safe gold, lineage, erasure, verified and idempotent | project | 2 hrs |
| [12-exercises.md](12-exercises.md) | 22 exercises | | |
| [13-solutions.md](13-solutions.md) | Solutions (5 checked by a script) | | |
| [14-interview-questions.md](14-interview-questions.md) | 25 interview questions + rapid-fire | | |
| [15-practice-plan-and-checklist.md](15-practice-plan-and-checklist.md) | 6-day plan and roadmap checklist | | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
2. `./run_labs.sh` runs the 8 labs (about 10 seconds; the first run generates the sample data into `work/`), or `./run_labs.sh 05` for one.
3. `./run_local.sh` runs the 7 tests, the solution checks and the mini project.
No Docker, cloud account or emulator needed.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 1, 4: SQL, keys, late-arriving dimensions | Ch 21: data quality and lineage for AI data; drift |
| Ch 7: Delta Lake time travel and VACUUM | Ch 22: quality, governance and monitoring in system design answers |
| Ch 14: streaming dead-letter queues, CDC deletes | Ch 23: production scenarios: bad data, late data, erasure requests |
| Ch 16: Airflow callbacks and SLAs; Ch 17: dbt tests | Ch 25: data contracts, data mesh governance |
| Ch 18: IAM, KMS, Lake Formation; Ch 19: CI checks | Ch 26: security, privacy, reliability as NFRs; Ch 27: platform guardrails |

## Key references
| Resource | Why |
|---|---|
| [Great Expectations docs (GX Core)](https://docs.greatexpectations.io/docs/core/introduction/) | Suites, data sources, checkpoints |
| [Soda Core / SodaCL reference](https://docs.soda.io/) | Check syntax |
| [dbt data tests](https://docs.getdbt.com/docs/build/data-tests) | Tests, severity, store_failures |
| [Databricks: manage data quality with pipeline expectations](https://docs.databricks.com/aws/en/dlt/expectations) ⚠️ VERIFY URL | DLT/Lakeflow expectations |
| [Unity Catalog: row filters and column masks](https://docs.databricks.com/aws/en/tables/row-and-column-filters) ⚠️ VERIFY URL | Dynamic masking |
| [OpenLineage](https://openlineage.io/docs/) | Lineage standard and integrations |
| [Delta Lake: VACUUM](https://docs.delta.io/latest/delta-utility.html#remove-files-no-longer-referenced-by-a-delta-table) | Removing old files |
| [GDPR text](https://gdpr-info.eu/) and [DPDP Act 2023 (MeitY)](https://www.meity.gov.in/) ⚠️ VERIFY URL | The laws |
| [Google SRE book: Service Level Objectives](https://sre.google/sre-book/service-level-objectives/) | SLIs, SLOs, error budgets |

# 15: Practice Plan and Checklist

## 6-day plan (about 2 hours a day)
| Day | Do | Done when |
|---|---|---|
| 1 | Install (README), `./run_labs.sh`; lessons 01–02, labs 01–02, exercises 1–4 | You can name the dimensions and write a GX suite from memory |
| 2 | Lessons 03–04, labs 03–04, exercises 5–10 | You can explain warn/drop/fail, quarantine design and dbt test severities |
| 3 | Lesson 05, lab 05, exercises 11–12 | You can explain catalogs, column lineage, tag propagation and OpenLineage |
| 4 | Lessons 06–08, labs 06–07, exercises 13–17 | You can compare PII techniques, run an erasure in Delta, explain encryption and keys |
| 5 | Lessons 09–10, lab 08, exercises 18–21 | You can design logs, metrics, alerts, monitors and SLOs for a data product |
| 6 | Lesson 11: `./run_local.sh`, one "make it yours" item, exercise 22, interview questions | You can tell the data reliability story end to end |

After this chapter: add the quarantine pattern and a volume monitor to your Project 2 or Project 3 pipeline; it's one of the strongest things to show in a senior interview.

## Roadmap checklist (Chapter 20)
### 20.1 Data quality
- [ ] Dimensions: completeness, accuracy, consistency, timeliness, uniqueness → [01](01-data-quality-dimensions.md)
- [ ] Great Expectations / Soda → [02](02-great-expectations.md), [03](03-soda-checks.md)
- [ ] dbt tests, DLT expectations → [04](04-dbt-tests-dlt-expectations-quarantine.md)
- [ ] Quarantine pattern for bad records → [04](04-dbt-tests-dlt-expectations-quarantine.md), [11](11-mini-project-foodrun-data-reliability.md)

### 20.2 Governance & security
- [ ] Unity Catalog / Purview / Glue Data Catalog → [05](05-catalogs-and-lineage.md)
- [ ] Data lineage → [05](05-catalogs-and-lineage.md)
- [ ] PII handling: masking, hashing, encryption → [06](06-pii-handling.md)
- [ ] GDPR / DPDP basics (right to be forgotten in a lakehouse) → [07](07-gdpr-dpdp-right-to-be-forgotten.md)
- [ ] Encryption at rest and in transit → [08](08-encryption-at-rest-in-transit.md)

### 20.3 Observability
- [ ] Pipeline monitoring and alerting → [09](09-pipeline-monitoring-logging-alerting.md)
- [ ] Logging best practices → [09](09-pipeline-monitoring-logging-alerting.md)
- [ ] Data freshness and volume anomaly detection → [10](10-freshness-volume-anomalies-slas-slos.md)
- [ ] SLAs / SLOs for data → [10](10-freshness-volume-anomalies-slas-slos.md)

## Self-check before moving on
- [ ] I can write warn/drop/fail rules and explain which problems each is for.
- [ ] I can design a quarantine table and a reprocessing path that can't create duplicates.
- [ ] I can explain why a plain hash isn't anonymisation and what to use instead.
- [ ] I can walk through an erasure request in Delta, including VACUUM and deletion vectors.
- [ ] I can explain why the 2026-03-06 outage passed every rule and what caught it.
- [ ] I can define an SLO and its error budget, and say what happens when it's spent.

Next: [Chapter 21: AI for Data Engineers](../chapter-21-ai-for-data-engineers/README.md)

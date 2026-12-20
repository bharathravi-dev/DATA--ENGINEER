# 14: Interview Questions

> 25 questions with model answers, then rapid-fire. Say the answer out loud, then compare.

## Data quality
**1. What are the dimensions of data quality?**
Completeness, accuracy, consistency, timeliness and uniqueness, often with validity as its own dimension. I measure each separately: null rates and control totals, range and set checks plus reconciliation for accuracy, cross-table and cross-column rules, freshness against an SLA, and key uniqueness.

**2. How do you implement data quality checks in a pipeline?**
Rules at ingestion (schema, required fields, ranges, duplicates) with warn/drop/fail actions; bad rows go to a quarantine table with reasons; a circuit breaker before publishing gold; reconciliation between layers; and monitors on published tables for freshness, volume and distributions. Tools: dbt tests, Great Expectations, Soda, DLT expectations.

**3. Great Expectations vs Soda vs dbt tests?**
GX: Python, rich expectation library and Data Docs, good for Python/Spark pipelines. Soda: YAML checks compiled to SQL in the warehouse, readable for SQL teams, warn/fail levels. dbt tests: built into dbt models, block downstream models on failure. I'd use dbt tests on dbt models and one of the others for ingestion and non-dbt data, avoiding duplicate checks.

**4. What is the quarantine pattern?**
Instead of failing a whole batch or silently dropping rows, invalid rows are written to a separate table with all failure reasons, batch id and timestamps. Valid rows continue. Quarantine has an owner, a rate alert, access controls (it contains PII), and a reprocessing path after upstream fixes.

**5. When should a quality check fail the pipeline rather than quarantine rows?**
When the batch as a whole is untrustworthy: schema broken, key column missing, file empty or truncated, quarantine rate far above normal. Row-level problems at normal rates should quarantine, otherwise you block 99% good data for 1% bad.

**6. A dashboard showed wrong numbers yesterday. How do you prevent it next time?**
Find the root cause through lineage, then add the missing control at the earliest point: a rule on the input, a reconciliation between layers, a distribution monitor, and a circuit breaker so a failing day isn't published. Communicate the incident and write a blameless postmortem with action items.

**7. How do you detect missing data when every row looks valid?**
Reconcile counts and sums with source control totals, and monitor volume against history with seasonality (same weekday). In my lab an upstream outage produced a valid file with 60% fewer rows that passed every row rule; only the volume monitor caught it.

**8. What are DLT expectations?**
Declarative constraints on Databricks DLT/Lakeflow tables with three behaviours: `expect` (record and keep), `expect_or_drop` (remove violating rows), `expect_or_fail` (stop the update). Metrics go to the pipeline event log. Quarantine is a second table with the inverse condition.

## Governance and security
**9. What does a data catalog do?**
Holds technical and business metadata, owners, classifications, lineage, usage and quality status, so people can find and trust data. Platform catalogs like Unity Catalog, Lake Formation and Purview also enforce access through grants and tag-based policies.

**10. Why does column-level lineage matter?**
Impact analysis before changes (who consumes this column), root cause when numbers are wrong, and compliance: PII tags propagate along lineage, so PII that reached a downstream mart is found automatically. OpenLineage standardises lineage events from Airflow, Spark and dbt.

**11. How do you handle PII in a data platform?**
Classify on ingest, minimise, protect early: keyed hashes for join keys, tokenisation or field encryption where the value is needed back, masking and row filters by role through tag-based policies, synthetic data outside prod, no PII in logs, audit of unmasked access.

**12. Is hashing PII enough?**
No. Plain hashes of emails or phone numbers are reversed with dictionaries or brute force; in my lab 500 of 500 leaked emails were matched. Use HMAC with a secret key, and remember hashed data is still pseudonymous personal data under GDPR and DPDP.

**13. How do you implement the right to be forgotten in Delta Lake?**
Discover every copy via catalog and lineage, add the subject to a suppression list, batch DELETE or anonymising UPDATE across tables (including quarantine), REORG PURGE if deletion vectors are on, VACUUM after retention so old files are removed, crypto-shred copies you can't rewrite like backups and Kafka, verify, and record evidence.

**14. What is crypto-shredding?**
Encrypting each person's data with their own key; deleting the key makes every copy unreadable, including backups and immutable logs. Costs are key management and decryption on read, and you need a separate keyed hash to join on the field.

**15. What does encryption at rest protect against?**
Physical theft and storage-layer exposure, not someone with valid credentials, because the service decrypts transparently for authorised callers. That's why least privilege, field-level protection and audit matter more; customer-managed keys add an independent control and decrypt audit trail.

**16. How do you secure data in transit?**
TLS 1.2+ on every hop with certificate verification: HTTPS-only storage access enforced by policy, JDBC with verify-full, Kafka with SASL_SSL or mTLS, Spark RPC and shuffle encryption, private endpoints to keep traffic off the internet.

**17. GDPR vs DPDP for a data engineer?**
Both require purpose limitation, minimisation, security, breach notification and rights including erasure. GDPR has six lawful bases and applies to EU residents' data anywhere; DPDP is consent-centred with listed legitimate uses and applies to digital personal data processed in India or offered services to people in India. Engineering work is the same: know where personal data is, keep it only as long as needed, protect it, and erase it across copies on request.

## Observability
**18. What do you monitor in a data pipeline?**
Pipeline health (runs, failures, duration, retries, cost, streaming lag) and data health (freshness, volume, schema, distributions, quality-check results) on published tables. Both feed dashboards and SLO-based alerts.

**19. How do you design alerts that people don't ignore?**
Alert on user-facing symptoms, route by severity (page only for urgent, SLO-threatening issues), deduplicate and group by lineage, attach an owner and runbook, and review noise regularly, deleting alerts nobody acts on.

**20. What should and shouldn't go into pipeline logs?**
Structured JSON with run id, partition, task, version, counts and timings, and errors with context. Never PII, secrets, full rows or connection strings.

**21. How do you detect volume anomalies?**
Compare each day with a seasonal baseline, such as the median of the last four same weekdays, with a ratio threshold; robust to one bad week and to weekly patterns. Naive z-scores over mixed weekdays are noisy. Exclude known events and let owners annotate expected changes.

**22. SLA vs SLO vs SLI?**
SLI is the measured indicator (% of days fresh by 06:00), SLO the internal target for it (95% over 30 days), SLA the external promise with consequences, set looser than the SLO. The error budget is the allowed shortfall, and when it's spent reliability work takes priority.

**23. Give an example of a data SLO.**
"95% of days in a rolling 30 days, gold city revenue is published by 07:00 and has passed reconciliation with raw." Measured from the run table and verification results, shown to consumers.

**24. What is data observability, and how is it different from data quality testing?**
Testing checks known expectations you wrote; observability continuously monitors freshness, volume, schema, distributions and lineage to catch unknown problems, often with learned baselines. You need both: tests for what you know must hold, monitors for what you didn't think of.

**25. Design a data quality framework for a new lakehouse.**
Contracts and schema checks at ingestion; warn/drop/fail rules with quarantine in bronze-to-silver; dbt tests or Soda on silver and gold with a circuit breaker; reconciliation between layers; monitors on published tables; results, run metadata and lineage in the catalog; SLOs per data product with owners; alert routing and runbooks; periodic review. Start with the most critical data products and expand.

## Rapid-fire
| Question | Short answer |
|---|---|
| `mostly=0.99` in GX? | Pass if ≥ 99% of rows comply |
| Soda exit code 2? | At least one check failed |
| dbt test that warns instead of failing? | `config: {severity: warn}` |
| DLT action that removes bad rows? | `expect_or_drop` |
| Why VACUUM after DELETE for GDPR? | Old files keep deleted rows for time travel |
| Deletion vectors + erasure? | `REORG TABLE ... APPLY (PURGE)` then VACUUM |
| Hash vs HMAC? | HMAC needs a secret key, so it resists dictionary attacks |
| k-anonymity k=1 means? | At least one person is unique on the quasi-identifiers |
| Open lineage standard? | OpenLineage |
| Unity Catalog column-level protection? | Column masks (and row filters for rows) |
| Prometheus metric that only increases? | Counter |
| High-cardinality label to avoid? | user/order ids |
| Budget for a 95% SLO over 30 days? | 1.5 bad days |
| Freshness measured how? | Commit/landing time or max event time vs now |

---

**Next:** [15: Practice Plan and Checklist](15-practice-plan-and-checklist.md)

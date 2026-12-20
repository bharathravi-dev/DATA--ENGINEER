# 16 · Interview Questions: Non-functional Requirements

Answer with numbers. Interviewers at architect level listen for units, percentiles and trade-offs.

## Scale and capacity
1. **Size a clickstream pipeline for 10M orders a day.** List the streams with events per order and bytes per event (measured). Raw per day → ÷ compression → × layer copies and time-travel overhead → × retention. Add Kafka replicas × retention. State the dominant stream (clicks and pings, not orders).
2. **Why measure compression instead of assuming 10×?** Our data gave 5× (snappy) and 7.3× (zstd). The storage budget error is as large as the assumption error.
3. **Average vs peak?** Systems fail at peak. Use the measured peak factor (food delivery: lunch and dinner) and percentiles.
4. **How many Kafka partitions?** The maximum of bytes ÷ per-partition throughput and peak events ÷ per-consumer throughput, both × headroom, sized for the target scale because adding partitions later remaps keys.
5. **Throughput vs latency vs freshness?** Volume per second; time per operation; age of the newest data at read time. Stakeholders' "real time" usually means freshness.
6. **How do you guarantee a 5-minute freshness target?** Write a stage budget (ingest, trigger, process, commit, cache) with margin, measure `max(event_time)` lag as the SLI, and alert on burn rate.
7. **Partitioning for 10× growth?** Partition coarsely (date) only when partitions are ≥ about 1 GB; cluster (Z-order or liquid) on filter columns; never partition by high-cardinality keys; plan compaction.
8. **Why does sorting help queries?** Min/max statistics per row group let readers skip data. Measured: 100% of row groups scanned unsorted vs 1% sorted.

## Reliability
9. **SLA vs SLO vs SLI?** SLI: the measured good ÷ total. SLO: the internal target over a window. SLA: the external promise with consequences, looser than the SLO.
10. **Good SLIs for a data product?** Freshness, completeness (row counts in the expected range), correctness (checks pass), availability.
11. **What is an error budget for?** (1 − SLO) × window is allowed unreliability. With budget left, ship. With it spent, freeze risky changes and fix reliability. It's a policy agreed in advance.
12. **Why burn-rate alerts?** They page only when budget is really being lost: a fast burn pages within minutes, a slow leak opens a ticket. Two windows confirm the burn and clear quickly.
13. **Define idempotent and give two ways to achieve it.** Running N times = running once. Partition or window overwrite; MERGE on a business key.
14. **Exactly-once into a lakehouse?** At-least-once delivery plus an idempotent sink. Commit the batch id or offsets in the same transaction as the data.
15. **Your job ran twice by mistake. What happens?** Nothing, if it's parameterised by window and overwrites or merges. If it appends, totals double (lab: 883k → 1.77M).
16. **How do you backfill a year?** Independent daily partitions, separate low-priority compute, any order, retries per day, reconciliation before and after, and no impact on today's SLO.
17. **RPO vs RTO?** RPO: how much data you can lose, in time. RTO: how long you can be down.
18. **Is cross-region replication a backup?** No. It copies bad writes too. Versions (time travel, object versioning) and backups with retention protect against corruption.
19. **What dominates RTO?** Restoring large data (30 TB at 2 TB/h is 15 h), or with replication, people: detection, decisions, validation. Rehearse.
20. **What else must exist in the DR region?** Catalog, secrets, job definitions, IAM and network, all as code; and source retention longer than replication lag plus detection time.
21. **Transient vs poison failures?** Transient: retry with exponential backoff and jitter, capped. Poison: dead-letter immediately with context. Never retry forever, because it silently blocks the partition.
22. **What makes a DLQ useful?** Accounting (processed + DLQ = input), an owner, alerts on growth, replay tooling, an idempotent sink, and retention with PII protection.

## Security
23. **Least privilege in a data platform?** Groups for people via SSO, one managed identity per workload, roles by job, access derived from classification and purpose, column masks and row filters, just-in-time elevation, and quarterly unused-grant reviews.
24. **How do you detect misuse?** Audit logs: unusual read volumes, humans using service principals, access outside working patterns. Keep the logs append-only in a separate account.
25. **Network design for a lakehouse?** No public storage (account-level block), private endpoints, no inbound internet, controlled egress, bucket policies limited to the endpoint, TLS enforced by a deny.
26. **Customer-managed keys: why and how?** Control over rotation, audit and revocation. Envelope encryption: a KEK in the KMS wraps DEKs that encrypt data, so rotation re-wraps keys, not data.
27. **What is crypto-shredding?** Per-subject keys. Deleting a key makes that subject's data unreadable everywhere, backups included. It requires a separate key store and no plaintext copies.
28. **How do you handle secrets?** Prefer managed identities and federation (no secrets). Otherwise use a secret manager at runtime, scan in CI and pre-commit, and if one leaks, rotate first.
29. **Data classification scheme?** Public, internal, confidential, restricted, plus a PII flag, applied as catalog tags at creation. Grants, masks, encryption, retention and sharing all derive from the tags.
30. **Where does PII hide?** Free-text columns, joins that re-identify, logs and DLQs, dev copies.

## Cost
31. **How do you make cost visible?** Enforced tags, showback per team, allocation rules for shared cost, unit economics, and a dashboard next to the SLOs.
32. **Showback vs chargeback?** Showback reports costs to teams. Chargeback bills them; it needs agreed allocation rules and teams that control their levers.
33. **Which unit costs?** Per pipeline run, per TB processed and stored, per query or dashboard view, and per business unit (per 1,000 orders). Rising unit cost is the signal; rising total cost may just be growth.
34. **Spot, serverless, reserved: when?** Spot for resumable batch workers with on-demand fallback. Serverless below about 45% utilisation (spiky BI, dev). Reserved or committed for the steady 24×7 base.
35. **How do you stop cost regressions?** Guardrails at creation (cluster policies, SCPs, warehouse quotas, required tags, auto-termination), forecast-based budget alerts, and approval for changes that raise unit cost.

---

**Next:** [17 · Practice Plan and Checklist](17-practice-plan-and-checklist.md)

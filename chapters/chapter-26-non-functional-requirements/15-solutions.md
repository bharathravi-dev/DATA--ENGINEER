# 15 · Solutions

Code-checked solutions (✅) run with `python solutions/solutions.py`; output from 2026-12-15 is in [results/solutions.txt](project/results/solutions.txt).

**1 ✅** 28.2 TB → 20.7 TB, which is 27% less. Clicks are the largest stream (53% of bytes), so trimming them pays more than any work on the orders table. Check what analysts actually query before dropping fields.

**2 ✅** 16 partitions, instead of 32 at 2,000 events/s. Faster consumers halve the partition count. Still plan with headroom for the growth after year 3, because adding partitions later remaps keys.

**3** The new total is 15 + 10 + 20 + 10 + 15 = 70 s, leaving 230 s of margin. Before agreeing, check three things:
- **Cost:** a 10 s trigger means three times as many micro-batches, more small files and more compaction. Show the unit-cost change (lesson 11).
- **Commit overhead:** at 10 s, the Delta commit may no longer fit in 10 s.
- **Need:** does anyone really need data under 5 minutes old?

**4**
- **Orders table:** at 100M orders/day, `date + hour` gives 233 MB per partition, which is borderline. Prefer `date` (5.6 GB per day) with clustering on restaurant and city.
- **Clicks table:** 30× larger, so `date + hour` gives about 7 GB per partition. That is fine, and it lets streaming writes and compaction work on the latest hour only.

**5 ✅** The budget is 43.2 bad minutes per 30 days. A burn rate of 15× empties it in 2 days, which means 1.5% of minutes are bad. At 99.9%, a single 45-minute incident spends the whole month's budget.

**6** 99.9% of days is about 0.37 late days per year: at most one late day every 2.7 years. That is unrealistic for a batch pipeline with upstream dependencies.
- **SLO (internal):** 99% of days, about 3.65 late days per year.
- **SLA (external):** 97%, with a late-payment process. Finance cares about payouts happening, so add a fallback: if the job is late at 06:00, pay from yesterday's provisional run and reconcile.

**7 ✅** `write_deltalake(..., mode="overwrite", predicate="day = '2026-03-05'", partition_by=["day"])`. Three runs leave 2 rows, totalling 300.

**8** Put the Kafka offsets (or a batch id) in the **same Delta commit** as the data: app transactions (lab 04 part B), or an offsets column in the same commit. On restart, read the last committed offsets from the table, not from Kafka's consumer group.
- If the job crashes after the Delta commit but before committing offsets to Kafka, the restart reads the offsets from Delta and skips the batch.
- If it crashes before the Delta commit, nothing was written and the batch is reprocessed.

**9 ✅** 6 TB ÷ ((240 − 75) / 60 h) = **2.18 TB/hour**. If storage can't restore that fast, either replicate tier 2 or relax the RTO.

**10** Replication was at most 5 minutes behind at 19:00, so the data RPO is 5 minutes. Those 5 minutes are still in Kafka (7-day retention) and can be **replayed, so nothing is permanently lost**. The 2.5 hours until someone noticed add to RTO, not RPO, and show that detection is the weak spot. Add a cross-region health check.

**11 ✅** The waits between 5 attempts are at most 0.4 + 0.8 + 1.6 + 3.2 = **6.0 s**. The cap of 10 s never applies at 5 attempts. With full jitter, the average is half of that.

**12**
- **Roles:** `support_<city>` (four roles), with a row filter on city. They see name and phone because their purpose is "customer_support", but never card or bank data. `support_lead` sees all cities with the same columns.
- **Fraud:** `fraud_analyst` has restricted clearance with the purpose "fraud_investigation". Card last-4 and device IDs are visible, and every query is logged with a case ID.
- **Logging:** all reads go to the audit log, with a quarterly unused-grant review and alerts on unusual volume (lab 07).

**13 ✅** Allow only the reader role with an `aws:SourceVpce` condition, and add a Deny on `aws:SecureTransport = false`. See `solutions.py`.

**14 ✅** Read the password from `os.environ["ORDERS_DB_PASSWORD"]` (populated from a secret manager), pass it in connection properties, and keep it out of the URL. The scan finds nothing. Better still, use managed identity authentication where the database supports it.

**15** **Rewriting** means finding and rewriting every file containing the customer in the lake, both replicas and 90 days of backups. That is expensive and slow, and backups are often immutable. **Crypto-shredding** means deleting one key, which takes milliseconds. It works only if all of these are true:
- Data was encrypted with a per-customer (or per-tenant) key from the start.
- Wrapped keys live in a key store with its own retention, outside the backups.
- No plaintext copies exist (logs, DLQs, dev copies).
- Derived aggregates are anonymised.

**16 ✅** The actual cost was 1.142 per 1,000 orders. Without the trigger mistake it is **1.034**, which meets the 1.10 target. One configuration change caused the whole miss.

**17 ✅** **8 busy hours a day**, which is 33% utilisation.

**18** Allow spot only if all of these hold:
- The driver is on-demand.
- Workers are spot with automatic fallback to on-demand.
- Stages are checkpointed or idempotent so a retry resumes.
- The job starts early enough that two interruptions still finish before 06:00 (about 2.5 hours of slack).
- An on-demand rerun is triggered automatically if the job isn't done by 05:00.

If those can't be met, keep payouts on-demand. The savings are small compared with the cost of late payouts.

**19** Ad-hoc analyst cluster policy:
- Maximum 8 workers, with autoscaling from 1 to 8.
- Auto-termination after 30 minutes idle.
- Allowed node types: general purpose only. No GPUs.
- Spot workers.
- Required tags: team, user, purpose.
- A per-user cost cap on SQL warehouses.

**Exceptions** go through a request form with a reason, an approver (team lead) and an **expiry date**. They are applied as a separate policy that is removed automatically.

**20** A sample answer, with numbers:
- **Scale:** 200k riders, each opening the app 10 times a day, gives 2M reads/day with a peak of about 100 reads/s. Writes come from the order stream (10M orders/day at target).
- **Freshness:** earnings visible within 2 minutes of delivery, p95.
- **Latency:** < 300 ms p95 per read, served from a key-value store, not the lakehouse.
- **Reliability:** SLO 99.5% of minutes fresh; burn-rate alerts. The DR tier is tier 1, because it is money: replication with RPO 15 minutes. Today's earnings can also be rebuilt from Kafka.
- **Classification:** earnings are confidential and linked to a rider ID. Riders see only their own data (row filter by identity). Analysts see aggregates.
- **Cost:** a target cost per 1,000 rider-app reads, tracked on the FinOps dashboard, with a budget alert.

---

**Next:** [16 · Interview Questions: Non-functional Requirements](16-interview-questions.md)

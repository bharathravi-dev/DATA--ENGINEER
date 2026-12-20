# 11: Mini Project: FoodRun Data Reliability

> Build a daily pipeline that protects its consumers: it checks freshness and volume, quarantines bad rows, refuses to publish a bad day, protects PII in gold, emits lineage and metrics, handles an erasure request, and proves its gold numbers are right and reruns are safe.

**Code:** [project/mini_project.py](project/mini_project.py) · output [results/mini_project.txt](project/results/mini_project.txt) · run table [results/run_table.json](project/results/run_table.json)

---

## 1. The brief
Last month FoodRun's finance dashboard showed revenue 10% low for a day (negative amounts from a bad deploy) and orders 11% high the next (a retried load). Nobody noticed until the CFO asked. Then a customer asked to be erased and nobody knew every place their data was. The new pipeline must:
1. Detect late and short data and alert the right people.
2. Keep bad rows out of silver, with reasons, without losing them.
3. Never publish a day to gold if more than 5% of its rows were rejected (circuit breaker).
4. Keep raw PII out of gold.
5. Emit lineage and metrics for every run.
6. Execute an erasure request across every layer, verifiably.
7. Prove gold is correct and that reruns change nothing.

## 2. Design
```
raw orders (parquet per day) ──► checks: freshness (SLA 06:00), volume vs same weekday
          │
          ▼  rules: fail (order_id) / drop (amount, status, city, duplicates) / warn (delivery time)
   silver.orders (Delta, partition overwrite) + quarantine.orders (Delta, append, with reasons)
          │
          ▼  circuit breaker: quarantine rate ≤ 5% ?
   gold.city_revenue (Delta, partition overwrite)       gold.customer_value (keyed-hash + masked email)
          │
   OpenLineage events, run table, Prometheus metrics, routed alerts, SLO report
```
Everything is in Python + DuckDB + delta-rs, so it runs on a laptop in seconds; the same design maps to Spark + Delta on Databricks (expectations in DLT/Lakeflow, UC lineage, Lakehouse Monitoring) or to Glue + Iceberg.

## 3. Run it
```bash
cd project
python mini_project.py            # or ./run_local.sh (tests + solutions + mini project)
```

## 4. Results (2026-12-15)
```
day        fresh      volume                  in valid quar   rate  gold
2026-03-01 ok         1496 (0.98x)          1496  1491    5   0.3%  published 6 cities
2026-03-02 ok         1193 (0.99x)          1193  1189    4   0.3%  published 6 cities
2026-03-03 ok         1170 (1.00x)          1170  1052  118  10.1%  HELD
2026-03-04 ok         1327 (1.16x)          1327  1174  153  11.5%  HELD
2026-03-05 ok         1239 (1.01x)          1239  1234    5   0.4%  published 6 cities
2026-03-06 ok         490 (0.40x) SUSPECT    490   490    0   0.0%  published 6 cities (suspect)
2026-03-07 LATE 3.7h  1435 (0.94x)          1435  1430    5   0.3%  published 6 cities
```
Alerts, deduplicated and routed:
```
2026-03-03  high     quarantine_rate  silver.orders    -> team channel + ticket
2026-03-04  high     quarantine_rate  silver.orders    -> team channel + ticket
2026-03-06  high     volume           raw.orders       -> team channel + ticket
2026-03-07  critical freshness        raw.orders       -> page on-call (PagerDuty/Opsgenie)
```
Triage and backfill:
- **2026-03-04:** 150 rows quarantined as duplicates. The remaining data is correct, so after review the owner approves publishing (an override that's logged, not a code change).
- **2026-03-03:** 110 negative amounts. The upstream team fixes the bug; the day is reprocessed through the same rules: 8 rows (0.7%) quarantined (missing city etc.), gold published.
- **2026-03-06:** published but flagged *suspect*: the data is valid, just incomplete upstream. Consumers see the flag; the source team investigates.

PII, erasure, verification:
```
gold customer value columns: ['customer_id', 'orders', 'lifetime_value', 'email_hash', 'email_masked']
PII classifier on gold columns: no raw PII detected
erasure of customer 42: silver rows before 2; rows in silver, quarantine and gold after delete + vacuum: 0
verify gold against an independent recomputation from raw: cells expected 42, gold 42, mismatches 0
total revenue 5,541,410.03
gold fingerprint before ('c7c0c959156834c9', 42), after rerun ('c7c0c959156834c9', 42): identical
```
SLOs for the week:
```
freshness by 06:00           6/7 days = 86% (target 95%)
gold published on first run  5/7 days = 71% (target 95%)
```
A bad week: both SLOs are missed, which is the honest summary to give consumers and the input to next sprint's priorities.

## 5. Design notes
- **The independent check** recomputes gold from raw with the same business rules written separately in SQL. Two implementations agreeing is strong evidence; if both share a bug, review catches it. In production this is a reconciliation job or a dbt test comparing layers.
- **Quarantine is append-only** for audit: the first 2026-03-03 run's rows stay, with their batch id, after the backfill. Add a `reprocessed_at` column in a real system.
- **Erasure covers quarantine too:** rejected rows are personal data. Gold city revenue has no personal data, so it needs no change; customer value is rebuilt.
- **The pepper** for keyed hashes is hard-coded with a warning: in production it comes from Key Vault / Secrets Manager.
- **Volume anomalies publish with a flag rather than hold:** holding valid data hurts consumers more than a flagged partial day. Choose per data product.

## 6. Make it yours
1. Add a schema check that fails the batch if a column is missing or changes type (simulate by renaming `city` for one day).
2. Replace the 5% circuit breaker with per-rule thresholds (duplicates may be fine to drop silently up to 15%; negative amounts never).
3. Add a distribution monitor (mean amount vs same weekday) and see it flag 2026-03-03 before the rules do.
4. Write the run table and alerts into a Delta table and build a small DuckDB "dashboard" query: freshness and quarantine rate per day.
5. Port the rules to dbt tests on the Ch 17 project or to Soda checks, and compare what each reports.

## 7. How to talk about it
> "I built a daily pipeline with reliability built in: freshness and same-weekday volume checks, warn/drop/fail rules with a quarantine table, and a circuit breaker that holds a day from gold when more than 5% of rows are rejected. In the test week it held two bad days, published an upstream-short day with a suspect flag, and paged only for the late file. After the upstream fix I backfilled through the same rules. Gold matched an independent recomputation cell for cell, reruns were byte-identical, gold had no raw PII, and an erasure request was verified across silver, quarantine and gold, with OpenLineage events and metrics for every run."

---

**Next:** [12: Exercises](12-exercises.md)

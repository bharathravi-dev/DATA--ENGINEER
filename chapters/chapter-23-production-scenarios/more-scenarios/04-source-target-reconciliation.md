# More Scenarios 04: Source and Target Don't Match

> "Finance says yesterday's revenue in the warehouse is ₹20,000 lower than in the order system." Reconcile in levels: totals, then where, then which rows.

**Lab:** [../project/labs/more_04_source_target_reconciliation.py](../project/labs/more_04_source_target_reconciliation.py) · output [../project/results/more/more_04_source_target_reconciliation.txt](../project/results/more/more_04_source_target_reconciliation.txt)

---

## 1. The reproduction
```
== Level 1: totals ==            (200000, 199968, 135121364.45, 135101037.37)
== Level 2: per day ==           2026-12-04: source 28,396 target 28,359 amount diff -23,286.68 (+ small diffs on 3 days)
== Level 3: row hashes ==        missing in target: 37, only in target: 0, changed: 12, duplicated ids: 5
```
Three different bugs: a failed micro-batch (37 missing), a retry that loaded 5 rows twice, and 12 cancellations the target never received. The 12 status changes don't change the total, so totals alone would never show them.

## 2. The answer
- **Clarify:** same definition on both sides (time zone, status filter, currency, cut-off time)? Many "mismatches" are definition differences.
- **Contain:** flag the report as under review; don't patch numbers by hand.
- **Diagnose:** level 1 totals → level 2 by day/partition/region → level 3 by row (key anti-joins, row hashes of business columns).
- **Fix:** re-run the missing window idempotently; dedupe; apply missed updates (CDC replay or incremental by `updated_at`).
- **Prevent:** an automated daily reconciliation job (counts, sums, and a hash sample) with alerts; idempotent loads; CDC instead of timestamp-based extracts where updates matter.

## 3. Follow-ups
- *"Tables have billions of rows."* Hash per partition first, then drill into partitions that differ (Merkle-tree style).
- *"Source is an API you can't query freely."* Reconcile against the source's own daily totals report or an export.

## Check yourself
1. Why can totals match when rows differ?
2. What do you compare at level 2, and why?
3. Name the three causes found in the lab.

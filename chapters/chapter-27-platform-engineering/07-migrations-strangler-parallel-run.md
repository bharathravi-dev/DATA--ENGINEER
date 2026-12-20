# 07 · Migrations: Strangler Pattern, Parallel Runs and Reconciliation ⭐⭐⭐

> Lab: [lab_07_strangler_migration.py](project/labs/lab_07_strangler_migration.py) · output: [results](project/results/labs/lab_07_strangler_migration.txt)

Typical architect projects are migrations: on-prem Hadoop/Hive → cloud lakehouse, a legacy warehouse (Teradata, Netezza, an old SQL Server) → Databricks, Snowflake, BigQuery or Fabric. Ch 22 lab 07 covered three-level reconciliation. This lesson covers **how to move consumers safely**, one dataset at a time.

## 1. Big bang vs strangler

| Approach | How | Risk |
|---|---|---|
| **Big bang** | Build everything new, switch everyone one weekend | One bad weekend breaks everything; rollback is huge |
| **Strangler fig** | Put a routing layer in front, move datasets one by one, retire legacy pieces as they empty | Each step is small and reversible |

The routing layer for data is usually a **view or alias layer** that consumers read (`reporting.city_revenue` points at `legacy_hive.city_revenue` or `lakehouse.gold.city_revenue`), or a semantic layer / BI connection switch. A cutover becomes a metadata change.

## 2. Migration phases

1. **Inventory:** every table, job, consumer and SLA (the catalog and lineage from lesson 05 make this possible). Rank by value and difficulty.
2. **Foundation:** landing zone, environments, golden path, security (lessons 01–03).
3. **Waves:** move a few datasets end to end per wave, starting with ones that teach you the most at low risk.
4. **Parallel run:** both pipelines produce output from the same input for N days.
5. **Reconcile daily:** row counts, aggregates by key dimension, sampled row-level diffs.
6. **Cutover per dataset** when the gate passes; keep legacy running read-only for a safety period.
7. **Decommission** when lineage shows no legacy readers.

## 3. The lab: a cutover gate and a rollback

```
city_revenue         days 15  max diff 0.0000%  bad days 0      gate PASS -> route to NEW
restaurant_payouts   days 15  max diff 0.4000%  bad days 3      gate FAIL -> stays on LEGACY
rider_kpis           days 15  max diff 0.0000%  bad days 0      gate PASS -> route to NEW
```

The gate in the lab: the last 10 days must all be within 0.05% of legacy. `restaurant_payouts` differs by 0.4% on three days. The simulated cause is a time-zone bug that moves some late events to the next day, which is typical: such bugs only show on some days, so a short parallel run misses them. It stays on legacy until fixed, and its 10-clean-day clock restarts.

Then a regression appears after cutover: on day 15 the new `city_revenue` job loses one city's partition, a 5.83% difference. Because legacy is still running, rollback is **one config change** to the routing table, not a redeploy.

## 4. Rules that save migrations
- **Agree the tolerance up front** with the data owner (exact for money, 0.1% for metrics, etc.), per dataset.
- **Legacy is the reference, but not always right.** When the new pipeline is "more correct", get the owner to sign off on the difference in writing.
- **Migrate consumers, not just tables.** A table with no consumer moved is not migrated.
- **Freeze changes in legacy** during the parallel run, or apply them in both.
- **Budget for running both systems** for months. It's the price of safety.
- **Translate, then improve.** Lift the logic first and reconcile; refactor after cutover.

## Interview angle
"How would you migrate a Hadoop platform to the cloud?" Inventory with lineage, landing zone first, waves of datasets, strangler routing via views, parallel runs with daily reconciliation, a per-dataset cutover gate with agreed tolerances, rollback by flipping routes, decommission when nobody reads legacy.

---

**Next:** [08 · Governance Operating Model: Owners, Stewards, Review Boards](08-governance-operating-model.md)

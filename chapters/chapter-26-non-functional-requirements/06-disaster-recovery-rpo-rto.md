# 06 · Disaster Recovery: RPO and RTO ⭐⭐

> Lab: [lab_05_disaster_recovery.py](project/labs/lab_05_disaster_recovery.py) · output: [results](project/results/labs/lab_05_disaster_recovery.txt)

## 1. Two numbers per data product

- **RPO (Recovery Point Objective):** how much data you can afford to lose, measured in time. "RPO 15 min" means losing up to the last 15 minutes is acceptable.
- **RTO (Recovery Time Objective):** how long you can be down before it hurts. "RTO 2 h" means readers are served again within 2 hours.

Both come from the business, priced in money. Ask: "If payouts data from the last hour vanished, what happens?" and "If the payouts table were unavailable for a day, what happens?"

## 2. Strategies and what they give you

Modelled over 1,000 random failure times for a 30 TB lake (⚠️ illustrative throughputs):

```
strategy                          RPO p50  RPO max      RTO  storage cost
daily backup, other region          753 m   1499 m   16.2 h  1.05x
hourly incremental copy              39 m     70 m   16.2 h  1.10x
continuous replication (async)        5 m      5 m    1.3 h  2.00x
```

- **Restoring is the RTO killer:** copying 30 TB back takes 15 hours. Replication avoids restore and serves from the second copy.
- With replication, RTO is dominated by people: detecting (15 min), deciding to fail over (30 min), validating (30 min). Rehearse it, because a runbook nobody has run takes much longer.
- **Tier your tables.** FoodRun's spec (lesson 13):

| Tier | Tables | RPO / RTO | Strategy |
|---|---|---|---|
| 1, money | payouts, refunds, ledger | 15 min / 2 h | Continuous replication |
| 2, core | orders Silver, Gold city daily | 2 h / 24 h | Hourly copy |
| 3, bulk | clickstream, rider pings | 25 h / 48 h | Daily backup (or rebuild from source) |

Cloud DR vocabulary: backup and restore → pilot light → warm standby → multi-site active-active, in increasing cost and decreasing RTO.

## 3. Replication is not a backup

Lab 05 replicates a Delta table commit by commit to a "second region", then a buggy job overwrites it:

```
primary 3,265 rows, secondary 3,265 rows  <- the bad write was replicated
RESTORE to the previous version: primary 23,766 rows in 10 ms (metadata only); secondary 23,766
```

Replication faithfully copies mistakes. Protection against **bad writes** comes from versions: Delta time travel and `RESTORE` (Ch 7 lesson 07), object-store versioning, and backups with retention. So `VACUUM` retention (how long old files are kept) is part of the DR design: too short, and you can't restore last week's good version.

## 4. Losing a region

```
secondary serves 23,766 rows (v7) after 8 ms; lost: the last commit (500 rows)
```

- RPO = replication lag at the moment of failure. Those 500 rows must be **replayed from the source**, so source retention (Kafka, source database logs) must be longer than replication lag plus detection time.
- Copy data files **before** the log entry that references them, so the secondary never shows a commit whose files are missing. Delta deep clone and managed replication handle this ordering.
- Don't forget non-data dependencies: the catalog, secrets, job definitions, network config and IAM must exist in the second region too (Ch 27: everything as code).

## 5. A DR plan checklist

- [ ] RPO and RTO per data product, agreed with the business owner.
- [ ] A strategy per tier, with cost.
- [ ] Version retention long enough to undo bad writes.
- [ ] Source retention longer than replication lag plus detection time.
- [ ] Infrastructure as code for the second region.
- [ ] A rehearsal at least yearly, timed, with the measured RTO written down.

## Interview angle
"Design DR for the lakehouse." Define RPO and RTO per tier, choose backup vs replication per tier with cost, explain that replication doesn't protect against bad writes (time travel and backups do), and note that source retention covers the replication gap. Say you'd rehearse failover and measure the real RTO.

---

**Next:** [07 · Failure Handling: Retries, Poison Messages and Dead-Letter Queues](07-failure-handling-dlq-retries.md)

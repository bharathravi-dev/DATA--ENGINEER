# More Designs 07: Multi-Region Data Platform

> "FoodRun expands to Singapore and the Gulf. Regulators want local data residency; the business wants the platform to survive a region outage." Multi-region designs trade cost and complexity for availability and compliance. Be precise about RPO, RTO and who writes where.

**Lab:** [../project/labs/more_07_multi_region.py](../project/labs/more_07_multi_region.py) · output [../project/results/more/more_07_multi_region.txt](../project/results/more/more_07_multi_region.txt)

---

## 1. Clarify
- Why multi-region: disaster recovery, latency for users, or data residency? Each leads to a different design.
- Targets: RPO (data you may lose) and RTO (time to recover) per system: order events, analytics, dashboards.
- Residency: may Indian customer data leave India? Which aggregates may be global?

## 2. Patterns
| Pattern | What | RPO/RTO | Cost |
|---|---|---|---|
| Backup and restore | Copies in another region | Hours / hours–days | Low |
| Active-passive (warm standby) | Async replication, standby compute ready | Minutes / minutes–hours | Medium |
| Active-active | Both regions take writes | ~0 / ~0, conflicts to resolve | High |
| Regional cells + global aggregates | Each region owns its customers; only anonymised aggregates cross | Per region | Medium; fits residency |
For analytics, active-passive or regional cells are usual. Active-active belongs to operational systems built for it.

## 3. Design (regional cells)
```
India region                         Singapore region                    Global (anonymised)
orders DB ─► Kafka ─► lakehouse      orders DB ─► Kafka ─► lakehouse      aggregates only:
   └─► async replica to a second        └─► async replica to a second      city-day metrics,
       Indian region (DR)                   APAC region (DR)               no PII ─► global BI
catalog + policies define what may leave each region; replication jobs enforce it
```

## 4. Deep dives (lab)
**RPO depends on peak, not average.**
```
link 400 MB/s: p50 0s  p99 7460s  max 7700s
link 700 MB/s: p50 0s  p99 24s  max 55s
```
With an average change rate of ~250 MB/s, a 400 MB/s link looks fine but falls 2 hours behind during the dinner peak. A region failure at 22:00 would lose 2 hours of data. Size replication for peak and monitor lag as the live RPO.

**Transfer cost:** 40 TB lake, 2% changes a day → 24,000 GB/month cross-region → about $480/month at an assumed $0.02/GB, plus a second copy of storage and standby compute.

**Active-active conflicts:**
```
row-level last-writer-wins keeps only: status=delivered -> the tip update is lost
field-level merge keeps: {'status': 'delivered', 'tip': '50'}
```
Prefer a single writer per entity (home region per city or customer). If you must write in two places, use field-level rules or CRDTs and accept the complexity.

## 5. Failover runbook
1. Detect (health checks, replication lag alarms). 2. Decide (who declares). 3. Promote standby: DNS, catalogs, credentials. 4. Freeze writes to the old primary when it returns. 5. Reconcile the gap (replay from source systems or Kafka). 6. Fail back on a planned date. Test it twice a year with a game day.

## 6. Pivots
- *"Make dashboards available during an outage, read-only is fine."* Replicated gold tables + BI pointed at the standby; much cheaper than full active-active.
- *"Gulf regulator: data must stay in-country, but HQ wants global reports."* Regional cells; only aggregates with k-anonymity thresholds leave.
- *"Cut DR cost."* Pilot light: replicate data, keep compute off, accept a longer RTO.

## Check yourself
1. Define RPO and RTO, and give each for active-passive.
2. Why did the 400 MB/s link fail an RPO of 5 minutes?
3. When is active-active a bad idea for a data platform?

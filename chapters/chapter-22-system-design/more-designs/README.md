# Chapter 22, Part 2: More System Designs

> Added after the [course gap report](../../../COURSE_GAP_REPORT.md). The main chapter covers the six classic designs; these seven add the designs senior and architect loops now ask about, plus practice for pivots mid-round. Same method: clarify, estimate, design, deep dives, failure/cost/security/monitoring, follow-ups. Each design has a lab that runs its hardest part locally.

| File | Design | Lab | Time |
|---|---|---|---|
| [01-ad-click-attribution.md](01-ad-click-attribution.md) ⭐⭐ | Ad-click attribution: dedup, bots, last-click vs multi-touch, join fan-out | more_01 | 1 hr |
| [02-iot-time-series-platform.md](02-iot-time-series-platform.md) ⭐⭐ | IoT time series: rollups, retention tiers, late device data, stateful alerts | more_02 | 1 hr |
| [03-multi-tenant-saas-analytics.md](03-multi-tenant-saas-analytics.md) ⭐⭐ | Multi-tenant analytics: isolation models, RLS, noisy neighbours, layout | more_03 | 1 hr |
| [04-ml-feature-platform.md](04-ml-feature-platform.md) ⭐⭐⭐ | Feature platform: point-in-time joins, online/offline stores, skew | more_04 | 1 hr |
| [05-logging-observability-platform.md](05-logging-observability-platform.md) ⭐⭐ | Logs, metrics, traces: sampling, tiers, cardinality, cost | more_05 | 45 min |
| [06-gdpr-deletion-at-scale.md](06-gdpr-deletion-at-scale.md) ⭐⭐⭐ | Right to erasure: batched deletes, VACUUM, crypto-shredding, proof | more_06 | 1 hr |
| [07-multi-region-data-platform.md](07-multi-region-data-platform.md) ⭐⭐⭐ | Multi-region: RPO/RTO, residency, replication lag, conflicts, failover | more_07 | 1 hr |
| [08-pivots-during-a-design-round.md](08-pivots-during-a-design-round.md) ⭐⭐ | Adapting when the interviewer changes the requirements | drills | 45 min |

## Run the labs
```bash
cd ../project
pip install -r requirements.txt -r requirements-more.txt
./run_more_labs.sh          # about 30 seconds; outputs in results/more/
```
Prices in labs 05 and 07 are illustrative assumptions, labelled in the code; volumes are scaled down.

## Interview prompts for these designs
1. Design attribution for a food-delivery ads product; restaurants are billed per attributed order.
2. Design a platform for 50,000 temperature sensors with 1-minute alerting and 1-year audit history.
3. Design embedded analytics for 5,000 restaurant tenants with strict isolation.
4. Design a feature store for ETA and fraud models, online p99 under 10 ms.
5. Design logging for 120 microservices on a fixed budget.
6. Design erasure for 2,000 deletion requests a month across a lakehouse and warehouse.
7. Design a data platform for India, Singapore and the Gulf with residency rules and DR.

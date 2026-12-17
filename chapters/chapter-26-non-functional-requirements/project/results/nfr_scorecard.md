# NFR scorecard: FoodRun data platform

7 of 13 requirements pass.

| Area | Requirement | Result | Evidence |
|---|---|---|---|
| capacity | lake storage at 10,000,000/day for 3 years <= 40 TB | ✅ PASS | 28.2 TB |
| capacity | Kafka partitions planned (24) cover target peak | ❌ FAIL | need 32 (peak 31,019 ev/s, 7.6 MB/s) |
| freshness | city-ops stages fit 300 s with >= 60 s margin | ✅ PASS | stages 135 s, margin 165 s |
| reliability | gold.city_daily SLO 95.0% over 30 days | ❌ FAIL | SLI 93.30%, budget 1.5 days-equivalent |
| reliability | city_ops.freshness SLO 99.0% over 30 days | ✅ PASS | SLI 99.37%, budget 0.3 days-equivalent |
| reliability | DR tier1_money (payouts, refunds, ledger): RPO <= 15 min, RTO <= 120 min | ✅ PASS | replication: worst RPO 5 min, RTO 80 min |
| reliability | DR tier2_core (orders_silver, gold_city_daily): RPO <= 120 min, RTO <= 1440 min | ✅ PASS | hourly: worst RPO 70 min, RTO 255 min |
| reliability | DR tier3_bulk (clickstream, rider_pings): RPO <= 1500 min, RTO <= 2880 min | ✅ PASS | daily: worst RPO 1500 min, RTO 975 min |
| security | bucket foodrun-lake-prod policy | ✅ PASS | private endpoint only, TLS enforced |
| security | bucket foodrun-exports policy | ❌ FAIL | public access, no network restriction, TLS not enforced |
| security | bucket foodrun-ml-scratch policy | ❌ FAIL | wildcard actions, no network restriction, TLS not enforced |
| cost | untagged spend <= 5% | ❌ FAIL | 13.1% |
| cost | cost per 1k orders <= 1.1 | ❌ FAIL | 1.142 |

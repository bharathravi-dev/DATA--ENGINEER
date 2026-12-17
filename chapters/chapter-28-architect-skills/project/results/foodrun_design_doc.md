# Design: FoodRun data platform, 1,000 to 10 million orders a day

Author: data architect · Status: draft for review · Reviewers: CTO, finance data steward, security, platform team

## Summary
FoodRun's teams work from spreadsheets and copies of the app database. We propose one data platform that grows in steps with order volume, so we only pay for what each stage needs. At today's 1 million orders a day it costs about 2,187 dollars a month, and at 10 million about 5,977 dollars, so the cost per order falls by about 73%. Finance gets daily revenue in about 7 weeks, and city ops gets a live zone view in about 9 weeks. We ask for approval of phase 1 and a team of three engineers.

## Context
Order, rider and payment data live in separate systems. Finance closes the month from spreadsheets (3 analyst-days), city ops has no live view of rider supply, and data science copies tables by hand. Volume is 1M orders/day and growing about 3x a year.

## Goals
- One trusted place for order, rider, restaurant and payment data, owned by domain teams.
- Finance: exact daily revenue and reconciliation. City ops: live zone dashboard. Data science: features.
- Cost per order falls as volume grows.

## Non-goals
- Replacing the app's operational databases or the payments system.
- Sub-second analytics. Nobody asked for it, and it costs a different architecture.
- A second cloud (no residency or contract reason today; revisit by ADR if that changes).

## Requirements
| Who | Need | Target |
|---|---|---|
| City ops (40 city ops managers in 6 cities) | live zone view | p95 under 2 minutes from order event to dashboard; above 5 minutes the dashboard shows a stale banner |
| City ops | correctness | counts within 1% of the orders DB at end of day; late events up to 30 minutes are included |
| Finance (6 finance analysts) | daily and month-end revenue | daily by 07:00 IST; month-end close by day 2, 10:00 |
| Finance | correctness | exact to the rupee against payment settlements; differences above 0 go to a reconciliation report |
| Platform | volume | 1M orders/day now, 10M/day in 2 years; 30 days hot, 2 years in Gold |
| Platform | availability | ops dashboard 99.5%/month; RPO 15 min for payments data, 24 h for clickstream |
| Platform | budget | cost per 1,000 orders under 0.10 USD at 1M/day, falling with volume |

## Options
| Option | Fits 1M/day | Fits 10M/day | Cost at 1M/day | Team skills | Main risk |
|---|---|---|---|---|---|
| A. Keep Postgres + spreadsheets | No: reports already slow the app | No | ~110 USD | Have | Outages from analytics load |
| B. Lakehouse that grows in stages (this doc) | Yes | Yes, with partitions and autoscaling | ~2,187 USD | Mostly have (Spark, SQL) | Scope creep; mitigated by phases |
| C. Cloud warehouse only, no streaming | Yes for Finance | Live ops view needs extra tooling | ~1,157 USD | Have | Ops freshness target missed |

## Decision
Option B, built in phases. It meets both Finance's exactness and city ops' 2-minute freshness, scales by configuration rather than redesign, and keeps open formats (Delta) as the exit plan. Recorded as ADR 0001 (lakehouse) and ADR 0002 (micro-batch over sub-second streaming).

## Architecture
CDC from the orders database and rider events land in Kafka; a 1-minute micro-batch stream writes Bronze and Silver Delta tables; nightly dbt/Spark jobs build Gold for Finance; a SQL warehouse serves BI. Diagrams: [context, containers and data flow](foodrun_diagrams.md). What changes with scale:

| Scale | Architecture |
|---|---|
| 1k/day: start-up | Postgres + nightly SQL + a BI tool. No lake, no Kafka. |
| 100k/day: first data team | Managed lakehouse, nightly batch (dbt), BI on a SQL warehouse. |
| 1M/day: city ops goes live | + CDC and Kafka, a 1-minute micro-batch stream for the ops dashboard, Airflow, catalog. |
| 10M/day: national scale | + more partitions, autoscaling streams, clustering, reserved capacity, a platform team. |

## Cost
| Orders/day | Raw data/day | Monthly cost | Per 1,000 orders | Biggest items |
|---|---|---|---|---|
| 1,000 | 0.02 GB | 110 USD | 3.667 USD | Postgres 60, BI tool (seats) 50 |
| 100,000 | 1.52 GB | 533 USD | 0.178 USD | SQL warehouse 504, batch compute 24 |
| 1,000,000 | 15.25 GB | 2,187 USD | 0.073 USD | SQL warehouse 1,008, stream compute (24x7) 576 |
| 10,000,000 | 152.50 GB | 5,977 USD | 0.020 USD | stream compute (24x7) 2,304, SQL warehouse 1,512 |

Assumptions: 5 unit prices in `tools/cost_model.py` (illustrative, ⚠️ VERIFY), events per order measured in Ch 26, 6x compression, 2.5 layer copies, 1 year retention. Storage is the end-of-year-1 figure. Engineering salaries are not included and are the largest cost at every scale.

## Risks
| Risk | Mitigation |
|---|---|
| Scope grows to every team's wish list at once | Phases with named users and exit criteria; requests triaged weekly (lab 07) |
| Streaming adds on-call load | Only the ops view streams; everything else is batch; runbooks and SLO burn-rate alerts |
| Rider GPS data is restricted (location) | Masked in Silver, access by role, audited; reviewed with security in week 1 |
| Cost drifts with growth | Tagging and showback per domain from day 1; budget alerts at 80% |

## Rollout
1. Finance gets daily net revenue (replaces part of the spreadsheet): P50 week 6, P85 week 7. Exit: the named users use it for 2 weeks and the SLO holds.
2. Finance reconciliation + city ops live zone dashboard: P50 week 8, P85 week 9. Exit: the named users use it for 2 weeks and the SLO holds.
3. Data science features + other teams onboard through the golden path: P50 week 9, P85 week 10. Exit: the named users use it for 2 weeks and the SLO holds.

## Open questions
- Does Finance include marketplace fees in net revenue? (Finance, before phase 1)
- Which team owns rider data products: riders or platform? (CTO)
- Do we need EU data residency within two years? If yes, it changes the multi-cloud answer (Legal).

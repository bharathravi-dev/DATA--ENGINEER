# Design: daily net revenue and settlement reconciliation for Finance

Author: data platform team · Status: in review · Reviewers: finance data steward, payments team, security

## Summary
Finance closes each month from spreadsheets that take 3 analyst-days and still miss refunds. We propose a nightly batch pipeline that builds net revenue per restaurant and city from order events, and reconciles it with the payment gateway's settlement files to the rupee. Differences go to a report with the order ids. Cost is about 210 USD a month at today's volume. Delivery is in three phases over 6 weeks, and the first useful output (daily revenue) arrives in week 2. We chose nightly batch over streaming because Finance needs exactness by 07:00, not minutes.

## Context
Order events already land in Bronze (Ch 14 pipeline). Settlement files arrive by SFTP at 03:00 IST. Finance's spreadsheet process breaks when refunds cross a month boundary.

## Goals
- Net revenue per restaurant and city, daily by 07:00 IST.
- Reconciliation with settlements, with every difference explained by order id.
- Month-end close in under 1 analyst-day.

## Non-goals
- Live (intra-day) revenue. City ops has its own dashboard.
- Restaurant payouts. They stay in the payments system; this pipeline only reads them.

## Requirements
| Requirement | Target |
|---|---|
| Users | 6 finance analysts and the monthly CFO deck |
| Freshness | Daily tables ready by 07:00 IST on 99% of days (30-day window) |
| Correctness | Exact to the rupee vs settlements; differences > 0 listed with order ids |
| Volume | 1M orders/day now, 10M/day in 2 years; 7 years retention |
| Budget | Under 400 USD/month at 1M orders/day |

## Options
| Option | Freshness | Correctness | Cost/month | Effort | Risk |
|---|---|---|---|---|---|
| A. Keep spreadsheets, add a macro | Monthly | Misses cross-month refunds | 0 | 1 week | Analysts leave, knowledge leaves |
| B. Nightly batch (dbt on the lakehouse) | Daily 07:00 | Exact, reconciled | ~210 USD | 6 weeks | Low: patterns we already run |
| C. Streaming revenue (Structured Streaming) | 2 minutes | Exact only after late data settles | ~1,300 USD | 10 weeks | Higher: state, late data, more on-call |

## Decision
Option B. Finance needs exactness by 07:00, which nightly batch gives at a sixth of the cost of streaming. If a later use case needs intra-day revenue, the Silver tables this builds are the input for option C. Recorded as ADR 0007.

## Architecture
Bronze order events and settlement files go to Silver (deduplicated, typed). Then Gold `net_revenue_daily` (MERGE by date) and `settlement_recon` (full outer join on order id). Orchestrated by Airflow at 03:30 and served in the SQL warehouse. See the [container diagram](../results/foodrun_diagrams.md).

## Cost
| Item | Monthly |
|---|---|
| Job compute: 40 min/night on 4 workers, ~0.12 USD/worker-hour | ~10 USD (rounded up to 30 for retries) |
| SQL warehouse for 6 analysts, auto-stop | ~150 USD |
| Storage: 7 years of Gold at ~1 GB/month | ~30 USD |
| Total | **~210 USD/month** (illustrative prices, ⚠️ VERIFY) |

At 10M orders/day the compute scales roughly linearly, to about 300 USD a month for compute, and the warehouse cost stays flat.

## Risks
| Risk | Mitigation |
|---|---|
| Settlement file is late or malformed | Sensor with a 06:00 deadline; alert to payments on-call; revenue still publishes and is marked "unreconciled" |
| Refund rules differ between finance and the app | Steward signs off the rules in week 1; unit tests encode them |
| Finance keeps the spreadsheet in parallel forever | Parallel run for one close, then the spreadsheet is retired by agreement |

## Rollout
1. Week 1–2: Silver tables and daily `net_revenue_daily`; exit when 10 consecutive days match the spreadsheet within 0.1%.
2. Week 3–4: `settlement_recon` and the difference report; exit when every difference in one week is explained.
3. Week 5–6: parallel month-end close; exit when Finance signs off and retires the spreadsheet.

## Open questions
- Do marketplace fees belong in net revenue? (Finance, by week 1)
- Who owns the reconciliation report when a difference comes from the gateway? (payments team)

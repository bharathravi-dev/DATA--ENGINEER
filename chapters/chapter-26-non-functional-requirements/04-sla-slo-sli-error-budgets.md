# 04 · SLA vs SLO vs SLI, and Error Budgets ⭐⭐

> Lab: [lab_03_slo_error_budgets.py](project/labs/lab_03_slo_error_budgets.py) · output: [results](project/results/labs/lab_03_slo_error_budgets.txt)

Ch 20 lesson 10 introduced the three terms. This lesson turns them into an operating tool: budgets that tell you when to stop shipping features and fix reliability, and alerts that page for the right reasons.

## 1. Definitions, for data products

| Term | What it is | FoodRun example |
|---|---|---|
| **SLI** (indicator) | A measured ratio: good events ÷ all events | Share of minutes where city-ops freshness < 5 min |
| **SLO** (objective) | The internal target for the SLI over a window | 99% of minutes over 30 days |
| **SLA** (agreement) | An external promise with consequences | 95% per calendar month, or credits to restaurant partners |

Good data SLIs are **freshness** (data no older than X), **completeness** (row count within the expected range), **correctness** (checks pass) and **availability** (table queryable). Pick 1–3 per data product; more becomes noise.

**The SLA is looser than the SLO on purpose.** If they were equal, every missed SLO would cost money. The gap is the safety margin.

## 2. Error budgets

`budget = (1 − SLO) × window`. It is the amount of unreliability you are **allowed** to spend.

```
Batch: gold.city_daily ready by 07:00, SLO 95% over 30 days -> 1.5 days of budget
30-day window ending    on time     SLI  budget (days)  used  status
2026-01-30                28/30   93.3%            1.5     2  BUDGET SPENT: freeze risky changes, fix reliability
2026-02-14                29/30   96.7%            1.5     1  ok
```

Choose SLOs knowing what the budget means. A 97% monthly SLO for a daily job allows 0.9 late days, so **one** late day breaks it. That is often too strict for a daily batch.

**What the budget is for:**
- Budget left → ship features, take risks (upgrades, migrations).
- Budget spent → freeze risky changes and spend the next sprint on reliability. This turns "reliability vs features" from an argument into a policy agreed in advance.

## 3. Burn-rate alerts (instead of "freshness > 5 min" alerts)

A threshold alert pages for every blip and misses slow leaks. **Burn rate** = observed bad fraction ÷ allowed bad fraction. A burn rate of 1 spends exactly the budget over the window; 14.4 spends 2% of a 30-day budget in one hour.

The SRE workbook pattern uses two windows per rule. The long window proves the burn is real; the short window makes the alert clear quickly after recovery:

```
30 days = 43,200 minutes; SLO 99% -> error budget 432 bad minutes
fast burn    (  60 min &   5 min windows, burn > 14.4) -> PAGE   first fired: day 20 18:09
medium burn  ( 360 min &  30 min windows, burn >  6.0) -> PAGE   first fired: day 20 18:22
slow burn    (4320 min & 360 min windows, burn >  1.0) -> TICKET first fired: day  9 05:44
```

The incident (day 20, 18:00) paged within 9 minutes. The slow leak on days 8–10 (3% bad minutes) raised a **ticket**, not a 3 a.m. page. That is the behaviour you want.

## 4. Running SLOs in a data team

- Write SLOs per **data product** (Ch 25 lesson 03), owned by the product's team, in the catalog or the product descriptor.
- Publish an SLO dashboard: SLI, budget remaining, burn rate. Review it weekly.
- Work SLOs backwards from consumers (Ch 25 lesson 02). The upstream SLO must be tighter than the downstream one.
- Start with the SLI you already measure (freshness), and set the first SLO at what you achieve today. Tighten it later.

## Interview angle
"How do you define reliability for a pipeline?" SLIs as good ÷ total (freshness, completeness), SLOs over a window, error budgets that decide when to freeze changes, multi-window burn-rate alerts so pages mean real budget loss, and an SLA looser than the SLO.

---

**Next:** [05 · Idempotency, End-to-End Exactly-Once, Replay and Backfill](05-idempotency-exactly-once-replay-backfill.md)

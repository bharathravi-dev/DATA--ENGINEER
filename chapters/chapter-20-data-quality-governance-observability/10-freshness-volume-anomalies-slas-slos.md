# 10: Freshness, Volume Anomalies, SLAs and SLOs for Data

> Rules check what you can predict; monitors catch what you didn't. This lesson builds freshness, volume and distribution monitors on FoodRun's history, shows why seasonality-aware baselines beat naive statistics, and turns reliability into SLOs with error budgets.

## What you'll learn
- Freshness monitoring and SLAs
- Volume anomaly detection: static ranges, z-scores, same-weekday baselines
- Distribution (drift) monitors
- SLA vs SLO vs SLI; error budgets for data products

**Lab:** [project/labs/lab_08_observability.py](project/labs/lab_08_observability.py) sections 4–7 · output [results/labs/lab_08_observability.txt](project/results/labs/lab_08_observability.txt)

---

## 1. Freshness
Freshness = how old the newest data is when someone needs it. For a daily table: "yesterday's orders are in `silver.orders` by 06:00".
```
2026-03-07: LATE by 3.7 h (landed 09:40)
34 of 35 days on time
```
How to measure:
- **Arrival/commit time** of the partition (Delta commit timestamp, file landing time, the run table's end time). This lab uses the landing log.
- **Max event timestamp** in the table vs now (`freshness(ordered_at) < 1d` in Soda, `dbt source freshness` with `loaded_at_field`). Watch for late-arriving events: max timestamp can look fresh while a whole region is missing.
- Monitor the **published** table, not just the job: a successful job that wrote zero rows is stale data.

## 2. Volume anomalies
Row counts per day have a pattern. FoodRun's weekends are ~25% busier:
```
day         rows  z(last 14d)  naive  weekday-median  ratio  seasonal
2026-02-28   1574       +1.89  ok               1501   1.05  ok        (a normal Saturday)
2026-03-04   1327       +0.18  ok               1146   1.16  ok
2026-03-06    490       -5.24  ALERT            1223   0.40  ALERT     (the upstream outage)
2026-03-07   1435       +0.66  ok               1524   0.94  ok
```
Three approaches, simplest first:
1. **Static range** (`row_count between 800 and 2500`): easy, but needs constant retuning as the business grows, and it's blind to drops within the range.
2. **Z-score over a trailing window:** adapts to growth, but mixes weekdays and weekends, so a normal Saturday scores +1.9. A threshold tight enough to catch a 20% weekend drop pages every Saturday.
3. **Same-weekday (seasonal) baseline:** compare with the median of the last 4 same weekdays. Ratios stay near 1.0 on normal days whatever the weekday, so a small threshold works. Median is robust to one bad week in the history.
Beyond that: models with weekly and yearly seasonality and holidays (Prophet-style), or the ML monitors in Monte Carlo, Soda Cloud, Databricks Lakehouse Monitoring and Anomalo. Whatever you use: exclude known events (sales, holidays, launches) and let owners mark alerts as expected so the baseline learns.

Exercise 18 sweeps thresholds: at 0.10 the seasonal monitor also flags 2026-03-04 (16% above a typical Wednesday, caused by the duplicates), at 0.20 and 0.35 only the outage.

## 3. Distribution monitors
Volume is right, values are wrong:
```
order_date  nonpos_pct  mean_amount
2026-03-02        0.00        771.3
2026-03-03        9.49        628.5     <- the sign bug
2026-03-04        0.00        763.5
```
Track a few cheap statistics per important column: null %, distinct count, min/max/mean/percentiles, category shares (orders by city, by status). A sudden shift in any of them is worth a look. Column-level monitors find problems no one wrote a rule for, like a city disappearing from the data or a currency switch that divides amounts by 100. For ML features this is called **drift** monitoring (Ch 21).

## 4. SLA, SLO, SLI
| Term | Meaning | FoodRun example |
|---|---|---|
| **SLI** (indicator) | a measured ratio of good events | % of days `silver.orders` was complete by 06:00 |
| **SLO** (objective) | the internal target for the SLI over a window | 95% of days in a rolling 30 days |
| **SLA** (agreement) | a promise to a customer with consequences | "revenue dashboard by 08:00 on business days, else credits/escalation". Set the SLA looser than the SLO |
| **Error budget** | how much bad you can afford: (1 − SLO) × events | 5% of 30 days = 1.5 late days per month |
Lab:
```
freshness: silver.orders ready by 06:00    SLI 96.7% vs target 95%; budget 1.5 bad days, used 1 (66.7%)
quality: no blocking check failed          SLI 93.3% vs target 95%; budget 1.5 bad days, used 2 (133.3%)
```
How error budgets change behaviour:
- **Budget left:** ship features, run risky migrations.
- **Budget spent** (quality at 133%): reliability work first: fix the deploy process that let the sign bug through, add the duplicate guard. That's an objective way to settle "features vs fixes" arguments.
- **Alert on burn rate,** not on single bad events: page if the budget is being consumed fast enough to run out within days.

Good data SLOs:
- Defined per **data product** with its consumers: freshness, completeness, quality-check pass rate, availability of the query endpoint.
- Measured automatically from the run table and monitors, shown on a dashboard consumers can see.
- Few: 2–4 per product. Not every table needs one; the ones a business process depends on do.
- Realistic: 99.9% for a daily batch means one late day every three years. Start from history.

## 5. Putting it together
```
rules (lessons 02-04)       -> stop or quarantine bad rows and batches
reconciliation (lesson 01)  -> nothing lost between source and layers
monitors (this lesson)      -> freshness, volume, distributions vs history
SLOs                        -> the few numbers consumers care about, with budgets
alerts (lesson 09)          -> routed by severity, deduplicated, with runbooks
```

## 6. Interview answer
> "For each important table I monitor freshness from commit or landing time, volume against a same-weekday median so weekly seasonality doesn't cause noise, and a few distribution statistics per key column. In my FoodRun lab an upstream outage produced a valid but 60%-short file that passed every row rule and was caught only by the volume monitor. Then I agree SLOs with consumers, for example 95% of days fresh by 06:00, compute the SLI from the run table, and use the error budget: when it's spent, reliability work comes before features, and we alert on burn rate instead of on every blip."

---

**Next:** [11: Mini Project: FoodRun Data Reliability](11-mini-project-foodrun-data-reliability.md)

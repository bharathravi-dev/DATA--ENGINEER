# 17: Solutions

> 1–10 are checked by code: `cd project && python solutions/solutions.py` prints ✓ for each and `ALL CORRECT`. Output from 2026-12-15 is in [project/results/solutions.txt](project/results/solutions.txt). Below are the key ideas and the model answers for 11–20, plus the four drills from lesson 06.

## A–B. Code-checked (key ideas)
| # | Key idea | Result on FoodRun data |
|---|---|---|
| 1 | `date_trunc('week', …)` + `COUNT(DISTINCT)` | 125 WAU in the first (partial) week, peaking at 737 |
| 2 | `LEFT JOIN` first orders, so non-buyers stay in the denominator | Bengaluru 44.26%, Chennai 36.05% |
| 3 | Pivot to first time per step; `c IS NOT NULL AND (v IS NULL OR v > c)` | 0 broken sessions (the generator emits steps in order; real event streams usually don't) |
| 4 | First order per user, `CAST(first_order AS DATE) = signup_date` | android 132, ios 119, web 27 |
| 5 | Gaps and islands, then `MAX` of the island sizes | Longest streak is 4 days |
| 6 | Conditional sums; same day range so the partial month (data ends 14 Nov) doesn't distort it | 26 of 40 restaurants qualify, growth from 12.6% to 125.8% |
| 7 | `ROW_NUMBER` orders 1 and 2, then `MEDIAN` of the gap | ios 5.03 days, android 6.69, web 10.0 |
| 8 | `ROW_NUMBER() OVER (PARTITION BY city ORDER BY COUNT(*) DESC, hour)` | Bengaluru peaks at 20:00 |
| 9 | `row_number` over a window after `groupBy` | Matches the SQL version |
| 10 | `left_anti` join on the distinct buyers | Matches `NOT IN` |

## C. Product sense

**11. Restaurant-partner app metrics.** North star: **weekly orders fulfilled per active restaurant** (it ties partner success to FoodRun's revenue). Supporting metrics: menu availability % during open hours; order acceptance rate. Guardrails: food prep time p90 (speed can't drop), customer rating (quality can't drop).

**12. Weekly ordering users −6% in Hyderabad.** In order:
1. Data: did all partitions and sources land? Has the metric definition or the bot filter changed?
2. Shape: sudden or gradual, and since which day?
3. Seasonality and external factors: same week last year, festivals, weather, a competitor's promotion.
4. Slices: platform, app version, zone, new vs returning, acquisition channel.
5. Decompose: active users × order rate. Which factor moved? Then the funnel step that moved (lesson 05 P07).

**13. A/B with a 54/46 split.** That's a **sample ratio mismatch**. With thousands of users, 54/46 is very unlikely by chance, so assignment or logging is broken: for example, B's users are logged more reliably, or a bug drops some A users. Don't trust the +4%. Find and fix the assignment issue, then rerun the test. Check SRM before reading any result.

**14. Overall down, every platform up.** That's **mix shift (Simpson's paradox)**: traffic moved toward the lowest-converting platform (web, about 8% vs about 24% on iOS). Show the PM a table with each platform's share of sessions and conversion for both periods. The story is "more web traffic, perhaps from a new campaign", not "conversion is broken".

## D. Take-home
**15.** Add to `SQL` in `pipeline.py`:
```sql
CREATE OR REPLACE TABLE daily_restaurant_revenue AS
SELECT CAST(timezone('Asia/Kolkata', order_ts) AS DATE) AS day, restaurant_id,
       COUNT(*) AS orders, SUM(amount) AS revenue
FROM clean GROUP BY 1, 2 ORDER BY 1, 2;
```
Test: `restaurant 10 on 2026-12-01 has revenue 275.00` (the updated order 1). The grader stays at 100 as long as the README and tests remain complete.

**16.** The grader catches: missing README sections, failing or missing tests, unpinned dependencies, a `password = "…"`, no rerun test, no quarantine, print-only logging, a missing sample output or `.gitignore`. It can't catch wrong business logic, a poor design, unclear code, or a misleading README. A human reviewer looks for those (lesson 08 section 1).

## E. AI-assisted round
**17.** A typical wrong answer: `COUNT(*) FILTER (WHERE order_count >= 2) / COUNT(*)` over all orders. It counts any second order, not one **within 30 days** of the first, and divides by orders instead of buyers. The check: `python analytics/practice.py check P14 wrong.sql` fails. A quick sanity check also catches it: the repeat rate must be ≤ the share of buyers with 2+ orders.

**18.** Common findings: missing tie-breakers, `INNER JOIN` where `LEFT JOIN` was needed, rows frames instead of calendar windows, functions that don't exist in DuckDB. That's the point of the exercise: verify everything.

## F. Getting the job
**19.** Example: "Worked on Kafka pipelines" → "Built a Kafka → Spark Structured Streaming pipeline for 3M order events/day with exactly-once Delta writes; cut dashboard freshness from 1 hour to 2 minutes."

**20.** Example pitch: "I'm a data engineer with 4 years at a retail company. I build batch and streaming pipelines on Databricks and AWS. Last year I rebuilt our order pipeline incrementally, which cut runtime by 80% and cost by a third. I'm looking for a team working at a larger scale on real-time data." For compensation: "For a senior role at this level, based on my research, I'm looking at X to Y fixed. I'm flexible on the structure."

## Lesson 06 drills: model answers
1. **Orders −12% WoW in Pune:** check that the data is complete → step change or trend → festival/weather → slice by platform and app version → decompose into users × sessions × conversion → find the step → for example, a payment-provider outage on Android → fix, then add an alert.
2. **DAU up, revenue flat:** revenue = buyers × orders per buyer × AOV. More DAU but flat revenue means conversion or AOV fell, or the new DAU are low-intent (a push campaign, bots). Check new-user share, conversion by cohort and AOV.
3. **Android checkout down after a release:** compare app versions side by side (old vs new) in the same days. If only the new version fell, it's the release: check error logs, payment-method mix and the A/B flags shipped with it. Roll back or hotfix.
4. **CEO dashboard vs Finance differ by 3%:** this is almost always a definition difference. Compare filters (cancelled, refunded, test orders, taxes, delivery fees), time zone (IST vs UTC day), currency, and data freshness. Agree on one metric definition in the semantic layer, then reconcile both reports to it (Ch 25 lesson 09, Ch 30).

---

**Next:** [18: Interview Questions](18-interview-questions.md)

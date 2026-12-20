# 10: Testing Dashboard Numbers

> The worst thing a dashboard can do is be wrong without anyone noticing. A CEO who finds one wrong number stops trusting every number. So dashboards get tests, just like pipelines, and the tests run after every refresh, before anyone looks.

**Code:** [project/dashboard/checks.py](project/dashboard/checks.py) runs five checks on the built dashboard. `--break` shows them failing.

---

## 1. The five checks
| # | Check | Catches | How it works here |
|---|---|---|---|
| 1 | **Reconciliation** | Wrong joins, wrong filters, double counting | Dashboard week revenue vs pandas on the raw CSV (a *different* code path) |
| 2 | **Rollup parity** | A rollup that drifted from the fact | `agg_daily_city` totals vs the semantic layer on `fct_orders` |
| 3 | **Freshness** | Stale data shown as current | Newest order vs "now"; limit 26 h for a daily load |
| 4 | **Sanity ranges** | Impossible values | Rates in 0–1, AOV in ₹100–2,000, no negative revenue |
| 5 | **Completeness** | Silent gaps | Every calendar day in range has a row |

## 2. Run it
```
$ python dashboard/checks.py
PASS  reconcile net revenue to raw       dashboard 133,795.73 vs raw 133,795.73
PASS  rollup == fact via semantic layer  max diff 0.0000
PASS  freshness                          newest order 2026-11-14 22:04:58, lag 2.0 h (limit 26 h)
PASS  sanity ranges                      all KPIs in range
PASS  no missing days                    0 missing
```
Now break things on purpose: inflate the revenue tile by 3% (as if a filter changed upstream), drop one day (a failed load) and pretend the pipeline has been stuck for days.
```
$ python dashboard/checks.py --break
FAIL  reconcile net revenue to raw       dashboard 137,809.60 vs raw 133,795.73
PASS  rollup == fact via semantic layer  max diff 0.0000
FAIL  freshness                          newest order 2026-11-14 22:04:58, lag 121.9 h (limit 26 h)
PASS  sanity ranges                      all KPIs in range
FAIL  no missing days                    1 missing: [Timestamp('2026-09-11 00:00:00')]
```
Notice what **sanity** missed: revenue 3% too high is still a "plausible" number. Range checks catch only nonsense; reconciliation catches wrong-but-plausible. You need both.

## 3. Reconcile against an independent path
A test that recomputes the number with the same SQL proves nothing. Good reference sources:
- The **raw files** or the source system (here: pandas on `orders.csv`).
- **Finance's ledger** or the payment provider's settlement report (the number the CFO trusts).
- **Last month's signed-off report**: history shouldn't change unless a restatement was announced.

Allow a stated tolerance where sources legitimately differ (timezones, late refunds), and write down *why*.

## 4. Where the checks run
```
ingest → transform (dbt tests) → build gold → dashboard checks → refresh BI dataset → warm cache → notify
                                                   │ fail
                                                   └→ keep yesterday's dashboard, show a banner, page the owner
```
- Fail **closed**: if checks fail, don't publish. Show yesterday's numbers with a "data delayed" banner rather than wrong numbers.
- The freshness banner on the dashboard ([lesson 08](08-dashboard-design.md)) is the user-facing half of check 3.
- dbt tests (Ch 17) and Great Expectations / Soda (Ch 20) test *tables*; these checks test the *numbers people see*. Keep both.

## 5. Other checks worth adding in real life
| Check | Example |
|---|---|
| Day-over-day anomaly | Revenue moved more than 3σ from the trailing 28-day mean → warn, don't block |
| Metric definition drift | A hash of each metric's SQL; alert when it changes without a changelog entry |
| Visual regression | Screenshot the dashboard after deploy and diff it (Playwright) |
| Access tests | Each RLS role sees exactly its rows ([lesson 12](12-security-rls-governance-embedded.md)) |
| Usage | Dashboards nobody opened in 90 days → archive |

The tests in [project/tests/test_dashboard_and_reports.py](project/tests/test_dashboard_and_reports.py) run checks pass/fail, city sums equal "All", and RLS in CI.

## Check yourself
1. Why didn't the sanity check fail when revenue was inflated by 3%?
2. Why must reconciliation use a different code path?
3. Checks fail at 6 AM. What does the CEO see at 9 AM?

---

**Next:** [11: Scheduled Reports and Delivery](11-scheduled-reports-and-delivery.md)

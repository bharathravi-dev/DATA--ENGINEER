# 14: Exercises

Work on the gold model (`python gold/build_gold.py` first). Exercises 1–9 have code-checked answers in [project/solutions/solutions.py](project/solutions/solutions.py); exercise 10 is a written design. Try each before you look.

| # | Level | Exercise | Lesson |
|---|---|---|---|
| 1 | 🟢 | Compute November AOV by city **correctly**, and also the wrong way (average of daily AOVs). How big is the gap? | 02, 04 |
| 2 | 🟢 | Week-over-week net revenue by city for the week of 2026-11-02. Which city fell? | 02 |
| 3 | 🟡 | Build `agg_weekly_cuisine` (week × cuisine) with only additive columns. Show AOV and cancellation rate by cuisine from it, equal to the fact table. | 03, 09 |
| 4 | 🟡 | Join `fct_orders` to `fct_sessions` on `user_key` and sum revenue. Explain the result and fix it. | 03 |
| 5 | 🟢 | Write `is_fresh(now, max_lag_hours)`. Is the data fresh at 2026-11-15 00:05? At 2026-11-17 09:00? | 10 |
| 6 | 🟡 | Add a `west.manager` who may see Pune. Prove: asks for Pune + Bengaluru → Pune only; asks nothing → Pune; asks Chennai → no rows. | 12 |
| 7 | 🟡 | Add `refunded_orders` and `refund_rate` to the semantic layer **without editing `metrics.yml`**. Check against pandas. | 04 |
| 8 | 🔴 | Flag days whose net revenue is more than 3σ from the trailing 28-day mean, in SQL window functions. Prove it equals a pandas rolling version. Are the flags real problems? | 10 |
| 9 | 🟢 | Write an Excel Summary with a live `=B2/C2-1` change cell formatted as a percentage. Read it back to prove it's a formula. | 11 |
| 10 | 🔴 | Design a dashboard for **restaurant partners** inside the FoodRun partner app: KPIs, grain, refresh, RLS, embedding, cost at 50,000 partners. | 08, 09, 12 |

## Quick questions (no code)
11. A VP asks for "average delivery time". Which three questions do you ask before you build it?
12. Power BI import, DirectQuery or Direct Lake for a 2-billion-row Fabric lakehouse fact refreshed every 15 minutes? Why?
13. Your dashboard and finance's report differ by 0.4%. List four likely causes.
14. A dashboard has 34 visuals and takes 40 s. What do you do first?
15. Name two ways RLS can silently show *all* rows.

---

**Next:** [15: Solutions](15-solutions.md)

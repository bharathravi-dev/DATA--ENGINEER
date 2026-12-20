# 05: Product-Analytics SQL (DAU, Retention, Funnels, Cohorts, A/B)

> Product companies ask SQL about **users and behaviour**, not just orders. They don't test new syntax. They test whether you can turn "what % of new users come back on day 7?" into the right grain, the right join and the right denominator. This lesson covers the 8 patterns behind almost every such question, with 21 problems on FoodRun app data.

**Code:** [project/analytics/problems.py](project/analytics/problems.py) has each problem with a DuckDB answer and an independent pandas answer. [project/tests/test_analytics.py](project/tests/test_analytics.py) checks that the two agree on every problem. Data: `python project/data/make_data.py` writes 1,500 users, about 37k events, 2,176 orders and a 50/50 experiment.

---

## 1. The data
| Table | Grain | Columns |
|---|---|---|
| `users` | one row per user | `user_id, signup_date, city, platform` |
| `events` | one row per app event | `user_id, session_id, event_time, event, platform, channel` |
| `orders` | one row per order | `order_id, user_id, restaurant_id, city, order_time, amount, delivery_minutes` |
| `assignments` | one row per user per experiment | `user_id, experiment, variant` |

Events follow the funnel `app_open → search → view_restaurant → add_to_cart → checkout → order_placed`.

## 2. The 8 patterns
| # | Pattern | The trick | Problems |
|---|---|---|---|
| 1 | **Active users** | Reduce to `DISTINCT (user, day)` first; every activity metric starts there | P01–P04 |
| 2 | **Rolling distinct counts** | Distinct counts can't be summed. Join each day to the activity in its window | P02, P03 |
| 3 | **Cohort retention** | Cohort = signup period; *day N* = activity on `signup + N`; denominator = cohort size | P05, P06 |
| 4 | **Funnels** | One row per session with the first time of each step; count step *k* only if steps 1..k are in order | P07, P08 |
| 5 | **Time-to-event** | First event per user (`MIN`), then a difference; use the **median**, not the mean | P09, P21 |
| 6 | **Gaps and islands** | `day - ROW_NUMBER()` is constant within a run of consecutive days | P10 |
| 7 | **Period-over-period** | A calendar spine fills missing days; `LAG` for previous period | P11, P12 |
| 8 | **Lifecycle and attribution** | Set logic across months; ASOF join for "latest touch before" | P15, P16 |

Plus rankings (P13), repeat rate (P14), A/B test reading (P17), cohort AOV (P18), Pareto share (P19) and session stats (P20).

## 3. Worked examples

### Rolling 30-day MAU (pattern 2)
```sql
WITH act  AS (SELECT DISTINCT user_id, CAST(event_time AS DATE) AS d FROM events),
     days AS (SELECT DISTINCT d FROM act)
SELECT days.d AS day, COUNT(DISTINCT act.user_id) AS mau
FROM days JOIN act ON act.d > days.d - INTERVAL 30 DAY AND act.d <= days.d
GROUP BY 1;
```
**Say out loud:** "You can't add up daily distinct counts, because the same user is counted on many days. At scale I'd keep a daily table of active users, or a HyperLogLog sketch per day, since sketches can be merged."

### D1/D7 retention (pattern 3)
```sql
SELECT u.signup_date, COUNT(*) AS cohort_size,
       ROUND(100.0 * COUNT(a1.user_id) / COUNT(*), 2) AS d1_pct,
       ROUND(100.0 * COUNT(a7.user_id) / COUNT(*), 2) AS d7_pct
FROM users u
LEFT JOIN act a1 ON a1.user_id = u.user_id AND a1.d = u.signup_date + 1
LEFT JOIN act a7 ON a7.user_id = u.user_id AND a7.d = u.signup_date + 7
WHERE u.signup_date + 7 <= (SELECT MAX(d) FROM act)      -- only cohorts old enough
GROUP BY 1;
```
Traps: using `INNER JOIN` (drops non-returners, so retention reads 100%), and including cohorts too young to have a day 7.

### Strict funnel (pattern 4), real output
```
step_no  step              sessions  pct_of_top  pct_of_prev
1        app_open             12450      100.00       100.00
2        search                9997       80.30        80.30
3        view_restaurant       7070       56.79        70.72
4        add_to_cart           3224       25.90        45.60   ← biggest drop: menu → cart
5        checkout              2459       19.75        76.27
6        order_placed          2176       17.48        88.49
```
The SQL pivots to one row per session (`MIN(event_time) FILTER (WHERE event = …)`) and then counts `t1 <= t2 AND t2 <= t3 …`. A "loose" funnel counts any session that has the event at all. Ask which one they want.

### Gaps and islands (pattern 6)
```sql
WITH d AS (SELECT DISTINCT user_id, CAST(order_time AS DATE) AS day FROM orders),
     g AS (SELECT user_id, day,
                  day - CAST(ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY day) AS INTEGER) AS grp
           FROM d)
SELECT user_id, MIN(day) AS streak_start, COUNT(*) AS streak_days
FROM g GROUP BY user_id, grp HAVING COUNT(*) >= 3;
```
Days 5, 6, 7 minus row numbers 1, 2, 3 all give "day 4", so they fall into one group.

### Last-touch attribution with an ASOF join (pattern 8)
```sql
SELECT s.channel, COUNT(*) AS orders, ROUND(SUM(o.amount), 2) AS revenue
FROM orders o ASOF JOIN sessions s
  ON o.user_id = s.user_id AND o.order_time >= s.start
GROUP BY 1;
```
`ASOF JOIN` (DuckDB, Snowflake `MATCH_CONDITION`, pandas `merge_asof`) picks the **latest** matching row. Without it, write `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY s.start DESC) = 1` over a range join. Watch out for **ties**: two sessions starting at the same second make the answer arbitrary. The data generator avoids this on purpose.

### Reading the A/B test (P17)
```
variant  checkout_sessions  order_sessions  conversion_pct
A                     1222            1035           84.70
B                     1237            1141           92.24
```
`two_proportion_z(1035, 1222, 1141, 1237)` → z ≈ 5.86, p ≈ 5e-9, so the lift is real. Before claiming that: check the split is about 50/50 (sample ratio mismatch), confirm the metric was chosen **before** the test, and check guardrails (delivery time, cancellations).

## 4. Denominators: the most common wrong answer
| Question | Right denominator | Common mistake |
|---|---|---|
| Retention day 7 | All users in the cohort | Only users active at some point |
| Conversion | Sessions (or users) that reached the *start* step | All sessions in the table |
| Repeat rate | Users with ≥ 1 order | All users |
| Stickiness | MAU on that day | Total users ever |

Always say the denominator out loud before writing the query.

## 5. The 21 problems
| ID | Problem | Pattern |
|---|---|---|
| P01 | Daily active users | 1 |
| P02 | Rolling 30-day MAU | 2 |
| P03 | Stickiness DAU/MAU | 2 |
| P04 | New vs returning users per day | 1 |
| P05 | D1 and D7 retention by signup day | 3 |
| P06 | Weekly cohort retention matrix | 3 |
| P07 | Strict ordered funnel | 4 |
| P08 | Conversion by platform | 4 |
| P09 | Median hours to first order per city | 5 |
| P10 | Ordered 3+ days in a row | 6 |
| P11 | Rolling 7-day revenue with zero days filled | 7 |
| P12 | Week-over-week revenue growth | 7 |
| P13 | Top 3 restaurants per city | ranking |
| P14 | Repeat purchase within 30 days | 5 |
| P15 | Monthly lifecycle: new, retained, resurrected, churned | 8 |
| P16 | Last-touch channel attribution | 8 |
| P17 | A/B test conversion per variant | 4 + stats |
| P18 | AOV by signup cohort | 3 |
| P19 | Revenue share of top 20% customers | ranking |
| P20 | Sessions per platform: count, length, per user | 1 |
| P21 | p50 and p90 delivery minutes per city | 5 |

**How to practise:** `python analytics/practice.py prompt P05` shows the prompt. Write your SQL in a file, time yourself at 10 minutes, then run `python analytics/practice.py check P05 my_p05.sql`. It runs your query and compares the rows with the reference answer. `answer P05` shows the stored SQL. Lesson 06 adds the "why did it change?" questions that usually follow.

## Check yourself
1. Why can't you compute MAU by summing DAU?
2. Write the retention query's join condition for day 7. Why `LEFT JOIN`?
3. What makes `day - ROW_NUMBER()` work for streaks?
4. What do you check before trusting an A/B result?

---

**Next:** [06: Metric Diagnosis ("Orders Dropped 12%: Why?")](06-metric-diagnosis.md)

# 15: Solutions

Run `python solutions/solutions.py` from `project/`. Every answer is computed one way and checked against a second, independent way. Full output: [project/results/solutions_output.txt](project/results/solutions_output.txt).
```
Summary: 9 of 9 exercises check out
```

## 1. AOV: ratio of sums, not average of ratios
```sql
SELECT r.city, ROUND(SUM(amount) / COUNT(*), 2) AS aov_right
FROM fct_orders o JOIN dim_date d USING (date_key) JOIN dim_restaurant r USING (restaurant_key)
WHERE status = 'delivered' AND d.month = 11 GROUP BY 1;
```
```
     city  aov_right  aov_avg_of_days
Bengaluru     534.39           529.64
  Chennai     494.56           487.35
Hyderabad     500.09           499.68
     Pune     486.79           481.19
```
The wrong way gives every day equal weight, so a quiet day with 3 orders counts as much as a busy day with 30. Chennai is off by ₹7. The semantic layer's `aov` matches the right column because it divides after aggregating.

## 2. Week-over-week by city
```
     city  this_week  last_week  wow_pct
Hyderabad   38523.15   40339.07     -4.5
Bengaluru   36394.51   34685.26      4.9
     Pune   29370.54   23218.21     26.5
  Chennai   29507.53   16759.17     76.1
```
Hyderabad fell 4.5% while the total rose 16.3%. That's the "weakest city" line in the Monday email. Use `FILTER (WHERE …)` to pivot two weeks in one pass.

## 3. Weekly × cuisine rollup
Store `net_revenue`, `delivered_orders`, `all_orders`, `cancelled_orders`: all additive. Then `SUM(net_revenue) / SUM(delivered_orders)` gives AOV at any coarser grain, equal to the fact table to the paisa. Storing `aov` in the rollup would force an average of averages (exercise 1's bug).

## 4. Fan-out
```
fanned-out revenue 13,292,656.73  vs  correct 1,048,616.93
```
A user with 3 orders and 10 sessions produces 30 joined rows, so each order is counted 10 times. Fix: aggregate each fact to the join key first, then join (or never join two facts directly; join each to shared dimensions). The semantic layer does this with one CTE per entity.

## 5. Freshness
```
Nov 15 00:05 -> fresh=True lag=2.0 h;  Nov 17 09:00 -> fresh=False lag=58.9 h
```
26 h = a daily load plus 2 h of slack. On a stale result: keep showing the data, but with a red banner, and alert the owner.

## 6. RLS
```
asked [Pune, Bengaluru] -> ['Pune']; asked nothing -> ['Pune']; asked Chennai -> ['__no_access__']
```
The semantic-layer query with the filter returns only the Pune row. "Asked nothing" defaults to the allowed list, not to "everything".

## 7. A new metric without touching the shared file
Load `metrics.yml`, add two entries, write a temp YAML and build `Layer(path)`:
```yaml
refunded_orders: {entity: orders, agg: count, filter: "status = 'refunded'"}
refund_rate:     {entity: orders, ratio: [refunded_orders, all_orders]}
```
```
     city  refunded_orders  all_orders  refund_rate
Bengaluru               12         579       0.0207
  Chennai                8         520       0.0154
Hyderabad               14         573       0.0244
     Pune               10         504       0.0198
```
In a real team you'd open a pull request to `metrics.yml` with the owner's review. The point is that one definition change flows to every dashboard.

## 8. 3σ anomalies
```sql
SELECT date, rev, AVG(rev) OVER w AS mean28, STDDEV_SAMP(rev) OVER w AS sd28
FROM d WINDOW w AS (ORDER BY date ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING)
```
```
      date      rev   mean28    z
2026-09-11 10110.90  4362.32 3.71
2026-09-13 14533.80  5009.21 4.31
2026-10-08 21387.29 12170.46 3.03
```
The window must end at `1 PRECEDING` so today isn't in its own baseline. The flags are **not** problems: FoodRun is growing fast in September, so the trailing mean lags. Lessons: use a longer history, compare with the same weekday, or model the trend; and make anomaly checks *warn*, not block.

## 9. Excel formulas
```
D2 = '=B2/C2-1', format 0.0%, value Excel will show = 16.3%
```
openpyxl writes the formula; Excel computes it when the file opens. Finance can audit it.

## 10. Restaurant-partner dashboard (design)
| Decision | Answer |
|---|---|
| KPIs | Net sales, orders, AOV, cancellation rate (theirs), avg prep time, rating; each vs last week and vs city median |
| Grain | `agg_daily_restaurant` (day × restaurant), plus hourly for "today" |
| Refresh | Daily rollup at 06:00 IST; "today" tile from a streaming aggregate every 5 min (Ch 14) |
| Security | Backend maps the signed-in partner to `restaurant_id`; every query filtered server-side; tenant id never comes from the browser |
| Embedding | Signed embed (Looker/Power BI Embedded/Superset guest token) or your own API over the semantic layer + charts |
| Cost at 50k partners | Daily rollup ≈ 50k rows/day, tiny. Serve from a cache keyed by `(restaurant_id, date range)`; invalidate after each load. Never hit the raw fact per page view. Real-time tile from Pinot/ClickHouse or a key-value store |
| Privacy | City median only when ≥ 5 restaurants, so no single competitor is exposed |

## Quick answers
11. Mean or median (or p90)? From order placed or from pickup to delivered? Include cancelled? Which grain and which time zone?
12. **Direct Lake**: reads Delta files in OneLake without import, near-import speed, no full refresh every 15 min. Import would refresh too much; DirectQuery would be slow at 2B rows without aggregations.
13. Different definitions (gross vs net, refunds), time zone of the day boundary, late-arriving refunds and status changes, different snapshot times, currency rounding, filters (test orders, internal accounts).
14. Measure with Performance Analyzer: find the slow visuals. Usually split the page, replace detail queries with a rollup, and remove high-cardinality slicers.
15. "No filter means no restriction" when a user has no mapping; RLS defined in the warehouse but the BI tool imports a copy (or uses a service account) so the policy doesn't apply.

---

**Next:** [16: Interview Questions](16-interview-questions.md)

# 10: Serving: the Operations Dashboard

> The last task turns marts into a page people read at 06:30. It shows the business numbers and, just as important, whether those numbers can be trusted today.

**Code:** [project/dashboard/build_dashboard.py](project/dashboard/build_dashboard.py). Output: `results/foodrun_ops_dashboard.html` (self-contained; open it in a browser).

---

## 1. What's on it
| Panel | Source | Why it's there |
|---|---|---|
| 6 KPI tiles vs the day before | `agg_daily_city`, `agg_funnel_daily` | Net revenue, delivered orders, AOV, cancellation rate, average rating, session conversion |
| Daily net revenue | `agg_daily_city` | Trend; is today normal? |
| Net revenue by city | `agg_daily_city` | Where it came from |
| Checkout funnel | `agg_funnel_daily` | Where sessions drop off |
| Average rating by cuisine | `fct_orders` | Quality signal from the API source |
| **Data checks** | `ops.dq_results` | Today's gate results with ✓/✕ and the detail |
| **Pipeline run** | `lake/_runs/*.jsonl` | Seconds per task; spot a slow day |

The shipped `results/foodrun_ops_dashboard.html` shows the last run, business day 2026-12-09 (from the Airflow test): net revenue ₹85,834 (−4.3% vs Dec 8), 138 delivered orders, AOV ₹622, cancellations 2.8% (down from 7.4%, shown green), rating 3.94 ★, conversion 16.7%.

Conversion is 16.7% (1 in 6) every single day. That is not a bug in the dashboard: the simulator writes exactly 5 drop-off sessions per order. A metric that never moves is a classic hint that a source is synthetic or stuck, so in a real platform add a check for it (exercise idea: alert when a KPI has zero variance for 7 days).

## 2. Design choices (Ch 30)
- KPIs first with the comparison and direction; "better" is green whatever the direction (cancellations down = good).
- One series per line chart, no legend needed; bars start at zero; every chart has a **table view**.
- Light and dark mode; no external scripts or fonts, so it works offline and in an email attachment.
- The freshness note (newest order, build time) sits at the top right.

## 3. Swap in a BI tool
| Tool | Point it at |
|---|---|
| Power BI / Tableau | DuckDB via ODBC, or the marts exported to Parquet; in the cloud, the warehouse tables |
| Superset / Metabase | DuckDB (duckdb-engine) or Postgres |
| Streamlit | `duckdb.connect('warehouse/foodrun.duckdb', read_only=True)` |
Keep the rule from Ch 30: the dashboard reads marts and metric definitions; it never re-implements business logic.

## Check yourself
1. Why put data-check results on a business dashboard?
2. Which panel would show a broken app release first?
3. What changes if the dashboard must refresh every 5 minutes?

---

**Next:** [11: Testing and CI/CD](11-testing-and-ci-cd.md)

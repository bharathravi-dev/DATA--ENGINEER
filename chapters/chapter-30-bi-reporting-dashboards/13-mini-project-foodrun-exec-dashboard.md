# 13: Mini Project: FoodRun Executive Dashboard

> Build what a data engineer actually ships when leadership asks for "a dashboard": a governed gold model, a semantic layer, a fast, tested dashboard with row-level security, and a Monday report that agrees with it to the paisa.

**Code:** everything under [project/](project/). One command runs it all: `./run_local.sh`.

---

## 1. The brief
> "Every Monday I want to see last week's revenue, orders, AOV, cancellations, late deliveries and conversion, by city, compared with the week before. City managers should see only their cities. Finance wants the numbers in Excel."
> (FoodRun COO)

## 2. What you build
```
data/make_data.py ─→ gold/build_gold.py ─→ metrics/metrics.yml + semantic.py
   (raw CSVs)        (star schema + rollup)        (one definition per metric)
                                                │
          ┌───────────────────┬─────────────────┼──────────────────┬───────────────────┐
          ▼                   ▼                 ▼                  ▼                   ▼
 dashboard/build_dashboard  dashboard/app.py  dashboard/checks  reports/excel+pdf  reports/deliver
 (static HTML, JS/SVG)      (Streamlit + RLS) (5 checks)        (finance, leaders) (email + Slack)
```

| Step | File | Lesson |
|---|---|---|
| 1. Pick 6 KPIs, define each with its owner and grain | `metrics/metrics.yml` | 02 |
| 2. Star schema: `dim_date`, `dim_user`, `dim_restaurant`, `fct_orders`, `fct_sessions`, `agg_daily_city` | `gold/build_gold.py` | 03 |
| 3. Semantic layer that compiles metric requests to SQL | `metrics/semantic.py` | 04 |
| 4. DAX equivalents of 8 measures, checked in SQL | `labs/lab_05_dax_equivalents.py` | 05 |
| 5. The dashboard: KPI row with WoW, trend, conversion by platform, cuisine bars, funnel, table views, dark mode, freshness banner | `dashboard/build_dashboard.py` | 08 |
| 6. Rollup + cache + incremental refresh on 10M rows | `perf/perf_lab.py` | 09 |
| 7. Five checks that block a bad refresh | `dashboard/checks.py` | 10 |
| 8. Excel + PDF + email + Slack | `reports/` | 11 |
| 9. RLS for four viewers, deny by default | `dashboard/rls.py`, `dashboard/app.py` | 12 |

## 3. Run it
```bash
cd project
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
./run_local.sh                     # about a minute; outputs land in results/
open results/foodrun_exec_dashboard.html
streamlit run dashboard/app.py     # the interactive version with the viewer picker
```

## 4. Expected numbers (week of 2026-11-02 vs 2026-10-26, all cities)
| KPI | This week | Last week |
|---|---|---|
| Net revenue | ₹133,795.73 | ₹115,001.71 |
| Orders (delivered) | 277 | 228 |
| AOV | ₹495.54 | ₹515.70 |
| Cancellation rate | 6.73% | 5.39% |
| Late deliveries (> 60 min) | 16.30% | 14.35% |
| Session conversion | 19.21% | 17.08% |

The story in one line: **revenue is up 16% on more orders, but AOV fell and cancellations and late deliveries rose, so growth is straining delivery.** A good dashboard makes that visible in five seconds.

## 5. Acceptance checklist
- [ ] All 18 tests pass (`pytest tests`)
- [ ] `dashboard/checks.py` prints 5 PASS; `--break` prints 3 FAIL
- [ ] The dashboard's net revenue equals the Excel Summary and the email body (₹133,796)
- [ ] City tiles add up to "All" for every additive KPI
- [ ] The Pune manager sees only Pune in the Streamlit app; the new joiner sees nothing
- [ ] The rollup answers the 8 tiles at least 10× faster than the raw table with identical numbers
- [ ] Every chart has a table view, and the page works in dark mode
- [ ] No secret is in code: delivery reads SMTP and Slack settings from the environment

## 6. Stretch goals
1. Add a **restaurant-partner** view: one partner sees only their restaurant (embedded analytics, lesson 12).
2. Rebuild the semantic model in **Power BI Desktop** with [bi_tools/powerbi/README.md](project/bi_tools/powerbi/README.md) and check your DAX against lab 05.
3. Run **Superset** with [bi_tools/superset/docker-compose.md](project/bi_tools/superset/docker-compose.md) on the gold DuckDB file.
4. Move the gold model to **dbt** (Ch 17) and the metrics to MetricFlow; keep `checks.py` as the gate.
5. Schedule the whole thing in **Airflow** (Ch 16): build gold → checks → reports → deliver.

## 7. Put it on your resume
- "Built a governed executive dashboard on a star schema and a YAML semantic layer: one definition per KPI, reconciled to source on every refresh, 61× faster tiles through daily rollups and caching."
- "Automated weekly Excel/PDF reporting with email and Slack delivery gated by data-quality checks; added row-level security for city managers (deny by default)."

---

**Next:** [14: Exercises](14-exercises.md)

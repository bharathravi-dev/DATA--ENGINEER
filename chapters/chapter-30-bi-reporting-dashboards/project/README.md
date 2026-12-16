# Chapter 30 project: FoodRun BI, reporting and dashboards

Everything runs locally on DuckDB. No cloud account or BI licence needed.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./run_local.sh                     # about 20-60 seconds; outputs in results/
open results/foodrun_exec_dashboard.html
streamlit run dashboard/app.py     # interactive version with row-level security
```

| Folder | What's in it | Lesson |
|---|---|---|
| `data/make_data.py` | Seeded FoodRun raw data (users, restaurants, events, orders) | 01 |
| `gold/build_gold.py` | Star schema + `agg_daily_city` rollup in `gold/foodrun_gold.duckdb` | 03 |
| `metrics/metrics.yml`, `metrics/semantic.py` | The semantic layer: metrics defined once, compiled to SQL | 04 |
| `labs/lab_05_dax_equivalents.py` | 8 DAX measures with SQL that gives the same numbers | 05 |
| `bi_tools/` | Power BI guide, LookML model, Superset compose guide (not run here) | 05–07 |
| `dashboard/build_dashboard.py` | Self-contained HTML/SVG executive dashboard | 08 |
| `perf/perf_lab.py` | 10M rows: raw vs rollup vs cache, incremental refresh | 09 |
| `dashboard/checks.py` | Five checks on the dashboard's numbers (`--break` to see failures) | 10 |
| `reports/` | Excel and PDF weekly reports, email + Slack delivery | 11 |
| `dashboard/rls.py`, `dashboard/app.py` | Row-level security and the Streamlit app | 12 |
| `solutions/solutions.py` | Code-checked answers to exercises 1–9 | 15 |
| `tests/` | 18 pytest tests | all |
| `results/` | Saved outputs from the last run | |

Delivery in production reads `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` and `SLACK_WEBHOOK_URL` from the environment. `--local` uses built-in stand-ins.

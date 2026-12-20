# Chapter 30: BI, Reporting & Dashboards

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md) (serving layer). Added after the [course gap report](../../COURSE_GAP_REPORT.md).
> Previous: [Chapter 29: Interview Playbook](../chapter-29-interview-playbook/README.md) · Next: [Chapter 31: End-to-end Capstone](../chapter-31-end-to-end-capstone/README.md)
>
> **Before you start:** Start after Ch 17 (and Ch 4 for star schemas). Runs locally on DuckDB with pandas, PyYAML, openpyxl, matplotlib and Streamlit; no cloud or BI licence.

## Why this chapter matters
- Every pipeline in this course ends at a person reading a number. If the number is slow, stale, wrong or visible to the wrong person, the pipeline failed, however good the Spark code was.
- Data engineers own most of what makes BI work: the **model** (star schema, rollups), the **metric definitions** (semantic layer), **performance**, **tests on the numbers**, **scheduled reports** and **row-level security**.
- Interviews ask it: "two dashboards disagree", "the dashboard is slow", "implement RLS", "Import vs DirectQuery" and "design embedded analytics" come up for DE, analytics-engineer and architect roles.

## How this chapter is organised
Lessons 01–04 cover where BI fits, KPI design, modeling for BI and the semantic layer (you build one in YAML + Python). 05–07 cover the tools: Power BI (with DAX checked against SQL), Tableau and Looker, and open-source/platform-native BI. 08–12 are the engineering: dashboard design, performance on 10M rows, tests on dashboard numbers, scheduled Excel/PDF/email/Slack reports, and RLS, governance and embedding. The mini project ties it together into the FoodRun executive dashboard.

| File | What you'll learn | Time |
|---|---|---|
| [01-where-bi-fits.md](01-where-bi-fits.md) ⭐ | The serving layer, the 2026 tool landscape, how tools get data | 30 min |
| [02-kpi-and-metric-design.md](02-kpi-and-metric-design.md) ⭐⭐ | KPI definitions, ratio and distinct-count traps | 45 min |
| [03-modeling-for-bi.md](03-modeling-for-bi.md) ⭐⭐⭐ | Star schema, date dimension, rollups, fan-out | 1 hr |
| [04-semantic-layer.md](04-semantic-layer.md) ⭐⭐⭐ | Define a metric once; build a semantic layer | 1.5 hrs |
| [05-power-bi-for-data-engineers.md](05-power-bi-for-data-engineers.md) ⭐⭐ | Storage modes, model rules, DAX vs SQL lab | 1.5 hrs |
| [06-tableau-and-looker.md](06-tableau-and-looker.md) ⭐⭐ | Extracts, LODs, LookML explores | 1 hr |
| [07-open-source-and-platform-bi.md](07-open-source-and-platform-bi.md) ⭐ | Superset, Metabase, Streamlit, Databricks/Snowflake/Fabric BI | 45 min |
| [08-dashboard-design.md](08-dashboard-design.md) ⭐⭐ | Layout, charts, color, accessibility, freshness | 1 hr |
| [09-dashboard-performance.md](09-dashboard-performance.md) ⭐⭐⭐ | Rollups (61×), caching, incremental refresh (30×) | 1 hr |
| [10-testing-dashboard-numbers.md](10-testing-dashboard-numbers.md) ⭐⭐⭐ | Reconcile, parity, freshness, sanity, completeness | 45 min |
| [11-scheduled-reports-and-delivery.md](11-scheduled-reports-and-delivery.md) ⭐⭐ | Excel, PDF, email, Slack, scheduling | 45 min |
| [12-security-rls-governance-embedded.md](12-security-rls-governance-embedded.md) ⭐⭐⭐ | RLS, masking, certified datasets, embedded analytics | 1 hr |
| [13-mini-project-foodrun-exec-dashboard.md](13-mini-project-foodrun-exec-dashboard.md) ⭐⭐⭐ | **Mini project:** the FoodRun executive dashboard, end to end | 4–6 hrs |
| [14-exercises.md](14-exercises.md) | 10 exercises + 5 quick questions | |
| [15-solutions.md](15-solutions.md) | Solutions (9 checked by code) | |
| [16-interview-questions.md](16-interview-questions.md) | 35 questions | |
| [17-practice-plan-and-checklist.md](17-practice-plan-and-checklist.md) | 2-week plan and checklist | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` (DuckDB, pandas, PyYAML, openpyxl, matplotlib, Streamlit, aiosmtpd, pytest).
2. `./run_local.sh` makes the data, builds the gold model, runs all 18 tests, builds the dashboard, runs the checks, writes the Excel and PDF reports, delivers them to local email/Slack stand-ins, runs the 10M-row performance lab, the DAX lab and the solutions (about a minute; outputs in `results/`).
3. Open `results/foodrun_exec_dashboard.html` in a browser, and run `streamlit run dashboard/app.py` for the version with row-level security.

**Not run here:** the Power BI, Looker and Superset files in `project/bi_tools/` are guides and model files for those tools (Power BI Desktop needs Windows; Looker needs a licence; Superset needs Docker). The numbers to match are in lab 05 and lesson 13.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 1: window functions and aggregation | Ch 31: the capstone ends in this dashboard |
| Ch 4: dimensional modeling and SCDs | Ch 32–34: Snowflake, GCP (Looker/BigQuery BI Engine), Fabric (Power BI Direct Lake) |
| Ch 16: Airflow schedules the reports | Ch 36: natural-language BI on the semantic layer |
| Ch 17: dbt models and MetricFlow | |
| Ch 20: data quality checks on tables | |
| Ch 29: "numbers disagree" and metric diagnosis | |

## Key references
| Resource | Why |
|---|---|
| [Power BI: star schema guidance](https://learn.microsoft.com/power-bi/guidance/star-schema) | Lesson 03, 05 |
| [Power BI: Direct Lake overview](https://learn.microsoft.com/fabric/fundamentals/direct-lake-overview) | Lesson 05 storage modes |
| [DAX guide](https://dax.guide/) | Lesson 05 functions |
| [Tableau LOD expressions](https://help.tableau.com/current/pro/desktop/en-us/calculations_calculatedfields_lod.htm) | Lesson 06 |
| [LookML terms and concepts](https://cloud.google.com/looker/docs/lookml-terms-and-concepts) | Lesson 06 |
| [dbt Semantic Layer / MetricFlow](https://docs.getdbt.com/docs/use-dbt-semantic-layer/dbt-sl) | Lesson 04 |
| [Unity Catalog row filters and column masks](https://docs.databricks.com/aws/en/tables/row-and-column-filters) | Lesson 12 |
| [Snowflake row access policies](https://docs.snowflake.com/en/user-guide/security-row-intro) | Lesson 12 |
| [Storytelling with Data](https://www.storytellingwithdata.com/books), Cole Nussbaumer Knaflic | Lesson 08 |

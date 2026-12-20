# 17: Practice Plan and Checklist

## 2-week plan
| Days | Do | Done when |
|---|---|---|
| 1–2 | Lessons 01–03; run `gold/build_gold.py`, explore the star schema in DuckDB | You can draw the schema and say each table's grain |
| 3–4 | Lesson 04; read `semantic.py`; exercises 1, 3, 7 | You can add a metric and explain the compiled SQL |
| 5–6 | Lessons 05–07; lab 05 (DAX); install Power BI Desktop (Windows) or Superset (Docker) and rebuild 3 KPIs | Your tool shows the same numbers as lab 05 |
| 7–8 | Lessons 08–09; open the dashboard, try dark mode and city filter; run `perf/perf_lab.py` | You can explain the 61× and 30× results |
| 9–10 | Lessons 10–12; exercises 4, 5, 6, 8, 9; break the checks on purpose | `checks.py --break` fails for reasons you can explain |
| 11–12 | Mini project (lesson 13), all acceptance items | All 18 tests pass, Excel = dashboard = email |
| 13–14 | Exercise 10 design, quick questions 11–15, interview questions 1–35 aloud | You can answer Q8, Q22, Q31 and Q34 in 2 minutes each |

## Roadmap checklist
- [ ] I can define a KPI with owner, grain, filters, time zone and target
- [ ] I can design a star schema and a rollup for a dashboard, with only additive columns
- [ ] I can explain fan-out and fix it
- [ ] I can build and extend a semantic layer, and say why ratios are computed after aggregation
- [ ] I can compare Power BI storage modes and write basic DAX (CALCULATE, time intelligence, RANKX)
- [ ] I can explain Tableau LODs and LookML explores
- [ ] I can pick between Power BI, Tableau, Looker, Superset/Metabase and platform-native BI for a given team
- [ ] I can lay out a dashboard people read in five seconds, accessible in dark mode
- [ ] I can make a slow dashboard fast with rollups, caching and incremental refresh
- [ ] I run reconciliation, parity, freshness, sanity and completeness checks after every refresh
- [ ] I can automate Excel/PDF reports and email/Slack delivery with secrets outside code
- [ ] I can implement deny-by-default RLS in a BI tool and in the warehouse
- [ ] I can design embedded analytics for many tenants
- [ ] I finished the mini project and can describe it as a resume bullet

---

**Next chapter:** [Chapter 31: End-to-end Capstone: the FoodRun Orders Platform](../chapter-31-end-to-end-capstone/README.md)

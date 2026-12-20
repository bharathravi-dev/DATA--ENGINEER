# 05: Power BI for Data Engineers

> Power BI is the BI tool you're most likely to meet in Indian MNC, GCC and services projects, usually on Azure and increasingly inside Microsoft Fabric. A data engineer isn't expected to design every visual, but is expected to deliver a model that's correct and fast, choose the storage mode, write core DAX, set up refresh and security, and deploy it properly.

**Code:** [project/labs/lab_05_dax_equivalents.py](project/labs/lab_05_dax_equivalents.py) shows 8 DAX measures with SQL that returns the same number on the FoodRun star schema. [project/bi_tools/powerbi/README.md](project/bi_tools/powerbi/README.md) has the steps to build the model in Power BI Desktop. ⚠️ The DAX itself is NOT RUN here: Power BI Desktop is Windows-only. The SQL is run.

---

## 1. Storage modes
| Mode | What happens | Use when | Watch out |
|---|---|---|---|
| **Import** | Data compressed into the in-memory VertiPaq engine; refreshed on schedule | Default; most models under the size limit; fastest visuals | Freshness = last refresh; model size per capacity; refresh time |
| **DirectQuery** | Every visual sends SQL to the source | Data too big or must be near-live; source is a fast warehouse | Each click costs warehouse compute; slow sources mean slow reports; some DAX is limited |
| **Direct Lake** (Fabric) | Reads Delta tables in OneLake straight into VertiPaq, no import copy | Fabric lakehouse/warehouse data; big and fresh | Falls back to DirectQuery in some cases; needs V-Order-friendly Delta and Fabric capacity |
| **Composite / Dual** | Mix: dims imported, big fact DirectQuery, plus aggregations | Large facts with common summary queries | Relationship limits across modes |

**Interview answer:** "Import by default for speed. DirectQuery when the data is too large or must be live, and only on a warehouse that can handle the query load. On Fabric, Direct Lake gives near-import speed without the copy. For big facts I'd add an aggregation table so most visuals never touch the detail."

## 2. Power Query (M) and query folding
Power Query is the ETL step inside Power BI. **Query folding** means Power Query turns your steps into one SQL query that runs at the source. Steps that can't fold (some custom columns, merges across sources) pull all the rows into Power BI first.
- Keep heavy transformations in the warehouse or lakehouse (dbt, Spark), not in Power Query.
- Check folding: right-click a step → *View Native Query*. If it's greyed out, folding stopped there.
- Incremental refresh **requires** folding on the date filter.

## 3. DAX essentials
DAX measures are evaluated in a **filter context**: the filters from the visual's row/column, slicers and the page. `CALCULATE` changes that context. Everything else builds on that.

| Measure | DAX | What it does |
|---|---|---|
| Net Revenue | `CALCULATE ( SUM ( fct_orders[amount] ), fct_orders[status] = "delivered" )` | Adds a filter to the current context |
| AOV | `DIVIDE ( [Net Revenue], [Delivered Orders] )` | Safe division: BLANK instead of an error |
| Rolling 7 days | `CALCULATE ( [Net Revenue], DATESINPERIOD ( dim_date[date], MAX ( dim_date[date] ), -7, DAY ) )` | Replaces the date filter with a 7-day window |
| MTD | `TOTALMTD ( [Net Revenue], dim_date[date] )` | Month to date |
| Same day last week | `CALCULATE ( [Net Revenue], DATEADD ( dim_date[date], -7, DAY ) )` | Shifts the date filter |
| Share of all cities | `DIVIDE ( [Net Revenue], CALCULATE ( [Net Revenue], ALL ( dim_restaurant[city] ) ) )` | `ALL` removes the city filter for the denominator |
| Rank | `RANKX ( ALL ( dim_restaurant[cuisine] ), [Net Revenue] )` | Ranks each cuisine against all of them |

The lab evaluates these for the filter context *city = Pune, date = 2026-11-12*:
```
Net Revenue 3074.97 · Delivered Orders 8 · AOV 384.37 · Net Revenue 7d 29537.45
Net Revenue MTD 49471.38 · Same day last week 7182.68 · Share of all cities 0.163
```
Build the model as described in `bi_tools/powerbi/README.md`, set the same slicers, and the cards should show these numbers. That's a good way to check your DAX.

**Measures vs calculated columns:** measures are computed at query time in the filter context and use no storage. Calculated columns are computed at refresh, per row, and stored. Use measures for aggregations. Use columns only for row-level attributes you slice by, and prefer creating those upstream.

**Time intelligence needs** a date table with every day, marked as a date table. FoodRun's `dim_date` is built that way (lesson 03).

## 4. Refresh
| Feature | What it does |
|---|---|
| Scheduled refresh | Up to 8/day (Pro) or 48/day (Premium/Fabric capacity) |
| **Incremental refresh** | Partitions the table by date; refreshes only recent partitions (e.g. last 3 days) and keeps history. Needs `RangeStart`/`RangeEnd` parameters and query folding |
| On-premises data gateway | Needed for sources inside a private network |
| Refresh via API / pipeline | Trigger after your ETL finishes (Fabric pipeline, ADF, Airflow `PowerBIDatasetRefreshOperator`) instead of on a clock |

**Data-engineer move:** refresh the dataset *when the pipeline finishes*, not at a fixed time, so the report never shows half-loaded data.

## 5. Security
- **Row-level security (RLS):** roles with DAX filters (`[city] = "Pune"`, or dynamic: `[manager_email] = USERPRINCIPALNAME()`). Test with *View as role*.
- **Object-level security:** hide tables or columns (e.g. margin) from some roles.
- Workspace roles (Admin, Member, Contributor, Viewer) control who can edit or only view. Share apps with readers rather than workspace access.
- Sensitivity labels (Microsoft Purview) travel with exported files.

## 6. Deployment and source control
- Save as **Power BI Project (`.pbip`)**: the model is stored as text (TMDL) and reports as JSON, so they can go in Git and be reviewed.
- **Deployment pipelines:** Dev → Test → Prod workspaces, with parameter rules (different database per stage).
- Fabric **Git integration** connects a workspace to Azure DevOps or GitHub.
- **Best Practice Analyzer** (Tabular Editor) checks the model for common problems in CI.

## 7. Performance checklist
- Star schema, integer keys, no bi-directional filters unless needed.
- Remove unused columns (high-cardinality text such as IDs and timestamps compresses badly).
- Reduce timestamp precision to what's needed (date, or date + hour).
- Aggregation tables for big facts.
- Measure with **Performance Analyzer** in Desktop and DAX Studio. See whether the time is in DAX (the formula) or in the source query.

## Check yourself
1. Import vs DirectQuery vs Direct Lake: when do you pick each?
2. What does `CALCULATE` do to the filter context?
3. Why does incremental refresh need query folding?
4. How do you make a report refresh only after the pipeline has finished?

---

**Next:** [06: Tableau and Looker for Data Engineers](06-tableau-and-looker.md)

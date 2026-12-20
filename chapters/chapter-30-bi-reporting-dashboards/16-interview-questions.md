# 16: Interview Questions

> BI, reporting and dashboard questions asked of data engineers and analytics engineers. 🟢 basic · 🟡 intermediate · 🔴 advanced. The lesson number is in brackets.

## A. Metrics and modeling (Q1–Q10)

**Q1 🟢 What's the difference between a metric, a KPI and a dimension?** *(02)*
A metric is any measured quantity (orders). A KPI is a metric tied to a goal and an owner (weekly net revenue vs target). A dimension is how you slice it (city, week).

**Q2 🟢 Why is a star schema still the right shape for BI?** *(03)*
Facts at one grain plus small dimensions give simple joins, predictable filters and fast aggregation. BI tools (Power BI especially) are optimised for it; snowflaked or one-big-table models cause either slow joins or duplicated attributes.

**Q3 🟡 How do you compute AOV correctly at any grain?** *(02, 04)*
`SUM(revenue) / COUNT(orders)` after aggregation. Never average daily or per-city AOVs; that weights small groups like big ones. Store the parts, not the ratio.

**Q4 🟡 What is fan-out and how do you prevent it?** *(03)*
Joining two facts (or a fact to a many-side) multiplies rows, so sums inflate. Aggregate each fact to the shared key first, or join each fact only to conformed dimensions and combine results.

**Q5 🟡 Why do you need a date dimension if you have timestamps?** *(03)*
Fiscal calendars, week starts, holidays, "same day last year", and complete calendars (days with zero orders still appear). Time-intelligence functions in Power BI require a marked date table.

**Q6 🟡 Which columns belong in a rollup table?** *(03, 09)*
Additive ones only: sums and counts (revenue, delivered orders, all orders). Ratios and distinct counts aren't additive; derive ratios on read, and use HLL sketches for distinct counts.

**Q7 🟡 How do you define "active customer" so everyone agrees?** *(02)*
Write the definition down: which event (ordered, not opened app), which window (28 days), which time zone, which exclusions (test accounts). Give it an owner, and put it in the semantic layer so every tool uses the same SQL.

**Q8 🔴 Two dashboards show different revenue. How do you investigate?** *(02, 10)*
Compare definitions (gross/net, refunds), filters, time zone of the day boundary, snapshot time and late-arriving changes. Reconcile at the lowest grain until the difference localises. Fix by moving both to one certified metric.

**Q9 🔴 How do you handle late-arriving facts and status changes in dashboard numbers?** *(03, 09)*
Incremental refresh with a look-back window (e.g. rebuild the last 7 days), or MERGE on the order key. Publish "numbers final after N days" and say it on the dashboard.

**Q10 🔴 Slowly changing dimensions in BI: which version of a restaurant's city do you show?** *(03)*
Depends on the question. "Revenue by the city it was in at the time" needs SCD2 joined on the fact's date; "current city" uses type 1. Expose both deliberately, named clearly.

## B. Semantic layer and tools (Q11–Q20)

**Q11 🟢 What is a semantic layer?** *(04)*
A place where metrics, dimensions and joins are defined once (dbt MetricFlow, Cube, LookML, Power BI semantic models, Unity Catalog metric views, Snowflake semantic views). Every tool asks for "net_revenue by city" and gets the same SQL.

**Q12 🟡 Where should business logic live: BI tool, warehouse, or semantic layer?** *(04)*
Row-level cleaning and modeling in the warehouse (dbt). Aggregation logic (metrics) in a semantic layer that many tools share. The BI tool keeps only presentation logic. Logic copied into each report drifts.

**Q13 🟡 Power BI Import vs DirectQuery vs Direct Lake?** *(05)*
Import: copy into VertiPaq, fastest, needs refresh, size limits. DirectQuery: queries the source live, always fresh, slower, source load. Direct Lake (Fabric): reads Delta/Parquet in OneLake directly with near-import speed and no full copy. Composite models mix them.

**Q14 🟡 What's filter context in DAX, and what does CALCULATE do?** *(05)*
Filter context is the set of filters active for a cell (slicers, rows, columns). `CALCULATE` evaluates an expression in a modified filter context, e.g. removing the city filter with `ALL` to compute share of total.

**Q15 🟡 Explain a Tableau LOD expression.** *(06)*
`{FIXED [customer] : MIN([order_date])}` computes at a stated grain regardless of the view's grain, e.g. first-order date per customer for cohort charts. INCLUDE/EXCLUDE add or remove dimensions relative to the view.

**Q16 🟡 What does LookML give you that a SQL view doesn't?** *(06)*
Reusable dimensions and measures, joins with declared relationships (which prevents fan-out via symmetric aggregates), access filters, Git version control, and generated SQL per question.

**Q17 🟡 When would you pick Superset or Metabase over Power BI?** *(07)*
Open-source budget, engineering-led team, embedding in your own product, or Linux-only stack. Trade-off: weaker semantic modeling and governance features, you run it yourself.

**Q18 🟡 What are platform-native BI tools (Databricks AI/BI, Snowflake Streamlit, Fabric Power BI)?** *(07)*
Dashboards and natural-language Q&A that live next to the data and inherit its governance (Unity Catalog, Snowflake roles). Less data movement; less tool sprawl. Good default when the team is already on that platform.

**Q19 🔴 How do you version-control and deploy BI artifacts?** *(12)*
LookML in Git with branches; Power BI projects (PBIP/TMDL) in Git with deployment pipelines (dev/test/prod); Tableau via projects and the REST API; dbt metrics in Git with CI. Review metric changes like code.

**Q20 🔴 How does natural-language BI (text-to-SQL, Genie, Copilot) change the data engineer's job?** *(04, 07)*
It raises the bar on the semantic layer: good names, descriptions, synonyms and certified metrics are what make the answers right. You test it with a golden question set and monitor wrong answers.

## C. Dashboards, performance and quality (Q21–Q28)

**Q21 🟢 What makes a dashboard readable?** *(08)*
One question per dashboard, KPIs with comparison at the top, trends next, detail last; few colors used for meaning; labels and units; a freshness note; no dual axes; a table view for exact numbers.

**Q22 🟡 A dashboard takes 30 seconds to load. What do you do?** *(09)*
Measure which visuals are slow (Performance Analyzer, query history). Typical fixes: rollups at the dashboard's grain, partition pruning on date, fewer visuals per page, simpler measures, result caching, keeping the warehouse warm at peak.

**Q23 🟡 How do rollups, caching and incremental refresh work together?** *(09)*
Rollups shrink each query (60× here), the cache makes repeat views free until the next load, and incremental refresh rebuilds only new days (30× cheaper here) so the rollup stays current.

**Q24 🟡 How do you test that dashboard numbers are right?** *(10)*
Reconcile against an independent source, check rollup parity, freshness, sanity ranges and completeness after every refresh; block publishing on failure.

**Q25 🟡 Why isn't a range check enough?** *(10)*
Wrong-but-plausible numbers pass it (an inflated order still gives a normal AOV). Reconciliation against an independent path catches those.

**Q26 🔴 What happens when the 6 AM data checks fail?** *(10, 11)*
Don't publish; keep yesterday's dashboard with a "data delayed" banner; don't send the Monday email; alert the owner with the failing check. Fail closed.

**Q27 🔴 How would you serve a real-time tile on a daily dashboard?** *(09)*
A streaming aggregate (Structured Streaming/Flink) into a fast store (Pinot, ClickHouse, Druid, or a key-value table) for that one tile; everything else stays on daily rollups.

**Q28 🔴 How do you make a popular dashboard cheap on a pay-per-compute warehouse?** *(09)*
Pre-aggregate, cache results until the next load, warm the cache after refresh, use extracts/import for heavy reuse, auto-suspend the warehouse, and archive dashboards nobody opens.

## D. Reports, security and embedding (Q29–Q35)

**Q29 🟢 How do you automate a weekly Excel report?** *(11)*
An orchestrated task after the pipeline and checks: build the workbook from the semantic layer (openpyxl), live formulas, a definitions sheet, then email it to a distribution list. Idempotent so a retry doesn't send twice.

**Q30 🟡 Where do SMTP passwords and Slack webhooks go?** *(11)*
A secret store (Key Vault, Secrets Manager, Airflow connections), injected as environment variables at run time. Never in code or the repo.

**Q31 🟡 How do you implement row-level security?** *(12)*
An entitlement table (user → allowed values) applied to every query: Power BI RLS roles, Looker access filters, Unity Catalog row filters, Snowflake row access policies. Deny by default and intersect requests with permissions.

**Q32 🔴 Name two ways RLS silently leaks data.** *(12)*
A user with no mapping gets "no filter" instead of "no rows"; the BI tool imports data through a service account so the warehouse policy never applies. Also: small-group aggregates that identify individuals.

**Q33 🔴 Warehouse-level or BI-level RLS?** *(12)*
Warehouse/catalog level when many tools read the table (one rule everywhere). BI level when the tool holds its own copy (import mode) or for embedded tenants. Often both, driven from the same entitlement table.

**Q34 🔴 Design embedded analytics for 50,000 restaurant partners.** *(12, 14)*
Backend maps the signed-in partner to a tenant id; signed embed tokens or your own API; per-partner daily rollups; cache keyed by tenant; streaming tile for today; never trust a tenant id from the browser; hide comparisons below k restaurants.

**Q35 🔴 How do you govern hundreds of dashboards?** *(12)*
Certified datasets per domain, owners and review dates, dev/test/prod workspaces, lineage from source to dashboard, usage monitoring and archiving, and a metric catalog so new dashboards reuse definitions.

---

**Next:** [17: Practice Plan and Checklist](17-practice-plan-and-checklist.md)

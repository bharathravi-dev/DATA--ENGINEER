# 07: Open-Source, Code-First and Platform-Native BI

> Not every dashboard needs a licensed BI tool. Open-source BI (Superset, Metabase), code-first apps (Streamlit) and the dashboards built into lakehouses and warehouses (Databricks AI/BI, Snowflake, Fabric) cover many needs at low cost, and you control them like code.

**Code:** [project/dashboard/app.py](project/dashboard/app.py) is a Streamlit app on the semantic layer with row-level security. [project/tests/test_dashboard_app.py](project/tests/test_dashboard_app.py) runs it headless with Streamlit's `AppTest`. [project/bi_tools/superset/docker-compose.md](project/bi_tools/superset/docker-compose.md) has Superset and Metabase setup steps (⚠️ NOT RUN: multi-GB images).

---

## 1. Open-source BI
| | Apache Superset | Metabase |
|---|---|---|
| Users | Analysts and engineers comfortable with SQL | Business users ("questions" without SQL) |
| Strength | Many chart types, SQL Lab, semantic "datasets" with metrics, row-level security, scales to many users | Very easy setup and UI, good for small teams |
| Run it | Docker Compose or Kubernetes Helm chart; needs a metadata DB, Redis cache, workers | One container (with an app DB for production) |
| Databases | Anything with a SQLAlchemy driver (DuckDB, Postgres, Trino, BigQuery, Snowflake, Databricks…) | Most common databases and warehouses |
| Caching | Redis results cache per chart, configurable timeouts | Model and question caching |

Use them for internal analytics when licences are a concern. The trade-off is that you operate them yourself (upgrades, auth via SSO/LDAP, backups).

## 2. Streamlit (and other code-first tools)
```python
@st.cache_data(ttl=600)          # cache query results for 10 minutes
def run(metrics, by, filters):
    return layer.query(list(metrics), by=list(by), filters=dict(filters))

viewer = st.sidebar.selectbox("Viewing as", list(ACCESS))   # in production: the SSO user
filters = apply_rls(viewer, {"city": chosen})
kpi = run(("net_revenue", "orders", "aov"), (), ...)
st.metric("Net revenue", f"₹{kpi.net_revenue[0]:,.0f}")
st.line_chart(daily.set_index("day")["net_revenue"])
```
Run it with `streamlit run dashboard/app.py`. The test runs the app three times as different viewers and checks what each sees:
```
ceo                → Bengaluru, Chennai, Hyderabad, Pune
pune.manager       → Pune
new.joiner         → nothing (deny by default)
```
| Tool | Good for |
|---|---|
| **Streamlit** | Internal data apps with inputs (what-if, approvals, ML demos); Streamlit in Snowflake runs it next to the data |
| **Dash / Panel** | More layout control, callbacks |
| **Evidence**, Quarto | Reports as code: Markdown + SQL → static site, version-controlled |
| **Static HTML** (this chapter's exec dashboard) | A self-contained file anyone can open; good for emails and archives |

## 3. Platform-native BI
| Platform | Dashboards | Natural-language Q&A | Notes |
|---|---|---|---|
| **Databricks** | AI/BI dashboards on SQL warehouses | **Genie** spaces (instructions, example SQL, metric views) | Unity Catalog permissions and lineage apply; no data copy |
| **Snowflake** | Snowsight dashboards, Streamlit in Snowflake | **Cortex Analyst** over semantic views | Runs on warehouse credits |
| **Microsoft Fabric** | Power BI with Direct Lake on OneLake | Copilot in Power BI | Capacity-based pricing |
| **Google Cloud** | Looker, Looker Studio | Conversational analytics in Looker/BigQuery | |
| **AWS** | QuickSight | Amazon Q in QuickSight | Pay-per-session reader pricing |

**When platform-native wins:** the data is already there, permissions are already defined in the catalog, and you avoid another tool, extract and security model. **When it doesn't:** the business already standardised on Power BI or Tableau, or you need pixel-perfect paginated reports.

## 4. Picking for a new team (a common design question)
1. Who are the users: executives (few, polished), analysts (explore), operations (many, fixed reports), customers (embedded)?
2. Where is the data and what does the company already license?
3. Freshness and scale: daily extract or near-live? 10 users or 10,000?
4. Governance: does security need to come from the catalog?
5. Cost model: per user, per capacity, per query, or self-hosted?

## Check yourself
1. Superset or Metabase for a team of business users with no SQL?
2. What does `@st.cache_data(ttl=600)` buy you, and what's the risk?
3. Give one reason to choose Databricks AI/BI over Power BI, and one against.

---

**Next:** [08: Dashboard Design That People Can Read](08-dashboard-design.md)

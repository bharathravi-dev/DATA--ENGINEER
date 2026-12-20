# 12: Security, RLS, Governance and Embedded Analytics

> One dashboard, many viewers, each allowed to see different rows. The data engineer owns the rule. Write it once, close to the data, deny by default, and test it.

**Code:** [project/dashboard/rls.py](project/dashboard/rls.py) and the viewer picker in [project/dashboard/app.py](project/dashboard/app.py).

---

## 1. RLS in 30 lines
```
viewer                          asked for          sees
ceo@foodrun.example             [Pune, Chennai]  → [Pune, Chennai]
south.manager@foodrun.example   [Pune, Chennai]  → [Chennai]
pune.manager@foodrun.example    [Pune, Chennai]  → [Pune]
new.joiner@foodrun.example      [Pune, Chennai]  → [__no_access__]   (zero rows)
intruder@x                      [Pune, Chennai]  → [__no_access__]   (unknown → nothing)
```
Three rules make it safe:
1. **Deny by default.** Unknown users and users with no role get nothing.
2. **Intersect, never trust the request.** A viewer can ask for any city; they get only what they're allowed.
3. **An empty result means zero rows, not all rows.** The classic bug is "no filter = no restriction". The impossible value `__no_access__` makes the failure safe.

Run the Streamlit app (`streamlit run dashboard/app.py`) and switch viewers to watch the numbers change.

## 2. The same rule on every platform
| Platform | Feature | Where the rule lives |
|---|---|---|
| Power BI | RLS roles with DAX filters, e.g. `[city] IN VALUES(Access[city])` with `USERPRINCIPALNAME()` | The semantic model |
| Tableau | User filters / entitlement table joined on `USERNAME()` | The data source |
| Looker | `access_filter` with user attributes | The explore |
| Unity Catalog (Databricks) | Row filters and column masks (SQL UDFs) | The table: every tool obeys it |
| Snowflake | Row access policies, masking policies | The table |
| BigQuery | Row-level access policies, authorized views, policy tags | The table |

**Prefer the warehouse/catalog layer** when many tools read the same table: one rule, enforced everywhere. Use BI-layer RLS when the tool imports data (Power BI import mode carries a copy, so the warehouse policy no longer applies to it).

Drive rules from an **entitlement table** (`user, city`) fed by HR or IAM groups, not hard-coded lists. `ACCESS` in `rls.py` stands in for that table.

## 3. Column security
- **Masking:** show `98******21` for phone numbers unless the role is support.
- **Hide columns** from the model entirely if no dashboard needs them (PII never reaches the BI tool).
- Aggregation thresholds: don't show a group with fewer than k people (k-anonymity), or you leak individuals.

## 4. Governance for BI
| Practice | What it means |
|---|---|
| **Certified datasets** | One blessed semantic model per domain, owned by data engineering; badged in the tool |
| **Workspaces / environments** | Dev → test → prod workspaces; deploy with pipelines (Power BI deployment pipelines, Looker Git branches, Tableau projects) |
| **Version control** | LookML in Git; Power BI projects (PBIP/TMDL) in Git; dbt metrics in Git |
| **Lineage** | Source table → model → dashboard (Purview, Unity Catalog lineage, dbt docs, OpenLineage from Ch 20) so you know what breaks when a column changes |
| **Usage monitoring** | Who opens what; archive unused dashboards |
| **Ownership** | Every dashboard has an owner and a "last reviewed" date |

## 5. Embedded analytics
Showing dashboards **inside your own product** (a restaurant partner sees their own sales in the FoodRun partner app).
| Option | How |
|---|---|
| Power BI Embedded ("app owns data") | Your backend gets an embed token for one report + an effective identity → RLS applied |
| Tableau Embedded / Connected Apps | JWT signed by your app |
| Looker signed embed | Signed URL with user attributes |
| Superset / Metabase embedded | Guest token with RLS clauses |
| Build your own | API over the semantic layer + a chart library (like this chapter's dashboard) |

The rules don't change: the **backend** decides identity and filters, never the browser. A partner who edits the URL must still see only their restaurant. Multi-tenant embedding also needs per-tenant caching limits so one large partner doesn't slow everyone.

## 6. Tests for access
[test_dashboard_and_reports.py](project/tests/test_dashboard_and_reports.py) checks the crafted request (a Pune manager asking for Chennai) and the unknown user; [test_dashboard_app.py](project/tests/test_dashboard_app.py) checks what the CEO, the Pune manager and the new joiner see in the running app. Add a test every time you add a role. Review the entitlement table quarterly (SOX and many audits ask for it: Ch 26).

## Check yourself
1. Why does `apply_rls` return `__no_access__` instead of an empty list?
2. When is warehouse-level RLS not enough for Power BI?
3. In embedded analytics, why can't the browser send the tenant id?

---

**Next:** [13: Mini Project: FoodRun Executive Dashboard](13-mini-project-foodrun-exec-dashboard.md)

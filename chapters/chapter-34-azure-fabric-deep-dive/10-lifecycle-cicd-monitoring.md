# 10: Lifecycle, CI/CD and Monitoring

> A Fabric solution is a set of items in workspaces. **Git integration** versions them, **deployment pipelines** or **fabric-cicd** promote them dev → test → prod, and the **Monitoring hub**, **Capacity Metrics app** and workspace monitoring tell you when something breaks or burns capacity. Same ideas as Ch 19, different tools.

---

## 1. Version control
- Connect a workspace to a branch in **Azure DevOps** or **GitHub**. Items are serialised as folders (`.Notebook`, `.DataPipeline`, `.SemanticModel` in TMDL, `.Report` in PBIR).
- Typical flow: each engineer has a feature workspace on a feature branch → pull request → merge to `main` → the shared dev workspace syncs from `main`.
- **Database projects** (SQL projects, `.sqlproj` / DACPAC) version a Warehouse or SQL database schema; `SqlPackage` publishes the diff. DP-700 lists this explicitly.

## 2. Promoting to test and prod
| Option | How | Pick when |
|---|---|---|
| **Deployment pipelines** (built in) | 2–10 stages mapped to workspaces; compare, deploy, **deployment rules** swap connections per stage | Simple, UI-driven, BI-heavy teams |
| **fabric-cicd** (Python library) | Deploys items from the Git folder into a target workspace with find/replace parameters, from a CI job | Code-first teams, Azure DevOps or GitHub Actions |
| Fabric REST APIs / Terraform provider for Fabric | Create workspaces, capacities assignment, items, role assignments | Infrastructure as code for the platform itself |

```yaml
# GitHub Actions sketch (see azure_real/README.md): test → deploy to test → approval → prod
- run: pytest tests/                       # notebook logic lives in .py modules so it is testable
- run: python -m fabric_cicd deploy --workspace-id $TEST_WS --environment test --repo ./fabric
```
Keep environment differences (lakehouse IDs, connection strings) in **parameter files** or **variable libraries**, never edited by hand in prod.

## 3. Monitoring
| Tool | Shows |
|---|---|
| **Monitoring hub** | Every run: pipelines, notebooks, dataflows, semantic model refreshes, Spark jobs; filter by status and drill into errors |
| **Workspace monitoring** (Eventhouse) | Logs and metrics of the workspace's items as KQL tables you can query and alert on |
| **Capacity Metrics app** | CU use per item and operation, throttling, overages |
| Spark UI / Spark monitoring | Stages, skew, spill (Ch 11) |
| Warehouse `queryinsights` views | Slow and frequent queries |
| **Activator** / pipeline failure paths / Teams activities | Alerts |

## 4. Common errors and where to look (DP-700 "identify and resolve errors")
| Symptom | Likely cause | Fix |
|---|---|---|
| Pipeline Copy fails `UserErrorFailedToConnectToSqlServer` | Firewall, gateway down, expired credential | Check gateway/connection, workspace identity, private endpoint |
| Dataflow Gen2 refresh fails at "Writing to destination" | Schema changed, staging lakehouse missing, type mismatch | Fix column mapping; republish |
| Notebook `AnalysisException: ... schema mismatch` | New column in source | `mergeSchema` deliberately, or fail and alert (lesson 04) |
| Notebook "Session failed to start" / queued | Capacity throttled or pool limits | Capacity Metrics; move heavy jobs to off-peak; bigger SKU |
| Eventstream destination errors | Schema mismatch with the table, Eventhouse ingestion mapping | Check data preview and mapping |
| Eventhouse ingestion failures | Bad JSON, mapping, update policy errors | `.show ingestion failures`, `.show table T policy update` |
| T-SQL "... is not supported" | Feature gap (lesson 06) | Rewrite (e.g. no triggers → pipeline step) |
| Shortcut returns 403 or empty | Target permission, workspace identity, moved path | Re-authorise connection; check target ACLs |
| Report shows stale numbers | Model not reframed / refreshed, SQL endpoint sync lag | Refresh activity at the end of the pipeline |

## 5. Capacity cost control
- Separate capacities for prod and dev (dev can be paused at night through the Azure API).
- Background jobs smooth over 24 h, so a nightly batch that burns 3× capacity for an hour is fine; a report used by 500 people every morning (interactive) is not.
- Use the **surge protection** setting to cap background jobs so they can't starve interactive users.

## Check yourself
1. What does a deployment rule do, and what would break without it?
2. Where do you look first when a notebook run says "session failed to start"?
3. How do you version a Warehouse schema?

---

**Next:** [11: Azure Databricks, Synapse and ADF in the Fabric Era](11-azure-databricks-synapse-adf.md)

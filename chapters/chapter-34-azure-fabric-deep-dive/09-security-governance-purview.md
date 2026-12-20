# 09: Security and Governance in Fabric and Azure

> Fabric security is layered: who can enter a **workspace**, who can open an **item**, what **rows, columns, objects and folders** they see inside, and which **labels** travel with the data. Purview catalogues and governs it all. DP-700 gives this a big share of the exam.

---

## 1. The layers
| Layer | Controls | Example |
|---|---|---|
| Tenant / capacity | Admin settings, who can create workspaces, export settings | Block "publish to web" |
| **Workspace roles** | Admin, Member, Contributor, Viewer for everything in the workspace | Engineers = Contributor in `foodrun-dev` |
| **Item permissions** | Share one item: Read, ReadData (SQL), ReadAll (OneLake/Spark), Build (semantic models) | Analysts get ReadData on the warehouse but no workspace role |
| **Granular: SQL** | GRANT/DENY on objects, **RLS**, **CLS**, **DDM** in Warehouse and SQL endpoint | Lab 06 |
| **Granular: OneLake security** | Roles on lakehouse tables and folders with row and column filters, enforced for Spark, SQL endpoint and Direct Lake on OneLake | `south_ops` sees `Tables/silver_orders` rows where city in (Chennai, Bengaluru) |
| Semantic model RLS/OLS | DAX roles for report users | Regional managers |
| **Sensitivity labels** (Purview Information Protection) | Classify items; labels follow data into exports (Excel, PDF) | `Confidential - PII` on `silver_customers` |

Viewer role can read through the SQL endpoint but not files through Spark; Contributor and above can read everything in the workspace and **bypass** SQL-level RLS when they use Spark. So never give analysts Contributor "to make it work".

## 2. Choosing the right control
| Requirement | Use |
|---|---|
| Hide a whole table | Item permission or OneLake security role without that table (object-level) |
| Hide rows by user | RLS (SQL) or OneLake security row filter; DAX RLS for imported models |
| Hide a column | CLS (`GRANT SELECT ON t(col1, col2)`) or OneLake column security |
| Show partial values (support agent sees last 4 digits) | Dynamic data masking + `UNMASK` for privileged roles |
| Restrict a folder of files | OneLake security folder roles, ADLS ACLs |
| Stop data leaving the tenant | Labels with protection, DLP policies, export settings, Private Link |

## 3. Network and identity
- **Workspace identity** (a managed identity for the workspace) lets shortcuts and pipelines reach firewalled ADLS without keys; **trusted workspace access** on the storage account allows it.
- **Managed private endpoints** let Spark reach private Azure resources; **tenant/workspace Private Link** blocks public access to Fabric.
- **Outbound access protection** stops notebooks from sending data to arbitrary internet hosts.
- Customer-managed keys for workspaces are available for regulated tenants.

## 4. Governance
- **Domains** group workspaces by business area (Orders, Payments, Marketing) with domain admins: the data-mesh shape from Ch 25.
- **Endorsement:** *Promoted* (owner says it's good) and *Certified* (an authorised reviewer checked it). Endorse gold tables and semantic models so people pick the right one. *Master data* marks reference sets.
- **OneLake catalog** to discover items; **lineage view** per workspace; **impact analysis** before changing an item.
- **Microsoft Purview:** Data Map scans Fabric, Azure SQL, ADLS, Databricks and more; the Unified Catalog adds data products, glossary, data quality and access requests; DLP and insider-risk policies apply to Fabric items.
- **Audit logs** in Purview record who viewed, exported, shared or changed what.

## 5. FoodRun's setup
| Group | Workspace role | Extra |
|---|---|---|
| Data engineers | Contributor on dev/test, none on prod (deploy through pipelines) | Admin via PIM, time-bound |
| Analysts | None | ReadData on the gold warehouse, Build on certified semantic models |
| Regional managers | None | App audience; RLS by region |
| Finance | None | ReadData + UNMASK on payment columns |
| Support | None | Masked phone and email |

## Check yourself
1. Why can a workspace Contributor see rows that SQL RLS hides, and how does OneLake security change that?
2. Pick the control: (a) support sees last 4 digits of phone, (b) Pune manager sees only Pune, (c) interns never see `payments`.
3. What is the difference between *Promoted* and *Certified*?

---

**Next:** [10: Lifecycle, CI/CD and Monitoring](10-lifecycle-cicd-monitoring.md)

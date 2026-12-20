# 06: Azure Storage (ADLS Gen2) and Azure Databricks

> On Azure, the lake is ADLS Gen2 and the processing engine is usually Azure Databricks. Learn why the hierarchical namespace matters, how Databricks connects to storage securely with Unity Catalog, and how workspaces, compute and jobs are organised.

## What you'll learn
- Storage accounts, containers, Blob vs ADLS Gen2 (hierarchical namespace)
- Access: Entra ID + RBAC, ACLs, SAS, account keys (and why to avoid keys)
- Access tiers and lifecycle management
- Azure Databricks: workspace, Unity Catalog, compute types, jobs

**Lab:** [project/labs/lab_06_azure_blob_adls.py](project/labs/lab_06_azure_blob_adls.py) · output [results/labs/lab_06_azure_blob_adls.txt](project/results/labs/lab_06_azure_blob_adls.txt)

---

## 1. Storage accounts and ADLS Gen2
- A **storage account** (globally unique name) holds **containers** (in ADLS terms, *file systems*) which hold blobs/files. Redundancy options: LRS, ZRS, GRS, GZRS.
- **ADLS Gen2** = Blob storage with the **hierarchical namespace (HNS)** enabled at account creation. Directories become real objects:
  - **Atomic directory rename/delete** as a single metadata operation. Spark job commits rename temporary output directories; on a flat namespace that's copy + delete per file. Lab: `400 operations (copy + delete per blob), NOT atomic` for 200 part files.
  - POSIX-like **ACLs** on directories and files, in addition to RBAC.
  - The `dfs` endpoint and the `abfss://` driver: `abfss://lake@foodrunlakeprod.dfs.core.windows.net/silver/orders/`.
- Always enable HNS for analytics accounts (it can't be turned off later; enabling later needs a migration ⚠️ VERIFY).

## 2. Access, from best to worst
| Method | Use |
|---|---|
| **Entra ID identity + Azure RBAC** (managed identity, service principal, user) | default: roles like *Storage Blob Data Reader/Contributor* scoped to account or container |
| ACLs (ADLS) | finer than container: per directory, for specific identities |
| **User delegation SAS** | time-limited URL signed with Entra ID credentials |
| Service/account SAS | time-limited, signed with the account key; hard to revoke |
| Account key | full control of everything; disable shared key access where possible |
Lab: a read+list SAS really is enforced: `upload with SAS: refused -> 403 AuthorizationPermissionMismatch`.

## 3. Access tiers and lifecycle
Hot, Cool (30-day minimum), Cold (90), Archive (180, offline: rehydration takes hours) ⚠️ VERIFY. Lifecycle management policies move or delete blobs by age or last access, like S3 lifecycle. Lab set Cool → Cold → Archive on one blob.

## 4. Azure Databricks
Databricks is a first-party Azure service (billing through Azure, Entra ID login).
- **Workspace**: notebooks, repos (Git folders), jobs, SQL editor. The **control plane** (UI, scheduler) is managed by Databricks; the **compute plane** runs in your subscription (classic) or in Databricks' account (serverless).
- **Unity Catalog** (UC): one metastore per region shared by workspaces; three-level names `catalog.schema.table`; permissions with `GRANT`; lineage; audit. Storage access via **storage credentials** (an Azure managed identity through an *access connector*) and **external locations**:
  ```sql
  -- ⚠️ NOT RUN
  CREATE EXTERNAL LOCATION foodrun_silver
    URL 'abfss://lake@foodrunlakeprod.dfs.core.windows.net/silver'
    WITH (STORAGE CREDENTIAL foodrun_mi);
  CREATE CATALOG foodrun MANAGED LOCATION 'abfss://lake@foodrunlakeprod.dfs.core.windows.net/managed';
  GRANT USE CATALOG, USE SCHEMA, SELECT ON CATALOG foodrun TO `analysts`;
  ```
  No storage keys in notebooks, no mount points (legacy DBFS mounts are discouraged with UC).
- **Compute**: all-purpose clusters (interactive), **job clusters** (created per job run, cheaper DBU rate), **SQL warehouses** (classic/pro/serverless for SQL and BI), **serverless** compute for notebooks/jobs. Policies restrict who can create what size.
- **Lakeflow Jobs** (formerly Databricks Jobs / Workflows): multi-task DAGs (notebooks, Python wheels, SQL, dbt tasks), triggers on schedule, file arrival or table update, retries, repair runs. **Delta Live Tables / Lakeflow Declarative Pipelines** for declarative ETL with expectations. Deploy with **Databricks Asset Bundles** (Chapter 19).
- **Cost**: DBUs (per compute type) + the Azure VMs for classic compute. Job clusters, auto-termination, Spot (Azure Spot VMs) for workers, and serverless for spiky use (lesson 11).
- Everything from Chapters 7–14 (Delta, Spark tuning, Structured Streaming, Auto Loader for incremental file ingestion) runs here unchanged.

## 5. Interview answer
> "On Azure I store the lake in ADLS Gen2 with the hierarchical namespace, because Spark relies on atomic directory renames and ADLS adds ACLs. Access is Entra ID: managed identities with Storage Blob Data roles, ACLs where needed, user-delegation SAS only for temporary sharing, and shared-key access disabled. Databricks reaches storage through Unity Catalog storage credentials and external locations, with permissions as GRANTs on catalogs and tables; production runs on job clusters or serverless, deployed with Asset Bundles."

---

**Next:** [07: Azure Data Factory](07-azure-data-factory.md)

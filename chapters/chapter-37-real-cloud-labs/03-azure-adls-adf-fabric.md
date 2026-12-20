# 03: Azure: ADLS Gen2, Data Factory and a Fabric Warehouse

> The common enterprise Azure shape in 2026: an ADLS Gen2 landing zone, Azure Data Factory moving and converting files, and Microsoft Fabric for the warehouse. The Fabric part runs on the free 60-day trial, so the only Azure bill is storage and a few ADF activity runs.

## The pipeline

```text
data/raw ──az storage fs directory upload──> ADLS Gen2  landing/order_events/dt=.../part-000.jsonl
                                                    │
              ADF pipeline pl_foodrun_landing_to_bronze
                 ForEach dt (4 in parallel) ─> Copy: JSON ──> Parquet (2 DIU, 20 min timeout, 2 retries)
                                                    │
                                     ADLS Gen2  bronze/order_events/dt=.../part-000.parquet
                                                    │
              Fabric Warehouse (trial capacity)
                 COPY INTO raw.order_events FROM 'https://<acct>.dfs.core.windows.net/bronze/...'
                 CTAS silver.orders, gold.daily_city, gold.top_restaurants   (T-SQL)
```

| Piece | File | Guard rail |
|---|---|---|
| Resource group, storage, ADF, budget | [terraform/main.tf](project/azure/terraform/main.tf) | one resource group; LRS; HNS on; TLS 1.2; no public blobs; blobs deleted after 30 days; budget alerts |
| ADF linked service, datasets, pipeline | [terraform/adf.tf](project/azure/terraform/adf.tf), [adf/pipeline_activities.json](project/azure/adf/pipeline_activities.json) | managed identity (no keys); Copy timeout and retries; no schedule trigger at all |
| Fabric load | [fabric/01_setup_and_load.sql](project/azure/fabric/01_setup_and_load.sql) | SAS with Read+List on one container, 1 day, never saved |
| Fabric transform | [fabric/02_silver_gold.sql](project/azure/fabric/02_silver_gold.sql) | checked locally against the reference |
| Script | [scripts/foodrun_azure.sh](project/azure/scripts/foodrun_azure.sh) | deploy (budget first), upload, run, audit, teardown |

## Why the Copy activity converts JSON to Parquet

A Fabric Warehouse's `COPY INTO` reads **Parquet and CSV**, not JSON lines. So the Copy activity does the conversion, with an explicit column mapping:

```json
{ "source": { "path": "$['amount']" },   "sink": { "name": "amount",   "type": "Decimal" } },
{ "source": { "path": "$['event_ts']" }, "sink": { "name": "event_ts", "type": "DateTime" } }
```

The alternative is a Fabric Lakehouse with a Spark notebook that reads JSON directly. Both are fine; this lab uses ADF because "ADF Copy activity with managed identity and a ForEach over folders" is a very common interview and on-the-job task.

## Managed identity, not keys

```hcl
resource "azurerm_data_factory" "adf" {
  identity { type = "SystemAssigned" }
}
resource "azurerm_role_assignment" "adf_lake" {
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_data_factory.adf.identity[0].principal_id
}
resource "azurerm_data_factory_linked_service_data_lake_storage_gen2" "lake" {
  use_managed_identity = true
}
```

ADF authenticates to the lake as itself. There is no account key or connection string anywhere in the pipeline. The one place a secret appears is the Fabric `COPY INTO`, which uses a short-lived SAS that you paste into the editor and never save. In production you would use a workspace identity or a OneLake shortcut instead, and set `shared_access_key_enabled = false` on the storage account.

## The T-SQL differences

[fabric/02_silver_gold.sql](project/azure/fabric/02_silver_gold.sql) is the same logic as the other platforms, with the T-SQL changes:

| Other dialects | T-SQL (Fabric Warehouse) |
|---|---|
| `QUALIFY ROW_NUMBER() ... = 1` | subquery with `ROW_NUMBER()` and `WHERE rn = 1` |
| `COUNT_IF(...)`, `FILTER (WHERE ...)` | `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` |
| `CREATE OR REPLACE TABLE` | `DROP TABLE IF EXISTS` then `CREATE TABLE ... AS SELECT` |
| `date_diff('second', a, b) / 60.0` | `DATEDIFF(second, a, b) / 60.0`, and the `.0` matters |

The last row is a real bug source. `DATEDIFF` returns an integer, and in T-SQL an integer divided by an integer is an integer. [fixtures/common_mistakes_tsql.sql](project/fixtures/common_mistakes_tsql.sql) contains that mistake and three others, and the checker catches all of them:

```text
fabric      silver.orders          DIFF: column status: 1142 values differ; column delivered_ts: 1080 values differ
fabric      gold.daily_city        DIFF: column delivered: max diff 44.0000; column revenue: max diff 53772.0700; column avg_delivery_min: max diff 0.2200
fabric      gold.top_restaurants   DIFF: column restaurant_id: max diff 45.0000; column name: 4 values differ; column revenue: max diff 172746.3100
```

The silver mistake (ordering events by arrival folder `dt` instead of `event_ts`) changed the final status of **1,142 orders**: a late-arriving event overwrote the real final state. Exercise 2 fixes all four.

## Deploy, run, tear down (NOT RUN here)

```bash
az login && az account set --subscription <id>
export TF_VAR_subscription_id=<id> TF_VAR_alert_email=you@example.com
./azure/scripts/foodrun_azure.sh deploy     # budget first, then storage + ADF
./azure/scripts/foodrun_azure.sh upload
./azure/scripts/foodrun_azure.sh run        # ADF run, polls until Succeeded
# Fabric: app.fabric.microsoft.com > start the trial > new workspace on the trial capacity >
#         new Warehouse > run fabric/01_setup_and_load.sql, then fabric/02_silver_gold.sql
./azure/scripts/foodrun_azure.sh teardown   # terraform destroy, az group delete if needed, audit
```

**What did run:** `terraform validate` with azurerm 5.16 and random 3.9; the ADF JSON parses and its dataset names match the Terraform (test `test_adf_pipeline_references_datasets_terraform_creates`); the T-SQL matches the reference after transpiling. **NOT RUN:** the deployment, the ADF run and Fabric.

**What to expect on a real subscription:**
- The role assignment can take a few minutes to take effect. An ADF run straight after `terraform apply` may fail with a 403 on the lake; wait and re-run.
- Your own `az storage fs directory upload --auth-mode login` needs *you* to have Storage Blob Data Contributor too. Owner on the subscription is not enough for data-plane access.
- The Fabric trial needs your tenant to allow trials. A personal Microsoft account may not be able to start one; a work or school account (or a Microsoft 365 developer tenant, if you have one) usually can.

## Azure Databricks?
The gap report lists Azure Databricks. It is not in this lab on purpose: an Azure Databricks workspace needs compute you pay for (VMs plus DBUs), and lesson 05 runs the same Databricks code on Free Edition for $0. If you have credits, deploy a workspace with `azurerm_databricks_workspace`, set **auto-termination to 10 minutes** on every cluster, and use the same bundle from lesson 05.

## Interview angle
- "ADF or Fabric pipelines?" Both are the same Data Factory engine. ADF is a standalone Azure resource billed per activity run and DIU-hour; Fabric Data Factory runs on a Fabric capacity and bills against its capacity units. Fabric is where Microsoft is putting new features.
- "How does ADF authenticate to ADLS without secrets?" System-assigned managed identity plus an RBAC data role on the storage account.
- "Name three T-SQL porting traps." No QUALIFY, integer division, no CREATE OR REPLACE TABLE (and `DATEDIFF` counts boundaries crossed).

## Practice
1. Add a `Lookup` activity before the ForEach that lists the `dt=` folders itself (Get Metadata activity), so the run needs no `dt_list` parameter.
2. Make the Copy activity skip incompatible rows and log them to `bronze/_errors/` (`enableSkipIncompatibleRow`, `logSettings`).
3. Write the `gold.daily_city` query for a Fabric Lakehouse SQL endpoint instead (read-only T-SQL over Delta tables). What can you not do there?

---

**Next:** [04: Google Cloud: GCS, BigQuery and Workflows](04-gcp-gcs-bigquery-workflows.md)

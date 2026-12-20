# 07: Azure Data Factory

> ADF is Azure's managed integration and orchestration service: copy data from 90+ sources, call Databricks and other services, and schedule it all. Its core skill is parameterization: one pipeline that handles every city, table or date.

## What you'll learn
- Linked services, datasets, activities, pipelines, triggers, integration runtimes
- Parameters and dynamic content expressions
- Lookup + ForEach + Copy: the metadata-driven pattern
- Trigger types, CI/CD, and ADF vs Databricks Workflows vs Airflow

**Lab:** [project/labs/lab_07_data_factory_pipeline.py](project/labs/lab_07_data_factory_pipeline.py), pipeline [project/adf/pl_copy_city_orders.json](project/adf/pl_copy_city_orders.json), trigger [project/adf/tr_daily_0200.json](project/adf/tr_daily_0200.json), interpreter [project/adf_runner.py](project/adf_runner.py) · output [results/labs/lab_07_data_factory_pipeline.txt](project/results/labs/lab_07_data_factory_pipeline.txt)

⚠️ NOT RUN on Azure: the lab runs the pipeline JSON with a small interpreter that supports only what this pipeline uses, against Azurite.

---

## 1. The building blocks
| Block | What | FoodRun example |
|---|---|---|
| **Linked service** | a connection: storage account, SQL DB, Databricks workspace, SFTP; credentials via managed identity or Key Vault | `ls_adls_lake`, `ls_sftp_partner` |
| **Dataset** | a (parameterized) pointer to data in a linked service: container, path, format | `ds_blob_csv(container, path)` |
| **Activity** | a step: Copy, Lookup, Get Metadata, ForEach, If, Until, Execute Pipeline, Databricks Notebook/Job, Stored Procedure, Web | Lookup → ForEach → Copy |
| **Pipeline** | activities with dependencies (on Succeeded/Failed/Completed/Skipped) and parameters | `pl_copy_city_orders(runDate, sinkContainer)` |
| **Trigger** | schedule, tumbling window, storage event (blob created), custom event | `tr_daily_0200` |
| **Integration runtime** | where activities execute: Azure IR (managed), **self-hosted IR** (on-prem/VNet sources), Azure-SSIS IR | Azure IR; self-hosted for an on-prem Oracle |

## 2. Parameters and expressions
Everything after `@` is an expression:
```
@pipeline().parameters.runDate                  pipeline parameter
@item().city                                    current ForEach item
@activity('LookupCities').output.value          output of an earlier activity
@concat('raw/orders/ingest_date=', pipeline().parameters.runDate, '/city=', toLower(item().city), '/orders.csv')
@formatDateTime(addDays(trigger().scheduledTime, -1), 'yyyy-MM-dd')        in the trigger: yesterday
```
Lab output:
```
scheduledTime 2026-03-02T02:00:00 -> runDate 2026-03-01
@concat(item().city, '/orders_', formatDateTime(pipeline().parameters.runDate, 'yyyyMMdd'), '.csv')
  -> Pune/orders_20260301.csv
```
Also: `variables('x')` with Set Variable, `if()`, `equals()`, `utcnow()`, string interpolation `"raw/@{pipeline().parameters.runDate}/"`.

## 3. Metadata-driven pattern
One pipeline, driven by a control list (a JSON file or a SQL control table): Lookup reads the list, ForEach runs a Copy per entry in parallel (`batchCount`), datasets take the paths as parameters. Lab:
```
Lookup   LookupCities: 5 rows from control/cities.json
ForEach  ForEachCity: 5 items, up to 4 in parallel
Copy     landing/Pune/orders_20260301.csv  ->  lake/raw/orders/ingest_date=2026-03-01/city=pune/orders.csv
rows in lake/raw/orders/ingest_date=2026-03-01/: 1000 (source 1000) -> match: True
```
Adding a city = adding a row, not a pipeline. The same pattern copies 200 SQL tables with a watermark column per table stored in the control table (incremental loads), then calls a Databricks job to process them.

## 4. Triggers and runs
- **Schedule**: wall-clock recurrence; no backfill semantics.
- **Tumbling window**: fixed, non-overlapping windows with `windowStart`/`windowEnd`, retries, dependencies between windows, and **backfill** by setting a past start time (like Airflow data intervals, Chapter 16).
- **Storage event**: run when a blob is created/deleted in a path (Event Grid).
- Monitor runs in ADF Studio; alerts via Azure Monitor; activity retries and timeouts per activity.

## 5. CI/CD
Author in a Git-connected dev factory; publish generates ARM templates (or use the npm-based automated publish); deploy to test/prod with Azure DevOps or GitHub Actions, overriding parameters (linked service URLs, Key Vault names) per environment. Terraform and Bicep can create the factory itself. Fabric Data Factory offers the same pipelines inside Fabric.

## 6. ADF vs Databricks Workflows vs Airflow
| Need | Choice |
|---|---|
| Copy from many sources (SaaS, on-prem via self-hosted IR) with little code | ADF |
| Orchestrate Databricks notebooks/jobs only | Databricks Workflows |
| Complex dependencies across many systems, code-first, open source | Airflow (MWAA, Astronomer, or Azure's managed Airflow ⚠️ VERIFY availability) |
Common Azure setup: ADF copies sources into ADLS bronze, then triggers a Databricks job for silver/gold.

## 7. Interview answer
> "ADF pipelines use linked services for connections, parameterized datasets for data locations, and activities like Copy, Lookup, ForEach and Databricks job. I build metadata-driven pipelines: a Lookup on a control table and a parallel ForEach of parameterized Copies, with watermarks for incremental loads. Self-hosted integration runtimes reach on-prem sources; tumbling window triggers give backfillable windows; deployment goes through Git and ARM templates per environment; secrets come from Key Vault via managed identity."

---

**Next:** [08: Azure Key Vault, Managed Identities, Event Hubs, Synapse/Fabric, AI Foundry](08-azure-security-streaming-fabric-ai.md)

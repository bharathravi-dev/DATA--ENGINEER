# Real Azure and Microsoft Fabric versions (not run here)

These need an Azure subscription and a Fabric capacity (a Fabric trial capacity, 60 days, is enough
for the Fabric files). They follow current documentation but were **not executed** in this course's
environment, which has no Azure or Fabric account.

| File | Lesson | What it does |
|---|---|---|
| 00_setup.sh | 01, 02, 03 | Resource group, ADLS Gen2 account (hierarchical namespace), Event Hubs namespace + hub, Key Vault, RBAC |
| main.bicep | 01, 11 | The same storage account and Event Hubs as infrastructure as code |
| fabric_notebook.py | 04, 05 | A Fabric Lakehouse notebook: bronze → silver MERGE → gold, OPTIMIZE/V-Order |
| warehouse.sql | 06, 11 | Fabric Warehouse T-SQL: COPY INTO, CTAS, MERGE, time travel, RLS, column security, masking |
| eventhouse.kql | 07 | Eventhouse/ADX: tables, JSON mapping, update policy, materialized view, retention and caching |
| 99_cleanup.sh | | Delete the resource group |

```bash
export RG=rg-foodrun-sandbox LOCATION=centralindia
az login && az account set --subscription "<your subscription>"
```

# Chapter 34 project: FoodRun on Azure and Fabric patterns

Everything runs locally on Microsoft's own emulators and images, with the real Azure SDKs:

| Service | Container (infra/docker-compose.yml) | Ports |
|---|---|---|
| ADLS / OneLake stand-in | Azurite | 10000–10002 |
| Event Hubs (hubs `orders` 4 partitions, `app-events` 2) | Event Hubs emulator (+ its Azurite) | 5672 AMQP, 9092 Kafka, 5300 health |
| Eventhouse / ADX | Kusto emulator (database `NetDefaultDB`) | 8080 |
| Fabric Warehouse / Azure SQL stand-in | SQL Server 2022 (`sa` / `FoodRun!Local2026`, local only) | 1433 |

Spark labs run on local PySpark 4.0.1 + Delta 4.0.1 (Java 17+).

## Run
```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
./run_local.sh            # stack up, data, 7 labs, mini project, solutions, tests: about 4-5 minutes
infra/down.sh             # stop and remove the containers
```
If your user can't run Docker directly: `DOCKER_COMPOSE="sudo docker compose" ./run_local.sh`.

## Files
| Path | What | Result |
|---|---|---|
| common.py | Seeded data (1,051 orders over 7 days), connection settings, helpers | [results/data.txt](results/data.txt) |
| labs/lab_02_storage_sas.py | Idempotent landing in blob storage, SAS scope and expiry | [results/lab_02_storage_sas.txt](results/lab_02_storage_sas.txt) |
| labs/lab_03_eventhubs.py | Partition keys, consumer groups, blob checkpoints and crash recovery | [results/lab_03_eventhubs.txt](results/lab_03_eventhubs.txt) |
| labs/lab_04_lakehouse_spark.py | Bronze/silver/gold Delta, MERGE, OPTIMIZE, time travel, VACUUM, schema evolution | [results/lab_04_lakehouse_spark.txt](results/lab_04_lakehouse_spark.txt) |
| labs/lab_05_incremental_copy.py | Watermark vs SQL Server change tracking into Delta | [results/lab_05_incremental_copy.txt](results/lab_05_incremental_copy.txt) |
| labs/lab_06_tsql_warehouse.py | Star schema, window functions, MERGE, RLS, dynamic data masking | [results/lab_06_tsql_warehouse.txt](results/lab_06_tsql_warehouse.txt) |
| labs/lab_07_kql_eventhouse.py | Update policy, KQL funnel, dcount vs count_distinct, materialized view, anomalies | [results/lab_07_kql_eventhouse.txt](results/lab_07_kql_eventhouse.txt) |
| labs/lab_18_runtime2_ansi_mlv.py | Runtime 2.0: ANSI errors and try_ fixes, pre-upgrade scan, VARIANT, lake views emulated with Delta (Spark only, no Docker) | [results/lab_18_runtime2_ansi_mlv.txt](results/lab_18_runtime2_ansi_mlv.txt) |
| mini_project/foodrun_on_fabric.py | CT → bronze/silver/gold → warehouse with RLS; Event Hubs → KQL | [results/mini_project.txt](results/mini_project.txt) |
| solutions/solutions.py | Exercises 1–6, checked against Python | [results/solutions_output.txt](results/solutions_output.txt) |
| tests/ | 7 pytest tests (`pytest -q tests`, needs the stack) | [results/tests.txt](results/tests.txt) |
| azure_real/ | Real Azure + Fabric scripts (az CLI, Bicep, notebook, T-SQL, KQL): **not run here** | |

Lab numbers follow lesson numbers (lab 02 goes with lesson 02). Lesson 01 has no lab.

## Local vs real differences
- Azurite and the Event Hubs emulator accept a well-known development key; real accounts should use Entra ID and managed identities.
- SQL Server 2022 supports more T-SQL than Fabric Warehouse (enforced keys, triggers, `CREATE USER`). The labs stick to features that also work in Fabric except `CREATE USER ... WITHOUT LOGIN`, which stands in for Entra users.
- The Kusto emulator has no Eventstream, OneLake availability or Real-Time Dashboards.
- Delta tables are written to `data/lakehouse/Tables/`, the same layout as a Fabric lakehouse.

# 13: Mini Project: FoodRun on Fabric

> Build FoodRun's Fabric-style platform end to end on the local stand-ins: an OLTP database with change tracking feeds a medallion lakehouse, gold loads a secured warehouse, and app events stream through Event Hubs into an Eventhouse. Run two days with refunds, a deleted order and a rerun, and prove every layer agrees.

**Code:** [project/mini_project/foodrun_on_fabric.py](project/mini_project/foodrun_on_fabric.py) · **Output:** [results/mini_project.txt](project/results/mini_project.txt)

---

## 1. Architecture
```
SQL Server foodrun_app.dbo.orders (Change Tracking on)
   │  extract: CHANGETABLE(CHANGES ..., @last_version)  → bronze_order_changes (Delta, append, one batch per run)
   ▼
silver_orders (Delta): MERGE upserts + deletes from the latest batch
   ▼
gold_daily_city (Delta): delivered orders and revenue per IST day and city  (DuckDB over Delta)
   ▼ load
Warehouse foodrun_wh.dw.gold_daily_city + RLS (west_manager sees Pune only)

App ── Event Hubs "app-events" ── consumer (checkpointed positions) ── Kusto FoodRunEvents
```
| Local piece | Fabric equivalent |
|---|---|
| `extract_to_bronze()` | Copy job / pipeline Copy activity with change tracking, or **Mirroring** |
| `bronze_to_silver()`, `silver_to_gold()` (delta-rs + DuckDB) | Notebooks in a lakehouse (PySpark), or materialized lake views |
| `load_warehouse()` | `INSERT ... SELECT` from the lakehouse through a cross-database query, or `COPY INTO` |
| Event Hubs consumer → Kusto | **Eventstream** with an Eventhouse destination |
| `POSITIONS` checkpoint | Eventstream / consumer group checkpointing |
| `main()` | A pipeline: Copy → Notebook → Notebook → Script → Semantic model refresh |

## 2. Run it
```bash
cd project && infra/up.sh            # Azurite, Event Hubs, Kusto, SQL Server
python mini_project/foodrun_on_fabric.py
```

## 3. What happened
```
== Day 1
   pipeline run 1 (full): CT changes 167 {'I': 167, 'U': 0, 'D': 0} -> silver {'inserted': 167, ...} -> gold 4 rows
   check day 1: source 167 orders ₹125,400.00 | gold 167 ₹125,400.00 | warehouse 167 ₹125,400.00 -> True
   pipeline rerun, no changes: CT changes 0 -> silver {'upserts': 0, 'deletes': 0} -> gold 4 rows
   real time: sent 334 events to Event Hubs, ingested 334 into the Eventhouse
== Day 2
   app: 154 new orders, 5 refunds of day-1 orders, 1 test order deleted
   pipeline run 2 (incremental): CT changes 160 {'I': 154, 'U': 5, 'D': 1} -> silver {'inserted': 154, 'updated': 5, 'deleted': 1} -> gold 8 rows
   check day 2: source 320 orders ₹223,784.00 | gold 320 ₹223,784.00 | warehouse 320 ₹223,784.00 -> True
   real time: +308 events, ingested 308 (resumed from the checkpoint, no re-reads)
   KQL order_placed by city: Bengaluru 81, Chennai 75, Hyderabad 81, Pune 84; total 321, distinct 321, orders placed 321: True
   warehouse as west_manager (RLS): 1 city, 84 orders, ₹56,115.00
all checks pass: True
```
Read it like an on-call engineer:
- **Rerun with no changes did nothing**: change tracking returned 0 keys, silver didn't change, gold totals held. Rerun-safety is a property you test, not assume.
- **The delete arrived**: day 2 had `D: 1`. A watermark pipeline (lab 05) would have kept that test order forever.
- **Gold equals source equals warehouse** in count and money after each run. These are the checks to automate (Ch 20).
- **No duplicate events**: the consumer stored partition positions and resumed after them, so 321 `order_placed` events are 321 distinct orders. Without the checkpoint the day-2 read replayed day 1 (the bug found while building this).
- **RLS** limited `west_manager` to Pune: 84 orders out of 320.

## 4. Extend it
1. Add a `customers` table with SCD Type 2 in silver (Ch 4 L07) and a `dim_customer` in the warehouse.
2. Write the KQL funnel from lab 07 against `FoodRunEvents` and compare `order_placed` per city with gold.
3. Break it: make the extract fail after writing bronze but before saving the version. Rerun. Does silver double count? (It shouldn't: MERGE on order_id. Prove it.)
4. Add a data-quality gate between silver and gold that blocks negative amounts (write-audit-publish, Ch 31).
5. On a Fabric trial: run `azure_real/fabric_notebook.py` in a lakehouse notebook and `azure_real/warehouse.sql` in a warehouse.

## 5. Interview story
"I built an incremental lakehouse on Fabric patterns: change tracking from SQL Server into bronze, MERGE into silver including hard deletes, gold aggregates loaded into a warehouse with row-level security, plus an Event Hubs → KQL path for real-time funnels. I proved rerun-safety and reconciliation automatically: source, gold and warehouse matched to the rupee after two days of refunds and deletes, and a checkpoint bug that replayed events was caught by the distinct-count check."

---

**Next:** [14: Exercises](14-exercises.md)

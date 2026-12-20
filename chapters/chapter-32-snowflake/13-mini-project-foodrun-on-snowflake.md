# 13: Mini Project: FoodRun Orders on Snowflake

> Build FoodRun's order pipeline the Snowflake way: raw JSON in a stage, COPY into VARIANT, QUALIFY + MERGE into a current-state table, a revenue mart, and a late file with refunds and duplicates that must not break anything.

**Code:** [project/mini_project/foodrun_on_snowflake.py](project/mini_project/foodrun_on_snowflake.py) (runs locally) · production shape: [project/snowflake_sql/10_mini_project.sql](project/snowflake_sql/10_mini_project.sql)

---

## 1. The flow
```
order_events.json ─PUT─► @raw.landing ─COPY─► raw.order_events (VARIANT)
                                            │ QUALIFY newest event per order
                                            ▼ MERGE (only newer events win)
                                     core.orders ──► marts.daily_city_revenue
late file (refunds, new orders, duplicates) ─► same COPY ─► same MERGE ─► same mart
```

## 2. Results
```
batch 1: 726 orders, net revenue 776,601.82  (python 726, 776,601.82)  match: True
COPY order_events.json: Copy executed with 0 files processed.          ← load metadata skips the old file
COPY order_events_2026-12-08.json: LOADED
batch 2: 746 orders, net revenue 790,351.26  (python 746, 790,351.26)  match: True
rerun:   746 orders, net revenue 790,351.26  unchanged: True

CITY       DELIVERED  REFUNDED  NET_REVENUE
Bengaluru  167        9         189155.10
Chennai    177        10        209692.67
Hyderabad  174        5         213142.07
Pune       148        4         178361.42
```
The late file refunded 6 delivered orders, added 20 new ones and repeated 5 old events. Revenue moved by exactly those changes, and a rerun changed nothing.

## 3. Production version on a trial account
| Local step | Snowflake feature |
|---|---|
| `PUT` + `COPY INTO` | Snowpipe with `AUTO_INGEST` on an external stage |
| Run the MERGE | Stream on `raw.order_events` + task `WHEN SYSTEM$STREAM_HAS_DATA` |
| Rebuild the mart | Dynamic table, `TARGET_LAG = '10 minutes'` |
| Python check | A task or dbt test comparing counts with the source |
| — | Resource monitor on the warehouses; masking policy on customer data |

## 4. Acceptance checklist
- [ ] `./run_local.sh`: all labs run, 6/6 solutions check out, 9 tests pass
- [ ] Batch 1 and batch 2 match the Python truth exactly
- [ ] Reloading the first file loads 0 files
- [ ] Rerunning the MERGE and the mart changes nothing
- [ ] (Trial account) the same pipeline runs with Snowpipe → stream → task → dynamic table, and the final numbers match

## 5. Resume bullet
"Built an incremental Snowflake pipeline (stages, COPY INTO, VARIANT/FLATTEN, QUALIFY + MERGE, streams and tasks, dynamic tables) that handles late and duplicate events idempotently, verified against an independent Python reconciliation."

---

**Next:** [14: Exercises](14-exercises.md)

# 11: Mini Project: FoodRun Live Operations

> One Flink job reads FoodRun's messy order-event stream from Kafka and maintains three live outputs: 5-minute revenue per city, the current status of every order in a lakehouse table, and SLA alerts. All three are checked against plain Python.

**Code:** [project/mini_project/foodrun_live_ops.py](project/mini_project/foodrun_live_ops.py) · **Output:** [results/mini_project.txt](project/results/mini_project.txt)

---

## 1. Architecture
```
app ──► Kafka foodrun.order_events (4 partitions; out of order, duplicates, very late events, rider-app resends)
           │
           ▼  one Flink SQL job (statement set: the source is read once, three sinks)
   dedup by event_id (ROW_NUMBER, keep first)
     ├─► TUMBLE 5 min per city ─────────────────► Kafka foodrun.city_revenue_5min   (exactly-once)
     ├─► upsert by order_id, newest by event time ► Paimon lake.foodrun.order_status (primary key, sequence.field = ts)
     └─► interval LEFT JOIN placed ⟕ delivered/cancelled within 45 min, unmatched rows
                                                 ─► Kafka foodrun.sla_alerts          (exactly-once)
```
| Requirement | Technique | Lesson |
|---|---|---|
| Duplicate sends | `ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY proctime) = 1` | 06 |
| Late events must still count | Watermark 10 minutes (the measured worst case here is 8) | 03 |
| No duplicate output after failures | Kafka sinks with `exactly-once` + checkpoints | 05 |
| Old events must not overwrite new status | Paimon `sequence.field = 'ts'` | 07 |
| Alert when something *doesn't* happen | Interval LEFT JOIN, keep rows with no match | 06 |

## 2. Run it
```bash
cd project && infra/up.sh && python mini_project/foodrun_live_ops.py
```
The Kafka source runs with `scan.bounded.mode = latest-offset` so the job finishes and the checks can run; in production remove that line and it runs forever.

## 3. What happened
```
produced 1057 events (incl. 8 resent old 'picked_up' events at the end) for 352 orders to foodrun.order_events
1) foodrun.city_revenue_5min: 48 window rows, 352 orders, ₹155,662.00; no duplicates and equal to Python: True
2) Paimon order_status: 352 orders {'cancelled': 17, 'delivered': 326, 'picked_up': 9}; equal to latest-by-event-time: True
   8 orders would be wrong with 'last arrival wins' (an older event arrived after a newer one); 'sequence.field' = 'ts' keeps the newest by event time
3) foodrun.sla_alerts: 24 alerts (9 still stuck at pickup, 15 delivered after the deadline); same orders as Python, each once: True
all checks pass: True
```
- Revenue counts **352** orders, not the 361 `placed` events lab 02 counted: dedup removed the 9 duplicate sends.
- The 8 resent `picked_up` events arrived after `delivered`. A plain upsert would have moved those orders back to *picked_up*; ordering by event time kept *delivered*.
- The 24 alerts match lab 04's KeyedProcessFunction exactly, done here in four lines of SQL.

## 4. Building it: what went wrong first
The first version computed alerts with a Python `KeyedProcessFunction` inside the same job (lab 04's code, fed by `to_data_stream`). It raised 72 alerts instead of 24: timers fired for orders whose `delivered` event had arrived. Rather than debug Python operator watermark handling inside a mixed SQL/DataStream job, the SQL interval LEFT JOIN expressed the rule directly and matched Python on the first run. Lesson: reach for SQL first; drop to DataStream only for logic SQL can't express, and test it with known answers.

## 5. Extend it
1. Add a `city_fees` versioned table (lab 06) and a commission column via a temporal join.
2. Read `order_status` as a stream (Paimon streaming read) and push status changes to a WebSocket service.
3. Submit the job to the session cluster (lab 05 style), kill a TaskManager, and show the outputs stay exactly-once.
4. Replace the 10-minute watermark with 30 seconds plus a late-events side table, and reconcile in a nightly batch.
5. Deploy it with `real_cloud/k8s/flink-deployment.yaml` or to Confluent Cloud with `real_cloud/confluent_cloud.sql`.

## 6. Interview story
"I built a live-operations pipeline in Flink SQL: Kafka order events with duplicates, out-of-order and late data; deduplication by event id; event-time windows with exactly-once Kafka output; a Paimon primary-key table that resolves out-of-order updates by event time; and SLA alerts via an interval left join. Every output was reconciled against an independent Python computation. I also proved recovery on a real cluster: killing a TaskManager mid-transaction left read-committed consumers with each event exactly once."

---

**Next:** [12: Exercises](12-exercises.md)

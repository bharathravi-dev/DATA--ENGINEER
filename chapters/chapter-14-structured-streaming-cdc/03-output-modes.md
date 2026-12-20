# 03: Output Modes: Append, Update, Complete

> The result table changes as data arrives. Output mode decides *which rows of it* get sent to the sink after each batch. Pick the wrong one and Spark refuses to start, or you overwrite a sink with partial numbers.

## What you'll learn
- What each mode emits, shown batch by batch
- Which queries allow which modes
- How each mode maps to a sink write

**Lab:** [project/labs/lab_03_output_modes.py](project/labs/lab_03_output_modes.py) · output in [results/labs/lab_03_output_modes.txt](project/results/labs/lab_03_output_modes.txt)

---

## 1. Same aggregation (orders per city), three modes
```
complete:
  batch 0: [('Chennai', 1, 200.0), ('Pune', 1, 100.0)]
  batch 1: [('Chennai', 1, 200.0), ('Pune', 2, 150.0)]
  batch 2: [('Chennai', 1, 200.0), ('Mumbai', 1, 70.0), ('Pune', 3, 180.0)]
update:
  batch 0: [('Chennai', 1, 200.0), ('Pune', 1, 100.0)]
  batch 1: [('Pune', 2, 150.0)]
  batch 2: [('Mumbai', 1, 70.0), ('Pune', 3, 180.0)]
append: REJECTED -> AnalysisException: [STREAMING_OUTPUT_MODE.UNSUPPORTED_OPERATION] ...
```

| Mode | Emits each batch | Sink must | Allowed for |
|---|---|---|---|
| **append** (default) | Only new rows that will **never change** | Just append | Stateless queries; aggregations **with a watermark** (emitted when the window closes); stream-stream joins |
| **update** | Rows that changed in this batch | **Upsert** (foreachBatch + MERGE) | Aggregations; not supported by the plain Delta/file sink |
| **complete** | The whole result table | Overwrite | Aggregations only; state grows with the number of keys |

## 2. Choosing
- Event pipelines (bronze/silver, filters, enrichment): **append**.
- Dashboard metrics that must be final (revenue per 15 min): windowed aggregation + watermark + **append** (lesson 06; the mini project gold table).
- Live counters that should update as data arrives: **update** into foreachBatch MERGE (lesson 09).
- Small, bounded key sets (5 cities, 10 statuses): **complete** is simplest; never for per-customer keys.

## 3. Interview answer
> "Append writes only final rows, so for an aggregation it needs a watermark to know when a window is done. Update emits changed rows and needs an upserting sink like foreachBatch with MERGE. Complete rewrites the whole result each time, fine for small aggregates."

---

**Next:** [04: Triggers: Default, processingTime, availableNow, once](04-triggers.md)

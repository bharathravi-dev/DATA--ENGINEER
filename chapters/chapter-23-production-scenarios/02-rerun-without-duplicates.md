# 02: A Pipeline Failed Halfway: Rerun Without Duplicates

> The most common production question, because it's the most common production problem. The answer is one word, idempotency, and the skill is showing what makes a write idempotent.

**Lab:** [project/labs/lab_01_rerun_after_partial_failure.py](project/labs/lab_01_rerun_after_partial_failure.py) · output [results/labs/lab_01_rerun_after_partial_failure.txt](project/results/labs/lab_01_rerun_after_partial_failure.txt)

---

## 1. The reproduction
A daily job loads three cities into a Delta table, one write per city, and crashes after the second. The scheduler retries the whole job:
```
append:        after retry: 50,000 rows (expected 30,000), duplicate order_ids: 20,000
replaceWhere:  after retry: 30,000 rows (expected 30,000), duplicate order_ids: 0
merge:         after retry: 30,000 rows (expected 30,000), duplicate order_ids: 0
```
Each Delta write is atomic (a crash mid-write leaves nothing visible), but **a job of several writes is not**. Append re-adds the two cities that had already succeeded.

## 2. The answer
- **Clarify:** Is the write append, overwrite or merge? Did downstream jobs already read the partial output?
- **Contain:** pause downstream consumers (or let the orchestrator's dependencies do it); mark the run as failed in the run log so nobody reads the date as complete.
- **Diagnose:** which steps committed? `DESCRIBE HISTORY` shows each commit with its operation and parameters; the orchestrator shows which task failed and why (preemption, OOM, source timeout).
- **Fix:** rerun. If the job is idempotent, that's all. If it appended, delete the partial slice first (`DELETE WHERE order_date = ...`) or dedupe (lesson 08), then rerun.
- **Prevent:** make every write idempotent:
| Technique | How | Good for |
|---|---|---|
| Overwrite the slice | `replaceWhere "order_date = '2026-03-05'"`, dynamic partition overwrite, Iceberg overwrite | daily/hourly batch outputs |
| MERGE on a key | `MERGE ... ON t.order_id = s.order_id` | upserts, CDC, late updates |
| Idempotent append | Delta `txnAppId` + `txnVersion` options; a ledger of loaded batch ids committed with the data (exercise 2) | append-only streams, file loads |
| Exactly-once streaming | checkpoint + idempotent sink (`foreachBatch` keyed on `batchId`) | Structured Streaming |
| Staging + swap | write to a staging table, validate, then swap/rename | big rebuilds |
Also: design jobs so a retry of the **whole job** is safe, because that's what schedulers do.

## 3. Follow-ups
- *"The job writes to an external system (an API, a warehouse) without transactions."* Use idempotency keys in the API, upsert semantics, or a staging table plus a final atomic switch.
- *"What if the job is half-way through a MERGE when it dies?"* The MERGE commit is atomic; it either happened or not. Rerun it.
- *"How do you know which runs need rerunning after an outage?"* A run log/control table with status per partition (lesson 05) and freshness monitors (Ch 20).

## Check yourself
1. Why is each Delta write safe but the job not?
2. Name four ways to make a write idempotent.
3. How do you clean up after a non-idempotent append already ran twice?

---

**Next:** [03: The Source Added, Removed or Renamed a Column](03-schema-evolution.md)
